# Cô lập tenant và phân đoạn workload nhạy cảm trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Một nền tảng SaaS có thể phục vụ nhiều tổ chức khách hàng (**tenant**) trên cùng hệ thống. Các tenant có thể cùng sử dụng ứng dụng Spring Boot, cluster Alibaba Cloud Container Service for Kubernetes (ACK), cơ sở dữ liệu ApsaraDB RDS hoặc bucket Object Storage Service (OSS). Chia sẻ tài nguyên giúp tối ưu chi phí và tốc độ triển khai, nhưng làm xuất hiện rủi ro: người dùng của tenant A đọc dữ liệu tenant B, một pod bị xâm nhập truy cập workload nhạy cảm, hoặc một cấu hình mạng/quyền dùng chung mở rộng phạm vi ảnh hưởng của sự cố.

**Cô lập tenant (tenant isolation)** là tập hợp các biện pháp để một tenant không thể truy cập, thay đổi hoặc làm gián đoạn dữ liệu và tài nguyên của tenant khác vượt ngoài quyền đã cấp. **Phân đoạn workload nhạy cảm (sensitive workload segmentation)** là chia hệ thống thành các vùng có độ tin cậy và yêu cầu bảo vệ khác nhau, rồi kiểm soát đường giao tiếp giữa chúng. Đây là hai mục tiêu liên quan nhưng khác nhau: các workload thuộc cùng tenant vẫn có thể cần cách ly, ví dụ API công khai và dịch vụ xử lý thanh toán.

Trong chương **Bảo vệ hạ tầng và ứng dụng** của module `CLOUD_PROVIDERS_ALIBABA`, người học kết hợp tài khoản, RAM, VPC, ECS, ACK, OSS, cơ sở dữ liệu, giám sát và quản trị chi phí để thiết kế ranh giới bảo vệ có thể kiểm chứng.

Sau bài học, người học có thể:

1. Phân biệt tenant isolation, network segmentation, workload isolation và data isolation.
2. Chọn mô hình nhiều tenant chia sẻ, tài nguyên riêng theo tenant hoặc mô hình lai dựa trên rủi ro và chi phí.
3. Thiết kế phân đoạn trên Alibaba Cloud bằng tài khoản/RAM, VPC/vSwitch, security group, ACK Namespace/NetworkPolicy, KMS và phân quyền dữ liệu.
4. Bảo vệ truy cập tenant trong Spring Boot, cơ sở dữ liệu, cache, OSS, message queue và log.
5. Xây dựng phép thử vượt ranh giới, phát hiện sai cấu hình và quy trình onboarding/offboarding tenant.
6. Đánh giá ảnh hưởng của cô lập tới độ sẵn sàng, vận hành, khả năng mở rộng và chi phí.

**Tình huống xuyên suốt:** nền tảng đặt hàng `commerce-saas` có ba tenant `alpha`, `beta` và `regulated`. Hai tenant đầu có mức rủi ro thông thường, còn `regulated` xử lý dữ liệu nhạy cảm hơn và có yêu cầu kiểm soát độc lập. Tên tenant, tài nguyên và chính sách bên dưới là ví dụ thiết kế, không phải cấu hình mặc định của Alibaba Cloud.

## 2. Hiểu đúng bề mặt tấn công và ranh giới tin cậy

Đối tượng cần bảo vệ không chỉ là bảng dữ liệu. Một tenant có thể gây tác động qua API, mạng, danh tính, cấu hình, hàng đợi, cache, log, backup và tài nguyên tính toán. Một sai sót trong một lớp có thể phá vỡ nhiều lớp khác.

| Ranh giới | Mối đe dọa | Ví dụ lỗi | Kiểm soát chính |
| --- | --- | --- | --- |
| **Định danh** | Giả mạo tenant hoặc dùng quyền sai | API tin vào header `X-Tenant-Id` do client tự gửi | Xác thực token, authorization theo tenant và resource |
| **Ứng dụng** | Truy cập đối tượng ngoài tenant | Truy vấn đơn hàng chỉ bằng `orderId` | Scope mọi thao tác theo tenant, kiểm thử BOLA/IDOR |
| **Dữ liệu** | Đọc/ghi chéo tenant | Bucket chung với quyền OSS quá rộng | Chính sách theo bucket/prefix, DB authorization và key quản lý riêng |
| **Mạng** | Di chuyển ngang (lateral movement) | Pod public API gọi thẳng database quản trị | Security group, NetworkPolicy, phân đoạn luồng truy cập |
| **Compute/runtime** | Tranh chấp tài nguyên hoặc thoát container | Workload kém tin cậy chạy cùng node với xử lý secret | Node pool/tài nguyên riêng, admission policy, hardening |
| **Vận hành** | Người quản trị thao tác nhầm tenant | Script backup/khôi phục đích sai | Phân quyền RAM, runbook, kiểm tra danh tính tài nguyên |
| **Quan sát** | Rò rỉ dữ liệu qua log/trace | Log nguyên token, PII, tenant-specific payload | Redaction, retention, quyền xem log, audit truy cập |

Đặc biệt cần phân biệt:

- **Authentication:** hệ thống biết ai là người gọi.
- **Authorization:** người gọi được phép thao tác trên tenant, đối tượng và hành động nào.
- **Network isolation:** gói tin có được phép đi từ nguồn tới đích hay không.
- **Data isolation:** dữ liệu của tenant khác có thể bị truy cập không, kể cả khi có kết nối mạng.
- **Compute isolation:** workload có thể tác động tới CPU/RAM, kernel, filesystem hoặc môi trường chạy của workload khác đến mức nào.

Một security group chặn TCP tới RDS có thể ngăn đường mạng từ một máy; nó không thay thế được điều kiện `tenant_id` trong truy vấn của ứng dụng được phép kết nối RDS. Ngược lại, `tenant_id` trong SQL không thay thế NetworkPolicy hoặc quyền RAM.

## 3. Chọn mô hình cô lập theo rủi ro

Không có một kiểu triển khai phù hợp mọi tenant. Quyết định dựa trên yêu cầu pháp lý, nguy cơ rò rỉ dữ liệu, khối lượng tải, nhu cầu tùy biến, ngân sách và mức độ chấp nhận sự cố lan rộng (*blast radius*).

| Mô hình | Ranh giới chính | Ưu điểm | Hạn chế/phù hợp |
| --- | --- | --- | --- |
| **Shared application + shared database** | `tenant_id`, phân quyền ứng dụng, policy và kiểm thử | Chi phí thấp, triển khai và cập nhật nhanh | Rủi ro truy vấn sai scope; cần kiểm soát dữ liệu rất chặt |
| **Shared application + schema/database riêng** | Cơ sở dữ liệu/schema/credential riêng cho tenant | Giảm nguy cơ nhầm dữ liệu qua query, hỗ trợ backup linh hoạt | Tăng migration/connection management, ứng dụng vẫn dùng chung |
| **Runtime/namespace riêng trên cluster chung** | Namespace, workload identity, NetworkPolicy, quota và node scheduling | Tăng khả năng phân đoạn vận hành | Namespace tự nó không bảo đảm ranh giới bảo mật cứng hoặc kernel isolation |
| **Cluster/VPC riêng** | Điều khiển mạng và tài nguyên compute riêng | Giảm tác động chéo tenant, dễ đặt policy riêng | Phí và độ phức tạp vận hành tăng; các dịch vụ dùng chung vẫn phải cô lập |
| **Tài khoản Alibaba Cloud riêng** | Đơn vị quyền và quản trị cloud độc lập | Giảm phạm vi tác động của sai sót RAM/quản trị trong một account | Cần quản trị đa tài khoản, billing, network và kiểm toán tập trung |

