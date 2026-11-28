# Update inventory sau thay đổi: duy trì bản đồ bề mặt tấn công chính xác

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao inventory tài sản và bề mặt tấn công phải được cập nhật sau mỗi thay đổi có ảnh hưởng.
- Phân biệt trạng thái tài sản dự kiến, trạng thái được triển khai và trạng thái quan sát thực tế.
- Xác định các loại thay đổi cần kích hoạt cập nhật inventory.
- Thiết kế quy trình thu thập delta, xác minh, phê duyệt và đồng bộ dữ liệu.
- Duy trì liên kết giữa tài sản, owner, môi trường, điểm vào, luồng dữ liệu, identity, dependency và control.
- Phát hiện tài sản mới, tài sản bị thay thế, cấu hình drift và tài nguyên mồ côi.
- Tích hợp inventory update với CI/CD, Infrastructure as Code, cloud event và quy trình change management.
- Xây dựng bằng chứng, audit trail, chỉ số chất lượng và quy trình xử lý sai lệch.
- Xử lý thay đổi khẩn cấp mà vẫn bảo đảm khả năng truy vết và cập nhật inventory kịp thời.

## 2. Vì sao phải cập nhật inventory sau thay đổi?

### 2.1. Inventory không phải danh sách tĩnh

Attack surface inventory là bản ghi có cấu trúc về tài sản, điểm vào, ranh giới tin cậy, luồng dữ liệu, danh tính, dependency và các quan hệ có ảnh hưởng đến khả năng bị tấn công của hệ thống.

Một hệ thống có thể thay đổi mỗi ngày:

- Thêm API hoặc endpoint mới.
- Đưa service lên cloud hoặc chuyển vùng triển khai.
- Mở ingress, thay đổi firewall hoặc DNS.
- Tạo service account hoặc cấp role mới.
- Thay database, bucket hoặc queue.
- Thêm vendor, SaaS, webhook hoặc kết nối đối tác.
- Cập nhật dependency, container image hoặc CI/CD workflow.
- Thay đổi domain, certificate, route hoặc load balancer.
- Ngừng một service nhưng chưa xóa tài nguyên phụ thuộc.
- Chuyển owner hoặc trách nhiệm vận hành.

Nếu inventory không theo kịp các thay đổi, đội bảo mật có thể đánh giá một bề mặt tấn công không còn tồn tại, đồng thời bỏ sót bề mặt mới.

### 2.2. Hệ quả của inventory lỗi thời

| Sai lệch | Hệ quả bảo mật |
|---|---|
| Service mới chưa được ghi nhận | Không có owner, phân loại hoặc kiểm soát phù hợp |
| Endpoint cũ vẫn được ghi là hoạt động | Đánh giá sai phạm vi kiểm thử và exposure |
| DNS hoặc ingress mới chưa cập nhật | Bỏ sót điểm vào Internet |
| IAM role thay đổi nhưng inventory không đổi | Không nhìn thấy quyền mới và blast radius |
| Data flow mới chưa ghi nhận | Bỏ sót luồng dữ liệu nhạy cảm |
| Vendor mới chưa được liên kết | Không đánh giá dependency và trust boundary |
| Service đã xóa nhưng secret còn tồn tại | Credential hoặc tài nguyên phụ vẫn có thể bị lạm dụng |
| Owner đã thay đổi | Finding và incident không có người chịu trách nhiệm |

### 2.3. Nguyên tắc cốt lõi

Inventory phải phản ánh trạng thái thực tế, có nguồn gốc dữ liệu và thời điểm xác minh rõ ràng. Không được coi một thay đổi là hoàn tất chỉ vì deployment thành công hoặc change ticket đã đóng.

Cần phân biệt ba trạng thái:

1. **Planned state:** trạng thái dự kiến theo change request, thiết kế hoặc IaC.
2. **Deployed state:** trạng thái được hệ thống triển khai ghi nhận.
3. **Observed state:** trạng thái được quan sát từ cloud API, network discovery, DNS, runtime, scanner hoặc nguồn vận hành khác.

Inventory đáng tin cậy phải đối chiếu cả ba trạng thái, giải thích khác biệt và ghi nhận bằng chứng.

## 3. Bối cảnh ví dụ

### 3.1. Hệ thống giả định

Công ty Northwind vận hành nền tảng quản lý đơn hàng trên cloud. Hệ thống gồm:

- Public API gateway.
- Order service và customer service.
- Kubernetes cluster.
- Database và object storage.
- Message queue.
- Identity provider và workload identity.
- DNS, certificate và load balancer.
- CI/CD pipeline và Infrastructure as Code.
- Payment provider và email vendor.
- Centralized logging và monitoring.

Inventory hiện tại ghi nhận một API public, hai service nội bộ và một database. Trong tháng gần đây, nhóm triển khai thêm:

1. Một endpoint export đơn hàng.
2. Một worker xử lý export bất đồng bộ.
3. Một bucket lưu file export.
4. Một service account cho worker.
5. Một kết nối webhook tới vendor mới.
6. Một route public qua API gateway.

Change request được phê duyệt và deployment thành công, nhưng inventory không được cập nhật. Đội security tiếp tục kiểm thử theo sơ đồ cũ nên bỏ sót endpoint export, quyền đọc bucket và webhook mới.

### 3.2. Mục tiêu quản lý thay đổi

Sau mỗi thay đổi, Northwind cần trả lời:

