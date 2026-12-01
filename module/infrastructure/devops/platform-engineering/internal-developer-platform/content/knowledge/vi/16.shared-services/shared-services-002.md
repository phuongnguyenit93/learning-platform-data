# Định nghĩa gói dịch vụ với năng lực, mức hỗ trợ và giới hạn rõ ràng

> **Chương:** Dịch vụ phụ trợ  
> **Ngữ cảnh:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Thiết kế các gói dịch vụ tự phục vụ như một sản phẩm nội bộ có năng lực được cam kết, phạm vi áp dụng, mức hỗ trợ, giới hạn kỹ thuật và trách nhiệm vận hành minh bạch.  
> **Ví dụ xuyên suốt:** Cơ sở dữ liệu, cache, hàng đợi và object storage được cấp qua service catalog, software template và self-service API.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **năng lực nền tảng (capability)**, **gói dịch vụ (service offering/package)**, **tier**, **service instance** và **công cụ/provider**.
2. Viết một gói dịch vụ theo **Jobs to Be Done** và kết quả mà người dùng nhận được, không chỉ theo danh sách tham số hạ tầng.
3. Mô tả năng lực được hỗ trợ ở **ngày đầu** và **vòng đời sau cấp phát**: tạo, kết nối, sửa đổi, mở rộng, theo dõi, khôi phục và thu hồi.
4. Phân tầng mức hỗ trợ, phân biệt **được phép dùng**, **được nền tảng hỗ trợ**, **được bảo đảm theo SLO** và **đã được đưa vào roadmap**.
5. Xác định ranh giới theo môi trường, vùng, workload, data classification, kích thước, quota, throughput, retention, tính sẵn sàng và vòng đời.
6. Viết hợp đồng tự phục vụ gồm eligibility, input, default, guardrail, output, trạng thái READY, lỗi, idempotency, support route và chi phí.
7. Thiết kế service catalog, template và API sao cho người dùng tự chọn đúng gói, hiểu đánh đổi và không hiểu nhầm mức cam kết.
8. Phân chia trách nhiệm giữa nhóm ứng dụng, nhóm nền tảng, nhóm dữ liệu/SRE và provider.
9. Đặt các tiêu chí phát hành, nâng cấp, thay đổi gói, ngừng hỗ trợ và các chỉ số đo giá trị thực.
10. Thực hành định nghĩa gói PostgreSQL, cache, queue và object storage có mức dịch vụ phù hợp với nhu cầu dev/test và production.

## 1. Vì sao một tài nguyên chưa phải là một gói dịch vụ?

Một lập trình viên cần database cho ứng dụng có thể tạo instance trên cloud. Nhưng sau khi nút **Create** báo thành công, những câu hỏi quan trọng vẫn còn:

- Ứng dụng có kết nối được không, bằng danh tính nào và qua mạng nào?
- Dữ liệu được lưu ở vùng nào, có được mã hóa, backup, restore không?
- Tài nguyên có giới hạn kích thước, quota, connection và chi phí như thế nào?
- Nếu database chậm, ai chịu trách nhiệm điều tra?
- Có được nâng cấp engine, mở rộng storage hoặc rotate credentials không?
- Khi không còn sử dụng, phải làm gì để không bỏ lại dữ liệu và hóa đơn?
- Có được dùng cùng gói này cho production hoặc dữ liệu nhạy cảm không?

Một Internal Developer Platform có giá trị khi biến các câu hỏi đó thành **lời hứa sản phẩm có phạm vi và cách vận hành cụ thể**.

Nếu một trang catalog chỉ ghi “Redis — click to deploy”, đó là một chức năng cấp phát. Nếu trang ghi “Cache Dev Standard — tạo cache private theo quota cho dữ liệu có thể tái tạo, có identity, binding, metric, TTL và đường xóa; không cam kết lưu dữ liệu vĩnh viễn”, người dùng mới có thể đánh giá nó có phù hợp hay không.

### 1.1. Định nghĩa gói dịch vụ

Trong bài này, **gói dịch vụ (service package/offering)** là một đơn vị sản phẩm mà IDP công bố với:

- **Năng lực và kết quả:** người dùng thực hiện được công việc gì.
- **Đối tượng và phạm vi:** ai, workload nào, môi trường nào, vùng nào được dùng.
- **Hợp đồng thao tác:** các hành động được hỗ trợ và tiêu chí thành công.
- **Mức hỗ trợ:** chất lượng, kênh hỗ trợ, trách nhiệm và vòng đời.
- **Giới hạn:** quota, kích thước, tính năng, chính sách dữ liệu, quyền, chi phí.
- **Bằng chứng:** trạng thái tài nguyên, audit, quan sát, kiểm tra sẵn sàng và tài liệu.

Một gói có thể dùng managed service hoặc operator sẵn có ở bên dưới. IDP không cần tự xây lại database, broker hoặc object store để cung cấp một gói có giá trị.

### 1.2. Lời hứa cụ thể hơn tên công nghệ

| Mô tả chưa đủ | Mô tả theo gói sản phẩm |
| --- | --- |
| “Có PostgreSQL” | “PostgreSQL Dev Standard: database riêng theo team, quyền kết nối ứng dụng, dung lượng trong quota, môi trường dev/test” |
| “Có Redis” | “Cache Dev: lưu dữ liệu có thể tái tạo, có TTL/preset và private binding; không dành làm nơi lưu giao dịch bền vững” |
| “Có Kafka” | “Event Stream Standard: topic trong namespace được hỗ trợ, có publish/consume rights, retention và dashboard lag” |
| “Có S3” | “Private Object Storage: bucket private, quyền workload, encryption, policy lifecycle và chi phí theo usage” |

Tên công nghệ vẫn hữu ích cho người dùng chuyên sâu, nhưng **khả năng và giới hạn** mới quyết định gói có phục vụ đúng nhu cầu hay không.

## 2. Tách capability, offering, tier, instance và provider

Năm khái niệm thường bị dùng như một khiến service catalog khó quản trị.

| Khái niệm | Mức trừu tượng | Ví dụ | Ai quan tâm |
| --- | --- | --- | --- |
| **Capability** | Khả năng người dùng cần | Lưu dữ liệu quan hệ với transaction | Product/Platform |
| **Offering / package** | Gói tiêu chuẩn để sử dụng capability | PostgreSQL Dev Standard | Developer |
| **Tier / class** | Mức chất lượng, vận hành hoặc công suất | Dev, Production Standard, Production Critical | Developer, SRE, FinOps |
| **Instance** | Tài nguyên đã cấp cho một đội/app | orders-db-dev-01 | Application owner, operations |
| **Provider / implementation** | Hệ thống thực thi chuyên trách | Managed PostgreSQL hay operator có quản lý | Platform, DB team |

**Capability** có thể được hiện thực bằng nhiều offering. Một **offering** có thể có một hoặc nhiều size presets. Một **instance** được tạo từ offering và có owner, trạng thái, chi phí riêng. **Provider** có thể thay đổi theo thời gian nhưng kết quả ở cấp offering cần ổn định trong phạm vi cam kết.

### 2.1. Một mô hình liên kết

~~~mermaid
flowchart TD
    A["Nhu cầu: lưu giao dịch đơn hàng"] --> B["Capability: relational data store"]
    B --> C["Offering: PostgreSQL Dev Standard"]
    B --> D["Offering: PostgreSQL Production HA"]
    C --> E["Instance: orders-db-dev"]
    D --> F["Instance: orders-db-prod"]
    E --> G["Managed provider / IaC"]
    F --> G
    E --> H["Owner + catalog + billing"]
    F --> H
~~~

Sơ đồ trên là khái niệm; cùng một provider có thể đáp ứng hai offering nhưng chúng **không nhất thiết có cùng RPO, RTO, backup, on-call hoặc ngân sách**.

### 2.2. Vì sao không biến mọi size thành một gói mới?

Nếu cung cấp small, medium, large với cùng hợp đồng hỗ trợ và chỉ khác quota, ba size có thể là **preset** trong cùng offering. Ngược lại, nếu production có cơ chế backup, HA, dữ liệu nhạy cảm và support contract khác dev, nên có **offering/tier khác** ngay cả khi cả hai dùng cùng engine.

Quy tắc thực dụng:

- **Khác giá trị hoặc trách nhiệm vận hành đáng kể:** cân nhắc offering/tier riêng.
- **Chỉ khác một thông số kỹ thuật hợp lệ:** dùng parameter/preset trong gói.
- **Khác biệt yêu cầu phê duyệt/rủi ro:** mô tả đường hỗ trợ hoặc gói assisted.
- **Không có năng lực hỗ trợ:** đừng quảng bá như một lựa chọn supported.

Mục tiêu là số lượng gói **đủ rõ để quyết định**, không ít đến mức đánh lừa hay nhiều đến mức catalog trở thành bảng cấu hình cloud nguyên bản.

## 3. Xuất phát từ Jobs to Be Done và điều kiện hoàn tất

Gói nên được thiết kế từ công việc người dùng, không từ danh sách tính năng provider.

### 3.1. Bốn job mẫu

**Database:**

> Khi phát triển dịch vụ đặt hàng trên dev/test, tôi cần nơi lưu dữ liệu quan hệ có thể kiểm thử migration và kết nối bằng identity ứng dụng, để deploy dịch vụ mà không phải nhờ DBA cấp thủ công.

**Cache:**

> Khi endpoint đọc dữ liệu thường dùng bị chậm, tôi cần cache private với dung lượng/TTL phù hợp, để giảm độ trễ nhưng vẫn có đường fallback khi cache không sẵn sàng.

**Queue:**

> Khi gửi email sau khi tạo đơn hàng, tôi cần work queue có retry, DLQ và quyền riêng cho producer/consumer, để không làm chậm giao dịch HTTP và có thể xử lý thông điệp lỗi.

**Object storage:**

> Khi ứng dụng lưu tài liệu do người dùng tải lên, tôi cần bucket private có encryption, scoped access và lifecycle, để quản lý file mà không lưu blob trong database nghiệp vụ.

### 3.2. Outcome và giới hạn cần kiểm chứng

| Job | Outcome người dùng | Phạm vi cần nêu rõ |
| --- | --- | --- |
| Database dev | Instance có kết nối hợp lệ, engine/version đúng, owner và chính sách dữ liệu áp dụng | Dev/test, quota, region, backup tier, loại dữ liệu |
| Cache | Đọc/ghi theo hợp đồng đạt, có endpoint và metric | Dữ liệu có thể tái tạo, eviction, size, TTL, network |
| Work queue | Producer publish và consumer nhận theo quyền, có quan sát retry/DLQ | Retention, payload, ordering, retry, throughput |
| Object storage | Workload được phép upload/download object private theo policy | Region, class, retention, public access, egress |

Điều kiện hoàn tất nên mô tả **khả năng sử dụng thực**. API nhận request hoặc provider báo “instance created” chưa đủ nếu network, identity và binding chưa hoạt động.

### 3.3. Tìm nhu cầu ở đâu?

Kết hợp:

- Ticket xin tài nguyên và thời gian phải chờ.
- Phỏng vấn nhóm có workload tiêu chuẩn và nhóm ngoài scope.
- Số instance đang dùng và profile chi phí.
- Incident liên quan quyền, connection, quota, backup, DLQ hoặc object permissions.
- Metadata trong service catalog: owner, environment, data class.
- Telemetry từ workflow và provider.
- Nhu cầu bảo mật, SRE, FinOps và nghĩa vụ dữ liệu.

Không ưu tiên một gói chỉ vì provider đã có API dễ gọi. Nếu nhu cầu hiếm, chi phí hỗ trợ cao hoặc dữ liệu yêu cầu kiểm soát đặc thù, một đường **assisted** có thể phù hợp hơn self-service rộng ngay từ đầu.

## 4. Ba trụ cột của một gói: năng lực, hỗ trợ, giới hạn

Mỗi gói trả lời ba nhóm câu hỏi khác nhau.

| Trụ cột | Điều phải nói | Thiếu nó sẽ dẫn tới |
| --- | --- | --- |
| **Năng lực (Capability)** | Được tạo, kết nối, truy cập, scale, monitor, restore hoặc xóa gì? | Người dùng hiểu sai rằng có chức năng chưa thực hiện |
| **Mức hỗ trợ (Service level)** | Có ai hỗ trợ, thời gian nào, chất lượng mục tiêu, owner, incident, maintenance? | Người dùng dựa vào tính năng preview như production |
| **Giới hạn (Limits)** | Ai dùng, vùng/môi trường, quota, size, throughput, retention, policy, exclusions? | Yêu cầu ngoài scope, vượt quyền, rủi ro chi phí |

### 4.1. Một gói tốt còn nói điều **không** cam kết