Một kiến trúc hợp lý có thể là **lai**: tenant `alpha`, `beta` sử dụng workload được phân đoạn trên cluster chung; tenant `regulated` được cấp account hoặc môi trường riêng, VPC riêng, database riêng, key mã hóa riêng và kênh triển khai riêng nếu phân tích rủi ro yêu cầu.

**Quy tắc cốt lõi:** môi trường riêng chỉ tăng mức cô lập khi các phụ thuộc cũng được quản trị đúng. Nếu mọi account đều dùng chung một credential OSS có toàn quyền hay một CI/CD service account có quyền vô hạn, ranh giới tài khoản có thể bị vượt qua theo đường quyền này.

### 3.1. Ma trận quyết định đơn giản

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Tenant có nghĩa vụ cách ly dữ liệu/hạ tầng được hợp đồng quy định không? | Ưu tiên tài nguyên riêng ở lớp được yêu cầu; xác minh yêu cầu thực tế |
| Tenant có thể chạy mã hoặc container do họ tự cung cấp không? | Xem xét cô lập runtime mạnh hơn shared pod/node và hạn chế quyền kernel |
| Tải của một tenant có thể làm các tenant khác mất SLO không? | Dùng quota, rate limit, pool riêng hoặc tài nguyên riêng |
| Cần khôi phục/xóa dữ liệu riêng một tenant không ảnh hưởng tenant khác? | Cân nhắc database/bucket/backup riêng hoặc quy trình phục hồi theo tenant |
| Đội vận hành chưa có quy trình quản trị đa account/cluster? | Cân đối phạm vi cô lập với năng lực vận hành; không tạo phân đoạn không được giám sát |

## 4. Kiến trúc tham chiếu trên Alibaba Cloud

```mermaid
flowchart TB
    Internet[Client của nhiều tenant] --> Entry[WAF / ALB / API gateway]
    Entry --> Auth[Spring Boot API: xác thực và xác định tenant]
    subgraph Shared[Shared service account / VPC]
      Auth --> A[ACK workload alpha]
      Auth --> B[ACK workload beta]
      A --> DBA[(Database alpha / tenant-scoped schema)]
      B --> DBB[(Database beta / tenant-scoped schema)]
      A --> OA[OSS scope alpha]
      B --> OB[OSS scope beta]
    end
    subgraph Dedicated[Account / VPC riêng cho regulated]
      R[Workload regulated] --> DBR[(Database regulated)]
      R --> OR[OSS / KMS regulated]
    end
    Entry --> R
    Sec[RAM / KMS / Firewall / Audit / Observability] -. policy & monitoring .-> Shared
    Sec -. policy & monitoring .-> Dedicated
```

Sơ đồ minh họa **phân vùng logic**; không mặc định traffic từ Internet được phép truy cập trực tiếp pod, hoặc account khác kết nối qua VPC khi chưa cấu hình routing và authorization. Trong triển khai thật, thường có các backend service private sau ALB/API gateway, network egress hạn chế, database không công khai và service-to-service authorization.

Phân đoạn có thể kết hợp:

1. **Tài khoản/Resource Directory (nếu có):** tổ chức theo môi trường hoặc tenant độ nhạy cao, áp chính sách quản trị tập trung và account RAM role riêng.
2. **VPC/vSwitch:** tạo mạng riêng, chia subnet cho tầng ứng dụng và tầng dữ liệu theo zone; dùng route table, security group, Cloud Firewall hoặc NACL theo nhu cầu và phạm vi hỗ trợ.
3. **ECS/ACK:** tách node pool, deployment/namespace, service account, tài nguyên compute và network policy cho workload nhạy cảm.
4. **Dữ liệu/khóa:** database, OSS, cache, queue và KMS có quyền theo workload/tenant; bảo đảm luồng backup/restore cũng đúng phạm vi.
5. **Control plane:** CI/CD, IAM, secret management, audit và log được đặt trong mô hình quyền có thể kiểm toán, tránh một service account ghi vào mọi phân đoạn.

## 5. Phân đoạn tài khoản, danh tính và quyền RAM

### 5.1. Tenant nghiệp vụ không tự động là Alibaba Cloud account

Tenant `alpha` là một tổ chức của ứng dụng. Nếu `alpha` và `beta` cùng chạy trong một cloud account, **RAM không tự biết giá trị tenant nghiệp vụ trong JWT của ứng dụng**. RAM kiểm soát danh tính cloud, quyền API và tài nguyên cloud; hệ thống vẫn phải thực thi authorization theo tenant khi truy cập đối tượng ứng dụng.

Nếu một tenant được cấp môi trường/account riêng, nên thiết kế vai trò triển khai, vai trò runtime và vai trò vận hành tách biệt. Với mô hình nhiều tài khoản, Resource Directory/Control Policies có thể giúp quản trị tập trung trong những trường hợp được hỗ trợ; chính sách tổ chức không thay cho RAM policy và quyền của resource cụ thể.

### 5.2. Mẫu quyền tối thiểu

| Danh tính | Quyền nên có | Không nên có |
| --- | --- | --- |
| Người dùng cuối tenant | API nghiệp vụ đúng tenant theo role và object permission | Credential trực tiếp tới RDS/OSS toàn cục |
| Pod `order-api-alpha` | Đọc secret và ghi/đọc artifact cần thiết của alpha | `oss:*` trên mọi bucket, quyền admin account |
| Pipeline triển khai alpha | Cập nhật workload/secret trong phạm vi môi trường alpha | Quyền sửa chính sách beta hoặc regulated |
| Operator nền tảng | Quản trị hạ tầng theo nhiệm vụ, có audit | Dùng thường xuyên root/main account cho thao tác định kỳ |
| Nhóm điều tra sự cố | Đọc log/trace trong phạm vi được phê duyệt | Quyền xuất toàn bộ dữ liệu production không kiểm soát |

Ưu tiên **temporary credential** thông qua RAM role/STS và cơ chế workload identity được Alibaba Cloud/ACK hỗ trợ cho cấu hình cụ thể; tránh nhúng AccessKey dài hạn trong image, Git, ConfigMap, biến môi trường được log hoặc file cấu hình công khai. Với ứng dụng đa tenant dùng chung một runtime, chỉ có một workload role có thể chưa đủ phân quyền theo từng end user: backend phải kiểm tra quyền tenant và giới hạn hành động cloud hoặc cấp credential tạm thời có phạm vi phù hợp.

Đối với việc truy cập tài nguyên chéo account, sử dụng cơ chế assume role/cross-account access được hỗ trợ, kiểm tra **trust policy** lẫn **permissions policy** và giới hạn tài nguyên đích. Không coi việc biết ARN/ID của resource là đã được cấp quyền.

