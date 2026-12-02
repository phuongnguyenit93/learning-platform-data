# Lập inventory cho cloud service

## Mục tiêu bài học

Một tổ chức có thể vận hành hàng trăm dịch vụ cloud trên nhiều tài khoản, project, subscription, region và môi trường. Ngoài máy ảo và mạng, hệ thống còn có API gateway, database managed, object storage, queue, serverless function, nền tảng container, dịch vụ danh tính, khóa mã hóa và tích hợp SaaS. Nếu chỉ kiểm kê máy chủ, nhiều thành phần đang nhận dữ liệu, cấp quyền hoặc mở kết nối sẽ không xuất hiện trong danh mục tài sản.

Trong case study này, người học xây dựng inventory cho một hệ thống thương mại điện tử chạy trên cloud. Bài tập tập trung vào việc xác định dịch vụ, tài nguyên triển khai, chủ sở hữu, dữ liệu, danh tính, điểm vào, kết nối và bằng chứng xác minh để phục vụ quản lý bề mặt tấn công.

Sau bài học, người học có thể:

- Phân biệt cloud service, resource instance và điểm vào của dịch vụ.
- Thu thập inventory từ control plane, IaC, CMDB, DNS, log và quan sát runtime.
- Thiết kế cấu trúc bản ghi có thể liên kết tài sản với danh tính, dữ liệu, mạng và phụ thuộc.
- Phát hiện tài nguyên chưa rõ chủ sở hữu, endpoint công khai, quyền quá rộng và cấu hình drift.
- Xác minh inventory và duy trì nó theo vòng đời của dịch vụ.

## 1. Bối cảnh case study

Doanh nghiệp giả định **Orchid Commerce** vận hành nền tảng bán hàng trực tuyến. Hệ thống có môi trường production và staging, được triển khai trên hai cloud account riêng. Người dùng truy cập website và API; đội vận hành quản trị qua mạng truy cập riêng; một đối tác vận chuyển gửi webhook cập nhật trạng thái đơn hàng.

Kiến trúc được mô tả ở mức khái quát như sau:

```mermaid
flowchart TD
    U[Khách hàng] --> CDN[CDN và WAF]
    CDN --> GW[API Gateway]
    GW --> AUTH[Dịch vụ danh tính]
    GW --> ORD[Order service]
    ORD --> DB[(Orders database)]
    ORD --> Q[Order event queue]
    Q --> WORK[Worker xử lý đơn]
    WORK --> SHIP[Đối tác vận chuyển]
    ORD --> OBJ[(Object storage)]
    ADMIN[Đội vận hành qua VPN] --> BASTION[Bastion hoặc admin gateway]
    BASTION --> OBS[Logging và monitoring]
    KMS[KMS và secret store] -.-> DB
    KMS -.-> OBJ
```

Sơ đồ là mô hình nghiệp vụ để bắt đầu rà soát. Inventory thực tế phải được xác minh từ cấu hình cloud và các nguồn vận hành; không được xem sơ đồ này là bằng chứng rằng mọi thành phần đã tồn tại hoặc đang được cấu hình đúng.

Đội bảo mật nhận được yêu cầu rà soát vì một số đội đã tạo tài nguyên trực tiếp trong console để thử nghiệm. Danh mục CMDB hiện tại chủ yếu ghi máy ảo và database, trong khi IaC có thêm queue, function và bucket. Mục tiêu là tạo một inventory thống nhất, tìm tài nguyên chưa được khai báo và xác định điểm nào làm tăng bề mặt tấn công.

## 2. Phân biệt dịch vụ, tài nguyên và điểm vào

Ba khái niệm này liên quan nhưng có mức mô tả khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ trong case study |
|---|---|---|
| Cloud service | Khả năng hoặc thành phần dịch vụ được cung cấp để ứng dụng sử dụng | Managed database, object storage, API gateway, queue, key management |
| Resource instance | Đối tượng cụ thể được tạo trong account, project hoặc region | Database `orders-prod`, bucket `orders-attachments-prod`, queue `order-events-prod` |
| Entry point | Giao diện hoặc cơ chế qua đó người dùng, hệ thống khác hoặc dữ liệu đi vào thành phần | API route, public bucket endpoint, webhook URL, queue publish permission, admin console |

