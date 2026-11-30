# NetworkPolicy và giới hạn giao tiếp giữa các workload trên Alibaba Cloud ACK

> **Chương:** Triển khai và vận hành Kubernetes  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Spring Boot trên Alibaba Cloud Container Service for Kubernetes (ACK), kết hợp VPC, ECS node pools, ALB, RDS, OSS, RAM, giám sát và kiểm soát chi phí. Bài học giải quyết cách **giới hạn kết nối mạng giữa các Pod/namespace theo nguyên tắc least privilege**, đồng thời tránh chặn nhầm DNS, health check, luồng nghiệp vụ hoặc đường truy cập dịch vụ cloud.

## 1. Bài toán: vì sao Pod ở cùng cụm không nên kết nối tùy ý?

Giả sử hệ thống bán hàng chạy trên ACK có những workload:

- `web`: frontend/BFF trong namespace `shop-frontend`.
- `order-api`: ứng dụng Java/Spring Boot trong namespace `shop-backend`.
- `order-worker`: xử lý message tạo hóa đơn, truy cập RDS và OSS.
- `admin-tool`: công cụ vận hành chỉ người có quyền mới được dùng.
- Một Pod bị xâm nhập do lỗi thư viện hoặc cấu hình của dịch vụ ít quan trọng.

Trong nhiều cấu hình Kubernetes, khi chưa có chính sách hạn chế tương ứng, **Pod có khả năng kết nối đến nhiều Pod khác qua mạng cluster**. Nếu một container bị khai thác, kẻ tấn công có thể thử gọi HTTP API nội bộ, kết nối cổng quản trị hoặc quét những endpoint ngoài nhu cầu của workload.

Ta muốn các quy tắc như sau:

1. Chỉ Pod `web` được phép gọi `order-api` qua TCP 8080.
2. `order-api` không được tùy tiện gọi Pod của namespace khác.
3. `order-api` vẫn cần phân giải DNS nội bộ và kết nối RDS theo đường mạng được cho phép.
4. Worker cần ra OSS/MQ theo kiến trúc đã phê duyệt, không được biến thành “Internet không giới hạn”.
5. Việc rollout, scale-out và thay thế node không vô tình khiến một rule mới chặn toàn bộ dịch vụ.
6. Mọi thay đổi được kiểm thử bằng cả kết nối **được phép** và kết nối **bị từ chối**.

**NetworkPolicy** là tài nguyên Kubernetes dùng để mô tả những loại kết nối ở lớp IP/port được chấp nhận đối với tập Pod được chọn. Nó là một lớp bảo vệ quan trọng của **microsegmentation**, nhưng không thay thế ứng dụng kiểm tra quyền, TLS, RAM, Security Group hay kiểm soát truy cập database.

**Kết quả học tập:**

- Hiểu quy tắc ingress/egress, cách Pod trở thành *isolated*, ngữ nghĩa allow-list và cách kết hợp nhiều NetworkPolicy.
- Dùng `podSelector`, `namespaceSelector`, `ipBlock`, protocol/port đúng cách; tránh nhầm phép **AND/OR**.
- Kiểm tra khả năng **thực thi NetworkPolicy** của CNI đang dùng trong ACK trước khi tin vào manifest.
- Triển khai thử `default-deny` và các policy cho luồng `web → order-api`, DNS, RDS và những dependency cần thiết.
- Kết hợp các lớp bảo vệ của Alibaba Cloud: VPC, ECS/Pod Security Group nếu có, ALB, RAM, RDS/OSS và quan sát.
- Chẩn đoán khi Pod timeout do policy, DNS không hoạt động, rule quá rộng hoặc traffic đi vòng qua lớp bảo vệ dự kiến.
- Xây dựng kiểm thử, quy trình rollout/rollback, dashboard và cách tính tác động chi phí.

**Giới hạn áp dụng:** ACK có nhiều phiên bản Kubernetes, kiểu cụm và plugin CNI. Khả năng và cách thức thực thi NetworkPolicy của Terway/những plugin khác, hỗ trợ network policy mở rộng, hành vi NAT và các tính năng liên quan **phụ thuộc bản cài cụ thể**. Những manifest dưới đây dựa trên Kubernetes NetworkPolicy API tiêu chuẩn; phải kiểm tra tính tương thích trong cụm ACK thực tế trước khi triển khai production.

## 2. NetworkPolicy nằm ở đâu trong kiến trúc mạng?

```mermaid
flowchart LR
    Browser["Client Internet"] --> ALB["ALB / Ingress"]
    ALB --> Web["Pod web\nshop-frontend"]
    Web -->|TCP 8080 được phép| API["Pod order-api\nshop-backend"]
    Other["Pod không tin cậy\nnamespace khác"] -. "Cần bị chặn" .-> API
    API -->|TCP 3306 nếu được phép| RDS[("Alibaba Cloud RDS")]
    API -->|HTTPS theo đường được quản lý| OSS["OSS"]
    API --> DNS["CoreDNS"]
    Policy["NetworkPolicy + CNI enforcement"] -. "Lọc traffic Pod" .-> Web
    Policy -. "Lọc traffic Pod" .-> API
    VPC["VPC / Security Groups / Routes"] -. "Lớp mạng cloud" .-> ALB
    VPC -. "Lớp mạng cloud" .-> RDS
    VPC -. "Lớp mạng cloud" .-> OSS
```

Một kết nối từ client đến Java API có thể phải qua nhiều lớp:

| Lớp | Câu hỏi cần giải quyết | Công cụ/thành phần |
| --- | --- | --- |
| Internet/edge | Client có được vào hostname/path public? | ALB, HTTPS, WAF nếu sử dụng |
| VPC | Route, subnet/vSwitch, IP và Security Group có cho phép? | VPC, SG, ACL, NAT, endpoint |
| Kubernetes L3/L4 | Pod A có được nối tới Pod B trên cổng đó? | NetworkPolicy + CNI hỗ trợ |
| Kubernetes service discovery | Tên Service trỏ tới endpoint nào? | Service, EndpointSlice, CoreDNS |
| Ứng dụng L7 | Token/role/tenant có được thực hiện nghiệp vụ? | Spring Security, authorization |
| Dữ liệu | Workload có quyền đọc object/bảng nào? | RDS privileges, RAM/STS, OSS policy |
| Quan sát | Có thể chứng minh kết nối được allow/deny? | Packet tests, app log, CNI flow logs nếu hỗ trợ |

**Một NetworkPolicy không tự mã hóa traffic**; kết nối được phép vẫn có thể là HTTP plaintext nếu ứng dụng không dùng TLS hoặc mTLS. NetworkPolicy cũng không xác thực người dùng, JWT hoặc service identity theo cách của service mesh.

## 3. Ba loại traffic cần phân biệt

**Ingress** trong NetworkPolicy: kết nối **đi vào Pod được chọn** từ một nguồn khác.

**Egress**: kết nối **đi ra từ Pod được chọn** tới đích khác.

**Return traffic**: gói phản hồi của một kết nối đã được phép. Với cách thực thi connection tracking thông thường, phản hồi không đòi một rule ngược mới như thể nó là kết nối độc lập. Tuy nhiên, **nếu ứng dụng khởi tạo một kết nối mới theo hướng ngược lại**, phải xét ingress/egress của kết nối mới.

Ví dụ:

```text
[shop-frontend/web]  -- TCP 8080 -->  [shop-backend/order-api]

Nguồn web:
  egress của web phải cho phép đi tới order-api:8080
Đích order-api:
  ingress của order-api phải cho phép web:8080

Một bên chặn thì kết nối không đạt yêu cầu.
```

Nếu nguồn chưa bị cô lập về egress, việc nó gửi ra có thể không bị chặn bởi policy ở nguồn, nhưng đích đã cô lập ingress vẫn sẽ kiểm soát kết nối vào. Ngược lại, nếu nguồn bị cô lập egress, chỉ mở ingress tại đích là **chưa đủ**.

### 3.1. Namespace là phạm vi quản lý, không tự động là tường lửa

Hai namespace `shop-frontend` và `shop-backend` giúp tách tên, RBAC, quota và policy scope. **Chỉ tạo hai namespace không bảo đảm các Pod không kết nối với nhau.**

Tương tự, Kubernetes Service với `ClusterIP` chỉ là một cơ chế định tuyến nội bộ; nó không đồng nghĩa Service chỉ chấp nhận các Pod được xác thực. Phải kết hợp NetworkPolicy, authorization và các lớp kiểm soát khác.

### 3.2. NetworkPolicy là allow-list, không có rule DENY theo API chuẩn

Kubernetes NetworkPolicy thông thường **không có một mục `deny: ...` hoặc thứ tự ưu tiên kiểu firewall rule**. Policy định nghĩa tập kết nối **được cho phép** cho Pod được chọn.

Muốn cấm phần lớn kết nối, ta tạo trạng thái **isolated** bằng một policy không có allow rules cho hướng cần chặn; sau đó mở chính xác những luồng hợp lệ.

Những tính năng `deny`, policy tier, priority hoặc FQDN có thể tồn tại trong **custom policy extensions** của một số CNI, nhưng chúng **không phải thuộc tính chung** của tài nguyên `networking.k8s.io/v1 NetworkPolicy`. Không sao chép manifest của một CNI khác rồi cho rằng ACK sẽ hiểu giống hệt.

## 4. Ngữ nghĩa cô lập: policy cộng dồn theo phép hợp

Một Pod bắt đầu **ingress-isolated** khi được ít nhất một NetworkPolicy chọn và có `Ingress` trong `policyTypes`. Tương tự, Pod **egress-isolated** khi được policy chọn có `Egress`.

