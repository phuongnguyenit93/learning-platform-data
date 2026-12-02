# Quản lý tài nguyên dùng chung giữa nhiều đội

Trong một nền tảng hạ tầng, nhiều đội thường cùng sử dụng các tài nguyên nền tảng như mạng, DNS, cụm Kubernetes, registry, khóa mã hóa, kho artifact, logging, monitoring hoặc dịch vụ định danh. Những tài nguyên này có thể được tạo một lần nhưng phục vụ nhiều ứng dụng và nhiều nhóm. Nếu mỗi đội tự thay đổi trực tiếp cùng một tài nguyên, cấu hình dễ xung đột, quyền sở hữu không rõ ràng và một lần triển khai có thể ảnh hưởng tới nhiều hệ thống.

Quản lý tài nguyên dùng chung bằng Infrastructure as Code (IaC) cần một mô hình phối hợp xác định ai sở hữu, ai tiêu thụ, ai được thay đổi, thay đổi được công bố qua interface nào và chi phí được phân bổ ra sao. Một tài nguyên nên có một nguồn quản lý có thẩm quyền. Các đội khác kết nối qua hợp đồng đầu vào/đầu ra, API hoặc service catalog đã được công bố.

Bài học này trình bày cách tổ chức ownership, state boundary, quyền truy cập, quy trình thay đổi và vòng đời cho shared resources trong môi trường nhiều đội.

## 1. Tài nguyên dùng chung là gì?

Tài nguyên dùng chung (shared resource) là thành phần hạ tầng được nhiều ứng dụng, nhóm hoặc môi trường sử dụng. Nó có thể là tài nguyên vật lý, dịch vụ cloud được quản lý hoặc một nền tảng nội bộ cung cấp qua API.

Ví dụ thường gặp:

- **Network:** VPC/VNet, subnet dùng chung, transit gateway, VPN, firewall, NAT và private endpoint.
- **DNS và certificate:** private hosted zone, DNS resolver, certificate authority hoặc dịch vụ cấp chứng thư.
- **Compute platform:** Kubernetes cluster, node pool, container registry và image cache.
- **Identity:** identity provider, workload identity, role dùng chung và policy nền tảng.
- **Security:** KMS key, secret manager, security monitoring và audit logging.
- **Observability:** log workspace, metrics platform, tracing collector và alert routing.
- **Data platform:** message broker, cache cluster, object storage bucket hoặc database platform.
- **Delivery platform:** artifact repository, CI runner pool và deployment service.

Không phải mọi tài nguyên có nhiều người dùng đều cần được quản lý theo cùng một cách. Một cluster nền tảng có thể là shared resource; namespace hoặc workload bên trong cluster có thể thuộc ownership của từng đội. Ranh giới quản lý cần dựa trên quyền thay đổi, vòng đời và mức độ ảnh hưởng.

## 2. Rủi ro khi nhiều đội cùng thay đổi một tài nguyên

Khi không xác định rõ quyền sở hữu, các đội có thể vô tình ghi đè cấu hình của nhau.

Một số tình huống điển hình:

- Đội ứng dụng thay đổi rule của security group để mở kết nối, trong khi đội network đang quản lý cùng rule bằng IaC.
- Hai state Terraform cùng khai báo một VPC hoặc một DNS zone.
- Một đội đổi tên hoặc xóa secret mà nhiều workload khác đang sử dụng.
- Đội platform nâng cấp cluster trong khi đội ứng dụng đang triển khai phiên bản chưa tương thích.
- Một nhóm thay đổi quota hoặc policy chung khiến pipeline của nhóm khác không thể tạo resource.
- Một đội ngừng dùng resource nhưng không thông báo, khiến chủ sở hữu xóa tài nguyên còn consumer khác đang phụ thuộc.

Hậu quả có thể là:

1. **Configuration drift:** actual state thay đổi ngoài cấu hình có thẩm quyền.
2. **Race condition:** hai pipeline hoặc người vận hành cùng thay đổi một thuộc tính.
3. **Outage lan rộng:** lỗi ở shared resource ảnh hưởng nhiều ứng dụng.
4. **Khó điều tra:** không rõ ai thay đổi, thay đổi phục vụ mục đích nào.
5. **Chi phí không minh bạch:** không biết nhóm nào tạo tải hoặc tiêu thụ capacity.
6. **Retirement nguy hiểm:** resource bị xóa khi vẫn còn consumer.