Một cloud service có thể có nhiều instance ở các môi trường khác nhau. Một instance có thể có nhiều điểm vào hoặc nhiều đường kết nối. Ví dụ, một managed database có endpoint mạng riêng, quyền truy cập qua IAM, cổng quản trị của nhà cung cấp và các đường sao lưu. Inventory cần thể hiện các quan hệ này thay vì chỉ ghi một dòng tên sản phẩm.

Phạm vi inventory gồm cả dịch vụ do cloud provider quản lý và thành phần do tổ chức tự triển khai trên nền tảng cloud. Các dịch vụ SaaS hoặc tích hợp bên thứ ba cũng cần được ghi nhận khi chúng xử lý dữ liệu, cấp danh tính hoặc tạo đường kết nối vào hệ thống.

## 3. Xác định phạm vi và đơn vị kiểm kê

Trước khi thu thập dữ liệu, nhóm rà soát cần thống nhất phạm vi. Với Orchid Commerce, phạm vi bao gồm:

- Hai cloud account: production và staging.
- Các region đang được sử dụng theo cấu hình và hồ sơ triển khai.
- Tài nguyên tính toán, mạng, lưu trữ, dữ liệu, danh tính, tích hợp, quản trị và bảo mật.
- Các endpoint công khai, private endpoint, kết nối VPN, kết nối liên tài khoản và tích hợp đối tác.
- Dịch vụ SaaS có quyền truy cập dữ liệu đơn hàng hoặc có khả năng triển khai thay đổi vào môi trường cloud.

Mỗi bản ghi cần xác định đơn vị mà nó đại diện. Có thể dùng một bản ghi cho dịch vụ logic như `order-processing`, rồi liên kết tới nhiều instance và resource ID. Cách này giúp người đọc hiểu vai trò nghiệp vụ và vẫn truy xuất được cấu hình cụ thể.

Không gộp các instance khác môi trường thành một bản ghi nếu chúng có quyền, dữ liệu hoặc khả năng tiếp cận khác nhau. Production và staging có thể dùng cùng một mẫu IaC nhưng khác dữ liệu, danh tính, endpoint và quyền truy cập. Những khác biệt đó có ý nghĩa bảo mật.

## 4. Nguồn dữ liệu để xây dựng inventory

Không một nguồn nào đủ để mô tả toàn bộ bề mặt tấn công. Nhóm rà soát cần kết hợp nguồn khai báo, nguồn cấu hình thực tế và nguồn quan sát.

| Nguồn | Dữ liệu có thể thu thập | Giới hạn cần lưu ý |
|---|---|---|
| Cloud asset inventory và control plane API | Resource ID, loại dịch vụ, account, region, trạng thái, tag, cấu hình và quan hệ tài nguyên | Có thể thiếu tài nguyên ngoài phạm vi quyền đọc hoặc dịch vụ chưa được tích hợp vào inventory |
| IaC và repository | Cấu hình dự kiến, module, tham số, dependency, thay đổi theo phiên bản | Không phản ánh đầy đủ thao tác thủ công hoặc drift sau triển khai |
| CMDB và service catalog | Tên dịch vụ, owner, môi trường, mức độ quan trọng, mục đích | Có thể lỗi thời hoặc chỉ theo dõi một số loại tài sản |
| DNS, chứng thư và load balancer | Hostname, listener, public endpoint, domain và quan hệ định tuyến | Một hostname có thể trỏ tới nhiều backend; bản ghi cũ có thể còn tồn tại |
| IAM và policy inventory | User, role, service account, trust policy, quyền và credential tham chiếu | Cần liên kết danh tính với workload hoặc người dùng thực sự sử dụng |
| Network flow và audit log | Luồng kết nối, hoạt động quản trị, thay đổi cấu hình và truy cập tài nguyên | Thời gian lưu log, độ bao phủ và độ lệch đồng hồ có thể khác nhau |
| Runtime, container và service mesh | Workload đang chạy, image, route, service-to-service traffic và identity | Chỉ phản ánh trạng thái tại thời điểm quan sát |
| Billing và usage report | Dịch vụ đang tiêu thụ tài nguyên, region hoặc account có hoạt động | Chi phí không chứng minh tài nguyên đang mở truy cập hoặc có rủi ro cụ thể |
| Cloud security posture và configuration scanner | Vi phạm baseline, quyền công khai, mã hóa và cấu hình nguy hiểm | Kết quả phụ thuộc phạm vi, rule và quyền truy cập của công cụ |