Khi Pod được nhiều policy chọn, tập kết nối được phép là **hợp** của các allow rules tương ứng. Không có “policy mới đặt sau sẽ ghi đè/chặn policy trước” trong NetworkPolicy chuẩn.

Ví dụ:

- `default-deny` chọn tất cả Pod và không cho phép ingress.
- `allow-web` chọn `order-api` và cho phép ingress TCP 8080 từ frontend.
- Kết quả: `order-api` nhận được traffic được mô tả bởi `allow-web`. `default-deny` **không phủ quyết** rule allow.
- Nếu thêm một policy khác cho phép ingress từ tất cả namespace, sự cho phép rộng hơn có thể khiến `allow-web` trở nên ít ý nghĩa.

### 4.1. Default-deny ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

`podSelector: {}` chọn **tất cả Pod trong chính namespace `shop-backend`**. Policy có `Ingress` nhưng không có `ingress:` cho phép nào, nên những Pod được chọn sẽ bị cô lập inbound trừ khi policy khác mở ra luồng tương ứng.

Không thêm `egress:` mặc định nếu chưa chuẩn bị đường DNS, RDS, OSS, MQ và observability; nếu chỉ khai báo `Ingress`, egress chưa bị policy này cô lập.

### 4.2. Default-deny cả hai hướng

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Đây là mẫu mạnh hơn nhưng có rủi ro làm ngừng cả các dependency hợp lệ. Trong lab riêng, có thể bắt đầu bằng mẫu này. Với production, **phải lập bản đồ toàn bộ kết nối cần thiết trước**, triển khai thử từng nhóm và có khả năng rollback đã kiểm chứng.

### 4.3. Sự khác nhau giữa “không khai báo” và “khai báo rỗng”

- Không có NetworkPolicy nào chọn Pod theo hướng ingress → Pod thường **không bị cô lập ingress bởi NetworkPolicy**.
- Có NetworkPolicy chọn Pod với `Ingress` nhưng không có ingress allow rule → ingress bị cô lập.
- Một policy chỉ khai báo `Egress` không tự cô lập ingress của cùng Pod.

Đừng nhìn tên `deny-all` để kết luận; **cấu trúc `podSelector`, `policyTypes`, `ingress` và `egress` mới là yếu tố quyết định.**

## 5. Selector là hợp đồng bảo mật

NetworkPolicy chọn Pod bằng **labels**, không chọn bằng tên Deployment, tên Service hay hostname.

Các nhóm selector phổ biến:

| Trường | Chọn đối tượng nào? | Phạm vi |
| --- | --- | --- |
| `spec.podSelector` | Những Pod được policy bảo vệ | Luôn trong namespace của chính policy |
| `from/to[].podSelector` | Pod nguồn hoặc đích | Trong namespace policy nếu không kết hợp namespaceSelector |
| `from/to[].namespaceSelector` | Các namespace theo label | Các Pod trong namespace được chọn, theo điều kiện |
| `from/to[].ipBlock` | Một dải CIDR IP | Không dựa vào nhãn Pod; có giới hạn NAT/CNI |

### 5.1. Một peer với cả namespaceSelector và podSelector là AND

```yaml
from:
  - namespaceSelector:
      matchLabels:
        net-zone: web
    podSelector:
      matchLabels:
        app: web
```

Cách hiểu: chỉ Pod có label `app=web` **trong các namespace** có label `net-zone=web`. Đây là phép **AND** trong cùng một phần tử của `from`.

### 5.2. Hai phần tử peer riêng là OR

```yaml
from:
  - namespaceSelector:
      matchLabels:
        net-zone: web
  - podSelector:
      matchLabels:
        app: web
```

Cách hiểu: **hoặc** tất cả Pod từ namespace có `net-zone=web`, **hoặc** Pod có `app=web` trong namespace chứa policy. Đây là phạm vi rộng hơn nhiều, có thể tạo đường truy cập không mong muốn.

**Một lỗi indentation YAML có thể đổi AND thành OR.** Khi review policy, xem cấu trúc danh sách `-` thay vì chỉ nhìn chữ `namespaceSelector` và `podSelector`.

### 5.3. Quyền sửa labels quan trọng không kém policy

Nếu một người có thể tạo Pod tùy ý với label `app=web` trong namespace được cho phép, người đó có thể cố mạo danh workload đủ điều kiện vào `order-api`. Vì vậy:

- Giới hạn RBAC quyền tạo/sửa Pod/Deployment và namespace labels.
- Tách quyền quản lý policy khỏi quyền triển khai ứng dụng nếu mức rủi ro cao.
- Dùng admission policies hoặc cơ chế policy engine được tổ chức phê duyệt.
- Không dùng label tùy ý làm **bằng chứng danh tính ứng dụng** thay cho mTLS, workload identity hoặc authentication.
- Có audit cho thay đổi labels, namespace membership và policy.

NetworkPolicy bảo vệ theo topology/labels ở L3/L4; nó **không xác thực danh tính mật mã của service**.

## 6. Preflight riêng cho Alibaba Cloud ACK

**Bước quan trọng nhất trước khi áp policy:** xác minh CNI của cụm ACK **thực thi Kubernetes NetworkPolicy** theo hướng ingress/egress mong muốn.

### 6.1. Vì sao phải kiểm tra CNI?

Kubernetes API server có thể chấp nhận tài nguyên `NetworkPolicy` dù plugin CNI/data plane hiện tại **không hỗ trợ hoặc chưa bật enforcement**. Lúc đó `kubectl apply` thành công nhưng traffic thực tế vẫn đi qua như trước.

Trên ACK, lựa chọn và chế độ của **Terway**, một số triển khai dùng **Flannel** hoặc các thành phần networking khác có khả năng khác nhau. Không khẳng định mặc định “tất cả cụm ACK hỗ trợ NetworkPolicy” hay “mọi bản Terway đều giống nhau”.

Cần đối chiếu:

1. Loại ACK cluster và phiên bản Kubernetes.
2. CNI/plugin và chế độ mạng thực tế.
3. Tính năng NetworkPolicy cho ingress/egress có được hỗ trợ/đã bật không?
4. Phiên bản CNI/add-on và chính sách nâng cấp.
5. Hành vi với Pod IP, Service ClusterIP, SNAT/DNAT, hostNetwork và traffic đi qua ALB/ENI.
6. Có tính năng flow logs, policy troubleshooting hoặc quan sát drops được cung cấp không?
7. Pod có thêm network attachments/sidecar/proxy đặc biệt nào có thể thay đổi datapath?

### 6.2. Thu thập thông tin cụm an toàn

```bash
# Xác định đúng context và cluster trước khi kiểm thử
kubectl config current-context
kubectl version
kubectl get nodes -o wide

# Xem namespace, policy đang tồn tại
kubectl get namespaces --show-labels
kubectl get networkpolicy -A

# Xem các workload mạng được cài; đọc-only
kubectl get daemonsets -n kube-system
kubectl get pods -n kube-system -o wide
```

Các lệnh chỉ giúp khám phá; **không đủ để kết luận enforcement đang hoạt động**. Việc xác định plugin cụ thể cần xem ACK Console, thông tin add-on và tài liệu chính thức đúng phiên bản; không suy plugin chỉ từ tên một daemonset đơn lẻ.

### 6.3. Kiểm thử hiệu lực, không chỉ kiểm thử cú pháp

Một preflight đáng tin:

1. Dùng namespace và Pod **lab được phép**.
2. Tạo hai Pod có thể kết nối trước khi áp policy.
3. Áp default-deny chọn đúng Pod.
4. Xác minh kết nối mới **không còn được phép** theo mục tiêu.
5. Thêm allow policy và xác minh kết nối hợp lệ hoạt động trở lại.
6. Thử traffic cùng node và khác node nếu cấu hình cho phép.
7. Ghi CNI version, Pod IP, source/dest labels, trạng thái và thời điểm.
8. Nếu policy không tác động, **dừng rollout** và xử lý capability CNI thay vì tin vào tài nguyên YAML đã tạo.

Nếu tổ chức phải thay CNI hoặc bật tính năng mạng mới, đó là **thay đổi hạ tầng có rủi ro**, cần kế hoạch riêng, không tự làm trong bài lab.

## 7. Thiết kế luồng mạng cho ví dụ Spring Boot

Trong phần thực hành chính, chỉ sử dụng hai namespace:

| Namespace | Label được quản trị | Workload | Nhu cầu |
| --- | --- | --- | --- |
| `shop-frontend` | `net-zone=web` | Pod `app=web` | Gọi API qua TCP 8080 và DNS |
| `shop-backend` | `net-zone=backend` | Pod `app=order-api` | Nhận từ web, DNS và RDS theo policy |
| `kube-system` | Label namespace do Kubernetes cung cấp | CoreDNS theo labels thực | Phân giải Service và endpoint |
| Các namespace khác | Không thuộc allow-set | Pod bất kỳ | Không được gọi `order-api` chỉ vì cùng cluster |

Cần xác nhận `Service/order-api` thực sự chọn các Pod có `app=order-api` và dùng port/targetPort phù hợp. NetworkPolicy không chọn Service trực tiếp; **nó chọn Pod endpoint**.

### 7.1. Dependency graph cần duy trì

