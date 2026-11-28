# Minimize data collection

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích data minimization và mối liên hệ giữa lượng dữ liệu thu thập với attack surface.
- Phân biệt dữ liệu cần thiết cho mục đích nghiệp vụ, dữ liệu tùy chọn và dữ liệu thu thập dư thừa.
- Xác định nguồn thu thập trong web, mobile, API, cloud, identity, log, telemetry, queue và tích hợp bên thứ ba.
- Lập inventory cho data element, purpose, owner, recipient, location, retention và control.
- Chuyển purpose thành field allowlist và schema tối thiểu.
- Giảm dữ liệu ở thời điểm thu thập, truyền, xử lý, lưu trữ, quan sát và chia sẻ.
- Thiết kế masking, tokenization, aggregation và pseudonymization phù hợp mà không nhầm chúng với anonymization.
- Loại bỏ dữ liệu khỏi log, trace, metric, cache, export, test fixture và bản sao không cần thiết.
- Đánh giá rủi ro khi dữ liệu được dùng cho mục đích mới hoặc chuyển tới processor khác.
- Thiết lập retention, deletion, access review và data lineage để tránh dữ liệu tồn tại ngoài kiểm soát.
- Đo lường hiệu quả giảm dữ liệu và kiểm thử bằng synthetic/canary data trong phạm vi được phê duyệt.

## 1. Data minimization là gì?

**Data minimization (tối thiểu hóa dữ liệu)** là nguyên tắc chỉ thu thập, sử dụng, truyền và lưu những dữ liệu cần thiết cho một mục đích đã xác định, trong phạm vi và thời gian phù hợp.

Một hệ thống thường thu thập nhiều dữ liệu hơn mức cần thiết vì:
- Muốn giữ lại “phòng khi cần” trong tương lai.
- Form hoặc API dùng một schema chung cho nhiều use case.
- Telemetry ghi toàn bộ request/response để thuận tiện debug.
- Analytics nhận raw event thay vì các trường đã tổng hợp.
- Dữ liệu được sao chép giữa môi trường và công cụ mà không có owner.
- Một field được thêm vào schema nhưng không có consumer hoặc purpose rõ ràng.
- Dữ liệu cũ vẫn được giữ trong cache, export, backup hoặc log sau khi use case kết thúc.

Data minimization yêu cầu trả lời: dữ liệu nào thực sự cần, cần cho ai, để làm gì, ở đâu, trong bao lâu và ai chịu trách nhiệm.

### 1.1. Data minimization không chỉ là xóa dữ liệu

Có thể giảm dữ liệu ở nhiều điểm:
- Không yêu cầu field không cần khi thu thập.
- Không nhận field không được hỗ trợ trong API.
- Không truyền toàn bộ record cho downstream service.
- Không lưu giá trị khi chỉ cần kết quả hoặc trạng thái.
- Không đưa payload vào log/trace/metric.
- Không tạo bản sao hoặc export không cần thiết.
- Giới hạn thời gian lưu và xóa khi hết purpose.
- Dùng dữ liệu tổng hợp hoặc giả lập thay raw data.

### 1.2. Phân biệt với data retention

- **Data minimization:** giảm lượng và loại dữ liệu được thu thập/xử lý.
- **Retention limitation:** giới hạn thời gian lưu dữ liệu.
- **Purpose limitation:** giới hạn mục đích sử dụng.
- **Access control:** giới hạn ai được truy cập dữ liệu.

Các nguyên tắc bổ sung cho nhau. Xóa nhanh dữ liệu không cần thiết là hữu ích, nhưng tốt hơn là không thu thập nó ngay từ đầu.

## 2. Vì sao tối thiểu hóa dữ liệu giúp giảm attack surface?

Mỗi dữ liệu được thu thập có thể tạo thêm tài sản, field, endpoint, quyền truy cập, luồng truyền, bản sao, log và nghĩa vụ bảo vệ.

Thu thập ít hơn có thể:
- Giảm số trường nhạy cảm mà ứng dụng phải bảo vệ.
- Giảm số service và operator cần quyền đọc dữ liệu.
- Giảm số database column, index, cache key và event field.
- Giảm lượng dữ liệu có thể bị lấy khi credential hoặc service bị compromise.
- Giảm dữ liệu xuất hiện trong log, trace, backup và support bundle.
- Giảm số recipient, processor và cross-region transfer.
- Giảm phạm vi xử lý khi có incident hoặc yêu cầu deletion.
- Giảm chi phí lưu trữ, truyền, phân tích và kiểm soát.

### 2.1. Attack surface theo dữ liệu

Một field mới có thể kéo theo:
1. Thu thập tại form hoặc API.
2. Validation và transformation.
3. Database column và index.
4. Authorization và role.
5. API response hoặc event.
6. Cache, log và telemetry.
7. Backup và replica.
8. Analytics và third-party sharing.
9. Retention, deletion và access review.

Nếu field không cần thiết, loại bỏ từ đầu sẽ tránh phải tạo và duy trì toàn bộ các control phụ thuộc.

### 2.2. Giảm blast radius

Nếu service chỉ lưu customer reference thay vì bản sao đầy đủ hồ sơ khách hàng, compromise của service đó có thể ít gây tác động hơn. Đây là giảm hậu quả tiềm tàng, không phải bảo đảm service không thể bị khai thác.

### 2.3. Không thay thế các control khác

Data minimization không thay authentication, authorization, encryption, secure coding, monitoring hoặc backup. Dữ liệu còn lại vẫn cần được bảo vệ theo classification và threat model.

## 3. Xác định purpose trước khi chọn field

Không thể quyết định field nào là tối thiểu nếu chưa biết mục đích của collection.