Khi kết hợp nguồn, cần giữ metadata về nguồn gốc, thời điểm thu thập, phạm vi account/region và quyền đọc đã sử dụng. Nếu hai nguồn mâu thuẫn, không tự chọn một giá trị; ghi nhận sai lệch và xác minh từ control plane hoặc chủ sở hữu.

## 5. Mô hình dữ liệu inventory

Inventory nên hỗ trợ trả lời các câu hỏi: dịch vụ nào tồn tại, phục vụ mục đích gì, ai chịu trách nhiệm, dữ liệu nào đi qua, danh tính nào có quyền, dịch vụ có thể được truy cập từ đâu và bằng chứng xác minh nằm ở đâu.

### 5.1. Các nhóm trường cơ bản

| Nhóm | Trường đề xuất |
|---|---|
| Định danh | service_id, resource_id, provider, resource_type, tên hiển thị |
| Phạm vi cloud | organization, account/subscription/project, region, zone, environment |
| Nghiệp vụ | mục đích, business capability, service criticality, data classification |
| Trách nhiệm | owner team, technical contact, operational contact, risk owner |
| Trạng thái | lifecycle state, created_at, last_seen, last_verified, planned_retirement |
| Mạng và điểm vào | endpoint, exposure, protocol, port, source range, route, DNS name |
| Danh tính | attached role, service identity, trust relationship, access scope, secret reference |
| Dữ liệu | data types, source, destination, encryption, retention, backup |
| Quan hệ | depends_on, called_by, publishes_to, reads_from, connected_to |
| Kiểm soát | logging, monitoring, network policy, access policy, encryption, backup |
| Bằng chứng | source system, configuration reference, change ID, verification result, timestamp |

### 5.2. Phân biệt dữ liệu đã xác minh và dữ liệu khai báo

Một trường như `owner` có thể được lấy từ tag do người triển khai nhập, từ service catalog hoặc được chủ sở hữu xác nhận. Ba nguồn này không có độ tin cậy như nhau. Nên ghi nguồn và trạng thái xác minh để người dùng inventory biết giá trị nào đã được xác nhận.

Tương tự, `exposure: private` có thể là giá trị khai báo trong IaC. Nhóm rà soát cần kiểm tra public IP, route, load balancer, firewall, DNS và các đường truy cập liên tài khoản để xác minh khả năng tiếp cận thực tế.

### 5.3. Quan hệ giữa các bản ghi

Sử dụng ID ổn định để liên kết dịch vụ logic, resource instance, danh tính, dữ liệu và điểm vào. Ví dụ, `order-processing` có thể phụ thuộc vào `orders-prod-db`, đọc từ `orders-attachments-prod` và phát thông điệp vào `order-events-prod`. Role `order-worker-role` được gắn với worker, trong khi API gateway là điểm vào của yêu cầu từ khách hàng.

Quan hệ giúp truy vấn đường tấn công. Nếu một endpoint công khai gọi service có role đọc database, inventory có thể chỉ ra đường từ Internet tới dữ liệu đơn hàng và các kiểm soát trên từng chặng.

## 6. Các nhóm cloud service cần kiểm kê

| Nhóm | Đối tượng cần ghi | Câu hỏi về bề mặt tấn công |
|---|---|---|
| Compute | VM, autoscaling group, container cluster, node, serverless function | Workload nào đang chạy? Image và runtime nào? Có public IP hoặc quyền metadata không? |
| Network | VPC/VNet, subnet, route, firewall, load balancer, NAT, VPN, peering | Đường vào/ra nào tồn tại? Mạng nào được kết nối? Có luồng giữa production và staging không? |
| API và integration | API gateway, ingress, webhook, event bus, queue, service mesh | Ai có thể gọi, publish hoặc subscribe? Payload và xác thực được kiểm soát thế nào? |
| Data và storage | Database, cache, object storage, file share, snapshot, backup | Dữ liệu gì được lưu? Ai đọc/ghi? Có chia sẻ công khai hoặc liên account không? |
| Identity | Human user, group, role, workload identity, service principal, OAuth app | Quyền nào được cấp? Trust policy cho phép ai? Credential có thời hạn và luân chuyển không? |
| Secrets và cryptography | Secret store, KMS key, certificate, signing key | Ai đọc hoặc sử dụng được? Có rotation, audit và ràng buộc key policy không? |
| Observability | Audit log, metrics, tracing, SIEM connector, alert rule | Sự kiện quan trọng có được ghi nhận? Ai có thể sửa hoặc xóa log? |
| Management | Console, bastion, CI/CD runner, deployment service, admin API | Ai có quyền quản trị và triển khai? Có MFA, network restriction và audit không? |
| Third party | SaaS, managed integration, vendor connector, partner account | Dữ liệu nào được chia sẻ? Token có quyền gì? Có đường truy cập vào production không? |