State locking giúp bảo vệ một state khỏi một số thao tác ghi đồng thời, nhưng không tự điều phối mọi đội, mọi state hoặc thao tác trực tiếp trên cloud. Governance phải giải quyết cả ownership và quy trình.

## 3. Xác định mô hình ownership

Mỗi shared resource cần có một chủ sở hữu chịu trách nhiệm về vòng đời và chất lượng dịch vụ. Chủ sở hữu thường là platform team, network team, security team hoặc nhóm vận hành chuyên trách.

Mô hình có thể phân thành hai vai trò:

**Provider team (đội cung cấp):**

- Thiết kế và vận hành shared resource.
- Quản lý resource bằng một state IaC có thẩm quyền.
- Công bố interface, output, quota và giới hạn sử dụng.
- Xử lý thay đổi nền tảng, bảo mật, capacity và nâng cấp.
- Theo dõi health, availability, cost và audit.
- Thông báo thay đổi có ảnh hưởng tới consumer.
- Hỗ trợ incident và retirement.

**Consumer team (đội sử dụng):**

- Đăng ký nhu cầu và sử dụng theo contract.
- Quản lý workload, namespace, record hoặc cấu hình thuộc phạm vi riêng.
- Không tự ý thay đổi thuộc tính nền tảng do provider sở hữu.
- Cung cấp thông tin tải, dependency và lịch thay đổi.
- Theo dõi thông báo, kiểm thử tương thích và nâng cấp consumer.
- Thu hồi phần sử dụng riêng khi không còn nhu cầu.

Một resource có thể có nhiều consumer nhưng chỉ nên có một nhóm chịu trách nhiệm cuối cùng về thay đổi cấu hình nền tảng. Nếu quyền sở hữu được chia theo thuộc tính, ranh giới phải được ghi rõ để các công cụ không cùng quản lý một trường.

## 4. Phân chia ownership theo lớp

Một hệ thống thường có nhiều lớp. Tách ownership theo lớp giúp tránh việc một đội phải xin quyền quản trị toàn bộ nền tảng chỉ để triển khai ứng dụng.

| Lớp | Ví dụ tài nguyên | Owner thường gặp | Consumer |
|---|---|---|---|
| Organization / account | Cloud account, project, subscription, policy gốc | Cloud platform / security | Các đội sản phẩm |
| Network foundation | VPC, VNet, subnet nền tảng, transit gateway | Network team | Ứng dụng, data platform |
| Shared services | DNS, registry, logging, KMS, secret manager | Platform / security | Nhiều workload |
| Runtime platform | Kubernetes cluster, node pool, ingress controller | Platform team | Đội ứng dụng |
| Application boundary | Namespace, service account, route, deployment | Application team | Người dùng dịch vụ |
| Workload | Pod, VM riêng, database schema hoặc job | Đội sở hữu ứng dụng | Các consumer của ứng dụng |

Ranh giới này là gợi ý; tổ chức cần điều chỉnh theo kiến trúc, quy mô và trách nhiệm vận hành. Ví dụ, đội ứng dụng có thể sở hữu namespace và service account trong cluster, trong khi platform team sở hữu control plane, node pool và policy cấp cluster.

## 5. Một nguồn quản lý có thẩm quyền cho mỗi resource

Nguyên tắc quan trọng là tránh để nhiều state hoặc công cụ IaC cùng quản lý một resource vật lý.

Nếu hai state cùng khai báo một VPC, mỗi state có thể đọc cùng resource nhưng đưa ra desired configuration khác nhau. Một lần apply từ state thứ nhất có thể làm state thứ hai phát hiện drift hoặc cố hoàn nguyên thay đổi.

Mô hình khuyến nghị:

- Shared resource được quản lý bởi state của provider team.
- Consumer state chỉ quản lý resource thuộc phạm vi consumer.
- Consumer tham chiếu thông tin cần thiết qua output, data source, API hoặc service catalog.
- Thay đổi shared resource được gửi tới owner theo quy trình yêu cầu thay đổi.
- Không import cùng một resource vào nhiều state để chia sẻ quyền quản lý.

State có thể được chia theo account, environment, domain hoặc vòng đời. Ranh giới nên phản ánh blast radius và ownership. Không chia state chỉ theo số lượng resource nếu các resource có cùng chủ sở hữu và luôn thay đổi cùng nhau.

