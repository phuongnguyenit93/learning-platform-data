# Nguy cơ SSRF và truy cập dịch vụ metadata của cloud

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Mạng container  
> **Trọng tâm:** Ranh giới tin cậy của server-side HTTP request, credential từ cloud metadata, bảo vệ mạng container/Kubernetes, danh tính workload và kiểm chứng khả năng phòng vệ.

## 1. Mục tiêu học tập và tình huống thực tế

Sau bài học, người học có thể:

1. Giải thích **Server-Side Request Forgery (SSRF)** và vì sao URL từ bên ngoài có thể khiến tiến trình container truy cập tài nguyên chỉ có trong nội bộ.
2. Nhận diện các dịch vụ **instance metadata (IMDS)** và đường cấp credential của AWS, Azure, Google Cloud mà workload có thể tiếp cận trong một số cấu hình.
3. Phân biệt node identity, workload identity và Kubernetes ServiceAccount; đánh giá rủi ro khi IAM cấp quyền quá rộng.
4. Thiết kế phòng vệ ở nhiều lớp: URL parser, allowlist, redirect/DNS, HTTP client, proxy egress, CNI/NetworkPolicy, cloud metadata settings và IAM.
5. Giải thích tại sao Kubernetes NetworkPolicy không phải bằng chứng đầy đủ cho việc chặn mọi đường tới metadata/node/link-local.
6. Thực hành **metadata giả lập** trên localhost, kiểm tra egress policy giữa Pod lab, diễn tập điều tra và viết checklist triển khai an toàn.

**Tình huống:** Ứng dụng `invoice-preview` chạy trên Kubernetes nhận URL tài liệu do khách hàng cung cấp rồi tải nội dung về để sinh ảnh xem trước. Người dùng bên ngoài không truy cập trực tiếp mạng quản trị, nhưng tiến trình ứng dụng có thể gọi HTTP tới một số endpoint nội bộ của cloud. Nếu luồng fetch không kiểm soát đích, nó có thể bị điều khiển tới dịch vụ metadata hoặc agent cấp danh tính. Trong cấu hình không an toàn, thông tin hoặc credential nhận được có thể làm tăng rủi ro từ một lỗi xử lý URL thành sự cố cloud IAM.

**Nguyên tắc:** SSRF là lỗi tại ranh giới tin cậy của **server**. Tác động thực tế phụ thuộc vào đường mạng, quyền của danh tính mà server mang, phản hồi của endpoint và những kiểm soát giữa các lớp. Một alert outbound bất thường chưa tự chứng minh credential đã bị đánh cắp.

Bài học thuộc module bảo mật container xuyên suốt build, registry, SBOM, secrets, Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Chống SSRF đòi hỏi liên kết ứng dụng, mạng và danh tính cloud, chứ không chỉ sửa một regex.

## 2. SSRF xảy ra như thế nào?

### 2.1. Luồng dữ liệu không tin cậy

```mermaid
flowchart LR
    U["Client: cung cấp URL"] --> A["Container API / image renderer"]
    A --> B{"Giới hạn destination?"}
    B -- "Không đầy đủ" --> F["Server-side HTTP client"]
    F --> P["Internet"]
    F --> I["Internal Pod/Service/localhost"]
    F --> M["Cloud metadata / credential agent"]
    M --> C["Metadata hoặc danh tính tạm thời"]
    B -- "Có + egress enforcement" --> G["Proxy/đích đã phê duyệt"]
```

Người dùng chỉ yêu cầu chức năng bình thường: xem trước link, tải ảnh, kiểm tra webhook hoặc nhập dữ liệu. Nhưng **ứng dụng** có thể đứng trong mạng khác người dùng và có quyền truy cập rộng hơn. Nếu người dùng kiểm soát được URL tuyệt đối, redirect, DNS hoặc subresource, server có thể thực hiện request không nằm trong mục tiêu nghiệp vụ.

| Nguồn đầu vào | Đường SSRF có thể hình thành | Cách giảm bề mặt |
|---|---|---|
| URL xem trước/link unfurl | Fetcher tải nội dung từ URL tùy ý | Chỉ cho phép đối tác/origin đã duyệt hoặc fetch service riêng |
| URL ảnh/avatar | Backend lấy ảnh từ hostname do client chọn | Media store đã duyệt, không cho truy cập nội bộ |
| Test webhook/callback | Một API chủ động thử kết nối địa chỉ do người dùng cung cấp | Network allowlist, review endpoint, tách quyền |
| PDF/screenshot renderer | HTML tải thêm font/ảnh/style/script từ subresources | Sandbox, chặn nội bộ ở egress và browser network policy |
| Git/feed importer | Importer tải file, follow redirect hoặc gọi helper | Chỉ cho phép nguồn đáng tin, chặn giao thức/đích lạ |
| Proxy HTTP nội bộ | Request path/header điều khiển upstream | Gateway có danh sách route cố định, xác thực |

### 2.2. Những hậu quả không chỉ là đọc thông tin

- Truy cập UI/admin endpoint hoặc Service chỉ mở trong VPC/cluster.
- Tiết lộ thông tin định danh hạ tầng, hostname, instance configuration hoặc mạng.
- Nếu metadata/credential endpoint cung cấp thông tin xác thực, lạm dụng quyền cloud của node hoặc workload.
- Kích hoạt hành động có side effect ở service nội bộ không kiểm tra xác thực đúng cách.
- Dùng ứng dụng để dò đường mạng, tạo lượng outbound lớn hoặc làm DoS dịch vụ đích.
- Gây leak thông tin qua error, response, log hoặc callback ngay cả khi client không nhận raw response.

**SSRF không đồng nghĩa RCE** và không phải request nào tới link-local cũng trả credential. Cần điều tra chứng cứ, không phỏng đoán mức ảnh hưởng.

### 2.3. Vì sao container không tự chặn SSRF?

- Network namespace không cấm toàn bộ outbound; Docker bridge/CNI thường tạo route phục vụ ứng dụng.
- Pod DNS có thể phân giải Service nội bộ; IP của node có thể truy cập từ Pod tùy CNI.
- Kubernetes `ServiceAccount`, IAM role của cloud và network policy là các lớp độc lập.
- UID non-root, read-only filesystem, seccomp và drop capabilities giảm một số rủi ro runtime, nhưng HTTP request hợp lệ vẫn hoạt động.
- Pod chạy `hostNetwork: true` có đường truy cập khác Pod bình thường và cần đánh giá riêng.

## 3. Dịch vụ metadata cloud và danh tính gắn với môi trường

### 3.1. IMDS phục vụ điều gì?

**Instance Metadata Service (IMDS)** thường là endpoint do cloud cung cấp cho máy ảo/instance hoặc workload nhằm lấy thuộc tính môi trường. Tùy nền tảng/cấu hình, thông tin có thể gồm instance ID, network interface, region/project, role identity và credential tạm thời. Không phải mọi endpoint đều trả credential; quyền và phương thức truy cập khác nhau.