Các dịch vụ dùng chung như KMS, logging và CI/CD có thể ảnh hưởng tới nhiều workload. Cần đánh dấu phạm vi tác động và quyền quản trị của chúng, vì một danh tính có quyền sửa policy hoặc pipeline có thể ảnh hưởng nhiều tài sản cùng lúc.

## 7. Quy trình lập inventory cho Orchid Commerce

### Bước 1: Xác nhận phạm vi account và region

Lấy danh sách account production và staging từ nguồn quản trị tổ chức. Xác nhận region được phép sử dụng, vai trò đọc inventory và phạm vi dịch vụ. Ghi lại account hoặc region không thể truy cập để tránh hiểu nhầm rằng danh mục đã đầy đủ.

### Bước 2: Thu thập resource từ control plane

Truy vấn danh mục tài nguyên theo account, region và loại dịch vụ. Lấy ID, loại, trạng thái, tag, thời gian tạo, địa chỉ, policy và quan hệ mà provider cung cấp. Phân trang đầy đủ và ghi lại lỗi API, giới hạn quyền hoặc loại tài nguyên không được hỗ trợ.

### Bước 3: Hợp nhất với IaC và service catalog

Đối chiếu resource ID hoặc định danh tương đương với cấu hình IaC và service catalog. Tìm tài nguyên có trong cloud nhưng không có trong IaC; tài nguyên trong IaC nhưng chưa triển khai; và bản ghi CMDB không còn thấy trong control plane. Mỗi trường hợp cần được phân loại trước khi kết luận là tài nguyên mồ côi hoặc drift.

### Bước 4: Bổ sung owner và mục đích

Dùng tag, change record và service catalog để tìm owner. Nếu thiếu hoặc mâu thuẫn, liên hệ đầu mối dịch vụ qua quy trình nội bộ. Tài nguyên không rõ chủ sở hữu cần được gắn trạng thái `owner_unconfirmed` và chuyển xử lý theo mức rủi ro.

### Bước 5: Ánh xạ danh tính, dữ liệu và kết nối

Liên kết role và service identity với workload; ghi quyền truy cập tới storage, database, queue và secret. Từ network policy, route, endpoint và flow log, xác định các kết nối. Từ data catalog, schema và cấu hình ứng dụng, xác định loại dữ liệu được xử lý.

### Bước 6: Kiểm tra exposure và cấu hình bảo mật

Đánh giá public endpoint, cổng mở, quyền công khai, trust policy, quyền quản trị, mã hóa, log và backup. Kiểm tra cả cấu hình mong đợi lẫn trạng thái thực tế. Ưu tiên xác minh những dịch vụ có dữ liệu nhạy cảm hoặc quyền ảnh hưởng rộng.

### Bước 7: Chuẩn hóa, khử trùng lặp và gắn bằng chứng

Chuẩn hóa tên, ID, account, region và môi trường. Hợp nhất bản ghi trùng chỉ khi xác nhận chúng đại diện cho cùng một instance. Giữ riêng các instance có quyền, dữ liệu hoặc exposure khác nhau. Mỗi kết luận quan trọng cần liên kết tới nguồn bằng chứng và thời điểm kiểm tra.

### Bước 8: Phân loại sai lệch và giao xử lý