## 6. Thiết kế state boundary cho nhiều đội

State boundary xác định resource nào được một state chịu trách nhiệm. Với shared infrastructure, một state tập trung có thể quản lý lớp nền tảng; các state consumer quản lý workload và cấu hình riêng.

Ví dụ:

~~~mermaid
flowchart TB
    subgraph P["Platform team"]
      PS["network-foundation state"]
      V["VPC / Subnets / Routes"]
      DNS["Shared DNS"]
      PS --> V
      PS --> DNS
    end
    subgraph C1["Application team A"]
      S1["app-a state"]
      A1["Namespace / Workload A"]
      S1 --> A1
    end
    subgraph C2["Application team B"]
      S2["app-b state"]
      B1["Namespace / Workload B"]
      S2 --> B1
    end
    V --> S1
    V --> S2
    DNS --> S1
    DNS --> S2
~~~

Các state độc lập giúp mỗi đội triển khai phần mình mà không cần quyền ghi vào state của đội khác. Tuy nhiên, chúng không tự tạo ra thứ tự triển khai xuyên state. Provider team phải công bố khi shared resource sẵn sàng và consumer cần biết contract nào đang được hỗ trợ.

Không dùng một state khổng lồ cho toàn tổ chức nếu điều đó khiến mọi thay đổi cần một pipeline, một nhóm phê duyệt và một cửa sổ triển khai chung. Ngược lại, chia thành quá nhiều state nhỏ mà không có interface và ownership rõ ràng sẽ làm tăng chi phí điều phối.

## 7. Công bố interface cho consumer

Consumer không nên phải đọc toàn bộ cấu hình nội bộ của provider để sử dụng shared resource. Provider cần công bố một contract ổn định.

Một contract có thể gồm:

- Tên dịch vụ và owner.
- Resource identifier hoặc endpoint.
- Region, zone hoặc location được hỗ trợ.
- Subnet, network range hoặc namespace được cấp.
- DNS name và cách phân giải.
- Cơ chế authentication và authorization.
- Quota, limit và rate limit.
- SLO, maintenance window và kênh hỗ trợ.
- Version, deprecation policy và quy trình thay đổi.
- Hướng dẫn onboarding và offboarding.

Ví dụ, provider team công bố VPC ID và subnet ID cho consumer. Consumer dùng những giá trị này để tạo workload trong đúng mạng, nhưng không quản lý lại VPC.

Contract cần có version hoặc quy tắc tương thích. Khi đổi tên output, endpoint hoặc quyền, cần có giai đoạn chuyển tiếp để consumer cập nhật.

## 8. Chia sẻ output: remote state, data source và service catalog

Có nhiều cách để consumer nhận thông tin từ provider.

### Terraform remote state

Một state consumer có thể đọc output từ state provider bằng data source terraform_remote_state:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "org-terraform-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  shared_vpc_id     = data.terraform_remote_state.network.outputs.vpc_id
  application_subnet = data.terraform_remote_state.network.outputs.application_subnet_ids[0]
}
~~~

Cách này thuận tiện khi cả hai phía dùng Terraform và có quyền truy cập backend. Tuy nhiên, quyền đọc remote state có thể cho phép đọc toàn bộ state snapshot chứ không chỉ output được tham chiếu. Vì state có thể chứa secret, cần cân nhắc quyền truy cập và nội dung lưu trong state.

Không cấp quyền đọc state production rộng rãi cho mọi consumer chỉ để lấy một ID. Có thể công bố các giá trị không nhạy cảm qua parameter store, service catalog, API hoặc artifact có quyền truy cập hẹp hơn.

### Data source của provider

Nếu nền tảng có data source phù hợp, consumer có thể tra cứu resource theo ID hoặc tag. Cách này tránh phụ thuộc trực tiếp vào state file của provider, nhưng cần đảm bảo định danh ổn định và quyền đọc đúng phạm vi.

### Service catalog hoặc API nội bộ

Một service catalog có thể công bố endpoint, resource ID, owner, trạng thái, version và hướng dẫn sử dụng. API cho phép provider thay đổi cách lưu trữ nội bộ mà không buộc mọi consumer truy cập state backend.

Dù dùng cách nào, consumer cần nhận được dữ liệu có nguồn gốc, có thời điểm cập nhật và có quy tắc versioning.