- Tài sản nào được tạo, thay đổi, thay thế hoặc ngừng hoạt động?
- Điểm vào và đường kết nối nào được thêm hoặc loại bỏ?
- Ai sở hữu tài sản và ai chịu trách nhiệm vận hành?
- Dữ liệu nào được thu thập, xử lý, lưu trữ hoặc chia sẻ?
- Identity nào được tạo và có quyền gì?
- Control hiện tại có còn áp dụng đúng không?
- Inventory đã phản ánh trạng thái thực tế chưa?
- Có sai lệch nào cần xử lý hoặc chấp nhận tạm thời?
- Bằng chứng nào chứng minh việc cập nhật đã hoàn tất?

### 3.3. Luồng cập nhật inventory

~~~mermaid
flowchart TD
    A[Change proposed] --> B[Identify affected assets]
    B --> C[Record planned inventory delta]
    C --> D[Review security impact]
    D --> E{Approved?}
    E -->|No| F[Revise or reject change]
    E -->|Yes| G[Deploy or execute change]
    G --> H[Collect deployed and observed state]
    H --> I[Reconcile with planned delta]
    I --> J{Inventory accurate?}
    J -->|No| K[Investigate drift and remediate]
    K --> H
    J -->|Yes| L[Commit inventory version and evidence]
    L --> M[Monitor and schedule next review]
~~~

Inventory update không chỉ là thao tác sửa một dòng dữ liệu. Đó là một bước kiểm soát trong vòng đời thay đổi, nối quyết định thiết kế với trạng thái triển khai và bằng chứng vận hành.

## 4. Bước 1 — Xác định thay đổi nào phải kích hoạt cập nhật

### 4.1. Thay đổi tài sản và kiến trúc

Kích hoạt cập nhật khi:

- Tạo, xóa, đổi tên hoặc thay thế service.
- Thêm hoặc bỏ workload, container, VM hoặc cluster.
- Thay đổi cloud account, subscription, project hoặc region.
- Thêm database, schema, bucket, queue hoặc cache.
- Thay đổi kiến trúc phân vùng hoặc trust boundary.
- Chuyển ứng dụng sang nền tảng hoặc nhà cung cấp khác.
- Thêm replica, worker hoặc thành phần xử lý nền.

### 4.2. Thay đổi network và điểm vào

Các thay đổi sau có thể trực tiếp làm tăng hoặc giảm attack surface:

- Thêm hoặc bỏ public endpoint.
- Thay đổi ingress, egress hoặc firewall rule.
- Thêm load balancer, API gateway route hoặc reverse proxy.
- Thay đổi DNS record, hostname hoặc domain.
- Cấp, gia hạn, thay thế hoặc thu hồi certificate.
- Thêm private link, peering, VPN hoặc service mesh route.
- Mở port, protocol hoặc listener mới.
- Thay đổi WAF, rate limit hoặc access gateway.

### 4.3. Thay đổi identity và quyền

Cập nhật inventory khi:

- Tạo hoặc xóa user, service account, workload identity.
- Thay đổi role, permission, trust policy hoặc group membership.
- Thêm federation hoặc external identity provider.
- Thay đổi token audience, issuer hoặc lifetime.
- Cấp credential cho vendor hoặc integration.
- Thay đổi quyền truy cập secret, key hoặc certificate.
- Thêm quyền quản trị hoặc quyền cross-account.

### 4.4. Thay đổi dữ liệu và dependency

Các thay đổi cần xem xét:

- Thêm data store hoặc loại dữ liệu mới.
- Thay đổi data classification hoặc retention.
- Thêm data flow giữa service hoặc tenant.
- Thêm webhook hoặc API tích hợp.
- Thay vendor hoặc dependency quan trọng.
- Thêm package, container base image hoặc build tool.
- Thay đổi vị trí xử lý dữ liệu hoặc vùng lưu trữ.
- Thêm export, backup, replication hoặc analytics pipeline.

### 4.5. Thay đổi cấu hình và vận hành

Ví dụ:

- Bật debug hoặc management endpoint.
- Thay đổi authentication, authorization hoặc session policy.
- Thay đổi logging, monitoring hoặc alert routing.
- Thay đổi CI/CD workflow, runner hoặc deployment identity.
- Thay đổi backup, recovery hoặc administrative access.
- Thay đổi TTL, lifecycle rule hoặc auto-scaling.
- Thay đổi feature flag làm mở chức năng hoặc route mới.

### 4.6. Ma trận trigger

| Loại thay đổi | Thành phần inventory cần xem lại | Mức ưu tiên ban đầu |
|---|---|---|
| Public API mới | Endpoint, DNS, gateway, owner, auth, data flow | Cao |
| Service nội bộ mới | Workload, identity, network, dependency | Cao |
| IAM permission mới | Principal, role, resource scope, trust relationship | Cao |
| Database hoặc bucket mới | Data asset, classification, access, retention | Cao |
| Vendor integration mới | External dependency, data flow, credential, webhook | Cao |
| Dependency patch | Software component, version, exposure và finding | Theo rủi ro |
| Thay owner | Ownership, escalation và access review | Trung bình hoặc cao |
| Xóa service | Route, DNS, identity, secret, storage và dependency phụ | Cao |
| Thay đổi tài liệu không ảnh hưởng runtime | Metadata và liên kết tài liệu | Thấp |

Mức ưu tiên phải điều chỉnh theo độ nhạy dữ liệu, exposure, privilege, criticality và khả năng ảnh hưởng tới hệ thống khác.