```mermaid
flowchart TB
    WEB["shop-frontend / web"] -->|TCP 8080| API["shop-backend / order-api"]
    WEB -->|UDP/TCP 53| DNS["kube-system / CoreDNS"]
    API -->|UDP/TCP 53| DNS
    API -->|TCP 3306 nếu được phê duyệt| RDS[("RDS private")]
    API -. "HTTPS qua egress design" .-> OSS["OSS"]
    API -. "Telemetry nếu cần" .-> Obs["Metrics / logging"]
    UNSAFE["Pod từ namespace không tin cậy"] -. "Không được phép" .-> API
```

Trong production, dependency graph thường có thêm MQ, SLS, ACR, KMS/Secrets, service discovery, identity provider, time services và webhook. **Không áp deny-all egress cho production cho tới khi đội vận hành xác nhận và có cách mở các dependency bắt buộc.**

### 7.2. Chuẩn bị namespaces và labels

Ví dụ manifest namespace dưới đây **chỉ dành cho lab mới**, không ghi đè namespace của tổ chức:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-frontend
  labels:
    net-zone: web
    environment: lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: shop-backend
  labels:
    net-zone: backend
    environment: lab
```

Labels phải được quản lý bằng GitOps/IaC hoặc quy trình có review. Không cho mọi developer tự gắn nhãn namespace thành `net-zone=web`, vì một rule namespaceSelector quá rộng có thể cấp quyền ngoài ý muốn.

## 8. Bước 1: default-deny cho backend

Áp dụng trong namespace `shop-backend` sau khi đã chuẩn bị test Pod, nguồn dự phòng và rollback:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-default-deny
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Nếu datapath hỗ trợ enforcement, mọi Pod trong namespace `shop-backend` bị cô lập inbound và outbound theo NetworkPolicy; chỉ các allow policy khác mới mở lưu lượng. Không nên áp trực tiếp trong production vì có thể chặn:

- DNS resolution tới CoreDNS.
- Kết nối RDS của Spring Boot.
- Gọi OSS, KMS hoặc MQ.
- Giao tiếp với telemetry/sidecar service.
- Kết nối giữa các backend Pod cần thiết.
- Một số đường traffic ALB/health check tùy datapath.

**Nếu có worker, cronjob hoặc admin Pod trong cùng namespace, chúng cũng chịu tác động.** Vì vậy trong lab chỉ dùng workload đã phân loại; trong production có thể áp deny theo từng nhóm trước khi mở rộng phạm vi.

## 9. Bước 2: chỉ cho web gọi order-api ở TCP 8080

Policy đặt tại **namespace chứa Pod đích**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-allow-web-to-order-api
  namespace: shop-backend
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              net-zone: web
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
```

**Đọc đúng điều kiện:**

- Pod đích: chỉ các Pod `app=order-api` trong `shop-backend`.
- Nguồn: Pod `app=web` thuộc namespace mang label `net-zone=web`.
- Cổng: TCP 8080.
- Đây là rule allow **inbound** cho backend; nó không tự tạo egress allow bên frontend nếu frontend đã bị cô lập egress.

Nếu `order-api` có Service trỏ tới TCP `targetPort: 8080`, cấu hình này có thể phù hợp. Nhưng nếu Pod lắng nghe 8081, policy phải mở **port ở endpoint Pod** sau khi xét Service translation và CNI semantics thực tế, không tự lấy Service port 80 rồi cho rằng đúng.

### 9.1. Không dùng label quá rộng

```yaml
from:
  - namespaceSelector:
      matchLabels:
        environment: lab
```

Mẫu này cho phép **mọi Pod của mọi namespace có label `environment=lab`** tới cổng được mở. Nó có thể quá rộng nếu môi trường lab có nhiều nhóm không tin cậy. Khi đã xác định nguồn chính xác, kết hợp namespaceSelector và podSelector trong cùng peer.

### 9.2. Khi có thêm một backend được phép

Nếu `billing-service` cũng cần gọi `order-api`, có thể thêm một allow policy riêng, rõ owner và lý do, hoặc thêm peer tương ứng trong policy đang quản lý. Vì NetworkPolicy là **additive**, thêm một policy allow có tác dụng mở rộng quyền; không có thứ tự rule để “deny phía dưới” tự sửa lại.

## 10. Bước 3: cô lập egress của web và mở đúng API

Để chứng minh **hai chiều kiểm soát đều hoạt động**, tạo policy cô lập outbound của Pod `app=web` trong `shop-frontend`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-web-default-deny-egress
  namespace: shop-frontend
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
```

Sau đó mở egress từ `web` đến `order-api`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-web-allow-order-api
  namespace: shop-frontend
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              net-zone: backend
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 8080
```

Bây giờ kết nối `web → order-api:8080` có allow ở hai phía: egress của web và ingress của API.

**Vì sao chưa thử bằng hostname ngay?** Web đang bị cô lập egress, nên DNS có thể không hoạt động. Cần thêm allow DNS ở mục tiếp theo, hoặc dùng Pod IP/đường thử phù hợp trong bước phân biệt lỗi connectivity với lỗi DNS.

### 10.1. Giao tiếp qua ClusterIP Service

Frontend gọi:

```text
http://order-api.shop-backend.svc.cluster.local:8080
```

NetworkPolicy tiêu chuẩn chọn **Pod endpoint**, không chọn tên Service. Khi request đến ClusterIP Service, dịch vụ mạng có thể chuyển đích tới Pod IP; **thứ tự xử lý NAT và NetworkPolicy phụ thuộc datapath/CNI** trong một số tình huống. Đừng dựa vào `ipBlock` chứa ClusterIP để mặc định cho phép một Service; kiểm thử trực tiếp kết nối qua Service DNS và, khi cần, Pod IP.

### 10.2. Khi frontend có nhiều loại Pod

Một Pod debug gắn label `app=web` có thể có quyền egress giống frontend thực. Một Pod không gắn nhãn này sẽ không được policy trên chọn, và có thể có egress rộng hơn nếu namespace chưa có default-deny chung. Đây là lý do production nên xây dựng **baseline isolation theo namespace** hoặc giải pháp tương ứng thay vì chỉ bảo vệ một vài nhãn rồi quên Pod mới.

Trong lab, cách giới hạn chỉ `app=web` giúp kiểm thử dễ hơn mà không làm gián đoạn workload không thuộc bài.

## 11. Bước 4: mở đường DNS đúng đối tượng

Khi bật default-deny egress, các lệnh `curl order-api.shop-backend.svc.cluster.local` có thể fail từ giai đoạn **DNS lookup**. Điều này không chứng minh rule TCP8080 bị sai.

Một cách phổ biến là cho phép Pod truy cập CoreDNS qua UDP và TCP port 53. Ví dụ **chỉ hợp lệ khi CoreDNS Pod có label được dùng và CNI thực thi đúng**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-allow-dns
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-web-allow-dns
  namespace: shop-frontend
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Phải kiểm tra labels trên cụm thật:**

```bash
kubectl get ns kube-system --show-labels
kubectl get pods -n kube-system --show-labels
kubectl get svc -n kube-system
```

Một số cụm sử dụng NodeLocal DNSCache hoặc cách triển khai DNS khác. Đích thực của request DNS có thể là địa chỉ local/node thay vì Pod CoreDNS được selector nêu trên chọn; rule ví dụ có thể không đủ. Cần xác nhận địa chỉ DNS trong `/etc/resolv.conf` của Pod lab, cách xử lý Service DNAT và tính năng datapath của ACK.

Không mở ngay `egress: - {}` cho toàn namespace chỉ để “sửa DNS”: nó cho phép mọi egress được NetworkPolicy kiểm soát, làm mất mục tiêu least privilege.

### 11.1. DNS request được phép không đồng nghĩa kết nối đích được phép

Nếu web phân giải được `order-api.shop-backend.svc.cluster.local` nhưng `curl` bị timeout, cần kiểm tra tiếp egress TCP8080 và ingress tại backend. DNS thành công chỉ xác nhận lớp name resolution, **không phải NetworkPolicy cho phép mọi traffic đến tên đã phân giải**.

### 11.2. DNS ngoài cluster

Nếu ứng dụng truy cập endpoint OSS hoặc một dịch vụ có tên DNS công khai, Pod vẫn cần phân giải hostname, nhưng NetworkPolicy tiêu chuẩn **không có selector theo domain name**. Cho phép DNS không tự cấp quyền kết nối TCP 443 tới mọi IP được trả về.

## 12. Bước 5: egress từ Spring Boot tới RDS

Giả sử ứng dụng `order-api` dùng Alibaba Cloud RDS MySQL đặt trong VPC và chỉ cần TCP 3306. Có ba lớp cần đúng:

1. Spring Boot có endpoint, database principal và credentials hợp lệ.
2. VPC routes/Security Group/allowlist RDS cho phép nguồn phù hợp.
3. NetworkPolicy egress của `order-api` cho phép địa chỉ đích và port phù hợp theo datapath.

### 12.1. IP block: ví dụ lab có đích đã biết

Ví dụ dưới đây **chỉ dành cho địa chỉ lab tĩnh/đã được phê duyệt**. `10.80.12.25/32` là IP giả định, không phải địa chỉ RDS thật:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-allow-lab-rds
  namespace: shop-backend
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.80.12.25/32
      ports:
        - protocol: TCP
          port: 3306