## 9. Quản lý quyền truy cập theo vai trò

Shared resource có blast radius lớn, vì vậy quyền truy cập nên được phân chia theo nhiệm vụ.

| Vai trò | Quyền phù hợp |
|---|---|
| Platform owner | Quản lý resource và policy trong phạm vi được giao |
| Consumer developer | Đọc contract và triển khai workload trong phạm vi riêng |
| Consumer operator | Vận hành workload, xem log và metrics được cấp |
| Security reviewer | Review policy, quyền và thay đổi nhạy cảm |
| CI plan identity | Đọc state và resource cần thiết để tạo plan |
| CI apply identity | Thực hiện thay đổi đã được phê duyệt trong scope |
| Auditor | Đọc log, change record và trạng thái theo quyền kiểm toán |

Một số thực hành:

- Dùng danh tính riêng cho từng pipeline hoặc workload.
- Cấp quyền theo resource ARN, project, namespace hoặc tag khi nền tảng hỗ trợ.
- Tách quyền đọc, thay đổi và xóa.
- Hạn chế quyền truy cập state backend.
- Không chia sẻ access key cá nhân giữa các đội.
- Dùng credential ngắn hạn hoặc workload identity.
- Ghi audit log cho thao tác quản trị.
- Rà soát quyền định kỳ và thu hồi quyền không còn cần.

Quyền đọc output hoặc contract không nên tự động kéo theo quyền thay đổi resource nền tảng.

## 10. Quy trình yêu cầu thay đổi shared resource

Consumer có thể cần thêm subnet, tăng quota, thêm DNS record, mở kết nối hoặc nâng giới hạn. Nhu cầu nên đi qua một quy trình có thể theo dõi.

Một yêu cầu thay đổi nên nêu:

- Consumer và owner chịu trách nhiệm.
- Resource hoặc dịch vụ cần thay đổi.
- Mục đích và workload liên quan.
- Phạm vi tác động và dependency.
- Thời điểm cần thay đổi.
- Mức độ khẩn cấp.
- Nhu cầu capacity và chi phí.
- Yêu cầu bảo mật và thời hạn nếu là ngoại lệ tạm.
- Kế hoạch kiểm thử và rollback.

Provider team đánh giá tác động tới các consumer khác, capacity, quota, policy và SLO. Thay đổi có thể được thực hiện trong một pull request IaC, sau đó plan được review và apply theo quyền của owner.

### Luồng thay đổi

~~~mermaid
flowchart TD
    A["Consumer gửi change request"] --> B["Provider xác nhận scope và owner"]
    B --> C["Đánh giá dependency, capacity, cost, security"]
    C --> D["Tạo pull request IaC"]
    D --> E["Plan và policy checks"]
    E --> F{"Review đạt?"}
    F -- "Không" --> D
    F -- "Có" --> G["Thông báo consumer bị ảnh hưởng"]
    G --> H["Apply trong change window"]
    H --> I["Kiểm tra health và contract"]
    I --> J["Cập nhật service catalog / release note"]
~~~

Không nên để consumer tự sửa trực tiếp shared resource chỉ vì cần giải quyết nhanh. Với sự cố khẩn cấp, có thể dùng break-glass theo runbook, nhưng thay đổi phải được ghi nhận và đồng bộ lại sau sự cố.

## 11. Quản lý thay đổi đồng thời và tránh race condition

Hai đội có thể gửi yêu cầu thay đổi gần nhau. Một thay đổi subnet hoặc firewall có thể ảnh hưởng tới plan của một consumer đang triển khai.

Cần kiểm soát ở nhiều lớp:

- **State locking:** ngăn các thao tác ghi đồng thời lên cùng state nếu backend hỗ trợ.
- **Change ownership:** chỉ owner hoặc pipeline được ủy quyền apply shared state.
- **Change window:** gom thay đổi có ảnh hưởng rộng vào khoảng thời gian phù hợp.
- **Dependency coordination:** thông báo consumer trước khi thay đổi endpoint, subnet hoặc policy.
- **Plan freshness:** tạo plan gần thời điểm apply và review lại nếu state hoặc actual state đã thay đổi.
- **Concurrency limit:** hạn chế số thay đổi nền tảng cùng lúc.
- **Release sequencing:** triển khai provider contract trước, sau đó mới chuyển consumer.