## 5. Bước 2 — Thiết lập baseline inventory

### 5.1. Định nghĩa các loại bản ghi

Một inventory có thể gồm các thực thể:

- Asset: service, workload, database, storage, endpoint hoặc thiết bị.
- Entry point: URL, IP, port, route, protocol hoặc listener.
- Identity: user, service account, role, group hoặc workload identity.
- Data asset: dataset, record class, bucket, queue hoặc backup.
- Dependency: library, image, vendor, SaaS hoặc API bên ngoài.
- Network path: ingress, egress, peering, VPN hoặc service-to-service.
- Control: authentication, authorization, encryption, WAF, logging hoặc network policy.
- Relationship: asset gọi asset khác, xử lý dữ liệu nào hoặc phụ thuộc identity nào.

Không nên nhồi mọi thông tin vào một bản ghi service duy nhất nếu điều đó làm mất quan hệ và lịch sử thay đổi.

### 5.2. Trường dữ liệu tối thiểu

| Trường | Ý nghĩa |
|---|---|
| Asset ID | Định danh ổn định, duy nhất |
| Name | Tên dễ hiểu |
| Asset type | Service, API, database, identity, storage... |
| Environment | Development, test, staging, production |
| Owner | Nhóm hoặc cá nhân chịu trách nhiệm |
| Criticality | Mức độ quan trọng nghiệp vụ |
| Data classification | Phân loại dữ liệu được xử lý |
| Exposure | Public, private, internal hoặc restricted |
| Location | Cloud account, region, cluster hoặc network zone |
| Entry points | URL, IP, port, route hoặc protocol |
| Dependencies | Các thành phần liên quan |
| Identity | Principal và permission được sử dụng |
| Controls | Control đang áp dụng |
| Lifecycle state | Planned, active, retiring, retired |
| Source of truth | Hệ thống cung cấp dữ liệu |
| Last verified | Thời điểm xác minh gần nhất |
| Evidence reference | Liên kết hoặc ID bằng chứng |

Tránh lưu secret value, private key hoặc dữ liệu nhạy cảm không cần thiết trong inventory. Dùng reference có kiểm soát tới secret manager hoặc hệ thống quản lý tương ứng.

### 5.3. Định danh ổn định và quản lý trùng lặp

- Dùng Asset ID ổn định thay vì chỉ dùng display name.
- Ghi alias khi tài sản đổi tên.
- Không tạo asset mới chỉ vì tag hoặc hostname thay đổi nếu đó vẫn là cùng tài sản.
- Không gộp hai tài sản chỉ vì dùng chung hostname hoặc image.
- Dùng provider resource ID hoặc identifier nội bộ phù hợp làm khóa đối chiếu.
- Ghi rõ quan hệ replacement khi tài sản được thay thế.
- Có quy tắc xử lý duplicate và bản ghi không đủ thông tin.

### 5.4. Trạng thái vòng đời

| Trạng thái | Ý nghĩa | Yêu cầu |
|---|---|---|
| Proposed | Được đề xuất | Có change ID và owner dự kiến |
| Approved | Được phê duyệt | Có scope và điều kiện triển khai |
| Provisioning | Đang tạo | Theo dõi resource và deployment |
| Active | Đang hoạt động | Có owner, control và verification |
| Changing | Đang thay đổi | Theo dõi delta và trạng thái chuyển tiếp |
| Retiring | Đang ngừng | Chặn điểm vào, xử lý dependency |
| Retired | Đã ngừng | Xác minh không còn đường truy cập |
| Exception | Ngoại lệ có kiểm soát | Có approver, expiry và biện pháp bù đắp |
| Unknown | Chưa xác minh | Tạo finding và gán người xử lý |

Không xóa lịch sử tài sản chỉ vì tài sản không còn hoạt động. Cần giữ trạng thái retired và bằng chứng phù hợp để truy vết.

## 6. Bước 3 — Ghi nhận planned delta trước khi thay đổi

### 6.1. Delta là gì?

Delta là phần khác biệt giữa trạng thái trước thay đổi và trạng thái dự kiến hoặc thực tế sau thay đổi.

Một delta cần thể hiện:

- Asset nào bị ảnh hưởng.
- Thuộc tính nào thay đổi.
- Giá trị trước và sau.
- Quan hệ nào được thêm hoặc loại bỏ.
- Lý do thay đổi.
- Change ID và người yêu cầu.
- Owner và approver.
- Thời điểm dự kiến.
- Rủi ro và control liên quan.
- Cách xác minh và rollback.

### 6.2. Ví dụ delta

| Asset | Thuộc tính | Trước thay đổi | Dự kiến sau thay đổi |
|---|---|---|---|
| Order API | Endpoint | GET /orders | Thêm POST /orders/export |
| Export worker | Workload | Chưa tồn tại | Tạo worker riêng |
| Export bucket | Storage | Chưa tồn tại | Bucket private |
| Worker identity | Permission | Chưa tồn tại | Ghi export bucket, đọc order scope |
| API gateway | Route | Không có export route | Thêm route yêu cầu authentication |
| Vendor webhook | Integration | Chưa có | Thêm endpoint callback |
| Network egress | Destination | Không có vendor route | Chỉ cho phép vendor endpoint cần thiết |

### 6.3. Đánh giá tác động trước triển khai

Hỏi các câu hỏi:

- Thay đổi có tạo public entry point không?
- Có thay đổi authentication hoặc authorization không?
- Có mở quyền mới hoặc tăng privilege không?
- Có dữ liệu mới hoặc luồng dữ liệu mới không?
- Có thay đổi trust boundary hoặc network path không?
- Có thêm dependency hoặc vendor không?
- Có ảnh hưởng tới asset khác không?
- Control hiện tại có đủ bao phủ trạng thái mới không?
- Có cần security review, threat modeling hoặc kiểm thử bổ sung không?

### 6.4. Phân loại thay đổi

Có thể dùng các nhóm:

- **Add:** tạo tài sản, điểm vào, identity hoặc quan hệ mới.
- **Modify:** thay đổi thuộc tính hoặc control của tài sản hiện có.
- **Replace:** thay tài sản cũ bằng tài sản mới.
- **Move:** chuyển vùng, account, cluster hoặc provider.
- **Connect:** thêm hoặc bỏ quan hệ giữa các thành phần.
- **Retire:** ngừng hoạt động và thu hồi tài nguyên.
- **Emergency:** thay đổi khẩn cấp theo quy trình ngoại lệ.

Phân loại giúp xác định bộ kiểm tra cần chạy. Một thay đổi Replace thường phải kiểm tra cả tài sản mới và việc retire tài sản cũ.

## 7. Bước 4 — Thu thập trạng thái sau triển khai

### 7.1. Nguồn dữ liệu

Không phụ thuộc duy nhất vào ticket hoặc khai báo thủ công. Kết hợp nguồn phù hợp:

| Nguồn | Dữ liệu có thể thu thập |
|---|---|
| Infrastructure as Code | Resource dự kiến, module, tag, network và IAM |
| CI/CD deployment | Commit, artifact digest, target, rollout result |
| Cloud inventory/API | Resource ID, location, public exposure, tags |
| Kubernetes API | Namespace, workload, service, ingress, service account |
| DNS provider | Record, hostname, TTL, target |
| Network scanner | Host, port, protocol và dịch vụ quan sát được |
| API gateway | Route, method, authentication và target |
| IAM provider | Principal, group, role và policy |
| Secret manager | Secret reference, owner và access policy |
| SBOM/scanner | Package, version, image và dependency |
| CMDB/asset platform | Owner, lifecycle và quan hệ tài sản |
| Runtime telemetry | Service thực sự giao tiếp, endpoint và dependency |

Mỗi nguồn cần có phạm vi, độ tin cậy, độ trễ và giới hạn rõ ràng.

### 7.2. Đối chiếu ba trạng thái

Ví dụ:

| Thành phần | Planned | Deployed | Observed | Kết quả |
|---|---|---|---|---|
| Export route | Có | Có | Có | Khớp |
| Worker identity | Có | Có | Có | Khớp |
| Bucket public access | Tắt | Tắt | Tắt | Khớp |
| Vendor egress | Allowlist | Allowlist | Có kết nối ngoài allowlist | Drift |
| DNS cũ | Retire | Chưa xóa | Vẫn phân giải | Drift |
| Owner tag | Team A | Team A | Thiếu tag | Incomplete |

Không đánh dấu inventory chính xác nếu còn khác biệt chưa giải thích. Một trạng thái không quan sát được không đồng nghĩa với trạng thái an toàn hoặc không tồn tại.

### 7.3. Thu thập theo sự kiện và quét định kỳ

- Event-driven update: nhận deployment event, cloud event, IAM change hoặc DNS change.
- Scheduled discovery: quét định kỳ để phát hiện event bị bỏ lỡ.
- Reconciliation: so sánh trạng thái nguồn với inventory.
- Manual verification: dùng cho thay đổi khó quan sát tự động hoặc yêu cầu bằng chứng thủ công.

Kết hợp các cơ chế này giúp giảm thời gian phát hiện drift và hạn chế phụ thuộc vào một nguồn duy nhất.

## 8. Bước 5 — Cập nhật từng nhóm inventory

### 8.1. Asset và workload

Khi thêm hoặc thay đổi service:

- Tạo hoặc cập nhật Asset ID.
- Ghi tên, loại, version và environment.
- Ghi owner và nhóm vận hành.
- Liên kết repository, deployment và artifact digest.
- Ghi cluster, namespace, account hoặc region.
- Ghi criticality và data classification.
- Cập nhật lifecycle state.
- Ghi service dependency và quan hệ gọi.

### 8.2. Endpoint và network

Khi thay đổi route hoặc network:

- Cập nhật hostname, path, method, IP, port và protocol.
- Ghi public/private exposure.
- Liên kết API gateway, ingress và load balancer.
- Cập nhật DNS record và certificate reference.
- Ghi source và destination của ingress/egress.
- Cập nhật firewall, security group hoặc NetworkPolicy reference.
- Kiểm tra endpoint cũ đã bị loại bỏ hay chưa.
- Xác minh không còn đường truy cập trực tiếp bỏ qua gateway.

### 8.3. Identity và quyền

Khi thêm service account hoặc thay role:

- Ghi principal ID và loại identity.
- Ghi owner và mục đích.
- Liên kết workload sử dụng identity.
- Ghi resource scope và action được phép.
- Ghi trust relationship và federation.
- Ghi credential hoặc secret reference, không ghi giá trị.
- Ghi thời hạn, rotation và trạng thái.
- Xác minh permission thực tế so với permission dự kiến.
- Gỡ quyền không còn cần thiết.

### 8.4. Data asset và data flow

Khi thêm data store hoặc luồng dữ liệu:

- Ghi data owner và classification.
- Xác định nguồn, đích và mục đích xử lý.
- Ghi giao thức và cơ chế bảo vệ.
- Ghi encryption và access control.
- Ghi retention, backup và deletion policy.
- Ghi vùng xử lý hoặc lưu trữ nếu có ý nghĩa.
- Liên kết API, worker, queue và vendor tham gia.
- Xác minh log, export và bản sao phát sinh.

### 8.5. Dependency và vendor

Khi thêm dependency:

- Ghi vendor hoặc package.
- Ghi version hoặc artifact digest.
- Ghi nguồn cung cấp và repository.
- Ghi chức năng, dữ liệu được trao đổi và quyền tích hợp.
- Ghi endpoint, webhook và credential reference.
- Ghi owner và quy trình cập nhật.
- Ghi kết quả đánh giá bảo mật hoặc yêu cầu hợp đồng có liên quan.
- Liên kết finding và kế hoạch xử lý nếu có.

### 8.6. Controls và bằng chứng

Khi thay đổi control:

- Ghi control nào được thêm, sửa hoặc loại bỏ.
- Ghi phạm vi tài sản được bảo vệ.
- Ghi policy/version hoặc cấu hình tham chiếu.
- Ghi trạng thái kiểm tra và thời điểm xác minh.
- Ghi ngoại lệ và biện pháp bù đắp.
- Liên kết evidence reference.
- Xác định control nào không còn phù hợp với kiến trúc mới.

## 9. Bước 6 — Quản lý replacement, retirement và cleanup

### 9.1. Không chỉ thêm tài sản mới

Một thay đổi có thể tạo tài sản mới đồng thời khiến tài sản cũ trở nên dư thừa. Nếu chỉ thêm bản ghi mới mà không cập nhật bản ghi cũ, inventory sẽ phình to và không phản ánh chính xác attack surface.

Ví dụ thay API gateway:

1. Tạo gateway mới.
2. Chuyển route và traffic.
3. Xác minh authentication, WAF và logging.
4. Ngừng route trên gateway cũ.
5. Thu hồi credential và quyền quản trị cũ.
6. Xóa DNS hoặc load balancer cũ khi không còn phụ thuộc.
7. Đánh dấu gateway cũ là retired.
8. Giữ liên kết replacement và bằng chứng.

### 9.2. Checklist retirement

Trước khi đánh dấu tài sản retired, kiểm tra:

- Workload đã dừng hoặc không còn phục vụ traffic.
- DNS và route đã được thu hồi.
- Firewall rule và public IP không còn cần.
- Identity, role và credential đã bị thu hồi.
- Secret, certificate và key được xử lý theo policy.
- Database, volume, bucket và backup được xử lý đúng retention.
- Queue, webhook và scheduled job không còn gửi tới tài sản.
- Monitoring alert và ownership mapping đã được cập nhật.
- Dependency của tài sản khác đã được chuyển.
- Evidence về trạng thái cuối cùng đã được lưu.

### 9.3. Xử lý tài nguyên mồ côi

Tài nguyên mồ côi có thể gồm:

- Public IP hoặc load balancer không có owner.
- DNS record trỏ tới service đã xóa.
- Service account không còn workload sử dụng.
- Secret không có consumer hợp lệ.
- Storage bucket không có owner.
- Firewall rule cũ.
- Certificate hoặc API key chưa thu hồi.
- Webhook subscription còn hoạt động.
- CI runner hoặc deployment token bị bỏ quên.

Không tự động xóa tài nguyên chỉ dựa vào việc không thấy trong một lần discovery. Cần xác minh owner, dependency, retention và tác động trước khi teardown.

## 10. Bước 7 — Thiết kế reconciliation và drift management

### 10.1. Drift là gì?

Drift là khác biệt giữa trạng thái được phê duyệt hoặc quản lý trong inventory với trạng thái triển khai hoặc quan sát thực tế.

Các loại drift:

- Resource drift: tài sản mới hoặc tài sản đã mất.
- Configuration drift: thuộc tính hoặc policy thay đổi.
- Relationship drift: kết nối hoặc dependency thay đổi.
- Ownership drift: owner hoặc trách nhiệm không còn đúng.
- Exposure drift: public/private status thay đổi.
- Permission drift: quyền thực tế khác baseline.
- Lifecycle drift: tài sản đã ngừng nhưng vẫn còn truy cập được.

### 10.2. Phân loại drift

| Loại | Ví dụ | Hành động |
|---|---|---|
| Expected | Thay đổi đã phê duyệt, đang triển khai | Liên kết change ID và theo dõi hoàn tất |
| Unapproved | Mở public endpoint ngoài change | Điều tra và xử lý theo mức rủi ro |
| Stale inventory | Cloud resource mới chưa có bản ghi | Xác định owner, bổ sung inventory |
| Stale deployment | Inventory còn active nhưng workload đã mất | Xác minh và cập nhật lifecycle |
| Unknown | Không rõ nguồn hoặc owner | Tạo finding, giữ trạng thái unknown |
| Temporary exception | Diagnostic tạm thời | Theo dõi expiry và bằng chứng rollback |

### 10.3. Quy trình reconciliation

1. Thu thập snapshot từ các nguồn được phê duyệt.
2. Chuẩn hóa identifier, tag, account và environment.
3. Ghép bản ghi bằng Asset ID hoặc provider resource ID.
4. So sánh thuộc tính và quan hệ.
5. Phân loại delta và độ tin cậy.
6. Xác định change ID hoặc nguồn thay đổi.
7. Gán owner xử lý drift.
8. Sửa inventory hoặc trạng thái thực tế theo quyết định được phê duyệt.
9. Xác minh lại sau remediation.
10. Ghi kết quả và evidence.