### 5.3. Một sự cố giả định

Giả sử `order-api-alpha` lộ credential runtime. Nếu policy cho phép `oss:GetObject` trên toàn bộ bucket chung, kẻ tấn công có thể đọc dữ liệu beta ngay cả khi SQL đã scope tenant. Nếu role chỉ đọc prefix `tenants/alpha/` hoặc bucket alpha và bucket policy không mở rộng quyền, phạm vi tổn thất bị hạn chế.

**Kiểm tra đồng thời** identity policy, resource policy (khi dịch vụ hỗ trợ), các điều kiện explicit deny, quyền của KMS key và khả năng lấy secret liên quan. Mã hóa dữ liệu chỉ ngăn truy cập trái phép khi quyền giải mã cũng được giới hạn; dùng chung key với quyền quá rộng không tạo ra tenant isolation.

## 6. VPC, subnet, security group và kiểm soát đường mạng

VPC là ranh giới mạng logic của Alibaba Cloud. Trong VPC, **vSwitch** chia mạng theo vùng khả dụng và dải IP; vSwitch **không tự động bảo đảm không thể giao tiếp** với vSwitch khác trong cùng VPC. Cần áp route/policy/security controls phù hợp để thực thi phân đoạn. Nên kết hợp ít nhất security group và kiểm soát cấp workload khi triển khai container.

### 6.1. Thiết kế vùng và luồng được phép

| Vùng | Thành phần | Kết nối vào | Kết nối ra nên cho phép |
| --- | --- | --- | --- |
| Edge/public | WAF, ALB, API gateway | HTTPS 443 từ client theo chính sách | Chỉ backend API được công bố |
| Application/private | ECS/ACK workload API | Từ lớp edge hoặc client nội bộ được xác thực | Database/cache/queue/OSS endpoint thật sự cần |
| Sensitive processing/private | Xử lý thanh toán, PII, dữ liệu nội bộ | Chỉ service gọi được phê duyệt | Chỉ dependency bắt buộc; egress được theo dõi |
| Data/private | RDS/Tair/queue riêng | Chỉ service/SG và credential được phép | Các đích vận hành thiết yếu, backup được kiểm soát |
| Management | Bastion/ops/CI runtime | Người/agent quản trị xác thực mạnh | Quyền deploy/ops đúng môi trường |

Ví dụ, RDS dành cho `regulated` chỉ cho phép kết nối private từ workload `regulated`, không mở endpoint public mặc định. **Whitelist của RDS và security group** kiểm soát nguồn mạng, còn credential/role của database kiểm soát được phép đọc/ghi cái gì. Cần kiểm thử cả hai; sai nguồn IP/ENI hoặc NAT có thể làm whitelist khác dự kiến.

### 6.2. Security group không phải là tất cả

- Security group áp dụng cho các tài nguyên/ENI tương ứng theo mô hình Alibaba Cloud, thường là kiểm soát **stateful**. Chọn ingress/egress theo nguồn, đích, protocol và port được phép.
- `0.0.0.0/0` có thể phù hợp với endpoint HTTPS công khai có WAF/auth, nhưng **không** phù hợp cho cổng quản trị, RDS hoặc dịch vụ nội bộ nếu không có lý do và biện pháp bổ sung.
- Network ACL (NACL) có thể bổ sung kiểm soát **stateless** ở phạm vi vSwitch/subnet trong các mô hình hỗ trợ; phải xét cả chiều đi/về và ephemeral ports để tránh chặn nhầm kết nối hợp lệ.
- Cloud Firewall hoặc công cụ kiểm soát lưu lượng chuyên dụng có thể áp chính sách giữa các vùng/đường egress theo kiến trúc hỗ trợ; không suy luận mọi giao tiếp nội bộ đều đã được kiểm soát chỉ vì bật dịch vụ.
- Dùng endpoint private/PrivateLink khi phù hợp để giảm luồng đi qua Internet, nhưng **private routing không tự xác thực người gọi**.

Một thiết kế defense-in-depth dùng **network allowlist để giảm khả năng tiếp cận**, sau đó **mutual authentication/authorization** cho service-to-service và quyền dữ liệu ở đích.

## 7. Cô lập workload trong ACK

ACK giúp triển khai workload và phân bổ tài nguyên theo namespace, node pool và pod. Tuy nhiên, **Kubernetes Namespace chủ yếu là phạm vi tổ chức API/object và RBAC, không phải ranh giới bảo mật cứng về mạng hay kernel**. Nếu không có chính sách riêng, pod ở namespace này có thể kết nối pod ở namespace khác khi CNI và mạng cho phép.

### 7.1. Các lớp cần kết hợp

| Lớp | Biện pháp | Điểm cần kiểm chứng |
| --- | --- | --- |
| Namespace | `tenant-alpha`, `tenant-beta`, `regulated` | Namespace không mặc định chặn pod traffic |
| Kubernetes RBAC | Role/RoleBinding theo namespace và ServiceAccount | Không cho workload đọc Secrets, exec vào pod hoặc sửa deployment ngoài phạm vi |
| NetworkPolicy | Default deny ingress/egress, allowlist service traffic | CNI/cluster hỗ trợ và **thực thi** NetworkPolicy |
| Scheduling | Node pool/taint/toleration, node affinity cho workload nhạy cảm | Chỉ pod đủ quyền chạy trên node nhạy cảm; taint không phải lớp bảo mật độc lập |
| Resources | Requests/limits, ResourceQuota, LimitRange | Giảm noisy neighbor; không thay isolation về dữ liệu |
| Pod security | Không privileged, tránh hostPath/hostNetwork, seccomp, capabilities tối thiểu | Admission policy thực sự chặn cấu hình không an toàn |
| Identity/secret | ServiceAccount và quyền cloud theo workload; Secret manager/KMS | Không dùng chung credential truy cập mọi tenant |
| Runtime | Isolation mạnh hơn hoặc dedicated node/cluster với workload có rủi ro cao | Cùng kernel/node có mức rủi ro riêng; đánh giá khả năng hỗ trợ theo region/cluster |

### 7.2. NetworkPolicy mặc định chặn hai chiều

Ví dụ sau đặt chính sách **default deny** cho namespace `tenant-alpha` (Namespace phải được tạo trước và CNI của cluster phải hỗ trợ Kubernetes NetworkPolicy):

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: tenant-alpha
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Khi áp dụng thành công và được mạng thực thi, policy chọn tất cả pod trong namespace, không cho lưu lượng ingress/egress trừ khi có NetworkPolicy khác cho phép. **NetworkPolicy có cơ chế cộng dồn allow rule**; một policy riêng mở rộng egress có thể tạo đường đi mới. Việc chặn DNS, health check hoặc đường tới dependency có thể khiến dịch vụ lỗi nếu chưa thiết kế đầy đủ.