Với mỗi use case, ghi:
- Business purpose và chức năng cụ thể.
- Actor hoặc nhóm người dùng.
- Data subject hoặc resource liên quan.
- Quyết định hoặc xử lý cần thực hiện.
- Field đầu vào thực sự ảnh hưởng đến kết quả.
- Recipient và downstream consumer.
- Thời điểm dữ liệu cần.
- Thời gian cần giữ.
- Owner chịu trách nhiệm.
- Căn cứ/policy hoặc approval áp dụng.

### 3.1. Purpose phải cụ thể

“Phân tích”, “cải thiện dịch vụ” hoặc “phòng khi cần” quá rộng nếu không có mục tiêu, consumer và giới hạn rõ ràng.

Ví dụ:
- Mục đích cụ thể: gửi hóa đơn điện tử cho khách hàng.
- Dữ liệu cần: email nhận hóa đơn và mã giao dịch.
- Dữ liệu có thể không cần: ngày sinh, địa chỉ nhà nếu hóa đơn không yêu cầu.
- Consumer: billing service và nhà cung cấp email được phê duyệt.
- Retention: theo policy hóa đơn và nghĩa vụ áp dụng.

### 3.2. Một purpose có thể có nhiều workflow

Không dùng một form hoặc schema “one size fits all” nếu các workflow cần dữ liệu khác nhau. Tách field theo use case và chỉ yêu cầu khi chức năng tương ứng thực sự cần.

### 3.3. Purpose change

Khi dữ liệu đã thu thập được dùng cho mục đích mới, cần đánh giá lại necessity, compatibility, authorization, classification, retention và recipient. Việc dữ liệu đang tồn tại không tự động cho phép tái sử dụng.

## 4. Phân loại data element và necessity

Mỗi field cần được đánh giá độc lập, không chỉ phân loại toàn bộ record.

| Nhóm field | Ý nghĩa | Hành động |
|---|---|---|
| Required | Cần để hoàn thành purpose | Thu thập và bảo vệ theo classification |
| Conditional | Chỉ cần trong một số trường hợp | Chỉ yêu cầu khi điều kiện phát sinh |
| Optional | Tính năng phụ, không ảnh hưởng core purpose | Mặc định không thu thập |
| Derived | Tính từ dữ liệu khác | Xác định có thể dùng kết quả thay input không |
| Redundant | Trùng hoặc có thể suy ra từ field khác | Loại bỏ hoặc hợp nhất |
| Unjustified | Không có purpose/owner rõ | Không thu thập; review dữ liệu hiện có |
| Security-required | Cần cho bảo vệ, audit hoặc phát hiện | Giới hạn nội dung và retention theo rủi ro |

### 4.1. Required không có nghĩa lưu vĩnh viễn

Một field có thể cần tại thời điểm xử lý nhưng không cần lưu lâu dài. Ví dụ địa chỉ giao hàng có thể cần để hoàn tất delivery; sau đó hệ thống chỉ cần lưu trạng thái và bằng chứng tối thiểu theo policy.

### 4.2. Optional phải thực sự optional

Không ép user cung cấp field optional bằng cách chặn toàn bộ workflow. Không tự động chuyển optional thành required qua client-side validation hoặc API contract.

### 4.3. Derived data cũng cần đánh giá

Score, segment, feature vector, hash và aggregate có thể vẫn nhạy cảm hoặc cho phép liên kết ngược. Đánh giá purpose, re-identification và access tương tự dữ liệu nguồn.

## 5. Data collection inventory

Inventory giúp nhìn thấy dữ liệu được thu thập ở đâu và vì sao.

### 5.1. Trường inventory đề xuất

| Trường | Nội dung |
|---|---|
| Collection ID | Mã định danh điểm thu thập |
| Application/service | Thành phần thu thập |
| Purpose | Mục đích cụ thể |
| Source | Form, API, device, event, log hoặc vendor |
| Data elements | Field thực tế |
| Classification | Mức nhạy cảm |
| Necessity | Required, conditional, optional hoặc unjustified |
| Subject/tenant | Chủ thể hoặc tenant |
| Owner | Business/data/technical owner |
| Validation | Schema, type, range và rule |
| Recipients | Consumer nội bộ và bên ngoài |
| Storage | Store, cache, log và backup |
| Location | Region/account/environment |
| Retention | Thời gian và trigger xóa |
| Access | Principal, role và policy |
| Evidence | DFD, schema, approval, test và review date |

### 5.2. Inventory cả dữ liệu ngầm

Đừng chỉ kiểm kê field trong form. Tìm cả:
- IP address và device identifier.
- Session ID, cookie và request ID.
- Header, URL và referrer.
- Crash report và diagnostic dump.
- Search term và user behavior.
- Geolocation và telemetry.
- Support attachment và screen capture.
- Vendor enrichment và third-party lookup.
- Data inferred từ join hoặc model.

### 5.3. Source of truth

Chỉ định nơi quản lý purpose, owner và retention. Nếu CMDB, service catalog, schema registry và privacy inventory khác nhau, cần quy trình reconcile và owner quyết định.

## 6. Bản đồ luồng thu thập và trust boundary

Mỗi collection point cần được nối với các thành phần nhận, xử lý, lưu hoặc chia sẻ dữ liệu.

~~~mermaid
flowchart LR
    U[User / Device] -->|Minimum required fields| I[Collection API]
    I --> V[Schema and necessity validation]
    V --> P[Purpose-bound processing]
    P --> D[(Minimal data store)]
    P -->|Reduced event| Q[Scoped event topic]
    Q --> A[Approved consumer]
    P -->|Redacted metadata| O[Observability]
    D --> R[Retention and deletion]
    X[Third-party service] -->|Approved fields only| P
    G[Governance and audit] --> I
    G --> P
    G --> Q
~~~