### 10.4. Không tự động hợp thức hóa mọi drift

Discovery có thể nhìn thấy trạng thái mới, nhưng không có nghĩa trạng thái đó được phép. Không nên tự động ghi một public endpoint trái phép thành trạng thái hợp lệ chỉ vì scanner phát hiện nó.

Cần tách hai hành động:

- **Record observation:** ghi nhận sự thật quan sát được, kể cả khi chưa được phê duyệt.
- **Approve baseline:** xác định trạng thái được phép sau review.

Inventory phải giữ được cả hai để không biến thay đổi trái phép thành baseline mới.

## 11. Bước 8 — Tích hợp inventory update vào CI/CD và change management

### 11.1. Điểm tích hợp

- Pull request thay đổi IaC.
- Pipeline tạo hoặc hủy resource.
- Deployment event.
- Cloud audit event.
- IAM policy change.
- API gateway configuration change.
- DNS và certificate update.
- Dependency/SBOM update.
- Change ticket approval và closure.
- Scheduled discovery.

### 11.2. Pipeline mẫu

~~~mermaid
flowchart TD
    A[Pull request or change request] --> B[Parse planned resource delta]
    B --> C[Validate owner and metadata]
    C --> D[Security policy checks]
    D --> E{Approved and compliant?}
    E -->|No| F[Block or request exception]
    E -->|Yes| G[Deploy]
    G --> H[Collect resource and runtime evidence]
    H --> I[Reconcile inventory]
    I --> J{No unresolved high-risk drift?}
    J -->|No| K[Open finding and remediation]
    K --> I
    J -->|Yes| L[Publish inventory revision]
    L --> M[Close change with evidence]
~~~

### 11.3. Ví dụ metadata trong IaC

~~~yaml
metadata:
  asset_id: svc-order-export-worker
  asset_type: workload
  owner_team: order-platform
  environment: production
  data_classification: confidential
  change_id: CHG-2026-041
  lifecycle_state: active
  source_repository: order-platform-infra
~~~

Đây là ví dụ metadata khái niệm. Tên trường và cách gắn tag phải được chuẩn hóa theo nền tảng thực tế. Không đưa secret value vào tag hoặc manifest.

### 11.4. Quality gate

Có thể yêu cầu pipeline dừng hoặc chuyển sang approval khi:

- Thiếu owner hoặc Asset ID.
- Resource public không có justification.
- Identity mới có quyền rộng ngoài policy.
- Data store thiếu classification.
- Endpoint mới không có authentication hoặc control phù hợp.
- Vendor integration chưa được đánh giá.
- Inventory delta không khớp với resource được triển khai.
- Tài sản cũ chưa có kế hoạch retirement.
- Có drift mức nghiêm trọng chưa được xử lý.

Không nên biến mọi sai lệch nhỏ thành blocker giống nhau. Quality gate cần dựa trên rủi ro, criticality và policy.

### 11.5. Thay đổi khẩn cấp

Với emergency change:

- Ghi nhận người thực hiện và lý do.
- Ghi asset và phạm vi bị tác động.
- Lưu evidence từ thao tác thực tế.
- Áp dụng control bù đắp phù hợp.
- Cập nhật inventory ngay sau khi ổn định theo SLA nội bộ.
- Tạo hậu kiểm và phê duyệt bổ sung.
- Ghi expiry cho ngoại lệ tạm thời.
- Không bỏ qua việc thu hồi quyền hoặc endpoint tạm.

Emergency không phải lý do để bỏ qua audit trail.

## 12. Bước 9 — Quản lý phiên bản và provenance của inventory

### 12.1. Lịch sử thay đổi

Mỗi lần cập nhật nên ghi:

- Inventory revision ID.
- Change ID hoặc event ID.
- Actor hoặc automation identity.
- Timestamp.
- Asset ID và loại thay đổi.
- Thuộc tính trước và sau.
- Nguồn dữ liệu.
- Mức độ tin cậy.
- Approver hoặc reviewer.
- Evidence reference.
- Trạng thái xác minh.

### 12.2. Snapshot và event history

Có thể kết hợp:

- **Current snapshot:** trạng thái hiện tại để tìm kiếm và vận hành.
- **Change event history:** các sự kiện thêm, sửa, xóa hoặc retire.
- **Evidence store:** dữ liệu chứng minh từ deployment, cloud API, scan hoặc approval.
- **Baseline version:** trạng thái được phê duyệt tại một thời điểm.

Không chỉ lưu snapshot mới nhất vì sẽ mất khả năng giải thích tại sao tài sản xuất hiện hoặc biến mất.

### 12.3. Provenance và độ tin cậy

Đánh dấu nguồn dữ liệu:

- IaC hoặc repository đã được review.
- Deployment controller.
- Cloud provider API.
- Discovery scanner.
- Manual verification.
- Vendor-provided evidence.

Ghi thời điểm lấy dữ liệu và độ tin cậy. Dữ liệu thủ công có thể cần xác minh lại; discovery tự động cũng có thể nhầm do NAT, proxy, ephemeral resource hoặc quyền API không đầy đủ.

### 12.4. Bảo vệ inventory