Ví dụ cho phép duy nhất các pod `api-gateway` từ namespace `edge` gọi TCP 8080 tới pod có nhãn `app: order-api` của `tenant-alpha`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-edge-to-order-api
  namespace: tenant-alpha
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
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8080
```

**Chi tiết dễ nhầm:** `namespaceSelector` và `podSelector` trong **cùng một phần tử `from`** là phép **AND**: pod vừa thuộc namespace `edge` vừa có nhãn `app: api-gateway`. Nếu tách chúng thành hai phần tử trong danh sách `from`, điều kiện sẽ là **OR**, vô tình cho phép cả namespace hoặc các pod từ namespace khác.

Tương tự, egress từ `order-api` tới DNS, RDS, queue và dịch vụ identity phải có chính sách riêng phù hợp. Ví dụ egress DNS trong cluster thường cần cổng UDP/TCP 53 tới các pod CoreDNS, nhưng nhãn/namespace DNS tùy cluster. Egress tới RDS cần cân nhắc địa chỉ IP, service endpoint, CNI, NAT/overlay và khả năng IP thay đổi; **không sao chép một CIDR cố định từ môi trường lab sang production**.

**Cách kiểm chứng:** từ pod alpha thử kết nối tới beta và cổng quản trị không được phép, mong đợi bị chặn; từ gateway hợp lệ gọi alpha mong đợi thành công; từ alpha tới DNS/RDS hợp lệ mong đợi thành công. Kết quả âm phải là timeout/reject ở đúng lớp, không bị đánh đồng với lỗi DNS hoặc crash ứng dụng.

### 7.3. Pod security và workload có độ nhạy cao

Với workload xử lý khóa, thanh toán, dữ liệu định danh hoặc code không đáng tin, cần đánh giá tách node pool/cluster, runtime isolation và cấp quyền hệ điều hành. Những thực hành quan trọng gồm:

- Dùng image đã kiểm soát nguồn gốc, scan lỗ hổng, chốt version/digest; không cấp quyền root nếu không cần.
- `allowPrivilegeEscalation: false`, loại bỏ Linux capabilities thừa, bật seccomp phù hợp và filesystem read-only khi ứng dụng hỗ trợ.
- Tránh `privileged`, `hostNetwork`, `hostPID`, `hostPath` và mount Docker/container runtime socket nếu không có yêu cầu được kiểm soát.
- Dùng Pod Security Admission hoặc cơ chế policy tương thích với cluster/phiên bản đang dùng; kiểm tra cả quyền tạo pod và quyền sửa admission.
- Workload nhạy cảm có thể cần dedicated node pool hoặc cluster riêng để giảm chia sẻ kernel và tác động noisy neighbor.

Node taint/affinity giúp scheduling, nhưng người có quyền sửa pod manifest/label/taint vẫn có thể thay đổi quy tắc. Ranh giới này phụ thuộc **RBAC và chính sách admission**.

## 8. Cô lập dữ liệu: RDS, OSS, cache và message queue

### 8.1. Cơ sở dữ liệu và ngăn truy vấn chéo tenant

Có nhiều cấp độ:

1. **Shared tables:** bảng chứa `tenant_id`, mọi câu truy vấn/ghi/xóa phải đi qua tenant context đã xác thực. Cần unique index thích hợp, kiểm thử IDOR/BOLA và ranh giới transaction.
2. **Schema riêng mỗi tenant:** giảm nhầm namespace dữ liệu nhưng vẫn dùng chung DB engine/instance và nguồn tài nguyên.
3. **Database/instance riêng:** cấp credential, backup, migration và capacity riêng, tăng mức cô lập; có thể vẫn chia sẻ một số control plane, network hoặc quản trị.

Ví dụ bảng dùng chung:

```sql
CREATE TABLE orders (
    id BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (id),
    INDEX idx_orders_tenant_created (tenant_id, created_at)
);

-- :tenant_id phải lấy từ principal đã xác thực và được ủy quyền.
SELECT id, status, created_at
FROM orders
WHERE id = :order_id AND tenant_id = :tenant_id;
```

Không lấy `tenant_id` do caller tự gửi làm nguồn tin cậy. Với quan hệ cha-con, cần kiểm tra `tenant_id` của cả bản ghi cha và con. Nên thiết kế khóa ngoại/unique constraint có tenant component khi cấu trúc dữ liệu cho phép, để tránh kết nối tham chiếu nhầm tenant. Nếu database engine hỗ trợ **row-level security (RLS)**, có thể bổ sung chính sách ở DB; không mặc định mọi phiên bản ApsaraDB RDS/MySQL đều có RLS tương tự PostgreSQL. Khi dùng connection pool, phải tránh tenant context rò rỉ giữa các request và transaction.

**Backup/restore là một đường vượt ranh giới thường bị bỏ quên:** bản snapshot chứa dữ liệu nhiều tenant, quyền đọc backup phải hạn chế, thao tác restore cần đúng môi trường đích và kế hoạch xóa dữ liệu khi tenant rời hệ thống. Nếu dùng database chung, việc khôi phục một tenant riêng có thể phức tạp và cần runbook đã kiểm thử.

### 8.2. OSS: bucket riêng hoặc prefix riêng

- **Bucket riêng theo tenant:** dễ thiết lập quyền, lifecycle, log và mã hóa riêng; tăng số lượng resource cần quản lý.
- **Bucket dùng chung với prefix theo tenant:** tối ưu vận hành, nhưng cần kiểm tra policy `GetObject`/`PutObject`/`ListBucket`, điều kiện prefix và xử lý object key chuẩn hóa.

Ví dụ cấu trúc logic:

```text
oss://commerce-saas-prod/
  tenants/alpha/invoices/...
  tenants/beta/invoices/...
  tenants/regulated/invoices/...
```

Ví dụ nguy hiểm: backend nhận `objectKey` từ client rồi dùng credential OSS có quyền đọc toàn bucket. Kẻ tấn công sửa key từ `tenants/alpha/...` sang `tenants/beta/...` để đọc dữ liệu. Cần xây key từ **tenant đã xác thực + resource đã được phép**, giới hạn quyền RAM/bucket policy theo prefix hoặc bucket, và chỉ phát hành signed URL cho object đã qua authorization. Nếu dùng STS credential riêng tenant, phải kiểm tra chính xác policy thu hẹp quyền và thời hạn credential.

OSS server-side encryption với KMS giúp bảo vệ dữ liệu lưu trữ, nhưng **không tự phân quyền tenant**. Nếu workload cùng có quyền giải mã và đọc object, encryption không ngăn được đọc chéo. Cân nhắc key riêng theo vùng bảo mật; kiểm soát quyền `Decrypt`/quản trị key, rotation và cơ chế khôi phục theo yêu cầu thực tế.

### 8.3. Cache, queue, search index, analytics

| Hệ thống dùng chung | Rủi ro | Biện pháp |
| --- | --- | --- |
| Redis/Tair cache | Key `order:123` trùng giữa tenant; cache poisoning | Key namespace `tenant:alpha:order:123`, TTL, auth/ACL và tách instance khi rủi ro cao |
| Message queue | Consumer tenant A đọc message tenant B hoặc chuyển sai destination | Topic/queue/consumer group và credential theo policy, kiểm tra tenant context trong payload |
| Search/OpenSearch/Elasticsearch | Query bỏ filter tenant, alias/index sai | Index/alias riêng hoặc query-time authorization và kiểm thử xuyên tenant |
| Warehouse/analytics | Báo cáo chứa dữ liệu nhiều tenant vượt quyền người xem | Row/column permission phù hợp, masking, dataset view và audit |
| Log/trace | Bản ghi chứa PII hoặc thuộc tenant khác | Log redaction, phân quyền xem, retention và quyền export |

Với tác vụ async, tenant context không tự đi theo `ThreadLocal` sang worker khác, và không nên tin trường `tenant_id` trong message chỉ vì message đến được queue. Producer/consumer phải truyền định danh đã xác thực hoặc mã ký, ràng buộc tenant vào authorization của từng hành động và kiểm soát retry, dead-letter queue, replay để không thực thi sai tenant.

## 9. Bảo vệ tenant ở tầng API Spring Boot

**Quy tắc bắt buộc:** tenant đang thao tác phải được suy ra từ **identity đã xác thực** và được kiểm tra quyền với tài nguyên đích; path/header/body chỉ có thể là *yêu cầu chọn tenant* và phải được authorize, không tự được tin cậy.

### 9.1. Luồng xử lý an toàn

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Spring Boot API
    participant IDP as Identity Provider
    participant DB as RDS / Repository
    C->>API: GET /orders/42 + Bearer JWT
    API->>IDP: Xác minh JWT qua khóa công khai/cấu hình tin cậy
    IDP-->>API: Principal hợp lệ + membership tenant
    API->>API: Quyết định tenant được phép và action
    API->>DB: SELECT ... WHERE id=42 AND tenant_id=alpha
    DB-->>API: Đơn hàng alpha hoặc không có bản ghi
    API-->>C: 200 hoặc 404/403 theo chính sách
```