DFD thực tế cần đánh dấu:
- Data element và classification.
- Source và recipient.
- Trust boundary và identity.
- Protocol và encryption.
- Bản sao và downstream consumer.
- Purpose, retention và deletion behavior.

### 6.1. Thu thập qua nhiều boundary

Một field có thể đi qua browser, gateway, application, queue, analytics và vendor. Mỗi boundary cần xác minh recipient có cần field đó và được phép nhận hay không.

### 6.2. Không tin nhãn internal

Service nội bộ hoặc cùng VPC không mặc nhiên có purpose hoặc quyền nhận dữ liệu. Consumer phải có data contract và authorization.

## 7. Giảm dữ liệu tại điểm thu thập

Điểm hiệu quả nhất thường là nơi dữ liệu được yêu cầu lần đầu.

### 7.1. Form và giao diện

- Chỉ hỏi field phục vụ chức năng hiện tại.
- Dùng conditional field khi điều kiện nghiệp vụ phát sinh.
- Tránh yêu cầu ngày sinh, giới tính, địa chỉ hoặc số định danh nếu không cần.
- Không yêu cầu lại dữ liệu đã có và còn hợp lệ nếu không có lý do.
- Giải thích mục đích cho field nhạy cảm.
- Không preselect opt-in cho collection không thiết yếu.
- Cho phép bỏ qua field optional mà không phá workflow chính.

### 7.2. Progressive collection

Thu thập thêm khi user yêu cầu chức năng cần field đó. Ví dụ chỉ hỏi địa chỉ giao hàng khi user chọn giao hàng, không hỏi trong quy trình chỉ xem sản phẩm.

### 7.3. Client-side không phải control duy nhất

Ẩn field ở UI không ngăn client gửi thêm field. Server phải enforce schema allowlist và từ chối field không được hỗ trợ hoặc không được phép.

### 7.4. Không thu thập chỉ để tiện debug

Dùng synthetic data, canary value và event metadata. Không ghi toàn bộ form hoặc request body vào analytics chỉ để tiện điều tra.

## 8. Giảm dữ liệu tại API boundary

API contract cần mô tả field được phép nhận và trả.

### 8.1. Request schema allowlist

Chỉ nhận field được định nghĩa cho operation. Không bind trực tiếp toàn bộ JSON request vào database entity.

Ví dụ:
- Create profile chỉ nhận display name và contact method cần thiết.
- Không cho client gửi role, tenant owner, internal status hoặc billing privilege.
- Reject unknown field hoặc xử lý theo policy rõ ràng.

### 8.2. Response minimization

Dùng response DTO allowlist. Trả dữ liệu cần cho client thay vì serialize toàn bộ record hoặc nested object.

### 8.3. Field-level authorization

Một user có thể được đọc object nhưng không được đọc mọi field. Kiểm tra quyền cho field nhạy cảm như email riêng, payment reference hoặc support note.

### 8.4. Pagination và bulk response

Giới hạn page size, record count và export. Endpoint trả quá nhiều record làm tăng khả năng scraping và exfiltration.

### 8.5. GraphQL và nested API

Giới hạn field, depth, resolver scope và query cost. Không để client mở rộng selection set vượt mục đích được phép.

## 9. Giảm dữ liệu trong event, queue và integration

Event thường được tiêu thụ bởi nhiều service hơn dự kiến. Thiết kế schema tối thiểu và tách event theo purpose.

### 9.1. Event minimization

Thay vì gửi toàn bộ customer record, chỉ gửi:
- Event ID.
- Entity reference.
- Event type.
- Timestamp cần thiết.
- Trạng thái hoặc giá trị đã giảm nhạy cảm.
- Tenant context đã xác minh khi cần.

### 9.2. Consumer-specific contract

Nếu consumer cần dữ liệu chi tiết, dùng API có authorization để lấy đúng field thay vì phát toàn bộ dữ liệu vào topic chung.

### 9.3. Queue retention

Message có thể tồn tại sau khi workflow hoàn tất. Đặt retention, access policy, replay và dead-letter handling theo data classification.

### 9.4. Webhook

Chỉ gửi field cần thiết, xác thực receiver, ký payload nếu phù hợp và giới hạn replay. Không gửi raw object hoặc secret chỉ vì webhook consumer có thể xử lý.

### 9.5. Third-party API

Dùng request schema tối thiểu và credential scope hẹp. Xác định processor, subprocessor, region, retention, deletion và onward transfer.

## 10. Giảm dữ liệu trong log, trace và metric

Observability là một nguồn thu thập riêng. Mặc định ghi raw payload có thể tạo ra kho dữ liệu nhạy cảm mới.

### 10.1. Structured logging

Ghi event type, outcome, component, request ID và identifier đã giảm nhạy cảm. Tránh serialize toàn bộ object hoặc exception context chứa payload.

### 10.2. Redaction tại source

Redact trước khi gửi tới log collector hoặc SaaS. Redaction ở dashboard không xóa dữ liệu đã ingest.

### 10.3. Trace attributes

Không đặt token, cookie, email hoặc raw body vào span attribute. Dùng correlation ID ngẫu nhiên không mang ý nghĩa định danh khi có thể.

### 10.4. Metric labels

Tránh label chứa user ID, email, account number hoặc high-cardinality identifier. Dùng aggregate, bucket và count.

### 10.5. Debug mode

Debug logging cần approval, scope, thời hạn và xác minh tắt. Nếu cần payload để điều tra, dùng sample được redact trong môi trường kiểm soát.

### 10.6. Diagnostic bundle

Crash dump, support bundle và profiler có thể chứa memory, environment hoặc request data. Giới hạn quyền, encryption, retention và quy trình chia sẻ.

## 11. Giảm dữ liệu trong analytics và reporting

Analytics thường muốn dữ liệu chi tiết để trả lời câu hỏi mới trong tương lai. Cần xác định mục tiêu phân tích trước khi gửi raw data.