```

**Điểm cần cảnh giác:** địa chỉ IP phía sau RDS endpoint có thể thay đổi khi failover/bảo trì, và một số kiến trúc truy cập đi qua DNS/VPC endpoint hoặc lớp mạng khác. Hardcode `/32` vào policy production mà không có cơ chế cập nhật và failover test có thể làm service ngừng kết nối DB khi RDS khỏe mạnh.

### 12.2. Thiết kế production an toàn hơn

Một vài lựa chọn theo khả năng nền tảng:

- Dùng **đường egress được quản lý** tới RDS và kiểm soát đích bằng security/firewall policy có khả năng theo dõi endpoint được hỗ trợ.
- Sử dụng thành phần egress proxy/gateway có chính sách đích; NetworkPolicy chỉ cho Pod gọi proxy qua port xác định, còn proxy chịu trách nhiệm kiểm tra đích.
- Dùng cơ chế policy theo FQDN/identity **chỉ nếu CNI hoặc giải pháp bảo mật thực tế hỗ trợ**, không coi đó là tính năng mặc định của Kubernetes NetworkPolicy.
- Nếu IP-based allow-list là lựa chọn bắt buộc, phải có cách phát hiện thay đổi IP, đồng bộ policy, kiểm thử failover và cảnh báo.
- Duy trì database user riêng, TLS và credential management; NetworkPolicy không thay cho SQL permissions.

### 12.3. RDS security boundary

Không mở RDS tới tất cả nguồn VPC hoặc Internet chỉ để vượt qua lỗi connection. NetworkPolicy allow không thể vượt qua RDS Security Group/allowlist; ngược lại RDS allow rộng cũng không có nghĩa Kubernetes policy đủ chặt. **Hai lớp cần cùng đúng**.

## 13. Egress tới OSS, MQ, KMS và API Alibaba Cloud

Ứng dụng Spring Boot trên ACK thường không chỉ gọi Pod nội bộ:

- OSS cho upload/download ảnh, tài liệu.
- RDS cho dữ liệu giao dịch.
- RocketMQ/Kafka hoặc broker được chọn cho message processing.
- KMS/secret management để lấy khóa/secret.
- SLS/monitoring/exporter cho log, trace và metric.
- Identity/metadata endpoint để lấy temporary credentials nếu dùng role-based access.
- DNS và các dịch vụ hạ tầng cần thiết.

Một `default-deny egress` tổng quát có thể khiến **ứng dụng khởi động nhưng không truy cập được tài nguyên**, hoặc không lấy được credential tạm và báo lỗi có vẻ liên quan IAM.

### 13.1. Vì sao allow TCP 443 toàn Internet không phải cách tối ưu?

```yaml
# Minh họa chính sách QUÁ RỘNG, KHÔNG khuyến nghị mặc định:
egress:
  - to:
      - ipBlock:
          cidr: 0.0.0.0/0
    ports:
      - protocol: TCP
        port: 443
```

Rule này giới hạn port nhưng có thể cho phép gọi bất kỳ IP nào trên cổng HTTPS. Nó **không chứng minh workload chỉ tới OSS**. Có thể hữu ích như bước chuyển tiếp có kiểm soát khi chưa có cơ chế egress tốt hơn, nhưng phải được phê duyệt, giám sát và có kế hoạch thu hẹp.

### 13.2. Egress gateway/proxy có kiểm soát

Một pattern để giữ chính sách Pod đơn giản:

```mermaid
flowchart LR
    APP["Pod order-api\nshop-backend"] -->|TCP 8443| GATE["Egress proxy\nnamespace platform-egress"]
    GATE -->|Kiểm tra hostname/ACL/TLS| OSS["OSS endpoint"]
    GATE -->|Được phê duyệt| KMS["KMS endpoint"]
    GATE -. "Từ chối ngoài allow-list" .-> Internet["Internet tùy ý"]
    APP -. "NetworkPolicy chặn direct egress" .-> Internet
```

Trong mô hình này:

- NetworkPolicy cho app chỉ egress tới **Pod proxy cụ thể** và port phục vụ proxy.
- Proxy thực hiện kiểm tra hostname/SNI/request/identity theo thiết kế và có log.
- Ứng dụng OSS SDK phải được **cấu hình dùng proxy hoặc gateway phù hợp**, không tự chuyển hướng một request trực tiếp tới OSS chỉ bằng cách có một Service proxy.
- Cần kiểm thử proxy không trở thành open relay, có đủ HA/capacity và không làm lộ credentials.
- Proxy cũng cần đường ra qua VPC/NAT/Security Group phù hợp.

Đây là **mẫu kiến trúc**, không phải tính năng egress gateway mặc định mà mọi ACK có sẵn.

### 13.3. Metadata endpoint và đặc quyền runtime

NetworkPolicy chuẩn không phải biện pháp duy nhất để bảo vệ instance metadata hoặc token của RAM role. Với một số datapath, traffic tới node/host có thể không bị cô lập như traffic Pod-to-Pod; các hạn chế của `hostNetwork`, link-local và metadata endpoints cần được xử lý bằng hardening, IAM/RAM role, metadata protection và các khả năng network security được hỗ trợ.

Không cấp cho mọi Pod quyền cloud quá rộng chỉ vì đã có NetworkPolicy. Lộ token trên một Pod có quyền `oss:*` vẫn tạo rủi ro dữ liệu lớn nếu traffic tới OSS được phép qua đường nào đó.

## 14. Traffic từ ALB, Ingress và health checks

Ứng dụng công khai thường có luồng:

```text
Client -> ALB -> Service / backend target -> Pod
```

Nguồn mà NetworkPolicy quan sát có thể khác nhau tùy cách ALB kết nối tới Pod, NodePort, ENI, loại Ingress/Service, CNI và NAT. **Không mặc định source là Pod của ingress-controller.** Trong nhiều kiểu triển khai, controller chỉ quản lý cấu hình ALB; request thực tế đến từ ALB ở bên ngoài phạm vi Pod.

Nếu áp default-deny ingress lên Pod `web` hoặc `order-api` mà chưa cho phép nguồn ALB đúng, kết nối public/health check có thể bị ngắt.

### 14.1. Các câu hỏi bắt buộc trước khi mở ingress

1. ALB đang forward tới node port hay Pod endpoint?
2. Source IP được ghi nhận tại điểm NetworkPolicy thực thi là gì?
3. Port đích thực tế sau NAT/Service translation là bao nhiêu?
4. Traffic health check và traffic user có đi cùng đường không?
5. CNI có nhìn thấy ALB là external IP, VPC ENI hay traffic host/node không?
6. Có layer Security Group hoặc access control nào phải mở cùng lúc?
7. Nếu target bị chặn, ALB response là 502/503/504 hay health target thất bại sau chu kỳ kiểm tra?
8. Có thể thử canary trước khi mở policy cho toàn bộ backend không?

Cần dùng tài liệu **ACK ALB Ingress Controller/ALB** và kết quả test của cụm thật để viết allow rule chính xác. Không mở ingress từ `0.0.0.0/0` chỉ vì ALB không thấy được backend, trừ khi đó là quyết định kiến trúc rõ ràng và còn có lớp bảo vệ khác phù hợp.

### 14.2. Kubelet probes

Startup/liveness/readiness probes của kubelet có thể đến từ node/host và có cách xử lý NetworkPolicy đặc biệt tùy hệ thống. Không coi networkpolicy selector Pod của CoreDNS hoặc ingress-controller là đủ để giải thích tất cả health probes. Kiểm tra probe path/port, node source, CNI enforcement và sự kiện Pod thực tế.

### 14.3. NetworkPolicy không quyết định quyền gọi HTTP path

Policy TCP8080 cho `web → order-api` cho phép kết nối tới port đó; nó không chặn riêng `GET /admin` mà vẫn cho `GET /products`. Spring Security/RBAC, API gateway hoặc L7 proxy là lớp quyết định quyền theo path, method, tenant, JWT.

## 15. Vì sao ipBlock, NAT và Service CIDR cần cẩn trọng?

`ipBlock` hữu ích cho CIDR nằm **ngoài phạm vi Pod được quản lý bằng selectors**, ví dụ một IP external đã xác minh. Nhưng có những điểm khó:

- Service ClusterIP là địa chỉ ảo, được chuyển tiếp tới endpoint; packet được áp policy **trước hay sau** translation có thể khác nhau.
- Một số traffic đi qua SNAT/DNAT khiến source/destination IP khác với IP người dùng nghĩ.
- Pod IP có thể đổi khi reschedule, scale hoặc node bị thay thế.
- RDS, OSS và các dịch vụ managed có endpoint/IP thay đổi qua thời gian.
- CIDR của Pod/Service/VPC có thể có chồng lấn hoặc route đặc biệt.
- IPv6/dual-stack yêu cầu xem cả hai family nếu được bật và sử dụng.

### 15.1. `except` không phải deny rule toàn cục

```yaml
to:
  - ipBlock:
      cidr: 10.0.0.0/8
      except:
        - 10.20.0.0/16