Gắn trạng thái cho tài nguyên: đã xác minh, thiếu owner, chưa được khai báo, drift, không còn hoạt động, ngoại lệ hoặc cần điều tra. Giao owner và thời hạn xử lý. Những phát hiện về public exposure, quyền quản trị quá rộng hoặc secret có thể truy cập cần được ưu tiên cao.

### Bước 9: Thiết lập cập nhật liên tục

Kết nối inventory với sự kiện tạo, sửa, xóa resource; pipeline IaC; thay đổi IAM; DNS; firewall và cấu hình chia sẻ dữ liệu. Chạy đối soát định kỳ để phát hiện drift và tài nguyên mới. Mỗi thay đổi cần cập nhật thời điểm xác minh và người chịu trách nhiệm.

## 8. Kết quả rà soát minh họa

Sau khi đối chiếu các nguồn, nhóm phát hiện những tình huống sau. Đây là dữ liệu giả định phục vụ bài tập, không phải kết quả từ một cloud account thực tế.

| Resource | Phát hiện | Rủi ro hoặc câu hỏi cần xử lý | Hành động tiếp theo |
|---|---|---|---|
| `orders-prod-db` | Có trong cloud inventory và CMDB; owner đã xác nhận | Cần xác minh private endpoint, quyền truy cập và backup | Kiểm tra network policy, IAM, encryption và restore evidence |
| `orders-attachments-prod` | Bucket có policy chia sẻ rộng hơn thiết kế | Có thể làm lộ tệp đơn hàng hoặc tệp khách hàng | Xác minh quyền thực tế, giới hạn principal và kiểm tra access log |
| `order-events-prod` | Có trong IaC nhưng chưa có owner trong CMDB | Không rõ đội vận hành và mục đích consumer | Xác định publisher/consumer, owner và retention |
| `test-export-function` | Có trong production account nhưng không có trong service catalog | Có thể là function thử nghiệm còn tồn tại | Xác minh người tạo, trigger, role, dữ liệu và quyết định giữ hoặc gỡ |
| `legacy-admin-role` | Trust policy cho phép principal từ account khác đảm nhận role | Có thể tạo đường truy cập liên account ngoài dự kiến | Xác minh quan hệ đối tác, giới hạn trust và kiểm tra audit log |
| `central-logging` | Dịch vụ dùng chung cho cả hai account | Quyền sửa hoặc xóa log có phạm vi ảnh hưởng rộng | Rà soát quyền quản trị, retention và tính toàn vẹn log |

Không tự động xóa `test-export-function` hoặc thu hồi `legacy-admin-role` chỉ dựa trên tên. Nhóm cần xác định owner, phụ thuộc và hoạt động thực tế, sau đó thực hiện thay đổi qua quy trình được phê duyệt. Nếu có dấu hiệu phơi bày dữ liệu hoặc truy cập trái phép, áp dụng quy trình ứng phó tương ứng.

## 9. Đánh giá mức độ ưu tiên

Inventory có thể chứa hàng nghìn tài nguyên. Để chọn thứ tự xác minh, hãy kết hợp khả năng bị tiếp cận, độ nhạy dữ liệu, quyền danh tính, mức quan trọng và khả năng phát hiện.

| Yếu tố | Mức cần chú ý cao khi | Ví dụ |
|---|---|---|
| Exposure | Public hoặc kết nối từ miền không tin cậy | Database có public endpoint; bucket cho phép truy cập rộng |
| Data sensitivity | Xử lý dữ liệu khách hàng, bí mật hoặc dữ liệu được quản lý | Object storage chứa tệp đơn hàng |
| Privilege | Role có quyền quản trị, cấp quyền hoặc đọc nhiều loại tài sản | Role có thể sửa IAM policy và đọc secret |
| Reachability | Có đường kết nối tới nhiều dịch vụ hoặc account | Workload có quyền truy cập nhiều subnet và storage |
| Criticality | Là thành phần cốt lõi hoặc điểm lỗi chung | API gateway, identity provider, central logging |
| Observability | Thiếu log, cảnh báo hoặc owner | Function production không rõ người vận hành |
| Change activity | Vừa tạo, vừa đổi policy hoặc có drift | Security group được mở rộng ngoài IaC |

Có thể dùng thang điểm nội bộ để sắp xếp công việc, nhưng không nên để điểm số thay thế đánh giá chuyên môn. Một cấu hình public có khả năng lộ dữ liệu nhạy cảm cần được xử lý ngay cả khi một số trường metadata còn thiếu.