Ví dụ:

> “Cache Dev Small hỗ trợ ứng dụng dev/test với dữ liệu có thể tái tạo. Nền tảng cung cấp instance private, binding, monitoring cơ bản và đường xóa. Gói **không cam kết giữ dữ liệu qua mọi sự cố**, không hỗ trợ truy cập internet công khai, không dành cho session quan trọng nếu ứng dụng chưa đánh giá failure semantics.”

Một đoạn loại trừ như vậy không làm gói kém hấp dẫn; nó giúp người dùng tránh phụ thuộc sai và giảm sự cố.

### 4.2. “Không có trên roadmap” khác “không được phép”

Một workload production cần PostgreSQL nhưng IDP mới hỗ trợ dev/test. Đây có thể là **ngoài phạm vi offering**, không đồng nghĩa tổ chức cấm dùng PostgreSQL production. Portal cần chỉ đường yêu cầu gói production, quy trình tài nguyên khác hoặc đánh giá assisted.

Ngược lại, yêu cầu lưu secret plaintext trong repository là **vi phạm guardrail** trong phạm vi chính sách; không thể xử lý đơn giản bằng một offering khác.

## 5. Mẫu hồ sơ sản phẩm cho một gói dịch vụ

Một **service offering card** nên đủ ngắn để người dùng ra quyết định, nhưng liên kết được tới hợp đồng và runbook chi tiết.

| Trường bắt buộc về sản phẩm | Ví dụ cho PostgreSQL Dev Standard |
| --- | --- |
| ID, tên và phiên bản | data-postgres-dev / v1 |
| Mô tả giá trị | Database SQL có transaction cho ứng dụng dev/test |
| Nhóm người dùng | Application teams đã onboarding |
| Công việc phù hợp | Tạo môi trường thử, kiểm thử migration |
| Công việc không phù hợp | Workload production critical |
| Môi trường / vùng | Dev/test ở vùng đã công bố |
| Engine/version | Danh sách version được quản lý và thời hạn hỗ trợ |
| Size và capacity | Preset small/medium, storage/quota theo tier |
| Dữ liệu | Dữ liệu thử hoặc phân loại được phép |
| Khả năng ngày đầu | Create, bind, query smoke test, status, monitoring |
| Day-2 | Scale theo giới hạn, rotate, backup/restore nếu tier hỗ trợ, delete |
| Guardrails | Owner, IAM, private network, encryption, quota, audit |
| READY | Provider available, binding hợp lệ, connectivity và policy checks đạt |
| SLA/SLO | Nêu cụ thể nếu có; không tự suy từ provider |
| Support | Đội chịu trách nhiệm, giờ, kênh và incident route |
| Chi phí | Cơ chế phân bổ, những phần usage/backup/egress |
| Vòng đời | Supported/preview/deprecated và đường nâng cấp |

### 5.1. Nhóm trường nội bộ và nhóm trường cho người dùng

Một gói có hai mặt:

- **Public contract (trong nội bộ):** người dùng cần để chọn và dùng: kết quả, scope, giới hạn, giá trị mặc định, trạng thái, cách hỗ trợ, trách nhiệm.
- **Implementation contract:** provider adapter, IaC module version, network topology, monitoring implementation, cách rotation, reconciler, backup job.

Không phơi toàn bộ chi tiết implementation ra form. Nhưng cũng không được giấu điều ảnh hưởng tới quyết định người dùng như giới hạn kết nối, retention, khả năng restore hoặc vùng dữ liệu.

### 5.2. Không tự bịa cam kết “được quản lý hoàn toàn”

Từ “managed” có thể chỉ provider lo hạ tầng, không phải ứng dụng được miễn trách nhiệm. Với database:

- Provider có thể quản lý compute, patching nền tảng và lưu trữ.
- Platform team quản lý IDP workflow, IAM, binding và policy.
- Nhóm ứng dụng vẫn có thể chịu trách nhiệm schema, query, migration, phân loại dữ liệu.
- Nhóm dữ liệu/SRE có thể điều hành restore, tuning hoặc incident theo thỏa thuận.

Vì thế, “managed database” không đủ mô tả trách nhiệm. Cần có **ma trận ownership** của offering.

## 6. Xây hệ gói tối thiểu nhưng đủ cho nhiều phân khúc

Một catalog thông dụng có thể bắt đầu từ số ít gói:

| Nhóm | Gói ứng viên | Phân khúc | Điều kiện quan trọng |
| --- | --- | --- | --- |
| Database | PostgreSQL Dev Standard | Dev/test, dữ liệu thử | Giới hạn storage, backup policy, TTL |
| Database | PostgreSQL Production Standard | Production thông thường | Backup/restore, SLO, owner on-call |
| Cache | Cache Dev Shared | Dev/test, dữ liệu tái tạo | TTL, eviction, quota, không hứa durability |
| Cache | Cache Production Standard | Prod với SLO phù hợp | Availability, monitoring, failover theo hợp đồng |
| Queue | Work Queue Standard | Xử lý background | Retry, DLQ, retention, identity |
| Stream | Event Stream Standard | Nhiều consumer/replay | Partition, ordering, schema, lag |
| Object storage | Private Bucket Dev | File/ảnh thử nghiệm | Access policy, lifecycle, TTL |
| Object storage | Private Bucket Production | Dữ liệu production đủ điều kiện | Data policy, version, retention, audit |

Đây chỉ là **ví dụ cấu trúc danh mục**, không phải khuyến nghị phải cung cấp đủ tám gói ngay. Bắt đầu từ các JTBD phổ biến, mức nhu cầu và năng lực vận hành đã có.

### 6.1. Cách tránh bùng nổ số lượng gói

Nếu mỗi kết hợp engine × version × size × region × environment × support class thành một gói riêng, catalog sẽ rất lớn và khó bảo trì.

Nên phân tách:

- **Offering:** kết quả và cam kết vận hành khác biệt.
- **Tier:** nhóm yêu cầu chất lượng/độ tin cậy/backup có ý nghĩa với người dùng.
- **Preset:** tập size/TTL/throughput được phép trong một tier.
- **Parameter:** giá trị cụ thể không làm thay đổi hợp đồng về chất lượng.
- **Policy:** ranh giới bắt buộc, không phải một loại sản phẩm.
- **Exception/assisted:** trường hợp cần phê duyệt không đủ điều kiện self-service tiêu chuẩn.

Một người dùng ít kinh nghiệm cần hiểu “small dev phù hợp test, không có HA production”; người dùng chuyên sâu vẫn có thể mở thông tin chi tiết trước khi xác nhận.

### 6.2. Nên dùng shared hay dedicated?

Một gói shared có thể chia sẻ cluster, broker, cache hoặc account giữa nhiều nhóm. Một gói dedicated có thể tạo tài nguyên tách riêng theo tenant.

| Yếu tố | Shared | Dedicated |
| --- | --- | --- |
| Hiệu quả sử dụng | Thường tận dụng tài nguyên tốt | Có thể cần capacity riêng |
| Cách ly | Cần tenant isolation và quota chặt | Cách ly rõ hơn ở một số lớp |
| Blast radius | Sự cố chung có thể ảnh hưởng nhiều tenant | Có thể giới hạn theo instance |
| Chi phí cố định | Phân bổ rộng | Thường cao hơn |
| Quyền và dữ liệu | Phải kiểm tra chi tiết | Vẫn cần IAM và policy |
| Hỗ trợ/thay đổi | Lịch bảo trì chung | Có thể riêng tùy hợp đồng |

Không khẳng định shared luôn rẻ hoặc dedicated luôn an toàn; cấu trúc cost và isolation phụ thuộc provider, cấu hình và workload. Cần kiểm thử tenant isolation khi hỗ trợ nhiều đội.

## 7. Phân tầng mức hỗ trợ đúng ngữ nghĩa

Hai trục cần tách:

1. **Lifecycle/availability của sản phẩm:** experimental, preview, supported, deprecated, retired.
2. **Service tier/quality:** dev, standard production, critical production, hoặc một phân loại phù hợp.

Một gói có thể ở **preview** dù nó sử dụng provider mạnh. Một gói được **supported** trong dev không tự động có chất lượng production.

### 7.1. Trạng thái vòng đời sản phẩm

| Trạng thái | Lời hứa cho người dùng | Điều cần ghi |
| --- | --- | --- |
| **Discovery** | Chưa có chức năng sử dụng | Nhóm đang học nhu cầu, chưa cam kết |
| **Experimental** | Có thể thử giới hạn, chưa đảm bảo API ổn định | Đối tượng, dữ liệu, cách xóa |
| **Preview/Beta** | Có người dùng pilot, có thể thay đổi | Phạm vi, rủi ro, kênh phản hồi |
| **Supported** | Có contract, runbook, owner, hỗ trợ và vận hành theo phạm vi | SLI/SLO hoặc support targets nếu công bố |
| **Deprecated** | Có thời hạn chuyển đổi, không khuyến khích tạo mới | Ngày/mốc, migration, trách nhiệm |
| **Retired** | Không nhận tạo mới và đã ngừng hỗ trợ theo kế hoạch | Xử lý consumer/resource còn sót |

Trạng thái **supported** phải được xác nhận bằng khả năng vận hành, không chỉ bằng một demo tạo instance thành công.

### 7.2. Phân tầng chất lượng như một lời hứa

| Chiều | Dev/Experiment | Production Standard | Production Critical |
| --- | --- | --- | --- |
| Mục đích | Phát triển và test | Workload production phù hợp scope | Workload có yêu cầu nghiêm ngặt, nếu tổ chức đủ năng lực |
| Availability | Không mặc định có HA | Mục tiêu đo và kiến trúc phù hợp | Kiểm thử failover và bảo vệ cao hơn theo hợp đồng |
| Backup | Theo data tier, có thể giới hạn | Backup/restore và retention rõ | RPO/RTO/DR theo kết quả diễn tập |
| Support | Thường trong giờ làm việc | Theo severity/incident contract | Mức escalation/on-call cao hơn nếu cam kết |
| Data | Dữ liệu giả/được phép | Dữ liệu production đã phân loại | Phân loại và governance bổ sung |
| Change | Có thể nhanh hơn, giới hạn rủi ro | Maintenance và version notice | Kiểm soát thay đổi chặt theo rủi ro |
| Cost | Preset nhỏ, TTL phù hợp | Theo workload và SLO | Chi phí bảo vệ cao hơn có thể đáng kể |

Không gán SLO kiểu “99,99%” cho gói critical chỉ vì tên nghe nghiêm trọng. Phải có kiến trúc, nguồn lực, kiểm thử và đo lường thực tế trước khi công bố mức cụ thể.

### 7.3. Standard, assisted và out-of-scope

Bên cạnh chất lượng, có ba đường cung cấp:

- **Standard self-service:** đủ điều kiện và trong quota, thực hiện tự động qua API/template.
- **Assisted:** có thể thực hiện nhưng cần đánh giá data, capacity, quyền hoặc phương án vận hành riêng.
- **Out of scope:** nền tảng chưa hỗ trợ; đưa ra lựa chọn thay thế và đường đề xuất.

Ví dụ khách hàng yêu cầu database production phục hồi liên vùng trong khi gói hiện có chỉ hỗ trợ một vùng. Đây có thể là assisted/new offering, không nên âm thầm dùng standard tier rồi hứa RTO không thể đạt.

## 8. Năng lực ngày đầu và day-2 operations phải tách bạch

Một gói chỉ hỗ trợ **create** nhưng không có đường scale/restore/delete sẽ tạo gánh nặng dài hạn cho cả developer và platform team.

### 8.1. Bản đồ vòng đời

| Giai đoạn | Hành động kỳ vọng | Cần có trong hợp đồng |
| --- | --- | --- |
| **Discover** | Tìm, so sánh và chọn đúng gói | Scope, exclusions, cost, support |
| **Request** | Khai báo intent và owner | Eligibility, inputs, defaults, approval |
| **Provision** | Tạo resource theo policy | Async status, idempotency, quota |
| **Bind** | Cấp quyền và cấu hình cho workload | Identity, secret ref, network, endpoint |
| **Verify READY** | Xác nhận dịch vụ dùng được | Probe/health, audit, output refs |
| **Operate** | Monitor, cảnh báo, xử lý lỗi | SLI, dashboard, runbook, support |
| **Modify** | Scale, rotate, upgrade, đổi policy phù hợp | API, giới hạn, thời gian và hậu quả |
| **Recover** | Backup, restore, failover, replay nếu hỗ trợ | RPO/RTO hoặc hành vi rõ ràng |
| **Deprovision** | Thu hồi và xử lý dữ liệu | Quyền, retention, backup, audit |
| **Retire package** | Migration/deprecation | Phiên bản, owner, thời hạn |