Inventory có thể chứa topology, hostname, account, owner, dependency và thông tin về điểm yếu. Vì vậy:

- Phân loại inventory theo độ nhạy cảm.
- Giới hạn quyền đọc, sửa và export.
- Audit thay đổi quan trọng.
- Bảo vệ API và credential tích hợp.
- Mã hóa khi lưu và truyền theo policy.
- Có backup và khả năng phục hồi.
- Không công khai inventory đầy đủ ra Internet.
- Kiểm soát việc chia sẻ sơ đồ và report.

## 13. Bước 10 — Xác minh chất lượng sau cập nhật

### 13.1. Kiểm tra tính đầy đủ

- Tài sản mới có Asset ID và owner chưa?
- Endpoint có method, port, protocol và exposure chưa?
- Identity có principal và permission scope chưa?
- Data store có classification và retention chưa?
- Dependency có version hoặc resource reference chưa?
- Relationship có source và destination chưa?
- Control có phạm vi và evidence chưa?
- Tài sản bị thay thế đã có trạng thái retirement chưa?

### 13.2. Kiểm tra tính chính xác

- Resource ID có khớp nguồn thực tế không?
- Environment và location có đúng không?
- Owner có xác nhận trách nhiệm không?
- Public/private status có được kiểm chứng không?
- Role có phản ánh permission thực tế không?
- DNS và endpoint có còn hoạt động không?
- Dependency có đúng version hoặc digest không?
- Thời điểm last verified có hợp lệ không?

### 13.3. Kiểm tra tính nhất quán

- Một asset có bị tạo thành nhiều bản ghi không?
- Quan hệ service-to-service có hai chiều hợp lý không?
- Parent và child có đúng không?
- Tenant và environment có thống nhất không?
- Asset retired có còn dependency active không?
- Control được liên kết có thực sự bảo vệ endpoint đó không?
- Change event và snapshot có cùng revision không?

### 13.4. Tiêu chí hoàn tất

Một change chỉ được coi là inventory-synchronized khi:

1. Planned delta đã được ghi nhận.
2. Trạng thái deployed và observed đã được thu thập.
3. Sai lệch được giải thích hoặc chuyển thành finding.
4. Asset, endpoint, identity, data flow và dependency liên quan đã được cập nhật.
5. Owner và lifecycle state đã chính xác.
6. Evidence và revision history được lưu.
7. Không còn blocker theo policy hoặc có exception hợp lệ.

## 14. Case study: Northwind cập nhật inventory cho Export service

### 14.1. Thay đổi được đề xuất

Northwind cần thêm chức năng export đơn hàng. Kiến trúc mới gồm:

- POST /orders/export.
- Export worker.
- Message queue.
- Private export bucket.
- Workload identity cho worker.
- Vendor webhook thông báo hoàn tất.

### 14.2. Planned delta

| Thành phần | Thay đổi | Rủi ro cần đánh giá |
|---|---|---|
| Order API | Thêm export endpoint | Authentication, authorization, abuse |
| Export worker | Tạo workload | Runtime identity, image, network |
| Queue | Tạo queue mới | Producer/consumer permission |
| Bucket | Tạo private storage | Public access, retention, signed URL |
| Worker identity | Cấp quyền đọc và ghi | Least privilege, scope |
| Vendor webhook | Thêm integration | Signature, replay, egress |
| API gateway | Thêm route | Public exposure, rate limit |

### 14.3. Kết quả quan sát sau deploy

Discovery ghi nhận:

- Endpoint export đã xuất hiện.
- Worker và queue tồn tại.
- Bucket có public access bị tắt.
- Worker identity có quyền đọc một bucket khác ngoài dự kiến.
- Egress tới vendor đúng allowlist.
- DNS cũ của endpoint thử nghiệm vẫn tồn tại.

Hai sai lệch cần được xử lý:

1. Permission của worker rộng hơn planned delta.
2. DNS record cũ chưa được thu hồi.

### 14.4. Remediation và inventory update

- Thu hẹp permission của worker về đúng bucket và action cần thiết.
- Xác minh worker vẫn xử lý export sau khi thu hẹp quyền.
- Xóa DNS record cũ sau khi xác nhận không có dependency.
- Cập nhật inventory về endpoint, worker, queue, bucket, identity và vendor.
- Liên kết data flow từ Order API qua queue tới worker và bucket.
- Ghi owner, classification, retention và control.
- Ghi drift event, remediation evidence và revision mới.

### 14.5. Tiêu chí nghiệm thu

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Export endpoint | Có inventory record và owner |
| Worker identity | Chỉ có quyền cần thiết |
| Bucket | Private, có retention và access policy |
| Queue | Có producer/consumer relationship |
| Vendor webhook | Có signature verification và replay control |
| DNS cũ | Không còn phân giải tới endpoint đã retire |
| Data flow | Source, processing và destination được liên kết |
| Inventory revision | Có change ID, evidence và timestamp |
| Drift | Không còn sai lệch chưa xử lý mức nghiêm trọng |

