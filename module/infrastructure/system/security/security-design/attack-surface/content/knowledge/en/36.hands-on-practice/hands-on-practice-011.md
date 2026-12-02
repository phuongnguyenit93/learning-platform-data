# Thiết lập attack surface baseline

## Bối cảnh

Một tổ chức không thể quản lý bề mặt tấn công nếu không biết hệ thống nào đang tồn tại, các điểm tương tác nằm ở đâu, ai sở hữu chúng và chúng kết nối với nhau như thế nào. Danh sách tài sản rời rạc thường nhanh chóng lỗi thời: DNS có thể còn trỏ tới dịch vụ đã ngừng, cloud resource được tạo ngoài quy trình, API mới xuất hiện sau một lần triển khai, hoặc tài khoản dịch vụ vẫn giữ quyền sau khi workload bị xóa.

Attack surface baseline là bản ghi có phiên bản về tài sản, điểm tương tác, ranh giới tin cậy, luồng truy cập và trạng thái phơi lộ trong một phạm vi xác định tại một thời điểm. Baseline giúp tổ chức biết trạng thái đang quan sát, so sánh thay đổi theo thời gian, phát hiện tài sản chưa được quản lý và đo hiệu quả của hoạt động giảm bề mặt tấn công.

Baseline không phải một bản quét đơn lẻ hoặc danh sách IP công khai. Nó cần kết hợp dữ liệu từ DNS, cloud, mạng, ứng dụng, API gateway, danh tính, CI/CD, container, dữ liệu và nhà cung cấp. Mỗi mục phải có nguồn, thời điểm, chủ sở hữu hoặc trạng thái chưa xác định, cùng bằng chứng để kiểm tra lại. Khi baseline được cập nhật có kiểm soát, đội ngũ có thể phân biệt thay đổi hợp lệ với drift hoặc điểm phơi lộ mới.

## Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Xác định phạm vi và mục đích của một attack surface baseline.
- Thu thập dữ liệu từ nhiều nguồn được phép và chuẩn hóa thành inventory thống nhất.
- Ghi nhận tài sản, điểm tương tác, owner, exposure, trust boundary và dependency.
- Tạo snapshot có phiên bản, bằng chứng, giả định và ngoại lệ.
- So sánh baseline theo thời gian để phát hiện tài sản mới, thay đổi và tài sản biến mất.
- Thiết lập quy trình phê duyệt, cập nhật và giám sát drift.

## 1. Baseline gồm những gì?

Một baseline hữu ích cần thể hiện ba lớp thông tin:

**Tài sản:** hệ thống, ứng dụng, API, hostname, IP, cloud resource, thiết bị, kho dữ liệu, tài khoản, workload, pipeline và dịch vụ bên thứ ba.

**Điểm tương tác và quan hệ:** cổng, giao thức, endpoint, danh tính có thể truy cập, luồng dữ liệu, trust boundary, kết nối mạng, API dependency và quan hệ với nhà cung cấp.

**Trạng thái quản trị:** owner, mục đích, môi trường, mức quan trọng, phân loại dữ liệu, exposure, phương thức xác thực, trạng thái vòng đời, nguồn phát hiện, thời điểm quan sát và ngoại lệ được phê duyệt.

Phân biệt hai dạng baseline:

| Dạng | Mô tả | Câu hỏi trả lời |
|---|---|---|
| Observed baseline | Trạng thái thực tế được thu thập và xác minh tại thời điểm chụp | Hiện tại có những tài sản và điểm truy cập nào? |
| Approved security baseline | Trạng thái mục tiêu được tổ chức phê duyệt, gồm các điểm được phép và kiểm soát bắt buộc | Tài sản nên được phơi lộ và bảo vệ như thế nào? |

Không tự coi trạng thái đang tồn tại là trạng thái an toàn được phê duyệt. Nếu một cổng quản trị đang mở công khai nhưng không có ngoại lệ, observed baseline phải ghi nhận sự thật đó; approved security baseline phải thể hiện rằng cấu hình này không được phép hoặc cần kiểm soát bổ sung.

