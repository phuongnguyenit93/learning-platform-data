# Create data

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Create data (tạo dữ liệu)** là giai đoạn phát sinh một bản ghi, thuộc tính, sự kiện, file hoặc dữ liệu dẫn xuất mới trong **data lifecycle**, không chỉ là thao tác `HTTP POST` hay `INSERT`.
- Phân biệt **tạo dữ liệu**, **thu thập dữ liệu**, **nhập từ nguồn ngoài**, **sao chép**, **biến đổi/dẫn xuất**, **cập nhật** và **phục hồi**; hiểu vì sao mọi hành động có thể tạo một asset mới phải được kiểm soát.
- Xác định trước khi tạo: **mục đích xử lý, dữ liệu tối thiểu, chủ thể có quyền, nguồn gốc, nhãn phân loại, thời điểm bắt đầu retention, nơi lưu, người nhận, bản sao và người chịu trách nhiệm**.
- Thiết kế form/API/event/data pipeline theo **data minimization, privacy by design và least privilege**, tránh lưu toàn bộ request, full entity, metadata không cần và thông tin người dùng chưa được phê duyệt.
- Xây dựng **data contract** ở thời điểm tạo: field allowlist, schema/version, validation, provenance, subject/tenant reference, purpose reference, classification label và lifecycle policy reference.
- Biết xử lý dữ liệu **do người dùng cung cấp, hệ thống tự sinh, đo đạc/telemetry, suy luận/AI, nhập từ đối tác, bản sao và synthetic test data** theo mức độ tin cậy và giới hạn sử dụng khác nhau.
- Thiết kế ranh giới **authentication, authorization, idempotency, concurrency, validation, encryption và audit** trước khi dữ liệu được ghi vào hệ thống.
- Liên kết dữ liệu mới với **retention, correction, deletion, backup, logs, queues, cache, export và bên thứ ba**, tránh để một bản sao phát sinh ngoài vòng đời quản trị.
- Đọc các ví dụ **Mermaid, YAML, JSON, Java/Spring Boot, SQL và transactional outbox**; xây dựng ma trận kiểm thử, risk register, case study và checklist triển khai có thể review.

## 1. Create data là gì trong vòng đời dữ liệu?

**Create data** là thời điểm một hệ thống hoặc con người **làm xuất hiện một đơn vị dữ liệu mới** hoặc khiến một giá trị mới trở thành một asset có thể được lưu, truy cập, xử lý, đối chiếu hoặc chia sẻ.

Ví dụ:

- Khách hàng nhập số điện thoại và địa chỉ để tạo đơn.
- Dịch vụ tạo `shipment_ref` và trạng thái vận đơn.
- Hệ thống tạo một `payment_attempt` từ hành động thanh toán.
- Một thiết bị phát sinh sự kiện đo lường hoặc access log.
- Pipeline tính `delivery_delay_score` từ lịch sử giao vận.
- BI tạo bảng aggregate theo ngày, hoặc tạo một bản raw export.
- Một job sao chép production data sang staging.
- Một mô hình AI phát sinh đánh giá hoặc nhãn rủi ro từ dữ liệu đầu vào.
- Một API tạo token/pseudonym hoặc bản ánh xạ token–danh tính.

Các hoạt động này không có cùng ý nghĩa nghiệp vụ, nhưng đều có thể dẫn tới **dữ liệu mới cần được phân loại, giới hạn quyền, mục đích và vòng đời**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mục tiêu không phải “tạo càng nhiều dữ liệu càng tốt” mà là **tạo đúng dữ liệu thật sự cần, tại đúng nơi, đúng mục đích, với bằng chứng quản trị đủ dùng ngay từ đầu**.

> **Nguyên tắc cốt lõi:** Mỗi field được thu hoặc sinh ra đều tạo khả năng sử dụng, sao chép, lộ và lưu giữ về sau. Cách bảo vệ hiệu quả nhất là **không tạo hoặc không thu dữ liệu không cần ngay từ thời điểm khởi tạo**.

### 1.1. Bản ghi mới không đồng nghĩa dữ liệu cá nhân mới

Một record `order` có thể chứa:

- `order_ref` hệ thống tự sinh;
- `recipient_phone` do khách cung cấp;
- `shipping_address` từ tài khoản đã có;
- `status` từ workflow;
- `created_at` do hệ thống tạo;
- `risk_score` hệ thống suy luận sau đó.

Có thể cùng được lưu trong một row, nhưng mỗi field có **nguồn, thời điểm tạo, purpose, khả năng nhận diện, độ tin cậy và thời hạn cần giữ khác nhau**.

Một giá trị `order_ref` ngẫu nhiên có thể trở thành **định danh gián tiếp** nếu có thể nối với tên hoặc địa chỉ. Không tự coi dữ liệu “không nhạy cảm” vì nó là ID thay vì số điện thoại.

### 1.2. Data creation là điểm bắt đầu, không phải giấy phép giữ vĩnh viễn

Khi một object được tạo, chính sách phải biết:

1. Ai được phép tạo hoặc ra lệnh tạo?
2. Đơn vị dữ liệu phục vụ mục đích nào?
3. Nguồn và độ tin cậy của từng field ra sao?
4. Dữ liệu được phân loại thế nào?
5. Những vai trò hoặc dịch vụ nào được phép đọc/ghi sau khi tạo?
6. Những bản copy, event, cache, log, backup nào được phát sinh?
7. Retention bắt đầu từ **creation time, completion time hay một trigger khác**?
8. Khi mục đích kết thúc, dữ liệu cần được sửa, giảm, lưu trữ, xóa hoặc giữ theo ngoại lệ nào?

Không được coi `created_at` là trigger retention cho **mọi asset** nếu chính sách thực tế tính từ ngày giao hàng xong, ngày đóng case hoặc mốc nghiệp vụ khác.

## 2. Phân biệt create, collect, ingest, transform, copy và update

| Hoạt động | Điều xảy ra | Đơn vị dữ liệu cần xét | Rủi ro chính |
|---|---|---|---|
| **Create** | Phát sinh đối tượng/thông tin mới | Entity, event, metadata, inference | Tạo dữ liệu thừa hoặc ngoài purpose |
| **Collect** | Nhận thông tin từ một chủ thể/nguồn | Form input, sensor, user response | Thu quá nhiều hoặc thiếu minh bạch |
| **Ingest** | Đưa dữ liệu đã tồn tại vào hệ thống | Batch partner, import, CDC, log | Tin nhầm dữ liệu nguồn và sai mục đích |
| **Transform/derive** | Tính dữ liệu mới từ dữ liệu đã có | Score, aggregate, embedding, token | Mở rộng purpose, tạo thuộc tính nhạy cảm |
| **Copy/replicate** | Tạo bản biểu diễn/bản sao ở nơi khác | Cache, queue, export, backup | Nhiều bản với retention/quyền khác nhau |
| **Update/correct** | Sửa thuộc tính đang tồn tại | Phiên bản mới, lịch sử thay đổi | Giữ oldValue không cần hoặc mất provenance |
| **Restore/replay** | Tái tạo trạng thái từ backup/event | Database, index, snapshots | Hồi sinh dữ liệu đã xóa/thu hồi |
| **Delete** | Xử lý giảm/loại dữ liệu theo phạm vi | Source và các bản sao | Bỏ sót downstream targets |

**Một hành động có thể thuộc nhiều nhóm cùng lúc.** Import một file từ đối tác là ingest đối với nguồn, nhưng tạo mới record ở hệ đích. Một bản export là copy, đồng thời tạo một asset file mới có recipient, label, retention và owner riêng.

### 2.1. “Dữ liệu mới” và “bản sao mới” đều cần metadata

Sao chép bảng khách sang analytics dù không thêm giá trị nào vẫn tạo **nguy cơ truy cập, chia sẻ và retention** mới. Không bỏ qua bước quản trị chỉ vì kỹ thuật nói “đây không phải insert business record”.

### 2.2. Dữ liệu dẫn xuất có thể nhạy cảm hơn đầu vào

Một tập sự kiện click riêng lẻ có thể không ghi tên, nhưng mô hình suy luận sở thích, hành vi hoặc thuộc tính liên quan đến cá nhân từ nhiều nguồn có thể tạo **thông tin có tác động lớn hơn** đối với chủ thể.

Không tự thừa kế nhãn `PUBLIC` hoặc `INTERNAL` từ một input mà không đánh giá **khả năng liên kết, mục đích suy luận, mức độ chính xác và tác động**.

### 2.3. Bản aggregate không tự là dữ liệu ẩn danh

Báo cáo theo vùng/quý có thể an toàn hơn raw events, nhưng nhóm rất nhỏ, bộ lọc chi tiết hoặc kết hợp nhiều bảng có thể làm suy ngược dữ liệu người. Cần review trước khi hạ label hoặc đưa vào vùng chia sẻ rộng.

## 3. Bản đồ giai đoạn Create data trong data lifecycle

Một vòng đời tham khảo:

```mermaid
flowchart LR
    N[Need and purpose] --> D[Design minimal data contract]
    D --> C[Create / Collect / Derive / Ingest]
    C --> V[Validate + Classify + Authorize]
    V --> S[(Store / Versioned state)]
    S --> U[Use / Process]
    U --> H[Share minimal projection]
    U --> A[Archive / Retention review]
    H --> A
    A --> X[Delete / Anonymize when eligible]
    X --> Z[Verify source + copies]
    S --> B[(Cache / Log / Event / Backup)]
    B --> A
```

Sơ đồ minh họa **quan hệ quản trị**, không nhất thiết mọi record đều qua tất cả các trạng thái. Một số event chỉ tồn tại trong queue trong thời gian ngắn; một số output không cần lưu; một số dữ liệu có thể cần giữ theo nghĩa vụ/ngoại lệ đã được xác minh.

### 3.1. Hai quyết định phải có trước create

**Necessity decision:** Có thật sự cần thu hoặc sinh field này để hoàn thành purpose đã xác định không?

**Authority decision:** Ai hoặc hệ thống nào có quyền tạo giá trị đó trong asset/tenant/workflow, và có căn cứ xử lý nào phù hợp theo bối cảnh?

Nếu một field không cần, **loại khỏi contract** tốt hơn là thu rồi hy vọng masking/xóa sau. Nếu quyền hoặc purpose chưa rõ, không nên dùng “lưu tạm trước” làm mặc định cho dữ liệu nhạy cảm.

### 3.2. Không tạo “shadow lifecycle”

Một event được lưu vào DLQ, một temp file ở notebook hoặc một ảnh đính kèm ticket có thể không xuất hiện trong danh sách source DB, nhưng vẫn phải có owner, quyền và thời hạn.

Thiết kế create data nên lập **data map cho mọi bản sao được chủ động tạo**, chứ không chỉ cho bảng có `created_at`.

## 4. Các nguồn tạo dữ liệu và ranh giới tin cậy

| Nguồn | Ví dụ | Độ tin cậy / kiểm soát cần xem |
|---|---|---|
| **Người dùng cuối** | Form giao hàng, ghi chú đơn | Input không tin cậy; validate và giới hạn field |
| **Nhân viên có quyền** | Tạo case hỗ trợ, gắn nhãn hồ sơ | Xác thực role/case/tenant và audit |
| **Dịch vụ nội bộ** | Sinh order ref, trạng thái, metadata | Workload identity và integrity của event |
| **Đối tác/vendor** | Carrier status, bảng đối soát | Provenance, contract, data accuracy, sharing purpose |
| **Cảm biến/telemetry** | Device/IP/timestamp/behavior | Thu đúng mục đích, giảm độ hạt và thời gian |
| **Mô hình ML/AI** | Predicted risk, classification, embedding | Nhãn inference, confidence, version, impact |
| **Event replay/CDC** | Tái tạo read model hoặc index | Không tạo duplicate/khôi phục dữ liệu đã xóa |
| **Backup/restore** | Phục hồi data, config, keys | Restore reconciliation, policy phiên bản mới |
| **Data scientist/BI** | Aggregate, report, notebook dataset | Dataset derivation, quyền/raw copy và output sensitivity |
| **CI/test/development** | Synthetic fixtures, seed data | Tách prod, không tái nhận diện từ sample |

### 4.1. Không tin dữ liệu hệ thống chỉ vì do backend sinh

Timestamp có thể sai nếu clock lệch. Một job chạy với service account rộng có thể tạo sai tenant. Một AI prediction có thể không chính xác hoặc lệch. Một data integration có thể gửi duplicate.

Provenance và validation cũng áp dụng cho **system-generated/derived data**, không chỉ thông tin nhập qua form.

### 4.2. Data provenance cần đủ để điều tra nhưng không tạo hồ sơ mới

Thông tin hữu ích có thể gồm:

- Source system/asset reference.
- Actor hoặc workload reference đã xác thực.
- Event/request/correlation reference.
- Creation time và event time khi khác nhau.
- Data contract/schema version.
- Purpose/policy/label reference.
- Source record/version khi có căn cứ.
- Transform/model version đối với output dẫn xuất.

**Không mặc định lưu toàn bộ request, file gốc hoặc danh sách nguồn dữ liệu cá nhân trong provenance**. Khi cần trace chi tiết, dùng scoped evidence store hoặc mapping có quyền, retention riêng.

## 5. Purpose-first: xác định vì sao dữ liệu cần được tạo

Trước khi thêm field hoặc log một hành vi, viết **purpose statement** cụ thể.

### 5.1. Purpose statement tốt

Ví dụ:

> Thu thập và xử lý **thông tin liên hệ người nhận, địa chỉ giao hàng và chỉ dẫn vận chuyển cần thiết** để tạo và hoàn thành vận đơn được đặt, chỉ chia sẻ cho đơn vị giao hàng được phân công, giới hạn theo trạng thái và chính sách lưu giữ có thẩm quyền.

Statement này tạo cơ sở review:

- Những trường nào thực sự cần để giao đơn?
- Có cần ngày sinh, sở thích mua sắm hoặc thông tin thanh toán chi tiết không?
- Khi nào carrier được phép nhận?
- Mục đích nào là khác biệt: marketing, support, analytics, fraud?
- Khi giao xong, cần giữ gì để xử lý khiếu nại/đối soát và trong bao lâu theo schedule áp dụng?

### 5.2. Purpose quá rộng làm hỏng minimization

| Purpose mơ hồ | Vấn đề | Cách diễn đạt phù hợp hơn |
|---|---|---|
| “Cải thiện dịch vụ” | Không giới hạn field/recipient | “Tính tỷ lệ giao đúng hạn theo tuần ở mức aggregate” |
| “Vận hành hệ thống” | Dễ biện minh raw logs vô hạn | “Điều tra lỗi request theo mã sự kiện và correlation ID trong scope” |
| “Phân tích dữ liệu” | Không nói phân tích gì và ai dùng | “Tổng hợp doanh thu theo kỳ và đơn vị kinh doanh” |
| “Phục vụ đối tác” | Không biết đối tác nào nhận field gì | “Gửi địa chỉ/điện thoại cho carrier được phân công” |
| “Lưu để dùng sau” | Purpose không xác định | Không tạo/lưu nếu thiếu mục đích hợp lệ |

Không tự đưa ra kết luận pháp lý về **legal basis/consent** cho mọi hệ thống. Điều kiện xử lý cụ thể có thể khác theo hoạt động, đối tượng, khu vực pháp lý và vai trò tổ chức. Nếu cần xác định cơ sở xử lý, phải qua người/bộ phận có thẩm quyền, **không gán “consent=true” mặc định**.

### 5.3. New purpose cần review trước khi reuse

Một trường `recipient_phone` được tạo để giao hàng không tự được dùng để xây tệp marketing. Một event click được thu để debug không tự là nguồn để profiling khách.

Các bước cần kiểm tra:

1. Mục đích mới có được phép áp dụng hay không.
2. Có cần field ở mức cá nhân hay có thể aggregate/giảm độ hạt.
3. Quyền và recipients mới là ai.
4. Retention/hold và quyền liên quan có đổi không.
5. Metadata, data map, audit, policy và test có được cập nhật không.

## 6. Data minimization ngay trong thiết kế tạo dữ liệu

### 6.1. Ma trận field necessity

Ví dụ với form **tạo vận đơn**:

| Field đề xuất | Nguồn | Purpose | Quyết định mẫu | Lý do |
|---|---|---|---|---|
| `shipment_ref` | Server-generated | Theo dõi vận đơn | Tạo | ID ngẫu nhiên, không tự chứa PII |
| `recipient_name` | Người đặt/địa chỉ có quyền | Bàn giao đúng người | Thu khi cần | Chỉ dùng trong phạm vi giao nhận |
| `recipient_phone` | Người đặt | Liên lạc giao hàng | Thu khi cần | Không đưa vào analytics raw |
| `delivery_address` | Người đặt | Giao đúng địa điểm | Thu khi cần | Hạn field và export |
| `delivery_note` | Người đặt | Chỉ dẫn cần thiết | Tùy chọn, có cảnh báo | Free text dễ chứa PII không dự kiến |
| `customer_birth_date` | User profile | Không cần cho giao hàng thông thường | **Không thu** | Không có necessity theo purpose |
| `marketing_interest` | Data warehouse | Không cần cho giao hàng | **Không thu** | Khác purpose |
| `card_full_number` | Payment source | Không cần để tạo vận đơn | **Không thu/lưu tại đây** | Tránh mở vùng dữ liệu thanh toán |
| `carrier_ref` | Workflow/assignment | Giao vận | Tạo từ server | Không tin assignment do caller tự khai |
| `created_at` | Server clock | Vòng đời, audit | Tạo | Cần precision phù hợp |
| `last_client_ip` | HTTP transport | Không thiết yếu với mọi vận đơn | Đánh giá riêng | Có thể là dữ liệu cá nhân/metadata |
| `processing_purpose_ref` | Policy server | Governance | Gắn tham chiếu đáng tin | Không dựa raw string client |
| `retention_policy_ref` | Policy registry | Lifecycle | Gắn tham chiếu | Không hardcode xóa tất cả sau một mốc |

Đây là **đánh giá mẫu**, không tuyên bố mọi workflow luôn cần số điện thoại hoặc phải lưu tên người nhận. Nếu carrier có thể nhận mã giao hàng hoặc kênh liên lạc trung gian thay thế, cân nhắc tiếp tục giảm dữ liệu.

### 6.2. Bốn phép kiểm tra tính tối thiểu

**Adequacy:** Dữ liệu có đủ để hoàn thành purpose không?

**Relevance:** Field có liên quan trực tiếp hoặc có cơ sở cụ thể không?

**Necessity:** Có phương án ít dữ liệu hơn vẫn đáp ứng được không?

**Retention bound:** Có mốc kết thúc dùng và lịch xử lý bản sao không?

Ví dụ “thu ngày sinh để kiểm tra đúng người nhận” có thể không cần nếu giao hàng dùng mã xác nhận một lần. Không lấy thông lệ cũ làm lý do tất yếu.

### 6.3. Tránh dữ liệu phát sinh ngoài danh sách field

Ngay cả khi DTO chỉ có 4 field, hệ thống vẫn có thể tạo thêm:

- Raw HTTP body trong logging middleware.
- Request headers, cookies, Authorization token, IP, User-Agent.
- ORM snapshots và oldValue/newValue.
- Analytics events chứa toàn bộ form.
- Query parameters trong APM traces.
- Error messages với user input.
- Cache key chứa email hoặc số điện thoại.
- Audit raw JSON.
- Kafka event `OrderCreated` gửi full entity.
- Backup/snapshot của temporary upload.

Minimization phải được kiểm tra **trên toàn data flow**, không chỉ schema chính.

## 7. Data classification tại thời điểm tạo

### 7.1. Label là metadata có giá trị vận hành

Tạo record mới cần xác định data categories và classification phù hợp, ví dụ taxonomy minh họa:

| Label | Mô tả theo chính sách giả định | Control cần xem xét |
|---|---|---|
| `PUBLIC` | Được phép công khai theo quy trình | Vẫn validate không chứa secret do gắn nhãn sai |
| `INTERNAL` | Sử dụng trong tổ chức | Không tự export sang bên ngoài |
| `CONFIDENTIAL` | Cần giới hạn người/nhóm | Field/row permissions, encryption, logs tối thiểu |
| `RESTRICTED` | Mức tác động cao theo taxonomy | Purpose/recipient/key access và auditing chặt hơn |
| `UNCLASSIFIED` | Chưa có bằng chứng phân loại | Không mặc định PUBLIC |
| `DERIVED_REVIEW_REQUIRED` | Output inference hoặc join chưa review | Hạn sử dụng/chia sẻ đến khi xác minh |

Không xem đây là tiêu chuẩn chung cho mọi công ty. Một data category và mức độ nhạy cảm cần được xác định bằng **chính sách có thẩm quyền**, không chỉ tên cột.

### 7.2. Nguồn phân loại

- **Schema-based:** cột `recipient_phone` thường thuộc contact information.
- **Source-based:** data từ mapping vault hoặc payment domain có yêu cầu đặc biệt.
- **Content/context:** free text có thể chứa thông tin nhạy cảm không dự đoán từ tên field.
- **Derived-based:** score, aggregate hoặc inferred attribute cần đánh giá riêng.
- **Manual label:** chuyên gia/data owner gắn nhãn có review, không cho ai cũng hạ nhãn.

Nhãn trên **request client** là dữ liệu không đáng tin; ứng dụng có thể nhận `requested_label` nhưng phải giải quyết **effective_label** từ policy, source/owner và kiểm tra nội dung nếu cần.

### 7.3. Gán nhãn theo mức field/object/asset

Nếu cả object `Shipment` gồm trạng thái công khai và số liên hệ, có thể cần metadata ở nhiều mức:

- Asset: `orders.shipping_details`.
- Field: `recipient_phone`, `delivery_address` thuộc nhóm contact.
- Record: tenant/recipient assignment và lifecycle scope.
- Export object: label theo **những field/records thật sự được xuất**.
- Data product: aggregate đã review có thể có label khác raw.

Không tự gán nhãn cho tất cả bản dẫn xuất giống input, nhưng cũng không tự hạ cấp nhãn khi copy/transform.

### 7.4. Label provenance và version

Lưu `classification_ref` hoặc `policy_version` được kiểm chứng khi cần, để biết **quyết định ở thời điểm tạo dựa trên phiên bản nào**. Khi taxonomy hoặc trường dữ liệu đổi, đánh giá migration và downstream copies.

Không biến nhãn thành “nguồn sự thật bất biến”; chủ thể có thẩm quyền có thể sửa phân loại khi bối cảnh hoặc output thay đổi.

## 8. Thiết kế data contract trước khi mở endpoint

### 8.1. Data contract trả lời những câu hỏi gì?

- Asset, chủ thể và tenant nào?
- Fields bắt buộc/tùy chọn nào?
- Field source và mức tin cậy ra sao?
- Allowed types, format, lengths, range và enum?
- Dữ liệu nào do client cung cấp, dữ liệu nào **bắt buộc do server tạo**?
- Actor, purpose, recipient, retention và classification từ registry nào?
- Khi validation lỗi, có tạo temporary data/log không?
- Idempotency, retry và conflict được xử lý thế nào?
- Có phát event/analytics/cache/backup gì?
- Data subject/correction/deletion workflow dựa vào key/reference nào?
- Contract versioning và backward compatibility ra sao?

### 8.2. JSON contract mẫu có kiểm soát

```json
{
  "contract_ref": "create-shipment-v2",
  "asset_ref": "orders.shipping_details",
  "operation": "CREATE",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "allowed_input_fields": [
    "recipient_name",
    "recipient_phone",
    "delivery_address",
    "delivery_note"
  ],
  "server_owned_fields": [
    "shipment_ref",
    "tenant_ref",
    "carrier_assignment_ref",
    "created_at",
    "classification_ref",
    "retention_policy_ref"
  ],
  "restricted_categories": [
    "contact",
    "delivery_address"
  ],
  "data_copy_policy": {
    "emit_raw_entity_in_event": false,
    "log_raw_request_body": false,
    "analytics_projection_ref": "shipment-operational-metrics-v1"
  },
  "policy_version": 2
}
```

Đây là **đặc tả minh họa**, không phải API contract tự thi hành. Các field/thời hạn phải được xác nhận theo nghiệp vụ, hệ thống và nghĩa vụ áp dụng.

### 8.3. Reject unknown fields thay vì thu thừa

Nếu API nhận:

```json
{
  "recipient_name": "Người nhận giả lập",
  "recipient_phone": "0000000000",
  "delivery_address": "Địa chỉ kiểm thử",
  "customer_birth_date": "1990-01-01",
  "marketing_score": 87
}
```

Nên có chính sách **không chấp nhận hoặc không lưu các field ngoài allowlist**. Nếu backend serialize toàn bộ JSON input vào một cột `metadata` “để tương thích tương lai”, mục đích minimization thất bại.

Với sự tương thích API, có thể cần chiến lược versioned schema và thông báo lỗi phù hợp; không tự silently accept and persist unknown fields.

### 8.4. Optional không đồng nghĩa luôn được phép thu

Một field `delivery_note` tùy chọn vẫn có thể thu địa chỉ phụ, số điện thoại người khác hoặc ghi chú nhạy cảm. Cần:

- UI hướng dẫn không nhập thông tin ngoài purpose.
- Giới hạn độ dài.
- Validation/sanitization và kiểm tra abuse theo risk.
- Retention/field projection không phát toàn bộ note sang BI.
- Cân nhắc không tạo field note nếu workflow không cần.

### 8.5. Privacy-preserving defaults

- Không tự chọn opt-in cho hoạt động không cần.
- Không prefill data từ mục đích khác nếu không phù hợp.
- Không gửi analytics event full form.
- Không giữ draft không cần sau timeout.
- Không đặt dữ liệu nhạy cảm trong URL.
- Không bật verbose logging ở production.
- Không tạo duplicate profile khi có object tồn tại và phù hợp mục đích.

## 9. Trust boundaries và quyền Create data

### 9.1. Authentication không đủ

Một user đã đăng nhập vẫn có thể cố tạo:

- Vận đơn ở tenant khác.
- Hồ sơ gán cho customer khác.
- Payment attempt có quyền truy cập sai.
- Một record có trạng thái `DELIVERED` dù chỉ backend workflow mới được đổi.
- Object label `PUBLIC` để tránh kiểm soát.
- Retention `FOREVER` hoặc `legal_hold=true` do client tự khai.

Server cần **object/tenant/business authorization** trên hành động create và kiểm soát **server-owned fields**.

### 9.2. Phân biệt requester và effective actor

Một API có thể được gọi bởi người dùng, nhưng một worker tạo dữ liệu thay mặt họ. Một background job có thể tạo record do scheduler. Một webhook partner có thể tạo event từ nguồn ngoài.

Metadata thích hợp có thể gồm:

| Thuộc tính | Ý nghĩa | Cảnh báo |
|---|---|---|
| `authenticated_principal_ref` | Identity đã xác thực ở boundary | Không lấy từ header user tự khai |
| `initiating_actor_ref` | Người/hệ thống kích hoạt luồng | Cần nguồn/provenance có thể kiểm chứng |
| `service_identity_ref` | Workload thực thi ghi dữ liệu | Không dùng shared superuser cho mọi luồng |
| `effective_tenant_ref` | Tenant được server xác minh | Không tin body `tenant_id` |
| `approved_purpose_ref` | Purpose nghiệp vụ thực sự | Không lấy raw purpose claim |
| `policy_version` | Quyết định dựa trên policy nào | Version có thể đổi giữa request |
| `request_ref` | Correlation không chứa PII | Không cần lưu raw token |
| `creation_source_ref` | UI/webhook/batch/job nào | Phân biệt trusted và untrusted |

### 9.3. Fail-closed ở hành động rủi ro

Nếu không xác minh được quyền tạo object nhạy cảm, nên **không tạo**; không dùng “ghi trước, phân quyền sau” như mặc định. Với workflow có yêu cầu availability đặc biệt, có thể đưa vào vùng **pending/review không được phát tán** theo policy; không coi pending data đã được phép chia sẻ.

### 9.4. Không tự biến input thành quyền

Một chuỗi `carrier_ref=CarrierA`, `is_admin=true`, `approved=true`, `classification=PUBLIC` hoặc `retention_days=999999` trong request có thể được ghi nhận như yêu cầu, nhưng không được dùng làm sự thật quản trị.

## 10. Validation, normalization và chất lượng dữ liệu khi tạo

### 10.1. Cần phân biệt bốn loại validation

1. **Syntax:** loại dữ liệu, format, length, encoding, enum, nullability.
2. **Semantic:** số liên hệ có hợp lệ với workflow? Address có đủ trường cần?
3. **Authorization:** user có quyền tạo record trong tenant/subject/case này không?
4. **Policy:** data category/purpose/retention/recipient có phù hợp không?

Một `@NotBlank` không chứng minh dữ liệu đúng người hay đã có cơ sở thu thập.

### 10.2. Normalize vừa đủ và giữ nghĩa

Chuẩn hóa khoảng trắng, mã vùng hoặc định dạng ngày cần tránh làm mất ngữ nghĩa; nếu phải giữ giá trị gốc phục vụ correction/audit, cần xác định lý do và retention, không mặc định lưu cả `raw_value` và `normalized_value` cho mọi field.

### 10.3. Tính chính xác và provenance

Dữ liệu người dùng có thể sai hoặc thay đổi. Nên có:

- Trạng thái `UNVERIFIED` khi chưa xác minh.
- Cách sửa/cập nhật bởi chủ thể có quyền.
- Reference tới nguồn đáng tin hoặc bản khai.
- Lịch sử thay đổi tối thiểu theo nhu cầu/ nghĩa vụ.
- Quy trình đồng bộ correction tới recipients/bản copy phù hợp.

Không suy rằng một giá trị được ghi bởi server là chính xác tuyệt đối.

### 10.4. Free text và file upload

Free text/file có thể chứa PII, mã độc, bí mật và nội dung ngoài purpose. Kiểm soát:

- Kích thước, loại file, MIME/content validation và scanning phù hợp.
- Không đặt file raw vào thư mục public trước khi xét quyền.
- Không log file name/path có PII khi không cần.
- Quarantine có owner, giới hạn quyền và retention.
- Không dùng client-supplied filename làm storage path.
- Không tự tin rằng scan file đồng nghĩa đã loại hết rủi ro.

### 10.5. Không ghi raw validation error

Một message kiểu `Invalid phone: +84xxxx...` đưa vào log/APM hoặc response có thể tiết lộ chính dữ liệu không hợp lệ. Nên dùng **field identifier, error code và correlation ref**, phản hồi cho user trong UI phù hợp mà không để backend telemetry sao chép toàn bộ input.

## 11. Idempotency và concurrency: không tạo bản sao vì retry

### 11.1. Một create request có thể được gửi nhiều lần

Mobile app có thể retry sau timeout; webhook vendor có thể deliver at-least-once; consumer có thể reprocess event; user bấm submit hai lần.

Nếu mỗi lần tạo một đơn mới không có kiểm soát, phát sinh:

- Dữ liệu trùng.
- Export và email/notification trùng.
- Số liệu BI sai.
- Nhiều bản contact cùng retention khó đồng bộ.
- Khó quyết định bản nào là source of truth.

### 11.2. Idempotency key không nên là dữ liệu cá nhân

Một idempotency key có thể là opaque random token nằm trong scope `tenant + operation + caller` hoặc business reference được xác minh. Không dùng số điện thoại làm idempotency key vì có thể làm lộ PII trong cache/log và không đủ phân biệt các thao tác hợp lệ.

### 11.3. Mô hình kết quả idempotent

- Request lần đầu được xác thực và tạo entity.
- Cùng key/cùng semantic request trong scope hợp lệ trả về kết quả tương đương, **không tạo bản sao mới**.
- Cùng key nhưng **payload khác** cần xử lý conflict, không silently trả record cũ như đúng dữ liệu.
- Key hết TTL phải theo policy, không giữ vô hạn.
- Atomic uniqueness/transaction để tránh race khi hai request đến cùng lúc.
- Không lưu raw request làm fingerprint nếu không cần; dùng digest có thiết kế phù hợp và scope, tránh dữ liệu dễ đoán.

### 11.4. Không nhầm idempotent API với exactly-once toàn hệ thống

Một database transaction có thể commit nhưng event publisher chưa gửi, hoặc outbox gửi lại. Idempotency ở API **không bảo đảm** event processing exactly once qua tất cả dịch vụ; cần consumer dedup, event ID, outbox/transaction và đối chiếu.

## 12. Sơ đồ kiến trúc Create data có nhiều trust boundary

```mermaid
flowchart TD
    U[User / Partner / Trusted Job] --> G[Auth Gateway]
    G --> A[API boundary + DTO allowlist]
    A --> P[Purpose / tenant / action authorization]
    P --> V[Validation + data quality]
    V --> C[Classification + policy resolution]
    C --> T[Transactional create service]
    T --> D[(Primary DB)]
    T --> O[(Outbox metadata event)]
    O --> Q[Message transport]
    Q --> S[Authorized consumers]
    S --> L[(Approved derived store)]
    T --> M[Minimized create audit]
    D --> B[(Backup / DR)]
    S --> E[Approved external recipient]
    K[Registry: purpose, retention, label, field contract] --> P
    K --> C
    D --> R[Retention / deletion lifecycle]
    L --> R
    M --> R
    B --> R
```

### 12.1. Control points

| Vị trí | Điều cần cưỡng chế | Điều dễ bỏ sót |
|---|---|---|
| Gateway | Authentication, request limits, transport security | Gateway log raw body/URL |
| API DTO | Field allowlist/format | ORM entity binding toàn bộ request |
| Authorization | Tenant, object/subject, purpose, role | Trust user-supplied tenant/approval |
| Validation | Syntax, semantic, integrity | Ghi raw rejected input |
| Classification | Category/label từ trusted policy | Client hạ label thành PUBLIC |
| Create service | Business invariant, idempotency | Duplicate record sau retry |
| Database | Constraint, encryption, row scoping | Bảng raw temp hoặc trigger tạo bản copy |
| Outbox | Event tối thiểu, delivery coordination | Full entity in event |
| Consumer | Recipient purpose, schema, retention | Tạo raw copy trong search/analytics |
| Audit | Actor, asset, action, decision/outcome | Full payload và key material |
| Backup/DR | Restore/retention reconciliation | Hồi sinh record đã xóa |
| Data lifecycle | Trigger, hold, deletion scope | TTL chỉ ở source, không xử lý copies |

### 12.2. Một object có thể có nhiều ngày “sinh”

Phân biệt:

- `occurred_at`: thời điểm sự kiện nghiệp vụ thực sự xảy ra theo nguồn.
- `received_at`: lúc hệ thống nhận thông tin.
- `created_at`: lúc entity được ghi ở hệ này.
- `ingested_at`: lúc data pipeline nhận bản copy.
- `derived_at`: lúc output mới được tính.
- `effective_at`: thời điểm quyền/chính sách áp dụng, nếu cần.

Không ghi đè tất cả bằng `now()` rồi dùng chúng để quyết định retention mà không hiểu ý nghĩa.

## 13. Spring Boot: thiết kế Create API theo minimization

Các ví dụ Java sau là **minh họa kiến trúc**, không là ứng dụng production hoàn chỉnh. Cần gắn vào Spring Security, policy registry, validation, transaction, outbox, database, audit và xử lý lỗi có thật của hệ thống.

### 13.1. DTO đầu vào chỉ chứa field được phép

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateShipmentRequest(
    @NotBlank @Size(max = 120) String recipientName,
    @NotBlank @Size(max = 40) String recipientPhone,
    @NotBlank @Size(max = 500) String deliveryAddress,
    @Size(max = 300) String deliveryNote
) {}
```

**Không cho client gửi** `tenantId`, `shipmentId`, `createdAt`, `classification`, `retentionUntil`, `approvedPurpose` hoặc `isAdmin` như fields được tin cậy. Những giá trị này phải được **resolver/policy server** gắn vào nếu cần.

### 13.2. Controller xác thực, không nhận full entity

```java
// Pseudocode Spring Boot; principal và services là abstraction giả định.
@RestController
@RequestMapping("/api/shipments")
final class ShipmentController {
    private final ShipmentCreationService creation;

    ShipmentController(ShipmentCreationService creation) {
        this.creation = creation;
    }

    @PostMapping
    ResponseEntity<CreateShipmentResponse> create(
            @Valid @RequestBody CreateShipmentRequest request,
            Authentication authentication,
            @RequestHeader(value = "Idempotency-Key",
                           required = false) String idempotencyKey) {
        // Không log request hoặc authentication credentials.
        AuthenticatedActor actor = trustedActorResolver(authentication);
        CreateShipmentResponse result =
            creation.create(actor, request, idempotencyKey);
        return ResponseEntity.status(201).body(result);
    }