### 11.1. Aggregate thay raw

Nếu câu hỏi chỉ cần số lượng, tỷ lệ hoặc xu hướng, gửi aggregate thay vì record từng cá nhân.

### 11.2. Coarsening

Giảm độ chính xác không cần thiết:
- Ngày giờ chính xác thành ngày hoặc giờ bucket.
- Vị trí chính xác thành khu vực rộng hơn.
- Tuổi thành nhóm tuổi nếu phù hợp.
- Số tiền chính xác thành khoảng giá trị.
- IP đầy đủ thành dạng rút gọn khi purpose cho phép.

### 11.3. Small group risk

Aggregate có thể tiết lộ cá nhân nếu nhóm quá nhỏ hoặc có thể kết hợp với dữ liệu khác. Dùng threshold, suppression và review re-identification.

### 11.4. Analytics purpose

Mỗi dataset cần owner, consumer, purpose, classification và retention. Không coi data lake là nơi có thể lưu mọi thứ vô thời hạn.

### 11.5. Model training và feature store

Xác định data lineage, training purpose, access, retention, model artifact và khả năng memorization/inference. Không đưa raw personal data vào training chỉ vì pipeline có thể nhận nó.

## 12. Masking, tokenization và pseudonymization

Khi consumer không cần giá trị gốc, có thể thay bằng representation ít nhạy cảm hơn.

### 12.1. Masking

Che một phần giá trị để hiển thị hoặc xử lý. Ví dụ chỉ hiển thị bốn chữ số cuối của account reference. Masking hiển thị không nhất thiết làm dữ liệu lưu trữ an toàn hơn.

### 12.2. Tokenization

Thay giá trị gốc bằng token; mapping được giữ trong service/vault riêng. Bảo vệ tokenization service, mapping store và quyền detokenize.

### 12.3. Pseudonymization

Thay identifier trực tiếp bằng identifier giả. Dữ liệu vẫn có thể liên kết lại nếu tồn tại key hoặc dữ liệu bổ sung.

### 12.4. Anonymization

Đánh giá khả năng tái nhận diện qua uniqueness, linkage, granularity và auxiliary data. Bỏ tên hoặc hash email không tự động tạo dữ liệu anonymous.

### 12.5. Chọn kỹ thuật theo use case

- Dashboard: aggregate hoặc masking.
- Join nội bộ: token ổn định có scope và key riêng.
- Test: synthetic data hoặc masked snapshot được kiểm soát.
- Public report: aggregate đã đánh giá re-identification.
- Support: temporary reveal có approval và audit nếu thực sự cần.

## 13. Dữ liệu trong môi trường development và test

Production data thường chứa nhiều thông tin hơn cần thiết cho kiểm thử.

### 13.1. Ưu tiên synthetic data

Tạo fixture có cấu trúc và phân bố phù hợp nhưng không đại diện người thật. Synthetic data giúp tái lập test mà không sao chép dữ liệu khách hàng.

### 13.2. Masked data

Nếu cần dữ liệu gần production để kiểm thử, chỉ dùng quy trình được phê duyệt, loại bỏ direct identifier, đánh giá re-identification và giới hạn access/retention.

### 13.3. Tách environment

Tách account, network, identity, key và secret giữa dev/test/staging/production. Không cho test workload đọc production data theo mặc định.

### 13.4. Developer workstation

Không tải raw production export về laptop hoặc notebook nếu không có purpose, approval và control cụ thể. Ưu tiên query aggregate hoặc fixture.

### 13.5. Test artifact

Screenshot, test report, browser recording, crash dump và CI artifact có thể chứa dữ liệu. Đặt retention và access policy cho chúng.

## 14. Dữ liệu identity, session và security telemetry

Security monitoring cần đủ tín hiệu nhưng không nên thu thập credential hoặc định danh dư thừa.

### 14.1. Authentication event

Ghi outcome, method, risk signal, principal reference và timestamp. Không ghi password, OTP, recovery code, raw token hoặc session cookie.

### 14.2. Session data

Chỉ giữ session metadata cần cho lifecycle và security. Không log bearer token hoặc lưu session secret trong analytics.

### 14.3. Device fingerprint

Đánh giá necessity, stability, privacy impact và retention. Không thu thập fingerprint chi tiết chỉ vì SDK bật mặc định.

### 14.4. IP và location

Xác định purpose cụ thể như abuse detection hoặc network policy. Giảm precision hoặc retention khi không cần raw value lâu dài.

### 14.5. Audit và forensic data

Một số event cần giữ để điều tra hoặc đáp ứng policy. Tách audit metadata cần thiết khỏi payload nghiệp vụ; giới hạn access và retention thay vì xóa mù quáng.

## 15. Data minimization trong cloud và infrastructure

Cloud resource có thể tự thu thập metadata, diagnostic, flow log và configuration snapshot.

Cần review:
- Cloud audit log và activity log.
- VPC/VNet flow log.
- Load balancer access log.
- Object access log.
- Container stdout/stderr.
- Orchestrator event và admission log.
- Cloud support bundle và diagnostic export.
- Snapshot, backup và replica.
- Managed service telemetry.
- Resource tag, label và metadata.

### 15.1. Flow log

Giữ field cần cho network detection và investigation. Xác định ai truy cập, retention, account/region và khả năng liên kết IP với cá nhân hoặc workload.

### 15.2. Cloud diagnostic

Tắt diagnostic không cần thiết hoặc giới hạn category. Không gửi payload, environment hoặc secret tới vendor support ngoài scope.

### 15.3. Metadata

Không đưa secret, token, PII hoặc thông tin nhạy cảm vào resource name, tag, label hoặc annotation.

### 15.4. Cloud inventory