## 2. Xác định phạm vi trước khi thu thập

Ghi rõ hệ thống hoặc đơn vị kinh doanh được đưa vào baseline. Phạm vi nên xác định:

- Tên hệ thống, mục đích, owner và môi trường.
- Tên miền, zone DNS, dải mạng, cloud account/project/subscription và tenant liên quan.
- Ứng dụng, API, thiết bị, workload, kho dữ liệu và pipeline thuộc phạm vi.
- Danh tính người dùng, tài khoản đặc quyền, tài khoản máy và bên thứ ba có quyền truy cập.
- Luồng dữ liệu, kết nối và ranh giới tin cậy cần lập bản đồ.
- Nguồn dữ liệu được phép sử dụng, thời điểm thu thập và người chịu trách nhiệm.
- Những phần ngoài phạm vi, phụ thuộc không thể kiểm kê và giả định còn lại.

Xác định phạm vi bằng hồ sơ sở hữu, hợp đồng, inventory và quyền quản trị. Chỉ thực hiện discovery hoặc kiểm thử chủ động trong phạm vi được tổ chức ủy quyền. Với tài sản của nhà cung cấp, dùng dữ liệu và giao diện quản trị được phép; không tự quét hệ thống bên ngoài khi chưa có phạm vi và chấp thuận phù hợp.

Một baseline tốt có thể bắt đầu từ một hệ thống nhỏ rồi mở rộng. Quan trọng là ghi rõ phần nào đã được bao phủ và phần nào còn thiếu để người đọc không hiểu nhầm rằng inventory đã đầy đủ.

## 3. Thu thập dữ liệu từ nhiều nguồn

Không nguồn nào nhìn thấy toàn bộ bề mặt tấn công. Kết hợp các nguồn để tìm chênh lệch:

| Nguồn | Dữ liệu có thể cung cấp | Điểm cần đối chiếu |
|---|---|---|
| DNS và registrar | Zone, hostname, A/AAAA, CNAME, MX, NS, TXT, delegation | Tài sản đích, owner, record cũ hoặc dangling |
| Chứng thư số | Tên miền, SAN, issuer, thời hạn và lịch sử cấp | Hostname chưa có trong inventory, dịch vụ công khai |
| EASM và discovery được phép | IP, cổng, dịch vụ, banner và thay đổi Internet-facing | Tài sản chưa đăng ký, cổng hoặc endpoint mới |
| Cloud control plane | Account, resource, network rule, load balancer, storage, IAM | Resource ngoài IaC, exposure công khai, quyền dư thừa |
| Network và firewall | Subnet, route, security group, VPN, proxy và luồng kết nối | Ranh giới tin cậy, đường truy cập nội bộ và đối tác |
| API gateway và service registry | API, route, version, consumer, authentication và quota | Endpoint mới, API cũ, route không có owner |
| Identity provider và IAM | User, group, role, service principal, federation và credential | Danh tính không dùng, quyền rộng, liên kết bên ngoài |
| CI/CD và artifact registry | Repository, runner, pipeline, image, package và secret reference | Đường triển khai tới production, dependency và runner dùng chung |
| Container và orchestration | Cluster, namespace, workload, ingress, service account | Service công khai, quyền workload, image và secret |
| Data platform | Database, bucket, queue, backup, export và data flow | Kho dữ liệu công khai, bản sao và luồng xuất |
| CMDB và service catalog | Owner, mục đích, môi trường, vòng đời và dependency | Tài sản không có owner hoặc metadata cũ |
| Nhà cung cấp và SaaS | Tenant, tích hợp, webhook, OAuth app, tài khoản đối tác | Quyền bên thứ ba, endpoint callback và dữ liệu chia sẻ |

Với mỗi nguồn, ghi tên hệ thống, người trích xuất, quyền sử dụng, thời điểm lấy dữ liệu, phạm vi, bộ lọc và giới hạn. Nếu một nguồn chỉ bao phủ production hoặc chỉ thấy tài sản đã đăng ký, hãy ghi rõ để tránh suy luận sai về mức đầy đủ.