Sơ đồ mô tả logic xác minh; ứng dụng thực tế có thể tự xác thực chữ ký JWT dựa trên JWKS đã cấu hình/cached, không nhất thiết gọi IdP qua mạng ở mỗi request. JWT phải được kiểm tra signature, issuer, audience, thời hạn và các điều kiện liên quan theo thiết kế OAuth2/OIDC.

### 9.2. Ví dụ Spring Data JPA scope theo tenant

```java
// Minh họa phần repository: không cung cấp findById(id) cho luồng tenant-scoped.
public interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndTenantId(Long id, String tenantId);
}

@Service
@RequiredArgsConstructor
public class OrderService {
    private final OrderRepository orders;

    @Transactional(readOnly = true)
    public OrderDto getOrder(long orderId, AuthorizedTenant tenant) {
        // AuthorizedTenant do lớp authentication + authorization tạo ra.
        Order order = orders.findByIdAndTenantId(orderId, tenant.id())
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return OrderDto.from(order);
    }
}
```

Trong ví dụ, `AuthorizedTenant` là kiểu ứng dụng tự định nghĩa, **không phải class của Spring Framework**. Nó chỉ nên được tạo sau khi kiểm tra principal có membership/role hợp lệ với tenant tương ứng. `@RequiredArgsConstructor` là annotation từ Lombok nếu dự án dùng Lombok; có thể thay bằng constructor thuần Java. Bên ngoài service, cấu hình Spring Security và chính sách chọn tenant vẫn cần được thực hiện đầy đủ.

Ví dụ logic authorization:

```java
// Pseudocode cho lớp security, không phải API Spring Security nguyên bản.
AuthenticatedPrincipal principal = verifyAndParseJwt(request.bearerToken());
String selectedTenant = request.pathTenantId();

if (!principal.allowedTenants().contains(selectedTenant)) {
    throw new AccessDeniedException("Tenant access denied");
}

AuthorizedTenant tenant = new AuthorizedTenant(selectedTenant);
return orderService.getOrder(request.orderId(), tenant);
```

Ứng dụng có thể cho phép user thuộc nhiều tenant, nhưng mỗi request cần xác định **tenant context cụ thể** và hành động được phép. Kiểm tra role phải gắn với tenant (`ADMIN@alpha` không suy ra `ADMIN@beta`). Đừng trả về thông tin khác nhau quá chi tiết giúp dò sự tồn tại của object tenant khác; chính sách trả `404` hoặc `403` phải nhất quán với yêu cầu sản phẩm và bảo mật.

### 9.3. Các lỗi ứng dụng phổ biến

| Lỗi | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Dùng `X-Tenant-Id` do client sửa được | Bypass tenant authorization | So khớp với principal membership và quyền trên resource |
| ORM query thiếu `tenant_id` | Trả dữ liệu tenant khác | Repository scoped, policy tầng dữ liệu và negative test |
| Cache key chỉ có object ID | Trả dữ liệu từ cache tenant khác | Key có tenant ID đã xác thực, tách cache nếu cần |
| Job async thiếu tenant context | Ghi/xóa sai database/schema | Message contract, context propagation và kiểm tra authorization |
| Signed OSS URL tạo trước khi kiểm tra quyền | Rò rỉ object nhạy cảm | Authorize object trước khi ký URL, thời hạn ngắn |
| Dùng một quyền admin DB cho toàn backend | Bất kỳ query lỗi nào có thể ảnh hưởng rộng | Credential tối thiểu, DB/schema riêng hoặc RLS nếu hỗ trợ |
| Chỉ kiểm tra tenant ở frontend | Client gọi API trực tiếp | Kiểm tra tại backend cho mọi request/hành động |

## 10. Quản trị khóa, secret và dữ liệu nhạy cảm

Với hệ thống đa tenant, secret không chỉ gồm mật khẩu DB: còn có API token, certificate, webhook signing key, credential object storage và khóa mã hóa. Thiết kế nên có:

1. **Phân loại secret theo tenant và môi trường:** production riêng staging; regulated có namespace/vault/role phù hợp.
2. **Kho lưu trữ an toàn:** dùng Alibaba Cloud KMS/Secrets Manager hoặc giải pháp quản lý secret được phê duyệt; không lưu secret trong Git hay baking vào image.
3. **Quyền lấy secret tối thiểu:** workload chỉ lấy secret của chính nó; audit ai/role nào đã truy cập và khi nào.
4. **Kế hoạch rotation:** cập nhật credential mà không gây downtime kéo dài; kiểm tra ứng dụng reload khi secret đổi.
5. **Mã hóa dữ liệu:** TLS cho traffic được bảo vệ, mã hóa at rest cho RDS/OSS theo khả năng dịch vụ, quản lý quyền KMS key độc lập với quyền đọc dữ liệu.
6. **Kế hoạch thu hồi:** khi tenant offboard hoặc bị compromise, có khả năng thu hồi token, credential, quyền bucket, webhook và key theo quy trình.

**Chú ý:** tách key KMS riêng theo tenant giúp phân phạm vi quản trị và thu hồi trong một số thiết kế nhưng tăng overhead/quota/phí; đồng thời ứng dụng vẫn phải thực thi data authorization. Nếu key bị xóa hoặc mất khả năng giải mã, dữ liệu đã mã hóa có thể không phục hồi; thao tác key lifecycle phải được quản trị chặt.

## 11. Giảm tác động noisy neighbor và nâng khả năng sẵn sàng

Cô lập về dữ liệu không tự bảo đảm về hiệu năng. Nếu `alpha` tạo tải đột biến, `beta` có thể bị giảm throughput do dùng chung CPU, connection pool, database IOPS hoặc queue consumer. Cần kiểm soát **resource fairness** và **capacity**.

