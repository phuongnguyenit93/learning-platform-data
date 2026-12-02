# Quy trình đánh giá bảo mật trước khi đưa hệ thống vào sử dụng

> **Chương:** Bảo vệ hạ tầng và ứng dụng  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Triển khai ứng dụng trên Alibaba Cloud với RAM, VPC, ECS, ACK, OSS, RDS, cân bằng tải, serverless và hệ thống sự kiện. Ví dụ xuyên suốt là ứng dụng đặt hàng Java/Spring Boot chạy trên ACK, dùng RDS lưu đơn hàng và OSS lưu hóa đơn.

## 1. Vì sao phải có security gate trước go-live?

Một ứng dụng vượt qua unit test và load test vẫn có thể gặp rủi ro nghiêm trọng khi đưa vào sử dụng: API cho phép người dùng xem đơn của người khác, bucket OSS vô tình công khai hóa đơn, RAM role có quyền quản trị toàn bộ tài khoản, container chạy với đặc quyền không cần thiết hoặc hệ thống không có cách khôi phục sau khi bị xóa dữ liệu.

**Đánh giá bảo mật trước go-live (pre-production security assessment)** là quy trình thu thập bằng chứng, xác định rủi ro, khắc phục điểm yếu và quyết định liệu một phiên bản cùng cấu hình hạ tầng cụ thể có thể phục vụ người dùng thật hay chưa. Quy trình này cần được thực hiện trên **đúng kiến trúc và các thay đổi dự kiến sẽ chạy ở production**. Kết quả scan ở laptop của lập trình viên không chứng minh cấu hình production an toàn.

Bài học thuộc module **CLOUD_PROVIDERS_ALIBABA**, nơi người học xây dựng, mở rộng, giám sát và kiểm soát chi phí của ứng dụng trên Alibaba Cloud. Mục tiêu là biến nguyên tắc bảo mật thành **quyết định phát hành có bằng chứng**, từ quản lý tài khoản và mạng VPC đến dịch vụ ứng dụng, dữ liệu, container và vận hành sự cố.

Sau bài, bạn có thể:

1. Xây dựng quy trình security review theo từng cổng kiểm soát và người chịu trách nhiệm.
2. Lập danh mục tài sản, đường đi dữ liệu, ranh giới tin cậy và threat model.
3. Đánh giá quyền RAM, mạng VPC, ECS/ACK, ALB/WAF, OSS, RDS và secrets.
4. Kết hợp kiểm tra source code, dependency, container image, IaC và DAST được cấp phép.
5. Định nghĩa tiêu chí go/no-go, xử lý phát hiện theo mức rủi ro và chấp nhận ngoại lệ có thời hạn.
6. Xác minh phát hiện, backup/restore, logging, alerting và kế hoạch rollback.
7. Lập hồ sơ bằng chứng đủ để người phê duyệt hiểu được phần việc đã kiểm tra và giới hạn của kết quả.

**Nguyên tắc xuyên suốt:** không có một nút bấm hoặc một dịch vụ bảo mật nào đủ để tuyên bố “an toàn tuyệt đối”. Kết quả đánh giá luôn gắn với phạm vi, thời điểm, phiên bản và bằng chứng được kiểm tra.

## 2. Phân định trách nhiệm và phạm vi

Alibaba Cloud quản lý phần hạ tầng thuộc trách nhiệm của nhà cung cấp; khách hàng vẫn phải bảo vệ danh tính, cấu hình tài nguyên, dữ liệu, mạng, hệ điều hành hoặc workload thuộc phần quản trị của mình, ứng dụng và quy trình vận hành. Phân định chi tiết phụ thuộc dịch vụ: ACK managed, ECS tự quản, Function Compute, RDS và OSS có mức quản trị khác nhau.

Ví dụ:

| Thành phần | Kiểm tra chủ yếu do đội triển khai chịu trách nhiệm |
|---|---|
| Tài khoản và RAM | MFA/SSO, quyền tối thiểu, vai trò ứng dụng, AccessKey, phân quyền quản trị |
| VPC, vSwitch, Security Group | Luồng vào/ra, public IP, subnet, NAT, rule không mở quá rộng |
| ALB / WAF | TLS, đường đi origin, chính sách chặn/rate limit, health check, logging |
| ECS | Bản vá OS, SSH/RDP, hardening, disk encryption, agent bảo vệ máy chủ |
| ACK | Kubernetes RBAC, namespace, workload identity, NetworkPolicy, securityContext, image, Secret |
| ACR / pipeline | Nguồn và danh tính image, kiểm tra dependency/image, quyền push/deploy, provenance |
| RDS | Quyền DB, mạng truy cập, TLS, backup/restore, audit, dữ liệu và credential |
| OSS | Bucket/Object Policy, Block Public Access, mã hóa, vòng đời dữ liệu, quyền truy cập |
| Ứng dụng Java | Authentication/authorization, validation, SSRF, injection, bảo vệ API, xử lý lỗi |
| Logging / monitoring | Audit trail, bảo vệ log, alert, retention, ứng phó sự cố |
| Dịch vụ tích hợp | STS/API key, quyền topic/queue, webhook signature, replay, dữ liệu xuất ra ngoài |

Một tính năng được nhà cung cấp hỗ trợ **không có nghĩa đã bật** trong tài khoản hoặc áp dụng cho mọi region/gói dịch vụ. Đánh giá cần xác minh trạng thái thực tế và phân biệt dịch vụ đã mua/đã kích hoạt với control đã vận hành đúng.

## 3. Quy trình tổng thể gồm bảy cổng

~~~mermaid
flowchart TD
    A["G0 — Xác định phạm vi và chủ sở hữu"] --> B["G1 — Tài sản, dữ liệu, kiến trúc và threat model"]
    B --> C["G2 — Kiểm tra cấu hình cloud và quyền"]
    C --> D["G3 — Kiểm thử ứng dụng, pipeline và dependency"]
    D --> E["G4 — Vận hành, log, backup và diễn tập khôi phục"]
    E --> F["G5 — Khắc phục, retest, đánh giá rủi ro tồn dư"]
    F --> G{"G6 — Quyết định go/no-go"}
    G -- "Go" --> H["Rollout có giám sát; theo dõi sau release"]
    G -- "No-go" --> I["Sửa lỗi và quay lại cổng liên quan"]
    I --> C
~~~

| Cổng | Kết quả bắt buộc | Người phối hợp |
|---|---|---|
| G0 — Intake | Phạm vi release, môi trường, owner, ngày go-live, dữ liệu, thay đổi | Product, engineering, operations, security |
| G1 — Risk discovery | Sơ đồ kiến trúc, luồng dữ liệu, asset inventory, threat model | Architect, security, data owner |
| G2 — Cloud baseline | Kết quả kiểm tra RAM/VPC/ACK/ECS/RDS/OSS/ALB và cấu hình bảo vệ | Cloud/platform, security |
| G3 — Application assurance | SAST, SCA, secret scan, image/IaC scan, API tests, DAST có phạm vi | Engineering, AppSec, QA |
| G4 — Operational readiness | Audit logs, alerts, backup restore proof, incident response, rollback drill | SRE/platform, DBA, security |
| G5 — Remediation | Danh sách findings, risk owner, bằng chứng retest, exception nếu có | Engineering, security, risk owner |
| G6 — Release decision | Quyết định có điều kiện, approver, phiên bản và ngày hiệu lực | Release owner, security approver, operations |

