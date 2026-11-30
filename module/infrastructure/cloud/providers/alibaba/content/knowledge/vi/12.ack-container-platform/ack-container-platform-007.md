# Quản lý quyền pull image và kết nối registry qua mạng riêng trong Alibaba Cloud ACK

## 1. Mục tiêu và bối cảnh

**Container Service for Kubernetes (ACK)** là dịch vụ Kubernetes được quản lý của Alibaba Cloud. Trong module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng có thể chạy trên các ECS worker nodes, kết nối VPC, OSS, database và các dịch vụ khác. Khi triển khai image lên ACK, ứng dụng sẽ không khởi chạy nếu node không lấy được container image từ **Alibaba Cloud Container Registry (ACR)** hoặc registry riêng.

Để kéo image thành công cần đồng thời hai điều kiện:

1. **Authorization:** danh tính dùng để pull được registry chấp nhận và có quyền đọc repository.
2. **Network connectivity:** node có thể phân giải DNS, thiết lập kết nối và TLS, tải manifest và layers từ endpoint registry qua đường mạng hợp lệ, ưu tiên **private network/VPC** nếu được hỗ trợ.

Hai điều kiện này độc lập. Có quyền RAM nhưng sai đường mạng vẫn timeout; kết nối được HTTPS tới registry mà thiếu credential có thể nhận 401/403.

Sau bài này, người học có thể:

- Mô tả đường pull image từ PodSpec qua kubelet/container runtime đến registry.
- Phân biệt Kubernetes RBAC, ServiceAccount, imagePullSecrets, RAM/ACR roles và cơ chế credential của ACK.
- Tạo và tham chiếu Secret loại **kubernetes.io/dockerconfigjson** đúng namespace.
- Thiết kế private pull từ ACK ECS worker nodes tới ACR bằng endpoint/VPC connection phù hợp.
- Kiểm thử DNS, TCP/443, TLS, repository authentication, manifest/layers và kiến trúc CPU.
- Chẩn đoán ImagePullBackOff/ErrImagePull theo từng lớp.
- Đề xuất phương án tách pull/push permissions, rotate token, hạn chế public egress, audit và kiểm soát chi phí.

**Giới hạn:** Các edition, region, endpoint, cấu hình ACR VPC access và tính năng tích hợp ACK–ACR có thể thay đổi. Bài dùng ví dụ khái niệm và placeholder; trước khi triển khai cần tra hướng dẫn chính thức cho **đúng region, ACK cluster mode, ACR edition và instance**.

## 2. Đường đi của một lần image pull

Kubernetes không yêu cầu container ứng dụng tự lấy image. Công việc đó thường do **kubelet** và **container runtime** trên worker node thực hiện trước khi container chạy.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant API as Kubernetes API
    participant SCH as Scheduler
    participant N as Kubelet tại ECS worker
    participant CR as Container runtime
    participant ACR as Registry ACR

    CI->>API: Tạo Deployment/PodSpec chứa image reference
    API->>SCH: Pod chờ placement
    SCH-->>API: Gán Pod vào node
    N->>API: Đọc PodSpec và các pull credentials phù hợp
    N->>CR: PullImage(image, authentication)
    CR->>ACR: DNS + TCP/TLS + Registry API
    ACR-->>CR: Manifest và layers được cấp phép
    CR-->>N: Image sẵn sàng
    N->>CR: Create và start container
    N-->>API: Cập nhật trạng thái Pod và Events
~~~

Điểm quan trọng:

- **Image reference** chỉ ra registry domain, namespace, repository và tag/digest.
- **Kubelet/runtime** cần pull credential và đường mạng của node.
- **Pod có NetworkPolicy egress thông thoáng** không bảo đảm node được quyền tải image; network pull thường là hoạt động từ host runtime, không phải Pod đã chạy.
- **RRSA/Pod workload identity** dùng cho workload sau khi chạy không mặc nhiên cấp credential cho kubelet để pull image ban đầu.
- Image đã nằm trong **node cache** có thể khiến Pod chạy được trong khi node mới không thể pull.

Các biến thể ACK dùng ECI/serverless không nhất thiết có cùng cấu hình node và mạng như **ACK managed cluster với ECS node pool**. Bài thực hành ưu tiên node pool ECS; với cluster mode khác, kiểm tra cơ chế được hỗ trợ.

## 3. Nhận diện ACR, registry domain và image reference

**Alibaba Cloud Container Registry (ACR)** lưu trữ, quản lý và phân phối container images. ACR có các edition như **Personal Edition** và **Enterprise Edition**, với khác biệt về tài nguyên, quản lý truy cập, kết nối VPC và khả năng dịch vụ. Không tự kết luận mọi edition có cùng endpoint hoặc cùng giới hạn.

Mẫu image reference:

~~~text
<registry-domain>/<acr-namespace>/<repository>:<tag>

Ví dụ minh họa cú pháp với placeholder:
registry-vpc.<region>.aliyuncs.com/shop/api:v1.4.2
~~~

**Domain trên là placeholder, không phải tên endpoint đã được cấp.** Với một số kịch bản ACR Personal Edition, Alibaba Cloud dùng cách đặt tên có hậu tố VPC/intranet; với Enterprise Edition, domain có thể gắn riêng với instance ACR. Hãy lấy chính xác **image pull address** từ ACR Console/API và xác nhận endpoint private được hỗ trợ.

| Thành phần | Ý nghĩa | Rủi ro nếu sai |
| --- | --- | --- |
| Registry domain | Tên host được kubelet/runtime kết nối | DNS/route/TLS sai hoặc dùng endpoint public ngoài ý định |
| ACR instance/edition | Dịch vụ sở hữu registry/repository | Khả năng VPC access/permission không khớp |
| ACR namespace | Phạm vi nhóm repository | Nhầm với Kubernetes namespace |
| Repository | Tên nơi lưu image | 404/manifest unknown hoặc denied |
| Tag | Tên phiên bản có thể bị cập nhật | Rollout không đồng nhất nếu tag mutable |
| Digest | Định danh nội dung manifest | Giúp pin bản build thực tế |
| Manifest/platform | Danh sách layers, architecture | Image không tương thích linux/arm64/amd64 |
| Credential | Quyền pull một tập repository | 401/403 hoặc token hết hạn |

**Kubernetes namespace** và **ACR namespace** là hai khái niệm khác nhau. Trùng tên cũng không tự cấp quyền hay chia sẻ Secret.

### 3.1. Registry không thuộc ACR

ACK có thể kéo image từ registry khác hoặc registry tự vận hành như Harbor nếu:

- Node có đường mạng tới registry và blob/layer endpoints.
- Registry hỗ trợ giao thức container registry và runtime ACK dùng.
- Có DNS và TLS certificate đáng tin cậy.
- Có credentials và policy đúng.
- Registry đủ năng lực phục vụ lượt pull khi node autoscale.

Các quy tắc Kubernetes imagePullSecrets có thể áp dụng, nhưng quyền RAM/ACR và private endpoint của ACR không tự có tác dụng đối với registry ngoài Alibaba Cloud.

## 4. Phân biệt các lớp quyền

| Cơ chế | Mục tiêu | Có tự động cho pull private image không? |
| --- | --- | --- |
| Kubernetes RBAC | Ai được get/create/update Pod, Secret, ServiceAccount, Deployment | **Không** |
| Kubernetes ServiceAccount | Danh tính workload đối với Kubernetes API; có thể liệt kê pull Secrets | **Không mặc định** |
| imagePullSecrets | Registry credential mà kubelet sử dụng | **Có thể**, nếu đúng host và scope |
| Alibaba Cloud RAM role/policy | Ai được thao tác các API của ACR và dịch vụ cloud | **Chỉ khi cơ chế pull sử dụng identity đó** |
| ACR repository authorization | Principal có quyền đọc repository cụ thể hay không | **Cần thiết** cho private image |
| ACK–ACR integration | Cơ chế tích hợp lấy credential khi pull nếu được hỗ trợ | **Có thể** giảm Secret thủ công |
| RRSA/Pod workload identity | Quyền cloud của chương trình chạy trong Pod | **Không mặc định** cho kubelet pull |
| VPC/SG/routes | Kết nối từ node tới endpoint registry | **Không** thay authorization |

Ví dụ ba lỗi hoàn toàn khác nhau:

1. Người triển khai có quyền tạo Deployment trên Kubernetes nhưng không có pull credential: Pod báo Unauthorized.
2. Node có credential đúng nhưng VPC connection của ACR không hoạt động: Pod báo timeout.
3. Registry có thể truy cập và credential đúng nhưng tag không tồn tại: manifest unknown hoặc not found.

**Đừng dùng tăng quyền RAM làm phương án sửa lỗi DNS. Đừng bật Internet public để sửa lỗi Secret sai.**

### 4.1. Pull và push phải tách quyền

~~~text
CI/CD builder:
  Quyền push vào repository được phê duyệt
  Không mặc định có quyền xóa/tạo mọi repository

ACK worker pull identity:
  Quyền read/pull image cần triển khai
  Không cần push/delete image

Application Pod identity:
  Quyền cần thiết để ứng dụng dùng OSS/DB/API sau khi start
  Không nên có quyền push registry nếu không phục vụ nghiệp vụ
~~~

Nếu dùng credential có quyền quản trị trong nhiều namespaces, rò rỉ một Kubernetes Secret có thể cho phép kẻ tấn công thay image. Hãy cấp **pull-only**, giới hạn theo repository/namespace, vòng đời ngắn khi phù hợp và có quy trình revoke.

## 5. Các chiến lược cấp quyền pull cho ACK

Có các phương án thông dụng:

| Phương án | Cơ chế | Điểm mạnh | Ràng buộc |
| --- | --- | --- | --- |
| Tích hợp ACK–ACR | Credential helper hoặc cơ chế do ACK/ACR quản lý theo loại cụm/edition | Có thể giảm Secret thủ công | Phụ thuộc region, edition, cấu hình IAM và cluster mode |
| Secret dockerconfigjson | Pod chỉ tới registry username/token | Dễ hiểu, dùng được với nhiều private registry | Rotate, scope và bảo vệ Secret |
| ServiceAccount + imagePullSecrets | Nhiều Pod sử dụng pull credential chung trong namespace | Dễ chuẩn hóa workload | Không nên gắn credential quá rộng |
| Node/kubelet credential provider | Runtime lấy credential qua plugin/identity tương thích | Hạn chế token tĩnh ở PodSecret | Yêu cầu tính năng ACK và quản lý node được hỗ trợ |

**Chọn theo khả năng thực tế**, không mặc định tích hợp tự bật chỉ vì ACK và ACR cùng Alibaba Cloud. Cần kiểm tra tài liệu chính thức về quyền pull trong ACR Personal/Enterprise, cùng/cross-account, giới hạn endpoint private và cách rotate.

### 5.1. Kiểm tra tích hợp ACK–ACR trước

1. ACK cluster và node pool thuộc loại nào?
2. ACR instance/edition có hỗ trợ tích hợp pull cho cluster đó không?
3. Registry cùng region hay region khác?
4. Cluster và ACR cùng account hay cross-account?
5. Cơ chế tích hợp lấy credentials từ role/token nào?
6. Có cần bật add-on hoặc liên kết ACR instance/VPC không?
7. Credential refresh có tự động thực hiện không?
8. Node mới chưa cache image có kéo được một digest mới không?

Nếu bất kỳ điều kiện nào không rõ, đừng tự giả định cơ chế cloud-native đã cấp đủ quyền. Dùng một Pod test trên node hợp lệ và tra logs/events để xác minh.

### 5.2. Khi nào dùng imagePullSecrets?

- Registry tự quản lý hoặc registry ngoài ACR.
- ACK/ACR edition không hỗ trợ cơ chế tích hợp phù hợp.
- Cần phân quyền rõ theo Kubernetes namespace.
- Thực hành Kubernetes hoặc chuyển tiếp từ hệ thống chưa có credential helper.

Cần lưu kế hoạch rotate token và quyền **pull-only**; một Secret chứa token hết hạn sẽ gây lỗi ở lần pull sau, dù những Pod đang chạy vẫn chưa bị ảnh hưởng.

## 6. Tạo Kubernetes imagePullSecret đúng namespace

Kubernetes sử dụng Secret kiểu **kubernetes.io/dockerconfigjson**. Payload chính là Docker registry authentication config ở key **.dockerconfigjson**.

Mẫu giải thích cấu trúc (đã che credential):

~~~json
{
  "auths": {
    "registry.example.internal": {
      "username": "pull-only-user",
      "password": "<secret-from-approved-provider>",
      "auth": "<base64-of-username-colon-password>"
    }
  }
}
~~~

Ví dụ JSON chưa chứa credential thật; phải tạo dữ liệu hợp lệ theo phương thức của registry. Với ACR, **host trong auth config cần khớp registry domain thực sự tham chiếu** trong image. Nếu một Pod trỏ private domain nhưng Secret chỉ cấp auth cho public domain khác, runtime có thể không gửi credential đúng.

### 6.1. Lệnh minh họa tạo Secret

~~~bash
# Chỉ dùng trên sandbox với credential test, không paste token production
kubectl create namespace ack-pull-lab

kubectl -n ack-pull-lab create secret docker-registry acr-pull \
  --docker-server="registry-vpc.<region>.aliyuncs.com" \
  --docker-username="PULL_ONLY_USER" \
  --docker-password="REPLACE_WITH_TEST_SECRET"
~~~

**Cảnh báo:** Truyền password trong argument có thể lộ qua shell history, process listing, log và CI output. Đây là ví dụ **cú pháp** chứ không phải hướng dẫn xử lý secret production. Với môi trường thật, sử dụng kho bí mật, cơ chế Secret delivery đã được duyệt hoặc ACK–ACR credential integration; không commit token vào Git.

### 6.2. Gắn Secret vào Pod

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pull-check
  namespace: ack-pull-lab
spec:
  imagePullSecrets:
    - name: acr-pull
  containers:
    - name: api
      image: registry-vpc.<region>.aliyuncs.com/learning/api:v1.0.0
      imagePullPolicy: Always
~~~

Domain, namespace, repository, tag đều là **placeholder**. Thay bằng image test đã tồn tại, đúng platform và được cấp phép. Nếu target là ACR EE, dùng chính xác private pull domain của instance đó, không dùng domain mẫu.

### 6.3. Secret chỉ có hiệu lực trong namespace

Secret acr-pull tạo trong **ack-pull-lab** không tự có cho namespace khác. Khi Pod báo **FailedToRetrieveImagePullSecret**, kiểm tra:
- Pod thực sự nằm namespace nào?
- Secret có cùng namespace và đúng tên không?
- Secret type có phải dockerconfigjson không?
- ServiceAccount/PodSpec có thực sự tham chiếu tới nó không?

Các lệnh kiểm tra không cần trích xuất plaintext:

~~~bash
kubectl -n ack-pull-lab get secret acr-pull
kubectl -n ack-pull-lab describe secret acr-pull
kubectl -n ack-pull-lab get pod pull-check
kubectl -n ack-pull-lab describe pod pull-check
~~~

Đừng xuất nội dung data của Secret vào ticket hoặc chat. **Base64 không phải encryption**: người có quyền đọc Secret đầy đủ có thể giải mã.

## 7. ServiceAccount giúp chuẩn hóa imagePullSecrets

Một ServiceAccount Kubernetes có thể khai báo imagePullSecrets để các Pod tham chiếu tới nó lấy được pull credentials phù hợp.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: application-puller
  namespace: ack-pull-lab
imagePullSecrets:
  - name: acr-pull
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: ack-pull-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      serviceAccountName: application-puller
      containers:
        - name: api
          image: registry-vpc.<region>.aliyuncs.com/learning/api:v1.0.0
          imagePullPolicy: Always
~~~

Điểm lưu ý:

- ServiceAccount **không lưu trực tiếp credential**; nó tham chiếu Secret trong cùng namespace.
- Admission mechanism của Kubernetes có thể chép imagePullSecrets từ ServiceAccount vào Pod khi Pod không khai báo riêng; kiểm tra PodSpec thực tế.
- Không cần sửa ServiceAccount **default** của toàn namespace nếu có thể dùng account chuyên dụng: tránh cấp credential cho Pod không thuộc ứng dụng.
- Kubernetes RBAC của ServiceAccount không đồng nghĩa quyền đọc ACR.
- RRSA giúp Pod lấy cloud credentials sau khi start ở những tình huống được hỗ trợ; không tự thay imagePullSecrets cho kubelet.