Chỉ thu thập metadata cần để xác định resource, owner, exposure và control. Tránh sao chép toàn bộ configuration có thể chứa secret hoặc thông tin nội bộ sang hệ thống inventory.

## 16. Data minimization trong mobile, browser và IoT

Client SDK và thiết bị có thể thu thập dữ liệu ngoài mục đích chính.

### 16.1. Browser

Review cookie, local storage, IndexedDB, analytics SDK, third-party script, referrer và permission. Không lưu dữ liệu nhạy cảm trong browser storage nếu không cần.

### 16.2. Mobile SDK

Kiểm kê analytics, crash reporting, attribution, advertising và push SDK. Xác định data field, permission, destination và retention của từng SDK.

### 16.3. Permission

Chỉ yêu cầu camera, microphone, contact, location hoặc file permission khi chức năng cần. Xin quyền theo ngữ cảnh và cho phép từ chối nếu use case không bắt buộc.

### 16.4. IoT và edge

Giảm raw sensor data nếu chỉ cần event hoặc aggregate. Xác định local processing, buffer, retry, device identity và offline retention.

### 16.5. SDK configuration

Không giả định SDK default phù hợp. Tắt collection tự động không cần, giới hạn event và kiểm tra network destination.

## 17. Third-party processor và data sharing

Mỗi recipient mới mở rộng attack surface và trách nhiệm quản lý dữ liệu.

Trước khi chia sẻ, xác định:
- Legal entity và service nhận dữ liệu.
- Purpose và field cần thiết.
- Region xử lý, lưu trữ, backup và support.
- Subprocessor và onward transfer.
- Authentication, encryption và key ownership.
- Retention, deletion và data return.
- Incident notification và audit.
- Contract/DPA và approval theo policy.
- Credential scope, rotation và owner.

### 17.1. Không gửi full record

Tạo outbound DTO/schema riêng cho từng integration. Không serialize entity nội bộ và gửi nguyên object cho vendor.

### 17.2. Sandbox

Dùng synthetic hoặc masked data trong sandbox. Credential, endpoint và data store sandbox phải tách khỏi production.

### 17.3. Kết thúc integration

Thu hồi credential, xóa bản sao theo policy, cập nhật inventory và xác minh processor đã hoàn tất nghĩa vụ deletion/data return.

## 18. Retention, deletion và data lifecycle

Giảm collection phải đi cùng quản lý dữ liệu đã tồn tại.

### 18.1. Retention schedule

Với mỗi data category, ghi:
- Purpose.
- Retention period hoặc trigger.
- Legal/contractual requirement theo policy.
- Owner.
- Storage và backup location.
- Deletion method.
- Exception/legal hold.
- Evidence và review date.

### 18.2. TTL và automatic expiry

Dùng TTL hoặc lifecycle policy cho session, temporary file, cache, export và event khi phù hợp. Xác minh job thực sự chạy và báo lỗi khi deletion thất bại.

### 18.3. Deletion propagation

Xác định bản sao trong:
- Primary database.
- Replica và cache.
- Search index.
- Queue và dead-letter.
- Analytics/lake/warehouse.
- Export và file share.
- Third-party processor.
- Backup và archive.

### 18.4. Backup limitation

Backup immutable có thể hết hạn theo chu kỳ thay vì xóa từng record ngay. Tài liệu hóa điều kiện, access restriction và cách ngăn dữ liệu đã xóa quay lại production sau restore.

### 18.5. Không xóa evidence cần thiết

Audit hoặc incident evidence có thể cần được giữ theo policy. Tách evidence tối thiểu khỏi raw data và giới hạn quyền/retention phù hợp.

## 19. Access control sau khi giảm dữ liệu

Dữ liệu ít hơn vẫn cần access control đúng.

- Tách role theo purpose và data classification.
- Giới hạn field, table, topic, bucket và export.
- Dùng workload identity riêng.
- Enforce tenant và object-level authorization phía server.
- Tách quyền quản trị storage khỏi quyền đọc nội dung.
- Dùng just-in-time access cho support hoặc forensic reveal.
- Review quyền định kỳ và khi consumer thay đổi.
- Thu hồi access khi purpose hoặc integration kết thúc.

### 19.1. Purpose-bound access

Consumer chỉ được truy cập dữ liệu trong phạm vi purpose đã phê duyệt. Không cấp quyền rộng vì “có thể cần sau này”.

### 19.2. Data owner approval

Data owner xác nhận purpose và field. Security/platform owner đánh giá control kỹ thuật. Việc approval cần ghi actor, scope, expiry và evidence.

## 20. Schema design và data contract tối thiểu

Schema là một cách enforce minimization ở mức kỹ thuật.

### 20.1. Explicit schema

Định nghĩa field, type, length, optionality, classification và purpose. Tránh schema tự do cho phép arbitrary property.

### 20.2. Versioning

Thêm field mới cần review purpose, consumer, classification, retention và backward compatibility. Không tự động publish field mới tới mọi consumer.

### 20.3. Event contract

Mỗi event có owner, producer, consumer, schema version và field allowlist. Dùng schema registry hoặc contract test nếu phù hợp.

### 20.4. Database schema

Loại bỏ column không còn purpose sau khi kiểm tra dependency và retention. Review index, materialized view, trigger và stored procedure có thể giữ bản sao.

### 20.5. Default behavior

Không tự động thu thập field mới chỉ vì schema cho phép. Optional field nên không có giá trị mặc định thu thập trừ khi có purpose.

## 21. Quy trình đánh giá và loại bỏ field dư thừa

### Bước 1: Inventory

Liệt kê collection point, field, source, consumer, store và copy.

### Bước 2: Purpose mapping

Gắn mỗi field với purpose, owner và business decision.

### Bước 3: Necessity review