## 4. Chuẩn hóa và hợp nhất inventory

Các nguồn có thể gọi cùng một tài sản bằng hostname, IP, cloud resource ID hoặc tên dịch vụ khác nhau. Cần tạo định danh ổn định và quy tắc liên kết. Ví dụ, một public API có thể xuất hiện dưới dạng DNS name, load balancer, cloud resource và entry trong API gateway; chúng là các đối tượng liên quan nhưng không nhất thiết là cùng một record.

Một schema tối thiểu có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `asset_id` | ID nội bộ ổn định |
| `asset_type` | Ứng dụng, API, hostname, IP, workload, identity, data store, vendor... |
| `name` | Tên dễ đọc hoặc định danh kỹ thuật |
| `environment` | Production, staging, development, test hoặc lab |
| `owner` | Cá nhân/nhóm chịu trách nhiệm; dùng trạng thái unknown nếu chưa xác định |
| `business_service` | Dịch vụ hoặc quy trình kinh doanh được hỗ trợ |
| `exposure` | Public, partner, internal, restricted hoặc isolated |
| `trust_boundary` | Ranh giới mà tài sản giao tiếp hoặc chuyển quyền qua |
| `authentication` | Cơ chế xác thực được áp dụng |
| `authorization` | Cách giới hạn hành động và tài nguyên |
| `data_classification` | Loại dữ liệu tài sản xử lý hoặc lưu trữ |
| `dependencies` | Tài sản, dịch vụ và nhà cung cấp liên quan |
| `source` | Nguồn dữ liệu và tham chiếu bằng chứng |
| `first_seen` / `last_seen` | Thời điểm quan sát đầu tiên và gần nhất |
| `lifecycle_state` | Planned, active, deprecated, retiring hoặc retired |
| `exception_id` | Mã ngoại lệ được phê duyệt nếu có |

Chuẩn hóa tên miền về dạng chữ thường và chuẩn hóa định danh theo loại tài sản. Với IP, giữ thông tin địa chỉ và subnet; không dùng IP làm ID duy nhất nếu địa chỉ có thể thay đổi hoặc được tái sử dụng. Với cloud, ưu tiên resource ID ổn định trong phạm vi account và region. Với danh tính, liên kết tới object ID của nhà cung cấp danh tính.

Khi hợp nhất, giữ lại nguồn gốc của từng thuộc tính. Nếu hai nguồn mâu thuẫn về owner hoặc trạng thái, không âm thầm chọn một giá trị. Đánh dấu cần xác minh, lưu cả hai nguồn và tạo nhiệm vụ cho owner có thẩm quyền.

## 5. Ghi nhận exposure và trust boundary

Đối với mỗi tài sản, xác định ai có thể truy cập và từ đâu. Có thể dùng các nhãn nhất quán:

- **Public:** có thể truy cập trực tiếp từ Internet.
- **Partner:** chỉ dành cho mạng, tài khoản hoặc tích hợp của đối tác.
- **Internal:** chỉ truy cập từ mạng hoặc danh tính nội bộ.
- **Restricted:** giới hạn theo nhóm, thiết bị, danh tính hoặc luồng cụ thể.
- **Isolated:** không có đường kết nối thường xuyên; chỉ truy cập theo quy trình đặc biệt.

Nhãn này chỉ là mô tả mức tiếp cận; cần ghi điều kiện cụ thể như cổng, giao thức, nguồn, danh tính, scope và gateway. Một dịch vụ gắn nhãn Internal vẫn có thể bị tiếp cận qua workload có quyền rộng hoặc qua kết nối peering.

Vẽ các trust boundary giữa Internet, edge, mạng ứng dụng, data zone, management plane, identity provider, CI/CD và nhà cung cấp. Đánh dấu luồng nào truyền dữ liệu, luồng nào truyền danh tính hoặc quyền, và thành phần nào có thể gọi thành phần khác. Liên kết các điểm này thành attack path khi một chuỗi có thể đưa đối thủ tới tài sản trọng yếu.