Một số dịch vụ metadata dùng địa chỉ **IPv4 link-local** `169.254.169.254`. Điều này không có nghĩa Pod chắc chắn bị chặn: cloud/node/CNI có thể thiết lập route hay cơ chế proxy đặc biệt. Ngoài ra còn có agent/token endpoint khác phục vụ workload identity.

### 3.2. So sánh nhà cung cấp

| Nền tảng | Metadata/credential path cần nhận biết | Bảo vệ và giới hạn |
|---|---|---|
| **AWS EC2** | IMDS IPv4 link-local `169.254.169.254`; tùy nền tảng có tùy chọn IPv6 | IMDSv2: token phiên, HTTP PUT bước đầu; tùy chọn yêu cầu IMDSv2, hop limit và disable endpoint |
| **AWS ECS/EKS** | Ngoài EC2 IMDS, ECS task credentials và EKS Pod Identity/IRSA có đường cấp danh tính riêng | IAM task/Pod role tối thiểu, trust policy chính xác; không suy từ IMDS EC2 sang mọi credential endpoint |
| **Azure VM** | IMDS thường dùng `169.254.169.254` | Yêu cầu header `Metadata: true`; không phải phòng vệ đủ khi SSRF tự đặt được header |
| **Google Compute Engine** | Metadata hostname/địa chỉ link-local, thường `169.254.169.254` | Header `Metadata-Flavor: Google`; rủi ro còn tùy khả năng outbound của workload |
| **GKE/AKS** | Có cơ chế metadata agent/workload identity riêng | Kiểm tra cấu hình workload identity, CNI, IAM, không chặn mù toàn bộ agent hợp lệ |

**Quan trọng:** Địa chỉ IPv6, endpoint task/Pod và phương thức xác thực là chi tiết phụ thuộc cấu hình/phiên bản cloud. Cần tham chiếu tài liệu chính thức của môi trường đang vận hành thay vì dùng một IP duy nhất để suy ra phạm vi rủi ro. Bài lab không yêu cầu gọi metadata cloud thật.

### 3.3. AWS IMDSv2 không phải thuốc chữa SSRF tuyệt đối

IMDSv2 yêu cầu một bước nhận **session token** bằng HTTP PUT và sử dụng token đó trong các request metadata sau. Yêu cầu method/header riêng làm giảm rủi ro từ nhiều kiểu SSRF chỉ gửi được GET hoặc proxy bị cấu hình hở. Tuy nhiên:

1. IMDSv2 không bảo đảm chống mọi lỗi SSRF nếu ứng dụng điều khiển được method, header hoặc luồng kết nối đủ rộng.
2. Với EC2 được hỗ trợ, cấu hình `HttpTokens=required` giúp tránh fallback IMDSv1 khi đã chuyển đổi.
3. `HttpPutResponseHopLimit` giới hạn phạm vi hop cho phản hồi token; cấu hình container có thể cần hop limit khác host-native. Hãy chọn **giá trị tối thiểu thực sự tương thích** sau khi test agent/workload, không áp mù một số cho mọi cluster.
4. Nếu node không cần metadata, cân nhắc tắt IMDS endpoint sau khi kiểm tra bootstrap, autoscaling, CNI và agents.
5. Endpoint credential riêng cho ECS task/EKS Pod Identity không tự được bảo vệ hoàn toàn chỉ bởi tùy chọn của EC2 IMDS.

### 3.4. Header metadata của Azure và GCP

Azure IMDS sử dụng header `Metadata: true` cho request phù hợp. GCP metadata service yêu cầu header chỉ dấu như `Metadata-Flavor: Google`. Đây là lớp hạn chế giao thức hữu ích, nhưng nếu SSRF có khả năng thêm custom header, không thể coi chúng như firewall.

**Bài học:** không dùng “có header bắt buộc” làm lý do bỏ allowlist destination, ngăn egress, chia nhỏ IAM quyền hoặc audit.

## 4. Node role, workload identity và Kubernetes ServiceAccount

### 4.1. Không trộn ba loại danh tính

| Danh tính | Gắn với đâu? | Nếu quyền quá rộng |
|---|---|---|
| **Node/instance cloud role** | Máy ảo hoặc node chạy container | Một Pod có đường tới dịch vụ cấp credential node có thể tạo rủi ro vượt quyền ứng dụng |
| **Workload cloud identity** | IAM role/service identity gắn Pod/task bằng cơ chế cloud | Ứng dụng bị kiểm soát vẫn có thể lạm dụng quyền cloud của chính nó |
| **Kubernetes ServiceAccount token** | Kubernetes API, RBAC | Đọc token có thể dẫn đến quyền Kubernetes API của ServiceAccount |

`automountServiceAccountToken: false` là kiểm soát hữu ích nếu workload không cần gọi Kubernetes API, nhưng **không trực tiếp tắt cloud metadata**. Workload identity giúp tách quyền cloud khỏi node, nhưng không có nghĩa ứng dụng miễn nhiễm SSRF hoặc IAM bị vô hiệu.

### 4.2. Cơ chế định danh nên xem xét

- AWS ECS: cấp **task role** theo từng workload.
- AWS EKS: **IAM Roles for Service Accounts (IRSA)** hoặc **EKS Pod Identity**; trust policy ràng buộc đúng namespace/ServiceAccount/project.
- GKE: **Workload Identity Federation for GKE**; rà GKE metadata server và IAM bindings.
- AKS: **Microsoft Entra Workload ID** với federated credential khớp ServiceAccount.
- Nền tảng khác: identity riêng, session ngắn, quyền theo resource/action tối thiểu, tách hệ thống node khỏi workload nghiệp vụ.

**Không tuyên bố workload identity ngăn mọi credential theft.** Nếu ứng dụng bị điều khiển/chiếm quyền, attacker có thể dùng quyền IAM hợp lệ của ứng dụng, ngay cả khi node role đã được bảo vệ tốt. Cần giảm phạm vi role, log API calls và thiết kế lối truy cập đúng nghiệp vụ.

### 4.3. Ví dụ phân quyền cloud tối thiểu

Ứng dụng thumbnail chỉ cần **đọc** object trong bucket đầu vào và **ghi** vào một prefix của bucket kết quả. Role workload không nên có quyền quản trị IAM, truy xuất mọi secret hoặc đọc toàn bộ object storage account.

| Hành động | Quyết định |
|---|---|
| Đọc object ở input prefix được duyệt | Cho phép |
| Ghi object ở output prefix được duyệt | Cho phép |
| Liệt kê mọi bucket, đọc bucket khách hàng khác | Từ chối |
| Thay IAM role/policy, quản trị mạng, xóa audit log | Từ chối |
| Đọc secrets toàn tài khoản | Từ chối trừ khi có nhu cầu riêng được duyệt |

Cấp quyền hẹp làm giảm **blast radius** ngay cả khi một request trái phép tới metadata/credential agent thành công.

## 5. Những kỹ thuật bypass cần phòng vệ (ở mức nguyên lý)

### 5.1. Kiểm tra hostname bằng chuỗi dễ sai