### 8.2. Năng lực chưa hỗ trợ phải được công bố

Ví dụ:

> Gói **PostgreSQL Dev Standard v1** cho phép create, connect, query, monitor cơ bản, scale size trong preset và delete theo TTL. **Point-in-Time Recovery** chưa nằm trong gói; nếu kiểm thử cần khôi phục về một thời điểm chính xác, phải chọn tier/đường khác có contract phù hợp.

Câu “được quản lý bởi cloud” không thay thế danh sách hành động. Một managed service có thể hỗ trợ PITR ở cấp provider nhưng IDP chưa cung cấp quyền, quy trình và hỗ trợ để người dùng tự thực hiện.

### 8.3. Mức trợ giúp cho mỗi hành động

Đối với mỗi API/action, nêu:

| Hành động | Quyền/điều kiện | Trạng thái | Owner |
| --- | --- | --- | --- |
| Create | Team được onboard, đủ quota, data class phù hợp | PENDING → READY/FAILED | Platform workflow |
| Scale | Chỉ preset được hỗ trợ, không vượt quota | UPDATING → READY/FAILED | Platform + provider |
| Rotate | Workload identity và consumer tương thích | ROTATING → READY | Identity/service owner |
| Restore | Backup có sẵn, scope/approval hợp lệ | RESTORING → READY/FAILED | Data/SRE theo tier |
| Delete | Owner, retention, legal hold và phụ thuộc đã xử lý | DELETING → DELETED | Platform + app owner |

Đừng cho nút **Delete** vận hành trên dữ liệu production bằng chính quy tắc đơn giản đang dùng để xóa cache test.

## 9. Hợp đồng input: chỉ hỏi điều người dùng nên quyết định

Một form cấp dịch vụ phụ trợ dễ trở thành bản sao của màn hình cấu hình cloud. Điều này đẩy gánh nặng ra quyết định kỹ thuật xuống developer và làm mất giá trị IDP.

### 9.1. Các nhóm input

| Nhóm | Ví dụ | Nguyên tắc |
| --- | --- | --- |
| Identity/ownership | serviceId, ownerTeam | Lấy từ nguồn tin cậy khi có thể |
| Intent | offeringId, workloadKind, purpose | Gắn với job, không với provider API |
| Environment/data | dev/test/prod, dataClass | Kích hoạt policy đúng scope |
| Capacity | sizePreset, storageBudget, throughputClass | Chọn preset được phê duyệt |
| Lifecycle | expiration, retentionTier | Phù hợp môi trường và dữ liệu |
| Placement | region, networkProfile | Chỉ cho các vùng/profile được hỗ trợ |
| Binding | workloadIdentity, consumerService | Quyền tối thiểu và connection rõ |
| Exception | lý do, approver, expiry khi cần | Đường khác với override hợp lệ |

### 9.2. Mandatory standard khác recommended default

Ví dụ một gói object storage:

- **Mandatory:** private access theo data policy, owner hợp lệ, encryption, region được phép, audit, không vượt entitlement.
- **Default:** storage class tiêu chuẩn, lifecycle cho dữ liệu test, versioning theo preset.
- **Supported alternatives:** storage tier khác, retention khác trong giới hạn và yêu cầu dữ liệu.
- **Assisted:** yêu cầu public delivery có kiểm soát, dữ liệu regulated hoặc cross-region.
- **Out of scope:** tính năng chưa được vận hành và không có chủ thể hỗ trợ.

Một người dùng đổi default hợp lệ không cần “xin ngoại lệ bảo mật”. Ngược lại, nếu muốn vượt giới hạn mandatory thì phải theo chính sách, có thể bị từ chối hoàn toàn.

### 9.3. Thứ tự xử lý tốt

~~~text
request
  -> authenticate actor
  -> find versioned offering
  -> check eligibility, owner, scope
  -> resolve missing values from defaults
  -> validate effective configuration
  -> evaluate mandatory policies and quota
  -> record audit + policy version
  -> start provisioning workflow
  -> reconcile provider state
  -> create binding and verify readiness
  -> return READY or actionable failure
~~~

Input validation ở portal giúp báo lỗi sớm; **quyết định bảo mật** phải được kiểm tra ở server/provider vì client có thể bị bỏ qua.

## 10. Contract output và điều kiện READY

Một gói không nên gọi là sẵn sàng nếu mới tạo resource mà workload chưa có quyền hoặc không có đường kết nối.

### 10.1. READY theo từng loại dịch vụ

| Gói | Bằng chứng READY cơ bản | Điều không tự được bảo đảm |
| --- | --- | --- |
| PostgreSQL | Instance/provider healthy, private endpoint, quyền workload, TLS/binding, probe được phép | Query nghiệp vụ tối ưu, migration app hoàn tất |
| Cache | Private endpoint, identity, read/write probe trong scope, metric | Dữ liệu ứng dụng không stale |
| Work Queue | Queue tồn tại, producer/consumer permissions, send/receive kiểm tra an toàn | Business side effect exactly-once |
| Event Stream | Topic, ACL, schema/partition theo scope, thử producer/consumer | Ứng dụng tự giải quyết mọi ordering và replay |
| Object Storage | Bucket đúng region, private policy, encryption, scoped read/write test | Nội dung file an toàn hoặc đáp ứng nghĩa vụ riêng của app |

Các probe cần tránh làm biến đổi dữ liệu nghiệp vụ hoặc tạo thông điệp mà consumer production xử lý nhầm. Dùng tài nguyên/namespace kiểm tra an toàn, có cleanup.

### 10.2. Kết quả nhận yêu cầu khác kết quả hoàn tất

Một self-service API có thể trả:

~~~http
POST /v1/service-instances
Idempotency-Key: orders-postgres-dev-001
Content-Type: application/json