```

`except` loại một dải khỏi **phần allow CIDR trong chính peer**. Nếu policy khác cho phép `10.20.0.0/16`, kết nối có thể lại được phép do ngữ nghĩa **hợp allow** của NetworkPolicy. Vì vậy không dùng `except` như một lệnh `deny` có ưu tiên tuyệt đối.

### 15.2. Không tự suy diễn IP của Service

Khi backend gọi `order-api.shop-backend.svc.cluster.local`, tên được giải sang Service IP rồi chuyển tới Pod theo mạng Kubernetes. Đừng viết policy IP block chỉ theo ClusterIP của Service và mặc định nó cho phép workload đó trên mọi CNI. **Selector theo Pod/namespace** thường phản ánh ý định bảo mật nội bộ tốt hơn và bền hơn khi Pod IP đổi.

## 16. Egress và ingress phải phối hợp với VPC Security Groups

Alibaba Cloud có nhiều lớp lọc mạng:

| Lớp | Vị trí kiểm soát | Ví dụ |
| --- | --- | --- |
| Kubernetes NetworkPolicy | Kết nối tới/từ Pod theo selector/IP/port | Chỉ web được gọi order-api |
| ECS Security Group | Traffic gắn với instance/ENI theo mô hình cloud | Node được đến RDS trên 3306 |
| Pod-level SG nếu cấu hình hỗ trợ | Traffic ENI/Pod theo khả năng Terway/ACK | Tách nguồn của nhóm Pod nhạy cảm |
| VPC route/NAT/endpoint | Đường đi từ subnet/vSwitch đến đích | Pod có đường tới OSS/RDS hay không |
| ALB listener/security | Client ingress và routing vào backend | Public HTTPS → Service |
| RDS allowlist/security | Nguồn nào được kết nối DB | Chỉ nguồn được phê duyệt |
| RAM/STS/OSS bucket policy | Quyền gọi API/cloud data plane | Chỉ đọc object dưới prefix được cấp |
| Spring Security | Quyền HTTP/tenant/user | Role nào được đọc đơn hàng |

Một luồng có thể được NetworkPolicy **allow** nhưng vẫn timeout do Security Group chặn. Ngược lại, Security Group allow rộng không có nghĩa pod-to-pod traffic được cô lập khi NetworkPolicy còn thiếu hoặc CNI không enforce.

**Không thay thế lớp kiểm soát nào bằng một lớp khác một cách máy móc.** Với sản phẩm SaaS có nhiều tenant, authorization trong Java và giới hạn dữ liệu ở OSS/RDS vẫn là bắt buộc.

### 16.1. Không coi namespace là ranh giới bảo mật mạnh tuyệt đối

Namespace chỉ là boundary quản trị của Kubernetes. Người có quyền triển khai Pod đặc quyền, `hostNetwork`, sửa namespace labels hoặc thay NetworkPolicy có thể vượt qua một số giả định cô lập. Với workload thật sự cần tenant isolation mạnh, xem thêm RBAC, admission, pod security, node pools/SG, account/cluster isolation và kiểm tra pháp lý/hợp đồng.

## 17. Triển khai lab: kiểm thử cả kết nối hợp lệ và kết nối bị chặn

### 17.1. Những điều kiện cần có

- ACK cluster **thực thi** NetworkPolicy ở CNI mode đã kiểm chứng.
- Namespace `shop-frontend` và `shop-backend` chỉ là lab, không chứa workload production.
- Có Pod `app=web` ở frontend và Pod `app=order-api` ở backend.
- Có Service `order-api` trỏ đúng Pod/cổng TCP8080.
- Có một Pod `app=untrusted` trong namespace khác hoặc frontend để thử truy cập bị từ chối.
- Image lab có `curl`, `nslookup` hoặc `nc` được cấp quyền sử dụng; không giả định production image có shell.
- Kế hoạch rollback đã được duyệt; không kích hoạt thêm node hoặc tăng traffic ngoài ngân sách.

**Không chạy lệnh để tạo tải/scan hàng loạt port hoặc dải IP.** Chỉ thử các endpoint và namespace thuộc lab được phép.

### 17.2. Chuỗi triển khai policy có thứ tự

1. Ghi snapshot danh sách policy/labels, Service và nguồn đích của lab.
2. Trước khi áp policy, thử `web → order-api:8080` và `untrusted → order-api:8080`; ghi kết quả làm baseline.
3. Áp `backend-default-deny`: xác nhận những kết nối mới không thuộc allow bị chặn.
4. Áp `backend-allow-web-to-order-api`: ingress backend chỉ mở từ web.
5. Áp `frontend-web-default-deny-egress` và `frontend-web-allow-order-api`.
6. Áp hai policy DNS sau khi kiểm chứng CoreDNS labels hoặc thay bằng cơ chế phù hợp.
7. Thử lại qua Service DNS và Pod IP để phân biệt DNS/NAT/policy.
8. Thêm egress tới RDS/OSS **chỉ khi** đã xác minh IP/đường egress/chính sách đích.
9. Thu thập matrix PASS/FAIL và flow/drop logs nếu CNI hỗ trợ.
10. Kiểm tra app health và tác động latency; không chỉ nhìn `kubectl apply` báo thành công.

### 17.3. Các lệnh xác minh read-only

```bash
kubectl config current-context
kubectl get ns --show-labels
kubectl get netpol -n shop-frontend -o yaml
kubectl get netpol -n shop-backend -o yaml
kubectl get pods -n shop-frontend --show-labels -o wide
kubectl get pods -n shop-backend --show-labels -o wide
kubectl get svc,endpointslices -n shop-backend
kubectl describe pod <order-api-pod> -n shop-backend
```

Thay tên `<order-api-pod>` bằng tên thực. `EndpointSlice` được đọc để xác định Service chọn đúng endpoints; nếu API resource name/permission khác trong phiên bản cụm, dùng lệnh phù hợp.

### 17.4. Thử request bằng Pod có công cụ mạng

Ví dụ với một Pod `web-test` đã được tạo trong namespace `shop-frontend` và **có label `app=web`**, image có `curl` và `nslookup`:

```bash
# Test DNS + TCP + HTTP; health endpoint chỉ có khi ứng dụng bật Actuator.
kubectl exec -n shop-frontend web-test -- \
  curl -v --connect-timeout 3 --max-time 6 \
  http://order-api.shop-backend.svc.cluster.local:8080/actuator/health

# Phân giải DNS để tách lỗi DNS khỏi lỗi TCP/NetworkPolicy.
kubectl exec -n shop-frontend web-test -- \
  nslookup order-api.shop-backend.svc.cluster.local
```

Những lệnh này chỉ hoạt động khi Pod debug tồn tại, có công cụ cần thiết và đúng label. Không tự thêm `app=web` vào một Pod không đáng tin trong production để “mượn” quyền truy cập.

### 17.5. Thử từ Pod không được phép

Một Pod `untrusted-test` trong namespace `shop-frontend` nhưng **không có label `app=web`** sẽ không khớp ingress allow của backend:

```bash
kubectl exec -n shop-frontend untrusted-test -- \
  curl -v --connect-timeout 3 --max-time 6 \
  http://order-api.shop-backend.svc.cluster.local:8080/actuator/health