| Tầng | Biện pháp | Rủi ro được giảm |
| --- | --- | --- |
| Edge/API | Rate limit theo tenant, concurrency limit, quota, circuit breaker | Một tenant gây quá tải gateway/API |
| ACK | CPU/memory requests/limits, ResourceQuota, PriorityClass hợp lý, node pool riêng | Pod chiếm hết tài nguyên node/cluster |
| JVM | Thread pool/bulkhead, queue giới hạn, timeout | Request tenant A làm hết worker thread của tenant B |
| Database | Connection pool, query timeout, pool/instance riêng khi cần | Tenant A chiếm hết connection/IOPS |
| Cache/queue | TTL, namespace, quota, consumer group và backpressure | Cache eviction hoặc backlog lan sang tenant khác |
| Storage | Limit object count, băng thông và lifecycle phù hợp | Một tenant làm tăng nhanh chi phí/lưu trữ |

**Ví dụ định lượng:** nếu database dùng chung có thể phục vụ 1.000 truy vấn/s theo SLO, `alpha` đột ngột dùng 900 truy vấn/s và `beta` cần 300 truy vấn/s, tổng nhu cầu 1.200 vượt capacity. NetworkPolicy không giải quyết vấn đề này; cần rate limit, quota, workload tuning hoặc DB riêng. Khi quyết định dùng chung dependency, phải kiểm thử tải hỗn hợp để tìm mức ảnh hưởng giữa các tenant.

Isolation cũng có thể làm tăng chi phí. Dedicated cluster/node/database giảm blast radius nhưng tăng số instance, overhead quản trị, backup, patch và monitor. Lựa chọn cần dựa trên **chi phí rủi ro** cùng chi phí hạ tầng, không chỉ hóa đơn compute.

## 12. Giám sát, audit và phát hiện vượt ranh giới

Một mô hình cô lập chỉ đáng tin khi có thể chứng minh ranh giới đang được thực thi và phát hiện được những thay đổi bất thường. Kết hợp nguồn quan sát có sẵn trên Alibaba Cloud và ứng dụng:

| Nguồn | Tín hiệu cần thu | Giá trị |
| --- | --- | --- |
| ActionTrail và log thay đổi cấu hình | Tạo/sửa RAM policy, security group, OSS bucket policy, KMS key, VPC | Phát hiện privilege escalation và configuration drift |
| Cloud Firewall/VPC flow logs khi cấu hình phù hợp | Kết nối bị chặn/cho phép bất thường giữa các vùng | Phát hiện lateral movement hoặc egress không mong đợi |
| ACK audit/log/policy | Kubernetes API changes, pod privileged, RBAC, namespace | Xem ai mở rộng quyền hoặc tạo workload rủi ro |
| SLS application logs | `tenant_id` đã chuẩn hóa, `principal_id` pseudonymous, `resource_type`, `action`, `outcome`, `trace_id` | Tương quan truy cập, phát hiện `403` và hành vi dò tài nguyên |
| ARMS/CloudMonitor metrics | Error rate, p95, CPU, OOM, network, quota, DB connection | Phát hiện noisy neighbor và suy giảm SLO |
| RDS/OSS service audit logs | Truy cập dữ liệu/đối tượng bất thường, thao tác xóa, thay đổi ACL | Điều tra sự kiện ở lớp dữ liệu |

Không log plaintext token, thông tin thanh toán hoặc toàn bộ PII khi điều tra an ninh. Nếu ghi `tenant_id` trong log/metric, cần phân tích **cardinality**, quyền xem và chi phí; không gắn ID người dùng hoặc order ID vào mọi nhãn metric. Với dữ liệu nhạy cảm có thể tách Logstore và quyền truy cập riêng theo vùng nhạy cảm.

### 12.1. Alert và chỉ số kiểm soát

- Phát cảnh báo khi có thay đổi RAM/bucket policy/security group làm rộng phạm vi truy cập ngoài thay đổi đã duyệt.
- Theo dõi số lần truy cập chéo tenant bị từ chối, kết hợp rate limit để tránh brute-force resource IDs.
- Phát hiện pod chạy privileged/hostPath mới, workload sử dụng service account có quyền cloud rộng bất thường.
- Theo dõi traffic từ namespace public API tới subnet sensitive data ngoài allowlist.
- Theo dõi `p95`, error rate, DB connection và throttling **theo tenant hoặc workload pool** nếu cần phân tích noisy neighbor; tránh dùng nhãn có cardinality vô hạn.

Sự kiện có nhãn tenant trong log không chứng minh principal thực sự thuộc tenant đó; phải đảm bảo trường này đến từ **authorization đã xác thực**, không phải nội dung request chưa tin cậy.

## 13. Kiểm thử ranh giới và xử lý sự cố

### 13.1. Ma trận kiểm thử tích cực và tiêu cực

Với tenant `alpha` và `beta`, chỉ chạy các bài thử trên môi trường được phép và dữ liệu test. Mỗi tình huống nên ghi kết quả mong đợi ở nhiều lớp:

| Thử nghiệm | Kết quả mong đợi | Lớp kiểm soát |
| --- | --- | --- |
| User alpha đọc đơn hàng alpha | Thành công nếu role và object permission đúng | API/DB |
| User alpha thay `orderId` thành ID của beta | `403` hoặc `404`, không rò rỉ dữ liệu beta | API/DB |
| User alpha tự gửi `X-Tenant-Id: beta` | Bị từ chối nếu không có quyền beta | Authentication/authorization |
| Pod alpha gọi service internal của beta ngoài allowlist | Network bị chặn | ACK NetworkPolicy/SG |
| Pod public API gọi DB admin trực tiếp | Không có đường kết nối/quyền | VPC/SG/DB allowlist |
| Pod alpha thử đọc object OSS beta | AccessDenied hoặc không thấy object | RAM/OSS policy |
| Role alpha thử lấy secret/KMS key beta | Bị từ chối và được audit | RAM/KMS/secret manager |
| Tenant alpha tạo tải vượt hạn mức test | Beta vẫn đáp ứng SLO mục tiêu hoặc mức suy giảm có giải thích | Rate limiting/quota/capacity |
| Audit export của alpha | Không chứa dữ liệu beta | Log/analytics authorization |
| Restore backup beta vào môi trường alpha | Bị quy trình/permission chặn hoặc kiểm soát rõ | Backup/runbook/RAM |

Một bài test “đúng là bị lỗi” chưa đủ chứng minh an toàn. Phải xác định **bị lỗi vì lý do nào**: network policy deny, application authorization deny hay môi trường đích không chạy? Ví dụ `Connection refused` do service down không chứng minh NetworkPolicy đang thực thi. Nên theo dõi log deny, packet connectivity và trạng thái dependency cùng thời điểm.

### 13.2. Quy trình diễn tập tối thiểu

