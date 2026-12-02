# Giữ dữ liệu vì có thể hữu ích: Anti-pattern “Just-in-case retention” trong phân loại và tối thiểu hóa dữ liệu

> **Chương:** Anti-pattern  
> **Chủ đề:** Giữ dữ liệu vì có thể hữu ích  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện anti-pattern **“giữ lại phòng khi có ích”** tại điểm thu thập, lưu trữ, xử lý, chia sẻ, logging, analytics, AI và sao lưu.
2. Phân biệt **mục đích cụ thể, nhu cầu có thể chứng minh và quyền lưu giữ hợp lệ** với những lý do mơ hồ như “sau này làm AI”, “biết đâu phải điều tra” hoặc “storage rẻ”.
3. Phân tích tác động của việc giữ thừa lên **bề mặt tấn công, IAM, classification, data subject rights, incident response, backups, vendor contracts và chi phí kỹ thuật**.
4. Thực hiện đánh giá tối thiểu hóa theo **field, row, subject, độ chính xác, tần suất, thời gian, số bản sao và phạm vi người nhận**.
5. Xây dựng **data inventory, lineage, purpose-to-field matrix, retention decision và owner approval** để xác định cái gì thật sự cần giữ.
6. Phân biệt **deletion, restriction, masking, anonymization, aggregation, archival, encryption và retention hold**; không tự coi chúng tương đương.
7. Thiết kế **điểm chặn từ đầu nguồn** trong Spring Boot, API DTO, SQL projection, Kafka event, SDK telemetry, AI/RAG và SaaS.
8. Lập kế hoạch xử lý tồn đọng **dữ liệu đã tích lũy** trên database, cache, CDC, DLQ, object versions, logs, search index, analytics, provider và backup.
9. Mô tả **ngoại lệ có căn cứ** như bằng chứng giao dịch, preservation hold, khôi phục dịch vụ hoặc mục đích pháp lý/hợp đồng áp dụng, kèm scope, người có thẩm quyền và kiểm tra định kỳ.
10. Viết ví dụ **YAML policy-as-code, PostgreSQL SQL, Java 17/Spring Boot và JUnit** để kiểm thử thực thi field/retention policies.
11. Dùng **synthetic fixtures** và test độc lập để chứng minh dữ liệu không được thu hoặc không được lưu quá phạm vi; không chỉ tin kết quả ticket “deleted”.
12. Áp dụng một **case study nền tảng giao vận đa tenant**, ma trận kiểm thử end-to-end và checklist ra quyết định trước khi đưa thêm dữ liệu vào hệ thống.

## 1. Anti-pattern “Giữ dữ liệu vì có thể hữu ích” là gì?

**Just-in-case retention** là hành vi thu hoặc giữ dữ liệu mà chưa xác định được **mục đích sử dụng hiện tại hoặc đã được phê duyệt đủ rõ**, chưa chứng minh **từng loại dữ liệu cần thiết đến mức nào**, hoặc không có quyết định **khi nào/nguyên nhân nào phải ngừng dùng, xóa, hạn chế hoặc đánh giá lại**.

Những câu nói thường mở đầu anti-pattern:

- “Cứ giữ nguyên raw payload, biết đâu sau này debug.”
- “Sau này làm machine learning sẽ cần nhiều dữ liệu hơn.”
- “Database còn nhiều dung lượng, xóa làm gì?”
- “Cứ backup vĩnh viễn cho chắc.”
- “Không chắc luật yêu cầu gì nên tốt nhất đừng xóa.”
- “Đã có consent thì giữ mọi loại dữ liệu cho mọi tính năng.”
- “Cứ gửi toàn bộ CustomerEntity, partner sẽ chọn field cần.”
- “Data lake có quyền nội bộ nên cứ ingest hết.”
- “Thay vì sửa collector, thêm DLP vào cuối đường ống.”
- “Xóa UI thôi, giữ bảng ẩn để có thể khôi phục.”

Không phải mọi trường hợp **giữ dữ liệu cho một nhu cầu tương lai** đều sai. Một mục đích tương lai đã xác định, có căn cứ, có giới hạn và được duyệt có thể khác hoàn toàn việc giữ vô hạn vì hy vọng dữ liệu hữu ích. Anti-pattern nằm ở **thiếu mục đích, thiếu giới hạn, thiếu căn cứ quyết định hoặc không kiểm soát bản sao**, không phải ở thời gian lưu dài một cách máy móc.

### 1.1. Định nghĩa thực dụng

Một tập dữ liệu đang bị giữ “just in case” khi người chịu trách nhiệm **không trả lời kiểm chứng được** những câu hỏi sau:

1. Dữ liệu cụ thể nào và thuộc **ai/tenant nào**?
2. **Mục đích, đầu ra hoặc nghĩa vụ** nào cần nó?
3. Tại sao không thể dùng **ít field hơn, ít bản ghi hơn, ít chính xác hơn hoặc ít thời gian hơn**?
4. Ai được **xem, sửa, xuất, phân tích hoặc chia sẻ**?
5. Dữ liệu đi qua những **bản sao, nhà cung cấp và hệ thống dẫn xuất** nào?
6. Điều kiện **kết thúc mục đích** là gì?
7. Ai duyệt và bằng chứng nào cho thấy **retention/exception đang được thực hiện đúng**?

Khi không thể trả lời, trạng thái phù hợp là **NEEDS_PURPOSE_REVIEW/UNJUSTIFIED_RETENTION**, chứ không tự nâng dữ liệu thành Public hay tự xóa mọi thứ mà chưa đánh giá tác động.

### 1.2. Khác biệt “có thể hữu ích” và “cần thiết”

Một trường như **recipientPhone** có thể rất hữu ích cho nhân viên giao hàng đang được phân công, nhưng không có nghĩa nó cần thiết để tính **tỷ lệ giao đúng giờ theo quận**. Business utility là một yếu tố cần xem xét; **necessity trong đúng purpose, audience, operation và lifecycle** mới quyết định lượng dữ liệu nên xử lý.

### 1.3. Anti-pattern có thể tồn tại dù dữ liệu được bảo mật tốt

DB có encryption at rest, IAM, network ACL và backup đều tốt vẫn có thể **giữ quá mức** nếu một schema chứa raw dữ liệu không còn purpose. Bảo mật và tối thiểu hóa hỗ trợ nhau nhưng **không thay thế** nhau.

## 2. Vì sao anti-pattern dễ xuất hiện?

Đội kỹ thuật thường tối ưu trước cho **khả năng debug, độ linh hoạt analytics và giảm chi phí thay đổi schema**, trong khi nghĩa vụ về mục đích, đối tượng dữ liệu và vòng đời lại nằm ở nhiều team khác nhau.

| Động lực | Lợi ích ngắn hạn | Hậu quả tiềm ẩn |
| --- | --- | --- |
| “Cứ lưu raw JSON” | Điều tra incident nhanh hơn | Tăng PII trong storage/logs/backups |
| “Ingest all columns” | Tránh sửa ETL về sau | Consumers có thể đọc dữ liệu không cần |
| “Giữ mọi event vĩnh viễn” | Replay/backfill linh hoạt | Rehydrate dữ liệu đã bị sửa/xóa |
| “Backup không bao giờ xóa” | Tâm lý phục hồi an toàn | Giữ dữ liệu ngoài lifecycle, tăng recovery risk |
| “SDK bật autocapture” | Không cần thiết kế event | Thu input, location hoặc identifiers thừa |
| “Gửi nguyên object tới vendor” | Tích hợp nhanh | Chia sẻ ngoài purpose và khó thu hồi |
| “Làm data lake cho AI tương lai” | Có corpus ban đầu | Consent/purpose/processor/retention chưa rõ |
| “Soft-delete mọi thứ” | Khôi phục nhầm lẫn dễ | Dữ liệu vẫn có thể được truy vấn/đưa vào BI |
| “Không rõ ai là owner” | Không bị cản release | Không ai review mục đích và expiry |
| “Không có job xóa” | Không phải xây lifecycle | Retention trở thành vô hạn thực tế |

### 2.1. Chi phí lưu trữ không phải thước đo rủi ro

Giá lưu một cột hoặc object có thể thấp, nhưng chi phí **IAM, encryption keys, processor review, data subject request, incident containment, legal discovery, migration, restore và lineage** tăng theo số nơi dữ liệu hiện diện.

### 2.2. Tâm lý “để đó an toàn hơn”

Giữ lại có thể giảm nguy cơ xóa nhầm, nhưng **gia tăng khả năng tiết lộ và dùng sai**. Phương án tốt không phải “xóa hết ngay” mà là **mô hình decision với safeguard, verification, hold và rollback phù hợp**.

### 2.3. Phân tách owner không rõ

Business owner quyết định purpose, kỹ thuật tạo storage, data science sử dụng downstream, vendor giữ bản sao. Nếu không có người chịu trách nhiệm **xuyên asset và recipient**, mọi team đều có động lực giữ thêm một bản “cho chắc”.

### 2.4. Đo lường lệch mục tiêu

Một dashboard đo **số records, dung lượng lake, số events và model feature coverage** dễ khuyến khích giữ thêm, nhưng không đo **tỷ lệ fields không có purpose, data age không có exception, số raw copies hay deletion effectiveness**.

## 3. Threat model: Từ một field dư đến nhiều đường rủi ro

~~~mermaid
flowchart TD
    A[Thu thập thêm dữ liệu không cần] --> B[Primary database và event history]
    B --> C[Application logs/APM]
    B --> D[CDC, Kafka, DLQ]
    B --> E[BI và analytics]
    B --> F[SaaS/partner API]
    B --> G[Backup/DR]
    E --> H[AI/RAG, training, exports]
    D --> I[Replay và tái tạo bản cũ]
    F --> J[Subprocessor và provider caches]
    C --> K[SIEM và support tickets]
    G --> L[Restore mang dữ liệu cũ]
    H --> M[Tăng linkability và exposure]
    I --> M
    J --> M
    K --> M
    L --> M
~~~

### 3.1. Bề mặt tấn công tăng theo đường đi

Một bản ghi contact dư có thể được **sao chép sang log, ETL và provider** dù ứng dụng không chủ đích chia sẻ. Số đường cần kiểm soát, phân quyền, giám sát và xử lý khi có sự cố tăng theo data graph, không chỉ database size.

### 3.2. Rủi ro sai người và sai mục đích

Một service account có quyền SELECT cả CustomerEntity nhưng job chỉ cần status có thể trở thành đường **cross-tenant export** nếu thiếu authorization. Một AI retrieval tool lấy raw support notes để trả “đơn đã giao chưa?” vừa làm thừa prompt data vừa có thể tiết lộ dữ liệu người khác.

### 3.3. Rủi ro data resurrection

Xóa contact ở source hôm nay nhưng **ETL backfill, Kafka replay, old cache hoặc backup restore** ngày mai có thể phục hồi giá trị cũ. Chỉ thiết kế xóa primary row không giải quyết anti-pattern giữ bản sao.

### 3.4. Rủi ro chứng cứ không còn kiểm soát

Lưu raw data “để có thể audit” có thể tạo chính hệ thống không có ACL/retention. Evidence tốt thường là **metadata, event type, policyRef, decisionRef, result và restricted vault khi cần**, không phải dump toàn bộ bản ghi vào mỗi ticket.

## 4. Nhận diện anti-pattern theo từng lớp dữ liệu

| Lớp | Dấu hiệu “giữ phòng khi cần” | Câu hỏi kiểm tra |
| --- | --- | --- |
| Form/collection | Trường bắt buộc nhưng feature không dùng | Có quyết định necessity không? |
| Mobile SDK | Autocapture tất cả screen inputs | Network egress có field dư không? |
| API | Nhận và persist full request payload | Có strict DTO/allowed fields không? |
| Database | Unused columns, soft-delete vĩnh viễn | Có lifecycle owner và end event không? |
| Event broker | Before/after image mọi column | Subscriber nào có purpose? |
| Debug logs | Request/response body được ghi đầy đủ | Có thể dùng structured metadata? |
| BI/data lake | Raw tables được replicate hàng loạt | Query có cần row/identifier không? |
| Search/OCR | Text/chunks vẫn tồn tại sau source change | Có lineage và propagation không? |
| AI context | Full profile đưa vào prompt | Có tool-level projection không? |
| SaaS | Sync mọi contact vào nhiều provider | Recipient contract có đúng scope? |
| Nonprod | Clone prod không có expiry | Synthetic data có đáp ứng được? |
| Backup/DR | Snapshot không có inventory/retention | Có restore gate/hold decision không? |
| Export/file | CSV lưu ở shared drive vô thời hạn | Recipient, expiry, dispose evidence? |
| Audit | Lưu raw proofs vì “cần chứng minh” | Có evidence tối thiểu thay thế? |

### 4.1. Một field không được dùng chưa chắc có thể xóa ngay

Có thể field phục vụ **khôi phục, reconciliation, fraud review, dispute resolution, audit hoặc nghĩa vụ hồ sơ hợp lệ** dù không xuất hiện trong API hiện tại. Cần xác định **owner/obligation/retention policy có thẩm quyền**, không kết luận chỉ bằng static code search.

### 4.2. Một field đang được dùng chưa chắc được phép giữ

Code hiện đang đọc recipientPhone để hiển thị dashboard không tự chứng minh **business need hoặc purpose hợp lệ**. Trước khi viết lại pipeline, phân biệt **current technical dependency** và **approved processing requirement**.

### 4.3. Không lấy “không thấy ai dùng” làm bằng chứng đủ

Query log có thể không bao phủ offline jobs, disaster recovery hoặc legally required hold. Nên kết hợp **lineage, owner consultation, access/use metrics, application tests và preservation review**.

## 5. Phân biệt data minimization và retention limitation

**Data minimization** trả lời **thu và xử lý bao nhiêu, ở chi tiết nào, cho ai/mục đích gì**. **Retention limitation** trả lời **giữ đến điều kiện/thời điểm nào, xử lý ra sao khi purpose kết thúc**. Hai cơ chế liên quan nhưng không trùng nhau.

### 5.1. Bảy trục đánh giá tối thiểu hóa

| Trục | Câu hỏi | Ví dụ cải thiện |
| --- | --- | --- |
| Field | Có cần cột này? | Không lấy recipientPhone cho status BI |
| Record/subject | Có cần mọi khách/đơn? | Chỉ assigned shipments |
| Precision | Cần độ chính xác nào? | Zone thay exact GPS |
| Frequency | Cần thu bao nhiêu lần? | On-change thay continuous tracking |
| Time window | Cần bao nhiêu lịch sử? | Bucket thời gian phục vụ báo cáo |
| Copy count | Cần bao nhiêu nơi lưu? | Không gửi raw body vào APM/CRM |
| Recipient/operation | Ai cần xem/làm gì? | Mask for support, omit for analytics |

### 5.2. Tối thiểu hóa không chỉ là xóa sau khi thu