Cổng kiểm soát có thể được tự động hóa từng phần trong CI/CD nhưng luôn cần người chịu trách nhiệm đối với rủi ro tồn dư. Mỗi phát hiện phải được liên kết với **tài sản, phiên bản, mức độ ảnh hưởng và bằng chứng**, tránh một bảng checklist chỉ gồm những ô được đánh dấu.

## 4. G0 — Xác định phạm vi của cuộc đánh giá

### 4.1. Bắt đầu từ câu hỏi sản phẩm

Ghi rõ:

- Release nào? Git commit, image digest, artifact version, Terraform/ROS template hoặc deployment revision.
- Môi trường nào? Tài khoản Alibaba Cloud, region, VPC, cluster ACK/ECS, namespace, domain, môi trường staging/production.
- Ai sử dụng? Khách hàng Internet, nhân viên, đối tác, tài khoản quản trị, máy hoặc dịch vụ nội bộ.
- Dữ liệu nào? Email, tên, số điện thoại, hóa đơn, hồ sơ cá nhân, thông tin giao dịch, dữ liệu khóa bí mật.
- Các điểm vào? ALB, API, trang quản trị, webhook, queue consumer, OSS signed URL, giao diện nội bộ.
- Các dependency? RDS, Tair/Redis, OSS, SMS/Email service, đối tác thanh toán, DNS, quản lý secret.
- Thay đổi quan trọng? Mở public endpoint mới, thêm RAM role, đổi bucket policy, thêm kết nối cross-VPC, nâng JDK/OS, bật WAF, thay mô hình đăng nhập.
- Có những ràng buộc pháp lý/hợp đồng hoặc chính sách tổ chức nào về khu vực dữ liệu, retention, audit và kiểm thử?

### 4.2. Danh mục tài sản mẫu

| Asset | Mức nhạy cảm | Tiếp xúc Internet | Owner | Rủi ro chính |
|---|---|---|---|---|
| public-checkout-api | Cao | Có, qua ALB | Checkout team | Broken access control, abuse, DoS |
| order-db RDS | Rất cao | Dự kiến không | DBA/platform | Lộ dữ liệu, quyền DB quá rộng, mất dữ liệu |
| invoice-private OSS | Rất cao | Không truy cập ẩn danh | Billing team | Public bucket, signed URL không kiểm soát |
| ACK cluster/namespace | Cao | API quản trị hạn chế | Platform | RBAC quá rộng, privileged container |
| ACR repository | Cao | Theo chính sách | DevOps | Image bị thay thế, dependency dễ bị khai thác |
| ActionTrail/SLS | Cao | Truy cập quản trị | Security/SRE | Thiếu audit, sửa/xóa log, lộ dữ liệu log |

**Kết quả G0:** một tài liệu phạm vi xác định rõ môi trường và các asset **trong** và **ngoài** cuộc đánh giá. Nếu tích hợp thanh toán do đối tác sở hữu, không tự ý thực hiện kiểm thử trên hệ thống của đối tác khi chưa có phạm vi và giấy phép phù hợp.

## 5. G1 — Phân loại dữ liệu, ranh giới tin cậy và threat model

### 5.1. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    B["Trình duyệt Internet"] -->|"HTTPS"| W["WAF / ALB"]
    W -->|"HTTPS / quy tắc ingress"| A["ACK checkout-api"]
    A -->|"TLS, credential giới hạn"| R[("RDS đơn hàng")]
    A -->|"STS/RAM role"| O[("OSS hóa đơn riêng tư")]
    A -->|"HTTP nội bộ"| I["inventory-api"]
    A -->|"Sự kiện ký/xác thực"| Q["Queue / worker"]
    ADM["Nhân viên vận hành"] -->|"SSO/MFA, RBAC"| MGMT["Console / CI-CD / ACK API"]
    MGMT --> A
~~~

Đánh dấu **trust boundaries**: Internet → ALB, ALB → Pod, Pod → RDS/OSS, tài khoản vận hành → control plane, service → đối tác. Ở mỗi ranh giới, phải trả lời nguồn gọi là ai, xác thực bằng gì, được làm gì, thông tin nào được truyền và có log kiểm chứng hay không.

### 5.2. STRIDE và tài sản cần bảo vệ

STRIDE là cách gợi mở các nhóm mối đe dọa:

| Nhóm | Ví dụ tại checkout | Control và cách xác minh |
|---|---|---|
| Spoofing — giả danh | Token giả, danh tính RAM bị lộ | Verify issuer/audience/signature, MFA, role ngắn hạn, kiểm thử token sai |
| Tampering — sửa đổi | Sửa giá trong request hoặc webhook | Tính giá server-side, kiểm tra chữ ký webhook, test thao tác sửa |
| Repudiation — chối bỏ | Không truy được người đổi Security Group | ActionTrail, SLS audit và identity của người thay đổi |
| Information Disclosure — lộ dữ liệu | Đọc hóa đơn của người khác trên OSS | Quyền object-level, private bucket, signed URL giới hạn, kiểm thử chéo tenant |
| Denial of Service — làm gián đoạn | API không có rate limit, request quá lớn | WAF/ALB rate control, timeout, quota, load test có kiểm soát |
| Elevation of Privilege — leo thang | ServiceAccount có cluster-admin | RBAC theo namespace/resource, kiểm tra quyền hiệu lực |

Threat model phải xét cả các vấn đề không gói gọn trong STRIDE: rủi ro chuỗi cung ứng, insider risk, lỗi khôi phục, phụ thuộc bên thứ ba và việc không đáp ứng quy định dữ liệu.

### 5.3. Từ threat model sang test

Mỗi đường tấn công có tính khả thi phải tạo ra một kiểm tra và bằng chứng. Ví dụ:

~~~text
Threat ID: T-INV-01
Asset: Hóa đơn khách hàng trong OSS
Threat: Người dùng A tải hóa đơn của người dùng B
Entry point: GET /api/invoices/{id}/download
Control: API kiểm tra owner/tenant; OSS private; URL ký ngắn hạn
Negative test: A thử yêu cầu invoice thuộc B
Expected: 403 hoặc 404 an toàn; không trả dữ liệu/href
Evidence: Test result + API response đã ẩn dữ liệu
Owner: Billing backend
~~~

**Nguyên tắc:** dữ liệu khách hàng, khóa ký và tài khoản production không được đưa vào bộ test; dùng dữ liệu test và quyền được cấp cho môi trường đánh giá.

## 6. G2 — Đánh giá tài khoản và phân quyền Alibaba Cloud RAM

### 6.1. Kiểm tra danh tính quản trị