State lock không khóa toàn bộ cloud resource. Nó không ngăn một console user, controller hoặc state khác thay đổi cùng đối tượng. Vì vậy, cần kết hợp IAM/RBAC và change process.

Với các state độc lập, mỗi state có thể có lock riêng. Hai state khác nhau vẫn có thể cùng thay đổi một shared resource nếu ownership bị thiết kế sai. Đây là lý do một resource chỉ nên có một state chịu trách nhiệm.

## 12. Quản lý dependency giữa provider và consumer

Consumer phụ thuộc vào một số thuộc tính của shared resource, nhưng không nên phụ thuộc vào chi tiết triển khai nội bộ.

Ví dụ:

- Ứng dụng cần VPC ID và subnet ID, không cần biết cách provider tạo route table.
- Workload cần DNS name ổn định, không nên phụ thuộc vào IP tạm của một instance.
- Consumer cần endpoint của registry, không cần quyền sửa storage backend của registry.
- Ứng dụng cần identity role hoặc audience được cấp, không cần quyền thay đổi trust policy gốc.

Contract nên công bố các thuộc tính đủ dùng và tránh expose thông tin nội bộ có thể thay đổi. Nếu một dependency thay đổi không tương thích, provider cần thông báo, cung cấp version mới và cho consumer thời gian chuyển đổi.

Không tạo dependency cycle giữa provider và consumer. Ví dụ, network foundation không nên cần output từ application state để tạo VPC, trong khi application lại cần VPC ID từ network state. Hãy xác định lớp nền tảng độc lập và luồng thông tin một chiều.

## 13. Versioning và tương thích ngược

Shared module hoặc service contract cần có chính sách versioning.

Một thay đổi thường được xem là tương thích nếu consumer hiện tại tiếp tục hoạt động mà không cần sửa cấu hình. Ví dụ thêm output mới hoặc mở rộng quota có thể không phá vỡ contract, nhưng vẫn cần xem tác động chi phí và policy.

Thay đổi có thể phá vỡ tương thích:

- Đổi tên hoặc xóa output.
- Thay endpoint hoặc DNS name.
- Đổi subnet hoặc network range.
- Thu hồi role hoặc permission consumer đang dùng.
- Thay đổi schema, authentication method hoặc certificate trust.
- Nâng cấp cluster làm workload cũ không tương thích.
- Thay đổi quota hoặc limit theo hướng giảm.

Một quy trình deprecation tốt gồm:

1. Công bố thay đổi và lý do.
2. Đưa ra contract/version mới.
3. Duy trì contract cũ trong giai đoạn chuyển tiếp nếu có thể.
4. Thông báo consumer và owner.
5. Theo dõi mức độ sử dụng contract cũ.
6. Hỗ trợ migration và kiểm thử.
7. Chỉ loại bỏ contract cũ khi đã xác nhận consumer không còn phụ thuộc.

## 14. Quản lý capacity, quota và mức sử dụng

Shared resource có giới hạn. Nếu không quản lý capacity, một consumer có thể chiếm phần lớn tài nguyên và ảnh hưởng những đội khác.

Các giới hạn cần theo dõi:

- Số lượng subnet, IP address và route.
- Băng thông, connection và throughput.
- Số node, pod, CPU và memory trong cluster.
- API rate limit và request quota.
- Storage capacity, IOPS và retention.
- KMS request quota hoặc số lượng key.
- Registry storage và artifact retention.
- Log ingestion và metrics cardinality.

Provider team nên công bố quota mặc định, cách yêu cầu tăng, giới hạn cứng và cảnh báo gần ngưỡng. Consumer nên dự báo tải, cung cấp nhu cầu và tránh sử dụng shared resource như không giới hạn.

Nếu một consumer cần capacity lớn hoặc isolation cao, có thể cấp dedicated resource thay vì tiếp tục mở rộng shared pool. Quyết định cần xét tổng chi phí, blast radius và yêu cầu SLO.

## 15. Phân bổ chi phí và chargeback/showback

Shared resource tạo chi phí cho nhiều consumer. Cần phân biệt:

- **Direct cost:** có thể gắn trực tiếp với một consumer, ví dụ volume hoặc namespace riêng.
- **Shared platform cost:** chi phí nền tảng được nhiều consumer cùng sử dụng.
- **Reserved capacity:** chi phí capacity đã cam kết, kể cả khi chưa dùng hết.
- **Operational overhead:** chi phí vận hành, backup, logging, support và bảo mật.