```mermaid
flowchart LR
    U[Internet / khách hàng] -->|HTTPS| E[Edge / WAF]
    E -->|API request| A[API gateway]
    A -->|Service identity| S[Order workload]
    S -->|Scoped role| D[(Customer database)]
    P[CI/CD pipeline] -->|Deploy identity| S
    I[Identity provider] -->|Admin federation| M[Cloud management]
    M -->|Management API| E
    V[Email SaaS] <-->|Webhook / API| A
```

Sơ đồ phải phản ánh hệ thống thực tế, không chỉ sơ đồ mong muốn. Ghi rõ những luồng chưa xác minh và chủ sở hữu cần xác nhận.

## 6. Xác minh tài sản và xử lý dữ liệu chưa chắc chắn

Discovery có thể tạo false positive hoặc thiếu dữ liệu. Với mỗi tài sản mới, kiểm tra một số bằng chứng độc lập khi có thể: cloud resource ID, DNS authoritative record, cấu hình gateway, certificate, log truy cập, owner xác nhận hoặc hồ sơ thay đổi.

Phân loại kết quả:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Verified | Có đủ bằng chứng xác nhận tài sản và trạng thái | Đưa vào baseline đã xác minh |
| Provisional | Có tín hiệu đáng tin nhưng chưa xác minh đầy đủ | Giữ trong danh sách chờ, giao owner xác minh |
| Duplicate | Cùng tài sản đã được ghi bằng định danh khác | Liên kết record và giữ nguồn gốc |
| False positive | Phát hiện không đại diện cho tài sản trong phạm vi | Ghi lý do và bằng chứng loại trừ |
| Unknown owner | Tài sản có thật nhưng chưa tìm được owner | Tạo nhiệm vụ gán owner và nâng mức nếu exposure cao |
| Out of scope | Nằm ngoài phạm vi được phê duyệt | Ghi nhận nguồn và lý do, không kiểm thử tiếp |

Không xóa tài sản chỉ vì owner chưa biết. Một tài sản public không có owner là khoảng trống quản trị cần được xử lý. Không đánh dấu false positive chỉ vì tài sản không có trong CMDB; sự thiếu vắng trong CMDB có thể chính là vấn đề cần điều tra.

## 7. Tạo snapshot baseline có phiên bản

Khi dữ liệu đã được chuẩn hóa và xác minh đủ mức cần thiết, tạo snapshot với các thông tin:

- ID baseline, phiên bản, ngày giờ và phạm vi.
- Người tạo, người rà soát và người phê duyệt.
- Nguồn dữ liệu, thời điểm thu thập và giới hạn bao phủ.
- Số tài sản theo loại, môi trường, exposure và trạng thái xác minh.
- Danh sách tài sản, điểm tương tác, dependency và trust boundary.
- Các phát hiện rủi ro, unknown owner, provisional record và ngoại lệ.
- Hash hoặc cơ chế kiểm tra toàn vẹn của artifact nếu hệ thống lưu trữ hỗ trợ.
- Liên kết tới bằng chứng gốc và lịch sử thay đổi.

Snapshot nên được lưu trong kho có kiểm soát truy cập và versioning. Chỉ người có trách nhiệm mới được sửa baseline đã phê duyệt. Thay đổi cần có commit, ticket hoặc audit event để biết ai thay đổi trường nào và vì sao.

Ví dụ metadata baseline:

```yaml
baseline_id: ASB-COMMERCE-2026-11
version: 1
scope:
  system: commerce-platform
  environment: production
  domains:
    - example.invalid
  cloud_accounts:
    - commerce-prod
collected_at: "2026-11-28T10:00:00+07:00"
sources:
  - dns-inventory
  - cloud-resource-inventory
  - api-gateway-catalog
  - identity-provider
  - cmdb
coverage:
  assets_verified: 42
  assets_provisional: 3
  unknown_owners: 2
approval:
  state: pending-review
  owner: platform-security
```