Hỏi liệu có thể hoàn thành purpose bằng:
- Ít field hơn.
- Giá trị đã aggregate.
- Reference/token thay raw value.
- Dữ liệu có độ chính xác thấp hơn.
- Dữ liệu synthetic.
- Kết quả xử lý thay input gốc.

### Bước 4: Dependency review

Tìm code, query, report, integration, model và consumer sử dụng field. Không xóa column chỉ dựa trên việc form không còn hiển thị.

### Bước 5: Risk và impact

Đánh giá breaking change, retention, audit, legal hold, downstream và customer impact.

### Bước 6: Thiết kế migration

Ngừng collection mới, chuyển consumer, xóa bản sao theo policy và đặt thời gian deprecation.

### Bước 7: Verify

Kiểm tra field không còn được thu thập, truyền hoặc log; xác minh consumer vẫn hoạt động.

### Bước 8: Update inventory

Cập nhật schema, DFD, data catalog, owner, retention và evidence.

## 22. Ví dụ: tối thiểu hóa form đăng ký

Một dịch vụ yêu cầu người dùng tạo tài khoản để lưu danh sách yêu thích.

Thiết kế ban đầu yêu cầu:
- Họ tên đầy đủ.
- Ngày sinh.
- Giới tính.
- Địa chỉ nhà.
- Số điện thoại.
- Email.
- Nghề nghiệp.
- Mã định danh cá nhân.

Phân tích purpose cho thấy chức năng cốt lõi chỉ cần:
- Email hoặc identity provider reference để đăng nhập/liên hệ.
- Credential theo phương thức authentication đã chọn.
- Display name nếu UI cần hiển thị.
- Consent/setting metadata cần thiết theo policy.

Các field khác chỉ được yêu cầu nếu một chức năng cụ thể có purpose hợp lệ. Nếu user chọn giao hàng, địa chỉ có thể được thu thập ở workflow checkout; không cần hỏi lúc tạo account.

Kết quả:
1. Form ngắn hơn.
2. Ít field nhạy cảm hơn trong database.
3. Ít quyền đọc và field-level policy hơn.
4. Ít dữ liệu xuất hiện trong log và export.
5. Giảm tác động nếu account hoặc database bị compromise.

## 23. Ví dụ: giảm dữ liệu trong telemetry

Một API ghi toàn bộ request body và header vào tracing để debug. Request có thể chứa email, access token, session cookie và payment reference.

Thiết kế lại:
1. Định nghĩa span attribute allowlist: route template, method, status, duration và request ID.
2. Loại bỏ Authorization, Cookie, Set-Cookie và raw body.
3. Dùng correlation ID ngẫu nhiên.
4. Chỉ ghi business event đã giảm nhạy cảm.
5. Redact ở instrumentation trước exporter.
6. Tách quyền xem trace khỏi quyền quản trị service.
7. Đặt retention và access review.
8. Kiểm thử bằng canary token giả để xác minh không xuất hiện trong log/trace.
9. Kiểm tra collector, archive và SaaS destination.
10. Xử lý dữ liệu đã ingest theo incident/retention policy nếu phát hiện payload thật.

## 24. Ví dụ code: allowlist request fields

Ví dụ Python minh họa chỉ lấy field được phép từ request:

~~~python
ALLOWED_FIELDS = {"display_name", "contact_email"}

def build_profile_input(payload):
    unknown = set(payload.keys()) - ALLOWED_FIELDS
    if unknown:
        raise ValueError("Unsupported fields")

    return {
        "display_name": validate_display_name(payload.get("display_name")),
        "contact_email": validate_contact_email(payload.get("contact_email")),
    }
~~~

Đây là ví dụ khái niệm. Cần bổ sung validation theo schema, authorization, error handling và quy tắc optionality. Không bind nguyên payload vào entity hoặc persistence model.

## 25. Ví dụ code: event tối thiểu

~~~python
def build_order_event(order):
    return {
        "event_id": order.event_id,
        "event_type": "order.status_changed",
        "order_ref": order.public_reference,
        "status": order.status,
        "occurred_at": order.status_changed_at.isoformat(),
    }
~~~

Consumer cần chi tiết hơn phải gọi API có authorization bằng identity riêng. Không gửi customer profile, address, credential hoặc payment detail vào topic chỉ chứa event trạng thái.

## 26. Đo lường hiệu quả data minimization

Không đánh giá chỉ bằng số field đã xóa. Cần đo thay đổi trên toàn luồng.

### 26.1. Chỉ số gợi ý

- Số data element có purpose và owner rõ ràng.
- Tỷ lệ field required/conditional/optional/unjustified.
- Số field bị loại khỏi request/response schema.
- Số raw payload được loại khỏi log/trace.
- Số consumer nhận reduced event thay full record.
- Số bản sao/export không còn cần.
- Tỷ lệ dataset có retention và deletion policy.
- Số integration được thu hẹp field.
- Số field không có consumer trong kỳ review.
- Thời gian xử lý deletion và cleanup downstream.

### 26.2. Baseline

Ghi số liệu trước thay đổi theo service, data class và purpose. Không đo bằng cách thu thập thêm PII hoặc tạo log raw.

### 26.3. Guardrail metric

Theo dõi lỗi nghiệp vụ, support contact, failed workflow và data quality sau khi bỏ field. Minimization không nên làm mất dữ liệu thực sự cần cho safety, audit hoặc nghiệp vụ hợp lệ.

### 26.4. Coverage

Đo tỷ lệ source, API, event, log, store và processor đã được inventory. Không chỉ đếm field trong database chính.

## 27. Monitoring và phát hiện collection ngoài dự kiến

### 27.1. Sự kiện cần theo dõi