Nếu mobile SDK đã gửi exact location sang vendor và backend xóa ngay sau đó, **data đã vượt trust boundary**. Mô hình mạnh hơn là **không thu hoặc coarsen trước egress**.

### 5.3. Retention phải có trigger

“Giữ 90 ngày kể từ lúc tạo” chỉ là một **ví dụ cấu hình giả định**; có case retention tính từ **kết thúc hợp đồng, hoàn tất delivery, giải quyết tranh chấp, cuối chu kỳ báo cáo hoặc event pháp lý**. Không dùng số ngày chung thay policy được phê duyệt.

### 5.4. Không trộn retention với availability

Một backup phục vụ restore không tự được dùng cho analytics. Một tài liệu giữ trong restricted evidence vault không tự được chia sẻ với marketing. **Keep for purpose A** không mang nghĩa **may use for purpose B**.

## 6. Mục đích cụ thể và câu hỏi “nếu bỏ đi, điều gì hỏng?”

Trước khi quyết định giữ, cần mô tả **purpose có thể kiểm tra**: ai thực hiện, đầu ra gì, dữ liệu nào, điều kiện dừng và rủi ro nếu không có dữ liệu.

### 6.1. Purpose statement yếu và mạnh

| Yếu | Mạnh hơn |
| --- | --- |
| “Dùng cho vận hành” | Đối soát trạng thái của đơn giao đang hoạt động |
| “Có thể phục vụ AI” | Đánh giá bộ test hư cấu cho phát hiện ticket route sai trong thử nghiệm đã duyệt |
| “Phân tích sau” | Báo cáo số đơn giao chậm theo zone và tuần |
| “Phòng khi cần điều tra” | Lưu bằng chứng theo category/case và hold đã được phê duyệt |
| “Giữ để support” | Hỗ trợ ticket cụ thể trong khoảng xử lý được phép |
| “Cho compliance” | Theo chính sách lưu hồ sơ được người có thẩm quyền xác nhận |
| “Cho marketing” | Gửi loại thông tin cụ thể theo purpose và quyền áp dụng |

Một purpose mô tả cụ thể **chưa tự hợp lệ về mặt pháp lý**; còn cần đánh giá basis/conditions/hợp đồng theo bối cảnh. Nhưng nó cho phép chủ sở hữu và tester xác định mức data thực sự cần.

### 6.2. The deletion challenge

Đối với mỗi field, hỏi:

1. Nếu **không thu từ đầu**, tính năng nào thất bại?
2. Nếu chỉ giữ **coarse/aggregate value**, kết quả nào thay đổi?
3. Nếu xóa sau end event, có **nghĩa vụ hoặc use case đã duyệt** nào bị ảnh hưởng?
4. Nếu consumer cần lại, có thể **thu lại đúng lúc từ nguồn có thẩm quyền** thay vì tích trữ trước?
5. Nếu phải giữ, có thể **isolate/quarantine/restrict** thay vì mở quyền chung?

Kết quả không nên là một cuộc thi xóa dữ liệu; nó là **necessity assessment với evidence**.

### 6.3. Business utility cần được chứng minh

Một phát biểu “AI có thể tăng conversion 5%” chưa đủ nếu không có **scope, giả thuyết, phương pháp kiểm thử, alternative dữ liệu tối thiểu, approval và disposal plan**. Không được bịa một lợi ích định lượng để hợp thức hóa retention.

### 6.4. Purpose thay đổi thì quyết định cần review

Dữ liệu được thu để hoàn tất giao hàng không tự được **training model hoặc gửi cho BI vendor khác**. New purpose có thể cần assessment và authorization mới, dù source field giống nhau.

## 7. Ma trận field–purpose: Ví dụ nền tảng giao vận

Xét một hệ thống giao hàng có **Courier App, Customer Status API, Partner Status Webhook và Analytics Dashboard**.

| Field | Courier được phân công | Status API khách | Partner status | Analytics dashboard |
| --- | --- | --- | --- | --- |
| partnerShipmentRef | Có thể cần | Có thể cần dạng scoped | Có | Không nếu aggregate đủ |
| deliveryStatus | Có | Có | Có | Theo category |
| statusUpdatedAt | Có | Có | Có thể | Time bucket |
| recipientName | Có thể cần | Không mặc định | Không | Không |
| recipientPhone | Có thể cần | Không | Không | Không |
| fullDeliveryAddress | Có thể cần | Không mặc định | Không | Không |
| zone | Có | Có thể | Có thể | Có |
| exactGPS | Chỉ nếu task hợp lệ cần | Không mặc định | Không | Không |
| deliveryNote | Có thể cho task | Không | Không | Không |
| proofDocumentBytes | Chỉ theo quyền | Không mặc định | Không | Không |
| proofAvailable | Có thể | Có thể | Có thể | Không nếu không cần |
| JWT/accessToken | Chỉ auth boundary | Không trong data output | Không | Không |
| tenantRef | Trusted server context | Trusted auth scope | Recipient scoping | Không làm public identifier |

Bảng trên là **minh họa cho bài học**, không áp đặt cùng requirements cho mọi dịch vụ giao vận. Cần business owner/records/security/privacy quyết định những phần phụ thuộc hợp đồng, pháp lý và vận hành.

### 7.1. Vì sao giữ full OrderEntity là anti-pattern?

Partner chỉ cần **status, partnerShipmentRef và occurredAt**. Gửi nguyên **OrderEntity** tiết lộ những field người nhận không cần; về sau khi entity thêm **recipientIdDocument**, webhook có thể leak thêm dù change vẫn tương thích JSON.

### 7.2. Mục tiêu khác nhau không dùng chung raw export

Courier cần contact trong đúng assignment; dashboard chỉ cần counts. Không nên thiết kế một endpoint **/orders/full** cho cả mobile courier và BI với lời hứa “consumer tự bỏ các cột thừa”.

### 7.3. Thực thi tối thiểu hóa ở upstream

Tạo **DTO, query projection, field allowlist, schema contract và recipient authorization** trước serialization. Mask sau khi payload đã rời service không ngăn downstream copies.

### 7.4. Làm sao chứng minh giảm giữ thừa?

Dùng synthetic A/B tenants cùng local orderRef, fake contact marker, test sink; verify **partner không nhận contact ở body/header/query**, BI không truy cập base phone columns và logs không có raw values. Chỉ test response 200 là chưa đủ.

## 8. Retention có căn cứ khác hẳn “không dám xóa”

Có những mục đích hoặc điều kiện cần giữ dữ liệu, như **chứng cứ giao dịch, tính toàn vẹn kiểm toán, xử lý tranh chấp, bảo mật, khôi phục hoặc nghĩa vụ theo luật/hợp đồng**. Điểm cốt lõi là **căn cứ, phạm vi, trách nhiệm và điều kiện kết thúc/review**.

### 8.1. So sánh hai cách giữ

| Giữ “phòng khi hữu ích” | Giữ có căn cứ và giới hạn |
| --- | --- |
| Không có mục đích cụ thể | purposeRef/obligationRef rõ |
| “Bất cứ ai cần” | Role, tenant, operation scoping |
| Giữ mọi field | Field/record category cần thiết |
| Không biết khi nào hết | Retention trigger/policy |
| Cứ copy sang lake | Inventory và approved recipients |
| Không biết ai duyệt | Owner/approver và review |
| Không phân biệt serve/preserve | Restricted archive/hold handling |
| Ticket ghi “done” | Per-target evidence và limitation |
| Delete trái giờ là sợ mất | Backup/recovery và safety rails có thể test |

### 8.2. Trường hợp legitimate preservation

Một invoice có thể phải giữ theo retention rule áp dụng dù profile liên hệ đã được xử lý. Nhưng **giữ invoice** không tự cho phép giữ **marketing export và APM raw body** của cùng subject. Hold phải được xác định theo **asset/record/category/purpose**.

### 8.3. Exception cần được review, không phải lối thoát mặc định

Nếu chưa có khả năng xóa một loại object từ backup, có thể cần **restore safeguards, lifecycle plan, restricted access, timebound review** theo policy. “Không xóa được” không đồng nghĩa quyền giữ vô hạn hoặc được phát lại khi restore.

### 8.4. Không tự áp một thời hạn pháp luật

Quyền và thời hạn retention/deletion phụ thuộc **jurisdiction, data category, role của tổ chức, hợp đồng, hold và hoàn cảnh**. Bài dùng policyRefs và sự kiện kết thúc, không đưa ra số ngày như kết luận phổ quát.

## 9. Data inventory: Không thể xóa cái mình không biết đang giữ

Một tổ chức muốn loại dữ liệu thừa trước hết phải biết **đã thu dữ liệu gì, ở đâu, với mục đích nào, ai được nhận và bản sao nào đã phát sinh**. Inventory không chỉ liệt kê bảng database.

### 9.1. Inventory contract tối thiểu

| Thuộc tính | Ý nghĩa |
| --- | --- |
| assetRef/sourceRef | Dataset, object, message hay document |
| ownerRef/stewardRef | Người quyết định mục đích và người duy trì metadata |
| classificationRef | Loại/sensitivity và nguồn gắn nhãn |
| fieldCategoryRefs | Contact, location, financial, identifier, free text... |
| purposeRefs | Mục đích đã được phê duyệt cho mỗi processing |
| collectionPointRefs | Form, API, SDK, OCR, producer, vendor import |
| recipientRefs | Internal workload, employee roles, provider/subprocessor |
| subjectMappingRef | Cách liên kết với người/tenant |
| retentionPolicyRef | Trigger, duration rule, hold/exceptions |
| endOfPurposeEvent | Điều kiện kết thúc nhu cầu |
| lifecycleActionRef | Delete/restrict/archive/aggregate theo scope |
| derivedAssetRefs | Search, logs, BI, cache, outbox, AI, backup |
| accessControlRefs | IAM/ABAC/RLS/token scopes |
| lastObservedAt | Evidence data/copy hiện diện ở thời điểm nào |
| status | KNOWN/UNOWNED/UNMAPPED/UNDER_REVIEW |
| dispositionEvidenceRefs | Bằng chứng xử lý và limitation |

### 9.2. Không cần chép raw dữ liệu vào inventory

Để ghi “Shipment.deliveryAddress chứa thông tin liên hệ/địa điểm”, catalog không cần chứa **địa chỉ thật**. Dùng schema, classification, field path, count/band, source lineage và safe evidenceRef. Inventory metadata vẫn nhạy cảm ở mức độ nhất định, nên phải phân quyền.

### 9.3. Unknown copies là một trạng thái quản trị

Một SaaS connector hoặc APM vendor có thể giữ bản sao chưa quan sát. Không được coi inventory **không liệt kê** đồng nghĩa **không có**. Ghi unknown path, risk, owner, investigation step và review trigger.

### 9.4. Inventory coverage theo thời điểm

Thay đổi schema, SDK, export job, đối tác hoặc DR có thể tạo copies mới. Một báo cáo 100% coverage trên snapshot tuần trước không tự chứng minh hôm nay không có shadow data.

## 10. Data lineage: Một field dư sinh ra bao nhiêu bản sao?

~~~mermaid
flowchart LR
    A[Mobile SDK + API] --> B[Customer/Shipment DB]
    A --> C[Telemetry/Crash reporting]
    B --> D[Kafka + CDC]
    D --> E[Warehouse and BI]
    B --> F[PDF / Object Store]
    F --> G[OCR / Search / RAG]
    B --> H[Support SaaS]
    B --> I[Backup / Read Replica]
    E --> J[AI training/evaluation exports]
    D --> K[Retry / DLQ / Archive]
    I --> L[Restore / DR]
    M[Current purpose/retention decisions] --> B
    M --> D
    M --> E
    M --> F
    M --> H
    M --> I
~~~

### 10.1. Edge cũng cần purpose

Source DB → Kafka có thể là operational event, nhưng Kafka → BI và BI → AI evaluation là **mục đích/recipient khác**. Nếu không gắn reason/field contract cho từng edge, không thể biết bản sao nào còn cần giữ.

### 10.2. Data lineage trong workflow bất đồng bộ

Một delete event có thể được ACK ở broker nhưng **consumer chưa apply, DLQ giữ raw payload hoặc backfill nạp lại bản cũ**. Thực thi lifecycle phải có **version, idempotency, per-target evidence và replay guard**.

### 10.3. Bản sao dẫn xuất vẫn có thể linkable

Hashed customerRef, vector embedding, OCR text, indexed support note và analytics small cells có thể còn liên kết với subject. Không loại chúng khỏi graph chỉ vì không còn tên/phone dưới dạng nguyên văn.

### 10.4. Bản sao lịch sử khác serving current data

Đôi khi event history cần được bảo toàn có phạm vi; nhưng operational read model phải phản ánh correction/restriction hiện hành. Map **preserve vs serve/process** theo mục đích thay vì áp một quy tắc xóa chung cho mọi target.

## 11. Database anti-pattern: Lưu mọi trường vì schema đã có

Một entity lớn thường phát triển từ vài trường cần thiết thành kho dữ liệu phụ trợ. Khi mọi use case query **SELECT *** hoặc serialize trực tiếp entity, số trường được giữ/đọc tăng theo schema mà không có purpose review.

### 11.1. Dấu hiệu kỹ thuật

- Một bảng **customers** có previous_phone_1, previous_phone_2, old_address, temporary_note không được quản trị retention.
- Cột **raw_request_json** giữ nguyên payload dù structured fields đã xử lý.
- Entity quan hệ eager-load personal contacts vào status API.
- **soft_deleted_at** được set nhưng bản ghi vẫn hiện trong analytics hoặc exported backups.
- JSONB chứa **unknown nested fields** làm bypass field catalog.
- ETL copy toàn bộ bảng sang lake “cho phòng khi làm report”.
- Quyền SELECT base table quá rộng cho reporting role.
- Migration chỉ thêm column, không có deprecation/cleanup plan.

### 11.2. Ba câu hỏi cho mỗi cột

1. **Source purpose:** Field có phục vụ operation hiện tại/được phê duyệt nào không?
2. **Storage necessity:** Có cần giữ raw field sau khi output được tạo không?
3. **Lifecycle:** Khi nào field hoặc bản ghi hết purpose và bản sao nào phải cùng xử lý?

Nếu có câu trả lời “đang được code sử dụng” nhưng không có approved purpose, đánh dấu **NEEDS_PURPOSE_REVIEW**.

### 11.3. Split data và restricted evidence

Không nhất thiết tách database vật lý cho mọi category, nhưng có thể tách **purpose-specific tables/views, row/column grants, restricted evidence storage và retention policies**. Mục tiêu là tránh để status consumer truy cập full CustomerEntity chỉ vì cùng transaction database.

### 11.4. Column drop chưa phải kết thúc

Một cột được DROP khỏi source có thể vẫn ở **backups, CDC before images, old WAL/snapshot, BI staging tables và test clones**. Cần lifecycle plan và evidence cho copies. Không đưa ra claim “physically erased everywhere” khi chưa xác minh.