Nếu ứng dụng chỉ so chuỗi hostname hoặc prefix URL, có thể bỏ sót những khác biệt về parser/canonicalization, địa chỉ IPv4/IPv6, alias DNS, userinfo, cách encode và redirect. Cần **parse URL bằng thư viện chuẩn**, resolve tất cả bản ghi và enforce tại **kết nối thực**, không dựa hoàn toàn vào chuỗi input.

### 5.2. Redirect, DNS rebinding và time-of-check/time-of-use

| Tình huống | Lỗi thiết kế | Kiểm soát |
|---|---|---|
| Redirect sang origin khác | Chỉ validate URL ban đầu | Tắt redirect, hoặc validate/enforce ở **mọi hop** |
| DNS trả nhiều IP | Chỉ kiểm tra bản ghi A đầu tiên | Kiểm tra A/AAAA, mọi IP có thể được chọn |
| DNS rebinding | Kiểm tra IP lúc A, HTTP client resolve lại lúc B | Connector pin verified IP cho connection; proxy/firewall egress |
| IPv6/V4-mapped | Chỉ chặn literal IPv4 private | Canonicalization bằng thư viện IP, kiểm tra IPv6 và mapped |
| Header forwarding | Chuyển Authorization/Cookie sang đích lạ | Xóa header bí mật, origin-bound credentials |
| Protocol confusion | HTTP client mở scheme ngoài mục đích | Chỉ HTTPS/HTTP cần thiết; không fetch file/other schemes |
| Internal hostnames | DNS bên ngoài resolve tới mạng nội bộ | Deny private/link-local/Pod/Service CIDR theo policy |

### 5.3. Dải địa chỉ thường cần xét khi fetch tài nguyên công khai

- Loopback: `127.0.0.0/8` và `::1/128`.
- RFC 1918 private: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
- Link-local IPv4: `169.254.0.0/16`; IPv6: `fe80::/10`.
- IPv6 ULA `fc00::/7`, các vùng không toàn cục khác theo chính sách.
- Node CIDR, Pod CIDR, Service CIDR, peered subnets, localhost của runtime và cloud credential endpoints.
- Mọi destination không nằm trong **business allowlist**, kể cả public IP không được duyệt.

Đây **không phải bộ firewall rule đầy đủ** để copy/paste. Trình xử lý IP cần nhận diện các dạng ánh xạ IPv4/IPv6 và network namespace; cloud có thể dùng endpoint chuyên biệt, NAT, DNS proxy hoặc agent. Ưu tiên **default-deny/allowlist kết nối** hơn blacklist IP dài nhưng dễ thiếu.

## 6. Thiết kế ứng dụng an toàn hơn

### 6.1. Cách làm không an toàn

```python
# VÍ DỤ ĐỂ REVIEW, KHÔNG ĐƯA VÀO PRODUCTION.
def fetch_anything(url_from_user, http_client):
    return http_client.get(url_from_user)
```

Nếu server có quyền kết nối tới nội bộ, user input có thể điều khiển request phía server. Chỉ thêm `startswith("https://")` vẫn chưa đủ: hostname hợp lệ có thể resolve tới private IP hoặc redirect sang đó.

### 6.2. Khi không cần URL tùy ý: chỉ nhận resource ID

```python
# Sơ đồ thiết kế tốt hơn: origin cố định do server quản lý.
# Domain .invalid chỉ minh họa, không phải API có thể truy cập.
import re
from urllib.request import urlopen

BASE_URL = "https://api.partner.example.invalid/v1/invoices/"

def fetch_invoice(invoice_id: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", invoice_id):
        raise ValueError("Invalid invoice ID")
    url = BASE_URL + invoice_id
    with urlopen(url, timeout=3) as resp:
        return resp.read(1024 * 1024 + 1)
```

Đoạn code thể hiện việc user **không được chọn scheme/hostname/port**, nhưng **chưa phải HTTP client production hoàn chỉnh**: `urlopen` có thể follow redirect, kích thước response phải được enforce, DNS cần egress policy và TLS verification phù hợp. Trong production, chọn HTTP client có **redirect policy chặt**, giới hạn kích thước/timeout và mạng outbound chỉ tới origin được cấp quyền.

### 6.3. Nếu sản phẩm bắt buộc tải URL từ bên thứ ba

Hãy tách thành **fetcher/egress proxy ít quyền** và áp đồng thời:

1. Parse URL đúng chuẩn; giới hạn scheme, host, port, cấm userinfo và destination lạ.
2. Chỉ allowlist hostname/origin cụ thể theo nghiệp vụ nếu có thể.
3. Resolve mọi IP A/AAAA; kiểm tra phạm vi trước khi kết nối.
4. Bảo đảm **IP đã kiểm tra chính là IP được kết nối**; giữ đúng TLS hostname verification.
5. Tắt redirect hoặc kiểm lại URL/IP/policy ở từng hop.
6. Không chuyển Authorization/Cookie/secret header sang origin khác.
7. Giới hạn method, timeout, response size, concurrency, rate limit và MIME.
8. Chặn destination không được phép ở **network/egress proxy** độc lập với code.
9. Log quyết định truy cập, request ID và metadata đã redact; không log token/response metadata.

**Cảnh báo TOCTOU:** “resolve trước để kiểm, rồi gọi client HTTP thông thường theo hostname” có thể chưa an toàn vì client tự resolve lại khi kết nối. Một proxy/connector kiểm soát DNS và kết nối là cần thiết cho URL tùy ý.

### 6.4. Thu hẹp quyền container của fetcher

- Chạy non-root, read-only root filesystem khi phù hợp, drop capability không cần thiết, seccomp profile.
- Không mount Docker socket, hostPath nhạy cảm hoặc ServiceAccount token nếu không cần.
- Không gắn node/cloud role quyền rộng cho fetcher chỉ tải dữ liệu công khai.
- Giới hạn egress tới proxy hoặc domain/đích được duyệt.
- Tách namespace/service account của fetcher khỏi ứng dụng có quyền cloud/DB quan trọng.

Những kiểm soát runtime trên **không thay thế egress firewall**, mà giảm hậu quả nếu SSRF chưa được xử lý hết.

## 7. Kubernetes NetworkPolicy: ý nghĩa và giới hạn

### 7.1. Cách NetworkPolicy cô lập egress

Kubernetes `NetworkPolicy` mô tả luồng L3/L4 được cho phép với Pod được chọn, **khi CNI/network plugin hỗ trợ và thực thi**. Theo mô hình mặc định, một Pod chưa bị egress-isolated có thể phát outbound theo route/network policies bên ngoài Kubernetes. Khi policy Egress chọn Pod, nó bị giới hạn ở **tổng hợp các egress rule cho phép** từ các policy áp lên nó.

