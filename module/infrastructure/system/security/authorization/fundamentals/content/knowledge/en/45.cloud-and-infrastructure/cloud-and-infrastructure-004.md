# Security group policy: chính sách kiểm soát luồng mạng trong cloud

## Mục tiêu bài học

Trong chương **Cloud và infrastructure** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài học này hướng dẫn cách thiết kế, áp dụng và kiểm thử **security group policy**: các quy tắc giới hạn những kết nối mạng nào được phép đến hoặc đi khỏi một tài nguyên cloud. Đây là lớp phòng vệ hạ tầng bổ sung cho phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; không thay thế RBAC, ABAC, quyền cấp đối tượng, quyền theo tenant, xác thực hoặc các quyết định tại server.

Sau bài học, bạn có thể:

- Phân biệt **network security group** với **IAM policy**, **application authorization policy**, firewall lớp ứng dụng và network ACL.
- Đặc tả rõ **nguồn, đích, giao thức, cổng, chiều lưu lượng, phạm vi, lý do và thời hạn** của một quy tắc.
- Thiết kế mạng nhiều tầng (load balancer → API → database) với **least privilege**, egress control, tách môi trường và hạn chế di chuyển ngang (*lateral movement*).
- Hiểu những khác biệt quan trọng giữa **AWS Security Group**, **Azure Network Security Group** và **Google Cloud VPC firewall rules**, tránh sao chép sai ngữ nghĩa.
- Viết ví dụ Infrastructure as Code (IaC), review thay đổi, nhận diện cấu hình rủi ro và kiểm thử đường truy cập được phép/bị chặn.
- Giải thích tại sao một kết nối TCP được mở **không có nghĩa** caller được quyền đọc hóa đơn, cập nhật role hoặc truy cập tài nguyên tenant khác.

## 1. Security group policy là gì?

**Security group policy** là tập các quy tắc lọc kết nối mạng gắn với workload hoặc điểm thực thi mạng của nền tảng cloud. Mỗi quy tắc trả lời câu hỏi tương tự:

> Có cho phép lưu lượng **từ nguồn S tới đích D**, theo **giao thức P**, **cổng C**, **chiều ingress/egress** và phạm vi cụ thể hay không?

Ví dụ một dịch vụ hóa đơn có:

- **Application Load Balancer (ALB)** nhận HTTPS từ Internet trên cổng `443`.
- **Invoice API** phục vụ nội bộ trên cổng `8443`, chỉ nên được ALB gọi.
- **PostgreSQL** trên cổng `5432`, chỉ nên được Invoice API kết nối.

Khi áp dụng policy mạng đúng, một máy ảo không liên quan không thể mở kết nối trực tiếp tới database chỉ vì biết địa chỉ IP. Nhưng ngay cả ALB gọi được Invoice API, API **vẫn phải** kiểm tra token/session, user, action, owner/ACL và tenant trước khi trả hóa đơn.

### Các lớp kiểm soát cần phân biệt

| Lớp | Kiểm soát điều gì? | Ví dụ | Không đảm bảo |
| --- | --- | --- | --- |
| **Security group / network firewall** | Kết nối tới/đi từ IP, subnet, workload group, port và protocol | ALB SG được gọi API:8443 | Alice được đọc hóa đơn của Bob |
| **IAM / cloud identity policy** | Principal cloud được phép thao tác với dịch vụ/tài nguyên cloud nào | Workload được gọi một API quản trị cloud cụ thể | Endpoint Invoice API đã kiểm quyền trên từng bản ghi |
| **Authentication** | Danh tính và credential của caller | Kiểm tra JWT issuer, audience, expiry | User có quyền `invoice:export` |
| **Application authorization** | Subject–action–resource–context theo RBAC/ABAC | Alice chỉ đọc invoice thuộc tenant A và được chia sẻ | Cổng DB không bị mở cho Internet |
| **WAF / API protection** | Mẫu request tầng ứng dụng, giới hạn và lọc lưu lượng | Chặn một số request HTTP rủi ro | Kiểm tra owner/tenant cho mọi object |
| **Encryption / mTLS** | Bảo mật luồng truyền và có thể xác thực peer | TLS giữa ALB và API; mTLS giữa services | Có permission nghiệp vụ sau khi xác thực peer |

**Kết luận:** security group là **điểm thực thi chính sách mạng** (*network enforcement point*), còn quyết định “user X được làm action Y trên object Z trong tenant T” cần một **điểm thực thi phân quyền ứng dụng** ở service hoặc tầng dữ liệu.

## 2. Từ subject–action–resource–context đến chính sách mạng

Mô hình phân quyền của module vẫn hữu ích để đặt câu hỏi, nhưng đối tượng của một policy mạng khác với đối tượng của một policy nghiệp vụ:

| Chiều | Trong security group policy | Trong application authorization |
| --- | --- | --- |
| **Subject / source** | Địa chỉ CIDR, subnet, nguồn được tham chiếu theo SG hoặc tiêu chí workload do nền tảng hỗ trợ | User, service principal, actor và effective subject |
| **Action** | Kết nối mạng ingress/egress với TCP/UDP/ICMP, cổng liên quan | `invoice:read`, `invoice:update`, `role:assign` |
| **Resource / destination** | NIC/instance/workload group, subnet, địa chỉ/cổng đích | Hóa đơn, file, báo cáo, role assignment, đối tượng tenant |
| **Context** | VPC/VNet, hướng đi, giao thức, phạm vi mạng, vùng/môi trường, thời điểm triển khai | Tenant membership, owner, ACL, role, ABAC, delegation, policy revision |
| **Decision** | Cho hoặc chặn lưu lượng mạng | ALLOW/DENY quyết định nghiệp vụ và bảo vệ dữ liệu |

Một SG rule tham chiếu đến **security group của API** không có nghĩa cloud đã xác thực danh tính **người dùng** đang gọi API. Nếu một workload không đáng tin được gắn vào security group đã được cho phép, nó có thể có đường mạng tương tự. Vì thế quyền tạo, chỉnh và gán network policy cũng là một tài sản cần bảo vệ bằng IAM.

### Câu hỏi thiết kế quan trọng

Khi viết policy mạng, hãy trả lời:

1. Workload nào **thật sự cần** nói chuyện với workload nào?
2. Giao thức/cổng nào là tối thiểu và chiều kết nối do ai khởi tạo?
3. Traffic nguồn được xác định bằng CIDR hay bằng nhóm workload đáng tin?
4. Phạm vi áp dụng là môi trường production/staging, VPC/VNet, subnet, tài khoản cloud hay dự án?
5. Quy tắc có thay đổi khi hệ thống autoscale, có NAT, proxy, private endpoint hoặc service mesh không?
6. Có đường thay thế qua peering, VPN, endpoint công khai, IPv6, load balancer hoặc job/worker không?
7. Ai được phê duyệt thay đổi và làm sao chứng minh một cổng ngoài whitelist bị chặn?

## 3. Ingress, egress, stateful và default behavior

**Ingress (inbound)** là lưu lượng bắt đầu từ bên ngoài đi **vào** tài nguyên được bảo vệ. **Egress (outbound)** là lưu lượng tài nguyên đó chủ động gửi **ra** nơi khác.

Ví dụ:

```text
Internet --HTTPS:443--> ALB --TCP:8443--> Invoice API --TCP:5432--> DB
```

Một policy tốt phải mô tả **hai chiều đường đi** cùng các yêu cầu truy cập hợp lệ. Tuy nhiên nếu firewall **stateful**, traffic phản hồi của một kết nối đã được cho phép thường được tự động nhận diện; không nhất thiết cần mở toàn bộ dải cổng phản hồi để kết nối hoạt động.

### So sánh ngữ nghĩa giữa các nền tảng

| Nền tảng | Cơ chế liên quan | Điểm cần chú ý |
| --- | --- | --- |
| **AWS** | Security Groups gắn với ENI/tài nguyên hỗ trợ | SG là **stateful**, quy tắc **allow** (không khai báo deny trong SG); security group mới thường có outbound allow-all mặc định nếu chưa quản lý; inbound mặc định không mở |
| **Azure** | Network Security Group (NSG) áp dụng cho subnet hoặc network interface | NSG hỗ trợ **allow và deny** theo **priority**, stateful và có các **default rules**; kết hợp rule ở subnet/NIC theo ngữ nghĩa nền tảng |
| **Google Cloud** | VPC firewall rules và các loại firewall policy | Không có đối tượng AWS Security Group tương đương một-một; rule có direction, priority, allow/deny, target theo cơ chế được hỗ trợ; VPC có các **implied** ingress/egress rules |

**Đừng sao chép kết luận “mặc định deny mọi egress” giữa các cloud.** Ví dụ trên AWS, security group mới thường cho phép outbound rộng cho đến khi được cấu hình hạn chế; trên Google Cloud VPC, hành vi implied ingress deny/egress allow cần được xem xét với các rule áp dụng; trên Azure, default NSG rules và thứ tự ưu tiên phải được tính đến.

Những ngữ nghĩa trên là tóm tắt khái quát. Khi triển khai, phải đối chiếu khả năng cụ thể của phiên bản dịch vụ, loại workload và tài liệu nhà cung cấp; các lớp mạng như network ACL, route table, firewall tập trung, private endpoint hoặc network policy của Kubernetes còn có thể ảnh hưởng kết quả.

### Network ACL khác Security Group

Trong AWS, **Network ACL (NACL)** hoạt động ở ranh giới subnet và có ngữ nghĩa **stateless** với rule allow/deny theo thứ tự, khác với **Security Group** stateful gắn ở resource/NIC. Kết nối hợp lệ có thể cần xem xét cổng phản hồi khi đi qua lớp stateless; không áp dụng máy móc logic “đã allow outbound thì phản hồi tự qua” cho mọi thiết bị mạng.