Lệnh xác minh:

~~~bash
kubectl -n ack-pull-lab describe serviceaccount application-puller
kubectl -n ack-pull-lab get deployments
kubectl -n ack-pull-lab get pods -o wide
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n ack-pull-lab describe pod "$POD_NAME"
~~~

## 8. RAM và truy cập ACR khác tài khoản

Trường hợp **ACK ở account A, ACR ở account B** có ít nhất hai bài toán:

1. **Principal hoặc credential** của ACK có quyền read/pull repository thuộc account B theo cơ chế chia sẻ/ủy quyền hỗ trợ.
2. **Worker node network** kết nối được endpoint registry private trong kiến trúc cross-account/cross-VPC.

Các trường hợp cần kiểm tra:

- Cơ chế cross-account RAM role/trust và repository access của ACR edition có hỗ trợ hay không.
- Chính sách chỉ cho phép pull đúng namespace/repository cần thiết.
- Credential refresh/revocation và audit ownership nằm ở tài khoản nào.
- VPC connection của ACR instance, route/private access được cấu hình đúng.
- Giới hạn cross-region/cross-VPC: không mặc định CEN/VPC peering làm một ACR private endpoint có thể dùng qua mọi route.

**Có RAM quyền read registry không tự tạo route. Có VPC peering không tự trao quyền pull.** Không dùng mật khẩu quản trị account B làm Kubernetes Secret trong account A.

## 9. Kết nối private network tới registry

Việc một image có domain kết thúc bằng chữ VPC không đủ chứng minh mọi byte của image thực sự đi trên đường riêng. Phải kiểm tra endpoint, tên DNS, địa chỉ trả về và các luồng thực tế.

### 9.1. Phân biệt ACR Personal và Enterprise

- Với **ACR Personal Edition**, các region và mô hình nhất định có tên miền public và VPC/intranet; cần dùng pull address chính thức của repository.
- Với **ACR Enterprise Edition**, có thể có **instance-specific domains** và tính năng kết nối VPC cần thiết lập rõ trong quản trị ACR.
- Khả năng cho phép ACK truy cập private ACR từ VPC/region/account khác phụ thuộc edition, quota và điều kiện dịch vụ.

**Không tự đổi public host thành private host bằng cách thay ký tự trong domain.** Chỉ dùng endpoint mà ACR Console/API xác nhận tương thích.

### 9.2. Sơ đồ kiểm soát kết nối

~~~mermaid
flowchart TD
    subgraph VPC["VPC ACK trong region hợp lệ"]
      N["ECS node: kubelet/containerd"]
      D["DNS resolver"]
      S["Security Group / NACL / route"]
      N --> D
      N --> S
    end
    S --> E["ACR private endpoint hoặc VPC connection đã cấp"]
    E --> R["ACR private repository"]
    CI["CI/CD push identity"] --> R
~~~

Mỗi cấu phần cần kiểm tra:

| Thành phần | Điều phải chứng minh | Triệu chứng |
| --- | --- | --- |
| Node VPC/vSwitch | Worker ở đúng mạng được phép vào ACR | Không truy cập endpoint |
| ACR VPC connection | Kết nối đã bật/được hỗ trợ cho VPC tương ứng | Timeout hoặc endpoint không có |
| DNS resolution | Tên private trả địa chỉ đúng phạm vi | NXDOMAIN, sai IP |
| Routing | Node có route tới endpoint | Network unreachable, timeout |
| Security Group | Egress TCP/443 và các luồng bắt buộc được phép | Handshake timeout |
| Network ACL | Luồng trả lời được phép đúng chiều/cổng | TCP timeout/chập chờn |
| Proxy/firewall | Container runtime không bị ép ra đường public không mong muốn | TLS lỗi hoặc kết nối đi sai đường |
| TLS certificate | Hostname/SNI và CA hợp lệ | x509 unknown authority |
| Authorization | Credentials/token có quyền đọc | 401/403 |
| Manifest/layers | Tải được cả manifest và mọi blobs | Pull dừng giữa các layers |

### 9.3. Node egress khác Pod egress

Image pull trên ECS worker node thường xuất phát từ runtime host. Điều tra trên:
- ECS worker node Security Group.
- Route table, NACL của vSwitch.
- DNS resolver host và cấu hình containerd/proxy.
- ACR private domain/VPC access.
- Đường tải blob/layer.

Không chỉ kiểm tra NetworkPolicy của Pod. Một Pod đã chạy gọi được registry qua curl **không chứng minh kubelet có đúng quyền**; một Pod bị ImagePullBackOff cũng không thể tự chạy lệnh mạng bên trong ứng dụng.

### 9.4. Có cần NAT Gateway không?

Nếu đã có private endpoint thực sự hỗ trợ **toàn bộ** quá trình pull image và node có đường private, luồng pull này có thể không cần public Internet/NAT. Nhưng node có thể còn cần NAT cho bootstrap, cập nhật hệ điều hành, dependency khác hoặc registry ngoài ACR tùy thiết kế.

Trước khi gỡ NAT khỏi môi trường, cần audit **mọi dependency** và kiểm thử trên node mới khi chỉ cho phép đúng đường private. Không kết luận chỉ từ việc một Pod cũ đang chạy.

## 10. Kiểm tra DNS, TCP/TLS, registry API và layers

~~~mermaid
flowchart TD
    A["Node cần pull image"] --> B{"Resolve registry domain được?"}
    B -->|Không| D["Kiểm tra domain, DNS resolver, region"]
    B -->|Có| C{"TCP/443 và TLS hợp lệ?"}
    C -->|Không| E["SG/NACL/route, proxy, CA/SNI"]
    C -->|Có| F{"Auth/permission hợp lệ?"}
    F -->|Không| G["Secret, RAM/ACR quyền, token expiry"]
    F -->|Có| H{"Manifest và blobs tải được?"}
    H -->|Không| I["Tag/digest, platform, endpoint layers"]
    H -->|Có| J["Image sẵn sàng, kubelet khởi chạy container"]
~~~

### 10.1. Một phản hồi 401 chưa chắc là lỗi mạng