Ví dụ deny egress cho riêng Pod mang nhãn `app: requester` trong namespace lab:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-client-egress
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress: []
```

**Deny này không mặc nhiên cô lập mọi Pod trong namespace.** Nó chỉ chọn Pod có label tương ứng; một policy khác có rule allow cùng Pod sẽ mở thêm các luồng được phép. Namespace DNS, egress proxy hoặc network hệ thống cần có allow rule riêng khi thực sự cần.

### 7.2. Chỉ cho requester kết nối một Pod mock qua cổng 8080

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-mock
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: mock-metadata
      ports:
        - protocol: TCP
          port: 8080
```

Với hai policy trên, kết quả hợp lệ là **chỉ allow tới mock Pod cổng 8080** nếu không có policy khác cấp thêm egress, và nếu CNI thực thi.

### 7.3. Tại sao policy này chưa chứng minh chặn được cloud IMDS?

- Một Pod-to-Pod deny test không đại diện hoàn toàn cho **node-local/link-local** traffic.
- Một số CNI, đường NAT, metadata proxy hoặc cloud datapath có ngoại lệ riêng.
- Pod `hostNetwork: true` không nên giả định chịu cùng enforcement như Pod thường.
- NetworkPolicy không trực tiếp kiểm soát HTTP URL/redirect hoặc cloud IAM.
- Một số metadata/credential agent **cần được workload hợp lệ truy cập** để hoạt động; chặn toàn bộ link-local có thể gây outage.
- Rule theo hostname không phải tính năng cơ bản của Kubernetes NetworkPolicy; egress gateway/FQDN policies phụ thuộc plugin.

**Kiểm chứng đúng:** xác định node/cloud/CNI thực tế, chọn chính sách host/eBPF/egress phù hợp, rà provider metadata settings, kiểm tra bằng telemetry và endpoint giả lập/diagnostic đã phê duyệt. Không yêu cầu truy vấn credential cloud thật.

### 7.4. Các lưu ý về DNS và NAT

Nếu client dùng tên Service, default-deny egress có thể chặn cả DNS. Để kiểm tra hiệu lực policy **thuần PodIP**, dùng trực tiếp Pod IP trong lab B. Với Service IP, xử lý DNAT/SNAT và việc ipBlock khớp trước/sau chuyển đổi địa chỉ có thể khác theo CNI. Không suy luận đường truyền từ riêng YAML; phải test các luồng app thực tế.

## 8. Docker, host networking và đường tới node

| Mô hình | Đặc điểm | Đánh giá SSRF |
|---|---|---|
| Docker bridge/user-defined bridge | Container có namespace, route/NAT và DNS theo Docker | Bridge không tự cấm truy cập host/internal/metadata |
| Docker host network | Dùng network stack host trên nền tảng hỗ trợ | Tăng tiếp cận host loopback và endpoint node; tránh nếu không cần |
| Kubernetes Pod network | CNI cung cấp IP/route/Service | Cần test NetworkPolicy và đường metadata đặc thù |
| Egress proxy | Proxy quyết định destination, auth và ghi log | Phải chặn bypass trực tiếp; review NO_PROXY và TLS |
| Không cần outbound | Có thể tắt/cô lập network theo runtime hoặc policy | Phải kiểm tra app thật sự không cần DNS/API |

Chạy UID non-root, `readOnlyRootFilesystem` hoặc `capabilities.drop: ["ALL"]` **không tự động chặn** socket HTTP outbound. Chúng cần được giữ như các lớp hardening hỗ trợ, không phải bằng chứng kết nối tới cloud metadata đã bị từ chối.

## 9. Cấu hình giảm rủi ro theo nhà cung cấp

### 9.1. AWS

- [ ] Với EC2 phù hợp, dùng IMDSv2-only theo chính sách; xem xét disable endpoint khi node không cần.
- [ ] Chọn hop limit thấp nhất **tương thích với agent và runtime hợp lệ**, test staging trước khi thay node pool.
- [ ] Không cho app mượn node role có quyền cloud rộng; dùng IRSA/EKS Pod Identity hoặc ECS task role theo workload.
- [ ] IAM trust policy chỉ cấp quyền đúng ServiceAccount/namespace và điều kiện nguồn cần thiết.
- [ ] Kiểm tra endpoint task/Pod credentials riêng, không suy chỉ EC2 IMDS.
- [ ] Quan sát CloudTrail/audit và baseline gọi API của node/workload; rà agent/CNI khi chặn metadata.

### 9.2. Azure/AKS

- [ ] Xác định ai thực sự cần VM metadata.
- [ ] Không xem header `Metadata: true` là biện pháp độc lập chống SSRF.
- [ ] Dùng Microsoft Entra Workload ID với federated credentials theo Pod/ServiceAccount.
- [ ] Cloud RBAC tối thiểu cho managed identity/workload; rà resource scope.
- [ ] Kiểm tra CNI/network policy, hostNetwork và agent; theo dõi audit API.

### 9.3. Google Cloud/GKE

- [ ] Phân biệt Compute Engine metadata và GKE metadata server.
- [ ] Dùng Workload Identity Federation for GKE khi phù hợp, tránh dùng node service account quyền rộng cho Pod.
- [ ] Không coi `Metadata-Flavor: Google` là bảo đảm SSRF không thể xảy ra.
- [ ] Kiểm tra ảnh hưởng của egress restrictions tới SDK/agent lấy credential hợp lệ.
- [ ] Rà Cloud Audit Logs, IAM bindings, egress policy và cấu hình theo node pool/version.

### 9.4. Một thay đổi cloud không đủ cho mọi route

Nếu chặn EC2 IMDS nhưng workload vẫn có credential qua agent chuyên biệt, rủi ro IAM vẫn tồn tại theo quyền workload. Nếu dùng workload identity nhưng cấp role quá rộng, một process bị khai thác vẫn có thể lạm dụng quyền đó. Cần kiểm soát **đích kết nối** lẫn **quyền mà đích có thể cấp**.

## 10. Phát hiện bất thường, phân loại và xử lý sự cố

### 10.1. Nguồn tín hiệu

| Nguồn | Có thể biết gì? | Giới hạn |
|---|---|---|
| Ứng dụng/API log | User, input category, request ID, URL policy verdict | Không log credential, nội dung metadata hoặc token |
| Egress proxy | Host/IP/port, allow/deny, bytes, thời điểm | Có thể bị bypass nếu route trực tiếp còn mở |
| CNI/eBPF/host firewall | Pod/namespace/node, kết nối và verdict | Phải xác định có quan sát link-local/hostNetwork không |
| DNS telemetry | Internal hostnames, private IP resolution | IP literal hoặc cached DNS không xuất hiện |
| Cloud audit | Danh tính IAM và API calls trái baseline | Đọc metadata không nhất thiết hiện như một API quản trị |
| Kubernetes audit | Pod config, ServiceAccount, policy changes | Không log từng HTTP outbound |
| Runtime monitoring | Connection/process anomaly | Cần đối chiếu traffic hợp lệ |

### 10.2. Ví dụ quy tắc cảnh báo