- Tài khoản Alibaba Cloud chính không được dùng cho thao tác hằng ngày. Tổ chức có account owner và phương án khôi phục truy cập được quản lý chặt chẽ.
- Người vận hành truy cập bằng RAM user/role, SSO hoặc cơ chế danh tính tổ chức; áp dụng MFA theo chính sách.
- Quyền quản trị được tách khỏi quyền đọc logs, deploy, vận hành DB và xử lý sự cố.
- Tài khoản nghỉ việc/không còn vai trò được vô hiệu hóa, quyền quản trị tạm thời có hạn.
- Kiểm tra IAM/RAM policies theo **least privilege**: chỉ thao tác, tài nguyên và điều kiện thực sự cần.

### 6.2. Phân biệt RAM role, STS và AccessKey

Ứng dụng trên ECS/ACK nên ưu tiên **credential tạm thời qua role và STS** với phạm vi quyền tối thiểu khi kiến trúc và dịch vụ hỗ trợ. Không hard-code AccessKey lâu dài trong Java, Docker image, Helm values hoặc repository. Nếu bắt buộc có AccessKey lâu dài, xác định chủ sở hữu, chính sách rotation, nơi lưu secrets và cơ chế thu hồi.

Một quyền rất đáng nghi là policy cấp **mọi hành động (Action bằng dấu sao) trên mọi tài nguyên (Resource bằng dấu sao)** hoặc service dùng **AdministratorAccess**. Không thể kết luận từ tên policy; phải kiểm tra **quyền hiệu lực**, trust policy, các policy gắn ở tài nguyên, và cơ chế assume role.

**Lưu ý:** ký tự * trong RAM policy mang nghĩa wildcard; ví dụ này chỉ giải thích một anti-pattern. Khi áp dụng quyền thực tế, dùng tài liệu RAM cho đúng action/resource ARN và region.

### 6.3. Bằng chứng cần lưu

| Control ID | Cần xác minh | Bằng chứng chấp nhận |
|---|---|---|
| ID-01 | Console admin có MFA/SSO, role vận hành rõ ràng | Ảnh cấu hình/biên bản đã xóa thông tin nhạy cảm |
| ID-02 | CI/CD deploy role không được quyền sửa audit trail | Policy effective và negative permission test |
| ID-03 | Workload truy cập OSS qua role tạm thời phù hợp | Kiến trúc identity + test GetObject được phép và PutBucketPolicy bị từ chối |
| ID-04 | Không có root AccessKey nhúng vào dịch vụ | Báo cáo secret scan, rà soát workload credential |
| ID-05 | Có thể thu hồi/làm mới secret theo quy trình | Biên bản rotation/redeploy lab |

**Chú ý:** không đưa AccessKey Secret, JWT, cookie, private key hoặc bản chụp giao diện có dữ liệu nhạy cảm vào hồ sơ kiểm tra.

## 7. G2 — Kiểm tra mạng VPC, ingress và biên Internet

### 7.1. Thiết kế bề mặt tấn công

Đánh dấu mọi resource có public IP, EIP, ALB listener, cửa quản trị, NAT gateway, kết nối VPN/PrivateLink, kết nối sang đối tác và đường đi tới database.

- RDS, Redis/Tair, Pod quản trị và node ACK không nên có điểm vào Internet nếu nghiệp vụ không yêu cầu.
- Security Group chỉ mở port cần thiết từ nguồn xác định; không mở SSH/RDP từ **0.0.0.0/0** trong môi trường quản trị thông thường.
- VPC, vSwitch và route table phải thể hiện rõ public/private segments; egress được kiểm soát theo nhu cầu.
- NetworkPolicy có thể cô lập lưu lượng pod-to-pod trong ACK nếu CNI/cluster hỗ trợ và policy được thực thi. Security Group và NetworkPolicy hoạt động ở hai tầng khác nhau; cần kiểm tra cả hai.
- ALB/Ingress nên áp dụng TLS, redirect HTTP nếu phù hợp, certificate hợp lệ, rate limits/WAF rules khi cần và không làm lộ cổng origin.
- Dịch vụ chỉ dùng nội bộ cần kiểm tra DNS, route và quyền truy cập từ các VPC/namespace ngoài phạm vi.

### 7.2. Kiểm tra WAF và chống DDoS

Alibaba Cloud Web Application Firewall có thể kiểm tra HTTP/HTTPS, giám sát hoặc chặn request theo rule. Trước go-live:

1. Xác nhận chính xác domain/ALB/endpoint nào đi qua WAF.
2. Kiểm tra rule SQL injection/XSS, bot, IP reputation và rate limiting có phù hợp hành vi ứng dụng.
3. Thử các yêu cầu hợp lệ có payload đặc biệt để tránh false positive chặn khách hàng thật.
4. Rà soát rule allowlist/bypass, nguồn truy cập origin có thể đi vòng qua WAF không.
5. Xác định cách quan sát request bị chặn và cách rollback cấu hình WAF.
6. Với dịch vụ có nguy cơ DDoS, kiểm tra năng lực bảo vệ/giới hạn sử dụng được kích hoạt phù hợp, đồng thời lên phương án vận hành khi lưu lượng tăng.

**WAF không thay cho kiểm tra phân quyền đối tượng (BOLA/IDOR) hay logic nghiệp vụ**. Một request API có cú pháp hợp lệ vẫn có thể đọc dữ liệu người khác nếu backend thiếu authorization.

### 7.3. Bằng chứng mạng

Lưu sơ đồ luồng kết nối được phê duyệt, snapshot các Security Group/NACL/NetworkPolicy, cấu hình listener/route, kết quả kiểm tra từ các vùng có/không có quyền. Bất kỳ cổng ngoài danh sách cho phép nào cũng cần ticket và owner xử lý.

## 8. G2 — Kiểm tra compute, container và workload

### 8.1. ECS và OS

- Hệ điều hành và runtime còn được hỗ trợ; có kế hoạch vá lỗi đã biết.
- Chặn đăng nhập quản trị trực tiếp không cần thiết; SSH/RDP qua kênh vận hành được kiểm soát và có audit.
- Không sử dụng tài khoản dùng chung, mật khẩu yếu hoặc quyền sudo không rõ chủ sở hữu.
- Đĩa/dữ liệu nhạy cảm được mã hóa nếu thuộc yêu cầu; khóa và quyền truy cập khóa được quản lý riêng.
- Bật agent/baseline kiểm tra như Alibaba Cloud Security Center tùy gói sử dụng; xem cả phát hiện đang mở và quá trình xử lý.
- Kiểm soát outbound network và metadata credential; tránh để ứng dụng truy cập endpoint metadata thay người dùng một cách không kiểm soát.

### 8.2. ACK và Kubernetes

Các control quan trọng:

| Lớp | Tiêu chí kiểm tra | Tác động nếu sai |
|---|---|---|
| Cluster API | API endpoint, authn/authz, access list, audit | Chiếm quyền điều khiển cluster |
| RBAC | Role/ClusterRole, RoleBinding, service accounts | Pod chiếm quyền đọc Secret hoặc tạo workload mới |
| Namespace | Tách production và non-production, quota | Lan truyền ảnh hưởng giữa môi trường |
| NetworkPolicy | Ingress/egress cần thiết, thử từ Pod khác | Lateral movement giữa dịch vụ |
| Pod Security | Tránh privileged/root, hostNetwork/hostPath không cần, capabilities giới hạn | Container breakout/host access |
| Image | Image từ registry tin cậy, quét lỗ hổng, digest bất biến | Chạy code bị thay thế hoặc có CVE |
| Secrets | Secret backend/CSI phù hợp, quyền đọc hạn chế, không log | Lộ thông tin xác thực |
| Resource guardrails | Requests/limits, quotas, probe, restart policy | Dễ DoS tài nguyên và lỗi vận hành |
| Node | Patch OS/container runtime, identity, giới hạn node access | Chiếm quyền node hoặc thông tin cluster |

Đọc thông tin hiện có bằng các lệnh **chỉ đọc** (trong phạm vi cluster được cấp phép):

~~~bash
kubectl -n production get deployments -o wide
kubectl -n production get serviceaccounts
kubectl -n production get rolebindings
kubectl -n production get networkpolicies
kubectl -n production get pods -o wide
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Để xem manifest đã áp dụng cho một workload cụ thể:

~~~bash
kubectl -n production get deployment checkout-api -o yaml
~~~

**Cẩn thận:** output của manifest có thể chứa biến môi trường hoặc đường dẫn nhạy cảm; chỉ lưu vào kho bằng chứng đã kiểm soát và che thông tin cần thiết. Không xuất toàn bộ Secret data sang file chia sẻ hoặc báo cáo. Các lệnh trong bài mang tính hướng dẫn, không yêu cầu người học chạy trên hệ thống production ngoài quyền được giao.

### 8.3. Ví dụ cấu hình bảo vệ Pod

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: checkout-api
          image: registry.example.com/team/checkout-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Đây là **manifest minh họa**, image digest chỉ là placeholder, không chạy được nếu chưa thay bằng image thật. Nếu ứng dụng cần ghi file tạm, phải cấp volume tạm phù hợp hoặc điều chỉnh thiết kế trước khi bật readOnlyRootFilesystem. Tùy workload, một số Pod cần ServiceAccount token để dùng workload identity; trường **automountServiceAccountToken: false** không phù hợp khi token cần thiết, khi đó phải dùng identity tối thiểu và kiểm soát mount.

Pod hardening không tự chứng minh cluster an toàn. Cần kiểm tra RBAC, network path, storage và khả năng vận hành của Pod khi cấu hình các giới hạn này.

## 9. G2 — Kiểm tra dữ liệu, OSS, RDS và secrets

### 9.1. OSS: chống lộ dữ liệu công khai

Với bucket chứa hóa đơn hoặc hồ sơ khách hàng:

- Kiểm tra **Block Public Access** ở account/bucket/access point nếu dữ liệu không cần truy cập ẩn danh.
- Kiểm tra cả bucket ACL, object ACL, bucket policy và RAM policy; không chỉ nhìn một thiết lập.
- Cấp quyền GetObject/PutObject theo prefix/tài nguyên hoặc điều kiện phù hợp, không dùng quyền quản trị bucket tràn lan.
- URL ký tạm thời cần có thời hạn hợp lý và kiểm tra owner/tenant **trước khi cấp URL**.
- Kiểm tra mã hóa phía máy chủ, khóa sử dụng, kiểm soát phiên bản/vòng đời lưu trữ và lưu log truy cập khi cần.
- Kiểm thử quyền từ người dùng hợp lệ và người dùng không sở hữu đối tượng.

**Phân biệt:** Private bucket + signed URL chỉ bảo vệ object nếu API cấp URL kiểm tra quyền đúng. Nếu backend ký URL cho bất cứ objectId nào khách hàng gửi, vẫn có lỗ hổng truy cập chéo.

### 9.2. RDS và database

- RDS chạy trong mạng/phạm vi truy cập đã xác định, không mở public endpoint nếu không cần.
- Tài khoản ứng dụng không có quyền DDL, tạo user hay quyền admin khi chỉ cần CRUD giới hạn.
- DB migration dùng tài khoản/quy trình riêng, được xét duyệt trước deploy.
- Kết nối được mã hóa khi yêu cầu; xác minh certificate và không bỏ kiểm tra TLS một cách tùy tiện.
- Dữ liệu nhạy cảm được mã hóa at-rest theo chính sách và kiểm soát quyền với KMS nếu sử dụng.
- Backup tự động, snapshot, lưu trữ theo yêu cầu, thử restore trên môi trường cô lập.
- Cấu hình retention và audit DB phù hợp với khối lượng dữ liệu, chi phí và yêu cầu kiểm soát.
- Không lưu credential DB trong repository, image, access log hoặc exception message.

### 9.3. KMS và thông tin bí mật

**KMS/Secrets Manager**, cùng các cơ chế tích hợp ACK/ECS phù hợp, giúp kiểm soát vòng đời secret. Trước go-live cần xác minh:

1. Secret có owner và nơi lưu được quản lý; không tồn tại bản sao ngoài ý muốn.
2. Workload chỉ truy cập secret cần thiết.
3. Secret truyền/đọc qua kênh bảo vệ và không bị in ra stdout/log.
4. Có quy trình thay secret mà không làm hệ thống ngừng hoạt động không cần thiết.
5. Có thể thu hồi credential bị lộ, thay khóa và xác minh ứng dụng sử dụng credential mới.
6. KMS key policy và quyền decrypt chỉ thuộc đúng principal.

**Kubernetes Secret không tự động đảm bảo an toàn trước mọi người có quyền đọc API hoặc lưu trữ control plane.** Cần kết hợp Kubernetes RBAC, cấu hình encryption at-rest của cluster, cơ chế secret store và quyền truy cập node phù hợp.

## 10. G3 — Đánh giá mã nguồn và API của ứng dụng

### 10.1. Những nhóm lỗi ưu tiên

Dùng OWASP Top 10 và OWASP API Security Top 10 như danh mục tham khảo; thứ tự ưu tiên thực tế dựa trên threat model và dữ liệu của ứng dụng.

| Loại lỗi | Ví dụ | Bằng chứng cần có |
|---|---|---|
| Broken Object Level Authorization | Người A xem đơn/hóa đơn người B | Negative test chéo user/tenant trả từ chối |
| Broken Authentication | Chấp nhận JWT sai chữ ký/issuer/audience | Test token bị thay đổi, hết hạn, sai quyền |
| Excessive Data Exposure | Response chứa thông tin không cần thiết | Schema allowlist/DTO test |
| Injection | Truy vấn SQL ghép input hoặc template nguy hiểm | SAST review + test query parameterized |
| SSRF | API tải URL do client cấp, truy cập mạng nội bộ | Allowlist destination, kiểm soát redirect/DNS/egress |
| XSS/CSRF | HTML không escape hoặc cookie auth không có CSRF protection | Security test theo loại client/session |
| File Upload | Tải tệp thực thi/độc hại lên OSS rồi public | Kiểm tra type/size, scan, quarantine, private ACL |
| Rate limit/DoS | Gửi quá nhiều request lớn/đắt | Thử giới hạn trên staging |
| Insecure Configuration | CORS mở rộng, actuator công khai, debug lỗi | Config review + endpoint scan |
| Sensitive Data Exposure | Logs chứa JWT/PII/DB password | Secret scan, logging test và quyền đọc log |