Đây là ví dụ cấu trúc. Thay các giá trị bằng dữ liệu thật của phạm vi được phê duyệt; không dùng domain giả lập trong cấu hình production.

## 8. Tạo danh sách tài sản mẫu

Một phần baseline minh họa có thể trông như sau:

| Asset ID | Tài sản | Loại | Exposure | Owner | Dữ liệu / quyền | Trạng thái |
|---|---|---|---|---|---|---|
| AST-001 | `shop.example.invalid` | Website | Public | Digital team | Nội dung công khai, đăng nhập khách hàng | Verified |
| AST-002 | `api.example.invalid` | API | Public | API team | Dữ liệu đơn hàng theo scope | Verified |
| AST-003 | `admin.example.invalid` | Admin portal | Public | Cloud operations | Quyền quản trị cloud | Cần xác minh exposure |
| AST-004 | `orders-prod` | Workload | Internal | Commerce platform | Service identity gọi database | Verified |
| AST-005 | `customer-db-prod` | Database | Restricted | Data platform | Dữ liệu khách hàng | Verified |
| AST-006 | `deploy-prod` | CI/CD identity | Restricted | Developer platform | Quyền triển khai production | Verified |
| AST-007 | `mail-provider` | SaaS | Partner | IT operations | Webhook và dữ liệu thông báo | Provisional |
| AST-008 | `legacy-preview` | Hostname | Public | Unknown | CNAME tới dịch vụ cũ | Unknown owner |

Các dòng trên là dữ liệu giả lập để thực hành. Baseline thật cần ID và bằng chứng liên kết tới nguồn có thẩm quyền, đồng thời xác nhận owner và trạng thái trước khi phê duyệt.

## 9. So sánh baseline và phát hiện drift

Khi có snapshot mới, so sánh với baseline đã phê duyệt. Phân loại thay đổi:

- **Added:** tài sản, endpoint, quyền, luồng hoặc nhà cung cấp mới xuất hiện.
- **Removed:** tài sản hoặc điểm tương tác không còn được quan sát.
- **Changed:** exposure, owner, quyền, phiên bản, route, dependency hoặc cấu hình thay đổi.
- **Unchanged:** không có thay đổi quan sát được.
- **Unknown:** không đủ dữ liệu để kết luận.

Không tự động coi Removed là đã ngừng an toàn. Một asset có thể biến mất khỏi một nguồn do lỗi thu thập, đổi IP hoặc thay đổi định danh. Cần đối chiếu nhiều nguồn và xác nhận vòng đời trước khi xóa khỏi baseline. Tương tự, Added không nhất thiết là vi phạm; có thể là thay đổi đã được phê duyệt nhưng chưa đồng bộ metadata.

Drift có thể được phát hiện theo sự kiện hoặc theo lịch. Ví dụ, cloud audit event báo một security group mở cổng mới; pipeline phát hiện một API route mới; DNS watcher phát hiện CNAME mới; identity provider ghi nhận role trust mới. Các tín hiệu nên tạo review hoặc alert có ngữ cảnh thay vì tự động sửa mọi thay đổi.

## 10. Đánh giá chênh lệch theo rủi ro

Không phải mọi thay đổi đều có cùng mức quan trọng. Đánh giá mỗi drift theo:

1. Mức quan trọng của tài sản và dữ liệu.
2. Mức exposure mới hoặc đường truy cập được mở thêm.
3. Thay đổi xác thực, ủy quyền và quan hệ tin cậy.
4. Khả năng kết nối tới tài sản khác hoặc mở rộng quyền.
5. Trạng thái phê duyệt và ticket thay đổi.
6. Độ tin cậy của nguồn và khả năng tái xác minh.