## 4. Kiến trúc ba tầng và security boundary

### Sơ đồ luồng mạng

```mermaid
flowchart LR
    User[Browser / Mobile] -->|HTTPS 443| ALB[Public ALB]
    ALB -->|TLS 8443| API[Invoice API]
    API -->|TCP 5432| DB[(PostgreSQL)]
    API --> IAM[Identity / Policy Service]
    API --> LOG[Audit / Observability]
    Worker[Report Worker] -->|Authorized API| API
    Other[Unrelated Workload] -. Blocked .-> DB
    Internet[Internet] -. Blocked direct .-> API
```

Các khu vực cần xem xét:

- **Public edge:** chỉ ALB hoặc điểm public endpoint được thiết kế để nhận Internet traffic. Không vì ALB đã public mà mở trực tiếp API hoặc DB cho Internet.
- **Application zone:** API chỉ nhận traffic từ những nguồn được phép, ví dụ SG của ALB và service nội bộ thực sự cần kết nối.
- **Data zone:** database chỉ nhận từ API/batch worker đã được cấp quyền mạng, hạn chế egress không cần thiết.
- **Management zone:** truy cập vận hành qua cơ chế quản lý an toàn, có xác thực và audit; không mở SSH/RDP cho toàn Internet theo mặc định.
- **Outbound dependencies:** API có thể cần tới DNS, IAM, log collector, secrets manager hoặc các endpoint riêng; không được bỏ quên rồi nới egress thành allow-all vô thời hạn.

### Một policy baseline minh họa

| Đích | Chiều | Nguồn/đích đối ứng | Giao thức/cổng | Cho phép? | Lý do |
| --- | --- | --- | --- | --- | --- |
| ALB | Ingress | Internet hoặc dải client hợp lệ | TCP/443 | Có, **nếu ALB chủ đích public** | HTTPS entry point |
| ALB | Egress | Invoice API SG | TCP/8443 | Có | Chuyển request tới API |
| Invoice API | Ingress | ALB SG | TCP/8443 | Có | Chỉ load balancer gọi đường này |
| Invoice API | Ingress | Internet | TCP/8443 | Không | Không bypass ALB/WAF |
| Invoice API | Egress | PostgreSQL SG | TCP/5432 | Có | Truy vấn DB |
| Invoice API | Egress | Endpoint IAM, logs đã xác định | Cổng/protocol bắt buộc | Có, phạm vi rõ | Xác thực, kiểm quyền và audit |
| Invoice API | Egress | Internet bất kỳ | TCP/0–65535 | Không theo baseline | Hạn chế exfiltration và kết nối bất kỳ |
| PostgreSQL | Ingress | Invoice API SG | TCP/5432 | Có | Chỉ ứng dụng được kết nối |
| PostgreSQL | Ingress | 0.0.0.0/0 và ::/0 | TCP/5432 | Không | Không public DB |
| PostgreSQL | Ingress | Unrelated Workload | TCP/5432 | Không | Ngăn lateral movement |

Baseline phải được điều chỉnh theo hệ thống thực tế. Đối với IPv6, **`::/0` cũng là phạm vi Internet rất rộng**, không được kiểm tra chỉ IPv4 rồi tuyên bố tài nguyên private.

## 5. Threat model: đường đi nào có thể vượt ranh giới?

### 5.1. Lateral movement trong cùng VPC/VNet

Giả sử `worker-A` và Invoice API ở cùng mạng private. Nếu API ingress cho phép toàn bộ CIDR của VPC trên cổng quản trị, attacker chiếm `worker-A` có thể thử kết nối tới API qua đường vốn dành cho đội vận hành.

Rủi ro không đến từ việc attacker trở thành admin cloud; chỉ cần một workload có điểm bám và **network policy quá rộng**. Phòng vệ là chia theo chức năng, chỉ cho nhóm workload hợp lệ kết nối đúng port, hạn chế quản lý từ các endpoint chuyên trách và thực thi authentication/authorization ở application.

### 5.2. Cross-tenant trong hạ tầng dùng chung

Nếu tenant A và tenant B dùng chung Invoice Service/DB, SG của service có thể hoàn toàn đúng mà API vẫn bị **BOLA/IDOR**: Alice có kết nối hợp lệ tới API và đổi `invoiceId` sang hóa đơn tenant B.

**Security group không đọc tenant ID trong HTTP body/URL để đưa ra quyền nghiệp vụ.** Service phải xác minh subject, action, resource và context tenant hiện hành; repository/query cần lọc đúng tenant/owner/ACL. Với kiến trúc tenant có tài nguyên riêng, SG giúp cô lập mạng giữa các cell/tenant, nhưng **vẫn không thay thế** kiểm quyền ở từng resource.

### 5.3. Open egress và exfiltration