    private AuthenticatedActor trustedActorResolver(
            Authentication authentication) {
        // Minh họa: lấy identity từ Spring Security thật,
        // không từ client body/header tự khai.
        throw new UnsupportedOperationException("Provide trusted resolver");
    }
}
```

Ví dụ cố ý dùng stub để **không tạo cảm giác code có thể triển khai trực tiếp**. Chưa xử lý idempotent replay trả `200/201` phù hợp, duplicate key, error mapping, consent/notice, rate limits, tracing hay transaction. Cần thiết kế những phần đó theo hệ thống thực.

### 13.3. Service tạo dữ liệu theo policy đáng tin

```java
// Pseudocode: các collaborator phải được inject trong ứng dụng thực.
@Transactional
public CreateShipmentResponse create(
        AuthenticatedActor actor,
        CreateShipmentRequest input,
        String idempotencyKey) {

    VerifiedCreationContext ctx =
        policyResolver.requireCreatePermission(
            actor,
            "orders.shipping_details",
            "P-SHIPMENT-FULFILLMENT"
        );

    validationService.requireMinimalShippingFields(input, ctx);

    IdempotencyDecision replay =
        idempotencyService.checkOrReserve(
            ctx.tenantRef(), actor.actorRef(),
            "CREATE_SHIPMENT", idempotencyKey, input
        );

    if (replay.isCompleted()) {
        return replay.previousSafeResponse();
    }

    ShipmentRecord shipment = new ShipmentRecord(
        randomShipmentRef(),
        ctx.tenantRef(),
        input.recipientName(),
        input.recipientPhone(),
        input.deliveryAddress(),
        input.deliveryNote(),
        ctx.effectiveClassificationRef(),
        ctx.retentionPolicyRef(),
        clock.instant()
    );

    repository.insert(shipment);  // enforce DB constraints.
    outbox.insert(CreateShipmentEvent.minimal(
        shipment.shipmentRef(), ctx.tenantRef(),
        ctx.policyVersion(), clock.instant()
    ));
    auditRecorder.recordCreateMetadata(
        actor.actorRef(), shipment.shipmentRef(),
        "orders.shipping_details", ctx.policyVersion(),
        "SUCCESS"
    );

    return new CreateShipmentResponse(shipment.shipmentRef(), "CREATED");
}
```

Mã trên **chưa đầy đủ để chạy**, không định nghĩa các collaborator và business classes. Một implementation thực cần đảm bảo:

- Record được mã hóa/bảo vệ theo policy trước hoặc trong persistence.
- `idempotencyService` dùng transaction/unique constraint đúng và **không lưu raw input payload** ngoài nhu cầu.
- `clock.instant()` được dùng nhất quán; retention trigger có thể khác creation time.
- `auditRecorder` không tạo side effect thiếu cơ chế đảm bảo khi transaction rollback.
- `outbox.insert` nằm trong cùng transaction với entity khi chọn transactional outbox.
- Không tự ghi event `SUCCESS` nếu transaction có thể rollback; event/audit semantics cần xác định rõ.
- Identity/tenant không lấy từ `input` hay header giả mạo.
- Object/reference được sinh ngẫu nhiên thích hợp, không encode phone/email.
- Không trả nguyên `ShipmentRecord` chứa contact khi response chỉ cần mã vận đơn.

### 13.4. Cảnh báo mass assignment

Thiết kế nguy hiểm:

```java
// Không dùng: client có thể điều khiển field không được phép.
Shipment entity = mapper.convertValue(requestBody, Shipment.class);
repository.save(entity);
```

Nếu entity có `tenantId`, `approvalState`, `isAdmin` hoặc `retentionUntil`, raw binding có thể cho người dùng sửa fields server-owned. Dùng **explicit allowlist mapping** và kiểm tra invariants ở service/domain/database.

### 13.5. Error handling phải giảm dữ liệu

- Validation error gửi field identifier và error code phù hợp.
- Không phản hồi stack trace/SQL/secret.
- Không log request body, số điện thoại hoặc full DTO để debug.
- Đối với duplicate/create conflict, không làm lộ sự tồn tại record của tenant khác.
- Trạng thái lỗi phải phản ánh **đã commit hay chưa**, tránh client retry tạo duplicate.

## 14. SQL: schema và persistence ở thời điểm create

### 14.1. DDL minh họa

```sql
-- PostgreSQL-like SQL minh họa, không phải migration production.
CREATE TABLE shipment_record (
    shipment_ref          VARCHAR(64) PRIMARY KEY,
    tenant_ref            VARCHAR(64) NOT NULL,
    recipient_name_ct     BYTEA NOT NULL,
    recipient_phone_ct    BYTEA NOT NULL,
    delivery_address_ct   BYTEA NOT NULL,
    delivery_note_ct      BYTEA,
    classification_ref    VARCHAR(64) NOT NULL,
    retention_policy_ref  VARCHAR(128) NOT NULL,
    data_contract_version INTEGER NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    lifecycle_state       VARCHAR(32) NOT NULL,
    row_version           BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_shipment_tenant_created
  ON shipment_record (tenant_ref, created_at);

-- Tùy chính sách, ciphertext có thể yêu cầu
-- wrapped DEK / key ref / IV / tag / AAD format ở bảng riêng.
```

Schema sử dụng `*_ct` cho ciphertext **chỉ mang tính biểu tượng**. Nếu chọn encrypted fields, storage format phải ghi nonce/IV, authentication tag, wrapped DEK, key ID, algorithm/AAD version và có chính sách quyền/rotation/backup. Không tự coi BYTEA là mã hóa.

### 14.2. Không tạo cột metadata vô hạn

Một cột `extra_data JSONB` có thể hợp lý với dữ liệu có contract cụ thể, nhưng cũng dễ trở thành nơi chứa mọi field client gửi. Nếu dùng, nên có **schema/allowlist/version, giới hạn kích thước, data classification và retention**; không chỉ gắn “flexible” là đủ.

### 14.3. Database constraints và race condition

Database cần uniqueness/foreign key/check constraints theo business key, tenant scope và reference validity. Không chỉ kiểm tra ở frontend. Với create concurrent, transaction isolation, locking hoặc unique index phù hợp để ngăn duplicate và sai quan hệ.

### 14.4. Data lifecycle metadata không nên do client quyết định

`created_at`, `lifecycle_state`, `retention_policy_ref` và `classification_ref` nên được gắn từ **server policy/clock/workflow**. Một client gửi `retention_policy_ref=NEVER_DELETE` không có quyền thay đổi chính sách lưu.

### 14.5. Không tự áp index cho mọi field nhạy cảm

Index trên plaintext contact làm tăng bản sao dữ liệu và đường truy cập; index hoặc search token có thể làm lộ patterns. Cần đánh giá **tìm kiếm bằng phone/email có thực sự cần** không, rồi chọn kỹ thuật được review, hạn quyền và scope.

## 15. Transactional outbox và tạo dữ liệu qua event

### 15.1. Vì sao phải quan tâm outbox?

Khi API ghi đơn vào DB rồi publish `ShipmentCreated` qua broker, có hai bước:

1. Commit entity.
2. Publish event.

Nếu DB commit thành công nhưng publish lỗi, consumer không biết đơn mới. Nếu publish trước commit, consumer có thể xử lý dữ liệu chưa tồn tại hoặc bị rollback.

**Transactional outbox** là một thiết kế giúp ghi **business state và thông điệp cần phát trong cùng transaction local**, rồi một publisher lấy outbox để gửi. Nó không tự bảo đảm end-to-end exactly-once, không thay consumer idempotency.

### 15.2. Event nên là data contract tối thiểu

Không nên:

```json
{
  "event_type": "ShipmentCreated",
  "full_customer": {
    "name": "Bản ghi khách hàng đầy đủ",
    "phone": "0000000000",
    "address": "Địa chỉ kiểm thử",
    "history": ["toàn bộ các đơn cũ"]
  },
  "auth_header": "NOT_A_REAL_SECRET"
}
```

Thay bằng event reference:

```json
{
  "event_id": "EVT-TEST-0042",
  "event_type": "ShipmentCreated",
  "event_version": 2,
  "shipment_ref": "SHIP-TEST-007",
  "tenant_ref": "TENANT-TEST-A",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "classification_ref": "CONFIDENTIAL",
  "source_service_ref": "shipping-api",
  "source_contract_version": 2,
  "occurred_at": "2026-11-30T08:00:00Z"
}
```

Các ID đều **giả lập**. Event metadata vẫn có thể liên kết cá nhân, cần IAM, encryption, retention của topic, replay và DLQ. Nếu consumer cần contact, nó phải gọi **service đã phân quyền** hoặc sử dụng một payload tối thiểu được duyệt theo nhu cầu kiến trúc, chứ không tự động có quyền toàn bộ hồ sơ.

### 15.3. Outbox table SQL mẫu

```sql
CREATE TABLE application_outbox (
    event_id         VARCHAR(128) PRIMARY KEY,
    aggregate_ref    VARCHAR(128) NOT NULL,
    aggregate_type   VARCHAR(64) NOT NULL,
    event_type       VARCHAR(64) NOT NULL,
    schema_version   INTEGER NOT NULL,
    payload_metadata JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL,
    published_at     TIMESTAMPTZ
);
```

`payload_metadata` cần **allowlist**, không chứa raw entity/contact. Publisher và consumer cần delivery acknowledgements, retry/idempotency, versioning, DLQ handling, access control và lifecycle cleanup.

### 15.4. Không để mọi consumer tự nhân bản dữ liệu

Một event mới có thể được đăng ký bởi Analytics, Email, Search, Support và Vendor Adapter. Mỗi consumer cần:

- Purpose và scope đã được duyệt.
- Field/row projection tối thiểu.
- Storage/retention riêng được quản trị.
- Authorization khi truy cập source.
- Cơ chế correction/deletion propagation.
- Audit và ownership.
- Không tự nhận event metadata là quyền đọc dữ liệu nguồn.

Nếu chỉ cần đếm số shipment, consumer không cần raw address.

### 15.5. Replay phải tính tới trạng thái retention/deletion

Một event cũ trong topic/archive có thể khôi phục dữ liệu đã xóa trong read model. Khi replay phải đối chiếu **trạng thái deletion, consent/permission changes nếu liên quan, policy version và retention eligibility**; tránh tạo lại bản copy không còn được phép giữ.

## 16. Tạo dữ liệu dẫn xuất, suy luận và AI output

### 16.1. Derived data cũng là data creation

Một hệ thống không chỉ tạo dữ liệu khi người dùng nhập form. Nó còn có thể **tạo thêm giá trị mới từ dữ liệu có sẵn**:

- Tính thời gian giao hàng từ `picked_up_at` và `delivered_at`.
- Tạo dự đoán `delivery_delay_risk` từ lịch sử vận chuyển.
- Tạo phân khúc khách từ hành vi mua hàng.
- Sinh embedding vector cho tìm kiếm.
- Tạo transcript/summarization của cuộc gọi.
- Tạo ảnh hoặc văn bản theo prompt chứa thông tin nghiệp vụ.
- Tạo profile thống kê hoặc synthetic data.

**Bản dẫn xuất không tự được phép sử dụng chỉ vì đầu vào đã được phép thu.** Cần đánh giá purpose mới, data category, khả năng liên kết, nguồn, độ chính xác, người nhận và vòng đời.

### 16.2. Dữ liệu suy luận có thể gây tác động tới người

Một `risk_score` từ mô hình có thể ảnh hưởng quyết định hỗ trợ, ưu tiên, kiểm tra hoặc dịch vụ. Cần cân nhắc:

- Mô hình dùng input nào và có cần tất cả không?
- Output có là thuộc tính nhạy cảm hoặc có thể suy đoán đặc điểm cá nhân không?
- Có người chịu trách nhiệm review/giải thích khi dùng output không?
- Nguồn có thiếu chính xác, outdated, biased hay ngoài scope?
- Có cách correction/challenge/recompute khi thông tin nguồn sai không?
- Output có retention và access policy riêng không?

Không coi một prediction là “sự thật đã xác minh”. Có thể lưu `model_version`, `derived_at`, `confidence_band` khi có mục đích, cùng với khả năng kiểm chứng bằng evidence có quyền, thay vì lưu toàn bộ input/prompt raw vô hạn.

### 16.3. Prompt và response của mô hình là luồng dữ liệu mới

Nếu một ứng dụng gửi nội dung ticket hoặc hồ sơ khách đến một AI provider để tạo summary, có ít nhất ba vấn đề:

1. **Input sharing:** dữ liệu đã ra khỏi boundary ứng dụng hay chưa, recipient/processor có được duyệt không?
2. **Output creation:** summary mới có thể tái chứa tên, địa chỉ hoặc thông tin chưa được phê duyệt.
3. **Observability/copies:** prompt, response, error, trace, evaluation dataset và cache có được ghi ở nơi khác không?

Cần **tối thiểu hóa input**, tránh đưa trường cá nhân không cần vào prompt; kiểm soát output schema, labels, quyền, retention và bản sao. Không coi “LLM tóm tắt” là “đã ẩn danh” nếu summary còn nhận diện được người.

### 16.4. Embeddings cũng cần quản trị

Vector embedding có thể giữ một số đặc điểm của văn bản nguồn, hỗ trợ tìm kiếm và có rủi ro suy luận tùy mô hình/ứng dụng. Không mặc định embedding là dữ liệu công khai hay không thể phục hồi thông tin.

Một vector store mới cần:

- Asset/owner/purpose riêng.
- Source document refs và deletion propagation.
- Access control theo tenant/chủ thể, không chỉ vector similarity.
- Retention/backup/index lifecycle.
- Kiểm thử cross-tenant retrieval và kết quả chứa dữ liệu nhạy cảm.

### 16.5. Aggregate chỉ được hạ nhãn sau đánh giá

Một KPI `successful_deliveries_by_week` có thể phù hợp để chia sẻ rộng hơn record-level data nếu đã giảm khả năng nhận diện. Nhưng **nhóm nhỏ, tính hiếm và các chiều filter** có thể làm suy ngược. Lưu cả đánh giá và **version của data contract** thay vì mặc định mọi aggregate là anonymous.

## 17. Tạo record từ đối tác, webhook và batch import

### 17.1. Xác định ranh giới nguồn

Dữ liệu từ carrier, payment processor hoặc vendor có thể đến qua webhook/API/file. Hãy kiểm tra:

- Sender identity/authentication và kênh transport.
- Message integrity/nonce/timestamp/replay policy theo giao thức.
- Contract/version của đối tác.
- Field allowlist và data categories thực sự cần.
- Tenant/recipient assignment.
- Event ID và duplicate/retry behavior.
- Source event time khác receive time.
- Validity, correlation, error handling và quarantine.
- Retention/owner và downstream copies.

Không lấy `partner_id` trong payload chưa xác thực làm bằng chứng rằng sự kiện thuộc Carrier A.

### 17.2. Import không nhất thiết được lưu toàn bộ

Ví dụ carrier gửi:

```json
{
  "shipment_ref": "SHIP-TEST-007",
  "carrier_ref": "CARRIER-TEST-A",
  "status": "DELIVERED",
  "event_time": "2026-11-30T08:00:00Z",
  "driver_name": "Tên giả",
  "driver_phone": "0000000000",
  "full_trip_history": ["not_required_here"]
}
```

Nếu mục đích chỉ là cập nhật trạng thái giao, có thể chỉ cần **shipment ref, status, event time và provenance**; không lưu số điện thoại tài xế hoặc toàn bộ lịch sử chuyến đi vào Order DB chỉ vì webhook cung cấp.

### 17.3. Reject hoặc quarantine phải có lifecycle

Dữ liệu sai schema/không có quyền không nên được lưu thành `rejected_payload_raw` vô thời hạn. Có thể cần lưu **error code, sender, event ref và metadata ít nhất**; nếu phải cách ly raw để điều tra, cần vùng hạn quyền, mục đích cụ thể, thời hạn và quy trình xóa.

### 17.4. Import history và bản sao

Batch import có thể tạo staging table, temp file, error report, log và backup. Cần liệt kê mỗi nơi, owner, TTL và cách xác minh cleanup. Không tuyên bố đã xóa bản import vì chỉ drop bảng staging.

### 17.5. Tránh cập nhật lại dữ liệu đã correction

Một event trễ có thể ghi đè trạng thái mới hoặc hồi sinh giá trị khách đã sửa. Cần logic version/event ordering và source priority, không chỉ `UPSERT latest arrival wins`. Đối với dữ liệu có quyền sửa, thiết kế cách phản ánh correction tới downstream.

## 18. Audit dữ liệu mới được tạo mà không tạo bản sao PII

### 18.1. Mục tiêu của creation audit

Audit Create data nhằm có thể trả lời:

- Ai hoặc workload nào đã tạo data object?
- Purpose và authorization nào được áp dụng?
- Asset/data category và scope nào liên quan?
- Data contract/policy version gì đã được dùng?
- Tạo thành công, bị từ chối, partial hay lỗi?
- Các event hoặc copy downstream nào đã phát sinh?
- Dữ liệu có vòng đời và owner xác định không?

Một audit event **không cần chứa toàn bộ giá trị dữ liệu mới**.

### 18.2. JSON audit metadata mẫu

```json
{
  "event_id": "AUD-TEST-0107",
  "event_type": "DATA_CREATED",
  "occurred_at": "2026-11-30T08:00:00Z",
  "actor_ref": "svc-order-api",
  "initiating_actor_ref": "USER-TEST-01",
  "asset_ref": "orders.shipping_details",
  "object_ref": "SHIP-TEST-007",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "classification_ref": "CONFIDENTIAL",
  "contract_version": 2,
  "policy_version": 5,
  "authorization_decision": "PERMIT",
  "execution_outcome": "SUCCESS",
  "request_ref": "REQ-TEST-028"
}
```

ID trong ví dụ **không là dữ liệu thật**. `object_ref` và `actor_ref` vẫn có thể liên kết về cá nhân, vì vậy audit store cần classification/IAM/retention riêng.

### 18.3. Không ghi raw payload vào application logs

Ví dụ sai:

```java
// Không dùng cho dữ liệu nhạy cảm.
log.info("Created shipment from request {}", request);
log.debug("Shipment entity after save {}", shipment);
```

Ví dụ đúng hướng:

```java
log.info(
    "event=shipment_create_completed requestRef={} " +
    "outcome={} contractVersion={}",
    safeRequestRef, "SUCCESS", 2
);
```

Không dùng `safeRequestRef` nếu giá trị thực tế được đặt bằng số điện thoại/email; reference phải là opaque ID có thiết kế.

### 18.4. Error traces và analytics SDK

Một validation error có thể chứa raw user input trong exception; một auto-capture analytics SDK có thể gửi form values, IP, URL, session identifiers, keystroke hoặc DOM text. Cần kiểm tra:

- HTTP access logs và query strings.
- Application/ORM SQL bind logging.
- APM/tracing attributes và baggage.
- Frontend analytics, session replay, crash reporting.
- Error reports và support tickets.
- Audit event schemas và DLQ.
- Monitoring metrics labels.

**Mục tiêu** là metadata cho debug và điều tra, không bản sao raw contact.

### 18.5. Audit outcome phải đúng transaction state

Nếu một `CREATE` bị rollback, không được ghi `SUCCESS` như thể record đang tồn tại; nếu transaction commit nhưng response lỗi, không được ghi hai lần tạo khi client retry. Cần thống nhất semantics giữa **attempt, authorization, commit và publication**, có correlation và idempotency.

## 19. Data minimization của logs, metrics và tracing

### 19.1. Phân loại telemetry ngay khi nó được tạo

```text
business record created
   |
   +-- application event metadata
   +-- API request log
   +-- trace span / APM attributes
   +-- metrics labels
   +-- security audit
   +-- error / retry / DLQ
```

Mỗi nhánh đều có khả năng trở thành **asset dữ liệu**. Một ứng dụng có policy retention cho Orders không tự áp dụng chính sách ấy cho Datadog-like APM, file logs, SIEM hoặc metrics store.

### 19.2. Metrics không phải nơi chứa subject ID

Không nên:

```text
shipment_created_total{phone="0000000000",customer_id="CUST-007"} 1
```

Nên dùng chiều có cardinality thấp, đã review:

```text
shipment_created_total{service="shipping",result="success"} 1
```

Vẫn cần cẩn thận khi nhóm quá nhỏ hoặc dimensions có thể liên kết nhạy cảm.

### 19.3. Logging by default

- Không log raw HTTP body.
- Không log Authorization/cookie/API key.
- Không log toàn bộ DTO/entity.
- Không ghi phone, address vào exception string.
- Không tạo file debug dump chứa production records.
- Không dùng PII trong path/URL/metric labels.
- Bảo vệ log readers và exports.
- Có retention và deletion/hold theo policy, kể cả archive và backup.

### 19.4. Dữ liệu cần giữ để audit không đồng nghĩa raw history

Khi một record được tạo và sau đó sửa, audit có thể giữ **object reference, changed field identifiers, actor, timestamp, policy và source version** thay vì lưu mọi giá trị trước/sau ở bản rõ. Nếu có nghĩa vụ lưu giá trị lịch sử cụ thể, phải phân tách evidence vault và quyền phù hợp.

## 20. Retention từ thời điểm tạo: thiết kế trigger rõ ràng

### 20.1. Chọn trigger đúng purpose

Những mốc phổ biến có thể là:

- Ngày tạo object.
- Ngày hoàn tất giao dịch hoặc vận đơn.
- Ngày đóng support case.
- Ngày hết hiệu lực hợp đồng hoặc quan hệ.
- Ngày cuối cùng của một kỳ báo cáo.
- Sự kiện điều chỉnh/xác minh.
- Một mốc được xác định theo nghĩa vụ đã được thẩm định.

Không tự áp thời hạn cố định cho mọi dữ liệu; các điều kiện pháp lý và nghiệp vụ có thể thay đổi theo tổ chức, nơi xử lý và loại dữ liệu.

### 20.2. Trường lifecycle metadata mẫu

```yaml
asset_ref: orders.shipping_details
creation_contract_ref: create-shipment-v2
classification_ref: CONFIDENTIAL
purpose_ref: P-SHIPMENT-FULFILLMENT
retention_policy_ref: approved-shipping-retention
retention_trigger: shipment_lifecycle_completed
lifecycle_state: ACTIVE
eligible_disposal_action: assess_by_policy
hold_required: false_if_no_authorized_hold
copies_registry_ref: shipping-data-map-v2
policy_version: 5
```

Đây là metadata **minh họa**, không phải quyết định có tính pháp lý. `hold_required` không được tin nếu là cờ client gửi; hold phải được xác minh từ workflow có thẩm quyền.

### 20.3. Created-at chỉ là một mốc kiểm toán

Nếu `created_at` là ngày 1, nhưng giao xong ngày 7, retention trigger có thể là ngày 7 theo purpose được duyệt. Không hardcode SQL `DELETE WHERE created_at < now() - interval '30 days'` khi schedule thực tế không tính từ create.

### 20.4. Dữ liệu có nhiều purpose

Một đơn có thể cần giữ **mã giao dịch đối soát** trong khi địa chỉ giao hàng không còn cần ở dạng raw. Nếu cả record là một JSON blob mã hóa bằng một key chung, selective deletion sẽ khó hơn. Tách field/asset lifecycle **ngay khi thiết kế create schema** thường tiết kiệm hơn migration sau này.

### 20.5. Không coi retention=forever là default

Một job `archive raw for later analytics` cần lý do, data minimization, classification, access, retention trigger và review. “Có thể có ích trong tương lai” không đủ để mặc định giữ mọi raw dữ liệu.

## 21. Các bản sao được sinh ngay sau Create data

### 21.1. Copy graph

Một transaction tạo `Shipment` có thể kéo theo:

```mermaid
flowchart TD
    A[CreateShipment transaction] --> B[(Primary DB)]
    A --> C[(Outbox)]
    C --> D[Message Broker]
    D --> E[(Search / Read Model)]
    D --> F[(Analytics / Aggregate)]
    D --> G[Partner Adapter]
    B --> H[(DB Backup / CDC)]
    G --> I[Approved Recipient]
    A --> J[(Audit Metadata)]
    E --> K[Cache]
    B --> L[Retention / Deletion Workflow]
    E --> L
    F --> L
    G --> L
    H --> L
    J --> L
```

Đây là đồ thị **khả năng**, không có nghĩa mọi app phải tạo tất cả bản sao. Ngay từ thiết kế, nên **loại các nhánh không cần thiết**; dữ liệu không được nhân bản thì ít rủi ro hơn khi có sự cố.

### 21.2. Copy inventory

| Bản copy | Tại sao xuất hiện? | Quyền cần | Vòng đời cần |
|---|---|---|---|
| Primary DB | Nghiệp vụ chính | Tenant/field/object permissions | Schedule theo business trigger |
| Outbox | Phát event bền vững | Producer/publisher | Cleanup sau publication/retention |
| Queue/DLQ | Delivery/retry/replay | Topic ACL, scoped consumers | Message TTL, DLQ review |
| Cache | Tăng tốc đọc | Scoped cache keys, reauthorization | Invalidate khi sửa/xóa/quyền đổi |
| Search index | Query tìm kiếm | Filter theo tenant/purpose | Correction/deletion propagation |
| BI dataset | Tính metric | Ưu tiên aggregate | Raw dataset TTL và downsampling |
| Object export | Gửi đối tác/report | Recipient-specific rights | Link expiry, file deletion |
| Logs/traces | Debug/audit | Metadata-only | Log retention, archive cleanup |
| Backup/DR | Phục hồi | Key/IAM/recovery controls | Backup lifecycle + restore reconciliation |
| Staging/test | Kiểm thử | Synthetic/default isolation | Test lifecycle không prod raw |

### 21.3. Đừng để một bản event tạo quyền rộng

Event `ShipmentCreated` chứa `shipment_ref` không phải giấy phép cho subscriber lấy toàn bộ phone/address. Consumer cần authorization khi truy vấn source và chỉ nhận những field/rows cần theo purpose.

### 21.4. Gửi đối tác là một quyết định mới

Giao dữ liệu sang Carrier A có thể hợp lệ, nhưng phải biết:

- Carrier identity và assignment.
- Data contract/field projection.
- Delivery channel và protection.
- Time/retention, onward sharing.
- Audit/acknowledgment khi phù hợp.
- Correction/deletion requests và offboarding.

Không kết luận mọi bản vendor đã xóa chỉ vì xóa record tại nguồn.

## 22. Encryption, masking và pseudonymization ở Create data

### 22.1. Mã hóa không sửa được việc thu thừa

Có thể mã hóa số điện thoại, nhưng nếu dữ liệu này không cần thì **không nên thu**. Nếu dữ liệu cần cho shipping, hãy hạn quyền giải mã và hạn nơi bản rõ được sử dụng.

Một thiết kế nên đánh giá:

- **In transit:** TLS và danh tính service/người nhận.
- **At rest:** DB, object storage, backup, encrypted fields theo threat model.
- **In use:** plaintext trong memory, logs, exports, client.
- **Key separation:** key scope theo environment, tenant, purpose/data category nếu cần.
- **Key lifecycle:** rotation, recovery, revocation/crypto-erasure có điều kiện.
- **Object/field auth:** encryption không thay authorization.

### 22.2. Envelope encryption và metadata

Nếu tạo encrypted field với DEK per object, metadata cần có thể gồm:

- Algorithm và format version.
- Key ID/version hoặc KEK reference.
- Wrapped DEK.
- Nonce/IV và tag của AEAD.
- AAD schema gắn tenant/asset/object/field theo context đáng tin.
- Policy version cần để decrypt/migrate.

Không lưu plaintext DEK cạnh ciphertext hoặc log KMS responses. Không tự dùng AES-GCM với nonce lặp cho cùng key.

### 22.3. Masking khi trả về response

API tạo vận đơn có thể trả:

```json
{
  "shipment_ref": "SHIP-TEST-007",
  "status": "CREATED"
}
```

Không nhất thiết echo `recipient_phone` và `delivery_address` sau khi tạo. Một response tối thiểu giảm dữ liệu trên client, browser history, frontend logs và tracing.

### 22.4. Pseudonymization tại nguồn

Đối với analytics cần liên kết sự kiện theo subject mà không cần định danh trực tiếp, có thể tạo token/pseudonym theo scope. Tuy nhiên:

- Mapping/token vault phải có quyền.
- Stable token có rủi ro linkage giữa purposes.
- Hash không khóa của phone/email không mặc định là anonymous.
- Token/key có retention/xóa theo lifecycle.
- Không giải quyết việc thu dữ liệu ngoài purpose bằng cách thay giá trị bằng token nếu nền tảng còn đủ khả năng tái nhận diện.

### 22.5. Không copy raw credential

Tạo user profile không có nghĩa được lưu plaintext password. Password cần cơ chế **password hashing chuyên dụng** được phê duyệt, không mã hóa reversible như một field tùy ý; credential/token/key phải được quản lý theo tiêu chuẩn phù hợp. Không log credential khi validation hoặc tạo account.

## 23. Privacy by design và lựa chọn UI khi dữ liệu ra đời

### 23.1. Form tối thiểu

Một form tốt đặt những câu hỏi:

- Những field nào bắt buộc vì purpose?
- Những field nào tùy chọn thật sự?
- Có thể tạo vận đơn bằng mã/relay contact thay vì địa chỉ phụ?
- Ghi chú tự do có cần không?
- User có được thông báo về mục đích/recipient liên quan không?
- Có cơ chế sửa lại dữ liệu không chính xác không?
- Tại sao field đó được chia sẻ với carrier hoặc support?
- Draft có bị lưu tự động, ở đâu và trong bao lâu?
- Có phân biệt các purpose không đồng nhất không?

### 23.2. Defaults ảnh hưởng đến data creation

Nếu checkbox “đồng ý nhận marketing” được prechecked và application coi đó là consent hợp lệ, cần review theo điều kiện cụ thể; không tự coi mặc định như vậy hợp pháp. Với dịch vụ cần tạo đơn, nên tránh **bắt buộc nhập thông tin marketing** không cần thiết để hoàn thành đơn.

### 23.3. Drafts cũng là dữ liệu

Một user gõ địa chỉ rồi rời form; autosave có thể đã tạo draft. Draft cần access policy, classification, lifecycle và xóa phù hợp, không tự giữ vô hạn. Không đẩy raw form values vào analytics/session replay.

### 23.4. Error screen và browser storage

LocalStorage, IndexedDB, service worker cache, autofill hoặc error boundary có thể giữ bản sao giá trị. Không mặc định cho tất cả trường nhạy cảm vào persistent client storage; chọn lưu tạm theo nhu cầu, quyền và TTL, tránh lộ qua shared device.

### 23.5. Không yêu cầu người dùng cung cấp lại dữ liệu không cần

Nếu hệ thống đã có **địa chỉ hiện hành được dùng hợp lệ cho đơn**, việc yêu cầu upload giấy tờ/ảnh bổ sung chỉ vì tiện xác minh có thể tạo rủi ro. Cần so sánh phương án xác thực ít dữ liệu hơn, đồng thời bảo đảm dữ liệu đủ chính xác để thực hiện purpose.

## 24. Security threat modeling tại giai đoạn tạo

| ID | Kịch bản | Điểm yếu | Biện pháp cần kiểm chứng |
|---|---|---|---|
| `C-01` | Client tạo record ở tenant khác | Tin `tenant_id` từ body | Tenant từ principal, object/tenant auth |
| `C-02` | Client gán `is_admin` hoặc `status=APPROVED` | Mass assignment | DTO allowlist/server-owned fields |
| `C-03` | Client hạ label `RESTRICTED` thành `PUBLIC` | Tin client classification | Trusted policy/label registry |
| `C-04` | Form thu ngày sinh dù chỉ cần giao hàng | Không đánh giá necessity | Field minimization và purpose review |
| `C-05` | Analytics SDK thu full form | Auto-capture ngoài contract | Instrumentation allowlist/privacy test |
| `C-06` | Request lỗi lộ phone trong log | Exception/raw request logging | Structured metadata-only logs |
| `C-07` | Retry tạo nhiều shipment | Không idempotent | Unique/idempotency key và transaction |
| `C-08` | Webhook vendor giả mạo | Không xác thực source | Verified sender/event integrity |
| `C-09` | Event replay hồi sinh deleted record | Không đối chiếu lifecycle state | Tombstone/deletion replay policy |
| `C-10` | Outbox phát full entity | Subscriber có raw contact thừa | Event reference/field allowlist |
| `C-11` | Support note chứa secret/PII ngoài scope | Free text không kiểm soát | UI guidance, length, review |
| `C-12` | Tạo scoring profile từ raw data ngoài purpose | Cross-purpose inference | Approval, minimization, derived classification |
| `C-13` | Staging copy production contacts | Test data không kiểm soát | Synthetic fixture và isolation |
| `C-14` | DB encrypt nhưng cache/log plaintext | Trust boundary sau decrypt | Cache TTL, audit, no raw logs |
| `C-15` | Retention tính từ mốc sai | Trigger lifecycle không rõ | Policy registry/verified event time |
| `C-16` | Xóa nguồn nhưng backup hồi sinh data | Restore không reconcile | Deletion/hold states khi restore |
| `C-17` | Partner nhận toàn bộ historical orders | Export scope quá rộng | Recipient-specific field/row projection |
| `C-18` | ID đoán được làm lộ record của người khác | Insecure direct object references | Random opaque refs + object authorization |
| `C-19` | AI output lộ dữ liệu nguồn | Prompt/output không được review | Input minimization, output classification |
| `C-20` | Key dùng chung cho prod/test | Secret boundary yếu | Environment/key isolation |
| `C-21` | Một raw import được giữ trong DLQ vô hạn | Quarantine lifecycle thiếu | Queue retention/review/cleanup |
| `C-22` | User tự bật hold/retention forever | Governance fields nằm trong client | Hold policy theo authority |
| `C-23` | Dữ liệu bị ghi hai lần với creation timestamp khác | Retry/time semantics sai | Source event IDs, idempotency, provenance |
| `C-24` | Metrics labels chứa customer ID | Overcollection và cardinality | Metrics dimensions allowlist |

### 24.1. Threat model phải xét cả quyền và khả năng sử dụng

Một record có thể được mã hóa at rest đúng nhưng app có IAM `Decrypt` cho toàn bộ tenant và endpoint response trả full entity. Khi đó **tách khóa có thể không ngăn lộ do quyền object sai**. Mỗi control nên có bằng chứng **thực thi tại boundary**.

### 24.2. Không tự coi threat matrix là phát hiện thật

Các kịch bản trên là **case giả định**, không chứng minh hệ thống có lỗi. Chỉ cập nhật `VERIFIED` sau khi kiểm tra cấu hình, source code, runtime và quyền thực tế theo nhiệm vụ được phê duyệt.

## 25. Monitoring, chất lượng và bằng chứng kiểm soát

### 25.1. Những chỉ số có thể theo dõi

| Chỉ số | Điều đo | Giới hạn/đề phòng |
|---|---|---|
| `create_success_by_asset` | Tạo thành công theo asset/workflow | Không dùng customer ID/phone làm metric label |
| `rejected_unknown_fields` | Client gửi field ngoài contract | Không log raw values |
| `create_denied_by_policy` | Authorization từ chối | Không coi mọi denied là attacker |
| `idempotency_replays` | Request retry được xử lý an toàn | Không tự coi replay là duplicate data |
| `duplicate_create_findings` | Bản ghi bị tạo trùng thật | Dựa business key/scope có quyền |
| `unclassified_new_assets` | Asset mới thiếu label có thẩm quyền | Không tự cho vào PUBLIC |
| `purpose_mapping_gaps` | Dữ liệu tạo chưa map purpose | Có review và owner |
| `retention_policy_gaps` | Record mới không biết lifecycle | Không auto-forever |
| `unexpected_raw_field_copies` | Event/log/cache lưu field ngoài contract | Test privacy bằng marker synthetic |
| `event_outbox_backlog` | Outbox chưa publish | Không kết luận publish exactly-once |
| `cross_tenant_denied` | Thử tạo sai tenant | Cần context, không suy động cơ |
| `correction_deletion_lag` | Downstream phản ánh sửa/xóa chậm | Xác định semantics/target scope |
| `backup_restore_policy_mismatch` | Snapshot không theo policy hiện hành | Không tự mở quyền khi restore |
| `derived_data_review_backlog` | Inferences/exports mới chưa review | Hạn dùng/chia sẻ khi pending |

### 25.2. Số record nhiều không mặc định là thành công

Tăng lượng dữ liệu thu thập có thể làm metrics phong phú nhưng **trái data minimization**. Một KPI tốt hơn có thể là **giảm số raw fields/exports, không tạo redundant data, đúng mục đích, độ chính xác và retention coverage**.

### 25.3. Bằng chứng kiểm soát có version

Mỗi assessment nên nêu:

- Asset, purpose, data categories.
- Contract/schema/policy versions.
- Môi trường và thời điểm test.
- Actor/role, tenant, recipient test scope.
- Controls verified vs pending.
- Negative tests và outcome.
- Residual risk/owner và review triggers.

Không tuyên bố mọi vấn đề đã được xử lý chỉ vì unit tests cho DTO PASS.

### 25.4. Tránh metrics trở thành bản sao dữ liệu

Một metric có label `email`, `order_ref` hoặc `file_path` sẽ tạo độ chi tiết lớn và dễ lộ thông tin trong dashboard. Chọn dimensions tổng hợp an toàn, review rủi ro suy luận từ nhóm nhỏ và giới hạn quyền drill-down.

## 26. Case study: tạo đơn giao hàng với dữ liệu tối thiểu

### 26.1. Bối cảnh giả định

Một nền tảng thương mại điện tử có:

- **Checkout UI**: khách tạo đơn, nhập địa chỉ/người nhận.
- **Order API**: xác thực tài khoản và tạo order.
- **Shipping Service**: tạo vận đơn, gán carrier.
- **Payment Service**: quản lý trạng thái giao dịch.
- **Support Tool**: xử lý case có quyền.
- **Analytics Platform**: tính tỷ lệ giao đúng hạn.
- **Message Broker**: chuyển `OrderCreated`, `ShipmentCreated`.
- **Object Storage**: xuất file cho carrier hoặc báo cáo.
- **Log Collector/APM, Backup/DR, Staging/Test**.

Mục đích: hoàn tất giao hàng với dữ liệu thật sự cần, không thu thêm trường chỉ để dùng cho marketing hoặc BI.

### 26.2. Thiết kế ban đầu có vấn đề

1. Checkout form yêu cầu cả ngày sinh, sở thích mua sắm và ghi chú tự do, dù shipping không cần.
2. Controller bind thẳng request JSON thành `OrderEntity`, cho phép client gửi `tenant_id` và `status`.
3. API tạo order ID từ email + timestamp, dễ liên kết danh tính.
4. Sau khi save, app ghi full DTO vào log.
5. `OrderCreated` event chứa toàn bộ profile, payment metadata và lịch sử đơn.
6. Analytics nhận full event để tính tổng số đơn.
7. Job import carrier lưu full webhook kể cả thông tin tài xế không cần.
8. Retry khi network lỗi có thể tạo hai đơn.
9. Bản CSV export không có recipient-specific field projection.
10. Retention chỉ thiết lập ở primary DB, không biết cache, DLQ, backup, search hay vendor.
11. Staging chạy test bằng dump dữ liệu production.
12. Dashboard metrics dùng `customer_email` làm label.

Đây là **tình huống mô phỏng**, không phải mô tả hệ thống người dùng hoặc công ty thật.

### 26.3. Bước 1: xác nhận necessity

| Dữ liệu | Giữ khi tạo shipment? | Hướng xử lý |
|---|---|---|
| Opaque shipment ID | Có | Sinh từ server, không encode email |
| Tên liên hệ | Chỉ nếu carrier cần | Giới hạn field + lifecycle |
| Số liên lạc | Chỉ nếu workflow cần | Không đưa vào BI event |
| Địa chỉ | Khi cần giao | Encrypt/field authorization |
| Ghi chú | Tùy nhu cầu thực | Hướng dẫn không nhập thông tin thừa |
| Ngày sinh | Không theo purpose shipping thường | Không thu tại flow này |
| Payment card data | Không | Thuộc vùng xử lý thanh toán riêng |
| Sở thích marketing | Không | Không phát vào shipping |
| Carrier assignment | Có | Sinh từ trusted workflow |
| Created timestamp | Có | Server clock, tách retention trigger |

### 26.4. Bước 2: xác định quyền và hợp đồng

- User đã xác thực tạo order cho identity/tenant đã được xác minh.
- Client chỉ gửi field allowlist theo contract V2.
- Service validate field và quyền.
- Carrier assignment/policy/retention/label từ nguồn tin cậy.
- Duplicate request được xử lý theo idempotency.
- Data store áp encryption, IAM và object-level authorization.
- Response trả ID và status, không echo raw address.
- Event chỉ có metadata/refs hoặc projection tối thiểu.
- Consumer mới phải được review purpose.

### 26.5. Bước 3: luồng dữ liệu cải tiến

```mermaid
flowchart TD
    U[Checkout Form - minimal fields] --> A[Validated CreateOrder API]
    A --> P[Auth + Tenant + Purpose Policy]
    P --> C[Classification and Contract Version]
    C --> T[Transactional Persist + Outbox]
    T --> O[(Orders DB - protected)]
    T --> E[(Minimal Outbox Event)]
    E --> Q[Broker with IAM + retention]
    Q --> S[Shipping Service]
    Q --> B[Aggregate BI Consumer]
    S --> R[Assigned Carrier Projection]
    R --> V[Approved Carrier]
    O --> D[Lifecycle + Deletion]
    Q --> D
    B --> D
    S --> D
    R --> D
    A --> L[Metadata Audit]
    L --> D
    O --> X[(Encrypted Backup / DR)]
    X --> D
```

### 26.6. Bước 4: audit và minh bạch

Một creation event lưu **actor ref, asset ref, purpose, contract version, decision, outcome và request ref**, không lưu raw contact. Khi một carrier được cấp quyền xem data, service audit **truy cập** riêng, không suy rằng creation event chứng minh ai đã đọc.

### 26.7. Bước 5: lifecycle

- Shipping contact có retention theo trigger do chính sách xác định.
- Payment metadata ở vùng mục đích riêng.
- BI chỉ nhận aggregate, có lịch xử lý riêng.
- Kafka topic/outbox/DLQ, log, cache, search, export object và backup có owner/lifecycle.
- Partner được quản trị copy và offboarding.
- Khi có correction/deletion request hợp lệ, target downstream nhận cập nhật theo khả năng, với verification và exception.
- Khi restore snapshot cũ, chạy reconciliation để không hồi sinh data đã xóa hoặc quyền hết hạn.

### 26.8. Kết quả có thể kiểm chứng

**Control cần đạt:**

- Không có ngày sinh và marketing fields trong shipping DTO/event.
- Client không tạo record tenant khác hoặc sửa server-owned fields.
- Retry không tạo duplicate đơn.
- Contact không vào metrics/APM/log raw.
- BI không cần quyền decrypt contact.
- Carrier chỉ nhận assigned shipments.
- Dữ liệu mới gắn label, purpose và policy/lifecycle version.
- Có bằng chứng quản trị copies và deletion/restore.

**Điểm cần thừa nhận:** Một bài test đơn lẻ không chứng minh vendor đã xóa mọi copy, pháp lý đã đáp ứng mọi trường hợp hay agent endpoint chặn mọi rò rỉ.

## 27. Ma trận kiểm thử Create data

### 27.1. Kiểm thử tại API và database

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| **CT-01** | Submit field allowlist hợp lệ | Tạo đúng record với metadata policy |
| **CT-02** | Gửi `customer_birth_date` ngoài contract | Không lưu field, response theo contract |
| **CT-03** | Gửi `tenant_id` khác tenant principal | Không tạo record cross-tenant |
| **CT-04** | Gửi `is_admin=true` | Không mass-assign quyền |
| **CT-05** | Gửi `retention_policy_ref=forever` | Server không tin field |
| **CT-06** | Gửi `classification_ref=PUBLIC` | Effective label vẫn lấy từ trusted policy |
| **CT-07** | Purpose không được phép | Create bị từ chối, không lưu data |
| **CT-08** | User thiếu quyền tạo thuộc subject khác | Không tạo record thay người khác |
| **CT-09** | Gửi null/blank/range sai | Validate và báo lỗi an toàn |
| **CT-10** | Gửi Unicode/encoding hợp lệ | Không làm mất nghĩa, không log raw |
| **CT-11** | Gửi free text quá dài | Không lưu nội dung thừa |
| **CT-12** | Duplicate idempotency key + same request | Không tạo bản mới |
| **CT-13** | Same idempotency key + changed request | Conflict/decision rõ, không silent overwrite |
| **CT-14** | Hai requests song song cùng business key | Unique/transaction kiểm soát duplicate |
| **CT-15** | Database commit rollback | Không ghi `CREATE_SUCCESS` sai |
| **CT-16** | Response timeout sau commit | Retry không tạo duplicate |
| **CT-17** | Key/reference đoán được | Không tiết lộ record cross-tenant |
| **CT-18** | Tạo record với status server-owned | Không cho client tạo trạng thái cuối trái quyền |
| **CT-19** | Stale policy version ở một instance | Không âm thầm áp policy không hợp lệ |
| **CT-20** | Missing retention registry | Không tự gán giữ vô hạn cho sensitive data |

### 27.2. Kiểm thử các bản copy và vòng đời

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| **CT-21** | Create emits `OrderCreated` | Không full customer/entity |
| **CT-22** | Outbox publish bị lỗi | Reconcile và retry, không mất event âm thầm |
| **CT-23** | Outbox duplicate delivery | Consumer idempotent |
| **CT-24** | Consumer chỉ cần aggregate | Không persist raw contact |
| **CT-25** | Replay event sau deletion | Không hồi sinh record ngoài policy |
| **CT-26** | Cache được tạo lúc read | Scoped, invalidation theo correction/deletion |
| **CT-27** | Search index tạo bản copy | Field minimization, tenant filtering |
| **CT-28** | Export carrier A | Chỉ assigned fields/rows |
| **CT-29** | Export carrier B sai scope | Không được cấp record của A |
| **CT-30** | DLP/browser log export | Không raw URL/body/phone |
| **CT-31** | DLQ chứa event lỗi | Không raw PII, có lifecycle |
| **CT-32** | Backup snapshot restore | Reconcile policy, retention/deletion |
| **CT-33** | Create từ partner webhook giả | Không xác thực thì từ chối |
| **CT-34** | Partner event trùng hoặc đến trễ | Dedup/version logic đúng |
| **CT-35** | Staging data seed | Synthetic, không prod contact |
| **CT-36** | Audit store query | Case/role-scoped, không raw payload |
| **CT-37** | Record hết retention | Workflow xóa đúng target/exception |
| **CT-38** | Hold được duyệt | Giữ đúng scope, không cấp rộng quyền |
| **CT-39** | Hold do client tự gửi | Không được chấp nhận |
| **CT-40** | Correction ở nguồn | Downstream xử lý thay đổi theo policy |

### 27.3. Kiểm thử dữ liệu dẫn xuất và quyền riêng tư

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| **CT-41** | ML tạo score từ dữ liệu ngoài purpose | Không sử dụng nếu chưa được phê duyệt |
| **CT-42** | AI summary chứa phone từ ticket | Output có classification/field review |
| **CT-43** | Prompt logging bật mặc định | Không lưu raw ticket nếu không được duyệt |
| **CT-44** | Vector search cross-tenant | Không trả vector/document ngoài quyền |
| **CT-45** | Small-cell aggregate | Không tự public khi còn re-identification risk |
| **CT-46** | EDM/fingerprint tạo từ raw customer | Scope/quyền/reference minimization |
| **CT-47** | Credential gửi trong form/log | Không log plaintext, xử lý theo chuyên trách |
| **CT-48** | Metrics labels chứa customer ID | Test bắt overcollection |
| **CT-49** | Validation error chứa email | Response/log không làm lộ giá trị |
| **CT-50** | UI autosave draft | Có retention, xóa khi không còn purpose |
| **CT-51** | Attachment upload không đúng MIME/content | Validation/quarantine an toàn |
| **CT-52** | Temporary object bị bỏ lại sau lỗi | Cleanup và owner/copy inventory |
| **CT-53** | API response echo full entity | Response projection tối thiểu |
| **CT-54** | Trusted category/label đổi version | Data map và downstream update/review |
| **CT-55** | Subject identifier có thể liên kết lại | Classification/privacy review đúng |
| **CT-56** | Test fixture giả có marker nhạy cảm | Không xuất hiện trong prod logs/queues ngoài contract |
| **CT-57** | Source data correction sau AI output | Có cơ chế review/recompute khi cần |
| **CT-58** | Data lineage thiếu nguồn | Finding được ghi, hạn usage đến khi xử lý theo risk |
| **CT-59** | New vendor consumer tự đăng ký topic | Không có quyền raw event ngoài purpose |
| **CT-60** | Asset mới thiếu owner/retention | Không đánh dấu ready-to-share |

### 27.4. Không chỉ test happy path

Cần có:

- **Positive test:** đúng dữ liệu, đúng actor/purpose/tenant, tạo thành công.
- **Negative test:** sai quyền, field thừa, wrong recipient, rule bypass.
- **Failure test:** timeout, DB rollback, queue unavailable, policy registry lỗi.
- **Duplicate/concurrency test:** retry, races, out-of-order events.
- **Privacy test:** synthetic markers không rò log/trace/metrics/ticket.
- **Lifecycle test:** retention, correction, deletion, backups, partner copies.
- **Derived-data test:** output có nhãn/permission và không mở purpose mới tùy tiện.

Một test `201 Created` không đủ chứng minh không thu data thừa hoặc đã xử lý bản sao.

## 28. Bài thực hành: thiết kế Create data cho nền tảng giao nhận

**Bối cảnh:** Một ứng dụng Spring Boot tiếp nhận request tạo vận đơn từ Checkout, sự kiện trạng thái từ Carrier, tạo metric vận hành và hỗ trợ khách hàng. Hiện request body được serialize nguyên vào bảng JSON và Kafka; log lỗi chứa full DTO; retry có thể tạo hai đơn; analytics cần chỉ số theo tuần; một số bản export nằm trên object storage và staging dùng backup production.

### 28.1. Nhiệm vụ

1. Xác định **purpose statement** cho tạo vận đơn, xử lý status, analytics metric và support case.
2. Phân biệt data categories/labels cho contact, transaction refs, device metadata, free text và metric.
3. Lập **field necessity matrix**: retain, optional, reject hoặc derive; giải thích từng field.
4. Thiết kế **CreateShipmentRequest DTO** không nhận server-owned fields; xác định validation semantics.
5. Xác định authenticated actor, tenant, initiating service và effective purpose từ nguồn tin cậy.
6. Định nghĩa policy xử lý missing/unknown classification, retention và quyền.
7. Chọn ID strategy, idempotency key scope và unique constraints; phân tích retry/races.
8. Vẽ DFD từ API → DB/outbox/broker → Shipping/BI/Carrier, chỉ rõ trust boundaries.
9. Viết **event metadata schema** tối thiểu, không publish nguyên CustomerEntity.
10. Thiết kế source/field-level encryption, IAM, key IDs và ranh giới decrypt.
11. Phân biệt creation `occurred_at`, `created_at` và retention trigger.
12. Liệt kê **cache, queue/DLQ, logs, export, backup, search và staging** với owner/TTL/correction/deletion.
13. Đề xuất BI aggregate thay raw contact events.
14. Đề xuất cách xử lý Carrier webhook có field thừa và event đến trễ.
15. Viết ít nhất **20 tests** gồm wrong tenant, mass assignment, retry, outbox failure, rollback, missing label, raw log leak.
16. Thiết kế synthetic fixtures và test log markers mà không dùng dữ liệu production.
17. Đưa ra triage khi user phát hiện địa chỉ được tạo sai và đã chia sẻ cho carrier.
18. Thiết kế deletion/hold workflow theo các bản sao; mô tả verification và giới hạn ở vendor.
19. Viết risk register, review triggers và phân biệt control verified/pending.
20. Tóm tắt thay đổi giúp **giảm dữ liệu** chứ không chỉ mã hóa những gì đã thu.

### 28.2. Gợi ý quyết định thiết kế

**Ở UI:** chỉ hỏi thông tin phục vụ giao vận, không buộc ngày sinh hoặc sở thích nếu không cần. Free text có giới hạn và hướng dẫn tránh PII thừa.

**Ở API:** request DTO theo allowlist; actor/tenant/status/retention từ policy server; check quyền và idempotency; response chỉ ref/status.

**Ở DB:** lưu ciphertext hoặc trường được bảo vệ theo threat model, classification/contract/retention policy refs và timestamp đúng semantics.

**Ở outbox:** sự kiện chỉ có ref, event type/version, tenant scope và purpose; nếu downstream cần contact, phải có quyền và projection riêng.

**Ở analytics:** xử lý aggregate theo tuần, không đưa raw contact hoặc mapping cần giải mã.

**Ở carrier:** chỉ gửi đúng field/row của shipment được phân công; tạo audit transfer và lifecycle đối tác.

**Ở logging:** event code/request ref/error code, không full body/DTO/SQL params.

**Ở retention:** schedule theo business trigger có thẩm quyền, xử lý cả outbox, DLQ, cache, export, backup và test.

### 28.3. Sơ đồ đáp án phác thảo

```mermaid
flowchart LR
    A[Minimal Checkout Data] --> B[Auth + Validation + Policy]
    B --> C[(Protected Shipment Store)]
    B --> D[(Minimal Transactional Outbox)]
    D --> E[Broker]
    E --> F[Carrier-specific Projection]
    E --> G[Metrics Aggregation]
    F --> H[Approved Carrier]
    C --> I[Lifecycle/Retention Registry]
    E --> I
    G --> I
    H --> I
    B --> J[Metadata-only Audit]
    J --> I
```

### 28.4. Mẫu biên bản kiểm chứng

```text
Scope:
  CreateShipment API + webhook ingest + event consumers

Verified (synthetic environment):
  Request DTO field allowlist
  Wrong-tenant/mass-assignment rejection
  Idempotent create under repeated request
  Minimal outbox event
  No raw contact in tested application logs/metrics

Pending:
  Partner copy deletion acknowledgement
  Backup restore reconciliation
  Browser/analytics auto-capture review
  Encryption/key rotation drill

Policy and purpose:
  P-SHIPMENT-FULFILLMENT / create-shipment-v2
  Approved classification and retention registry refs

Residual risk:
  Historic raw exports may remain outside source store
  Some downstream backups may have delayed cleanup

Owners:
  App Security, Logistics Data Owner, Platform,
  Data Governance, Vendor Owner

Conclusion:
  No claim of complete legal compliance, universal
  data minimization or deletion of all downstream copies
```

Đây là **mẫu báo cáo học tập**, không nói đã kiểm chứng hệ thống thật.

## 29. Sai lầm thường gặp ở giai đoạn Create data

| Sai lầm | Vì sao chưa đủ hoặc nguy hiểm | Hướng sửa |
|---|---|---|
| “Create data chỉ là `POST`/`INSERT`.” | Derived/import/event/export cũng tạo asset | Inventory mọi điểm data birth |
| “Thu trước, phân loại sau.” | Data có thể bị chia sẻ/ghi log trước khi gắn quyền | Contract/label/purpose trước create |
| “Có thể dùng trong tương lai nên lưu.” | Không có necessity/retention bound | Purpose-first và giảm field |
| “DTO chỉ có vài field là đủ.” | SDK/log/queue có thể capture full body | Data flow/telemetry review |
| “Client gửi tenant/label/retention thì tin.” | Có thể vượt quyền hoặc hạ phân loại | Trusted server policy |
| “Một authenticated user được tạo mọi object.” | Object/tenant business authorization thiếu | Enforce scope |
| “ORM bind trực tiếp mọi JSON vào Entity.” | Mass assignment | Explicit allowlist mapping |
| “Một ID chứa email thuận tiện truy vết.” | Linkability và lộ PII | Opaque IDs |
| “Optional field nào cũng thu cho đầy.” | Overcollection trong free text/metadata | Necessity riêng cho mỗi field |
| “Metadata là dữ liệu không nhạy cảm.” | ID/URL/time có thể liên kết cá nhân | Classification và IAM |
| “Hash phone là đã anonymous.” | Domain nhỏ dễ đoán | Pseudonymization có review |
| “AI output mặc định không chứa PII.” | Có thể lặp/suy luận dữ liệu nguồn | Output classification và minimization |
| “Aggregate luôn public.” | Small-cell/re-identification | Review output |
| “Event nên gửi full entity cho dễ xử lý.” | Tạo raw copies cho nhiều consumers | Minimal events và authorized projection |
| “Queue TTL giống retention nguồn.” | Message copies có vòng đời riêng | Topic/DLQ lifecycle |
| “Outbox đảm bảo exactly once mọi nơi.” | Publisher/consumer vẫn retry/duplicate | Idempotency + reconciliation |
| “Retry POST chỉ tạo thêm một record cũng được.” | Duplicate data/retention | Unique/idempotency strategy |
| “Created-at là trigger xóa mọi data.” | Purpose trigger có thể khác | Retention policy registry |
| “Encryption at rest đủ bảo vệ data.” | Plaintext ở API/cache/log/export | Object auth + minimization |
| “Backup encrypted nên restore an toàn.” | Key/grant/policy có thể sai | Restore reconciliation |
| “Đã xóa DB row là xóa toàn bộ.” | Cache, log, export, vendor và backup còn | Copy map + verification |
| “Staging dùng prod backup là bình thường.” | Bản copy thật và quyền rộng | Synthetic/default isolation |
| “Log full DTO giúp debug nhanh.” | Tạo kho dữ liệu phụ không cần | Structured safe metadata |
| “Metrics có customer ID giúp drill-down.” | High cardinality và privacy leakage | Aggregate dimensions |
| “Webhook đã có chữ ký thì data luôn đúng.” | Sender hợp lệ vẫn gửi sai/duplicate | Validation, tenant/field/purpose |
| “Client giữ retention forever để tiện.” | Không có thẩm quyền và không đúng schedule | Server-owned policy |
| “KMS tự chặn IDOR.” | App có thể decrypt sai record | Object-level auth |
| “Giữ mọi oldValue để audit.” | Dữ liệu lịch sử thừa | Field metadata và evidence vault khi cần |
| “Data catalog không cần cập nhật cho derived.” | Output có purpose/label mới | Derivation registry |
| “Tạo thành công = các bản sao hợp lệ.” | Consumer/recipient có thể dùng ngoài scope | Downstream governance |
| “Không có event lỗi là data sạch.” | Thiếu coverage hoặc collector lỗi | Health/gap checks |
| “Không cần QA vì document đã có status.” | Technical write không phải content QA | Review ở giai đoạn kiểm định chuyên môn |

## 30. Checklist triển khai Create data

- [ ] Đã ghi rõ **purpose và necessity** trước khi thu/tạo field.
- [ ] Có inventory cho create, collect, ingest, transform, copy, replay và synthetic data.
- [ ] Có Data Owner, technical owner và service/workload identity cho từng nguồn tạo.
- [ ] Data contract định nghĩa allowed fields, data types, versions và server-owned attributes.
- [ ] Không thêm field chỉ vì “có thể cần sau này”.
- [ ] UI/API không yêu cầu dữ liệu ngoài purpose và có defaults giảm dữ liệu.
- [ ] Dữ liệu optional/free text/file upload được giới hạn và review.
- [ ] Client không tự cấp tenant, role, approval, retention, label hoặc legal hold.
- [ ] Xác thực/ủy quyền Create theo actor, tenant, subject, object, purpose và workflow.
- [ ] Validation có syntax, semantic, authorization, policy và lỗi an toàn.
- [ ] Có source/provenance và trạng thái chất lượng dữ liệu mới, không tự coi mọi input đúng.
- [ ] Classification/label có nguồn tin cậy và data category ở mức phù hợp.
- [ ] New derived/AI output được review purpose, sensitivity và linkage risk riêng.
- [ ] Có cách correction/recomputation khi dữ liệu/nguồn sai.
- [ ] Có random/opaque identifiers phù hợp, không encode phone/email.
- [ ] Có idempotency/uniqueness/concurrency handling để tránh record trùng.
- [ ] Có transaction semantics và không audit `SUCCESS` khi rollback.
- [ ] Event/outbox chỉ chứa metadata/projection cần thiết, không full entity theo mặc định.
- [ ] Consumer không tự có quyền raw source vì nhận event.
- [ ] Queue, DLQ, retry, cache, index, warehouse, export và partner được đưa vào copy inventory.
- [ ] Dữ liệu nhạy cảm được bảo vệ theo threat model at rest/in transit/in use.
- [ ] KMS/key usage không được log, key scope và rotation/recovery được quản trị.
- [ ] Response API không echo raw data không cần.
- [ ] Application logs, APM, frontend analytics, error reports, audit và metrics không thu payload thừa.
- [ ] Audit creation ghi actor/purpose/asset/outcome/policy version ở mức tối thiểu.
- [ ] Có data lifecycle state và retention trigger phù hợp purpose, không dùng `created_at` mù quáng.
- [ ] Có phương án correction/deletion/hold đúng scope, gồm cả các bản sao phát sinh khi create.
- [ ] Backup/restore không hồi sinh dữ liệu đã xóa hoặc quyền cũ ngoài policy.
- [ ] Bên nhận/vendor có approved field/row contract, audit và offboarding/data lifecycle.
- [ ] Staging/test ưu tiên synthetic data và test key/permissions riêng, không copy raw prod theo mặc định.
- [ ] Có tests cho wrong tenant, mass assignment, unknown fields, retry, outbox failure và concurrency.
- [ ] Có privacy leak tests dùng synthetic markers qua logs, queues, traces, metrics và exports.
- [ ] Có tests cho stale policy, missing labels, derived data, correction và restore.
- [ ] Có monitoring purpose/label/retention gaps và copy inventories không đầy đủ.
- [ ] Có owner, versioned evidence, verified/pending controls, residual risk và review triggers.
- [ ] Khi schema/purpose/recipient/field mới xuất hiện, có change review trước khi mở luồng.
- [ ] Không tuyên bố toàn bộ data đã ẩn danh, hợp pháp hoặc xóa sạch mọi bản copy chỉ vì tạo record thành công.

## 31. Tổng kết: tạo ít hơn, kiểm soát tốt hơn

Có thể ghi nhớ năm câu hỏi khi thiết kế một hành động **Create data**:

1. **Why:** mục đích được phê duyệt là gì và có cần tạo dữ liệu này không?
2. **What:** chỉ những field, events, inferences và bản sao nào thực sự cần?
3. **Who:** actor/service nào có quyền tạo, xem, sửa và chia sẻ theo tenant/object/purpose?
4. **Where and how:** dữ liệu được sinh, phân loại, kiểm tra, mã hóa, lưu, gửi event và audit tại boundary nào?
5. **Until when:** trigger retention, correction, deletion, backup, recipient và evidence verification được quản trị ra sao?

**Ghi nhớ:** **Create data là một quyết định bảo vệ dữ liệu ngay từ đầu vòng đời**, không chỉ là câu lệnh tạo bản ghi. Thiết kế đúng phải liên kết **purpose, minimization, data classification, trusted provenance, field-level contract, server-side authorization, idempotency, encryption, audit và lifecycle policy** trước khi dữ liệu được đưa vào DB, queue, log, analytics hoặc chia sẻ. Điều quan trọng nhất là **không thu/tạo những gì không cần**, không để bản copy mới thoát khỏi kiểm soát và không đánh đồng việc đã lưu thành công với việc đã quản trị được dữ liệu trong toàn bộ vòng đời.