Ví dụ, thêm một endpoint public trên dịch vụ tài liệu có thể là thay đổi hợp lệ nếu có owner, xác thực và giới hạn dữ liệu. Thêm quyền `*` cho service account production mà không có ticket có thể tạo đường tấn công nghiêm trọng. Hãy phân biệt thay đổi hợp lệ, drift cần điều tra và vi phạm baseline.

Một quy tắc có thể gắn mức ưu tiên cao khi tài sản mới public nhưng không có owner, khi quyền đặc quyền được mở rộng, hoặc khi một CNAME trỏ tới tài nguyên không còn được kiểm soát. Ghi rõ lý do và bằng chứng cho từng alert.

## 11. Quy trình thực hành từ đầu đến cuối

Thực hiện theo trình tự sau:

1. **Chốt phạm vi:** ghi hệ thống, môi trường, tên miền, cloud account, owner và giới hạn ủy quyền.
2. **Lấy dữ liệu:** thu thập export từ DNS, cloud, gateway, IAM, CI/CD, CMDB và các nguồn được phép.
3. **Chuẩn hóa:** tạo asset ID, chuẩn hóa loại tài sản, tên, môi trường và exposure.
4. **Hợp nhất:** liên kết record cùng tài sản, giữ nguồn gốc và xử lý xung đột.
5. **Xác minh:** kiểm tra trạng thái tài sản, owner, quyền truy cập và dependency.
6. **Lập bản đồ:** vẽ trust boundary, luồng dữ liệu và các đường truy cập quan trọng.
7. **Đánh giá:** phân loại exposure, dữ liệu, quyền, risk và ngoại lệ.
8. **Chụp snapshot:** lưu metadata, inventory, bằng chứng, phiên bản và trạng thái phê duyệt.
9. **So sánh:** tạo diff với snapshot trước hoặc target baseline.
10. **Giao việc:** gán owner cho tài sản không rõ nguồn gốc và xử lý drift theo mức ưu tiên.
11. **Phê duyệt:** chủ sở hữu và bảo mật xác nhận phạm vi, khoảng trống và ngoại lệ.
12. **Duy trì:** cập nhật theo sự kiện, theo lịch và sau thay đổi kiến trúc.

```mermaid
flowchart TD
    A[Định nghĩa scope và quyền thu thập] --> B[Thu thập nhiều nguồn]
    B --> C[Chuẩn hóa asset và endpoint]
    C --> D[Hợp nhất và xác minh]
    D --> E[Lập bản đồ exposure và trust boundary]
    E --> F[Đánh giá rủi ro và ngoại lệ]
    F --> G[Tạo snapshot có phiên bản]
    G --> H[Phê duyệt baseline]
    H --> I[So sánh thay đổi và phát hiện drift]
    I --> J[Giao owner và xử lý]
    J --> K[Cập nhật snapshot tiếp theo]
    K --> I
```

## 12. Kiểm soát chất lượng baseline

Trước khi phê duyệt, kiểm tra:

- Mọi tài sản quan trọng có định danh ổn định và nguồn bằng chứng.
- Các nguồn có phạm vi bao phủ và thời điểm thu thập được ghi rõ.
- Tài sản trùng lặp đã được liên kết nhưng không mất lịch sử.
- Tài sản chưa rõ owner vẫn được giữ trong danh sách cần xử lý.
- Exposure và trust boundary phản ánh đường truy cập thực tế.
- Các điểm public, quyền đặc quyền và luồng dữ liệu nhạy cảm đã được rà soát.
- Unknown, provisional và out-of-scope có lý do và người theo dõi.
- Snapshot có phiên bản, người rà soát, phê duyệt và cơ chế kiểm tra toàn vẹn.
- Diff với baseline trước được giải thích và liên kết tới ticket thay đổi.

Nếu nguồn dữ liệu bị lỗi hoặc không cập nhật, không ghi baseline như thể đã thu thập đầy đủ. Đánh dấu nguồn bị thiếu, phạm vi chưa bao phủ và mức tin cậy của snapshot. Có thể phê duyệt baseline có giới hạn nếu người chịu trách nhiệm hiểu rõ khoảng trống và có kế hoạch bổ sung.