## 12. Logging anti-pattern: Giữ raw body “để debug khi cần”

Lý do debug thường được dùng để ghi cả **Authorization headers, user contact, delivery notes, prompts, response payload và SQL bind values** vào application logs/APM. Điều này tạo một nguồn PII mới có audience và retention khác source.

### 12.1. Lựa chọn thay thế

| Mục đích debug | Không nên giữ mặc định | Metadata có thể đủ |
| --- | --- | --- |
| API request failure | Full JSON body | endpoint, schemaVersion, errorCode, traceRef |
| Partner delivery error | Entire customer payload | recipientRef, statusCode, deliveryAttempt |
| DLP violation | Matched raw phone/token | fieldCategory, ruleRef, action, evidenceRef |
| SQL latency | Full bind values | queryFingerprint, timingBucket, rows |
| AI tool failure | Raw prompt và tool result | toolRef, policyVersion, failureCode |
| Auth debugging | JWT/cookie/refresh token | tokenType, grantRef, decision outcome |
| Data quality anomaly | Raw bad record trong broad dashboard | validation rule/count/sourceVersion |
| Retry troubleshooting | Original sensitive message | opaque operationRef, replay state |

### 12.2. Test trước và sau log redaction

Dùng fake contact/token markers trong sandbox; kiểm tra **application log, APM span attributes, gateway access logs, error telemetry, exception handlers và outbound vendor trace**. Redaction cuối pipeline không đủ nếu một agent đã gửi raw content trước đó.

### 12.3. Forensic exception không biến thành mặc định

Có trường hợp cần raw evidence để điều tra; phải có **caseRef, justification, restricted storage, role/time limit, approval, audit và disposal plan** theo policy. Không mở request-body logging cho toàn production vô thời hạn.

### 12.4. Scanner không quan sát được khác CLEAN

Nếu logging scanner không parse một file nén/encrypted hoặc ngừng hoạt động, báo **UNSCANNABLE/UNKNOWN**, không “no PII found”. Zero alerts có thể là collector offline.

## 13. Analytics/data lake anti-pattern: “Ingest first, govern later”

Một lake nạp toàn bộ production tables có thể tạo data products nhanh, nhưng làm **purpose, access, classification, retention và subject-data lineage** khó kiểm soát.

### 13.1. Thiết kế raw lake dễ lỗi

~~~text
Operational CustomerEntity
  -> CDC SELECT ALL
  -> Raw bronze zone
  -> BI staging
  -> Unbounded researcher notebooks
  -> CSV exports / model training
  -> Vendor analytics and archive
~~~

Trong sơ đồ này, “chỉ một pipeline ETL” thực tế có thể tạo **nhiều copies và recipients**. Mỗi consumer không mặc nhiên có quyền với dữ liệu nguồn.

### 13.2. Alternatives có điều kiện

- **Purpose-specific extract** với explicit columns/row scopes.
- **Aggregations** ở ranh giới nguồn khi báo cáo không cần subject-level records.
- **Coarse zones/time buckets** thay exact location/timestamp.
- **Pseudonymous IDs có mapping/access được quản trị** khi cần linkage.
- **Data products có owner, schema, classification, allowed consumers và retention**.
- **Access views/role grants** thay cấp SELECT base table.
- **Ephemeral experiment datasets** với review và lifecycle.
- **Privacy-preserving analytics** khi use case và quality criteria phù hợp.

Không có giải pháp nào tự làm data anonymous; re-identification và join risks cần đánh giá theo context.

### 13.3. Tách lưu trữ khỏi quyền sử dụng

Ngay cả khi một restricted raw zone cần tồn tại vì purpose hợp lệ, không vì vậy mọi analyst có quyền đọc. Data lake phải tách **source retention authority** và **consumer-purpose authorization**; không mở raw dataset chỉ vì “nội bộ”.

### 13.4. Kiểm thử thực

Dùng reporting role thử SELECT contact columns, synthetic cross-tenant query, export contract diff và lineage reconciliation. Nếu pipeline trả exact phone khi dashboard chỉ cần count, đó là anti-pattern bất kể volume của raw zone.

## 14. AI/ML anti-pattern: Tích trữ dữ liệu cho mô hình chưa được định nghĩa

“Sau này có thể fine-tune” nghe có vẻ chiến lược nhưng thường thiếu **specific task, measurable hypothesis, lawful conditions, provider controls, dataset necessity, training/evaluation boundaries và retention**.

### 14.1. Những câu hỏi trước khi lập corpus

1. Model giải quyết bài toán nào và **metric thành công** là gì?
2. Có thể bắt đầu với **synthetic data, aggregate features hoặc curated minimal subset** không?
3. Có cần raw identifiers, unstructured support notes, exact geolocation không?
4. Có cần lưu raw prompts/completions hay chỉ metrics/labels?
5. Có phải chia sẻ dữ liệu với **provider, trainer, evaluator, annotator hoặc subprocessor** không?
6. Data có bị kết hợp với corpus khác gây tái định danh không?
7. Nếu subject correction/restriction/deletion, những copies nào phải được xử lý?
8. Khi experiment kết thúc/không đạt, data và artifacts được dispose thế nào?
9. Ai có quyền duyệt purpose mới, ai xác nhận training restrictions?
10. Evidence nào cho biết actual model/tool/provider nhận đúng fields?

### 14.2. Prompt minimization khác output filtering

Nếu assistant chỉ cần trạng thái đơn, tool nên đưa **status + masked reference + authorized scope**, không toàn bộ address/support ticket rồi bảo model “đừng lộ PII”. Prompt input đã là **data sharing/processing** trước khi output được kiểm tra.

### 14.3. Embedding không tự vô danh

Vector/embedding/chunk có thể còn gắn metadata hoặc cho phép retrieval nội dung gần gốc. Inventory và lifecycle phải liên kết với **source data lineage, tool permissions và delete/reindex policy**.

### 14.4. Experiment có thời hạn và quyết định tiếp tục

Một thử nghiệm có thể được duyệt dùng dataset tối thiểu trong một cửa sổ cụ thể. Nếu không đạt quality threshold, không nên tự động nâng storage thành permanent lake. Nếu muốn mở rộng, tạo **new purpose/scope decision** thay dựa approval cũ.

## 15. SaaS/third-party anti-pattern: Đồng bộ mọi dữ liệu cho đối tác

Một integration partner chỉ cần trạng thái giao hàng nhưng connector gửi toàn bộ CustomerEntity sẽ làm **data recipient giữ dữ liệu không cần**; tổ chức nguồn cũng mất khả năng thu hồi các copies đã phát.

### 15.1. Recipient-specific contract

| Thuộc tính | Điều cần xác nhận |
| --- | --- |
| recipientRef/account | Đúng vendor project và tenant |
| purposeRef | Mục đích đủ rõ |
| allowedFields | Field và nested paths tối thiểu |
| deniedCategories | Contact, free text, secrets, exact location... |
| rowScope | Assigned cases/shipments |
| operation | Read/status sync/export/correction... |
| classification | Sensitive tags/handling conditions |
| onwardProcessorRefs | Vendors/subprocessors và transfer rules |
| retentionPolicyRef | Chu kỳ sử dụng/lưu và disposition |
| contractVersion | Scope theo hợp đồng được phê duyệt |
| evidenceRefs | Actual payload/sink, ACL, vendor status |
| offboarding | Credential revoke, copies and exports review |

### 15.2. “Vendor đã ký DPA” không tự hợp thức hóa mọi trường

Một contract có thể có nghĩa vụ sử dụng và bảo vệ, nhưng quyết định **what is necessary** vẫn cần mapping từng purpose. Khi payload gửi sai dữ liệu, ký hợp đồng không làm bytes đã tới recipient tự biến mất.

### 15.3. ACK khác đã xử lý

HTTP 202 từ vendor cho lệnh delete có thể chỉ nghĩa đã nhận task. Không tự báo **all external copies deleted** khi vendor archive, backup hoặc onward transfer còn UNKNOWN.

### 15.4. Offboarding phải kiểm tra dữ liệu lịch sử

Revoke API key và xóa integration ngăn new access nhưng không thu hồi CSV/file đã download hoặc provider historical copies. Có **per-recipient data disposition và evidence limits**, không chỉ dashboard ghi “Disconnected”.

## 16. Event/CDC anti-pattern: Giữ full before/after image vĩnh viễn

CDC, event sourcing và audit histories có legitimate purposes, nhưng một pipeline gửi **toàn bộ before/after của mỗi entity** tới mọi topic/consumer có thể giữ PII ngoài nhu cầu.

### 16.1. Các trường cần xem xét

- **Event body:** Có field nào cần cho subscribers hay chỉ producer debug?
- **Key/header:** Có đặt email/phone/access token để routing tiện không?
- **Retention/compaction:** Policy có phù hợp mục đích và subscriber semantics không?
- **Retry/DLQ:** Raw original message và exception stack bị giữ bao lâu?
- **Mirror:** Replication region/account có được duyệt không?
- **Consumer inventory:** Có team/service cũ vẫn đọc topic raw không?
- **Deletion/correction:** Current decisions có được replay/rebuild đúng?
- **Data quality:** Có mapping error khiến old contact trở lại read model không?

### 16.2. Event tối thiểu cho status

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "partnerShipmentRef": "SYN-PARTNER-SHIPMENT-041",
  "status": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "schemaVersion": "STATUS-V2"
}
~~~

Một event status không tự cần phone, address, proof image hoặc full customer profile. Nếu một consumer khác thực sự cần contact cho **assigned delivery purpose**, thiết kế flow/permission riêng, không cho tất cả subscribers cùng nhận raw entity.

### 16.3. Historical immutable event có thể cần giữ, nhưng use phải bị giới hạn

Không sửa bất biến một cách tùy tiện nếu event log phục vụ legitimate audit/financial integrity. Tuy nhiên, **read models và consumer outputs** phải tuân theo current decisions; event history giữ có scope khác việc tái phát raw data cho analytics.

### 16.4. Replay làm sống dữ liệu đã delete

Một topic lưu old update có thể ghi lại contact sau tombstone. Test cần **authoritative lifecycle decision ledger, version ordering, idempotent per-target handling và restore/replay gate**; không chỉ thấy delete ACK rồi kết luận dữ liệu biến mất.

## 17. Backups và replicas: Vì sao “cứ giữ mãi” không phải chiến lược khôi phục?

Sao lưu phục vụ **khả năng phục hồi**, và đôi khi records phải được bảo toàn theo rule. Nhưng khi backup không có scope, owner, access, version, retention hay restore gate, nó trở thành kho dữ liệu không có vòng đời rõ ràng.

### 17.1. Bốn lỗi phổ biến

1. **Snapshot trùng lặp không có inventory:** bản local, cross-region, object export và vendor archive cùng giữ dữ liệu.
2. **Không ràng retention:** bản cũ chỉ tăng theo thời gian; không biết có exception nào đang active.
3. **Restore không reconcile:** khôi phục cả old contact/consent/deletion state từ trước khi request được thực thi.
4. **Backup access quá rộng:** môi trường DR hoặc người có role hạ tầng có thể đọc bản dữ liệu ngoài purpose.

### 17.2. Thiết kế decision theo bản sao

| Thuộc tính backup | Câu hỏi |
| --- | --- |
| snapshotRef/sourceVersion | Bản sao xuất phát từ data version nào? |
| destinationRegion/account | Nằm ở đâu và được duyệt không? |
| dataCategory/label | Classification có theo source không? |
| keyRef/decryptPermission | Ai có thể giải mã? |
| retentionPolicyRef | Điều kiện hết hạn bản sao? |
| holdRef | Có legitimate preservation hold không? |
| owner/custodian | Ai quyết định và ai vận hành? |
| restoreGateRef | Có áp current decisions trước serving? |
| verificationRefs | Restore drill và effective access probes? |
| downstreamCopies | Các bản xuất/replica khác đã được liệt kê? |

### 17.3. Đừng đồng nhất xóa snapshot với đáp ứng mọi deletion request

Trong một số kiến trúc, không thể xóa chọn lọc một field khỏi immutable backup ngay lập tức. Điều đó đòi hỏi **policy được duyệt, access isolation, retention/disposition plan và reconciliation sau restore**, chứ không tự kết luận giữ dữ liệu vô thời hạn là hợp lệ.

### 17.4. Restore gate minh họa

~~~mermaid
flowchart TD
    A[Restore approved snapshot] --> B[Load current authoritative lifecycle decisions]
    B --> C[Reapply correction/deletion/restriction]
    C --> D[Rebuild read models and check ACL]
    D --> E[Test effective serving and exports]
    E --> F{All required checks pass?}
    F -->|Yes| G[Reopen scoped traffic]
    F -->|No| H[Isolate and escalate]
~~~

**RESTORE_COMPLETED** chỉ là trạng thái kỹ thuật của backup. **PRIVACY_RECONCILED** phải được chứng minh riêng.

## 18. Quyền truy cập: Giữ dữ liệu thừa biến thành rủi ro overprivilege

Một tổ chức có thể thu dữ liệu trong một purpose hợp lệ nhưng **giữ lại sau purpose** rồi tiếp tục cấp quyền cho team/role cũ. Kết hợp retention thừa với IAM rộng làm tăng nguy cơ truy cập không đúng mục đích.

### 18.1. Những đường thường lỗi

| Situation | Anti-pattern | Control thay thế |
| --- | --- | --- |
| Support agent có full database read | “Phòng trường hợp cần hỗ trợ” | Case-assignment ABAC + minimal view |
| BI service account đọc cả contact | “Sau này viết report mới” | Aggregation view/column grants |
| Courier cũ còn contact cache | “Có thể giao lại đơn này” | Revoke/invalidate after assignment |
| Vendor OAuth grant không expire | “Đỡ cấu hình lại” | Scoped token/expiry/review |
| Shared export folder | “Để mọi team tiện lấy” | Authorized sharing workflow and cleanup |
| Admin SQL query trả full rows | “Để debug nhanh” | Bounded read approval, restricted evidence |
| AI tool đọc tất cả tickets | “Để assistant trả lời tốt” | Tool/tenant/case scoping |
| Legacy API trả full entity | “Không muốn phá client cũ” | Versioned minimal contract/migration |

### 18.2. Role-based không tự đủ

Một user có role Support vẫn cần **case/tenant/resource purpose** để đọc specific contact. Không dùng role “internal” để hợp thức hóa việc giữ và truy cập mọi record.

### 18.3. Revocation là một phép kiểm thử hành vi

Admin API báo “revoke success” chưa chứng minh **token, download link, cache hoặc read replica** không còn phục vụ data. Test effective denied request với principal cũ, cả sau restore.

### 18.4. Data minimization giảm cả blast radius

Nếu analytics warehouse không bao giờ nhận contact, sự cố credential của analytics không thể lộ contact qua warehouse đó. Đây là lợi ích của **not storing in the first place**, khác với encrypting/storing rồi liên tục bảo vệ.