| Rule | Tín hiệu | Cần kiểm tra |
|---|---|---|
| S01 | Fetcher không cần cloud identity cố gọi link-local/node service | Có phải agent hợp lệ hay SSRF attempt? |
| S02 | Đích URL bị deny vì private/service CIDR | Input user, parser, redirect hoặc DNS |
| S03 | DNS public hostname trả về private IP khi kết nối | Split-horizon DNS có được duyệt? |
| S04 | HTTP redirect đổi sang origin ngoài allowlist | Client có kiểm lại mỗi hop không? |
| S05 | IAM role của Pod/node gọi API cloud ngoài baseline sau alert | Role, session, source và resource |
| S06 | Workload dùng hostNetwork/ServiceAccount token ngoài policy | Thay đổi deploy có được phê duyệt? |
| S07 | Proxy/CNI telemetry mất khi traffic vẫn tồn tại | Collector outage hay bypass? |

Không kết luận credential đã lộ chỉ từ một kết nối bị deny; nhưng cũng không bỏ qua alert nếu API cloud cho thấy role có hành vi ngoài phạm vi.

### 10.3. Runbook khi nghi metadata credential bị ảnh hưởng

1. **Mở incident:** ghi Pod UID, namespace, node, image digest, source alert, thời gian.
2. **Khoanh vùng:** đối chiếu request từ người dùng, app logs, redirect/DNS, egress/CNI và cloud audit.
3. **Cô lập có kiểm soát:** tạm dừng URL fetch hoặc chặn egress của workload nghi vấn, tránh ảnh hưởng node agents thiết yếu.
4. **Đánh giá identity:** liệt kê quyền node role/workload role và session có thể bị ảnh hưởng.
5. **Giảm nguy cơ credential:** thu hẹp quyền IAM, thu hồi session/credential theo cơ chế provider nếu cần; không chỉ restart container.
6. **Bảo tồn bằng chứng:** log đã redact, IAM policy, metadata settings, Pod spec, timeline và quyết định.
7. **Khắc phục:** sửa mã fetch, bổ sung egress/proxy, giảm IAM và bảo vệ cloud metadata.
8. **Rollout và kiểm tra:** build/test/scan/ký image mới, deploy theo digest, kiểm tra Pod imageID và giám sát hậu kiểm.

**Phân loại mức độ:** `blocked SSRF attempt` khác `metadata access plausible` và khác `credential misuse confirmed`. Quyết định phải dựa vào outcome, đường mạng thực, dữ liệu phản hồi (không copy secret), IAM và cloud audit.

## 11. Thực hành A — Minh họa SSRF với metadata giả lập trên localhost

**Mục tiêu:** thấy rõ client chỉ gọi ứng dụng tại một cổng, còn **ứng dụng server-side** mới là bên tải tài nguyên nội bộ từ cổng khác. Lab chỉ cho phép đúng **một endpoint giả** trên `127.0.0.1`, không thể dùng để truy vấn IMDS cloud thật.

**Điều kiện:** Python 3.10+ trên Linux/macOS/WSL hoặc máy lab tương đương. Không cần cloud account, secret, registry hay token.

### 11.1. Tạo hai HTTP server giả lập

Trong terminal đầu:

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
echo "LAB_DIR=$lab_dir"

cat > "$lab_dir/mock_ssrf.py" <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from urllib.request import urlopen

# Chỉ localhost cục bộ, chỉ một URL mock đã cố định.
MOCK_URL = "http://127.0.0.1:18081/demo"
FAKE_BODY = b'{"identity":"lab-only","credential":"NOT_A_SECRET"}'