API có thể bị SSRF hoặc code execution. Nếu egress mở tới mọi IP/port, một endpoint bị lợi dụng có thể gửi dữ liệu ra một địa chỉ tùy ý hoặc gọi các dịch vụ nội bộ khác.

Egress whitelist giảm phạm vi nhưng không thay thế kiểm tra input, chặn SSRF, bảo vệ metadata service, quản lý secret, sandbox và identity của workload. Một kẻ tấn công vẫn có thể lợi dụng **đích nằm trong whitelist** nếu ứng dụng thiếu kiểm soát.

### 5.4. Rule tham chiếu group quá rộng

Trên nền tảng hỗ trợ source/destination theo security group, tham chiếu SG thường thể hiện **membership mạng của resource**, không phải “chỉ có ứng dụng hợp lệ”. Nếu có quá nhiều resource được gắn vào `trusted-services-sg`, quy tắc `allow from trusted-services-sg` cũng trở nên rất rộng.

Phải review cả **rule** lẫn **những workload được phép gắn vào nhóm đó**, quyền IAM cho thao tác gán/chỉnh SG, và lifecycle của workload khi autoscale hoặc di chuyển môi trường.

### 5.5. Shadow paths và layer khác

Một thay đổi SG tưởng như đã chặn truy cập nhưng vẫn có:

- Public endpoint thứ hai, IP trực tiếp, IPv6 listener, port quản trị hoặc debug khác.
- Kubernetes Service/Ingress, container port mapping, service mesh policy không nhất quán.
- Peering/VPN/private connectivity thay đổi đường mạng hoặc tập nguồn hợp lệ.
- Load balancer/NAT/proxy khiến source IP quan sát ở lớp kiểm soát khác với IP client thực.
- Một rule khác trong Azure NSG/GCP firewall policy có độ ưu tiên hoặc phạm vi cho phép cao hơn.

Vì vậy phải kiểm tra **effective policy toàn đường đi**, không chỉ đọc một rule IaC riêng lẻ.

## 6. Đặc tả Security group policy trước khi viết IaC

Một rule nên có định danh, chủ thể quản trị, nguồn và lý do rõ ràng:

```yaml
policy_id: NET-INVOICE-API-INGRESS
version: 3
owner: platform-network
service: invoice-api
environment: production
scope:
  network: app-vpc
  workload_group: invoice-api
direction: ingress
source:
  kind: security_group
  reference: application-load-balancer-sg
destination:
  kind: workload
  reference: invoice-api
protocol: tcp
ports: [8443]
effect: allow
business_reason: "ALB forwards authenticated HTTPS traffic to API"
review:
  approver: security-reviewer
  change_reference: CHG-1234
  review_interval: quarterly
```

Đây là **mẫu đặc tả**, không phải schema cấu hình của một cloud. Các giá trị `owner`, `approver` và `change_reference` chỉ minh họa. Nơi có rule tạm thời phải ghi thêm `expires_at`, lý do khẩn cấp và tự động thu hồi, thay vì để ngoại lệ tồn tại vô hạn.

### Cách diễn giải một rule

**Rule:** “ALB SG → Invoice API trên TCP/8443”.

**Không có nghĩa:** “Mọi user đi qua ALB có quyền xem mọi hóa đơn”. Khi request đến API, server phải kiểm tra:

```text
authenticate(caller_credentials) -> verified_principal
authorize(
  subject = verified_principal,
  action = "invoice:read",
  resource = { id: "INV-42", tenant_id: "tenant-a" },
  context = { membership, owner, role, ACL, policy_revision }
) -> ALLOW hoặc DENY
```

Quyết định không có đủ dữ liệu phải **fail closed** thay vì bỏ qua phân quyền vì luồng mạng đã được SG cho qua.

## 7. Ví dụ Terraform cho AWS Security Group

Giả định một VPC đã có **ALB SG** và **database SG** được quản lý riêng. Ví dụ chỉ triển khai **SG của Invoice API**; các biến được cung cấp qua IaC của môi trường. Cấu hình theo cách dùng rule inline trong `aws_security_group`, không trộn cùng tài nguyên quản lý rule riêng cho **cùng một SG**.

```hcl
variable "vpc_id" {
  type = string
}

variable "alb_security_group_id" {
  type = string
}

variable "postgres_security_group_id" {
  type = string
}

resource "aws_security_group" "invoice_api" {
  name_prefix = "invoice-api-"
  description = "Network policy for invoice API"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Application traffic from ALB"
    from_port       = 8443
    to_port         = 8443
    protocol        = "tcp"
    security_groups = [var.alb_security_group_id]
  }

  egress {
    description     = "Database traffic to PostgreSQL SG"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.postgres_security_group_id]
  }

  tags = {
    Name        = "invoice-api"
    Environment = "production"
    ManagedBy   = "terraform"
    Owner       = "platform-network"
  }
}
```

### Phân tích ví dụ