## 10. Mẫu bản ghi cloud service

Mẫu dưới đây minh họa cách mô tả một resource instance và liên kết nó với dịch vụ logic. Tên trường có thể được điều chỉnh cho CMDB hoặc công cụ inventory của tổ chức.

```yaml
service_id: commerce-order-processing
service_name: "Order processing"
resource_id: "orders-prod-db"
provider: "cloud-provider"
resource_type: "managed_database"
scope:
  account: "commerce-production"
  region: "region-a"
  environment: "production"
business:
  purpose: "Lưu trữ đơn hàng và trạng thái xử lý"
  criticality: "high"
  data_classification: "confidential"
ownership:
  team: "commerce-platform"
  technical_owner: "orders-service-owner"
  risk_owner: "commerce-service-owner"
exposure:
  network: "private"
  endpoint_reference: "db-endpoint-record"
  allowed_sources:
    - "orders-service-security-group"
identity:
  workload_role: "orders-service-db-role"
  authentication: "short-lived workload credential"
data:
  types:
    - "order records"
  encryption_at_rest: true
  encryption_in_transit: true
dependencies:
  - "orders-service-prod"
  - "central-kms"
controls:
  audit_logging: "enabled"
  backup: "enabled"
  owner_verified: true
lifecycle:
  state: "active"
  last_verified: "2026-11-28"
evidence:
  - "cloud-inventory-snapshot"
  - "iac-change-reference"
  - "network-policy-review"
```

Đây là cấu trúc minh họa. Giá trị `true` hoặc `private` trong một bản ghi chỉ nên được dùng khi có nguồn xác minh tương ứng. Không lưu mật khẩu, access key, token hoặc nội dung dữ liệu khách hàng trong inventory; dùng ID tham chiếu tới kho bí mật và hệ thống bằng chứng được kiểm soát quyền truy cập.

## 11. Kiểm tra chất lượng inventory

Một inventory hữu ích cần được đánh giá về độ bao phủ, độ chính xác và khả năng truy vết.

| Tiêu chí | Cách kiểm tra | Dấu hiệu cần cải thiện |
|---|---|---|
| Bao phủ account/region | So sánh danh sách phạm vi được phê duyệt với kết quả truy vấn | Account hoặc region chưa được quét, lỗi quyền không được ghi lại |
| Bao phủ loại dịch vụ | Đối chiếu danh mục loại resource được hỗ trợ với loại đang tồn tại | Thiếu serverless, queue, identity, storage hoặc dịch vụ managed |
| Định danh | Kiểm tra resource ID, provider và scope | Trùng bản ghi hoặc không thể truy xuất về resource gốc |
| Owner | Đo tỷ lệ resource có owner được xác nhận | Owner rỗng, tag không hợp lệ hoặc owner không còn phụ trách |
| Exposure | So sánh cấu hình endpoint, route, policy và flow | Trạng thái private/public chỉ dựa trên tag khai báo |
| Quan hệ | Truy vấn service-to-resource, identity-to-resource và data flow | Không thể xác định workload nào gọi database hoặc đọc bucket |
| Bằng chứng | Kiểm tra nguồn, thời điểm và người xác minh | Giá trị không có nguồn hoặc đã quá hạn xác minh |
| Vòng đời | Đối chiếu created, last_seen, last_verified và retirement | Resource ngừng dùng vẫn còn quyền, endpoint hoặc dữ liệu |

Đo tỷ lệ bao phủ cần nêu rõ mẫu số. Ví dụ, “95% tài nguyên có owner” cần cho biết tổng số tài nguyên trong account và các loại resource bị loại trừ. Nếu quyền đọc bị giới hạn, báo cáo phải ghi rõ khoảng trống thay vì trình bày tỷ lệ như độ bao phủ toàn diện.

## 12. Quản lý drift và vòng đời

Inventory cần được cập nhật khi tài nguyên thay đổi. Những thay đổi quan trọng gồm tạo hoặc xóa endpoint, mở cổng, sửa route, cấp role, thay trust policy, thay đổi bucket policy, bật public sharing, đổi khóa mã hóa, tạo snapshot và tắt log.

Quy trình duy trì có thể gồm:

1. Nhận sự kiện thay đổi từ cloud audit log, pipeline và hệ thống quản lý thay đổi.
2. Liên kết sự kiện với resource ID, người hoặc workload khởi tạo và change ID.
3. So sánh trạng thái thực tế với IaC, baseline và inventory đã duyệt.
4. Đánh giá thay đổi ảnh hưởng tới exposure, identity, data flow và service dependency.
5. Giao xử lý cho owner; xác minh lại sau khi sửa và lưu bằng chứng.
6. Khi ngừng dịch vụ, thu hồi credential, role, DNS, route, public IP và tích hợp; xử lý dữ liệu, snapshot và backup theo chính sách.

Tài nguyên đã dừng workload chưa chắc đã hết rủi ro. Bucket, key, DNS record, role hoặc snapshot có thể vẫn tồn tại và tạo đường truy cập độc lập. Quy trình decommission cần xác nhận các thành phần phụ trợ đã được xử lý.

## 13. Những sai lầm thường gặp

- **Chỉ kiểm kê máy ảo:** bỏ sót API gateway, function, queue, bucket, role, key và dịch vụ dùng chung.
- **Đồng nhất service với instance:** gộp production và staging dù quyền, dữ liệu và exposure khác nhau.
- **Chỉ tin tag:** owner hoặc môi trường khai báo có thể sai hoặc đã lỗi thời.
- **Chỉ dùng IaC:** bỏ qua thay đổi thủ công và tài nguyên được tạo bởi console hoặc API.
- **Chỉ dùng cloud inventory:** thiếu ngữ cảnh nghiệp vụ, luồng dữ liệu, quan hệ ứng dụng và mức độ quan trọng.
- **Bỏ qua danh tính:** ghi database và bucket nhưng không biết role nào có thể đọc hoặc thay policy.
- **Không giữ nguồn gốc dữ liệu:** không biết trường nào lấy từ control plane, CMDB hay xác nhận của owner.
- **Không quản lý vòng đời:** tài nguyên thử nghiệm, role cũ, endpoint và snapshot còn tồn tại sau khi dự án kết thúc.
- **Báo cáo độ bao phủ quá mức:** không nêu account, region, loại dịch vụ hoặc quyền đọc chưa được kiểm tra.

## 14. Checklist hoàn thành case study

- [ ] Phạm vi account, region, environment và dịch vụ bên thứ ba được xác định.
- [ ] Cloud service được phân biệt với resource instance và entry point.
- [ ] Dữ liệu được thu thập từ control plane, IaC, CMDB, DNS, IAM, log và runtime.
- [ ] Mỗi resource có ID, provider, type, scope, mục đích và lifecycle state.
- [ ] Owner và risk owner được xác nhận hoặc đánh dấu chưa xác minh.
- [ ] Endpoint, network exposure, route và kết nối liên account được ghi nhận.
- [ ] Role, service identity, trust policy và quyền truy cập dữ liệu được liên kết.
- [ ] Data classification, encryption, backup, retention và luồng dữ liệu được ghi nhận.
- [ ] Dịch vụ dùng chung và bên thứ ba có phạm vi tác động rõ ràng.
- [ ] Tài nguyên ngoài IaC, thiếu owner hoặc có drift được phân loại và giao xử lý.
- [ ] Bản ghi có nguồn, thời điểm, bằng chứng và trạng thái xác minh.
- [ ] Có quy trình cập nhật inventory khi tạo, sửa, thay quyền và ngừng tài nguyên.
- [ ] Báo cáo nêu rõ account, region, loại dịch vụ và giới hạn quyền chưa được bao phủ.

## 15. Kết luận

Inventory cloud service cần mô tả cả dịch vụ logic, resource instance và các điểm vào, đồng thời liên kết chúng với owner, danh tính, dữ liệu, mạng và phụ thuộc. Kết hợp control plane, IaC, CMDB, DNS, IAM, log và runtime giúp tìm tài nguyên bị bỏ sót và xác minh cấu hình thực tế. Khi inventory được cập nhật theo thay đổi và có bằng chứng rõ ràng, đội bảo mật có thể hiểu bề mặt tấn công, ưu tiên xử lý và theo dõi rủi ro trong suốt vòng đời cloud service.