Registry HTTP API thường yêu cầu authentication. Gọi HTTPS tới **/v2/** mà không có credential có thể nhận **401 Unauthorized** là bình thường: DNS, TCP/TLS và dịch vụ registry đã phản hồi, nhưng request hiện chưa có token.

Ngược lại:
- **no such host** hoặc **NXDOMAIN**: DNS/domain sai.
- **i/o timeout**: route, SG/NACL, proxy, endpoint hoặc vấn đề mạng.
- **x509: certificate signed by unknown authority**: CA trust chain.
- **certificate valid for X, not Y**: hostname/SNI không khớp.
- **unauthorized/denied** khi runtime đã gửi credential: principal, token hoặc repo scope cần điều tra.
- **manifest unknown**: repository/tag/digest/platform sai hoặc không tồn tại.

Không tắt TLS validation hoặc thêm insecure-registry trên production chỉ để bỏ qua lỗi CA. Với registry dùng CA nội bộ, cài trusted CA theo quy trình quản trị **node/container runtime** được ACK hỗ trợ và xác minh rằng node mới nhận cùng trust store.

### 10.2. Registry API có thể redirect tới blob endpoints

Tải image không chỉ là request đầu tới registry. Runtime cần manifest và nhiều layer/blob, có thể đi qua host/URL hoặc storage backend khác theo kiến trúc ACR/registry.

Một lần HTTPS request tới domain registry thành công **chưa chứng minh có thể pull hết image**. Nếu manifest tải được nhưng một layer bị timeout, kiểm tra:
- Host thực được redirect/đang tải blob.
- DNS, route, TLS và network policy tới host đó.
- Token hoặc URL ký tạm còn hợp lệ.
- Bandwidth, packet loss và rate limit.
- Endpoint private có hỗ trợ đường tải layers phù hợp không.

Không đoán hostname của layer service; lấy từ tài liệu của edition và log truy cập/runtime trong môi trường được phép.

## 11. Các chính sách image pull trong PodSpec

### 11.1. imagePullPolicy

| Giá trị | Hành vi chính | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| **Always** | Kubelet kiểm tra registry khi start; layers đã cache có thể được dùng lại | Không nhất thiết tải lại mọi byte |
| **IfNotPresent** | Nếu image đã cache cục bộ có thể bỏ qua pull | Ẩn lỗi registry trên node cũ |
| **Never** | Chỉ dùng local image, không gọi registry | Pod lỗi ngay khi node chưa có image |

Kubernetes có defaulting behavior theo tag và thời điểm tạo Pod; nên khai báo rõ khi muốn kiểm soát. Một Pod trên node cũ dùng IfNotPresent chạy thành công **không chứng minh node mới có quyền và đường mạng**.

### 11.2. Pin digest thay vì tag mutable

Image có thể được tham chiếu theo tag:

~~~text
registry.example.internal/shop/api:v1.4.2
~~~

hoặc digest:

~~~text
registry.example.internal/shop/api@sha256:<manifest-digest>
~~~

Pin digest giúp giảm nguy cơ tag bị sửa hoặc hai node dùng các image khác nhau dưới cùng tag. Digest trong ví dụ là placeholder; CI phải publish và ghi lại digest có thật.

### 11.3. Architecture x86 và Arm

ACK node pool có thể chứa các node **linux/amd64** hoặc **linux/arm64** theo khả năng ECS. Registry image phải có manifest tương thích với architecture của node, hoặc multi-platform manifest nếu cluster hỗn hợp.

Lỗi **no matching manifest for linux/arm64** không phải lỗi RAM/Secret. Kiểm tra node label **kubernetes.io/arch**, CI build target và manifest list.

### 11.4. Một image trên node cũ có thể che lỗi

Khi kiểm thử chính sách pull:
- Dùng tag/digest test mới chưa từng cache nếu khả thi.
- Chọn node thử nghiệm hợp lệ, bảo đảm được quản trị.
- Quan sát Events và logs lần pull thực.
- Không ngẫu nhiên xóa image cache production để ép kiểm thử.
- Khi scale node pool, lặp lại smoke test trên node mới.

## 12. Bảo vệ registry Secret và kiểm soát chuỗi cung ứng

### 12.1. Secret base64 không phải encryption

Kubernetes Secret type dockerconfigjson chứa thông tin auth dưới dạng dữ liệu mã hóa biểu diễn (base64) trong API. Người có quyền đọc Secret đầy đủ có thể giải mã credential.

Cần:
- Kiểm tra cơ chế **etcd/Secret encryption at rest** mà ACK cluster hỗ trợ.
- Giới hạn Kubernetes RBAC **get/list/watch secrets**.
- Audit người thay đổi Secret, ServiceAccount và workload image.
- Không lưu credential trong Git, log, ticket hoặc manifest xuất công khai.
- Tách credential theo môi trường/namespace/repository.
- Có quy trình revoke khẩn cấp khi token bị lộ.

### 12.2. Xoay vòng pull credential

1. Tạo token pull-only mới ở ACR/identity provider.
2. Phân phối an toàn vào Secret/credential integration.
3. Thử pull image **chưa cache** trong namespace và node phù hợp.
4. Quan sát rollout/Events ở nhiều node pool/AZ.
5. Thu hồi token cũ sau khi xác minh.
6. Kiểm tra các namespace còn dùng credential cũ, ghi audit và owner.

Nếu dùng token ngắn hạn, cần cơ chế refresh được hỗ trợ. Một Secret chứa token đã hết hạn sẽ gây lỗi ở lượt pull kế tiếp dù container đang chạy vẫn hoạt động.

### 12.3. Registry access không đảm bảo image an toàn

Ngoài authentication, cần:
- Chỉ cho phép registry/repository nguồn đã phê duyệt qua chính sách triển khai.
- Scan CVE, dependency, secrets và SBOM trong CI.
- Dùng image signing và admission verification khi có công cụ tương thích.
- Pin digest để chống thay đổi tag ngoài ý định.
- Tách quyền CI push với node pull; bảo vệ tài khoản tạo/publish artifact.
- Không mặc định một private image là an toàn chỉ vì không public.

## 13. Kiến trúc thực hành: ACK kéo image ACR qua đường riêng

Xét một đội phát triển có ứng dụng Java Spring Boot đóng gói container. CI/CD build image và push lên ACR; ACK node pool triển khai nhiều replica ở hai Availability Zone. Yêu cầu:

- Image lưu trong một ACR private repository được phê duyệt.
- Node chỉ được **pull**, không có quyền push/delete.
- Đường từ node tới ACR dùng **private/VPC connectivity** khi có hỗ trợ.
- Pod application không cần public IP để khởi chạy.
- Image mới phải kéo thành công cả khi node pool scale-out hoặc node cũ bị thay.
- Có thể giải thích và khắc phục lỗi ImagePullBackOff, token hết hạn và private DNS.
- Chi phí mạng/registry và vận hành credential được kiểm soát.

### 13.1. Sơ đồ thành phần

~~~mermaid
flowchart TD
    DEV["Developer / Git repo"] --> CI["CI/CD build, test, scan"]
    CI --> PUSH["Push identity được phân quyền"]
    PUSH --> ACR["ACR private repository"]
    subgraph VPC["VPC Alibaba Cloud"]
      subgraph ACK["ACK cluster với ECS node pool"]
        NODE1["Node AZ-A: kubelet + containerd"]
        NODE2["Node AZ-B: kubelet + containerd"]
        PODS["Pods application"]
        NODE1 --> PODS
        NODE2 --> PODS
      end
      DNS["DNS resolver + Route + Security controls"]
      NODE1 --> DNS
      NODE2 --> DNS
    end
    DNS --> LINK["Private endpoint / VPC connection được hỗ trợ"]
    LINK --> ACR
    RAM["RAM / ACR pull permissions"] -. "Cấp quyền đọc" .-> LINK
    KS["Kubernetes imagePullSecrets hoặc integration"] -. "Credentials cho kubelet" .-> NODE1
    KS -. "Credentials cho kubelet" .-> NODE2
~~~

Sơ đồ biểu diễn **hai điều kiện cùng tồn tại**: mạng và quyền. Việc ACR và ACK cùng tài khoản không tự chứng minh đã có đường VPC phù hợp; việc một Pod được Kubernetes RBAC tạo thành công không nói gì về quyền repository.

### 13.2. Ma trận quyết định về loại registry

| Yêu cầu | Phương án cần kiểm tra | Rủi ro hoặc điều kiện |
| --- | --- | --- |
| ACR Personal, cùng region và account | Endpoint nội bộ/VPC nếu dịch vụ cung cấp | Domain và phạm vi dùng thay đổi theo region |
| ACR Enterprise, cùng VPC | Instance VPC access/connection theo ACR EE | Phải bật và kiểm tra đúng instance/VPC |
| ACK và ACR khác VPC | Kết nối được dịch vụ hỗ trợ, có thể liên mạng qua cơ chế hợp lệ | Không bảo đảm endpoint ACR chấp nhận mọi VPC được route tới |
| ACK và ACR khác account | Cross-account repository authorization + network | Trust policy, quota, DNS, quyền thu hồi |
| ACK và ACR khác region | Replication, image distribution hoặc phương án được hỗ trợ | Latency, egress và giới hạn private access |
| Registry self-hosted trong VPC | Private DNS/TLS/SG và pull Secret tương thích | CA, reverse proxy, registry storage backend |
| Image public từ Internet | Public endpoint hoặc cache/mirror phù hợp | NAT/egress và supply-chain risk |

**Quy tắc thực hành:** Không chọn địa chỉ private dựa vào suy đoán. Lấy endpoint từ ACR, kiểm thử thực từ ECS worker node và ghi bằng chứng vào tài liệu triển khai.

## 14. Thiết lập registry và pipeline phát hành image

### 14.1. Chuẩn bị repository

Người quản trị ACR thực hiện theo Console/API phù hợp:

1. Xác định ACR instance/edition, region và repository owner.
2. Tạo namespace/repository **private** nếu chưa tồn tại.
3. Cấu hình quyền pull của principal dùng bởi ACK.
4. Cấp riêng quyền push cho CI/CD identity.
5. Tạo/kiểm tra đường private/VPC access và image pull address chính thức.
6. Bật cơ chế audit, scan, lifecycle/retention theo chính sách.
7. Kiểm tra quota image size/layers, tốc độ pull, storage và billing.

Ví dụ naming policy:

~~~text
Repository:        learning/api
Tag theo release:  v1.4.2
Source commit:     2bca... (ví dụ rút gọn)
Image manifest:    sha256:<real-digest>
Registry pull:     <private-pull-address-from-ACR>/learning/api:v1.4.2
~~~

Tên repository và tag phải được xác nhận ở registry thật. Digest do registry trả sau build/push; không tự sinh một chuỗi SHA-256 giả rồi dùng để deploy.

### 14.2. Quản lý build, push và pull riêng

Một pipeline minh họa:

~~~mermaid
flowchart LR
    SRC["Source"] --> BUILD["Build image cho đúng CPU arch"]
    BUILD --> TEST["Test + scan + SBOM"]
    TEST --> SIGN["Sign/publish metadata khi có chính sách"]
    SIGN --> PUSH["CI push vào ACR"]
    PUSH --> DIGEST["Ghi nhận digest"]
    DIGEST --> DEPLOY["Update Deployment tới digest"]
    DEPLOY --> PULL["ACK node chỉ pull"]
~~~

CI có thể sử dụng public, private hoặc VPC endpoint theo topology và quyền của pipeline. **Không tự giả định CI và ACK bắt buộc dùng cùng hostname**, nhưng phải bảo đảm địa chỉ push và địa chỉ pull trỏ tới đúng repository/content theo cấu hình ACR hỗ trợ.

### 14.3. Kiểm tra immutable deployment

Với production nhạy bảo mật:
- Ghi digest đã phát hành.
- Pin Deployment theo digest thay vì dùng tag latest.
- Đảm bảo image platform tương thích node labels.
- Thiết lập policy để chặn registry không được phê duyệt.
- Nếu dùng image signing/admission, xác minh chữ ký trước khi Pod được đưa vào workload.
- Có khả năng rollback về digest đã kiểm thử trước đó.

Khi image được thay thế tại tag mutable nhưng Pod đang chạy vẫn là digest cũ, đây là vấn đề release governance, không nhất thiết là lỗi kubelet.

## 15. Bài thực hành A: cấu hình quyền pull cho namespace

**Điều kiện:** Có ACK sandbox với ECS node pool, một registry/repository private test và quyền tạo Kubernetes resources trong namespace thực hành. Không sửa credential hoặc registry production để học.

### 15.1. Lập kế hoạch quyền

| Đối tượng | Quyền cần có | Bằng chứng |
| --- | --- | --- |
| CI identity | Push image test | Build/push trả về digest |
| ACK pull identity | Pull image test, không push | Pod mới chạy, token không có write |
| DevOps operator | Tạo Deployment/Secret/SA trong namespace | kubectl apply hợp lệ |
| Application runtime | Không cần quyền ACR | Chạy ứng dụng với RAM role riêng nếu cần |
| Registry owner | Quản trị instance/repo | Review policy và log truy cập |

Nếu ACK–ACR integration tương thích và đã được cấp quyền, có thể thực hành **không cần Secret thủ công**. Khi đó tài liệu kết quả phải ghi rõ credential provider, RAM role và bằng chứng hỗ trợ. Không tạo pull token phụ chỉ để có một Secret nếu hệ thống đã có cơ chế ngắn hạn chuẩn.

### 15.2. Trường hợp dùng imagePullSecret

Một phiên sandbox thông thường:

~~~bash
kubectl create namespace ack-pull-lab

# Tạo Secret bằng luồng credential đã được tổ chức chấp thuận.
# Không dùng password admin hoặc commit token vào source control.
kubectl -n ack-pull-lab get secret acr-pull

# Sau khi Secret được provision, áp dụng ServiceAccount/Deployment đã
# thay mọi placeholder bằng tên image thật.
kubectl -n ack-pull-lab get serviceaccount
kubectl -n ack-pull-lab get deployment
kubectl -n ack-pull-lab get pods -o wide
~~~

Lệnh get Secret có thể báo NotFound trước khi bạn provision. Điều này là bình thường. Không xuất giá trị dockerconfigjson vào console hoặc log để “chứng minh” credential đúng.

### 15.3. Manifest Deployment đầy đủ hơn

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-api
  namespace: ack-pull-lab
  labels:
    app: spring-api
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: spring-api
  template:
    metadata:
      labels:
        app: spring-api
    spec:
      serviceAccountName: application-puller
      containers:
        - name: spring-api
          image: registry-vpc.<region>.aliyuncs.com/learning/spring-api:v1.0.0
          imagePullPolicy: Always
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

**Đây là mẫu giảng dạy.** Phải thay image bằng repository thật, xác nhận ứng dụng có endpoint readiness tương ứng và sizing CPU/RAM phù hợp. Kubernetes có thể cần thêm node selectors/affinity, securityContext và cấu hình volume/network tùy môi trường.

### 15.4. Quan sát kết quả pull

~~~bash
kubectl -n ack-pull-lab get pods -o wide
kubectl -n ack-pull-lab describe deployment spring-api
kubectl -n ack-pull-lab get events --sort-by=.metadata.creationTimestamp

# Khi đã có Pod name thật
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n ack-pull-lab describe pod "$POD_NAME"

# Với Deployment thật, quan sát rollout
kubectl -n ack-pull-lab rollout status deployment/spring-api --timeout=180s
~~~

**Chỉ số cần thu:** node nơi Pod được đặt, image reference, trạng thái Pending/Pulling/Pulled/Created/Started, thời gian chờ, event message, backend readiness, restart count.

Nếu Pod đã pull thành công nhưng readiness probe thất bại, đó là **lỗi ứng dụng hoặc probe**, không phải lỗi image pull. Cần phân biệt:
- **ImagePullBackOff**: image chưa lấy được.
- **CreateContainerConfigError**: có thể thiếu Secret/ConfigMap khác, không phải registry auth.
- **CrashLoopBackOff**: image có thể đã tải xong nhưng container chạy lỗi.
- **Running nhưng NotReady**: readiness app/port/dependency sai.

### 15.5. Kiểm tra trên node chưa cache image

Nếu có quyền sandbox:
1. Build/push một **tag/digest test mới** để có image chưa cache.
2. Dùng Deployment hoặc Pod test với image đó.
3. Nếu node pool có nhiều AZ/node, kiểm tra nơi scheduling thực tế và request pull.
4. Ghi Events chứng minh image được pull, không chỉ được dùng từ cache.
5. Lặp lại sau khi rotate pull token hoặc thay đổi ACR VPC connection.

Không xóa image cache hoặc terminate node production để ép kiểm thử.

## 16. Bài thực hành B: xác minh private network từ worker node

**Điều kiện:** Người thực hành có quyền chẩn đoán trong sandbox theo quy trình vận hành. Nếu không có quyền truy cập node, cần sử dụng telemetry/diagnostic tool chính thức của ACK và hợp tác với platform team. Không tạo Pod đặc quyền chỉ để né hạn chế quản trị mà không được phê duyệt.

### 16.1. Lấy thông tin cần thiết trước khi chạy lệnh

- Worker node ID, VPC ID, vSwitch ID và region/AZ.
- Registry instance ID, edition, private endpoint được Console cấp.
- DNS resolver và private domain liên quan.
- Security Group/NACL/route của node.
- Có proxy, outbound firewall hoặc NAT nào trên worker node không?
- Phạm vi endpoint cần truy cập để tải image layers.

### 16.2. Phép thử DNS/TCP/TLS chỉ đọc thông tin

Trên **ECS worker node sandbox** hoặc môi trường chẩn đoán có cùng đường mạng:

~~~bash
# Thay REGISTRY_HOST bằng đúng private pull hostname ACR cung cấp
REGISTRY_HOST="registry-vpc.<region>.aliyuncs.com"

# Kiểm tra DNS host
getent hosts "$REGISTRY_HOST"
nslookup "$REGISTRY_HOST"

# Thử TCP/443 và TLS, không gửi credential
# 401 từ /v2/ có thể là phản hồi bình thường của registry private
curl -sS --connect-timeout 5 \
  -o /dev/null -w 'HTTP %{http_code}\n' \
  "https://$REGISTRY_HOST/v2/"
~~~

**Quan trọng:** Các lệnh trên không chứng minh quyền pull thành công. 401 có thể cho biết registry yêu cầu authentication, còn 200/3xx/4xx khác phải được đối chiếu header/API của registry. Nếu nhận timeout/x509/DNS error, sửa đúng lớp trước khi thử token.

Đừng bỏ certificate verification bằng cờ insecure trên production. Với chứng chỉ nội bộ, sử dụng CA trust config được container runtime/ACK hỗ trợ.

### 16.3. Kiểm tra lớp mạng theo thứ tự

1. **DNS:** resolve hostname đúng địa chỉ, không lẫn public và private domain.
2. **Route:** có đường tới IP/prefix trả về, không qua đường bị cấm.
3. **SG egress:** TCP/443 được phép tới endpoint phù hợp.
4. **NACL/firewall:** cả request và response; NACL có thể stateless nên phải xem ephemeral return ports.
5. **TLS:** SNI, CA, certificate chain và proxy handling.
6. **Auth:** Secret/token/RAM/ACR identity.
7. **Manifest/layers:** full image pull thành công, không chỉ request /v2/.
8. **App:** start và readiness sau khi image đã Pulled.

Với môi trường dùng network egress proxy hoặc network security appliance, cần xác minh node/containerd thực sự sử dụng proxy config nào. Curl trên node có thể khác cấu hình của containerd; vì vậy **Pod Events và runtime logs vẫn là bằng chứng quan trọng**.

### 16.4. Tình huống DNS split-horizon

Một domain có thể phân giải địa chỉ khác nhau theo nơi truy vấn. Nếu terminal trên laptop thấy public IP nhưng node ACK nhận private IP, điều đó không tự là lỗi; cần kiểm tra **đúng resolver từ nơi runtime pull**.

Ngược lại, nếu node của ACK nằm VPC đã được liên kết private registry nhưng vẫn resolve public IP, có thể dùng nhầm hostname, resolver override hoặc endpoint configuration chưa áp dụng. Không dùng tệp hosts sửa tay trên một worker node rồi coi là giải pháp bền vững: node pool mới sẽ không có thay đổi đó.

## 17. Bài thực hành C: kiểm thử lỗi có chủ đích

**Chỉ trên namespace/registry sandbox**, không sửa ACL/SG shared production. Có thể mô phỏng lỗi quyền bằng một Secret test không hợp lệ hoặc dùng image reference không tồn tại; nếu cần test lỗi mạng, chỉ thao tác trong một VPC/node pool chuyên dụng và có rollback.

| Bài thử | Cách tạo tình huống an toàn | Kỳ vọng / điều cần học |
| --- | --- | --- |
| Thiếu Secret | Pod test tham chiếu Secret không tồn tại | Event FailedToRetrieveImagePullSecret hoặc lỗi auth |
| Credential sai | Secret dành riêng sandbox chứa giá trị test không hợp lệ | Pull unauthorized/denied |
| Tag không tồn tại | Tham chiếu một tag giả trong repo test | Manifest unknown/not found |
| Architecture sai | Image chỉ amd64 trên node arm64 test | No matching manifest |
| Token hết hạn | Dùng credential test đã được thu hồi có kiểm soát | Pull mới thất bại; Pod đã chạy có thể vẫn chạy |
| Private endpoint chưa kết nối | Mô phỏng trên VPC sandbox không được cho phép | Timeout hoặc DNS/route lỗi |
| Trusted CA không đúng | Registry test dùng CA thiếu trong trust store | x509 unknown authority |
| Node mới chưa cache | Dùng digest mới và node sandbox phù hợp | Bắt buộc kiểm chứng pull thật |
| Registry unavailable | Dùng mock/test service hoặc tình huống gián đoạn mô phỏng | Kiểm tra backoff và SLO rollout |

Khi kiểm tra network failure, **không chỉnh firewall/route của cụm shared** làm ảnh hưởng workload khác. Ghi rõ trước/sau trạng thái và người phê duyệt.

### 17.1. Bảng ghi kết quả

| Test ID | Pod/node | Image ref | DNS/TLS | Auth | Manifest/layers | Sự kiện và kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | ... | ... | ... | ... | ... | ... |
| T2 | ... | ... | ... | ... | ... | ... |
| T3 | ... | ... | ... | ... | ... | ... |
| T4 | ... | ... | ... | ... | ... | ... |

Không điền giá trị giả như kết quả đo. Kết luận phải phân biệt sự kiện **Pulled** và việc container **Ready**.

## 18. Troubleshooting ImagePullBackOff theo thông báo

Khi gặp **ErrImagePull** hoặc **ImagePullBackOff**, đọc Events trước:

~~~bash
kubectl -n ack-pull-lab get pods -o wide
POD_NAME="REPLACE_WITH_ACTUAL_POD_NAME"
kubectl -n ack-pull-lab describe pod "$POD_NAME"
kubectl -n ack-pull-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n ack-pull-lab get serviceaccount application-puller
kubectl -n ack-pull-lab get secret acr-pull
~~~

### 18.1. Bảng lỗi và cách khoanh vùng

| Thông báo/triệu chứng | Nguyên nhân hay gặp | Bước cần thực hiện |
| --- | --- | --- |
| **ErrImagePull** | Lỗi tổng quát khi thử pull | Đọc dòng nguyên nhân trong Events/runtime |
| **ImagePullBackOff** | Kubelet đã thử pull và lùi thời gian thử lại | Xem lỗi gốc trước khi backoff |
| **FailedToRetrieveImagePullSecret** | Secret sai tên/namespace hoặc không đọc được | Kiểm tra namespace, ServiceAccount, Secret |
| **unauthorized / 401** | Credential thiếu/sai/hết hạn | Xác minh registry host, token, pull scope |
| **denied / 403** | Policy hoặc repo permission | Kiểm tra RAM/ACR rights và namespace |
| **manifest unknown** | Tag/digest không tồn tại | Kiểm tra CI push và image reference |
| **repository not found** | Sai path hoặc registry ẩn repo private | Xác minh repo và quyền cùng lúc |
| **no matching manifest** | Image không có platform tương ứng | Xem node arch và manifest list |
| **no such host** | DNS không phân giải endpoint | Kiểm tra host, DNS, private registry domain |
| **i/o timeout** | Route/SG/NACL/proxy/endpoint | Test từ node, xem network policy và logs |
| **connection refused** | Địa chỉ có thể tới nhưng cổng không phục vụ | Kiểm tra port/endpoint/proxy |
| **x509 unknown authority** | CA trust store không phù hợp | Sửa trust config theo runtime/ACK |
| **certificate hostname mismatch** | DNS/URL/SNI sai | Dùng đúng registry endpoint và cert |
| **TLS handshake timeout** | Kết nối bị chậm/chặn hoặc proxy/TLS lỗi | Xem route, firewall, proxy, latency |
| **TooManyRequests/throttling** | Vượt giới hạn registry | Backoff, cache/replication, quota |
| **Layer download failed** | Blob endpoint, storage/network hoặc token | Đọc host đích, policy, retry |
| **NotReady sau Pulled** | Ứng dụng/health probe bị lỗi | Không quy cho image pull |
| **CrashLoopBackOff** | Container chạy rồi chết | Kiểm tra logs ứng dụng, cấu hình và dependency |

### 18.2. Quy trình phân loại

~~~mermaid
flowchart TD
    A["Pod Pending, ErrImagePull/ImagePullBackOff"] --> B["Describe Pod, đọc Events"]
    B --> C{"Đúng image path/tag/digest và platform?"}
    C -->|Không| D["Sửa CI publish/image reference"]
    C -->|Có| E{"Pull Secret/provider hợp lệ?"}
    E -->|Không| F["Secret namespace, ServiceAccount, token, ACR rights"]
    E -->|Có| G{"Node resolve DNS và TCP/TLS được?"}
    G -->|Không| H["VPC endpoint, DNS, route, SG/NACL, CA"]
    G -->|Có| I{"Manifest/layers có tải hoàn chỉnh?"}
    I -->|Không| J["Blob endpoints, token, quota, retry"]
    I -->|Có| K["Đọc lỗi runtime / kiểm tra workload khác"]
~~~

Đi từ thông báo gốc, không chỉnh nhiều biến cùng lúc. Nếu đồng thời thay IAM, DNS, Security Group và image tag, rất khó xác định nguyên nhân thật.

### 18.3. Pod chạy ở node A nhưng lỗi ở node B

Có thể do:

- Image đã được cache ở node A nhưng node B chưa có.
- Node B thuộc vSwitch/SG/route khác.
- Node B không có đúng runtime credential provider/trust store.
- DNS resolver hoặc proxy config của node B khác.
- Node B chạy architecture khác, image không có manifest phù hợp.
- Node pool mới chưa được cấu hình ACR private access đúng cách.

Kiểm tra **node-specific differences**, không kết luận registry có vấn đề toàn region chỉ từ một Pod lỗi.

## 19. Cross-VPC, cross-region và nhiều ACR instances

### 19.1. Cross-VPC

Có thể có ACK node VPC-A và ACR endpoint được mở cho VPC-B. Một route từ VPC-A sang VPC-B **không đảm bảo** ACR chấp nhận VPC-A: private endpoint có thể có phạm vi truy cập, DNS hoặc attachment rules riêng.

Thiết kế:

1. Xác minh ACR edition có hỗ trợ kết nối từ VPC-A trực tiếp hay không.
2. Nếu có, tạo kết nối/private access đúng theo tài liệu.
3. Kiểm tra DNS trả IP phù hợp node VPC-A.
4. Kiểm tra Security Group/NACL/route và pull bằng node chưa cache.
5. Ghi ràng buộc về HA, quota và billing.

### 19.2. Cross-region

Kéo image từ region xa có thể tăng latency và chi phí mạng, nhất là khi node pool autoscale tạo nhiều node đồng thời. Đường private/VPC endpoint có thể không hoạt động xuyên region theo cách bạn giả định.

Các lựa chọn để đánh giá:
- **Replication/distribution** image tới ACR ở region đích khi edition hỗ trợ.
- Repository mirror/cache hoặc phương án phát hành artifact theo từng region.
- CIDR/DNS/route được thiết kế theo phương thức kết nối liên vùng được Alibaba Cloud chính thức hỗ trợ.
- Tag/digest nhất quán giữa các bản sao, có kiểm tra sau replication.
- Chính sách residency, encryption và compliance.

Nếu dùng replication, đừng chỉ sao chép tên tag; xác minh **digest** và image architecture của bản sao, rồi kiểm thử pull tại region nhận.

### 19.3. Cross-account

ACK account A và ACR account B cần một hợp đồng quản trị:

| Câu hỏi | Quyết định cần có |
| --- | --- |
| Ai sở hữu repository? | Account/team chịu trách nhiệm scan, retention, patch |
| Ai cấp pull permission? | ACR/RAM owner với scope nhỏ nhất |
| Ai tạo private access? | Network/ACR owner kiểm soát VPC connection |
| Ai rotate credential? | Platform/Security owner |
| Ai chịu phí transfer/replication? | FinOps owner |
| Ai xác minh sự cố image pull? | Runbook giữa cả hai teams |
| Có rollback không? | Digest cũ còn tồn tại, credential còn hiệu lực |

Không sử dụng một token quyền admin của account B đưa vào mọi cụm của account A.

## 20. Tối ưu hiệu năng và chi phí pull image

### 20.1. Những nguồn gây chậm

- Image nhiều GiB, nhiều layers hoặc các layer thay đổi quá thường xuyên.
- Registry ở region xa, mạng qua Internet/NAT hoặc băng thông node thấp.
- Nhiều node scale cùng lúc và đồng loạt pull một image.
- Thời gian auth/TLS handshakes, DNS resolution hoặc registry request throttling.
- Disk image cache trên node thiếu chỗ, runtime phải liên tục dọn image.
- Runtime download layers nhanh nhưng giải nén image chậm do disk I/O/CPU.
- Pod bị delay do readiness/application init dù image đã Pulled.

### 20.2. Các chiến lược cải thiện

| Cách | Lợi ích có thể đạt | Rủi ro/cân nhắc |
| --- | --- | --- |
| Multi-stage build, giảm image size | Giảm bytes tải, scan nhanh hơn | Không loại nhầm runtime dependency |
| Stable base layers | Cache hữu ích giữa các releases | Cần vá base image theo chu kỳ |
| Same-region ACR/private pull | Giảm độ trễ và phụ thuộc public egress | Cần VPC connection đúng |
| Image replication theo region | Giảm cross-region pull | Chi phí storage, đồng bộ và quyền |
| Giới hạn rollout surge | Tránh hàng trăm pull đồng thời | Rollout có thể lâu hơn |
| Node pool warm capacity | Image/ready nodes có thể sẵn trước peak | Tốn tiền capacity rảnh |
| Controlled pre-pull | Tránh pull ngay lúc scale nếu được quản trị | Phải bảo vệ credentials và cache |
| Pull credential provider | Giảm quản trị token tĩnh | Phụ thuộc hỗ trợ sản phẩm |
| Theo dõi cache/disk pressure | Tránh garbage collection bất ngờ | Cần metrics và quota rõ |

Pre-pulling phải được thực hiện theo cơ chế được phép trong cluster; không chạy daemon có đặc quyền rộng để tự pull từ registry bất kỳ.

### 20.3. Chi phí cần dự toán

Một bài toán có các thành phần:

~~~text
Total cost có thể gồm:
  ACR instance/edition/storage/traffic hoặc request fee theo mô hình giá
  + ECS node-hours để kéo, giải nén và chạy container
  + Internet egress/NAT/cross-region transfer nếu có
  + Image replication/cache/registry mirror nếu dùng
  + Logs/monitoring/scan/security tools
~~~

Đơn giá phụ thuộc ACR edition/region và giá Alibaba Cloud tại thời điểm mua. **Không tuyên bố private pull luôn miễn phí** hay mọi dịch vụ pull qua VPC đều không phát sinh bất kỳ phí mạng/storage nào. Đối chiếu bảng giá thực tế và hóa đơn.

### 20.4. Đo thời gian và tỉ lệ thất bại

Đặt dashboard:

- Tỷ lệ Pod ImagePullBackOff/ErrImagePull theo namespace/node pool.
- Thời gian từ Scheduled đến Pulled/Created/Ready.
- Thời gian kéo image p50/p95/p99 và bytes tải nếu có telemetry.
- Registry 4xx/5xx/rate limits và các lỗi network/TLS.
- Số node mới cùng pull trong đợt autoscale.
- Registry credential expiry/rotation failures.
- Node disk pressure và image garbage collection.
- Chi phí transfer, registry storage, Internet/NAT và replication.

**Thời gian container Ready** gồm nhiều công đoạn, không đồng nhất với image pull duration. Một image tải nhanh nhưng Spring Boot khởi động 120 giây vẫn có thể làm rollout chậm.

## 21. Vận hành khi node pool autoscale, upgrade hoặc thay node

Một kiến trúc pull image có thể thành công hôm nay và lỗi sau khi node pool thay thế vì cache hoặc config thủ công biến mất.

### 21.1. Những điều phải bảo đảm với node mới

1. Node image/OS có runtime và CA trust đúng.
2. Worker SG, vSwitch, route và DNS đúng.
3. Credential integration hoặc Secret references vẫn còn hợp lệ.
4. Image platform phù hợp CPU architecture.
5. Registry/ACR private access bao gồm node pool mới.
6. Pod được scheduling và kubelet có thể pull khi image chưa cache.
7. Node disk có đủ dung lượng cho layers và workload.
8. Alerts phát hiện số lượng image pull failures tăng ngay sau nâng cấp.

### 21.2. Không sửa tay một node rồi coi là hoàn thành

Ví dụ cài thêm CA bằng tay trên node A có thể chữa lỗi tạm thời, nhưng node B/worker mới không có trust store đó. Cấu hình nên được quản lý bằng node image, cluster-supported runtime config, automation và runbook có kiểm thử, không dựa vào mutation thủ công không lặp lại.

### 21.3. High availability không chỉ là replicas

Một Deployment **replicas=3** có thể đang chạy đủ ba Pod trên các node đã cache image. Nếu AZ hỏng và node mới không thể pull image, số replica mong muốn không được phục hồi.

Vì vậy cần smoke test từ image chưa cache và quan sát rollout trong môi trường có thay node/scale-out. Phân phối nhiều AZ vẫn cần ACR/connectivity đủ ổn định và kiểm tra quota, DNS, registry auth ở mọi node pool liên quan.

### 21.4. Runbook khi ACR unavailable

- Không đổi image tags hoặc tạo rollout mới không cần thiết khi registry đang lỗi.
- Các Pod hiện có có thể tiếp tục chạy, nhưng node mới/restart có thể cần pull.
- Giữ digest bản đã được phê duyệt và kênh mirror/replication hợp lệ nếu có.
- Theo dõi node replacement và autoscaling để tránh tạo hàng loạt Pod không chạy.
- Khi dịch vụ phục hồi, kiểm tra pull trên node mới và rollout có kiểm soát.
- Không cấp quyền public rộng chỉ vì muốn khắc phục nhanh.

## 22. Bài tập tình huống và đáp án định hướng

### 22.1. Bài A — Secret đã tạo nhưng Pod vẫn 401

Một Secret acr-pull trong namespace team-a chứa auth cho **registry-public.example**, trong khi Deployment tham chiếu image qua **registry-private.example**.

**Gợi ý:** Xác minh registry domain thực từ PodSpec và key auths trong dockerconfigjson; dùng credential đúng endpoint theo cơ chế registry hỗ trợ. Không giả định hai hostname tự chia sẻ auth.

### 22.2. Bài B — Pod cũ chạy tốt, node mới thất bại

Đội vận hành thay ECS node pool. Những Pod có image cached từ trước vẫn Running; những Pod mới báo ImagePullBackOff.

**Gợi ý:** Kiểm tra cache masking, quyền/token còn hiệu lực, private endpoint/node SG/DNS/route mới, trust store và CPU architecture; thử image chưa cache trên node mới.

### 22.3. Bài C — Lỗi 403 sau khi mở VPC access

Node có thể curl tới /v2/ và TLS hợp lệ. Nhưng pull repository private vẫn bị denied.

**Gợi ý:** Network có vẻ hoạt động ở lớp registry; xem credential, RAM/ACR repository authorization, token expiry và chính xác repo path. Mở thêm route không chữa được 403 do quyền.

### 22.4. Bài D — CI push thành công, ACK không pull được

CI dùng một ACR endpoint và đẩy image v2.1.0. ACK dùng private domain chưa được cấu hình để truy cập repository tương ứng.

**Gợi ý:** Xác minh endpoint pull từ Console, instance/repository, VPC connection, image reference và digest đã publish; không tự thay hostname bằng thao tác chuỗi.

### 22.5. Bài E — Private registry trả x509 unknown authority

Registry self-hosted được bảo vệ bằng TLS với CA nội bộ. Pod image pull lỗi x509 dù terminal trên laptop đã tin CA.

**Gợi ý:** Trust store cần đúng trên **node/container runtime** được ACK dùng, không phải chỉ trên laptop hay container image chưa chạy. Cấu hình CA theo phương pháp node pool được hỗ trợ; không tắt kiểm tra TLS.

### 22.6. Bài F — ACK Arm64 kéo image x86

Một node arm64 cần image chỉ có linux/amd64, registry xác thực đúng nhưng báo no matching manifest.

**Gợi ý:** Build multi-arch image hoặc xếp workload trên node có architecture tương thích, kiểm tra manifest và label kubernetes.io/arch. Đây không phải lỗi imagePullSecret.

### 22.7. Bài G — Một người muốn sửa lỗi bằng public registry

Node không kết nối được ACR EE qua private network. Một đề xuất là bật public access toàn registry và cấp token admin.

**Gợi ý:** Không chấp nhận như giải pháp mặc định. Điều tra VPC link/DNS/SG/route, chỉ cấp pull-only credential, cân nhắc kết nối được hỗ trợ và thực hiện thay đổi qua review/rollback. Public exposure làm tăng bề mặt tấn công và có thể phát sinh phí egress.

## 23. Checklist đưa ACK image pulling vào production

- [ ] Đã xác định cluster mode, node pool, region/AZ, VPC/vSwitch.
- [ ] Đã biết ACR edition/instance và chính xác image pull domain do ACR cấp.
- [ ] Registry/repository private có quyền read/pull tách khỏi quyền push.
- [ ] Đã chọn credential integration hoặc imagePullSecret phù hợp.
- [ ] Nếu dùng Secret, đúng type dockerconfigjson, registry host và namespace.
- [ ] Deployment/Pod dùng ServiceAccount đúng; không cấp credential mặc định quá rộng.
- [ ] Credential được phân phối an toàn, không commit vào Git hoặc ghi vào CI logs.
- [ ] Có cơ chế rotation/revocation và smoke test sau khi rotate.
- [ ] Không đồng nhất RRSA/cloud app identity với kubelet pull identity.
- [ ] ACR private/VPC access được hỗ trợ và liên kết đúng mạng.
- [ ] Node DNS, route, SG/NACL, TCP/443 và TLS được xác minh.
- [ ] Đường tải manifest **và blobs/layers** đều hoạt động qua kết nối mong muốn.
- [ ] Không cần tắt TLS validation hoặc mở public bucket/registry để chạy được.
- [ ] Image platform tương thích node architecture, image ref có tag/digest đúng.
- [ ] Đã thử trên node mới hoặc image chưa cache, không chỉ nhìn Pod cũ Running.
- [ ] Đã phân loại lỗi 401/403, DNS, timeout, x509, manifest unknown và no matching manifest.
- [ ] Có quy trình phát hành image, scan, pin digest, rollback và image retention.
- [ ] Node pool upgrade/scale-out có cách tái tạo CA/trust/credential/network setup.
- [ ] Có metrics pull failures, time-to-ready, registry errors, token expiry và cost.
- [ ] Đã kiểm tra chi phí registry, image storage, replication và transfer/NAT/cross-region.
- [ ] Có owner/runbook và phương án khôi phục khi registry hoặc private endpoint gián đoạn.

## 24. Tài liệu cần xác minh khi triển khai

Do tính năng Alibaba Cloud thay đổi theo edition/region/cluster type, cần mở **tài liệu chính thức hiện hành** để đối chiếu thay vì sao chép một cấu hình từ môi trường khác. Các nhóm tài liệu cần tra gồm:

1. **Alibaba Cloud ACK – Pull images from Container Registry:** các cách tích hợp ACR/ACK, pull secrets và quyền tương ứng.
2. **Alibaba Cloud ACR – Personal Edition và Enterprise Edition:** image address, private repository permissions và giới hạn edition.
3. **ACR Enterprise Edition – Configure VPC access:** VPC connections, private domain, zone/instance access và troubleshooting.
4. **ACK – Network configuration, ECS node pools, Security Groups:** đường egress của kubelet/container runtime, DNS, private routes.
5. **Alibaba Cloud RAM – Authorization and STS:** quyền read repository, roles, trust policy và vòng đời credential.
6. **ACK – RRSA / Workload Identity:** phân biệt danh tính workload với credential ban đầu để kéo image.
7. **Kubernetes – Pull an Image from a Private Registry:** dockerconfigjson, imagePullSecrets, PodSpec và namespace.
8. **Kubernetes – Configure Service Accounts for Pods:** imagePullSecrets của ServiceAccount và admission behavior.
9. **Kubernetes – Images:** imagePullPolicy, image naming, tag/digest và multi-platform.
10. **Container runtime / TLS:** thiết lập registry CA, proxy, credential provider và logs theo runtime được ACK hỗ trợ.
11. **ACR monitoring, network and pricing:** registry quotas, image size/layers, concurrent pulls, storage và chi phí.

Các cổng tài liệu để tra:
- **ACK:** https://www.alibabacloud.com/help/en/ack/
- **ACR:** https://www.alibabacloud.com/help/en/acr/
- **Kubernetes:** https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/
- **Kubernetes images:** https://kubernetes.io/docs/concepts/containers/images/

Tên các trang con, edition, API và giá cần kiểm tra lại tại thời điểm triển khai. Đặc biệt, mọi private registry endpoint trong các ví dụ đều là **placeholder**, không phải URL đã được xác thực ở một ACR instance cụ thể.

**Kết luận:** Một Pod chỉ kéo được image private khi **kubelet/runtime có credential được registry chấp nhận** và **worker node có đường mạng hợp lệ tới registry cùng tất cả layer endpoints**. Kubernetes RBAC, RAM/ACR permissions, imagePullSecrets, ServiceAccount, DNS/VPC/SG và TLS giải quyết các lớp khác nhau; không thể thay thế lẫn nhau. Khi kết hợp pull-only credentials, endpoint riêng, image digest được kiểm soát, kiểm thử node chưa cache và quan sát lỗi rõ ràng, đội vận hành ACK có thể triển khai image ổn định, bảo mật và tiết kiệm chi phí trên Alibaba Cloud.