Tập trung vào logic nghiệp vụ có giá trị cao: đặt hàng, hoàn tiền, phân quyền hóa đơn, quản lý tenant, thao tác tài chính và endpoint admin.

### 10.2. Ví dụ Spring Security: chặn mặc định

Đây là một khung tham khảo cho Spring Boot 3.x + Spring Security 6 dùng OAuth2 Resource Server với JWT. Cần cấu hình dependency và issuer-uri phù hợp với IdP của dự án.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/actuator/health/liveness",
                    "/actuator/health/readiness")
                .permitAll()
                .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt())
            .csrf(csrf -> csrf.disable())
            .build();
    }
}
~~~

**Quan trọng trước khi áp dụng:**

- Cấu hình trên giả định **REST API không sử dụng cookie để xác thực**. Nếu có session/cookie hoặc browser flow phụ thuộc cookie, không được tắt CSRF một cách máy móc.
- Kiểm tra JWT **issuer, signature, expiration** và **audience** phù hợp ứng dụng; audience validation có thể phải cấu hình thêm tùy framework/IdP.
- OAuth scope chỉ là một lớp; API **GET /api/orders/{id}** vẫn cần kiểm tra đơn đó có thuộc user/tenant hay không. Scope **orders.read** không cho phép đọc mọi đơn.
- Health endpoint được cho phép công khai trong ví dụ; ở hệ thống thật có thể giới hạn tại ingress/network và xác định có cần expose ra Internet hay không.
- CORS, security headers, mTLS ở nội bộ và authentication của actuator/metrics cần được thiết kế riêng theo topology.
- Không copy mã này nếu ứng dụng không dùng OAuth2 JWT; hãy thay bằng cấu hình phù hợp cơ chế auth thật.

### 10.3. Negative tests quan trọng

Bên cạnh happy path, kiểm tra tối thiểu:

1. Request không có token, token hết hạn, token giả, sai issuer/audience.
2. User A gửi ID tài nguyên thuộc user B; API phải từ chối và không trả dữ liệu.
3. User có read scope thử thao tác write/admin.
4. Input quá dài, kiểu sai, content-type sai, JSON lạ hoặc có trường không được cho phép.
5. Upload tệp vượt kích thước, giả content-type, tên tệp nguy hiểm, yêu cầu tải tệp trái quyền.
6. Rate limit cho anonymous/authenticated client và khả năng xử lý request lớn.
7. CORS từ origin không được phép; CSRF với luồng dùng cookie.
8. Thông báo lỗi không lộ stack trace, SQL, secret, file path hoặc cấu trúc mạng.
9. Tác vụ nền/webhook không chấp nhận bản tin replay hoặc chữ ký sai.
10. Khi RDS/OSS/IdP lỗi, API thất bại an toàn thay vì bỏ kiểm tra quyền.

Thực hiện test trên môi trường đã được phép và dùng dữ liệu tạo riêng. DAST/pentest cần phạm vi, lịch, tỷ lệ request và người phụ trách được xác nhận để tránh làm ảnh hưởng các hệ thống khác.

## 11. G3 — Kiểm tra chuỗi cung ứng và CI/CD

### 11.1. Những cổng kiểm tra tự động

| Control | Kiểm tra | Phần bằng chứng |
|---|---|---|
| SAST | Lỗ hổng patterns ở mã nguồn | Báo cáo theo commit, findings đã triage |
| SCA / dependency scanning | CVE trong thư viện Java và transitive dependencies | SBOM, danh sách dependency và bản vá |
| Secret scanning | Secret/API Key/private key trong repo/history, build artifacts | Báo cáo sạch hoặc bằng chứng thu hồi secret |
| Container image scan | Package OS/JDK, ứng dụng, malware/config theo công cụ | Image digest và scan report |
| IaC scan | Security Group, RAM policy, OSS public, DB Internet, Kubernetes privilege | Diff cấu hình và phát hiện theo tài nguyên |
| Unit/integration security tests | Authentication, object authorization, input validation | Test result thuộc version release |
| DAST / authorized penetration test | Lỗi runtime và API | Báo cáo scope, thời gian, findings và retest |
| License/provenance | Nguồn dependency, bản quyền, nguồn artifact | SBOM, artifact provenance, policy review |

**Mã nguồn sạch không có nghĩa image sạch.** Một JDK/base image đã lỗi thời hoặc thư viện transitive có lỗ hổng vẫn cần xử lý. Ngược lại, một CVE được scanner báo có thể chưa khai thác được trong kiến trúc thực tế; phải triage theo mức exposure, khả năng khai thác, mức quan trọng dữ liệu và biện pháp bù trừ.

### 11.2. Các điều kiện build/deploy

- Pipeline dùng **quyền deploy tạm thời/tối thiểu**, không giữ root AccessKey.
- Branch/tag release được bảo vệ, thay đổi vào production có review thích hợp.
- Image được tham chiếu bằng **digest bất biến** ở môi trường cần audit; không dựa vào tag có thể bị ghi đè mà thiếu kiểm chứng.
- Scan và SBOM gắn với **chính image digest** sẽ deploy, không gắn với image chưa rõ phiên bản.
- Mọi kết quả scan có timestamp, tool version, rule set, false positives được duyệt và ticket xử lý.
- Secrets không in vào CI logs hoặc artifact đầu ra.
- Thay đổi Terraform/ROS/Helm/Kustomize có diff được review; production drift được phát hiện bằng policy/control phù hợp.
- Nếu dùng canary/blue-green, có tiêu chí tự động dừng/rollback khi tỷ lệ lỗi hoặc metrics vượt ngưỡng.

### 11.3. Không coi scanner là sự phê duyệt cuối

Một rule SAST có thể bỏ qua lỗi phân quyền liên quan đến quan hệ người dùng–đơn hàng. Một image scanner có thể không biết Security Group đang mở ra Internet. DAST có thể không chạm đến queue, backup hay token STS. Vì vậy G3 phải kết hợp kiểm thử thủ công có mục tiêu, threat model và đánh giá runtime.

## 12. G4 — Audit, phát hiện sự cố và giám sát

### 12.1. ActionTrail, Cloud Config, Security Center và SLS

Trước go-live cần kiểm tra:

- **ActionTrail:** có thể theo dõi các thao tác control plane, ai đổi RAM policy, Security Group, OSS bucket policy hay cấu hình cloud. Nếu cần lưu lâu hơn lịch sử truy vấn mặc định, phải cấu hình trail và delivery tới SLS/OSS theo retention.
- **Cloud Config:** nếu dùng, có các quy tắc/đánh giá tuân thủ cấu hình (ví dụ public resource, mã hóa, audit trail) và quy trình xử lý noncompliant.
- **Security Center:** khả năng phát hiện lỗ hổng, baseline host/container và các cảnh báo an ninh phù hợp gói đã bật.
- **SLS:** logs ứng dụng, access logs, WAF/ALB logs (khi tích hợp), quyền đọc hạn chế và retention chính sách.
- **ARMS / Managed Service for Prometheus / CloudMonitor:** error rate, latency, Pod restarts, RDS/OSS errors, tài nguyên và thay đổi hệ thống.