- API nhận TCP/8443 **từ resource thuộc ALB SG** trong phạm vi SG reference hợp lệ, không cho Internet gọi trực tiếp port đó.
- API chủ động kết nối TCP/5432 đến resource thuộc DB SG. Cần thêm rule **ingress trên DB SG từ API SG** và rule **egress trên ALB SG tới API SG** để toàn bộ đường đi hoạt động.
- Ví dụ cố ý chỉ cho API egress đến DB. Trong môi trường thật, API có thể cần **IAM, DNS, log collector, secrets manager, policy service và health-check**; phải khai báo các đường này riêng, ưu tiên private endpoint/destination cụ thể thay vì mở toàn bộ egress.
- SG stateful cho phép traffic phản hồi của kết nối hợp lệ theo ngữ nghĩa AWS. Nhưng phải xem thêm route table, network ACL, endpoint policy và cấu hình ứng dụng.
- SG reference không tự tạo đường mạng giữa hai VPC; phải có kết nối mạng và đáp ứng quy tắc hỗ trợ SG reference tương ứng.

**Lưu ý triển khai:** đây là ví dụ học thuật về cách diễn đạt least privilege, không phải module Terraform production hoàn chỉnh. Provider/resource syntax và cách quản lý lifecycle outbound mặc định phải được xác nhận với phiên bản provider đang dùng. Nếu chuyển sang tài nguyên rule riêng như `aws_vpc_security_group_ingress_rule` hoặc `aws_vpc_security_group_egress_rule`, cần tuân thủ khuyến nghị quản lý nhất quán, tránh hai cơ chế cùng tranh quyền trên một SG. Không apply thay đổi mạng production mà chưa kiểm tra plan, đường quản trị và khả năng rollback.

### Những cấu hình nguy hiểm dễ thấy

```hcl
# Phản ví dụ: không đặt quy tắc này cho database.
ingress {
  from_port   = 5432
  to_port     = 5432
  protocol    = "tcp"
  cidr_blocks = ["0.0.0.0/0"]
}
```

Rule này cho phép **mọi IPv4** làm nguồn cho TCP/5432 ở lớp SG. Nó không tự tạo public route hay làm dịch vụ lắng nghe trên Internet, nhưng tạo **đường cho phép rất rộng** nếu các điều kiện mạng khác cũng mở. Cũng cần kiểm tra `ipv6_cidr_blocks = ["::/0"]`; chỉ scan IPv4 không thể kết luận hệ thống kín.

## 8. Quy trình quản lý chính sách bằng IaC và review

Security group policy cần có vòng đời và bằng chứng như các chính sách phân quyền khác.

```mermaid
flowchart TD
    A[Yêu cầu mở luồng mạng] --> B[Đặc tả nguồn, đích, port và lý do]
    B --> C[Đánh giá threat và scope tenant/môi trường]
    C --> D[Thay đổi IaC và tạo plan]
    D --> E{Review platform + security?}
    E -- Không đạt --> B
    E -- Đạt --> F[Triển khai theo môi trường]
    F --> G[Kiểm thử allow và deny thực tế]
    G --> H[Giám sát, phát hiện drift và review định kỳ]
    H --> I[Thu hồi rule hết nhu cầu]
```

### Thông tin bắt buộc trong pull request

- **Workload và environment** được áp dụng; người chịu trách nhiệm.
- **Source/destination chính xác**: CIDR/SG/reference và lý do lựa chọn.
- **Protocol/port**, ingress/egress, các route/subnet ảnh hưởng.
- **Lý do nghiệp vụ**, ticket/approval, thời gian hiệu lực.
- **Blast radius** nếu nguồn hoặc đích bị chiếm quyền.
- **Thử nghiệm positive và negative**, gồm IPv4/IPv6 nếu có.
- **Rollback** và kịch bản cứu hộ nếu vô tình chặn traffic quản trị, DNS, logging hoặc policy service.

### Quyền chỉnh policy cũng phải được phân quyền

Một service không nên tự thay SG của mình thành `0.0.0.0/0` chỉ vì có cloud credential. IAM cần giới hạn ai được tạo, thay, xóa và **gắn** SG, ở tài khoản/project/region/VPC nào; với thay đổi rủi ro cao có approval hoặc guardrail.

Nguyên tắc phân quyền ở đây vẫn là **subject–action–resource–context**:

```text
subject  = platform-deployer-role
action   = modify-network-security-rule
resource = invoice-api-sg in production-account
context  = approved-change, environment, policy guardrails
```

Cloud IAM policy và tổ chức guardrail giúp hạn chế người/automation thay rule; **SG policy** lại kiểm soát các kết nối của workload sau khi rule được áp dụng. Hai lớp bảo vệ bổ trợ nhau.

### Policy-as-code và drift detection

Có thể tạo kiểm tra trước merge/deploy để phát hiện:

- TCP/22, TCP/3389 hoặc cổng DB mở từ `0.0.0.0/0` / `::/0` ngoài ngoại lệ được phê duyệt.
- Rule all ports/all protocols quá rộng hoặc không có lý do.
- Mở toàn CIDR VPC thay vì một workload group được chỉ định.
- SG production được gắn vào môi trường khác không đúng phạm vi.
- Egress allow-all hoặc nguồn/destination mới ngoài whitelist.
- Rule tạm thời đã quá hạn hoặc không còn owner/phê duyệt.

Không nên chỉ tin bản IaC trong repository: cần **so sánh desired state với effective policy đang triển khai** để phát hiện sửa tay, automation ngoài pipeline, rule drift và lỗi rollout.

## 9. Kiểm thử chính sách mạng và phân quyền ứng dụng

Security group policy nên có **hai tầng bằng chứng**:

1. **Network test:** nơi được phép có thể kết nối đúng dịch vụ/cổng; nơi bị cấm không thể kết nối qua đường mạng cần bảo vệ.
2. **Application authorization test:** một caller hợp lệ về mạng nhưng không đủ quyền trên tenant/object/action phải nhận DENY, không có dữ liệu hoặc tác dụng phụ.

### Ma trận kiểm thử minh họa

| Test | Source | Destination / action | Kỳ vọng |
| --- | --- | --- | --- |
| N1 | Client hợp lệ | ALB HTTPS/443 | Kết nối được, TLS hợp lệ |
| N2 | Internet | Invoice API direct TCP/8443 | Không mở đường truy cập trực tiếp |
| N3 | ALB SG | Invoice API TCP/8443 | Kết nối được |
| N4 | Unrelated Workload | Invoice API TCP/8443 | Bị chặn |
| N5 | Invoice API SG | PostgreSQL TCP/5432 | Kết nối được |
| N6 | Unrelated Workload | PostgreSQL TCP/5432 | Bị chặn |
| N7 | Internet IPv4 | PostgreSQL TCP/5432 | Không có đường trực tiếp |
| N8 | Internet IPv6 | PostgreSQL TCP/5432 | Không có đường trực tiếp |
| N9 | Invoice API | Đích Internet bất kỳ ngoài whitelist | Bị chặn theo baseline |
| N10 | Invoice API | IAM, DNS, audit endpoints đã được duyệt | Hoạt động theo kiến trúc |
| N11 | Workload ngoài môi trường production | Production DB | Bị chặn trừ khi policy có ngoại lệ cụ thể |
| N12 | SG thay đổi bằng tay | Effective cloud policy | Phát hiện drift và alert |
| A1 | Alice (tenant A) qua ALB | `invoice:read` trên invoice của Alice | ALLOW theo RBAC/ABAC |
| A2 | Alice (tenant A) qua ALB | `invoice:read` trên invoice của Bob cùng tenant | DENY nếu không được chia sẻ |
| A3 | Alice (tenant A) qua ALB | `invoice:read` trên invoice tenant B | DENY, không lộ dữ liệu |
| A4 | Viewer qua ALB | `role:assign` hoặc `invoice:export` | DENY nếu thiếu permission |
| A5 | Report Worker được phép kết nối API | Đọc thay Alice ngoài phạm vi Alice | DENY, không bị confused deputy |
| A6 | Admin vừa gỡ quyền Alice | Token Alice còn hạn; cache ALLOW cũ | Quyền bị thu hồi có hiệu lực theo SLA |

Lưu ý **TCP probe thất bại không tự chứng minh SG là lớp chặn**: DNS sai, route không tồn tại hoặc service không lắng nghe cũng có thể làm kết nối không thành. Dùng thông tin đường đi, log/drop counter/flow logs và các công cụ phân tích reachability của cloud để quy trách nhiệm cho lớp mạng cụ thể.

### Pseudocode cho test mạng và application

```typescript
describe("invoice network segmentation", () => {
  it("chỉ ALB được gọi cổng API", async () => {
    const permitted = await probeTcpFrom("alb-test-source", "api", 8443);
    const blocked = await probeTcpFrom("unrelated-worker", "api", 8443);

    expect(permitted).toBe("CONNECTED");
    expect(blocked).toBe("BLOCKED_BY_NETWORK_POLICY");
  });

  it("qua được ALB không đồng nghĩa được đọc hóa đơn khác tenant", async () => {
    const result = await requestThroughAlb({
      token: await tokenFor("alice", "tenant-a"),
      method: "GET",
      path: "/tenants/tenant-b/invoices/INV-B1"
    });

    expect([403, 404]).toContain(result.status); // Theo contract.
    expect(result.body).not.toHaveProperty("amount");
    expect(await adminDb.invoiceExists("tenant-b", "INV-B1"))
      .toBe(true);
  });
});
```