Showback cung cấp thông tin chi phí cho từng đội; chargeback phân bổ chi phí vào ngân sách hoặc cost center của đội đó.

Có thể phân bổ theo:

- Số lượng request hoặc traffic.
- CPU/memory usage.
- Storage hoặc log volume.
- Số lượng workload hoặc tenant.
- Tỷ lệ capacity đã đặt trước.
- Mức dịch vụ hoặc SLO.
- Quy tắc phân bổ cố định được công bố.

Tag/label như owner, application, cost_center, environment và service giúp liên kết resource với báo cáo chi phí. Với chi phí nền tảng khó đo trực tiếp, công bố công thức phân bổ để các đội hiểu và dự báo.

Không nên phân bổ chỉ dựa trên số lượng team nếu mức tiêu thụ khác nhau đáng kể. Đồng thời, tránh tạo hệ thống đo lường quá phức tạp khiến chi phí vận hành việc chargeback vượt lợi ích.

## 16. Bảo mật và policy cho tài nguyên dùng chung

Shared resource thường là điểm tập trung quyền truy cập và dữ liệu. Một cấu hình sai có thể ảnh hưởng nhiều workload.

Các nguyên tắc:

- Mã hóa dữ liệu khi lưu và khi truyền.
- Phân tách tenant, namespace, network và identity.
- Áp dụng least privilege cho consumer.
- Dùng secret manager và workload identity.
- Bật audit log và lưu log theo retention.
- Áp dụng policy kiểm tra cấu hình trước apply.
- Quản lý certificate và key theo vòng đời.
- Hạn chế quyền thay đổi policy gốc.
- Có guard cho thao tác phá hủy hoặc thay đổi rủi ro cao.
- Kiểm tra isolation giữa các consumer.

Policy nên được kiểm tra ở cả provider và consumer boundary. Provider đảm bảo nền tảng đáp ứng baseline; consumer đảm bảo workload tuân thủ policy khi sử dụng nền tảng. Không nên giả định một lớp kiểm tra có thể thay thế lớp còn lại.

## 17. Observability và SLO cho shared service

Provider team cần cung cấp thông tin để consumer biết shared resource đang hoạt động ra sao.

Các tín hiệu có thể công bố:

- Availability và latency.
- Error rate và request volume.
- Capacity utilization.
- Saturation và quota headroom.
- Backup status và recovery test.
- Certificate expiry và key rotation status.
- Maintenance event và incident history.
- Planned change và deprecation notice.

SLO cần phản ánh dịch vụ mà consumer thực sự sử dụng. Ví dụ, SLO của DNS resolver có thể đo tỷ lệ truy vấn thành công và latency; SLO của registry có thể đo thời gian pull image và tỷ lệ request lỗi.

Một shared service nên có dashboard, alert, runbook và kênh hỗ trợ rõ ràng. Khi SLO bị vi phạm, provider team cần thông báo consumer bị ảnh hưởng và cập nhật tình trạng phục hồi.

## 18. Incident và thay đổi khẩn cấp trên shared resource

Sự cố shared resource có thể ảnh hưởng nhiều đội cùng lúc. Incident response cần một đầu mối điều phối để tránh các nhóm tự sửa theo những hướng xung đột.

Quy trình:

1. Xác định shared service và các consumer bị ảnh hưởng.
2. Chỉ định incident owner hoặc incident commander.
3. Công bố trạng thái và phạm vi ảnh hưởng.
4. Dừng các thay đổi thường lệ có nguy cơ làm tình hình phức tạp hơn.
5. Thực hiện biện pháp phục hồi theo runbook và quyền break-glass.
6. Ghi nhận mọi thay đổi trực tiếp ngoài IaC.
7. Kiểm tra health, dependency và SLO của từng consumer.
8. Cập nhật mã IaC, state hoặc contract sau khi ổn định.
9. Thực hiện post-incident review và theo dõi action item.

Nếu consumer tự thay đổi shared resource trong incident, phải thông báo provider owner ngay khi có thể. Sau khi dịch vụ ổn định, nhóm cần xác định thay đổi nào được giữ, thay đổi nào hoàn nguyên và state nào là nguồn quản lý chính.

## 19. Onboarding và offboarding consumer

### Onboarding

Khi một đội bắt đầu sử dụng shared resource:

1. Đăng ký owner, ứng dụng, môi trường và mục đích.
2. Xác định quota, SLO và yêu cầu bảo mật.
3. Cấp identity và quyền tối thiểu.
4. Cung cấp endpoint, ID và contract version.
5. Cấu hình network, DNS hoặc namespace theo quy trình.
6. Kiểm thử kết nối và quyền.
7. Đăng ký cost center và alert.
8. Ghi nhận dependency và kênh hỗ trợ.

### Offboarding

Khi một consumer ngừng sử dụng:

1. Xác nhận workload đã ngừng truy cập.
2. Thu hồi identity, token, role và certificate riêng.
3. Xóa record, namespace hoặc binding thuộc consumer.
4. Xác minh không còn dependency.
5. Giải phóng quota và capacity.
6. Xử lý dữ liệu, log và artifact theo retention.
7. Cập nhật inventory, cost allocation và service catalog.

Không xóa shared resource khi một consumer rời đi. Chỉ thu hồi phần tài nguyên hoặc quyền thuộc consumer; provider team quyết định vòng đời của nền tảng dùng chung sau khi đánh giá tất cả consumer còn lại.

## 20. Retirement một shared resource

Một shared service có thể cần thay thế hoặc ngừng cung cấp. Đây là thay đổi có phạm vi lớn hơn việc xóa một resource riêng lẻ.

Trước khi retirement:

- Inventory mọi consumer đang sử dụng.
- Kiểm tra request, connection, DNS query hoặc workload activity.
- Xác định contract và version còn được sử dụng.
- Công bố thời điểm ngừng hỗ trợ.
- Đưa ra phương án migration.
- Hỗ trợ chuyển consumer sang dịch vụ thay thế.
- Xác nhận backup, retention và yêu cầu dữ liệu.
- Thu hồi credential và quyền cũ.
- Lập plan destroy sau khi xác nhận không còn dependency.
- Lưu audit record và cập nhật service catalog.

Có thể dùng giai đoạn deprecation, read-only hoặc drain traffic trước khi xóa. Với shared database, registry hoặc DNS zone, việc retirement cần xác minh dữ liệu và dependency kỹ hơn so với một compute instance stateless.

## 21. Ví dụ: quản lý VPC dùng chung cho nhiều đội

Một platform team quản lý VPC dùng chung. Hai đội ứng dụng cần subnet và DNS để triển khai workload.

**Platform team** sở hữu VPC, subnet nền tảng, route table, gateway, DNS resolver và policy mạng. Các resource này nằm trong state network-foundation.

**Application team A và B** sở hữu workload, security rule hoặc namespace được cấp trong phạm vi riêng. Mỗi đội có state riêng, không import lại VPC vào state của mình.

Provider công bố các output cần thiết:

~~~hcl
output "vpc_id" {
  description = "ID của mạng dùng chung"
  value       = aws_vpc.shared.id
}

output "application_subnet_ids" {
  description = "Các subnet được phép triển khai ứng dụng"
  value       = aws_subnet.application[*].id
}
~~~

Consumer có thể đọc các giá trị đã công bố qua service catalog hoặc data source phù hợp. Nếu dùng remote state, quyền đọc backend phải được giới hạn vì state có thể chứa dữ liệu nhạy cảm ngoài các output này.

Khi đội A cần subnet mới, họ gửi change request nêu CIDR, capacity, vùng triển khai và mục đích. Platform team đánh giá IP capacity, route, policy và ảnh hưởng tới đội B, sau đó thay đổi module trong pull request. Sau khi apply, output và catalog được cập nhật; đội A nhận subnet ID để triển khai.

Khi đội B ngừng sử dụng, họ thu hồi workload và các binding riêng. Platform team chỉ giải phóng subnet hoặc thay đổi nền tảng sau khi xác nhận không còn consumer phụ thuộc.

## 22. Ma trận trách nhiệm tham khảo