{
  "offeringId": "postgresql-dev-standard",
  "offeringVersion": "1",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "sizePreset": "small",
  "dataClassification": "test"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req-204
Content-Type: application/json

{
  "requestId": "req-204",
  "state": "PENDING",
  "statusUrl": "/v1/requests/req-204"
}
~~~

Đây là **API giả định để học thiết kế**, không phải API của một sản phẩm có sẵn. HTTP 202 nghĩa là yêu cầu được tiếp nhận, không đồng nghĩa instance đã có thể kết nối.

### 10.3. Bản ghi READY không chứa secret

~~~json
{
  "requestId": "req-204",
  "state": "READY",
  "offeringId": "postgresql-dev-standard",
  "offeringVersion": "1",
  "instanceId": "db-orders-dev-01",
  "ownerTeam": "team-orders",
  "connection": {
    "endpointReference": "internal/db-orders-dev-01",
    "credentialReference": "secret-manager/team-orders/db-orders-dev-01",
    "identityReference": "workload/team-orders/order-api",
    "tlsRequired": true
  },
  "operations": {
    "dashboardUrl": "https://observe.example.org/db-orders-dev-01",
    "documentationUrl": "https://docs.example.org/data/postgresql-dev",
    "supportRoute": "platform-data-help"
  }
}
~~~

Không trả mật khẩu hoặc token plaintext trong API. Những reference và metadata cũng cần được kiểm soát quyền truy cập theo actor và phạm vi.

## 11. Ranh giới hỗ trợ theo workload, dữ liệu và môi trường

Một gói cần mô tả rõ **độ bao phủ** và **loại trừ** để không tạo kỳ vọng sai.

| Chiều | Câu hỏi và lựa chọn ví dụ |
| --- | --- |
| Audience | Những team nào đủ điều kiện? Có pilot groups không? |
| Runtime/client | Java, Node, Python; driver/protocol/version nào được kiểm thử? |
| Workload kind | HTTP stateless, worker, batch, stateful, streaming? |
| Environment | Dev/test, staging, production có cùng contract không? |
| Data classification | Dữ liệu giả, nội bộ, nhạy cảm, regulated? |
| Region | Vùng nào được phép theo data policy và network? |
| Network | Private endpoint, VPC/cluster segmentation, cross-network access? |
| Resource dimensions | Size, storage, throughput, partitions, connection limit? |
| Availability | Có HA/failover hay chỉ single instance? |
| Retention | Dữ liệu/message/object giữ trong khoảng nào? |
| Recovery | Backup/restore/PITR, RPO/RTO có được hỗ trợ? |
| Version | Engine, SDK, API, template và policy bundle nào? |
| Maintenance | Cửa sổ bảo trì, gián đoạn có thể xảy ra và lịch công bố? |
| Lifecycle | Có được resize, rotate, migrate, restore, delete không? |

Một gói thiếu giới hạn theo **data class** rất dễ được dùng cho dữ liệu không phù hợp. Nhưng cũng không nên chỉ hỏi người dùng chọn “không nhạy cảm” rồi coi như đủ chứng cứ; cần áp nguồn phân loại và kiểm soát theo nghĩa vụ tổ chức.

### 11.1. Quota không phải hiệu năng bảo đảm

Quota là giới hạn được cấp phép sử dụng, không phải lời hứa rằng workload sẽ đạt latency/throughput cụ thể. Ví dụ:

- Cho phép dùng tối đa 20 GB storage không có nghĩa mỗi query nhanh.
- Cho phép 100 connection không chứng minh database sẽ phục vụ 100 truy vấn nặng đồng thời.
- Cho phép 1.000 message/giây không đảm bảo consumer xử lý kịp nếu side effect chậm.
- Một bucket có capacity lớn không hứa request latency theo ứng dụng ở mọi vùng.

Nếu có **performance envelope** được công bố, cần nêu loại workload, benchmark, điều kiện và mức bảo đảm. Đừng sao chép con số marketing của provider vào SLO gói khi chưa kiểm tra tác động network và application binding.

## 12. Support contract: ai giúp, khi nào và xử lý tới đâu?

Trong self-service, “được hỗ trợ” có nghĩa rõ hơn “đã có tài liệu”. Một gói supported cần có owner chịu trách nhiệm và đường xử lý sự cố có thể dùng được.

### 12.1. Những thông tin tối thiểu

| Thành phần | Ví dụ mô tả |
| --- | --- |
| Support owner | Platform Data Team; đường liên hệ trong catalog |
| Support hours | Giờ làm việc cho dev/test; on-call riêng nếu có production contract |
| How-to | Docs, FAQ, office hours hoặc help channel |
| Operational incident | Incident route, mức ưu tiên, status page |
| Request response | Thời gian xác nhận ticket/triage theo quy tắc hỗ trợ |
| Recovery handling | Ai làm restore và xác nhận dữ liệu dùng được |
| Maintenance | Ai thông báo patch/upgrade, ai phối hợp app |
| Escalation | Route đến DB/SRE/provider, điều kiện nâng cấp severity |
| Out-of-scope | Gợi ý offering khác hoặc assisted review |
| Version EOL | Khi nào và bằng cách nào chuyển gói/engine cũ |

### 12.2. SLI, SLO, SLA và target hỗ trợ

- **SLI (Service Level Indicator):** phép đo, ví dụ tỷ lệ request cấp phát thành công trong scope.
- **SLO (Service Level Objective):** mục tiêu có cửa sổ đo, ví dụ phần lớn yêu cầu hợp lệ đạt READY trong thời gian được công bố.
- **SLA (Service Level Agreement):** một thỏa thuận có nghĩa vụ chính thức; không tự động đồng nghĩa SLO.
- **Support response target:** thời gian phản hồi ban đầu/triage, không phải thời gian giải quyết hoặc thời gian giao feature.
- **RPO/RTO:** mục tiêu mất dữ liệu và thời gian phục hồi, khác SLA uptime và khác thời gian cấp phát mới.

Trong đó **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa được chấp nhận, thường biểu diễn bằng khoảng thời gian từ điểm khôi phục gần nhất; **RTO (Recovery Time Objective)** là mục tiêu thời gian tối đa để phục hồi dịch vụ sau gián đoạn. Đây là **mục tiêu cần được kiểm thử**, không tự được bảo đảm chỉ vì đã bật backup hoặc dùng managed service.

Ví dụ **minh họa** về cách viết:

> “Đối với PostgreSQL Dev Standard, chỉ số đo là tỷ lệ yêu cầu hợp lệ trong quota và phạm vi công bố đạt READY trong vòng 30 phút, đo theo kỳ 28 ngày. Mục tiêu thí điểm là 95%. Hỗ trợ trong giờ làm việc; khôi phục dữ liệu chỉ trong phạm vi backup policy đã công bố, không có cam kết production RPO/RTO.”

Đây là ví dụ mục tiêu tự đặt, **không phải SLO bắt buộc hoặc con số được xác nhận cho một nền tảng cụ thể**. Điều quan trọng là định nghĩa mẫu số, exclusions hợp lệ, nguồn đo và hành động khi SLO không đạt.

### 12.3. Mục tiêu uptime ở provider khác outcome của offering

Managed database có thể healthy nhưng ứng dụng không kết nối được vì identity binding sai. Khi đó trải nghiệm người dùng không đạt dù metric hạ tầng đẹp.

Cần tách:

1. **Provisioning SLI:** request đủ điều kiện đạt READY và binding có thể dùng.
2. **Managed service SLI:** tài nguyên/provider có tình trạng theo cam kết.
3. **Application SLI:** chức năng nghiệp vụ của app dựa trên resource có hoạt động không.

Một đội nền tảng không nên tuyên bố toàn bộ application SLA là trách nhiệm của mình chỉ vì đã cung cấp database. Nhưng cũng không nên phủi trách nhiệm binding hoặc policy sai khiến app không dùng được dịch vụ.

### 12.4. Phân biệt response và resolution

Ví dụ bảng hỗ trợ giả định:

| Loại | Điểm vào | Phản hồi ban đầu | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Câu hỏi cách dùng | Docs/help channel | Trong giờ làm việc theo chính sách | Hướng dẫn hoặc sửa tài liệu |
| Lỗi API provisioning | Ticket với requestId | Triage theo mức độ | Khắc phục hoặc workaround rõ |
| Incident production | On-call/status page nếu gói hỗ trợ | Theo severity contract | Khôi phục và thông báo |
| Yêu cầu restore | Quy trình có quyền và đánh giá dữ liệu | Xác minh phạm vi/phê duyệt | Restore theo tier/khả năng |
| Nhu cầu ngoài scope | Product intake | Xác nhận/đánh giá theo nhịp | Quyết định ưu tiên, không hứa ngày giao |

Không ghi “sẽ xử lý trong 4 giờ” nếu tổ chức chỉ thực sự có khả năng **phản hồi** trong 4 giờ. Hai loại cam kết có chi phí và kỳ vọng khác nhau.

## 13. Mức hỗ trợ phục hồi và đặc tính dữ liệu

Dịch vụ phụ trợ không thể được định nghĩa chỉ theo CPU/RAM. Mỗi loại có đặc tính lưu trữ hoặc truyền dữ liệu riêng, ảnh hưởng mức hỗ trợ.

### 13.1. Cơ sở dữ liệu

Những lựa chọn làm thay đổi tier:

- Single instance hay HA, read replica hoặc failover.
- Backup có hay không, tần suất, retention và vị trí.
- PITR có được hỗ trợ qua platform workflow hay chỉ qua provider.
- Restore vào instance mới hoặc overwrite; ai phê duyệt.
- Engine version, maintenance, upgrade và rollback.
- Storage growth, connection limit, read/write performance envelope.
- RPO/RTO, diễn tập restore và cách chứng minh.

**Backup enabled** không tự chứng minh restore thành công. Một gói production hứa khả năng phục hồi nên có restore drill và người chịu trách nhiệm, không chỉ bật một checkbox.

### 13.2. Cache

Nêu rõ:

- Dữ liệu cache **có thể mất hoặc bị evict** không?
- Cache có persistence hay replication tùy tier, và những tính chất đó giới hạn ở đâu?
- TTL, eviction, memory quota, hit/miss metric.
- Khi cache failover, ứng dụng có phải xử lý cache miss/fallback?
- Có được dùng cache làm session store hoặc lock không, theo điều kiện nào?

Không gọi cache “durable database” nếu offering chưa có bảo đảm tương ứng. Một cache để tăng tốc đọc khác với nơi giữ state quan trọng của đơn hàng.

### 13.3. Queue và event stream

Nêu rõ:

- Mô hình work queue, pub/sub hay stream/replay.
- Đơn vị ordering: toàn queue, group/partition hay không bảo đảm.
- Delivery semantics theo provider/tier, duplicate/retry.
- Ack/visibility timeout, DLQ và quyền replay.
- Retention, payload size, throughput, partition quota.
- Tính tương thích schema và ownership của producer/consumer.

**Exactly-once** là lời hứa dễ bị hiểu nhầm. Một provider có thể có cơ chế xử lý một lần trong một phạm vi kỹ thuật nhưng điều đó không tự bảo đảm side effect nghiệp vụ (gửi email, thanh toán) chỉ xảy ra đúng một lần. Consumer vẫn cần idempotency và thiết kế dữ liệu thích hợp.

### 13.4. Object storage

Nêu rõ:

- Private/public policy và scoped identity.
- Region, encryption và key management.
- Versioning, retention, lifecycle, delete protection/legal hold.
- Storage tier, request/retrieval và egress cost.
- Độ trễ, throughput, consistency theo provider.
- Quyền tạo presigned URL, giới hạn thời hạn và hành động.

**Gói Private Bucket** không tự hứa mọi file là an toàn. Nhóm ứng dụng vẫn phải kiểm tra file upload, authorization nghiệp vụ và nghĩa vụ xóa/giữ dữ liệu của họ.

## 14. Một ma trận so sánh bốn loại gói

Để người dùng ra quyết định, có thể cung cấp bảng so sánh ngắn ngay trong catalog.

| Chiều | Relational DB | Cache | Work Queue / Stream | Object Storage |
| --- | --- | --- | --- | --- |
| Kiểu dữ liệu | Record có schema, transaction | Key/value truy cập nhanh | Message/event bất đồng bộ | File/blob/object |
| Nhu cầu chính | Lưu state nghiệp vụ | Tăng tốc truy cập | Decoupling, background work, replay khi hỗ trợ | Lưu và truy cập object |
| Dữ liệu mất được không? | Thường không, theo durability tier | Thường phải thiết kế chấp nhận mất khi eviction | Tùy ack/retention/delivery contract | Theo durability, lifecycle và chính sách |
| Chất lượng cần xem | Backup, RPO/RTO, connection | Miss, eviction, memory, availability | Lag, DLQ, retry, ordering, retention | Access, retention, egress, lifecycle |
| Guardrail quan trọng | IAM, network, secret, backup | Network, credential, quota | Publish/consume ACL, retention, DLQ | Private access, encryption, scoped IAM |
| Trách nhiệm app | Schema/query/migration | Invalidation/fallback | Idempotent handler/schema | Nội dung file/quyền nghiệp vụ |
| Ví dụ out-of-scope | Critical production khi gói chỉ dev | Dữ liệu phải bền vững như sổ cái | Atomic side effect xuyên hệ thống không có pattern | Quan hệ SQL và multi-record transaction |

Không nên dùng bảng này như một lời khẳng định công nghệ nào luôn phù hợp với mọi ngữ cảnh. Mỗi provider/engine/tier có đặc tính riêng cần tài liệu chi tiết.

## 15. Đặc tả một gói dịch vụ có thể version hóa

Một mô tả gói nên đủ cấu trúc để dùng chung trên trang catalog, portal form, tài liệu và self-service API. Tuy nhiên, **không nên coi YAML là toàn bộ hợp đồng**: các trường vẫn phải được gắn với owner, rule, tài liệu, hoạt động thực tế và kiểm thử.

### 15.1. Ví dụ PostgreSQL Dev Standard

~~~yaml
# Lược đồ minh họa: không phải schema bắt buộc của một IDP cụ thể.
apiVersion: developer.example.org/v1
kind: PlatformServiceOffering
metadata:
  id: postgresql-dev-standard
  displayName: PostgreSQL Dev Standard
  version: "1.2"
  ownerTeam: platform-data
  lifecycleState: supported
spec:
  valueProposition: >
    Cap database PostgreSQL private cho ung dung dev/test,
    co identity, binding, status, metrics va vong doi ro rang.
  audience:
    - onboarded-application-teams
  intendedJobs:
    - develop-sql-backed-service
    - test-database-migrations
  scope:
    environments: [dev, test]
    regions: [approved-dev-region]
    workloads: [http-service, worker, batch]
    allowedDataClasses: [synthetic, approved-test-data]
    excluded:
      - production-critical
      - regulated-sensitive-data
      - cross-region-recovery
  capabilities:
    create: self-service
    bind: self-service
    getStatus: self-service
    resize: self-service-within-presets
    rotateCredentials: supported-with-procedure
    backup: per-tier-policy
    restore: assisted
    delete: self-service-with-confirmation
  parameters:
    engineVersion:
      allowed: ["supported-major-A", "supported-major-B"]
      default: "supported-major-B"
    sizePreset:
      allowed: [small, medium]
      default: small
    storageGb:
      min: 5
      max: 50
      default: 10
    expirationDays:
      min: 1
      max: 30
      default: 14
  guardrails:
    mandatory:
      - owner-must-exist
      - entitlement-for-environment
      - private-network-only
      - approved-data-class
      - least-privilege-identity
      - resource-quota
      - encryption-at-rest
      - audit
  readyContract:
    checks:
      - provider-available
      - application-identity-bound
      - network-access-validated
      - encrypted-connection-verified
      - catalog-instance-registered
    outputReferences:
      - instanceId
      - endpointReference
      - credentialReference
      - dashboardUrl
  reliability:
    provisioningObjectiveRef: slos/postgres-dev-provision
    backupPolicyRef: backup-policies/postgres-dev
    productionSloOffered: false
  support:
    channel: platform-data-help
    hours: business-hours
    incidentRoute: platform-incident-router
    operationsRunbook: https://docs.example.org/data/postgres-dev
  cost:
    billingModel: chargeback-by-owner-and-usage
    quotaPolicyRef: quota-policies/dev-database
  lifecycle:
    deprovision: supported
    defaultTtlDays: 14
    migrationGuide: https://docs.example.org/data/postgres-migration
~~~

Tên engine/version giả định ở đây thể hiện **định dạng và trách nhiệm**, không chỉ ra version PostgreSQL đang được tổ chức hỗ trợ. Trong triển khai thật, gói phải dùng danh sách version có bằng chứng về bảo trì, kiểm thử và EOL, không dùng chuỗi ví dụ.

### 15.2. Kiểm tra hợp đồng có thể áp dụng được hay không

Sau khi đọc YAML, hãy thử đặt câu hỏi:

- Có thể suy ra **ai đủ điều kiện** để nhấn Create không?
- Một ứng dụng production có bị chặn rõ trước khi gửi yêu cầu không?
- Nếu người dùng chọn 75 GB storage, lỗi có giải thích giới hạn 50 GB và đường thay thế không?
- Có biết **restore là assisted**, không phải API self-service không?
- Có cách nhận biết instance READY mà không dùng credential admin không?
- Khi TTL đến hạn, ai thông báo và ai cho phép xóa dữ liệu?
- Có biết cách hiển thị chi phí và liên hệ hỗ trợ không?
- Khi engine version bị loại khỏi danh sách, consumer hiện tại được xử lý thế nào?

Nếu không trả lời được, cần bổ sung contract hoặc tài liệu, không chỉ thêm metadata tùy hứng.

### 15.3. Một gói có thể được hiện thực bằng nhiều hệ thống

Hợp đồng sản phẩm không nhất thiết lộ thông tin nhà cung cấp. Ví dụ một gói database dev có thể dùng managed service hoặc operator khác nhau theo region, miễn:

- Cả hai đáp ứng scope và các guardrail đã công bố.
- Trạng thái READY được kiểm tra tương đương.
- Hành vi backup, restore, version và support không bị hứa vượt năng lực yếu hơn.
- Thay provider không làm đổi endpoint, quyền hoặc behavior một cách bất ngờ cho consumer.
- Có cơ chế migration, quan sát và khôi phục nếu không còn tương thích.

**Abstraction theo kết quả sử dụng** tốt hơn abstraction che hết khác biệt thật về consistency, durability, RPO/RTO hoặc IAM.

## 16. Thiết kế service catalog để người dùng chọn đúng gói

Service catalog là bề mặt giúp khám phá offering, so sánh và thao tác, không chỉ là trang danh sách icon.

### 16.1. Trang tóm tắt một gói

Một card trong catalog có thể hiển thị:

| Thông tin chính | Ví dụ |
| --- | --- |
| Tên và trạng thái | PostgreSQL Dev Standard — Supported |
| Mục đích | SQL database cho dev/test |
| Có thể sử dụng ở đâu | Dev/test, approved dev region |
| Dữ liệu phù hợp | Synthetic/test data được phép |
| Thời gian/cách cấp | Tạo qua self-service API; status bất đồng bộ |
| Backup/restore | Theo chính sách dev; restore có trợ giúp |
| Mức hỗ trợ | Giờ làm việc; incident route theo policy |
| Chi phí | Theo storage/compute/backup, gắn owner |
| Giới hạn nổi bật | Không phục vụ production critical |
| Hành động | Xem chi tiết, tạo instance, xem instance của tôi |

Không nên hiển thị nút **Create Production** trên một offering dev mà chỉ giải thích giới hạn ở bước cuối form. Người dùng cần biết sớm để tránh lập kế hoạch sai.

### 16.2. “So sánh gói” cần nhấn mạnh khác biệt có ý nghĩa

Ví dụ một bảng so sánh hai tier database:

| Câu hỏi | Dev Standard | Production Standard |
| --- | --- | --- |
| Được cấp tự động? | Có, khi đủ quyền và quota | Có điều kiện, theo chính sách |
| Data class | Synthetic/test data | Những loại production đã được đánh giá |
| HA | Không mặc định cam kết | Theo kiến trúc đã kiểm chứng |
| Backup | Chính sách dev, restore có thể assisted | Retention/PITR theo hợp đồng |
| On-call | Hỗ trợ trong giờ làm việc | Theo incident/support contract được công bố |
| Thời hạn | TTL khuyến nghị | Phù hợp lifecycle nghiệp vụ |
| Chi phí | Ưu tiên nhỏ và dễ dọn | Có thể cao hơn theo HA/backup |
| Lựa chọn đúng khi | Phát triển, kiểm thử | Có trách nhiệm production được phân định |

Nội dung trên là **ví dụ cấu trúc**. Đừng gắn nhãn Production Standard nếu chưa có đủ owner, hỗ trợ, khả năng restore và quan sát phù hợp.

### 16.3. Đường người dùng khi một yêu cầu không phù hợp

Nếu người dùng yêu cầu database production với cross-region recovery nhưng offering hiện chỉ hỗ trợ một region:

1. Hiển thị “Không thuộc phạm vi gói này” và lý do cụ thể.
2. Đưa link sang offering khác nếu có.
3. Nếu chưa có, chuyển tới **assisted request/product intake** với biểu mẫu theo vấn đề.
4. Yêu cầu người dùng mô tả RPO/RTO, dữ liệu, tỷ lệ sử dụng, tần suất và owner.
5. Gửi cho owner đánh giá, không tự gọi đó là policy violation.
6. Phản hồi quyết định và kỳ review; không hứa ngày phát hành khi chưa cam kết.

Nếu cấu hình thực sự vi phạm chính sách bắt buộc, thông báo phải khác: policy ID, điều kiện bị vi phạm, hướng khắc phục và đường ngoại lệ nếu được phép.

## 17. Tích hợp gói vào template, CLI và self-service API

Một gói dịch vụ có thể được người dùng gọi từ portal, CLI hoặc automation. Nên duy trì **một hợp đồng server-side** để các bề mặt không có mức quyền và hạn mức khác nhau.

### 17.1. Một luồng đơn giản

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Portal / CLI
    participant API as IDP API
    participant Policy as IAM / Policy / Quota
    participant Flow as Workflow + IaC
    participant Data as Managed Data Provider
    participant Catalog as Service Catalog
    Dev->>Portal: Chọn offering + preset
    Portal->>API: Gửi request + idempotency key
    API->>Policy: Kiểm tra scope, entitlement, quota
    alt Không hợp lệ
        Policy-->>API: DENY + reason
        API-->>Portal: Lỗi và remediation
    else Hợp lệ
        Policy-->>API: ALLOW
        API-->>Portal: 202 + requestId
        API->>Flow: Provision và binding
        Flow->>Data: Tạo resource theo offering
        Data-->>Flow: Resource state / reference
        Flow->>Flow: Kiểm tra binding + READY
        Flow->>Catalog: Ghi instance, owner, links
        Flow-->>API: READY hoặc FAILED
        API-->>Portal: Kết quả + refs + support
    end
~~~

**Không lấy phần tử trong catalog hoặc trạng thái workflow làm nguồn sự thật duy nhất của resource thực tế.** Cần có reference và khả năng reconcile với provider.

### 17.2. Hợp đồng trạng thái có ích cho người dùng

| Trạng thái | Ý nghĩa | Người dùng thấy gì |
| --- | --- | --- |
| PENDING | Request được nhận | Request ID, nơi theo dõi |
| VALIDATING | Quyền, policy, quota được đánh giá | Lỗi nếu không đủ điều kiện |
| PROVISIONING | Đang tạo tài nguyên | Bước và tiến trình có căn cứ |
| BINDING | Đang thiết lập quyền và kết nối | Identity/network/secret refs phù hợp |
| READY | Các điều kiện hoàn tất đạt | Instance ref và hướng sử dụng |
| FAILED | Một bước thất bại | Mã lỗi, bước, retry/cleanup |
| DEGRADED | Có resource nhưng dịch vụ suy giảm | Cảnh báo, runbook và hỗ trợ |
| UPDATING | Đang scale, rotate hoặc upgrade | Hành động đang chạy và rủi ro |
| DELETING | Đang thu hồi có kiểm soát | Tác động dữ liệu và tiến trình |
| DELETED | Đã thu hồi theo policy | Audit và retention metadata phù hợp |

Các provider có trạng thái riêng; IDP nên ánh xạ rõ nhưng không giả vờ các hệ thống có semantics giống hệt nhau.

### 17.3. Idempotency và lỗi một phần

Yêu cầu tạo database có thể timeout sau khi provider đã tạo thành công. Nếu client gửi lại, workflow phải:

- Kiểm tra idempotency key và payload/actor liên quan.
- Tra cứu request-resource mapping bền vững.
- Reconcile với provider trước khi quyết định tạo mới.
- Resume phần binding hoặc catalog chưa hoàn tất nếu an toàn.
- Không tự xóa database có dữ liệu vì một bước hậu cấp phát lỗi.
- Trả trạng thái FAILED/PARTIAL có resource refs và quy trình khắc phục được phép.

**Một click Create có thể tạo chi phí và state thật.** Đó là lý do contract retry, timeout, cleanup và audit phải được thiết kế trước khi phát hành.

### 17.4. Ví dụ lỗi có đường sửa

~~~json
{
  "requestId": "req-204",
  "state": "FAILED",
  "failedStep": "quota-validation",
  "error": {
    "code": "STORAGE_QUOTA_EXCEEDED",
    "policyReference": "quota-policies/dev-database",
    "message": "Storage yeu cau vuot quota con lai cua nhom",
    "remediation": "Chon preset nho hon hoac gui yeu cau tang quota",
    "retryable": false
  },
  "supportRoute": "platform-data-help"
}
~~~

Một lỗi quota không nên bị trả thành “500 Internal Server Error” khiến người dùng phải liên hệ kỹ sư vận hành để biết phải giảm preset. Ngược lại, lỗi provider hoặc trạng thái không thể xác minh không được hiển thị như lỗi người dùng chỉ để tỷ lệ backend success trông đẹp.

## 18. Guardrails và chính sách bảo vệ gắn với package

Gói tự phục vụ có thể cấp quyền vào dữ liệu, tài nguyên có chi phí và đường mạng. Guardrail không được chỉ tồn tại ở giao diện.

### 18.1. Ma trận rủi ro và kiểm soát

| Rủi ro | Kiểm soát | Điểm thực thi đáng tin |
| --- | --- | --- |
| Tạo resource cho team khác | Authn/Authz/owner verification | IDP API + provider IAM |
| Vượt quota/budget | Quota policy, approval, rate limit | API, IaC, provider và billing checks |
| Database/bucket lộ internet | Network profile/private access policy | Provider/network policy, admission |
| Secret bị lộ | Secret manager, workload identity, log redaction | Identity/secret service, CI/CD, runtime |
| Dữ liệu nhạy cảm vào vùng không phù hợp | Data class và allowed-region policy | API + provider placement |
| Resource vô chủ | Owner trong registry, labels, catalog references | API + reconcile/inventory |
| Backup/retention sai | Data-tier policy, retention và restore procedures | Provider, backup controller |
| Xóa dữ liệu ngoài ý muốn | Delete protection, confirmation và approval | API + provider lifecycle |
| Queue message không ai xử lý | DLQ/lag alerts, consumer ownership | Broker/monitoring |
| TTL hết nhưng tài nguyên vẫn tính phí | Expiry policy + reconcile/notification | Lifecycle controller + cost review |

### 18.2. Điều kiện bắt buộc và lựa chọn mặc định

**Điều kiện bắt buộc** có thể gồm private network, least privilege, encryption, owner hợp lệ, data class, quota và audit tùy policy.

**Mặc định khuyến nghị** có thể gồm size small, default region phù hợp, storage/TTL có thể thay, dashboard preset và retention trong khoảng hỗ trợ.

Nếu người dùng chọn medium trong quota, đó là override hợp lệ. Nếu yêu cầu tắt audit khi policy bắt buộc, đó là violation. Nếu muốn một region chưa được offering hỗ trợ nhưng không vi phạm tổ chức, đó có thể là out-of-scope chứ không phải security exception.

### 18.3. Mô hình ngoại lệ có thời hạn

Một trường hợp cần vượt giới hạn phải xác định:

- Policy hoặc quota bị tác động.
- Lý do nghiệp vụ/khả năng kỹ thuật.
- Team và workload có trách nhiệm.
- Môi trường, loại dữ liệu, region và tài nguyên liên quan.
- Thẩm quyền phê duyệt và đánh giá rủi ro.
- Biện pháp kiểm soát bù, thời hạn và quy trình rà soát.
- Audit và đường thu hồi khi hết hạn.

**Không phải policy nào cũng cho phép ngoại lệ.** Một gói “giúp người dùng tự phục vụ” không có nghĩa mọi ràng buộc đều có thể bỏ qua bằng ticket.

## 19. Capacity, quota, throughput và giới hạn hợp đồng

Giới hạn cần được trình bày theo **đơn vị người dùng hiểu** và theo nơi thực thi.

### 19.1. Bốn nhóm giới hạn khác nhau

1. **Input constraints:** tên, preset, engine version, region, retention, data class.
2. **Entitlement/quota:** team được tạo bao nhiêu instance, dung lượng hoặc message rate.
3. **Provider capacity:** có đủ tài nguyên thực tế để đáp ứng request trong kỳ không.
4. **Service performance envelope:** giới hạn latency/throughput hoặc mức chất lượng có bằng chứng đo.

Ví dụ:

- Gói cho phép tối đa 50 GB database là **giới hạn input/quota**.
- Provider có thể tạm không có capacity ở một vùng dù request trong quota.
- 50 GB storage không có nghĩa mọi query đạt 5 ms.
- Một gói queue cho phép nhiều message/giây không chứng minh consumer sẽ xử lý kịp nếu ứng dụng gọi API bên ngoài chậm.

### 19.2. Hard limit, soft limit và tăng mức hỗ trợ

| Loại | Hành vi | Trải nghiệm nên có |
| --- | --- | --- |
| **Hard limit** | Không vượt được do policy, provider hoặc phạm vi | Từ chối rõ và giải thích lựa chọn khác |
| **Soft limit / quota tăng được** | Có thể xin thêm khi được đánh giá | Hiện usage và mẫu yêu cầu tăng quota |
| **Recommended default** | Giá trị ban đầu có thể đổi | Cho phép chọn preset khác hợp lệ |
| **Capacity unavailable** | Provider hiện không cấp được dù request hợp lệ | Retry/backoff, trạng thái và đường hỗ trợ |
| **Unsupported size class** | Không có contract cho cấu hình này | Offering khác hoặc assisted review |

Không dùng thông báo “quota exceeded” khi thực tế là “provider unavailable”; chúng cần những hành động khác nhau.

### 19.3. Limits cần có nơi đo và nơi thực thi

Gói nên công bố:

- Quy tắc tính quota theo team hoặc billing account.
- Cửa sổ tính: tức thời, theo tháng, theo burst hay theo tài nguyên còn tồn.
- Đơn vị: GB, GiB, request/giây, số instance, partitions, connections.
- Khi chạm giới hạn: reject, throttle, scale, alert hay approval.
- Cách xem quota còn lại, cập nhật và độ trễ của phép đo.
- Đường chuyển tier và tác động chi phí.

Nếu hai nhóm dùng chung broker, policy cần đảm bảo một tenant không chiếm hết công suất của tenant khác ngoài ràng buộc đã công bố.

## 20. Giá và TCO phải phản ánh vòng đời gói

Dịch vụ phụ trợ có chi phí không chỉ khi tạo resource mà còn khi duy trì nó.

| Nhóm chi phí | Database | Cache | Queue/Stream | Object storage |
| --- | --- | --- | --- | --- |
| Compute/capacity | Engine instance, replica | Node/memory | Broker, partitions/throughput | Storage class/requests |
| Data storage | Storage, logs, backup | Persistence khi có | Message retention | Object bytes, old versions |
| Network | Cross-zone/region, egress | Network traffic | Message transfer | Download/egress |
| Reliability | HA, backup, DR | Replicas/failover | Redundancy/retention | Replication/version |
| Operations | Upgrade, tuning, restore | Eviction/tuning | Lag/DLQ, replay | Lifecycle/audit |
| IDP layer | API/workflow, IAM, catalog | Tương tự | Tương tự | Tương tự |

### 20.1. Định nghĩa cost envelope

Một offering có thể cho người dùng thấy:

- **Chi phí ước lượng hàng tháng** theo preset và giả định usage.
- **Chi phí biến đổi** có thể tăng theo request, dữ liệu, egress hoặc retained backups.
- **Chủ thể trả chi phí**: team, cost center hoặc ngân sách nền tảng.
- **Quota/alert** khi gần ngân sách.
- **Tác động của lifecycle**: tắt resource, delete, backup retention, TTL và migrate tier.

Không được khẳng định một mức giá cố định nếu provider tính usage động. Có thể dùng ranges, assumptions và liên kết nguồn cost đáng tin.

### 20.2. Ví dụ tính toán tránh nhầm lẫn

Giả định:

- Có 10 database dev, mỗi database tốn **12 đơn vị tiền/30 ngày** khi tồn tại đủ kỳ.
- Mỗi database thật sự chỉ cần dùng 10 ngày.
- Chi phí được giả định tuyến tính theo thời gian, không có phí tối thiểu hoặc backup còn tồn.

Nếu không cleanup:

\[
C_{\text{full}}=10\times12=120
\]

Nếu xóa sau 10 ngày:

\[
C_{\text{ttl}}=10\times12\times10/30=40
\]

Chênh lệch giả định là **80 đơn vị tiền**.

Ví dụ cho thấy giá trị của lifecycle. Nhưng chi phí thực tế có thể không tuyến tính, còn dữ liệu backup, network hoặc storage sau xóa; chỉ kết luận tiết kiệm thực khi đối chiếu dữ liệu billing tương ứng.

### 20.3. TCO của bản thân gói

Ngoài hóa đơn provider, nền tảng phải trả cho:

- Thiết kế contract, bảo mật, tích hợp IaC/API.
- Test và duy trì template/sdk.
- Alert, runbook, hỗ trợ, on-call, incident.
- Nâng version, rotate, backup/restore drill.
- Migration, deprecation và cleanup.
- Data governance, audit, lưu trữ telemetry.
- Quản lý các ngoại lệ.

Một gói chỉ có vài người dùng nhưng yêu cầu on-call production phức tạp có thể không phù hợp tự phục vụ tiêu chuẩn. Đường assisted hoặc hợp tác với nhóm chuyên trách có thể hợp lý hơn.

## 21. Ma trận trách nhiệm của một gói dịch vụ

“Mình dùng managed service” không trả lời ai chịu trách nhiệm khi ứng dụng không kết nối được, dữ liệu không thể restore hoặc message bị xử lý trùng.

| Hoạt động | Platform team | Application team | Data/SRE/Provider |
| --- | --- | --- | --- |
| Package contract và docs | Định nghĩa scope, API, support, version | Góp phản hồi JTBD | Review rủi ro/vận hành |
| Provision và binding | Workflow, guardrail, trạng thái, IAM mapping | Chọn cấu hình hợp lệ, owner | Backend provisioning/provider |
| Database schema/query | Hướng dẫn, SDK/template nếu cam kết | Thiết kế schema, migration, query và dữ liệu | DBA hỗ trợ theo hợp đồng |
| Cache invalidation | Preset, monitor, engine availability | TTL nghiệp vụ, fallback, key strategy | Cache engine/infra health |
| Queue consumer | Queue ACL, DLQ/metrics, retry preset | Idempotency, ack, handler và side effect | Broker health/capacity |
| Object content | Bucket policy, encryption/lifecycle controls | Nội dung, file validation, quyền business | Durability/provider operations |
| Backup và restore | Công bố tier, workflow, audit | Chọn mức phù hợp, xác minh dữ liệu khôi phục | Thực hiện/điều hành restore theo ownership |
| Credential rotate | Binding, secret reference, chính sách | Client reconnect và rollout phù hợp | IAM/secret provider |
| Incident | Triage phần IDP và truyền thông | Triage app và cung cấp correlation IDs | Provider/service restoration |
| Cost | Quota, tags, usage visibility, chính sách | Sizing, usage, xóa instance không cần | Billing và kiểm soát hạ tầng |
| Delete/retire | Workflow và bảo vệ xóa | Phê duyệt vòng đời dữ liệu/ngắt consumer | Provider deprovision/retention |

Mỗi tổ chức cần tinh chỉnh ma trận theo mô hình hỗ trợ. Một database có thể do đội dữ liệu trung tâm sở hữu, còn Platform Engineering chỉ đóng vai trò cung cấp đường self-service. **Hợp đồng với developer phải chỉ đúng tuyến hỗ trợ**, không che giấu ranh giới nội bộ.

### 21.1. Ranh giới app–platform trong một sự cố

Giả sử database đang healthy ở provider nhưng ứng dụng lỗi:

- **Lỗi role/binding do workflow tạo sai:** trách nhiệm của nền tảng hoặc chủ thể quản lý identity.
- **Query quá chậm vì N+1 hoặc index thiếu:** chủ yếu thuộc nhóm ứng dụng/DBA theo hợp đồng.
- **Provider zone có sự cố:** nhóm chịu trách nhiệm tài nguyên phối hợp với nhà cung cấp, cập nhật status.
- **Backup không khôi phục theo mức đã cam kết:** incident của gói cần owner rõ; không chỉ nói “cloud provider có backup”.
- **Application schema migration thất bại:** trách nhiệm ứng dụng hoặc shared workflow nếu nền tảng đã nhận hỗ trợ migration.

Người dùng không cần nhớ cấu trúc tổ chức. Có thể có **một support entrypoint**, rồi nội bộ định tuyến theo ma trận trách nhiệm.

## 22. Tiêu chí chuyển từ preview sang supported

Một gói không trở thành supported chỉ vì đã chạy thành công một lần.

### 22.1. Operational readiness checklist

| Trụ cột | Kiểm tra trước khi phát hành |
| --- | --- |
| **Product fit** | JTBD, cohort, exclusions, offering card rõ |
| **Technical contract** | Input/output, READY, API version, idempotency, errors |
| **Security** | IAM, secret, network, encryption, audit, policy tested |
| **Reliability** | Workflow retry/reconcile, timeout, stuck-state alerts |
| **Lifecycle** | Create, bind, update, deprovision được kiểm thử theo scope |
| **Data safety** | Backup/retention/restore theo tier có bằng chứng |
| **Observability** | Metrics, traces/logs cần thiết, correlation ID |
| **Support** | Owner, kênh, giờ, incident, escalation, runbook |
| **Capacity/FinOps** | Quota, usage, cost allocation, limits và cleanup |
| **Documentation** | Tài liệu chọn gói, hướng sử dụng, lỗi, giới hạn |
| **Compatibility** | Engine/client/template version, EOL và migration |
| **Pilot** | Người dùng thật hoàn tất job, guardrails ổn |
| **Decision** | Chủ thể có thẩm quyền chấp thuận trạng thái supported |

### 22.2. Các phép kiểm chứng theo gói

**Database:** Có thể tạo và kết nối bằng identity ứng dụng, gián đoạn provider được quan sát, restore drill đạt trong phạm vi cam kết, không lộ credential.

**Cache:** Thử memory pressure/eviction/failover nếu gói hứa hỗ trợ, quan sát hit/miss, client có hướng fallback khi cache mất.

**Queue/stream:** Thử duplicate delivery, consumer restart, retry/DLQ, lag và retention; phân biệt tính chất của provider với side effect nghiệp vụ.

**Object storage:** Thử quyền truy cập sai bị từ chối, private access policy, lifecycle rule, version/retention khi áp dụng và cách thu hồi binding.

**Mọi gói:** Thử quota exceeded, idempotent retry, provider timeout sau khi resource đã tạo, lỗi binding, owner bị thu hồi quyền, delete có dữ liệu và trường hợp thiếu telemetry. Không nhất thiết hỗ trợ mọi failure mode, nhưng những trường hợp đã cam kết phải có hành vi và support route rõ.

### 22.3. Đừng nhầm pilot đạt với production readiness

Một pilot PostgreSQL dev/test đạt tỷ lệ completion cao chưa chứng minh gói phù hợp production. Cần đánh giá thêm dữ liệu thực, RPO/RTO, HA, incident response, on-call, maintenance, backup restore và chi phí.

Có thể nâng trạng thái **Dev Standard** thành supported trong scope đã kiểm chứng mà không mở Production Standard. Đây là cách cung cấp giá trị sớm mà vẫn minh bạch.

## 23. Quản lý phiên bản và thay đổi package contract

Một gói sẽ thay đổi khi provider nâng cấp engine, chính sách bảo mật đổi, template được cải tiến hoặc mở rộng môi trường. Nếu không có versioning, người dùng khó biết vì sao cùng request tạo ra kết quả khác nhau.

### 23.1. Bốn lớp version quan trọng

| Lớp | Ví dụ | Tác động |
| --- | --- | --- |
| Offering contract | PostgreSQL Dev Standard v1 → v2 | Scope, khả năng, đầu vào/đầu ra, support |
| IaC/operator/provider adapter | Module backend nâng version | Cách hiện thực, trạng thái, reconciliation |
| Engine/client | DB engine version, driver/SDK | Tính tương thích ứng dụng |
| Policy/default | Quota mới, encryption control, preset khác | Quyền và cấu hình của request |

**Không phải mọi thay đổi provider đều cần đổi offering version**, nhưng mọi thay đổi làm khác hành vi cam kết có thể cần version, migration hoặc thông báo phù hợp.

### 23.2. Tương thích khi nâng gói

Kiểm tra:

- API có thay đổi breaking với automation cũ không?
- Field cũ có bị loại bỏ hoặc đổi ý nghĩa không?
- Instance hiện có được nâng tự động hay chỉ instance tạo mới?
- Điều kiện READY có đổi không?
- Mặc định mới có áp lên instance cũ không?
- Backup/restore, retention hoặc IAM thay đổi có ảnh hưởng dữ liệu không?
- Có thể rollback/migrate an toàn không?
- Chủ sở hữu consumer đã được thông báo và có kênh hỗ trợ chưa?

Không nên coi việc đổi default là bắt buộc tất cả instance cũ phải theo ngay. Ngược lại, khi mandatory policy đổi và có hiệu lực với fleet hiện có, cần kế hoạch đánh giá tuân thủ và chuyển đổi có mốc cụ thể.

### 23.3. Deprecation theo vòng đời

Một lộ trình có trách nhiệm:

1. Xác định gói/version sẽ hết hỗ trợ và lý do.
2. Đếm instance và consumer đang phụ thuộc, xác minh owner.
3. Công bố phạm vi ảnh hưởng và bản thay thế.
4. Cung cấp migration path, checklist dữ liệu, kiểm tra kết nối.
5. Đặt thời gian/điều kiện ngừng tạo mới và thời hạn hỗ trợ có thẩm quyền.
6. Theo dõi tiến độ chuyển và xử lý trường hợp khó.
7. Thực hiện deprovision/resource retirement theo retention và audit.
8. Cập nhật catalog để gói retired không còn bị quảng bá như offering mới.

**Retire package không đồng nghĩa xóa ngay dữ liệu của mọi instance.** Lifecycle dữ liệu và quyền của owner phải được xử lý riêng.

## 24. Đo liệu gói dịch vụ có thật sự tạo giá trị

Một gói có thể được phát hành nhưng không tạo giá trị nếu ít nhóm đủ điều kiện biết đến, workflow thường lỗi hoặc ứng dụng phải nhờ support mới kết nối được. Cần đo cả **phạm vi được phục vụ**, **mức sử dụng**, **kết quả cuối hành trình**, **chất lượng vận hành** và **chi phí**.

### 24.1. Funnel theo từng offering

Đối với một gói, định nghĩa:

- **Demand:** số công việc thực sự cần một loại dịch vụ, đã loại duplicate/retry.
- **Eligible:** số công việc nằm trong phạm vi và điều kiện gói.
- **Adopted:** số công việc đủ điều kiện chọn self-service IDP.
- **Ready:** số request tạo resource/binding đạt điều kiện cuối.
- **Self-served:** số công việc hoàn tất mà không cần platform team thao tác thay.
- **Out of scope:** nhu cầu chưa có offering hỗ trợ, không tự động là vi phạm policy.
- **Denied:** nhu cầu bị từ chối vì vi phạm điều kiện bắt buộc.
- **Failed:** workflow hoặc provider không hoàn tất dù request đã được chấp nhận.

Giả sử một tháng có 140 nhu cầu cấp database dev/test và cache chuẩn (đã loại trùng retry):

- 100 nhu cầu nằm trong phạm vi offering hiện có.
- 80 trong 100 chọn self-service.
- 68 trong 80 đạt READY và binding được kiểm chứng, không cần can thiệp.

| Chỉ số | Công thức | Kết quả |
| --- | --- | ---: |
| **Coverage** | 100 / 140 | **71,4%** |
| **Adoption in scope** | 80 / 100 | **80%** |
| **Success trong số bắt đầu qua IDP** | 68 / 80 | **85%** |
| **Self-service completion trong scope** | 68 / 100 | **68%** |
| **Tỷ trọng toàn bộ nhu cầu được tự phục vụ** | 68 / 140 | **48,6%** |

Một báo cáo chỉ ghi “85% thành công” có thể che 40 yêu cầu ngoài scope và 20 yêu cầu chưa chọn IDP. Báo 48,6% mà không phân tích scope có thể che cải thiện quan trọng trong offering hiện có. Cần trình bày các mẫu số cùng nhau.

### 24.2. Metric contract cho một offering

| Trường | Ví dụ |
| --- | --- |
| Metric name | postgresql-dev-verified-ready-rate |
| Population | Yêu cầu đủ điều kiện tạo PostgreSQL Dev Standard |
| Numerator | Request đã đạt READY và probe/binding đạt |
| Denominator | Request hợp lệ đã tiếp nhận, khử trùng theo job |
| Measurement window | 28 ngày, xác định thời điểm bắt đầu/kết thúc |
| Segments | Team, size preset, environment, version, region |
| Sources | API event, workflow state, provider reconcile, support intervention |
| Quality checks | Missing IDs, mất event, duplicate retry, provider lag |
| Owner | Platform Data capability owner |
| Decision | Cải thiện provisioning hay mở rộng gói |

Một chỉ số API availability không thay thế verified-ready-rate. Cũng không thể gọi mỗi request trả 202 là một hành trình self-service hoàn tất.

### 24.3. Bộ scorecard cân bằng

| Góc nhìn | Chỉ số | Dấu hiệu cần hành động |
| --- | --- | --- |
| **Developer** | p75 request-to-READY, kể cả binding | Delay ở bước nào? |
| **Developer** | Tỷ lệ self-service completion | Có phải nhờ người khác không? |
| **Developer** | Số lần retry và ticket/100 hành trình | Thông báo lỗi có giúp tự sửa không? |
| **Product** | Coverage, adoption và out-of-scope requests | Gói nào còn thiếu hoặc khó tìm? |
| **Reliability** | Workflow stuck, provider failures, restore drill | Hợp đồng có đạt không? |
| **Security** | Policy denial đúng/sai, bypass, secret incidents | Guardrail đủ mạnh nhưng không gây lỗi giả? |
| **Governance** | Resource thiếu owner, TTL quá hạn | Vòng đời có đáng tin không? |
| **FinOps** | Chi phí/tài nguyên, unused resource, TCO per successful job | Self-service có làm tăng hóa đơn? |
| **Operations** | On-call toil, escalation, incident severity | Đội hỗ trợ có đủ năng lực khi mở rộng? |

Tách scorecard theo offering/tier: một đối tượng cache dev có thể không cần RPO như database production; việc gộp chúng thành một SLO “shared services healthy” không giúp xác định rủi ro.

### 24.4. Phản hồi định tính bổ sung telemetry

Phỏng vấn developer sau một hành trình:

- Họ có phân biệt được dev và production tier không?
- Có hiểu vì sao một gói không hỗ trợ dữ liệu nhạy cảm không?
- Họ có thể tự xem quota và dự đoán chi phí không?
- Khi workflow lỗi, họ biết request ID và cách xử lý không?
- Họ có biết ai phụ trách backup/restore hoặc DLQ không?
- Khi định xóa resource, họ hiểu tác động tới dữ liệu không?

Những câu hỏi này kiểm tra **chất lượng lời hứa sản phẩm**, không chỉ chất lượng API.

## 25. Tình huống xuyên suốt: định nghĩa bốn gói cho một IDP

**Bối cảnh giả định:** Công ty Bình Hải có 20 nhóm ứng dụng, trong đó nhiều nhóm làm HTTP service stateless. Tổ chức đã dùng Git, CI/CD, IaC, SSO, secret manager, managed PostgreSQL, cache, queue và object storage. Developer phải gửi ticket để nhận tài nguyên, đôi khi không biết ai đảm nhiệm backup hoặc cleanup.

Nhóm Platform Engineering muốn đưa các năng lực đó vào IDP với golden path “tạo ứng dụng, cấp resource, deploy và vận hành”. Thay vì phơi toàn bộ menu của cloud provider, họ định nghĩa bốn gói dựa theo nhu cầu phổ biến.

### 25.1. Phạm vi giai đoạn đầu

| Gói | Năng lực chính | Mức hỗ trợ ban đầu | Giới hạn rõ |
| --- | --- | --- | --- |
| **PostgreSQL Dev Standard** | SQL transaction, private DB, app binding, status | Supported trong dev/test sau pilot | Không production, không sensitive data, storage/size trong quota |
| **Cache Dev Small** | Key/value cache private, TTL/preset, metrics | Supported trong dev/test | Dữ liệu có thể tái tạo, không hứa durability như database |
| **Work Queue Dev Standard** | Async jobs, publish/consume rights, retry/DLQ | Supported trong dev/test | Payload, retention và throughput trong hạn mức |
| **Private Object Bucket Dev** | Lưu file thử nghiệm, private IAM, lifecycle | Supported trong dev/test | Region/data class/retention và quota theo policy |

Từng gói có form, status, owner và support route. Đối với production, nhóm ghi rõ **cần đánh giá và offering riêng**, không ẩn nút rồi dùng ngầm tier dev.

### 25.2. Lựa chọn cho ứng dụng đặt hàng

Nhóm ứng dụng muốn xây **order-api**:

- Lưu order: PostgreSQL Dev Standard vì cần transaction và schema.
- Tăng tốc xem sản phẩm: Cache Dev Small vì kết quả có thể tái tạo; app phải xử lý miss/invalidation.
- Gửi email: Work Queue Dev Standard, app phải có consumer idempotent để chống xử lý trùng.
- Lưu invoice PDF giả: Private Object Bucket Dev, với scoped identity và lifecycle.

Có thể không cần cache ở phiên bản đầu nếu chưa có dữ liệu đo cho thấy cần. **Gói có sẵn không tạo nghĩa vụ phải sử dụng.** Một API tốt gợi ý dependency theo job nhưng tránh tạo tài nguyên không cần thiết.

### 25.3. Gói cần mô tả dependency nào là bắt buộc

| Dependency | Cần cho tính năng nào? | Nếu không READY |
| --- | --- | --- |
| PostgreSQL | Ghi và đọc đơn hàng | Không thể công bố toàn dịch vụ READY |
| Work Queue | Gửi email nền theo yêu cầu hiện tại | Có thể ứng dụng vẫn chạy HTTP nhưng thiếu chức năng; báo PARTIAL nếu hợp đồng có hỗ trợ |
| Object Storage | Tài liệu/hóa đơn thử nghiệm | Những chức năng file chưa dùng được |
| Cache | Tối ưu độ trễ đọc | Có thể fallback sang database nếu app được thiết kế phù hợp |

Nếu người dùng tạo một service bundle với ba resource bắt buộc, IDP phải thống nhất khi nào **bundle READY** và khi nào **PARTIAL/FAILED**. Không được trả “All resources created successfully” nếu queue binding chưa có quyền consume.

### 25.4. Một lỗi thật được mô phỏng

Workflow tạo PostgreSQL và bucket thành công, nhưng queue provider timeout sau khi nhận request. Trong lúc đó secret binding của database cũng chưa xác minh được.

Hành vi tốt:

1. Trả request ID và trạng thái chưa hoàn tất.
2. Ghi resource refs đã tạo, tránh cấp trùng khi retry.
3. Reconcile queue theo idempotency key trước khi tạo mới.
4. Kiểm tra identity/network binding cho database.
5. Đánh dấu từng dependency READY/FAILED/PENDING.
6. Không tự xóa database nếu ứng dụng đã ghi dữ liệu vào.
7. Có retry hoặc cleanup có kiểm soát và support owner.
8. Chỉ đánh dấu golden path READY khi điều kiện hoàn tất thực sự đạt.

Nếu ba ngày sau bucket dev vẫn tồn tại dù app đã retired, lifecycle phải thông báo và cleanup theo TTL/data policy. Một gói tốt vừa giúp tạo nhanh vừa giúp **thu hồi an toàn**.

### 25.5. Đánh giá kết quả trước khi mở rộng

Sau pilot, giả sử 30 hành trình cấp resource độc lập đủ điều kiện:

- 24 hoàn tất self-service tới READY.
- 3 thất bại vì network/identity config.
- 2 thất bại vì quota mà form không hiển thị thông tin kịp.
- 1 bị stuck khi provider timeout.
- Có 4 cache dev quá TTL chưa được cleanup.

Tỷ lệ completion trong cohort pilot là:

\[
24/30=80\%
\]

Đây là kết quả khả quan nhưng **chưa đủ để mở production**. Nhóm cần ưu tiên sửa binding, quota feedback, stuck-state recovery và cleanup, rồi kiểm thử backup/restore, HA/on-call và policy dữ liệu trước khi định nghĩa production tier.

### 25.6. Công bố kết luận trung thực

Một báo cáo có thể nói:

> “Bốn gói dev/test đã được thử với các nhóm đủ điều kiện. Tỷ lệ hoàn tất self-service trong cohort đạt 80%. Các lỗi tập trung ở binding, quota và provider timeout; cơ chế cleanup còn cần cải thiện. Nhóm sẽ sửa các điểm này và tiếp tục đo trước khi mở rộng. Chưa có cam kết production.”

Người dùng nhận được **bằng chứng, giới hạn và quyết định kế tiếp**, không phải tuyên bố chung “nền tảng đã hỗ trợ mọi dịch vụ dữ liệu”.

## 26. Quy trình cải tiến gói dựa trên phản hồi

Một service package là sản phẩm có vòng đời; cách định nghĩa ban đầu hiếm khi hoàn hảo.

~~~mermaid
flowchart LR
    A["Feedback / telemetry / support"] --> B["Xác minh JTBD và điểm nghẽn"]
    B --> C["Giả thuyết về gói / tier / default"]
    C --> D["Pilot thay đổi có giới hạn"]
    D --> E["Đo completion, cost và guardrail"]
    E --> F["Quyết định giữ, sửa, mở rộng, dừng"]
    F --> G["Version offering + docs + notify"]
    G --> A
~~~

### 26.1. Câu hỏi quyết định khi nhu cầu tăng

Giả sử nhiều nhóm yêu cầu gói cache lớn hơn:

- Đó là thay đổi preset trong quota hay nhu cầu tier hỗ trợ mới?
- Tính sẵn sàng và failover có cần khác không?
- Chi phí shared/dedicated và tác động tenant khác là gì?
- Có thể scale existing instance an toàn không?
- Có cần monitoring/alert bổ sung?
- Số nhóm hưởng lợi, tần suất và mức tự phục vụ hiện tại ra sao?
- Có thể thử ở dev/test trước khi cam kết production không?

Đôi khi chỉ cần thêm preset medium; không phải mọi yêu cầu tăng capacity đều đòi tạo gói “Cache Enterprise” riêng.

### 26.2. Khi nào nên dừng hoặc gộp gói?

Có thể xem xét deprecate/gộp nếu:

- Gói ít nhu cầu và chi phí bảo trì cao.
- Provider/engine EOL hoặc không đáp ứng policy.
- Nhiều gói có cùng contract và người dùng thường chọn nhầm.
- Nhu cầu đã được một offering khác đáp ứng tốt hơn.
- SLO hoặc support không còn khả thi với ngân sách/đội vận hành.

Dừng cung cấp phải có migration và xử lý dữ liệu/các consumer, không chỉ xóa khỏi catalog. **Tỷ lệ sử dụng thấp không phải lý do duy nhất**: một gói ít dùng vẫn có thể phục vụ nghĩa vụ quan trọng hoặc sự cố hiếm nhưng mức tác động lớn.

## 27. Các sai lầm thường gặp khi đóng gói dịch vụ phụ trợ

| Anti-pattern | Tác hại | Cách sửa |
| --- | --- | --- |
| Đặt tên gói bằng tên vendor nhưng không nêu kết quả | Người dùng phải đoán khả năng | Mô tả JTBD, outcome và scope |
| Gọi mọi tài nguyên là “production ready” | Lời hứa vận hành sai | Tier, SLO, runbook và readiness gate |
| Chỉ hỗ trợ Create | Resource tồn tại nhưng không được vận hành/thu hồi | Day-2 operations và lifecycle contract |
| Gọi HTTP 202 là thành công | App có thể chưa kết nối được | READY có probe/binding |
| Phơi mọi tham số provider lên form | Developer phải làm việc của infra team | Preset theo job và lựa chọn có ý nghĩa |
| Coi mọi default là bắt buộc | Người dùng bị chặn vô lý | Tách recommended và mandatory |
| Cho quyền admin chung trong service binding | Vượt quyền dữ liệu giữa các nhóm | Workload identity và scoped permissions |
| Không có owner trong catalog | Không ai nhận alert và hóa đơn | Owner được xác minh khi cấp và cập nhật |
| Gói dev dùng cho production vì cùng engine | Thiếu backup, on-call, policy | Scope và tier tách biệt |
| Chỉ công bố quota, không nói performance | Người dùng hiểu hạn mức là bảo đảm tốc độ | Tách hard limit, capacity, envelope |
| Tuyên bố có backup nhưng không thử restore | Không thể tin vào khả năng phục hồi | Restore drill và RPO/RTO khi cam kết |
| Hứa queue exactly-once cho mọi business side effect | Dữ liệu bị xử lý trùng | Message contract, idempotent consumer |
| Không nêu giới hạn retention/DLQ | Message tồn lâu, cost tăng | Retention, DLQ owner và replay runbook |
| Bucket public theo mặc định | Rò rỉ dữ liệu | Private access, encryption, policy |
| Retry tạo resource mới sau timeout | Instance trùng, chi phí và drift | Idempotency, reconciliation |
| Tự xóa resource stateful khi một bước fail | Mất dữ liệu | Partial status, compensation có quyền |
| Hứa SLO provider thành SLO ứng dụng | Tranh cãi ranh giới trách nhiệm | Phân lớp provider/IDP/app |
| Một package cho mọi environment/dữ liệu | Không kiểm soát được rủi ro | Scope theo environment, data class |
| Không tính support và migration trong TCO | Giá thấp giả | TCO nhiều kỳ theo vòng đời |
| Không version offering/API | Break consumer tự động | Contract version, changelog, migration |
| Coi số instance tạo là thành công sản phẩm | Bỏ qua giá trị và chi phí | Coverage/adoption/verified READY/guardrails |

## 28. Bài tập: tự định nghĩa gói trước khi viết automation

**Bối cảnh giả định:** Một tổ chức có managed PostgreSQL, cache, queue và object storage đang vận hành trong cloud; có IAM, secret manager, service catalog, IaC và CI/CD. Các nhóm ứng dụng muốn self-service nhưng đội platform chỉ đủ nguồn lực hỗ trợ hai gói dev/test đầu tiên. Production database cần DBA/SRE tham gia, trong khi nhiều nhóm muốn mở thêm vùng lưu trữ.

Trong một tháng, có 160 nhu cầu cấp dịch vụ phụ trợ sau khi loại trùng retry. Có 112 nhu cầu thuộc scope hai offering đang thử. Trong 112 nhu cầu này, 84 chọn self-service; 70 đạt READY không cần platform thao tác thay. Có 6 request gặp vấn đề quota, 5 request lỗi binding, 3 request timeout; các con số này là phân loại 14 request chưa hoàn tất trong số 84 đã chọn. Ngoài ra, có 9 instance dev quá TTL và 2 yêu cầu production database cần khôi phục liên vùng.

### Đề bài

1. Chọn hai offering dev/test nên đưa vào pilot **dựa trên bằng chứng cần thu**, không chỉ dựa trên việc API provider dễ gọi. Nêu vì sao.
2. Viết một **package card** cho PostgreSQL Dev Standard hoặc Private Object Bucket Dev: capability, audience, scope, actions, presets, guardrail, READY, support, lifecycle, cost.
3. Phân biệt **tier** với **size preset** và **service instance** bằng ví dụ cụ thể.
4. Thiết kế một gói cache có TTL và size hợp lý nhưng làm rõ điều gì **không** được bảo đảm về durability.
5. Thiết kế work queue có retry, DLQ, retention và phân quyền publisher/consumer; ai chịu trách nhiệm consumer idempotency?
6. Xây bảng quyết định cho: override preset hợp lệ, vượt quota, yêu cầu data class ngoài scope, provider capacity unavailable và thiếu owner.
7. Thiết kế API bất đồng bộ có requestId, idempotency, READY, FAILED và error remediation. Nêu cách xử lý provider timeout khi resource có thể đã tồn tại.
8. Lập ma trận trách nhiệm cho app, platform và provider; nêu ai quản lý database schema, backup/restore, IAM, cost, incident và dữ liệu object.
9. Tính **coverage**, **adoption trong scope**, **success trong số IDP starts**, **self-service completion trong scope** và **overall self-served demand**.
10. Nêu năm điều kiện trước khi nâng một gói lên supported và năm điều kiện thêm trước khi mở production.
11. Viết một phản hồi với hai nhu cầu database khôi phục liên vùng: chúng là vi phạm policy hay ngoài scope, và đường xử lý nào thích hợp?
12. Đưa ra một quyết định sau pilot khi tỷ lệ hoàn tất tốt nhưng TTL cleanup chưa đáng tin.

### 28.1. Gợi ý tính toán

\[
\text{Coverage}=112/160=70\%
\]

\[
\text{Adoption trong scope}=84/112=75\%
\]

\[
\text{Success trên số đã chọn IDP}=70/84\approx83{,}3\%
\]

\[
\text{Self-service completion trong scope}=70/112=62{,}5\%
\]

\[
\text{Overall self-served demand}=70/160=43{,}75\%
\]

**Diễn giải:** 83,3% success không có nghĩa hơn 80% mọi nhu cầu trong tổ chức được tự phục vụ. Còn 48 nhu cầu ngoài phạm vi, 28 nhu cầu đủ điều kiện không chọn IDP và 14 hành trình chưa hoàn tất.

### 28.2. Gợi ý cấu trúc lời giải

**Chọn gói:** Nếu ticket và dữ liệu cho thấy nhiều nhóm cần PostgreSQL dev và private bucket, hai gói đó có thể là ứng viên tốt. Nếu queue xuất hiện nhiều hơn, hãy thay lựa chọn theo bằng chứng. Cần xét tần suất, thời gian tiết kiệm, chi phí hỗ trợ, độ rủi ro và mức sẵn có của provider.

**Package card:** PostgreSQL Dev Standard có owner, version, dev/test scope, data class phù hợp, engine/version được duyệt, size trong quota, tạo và bind, dashboard, status, backup theo tier, delete/TTL, hỗ trợ và các exclusions rõ. Không hứa RPO/RTO production khi chưa kiểm chứng.

**Quyết định:** Override medium trong quota được chấp nhận; vượt quota là policy/quota denial hoặc đường xin tăng; data class ngoài scope cần offering khác hoặc review; provider hết capacity là lỗi provisioning cần retry/escalation; owner thiếu phải sửa ownership trước.

**Provider timeout:** Dùng idempotency key và tra cứu trạng thái thực tế trước khi retry; nếu instance tồn tại, tiếp tục binding/reconciliation. Không tạo instance trùng hoặc xóa dữ liệu stateful không kiểm soát.

**Pilot:** Có thể giữ API và template đã tạo giá trị, nhưng ưu tiên fix stuck-state, binding và TTL cleanup trước mở rộng. Với database production khôi phục liên vùng, cần phân tích data class, RPO/RTO, DR tests, backup, cost và khả năng on-call; khi gói chỉ dev/test, nhu cầu này là **ngoài scope**, chưa đủ căn cứ gọi là vi phạm policy.

## 29. Checklist trước khi công bố gói dịch vụ

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Có JTBD và kết quả dùng được? | Nhu cầu rõ, READY kiểm chứng được |
| Phân biệt capability/offering/tier/instance? | Metadata và catalog không nhập nhằng |
| Mỗi gói có owner và version? | ID, version và người chịu trách nhiệm |
| Scope có audience và environment? | Eligibility có thể kiểm tra |
| Có data class, region và network rõ? | Không dùng sai cho dữ liệu nhạy cảm |
| Có exclusions? | Out-of-scope được hiển thị từ đầu |
| Có preset và quota? | Đơn vị, giới hạn và cách xin tăng |
| Mandatory tách khỏi default? | Override hợp lệ không cần ngoại lệ |
| Có action contract? | Create, bind, status, update, delete, restore nếu hỗ trợ |
| READY được kiểm tra ở cấp app binding? | Không chỉ provider available |
| Có idempotency, retry, reconciliation? | Không tạo resource trùng, stuck có xử lý |
| Có lỗi giải thích được? | Code, bước, remediation và support route |
| Không lộ secret? | Identity/ref và quyền tối thiểu |
| Có backup/restore theo đúng tier? | Thử restore nếu hứa phục hồi |
| Message semantics chính xác? | Retry, duplicate, DLQ, ordering rõ |
| Object lifecycle và privacy được bảo vệ? | Private, encryption, retention, approval |
| Có SLI/SLO và support contract phù hợp? | Scope, mẫu số, giờ, owner và on-call nếu có |
| Ranh giới platform/app/provider rõ? | Ma trận trách nhiệm và escalation |
| Có cost model đủ vòng đời? | Usage, backup, egress, support, TTL và TCO |
| Có telemetry theo offering/cohort? | Coverage, adoption, completion, reliability |
| Có guardrail đi cùng outcome? | IAM, owner, quota, incidents, orphan cost |
| Có thử failure và partial state? | Timeout sau create, binding fail, delete có dữ liệu |
| Có lifecycle và versioning? | Upgrade, migration, deprecation, retirement |
| Có tài liệu lựa chọn cho developer mới? | So sánh gói, những việc gói không làm |
| Pilot đã được nghiệm thu? | Người thật đạt kết quả, rủi ro trong giới hạn |

## 30. Ghi nhớ

- **Gói dịch vụ** là lời hứa có thể kiểm chứng về **năng lực, mức hỗ trợ và giới hạn**, không chỉ là tên một công nghệ hoặc một lệnh cấp phát.
- Phân biệt **capability → offering → tier/preset → instance → provider** để thiết kế catalog vừa dễ hiểu vừa vận hành được.
- Bắt đầu từ **JTBD của nhóm ứng dụng**, mô tả kết quả sử dụng được và các điều kiện READY thực, không coi HTTP 202 hay trạng thái provider available là thành công.
- Mỗi offering cần phạm vi rõ theo **người dùng, environment, workload, data class, region, quyền, quota, retention và lifecycle**. Nói rõ điều chưa hỗ trợ.
- Tách **mandatory guardrails** khỏi **recommended defaults**. Cho phép thay đổi cấu hình hợp lệ nhưng kiểm soát chính sách ở ranh giới đáng tin.
- **Supported** là một cam kết vận hành có owner, kênh hỗ trợ, telemetry, runbook và quy trình xử lý sự cố; khác với preview, experimental hoặc một mục trên roadmap.
- Phân biệt **SLI, SLO, SLA, thời gian phản hồi hỗ trợ và RPO/RTO**; không sao chép SLO của cloud provider thành cam kết end-to-end cho ứng dụng.
- Database, cache, queue/stream và object storage có ngữ nghĩa dữ liệu khác nhau. Đừng xóa các khác biệt về **durability, duplicate, ordering, retention, security hoặc recovery** khi thiết kế abstraction.
- Một gói có trách nhiệm day-2: **scale, rotate, monitor, restore khi hỗ trợ, upgrade, deprovision và data lifecycle**. Không bỏ rơi instance sau khi cấp.
- Self-service có thể tăng cloud cost và operational toil. Đo **coverage, adoption, verified completion, support, cost và guardrails** với mẫu số chính xác.
- Gói phải được **version hóa, thử nghiệm, phát hành, nâng cấp và ngừng hỗ trợ có kế hoạch**, luôn báo cho những nhóm ứng dụng đang phụ thuộc.
- IDP tạo giá trị khi developer **biết chọn đúng gói, nhận đúng kết quả, hiểu ranh giới và có đường vận hành đáng tin**, chứ không phải khi catalog có thật nhiều nút Create.

**Câu hỏi tự kiểm tra:** Nếu một gói “PostgreSQL Standard” cho phép tạo database trong 5 phút nhưng không công bố backup/restore, vùng dữ liệu, điều kiện READY, owner hỗ trợ hay giới hạn production, bạn có nên đánh dấu gói đó là Supported không? Hãy viết lại contract tối thiểu, nêu các kiểm tra còn thiếu và đề xuất một phạm vi pilot an toàn.