1. Chụp baseline cấu hình tài khoản, network, policy, workload, DB và dữ liệu test.
2. Tạo hai principal khác tenant, ít nhất một principal có role quản trị **trong chính tenant của họ**.
3. Tạo đơn hàng và object OSS riêng cho mỗi tenant với marker không nhạy cảm.
4. Thử truy vấn BOLA/IDOR, sửa header/path/body, gọi API bulk/list/search, cập nhật/xóa và retry job async.
5. Thử kết nối ngang giữa pod/namespace và kết nối tới subnet data/private; quan sát allow/deny.
6. Thử gọi OSS/KMS/secret bằng workload identity không thuộc tenant đích; ghi mã lỗi và audit.
7. Tạo tải có kiểm soát từ một tenant để xác minh quota, pool và mức ảnh hưởng lên tenant khác.
8. Lập biên bản kết quả và bằng chứng; khôi phục cấu hình test, xóa dữ liệu giả và xác nhận không còn quyền tạm.

### 13.3. Khi phát hiện truy cập chéo tenant

Quy trình ứng cứu cần phù hợp chính sách tổ chức, thường gồm: dừng hoặc hạn chế đường truy cập đang bị khai thác; thu hồi credential nghi bị lộ; bảo toàn audit/log liên quan; xác định các object, tenant và thời gian bị ảnh hưởng; vá quy tắc authorization hoặc policy; kiểm thử regression trước khi mở lại; và xử lý nghĩa vụ thông báo theo hợp đồng/quy định. Không vội xóa log hay hạ tầng làm mất chứng cứ.

## 14. Vòng đời tenant: onboarding, thay đổi và offboarding

Cô lập tenant phải được thực thi nhất quán khi tenant mới được tạo, tăng gói dịch vụ, chuyển vùng, kết thúc hợp đồng hoặc thực hiện yêu cầu xóa dữ liệu.

### 14.1. Onboarding có thể tự động hóa

Quy trình tham chiếu:

1. Tạo định danh tenant bất biến và bản ghi metadata lưu loại dữ liệu, yêu cầu compliance, region và isolation tier.
2. Provision resource theo tier: database/schema/bucket/prefix/queue, namespace/node pool nếu cần, RAM role/service account, key/secret và log sink.
3. Áp policy deny-by-default, gắn ownership/tag và đặt quotas, budget, retention.
4. Seed dữ liệu tối thiểu, xác nhận backup/encryption/monitoring hoạt động.
5. Chạy **negative test** chéo tenant trước khi mở truy cập và ghi kết quả vào release gate.

Nên dùng IaC như Terraform/ROS/Cloud Development Toolkit phù hợp hệ sinh thái nhóm để bảo đảm cấu hình có thể tái lập. Tránh copy/paste policy giữa tenant rồi quên đổi ARN, prefix hoặc tên resource; dùng module có validation và review thay đổi.

### 14.2. Offboarding không chỉ là xóa tài khoản ứng dụng

Một tenant có thể để lại object OSS, DB records, cache, backups, DLQ messages, trace/log và secret. Quy trình offboarding cần xác định rõ **dữ liệu nào phải xóa, dữ liệu nào phải giữ theo pháp lý/audit, giữ đến bao giờ, ai có quyền xác nhận**. Thu hồi token/role, ngừng consumer/job, xóa hoặc chuyển tài nguyên đúng phạm vi, cập nhật billing và lưu bằng chứng hoàn thành. Không xóa key mã hóa trước khi xử lý yêu cầu giữ backup cần giải mã.

## 15. Tối ưu chi phí và lựa chọn mức cô lập

Lựa chọn mức cô lập phải tính cả hạ tầng lẫn vận hành:

| Phương án | Hạ tầng | Vận hành | Khi nên cân nhắc |
| --- | --- | --- | --- |
| Shared app + DB có tenant scope | Ít instance/resource | Kiểm thử authorization rất nghiêm ngặt | Nhiều tenant nhỏ, dữ liệu có mức nhạy cảm tương đồng |
| DB/schema/bucket riêng | Trung bình | Migration, backup, lifecycle theo tenant | Cần tách dữ liệu, restore hoặc chính sách TTL riêng |
| Node pool/namespace riêng | Trung bình đến cao | Quản trị policy và tài nguyên ACK | Workload nhạy cảm hoặc tải không đồng đều |
| Cluster/VPC/account riêng | Cao hơn | CI/CD, quan sát, network, IAM, patch nhiều môi trường | Tenant được yêu cầu ranh giới mạnh, dữ liệu rất nhạy cảm |

Chi phí không nhất thiết tăng tuyến tính theo số tenant vì có shared platform overhead, resource reservation, capacity headroom và cơ chế tính phí khác nhau của ECS, ACK, RDS, OSS, VPC egress, SLS/ARMS/KMS. Cần đo **cost per tenant**, mức sử dụng CPU/RAM/IOPS và chi phí vận hành theo mô hình thực tế; không suy luận từ một price list trừ khi đã chốt region/cấu hình.

**Ví dụ định lượng minh họa:** một node pool dùng chung đang giữ được hiệu suất trung bình 60% CPU, còn mỗi tenant dùng node riêng chỉ chạy 15–25% CPU. Dedicated node có thể tăng chi phí compute nhàn rỗi nhưng đổi lại giảm tác động noisy neighbor và hỗ trợ yêu cầu bảo mật. Đây là bài toán đánh đổi cần tính theo độ nhạy và SLO của tenant, không có một ngưỡng CPU mặc định để quyết định dùng shared hay dedicated.

## 16. Bài thực hành: phân đoạn hai tenant và một vùng nhạy cảm

**Yêu cầu:** triển khai lab `alpha`, `beta` trên ACK hoặc ECS và một workload `sensitive-processor` độc lập về network policy. Không cần tạo nhiều tài khoản trả phí nếu không có quyền; mục tiêu của lab là **chứng minh bằng phép thử** rằng ranh giới ứng dụng, mạng và dữ liệu hoạt động. Nếu môi trường chỉ có một cluster, phần tài khoản/VPC riêng có thể trình bày như thiết kế và ma trận policy thay vì tạo tài nguyên thật.

### Phần A — Thiết kế

Vẽ sơ đồ thể hiện client → gateway → `order-api` → RDS/OSS/queue, phân loại luồng `alpha`, `beta` và `sensitive-processor`. Tạo bảng mô tả **ai được gọi ai, protocol/port gì, từ namespace/subnet nào, với identity và quyền dữ liệu nào**. Đặt nguyên tắc mặc định từ chối; mở đúng các luồng cần thiết cho ứng dụng.

### Phần B — Ứng dụng và dữ liệu

Tạo hai token test đã ký hợp lệ với membership `alpha` và `beta`; tạo hai đơn hàng khác tenant. Viết repository truy vấn có `tenant_id` và kiểm thử endpoint xem chi tiết, danh sách, cập nhật, xóa. Kiểm tra đường truy vấn cache, file OSS và job async không bỏ qua tenant context.

### Phần C — Network và workload

Nếu dùng ACK có NetworkPolicy được CNI thực thi, tạo namespace, default deny và allowlist cần thiết. Kiểm tra pod không được phép truy cập namespace khác và pod hợp lệ vẫn gọi được API. Với ECS, dùng security group tương đương theo lớp máy/ENI và kiểm chứng ingress/egress. Không áp default deny lên namespace production chưa có ma trận đường đi và rollback.

### Phần D — IAM, dữ liệu và kiểm toán