**Lưu ý quan trọng:** ActionTrail có phạm vi management events; **data events không mặc định được ghi cho mọi thao tác** và có thể cần cấu hình trail/ghi nhận riêng theo loại dịch vụ. Không nhầm “bật ActionTrail” với “đã lưu mọi thao tác đọc object của OSS”.

### 12.2. Các cảnh báo phải có hành động

| Alert | Nguồn | Hành động ban đầu |
|---|---|---|
| Quyền RAM thay đổi bất thường | ActionTrail / đánh giá chính sách | Xác minh actor, lý do, ticket thay đổi |
| Bucket OSS trở nên public trái chính sách | Cloud Config / OSS configuration check | Chặn public access, đánh giá dữ liệu lộ |
| Đăng nhập quản trị bất thường | RAM/ActionTrail và nguồn bảo mật | Khóa/thu hồi credential theo quy trình |
| WAF chặn tăng đột biến | WAF logs/metrics | Phân biệt tấn công và false positive |
| Java API 5xx/latency tăng | ARMS/Prometheus | Xác minh tác động người dùng và trace |
| Container vulnerability mới nghiêm trọng | Security Center/image scanning | Triage exposure và lên kế hoạch vá |
| Mất audit logging hoặc ingestion delay | Collector/ActionTrail/SLS | Khôi phục pipeline, ghi nhận khoảng dữ liệu thiếu |

Một alert hiệu quả phải có **owner, thời gian phản ứng, dashboard, runbook, escalation path** và điều kiện đóng. Không nên gửi mọi cảnh báo đến một hộp thư không có người trực.

### 12.3. Test giám sát trước release

Phát sinh một sự kiện vô hại có kiểm soát trong staging (ví dụ một lần đăng nhập thất bại hoặc truy cập bị từ chối), rồi xác minh event có xuất hiện ở nguồn log đúng, có correlation ID/trace ID cần thiết và alert hoạt động theo kỳ vọng. Đảm bảo log không chứa JWT, AccessKey Secret, dữ liệu hóa đơn thật hoặc thông tin thanh toán.

## 13. G4 — Backup, restore, liên tục kinh doanh và rollback

**Có backup** là điều kiện cần, **restore thành công** mới là bằng chứng năng lực khôi phục. Những tình huống cần thử:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| RDS | Backup/snapshot có hợp lệ, restore trong RTO, dữ liệu đúng tại RPO? |
| OSS | Có versioning/replication/lifecycle phù hợp, có thể phục hồi object bị xóa hoặc ghi đè? |
| Cấu hình cloud | Terraform/ROS/manifest và secrets được quản lý để tái tạo không? |
| ACK | Nếu deploy lỗi, rollback tới image/config cũ có hoạt động? |
| Credential | Nếu secret bị lộ, có cách thu hồi/rotate an toàn không? |
| Region/VPC | Nếu mất dependency/region, có cách giảm tác động đúng mức kinh doanh? |
| Audit | Log quan trọng có retention/quyền truy cập khi xảy ra incident không? |

**RPO (Recovery Point Objective)** là mức mất dữ liệu theo thời gian tối đa có thể chấp nhận; **RTO (Recovery Time Objective)** là thời gian phục hồi mục tiêu. Ví dụ RPO = 15 phút và RTO = 2 giờ **chỉ là giả định học tập**; không coi đây là cam kết mặc định của RDS/OSS/ACK.

Điều cần thu thập cho G4: thời gian thực tế khi restore bản backup thử, kiểm tra tính toàn vẹn dữ liệu, các dependency bị ảnh hưởng, log thao tác, quyết định failover/rollback và người có quyền thực hiện.

Nếu test phục hồi yêu cầu hành động có nguy cơ phá hủy dữ liệu, phải dùng môi trường cô lập với dữ liệu test hoặc bản sao phục hồi phù hợp; không thao tác trực tiếp trên dữ liệu production đang hoạt động.

## 14. G5 — Xếp hạng rủi ro, khắc phục và retest

### 14.1. Không chỉ nhìn điểm CVSS

Một lỗ hổng có CVSS cao nhưng không nằm trên bề mặt truy cập của hệ thống có thể có rủi ro thực tế khác với lỗi phân quyền không có CVE nhưng cho phép đọc toàn bộ hóa đơn khách hàng. Phải xét:

- Tài sản/dữ liệu bị ảnh hưởng và mức nhạy cảm.
- Có tiếp xúc Internet, đối tác, mạng nội bộ hay chỉ môi trường cô lập không.
- Khả năng khai thác, điều kiện tấn công, PoC hoặc bằng chứng thực tế.
- Quyền cần để khai thác và khả năng lan sang tài sản khác.
- Tác động đến bí mật, toàn vẹn, sẵn sàng và người dùng.
- Control bù trừ đang **thực sự hoạt động** hay chỉ nằm trong tài liệu.
- Cơ hội phát hiện và khả năng phục hồi/thu hồi credential.

### 14.2. Ma trận xử lý phát hiện

| Mức ưu tiên nội bộ | Ví dụ | Quyết định trước go-live |
|---|---|---|
| **P0 — Critical/blocker** | Public OSS chứa PII, API cho phép truy cập chéo tenant, root credential bị lộ | No-go; cô lập/ngăn lộ, khắc phục, retest |
| **P1 — High** | IAM quyền admin cho workload public, RDS mở sai phạm vi, image có lỗ hổng khai thác được và reachable | Mặc định no-go cho luồng liên quan; xử lý hoặc đưa qua quy trình ngoại lệ cấp có thẩm quyền theo chính sách |
| **P2 — Medium** | Logging chưa đủ chi tiết, hardening chưa hoàn chỉnh nhưng có control bù trừ | Khắc phục trước go-live nếu khả thi; nếu chưa, cần owner/ETA/control và phê duyệt |
| **P3 — Low** | Thiếu header không liên quan đến luồng nhạy cảm, tài liệu vận hành còn thiếu ít | Có thể lên backlog theo deadline với người chịu trách nhiệm |

Đây là **chính sách ví dụ**, không phải chuẩn bắt buộc của Alibaba Cloud. Tổ chức phải định nghĩa severity/risk acceptance theo nghĩa vụ pháp lý và yêu cầu nội bộ. Không dùng bảng này làm lý do bỏ qua lỗ hổng nghiêm trọng hoặc dấu hiệu dữ liệu đã lộ.

### 14.3. Quy trình finding

~~~mermaid
flowchart TD
    A["Phát hiện"] --> B["Xác minh phạm vi, tài sản và cách tái hiện an toàn"]
    B --> C["Đánh giá tác động và mức ưu tiên"]
    C --> D{"Có thể sửa trước release?"}
    D -- "Có" --> E["Fix / config change"]
    E --> F["Retest cùng môi trường và version"]
    F --> G{"Kết quả PASS?"}
    G -- "Không" --> E
    G -- "Có" --> H["Đóng finding kèm bằng chứng"]
    D -- "Chưa" --> I["Đề xuất control bù trừ + hạn xử lý + risk owner"]
    I --> J{"Rủi ro được phép chấp nhận?"}
    J -- "Không" --> K["No-go"]
    J -- "Có" --> L["Ngoại lệ có chữ ký và ngày hết hạn"]
    H --> M["Security gate tổng"]
    L --> M