## 13. Duy trì và quản trị vòng đời

Baseline cần được cập nhật khi:

- Tạo hoặc ngừng ứng dụng, API, hostname, cloud account hoặc workload.
- Thay đổi network route, security group, firewall, DNS hoặc certificate.
- Thêm hoặc xóa danh tính, role, service account, API key hoặc federation.
- Thay đổi pipeline, runner, artifact registry hoặc dependency quan trọng.
- Thêm nhà cung cấp, SaaS, webhook hoặc tích hợp dữ liệu.
- Di chuyển hệ thống, thay đổi trust boundary hoặc phân loại dữ liệu.
- Xảy ra sự cố hoặc phát hiện đường tấn công mới.

Kết hợp cập nhật theo sự kiện với rà soát định kỳ. Tần suất phụ thuộc tốc độ thay đổi, mức rủi ro và khả năng quan sát. Tài sản Internet-facing và đặc quyền cao thường cần giám sát gần thời gian thực; các tài sản ổn định hơn có thể được đối soát theo chu kỳ. Mỗi loại tài sản cần có SLA cập nhật riêng.

Khi tài sản bị retire, giữ lịch sử và bằng chứng decommission. Không xóa record lịch sử khỏi snapshot cũ; tạo phiên bản mới thể hiện trạng thái retired và liên kết ticket đã xác minh.

## 14. Chỉ số đánh giá

Các chỉ số nên phản ánh độ bao phủ, độ mới và khả năng quản trị:

- Tỷ lệ tài sản quan trọng có owner và service mapping hợp lệ.
- Tỷ lệ hostname, IP, cloud resource và API được liên kết với inventory.
- Số tài sản public chưa được xác minh hoặc không có owner.
- Tỷ lệ nguồn dữ liệu được thu thập đúng lịch và có kiểm tra chất lượng.
- Thời gian từ khi phát hiện tài sản mới tới khi owner xác nhận.
- Số drift chưa có ticket hoặc chưa được phê duyệt.
- Số quyền đặc quyền, endpoint và dependency không còn mục đích.
- Tỷ lệ thay đổi được phản ánh trong baseline trước hoặc ngay sau khi triển khai.
- Tỷ lệ ngoại lệ còn hiệu lực, quá hạn và thiếu kế hoạch kết thúc.

Không tối ưu bằng cách tăng số tài sản đã ghi nhận nếu dữ liệu trùng hoặc không xác minh. Một baseline nhỏ nhưng có phạm vi, owner và bằng chứng rõ có thể hữu ích hơn một danh sách lớn không biết nguồn gốc. Báo cáo cần tách số lượng đã xác minh, provisional, unknown owner và out-of-scope.

## 15. Sai lầm thường gặp

**Chỉ dùng một nguồn discovery.** Scanner Internet không thấy tài khoản máy, luồng nội bộ hoặc tài sản cloud chưa có địa chỉ công khai. Kết hợp nguồn và ghi giới hạn bao phủ.

**Không ghi phạm vi.** Người đọc có thể hiểu nhầm baseline là toàn doanh nghiệp trong khi chỉ bao phủ một account hoặc một môi trường.

**Gộp mọi record theo hostname.** Một hostname có thể đại diện nhiều dịch vụ hoặc thay đổi đích theo môi trường. Giữ quan hệ giữa hostname, resource và service.

**Bỏ qua tài sản không có owner.** Unknown owner là tín hiệu rủi ro và khoảng trống quản trị, cần giữ lại và giao xử lý.

**Coi snapshot là tài liệu tĩnh.** Nếu không có diff, trigger và owner cập nhật, baseline sẽ nhanh chóng lỗi thời.

**Tự động xóa mọi drift.** Thay đổi có thể hợp lệ hoặc cần điều tra. Tạo quy trình xác minh và phê duyệt trước khi thực hiện hành động ảnh hưởng dịch vụ.