Tạo role hoặc credential test giới hạn vùng OSS alpha, xác nhận truy cập object beta bị từ chối; kiểm tra quyền secret. Bật nguồn log phù hợp để ghi nhận denial, thay đổi policy và kết quả request. Không ghi token hay dữ liệu cá nhân vào log kiểm thử.

### Phần E — Test tải và khôi phục

Phát tải giới hạn từ alpha và đo p95/error rate của beta để tìm noisy neighbor. Mô phỏng thay đổi policy sai trong lab, khôi phục bằng cấu hình đã review, chạy lại negative tests. Nếu có backup test, xác minh không thể restore nhầm dữ liệu beta vào vùng alpha qua quy trình hiện tại.

### Biên bản nghiệm thu

```text
Project/module:       CLOUD_PROVIDERS_ALIBABA
Chủ đề:               Tenant isolation / sensitive workload segmentation
Môi trường/region:    <ACK/ECS, VPC/zone, version>
Tenant:               alpha / beta / regulated (lab nếu có)
Isolation tier:       <shared/namespace/dedicated>
Identity:             <RAM role, service account, principal test>
Network policy:       <các luồng allow và deny; bằng chứng test>
Data boundary:        <database/schema, OSS scope, cache/queue>
AuthZ boundary:       <rule membership, object permission, API tests>
Secret/KMS:           <phạm vi truy cập và rotation>
Observability:        <audit log, deny event, trace ID mẫu đã ẩn>
Performance/cost:     <p95, throughput, resource quota, ước phí>
Tests pass/fail:      <positive/negative scenarios và kết quả>
Rollback/owner:       <cách hoàn tác, người chịu trách nhiệm>
```

**Tiêu chí đạt:** mọi truy cập hợp lệ trong phạm vi tenant thành công; mọi thao tác vượt tenant được từ chối ở lớp phù hợp; network default deny/allowlist được kiểm chứng; credential của tenant không truy cập dữ liệu tenant khác; alert/audit cho thay đổi quan trọng hoạt động; và đã xác định chi phí cùng giới hạn còn lại của mô hình cô lập.

## 17. Các sai lầm thường gặp

1. **Cho rằng mỗi Kubernetes Namespace là tenant isolation đầy đủ:** namespace không mặc định cấm kết nối mạng hay chia sẻ kernel.
2. **Chỉ dựa vào tenant ID từ header:** client có thể sửa header; phải liên kết với danh tính và quyền đã xác thực.
3. **Coi private subnet là đủ:** trong cùng VPC, traffic có thể được định tuyến; cần SG/NACL/NetworkPolicy và xác thực dịch vụ.
4. **Dùng một RAM role có quyền trên mọi bucket:** một workload bị lộ credential kéo theo nhiều tenant.
5. **Bỏ quên cache, queue, log, backup và analytics:** các đường dữ liệu ngoài API/DB có thể rò rỉ chéo tenant.
6. **Cấu hình allow `0.0.0.0/0` cho DB/quản trị:** mở rộng bề mặt tấn công và tăng khả năng di chuyển ngang.
7. **Dùng chung pool không giới hạn:** một tenant tạo nhiều request làm tenant khác timeout dù không đọc được dữ liệu họ.
8. **Triển khai deny-all mà không test phụ thuộc:** DNS, health probe hoặc kết nối RDS có thể bị chặn, gây outage.
9. **Nhầm key mã hóa với cơ chế authorization:** có ciphertext không đồng nghĩa người có quyền giải mã/đọc đã được phân theo tenant.
10. **Kiểm thử chỉ đường thành công:** thiếu negative test chéo tenant, đặc biệt các thao tác bulk/update/delete, background job và signed URL.

## 18. Câu hỏi tự kiểm tra

1. Vì sao tách tenant thành hai namespace ACK nhưng không có NetworkPolicy và RBAC phù hợp vẫn chưa đủ bảo vệ?
2. Một service alpha có security group chỉ cho phép kết nối RDS. Tại sao vẫn có thể đọc dữ liệu beta trong cùng database?
3. Hãy so sánh mức độ bảo vệ và chi phí của shared table, database riêng và tài khoản cloud riêng theo tenant.
4. Vì sao `X-Tenant-Id: beta` trong request không phải là bằng chứng user có quyền đối với beta?
5. Nếu mỗi tenant dùng chung một OSS bucket theo prefix, cần kiểm tra những quyền nào ngoài `GetObject`?
6. `namespaceSelector` và `podSelector` trong cùng một phần tử `from` của NetworkPolicy khác hai phần tử `from` độc lập như thế nào?
7. Làm sao tránh cache key collision và tenant context mất khi message được xử lý bất đồng bộ?
8. Tenant A tạo tải khiến tenant B có p95 vượt SLO. Những biện pháp nào xử lý ở gateway, JVM, ACK và database?
9. Với một tenant bị rò rỉ credential runtime, những bằng chứng và cách thu hồi nào cần có ở RAM, KMS, OSS và logs?
10. Khi offboarding một tenant, vì sao xóa user account là chưa đủ? Hãy liệt kê các nơi dữ liệu/credential có thể còn tồn tại.

## 19. Tài liệu tham khảo

Các tài liệu chính thức dưới đây là điểm tra cứu cấu hình chi tiết theo phiên bản dịch vụ, vùng triển khai và chức năng được cấp quyền; khi triển khai thực tế cần xác minh điều kiện hỗ trợ cụ thể:

- [Alibaba Cloud VPC documentation](https://www.alibabacloud.com/help/en/vpc/): VPC, vSwitch, route, NACL và kết nối private.
- [Alibaba Cloud ECS documentation](https://www.alibabacloud.com/help/en/ecs/): security group, ECS instance/ENI và thiết kế truy cập mạng.
- [Alibaba Cloud Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/): namespace, network policy, node pool, workload security và bảo vệ cluster.
- [Alibaba Cloud Resource Access Management (RAM)](https://www.alibabacloud.com/help/en/ram/): user/role, STS, policy và quyền tối thiểu.
- [Alibaba Cloud Object Storage Service (OSS)](https://www.alibabacloud.com/help/en/oss/): bucket/prefix policy, credential, signed URL và mã hóa.
- [Alibaba Cloud Key Management Service (KMS)](https://www.alibabacloud.com/help/en/kms/): key permission và secret management.
- [Alibaba Cloud ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/): audit cloud API và truy vết thay đổi quyền.
- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): cú pháp `podSelector`, `namespaceSelector`, ingress/egress và yêu cầu CNI hỗ trợ.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): Broken Object Level Authorization và những lỗi phân quyền API liên quan.

**Điểm cần ghi nhớ:** Tenant isolation hiệu quả phải được thực thi ở **danh tính, ứng dụng, dữ liệu, mạng, runtime và vận hành**. Trên Alibaba Cloud, VPC, security group, ACK NetworkPolicy, RAM, OSS/RDS và KMS phối hợp để giảm rủi ro; mức bảo vệ thực tế chỉ được xác nhận khi **các phép thử truy cập chéo tenant thất bại đúng cách**, quyền tối thiểu được giám sát và hệ thống vẫn đáp ứng SLO trong giới hạn tài nguyên đã thiết kế.