class MockMetadata(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/demo":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(FAKE_BODY)

class DemoFetcher(BaseHTTPRequestHandler):
    def do_GET(self):
        req = urlsplit(self.path)
        if req.path != "/fetch":
            self.send_error(404)
            return
        url = parse_qs(req.query).get("url", [""])[0]

        # SAFETY GUARD CHO LAB: không nhận bất kỳ URL nào khác.
        if url != MOCK_URL:
            self.send_error(400, "Only the local mock URL is allowed")
            return

        with urlopen(url, timeout=2) as upstream:
            data = upstream.read(1024)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

metadata = ThreadingHTTPServer(("127.0.0.1", 18081), MockMetadata)
Thread(target=metadata.serve_forever, daemon=True).start()

print("Mock 127.0.0.1:18081, fetcher 127.0.0.1:18080")
ThreadingHTTPServer(("127.0.0.1", 18080), DemoFetcher).serve_forever()
PY

python3 "$lab_dir/mock_ssrf.py"
```

Server metadata giả trả chuỗi `NOT_A_SECRET`; đó **không phải credential thực**. Cả hai server chỉ bind vào loopback. Fetcher có kiểm tra URL chính xác để giới hạn lab; chương trình thật có lỗ hổng SSRF khi kiểm tra đích lỏng lẻo hoặc vắng hoàn toàn.

### 11.2. Gọi fetcher từ terminal thứ hai

```bash
curl --get \
  --data-urlencode 'url=http://127.0.0.1:18081/demo' \
  'http://127.0.0.1:18080/fetch'
```

Kỳ vọng:

```json
{"identity":"lab-only","credential":"NOT_A_SECRET"}
```

Dù client chỉ gọi `127.0.0.1:18080`, ứng dụng ở đó đã tạo **request thứ hai** tới `127.0.0.1:18081`. Đây là minh họa cơ chế SSRF với đích mock hoàn toàn cục bộ.

### 11.3. Kiểm thử từ chối đích không nằm trong lab

```bash
curl -i --get \
  --data-urlencode 'url=http://127.0.0.1:18082/not-allowed' \
  'http://127.0.0.1:18080/fetch'
```

Kỳ vọng HTTP **400**, không có outbound request tới cổng 18082. Bước này cho thấy tác dụng của **chặn đích trước khi fetch**. Nó không chứng minh các bypass DNS/redirect/IPv6 đã được xử lý vì lab chỉ mô phỏng một URL cụ thể.

### 11.4. Câu hỏi sau lab

1. Request nào được tạo bởi client và request nào được tạo bởi server?
2. Nếu server có route đến mạng nội bộ mà client không có, quyền mạng nào bị lợi dụng?
3. Có thể kết luận metadata cloud thật bị lộ từ bài lab này không? **Không.**
4. Nếu thêm redirect hoặc DNS vào HTTP client thực tế, cần kiểm lại điều gì?
5. Vì sao proxy/firewall egress vẫn cần ngay cả khi code có allowlist?

### 11.5. Dọn dẹp

Dừng terminal đầu bằng `Ctrl+C`. Thư mục tạm được tạo trong terminal đầu; không mặc nhiên có biến `lab_dir` tại terminal thứ hai. Dùng đúng biến trong terminal tạo file hoặc đường dẫn đã được in, rồi xóa **duy nhất thư mục lab**:

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Không tự thay biến này bằng path gốc như `/tmp` hoặc thư mục dùng chung.

## 12. Thực hành B — Kiểm chứng egress NetworkPolicy trên Kubernetes

**Mục tiêu:** chứng minh luồng Pod-to-Pod được phép/từ chối đúng policy. Chỉ dùng **metadata giả trong namespace lab**; **không truy cập IMDS cloud thật**.

**Điều kiện:** cluster test có CNI hỗ trợ NetworkPolicy, quyền tạo namespace/Pod/NetworkPolicy, `kubectl` và quyền pull image public được cho phép. Nếu môi trường không hỗ trợ CNI NetworkPolicy, kết quả phải ghi là **không đủ điều kiện lab**, không tuyên bố deny đã được enforce.

### 12.1. Tạo namespace riêng

```bash
kubectl create namespace ssrf-lab
```

Nếu namespace đã tồn tại, xác minh người sở hữu hoặc chọn tên khác; không xóa/ghi đè tài nguyên của người khác.

### 12.2. Hai Pod: metadata mock và client

Ghi nội dung sau thành `ssrf-lab-pods.yaml` trong thư mục thử nghiệm của bạn:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: mock-metadata
  namespace: ssrf-lab
  labels:
    app: mock-metadata
spec:
  containers:
    - name: mock
      image: python:3.12-alpine
      command: ["/bin/sh", "-c"]
      args:
        - |
          mkdir -p /tmp/mock
          printf '%s\n' '{"role":"lab-demo","credential":"FAKE_ONLY"}' > /tmp/mock/info.json
          exec python3 -m http.server 8080 --bind 0.0.0.0 --directory /tmp/mock
      ports:
        - containerPort: 8080
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: requester
  namespace: ssrf-lab
  labels:
    app: requester
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

**Lưu ý:** Đây là manifest lab có thể bị policy production chặn vì yêu cầu non-root, image signature/digest hay read-only filesystem. Khi cần, dùng image lab đã được phê duyệt và thêm securityContext tương ứng; **không nới lỏng production admission policy chỉ để chạy bài học**.

Áp và chờ Pod:

```bash
kubectl apply --dry-run=client -f ssrf-lab-pods.yaml
kubectl apply -f ssrf-lab-pods.yaml

kubectl -n ssrf-lab wait \
  --for=condition=Ready pod/mock-metadata --timeout=120s
kubectl -n ssrf-lab wait \
  --for=condition=Ready pod/requester --timeout=120s
```

### 12.3. Xác lập baseline kết nối

Dùng **Pod IP** để tách kết quả khỏi DNS của cluster:

```bash
target_ip="$(kubectl -n ssrf-lab get pod mock-metadata \
  -o jsonpath='{.status.podIP}')"

test -n "$target_ip"

kubectl -n ssrf-lab exec requester -c client -- \
  wget -qO- -T 3 "http://$target_ip:8080/info.json"
```

**Kỳ vọng:** thấy JSON chứa `FAKE_ONLY`. Nếu chưa có baseline thành công, kiểm tra CNI, image, network, Pod logs và policy khác trước khi áp deny. Chỉ sau khi baseline PASS, kết quả chặn ở bước kế tiếp mới có ý nghĩa.

### 12.4. Áp deny-egress

Lưu thành `ssrf-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-client-egress
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress: []
```

```bash
kubectl apply -f ssrf-deny.yaml
kubectl -n ssrf-lab get networkpolicy
```

Đợi CNI thực thi policy rồi thử lại:

```bash
kubectl -n ssrf-lab exec requester -c client -- \
  wget -qO- -T 3 "http://$target_ip:8080/info.json"
```

Kỳ vọng **timeout hoặc từ chối** nếu CNI hỗ trợ và không có NetworkPolicy khác cấp egress. Nếu vẫn tải được JSON, phải điều tra: selector/namespace, CNI enforcement, policy khác, networking của Pod, các rule có sẵn. **Việc Kubernetes API nhận object không chứng minh gói tin đã bị chặn.**

### 12.5. Cho phép đúng đích mock và thử lại

Lưu thành `ssrf-allow-mock.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-mock
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: mock-metadata
      ports:
        - protocol: TCP
          port: 8080
```

```bash
kubectl apply -f ssrf-allow-mock.yaml

kubectl -n ssrf-lab exec requester -c client -- \
  wget -qO- -T 3 "http://$target_ip:8080/info.json"
```

Kỳ vọng request **thành công trở lại**. Điều này minh họa policy cộng gộp: rule allow cho phép một đích/cổng dù có một policy egress rỗng khác cùng chọn client.

### 12.6. Kết luận chính xác từ lab

| Câu hỏi | Có thể kết luận? |
|---|---|
| PodIP của mock bị chặn sau deny? | Có, nếu kết quả đo xác nhận |
| Luồng tới mock được khôi phục sau allow? | Có, nếu kết quả đo xác nhận |
| CNI đã thực thi NetworkPolicy Pod-to-Pod trong namespace? | Có cơ sở khi cả negative và positive test đạt |
| Node/cloud IMDS link-local chắc chắn bị chặn? | **Không.** Đường node/link-local có thể khác |
| Credential cloud không thể bị lộ từ Pod? | **Không.** IAM, route và agent vẫn phải đánh giá |
| Tất cả namespace/container được bảo vệ? | **Không.** Chỉ những Pod được policy chọn và đường mà CNI kiểm soát |

### 12.7. Dọn tài nguyên đúng phạm vi

```bash
kubectl -n ssrf-lab delete networkpolicy \
  deny-client-egress allow-client-to-mock --ignore-not-found

kubectl -n ssrf-lab delete pod \
  mock-metadata requester --ignore-not-found

# Chỉ xóa namespace nếu chính bạn tạo và chắc chắn không có
# tài nguyên của người khác.
# kubectl delete namespace ssrf-lab
```

## 13. Thực hành C — Thiết kế chính sách fetcher và negative tests

**Bối cảnh:** Service `invoice-preview` chỉ cần lấy dữ liệu từ API đối tác do server cấu hình tại `https://api.partner.example.invalid`, port 443, đường dẫn `/v1/invoices/`. Người dùng cung cấp **invoice ID** thay vì URL. Service không cần gọi Kubernetes API hoặc cloud SDK.

### 13.1. Ma trận chấp nhận/từ chối

| Trường hợp | Kết quả mong muốn | Lý do |
|---|---|---|
| ID theo format ký tự được duyệt | Allow | URL origin do server quản lý |
| User gửi URL tuyệt đối | Deny | Sai hợp đồng dữ liệu |
| URL trả redirect sang origin khác | Deny hoặc validate lại từng hop | Ngăn chuyển tiếp request sang mạng nội bộ |
| Hostname public resolve private/link-local IP | Deny ở connector/proxy | Không dựa hoàn toàn tên miền |
| HTTP client định gửi Cookie/Authorization sang origin mới | Deny, bỏ header | Ngăn leak quyền ứng dụng |
| Scheme ngoài HTTPS đã cho phép | Deny | Không hỗ trợ protocol mở rộng |
| IP kết nối khác IP đã kiểm tra | Deny và log | Chống DNS rebinding/TOCTOU |
| Response quá lớn hoặc timeout | Abort | Giảm DoS/chi phí |
| Pod thử bypass proxy đi trực tiếp | Deny bằng CNI/host control | Defense in depth |
| DNS/egress telemetry bị mất | Alert và điều tra | Không tự nhận kiểm soát đang hoạt động |

### 13.2. Viết bộ test

Một nhóm kiểm thử tối thiểu:

1. Positive: resource ID hợp lệ tạo URL đúng origin cố định.
2. Negative: tuyệt đối không cho người dùng đổi scheme/host/port.
3. Redirect: mock trả 302 tới origin khác, client không tự follow.
4. DNS: resolver mock trả private/link-local hoặc thay IP sau validate; connection bị deny.
5. IPv6: IPv6 ULA, loopback, link-local và IPv4-mapped được xử lý đúng.
6. Header: Authorization/Cookie không bị chuyển tới origin khác.
7. Runtime: fetcher không có quyền node role, Kubernetes API hay egress ngoài policy.
8. Audit: log verdict và request ID, không ghi token/response metadata.

**Đánh giá:** unit test cho URL parser không đủ để tuyên bố đã bảo vệ egress. Thực hiện integration test ở staging có CNI, proxy, DNS và cloud identity tương ứng; dùng mock endpoint thay vì lấy credential cloud thật.

## 14. Thực hành D — Tabletop ứng phó khi SSRF có nguy cơ chạm node IMDS

**Tình huống giả lập:** `pdf-renderer` trong namespace `reports` chuyển HTML thành ảnh xem trước. Node cloud role có quyền đọc object storage ngoài nhu cầu renderer. SIEM ghi một luồng kết nối từ renderer tới địa chỉ link-local; cùng thời điểm, cloud audit cho thấy role node có API call khác thường, nhưng chưa có bằng chứng response từ metadata hoặc token đã bị lấy. Một số agent hệ thống dùng metadata hợp lệ.

### 14.1. Phân vai

| Vai trò | Nhiệm vụ | Evidence cần thu |
|---|---|---|
| Incident commander | Mở và điều phối incident; ưu tiên theo mức ảnh hưởng | Timeline, quyết định, owner |
| Application engineer | Xác định đầu vào HTML/URL, redirect/subresource và code fetch | Request ID, code path, build digest |
| Platform/CNI owner | Kiểm tra Pod IP/hostNetwork, route, CNI enforcement và node policy | Pod UID, node, CNI/host verdict |
| Cloud IAM owner | Xác định node/workload role, scope và khả năng thu hồi session | Policy, cloud audit, identity mapping |
| Security analyst | Tương quan các luồng thời gian và cloud API | Log đã redact, correlation |
| Release/SRE | Khắc phục, canary, rollout và kiểm chứng runtime | CI evidence, image digest, Pod imageID |

### 14.2. Các quyết định khó

**Câu hỏi 1:** Có thể kết luận credential đã bị đánh cắp không?  
**Trả lời:** Chưa; kết nối đáng ngờ và API call trái baseline là cơ sở điều tra khẩn cấp, cần phân tích đường phản hồi, role/session, cloud audit và các bằng chứng khác.

**Câu hỏi 2:** Chỉ bật `automountServiceAccountToken: false` có giải quyết không?  
**Trả lời:** Không trực tiếp: Kubernetes API token khác credential của node/cloud workload.

**Câu hỏi 3:** Chặn toàn bộ metadata ngay có thể gây vấn đề gì?  
**Trả lời:** Có thể làm node bootstrap, CNI, autoscaler, SDK hoặc workload identity agent hợp lệ không lấy được credential. Cần thiết kế ngoại lệ hẹp và kiểm chứng.

**Câu hỏi 4:** Tại sao rollback image không đủ?  
**Trả lời:** Role/session có thể đã bị lạm dụng và metadata exposure vẫn tồn tại trên node/CNI; phải xử lý IAM và egress controls.

**Câu hỏi 5:** Trường nào giúp liên hệ cloud audit và Pod?  
**Trả lời:** Pod UID, namespace, node, image digest, deployment revision, timeline, cloud role/session identity và egress request metadata.

### 14.3. Phương án đáp ứng

1. Cô lập luồng fetch/subresource không tin cậy và giới hạn egress của renderer.
2. Giữ log an toàn, xác định node role và workload identity, giảm quyền/session có nguy cơ.
3. Kiểm tra CNI/host route và cấu hình cloud metadata mà không tự yêu cầu credential thật.
4. Sửa URL fetcher và sandbox PDF renderer, giảm quyền cloud và chặn bypass proxy.
5. Build/test/scan/ký image mới, deploy theo digest, đối chiếu Kubernetes Pod imageID.
6. Giám sát cloud API calls, outbound anomalies và ghi rủi ro tồn dư.

## 15. Kiểm soát xuyên suốt DevSecOps

### 15.1. Trước và trong build

- Threat model cho API nhận URL, webhook callback, image/PDF renderer, Git importer.
- Ưu tiên resource ID và fixed-origin hơn URL tuyệt đối.
- Có negative tests cho redirect, DNS rebinding, IPv6, thông tin xác thực và kích thước phản hồi.
- Scan dependency; quản lý SBOM và rà thư viện URL parser/HTTP client.
- Không đưa secret hoặc cloud credential vào image; không tạo image có Docker socket mount mặc định.
- Dùng non-root, capabilities tối thiểu, seccomp và root filesystem chỉ đọc khi ứng dụng hỗ trợ.

### 15.2. Trong CI/CD và triển khai

- Cấp cloud IAM role tối thiểu theo ServiceAccount/task, không dùng node role rộng cho ứng dụng.
- Áp default-deny egress cho fetcher, allowlist proxy/đích cần thiết theo CNI hỗ trợ.
- Cấm `hostNetwork`, hostPath và privileged cho workloads không cần thiết.
- Xác minh cloud metadata settings và agent dependencies trước khi chặn.
- Tách máy/worker fetch dữ liệu không tin cậy khỏi workload có DB/cloud IAM quyền lớn.
- Ký image/provenance và triển khai theo digest; xác minh admission và imageID.
- Không coi signature/SBOM là bằng chứng tự thân rằng code không có SSRF.

### 15.3. Trong runtime và ứng phó

- Log request ID, actor, origin được chọn, destination verdict và Pod UID (đã redact).
- Bật giám sát egress/CNI/host, DNS và IAM role API calls theo baseline.
- Diễn tập blocked SSRF attempt vs plausible credential access vs confirmed compromise.
- Thu hồi/giảm quyền IAM khi có nguy cơ, không chỉ restart Pod.
- Định kỳ review các namespace và node pool mới, thay đổi CNI, proxy hoặc metadata mode.

## 16. Checklist kiểm chứng production

- [ ] Tất cả tính năng server-side URL fetch/render có threat model SSRF.
- [ ] Client chỉ điều khiển resource ID khi nghiệp vụ cho phép; origin do server kiểm soát.
- [ ] Scheme/host/port được parse đúng; cấm userinfo, protocol không cần.
- [ ] Redirect bị tắt hoặc mỗi hop được validate/enforce lại.
- [ ] DNS A/AAAA, IPv6, mapped IP và DNS rebinding/TOCTOU có cơ chế kiểm tra tại connector/proxy.
- [ ] HTTP client không chuyển header Authorization/Cookie đến origin không được duyệt.
- [ ] Có timeout, size limit, rate limit, concurrency limit, MIME validation.
- [ ] Có egress proxy/firewall/CNI enforcement độc lập với input validation.
- [ ] CNI đang dùng thực thi NetworkPolicy và đã có positive/negative network tests.
- [ ] Đã xác định giới hạn đối với link-local, node traffic, hostNetwork và NAT.
- [ ] Không khẳng định chặn IMDS chỉ vì test Pod-to-Pod đã PASS.
- [ ] Cloud metadata mode được harden và test không ảnh hưởng agent hợp lệ.
- [ ] Đã kiểm kê cả endpoint metadata/credential agent riêng cho task/Pod.
- [ ] IAM node/workload tách biệt, trust policy và resource/action permissions tối thiểu.
- [ ] Kubernetes ServiceAccount token không tự mount khi không cần.
- [ ] Fetcher không dùng privileged, hostPath nhạy cảm hoặc Docker socket.
- [ ] Log không chứa credential/metadata secret, đủ request ID và quyết định policy.
- [ ] Có cảnh báo cloud API calls bất thường sau traffic outbound đáng ngờ.
- [ ] Có playbook cô lập, IAM containment, evidence preservation, rebuild/rollout.
- [ ] Định kỳ diễn tập bằng endpoint mock, không cần chạm credential cloud thật.

## 17. Các hiểu lầm phổ biến

**“Container non-root sẽ không gọi được cloud metadata.”** Sai. UID/GID quản lý quyền tiến trình/file; đường HTTP egress là vấn đề mạng/identity khác.

**“IMDSv2 loại bỏ mọi SSRF.”** Sai. Nó giảm nhiều kịch bản bằng token/method, không thay input validation, network controls và least privilege.

**“Metadata header của Azure/GCP tự động chặn được SSRF.”** Không bảo đảm. Một HTTP client cho phép tùy biến header có thể tạo request đủ điều kiện.

**“NetworkPolicy deny egress chắc chắn chặn node metadata.”** Không thể khẳng định nếu chưa hiểu CNI, hostNetwork, NAT, link-local và đường agent.

**“Workload identity làm credential không thể bị lạm dụng.”** Không. Nó giúp tách node/workload và giảm quyền; application compromise vẫn có thể sử dụng quyền được cấp.

**“Đã tắt automountServiceAccountToken là hết cloud credential risk.”** Không. Kubernetes API token khác cơ chế cloud IAM.

**“Không có log cloud metadata tức là không có kết nối.”** Không. IMDS request có thể không được ghi trong Cloud Audit Logs như hành động cloud API.

**“Một kết nối tới metadata chứng minh đã lộ credential.”** Chưa đủ: cần đánh giá response, access scope, token use và các nguồn khác.

**“Có TLS, image signature và SBOM thì không còn SSRF.”** Các kiểm soát này giải quyết vấn đề khác; một image được ký vẫn có thể có lỗi URL fetch.

## 18. Câu hỏi tự kiểm tra và đáp án

1. Vì sao SSRF có thể truy cập nơi mà client bên ngoài không thể gọi?
2. Node role và workload role khác nhau ở đâu?
3. Tại sao IMDSv2 hữu ích nhưng không đủ để chặn mọi SSRF?
4. Vì sao so sánh chuỗi URL hoặc chặn một IP duy nhất không đủ?
5. Redirect và DNS rebinding tạo rủi ro gì?
6. NetworkPolicy không có policy nào chọn Pod thì mặc định egress ra sao?
7. Nhiều NetworkPolicy chọn cùng Pod có kết hợp rule thế nào?
8. Kết quả test deny PodIP có chứng minh chặn node IMDS không?
9. Tại sao `automountServiceAccountToken: false` không thay cloud IAM least privilege?
10. Nếu CNI không thực thi NetworkPolicy, thao tác cần làm là gì?
11. Nếu role của Pod gọi cloud API lạ sau SSRF alert, có nên chỉ restart Pod?
12. Vì sao chặn toàn bộ metadata có thể gây outage?
13. Khi nào có thể kết luận credential compromise confirmed?
14. Negative test nào cần có cho fetcher?
15. Bằng chứng nào nên được lưu khi đóng incident?

**Đáp án:** (1) request được tạo bằng network identity/route của server; (2) node role thuộc node còn workload role thuộc Pod/task; (3) token/method tăng rào cản nhưng client điều khiển method/header vẫn là rủi ro; (4) IP/URL nhiều biểu diễn, DNS, redirect, endpoint khác; (5) đích thực khác đích ban đầu; (6) thường không bị egress-isolated bởi NetworkPolicy; (7) union các allow; (8) không; (9) Kubernetes token khác cloud credential; (10) chọn CNI/egress proxy/host enforcement phù hợp và kiểm thử; (11) không, phải xử lý IAM/session và điều tra; (12) agent/SDK có dependency; (13) có bằng chứng credential bị thu thập/sử dụng trái phép; (14) scheme/URL lạ, redirect, DNS/private IP, header leak, timeout, proxy bypass; (15) timeline, Pod UID/image digest, IAM mapping, egress/cloud logs đã redact, remediation và verification.

## 19. Tài liệu tham khảo

Các tài liệu chính thức dưới đây giúp lựa chọn biện pháp đúng theo **phiên bản cloud/CNI/SDK thực tế**:

- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — Phòng SSRF theo input và network.
- [AWS EC2 Instance Metadata Service](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html) — IMDSv2 và instance metadata settings.
- [AWS EKS IAM Roles for Service Accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html) — IAM theo Kubernetes ServiceAccount.
- [AWS EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-association.html) — Liên kết role cho Pod.
- [Azure Instance Metadata Service](https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service) — Metadata endpoint và HTTP header.
- [AKS Microsoft Entra Workload ID](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview) — Federated credential cho workload.
- [Google Cloud VM Metadata](https://cloud.google.com/compute/docs/metadata/overview) — Metadata và yêu cầu truy cập.
- [GKE Workload Identity Federation](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity) — IAM theo workload trên GKE.
- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Policy semantics, ingress/egress.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Hardening quyền runtime.
- [Docker Networking](https://docs.docker.com/engine/network/) — Bridge, host networking và đường mạng container.

**Ghi nhớ:** SSRF biến ứng dụng thành **người thực hiện request** thay cho người dùng không đáng tin. Với cloud, metadata hoặc credential agent có thể làm tăng hậu quả nếu role node/workload có quyền mạnh. Giảm rủi ro bằng **thiết kế fetcher có allowlist, thực thi egress, hardening metadata, IAM/workload identity tối thiểu, audit và diễn tập**. Không dùng một kiểm tra Pod-to-Pod, một header hay một flag đơn lẻ để kết luận mọi đường tới cloud metadata đã an toàn.