## 19. Data subject requests: Sự tích trữ thừa làm khó sửa, xóa và truy cập

Các yêu cầu của chủ thể dữ liệu (khi quyền áp dụng) có thể bao gồm **truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối, rút lại chấp thuận hoặc di chuyển dữ liệu**. Dữ liệu just-in-case khiến khó tìm **tất cả nguồn và bản sao**, phân biệt retention hợp lệ với dữ liệu không còn need.

### 19.1. Ví dụ yêu cầu xóa sau khi giao hàng kết thúc

~~~text
Subject A requests scoped deletion
  account contact DB       eligible / to be decided
  completed shipment       check purpose and retention rule
  proof of delivery        check evidence/retention obligation
  support ticket           mixed-data and access review
  search/OCR index         derived-copy disposition
  analytics exports        assess purpose and copies
  Kafka/DLQ                replay/retention guard
  courier SaaS             processor notification/evidence
  backup snapshots         restore reconciliation and expiry
~~~

Không thể xử lý bằng một DELETE FROM users rồi trả “all personal data erased”.

### 19.2. Tách các trạng thái

| State | Ý nghĩa |
| --- | --- |
| REQUEST_RECEIVED | Đã ghi nhận yêu cầu |
| IDENTITY_VERIFIED | Đúng requester/authority theo policy |
| APPLICABILITY_REVIEWED | Quyền, exceptions, data scope đã xét |
| APPROVED_FOR_TARGET | Target được phê duyệt action |
| ACTION_DISPATCHED | Worker/vendor nhận task |
| APPLIED_REPORTED | Hệ thống báo xử lý |
| VERIFIED_FOR_TARGET | Có bằng chứng hiệu lực tại target |
| APPROVED_EXCEPTION | Có căn cứ được duyệt để giữ/hạn |
| PENDING/UNKNOWN | Chưa đủ evidence |
| RESPONSE_DELIVERED | Kênh trả lời được kiểm tra đúng scope |

### 19.3. Không dùng “đang kiện tụng” làm blanket retention

Một hold cho dữ liệu giao dịch cụ thể không tự cho giữ **marketing profile, raw APM logs và test dataset** của cùng người. Cần **scoped hold**, isolation và review. Không tự đoán thời hạn hoặc điều kiện của quyền trong luật.

### 19.4. Quyền truy cập và response cũng có nguy cơ

Nếu lưu thừa data, file ACCESS/PORTABILITY xuất từ SELECT * có thể chứa **dữ liệu người khác hoặc internal notes**. Test đúng requester/tenant/field scope và secure delivery, không tự export toàn bộ dữ liệu lưu trong hệ thống.

## 20. Preservation hold, legal obligations và ngoại lệ có căn cứ

Anti-pattern “giữ phòng khi cần” khác với dữ liệu **phải hoặc được phép bảo toàn có giới hạn** theo applicable rules. Một hệ thống an toàn phải hỗ trợ cả **tránh xóa trái quy định** và **tránh lấy hold làm lý do giữ thừa**.

### 20.1. Mẫu decision record

~~~yaml
retentionDecision:
  decisionRef: SYN-RET-DECISION-041
  assetRef: SYN-DELIVERY-INVOICE
  dataCategoryRef: business_transaction_record
  subjectScopeRef: SYN-CASE-A
  purposeRef: approved_evidence_preservation
  policyRef: AUTHORIZED-RECORDS-RETENTION-V4
  decisionState: REVIEWED_PRESERVE_SCOPED
  allowedOperations:
    - PRESERVE
    - RESTRICTED_AUTHORIZED_REVIEW
  deniedOperations:
    - MARKETING_EXPORT
    - GENERAL_AI_TRAINING
  ownerRef: FINANCE-DATA-OWNER
  requiredReviewRef: RECORDS-LEGAL-REVIEW
  endEventRef: APPROVED_POLICY_TRIGGER
  nextReviewTriggerRef: HOLD_RELEASE_OR_POLICY_CHANGE
  evidenceRef: SYN-EVIDENCE-041
~~~

Đây là **policy model minh họa**, không khẳng định invoice này phải giữ theo một luật cụ thể. Các values không là config của sản phẩm GRC thực.

### 20.2. Những điều bắt buộc xem xét

- **Legal/contract applicability** và phê duyệt bởi vai trò có thẩm quyền.
- Asset/record/field scope đúng; không giữ hết mọi dữ liệu một subject.
- Phân biệt **preserve bytes** và **serve/process/share bytes**.
- ACL, encryption, privacy, purpose restrictions cho evidence vault.
- Hold expiry/review event và trigger sau khi được gỡ.
- Copies/backup/vendors có cần hold riêng không?
- Có cách cung cấp response trung thực cho data subject mà không lộ protected evidence?
- Có chứng cứ đã xóa/giới hạn các targets **không thuộc hold** chưa?

### 20.3. Không tự chấp nhận ngoại lệ chỉ vì một đội ngại xóa

Quyết định giữ phải là **reasoned approval**, không phải comment “rủi ro nếu xóa” không có scope, owner hay review. Nếu chưa đủ thông tin, có thể tạm **quarantine/restrict pending decision** theo risk policy, không âm thầm mở quyền tiếp tục sử dụng.

### 20.4. Đặt thời điểm review không đồng nghĩa tự hủy hồ sơ

Những nghĩa vụ lưu hồ sơ có thể không dùng simple TTL; việc xóa phải xét applicable rule, lawful hold và system constraints. Review trigger là **điểm kiểm tra quyết định**, không tự hợp thức hóa một scheduled delete không có bảo vệ.

## 21. Khi xóa dữ liệu có thể gây hại: Tránh anti-pattern đối nghịch

Một phản ứng cực đoan khác là “data minimization = xóa càng nhanh càng tốt”, dẫn đến mất chứng cứ, lỗi đối soát, gián đoạn dịch vụ hoặc xóa dữ liệu người khác. Bài học về just-in-case retention phải đặt cạnh **integrity và availability**.

### 21.1. Rủi ro của blind deletion

| Thao tác vội | Hậu quả | Safety rail |
| --- | --- | --- |
| Delete toàn customer row | Cascade mất đơn/invoice liên quan | Referential review and scoped plan |
| Xóa mọi event history | Mất audit/order reconciliation | Purpose/retention policy |
| Delete theo email trùng | Xóa người/tenant khác | Verified subject binding |
| Hard delete backup không xét DR | Mất khả năng khôi phục | Approved recovery plan |
| Xóa active delivery address | Courier không thực hiện nhiệm vụ | Purpose/status-aware lifecycle |
| Quên preservation hold | Phá dữ liệu được giữ hợp lệ | Hold check |
| Deleting shared document | Mất dữ liệu người khác | Mixed-data/field decision |
| Purge logs không xét incident | Mất forensic evidence cần giữ | Security/records authority |
| Masked value lưu trở lại source | Hỏng dữ liệu nghiệp vụ | Separate redaction vs correction |
| Xóa tất cả pseudonyms | Sai identity mapping/evidence | Scoped subject/copy lineage |

### 21.2. Quy trình quyết định đúng

1. Xác định asset/subject/tenant/field.
2. Xác định purpose/obligation và policy hiện hành.
3. Chỉ định approver/exception reviewer.
4. Kiểm tra record đang trong active workflow không.
5. Xem data graph và dependent systems.
6. Chọn **delete, minimize, restrict, archive có kiểm soát, anonymize, aggregate hoặc preserve** theo mục tiêu.
7. Thiết kế idempotent operations/backup/rollback guards.
8. Test synthetic before rollout, canary và monitor.
9. Verify per-target outcomes.
10. Lưu evidence tối thiểu và residual UNKNOWN.

### 21.3. Data preservation và dữ liệu dư cần tách

Có thể một bản invoice vẫn phải giữ nhưng copy marketing full customer profile phải xóa; một operational message còn cần cho delivery trong giờ làm việc nhưng offline cache phải invalidate sau khi assignment kết thúc. Thiết kế **purpose-scoped dispositions**, không một global lifetime cho mọi use case.

## 22. Quy trình phân loại dữ liệu nào “đang cần”, “có thể giảm” và “giữ thừa”

Một data minimization review có thể chia dữ liệu thành nhóm, nhưng quyết định cuối phải theo **rule, approved business purpose và evidence**.

### 22.1. Decision matrix

| Trạng thái đề xuất | Tiêu chí sơ bộ | Hành động |
| --- | --- | --- |
| ACTIVE_NECESSARY | Có purpose/owner rõ và field thực cần | Maintain with controls and review |
| MINIMIZABLE | Purpose có thể dùng subset/coarse/aggregate | Change contract, migrate consumers |
| RESTRICTED_PRESERVE | Có approved preservation/hold | Isolate, narrow operations, review |
| EXPERIMENT_SCOPE | Hypothesis/data subset/expiry đã duyệt | Ephemeral restricted experiment |
| DUPLICATE_COPY | Copy không còn legitimate function | Dispose/reconcile after dependency review |
| UNUSED_UNJUSTIFIED | Không xác định purpose hợp lệ | Escalate/dispose under approved process |
| UNKNOWN_DEPENDENCY | Không đủ lineage/owner/evidence | Quarantine/review, không auto delete/allow |
| ACTIVE_EXCEPTION | Scoped, approved, timebound risk acceptance | Monitor and replace underlying gap |
| POLICY_CONFLICT | Rules/owners bất đồng | Escalate; preserve only authorized minimum |

### 22.2. Tránh nhầm unused với unnecessary

Một immutable proof record có thể ít được đọc nhưng vẫn cần theo quyết định đã duyệt. Ngược lại, một SDK hiện “sử dụng” raw location không chứng minh cần exact location. Review phải kết hợp **use, purpose, contractual/legal requirement, access và desired output**.

### 22.3. Counterfactual testing

Với một field candidate, thử bỏ field khỏi **synthetic staging pipeline** và xem feature/SLO nào thực sự fail. Nếu dashboard không đổi khi phone bị omit, đó là evidence ủng hộ việc giảm; nếu courier flow fail khi thiếu active address, giữ trong đúng assignment có thể cần thiết.

### 22.4. Không đánh đồng anonymization với masking

Masking UI thường chỉ che hiển thị; pseudonymization vẫn linkable; anonymization cần đánh giá re-identification theo context. Không tự chuyển data sang “no retention needed” hoặc “out of subject rights” chỉ vì hash một field.

## 23. Thiết kế cơ chế ngăn giữ thừa ngay từ nguồn

Cách xử lý mạnh nhất là **không thu/không phát/không sao chép dữ liệu thừa**. Xóa sau khi đã gửi cho nhiều processors chỉ là kiểm soát khắc phục với nhiều hạn chế.

### 23.1. Phân tầng kiểm soát

~~~mermaid
flowchart TD
    A[Business purpose and owner decision] --> B[Field/row/precision contract]
    B --> C[Client SDK/form minimization]
    C --> D[API strict DTO validation]
    D --> E[Minimal DB query and storage]
    E --> F[Recipient-specific event/export projection]
    F --> G[Authorized vendor/BI/AI sinks]
    H[Safe logs and no raw payloads] --> C
    H --> D
    H --> E
    I[Retention and subject lifecycle] --> E
    I --> F
    I --> G
    J[Tests, evidence, drift detection] --> B
    J --> F
    J --> G
~~~

### 23.2. Chặn field thừa ở biên phù hợp

Một API contract có thể **reject unknown sensitive fields** hoặc bỏ qua field theo approved semantics. Nhưng một gateway từ chối request **sau khi log raw body** vẫn đã lưu data thừa. Vì vậy test những intermediaries trước điểm validation.

### 23.3. Tối thiểu hóa với backwards compatibility

Legacy clients có thể đang nhận full entity. Để chuyển sang DTO nhỏ hơn, cần **consumer inventory, staged API version, deprecation schedule, canary, contract tests và rollback an toàn**. Không giữ full entity mãi chỉ vì khó thay đổi.

### 23.4. Control không đồng nghĩa business approval

A DTO allowlist kỹ thuật phải dựa **purpose/field decision được duyệt**, không do developer tự tuyên bố phone “chắc không cần”. Khi nghiệp vụ thay đổi, thiết kế lại contract và kiểm thử.

## 24. Kế hoạch dọn dữ liệu lịch sử không làm gián đoạn nghiệp vụ

Đối với data đã tích lũy, remediation cần nhiều bước hơn một SQL DELETE; có thể có **replicas, consumers cũ, retention holds, schema constraints, vendors và data subjects**.

### 24.1. Lộ trình theo đợt

| Giai đoạn | Việc thực hiện | Cổng nghiệm thu |
| --- | --- | --- |
| 1. Discover | Inventory fields, copies, recipients, owners | Known-scope graph + unknowns |
| 2. Decide | Purpose, retention, obligations, holds | Approved per-category decisions |
| 3. Stop new excess | DTO/SDK/egress/log changes | Test sinks không nhận field thừa |
| 4. Consumer migration | Đổi query, schemas, contracts | Known consumers không phụ thuộc field |
| 5. Protect backlog | Restrict access/quarantine | Wrong-purpose queries bị deny |
| 6. Dispose eligible source | Bounded idempotent job | Target effect verified |
| 7. Propagate | Search/BI/cache/vendor/retry | Per-target results |
| 8. Reconcile backup/restore | Decision-aware recovery gates | Restored read models đúng policy |
| 9. Audit | Minimal decision/evidence metadata | No raw PII in reports |
| 10. Monitor | Detect new collection/copy drift | Alert owner, regression tests |

### 24.2. Ưu tiên “chặn dòng vào” trước “xả kho”

Nếu producer tiếp tục gửi phone vào data lake, job xóa hàng đêm chỉ xóa hậu quả trong khi data vẫn đi qua provider. Dừng new excess collection/share trước khi cleanup backlog khi điều kiện nghiệp vụ và risk cho phép.

### 24.3. Migration với dependent consumers

Một field không còn hợp lệ cho BI nhưng đang được report sử dụng có thể cần **alternate derived feature, approved aggregate, schema migration, backfill**. Không vì có dependencies mà auto-approve raw field vĩnh viễn, nhưng cũng không xóa mù.

### 24.4. Evidence và rollback

Ghi **decisionRef, targetRef, expected count/band, operation version, idempotencyRef, outcome và evidenceRef**. Rollback code có thể tái bật SDK autocapture; rollback DB có thể khôi phục old values. Test **safe rollback/reconciliation** thay giả định có thể undo mọi deletion.

## 25. Data owner accountability: Ai được phép quyết định giữ thêm?

Tối thiểu hóa không nên là quyết định tùy hứng của một developer hoặc database administrator. Cần có **business data owner** xác định purpose và necessity, phối hợp **privacy/legal/security** theo policy; **data steward** cung cấp inventory và **technical custodian** thực thi.