Đây là **pseudocode**: `probeTcpFrom` phải kết hợp kết quả kết nối với công cụ chứng minh nguyên nhân chặn, thay vì gán mọi timeout thành `BLOCKED_BY_NETWORK_POLICY`. Với bài test authorization production, mã `403` hoặc `404` cần chọn **đúng một mã theo contract đã phê duyệt**; assertion linh hoạt trong ví dụ chỉ biểu thị hai cách thiết kế phổ biến.

### Các công cụ kiểm tra hữu ích

- **AWS:** kiểm tra security group effective rules, VPC Flow Logs và công cụ phân tích reachability/đường đi phù hợp.
- **Azure:** effective NSG rules, IP flow verify, flow logs/diagnostic theo dịch vụ được hỗ trợ.
- **Google Cloud:** Connectivity Tests, effective VPC firewall policies/rules và Firewall Rules Logging khi được cấu hình.
- **CI/IaC:** policy-as-code check, plan review, drift detection và bài kiểm thử end-to-end sau deploy.

Các công cụ có giới hạn và khả năng thay đổi theo dịch vụ. Ví dụ **flow log không tự chứng minh ứng dụng đã thực thi RBAC**, còn connectivity test không thay thế request thực có token và policy nghiệp vụ.

## 10. Availability, rollout và incident response

Một thay đổi từ allow-all sang least privilege có thể ngắt dịch vụ nếu quên dependency. Cần xử lý **bảo mật cùng availability**:

1. Đo hiện trạng traffic trong giới hạn logging được phép; phân loại đường thật sự cần so với đường chưa xác định.
2. Định nghĩa policy mục tiêu, source/destination và cổng; thêm endpoint phụ thuộc đã được phê duyệt.
3. Review trong IaC, kiểm tra plan và dự đoán thay đổi đường mạng.
4. Kiểm thử ở môi trường đại diện, có cả luồng được phép và bị từ chối.
5. Rollout có giám sát, cảnh báo, rollback và quyền quản trị thay đổi độc lập.
6. Đối chiếu effective rules, phát hiện drift và gỡ ngoại lệ cũ sau chuyển đổi.

### Khi thấy một rule mở quá rộng

Nếu phát hiện cổng DB mở từ Internet:

- Xác minh **effective exposure** trên toàn đường: SG, route, IP public, NACL/firewall, listener, IPv6.
- Ghi nhận rule ID, owner, tài nguyên liên quan, thời điểm thay đổi và nguồn change để phục vụ điều tra.
- Giới hạn nguồn về các workload được phép, thực hiện theo quy trình khắc phục có kiểm soát nhằm không làm ngừng khôi phục/quản trị.
- Kiểm tra có kết nối hoặc truy cập không mong muốn, IAM và credential liên quan; nếu cần thì luân chuyển secret, cô lập workload bị nghi ngờ.
- Xác minh cả **network deny** lẫn **application deny**, không kết luận đã an toàn chỉ vì TCP probe hiện tại thất bại.
- Cập nhật rule IaC/guardrail/test để lỗi không tái diễn.

**Chú ý phiên đang tồn tại:** thay security group không phải lúc nào cũng đồng nghĩa mọi kết nối đã thiết lập hoặc token/session ở ứng dụng lập tức chấm dứt. Phải kiểm tra hành vi nền tảng và có biện pháp ngắt phiên/credential thích hợp nếu sự cố đòi hỏi.

### Metrics và audit

Theo dõi rule changes, rule wildcard/cidr rộng, SG attach/detach, drift, traffic bị drop và chiều lưu lượng bất thường; kết hợp audit IAM của người thay đổi rule và audit app của quyết định RBAC/ABAC.

Một bản ghi thay đổi mạng cần có:

```json
{
  "event_type": "network_policy.rule_changed",
  "actor": { "kind": "workload", "id": "terraform-deployer" },
  "action": "security_group:update",
  "resource": { "type": "security_group", "id": "invoice-api-sg" },
  "environment": "production",
  "rule": {
    "direction": "ingress",
    "source_ref": "application-load-balancer-sg",
    "protocol": "tcp",
    "port": 8443
  },
  "reason_code": "APPROVED_CONNECTIVITY_CHANGE",
  "change_ref": "CHG-1234",
  "outcome": "APPLIED"
}
```

Đây là cấu trúc audit **minh họa**, không phải sự kiện mặc định của AWS/Azure/GCP. Việc triển khai thật cần dựa trên event API/hạ tầng đáng tin, tránh ghi credential hoặc secret vào log và phân quyền truy cập audit.

## 11. Những anti-pattern thường gặp