**Chỉ đo số lượng endpoint.** Số lượng không phản ánh quyền, dữ liệu, khả năng tiếp cận hoặc đường tấn công. Bổ sung chỉ số chất lượng và rủi ro.

## 16. Bài thực hành tổng hợp

Một hệ thống thương mại điện tử có website public, API mobile, cổng quản trị cloud, hai workload xử lý đơn hàng, database khách hàng, pipeline CI/CD và dịch vụ email SaaS. Đội vận hành cung cấp các dữ liệu sau:

- DNS có hostname mới `preview.example.invalid` trỏ tới một dịch vụ SaaS không còn owner.
- Cloud inventory có một security group cho phép cổng quản trị từ mọi địa chỉ.
- API gateway có một route mới chưa xuất hiện trong service catalog.
- Identity provider có service account được cấp quyền đọc hai bucket dữ liệu.
- CMDB cho biết database có owner nhưng chưa phân loại dữ liệu.
- CI/CD có runner dùng chung giữa development và production.

Hãy tạo một attack surface baseline cho phạm vi production:

1. Viết scope statement, liệt kê nguồn dữ liệu và giới hạn thu thập.
2. Chuẩn hóa ít nhất tám asset hoặc điểm tương tác với ID, loại, môi trường, exposure và owner.
3. Phân biệt tài sản đã xác minh, provisional và unknown owner.
4. Vẽ trust boundary và ít nhất hai luồng dữ liệu hoặc danh tính.
5. Xác định các drift hoặc phát hiện cần điều tra, giải thích mức ưu tiên.
6. Tạo metadata snapshot có phiên bản và trạng thái phê duyệt.
7. Đề xuất trigger và lịch đối soát để cập nhật baseline.
8. Chọn ít nhất năm chỉ số để đo độ bao phủ và chất lượng.

### Đầu ra cần nộp

- Scope statement có owner và phạm vi rõ.
- Asset inventory đã chuẩn hóa, có nguồn và thời điểm quan sát.
- Sơ đồ trust boundary và luồng dữ liệu.
- Danh sách unknown, provisional, drift và ngoại lệ.
- Snapshot baseline có phiên bản cùng lịch sử phê duyệt.
- Kế hoạch duy trì, đối soát và xử lý thay đổi.

Đánh giá kết quả theo khả năng truy nguyên và độ chính xác. Mỗi tài sản cần có bằng chứng; mỗi unknown cần có người theo dõi; mỗi drift cần được phân loại; và mỗi mục tiêu bảo mật cần có cách xác minh.

## 17. Checklist hoàn tất

- [ ] Phạm vi, môi trường và quyền thu thập đã được xác định.
- [ ] Nguồn DNS, cloud, mạng, ứng dụng, API, identity, CI/CD và nhà cung cấp đã được xem xét.
- [ ] Asset ID và schema thống nhất đã được áp dụng.
- [ ] Record trùng được liên kết và giữ nguồn gốc.
- [ ] Owner, exposure, data classification và trust boundary đã được ghi nhận.
- [ ] Tài sản chưa rõ owner và dữ liệu chưa xác minh được giữ lại để xử lý.
- [ ] Attack path và dependency trọng yếu đã được lập bản đồ.
- [ ] Snapshot có phiên bản, thời gian, nguồn, bằng chứng và người phê duyệt.
- [ ] Có quy trình diff, drift detection và trigger cập nhật.
- [ ] Có chỉ số về độ bao phủ, độ mới và rủi ro.

## Kết luận

Attack surface baseline tạo ra bức tranh có thể truy nguyên về tài sản, điểm tương tác, exposure và trust boundary trong một phạm vi xác định. Hãy thu thập từ nhiều nguồn, chuẩn hóa và xác minh, lưu snapshot có phiên bản, rồi so sánh thay đổi để phát hiện drift. Khi owner, bằng chứng và quy trình cập nhật được duy trì cùng vòng đời hệ thống, baseline trở thành nền tảng thực tế để ưu tiên giảm bề mặt tấn công và kiểm chứng tiến độ.