| Hoạt động | Provider owner | Consumer owner | Security / Governance |
|---|---|---|---|
| Thiết kế shared service | Chịu trách nhiệm | Tham vấn | Review baseline |
| Quản lý state nền tảng | Chịu trách nhiệm | Không ghi | Kiểm tra quyền |
| Sử dụng contract | Công bố | Chịu trách nhiệm | Định nghĩa guardrail |
| Yêu cầu thay đổi | Đánh giá và thực hiện | Đề xuất | Review nếu nhạy cảm |
| Apply shared resource | Phê duyệt và thực hiện | Không tự apply | Kiểm soát theo policy |
| Workload riêng | Hỗ trợ interface | Chịu trách nhiệm | Kiểm tra tuân thủ |
| Incident | Điều phối shared service | Đánh giá workload | Hỗ trợ điều tra |
| Cost allocation | Công bố mô hình | Cung cấp usage | Giám sát minh bạch |
| Retirement | Điều phối | Xác nhận offboarding | Review rủi ro |

Ma trận cần được điều chỉnh theo tổ chức. Điều quan trọng là mỗi hoạt động có một owner cuối cùng, tránh trách nhiệm bị bỏ trống hoặc nhiều nhóm cùng nghĩ nhóm khác đang xử lý.

## 23. Những sai lầm thường gặp

**Nhiều đội cùng khai báo một resource trong state riêng.** Điều này tạo nhiều nguồn điều khiển cho một đối tượng và dễ gây drift hoặc thay đổi xung đột.

**Chia sẻ quyền apply để mọi đội tự phục vụ.** Quyền đọc contract và triển khai workload riêng thường đủ cho consumer. Quyền thay đổi shared resource nên nằm ở owner hoặc pipeline được ủy quyền.

**Dùng remote state như một API công khai.** Remote state có thể chứa nhiều dữ liệu hơn output mà consumer cần. Hãy cân nhắc service catalog hoặc API có phạm vi truy cập hẹp.

**State locking được coi là cơ chế phối hợp đầy đủ.** Lock chỉ bảo vệ thao tác trên state theo backend; nó không điều phối console, controller hoặc state khác.

**Không có versioning cho contract.** Đổi output hoặc endpoint bất ngờ có thể làm hỏng nhiều pipeline và ứng dụng.

**Thay đổi shared service mà không thông báo consumer.** Một nâng cấp nhỏ với provider có thể gây outage nếu consumer phụ thuộc vào hành vi cũ.

**Không phân bổ chi phí.** Consumer không nhìn thấy chi phí họ tạo ra, provider khó dự báo capacity và ngân sách.

**Xóa resource khi một đội offboard.** Shared resource có thể còn consumer khác; cần thu hồi đúng phần ownership của đội rời đi.

**Không có quy trình break-glass.** Khi incident xảy ra, nhiều nhóm có thể cùng sửa trực tiếp và làm mất khả năng truy vết.

## 24. Checklist quản trị tài nguyên dùng chung

### Ownership và state

- Mỗi shared resource có owner rõ ràng không?
- Có đúng một state hoặc công cụ chịu trách nhiệm thay đổi resource không?
- State boundary có phản ánh blast radius và vòng đời không?
- Consumer có tránh import hoặc khai báo lại resource provider-owned không?
- Có quy trình chuyển ownership và backup state không?

### Interface và consumer

- Contract có endpoint, ID, quota, SLO và owner không?
- Output có version và quy tắc tương thích không?
- Consumer có nhận đúng quyền tối thiểu không?
- Có onboarding/offboarding và deprecation process không?
- Dependency có tránh cycle và phụ thuộc vào chi tiết nội bộ không?

### Change và incident

- Change request có đánh giá impact tới consumer khác không?
- Plan, policy check và approval có được áp dụng không?
- Có change window và thông báo trước cho thay đổi lớn không?
- Có quy trình xử lý concurrency và plan cũ không?
- Break-glass có audit và post-incident reconciliation không?

### Cost, security và lifecycle

- Tag và cost center có hỗ trợ phân bổ chi phí không?
- Capacity, quota và utilization có được theo dõi không?
- Audit log, encryption và identity policy có đầy đủ không?
- Có SLO, dashboard, alert và runbook không?
- Retirement có inventory consumer, migration và xác minh dependency không?

Quản lý tài nguyên dùng chung hiệu quả đòi hỏi ownership, state boundary và contract rõ ràng. Provider team chịu trách nhiệm về nền tảng và thay đổi có phạm vi rộng; consumer team triển khai trong phần được cấp và phối hợp qua interface đã công bố. Khi quyền hạn, quy trình thay đổi, chi phí, quan sát và vòng đời được thống nhất, nhiều đội có thể sử dụng chung hạ tầng mà vẫn giữ được tính nhất quán và khả năng kiểm soát.