| Anti-pattern | Tại sao rủi ro | Cách sửa |
| --- | --- | --- |
| Mở database từ `0.0.0.0/0` hoặc `::/0` | Mở nguồn mạng quá rộng nếu có đường tới DB | Chỉ cho phép SG/workload thực sự cần truy vấn |
| Dùng cả CIDR private VPC thay vì workload SG hẹp | Máy bị chiếm cùng VPC có thể di chuyển ngang | Segment theo vai trò ứng dụng, kiểm soát membership |
| Chỉ kiểm ingress, để egress allow-all vô hạn | Tăng đường exfiltration và gọi dịch vụ không liên quan | Xác định egress dependencies và whitelist phù hợp |
| Gắn mọi instance vào một “trusted SG” | Group tham chiếu trở thành quyền mạng quá rộng | SG theo chức năng, kiểm soát gán SG |
| Chỉ quét IPv4 | Bỏ sót public IPv6 | Kiểm cả IPv4 và IPv6 trên đường truy cập |
| SG production dùng lại trong staging không kiểm soát | Trộn ranh giới môi trường | Namespace và tài khoản/VPC policy riêng |
| Rule mở tạm không có `expires_at` | Privilege creep của network access | TTL, review và tự động thu hồi ngoại lệ |
| Tin rằng port mở = user được phép | Bỏ qua owner, tenant, role và action | PEP RBAC/ABAC ở API/data layer |
| Chỉ kiểm network connectivity, không kiểm trực tiếp API | BOLA/IDOR và function-level vẫn lọt | Negative authorization tests cho user/tenant/object |
| Chỉ chỉnh SG trên console | IaC lệch trạng thái thực, thiếu review/audit | Change management, drift detection và reconciler |
| Mở egress vì ứng dụng gặp timeout chưa rõ nguyên nhân | Che dependency lỗi, mở rộng blast radius | Đo luồng mạng, thêm rule hẹp có bằng chứng |
| Coi SG là ranh giới tenant duy nhất trong shared service | Mọi tenant vẫn gọi cùng endpoint | Kiểm membership, tenant, ACL và repository scoping |

## 12. Bài tập vận dụng

Một nền tảng SaaS có:

- **Tenant A và B** sử dụng chung Invoice API.
- **Public ALB** xử lý HTTPS/443, chuyển tới Invoice API trên TCP/8443.
- **PostgreSQL** TCP/5432 đặt trong subnet private; chỉ Invoice API được phép truy cập.
- **Report Worker** gửi yêu cầu xuất báo cáo qua Invoice API; quyền xuất dữ liệu phụ thuộc effective user và tenant.
- **Support VM** ở cùng VPC chỉ dùng để kiểm tra health, không cần vào DB.

Hiện tại đội triển khai có các rule: API nhận TCP/8443 từ `0.0.0.0/0`; DB nhận TCP/5432 từ toàn CIDR VPC; API egress tất cả; IAM cho nhiều kỹ sư quyền chỉnh mọi SG production.

Hãy thực hiện:

1. Vẽ lại luồng **Internet → ALB → API → DB**, đánh dấu bốn trust boundary và tài sản nhạy cảm.
2. Lập bảng ingress/egress cho ALB, API, DB và Report Worker, ghi **nguồn, đích, port, protocol, owner, lý do và phạm vi môi trường**.
3. Giải thích ít nhất **ba nguy cơ** từ các rule hiện tại: lateral movement, direct API exposure, exfiltration hoặc đường DB bị mở quá rộng.
4. Viết một policy-as-code/IaC rule cho API ingress từ **ALB SG** và egress tới **DB SG**; liệt kê các dependency ngoài DB cần khảo sát trước khi khóa egress.
5. Đề xuất IAM policy/guardrail để ngăn developer tự mở SG production rộng mà không có approval.
6. Tạo **sáu network negative tests**, trong đó có IPv6 và Support VM truy cập DB, cùng **bốn application authorization tests** cho user A/B, owner khác, viewer export và worker on-behalf-of.
7. Nêu kế hoạch rollout, cách xác minh effective rule và cơ chế rollback nếu chặn nhầm kết nối đến IAM hoặc log collector.
8. Giải thích vì sao chỉ tạo “một security group riêng cho mỗi tenant” chưa thể thay thế kiểm tra `tenant_id`/ACL trong Invoice Service khi nhiều tenant vẫn chia sẻ chung API.

**Tiêu chí tự đánh giá:** một lời giải tốt chứng minh được **đường mạng nào được phép, đường nào bị chặn, ai được quyền thay đổi chính sách**, đồng thời giữ nguyên sự phân biệt giữa **network authorization** và **business authorization** đối với từng user, action, tài nguyên và tenant.

## Ghi nhớ

**Security group policy** là lớp giới hạn kết nối mạng của hạ tầng cloud. Thiết kế an toàn cần **ít quyền nhất, mô tả ingress/egress, tách network zone/workload, kiểm soát ai được sửa rule, quản lý bằng IaC, kiểm thử cả allow và deny, phát hiện drift và audit**. Nhưng SG chỉ quyết định đường mạng: **mọi API vẫn phải xác thực và kiểm tra RBAC/ABAC theo subject–action–resource–context, quyền cấp đối tượng và tenant tại server**. Kết nối được tới API không bao giờ là bằng chứng caller có quyền đọc hay sửa dữ liệu.