- Schema/API thêm field mới.
- SDK hoặc integration bật collection mới.
- Log/trace bắt đầu có attribute mới.
- Consumer mới subscribe event.
- Export hoặc bulk read tăng.
- Dataset mới được tạo từ raw data.
- Retention hoặc destination thay đổi.
- Resource public hoặc cross-account share.
- Field optional trở thành required.
- Dữ liệu đi tới region hoặc vendor mới.

### 27.2. Tín hiệu bất thường

- Một service thu thập field không nằm trong schema.
- Raw request/response xuất hiện trong telemetry.
- Consumer nhận thêm field mà không có contract change.
- Production data được gửi tới test/analytics sandbox.
- Một SDK thay đổi destination.
- Temporary file hoặc export không hết hạn.
- Deletion job thất bại hoặc downstream copy còn tồn tại.

### 27.3. Audit an toàn

Ghi collection ID, schema version, actor, source, destination, data category và outcome. Không log giá trị dữ liệu để chứng minh minimization.

## 28. Incident response khi thu thập dữ liệu vượt purpose

Khi phát hiện dữ liệu được thu thập hoặc chia sẻ ngoài phạm vi:

### Bước 1: Xác định scope

Ghi collection point, field, purpose, source, recipient, time window, environment và volume.

### Bước 2: Bảo toàn evidence

Thu thập schema, configuration, audit, log metadata, vendor transfer record và deployment version. Tránh sao chép raw payload vào ticket.

### Bước 3: Containment

Theo incident/change owner:
- Tắt hoặc giới hạn collection không cần thiết.
- Dừng integration/export ngoài scope.
- Thu hồi credential hoặc consumer permission nếu bị lạm dụng.
- Chặn destination không được phê duyệt.
- Giữ evidence cần thiết cho điều tra.

### Bước 4: Đánh giá bản sao

Xác định dữ liệu đã vào database, cache, queue, log, trace, analytics, backup hoặc processor nào.

### Bước 5: Xác định nghĩa vụ

Theo policy, hợp đồng và quy định áp dụng, xác định cần privacy/legal hoặc customer review hay thông báo. Không tự suy đoán nghĩa vụ từ số lượng field đơn thuần.

### Bước 6: Khắc phục

Giảm schema, xóa/ẩn dữ liệu dư theo policy, cập nhật retention, thu hẹp access và sửa SDK/telemetry.

### Bước 7: Xác minh

Dùng synthetic/canary data kiểm tra field không còn được thu thập hoặc truyền. Xác minh downstream và processor.

### Bước 8: Rút kinh nghiệm

Cập nhật inventory, DFD, data contract, review gate, owner và monitoring.

## 29. Quy trình kiểm thử data minimization có kiểm soát

### Bước 1: Xác nhận scope

Ghi service, endpoint, SDK, event, data store, tenant, environment, principal test và thao tác được phép.

### Bước 2: Thu thập inventory read-only

Lấy schema, API contract, telemetry configuration, data catalog, consumer list, retention và processor metadata.

### Bước 3: Kiểm tra purpose

Đối chiếu từng field với business purpose và owner. Đánh dấu field không có consumer hoặc không có lý do.

### Bước 4: Kiểm tra request/response

Dùng synthetic fixture để xác minh server chỉ nhận field allowlist và response chỉ trả field được phép.

### Bước 5: Kiểm tra event và integration

Xác minh event payload, webhook và vendor request chỉ chứa field cần thiết.

### Bước 6: Kiểm tra observability

Dùng canary value giả để tìm trong log, trace, metric, crash report và support bundle. Không sử dụng token hoặc PII thật.

### Bước 7: Kiểm tra copy và retention

Kiểm tra metadata của cache, export, backup và downstream dataset; xác minh TTL/deletion job.

### Bước 8: Kiểm tra authorization

Xác minh principal chỉ truy cập field/dataset trong purpose và scope được cấp.

### Bước 9: Kiểm tra regression

Xác nhận workflow hợp lệ vẫn hoạt động và không bị mất field cần thiết cho safety, audit hoặc nghiệp vụ.

### Bước 10: Ghi evidence

Ghi collection ID, schema version, canary identifier, consumer, test result và thời điểm. Không lưu raw data.

## 30. Ví dụ lệnh kiểm tra read-only

Các lệnh sau minh họa kiểm tra schema và metadata trong môi trường được phê duyệt. Thay placeholder bằng tên hợp lệ; không dump record hoặc payload.

Liệt kê tên cột và kiểu dữ liệu PostgreSQL:

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'APP_SCHEMA'
  AND table_name = 'PROFILE';
~~~

Liệt kê quyền truy cập table:

~~~sql
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'APP_SCHEMA';
~~~

Tìm vị trí schema field trong repository:

~~~bash
rg -n "contact_email|date_of_birth|device_fingerprint" src config
~~~

Xem trạng thái thay đổi của data contract:

~~~bash
git status --short --branch
~~~

Xem diff schema trước khi review:

~~~bash
git diff -- src/
~~~

Xem metadata Deployment mà không đọc Secret value:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o wide
~~~

Các lệnh có thể hiển thị tên schema, table, field, namespace hoặc cấu trúc nội bộ. Review output trước khi chia sẻ. Không chạy SELECT toàn bộ record, export bucket, dump queue, đọc Secret object hoặc thay đổi schema production trong bước inventory read-only.

## 31. Những sai lầm thường gặp

**Thu thập trước, tìm purpose sau:** dữ liệu được giữ lại vô thời hạn vì không ai chịu trách nhiệm quyết định xóa.

**Một schema cho mọi workflow:** user phải cung cấp field không liên quan tới chức năng đang dùng.

**Cho rằng optional là đủ:** field optional vẫn có thể được SDK hoặc backend thu thập tự động.

**Chỉ giảm form:** API, log, event, cache và vendor vẫn có thể thu thập dữ liệu đầy đủ.