~~~

**Risk acceptance** là quyết định của người có thẩm quyền chịu trách nhiệm về tác động, không phải nút “Ignore” của scanner. Ngoại lệ nên có: finding ID, mô tả phạm vi, mức ảnh hưởng, lý do chưa sửa, control bù trừ, owner, thời hạn hết hiệu lực, người chấp thuận và kế hoạch kiểm tra lại.

### 14.4. Cách retest đạt yêu cầu

- Chạy lại đúng test đã phát hiện lỗi trên phiên bản mới.
- Thử cả đường đi hợp lệ để tránh fix phá chức năng.
- Kiểm tra cấu hình thực tế đã áp vào đúng region/tài khoản/namespace.
- Gắn bằng chứng vào image digest/commit/release ID mới; không dùng kết quả scan của release cũ.
- Nếu đổi IAM/NetworkPolicy/OSS policy, thực hiện **negative permission test** bên cạnh việc xem cấu hình trên console.

## 15. G6 — Go/no-go và hồ sơ phê duyệt

### 15.1. Điều kiện go-live mẫu

Một quyết định **GO** cần ít nhất:

1. Phạm vi và phiên bản release xác định được; các thay đổi sau security review được kiểm soát.
2. Các kiểm soát P0/critical đều đã đóng và retest có bằng chứng.
3. Các P1/high đã được xử lý theo security policy; rủi ro tồn dư được quyết định bởi đúng người có thẩm quyền.
4. RAM/VPC/ACK/RDS/OSS/WAF và security baseline được kiểm chứng tại môi trường áp dụng.
5. Authentication, authorization theo object/tenant và API abuse cases quan trọng đã thử.
6. SBOM, dependency, image, IaC và secret scan có kết quả/biên bản triage.
7. Monitoring, audit logs, alert routing, incident contact và rollback có thể sử dụng.
8. Backup/restore và RPO/RTO được chứng minh ở mức phù hợp với dịch vụ.
9. Data owner xác nhận phân loại, quyền truy cập, retention và yêu cầu xử lý PII.
10. Release owner và approver ghi nhận quyết định, thời gian, các ngoại lệ, link bằng chứng.

**NO-GO** khi xuất hiện rủi ro không thể chấp nhận như lộ dữ liệu thực tế, tài khoản đặc quyền bị xâm phạm, lỗi truy cập chéo tenant chưa sửa, không có khả năng phục hồi quan trọng hoặc chưa xác định được owner cho sự cố nghiêm trọng.

### 15.2. Mẫu biên bản phê duyệt

~~~yaml
releaseSecurityReview:
  application: checkout-api
  release: "2026.11.29-example"
  commit: "example-commit-sha"
  imageDigest: "sha256:example"
  environment: "production"
  region: "ap-southeast-1"
  assessmentDate: "YYYY-MM-DD"
  scope:
    - "Public checkout API"
    - "ACK workload and deployment configuration"
    - "RDS and private OSS invoice bucket"
  summary:
    criticalOpen: 0
    highOpen: 0
    mediumOpen: 1
    lowOpen: 2
  evidence:
    architecture: "REVIEW-ARCH-001"
    iamNetwork: "REVIEW-CLOUD-002"
    securityTests: "REVIEW-APP-003"
    imageScan: "REVIEW-SUPPLY-004"
    recoveryTest: "REVIEW-OPS-005"
  exceptions:
    - finding: "SEC-042"
      riskOwner: "billing-service-owner"
      mitigation: "log alert and restricted internal network"
      expiresOn: "YYYY-MM-DD"
      approver: "authorized-risk-approver"
  decision: "CONDITIONAL_GO"
  releaseOwner: "release-manager"
  securityApprover: "appsec-lead"
  postReleaseReview: "YYYY-MM-DD"
~~~

Mẫu này là **cấu trúc tài liệu minh họa**, các giá trị và mã evidence chưa phải chứng cứ thật. Không tự động kết luận conditional go chỉ vì đếm critical/high bằng 0: có thể tồn tại giới hạn phạm vi, scanner chưa chạy, lỗi chưa triage hoặc yêu cầu pháp lý không đạt.

### 15.3. Sau khi được phê duyệt

- Rollout theo canary/blue-green hoặc rolling update phù hợp dịch vụ.
- Kiểm tra TLS, WAF, policy, ingress routing và secret injection trên tài nguyên production thật.
- Giám sát SLI/SLO, error rate, WAF block, security alerts, RDS/ACK events trong cửa sổ sau deploy.
- Dừng rollout/rollback khi xuất hiện tín hiệu rủi ro, mất audit hoặc ảnh hưởng người dùng vượt ngưỡng.
- Lưu release decision và tài liệu retest theo retention, phân quyền truy cập đúng.
- Mở lại review nếu thay đổi IAM, network, data store, auth mechanism hoặc business logic nhạy cảm sau khi phê duyệt.

## 16. Bài thực hành: đánh giá một ứng dụng checkout trên ACK

**Bài toán:** đội phát triển chuẩn bị mở dịch vụ checkout-api Java 17/Spring Boot, chạy trên Alibaba ACK tại một region được cấp, sử dụng ALB, RDS và OSS để lưu hóa đơn. API có endpoint đặt hàng và tải hóa đơn. Người học đóng vai security reviewer, chỉ làm việc trên **staging/lab được cho phép**.

### Bước 1 — Lập phạm vi và asset inventory

Vẽ sơ đồ ALB → ACK → RDS/OSS, thêm đường tới ACR, CI/CD, RAM/STS, ActionTrail và SLS. Với mỗi thành phần, ghi owner, mức độ dữ liệu và điểm vào Internet.

### Bước 2 — Threat model

Nêu ít nhất năm kịch bản, trong đó có truy cập hóa đơn chéo user, token giả, public OSS, quyền service account quá rộng và upload/file injection. Với mỗi kịch bản, định nghĩa expected behavior và negative test.

### Bước 3 — Đánh giá IAM và network

Kiểm tra role của checkout-api có chỉ quyền với đúng prefix OSS không. Xem Security Group có mở cổng RDS ra Internet không. Kiểm tra ALB chỉ chuyển đến target/service cần thiết và WAF đang bảo vệ đúng domain khi được dùng.

### Bước 4 — Kiểm tra Kubernetes

Dùng các lệnh kubectl chỉ đọc ở phần 8 trên namespace lab. Kiểm tra ServiceAccount, RBAC, SecurityContext, image digest, NetworkPolicy, resource limits, Pod events. Ghi findings theo format: **ID → Asset → Evidence → Impact → Owner → Fix**.

### Bước 5 — Kiểm thử API