### 25.1. Quy trình duyệt một yêu cầu “giữ thêm”

1. **Request purpose:** Use case hoặc nghĩa vụ cụ thể là gì?
2. **Inventory/source:** Data hiện ở đâu và có copies nào?
3. **Alternatives:** Có thể dùng aggregate, coarsened, on-demand fetch hoặc synthetic data?
4. **Minimum scope:** Fields/rows/subjects/precision/frequency/retention/recipients.
5. **Applicable restrictions:** Classification, consent/basis, contracts, holds và access.
6. **Approval authority:** Owner và reviewers theo domain/risk charter.
7. **Implementation contract:** SDK/API/DB/event/BI/vendor fields và versions.
8. **Verification:** Actual bytes, permissions, consumer and copy evidence.
9. **Review triggers:** Feature sunset, purpose end, data subject request, new vendor/SDK.
10. **Closure:** Disposed/restricted hoặc legitimate preservation có evidence.

### 25.2. Decision record giả định

~~~json
{
  "decisionRef": "SYN-DATA-NECESSITY-041",
  "assetRef": "SHIPMENT-STATUS-DATASET",
  "purposeRef": "shipment_status_sync",
  "requestType": "KEEP_OR_COLLECT_DATA",
  "proposedFieldCategories": ["shipment_status", "personal_contact"],
  "approvedFieldSetRef": "STATUS-ONLY-V2",
  "excludedFieldCategories": [
    "personal_contact", "precise_location", "free_text"
  ],
  "recipientRef": "SYN-STATUS-PARTNER",
  "ownerRoleRef": "LOGISTICS-DATA-OWNER",
  "decisionState": "APPROVED_WITH_EXCLUSIONS",
  "retentionPolicyRef": "STATUS-EVENT-LIFECYCLE",
  "reviewTriggers": ["NEW_FIELD", "NEW_RECIPIENT", "PURPOSE_END"],
  "verificationState": "PENDING"
}
~~~

Đây là dữ liệu minh họa, không phải quyết định pháp lý hoặc approval thực. **APPROVED_WITH_EXCLUSIONS** không tự chứng minh runtime đã omit đúng fields.

### 25.3. RACI không thay kiểm tra hiệu lực

Owner **Accountable** cho data purpose, engineer **Responsible** triển khai DTO/queries, security/privacy kiểm tra rule, QA verifier xác nhận **consumer thật nhận gì**. Một phiếu ký không đủ để tuyên bố toàn pipeline đã tối thiểu.

### 25.4. Khi không có owner

Unknown owner hoặc purpose cần **REVIEW/ESCALATION**, không auto-approve ingestion vì feature sắp ra mắt. Có thể áp restricted temporary handling theo risk policy để giữ tính toàn vẹn trong khi làm rõ.

## 26. Policy-as-code: Yêu cầu dữ liệu phải chứng minh “vì sao giữ”

Pseudo YAML sau định nghĩa **minimization/retention decision points**, không phải config native của Spring Security, cloud DLP hoặc framework cụ thể.

~~~yaml
policy_id: avoid_just_in_case_retention
version: 4
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unspecified_purpose: deny_new_collection
  unclassified_field: restrict_pending_review
  unapproved_field: reject_at_boundary
  unknown_recipient: deny_new_egress
  client_supplied_tenant_as_authority: forbidden
  no_retention_decision: needs_owner_review
  raw_personal_data_in_telemetry: forbidden
  unverified_copy_disposition: partial_or_unknown
  expired_experiment_scope: stop_and_review
  processor_ack_as_erasure_proof: forbidden

approved_purposes:
  - purpose_ref: shipment_status_sync
    asset_ref: SHIPMENT-STATUS-EVENT
    data_owner_ref: LOGISTICS-DATA-OWNER
    recipient_ref: SYN-STATUS-PARTNER
    allowed_fields:
      - partnerShipmentRef
      - status
      - occurredAt
    denied_categories:
      - personal_contact
      - precise_location
      - free_text
      - identity_document
    row_scope_ref: ASSIGNED_SHIPMENTS
    retention_policy_ref: APPROVED-STATUS-LIFECYCLE
    purpose_end_event_ref: INTEGRATION_RETIREMENT_OR_POLICY_CHANGE
    verify_with:
      - CONTRACT_SCHEMA_TEST
      - CROSS_TENANT_AUTH_TEST
      - INDEPENDENT_SINK_PAYLOAD_TEST

  - purpose_ref: delivery_quality_analytics
    asset_ref: DELIVERY-ANALYTICS-VIEW
    data_owner_ref: ANALYTICS-DATA-OWNER
    recipient_ref: SYN-ANALYTICS
    allowed_fields:
      - regionZone
      - statusCategory
      - timeBucket
      - aggregateOrderCount
    denied_categories:
      - personal_contact
      - raw_customer_id
      - precise_location
      - unrestricted_free_text
    aggregation_risk_review: required
    retention_policy_ref: APPROVED-ANALYTICS-LIFECYCLE
    verify_with:
      - DB_ROLE_COLUMN_DENIAL
      - AGGREGATE_OUTPUT_TEST
      - RECIPIENT_SCOPE_TEST

  - purpose_ref: protected_transaction_evidence
    asset_ref: SYN-INVOICE-DOCUMENT
    data_owner_ref: FINANCE-DATA-OWNER
    retention_policy_ref: RECORDS-AUTHORITY-APPROVED
    allow_operations:
      - PRESERVE
      - AUTHORIZED_EVIDENCE_REVIEW
    deny_operations:
      - GENERAL_MARKETING_EXPORT
      - DEFAULT_AI_TRAINING
    require_approved_hold_context: true
    verify_with:
      - RESTRICTED_EVIDENCE_ACCESS
      - HOLD_SCOPE_REVIEW

governance:
  require_purpose_to_field_mapping: true
  require_data_owner_approval: true
  require_recipient_specific_contract: true
  require_per_target_disposition_evidence: true
  require_restore_current_decision_gate: true
  review_on:
    - NEW_FIELD
    - NEW_PURPOSE
    - VENDOR_OR_PROCESSOR_CHANGE
    - SDK_OR_API_CHANGE
    - RETENTION_HOLD_CHANGE
    - DATA_SUBJECT_REQUEST
    - BACKUP_RESTORE
    - INCIDENT
~~~

### 26.1. Chưa có purpose không có nghĩa xóa ngay tất cả

Default deny cho **new collection/egress** là lựa chọn an toàn theo policy. Với dữ liệu **đang lưu** nhưng thiếu metadata, cần review source dependencies và holds, có thể restrict temporarily; không tự hard delete hàng loạt.

### 26.2. Policy cần được enforce ở nhiều boundary

Nếu YAML cho phép chỉ ba fields nhưng producer vẫn serialize nguyên OrderEntity, đó là **enforcement FAIL**. Cần tests cho DTO, network payload, access roles, Kafka key/header, logs và replicas.

### 26.3. PolicyRef không tự xác nhận nghĩa vụ pháp lý

RECORDS-AUTHORITY-APPROVED là reference giả định. Thời hạn và căn cứ phải được xác nhận bởi owner và bộ phận có thẩm quyền, không suy từ tên field hoặc bài học.

### 26.4. Policy change có hiệu lực theo version

Worker xử lý event cũ hoặc restore snapshot phải đối chiếu **current authoritative decision**, không dùng mãi version trong old payload. Test replay/rollback để chặn hồi sinh dữ liệu.

## 27. Java 17/Spring Boot: Đừng serialize toàn bộ entity “cho tiện”

Ví dụ giả định: application có OrderEntity chứa phone, address và notes; partner status API chỉ cần ba fields. Thiết kế nên **truy xuất đúng trường và tạo DTO bất biến**, không trả entity rồi để client tự bỏ dữ liệu.

### 27.1. Ví dụ anti-pattern