```

Có thể phải thử qua Pod IP nếu DNS của Pod test chưa được cấu hình; đừng nhầm lỗi DNS với ingress deny. Từ một namespace khác không có allow rule, kết quả tương tự theo mục tiêu chính sách. Một NetworkPolicy drop thường biểu hiện **timeout** ở client, nhưng code lỗi/packet behavior cụ thể phụ thuộc CNI; không coi timeout là bằng chứng duy nhất.

### 17.6. Ma trận kiểm thử

| Nguồn | Đích | Kỳ vọng | Điều kiện |
| --- | --- | --- | --- |
| `shop-frontend/app=web` | `order-api:8080` | ALLOW | Egress web + ingress backend cùng cho phép |
| `shop-frontend/app=web` | `order-api:9090` | DENY | Port khác không được mở |
| `shop-frontend/app=untrusted` | `order-api:8080` | DENY | Không khớp Pod selector ingress |
| Pod từ namespace khác | `order-api:8080` | DENY | Không có allow policy khác mở rộng |
| `order-api` | CoreDNS UDP/TCP53 | ALLOW | DNS policy đúng datapath/labels |
| `web` | CoreDNS UDP/TCP53 | ALLOW | DNS policy đúng datapath/labels |
| `order-api` | RDS private TCP3306 | ALLOW nếu đã cấu hình | IP/egress rule và SG/allowlist đúng |
| `order-api` | Pod không liên quan | DENY | Backend egress mặc định chặn |
| `order-api` | OSS HTTPS | DENY cho tới khi có thiết kế egress | Không tự mở Internet 443 |
| Pod production không thuộc lab | Luồng production | KHÔNG BỊ THAY ĐỔI | Scope chỉ ở namespaces lab |

**Lưu ý:** nếu policy khác đã tồn tại chọn cùng Pod và cho phép rộng hơn, kết quả thực tế có thể khác bảng do phép hợp. Xem `kubectl get networkpolicy -A` và bảo đảm lab không bị kế thừa các allow rules không mong muốn.

## 18. Chẩn đoán kết nối khi NetworkPolicy vừa thay đổi

Network troubleshooting nên đi từ dấu hiệu dễ kiểm chứng đến tầng sâu hơn:

### 18.1. Pod không phân giải được tên

Triệu chứng:

```text
curl: Could not resolve host: order-api.shop-backend.svc.cluster.local
```

Kiểm tra:

1. `/etc/resolv.conf` trong Pod và địa chỉ DNS thực.
2. Service CoreDNS/NodeLocal DNSCache có sẵn và healthy không?
3. Egress policy DNS đã áp vào **đúng source Pod** chưa?
4. Selector có khớp namespace `kube-system` và CoreDNS Pods không?
5. UDP/TCP53 có được phép theo datapath không?
6. Có rule Security Group hoặc CNI chặn đường DNS không?

Không sửa policy TCP8080 khi DNS chưa phân giải được.

### 18.2. DNS tốt nhưng TCP timeout

Nếu `nslookup` trả IP nhưng `curl` timeout:

- Kiểm tra NetworkPolicy **egress tại nguồn**.
- Kiểm tra NetworkPolicy **ingress tại đích**.
- Kiểm tra label Pod và namespace match.
- Kiểm tra Service targetPort, endpoints, Pod Ready.
- Kiểm tra Security Group/NAT, routing, kube-proxy/eBPF datapath.
- Thử kết nối qua Pod IP trong lab để phân biệt Service routing.
- Xác nhận CNI enforcement thực sự hỗ trợ policy.

### 18.3. TCP kết nối được nhưng HTTP 401/403

NetworkPolicy là L3/L4 và thường không sinh HTTP 401/403 theo logic ứng dụng. Nếu TCP kết nối được nhưng Spring Boot trả `401 Unauthorized` hoặc `403 Forbidden`, xem Spring Security, JWT/role, tenant authorization và API gateway. **Không nới NetworkPolicy để xử lý lỗi HTTP auth**.

Một `403` từ OSS hoặc RDS access denied cũng có thể là RAM/bucket policy hoặc SQL permissions; network connectivity và data authorization phải được chẩn đoán tách biệt.

### 18.4. App khởi động lỗi sau default-deny egress

Spring Boot có thể:

- Không kết nối RDS khi khởi động HikariCP.
- Không lấy temporary credential của RAM role/STS.
- Không gửi được log/traces tới SLS.
- Không kết nối Redis/MQ/Config Service.
- Không tải được object OSS theo request.
- Không phân giải DNS nội bộ.

Xác định dependency nào thất bại và sửa allow-path **nhỏ nhất** ở đúng layer; không dùng `allow all egress` như phương án production lâu dài mà không đánh giá.

### 18.5. NetworkPolicy object tồn tại nhưng không chặn được gì

Đây là tình huống đặc biệt quan trọng:

1. Xác nhận `kubectl get netpol` cho đúng namespace.
2. Kiểm tra Pod có label khớp `podSelector`.
3. Kiểm tra traffic thử **không** đi từ hostNetwork/node source đặc biệt.
4. Xem policy khác có allow rộng hơn không.
5. Xác minh CNI mode/version có hỗ trợ và đang enforce cả ingress/egress.
6. Xem tình huống NAT/Service IP hoặc Pod đa network interface có khác mong đợi không.
7. Thử một Pod bình thường khác node trong lab.
8. Nếu không enforce, **coi việc cô lập chưa có hiệu lực** và xử lý CNI/kiến trúc trước.

Việc tài nguyên `NetworkPolicy` được lưu trong etcd **không đủ chứng minh bảo mật đã hoạt động**.

### 18.6. Bảng nguyên nhân nhanh

| Triệu chứng | Nguyên nhân điển hình | Nên kiểm tra |
| --- | --- | --- |
| Request timeout sau default-deny | Egress/ingress chưa được mở | Both-side policy + labels + ports |
| Có DNS lỗi | CoreDNS/NodeLocal DNS không được allow | DNS endpoint, port 53, CNI |
| Test từ Pod lạ vẫn vào API | Peer quá rộng/OR, CNI không enforce | YAML structure và network policy capability |
| Web không gọi được backend 8080 | Rule chỉ mở một chiều | Web egress và API ingress |
| ALB trả 503 sau policy | Health/target ingress bị chặn, target unready | ALB traffic source + health |
| RDS timeout sau policy | Egress CIDR chưa đúng hoặc SG chặn | Endpoint/IP, network rules, RDS allowlist |
| OSS 403 | Quyền/URL/KMS hoặc auth | RAM/STS/bucket policy và request ID |
| OSS timeout | DNS/egress/NAT/endpoint sai | Route, policy, CNI, proxy |
| Policy không áp vào Pod mới | Nhãn không khớp, namespace khác | Selector và admission rules |
| Pod debug “được phép” bất ngờ | Label giả mạo hoặc policy allow quá rộng | RBAC, labels, union rules |
| Kết nối Service khác Pod IP | NAT/datapath hoặc Service endpoints | CNI support, ClusterIP, EndpointSlice |
| Log flow thiếu | Observability chưa bật hoặc unsupported | CNI flow logs, audit, monitoring |

## 19. Vai trò của Spring Boot trong phòng thủ nhiều lớp

NetworkPolicy giảm bề mặt kết nối nhưng không bảo vệ tài liệu nghiệp vụ trước một Pod đã được phép gọi API.

### 19.1. Không tin mọi request nội bộ là đáng tin

`order-api` cần xác thực và ủy quyền theo nghiệp vụ:

- Kiểm tra token hoặc workload identity phù hợp.
- Kiểm soát quyền đọc/ghi đơn hàng theo tenant/user.
- Giới hạn endpoint quản trị.
- Rate limit, timeout, validation, audit.
- Không coi `X-Tenant-ID` trong HTTP header là bằng chứng ownership.
- Nếu dùng mTLS/service mesh, xác minh certificate identity độc lập với label.
- Hạn chế dữ liệu nhạy cảm trong logs và error responses.

Một Pod `web` được NetworkPolicy cho phép đến TCP8080 **không có nghĩa mọi request HTTP từ web đều được ủy quyền**.

### 19.2. Endpoint Actuator

Spring Boot Actuator có thể cung cấp:

```text
/actuator/health
/actuator/health/liveness
/actuator/health/readiness
/actuator/metrics
/actuator/prometheus
```

Không mở `/actuator/**` tùy tiện qua cổng API public. Cân nhắc management port riêng, authentication và policy cho monitoring namespace/Pod theo port cụ thể. Nếu health check yêu cầu kubelet/ALB truy cập, cần thiết kế nguồn ingress đúng thực tế. **Không buộc endpoint health dùng quyền admin** nhưng cũng không công khai metric/health details nhạy cảm.

### 19.3. Truy cập RDS/OSS từ Spring Boot

- RDS: network allow + database principal/SQL permission + TLS.
- OSS: network allow + RAM role/temporary credentials + bucket/object policy.
- MQ: network allow + broker authentication/authorization + consumer config.
- SLS: network allow + credential scope và pipeline access.
- Workload identity: service account/RAM configuration đúng runtime, không hardcode AccessKey trong Pod.

Nếu lỗi nằm ở IAM/authorization, tăng NetworkPolicy egress không giải quyết. Nếu mạng bị deny, thay DB password cũng không giải quyết.

## 20. Từ default-deny tới chính sách zero-trust thực dụng

Một kiến trúc production không nhất thiết bắt đầu bằng hàng trăm policy. Có thể chia thành các bước tăng dần:

### 20.1. Bước A — Inventory mạng hiện tại

Lập danh sách **ai gọi ai** từ application traces, service metadata và flow logs nếu có:

| Workload | Source namespace | Destination | Port/protocol | Mục đích | Owner |
| --- | --- | --- | --- | --- | --- |
| `web` | shop-frontend | order-api Pod | TCP 8080 | API nghiệp vụ | Web team |
| `order-api` | shop-backend | CoreDNS | UDP/TCP 53 | DNS | Platform |
| `order-api` | shop-backend | RDS | TCP 3306 | Database | Order team |
| `order-worker` | shop-backend | MQ broker | Port theo dịch vụ | Consume messages | Order team |
| `order-worker` | shop-backend | OSS | HTTPS/đường đã chọn | Hóa đơn | Order team |
| `monitor-agent` | observability | Prometheus endpoint | Port được phê duyệt | Scrape | Platform |

Nếu không biết nguồn/đích, chưa đủ dữ liệu để chọn allow-list chính xác. Không lấy “mọi Pod trong namespace” làm lý do cho phép toàn bộ mạng.

### 20.2. Bước B — Enforce theo workload/namespace nhỏ

Bắt đầu với một service ít dependency, phân loại ingress và egress. Thực hiện canary và kiểm thử trước, rồi mở rộng namespace sau khi đã có rule cho DNS, monitoring, API và external services.

### 20.3. Bước C — Chuẩn hóa policy ownership

Mỗi policy nên có:

- Owner, mục đích và ticket/change ID.
- Pod/namespace selector và lý do chọn labels.
- Source/destination dependency, protocol/port.
- Kiểm thử allow/deny tương ứng.
- Phụ thuộc CNI capability và đặc thù ALB/DNS.
- Cách rollback và chỉ số theo dõi sau rollout.
- Ngày review/xóa rule không còn dùng.

### 20.4. Bước D — Audit drift

Theo dõi:

- Người thêm một policy allow mọi namespace.
- Namespace đổi label khiến quyền mở rộng.
- Workload đổi `app` label nên policy không còn chọn.
- CNI upgrade làm thay đổi behavior.
- Node pool mới dùng networking mode khác.
- Pod dùng hostNetwork hoặc đặc quyền ngoài mô hình.
- Cấu hình VPC/SG rộng hơn policy đã review.

Có thể kết hợp Kubernetes audit logs, Alibaba Cloud ActionTrail (cho tài nguyên cloud thuộc phạm vi hỗ trợ) và công cụ policy management. Không mặc định ActionTrail ghi mọi thay đổi Kubernetes object nếu chưa cấu hình nguồn audit phù hợp.

## 21. Quan sát, kiểm thử và xử lý sự cố

### 21.1. Những metric nên theo dõi

- Số lỗi timeout/connection refused giữa các service.
- HTTP 5xx và p95/p99 latency của Spring Boot sau khi policy đổi.
- DNS lookup errors và thời gian phân giải.
- Connection failures tới RDS/OSS/MQ.
- Số Pod `Ready` và ALB healthy targets.
- Retry storms hoặc queue backlog tăng do lỗi mạng.
- CNI policy enforcement/drop counters hoặc flow logs **nếu plugin hỗ trợ**.
- Số policy/labels thay đổi ngoài quy trình.
- Tác động node CPU/memory và network throughput sau khi bật logging/inspection.
- Chi phí log, NAT, traffic, node capacity/ENI, monitoring.

**Không suy rằng mọi ACK cài sẵn drop counter hoặc Hubble/flow logs.** Một số khả năng chỉ có trong phiên bản/tính năng CNI cụ thể; nếu không có, dùng synthetic connection probes được cho phép và application metrics.

### 21.2. Synthetic allow/deny probe

Kiểm thử định kỳ:

```text
ALLOW: web -> order-api TCP 8080
ALLOW: order-api -> DNS
ALLOW: order-api -> RDS theo network path đã duyệt

DENY:  untrusted -> order-api TCP 8080
DENY:  web -> order-api TCP 9090
DENY:  order-api -> unrelated Pod/network
```

**Một tập kiểm thử chỉ có trường hợp “được phép” không chứng minh chính sách cô lập.** Phải có ít nhất một trường hợp bị từ chối chắc chắn và chạy ở vị trí không thuộc các ngoại lệ host/node.

### 21.3. Test trong CI/CD và môi trường staging

- Validate Kubernetes YAML bằng schema/admission đúng version.
- Lint selectors, namespace labels và các CIDR quá rộng.
- Kiểm tra không có policy mới cho phép `0.0.0.0/0` hoặc toàn namespace ngoài mục tiêu, trừ ngoại lệ được duyệt.
- Chạy integration network tests trên cụm staging có CNI tương đương production.
- Test case rollout khi tăng replicas/đổi labels.
- Kiểm tra chính sách mới không làm mất DNS, ALB readiness và service telemetry.
- So sánh policy diff trong Git và yêu cầu review theo owner.
- Không dựa vào dry-run đơn thuần làm chứng nhận datapath thực thi.

## 22. Rollout, rollback và emergency access

NetworkPolicy có thể được API server nhận nhanh nhưng thời điểm các node/CNI cập nhật enforcement có thể khác nhau. Vì vậy rollout production nên theo giai đoạn, có khả năng xác minh.

### 22.1. Kế hoạch rollout đề xuất

1. Chụp lại manifest hiện có và policy ownership.
2. Kiểm tra context/namespace và các selector thật.
3. Chuẩn bị **allow rules trước** cho dependency đã biết.
4. Chạy test trên staging cùng CNI mode.
5. Chọn một namespace/workload canary, không áp một lượt cả cluster.
6. Bật isolation theo từng hướng, theo dõi DNS, DB, MQ, ALB, telemetry.
7. Chạy thử cả allow/deny từ Pod được phép và Pod không được phép.
8. Tăng scope dần; ghi thời điểm triển khai và metric baseline.
9. Thiết lập alert trong cửa sổ thay đổi.
10. Giữ manifest rollback và người có quyền thực hiện rollback.

Khi default-deny khiến API ngừng hoạt động, có thể **khôi phục policy trước** hoặc bổ sung allow rule tối thiểu đã được review. Tránh xóa toàn bộ policy của namespace và để dịch vụ trở nên hoàn toàn mở khi chưa đánh giá.

### 22.2. Một số lệnh xem và thao tác lab

```bash
# Xem policy hiện có trước khi áp file đã review
kubectl get networkpolicy -n shop-backend
kubectl get networkpolicy -n shop-frontend

# Kiểm tra manifest/admission nếu quyền và API hỗ trợ
kubectl apply --dry-run=server -f ./network-policies.yaml

# Áp chỉ ở lab sau khi được duyệt
kubectl apply -f ./network-policies.yaml

# Nếu cần rollback thử nghiệm, xóa đúng policy lab được tạo:
kubectl delete networkpolicy backend-default-deny -n shop-backend
```

**Lưu ý:** lệnh cuối chỉ là ví dụ xóa **một** policy lab. Không chạy trong production như một phản xạ. Xóa default-deny có thể mở rộng quyền truy cập, đặc biệt nếu không có baseline policy khác. Rollback production nên được quản lý qua GitOps/IaC và kịch bản khẩn cấp có kiểm soát.

### 22.3. Khi cả hệ thống điều phối không truy cập được Pod

Phải có đường quản trị độc lập với kênh app-to-app bị chặn: Kubernetes API/CLI được quản lý, RAM/RBAC/SSO hợp lệ, logs và khả năng sửa policy từ control plane. Đừng tạo một `/internal/disable-firewall` endpoint public chỉ để “đỡ bị khóa”; đó là cửa hậu bảo mật nghiêm trọng.

Nếu một policy làm các Pod không lấy được credentials hoặc DNS, bộ điều phối phải có cách cập nhật cấu hình mà không cần exec vào Pod đó.

## 23. Những gì NetworkPolicy không làm được

| Nhu cầu | Vì sao NetworkPolicy chuẩn chưa đủ | Lớp bổ sung |
| --- | --- | --- |
| “Chỉ user có role ADMIN gọi `/orders/refund`” | L3/L4 không hiểu JWT/HTTP path | Spring Security/API gateway |
| “Chỉ đến `oss-region.example`, IP đổi liên tục” | Không có FQDN peer chuẩn | Egress proxy hoặc CNI extension được hỗ trợ |
| “Mã hóa traffic giữa microservices” | Allow/deny không tạo TLS | TLS/mTLS, service mesh nếu phù hợp |
| “Giới hạn số request/giây” | Không rate-limit HTTP | API gateway/ingress/app |
| “Chặn traffic của mọi hostNetwork process” | NetworkPolicy chủ yếu áp với Pod network, có ngoại lệ theo plugin | Node/VPC SG, host hardening |
| “Kiểm tra quyền OSS object” | Không hiểu OSS bucket/prefix | RAM/STS/bucket policy |
| “Chặn SQL query nguy hiểm” | Không phân tích SQL và DB privileges | RDS user privileges, app validation |
| “Đảm bảo hai tenant không thấy dữ liệu nhau” | Cùng port API vẫn có thể dùng nhiều tenant | Application authorization, IAM/data isolation |
| “Chặn hoàn toàn mọi egress cloud metadata” | Metadata/node/link-local có semantics đặc biệt | Metadata protection và cloud identity controls |
| “Giới hạn theo Kubernetes Service name” | Policy chuẩn chọn Pod/IP, không chọn DNS name | Selector theo endpoint, egress gateway khi cần |

**Kết luận:** NetworkPolicy là một thành phần của zero-trust networking, không phải “zero trust đầy đủ” chỉ bằng vài YAML manifests.

## 24. Hiệu năng, vận hành và chi phí trên ACK

Tạo nhiều NetworkPolicy không tự đồng nghĩa một khoản phí dịch vụ riêng theo số policy trên mọi ACK cluster; nhưng enforcement và observability có thể kéo theo:

- CPU/memory xử lý datapath CNI, eBPF/iptables hoặc cơ chế plugin.
- Thay đổi thời gian thiết lập kết nối, throughput/latency trong một số cấu hình.
- Flow logging và storage/index/query chi phí trên SLS/Prometheus.
- Egress gateway, NAT Gateway, firewall hoặc proxy cần HA và autoscaling.
- ECS node pools, pod ENIs/IP capacity và subnet/vSwitch IP nếu plugin yêu cầu.
- Traffic liên Zone/Region hoặc Internet khi đổi route qua proxy.
- Chi phí vận hành review rules, drift detection và incident response.

**Không đoán pricing của Terway, ALB, NAT, Managed Service for Prometheus hay SLS** mà không xem đúng model ở Region/gói hiện hành.

### 24.1. Ước lượng headroom

Một policy network siết chặt giúp giảm rủi ro nhưng không nên làm cluster quá tải bởi proxy/sidecar/log collector. Đo:

```text
Kết quả cần so sánh:
  request latency p95/p99 trước và sau policy
  DNS lookup latency/error rate
  RDS/OSS/MQ connection success rate
  CNI datapath CPU/memory nếu có
  log ingest volume và chi phí
  số Pod Ready / error rate
```

Thực hiện load test có giới hạn trên staging, giữ workload tương tự trước/sau. Nếu thay nhiều thứ cùng lúc (CNI mode + networkpolicy + proxy + instance type), khó xác định nguyên nhân thay đổi hiệu năng.

### 24.2. Kiểm soát số lượng quy tắc

- Nhóm rule theo owner/service thay vì một manifest khổng lồ.
- Dùng labels ổn định, tránh Pod IP cố định.
- Không tạo hàng nghìn peer không cần thiết nếu có thể chuẩn hóa namespace/workload boundary.
- Tránh duplicate allows hoặc policy mồ côi sau khi xóa app.
- Review những ngoại lệ `0.0.0.0/0` theo thời hạn.
- Xác minh CNI version support và quota/performance limits khi số policy/endpoint lớn.

## 25. Đồ án nhỏ: phân đoạn mạng cho hệ thống order-service

**Đề bài:** Hệ thống SaaS trên Alibaba Cloud gồm:

- `web` ở namespace `shop-frontend`, được truy cập qua ALB.
- `order-api` Spring Boot ở namespace `shop-backend`.
- `order-worker` ở `shop-workers`, nhận message từ broker.
- RDS trong VPC chứa order metadata.
- OSS chứa hóa đơn và ảnh.
- Metrics/trace ở namespace `observability`.
- Các tenant cùng dùng API nhưng quyền dữ liệu được kiểm soát bởi ứng dụng.

Hãy thiết kế NetworkPolicy theo nguyên tắc **mặc định chặn, chỉ mở luồng cần thiết**.

### 25.1. Các đầu ra phải nộp

1. **Threat model:** Pod bị xâm nhập có thể gọi những dịch vụ nào trước/sau isolation?
2. **Dependency matrix:** source namespace/pod, destination, port/protocol, owner và business purpose.
3. **Preflight CNI:** chứng cứ ACK networking hỗ trợ policy, phiên bản và datapath.
4. **Policies:** default-deny theo namespace hoặc workload, ingress frontend→API, egress DNS, DB, MQ, OSS theo cơ chế thực tế.
5. **ALB plan:** phân biệt nguồn request, target health và luồng tới frontend; không mở ingress quá rộng theo phỏng đoán.
6. **Java security:** giải thích vì sao NetworkPolicy không thay JWT/role/tenant authorization.
7. **Observability:** metric, test connection, logs, alert và incident runbook.
8. **Rollout/rollback:** ai phê duyệt, canary ở đâu, điều kiện tự dừng rollout.
9. **Cost/operations:** tác động CNI/egress proxy/flow logging, review và dọn policies.
10. **Acceptance tests:** ít nhất 3 test ALLOW, 3 test DENY, một test DNS, một test RDS/OSS, một test policy drift.

### 25.2. Tình huống bắt lỗi trong đồ án

**Tình huống A:** frontend gọi API qua Pod IP thành công nhưng qua Service DNS thất bại. Phải tách lỗi name resolution, Service endpoints, ClusterIP/NAT và policy enforcement.

**Tình huống B:** `order-api` gọi RDS thành công trước khi áp default-deny, sau đó timeout. Không mở toàn Internet; kiểm tra đúng egress path, RDS endpoint/SG và khả năng IP thay đổi.

**Tình huống C:** Pod `untrusted` vẫn gọi được `order-api` khi `backend-default-deny` đã tạo. Xem selector, policy union, CNI enforcement và hostNetwork exceptions.

**Tình huống D:** ALB chuyển target thành unhealthy sau policy. Xem ingress packet source thực, targetPort, health probe và security groups, không suy controller Pod là nguồn traffic.

**Tình huống E:** Worker cần upload OSS qua HTTPS, nhưng endpoint IP có thể đổi. Trình bày vì sao NetworkPolicy chuẩn không giải quyết tốt “allow FQDN”, đề xuất egress gateway/giải pháp được hỗ trợ và test failover.

**Tiêu chí đạt:** học viên chứng minh được bằng kết quả thực rằng policy **đúng selector**, **thực sự được CNI thực thi**, **chặn lưu lượng ngoài ý định**, **không làm hỏng DNS/ALB/RDS/OSS**, và có rollback/giám sát phù hợp.

## 26. Checklist triển khai production

- [ ] Đã xác định đúng ACK cluster, Kubernetes version, CNI mode và khả năng NetworkPolicy.
- [ ] Có test datapath chứng minh policy chặn/cho phép đúng, không chỉ tồn tại YAML.
- [ ] Dependency graph bao gồm DNS, ALB/ingress, RDS, OSS, MQ, logging và credential endpoints.
- [ ] Namespaces, workload labels và ownership được chuẩn hóa và được bảo vệ bằng RBAC/admission.
- [ ] Có default-deny phù hợp ở ingress và egress theo mức triển khai.
- [ ] Mỗi allow rule nêu đúng source, destination, protocol, port và lý do nghiệp vụ.
- [ ] Đã review phép AND/OR của `namespaceSelector` và `podSelector`.
- [ ] Không có allow rộng do policy khác tạo ra ngoài dự kiến.
- [ ] DNS rule được kiểm tra với CoreDNS hoặc NodeLocal DNS theo triển khai thực.
- [ ] Service/ClusterIP/NAT behavior đã kiểm tra theo datapath ACK.
- [ ] Traffic ALB và health probes đã được xác minh từ nguồn thực.
- [ ] Egress RDS/OSS không dựa vào IP giả định hoặc wildcard không kiểm soát.
- [ ] VPC Security Groups, routes, NAT và RDS allowlist phối hợp với NetworkPolicy.
- [ ] Spring Security, RAM/STS và quyền database vẫn thực thi độc lập.
- [ ] HostNetwork, privileged Pod, node metadata và CNI exceptions đã được đánh giá.
- [ ] Có test Pod cùng/khác node, với namespace không được phép và Pod label khác.
- [ ] Có synthetic ALLOW/DENY probes và cảnh báo lỗi sau rollout.
- [ ] Mỗi policy có owner, version, mục đích, test và kế hoạch rollback.
- [ ] GitOps/IaC quản lý manifest, quyền chỉnh sửa policy bị giới hạn.
- [ ] Rollout theo namespace/canary, không bật deny-all cả cluster đột ngột.
- [ ] Đã đánh giá CPU/latency, flow logs và chi phí egress/monitoring.
- [ ] Có runbook khẩn cấp không cần tạo public backdoor.
- [ ] Sau nâng cấp ACK/CNI/node pool, chạy lại bài test NetworkPolicy.

## 27. Câu hỏi ôn tập

1. Vì sao chỉ tách workload thành hai namespace không bảo đảm network isolation?
2. NetworkPolicy khác VPC Security Group và Spring Security như thế nào?
3. Khi nào một Pod trở thành ingress-isolated hoặc egress-isolated?
4. Vì sao `default-deny` không phủ quyết được allow rule từ policy khác?
5. Trong `from`, một peer gồm cả `namespaceSelector` và `podSelector` có quan hệ AND hay OR?
6. Vì sao viết chúng thành hai phần tử `from` riêng có thể mở quyền rộng hơn?
7. Một policy không khai báo ingress/egress rules nhưng có `policyTypes: [Ingress, Egress]` có tác động gì?
8. Muốn web gọi order-api khi cả hai bên đã có default-deny, cần allow ở những hướng nào?
9. Vì sao `kubectl apply` thành công chưa đủ chứng minh ACK đang enforce policy?
10. Khi nào Pod không phân giải được Service DNS dù TCP8080 đã được allow?
11. NodeLocal DNSCache làm thay đổi những giả định nào về DNS peer?
12. NetworkPolicy có thể chọn Kubernetes Service theo tên trực tiếp không?
13. Vì sao `ipBlock` với một RDS IP có thể gây lỗi khi failover?
14. Trong NetworkPolicy chuẩn, có thể viết trực tiếp allow theo `oss-cn-...` hostname không?
15. Vì sao mở TCP443 tới `0.0.0.0/0` không đồng nghĩa chỉ cho phép OSS?
16. Kết nối được TCP8080 nhưng nhận HTTP403 có phải vì NetworkPolicy không?
17. Vì sao ALB controller Pod chưa chắc là nguồn của traffic ALB tới application Pod?
18. Dùng labels như `app=web` làm identity bảo mật có rủi ro gì?
19. `hostNetwork` và metadata service đặt ra giới hạn gì cho giả định policy?
20. Tại sao cần kiểm thử DENY từ Pod không tin cậy chứ không chỉ kiểm thử ALLOW?
21. Cách phối hợp Kubernetes NetworkPolicy với RDS allowlist và RAM OSS policy?
22. Nếu bật default-deny egress khiến SLS agent mất kết nối, cần điều tra theo những lớp nào?
23. Những metric nào giúp phát hiện policy làm tăng latency mà không cần vô hiệu bảo mật?
24. Khi rollout policy mới gây lỗi 503 ALB, cách rollback an toàn là gì?
25. Có nên dùng NetworkPolicy thay cho service-to-service mTLS và tenant authorization không? Vì sao?

## 28. Tài liệu chính thức cần đối chiếu

Để áp dụng thật, đọc đúng phiên bản Kubernetes và Alibaba Cloud ACK đang sử dụng:

- **Kubernetes — Network Policies:** API chuẩn, ingress/egress, isolation, additive semantics, selector, ipBlock và giới hạn với NAT.
- **Kubernetes — Namespaces, Services và EndpointSlices:** labels, Service discovery, ClusterIP routing và endpoints.
- **Kubernetes — RBAC, Admission Controllers và Pod Security:** bảo vệ quyền tạo Pod/đổi label/policy và hạn chế workload đặc quyền.
- **Kubernetes — DNS for Services and Pods:** CoreDNS/NodeLocal DNSCache, search domains và service naming.
- **Alibaba Cloud ACK — Networking / Terway / NetworkPolicy:** mode hỗ trợ, CNI plugin version, hạn chế thực thi, hướng dẫn bật và kiểm tra.
- **Alibaba Cloud ACK — ALB Ingress Controller / Service Load Balancing:** đường traffic tới backend, target health, Security Groups và load balancer integration.
- **Alibaba Cloud VPC / ECS Security Groups / NAT Gateway / Pod ENI:** routing, subnet/vSwitch, public/private endpoints và nguyên tắc network segmentation.
- **Alibaba Cloud RDS / OSS / RAM/STS / KMS:** egress endpoint, database allowlist, quyền object và credential tạm.
- **Alibaba Cloud monitoring / SLS / Prometheus:** network flow observability khi tính năng hỗ trợ, ứng dụng logs, alert và chi phí.
- **Spring Boot / Spring Security / Actuator:** health probes, authorization, timeout, Java client connections và bảo vệ endpoint nội bộ.

**Nguyên tắc cần nhớ:** NetworkPolicy mô tả **Pod nào được kết nối đến đâu ở lớp mạng**; CNI quyết định **quy tắc đó có được thực thi trên datapath hay không**; còn Spring Boot, RAM, RDS/OSS và các lớp cloud quyết định **ai được làm gì với dữ liệu**. Thiết kế tốt không chỉ chặn traffic ngoài ý muốn mà còn duy trì DNS, health checks, các dependency hợp lệ, giám sát và khả năng rollback.