## 15. Chỉ số đánh giá

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Inventory coverage | Tài sản được ghi nhận / tài sản phát hiện được | Độ bao phủ |
| Change synchronization rate | Change có inventory update đúng hạn / change cần cập nhật | Mức tuân thủ |
| Mean inventory update time | Thời gian từ deploy tới inventory verified | Độ trễ |
| Unowned asset count | Tài sản active không có owner | Trách nhiệm chưa rõ |
| Unknown asset count | Tài sản phát hiện nhưng chưa xác định | Bề mặt chưa kiểm soát |
| Drift backlog | Số drift chưa xử lý | Khối lượng sai lệch |
| High-risk drift age | Tuổi của drift mức cao | Mức độ chậm remediation |
| Retired asset residue | Tài nguyên phụ còn tồn tại sau retirement | Chất lượng cleanup |
| Evidence completeness | Change có đủ evidence / change đã hoàn tất | Khả năng audit |
| Duplicate asset rate | Bản ghi trùng / tổng bản ghi | Chất lượng dữ liệu |

Mỗi chỉ số cần định nghĩa rõ mẫu số, phạm vi và thời điểm đo. Ví dụ inventory coverage không nên chỉ tính số record có tên; cần xác định tài sản thực tế nào thuộc phạm vi discovery và mức độ tin cậy của nguồn.

## 16. Checklist cập nhật inventory sau thay đổi

### Trước thay đổi

- [ ] Change ID, mục đích và owner đã rõ.
- [ ] Tài sản và quan hệ bị ảnh hưởng đã được xác định.
- [ ] Planned delta ghi rõ add, modify, replace, connect hoặc retire.
- [ ] Security impact đã được đánh giá.
- [ ] Public exposure, identity, data flow và dependency đã được xem xét.
- [ ] Owner, approver và verification criteria đã được xác định.
- [ ] Rollback và emergency path đã được chuẩn bị.

### Sau thay đổi

- [ ] Deployed state đã được thu thập.
- [ ] Observed state đã được đối chiếu.
- [ ] Asset ID và metadata đã được cập nhật.
- [ ] Endpoint, DNS, port và network path đã được cập nhật.
- [ ] Identity, role và permission đã được xác minh.
- [ ] Data asset, classification và data flow đã được cập nhật.
- [ ] Dependency và vendor integration đã được cập nhật.
- [ ] Control và evidence reference đã được liên kết.
- [ ] Tài sản cũ và tài nguyên phụ đã được retirement hoặc xử lý.
- [ ] Drift đã được phân loại và gán owner.
- [ ] Revision history và audit trail đã được lưu.
- [ ] Inventory quality check đã đạt hoặc có exception hợp lệ.

### Theo dõi sau cập nhật

- [ ] Scheduled discovery tiếp tục đối chiếu trạng thái.
- [ ] Alert cho asset mới, public exposure và permission drift đã hoạt động.
- [ ] Finding chưa xử lý có SLA và owner.
- [ ] Exception có expiry và review date.
- [ ] Inventory được bảo vệ theo mức độ nhạy cảm.

## 17. Bài tập tự kiểm tra

**Bài tập 1 — API mới chưa có trong inventory**

Một team triển khai endpoint public mới qua API gateway nhưng chỉ cập nhật tài liệu API. Hãy xác định delta cần ghi và bằng chứng cần thu thập.

Gợi ý: endpoint, method, hostname, gateway route, authentication, authorization, rate limit, owner, data flow, dependency và deployment evidence.

**Bài tập 2 — Thay service nhưng còn DNS cũ**

Một service được thay bằng workload mới. Deployment cũ đã dừng nhưng DNS và service account vẫn tồn tại. Hãy lập kế hoạch retirement và reconciliation.

Gợi ý: xác minh traffic và dependency, thu hồi route, DNS, identity và secret, kiểm tra storage và queue, ghi trạng thái retired cùng evidence.

**Bài tập 3 — Drift ngoài change request**

Cloud discovery phát hiện một bucket public nhưng không có change ID. Hãy phân biệt record observation với approve baseline và đề xuất xử lý.

Gợi ý: ghi nhận observed state, tạo finding, xác định owner và actor, đánh giá dữ liệu, hạn chế exposure theo quy trình, thu thập audit và không tự hợp thức hóa drift.

**Bài tập 4 — Emergency change**

Trong incident, operator mở tạm một management endpoint để khôi phục dịch vụ. Hãy xác định thông tin cần ghi và cách chứng minh endpoint đã được đóng.

Gợi ý: emergency change ID, owner, approver, scope, thời gian, control bù đắp, evidence, expiry, rollback và kiểm tra runtime sau khi đóng.

**Bài tập 5 — Ba trạng thái không khớp**

IaC khai báo một role chỉ đọc, deployment báo thành công, nhưng cloud API cho thấy role có thêm quyền ghi. Hãy xác định cách cập nhật inventory và xử lý.

Gợi ý: giữ planned state và observed state riêng, ghi drift, xác định nguồn thay đổi, đánh giá blast radius, thu hẹp quyền, xác minh lại và lưu evidence.

## 18. Kết luận

Inventory chỉ có giá trị khi phản ánh đúng hệ thống đang vận hành. Mỗi thay đổi về service, endpoint, network, identity, dữ liệu, dependency hoặc control đều có thể làm thay đổi bề mặt tấn công và cần được ghi nhận có hệ thống. Quy trình hiệu quả bắt đầu từ planned delta, thu thập deployed và observed state, đối chiếu, xử lý drift, cập nhật quan hệ và lưu lịch sử cùng bằng chứng. Không được tự động hợp thức hóa thay đổi chưa phê duyệt hoặc xóa dấu vết tài sản đã retired. Kết hợp CI/CD, discovery, reconciliation, ownership và audit giúp inventory trở thành nguồn thông tin đáng tin cậy để ưu tiên bảo vệ, kiểm thử và ứng phó với thay đổi của hệ thống.