Tạo hai tài khoản test A và B. A tạo hóa đơn; B thử tải cùng invoice ID. Kỳ vọng B nhận từ chối, API không ký URL cho object thuộc A. Thử request thiếu token và token không đủ quyền; kiểm tra logs không có secret và response không chứa stack trace.

### Bước 6 — Kiểm tra supply chain

Xác minh image được build từ commit có review, có dependency/SBOM và image scan, không có secrets trong artifacts. Nếu thấy CVE, mô tả chính xác image/layer, mức exposure và phương án xử lý.

### Bước 7 — Vận hành và khôi phục

Xác minh ActionTrail/SLS nhận được một sự kiện cấu hình thử trong lab, Alert routing có owner; thực hành restore một bản RDS backup thử trên môi trường cô lập và rollback image khi deployment test thất bại.

### Bước 8 — Quyết định

Giả định phát hiện:

| ID | Tình huống | Quyết định dự kiến |
|---|---|---|
| SEC-001 | OSS bucket hóa đơn có anonymous read | No-go; chặn truy cập, đánh giá dữ liệu, retest |
| SEC-002 | B có thể tải hóa đơn của A | No-go; sửa authorization object-level, negative test |
| SEC-003 | ServiceAccount có cluster-admin | No-go hoặc chặn release liên quan cho tới khi quyền tối thiểu được xác minh |
| SEC-004 | Một log INFO thừa nhưng không chứa dữ liệu nhạy cảm | Triage mức thấp, xác nhận owner/ETA |
| SEC-005 | Backup RDS tồn tại nhưng restore chưa thử | Không thể xác nhận DR; bổ sung restore evidence trước phê duyệt theo mức quan trọng dữ liệu |

Lập biên bản go/no-go, link bằng chứng, người phê duyệt và thời gian review tiếp theo.

### Bước 9 — Tiêu chí nghiệm thu bài học

Bài thực hành đạt khi có:

- Asset inventory và sơ đồ ranh giới tin cậy đủ đường đi dữ liệu.
- Ít nhất năm threats gắn với control và negative test.
- Bảng kiểm tra IAM, network, ACK, API, OSS/RDS, pipeline và audit.
- Báo cáo scan có phạm vi, phiên bản và triage; không coi scanner là bảo đảm toàn bộ.
- Một ví dụ retest thành công và một ví dụ finding bị chặn phát hành.
- Bằng chứng monitor/alert, restore thử và rollback theo phạm vi lab.
- Biên bản go/no-go có risk owner, approver, decision và các ngoại lệ được quản lý.
- Không làm lộ credential hoặc dữ liệu khách hàng thật trong report.

## 17. Checklist rà soát cuối cùng

| Nhóm | Câu hỏi cần trả lời trước khi cho phép release |
|---|---|
| Identity | Tài khoản quản trị có MFA/SSO? Workload dùng quyền tối thiểu và credential phù hợp? |
| Network | Có public endpoint/port nào ngoài dự kiến? RDS/OSS/ACK API có bị phơi ra ngoài không? |
| Ingress | TLS hợp lệ, WAF/ALB rule phù hợp, có đường đi bypass không? |
| Compute | ECS/ACK được vá và hardening? Container có privileged/root/host mount không cần thiết? |
| Data | OSS private/block public access? RDS/OSS được mã hóa và kiểm tra quyền? |
| Application | Object-level authorization, auth/token validation, input validation, file upload, abuse tested? |
| Supply chain | SAST/SCA/SBOM/image/IaC/secret scan gắn với đúng release? |
| Audit | ActionTrail, SLS, app logs, security alerts hoạt động và có owner? |
| Recovery | RPO/RTO, backup restore, rotation secret và rollback đã thử? |
| Risk | Tất cả blocker đã sửa? Findings còn lại có owner, hạn, phê duyệt hợp lệ? |
| Release | Phiên bản, bằng chứng, người phê duyệt, rollout guardrails và post-release review đã rõ? |

## 18. Câu hỏi tự kiểm tra

1. Vì sao một báo cáo Security Center không có cảnh báo chưa đủ để xác nhận an toàn ứng dụng?
2. Khác nhau giữa quản trị RAM policy, Kubernetes RBAC và quyền truy cập object OSS là gì?
3. Nếu bucket OSS private nhưng API ký URL cho hóa đơn bất kỳ theo ID, hệ thống còn lỗi gì?
4. Tại sao cần negative permission tests chứ không chỉ xem policy trên console?
5. Security Group và Kubernetes NetworkPolicy chặn lưu lượng ở những tầng khác nhau nào?
6. Khi token JWT có chữ ký hợp lệ nhưng audience không đúng, API nên xử lý ra sao?
7. Khi SAST báo CVE trong dependency không được gọi tới, reviewer cần làm gì trước khi giảm mức ưu tiên?
8. Nếu công cụ scan báo sạch nhưng image digest production khác image đã scan, gate còn hợp lệ không?
9. Một ứng dụng có backup tự động nhưng chưa thử restore có đáp ứng yêu cầu recovery không?
10. ActionTrail management events có thay thế được toàn bộ OSS object access logs/data events không?
11. Ai có quyền chấp nhận rủi ro tồn dư, và ngoại lệ nên có những trường nào?
12. Nếu Security Group bị mở rộng sau khi có quyết định GO, cần xử lý review thế nào?
13. Khi monitoring không hoạt động trong ngày phát hành, quyết định go/no-go sẽ bị ảnh hưởng ra sao?
14. Khi một P0 được sửa, vì sao vẫn cần retest cả luồng hợp lệ trước khi đóng finding?
15. Làm sao bảo đảm đánh giá bảo mật không làm lộ secret khi lưu ảnh cấu hình và kết quả lệnh?

## Tài liệu tham khảo

- [Alibaba Cloud RAM — Best Practices for Identity and Access Control](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control): quyền tối thiểu, AccessKey, credential tạm thời và kiểm soát danh tính.
- [Alibaba Cloud ACK — Network Security](https://www.alibabacloud.com/help/en/ack/ack-edge/security-and-compliance/network-security): NetworkPolicy và Security Group trong bảo vệ workload.
- [Alibaba Cloud ACK — Host Security](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/host-security): host hardening, Security Center, container baseline.
- [Alibaba Cloud OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access): ngăn anonymous access và kiểm tra chính sách public.
- [Alibaba Cloud Security Center — Vulnerability Management](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-vulnerabilities): khám phá, triage và xử lý lỗ hổng.
- [Alibaba Cloud ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): audit management events, data events và log delivery.
- [Alibaba Cloud Cloud Config — Rule Definition](https://www.alibabacloud.com/help/en/cloud-config/latest/rule-definition-and-implementation): đánh giá cấu hình theo compliance rules.
- [Alibaba Cloud WAF — What Is WAF](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/product-overview/what-is-waf): bảo vệ luồng HTTP/HTTPS.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): cách tổ chức yêu cầu và kiểm tra bảo mật ứng dụng.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x00-header/): các nhóm rủi ro API quan trọng.
- [NIST SP 800-53 Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): tham khảo các nhóm kiểm soát an toàn thông tin.
- [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/): checklist hardening Kubernetes workload và cluster.