**Serialize toàn bộ entity:** response hoặc event làm lộ field nội bộ ngoài purpose.

**Dùng hash và gọi là anonymous:** dữ liệu vẫn có thể liên kết lại hoặc bị dò từ không gian giá trị nhỏ.

**Chỉ redact ở dashboard:** raw data đã được gửi tới collector hoặc vendor.

**Dùng production data cho test:** tạo thêm bản sao và recipient không cần thiết.

**Không kiểm kê SDK:** SDK bên thứ ba có thể thu thập device hoặc behavior data mặc định.

**Giữ mọi telemetry vô thời hạn:** dữ liệu quan sát trở thành kho dữ liệu nhạy cảm.

**Xóa database nhưng quên downstream:** cache, queue, export, backup và processor vẫn giữ bản sao.

**Loại bỏ audit cần thiết:** minimization không có nghĩa bỏ evidence phục vụ security hoặc nghĩa vụ hợp lệ.

**Không kiểm tra consumer:** field bị xóa có thể phá integration hoặc tạo fallback không an toàn.

**Không có owner:** không ai quyết định purpose, retention và exception.

## 32. Checklist rà soát data minimization

- [ ] Mỗi collection point có purpose và owner.
- [ ] Data element được inventory và classification.
- [ ] Field được phân loại required, conditional, optional, derived hoặc unjustified.
- [ ] Purpose đủ cụ thể và có consumer rõ.
- [ ] Không thu thập field “phòng khi cần”.
- [ ] Form chỉ yêu cầu dữ liệu cần cho workflow hiện tại.
- [ ] Server enforce request schema allowlist.
- [ ] API response dùng DTO/field allowlist.
- [ ] Object-level và tenant authorization được enforce.
- [ ] Event/queue chỉ chứa field consumer cần.
- [ ] Webhook và third-party request dùng outbound schema tối thiểu.
- [ ] SDK/browser/mobile/IoT collection được kiểm kê.
- [ ] Log/trace/metric không chứa raw payload hoặc secret.
- [ ] Redaction xảy ra trước khi dữ liệu rời source.
- [ ] Analytics dùng aggregate/coarsened data khi phù hợp.
- [ ] Masking/tokenization/pseudonymization không bị nhầm với anonymization.
- [ ] Development/test ưu tiên synthetic data.
- [ ] Cloud diagnostic và flow log có purpose, scope và retention.
- [ ] Cache, export, temporary file và support bundle có TTL.
- [ ] Backup, replica và downstream copy có lifecycle.
- [ ] Processor, subprocessor, region và onward transfer được review.
- [ ] Retention và deletion schedule được xác định.
- [ ] Deletion propagation được kiểm thử.
- [ ] Audit evidence cần thiết được giữ có kiểm soát.
- [ ] Schema change có necessity và privacy/security review.
- [ ] Collection ngoài schema hoặc purpose có alert.
- [ ] Metric đo coverage và field reduction mà không tạo thêm PII.
- [ ] Exception có owner, scope, expiry và compensating control.
- [ ] Data inventory, DFD và data contract được cập nhật.

## 33. Kết luận

Data minimization giảm attack surface bằng cách hạn chế số dữ liệu, field, bản sao, recipient và quyền truy cập mà hệ thống phải bảo vệ. Quyết định đúng bắt đầu từ purpose cụ thể, sau đó xác định field thực sự cần và áp dụng allowlist tại collection/API boundary. Việc giảm dữ liệu phải bao phủ event, queue, log, trace, metric, analytics, cache, backup, SDK, cloud diagnostic và third-party integration.

Dữ liệu còn lại vẫn cần classification, identity, authorization, encryption, retention và audit phù hợp. Masking, tokenization và pseudonymization có giới hạn; không mặc định chúng làm dữ liệu vô danh. Khi loại bỏ field, cần kiểm tra dependency và deletion propagation để tránh bản sao tồn tại ngoài kiểm soát. Synthetic/canary test và inventory định kỳ giúp chứng minh collection thực tế phù hợp purpose và phát hiện dữ liệu mới được thêm ngoài quy trình.

## Thuật ngữ cần nhớ

- **Data minimization:** chỉ thu thập, sử dụng, truyền và lưu dữ liệu cần thiết cho purpose.
- **Purpose limitation:** giới hạn xử lý dữ liệu theo mục đích đã xác định.
- **Data inventory:** danh mục field, source, consumer, owner, location và lifecycle.
- **Collection point:** điểm hệ thống nhận hoặc tạo dữ liệu.
- **Data element:** một field hoặc thuộc tính dữ liệu.
- **Required field:** field cần thiết để hoàn thành purpose.
- **Conditional field:** field chỉ cần khi điều kiện nghiệp vụ phát sinh.
- **Derived data:** dữ liệu được tính từ dữ liệu khác.
- **Data contract:** schema và quy tắc trao đổi dữ liệu giữa producer/consumer.
- **Data minimization at source:** giảm dữ liệu ngay tại nơi thu thập hoặc tạo ra.
- **Masking:** che một phần giá trị khi hiển thị hoặc sử dụng.
- **Tokenization:** thay giá trị gốc bằng token có mapping được bảo vệ.
- **Pseudonymization:** thay identifier trực tiếp bằng giá trị giả nhưng vẫn có thể liên kết lại.
- **Anonymization:** xử lý để giảm khả năng nhận diện theo tiêu chí áp dụng.
- **Data lineage:** nguồn gốc, biến đổi và consumer downstream.
- **Retention:** thời gian và điều kiện lưu giữ.
- **Deletion propagation:** xử lý xóa trên cache, queue, index, replica và bản sao downstream.
- **Synthetic data:** dữ liệu giả lập phục vụ kiểm thử.
- **Canary value:** giá trị giả có thể nhận diện để kiểm tra đường đi dữ liệu.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