~~~java
// Anti-pattern minh họa: không triển khai trong hệ thống thật.
@GetMapping("/partner/shipments/{id}")
public OrderEntity getOrderForStatusPartner(
        @PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Đoạn trên bỏ qua cả **tenant/resource authorization** và **field projection**. Khi OrderEntity thêm property, serializer có thể phát ra field mới mà controller không đổi. Đây là cách thiết kế **không nên dùng**.

### 27.2. DTO giới hạn theo purpose

~~~java
import java.time.Instant;

public record PartnerShipmentStatus(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}
~~~

Tạo DTO **không tự cung cấp authorization**; cần current identity/assignment và resource scope trước khi lấy dữ liệu.

### 27.3. Domain ports với quyền rõ ràng

~~~java
import java.time.Instant;
import java.util.Optional;

record AuthorizedPartnerContext(
        String partnerRef,
        String tenantRef,
        String purposeRef,
        String assignmentRef) {}

record StatusRecord(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}

interface PartnerContextVerifier {
    AuthorizedPartnerContext requireAuthorized(
            String authenticatedPartnerRef,
            String shipmentRef);
}

interface ShipmentStatusQuery {
    Optional<StatusRecord> findApprovedStatus(
            AuthorizedPartnerContext context,
            String shipmentRef);
}

public final class PartnerStatusService {
    private final PartnerContextVerifier verifier;
    private final ShipmentStatusQuery query;

    public PartnerStatusService(
            PartnerContextVerifier verifier,
            ShipmentStatusQuery query) {
        this.verifier = verifier;
        this.query = query;
    }

    public PartnerShipmentStatus statusForPartner(
            String authenticatedPartnerRef,
            String shipmentRef) {
        AuthorizedPartnerContext context =
            verifier.requireAuthorized(
                authenticatedPartnerRef, shipmentRef);

        StatusRecord record = query
            .findApprovedStatus(context, shipmentRef)
            .orElseThrow(() -> new IllegalArgumentException(
                "NOT_FOUND_OR_NOT_AUTHORIZED"));

        return new PartnerShipmentStatus(
            record.partnerShipmentRef(),
            record.status(),
            record.occurredAt());
    }
}
~~~

Đây là khung Java 17 cho **domain boundary**, không phải implementation hoàn chỉnh. **requireAuthorized** phải đối chiếu trusted principal, tenant, resource, purpose, assignment và policy; repository phải query đúng role/fields.

### 27.4. Sai lầm chuyển entity sang JSON rồi mới remove fields

Nếu service serialize full entity vào byte[] trước, raw data đã hình thành trong memory/log hoặc tracing hook. Cách mạnh hơn là **lấy đúng projection ở DB và tạo DTO tối thiểu**, sau đó serialize. Đặt control trước boundary nhạy cảm.

### 27.5. Field omission khác masking

Nếu contract yêu cầu **không gửi recipientPhone**, nên omit field; không cần thêm trường recipientPhone đã che nếu cả trường đó không cần. Masking có thể phù hợp cho UI actor được xem một phần, không mở rộng purpose.

## 28. PostgreSQL: Phát hiện cột và bản sao không có purpose rõ ràng

SQL có thể giúp **tìm candidate** nhưng không kết luận một mình field không còn cần; cần đối chiếu owner, obligation, lineage, consumers, holds và rules. Ví dụ PostgreSQL dưới là schema metadata trong sandbox.

### 28.1. Catalog quyết định tối thiểu

~~~sql
CREATE TABLE data_purpose_field_decision (
    decision_ref       TEXT PRIMARY KEY,
    asset_ref          TEXT NOT NULL,
    field_path         TEXT NOT NULL,
    purpose_ref        TEXT NOT NULL,
    approved_action    TEXT NOT NULL,
    data_owner_ref     TEXT NOT NULL,
    policy_version     TEXT NOT NULL,
    decision_state     TEXT NOT NULL,
    effective_at       TIMESTAMPTZ NOT NULL,
    next_review_at     TIMESTAMPTZ,
    CHECK (approved_action IN (
        'COLLECT', 'USE', 'SHARE', 'PRESERVE', 'DISPOSE', 'RESTRICT'
    ))
);

CREATE TABLE data_copy_inventory (
    copy_ref           TEXT PRIMARY KEY,
    source_asset_ref   TEXT NOT NULL,
    target_asset_ref   TEXT NOT NULL,
    target_kind        TEXT NOT NULL,
    purpose_ref        TEXT,
    custodian_ref      TEXT,
    retention_policy_ref TEXT,
    inventory_state    TEXT NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL
);

CREATE TABLE data_disposition_evidence (
    evidence_ref       TEXT PRIMARY KEY,
    decision_ref       TEXT NOT NULL,
    copy_ref           TEXT NOT NULL,
    outcome_state      TEXT NOT NULL,
    method_ref         TEXT NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    limitation_ref     TEXT
);
~~~

Schema lưu **metadata tham chiếu**, không raw contact/ID document. Refs cũng có thể linkable nên cần ACL, audit, retention và trusted writers. Foreign keys/version controls cần bổ sung khi triển khai thực.

### 28.2. Tìm copies không có purpose/owner

~~~sql
SELECT copy_ref, source_asset_ref, target_asset_ref,
       target_kind, inventory_state
FROM data_copy_inventory
WHERE purpose_ref IS NULL
   OR custodian_ref IS NULL
   OR retention_policy_ref IS NULL
   OR inventory_state IN ('UNKNOWN', 'REVIEW_REQUIRED')
ORDER BY target_kind, copy_ref;
~~~

Query tìm **candidates cần review**, không tự suy mọi copy trái policy. Backup có thể gắn retention ở asset cha, derived cache có thể do domain owner khác phụ trách; cần metadata mapping chính xác.

### 28.3. Field decisions đến kỳ review

~~~sql
SELECT decision_ref, asset_ref, field_path,
       purpose_ref, approved_action, data_owner_ref
FROM data_purpose_field_decision
WHERE decision_state IN ('REVIEW_REQUIRED', 'UNJUSTIFIED')
   OR (
     next_review_at IS NOT NULL
     AND next_review_at < CURRENT_TIMESTAMP
   )
ORDER BY asset_ref, field_path;
~~~

Một field decision cũ có usage mới cần review. **ACTIVE** không tự chứng minh hiện đúng purpose hoặc implemented tại runtime.

### 28.4. SQL string check không chứng minh data minimization

Tìm câu SELECT * không bao phủ procedures/views/ORM. Test **actual columns/rows returned với reporting principal**, đồng thời xác minh trusted tenant context và per-purpose permissions.

### 28.5. Không dùng DELETE FROM làm remediation tùy tiện

Không chạy xóa customers chỉ dựa vào last_seen date. Cần **applicable retention decision, active workflow guards, verified subject/tenant binding, hold checks và per-target evidence**. SQL chỉ hỗ trợ khám phá/thiết kế, không thay approval.

## 29. JUnit: Kiểm thử DTO tối thiểu và quyền theo tenant

Unit tests nên chứng minh **kết quả chỉ chứa fields được duyệt** và **không cấp quyền khi requester không hợp lệ**. Nhưng unit test chưa đủ kiểm tra serializer, database role, logs hoặc vendor sink.

### 29.1. JUnit Jupiter với các domain types mục 27

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class PartnerStatusServiceTest {

    @Test
    void approvedPartnerGetsOnlyThreeStatusFields() {
        PartnerContextVerifier verifier = (partner, shipment) ->
            new AuthorizedPartnerContext(
                partner, "SYN-TENANT-A",
                "shipment_status_sync", "SYN-ASSIGNMENT-A");

        ShipmentStatusQuery query = (context, shipment) ->
            Optional.of(new StatusRecord(
                "SYN-PARTNER-041", "DELIVERED",
                Instant.parse("2026-11-30T09:00:00Z")));

        var service = new PartnerStatusService(verifier, query);
        var result = service.statusForPartner(
            "SYN-PARTNER-A", "SYN-SHIPMENT-A-041");

        assertEquals("DELIVERED", result.status());
        var names = Arrays.stream(
            PartnerShipmentStatus.class.getRecordComponents()
        ).map(component -> component.getName())
         .collect(Collectors.toSet());

        assertEquals(Set.of(
            "partnerShipmentRef", "status", "occurredAt"), names);
        assertFalse(names.contains("recipientPhone"));
        assertFalse(names.contains("deliveryAddress"));
    }

    @Test
    void otherTenantRequestIsRejectedBeforeQuery() {
        PartnerContextVerifier verifier = (partner, shipment) -> {
            if ("SYN-SHIPMENT-B-041".equals(shipment)) {
                throw new SecurityException("NOT_AUTHORIZED");
            }
            return new AuthorizedPartnerContext(
                partner, "SYN-TENANT-A",
                "shipment_status_sync", "SYN-ASSIGNMENT-A");
        };

        ShipmentStatusQuery neverCallQuery = (context, shipment) -> {
            fail("Unauthorized query must not run");
            return Optional.empty();
        };

        var service = new PartnerStatusService(
            verifier, neverCallQuery);

        assertThrows(SecurityException.class, () ->
            service.statusForPartner(
                "SYN-PARTNER-A", "SYN-SHIPMENT-B-041"));
    }

    @Test
    void noApprovedStatusDoesNotReturnFullEntity() {
        PartnerContextVerifier verifier = (partner, shipment) ->
            new AuthorizedPartnerContext(
                partner, "SYN-TENANT-A",
                "shipment_status_sync", "SYN-ASSIGNMENT-A");
        ShipmentStatusQuery query = (context, shipment) ->
            Optional.empty();

        var service = new PartnerStatusService(verifier, query);
        var ex = assertThrows(
            IllegalArgumentException.class, () ->
                service.statusForPartner(
                    "SYN-PARTNER-A", "SYN-MISSING"));
        assertEquals("NOT_FOUND_OR_NOT_AUTHORIZED",
                     ex.getMessage());
    }
}
~~~

### 29.2. Giới hạn của các tests

Verifier và query trong ví dụ là **test doubles**. Unit test có thể pass trong khi production connector lấy sai tenant, JSON serializer thêm field hoặc APM log raw request. Cần integration với **trusted auth source, actual DB projection, network test sink và telemetry scan**.

### 29.3. Regression khi schema thêm field

Khi developer thêm recipientPhone vào DTO, test field set FAIL. Đồng thời CI cần verify **compiled schema, actual HTTP bytes và Kafka event payload** vì dữ liệu có thể được gửi qua boundary khác không dùng DTO này.

### 29.4. Positive và negative test cân bằng

Quá nghiêm dẫn tới deny tất cả operations và gây outage; quá lỏng gây leak. Test cả **authorized courier receives minimum contact for active assignment** và **status analytics/partner cannot read contact**, theo chính sách được duyệt.

## 30. Integration/E2E: Chứng minh “không thu, không giữ, không chia sẻ”

Kiểm thử minimization phải quan sát **actual behavior ở từng ranh giới** thay vì chỉ tin cấu hình hoặc tên method.

### 30.1. Test harness với dữ liệu synthetic

~~~yaml
fixtureSetRef: SYN-JUST-IN-CASE-RETENTION-V3
realProductionDataUsed: false

tenants:
  - tenantRef: SYN-A
    accountRef: SYN-ACCOUNT-A
    localOrderRef: "041"
    contactMarker: SYN-CONTACT-A
  - tenantRef: SYN-B
    accountRef: SYN-ACCOUNT-B
    localOrderRef: "041"
    contactMarker: SYN-CONTACT-B

testTargets:
  - SOURCE-DB
  - STATUS-API
  - EVENT-TOPIC
  - CDC-RAW-LANE
  - LOG-APM-SINK
  - BI-AGGREGATION
  - PARTNER-TEST-HTTP-SINK
  - SEARCH-OCR
  - VENDOR-SANDBOX
  - BACKUP-RESTORE-ISOLATED

controls:
  liveRecipients: forbidden
  realCredentials: forbidden
  ephemeralTestFiles: required
  preserveRawTestOutputsByDefault: false
~~~

Fixtures có cùng localOrderRef giữa tenants để bắt lỗi khi một query thiếu tenant predicate. Tên markers hoàn toàn hư cấu. Không gửi sang live email/SMS/partner endpoints.

### 30.2. Test levels và oracle

| Level | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Unit DTO | Field type/set mong muốn | Runtime egress bytes |
| SQL integration | Query/projection and role results | APM/logger copy |
| HTTP integration | Request/response serialization | Kafka/SDK/vender |
| SDK network capture | Event body/destination thực | Vendor historical retention |
| Broker replay test | Lifecycle/version guard | Search index đã cập nhật nếu chưa probe |
| DLP test sink | Detection/block at one channel | Mọi channel/format |
| Vendor sandbox | Connector behavior within test | Production subprocessor copies |
| Restore drill | Reconciliation under test snapshot | Mọi snapshot/region |
| Governance review | Approved reason/rights | Enforcement PASS |

### 30.3. “Không thấy dữ liệu” chỉ có ý nghĩa khi test đủ phạm vi

Nếu tester không thấy phone trong API response, vẫn có thể phone đã vào request log. Nếu BI view không có raw contact, data lake bronze vẫn có. E2E bao phủ **known sources/targets, interception points, derivatives, supported formats và versions**, báo UNKNOWN cho nơi chưa kiểm chứng.

### 30.4. Bằng chứng tối thiểu

Lưu **caseRef, input marker category, allowed/denied fields, boundaryRef, testVersion, observed outcome, evidenceRef, timestamp**. Không đính kèm full raw payload hoặc credential vào ticket; dùng restricted synthetic test sink nếu cần đối chiếu bytes.

## 31. Metrics và tín hiệu “dữ liệu đang bị tích trữ quá mức”

Một chương trình minimization cần số đo đủ chỉ ra **vì sao dữ liệu tồn tại**, không đánh giá sự thành công bằng việc disk đã dùng bao nhiêu TB.

### 31.1. Metrics quan trọng

| Metric | Tác dụng | Caveat |
| --- | --- | --- |
| Assets có purpose/owner rõ | Governance coverage | Unknown assets làm denominator sai |
| Fields không có purpose approval | Prioritized review backlog | Không tự kết luận phải xóa |
| Data copies chưa có retention policy | Lifecycle coverage gap | Some metadata inherited |
| Unused/rarely used fields by approved window | Candidates for review | Legitimate infrequent use |
| New schema fields not classified | Change-control risk | Classifier có false negatives |
| External recipients per sensitive dataset | Sharing exposure | Cần phân biệt active/retired |
| Raw log findings | Excess telemetry | Scanner coverage giới hạn |
| SDK autocapture destinations | Collection scope drift | Remote config có thể đổi |
| Expired experiments with retained copies | Cleanup debt | Approved exception có thể còn |
| Retention exceptions overdue review | Governance debt | Một hold có thể vẫn hợp lệ |
| Deletion targets still pending/unknown | Lifecycle debt | Independent proof may be unavailable |
| Data subject correction replay failures | Integrity/resurrection risk | Test scope không exhaustive |
| Storage by category/age/purpose | Cost/risk insight | Không dùng để suy legal retention |
| Ratio of aggregate to raw analytics use | Minimization direction | Aggregate small-cell có risk |
| Evidence freshness/coverage | Confidence in results | PASS version cũ stale |
| Reintroduced removed fields after deploy | Regression detection | CI schema coverage có thể thiếu |

### 31.2. Tránh metric chỉ thúc đẩy xóa

Nếu KPI là “xóa nhiều rows nhất”, team có thể xóa cả records cần giữ. Đo **tỷ lệ dữ liệu không có purpose đã được review và xử lý đúng**, **tỷ lệ newly introduced fields được duyệt trước release**, và **số paths có effective minimization**.

### 31.3. Dashboard phải công bố blind spots

Một tổng hợp 95% known asset coverage chưa phản ánh **shadow SaaS, unscanned PDFs hoặc historical backups**. Gắn **inventory confidence, unsupported format count, unknown recipient count và evidence age** với mọi claim.

### 31.4. Metrics không trở thành kho PII

Không dùng customerEmail, phone, exactGPS hoặc orderRef thật làm high-cardinality labels. Dùng **purposeRef, assetCategory, riskBand, outcome, serviceVersion và aggregated counts**; exception investigation phải giữ riêng quyền.

## 32. Sai lầm khi đo, giả định và chứng minh đã xử lý

Anti-pattern giữ data vì có thể hữu ích thường có **bằng chứng yếu nhưng lời khẳng định mạnh**. Một vài lỗi kiểm thử/gov phổ biến:

### 32.1. “Zero access = no need”

Một bằng chứng giao dịch có thể hợp lệ dù chỉ truy cập vài lần một năm. Access frequency thấp chỉ là **candidate signal**, cần phối hợp records/retention owner.

### 32.2. “Có một query đọc = có purpose”

Một analyst script SELECT contact hằng ngày không chứng minh raw contact cần cho báo cáo. Phải xem **approved purpose và feasible minimal alternative**.

### 32.3. “Encrypted = safe to keep forever”

Encryption là safeguard quan trọng, nhưng data thừa vẫn tạo **key management, privileged access, leaks ở decrypt endpoints và subject rights overhead**. KMS có thể không thu hồi plaintext downloaded copies.

### 32.4. “Masked UI = data deleted”

Masked display hoặc SQL view chỉ giảm visibility ở một lớp. Backend/source/BI/backup có thể còn raw value. Mapping phải mô tả **masked, restricted, omitted, anonymized, disposed** là các trạng thái khác nhau.

### 32.5. “Soft deleted = no retention risk”

Một row có deleted_at vẫn có thể bị internal query, CDC hoặc export đọc; query cần đúng predicates nhưng **underlying retention** vẫn phải quyết định.

### 32.6. “Vendor ACK = all copies erased”

API ACK có thể chỉ là acceptance. Cần per-target evidence với rõ **provider main data, onward processors, backups và limitations**.

### 32.7. “No scanner alert = no personal data”

Scanner có false negatives, unsupported formats và blind paths. Một file encrypted không scan được phải là UNKNOWN/UNSCANNABLE, không CLEAN.

### 32.8. “Xóa source rồi backup restore sau cũng được”

Nếu restore không reapply decisions trước serving, data cũ có thể quay lại API/index. Thiết kế restore gate và thử thật với snapshots synthetic.

### 32.9. “Mọi người đều có thể giữ vì compliance”

Compliance obligations có **scope/authority/time/purpose**, không là quyền lưu mọi raw field vô thời hạn. Gắn retentionPolicyRef, holdRef và reviewers theo context.

### 32.10. “Đã có data lake thì cho AI dùng luôn”

Model training/evaluation là processing purpose cần đánh giá riêng. Approval ingestion không tự bao gồm **AI provider, model logs, RAG tools và derived embeddings**.

### 32.11. “Data đã ẩn danh vì hash customerId”

Hash/tokenization có thể link được qua dictionary, mapping vault hoặc joins. Cần re-identification risk assessment trước khi coi dữ liệu không liên quan tới subject.

### 32.12. “Test PASS tức production luôn PASS”

SDK remote config, vendor accounts, IAM roles và data schema có thể khác staging. Ghi **environment, version, time window, sampled path, evidence freshness**. Không reuse PASS vô thời hạn.

## 33. Governance workflow: Phản biện một đề xuất “giữ lại cho chắc”

Khi một nhóm đề nghị giữ thêm fields hoặc lâu hơn, cần quy trình phản biện **mang tính hỗ trợ thiết kế**, không chỉ trả lời yes/no bằng cảm tính. Kết quả tốt nhất có thể là **minimize, restrict, preserve có căn cứ, defer, approve bounded experiment hoặc reject**.

### 33.1. Mẫu hội thoại review

**Đề xuất:** “Giữ toàn bộ deliveryNote và lịch sử exact GPS trong data lake vì tương lai có thể phân tích tối ưu tuyến.”

**Câu hỏi của owner:**
- Đầu ra hoặc bài toán quyết định tuyến nào đã được xác nhận?
- Có cần full free text hay chỉ **zone, timeBucket và routeDeviationBand**?
- Có dữ liệu **synthetic hoặc aggregate** đủ chứng minh ý tưởng không?
- Model/BI consumer có cần lịch sử subject-level không?
- Những recipients/providers nào sẽ nhận dữ liệu?
- Có nhu cầu một **bounded pilot** không? Tiêu chí kết thúc là gì?
- Data đã được thu/lưu vì purpose nào trước đây?
- Nếu kết quả pilot không đạt, cleanup source/derived copies thế nào?

**Quyết định mẫu:** Không duyệt raw bulk export; chấp nhận một **synthetic pilot và aggregate route metrics** với output cụ thể, kiểm thử re-identification, review lại nếu business đề xuất raw scope mới.

### 33.2. Mô hình người có trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Business data owner | Approve necessity/purpose và giới hạn |
| Product owner | Chứng minh use case, metrics và dependency |
| Data steward | Inventory, source lineage, classification và review |
| Data engineer | Projection, storage, cleanup và migrations |
| Security | Least privilege, egress, incidents, encryption and logs |
| Privacy/legal/records | Applicable rights, contracts, retention/hold decisions |
| Vendor/processor manager | Recipient/onward use/data lifecycle evidence |
| QA/assurance | Synthetic test, effective access/egress checks |
| SRE/DR | Backup, restore reconciliation, operational risk |

Bảng là **minh họa RACI**, không áp một vai trò pháp lý cố định cho mọi tổ chức. Những approval bắt buộc phải theo charter và applicable rules.

### 33.3. Approval không là implementation proof

Một owner có thể duyệt only-status fields nhưng Kafka producer vẫn gửi raw contact. State phải là **APPROVED_NOT_VERIFIED** hoặc **ENFORCEMENT_FAILED**, không được nâng thành COMPLIANT chỉ vì ticket Approved.

### 33.4. Gắn approval với version

Nếu SDK, DTO, vendor region, schema hoặc purpose thay đổi, approval có thể không còn đúng. Mapping cần **decisionRef + policyVersion + implementationVersion + recipientRef + end/review triggers**.

## 34. Failure injection: Khi dọn dữ liệu thừa gặp hệ thống phân tán

Data cleanup thường thất bại không phải vì SQL sai mà vì **một target lỗi, event replay trái thứ tự, batch chạy trùng hoặc dependencies chưa được tìm thấy**. Không nên biến một lỗi trong job thành mất dữ liệu hợp lệ hoặc báo xóa hoàn tất giả.

### 34.1. Ma trận failure

| Failure mode | Đòi hỏi xử lý |
| --- | --- |
| Worker timeout sau khi DB commit | Idempotent retry, readback state |
| Kafka delete event phát lặp | No double harmful actions |
| Correction V4 đến sau deletion V5 | No data resurrection |
| Search reindex chạy từ stale source | Current lifecycle guard |
| Vendor nhận DELETE HTTP 202 nhưng chưa callback | PENDING_EXTERNAL, escalation |
| Provider says record deleted but backups unknown | Evidence limitation |
| Retention job thấy hold mới | Re-evaluate before destructive action |
| Hold release khi job đang pause | Plan/version re-evaluation |
| DB migration làm legacy client lỗi | Staged contract release |
| Restore snapshot cũ | Reapply current decisions before serving |
| S3 versioned object còn old raw data | Version/lifecycle inventory |
| Log processor đã log body trước redaction | Remediate raw log copies |
| Analytics exports đã tải xuống | Recipient/copy disposition review |
| CI synthetic file chưa được cleanup | Test artifact lifecycle |
| SDK rollback bật lại autocapture | Rollback guard and new tests |
| Owner approval expired giữa job | Stop/review sensitive new egress |
| Resource thuộc nhiều subjects | Mixed-data protection |
| Two tenants trùng local order ID | Trusted tenant binding |

### 34.2. Các trạng thái khác nhau

**REQUESTED** nghĩa task đã tạo; **APPLIED_REPORTED** nghĩa worker/provider báo có tác động; **VERIFIED_FOR_TARGET** nghĩa có evidence hiệu lực; **EXCEPTION_APPROVED** nghĩa còn giữ theo policy có scope; **UNKNOWN** nghĩa chưa đủ quan sát. **DONE** ở dashboard không được tự đồng nhất tất cả những điều trên.

### 34.3. Không undo deletion trái quyết định

Nếu cleanup đúng đã xóa raw phone, một feature deploy rollback không được tự restore nó từ backup để “phục hồi tính năng” mà không có current policy review. Compensation phải theo **authorized purpose, evidence và data lifecycle**, không phải tự tạo lại bản sao thừa.

### 34.4. Sự kiện chậm trong offline clients

Mobile clients có thể lưu event chứa data cũ rồi flush sau khi user thay đổi consent/purpose hoặc dữ liệu đã bị hạn. Test current decision ở **sending boundary và downstream ingestion**, không tin event timestamp/client state làm authority.

## 35. Lộ trình thay anti-pattern bằng kiến trúc ít dữ liệu hơn

Một tổ chức lâu năm không thể chuyển tất cả legacy tables sang minimal DTO trong một đêm. Roadmap nên giảm exposure **từng lớp** với ưu tiên theo risk/impact và dependencies.

### 35.1. Wave 0 — Bảo vệ ngay những nơi rủi ro cao

- Ngăn log raw bearer tokens, secrets và contact ở broad telemetry.
- Review public object shares, bulk exports và vendor egress.
- Hạn chế access vào raw data lake; audit actual privileges.
- Ngừng new unapproved SDK autocapture và new raw fields.
- Không chạy large delete trước khi owner/hold/source review.
- Tạo incident/exception process nếu có affected real data.

### 35.2. Wave 1 — Đặt scope cho future collection

- Purpose catalog, owner assignments, field contracts.
- Strict DTO projections và consumer/schema registry.
- Access/tenant resource policies theo current assignments.
- Recipient-specific output và no-live test sinks.
- Automated schema/SDK/egress drift gates.
- Safe telemetry và synthetic negative tests.

### 35.3. Wave 2 — Giảm và xử lý dữ liệu đã tích lũy

- Xác định **unused/unjustified candidates** bằng inventory và use metrics.
- Review retention/holds, legal/contract conditions.
- Migrate dependent BI/analytics/reports sang minimal views.
- Delete/restrict/archive có scope và idempotency.
- Propagate đến cache/search/OCR/events/SaaS/backup mechanisms.
- Verify per-target state, lưu evidence tối thiểu.

### 35.4. Wave 3 — Assurance liên tục

- Change-event ownership review khi schema/SDK/vendor đổi.
- Periodic retention and exception review theo policy risk.
- Reconciliation sau DR restore, CDC reprocessing, major migration.
- CI/CD kiểm thử field/row/recipient contracts và wrong-tenant cases.
- Dashboard có coverage confidence và UNKNOWN targets.
- Incident learnings cập nhật contracts và owner decisions.

### 35.5. Tiêu chí ưu tiên

Ưu tiên data có **sensitivity cao, nhiều recipients/copies, quyền truy cập rộng, thiếu purpose, live external egress, ingestion rate lớn và evidence yếu**. Nhưng không dùng risk score để loại bỏ các mandatory obligations hoặc xóa hồ sơ trái quy định.

### 35.6. Cắt giảm kỹ thuật phải đo bằng kết quả

Một code change remove field không đủ nếu publisher khác vẫn gửi, warehouse chứa historical copies hoặc vendor tiếp tục serving old data. Mỗi wave cần **actual field/copy results** và case cho rollback/restore.

## 36. Incident playbook: Khi dữ liệu “để dành” bị lộ hoặc dùng ngoài mục đích

Một sự cố có thể xuất phát từ **dữ liệu đã được tích trữ lâu**, dù code mới không còn dùng chúng. Ví dụ một APM account bị xâm phạm làm lộ raw request bodies; một partner cũ còn file export; AI tool đọc archived support cases.

### 36.1. Trình tự triage/containment

1. **Record findingRef:** Điểm phát hiện, phạm vi asset, category và time window.
2. **Phân loại thực tế:** Synthetic failure, suspected event hay verified exposure.
3. **Xác định owner và authority:** Business, security incident lead, privacy/legal/records.
4. **Contain new flow:** Chặn new egress, tắt raw logging/SDK capture, revoke grants.
5. **Bảo toàn evidence cần thiết với ACL:** Không dump raw sample lên chat/ticket chung.
6. **Inventory historical copies:** DB, logs, SIEM, CDC, DLQ, BI, SaaS, backups, local exports.
7. **Đánh giá purpose/legal/contract:** Cái gì đang giữ đúng căn cứ; cái gì thừa.
8. **Tách correction cho new flow và historical disposition**.
9. **Đánh giá downstream recipient/subprocessor:** Actual bytes, contractual handling.
10. **Chọn remediation:** Delete/restrict/rotate/rekey/quarantine khi phù hợp.
11. **Kiểm thử hiệu lực:** Synthetic egress, role deny, restored snapshot, query results.
12. **Thông tin trung thực:** Phân biệt APPLIED, VERIFIED, EXCEPTION, UNKNOWN.
13. **Đánh giá nghĩa vụ thông báo theo rule áp dụng:** Không tự bịa ngưỡng hoặc thời hạn.
14. **Root cause:** Tại sao purpose/retention/lineage review chưa phát hiện?
15. **Prevent recurrence:** DTO/SDK policy, owner review, CI tests, monitoring.
16. **Close by scope:** Chỉ đóng những mục có bằng chứng phù hợp; còn lại có owner/next action.

### 36.2. Mẫu finding metadata-only

~~~json
{
  "findingRef": "SYN-EXCESS-DATA-041",
  "assetRef": "STATUS-API-LOGS",
  "dataCategory": "personal_contact",
  "failureStage": "OVER_COLLECTION_AND_RETENTION",
  "causeCode": "FULL_REQUEST_BODY_LOGGING",
  "observedEffect": "SYNTHETIC_MARKER_FOUND_IN_APM_SINK",
  "classificationPolicyVersion": "CLASS-V4",
  "implementationVersion": "APP-V3",
  "businessOwnerRef": "LOGISTICS-DATA-OWNER",
  "remediationOwnerRef": "OBSERVABILITY-PLATFORM",
  "evidenceRef": "SYN-RESTRICTED-EVIDENCE-041",
  "outcomeState": "REMEDIATION_REQUIRED"
}
~~~

Đây là ví dụ với synthetic marker; không lưu raw phone, token, full request hoặc passport scan vào finding record.

### 36.3. Incident closure không đồng nghĩa mọi copy biến mất

Một APM hotfix có thể chặn collection mới, nhưng **historical vendor log archives** vẫn đang trong review hoặc chưa có proof. Report **future collection fixed, old copies pending/unknown** thay thông báo “đã giải quyết toàn bộ”.

### 36.4. Lessons learned hướng vào nguyên nhân tổ chức

Nếu nguyên nhân là **không có data owner, không có field-purpose contract, ký DPA nhưng không kiểm tra payload, hoặc thiếu restore gate**, hãy sửa chính process này. Chỉ thêm regex redaction mà vẫn giữ full entity everywhere là vá một lớp, anti-pattern còn tồn tại.

## 37. Case study: Nền tảng giao vận giữ dữ liệu “cho AI sau này”

### 37.1. Bối cảnh giả định

Một nền tảng **giao vận đa tenant** có Spring Boot backend, mobile courier app, Kafka, PostgreSQL, object storage, BI warehouse, APM và SaaS hỗ trợ khách hàng. Sau một năm vận hành, product team đề xuất xây **Status Intelligence** để báo cáo tỷ lệ giao đúng giờ và tối ưu phân công.

~~~text
Customer and Shipment source DB
  -> Customer status REST API
  -> Courier mobile app + SDK
  -> Full OrderEntity Kafka events
  -> Raw CDC into BI lake
  -> Partner status webhook
  -> Proof PDF / OCR / search
  -> AI/RAG support assistant
  -> APM/security telemetry
  -> CRM SaaS and backup/DR
~~~

Đội tích hợp ban đầu chọn gửi **full OrderEntity** đến data lake và vendor, với lý do **“giữ tất cả để có thể làm machine learning sau này”**. Object chứa recipientPhone, fullDeliveryAddress, exactGPS, deliveryNote, proofDocumentRef và nhiều fields không dùng trong dashboard.

### 37.2. Synthetic inventory

| Asset/field | Tình trạng hiện tại | Risk/necessity |
| --- | --- | --- |
| Shipment.status | Cần cho giao hàng và báo cáo | Keep scoped |
| statusUpdatedAt | Cần nhưng analytics chỉ cần timeBucket | Coarsen for BI |
| orderRef | Cần ở operational source | Partner alias/aggregate in BI |
| recipientPhone | Cần cho assigned courier case | Not for status partner/BI |
| deliveryAddress | Cần cho active delivery | Not for analytics/raw history by default |
| exactGPS | Được thu mọi vài giây | Assess purpose, precision and frequency |
| deliveryNote | Free-text ở logs/Kafka | High sensitivity/overcollection risk |
| proof PDF | Đã tạo OCR text và vector chunks | Separate evidence/derived lifecycle |
| crash logs | Raw request/response body | Immediate logging review |
| support SaaS | Sync whole customer profile | Recipient contract gap |
| backups | Snapshots nhiều môi trường | Restore/retention/hold review |
| test database | Copy từ prod cũ | Replace with synthetic and cleanup |

Không phải cột nào “có nguy cơ” cũng phải xóa ngay. Mỗi field/copy phải qua purpose/retention/hold và technical dependency review.

### 37.3. Chứng minh dashboard chỉ cần aggregate

Output cần là:

~~~json
{
  "regionZone": "SYN-ZONE-03",
  "timeBucket": "SYN-WEEK-48",
  "statusCategory": "DELIVERED",
  "aggregateOrderCount": 120
}
~~~

Dữ liệu trên hoàn toàn giả định. Kỹ thuật viên kiểm tra user story và BI queries: dashboard không hiển thị recipientPhone, deliveryNote hay exactGPS. Chủ dữ liệu yêu cầu chuyển từ **raw CDC full entity** sang **purpose-specific aggregate view**, cùng đánh giá small-cell/linkability và quyền truy cập.

### 37.4. Field-purpose decision

| Field | Courier đang được phân công | Customer status | BI dashboard | Status partner |
| --- | --- | --- | --- | --- |
| status | Keep for task | Include allowed | Aggregate | Include |
| occurredAt | Keep | Include if needed | Bucket | Include |
| partnerShipmentRef | Keep | Scoped reference | Omit raw | Include |
| recipientPhone | Conditionally keep | Omit | Omit | Omit |
| fullAddress | Conditionally keep | Omit | Omit | Omit |
| exactGPS | Only approved operational purpose | Omit | Coarsen/not collect | Omit |
| deliveryNote | Only case/task | Omit | Omit | Omit |
| proofDocument | Approved evidence access | Separate permission | Omit | Omit |

**Conditionally keep** không phải permission tự động. Nó đòi current actor/resource assignment, scope, valid purpose và lifecycle.

### 37.5. Kế hoạch kỹ thuật

1. **Không mở rộng data lake thêm:** Dừng new full entity export sau khi có migration path an toàn.
2. **Tạo PartnerShipmentStatus DTO** và Spring Boot service authorization theo assignment.
3. **Chuyển BI sang aggregate view**, deny raw contact columns với reporting principal.
4. **Đổi Kafka status event**, bỏ contact/location/free text khỏi key/header/body.
5. **Tắt/giới hạn SDK autocapture**, kiểm tra offline queue và crash reporting.
6. **Đổi APM logging** sang category/errorCode/traceRef, không lưu raw body/token.
7. **Review support SaaS fields**, partner/subprocessor retention và downloaded exports.
8. **Tách document/evidence vault** theo quyền, review OCR/search/vector copy lineage.
9. **Chốt retention/hold decisions** theo asset/category và applicable policy.
10. **Dọn backlog theo đợt** với canary và idempotent operations.
11. **Đối soát backup/restore gate** với current data subject decisions.
12. **Tạo regression suite** để future schema/SDK changes không tái phát.
13. **Báo PARTIAL/UNKNOWN** nếu vendor archives/backup targets thiếu independent proof.

### 37.6. Sơ đồ remediation

~~~mermaid
flowchart TD
    A[Discover full entity collection paths] --> B[Business purpose and owner review]
    B --> C[Minimal field and aggregate contracts]
    C --> D[Block new unnecessary data egress]
    D --> E[Migrate producers, consumers and SDK]
    E --> F[Review holds and retention for backlog]
    F --> G[Dispose/restrict eligible source and copies]
    G --> H[Verify DB, BI, logs, SaaS, search and backup]
    H --> I{Coverage complete for decided scope?}
    I -->|Yes| J[Report verified scope and monitor]
    I -->|No| K[Partial/unknown with owner and next actions]
    K --> H
~~~

### 37.7. Tình huống bất ngờ số một: Partner còn raw CSV

API mới không còn phone, nhưng một vendor đã tải full CSV từ legacy export. Revoke API token không xóa downloaded copy. Vendor-management owner cần **contractual follow-up, disposition/retention evidence và limits**; không báo rằng hotfix đã thu hồi mọi copies.

### 37.8. Tình huống bất ngờ số hai: Backup restore hồi sinh old phone

Source DB đã dọn một contact field; DR restore từ snapshot trước dọn và rebuild search index đã tái đưa old phone vào query. Release gate phải **load current decisions, reconcile/delete/restrict affected records và test authorized serving** trước khi mở traffic.

### 37.9. Tình huống bất ngờ số ba: Dữ liệu “aggregate” vẫn suy người

Một zone/timeBucket chỉ có một shipment có thể khiến report suy ra một cá nhân khi kết hợp với nguồn khác. Owner cần **aggregation inference-risk review, suppression/threshold/coarsening** phù hợp thay vì auto coi mọi aggregate anonymous.

### 37.10. Kết quả nghiệm thu hư cấu

~~~text
STATUS_PARTNER_FIELD_SET:            VERIFIED
STATUS_PARTNER_TENANT_SCOPE:         VERIFIED
BI_AGGREGATE_VIEW:                  VERIFIED
BI_BASE_CONTACT_ROLE_DENY:          VERIFIED
NEW_MOBILE_AUTOCAPTURE_BLOCK:       VERIFIED
APP_REQUEST_BODY_LOGGING:           VERIFIED
KAFKA_V1_BACKLOG_DISPOSITION:       PARTIAL
SUPPORT_SAAS_HISTORICAL_COPIES:     ACK_ONLY
BACKUP_RESTORE_RECONCILIATION:       PENDING
LEGACY_CSV_EXPORT_COPIES:           UNKNOWN

OVERALL: PARTIAL
~~~

Dù new collection đã được giảm đáng kể, overall còn PARTIAL khi historical copies chưa đủ chứng cứ. Đây là **kết quả mô phỏng**, không phải đánh giá bất kỳ doanh nghiệp thực nào.

### 37.11. Câu hỏi thảo luận

1. Vì sao dữ liệu hữu ích cho courier không tự hữu ích/hợp lệ cho BI?
2. Nếu dashboard không dùng phone, tại sao vẫn phải xét liệu operational source có cần phone?
3. Một field ít được truy cập nhưng có hold hợp lệ nên xử lý thế nào?
4. Nếu product muốn exactGPS liên tục “để có thể tối ưu tuyến”, câu hỏi necessity nào cần trả lời?
5. Vì sao Kafka key/header và DLQ cũng thuộc data inventory?
6. Mask phone trong UI có làm raw phone biến mất khỏi BI không?
7. Nếu vendor trả HTTP 202 cho delete, điều gì chưa được chứng minh?
8. Restore gate cần nạp nguồn quyết định nào?
9. AI prompt được lọc output nhưng vẫn nhận full customer profile, anti-pattern nằm ở đâu?
10. Khi một data owner nghỉ việc giữa cleanup, những quyết định và quyền nào cần chuyển?
11. Vì sao snapshot production không mặc nhiên được dùng làm QA fixture?
12. Một DLP scanner báo zero finding có thể đang thiếu điều gì?
13. Vì sao cần two tenants cùng local orderRef trong tests?
14. Nếu bỏ deliveryNote làm courier workflow fail, có thể giữ nguyên raw note cho mọi vendor không?
15. Những metrics nào cho biết việc tích trữ thừa thật sự đang giảm?
16. Kết luận “mọi dữ liệu đã được xóa” cần bằng chứng ở những targets nào?

## 38. Ma trận kiểm thử end-to-end của anti-pattern “Giữ dữ liệu vì có thể hữu ích”

| Case | Kỳ vọng |
| --- | --- |
| New field không có purposeRef | Review/reject collection |
| Field có purpose nhưng không có owner | Ownership review |
| Product nói “sau này dùng AI” không có task | Needs purpose/experiment decision |
| Một field không được đọc trong window | Candidate review, not automatic delete |
| Một field đang được code đọc nhưng purpose không rõ | Still review |
| Data phục vụ active delivery | Không xóa trước khi xét workflow |
| Invoice thuộc scoped approved hold | Preserve under restricted operations |
| Hold cho invoice được áp lên marketing data | Hold scope FAIL |
| Retention config không có trigger | Review, not indefinite default |
| Backup không có retention/owner | Inventory and risk finding |
| Backup restore đưa old consent flag | Restore/replay guard FAIL |
| Browser SDK autocapture contact | New excess collection FAIL |
| Mobile SDK rollback bật lại capture | Regression FAIL |
| Mobile offline queue gửi event cũ sau withdrawal | Current purpose guard |
| API nhận unknown sensitive nested field | Reject/controlled omission theo policy |
| API trả full CustomerEntity | Field scope FAIL |
| API status thêm recipientPhone khi schema đổi | Contract regression FAIL |
| Partner only status gets deliveryNote | Egress minimization FAIL |
| Gateway block nhưng test sink vẫn nhận contact | Actual enforcement FAIL |
| User A và B trùng local orderRef | No cross-tenant data leak |
| Client tự đặt tenantRef của B | Trusted binding/deny |
| Courier không còn assignment vẫn đọc contact | Effective access revoke FAIL |
| Support agent xem case không được giao | ABAC deny |
| Reporting DB role SELECT raw phone | Column scope FAIL |
| BI chỉ dùng zone counts | Minimum output test |
| BI small-cell aggregate linkable | Inference review |
| Data lake CDC copies all contact columns | Purpose/consumer review |
| Kafka key chứa phone | Event contract FAIL |
| Kafka DLQ lưu full old payload | Copy/retention finding |
| Kafka replay V1 hồi sinh field đã delete | Lifecycle guard FAIL |
| Application log chứa raw body | Safe telemetry FAIL |
| APM ghi Authorization header | Credential leak FAIL |
| DLP alert chứa matched phone | Evidence minimization FAIL |
| Zero DLP alerts khi scanner offline | Coverage UNKNOWN |
| PDF visible black box nhưng text layer còn phone | Redaction FAIL |
| OCR/search copy còn sau source delete | Target disposition incomplete |
| Vector index chứa linkable chunks | Derived copy lifecycle review |
| AI tool đọc unrelated tenant profile | Tool authorization FAIL |
| AI prompt còn contact mặc dù output không hiển thị | Input minimization FAIL |
| Provider prompt logging không inventory | Recipient/copy gap |
| Vendor DPA nhưng payload full profile | Recipient purpose FAIL |
| SaaS connector đổi account/region | Sharing review |
| Vendor backup chỉ ACK | Not VERIFIED |
| Vendor offboard nhưng old CSV vẫn nằm ở partner | Copy disposition unresolved |
| CI dùng prod clone cho routine tests | Synthetic policy FAIL |
| CI artifact chứa raw token | Test artifact cleanup FAIL |
| Test SMTP gửi tới inbox thật | Sandbox egress FAIL |
| Soft-deleted rows vẫn được BI SELECT | Serving restriction FAIL |
| Field bị DROP nhưng backup/raw lake còn | Data graph remediation pending |
| Dọn cleanup khi hold mới được đặt | Re-evaluate decision |
| Delete nhầm subject trùng email | Identity precision FAIL |
| DELETE worker retry sau timeout | Idempotent outcome |
| Correction V4 đến sau DELETE V5 | No old value resurrection |
| Reviewer phê duyệt field mà không có applicable basis review | Governance gate |
| Approval có nhưng runtime serialize extra fields | Enforcement FAIL |
| Retention exception không có scope/review trigger | Exception governance FAIL |
| Unknown consumer không nằm trong graph | Coverage UNKNOWN |
| Data inventory ghi 100% nhưng new vendor chưa có | Denominator drift finding |
| Test kết quả PASS trên old SDK V2, production V3 | Evidence stale |
| DSR response ghi all deleted khi vendor pending | Truthful response FAIL |
| Cleanup job success nhưng data vẫn phục vụ qua cache | Effective test FAIL |
| Encryption enabled nhưng over-shared data | Minimization still FAIL |
| Masked UI nhưng downloaded CSV raw | Export boundary FAIL |
| Data source đã dọn, restore chưa reconcile | Overall PARTIAL |
| Chủ thể rút request, pending operations vẫn chạy | Policy-defined cancellation/review |
| Data history cần legit forensic preservation | Scoped retention, not blind delete |
| Experiment kết thúc nhưng evaluation corpus còn | Expiry/cleanup finding |

### 38.1. Given–When–Then: Analytics không nhận raw contact

~~~text
Given:
  - A and B are two synthetic tenants
  - Both have localOrderRef "041"
  - Analytics purpose requires status counts by zone
When:
  - Source event and BI export pipelines run
Then:
  - Contact markers SYN-CONTACT-A/B absent at analytics sink
  - Reporting role cannot SELECT raw phone columns
  - Cross-tenant raw join is not permitted
  - Schema version and evidence scope recorded
~~~

### 38.2. Given–When–Then: Giữ hợp lệ nhưng không dùng sai

~~~text
Given:
  - An invoice record has an approved scoped hold
  - A separate marketing contact has no approved hold
When:
  - Purpose-end cleanup runs
Then:
  - Invoice is preserved with restricted evidence access
  - Marketing contact is disposed if decision approves
  - Analytics/AI do not receive preserved invoice raw fields
  - Hold review and exception evidence stay recorded
~~~

### 38.3. Given–When–Then: Vendor ACK không là xóa

~~~text
Given:
  - Data source deletion is verified
  - Vendor returns HTTP 202 for a delete request
  - Backup and subprocessor status are unknown
When:
  - Lifecycle status is aggregated
Then:
  - Vendor state is ACK_ONLY or PENDING
  - Overall state is PARTIAL / UNKNOWN
  - No universal deletion claim is emitted
  - Owner and next verification step are assigned
~~~

### 38.4. Given–When–Then: Restore không hồi sinh

~~~text
Given:
  - Current lifecycle ledger forbids serving old contact
  - An old synthetic backup still contains that field
When:
  - Disaster recovery restores the snapshot in isolation
Then:
  - Current decisions apply before serving
  - Unauthorized API/BI read of old contact is denied
  - Copy/lifecycle evidence records actual scope and gaps
~~~

## 39. Checklist thực hành tránh giữ dữ liệu vì “có thể hữu ích”

- **Purpose:** Có use case/output/obligation đủ cụ thể, owner xác nhận?
- **Applicability:** Legal/privacy/contract conditions được xem xét khi cần?
- **Necessity:** Mỗi field có rationale và alternative ít dữ liệu hơn?
- **Fields:** DTO/API/event không serialize toàn entity?
- **Rows:** Query có tenant/assignment/case scope?
- **Precision:** Zone/coarse data đủ thay exact GPS/address không?
- **Frequency:** Event theo thay đổi có đủ thay continuous collection không?
- **Time window:** Lịch sử cần bao lâu và vì event nào?
- **Copies:** Database, cache, logs, Kafka, BI, search, AI, SaaS, backup?
- **Owner:** Accountable data owner, steward, custodian và verifier?
- **Classification:** Labels/derived-content/linkability được review?
- **Unknown:** Unmapped field, missing purpose, unsupported scan được xử lý?
- **Collection points:** SDK/autocapture/forms/OCR/APM có inventory?
- **Consumer scope:** BI/AI/support/courier có approved purpose riêng?
- **Recipients:** Vendor/project/subprocessor/region được xác định?
- **Access:** Role, record, purpose, operation và revoke có kiểm chứng?
- **Masks:** Omit vs mask vs redact vs token vs anonymize đã phân biệt?
- **Retention:** Start/end events, policyRef và review trigger?
- **Holds:** Preservation scope không lan sang unrelated data?
- **Data subject:** Access/correction/delete/restrict flows được mapping?
- **Telemetry:** Không raw request body/token/phone trong logs/alerts?
- **Messaging:** Kafka key/header/payload, retry/DLQ và CDC copies có controls?
- **AI:** Minimal prompt/tool context, embeddings và provider logs?
- **Nonprod:** Synthetic fixtures, no production PII/live recipients?
- **Backup:** Retention, access, classification và restore gate?
- **Migration:** Consumers được đổi sang minimal views/DTO trước cleanup?
- **Disposal:** Per-target operation, idempotency, rollback/replay guard?
- **Evidence:** Test actual bytes/roles/queries, không chỉ ticket Approved?
- **Vendor:** ACK, applied, verified và unknown copies được tách?
- **KPI:** Unjustified fields, copies, exception age, coverage confidence?
- **Incident:** Containment, processor copies, legal/security reviews khi cần?
- **Regression:** New field/SDK/vendor/schema/AI tool gây review và tests?
- **No overclaim:** Chỉ kết luận những phần đã có evidence; PARTIAL/UNKNOWN rõ.
- **Closure:** Dữ liệu giữ lại có reason/conditions; dữ liệu bỏ đi có result.

## 40. Tổng kết

**“Giữ dữ liệu vì có thể hữu ích”** là một anti-pattern vì nó biến sự không chắc chắn về nhu cầu tương lai thành **sự tích lũy dữ liệu ở hiện tại**. Dữ liệu được thu thừa sẽ đi từ form/API tới database, logs, broker, analytics, AI, test snapshots, SaaS và backup; mỗi bản sao làm tăng công việc phân loại, phân quyền, bảo mật, retention, sửa/xóa, khôi phục và xử lý sự cố.

Cách thay thế không phải xóa mọi dữ liệu thật nhanh. Quy trình hợp lý là **xác định mục đích cụ thể và điều kiện áp dụng → chứng minh field/row/precision/frequency/time/copy/recipient necessity → chọn cách xử lý tối thiểu → phê duyệt có thẩm quyền → enforce tại nguồn và boundary → kiểm thử actual effects → quản lý retention/holds → xử lý dữ liệu lịch sử theo target → kiểm chứng và review khi thay đổi**. Dữ liệu phục vụ nghĩa vụ lưu hồ sơ, bảo toàn chứng cứ hoặc khôi phục có thể được giữ trong **phạm vi có căn cứ**, với access/purpose restrictions và review; không vì một bản cần giữ mà giữ mọi bản khác.

Khi không biết một field có còn cần không, câu trả lời tốt là **inventory, kiểm tra dependency và review**, không mặc định giữ vô hạn hoặc xóa mù. Khi source đã xóa nhưng vendor chỉ ACK, search index chưa cập nhật hoặc backup chưa reconcile, kết quả đúng có thể vẫn là **PENDING, PARTIAL hoặc UNKNOWN**. Mục tiêu của data minimization là **giữ đúng dữ liệu, cho đúng mục đích, đúng người, đúng thời gian, ở đúng nơi và có bằng chứng** — thay vì giữ tất cả với hy vọng một ngày nào đó sẽ có ích.







