# Kiểm tra data flow theo mục đích: Privacy by Design từ thu thập đến xóa dữ liệu

Một dịch vụ đặt lịch cần số điện thoại để gửi thông báo xác nhận cho khách hàng. Vài tháng sau, nhóm phân tích tìm thấy cùng số điện thoại trong data warehouse và đề nghị dùng chúng để huấn luyện mô hình dự đoán hành vi mua sắm, rồi chuyển danh sách “khách hàng tiềm năng” sang một nhà cung cấp quảng cáo. Dữ liệu đã có sẵn, API đọc hợp lệ và mọi kết nối đều dùng TLS. **Điều đó không chứng minh luồng sử dụng mới là đúng mục đích.** Dữ liệu có thể được thu cho *thông báo lịch hẹn* nhưng bị chuyển sang *phân tích cá nhân và tiếp thị* mà chưa được đánh giá về cơ sở xử lý, kỳ vọng của người dùng, quyền kiểm soát, phạm vi nhận, thời hạn và rủi ro.

**Kiểm tra data flow theo mục đích** là quy trình xác định, mô hình hóa và kiểm chứng **mỗi lần dữ liệu được thu thập, truyền, đọc, biến đổi, kết hợp, lưu, chia sẻ, sử dụng lại và xóa** có phục vụ một **mục đích xử lý cụ thể đã được xác định và cho phép** hay không. Privacy by Design không dừng ở chính sách quyền riêng tư hoặc một hộp thoại consent; nó phải thể hiện thành **quyết định kiến trúc, ranh giới tin cậy, quy tắc dữ liệu, quyền thực thi, log kiểm toán và kiểm thử** trong toàn vòng đời.

Bài thuộc chương **Privacy by design** của module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Nó gắn trực tiếp với mục tiêu module: vận dụng **least privilege, secure defaults, defense in depth, fail secure**, xác định trust boundaries, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai. `SPECIAL_NOTE` của bài được giao là rỗng; không có ràng buộc bổ sung ngoài phạm vi trên.

**Sau bài học, người học có thể:** viết purpose specification; dựng Data Flow Diagram (DFD) theo mục đích và vai trò các bên; lập data inventory/lineage; phân biệt mục đích, cơ sở xử lý, consent và quyền truy cập kỹ thuật; phát hiện luồng dùng lại trái mục đích; thiết kế purpose-aware policy/PEP/PDP; xử lý retention, deletion, backups, analytics, derived data, AI và bên thứ ba; thiết kế acceptance criteria, bài kiểm thử, ADR và incident runbook.

> **Phạm vi:** Đây là bài học thiết kế hệ thống, không phải tư vấn pháp lý. Mục đích xử lý, cơ sở pháp lý, consent, thời hạn, quyền của chủ thể dữ liệu và chuyển dữ liệu xuyên biên giới phải được rà soát theo luật, hợp đồng và bối cảnh thực tế với bộ phận có thẩm quyền. Không giả định consent là cơ sở phù hợp hoặc bắt buộc cho mọi hoạt động xử lý.

## 1. Data flow theo mục đích là gì?

Một *data flow* gồm **nguồn dữ liệu → thành phần xử lý → phép biến đổi → nơi lưu/người nhận → mục đích sử dụng → thời hạn/điều kiện xóa**. Kiểm tra theo mục đích là đặt câu hỏi **“tại sao dòng dữ liệu này cần tồn tại?”** ở từng cạnh của sơ đồ, không chỉ kiểm tra dịch vụ có quyền đọc table hay không.

### Ví dụ với hệ thống đặt lịch

| Dòng dữ liệu | Mục đích minh họa | Đánh giá sơ bộ |
| --- | --- | --- |
| Form đặt lịch → Booking API → cơ sở dữ liệu | Tạo, quản lý lịch hẹn | Có thể cần thiết nếu trường dữ liệu được tối thiểu hóa |
| Số điện thoại → Notification Worker → nhà cung cấp SMS | Gửi xác nhận/nhắc lịch | Cần đúng nội dung, người nhận, hợp đồng và retention |
| Booking events → operational metrics tổng hợp | Theo dõi khả dụng và lỗi | Có thể dùng dữ liệu ít định danh hơn; đánh giá mục đích riêng |
| Hồ sơ/số điện thoại → data warehouse dùng để phân khúc cá nhân | Dự đoán sở thích khách hàng | **Mục đích khác**; cần đánh giá trước khi tạo luồng |
| Số điện thoại → advertising platform | Nhắm mục tiêu quảng cáo | Một người nhận mới/mục đích mới; không hợp lệ chỉ vì “đã có dữ liệu” |
| Dữ liệu đặt lịch → backup được bảo vệ | Phục hồi dịch vụ | Mục đích phục hồi và thời hạn/key/restore scope phải được mô tả |

**Mục đích không phải nhãn trang trí.** Nếu trường `purpose=booking` chỉ xuất hiện ở documentation nhưng mọi service account đều có `SELECT * FROM customers` và có thể gửi dữ liệu ra ngoài, chưa có purpose limitation có thể kiểm chứng.

### Một luồng có thể chứa nhiều mục đích

Ví dụ `paymentEvent` có thể được dùng để **hoàn tất giao dịch**, **hạch toán**, **phát hiện gian lận** và **đáp ứng nghĩa vụ lưu giữ áp dụng**. Không nên ép tất cả vào nhãn `BUSINESS` chung: từng mục đích có **trường tối thiểu, consumer, retention, access policy và legal review** khác nhau. Một mục đích có thể tiếp tục còn mục đích khác bị dừng, tùy quyền và cơ sở xử lý thực tế.

## 2. Phân biệt purpose, legal basis, consent, access permission và policy

Những khái niệm liên quan nhưng **không thay thế nhau**:

| Khái niệm | Trả lời câu hỏi | Sai lầm cần tránh |
| --- | --- | --- |
| **Purpose** | Tại sao dữ liệu được xử lý, để đạt mục tiêu gì? | “Internal use” hoặc “improve services” quá mơ hồ cho mọi luồng |
| **Cơ sở/điều kiện xử lý phù hợp** | Dựa trên điều kiện, nghĩa vụ hoặc căn cứ nào hoạt động được phép tiến hành? | Coi mọi quyền kỹ thuật hoặc mọi consent tick-box là căn cứ đủ |
| **Consent** *(khi là cơ chế áp dụng)* | Chủ thể đã thể hiện lựa chọn cho hoạt động cụ thể như thế nào? | Gộp nhiều mục đích, tiền chọn ô, không có cách rút lại thích hợp |
| **Access authorization** | Actor/workload nào được đọc, sửa, chuyển data/action này? | Có `SELECT` thì mặc nhiên được dùng cho bất cứ mục đích nào |
| **Data processing policy** | Điều kiện kỹ thuật, loại data, recipient, time, nghĩa vụ nào được thực thi? | Để policy chỉ trong văn bản mà không kiểm tra tại điểm xử lý |
| **Data subject preference** | Người dùng đã chọn/không chọn điều gì, và lựa chọn còn hiệu lực không? | Dùng cờ boolean chung cho marketing, analytics, sharing và profiling |
| **Contract/processor instruction** | Bên nhận được làm gì theo thỏa thuận, vai trò và giới hạn? | Bên nhận có API key nghĩa là có quyền sử dụng lại dữ liệu |

### Purpose specification tối thiểu

Một mục đích có thể được mô tả bằng:

```yaml
# Ví dụ mô tả mục đích, KHÔNG phải cấu hình pháp lý hay chính sách chạy trực tiếp.
purposeId: booking.reminder
version: 3
description: "Gửi nhắc lịch cho người đặt lịch hẹn"
owner: booking-product
dataCategories:
  - contact.phone
  - booking.start_time
allowedOperations:
  - read
  - render_notification
  - send_via_approved_processor
recipients:
  - approved-notification-provider
minimumFields:
  - phone
  - appointment_start_time
retentionProfile: reminder-operational-short
legalReviewRef: review-opaque-17
controls:
  requireVerifiedBooking: true
  denySecondaryMarketingUse: true
```

Đối tượng cấu hình này mới là **mô tả ý định**, chưa chứng minh provider được ký hợp đồng, cơ sở xử lý hợp lệ, retention đúng hay control đang được thực thi. Các vấn đề đó cần người có thẩm quyền và bằng chứng riêng.

### Purpose compatibility khi tái sử dụng

Không phải mọi mục đích mới đều bắt buộc có một consent mới; cũng không phải mọi mục đích nội bộ đều tự tương thích. Việc đánh giá phải xét **mối quan hệ với mục đích ban đầu, bối cảnh thu thập, kỳ vọng hợp lý, loại dữ liệu, hậu quả, biện pháp bảo vệ, điều kiện pháp lý và nghĩa vụ áp dụng**. Kỹ thuật không nên tự kết luận **“mục đích đều liên quan sản phẩm nên Permit”**.

## 3. Data inventory: biết dữ liệu thực sự ở đâu

Không thể kiểm tra data flow nếu chỉ có bảng `users` trong application database. Dữ liệu có thể nằm trong **cache, topic/queue, DLQ, object storage, search index, notebook, warehouse, log, trace, crash dump, model feature store, backup, export, ticket và hệ thống vendor**.

### Inventory theo data asset

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `assetId`, owner, steward | Ai chịu trách nhiệm nguồn và quyết định thay đổi? |
| Source, collection channel | Người dùng cung cấp, hệ thống suy ra, đối tác hoặc import? |
| Data categories/classification | PII, tài chính, Restricted, metadata, nội dung, dữ liệu trẻ em nếu có? |
| Subject/tenant scope | Thuộc ai, có thể liên kết tới cá nhân/tenant nào? |
| Declared purposes | Những mục đích nào đã được xác định, ai phê duyệt? |
| Allowed processing/recipients | Ai đọc/biến đổi/chia sẻ và theo action nào? |
| Data stores/copies | DB, index, cache, exports, logs, warehouse, backup, third party |
| Derived outputs | Aggregates, scores, segments, embeddings, model artifacts |
| Retention/deletion | Điều kiện giữ/xóa, legal hold, backlog, backup restore |
| Transfer boundaries | Service trust boundary, tenant, region, organization, vendor |
| Security controls | IAM, PEP, encryption, pseudonymization, audit, DLP |
| Evidence/version | Data-flow diagram version, DPIA/risk review khi áp dụng, test results |

### Inventory theo flow edge

Đừng chỉ lưu “Dataset A nằm ở warehouse B”. Phải xác định **cạnh**: Producer nào, trigger gì, fields nào, transform gì, purpose ID nào, receiver nào, scope nào, retention nào và có biết dữ liệu đã đi tới nơi nhận hay không.

### Ví dụ bản ghi flow

```json
{
  "flowId": "flow-booking-reminder-02",
  "sourceAsset": "booking-store",
  "sourceService": "booking-api",
  "destinationService": "reminder-worker",
  "fields": ["phone", "appointment_start_time"],
  "purposeId": "booking.reminder",
  "operation": "render_and_send",
  "recipientClass": "approved-sms-processor",
  "tenantScope": "single-booking-tenant",
  "retentionProfile": "reminder-operational-short",
  "flowVersion": 3
}
```

### Unknown flow không được xem là an toàn

Một job cũ đọc bảng customers nhưng không có owner hoặc purpose là **inventory gap**, không tự hợp thức hóa bằng cách gán `purpose=analytics`. Cần **discover → classify → review → restrict/quarantine → decide** tùy mức rủi ro; không xóa bừa dữ liệu phục vụ nghĩa vụ hợp lệ mà không đánh giá.

## 4. DFD và trust boundaries: gắn mục đích lên mỗi cạnh

```mermaid
flowchart TD
    USER["Data subject / user"] --> UI["Booking UI: notices & choices"]
    UI --> API["Booking API: verified identity + purpose-aware validation"]
    API --> DB[("Transactional booking store")]
    DB --> PEP["Data access gateway / PEP"]
    PEP --> REM["Reminder worker: booking.reminder"]
    REM --> SMS["Approved notification processor"]
    PEP --> SEC["Security fraud workflow: security.fraud_detection"]
    PEP --> ANA["Analytics transform: approved metrics purpose"]
    ANA --> AGG[("Minimized aggregates")]
    PEP -.-> MKT["Marketing activation: separate purpose review"]
    DB --> BAK[("Encrypted backup + lifecycle")]
    DB -.-> LOG["Safe operational/audit event projection"]
    REG["Purpose registry / legal & privacy review"] --> PEP
    REG --> REM
    REG --> SEC
    REG --> ANA
    AUDIT[("Purpose/flow access audit")] -.-> PEP
    AUDIT -.-> SMS
    AUDIT -.-> ANA
```

**Nét đứt tới marketing** minh họa một luồng chưa mặc nhiên được phép: phải có review và control phù hợp trước khi biến thành đường dữ liệu thực.

### Các boundary cần kiểm

1. **User → UI/API:** thông báo mục đích, lựa chọn, trường bắt buộc/tùy chọn và quyền kiểm soát có rõ không?
2. **API → transactional store:** có ghi thêm field ngoài nhu cầu, lưu raw request/headers vô tình không?
3. **Store → internal consumers:** principal có quyền với **purpose/action/dataset** này, hay dùng shared DB credential?
4. **Service → queue/event bus:** message có tối thiểu fields và purpose context, hay broadcast full profile cho mọi subscriber?
5. **Service → analytics/AI:** transform có thay ý nghĩa sử dụng, tạo output linkable, re-identification hay profiling không?
6. **Organization → processor/vendor:** vai trò các bên, hợp đồng, transfer, retention và onward sharing có được duyệt?
7. **Tenant A → tenant B:** có leak qua shared index, dashboard, cache, train/test datasets hoặc exports không?
8. **Live store → backup/log/DR:** bản sao có cùng classification, scope và khả năng xử lý khi khôi phục/xóa?
9. **Policy/control plane → runtime:** ai có thể thêm consumer, đổi purpose, disable field filter hoặc route sang nơi nhận khác?

### Lớp quyết định kỹ thuật không chứng minh tính hợp pháp

Một PEP có thể trả `PERMIT` khi `purposeId=booking.reminder` và đúng scope, nhưng nếu purpose registry sai hoặc một hoạt động thiếu điều kiện pháp lý, quyết định kỹ thuật không tự làm hoạt động hợp lệ. **Legal/privacy review** và **runtime controls** phải kết nối qua ID/version/evidence để tránh hai hệ thống nói hai sự thật khác nhau.

## 5. Data categories, derived data và khả năng liên kết

Mục đích áp dụng cho cả dữ liệu **gốc, metadata, biến đổi, suy luận và bản sao**, không chỉ trường có tên `personalData`.

| Loại | Ví dụ | Rủi ro khi tái sử dụng |
| --- | --- | --- |
| **Identifier trực tiếp** | Họ tên, email, số điện thoại | Liên hệ, re-identify, cross-context link |
| **Identifier gián tiếp** | User ID, device ID, IP, booking reference | Kết hợp với mapping để nhận diện cá nhân |
| **Transaction data** | Lịch hẹn, số tiền, nội dung đơn | Tiết lộ hành vi, tài chính/sức khỏe tùy context |
| **Location/behavior** | Device location, clickstream, lịch sử sử dụng | Profiling, suy ra thuộc tính nhạy cảm |
| **Derived scores** | Fraud score, churn prediction, credit/health risk inference | Có thể là dữ liệu cá nhân, tác động quyết định |
| **Embeddings/features** | Vector từ văn bản hoặc hành vi | Có thể giữ thông tin, liên kết hoặc leak qua retrieval |
| **Aggregates** | Số giao dịch theo nhóm/giờ | Nhóm nhỏ hoặc truy vấn lặp có thể suy ra cá nhân |
| **Log/trace metadata** | PrincipalRef, documentRef, requestId | Có thể ghép để biết hành trình sử dụng |
| **Backup/snapshot/export** | Bản sao tại thời điểm cũ | Purpose, consent/preferences và deletion state có thể lỗi thời |

### Băm không đồng nghĩa ẩn danh

Hash email không khóa có thể bị dictionary attack; HMAC có key giúp giảm khả năng dò nhưng giá trị vẫn có thể **liên kết** và mapping/key vẫn là tài sản nhạy cảm. Pseudonymization giảm rủi ro khi đúng scope, nhưng không tự khiến purpose, retention hoặc quyền của chủ thể dữ liệu mất hiệu lực.

### Data minimization theo output

Một report có thể chỉ cần **count** thay vì raw rows; một chatbot hỗ trợ cần status thay vì lịch sử toàn bộ; một fraud detector cần các **đặc trưng được duyệt** chứ không tự có quyền toàn bộ văn bản/sức khỏe. Nhưng aggregate có thể tiết lộ qua nhóm quá nhỏ, nên kiểm tra **kích cỡ nhóm, truy vấn lặp, kết hợp dataset và quyền xem**.

## 6. Security và privacy invariants cho purpose-bound data flow

Các bất biến dưới đây là **hợp đồng cần cưỡng chế hoặc xác minh**, không phải khẩu hiệu treo trên privacy notice.

> **PB-01 — Declared purpose:** Mỗi luồng xử lý có purpose ID/version, owner và mô tả đủ cụ thể trước khi đưa vào production; unknown purpose không được mặc định tương đương `internal use`.

> **PB-02 — Purpose legitimacy:** Trạng thái đánh giá cơ sở/điều kiện xử lý, notice và quyền của chủ thể được xác định bởi người có thẩm quyền theo trường hợp; implementation không tự suy từ một checkbox duy nhất.

> **PB-03 — Data minimization:** Chỉ thu/chuyển/lưu các fields và mức chi tiết cần cho mục đích đã cho; producer không phát toàn bộ object chỉ vì receiver muốn tiện.

> **PB-04 — Purpose-specific authorization:** Access decision ràng buộc verified principal/workload, data asset/classification, action, purpose, tenant/scope và recipient; quyền đọc table không là quyền dùng lại cho mọi mục đích.

> **PB-05 — Provenance and lineage:** Dữ liệu có nguồn, lineage/transform, mục đích và recipient đủ để tìm các bản sao/derived outputs quan trọng trong threat model.

> **PB-06 — No silent secondary use:** Mục đích mới, consumer mới, ML/analytics mới hoặc chia sẻ mới phải có review/điều kiện và versioned change trước khi chạy.

> **PB-07 — Trusted scope:** Tenant, resource owner, purpose grant, consent/preference state và processor identity phải được xác minh; client-supplied `purpose` không tạo quyền.

> **PB-08 — Cross-tenant isolation:** Không có luồng, query, feature, aggregate, cache, export hay recipient khiến actor tenant A xem dữ liệu B trái policy.

> **PB-09 — Lifecycle and deletion:** Retention/deletion/hold theo từng mục đích và asset được quản lý, gồm cache, archive, backup, vendor và derived data trong phạm vi đã xác định.

> **PB-10 — Recipient governance:** Mọi nơi nhận nội bộ/ngoài tổ chức được định danh, giới hạn operations, onward transfer, region và retention theo quyết định áp dụng.

> **PB-11 — Privacy-safe observability:** Audit chứng minh ai xử lý cho mục đích nào bằng references/codes tối thiểu, không copy raw PII/secret vào log.

> **PB-12 — Fail secure:** Mất purpose registry, PEP, proof cần thiết hoặc preference authority không tự Permit, không chuyển sang “marketing default” hay xuất dữ liệu raw.

> **PB-13 — Change control:** Sửa purpose, schema, event topic, IAM, consent mapping, retention, vendor route hoặc ETL/AI pipeline đều phải được review theo tác động.

> **PB-14 — Time and version aware:** Quyết định dựa trên purpose/policy/preference/grant state phù hợp tại thời điểm xử lý; queue delay, replay và stale cache không tạo sử dụng trái mục đích.

> **PB-15 — Controlled transformation:** Transform, joins và downstream aggregates/models không xóa bỏ obligations khi đầu ra còn linkable hoặc gây tác động tới cá nhân.

> **PB-16 — Verifiable subject controls:** Các lựa chọn và yêu cầu có hiệu lực phải có state transition, propagation, audit và kiểm tra, không chỉ thay UI checkbox.

> **PB-17 — Least-privilege recovery:** Restore/backup/incident không mở lại luồng đã bị cấm hoặc quyền cũ; recovery có purpose/scope và reconciliation.

> **PB-18 — Bounded blast radius:** Sai sót một purpose grant, một connector hoặc một tenant không tự tạo bulk exfiltration sang toàn công ty.

> **PB-19 — Data accuracy and quality:** Dữ liệu dùng cho mục đích cần đủ đúng/cập nhật tương xứng với hậu quả; corrections propagates tới nơi nhận có thể xử lý.

> **PB-20 — Evidence rather than checkbox:** Một flow chỉ được coi PASS khi có review record, runtime enforcement, negative/positive tests và kiểm tra outputs/side effects phù hợp.

### Mapping preventive, detective, corrective

| Tầng | Chức năng | Ví dụ |
| --- | --- | --- |
| **Preventive** | Ngăn data flow không đúng mục đích | Field allowlist, PEP, scoped identity, approved recipient, no-raw export |
| **Detective** | Nhận ra flow/consumer/field lạ | Lineage diff, data-flow monitoring, audit, DLP alerts, canary tests |
| **Corrective** | Dừng, sửa hoặc giảm thiệt hại | Revoke grant, stop pipeline, vendor notification, data deletion/correction workflow |
| **Recovery** | Khôi phục state đúng và evidence | Controlled restore + current preference/deletion reconciliation |

**Một bất biến cần cả lý do và kiểm tra.** PB-04 không đạt chỉ vì payload chứa `purposeId`; test phải gọi bằng service credential thực (trong sandbox) và chứng minh unauthorized flow **không tạo output**, kể cả qua API khác.

## 7. Purpose-aware access policy: ràng buộc actor, action, dataset và mục đích

**Access control** thường hỏi: “Service X có đọc được dataset Y không?” Purpose-aware control hỏi thêm: **“Đọc để làm gì, dữ liệu nào thực sự cần, đưa tới đâu và nghĩa vụ gì áp dụng?”**.

### Quyết định theo context

```text
authorizeDataFlow(
  verifiedWorkloadIdentity,
  dataAssetRef,
  dataSubjectOrTenantScope,
  declaredPurposeIdAndVersion,
  processingAction,
  fieldProjection,
  recipientIdentity,
  destination,
  policyAndPreferenceSnapshot
) -> PERMIT | DENY | INDETERMINATE
```

Với action nhạy cảm, `INDETERMINATE` hoặc thiếu rule không được tự chuyển thành `PERMIT`. Mức độ có thể tiếp tục trong lỗi phụ thuộc cần được mô tả theo **purpose/operation**, không dùng `failOpen=true` chung.

### Luồng hợp lệ minh họa

```text
verifiedWorkload = reminder-worker
asset = bookings.contact
purpose = booking.reminder.v3
action = send_notification
fields = [phone, appointment_start_time]
recipient = approved-sms-processor
tenantScope = booking's verified tenant
grant = active, scoped, not expired
decision = PERMIT
```

### Luồng bị từ chối

```text
verifiedWorkload = marketing-batch
asset = bookings.contact
purpose = booking.reminder.v3      # Cố mượn tên purpose cũ.
action = export_audience
fields = [phone, full_name, all_history]
recipient = unregistered-ad-platform
decision = DENY
```

Ngay cả khi marketing batch gửi đúng string `booking.reminder.v3`, **workload/action/fields/recipient không khớp** với grant. Hệ thống không nên cấp quyền bằng cách chỉ so `purposeId` do caller khai.

### PEP/PDP/PIP cho data flow

- **PEP:** chặn tại API, data access service, warehouse query, event consumer, export worker, storage hoặc vendor connector.
- **PDP:** kết hợp policy theo purpose, identity, action, data classification, subject preferences, tenant và recipient.
- **PIP:** nguồn tin cậy cho asset owner, tenant, classification, purpose grants, consent/choice state, contracts/recipient registry và retention state.
- **PAP:** quản trị policy/purpose changes với review, versioning và deployment.
- **Audit/evidence:** ghi decision/source/policy version và actual transfer theo mức dữ liệu tối thiểu.

Một `READ` ở DB không chứng minh **mục đích hiện thực của service**. Vì vậy cần kết hợp **định danh service tách theo nhiệm vụ, giới hạn outputs/destinations, event/data lineage và governance**. Purpose-aware flags chỉ giúp khi actor không dễ dùng chúng để **mượn danh mục đích khác**.

## 8. Lineage: bản đồ từ dữ liệu gốc đến outputs và recipients

Purpose flow review có một bài toán khó: data qua **join, projection, aggregation, enrichment, queue, batch, ML features và exports** có thể không còn cùng schema với nguồn. Khi đó “có cột email không?” không đủ nhận diện dữ liệu cá nhân.

### Ví dụ lineage graph

```mermaid
flowchart LR
    USER["User-provided contact"] --> COL[("Booking database")]
    COL --> EVT["booking.created event"]
    EVT --> REM["Reminder worker"]
    REM --> SMS["SMS provider"]
    COL --> ETL["ETL: behavioral feature extraction"]
    ETL --> WH[("Analytics warehouse")]
    WH --> SCORE["Prediction scores"]
    SCORE --> CRM["CRM / segmentation"]
    CRM --> EXPORT["Third-party audience export"]
    COL --> BACKUP[("Backup snapshot")]
```

Mỗi cạnh cần metadata **purpose, source, fields/classification, transform, recipient, legal/privacy review, access scope, retention và evidence**. Nếu `ETL → warehouse` chỉ được duyệt cho product analytics tổng hợp, việc nối tiếp sang `CRM → audience export` không mặc nhiên có quyền dù warehouse chứa cùng dữ liệu.

### Một bản ghi lineage cần mô tả điều gì?

| Thuộc tính | Câu hỏi |
| --- | --- |
| `sourceAsset` / `outputAsset` | Đọc từ đâu, tạo asset nào? |
| `transformVersion` | Field nào được giữ, ghép, suy ra, bỏ? |
| `purposeIds` | Purpose nào hợp lệ cho riêng transform này? |
| `subjectScope` | Những subject/tenant nào có thể nằm trong output? |
| `sensitivityPropagation` | Output còn linkable/sensitive hay đủ giảm rủi ro? |
| `recipientScope` | Ai có thể xem/truyền output tiếp? |
| `deletionDependency` | Khi source bị xóa/withdraw/correct, output xử lý ra sao? |
| `policyEvidence` | Review/decision/test version nào cho phép cạnh? |

### Không tin nhãn `anonymized` do một pipeline tự đặt

Một bảng không còn email nhưng chứa tổ hợp tuổi, địa điểm, hành vi và timestamp vẫn có thể tái nhận dạng qua nguồn phụ. Đánh giá **mức rủi ro tái định danh, tập đối tượng, kích cỡ nhóm, khả năng join, quyền người xem và thời gian**, không chấp nhận một flag `isAnonymous=true` như chứng cứ duy nhất.

### Thử xóa một luồng

Nếu bỏ `CRM export`, cần tìm các downstream recipients, snapshots, vendor copies, saved reports và cached audiences mà nó tạo. **Delete một DAG edge không xóa các output đã phát sinh**; cleanup phải có owner, tracking và contract.

## 9. Collection: purpose, notice, controls và default-safe UI

Mọi hoạt động xử lý bắt đầu ở **thu thập, nhận chuyển giao hoặc suy ra dữ liệu**. Nếu đã thu quá nhiều fields ngay đầu nguồn, downstream controls chỉ giảm hậu quả một phần.

### Thiết kế form theo mục đích

Một form đặt lịch có thể cần:

- **Bắt buộc cho lịch hẹn:** ID lịch, thời gian, thông tin liên lạc phù hợp, danh tính đặt lịch nếu nghiệp vụ cần.
- **Tùy chọn:** ghi chú phục vụ cuộc hẹn khi có mục đích và kiểm soát phù hợp.
- **Không mặc định cần:** ngày sinh đầy đủ, danh sách liên hệ, vị trí thời gian thực, lịch sử mua hàng nhiều năm, advertising ID.

Không nên thu dữ liệu “phòng khi tương lai cần” nếu chưa có mục đích đủ cụ thể.

### Purpose-specific notice và choice

Giao diện có thể tách “nhắc lịch” khỏi “nhận ưu đãi qua kênh marketing”, nhưng **thiết kế lựa chọn và căn cứ xử lý cần được phê duyệt theo bối cảnh**; không mặc định mọi purpose đều dựa vào consent. Nếu consent được sử dụng, cách trình bày phải giúp user hiểu **ai xử lý, để làm gì, lựa chọn gì và cách thay đổi lựa chọn**, theo yêu cầu áp dụng.

### Anti-pattern: gom mọi lựa chọn vào một boolean

```json
{
  "consent": true,
  "allDataUsesAllowed": true
}
```

Đối tượng như vậy không cho biết **purpose nào, version nào, bên nhận nào, thời điểm/nguồn nào**, và có thể sai khi có nhiều điều kiện xử lý khác nhau. Cần mô hình dữ liệu chi tiết hơn khi phù hợp:

```json
{
  "subjectRef": "subject-opaque-12",
  "purposeId": "marketing.email",
  "noticeVersion": "notice-v6",
  "choice": "OPT_IN",
  "recordedAt": "2026-12-03T03:10:00Z",
  "source": "verified-preference-center",
  "evidenceRef": "choice-event-opaque-71"
}
```

Ví dụ này **không khẳng định OPT_IN luôn là điều kiện pháp lý đúng**. Khi có chọn lựa, storage/validator phải bảo vệ khỏi việc client tự gửi `choice=OPT_IN` cho người khác hoặc đánh dấu trạng thái mà không có action hợp lệ.

### Default-safe

- Không tiền chọn các mục đích tùy chọn khi yêu cầu khả năng lựa chọn thực chất.
- Không biến “tiếp tục đặt lịch” thành đồng ý mọi luồng quảng cáo riêng biệt nếu không có cơ sở phù hợp.
- Không collect field mới chỉ vì SDK/library đã thêm tự động.
- Không giữ raw form trong error logs/session replay/analytics mặc định.
- Khi không load được phần mô tả một lựa chọn cần thiết, không thay bằng default “accept all”.

## 10. Ingestion, schema validation và data minimization ở nguồn

Một data flow đã được duyệt có thể bị mở rộng khi producer thay payload từ `contactReference` sang toàn bộ `UserProfile`.

### Anti-pattern: phát toàn object

```ts
// Sai: event broadcast cho mọi subscriber, chứa thêm nhiều trường nhạy cảm.
eventBus.publish("booking.created", {
  ...databaseCustomerRow,
  ...databaseBookingRow
});
```

### Tạo projection tối thiểu theo purpose

```ts
// TypeScript pseudocode: dữ liệu đã xác minh từ booking domain.
type ReminderEvent = Readonly<{
  schemaVersion: 3;
  purposeId: "booking.reminder";
  bookingRef: string;
  tenantRef: string;
  contactRef: string;
  appointmentStart: string;
}>;

function buildReminderEvent(
  booking: TrustedBooking,
  verifiedTenant: VerifiedTenant
): ReminderEvent {
  if (booking.tenantId !== verifiedTenant.id) {
    throw new Error("SCOPE_MISMATCH");
  }
  return {
    schemaVersion: 3,
    purposeId: "booking.reminder",
    bookingRef: booking.auditRef,
    tenantRef: verifiedTenant.auditRef,
    contactRef: booking.contactAuditRef,
    appointmentStart: booking.startIso
  };
}
```

Ví dụ này vẫn cần **runtime validation và purpose-aware consumer authorization**. `TrustedBooking` và `VerifiedTenant` chỉ là tên type minh họa, không tự chứng minh có xác thực. Worker cần lấy số điện thoại qua **scoped data access** khi gửi nhắc lịch, tránh đưa plaintext số điện thoại lên topic cho mọi subscriber.

### Nguyên tắc schema evolution

Khi producer thêm `customerNotes` vào event hoặc warehouse ETL:

1. Schema registry nhận diện field mới.
2. Privacy/data owner đánh giá classification/purpose/recipient/retention.
3. Consumer contract và policy/field projection được cập nhật có version.
4. Test với PII canary kiểm tra field không tới sink sai.
5. Nếu review chưa xong, field mới không tự được truyền xuống downstream.

**Unknown fields phải bị chặn/loại ở nơi phù hợp**, không âm thầm serialize như một object `extras` hoặc `metadata` không giới hạn.

## 11. Storage, access scope và tách purpose ở tầng dữ liệu

Database không tự biết mục đích của một truy vấn SQL. Nếu một service account dùng chung có `SELECT *` trên toàn bộ bảng, việc triển khai `purposeId` ở API nhưng để batch worker đọc trực tiếp sẽ mở đường bypass.

### Các mô hình lưu và truy xuất

| Mô hình | Lợi ích | Điều kiện/rủi ro |
| --- | --- | --- |
| **Một database, quyền theo service/action** | Vận hành đơn giản | Service rộng quyền có thể phục vụ nhiều mục đích không được kiểm soát |
| **View/projection theo purpose** | Chỉ lộ fields cần thiết, dễ review | Phải giới hạn quyền đọc underlying tables và view bypass |
| **Data access service trung gian** | Tập trung PEP/purpose policy, audit | Có thể thành single point of failure; bảo vệ direct DB credentials |
| **Tách dataset/index theo purpose/tier** | Giảm blast radius và retention khác nhau | Chi phí/đồng bộ, vẫn phải bảo vệ quyền control plane |
| **Row-/field-level controls** | Giữ tenant/subject/classification scope tại dữ liệu | Chính sách sai, superuser hoặc background job có thể bypass |
| **Tokenization/opaque reference** | Giảm plaintext ở queue/analytics | Mapping/token vault cần quyền và lifecycle nghiêm ngặt |

### Ví dụ SQL minh họa: view theo tác vụ

```sql
-- Pseudocode chỉ để minh họa projection; tên bảng/cột là giả.
CREATE VIEW booking_reminder_projection AS
SELECT booking_id, tenant_id, contact_ref, start_time
FROM bookings
WHERE status = 'CONFIRMED';

-- Trong hệ thống thật, không cấp reminder_worker quyền đọc
-- bảng bookings/customers gốc nếu không phục vụ nhiệm vụ.
```

Một view như vậy **không đủ purpose protection** nếu `reminder_worker` còn quyền đọc `customers` nguyên bản hoặc đổi role để bỏ qua view. Tổ chức nên test **effective DB/IAM permissions**, including grants to jobs, admins, exports và replicated datasets.

### Partition và tenant scope

Purpose `booking.reminder` không cho quyền đọc lịch hẹn của mọi tenant. Mỗi query phải được ràng buộc **verified tenant scope/resource ownership**. Với service xử lý nhiều tenant, có thể cần workload grants scoped theo job, kiểm tra correlation với authoritative booking/tenant registry và field projections.

### Cache/search cũng là nơi lưu

Một kết quả đã bị chặn ở DB nhưng vẫn còn trong **Redis cache, search index hoặc CDN preview** có thể bị xem qua route khác. Policy thay đổi cần làm rõ **cache invalidation, policy versioned keys, expiry và nguyên tắc không reuse kết quả giữa tenant/purpose**. Không dùng `purposeId` string do client gửi để truy cập cache đã tạo cho mục đích rộng hơn.

## 12. Internal analytics và product measurement: mục đích không biến mất trong warehouse

Analytics thường muốn “dữ liệu đầy đủ để linh hoạt”. Nhưng warehouse với bảng chi tiết dài hạn có thể trở thành **bản sao lớn nhất và dễ kết hợp nhất** của dữ liệu cá nhân.

### Thiết kế theo câu hỏi cần trả lời

| Câu hỏi phân tích | Dữ liệu có thể đủ | Điều nên tránh mặc định |
| --- | --- | --- |
| Tỷ lệ nhắc lịch gửi thành công | Event status, service, ngày, count theo nhóm phù hợp | Tất cả số điện thoại và nội dung thông báo |
| Thời gian đặt lịch trung bình | Duration/aggregated time bucket | Họ tên/địa chỉ/ghi chú bệnh án |
| Tỷ lệ lỗi thanh toán | Error class, processor state, payment ref hạn chế | Thông tin thẻ, raw provider response |
| Hiệu quả tính năng | Event type, cohort được đánh giá, bounded attribution | Clickstream chi tiết vô hạn, cross-product user graph |
| Xu hướng sử dụng đa tenant | Tổng hợp ở mức đủ lớn, phù hợp hợp đồng | Expose tenant nhỏ qua dashboard đếm đơn lẻ |

### Phân biệt operational analytics và secondary profiling

Một số thống kê vận hành có thể trực tiếp phục vụ **vận hành dịch vụ**, trong khi xây **chân dung cá nhân để marketing** là mục đích riêng. Không tự suy rằng vì cùng nhóm sản phẩm nên tất cả hợp lệ. Mọi luồng cần được review theo **ngữ cảnh thu thập, kỳ vọng, pháp lý, dữ liệu/đối tượng, mức tác động và recipient**.

### Aggregation và small groups

```text
Dashboard giả:
  "Tổng lịch hẹn thuộc nhóm hiếm tại chi nhánh X trong một giờ" = 1
```

Một số tổng hợp có thể khiến người biết lịch trực **suy ra cá nhân cụ thể**. Cần đánh giá **group-size suppression, thresholds, differencing attacks, query limits, repeated queries và access policy**. Không đưa ra ngưỡng nhóm mặc định áp cho mọi loại dữ liệu; chọn theo threat model và rủi ro inference.

### Warehouse purpose policy

Nên xác định **dataset owners, permitted analyses, column projections, viewer roles, export destinations, retention và derived lineage**. Việc chia sẻ dashboard, notebook hoặc CSV không được bypass policy chỉ vì dữ liệu đã ở warehouse. Nếu nhà phân tích muốn dùng một field mới, đó là **change request có dữ liệu/mục đích**, không phải mở `SELECT *` cho toàn bộ team.

## 13. AI/ML, embeddings và derived inference cần purpose review riêng

Khi đưa dữ liệu vào pipeline mô hình hóa, mục đích có thể thay đổi theo cách khó nhận biết. Một service dùng lịch hẹn để gửi nhắc lịch không tự có quyền **huấn luyện mô hình dự đoán tình trạng cá nhân**, tạo vectors để truy xuất cho nhóm khác hoặc chia sẻ prompts sang mô hình của vendor.

### Bản đồ dữ liệu AI đầy đủ hơn training dataset

```mermaid
flowchart TD
    SRC[("Source transactions / documents")] --> PRE["Preprocessing: selection + minimization"]
    PRE --> FEAT[("Feature store / training dataset")]
    FEAT --> TRAIN["Model training / fine-tuning"]
    TRAIN --> MODEL[("Model artifacts / parameters")]
    SRC --> EMB["Embedding generation"]
    EMB --> VEC[("Vector index / retrieval")]
    USER["Authorized inference request"] --> RAG["Retrieval and inference PEP"]
    VEC --> RAG
    MODEL --> RAG
    RAG --> OUT["Output / logs / vendor processing"]
    GOV["Purpose registry + processing constraints"] --> PRE
    GOV --> TRAIN
    GOV --> RAG
```

### Các câu hỏi bắt buộc

1. **Training purpose:** việc sử dụng dữ liệu để training/fine-tuning có mục đích và điều kiện riêng được đánh giá không?
2. **Dataset selection:** dữ liệu nào bị loại; có dữ liệu bị xóa, ngoài thời hạn, hoặc chỉ được dùng cho transaction không?
3. **Provider processing:** prompts, completions, embeddings, fine-tuning files được gửi tới ai, có được dùng để training hay chia sẻ tiếp theo thỏa thuận hay không?
4. **Model artifacts:** output/model có khả năng nhớ/trích lộ thông tin cụ thể không; có đánh giá membership inference/model inversion/extraction theo rủi ro không?
5. **Retrieval:** RAG/vector search có enforce **tenant, classification, resource ACL và purpose** tại thời điểm retrieval không?
6. **Derived decisions:** scores/profiles có tác động đáng kể tới con người và cần governance/accuracy/human review nào?
7. **Lifecycle:** khi source được xóa/withdraw/correct, downstream features, vector index, cached prompts và model artifacts được đánh giá/điều chỉnh thế nào?

### Embedding không tự là dữ liệu vô danh

Một vector vẫn có thể **liên kết tài liệu, người dùng hoặc chứa tín hiệu tái nhận dạng**. Không cho rằng chuyển văn bản thành embeddings đã làm các nghĩa vụ về scope/purpose biến mất. Một vector index dùng chung có thể rò tài liệu tenant B qua similarity search của A nếu thiếu resource/tenant filtering ở **retrieval PEP và storage/index**.

### Kiểm thử output theo mục đích

Không chỉ kiểm training input: cần kiểm prompts/logs, retrieval traces, generated exports, dashboards và model-serving endpoints. Với hệ thống có mục đích hỗ trợ đặt lịch, output chỉ nên phản ánh **câu trả lời/booking đã được authorized**, không tiết lộ các trường lịch sử hồ sơ mà model có thể tiếp cận kỹ thuật.

### Không hứa unlearning đơn giản

Xóa một record khỏi training table **không đồng nghĩa record đã biến mất khỏi model artifacts**. Các nghĩa vụ, biện pháp kỹ thuật và giới hạn unlearning/retraining cần đánh giá theo model, training process, contract và yêu cầu thực tế. Một cờ `deleted=true` ở nguồn không là chứng cứ xử lý đủ mọi output đã tạo.

## 14. Chia sẻ nội bộ, vendor, subprocessors và chuyển dữ liệu

Flow có thể rời ranh giới tổ chức qua SMS/email provider, analytics SDK, fraud provider, cloud backup, CRM, CDN, payment processor hoặc support ticket. **Một SDK tự động gửi telemetry cũng là một luồng data transfer** nếu dữ liệu hoặc định danh đi tới provider.

### Recipient registry

| Trường | Câu hỏi kiểm |
| --- | --- |
| Recipient legal/technical identity | Bên nào thực sự nhận? Có subprocessor/downstream không? |
| Role/processing relationship | Vai trò và chỉ dẫn xử lý giữa các bên được xác định thế nào? |
| Purpose and allowed actions | Nhận để gửi SMS, phân tích, lưu backup hay mục đích nào? |
| Fields/classification | Nhận raw PII, reference, encrypted payload hay aggregate? |
| Location and transfer path | Region, jurisdiction, network, cloud service và onward transfer? |
| Contract/security evidence | Điều khoản sử dụng, bảo vệ, kiểm toán và incident handling? |
| Retention/deletion assistance | Khi hết hạn/rút quyền/correction thì bên nhận phản hồi thế nào? |
| Incident notification | Ai báo, khi nào, bằng chứng transfer nào có thể tra? |

### Đánh giá nơi nhận thay vì dựa vào TLS

TLS giúp bảo vệ kênh **khi truyền**, nhưng không giới hạn việc vendor lưu/khai thác/chia sẻ dữ liệu sau khi nhận. Cần đánh giá **instruction, contract, processing purpose, access controls, region, subprocessor, retention và data subject handling**, theo nghĩa vụ cụ thể.

### Destination allowlist

Endpoint `/export` không nên cho client tự chọn URL/bucket ngoài danh sách đã duyệt. Sử dụng **verified recipient ID/destination policy**, field projection và purpose grant. Nếu vendor thay domain/region/service, đó là **thay đổi flow**, cần đánh giá thay vì coi như cấu hình mạng vô hại.

### Không tự coi dữ liệu encrypted là không bị chuyển

Dữ liệu đã mã hóa vẫn có thể có metadata nhạy cảm và có thể được giải mã bởi recipient/keys. Phân tích nghĩa vụ cho encrypted transfer dựa **ai giữ key, loại dữ liệu, khả năng truy cập và pháp luật/hợp đồng**, không suy “không ai có plaintext tại bước truyền thì không có rủi ro privacy”.

## 15. Log, trace, crash dump và privacy telemetry là các flow riêng

Một hệ thống loại email khỏi payload marketing nhưng vẫn có thể ghi email, raw URL hoặc contact phone vào **server logs, access logs, APM, frontend analytics và crash dumps**. Vì vậy, privacy flow review phải bao gồm **những dòng dữ liệu phát sinh vô tình và dữ liệu quan sát**.

### Các nguồn rò phổ biến

- Proxy access log ghi full URL `/reset?token=...` hoặc query chứa email.
- Error handler stringify request body, response, SQL bind parameters hoặc vendor response.
- Trace baggage/span attributes chứa user ID/email, nội dung search và document title.
- Metric label theo email, device ID, raw tenant ID gây cardinality cao và rủi ro linkability.
- Frontend analytics/session replay thu DOM text, form fields và thanh toán.
- Debugger/core dump chứa bộ nhớ plaintext, token và dữ liệu vừa xử lý.
- CI/CD/test logs in environment variables/secret manager response.
- Alert gửi raw exception tới chat/email có người xem rộng.

### Privacy-safe accountability

Để điều tra “ai đã xuất dữ liệu qua connector marketing”, audit có thể cần **verified actor, action, purposeId, datasetRef, recipientRef, plan/version, decision, correlation và row count**, không cần copy toàn bộ contact list hoặc token vào audit.

```json
{
  "eventType": "data.flow.decision",
  "verifiedWorkloadRef": "workload-opaque-22",
  "purposeId": "marketing.email",
  "assetRef": "bookings.contact",
  "action": "export",
  "recipientRef": "recipient-opaque-8",
  "decision": "DENY",
  "reasonCode": "PURPOSE_OR_RECIPIENT_NOT_AUTHORIZED",
  "policyVersion": "purpose-policy-v12",
  "flowRequestId": "flow-req-opaque-61"
}
```

Field refs này vẫn có thể nhạy cảm và cần **retention, role/field-level query/export policy**. Bản ghi `DENY` không được sinh raw export hoặc job trái quyền. Audit sink cần được bảo vệ khỏi actor thay policy/sửa xóa dấu vết.

### Debug purpose không cho phép bỏ privacy control

Khi lỗi khó tái hiện, một engineer có thể muốn ghi raw payload tạm thời. Thiết kế phù hợp có thể dùng **synthetic fixtures, safe scoped traces, controlled capture trong vùng Restricted với approval/timebox** nếu thật sự cần; không bật `logAllUserData=true` ở production mà không có mục đích/quyền và đánh giá hậu quả.

## 16. Retention, expiration, deletion và backup theo mục đích

**Purpose limitation** không chỉ là “ai đọc gì” mà còn là **“dữ liệu tồn tại bao lâu, vì sao vẫn cần giữ và nó đi đâu khi hết nhu cầu?”**. Một hệ thống có thể dừng gửi marketing nhưng vẫn lưu danh sách marketing nhiều năm trong warehouse, log và vendor exports.

### Data lifecycle theo từng mục đích

| Flow | Câu hỏi retention | Nơi cần xử lý |
| --- | --- | --- |
| Nhắc lịch | Cần giữ số liên lạc để gửi/đối soát trong khoảng nào? | Notification queue, retries, provider receipts và job log |
| Lịch sử giao dịch | Điều kiện nghiệp vụ/nghĩa vụ lưu giữ nào còn áp dụng? | Transactional DB, immutable audit, backup |
| Marketing preference | Khi thay lựa chọn, state nào cần lưu để chứng minh và không gửi lại? | Preference registry, campaign queues, CRM, vendor |
| Analytics | Dữ liệu chi tiết còn cần hay aggregate đã đủ? | Raw event lake, warehouse, feature store, notebooks |
| Fraud/security | Loại sự kiện và thời hạn cần cho detection/điều tra? | Security audit/index, alert, archive |
| DSAR/delete | Những bản sao nào phải xử lý, có ngoại lệ/hold không? | Index, cache, exports, backups, processors |

Không dùng retention mặc định vô hạn cho toàn hệ thống; cũng không xóa mọi dữ liệu ngay khi một purpose kết thúc nếu còn **mục đích khác và điều kiện lưu giữ hợp lệ**. Cần **purpose-specific lifecycle policy**, owner, review và trạng thái được cưỡng chế.

### Xóa theo data lineage

Xóa `bookings.contact.phone` trong DB không tự xóa số đó khỏi event bus history, notification vendor, email export, feature store hoặc log. Workflow nên có:

1. **Xác định subject/asset/scope và điều kiện** từ verified source.
2. **Tra lineage/recipients** và tạo kế hoạch hành động theo từng store, mục đích.
3. **Đánh giá retention/hold/exceptions** với owner có thẩm quyền.
4. **Phát deletion/correction tasks có scope và idempotency** tới các processors phù hợp.
5. **Theo dõi acknowledgment/actual deletion**, lỗi retry, DLQ và vendor confirmations.
6. **Kiểm tra postconditions**, không chỉ job đã gửi.
7. **Ngăn tái tạo dữ liệu** từ backup cũ, cache hoặc replay sau xử lý.

### Backup và restore không ở ngoài data policy

Một immutable backup có thể không cho xóa record riêng ngay. Cần thiết kế retention, access/key, recovery procedure và **reapply deletion/preference changes sau restore** theo nghĩa vụ; không hứa xóa tuyệt đối khi bản sao còn tồn tại. Có thể cần deletion ledger/tombstone độc lập với backup và kiểm tra không khôi phục lại consumer đã bị thu hồi.

### Crypto-shredding có điều kiện

Xóa key chuyên biệt có thể khiến ciphertext không truy cập được theo thiết kế; nhưng nếu key dùng chung nhiều chủ thể, phá key có thể làm mất dữ liệu của người khác, và plaintext/key copies ở nơi khác có thể vẫn tồn tại. **Không coi key deletion là xóa dữ liệu theo mọi nghĩa vụ** nếu chưa đánh giá toàn bộ key scope, copies và legal requirements.

## 17. Quyền và yêu cầu của chủ thể dữ liệu: biến yêu cầu thành flow có kiểm chứng

Những yêu cầu như xem, sửa, xóa, thay đổi lựa chọn hoặc hạn chế xử lý phụ thuộc **luật/hợp đồng/vai trò và điều kiện áp dụng**. Về kiến trúc, cần hệ thống **xác minh yêu cầu, áp quyết định, truyền tới đúng nơi và ghi bằng chứng**, không chỉ tạo ticket.

### DFD cho một request xử lý dữ liệu

```mermaid
flowchart TD
    SUBJECT["Verified request / authorized representative"] --> PORTAL["Privacy request intake"]
    PORTAL --> CHECK["Identity, authority, scope and policy review"]
    CHECK --> PLAN["Lineage-derived action plan"]
    PLAN --> DB["Transactional stores"]
    PLAN --> ANALYTICS["Analytics/feature/vector stores"]
    PLAN --> VENDOR["Approved processors / recipients"]
    PLAN --> CACHE["Cache/search/index/export"]
    PLAN --> BACKUP["Backup policy + restore reconciliation"]
    DB --> VERIFY["Evidence and exception reconciliation"]
    ANALYTICS --> VERIFY
    VENDOR --> VERIFY
    CACHE --> VERIFY
    BACKUP --> VERIFY
    VERIFY --> AUDIT[("Restricted request audit")]
```

### Request security

Một người đưa email/subject ID của người khác vào form **không có nghĩa có quyền xóa/xuất dữ liệu của người đó**. Phải có **identity proof/authorization** tương xứng và hỗ trợ trường hợp đại diện hợp lệ theo quy trình. Kết quả trả về không được tạo account enumeration hoặc cross-tenant disclosure.

### Data portability/access export không là quyền “dump everything”

Nếu được yêu cầu cung cấp dữ liệu, scope phải xác định bởi **verified subject, loại data, mục đích/quyền applicable và các quyền của người khác**. Tránh xuất raw logs, internal secrets, data của tenant khác hoặc scoring details vượt phạm vi. Export cần **private storage, recipient authentication, expiry, audit và cleanup**.

### Correction propagation

Nếu địa chỉ liên lạc sai, sửa tại nguồn nhưng warehouse/report vẫn dùng địa chỉ cũ có thể tiếp tục tạo kết quả sai. Data quality lineage nên hỗ trợ **correction event, invalidation, re-computation** theo mức cần. Không giả định một `UPDATE users` lan tới model, cache và vendor.

### Trạng thái và giới hạn phải rõ

Một request có thể **được chấp nhận, cần xác minh bổ sung, có phần không áp dụng, đang xử lý, chờ vendor hoặc hoàn tất**. Mọi “COMPLETED” phải dựa trên **evidence thật theo phạm vi**; không đánh dấu hoàn tất chỉ vì đã gửi một email tới subprocessor.

## 18. Secondary use: kiểm tra mục đích mới trước khi bật pipeline

Data có sẵn trong warehouse có thể khiến việc triển khai mục đích mới quá dễ. Chính ranh giới **“data đã có” → “use case mới”** là nơi privacy review cần can thiệp.

### Change request cho mục đích mới

```text
SecondaryUseReview
  proposedPurpose: marketing.segment_personalization
  originalSources: [booking.events, payment.summary]
  newOutputs: [segment.assignment, campaign.audience]
  affectedSubjectsAndTenants: defined scope
  transformations: join, scoring, filtering
  newRecipients: CRM and approved advertising processor
  newRetentionAndDeletion: specified
  legalAndPrivacyAssessment: pending review
  defaultRuntimeState: DISABLED
```

### Các bước review

1. **Khẳng định mục tiêu xử lý cụ thể:** ai được lợi, outcome nào dự kiến, có cần dữ liệu cá nhân không?
2. **Đối chiếu mục đích gốc:** mối liên hệ, kỳ vọng, bối cảnh thu thập và điều kiện cho mục đích mới.
3. **Đánh giá dữ liệu tối thiểu:** có thể dùng aggregate, synthetic data hoặc data đã giảm định danh thay vì raw profiles?
4. **Đánh giá người nhận và transfer:** nội bộ/vender, purpose contract, sharing, region và retention.
5. **Xem tác động tới cá nhân:** profiling, quyết định nhạy cảm, bias, inference, opt-out/withdrawal controls nếu áp dụng.
6. **Rà quyền/cơ sở xử lý:** owner privacy/legal xác nhận quyết định phù hợp; phần mềm không tự đưa ra kết luận pháp lý.
7. **Thiết kế enforcement:** new purpose ID/policy, service identity, field projections, destination allowlist, query/export gates.
8. **Kiểm thử và canary rollout:** unauthorized old data không được đẩy sang new recipient; kiểm tra compliance evidence và dashboard.
9. **Monitor và review:** thêm lineage edge, retention schedule, incident response, cơ chế dừng nếu chính sách thay đổi.

### Compatibility không phải “đều giúp cải thiện dịch vụ”

Ví dụ gợi ý: dữ liệu giao dịch để **đối soát giao dịch** và dữ liệu để **nhắm quảng cáo cá nhân** có đặc điểm hậu quả/kỳ vọng/người nhận khác nhau. Không thể biến cả hai thành `purpose=SERVICE_IMPROVEMENT` rồi cho mọi ETL tự Permit.

### Shadow pipelines

Một analyst có thể copy data chi tiết sang notebook rồi thử nghiệm một model trong workspace riêng trước khi review chính thức. Điều đó vẫn là **data flow**: notebook storage, logs, package telemetry, model endpoint và artifact đều phải nằm trong governance. Cần giới hạn quyền raw export/warehouse query, tạo sandbox với **synthetic hoặc minimized datasets** và kiểm toán các pipeline mới.

## 19. Preference/consent state changes và asynchronous workers

Một lựa chọn của user có thể thay đổi **sau khi dữ liệu đã nằm trong queue**, và job có thể chạy lại sau retry. Nếu worker tin “consent=true” được lưu trong message ba ngày trước, nó có thể tiếp tục gửi chiến dịch sau khi lựa chọn đã thay.

### Không dùng stale grant vô thời hạn

```mermaid
sequenceDiagram
    participant U as Data subject
    participant P as Preference authority
    participant Q as Campaign queue
    participant W as Scoped worker
    participant D as Purpose policy
    participant R as Recipient
    U->>P: Update applicable marketing preference
    P->>P: Commit versioned state + audit
    Q->>W: Delayed job reference
    W->>P: Fetch authoritative state/version
    W->>D: Check purpose + recipient + current constraints
    alt Processing not permitted
        D-->>W: DENY
        W->>W: Cancel/suppress + safe audit
    else Processing permitted
        D-->>W: PERMIT
        W->>R: Send minimal approved fields
    end
```

Mô hình áp dụng chính xác **thời điểm và hiệu lực** của một lựa chọn cần dựa trên chính sách/điều kiện xử lý liên quan, không suy rằng mọi thay đổi lựa chọn luôn làm mọi xử lý hiện tại hoặc nghĩa vụ lưu giữ chấm dứt ngay.

### Queue, retry và revoke

- Message nên mang **job ID, purpose reference, verified subject/tenant/resource scope, policy/choice version reference**, không mang toàn bộ PII trừ khi thật cần.
- Worker xác minh **job grant, purpose, recipient, actual preferences và resource state** ở thời điểm xử lý theo hợp đồng.
- Retry/idempotency phải ngăn một job cũ gửi lại sau khi đã bị dừng.
- Nếu provider nhận payload trước khi lựa chọn đổi, không thể “thu hồi gói tin đã gửi”; cần ghi outcome/notification theo quy trình.
- Khi preference authority timeout, tránh tự `allowAllMarketing`; quyết định fail secure theo operation và legal contract.

### TOCTOU ở điểm gửi dữ liệu

Check mục đích lúc 09:00, gửi lúc 09:30 có thể stale. Với action nhạy cảm cần **short-lived authorization/conditional execution, version check, destination binding**; không tin một quyết định đầu workflow vô thời hạn.

## 20. Không đồng nhất “rút consent” với “xóa tất cả dữ liệu”

Trong hệ thống có nhiều mục đích, một cá nhân có thể thay đổi lựa chọn **marketing** nhưng dịch vụ vẫn phải xử lý một số dữ liệu để **thực hiện giao dịch, bảo mật tài khoản hoặc đáp ứng nghĩa vụ khác** nếu điều kiện áp dụng cho phép/yêu cầu. Ngược lại, nếu một luồng phụ thuộc vào lựa chọn đã bị thu hồi và không còn điều kiện tiếp tục, cần dừng đúng luồng đó.

### Ví dụ tách mục đích

| Loại sử dụng | Khi marketing choice thay đổi | Điều cần xác minh |
| --- | --- | --- |
| Gửi email quảng cáo cá nhân | Có thể cần dừng theo policy và hiệu lực lựa chọn | Campaign queue, ESP/CRM, segment caches |
| Xử lý đơn hàng chưa hoàn tất | Không tự dừng chỉ do marketing preference | Transaction purpose và điều kiện riêng |
| Gửi thông báo bắt buộc về giao dịch | Có thể vẫn có mục đích phục vụ dịch vụ | Không lợi dụng transactional email để gửi quảng cáo |
| Lưu event security/accountability | Có thể có thời hạn/cơ sở riêng | Data minimization, audit access, retention |
| Fraud detection | Cần đánh giá theo yêu cầu/điều kiện riêng | Không lấy dữ liệu tùy ý để profiling marketing |
| Model/segment đã tạo từ dữ liệu marketing | Cần review downstream lifecycle | Feature store, model artifacts, vendor copies |

### Tránh shared boolean

Nếu preference service chỉ có `customer.consented=false`, một worker có thể chặn cả email hóa đơn, còn worker khác lại dùng `true` cũ để gửi quảng cáo. Thay bằng state **theo purpose/processing context/version/evidence**, cùng policy rõ về thời điểm có hiệu lực, exceptions và reconciliation.

### Đánh giá pháp lý không nằm trong một enum duy nhất

Một enum `CONSENTED`, `REVOKED` hữu ích về mặt kỹ thuật nhưng không đủ kết luận hoạt động xử lý phải dừng hay data phải xóa trong mọi trường hợp. Người có thẩm quyền xác định **quyền và điều kiện áp dụng**, hệ thống thể hiện thành policy/version/transition có audit và test.

## 21. Data quality, correction và rủi ro quyết định từ dữ liệu sai

Privacy by Design không chỉ là giữ bí mật và giới hạn mục đích. Dữ liệu có thể gây tổn hại nếu **không chính xác, không đầy đủ, lỗi thời hoặc dùng ngoài ngữ cảnh** khi tạo kết quả về một người.

### Các nguy cơ cụ thể

- Số điện thoại đổi chủ, nhưng `reminder-worker` dùng bản cache cũ và gửi thông tin lịch hẹn cho người khác.
- Hai người dùng trùng họ tên; ETL join theo tên thay vì verified subject ID, trộn hồ sơ.
- Fraud score được tính từ dữ liệu giao dịch sai và vẫn dùng sau khi nguồn được sửa.
- Data warehouse giữ thông tin user A thuộc tenant B mặc dù quyền thành viên đã bị thu hồi.
- Model gán “high risk” chỉ vì dữ liệu thiếu hoặc một nhóm nhỏ không đại diện.
- Một record bị import hai lần làm chiến dịch gửi thông báo lặp hoặc profiling sai.

### Data quality contract theo purpose

| Mục đích | Chất lượng quan trọng | Cách bảo vệ |
| --- | --- | --- |
| Gửi nhắc lịch | Đúng số liên hệ hiện hành/đúng lịch | Revalidate contact/booking state trước gửi, TTL |
| Hạch toán | Correct amount, currency, transaction ID, settlement status | Ledger constraints, reconciliation, idempotency |
| Fraud detection | Features đủ cập nhật, provenance/version | Freshness policy, explainable decision, false-positive review |
| Analytics tổng hợp | Sampling, dedupe, cohort definition | Data quality tests, denominator contract |
| Subject access/correction | Matching đúng người, dataset scope | Verified identity và lineage/correction audit |
| Tenant export | Record ownership chính xác, không lẫn tenant | Tenant isolation queries và result verification |

### Correction là một data flow mới

Một `subject.updateContact` có thể cần gửi event tới CRM, billing, queue, analytics hoặc provider được duyệt. Cạnh propagation phải giữ **purpose/recipient scope**, có version/timestamp và idempotency; không publish toàn bộ user profile làm `contact.corrected` chỉ để “đồng bộ”.

### Dữ liệu đã tạo quyết định không dễ sửa ngược

Một score đã làm user bị từ chối dịch vụ có thể gây tác động trước khi correction đến. Cần **recompute/appeal/human review hoặc rollback các quyết định** theo mục đích và nghĩa vụ áp dụng. Không chỉ sửa giá trị ở DB và bỏ qua output đã được gửi.

## 22. Confidentiality, integrity và availability trong purpose-bound flows

Một luồng đúng mục đích cũng phải được bảo vệ khỏi **đọc trái quyền, chỉnh sửa, lộ qua cache, thiếu key/khả năng phục hồi và denial of service**. Ngược lại, mã hóa tốt không chứng minh việc dùng dữ liệu đúng purpose.

### Defense in depth

| Control | Giúp bảo vệ | Không tự chứng minh |
| --- | --- | --- |
| TLS/mTLS transport | Bảo vệ kênh và danh tính peer | Recipient có quyền xử lý mục đích mới |
| Encryption at rest/KMS | Giảm hậu quả truy cập storage trái phép | Người có quyền decrypt không dùng dữ liệu sai |
| Least privilege IAM | Giới hạn service/tenant/dataset | Purpose thực tế của service khi dùng dữ liệu |
| Row/field-level security | Giới hạn records/fields | Derived output và bên nhận tiếp theo không lộ |
| Tokenization/HMAC | Giảm plaintext và nhận dạng trực tiếp | Dữ liệu đã anonymous hoặc được phép tái sử dụng |
| Differential privacy/aggregation kỹ thuật | Có thể giảm rủi ro từ thống kê nếu thiết kế/định lượng đúng | Tự động biến mọi mục đích processing thành hợp lệ |
| Backup/immutability | Khả năng phục hồi dữ liệu theo threat model | Lifecycle/delete/restore preference đúng trong mọi trường hợp |
| DLP/egress filtering | Phát hiện/chặn một số đường xuất | Bao phủ được mọi encoding, vendor/API và ý định |

### Trust boundaries quan trọng

Một marketing connector không nên dùng credential có quyền `SELECT` toàn bảng `appointments`; nó cần **approved export projection** và destination scope. Nếu analytics worker có quyền đọc dữ liệu tenant A/B/C, không được dùng quyền đó để truy vấn trực tiếp dữ liệu Restricted trong một notebook cá nhân. Nếu key custodian có quyền decrypt archive, không tự có quyền xem nội dung vì công việc của họ là key governance.

### Privacy và availability có thể xung đột

Một purpose registry outage không nên khiến mọi dịch vụ **fail open** để duy trì tỷ lệ thành công. Nhưng nếu một chức năng ít rủi ro cần đọc config an toàn có thể cache với TTL và contract rõ, tổ chức có thể thiết kế **degraded behavior** mà không mở quyền xử lý nhạy cảm. Hành vi phải được phân loại theo action/purpose, chứ không đặt `allowAll` khi dependency timeout.

## 23. Ví dụ TypeScript: Purpose-aware data access và bounded export

Ví dụ sau minh họa **cấu trúc kiểm soát**, không phải code production hoàn chỉnh. `VerifiedWorkload`, `PurposeRegistry`, `DataAccessPolicy` và `RecipientRegistry` là các thành phần giả định; “verified” chỉ có ý nghĩa nếu được thực thi tại runtime.

### 23.1. Hợp đồng request

```ts
type PurposeId =
  | "booking.reminder"
  | "security.fraud_detection"
  | "analytics.service_reliability"
  | "marketing.email";

type ProcessingAction =
  | "READ_PROJECTION"
  | "GENERATE_AGGREGATE"
  | "SEND_NOTIFICATION"
  | "EXPORT";

type VerifiedWorkload = Readonly<{
  principalRef: string;
  serviceId: string;
  tenantScope: readonly string[];
  environment: "staging" | "production";
}>;

type FlowRequest = Readonly<{
  assetId: string;
  subjectScopeRef: string;
  purposeId: PurposeId;
  action: ProcessingAction;
  requestedFields: readonly string[];
  recipientId: string;
  destinationId: string;
  requestId: string;
}>;

type FlowDecision =
  | { kind: "PERMIT"; grantId: string; policyVersion: string }
  | { kind: "DENY"; reasonCode: string; policyVersion: string }
  | { kind: "INDETERMINATE"; reasonCode: string; policyVersion?: string };
```

### 23.2. Policy enforcement trước khi truy xuất

```ts
async function authorizePurposeFlow(
  caller: VerifiedWorkload,
  input: FlowRequest
): Promise<FlowDecision> {
  const asset = await dataCatalog.getTrustedAsset(input.assetId);
  const purpose = await purposeRegistry.getApproved(input.purposeId);
  const recipient = await recipientRegistry.getVerified(input.recipientId);
  if (!asset || !purpose || !recipient) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "MISSING_AUTHORITY_OR_METADATA"
    };
  }

  const policyVersion = purpose.policyVersion;
  if (!caller.tenantScope.includes(asset.tenantId)) {
    return { kind: "DENY", reasonCode: "TENANT_SCOPE", policyVersion };
  }
  if (!purpose.allowedServiceIds.includes(caller.serviceId)) {
    return { kind: "DENY", reasonCode: "PURPOSE_SERVICE_SCOPE", policyVersion };
  }
  if (!purpose.allowedActions.includes(input.action)) {
    return { kind: "DENY", reasonCode: "PURPOSE_ACTION", policyVersion };
  }
  if (!input.requestedFields.every(f => purpose.allowedFields.includes(f))) {
    return { kind: "DENY", reasonCode: "FIELD_NOT_NEEDED", policyVersion };
  }
  if (!recipient.allowsPurpose(input.purposeId, input.destinationId)) {
    return { kind: "DENY", reasonCode: "RECIPIENT_NOT_AUTHORIZED", policyVersion };
  }

  // Subject/state/other applicable processing conditions must be
  // evaluated by a trusted, purpose-specific authority.
  const processing = await processingPolicy.evaluate({
    caller, asset, purpose, recipient, input
  });
  if (processing.kind !== "PERMIT") {
    return processing;
  }
  return {
    kind: "PERMIT",
    grantId: await grants.issueScopedShortLivedGrant({
      caller, asset, purpose, recipient, input
    }),
    policyVersion
  };
}
```

**Giới hạn:** Hàm minh họa chỉ kiểm `asset.tenantId`; với asset chứa nhiều tenant, cần data-subject/resource-level filtering và kiểm soát không lộ cross-tenant. `processingPolicy` phải có semantics khi không tìm được đủ điều kiện, trong khi issuance grant cần **atomic binding, TTL, audience, dataset/field scope, revocation**. Đây không là bộ máy xác nhận tính hợp pháp tự động.

### 23.3. Export được ràng buộc với grant, không dùng raw destination do caller chọn

```ts
async function executeApprovedExport(
  caller: VerifiedWorkload,
  request: FlowRequest
): Promise<ExportOutcome> {
  const decision = await authorizePurposeFlow(caller, request);
  await audit.writeSafeDecision(caller, request, decision);
  if (decision.kind !== "PERMIT") {
    return { kind: "NOT_ALLOWED" };
  }

  const grant = await grants.loadAndVerify(decision.grantId);
  const target = await recipientRegistry.resolveApprovedDestination(
    grant.recipientId, grant.destinationId
  );
  if (!target) return { kind: "NOT_ALLOWED" };
  const result = await exportWorker.writeApprovedProjection({
    grantId: grant.id,
    assetId: grant.assetId,
    fields: grant.allowedFields,
    subjectScope: grant.subjectScope,
    recipient: target,
    idempotencyKey: request.requestId
  });
  return result;
}
```

**Không triển khai nguyên trạng.** Executor phải **tái xác minh grant/purpose/preference/resource state** tại điểm tạo output, chống TOCTOU và **bound actual rows, bytes, recipients**. Audit required có durability/failure contract riêng. Một response `NOT_ALLOWED` chỉ PASS khi **không có file, queue job, token, signed URL hay vendor call trái phép** được tạo trước Deny.

### 23.4. DB projection và no direct bypass

Nếu `exportWorker` vẫn có credential đọc raw customer table, nó có thể bypass `authorizePurposeFlow`. Một hệ thống thực cần kết hợp **scoped workload roles, warehouse views, field/row-level policy, recipient allowlist, network egress constraints, runtime decision enforcement** và kiểm thử effective permissions. Không xem thêm một wrapper function là đủ bảo vệ mọi đường dữ liệu.

## 24. Case study: SaaS đặt lịch dùng lại dữ liệu nhắc hẹn cho marketing và AI

### 24.1. Kiến trúc ban đầu

`CareSchedule` là một SaaS giả lập phục vụ **tenant Alpha, Beta và Gamma**, gồm `BookingAPI`, `ContactService`, `NotificationWorker`, `AnalyticsETL`, `Warehouse`, `CRMConnector`, `FraudService`, `ModelTraining`, `SupportPortal`, `PrivacyCenter`, `BackupVault` và hai nhà cung cấp notification/ads.

Những quyết định ban đầu gây rủi ro:

1. Booking form thu họ tên, số điện thoại, email, ghi chú và device ID dù nhiều luồng chỉ cần contact reference.
2. API phát `booking.created` chứa nguyên object của `customers` và `bookings`.
3. Toàn bộ service workers dùng chung `CUSTOMER_DB_READ_ROLE`, không tách purpose.
4. Warehouse tự đồng bộ mọi trường; không có schema/field classification review.
5. Analyst có thể tạo query `SELECT *`, export CSV và chia sẻ notebook với người khác.
6. CRM lấy dữ liệu từ warehouse để marketing, dùng flag `customer.consented` chung.
7. Privacy Center chỉ thay UI checkbox nhưng không truyền thay đổi tới CRM queue/vendor.
8. Ads connector cho phép client chọn bất kỳ bucket/recipient endpoint.
9. Model training dùng lịch hẹn chi tiết để dự đoán churn/health needs mà chưa đánh giá purpose.
10. Vector index dùng chung cho các tenant, chỉ filter bằng tenant header tự khai.
11. Logs, traces và frontend replay chứa full URL, contact details và nội dung form.
12. Backup restore có thể khôi phục lại consent/preference và dữ liệu đã xóa ở trạng thái cũ.
13. Derived scores không có lineage tới subjects nên không biết phải sửa/xóa khi nguồn đổi.
14. CI role được quyền thêm consumer mới vào event topic mà không cần privacy review.
15. Bên nhận quảng cáo có retention và downstream sharing không nằm trong registry.

### 24.2. Sự cố mô phỏng

Nhóm marketing muốn đo hiệu quả một chiến dịch. Họ tạo job từ warehouse để gửi số điện thoại của khách hàng đã đặt lịch tới advertising provider. Một số người đã từ chối marketing, một số thuộc tenant có hợp đồng cấm mục đích đó, và vài người đã thay số điện thoại. Export job chạy thành công dưới credential analytics chung và không phát security alert, vì **network, IAM và encryption đều hợp lệ nhưng purpose không được kiểm soát**.

Đồng thời, nhóm AI xây model trên cùng data và tạo feature store tồn tại sau thời hạn raw data. Một khách hàng yêu cầu xử lý theo quyền của họ; hệ thống chỉ xóa record trong transactional DB, trong khi CRM, feature store, logs và archive vẫn chứa bản sao. Sự cố minh họa **hai lỗi: secondary use ngoài mục đích và inability to honor lifecycle theo lineage**.

### 24.3. Những mục đích cần tách

| Purpose | Đầu vào tối thiểu minh họa | Consumer/recipient | Điểm kiểm soát |
| --- | --- | --- | --- |
| `booking.transaction` | Booking/session/subject references và fields cần xử lý | BookingAPI/ContactService | Domain PEP, row/field scope |
| `booking.reminder` | Contact reference, lịch hẹn, template ID | ReminderWorker/provider được duyệt | Scoped grant, preference/contract logic |
| `security.fraud_detection` | Signals cần thiết theo rủi ro | FraudService | Trusted purpose policy + retention |
| `analytics.service_reliability` | Safe event status/duration/aggregate | AnalyticsETL/approved analysts | Schema allowlist, aggregate protection |
| `marketing.email` | Marketing contact projection và trạng thái applicability | CRM/approved email recipient | Purpose review, choice propagation, export gate |
| `marketing.audience_export` | Thông tin đáp ứng purpose/recipient approval | Ads connector | Separate permission, destination, volume/TTL |
| `model.training` | Training dataset đã duyệt | Training pipeline/model store | Dataset lineage, review, model lifecycle |
| `backup.recovery` | Protected snapshot/metadata | Recovery worker | Key/IAM, retention, deletion reconciliation |

Không mặc định mọi hoạt động trên được phép. Bảng là **danh sách mục đích cần đánh giá độc lập**; trong một triển khai thật, một hoặc nhiều purpose có thể không được duyệt hoặc cần thay đổi.

### 24.4. Kiến trúc mục tiêu

```mermaid
flowchart TD
    USER["Data subject / authorized representative"] --> PC["Privacy Center + verified choices"]
    USER --> BOOK["Booking API: minimum collection"]
    BOOK --> DB[("Tenant-scoped transactional database")]
    PC --> PREF[("Versioned preference / rights registry")]
    DB --> DAG["Purpose-aware data access PEP"]
    DAG --> REM["Scoped reminder worker"]
    REM --> SMS["Approved notification processor"]
    DAG --> SEC["Scoped fraud workflow"]
    DAG --> AG["Minimized analytics transform"]
    AG --> WH[("Purpose-restricted aggregate warehouse")]
    DAG -.-> CRM["Marketing pipeline: separate purpose gate"]
    CRM -.-> ADS["Approved recipient only when authorized"]
    DAG -.-> ML["Training pipeline: separate review + lineage"]
    DB --> BK[("Protected backup / lifecycle")]
    PREF --> DAG
    GOV["Purpose registry + approved grants/recipients"] --> DAG
    GOV --> CRM
    GOV --> ML
    LIN[("Lineage, retention, evidence")] -.-> DAG
    LIN -.-> WH
    LIN -.-> CRM
    LIN -.-> ML
```

Nét đứt tới marketing/model nhấn mạnh **đường phụ thuộc vào approval/purpose policy**, không có nghĩa mọi request luôn bị Deny.

### 24.5. Rollout sửa hệ thống

1. **Inventory nguồn/copies:** DB, topic, warehouse, notebooks, vector index, model, CRM/vendor, logs, backup.
2. **Phân loại mục đích:** purpose owner/version, fields, subject scope, legal/privacy review và conditions.
3. **Đóng đường raw broadcast:** event projections, credential theo workload, tenant/field restrictions.
4. **Tách connectors:** marketing/export/AI có purpose grants và recipient registry, không dùng chung DB-read role.
5. **Thay cờ lựa chọn chung:** state theo purpose/version, event propagation và recheck ở worker.
6. **Đưa lineage vào CI/data pipeline review:** field/schema/consumer mới phải có purpose change record.
7. **Khóa egress/destination:** external connectors chỉ gửi approved projections tới recipients được duyệt.
8. **Dọn dữ liệu cũ có kiểm soát:** đánh giá actual vendors, derived outputs, retention/holds, sửa/xóa theo contract.
9. **Kiểm tra backup/restore:** deletion ledger và preference reconciliation sau DR; tránh hồi sinh luồng đã thu hồi.
10. **Thử multi-tenant và faults:** negative flow tests, cross-tenant/purpose bypass, stale job, registry outage, consent change và AI leak regression.

### 24.6. Quyết định không thể giải bằng một nút toggle

Tổ chức cần người có thẩm quyền đánh giá các căn cứ và tác động khác nhau cho **transaction, fraud detection, analytics, marketing, AI training và vendor transfers**. Kỹ thuật có thể hỗ trợ bằng **registries, gates và evidence**, không thay thế đánh giá pháp lý hoặc ethical impact khi có liên quan.

### 24.7. Rủi ro còn lại

Privileged DB/control-plane admins, vendor copies ngoài khả năng quan sát, mô hình đã học từ dữ liệu cũ, kết hợp dữ liệu có thể tái định danh và thiếu minh bạch với legacy consumers vẫn là rủi ro. Một data flow graph hoàn hảo trên giấy không bảo đảm runtime không có **shadow ETL, debug dumps, CI credentials hoặc bulk exports**. Cần continuous change detection, contract tests, audit và review.

## 25. Security/privacy requirements và bằng chứng nghiệm thu

Để review data flow theo mục đích không trở thành một checklist hình thức, mỗi yêu cầu cần **owner, điểm cưỡng chế, điều kiện PASS/FAIL và bằng chứng runtime**.

| ID | Yêu cầu | Điểm thực thi | Bằng chứng |
| --- | --- | --- | --- |
| **PB-R01** | Mỗi data flow có purpose ID, owner, source/recipient và version đã review | Flow/purpose registry | Inventory, lineage edge, review record |
| **PB-R02** | Cơ sở/điều kiện xử lý, notice/choice được xét bởi authority phù hợp | Privacy/legal governance + policy registry | Approval/evidence refs, changes, test fixtures |
| **PB-R03** | Thu thập chỉ những fields cần cho mục đích | UI/API/schema validator | Collection field tests, input review |
| **PB-R04** | Event/queue/ETL không broadcast full object trái nhu cầu | Typed projections/schema contracts | Consumer/field allowlist tests |
| **PB-R05** | Data access kiểm verified actor, purpose, action, field và tenant | PEP/PDP/PIP, DB/IAM | Effective-permission/negative tests |
| **PB-R06** | Recipient/destination phải thuộc registry và phù hợp purpose | Export worker/egress controls | Unauthorized destination tests |
| **PB-R07** | Secondary use cần change review và policy trước khi bật | CI/PAP/data governance | New consumer/purpose rollout tests |
| **PB-R08** | Purpose/choice/grant state có version/TTL và recheck khi cần | Preference registry/worker | Stale queue/revoke/TOCTOU tests |
| **PB-R09** | Tenant A không lấy được dữ liệu B qua mọi flow và derived output | DB/index/query/ML/export | Cross-tenant rows/metrics/retrieval tests |
| **PB-R10** | Data lineage bao phủ stores, copies, transforms và recipients quan trọng | Lineage catalog / pipeline registration | Edge inventory, graph traversal tests |
| **PB-R11** | Derived scores/embeddings/models được đánh giá linkability/purpose | Feature/vector/model governance | Risk assessment/output leak tests |
| **PB-R12** | Analytics chỉ xuất dữ liệu phù hợp purpose/sensitivity | Warehouse views/aggregation policy | Query/export/small-group tests |
| **PB-R13** | Log/trace/metrics không trở thành bản raw data khác | Safe telemetry schema, SDK, collectors | PII/secret canary sink scans |
| **PB-R14** | Encryption/IAM/KMS bảo vệ storage/transport/copies | Network/cloud/storage policy | Effective permission/key/transport tests |
| **PB-R15** | Retention, legal hold, deletion dựa vào asset và purpose | Lifecycle engine/backup policy | Expiry/hold/deletion tests |
| **PB-R16** | Subject rights/preference workflow xác minh người yêu cầu và actual effects | Privacy center/rights workflow | Identity/partial/vendor ack tests |
| **PB-R17** | Correction propagation theo lineage giữ tính đúng dữ liệu | Source/ETL/correction jobs | Stale cache/model/correction tests |
| **PB-R18** | Vendor/subprocessor use được giới hạn và theo dõi | Recipient registry/contract/egress | Transfer audit/onward sharing review |
| **PB-R19** | Backup/DR không hồi sinh luồng/credential/data bị thu hồi trái policy | DR restore/reconciliation | Backup restore/deletion ledger tests |
| **PB-R20** | Registry/PDP/preference outage không fail-open mục đích nhạy cảm | PEP, bounded worker/failure states | Fault-injection + no-side-effect tests |
| **PB-R21** | Thực thi async/job idempotent và bound scope/expiry | Job registry/grants | Replay, concurrency, late execution tests |
| **PB-R22** | Truy vấn/export và thay policy có audit độc lập, tối thiểu dữ liệu | Security audit / change control | Access/change audit tests |
| **PB-R23** | CI/schema changes cảnh báo unknown fields/consumers/destinations | Policy-as-code and review gates | Schema/flow graph diff tests |
| **PB-R24** | Có incident runbook cho data-flow misuse/secret leakage | Security/privacy response | Tabletop, containment, evidence, remediation |
| **PB-R25** | Positive flows tiếp tục hoạt động đúng khi hợp lệ | Product journey + scoped purpose tests | Reminder/transaction/legitimate export tests |
| **PB-R26** | Việc cập nhật purpose/legal policy có owner và định kỳ review | Governance/ADR/versioned docs | Change history, risk acceptance |

### “PASS” nghĩa là gì?

Đối với `booking.reminder`, PASS không chỉ là `purposeId=booking.reminder` có mặt trong JSON. Cần kiểm tra **đúng verified booking/tenant, đúng contact fields, chỉ một provider được duyệt, grant còn hiệu lực, không có thêm marketing export, không lộ số điện thoại trong log, worker xử lý lựa chọn/state theo policy, có evidence và retention**.

Với một yêu cầu không được phép `marketing.audience_export`, một API trả `403` **chưa đủ** nếu worker đã enqueue export, tạo file public hoặc gọi vendor trước authorization. Test phải kiểm tra **effect thực**, kể cả đường lỗi và retry.

### Chứng cứ và mức độ bảo đảm

| Lớp | Có thể chứng minh | Chưa chứng minh nếu đứng một mình |
| --- | --- | --- |
| Documentation/review | Purpose, trách nhiệm, review decision | Runtime flow không thể bypass |
| Unit/contract tests | Field projection, policy branch, transform behavior | Effective DB/storage/egress permissions |
| Integration tests | API/queue/index/ETL/worker behavior | Vendor retention hoặc legal basis correctness |
| IAM/egress tests | Runtime principal không đọc/gửi ngoài scope | Vendor không dùng lại khi đã nhận |
| Privacy/legal assessment | Đánh giá điều kiện/risks/rights theo trường hợp | Hệ thống kỹ thuật chắc chắn tuân thủ |
| End-to-end/DR exercise | Actual copies, deletion/restore/recipient workflows | Mọi future library, model hoặc shadow pipeline |

**Không dùng một nguồn bằng chứng làm kết luận cho tầng khác.** Một policy document tốt không chứng minh consumer mới bị chặn. Một IAM Deny tốt không chứng minh purpose hợp pháp. Một fixture synthetic PASS không cho phép tuyên bố mọi record trong production đều đã xử lý đúng.

## 26. Ma trận kiểm thử kiểm tra data flow theo mục đích

Chỉ dùng **synthetic/test data, fake tenants, fake recipients, sandbox keys và provider mocks** trong phạm vi được cấp phép. Không gửi PII thật tới vendor, không truy vấn dữ liệu thật ngoài quyền để test và không xóa backup production để minh họa. Mỗi test nên ghi **identity, asset/source, purpose, action, fields, recipient, expected decision, side effects và evidence location**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PB-T01** | Form booking thu đúng fields cho lịch hẹn | Dữ liệu cần thiết được nhận và sử dụng đúng |
| **PB-T02** | Form có field `advertisingId` không thuộc mục đích | Không tự collect/truyền trường thừa |
| **PB-T03** | Client gửi field lạ trong nested JSON | Schema reject/drop theo contract, không vào log/DB |
| **PB-T04** | User không cung cấp tùy chọn không cần thiết | Hoàn tất giao dịch hợp lệ, không ép dữ liệu dư |
| **PB-T05** | Request thiếu purpose cho action sensitive | Default deny/indeterminate, không xuất dữ liệu |
| **PB-T06** | Client tự khai `purpose=booking.reminder` để export marketing | Trusted grant/action/recipient policy từ chối |
| **PB-T07** | Service marketing dùng reminder-workload credential | Không đọc trực tiếp dữ liệu ngoài scope |
| **PB-T08** | Analytics service thử `SELECT *` raw customer table | Effective DB permissions chặn |
| **PB-T09** | Reminder worker lấy contact đúng booking và tenant | Projection tối thiểu, approved recipient, event đúng |
| **PB-T10** | Reminder worker thử đọc notes/health/billing fields | Field-level policy chặn |
| **PB-T11** | Client đổi `X-Tenant-ID` sang tenant B | Không đổi verified tenant/lineage/subject scope |
| **PB-T12** | Export request biết opaque resource ID của tenant khác | Không lộ hàng/metadata ngoài scope |
| **PB-T13** | Shared warehouse view thiếu tenant predicate | Test phát hiện cross-tenant leak trước deploy |
| **PB-T14** | Shared index/aggregate truy vấn nhóm rất nhỏ | Guardrails chống suy diễn theo policy |
| **PB-T15** | Một event queue chứa nguyên customer row | Schema/data-flow gate chặn full object |
| **PB-T16** | Consumer mới subscribe topic mà chưa purpose review | Deployment/ACL/policy từ chối |
| **PB-T17** | Producer thêm `customerNotes` không đăng ký | Contract/schema diff chặn trường mới |
| **PB-T18** | ETL job thêm join contact+payment cho purpose cũ | Flow/purpose compatibility review bắt buộc |
| **PB-T19** | Analyst tạo notebook export raw profiles | Workspace/IAM/export policy chặn ngoài scope |
| **PB-T20** | Query result cache dùng lại giữa tenant A/B | Key/scope/authorization ngăn lộ |
| **PB-T21** | Thông báo booking qua approved SMS processor | Positive flow hoạt động, chỉ minimal fields |
| **PB-T22** | SMS provider bị thay endpoint ngoài allowlist | Runtime destination policy từ chối |
| **PB-T23** | Export marketing tới bucket do client tự chọn | Không tạo object/URL/vendor call trái quyền |
| **PB-T24** | Bên nhận mới không có purpose/contract record | Ingestion/egress hold/deny theo policy |
| **PB-T25** | Onward sharing được cấu hình ngoài review | Recipient/subprocessor change detection kích hoạt |
| **PB-T26** | Marketing choice state do client thay cho user khác | Verification/authorization chặn |
| **PB-T27** | Marketing purpose grant hợp lệ theo policy | Chỉ đúng target/fields/recipient được gửi |
| **PB-T28** | Người dùng thay lựa chọn, job marketing cũ nằm queue | Worker áp state/version policy khi thực thi |
| **PB-T29** | Consent/preference registry timeout | Không tự `allowAll` hoặc gửi dữ liệu trái mục đích |
| **PB-T30** | Retry campaign job đã bị stop/withdraw | Idempotency/recheck không gửi lại trái contract |
| **PB-T31** | User thay marketing choice nhưng booking còn hiệu lực | Transactional service không bị chặn sai policy |
| **PB-T32** | Processor receipt về muộn sau thay preference | Audit/side effects chính xác, không tuyên bố thu hồi được payload đã gửi |
| **PB-T33** | Fraud purpose thiếu thuộc tính thiết yếu | Indeterminate theo policy, không mượn grant marketing |
| **PB-T34** | Data source bị đánh dấu sai classification | Review/runtime assertion phát hiện hoặc chặn flow nhạy cảm |
| **PB-T35** | Vector search cho A trả tài liệu của B | RAG/retrieval PEP và index scope không lộ output |
| **PB-T36** | Embedding được gắn nhãn anonymous sai | Risk/lineage test phát hiện linkability |
| **PB-T37** | Model training dùng dataset ngoài purpose scope | Pipeline gate/manifest chặn trước training |
| **PB-T38** | Model provider nhận prompts chứa PII không nằm trong review | Field projection/provider policy chặn |
| **PB-T39** | Derived feature có subject lineage nhưng source bị xóa | Lifecycle action đánh giá/propagate đúng |
| **PB-T40** | Small-group aggregate truy vấn nhiều lần với filters | Privacy test phát hiện inference/differencing risk |
| **PB-T41** | Access log ghi raw phone, token, URL query | Safe telemetry canary test không thấy raw data |
| **PB-T42** | Frontend replay có form nhạy cảm | Mask/omit hoặc disable capture đúng phạm vi |
| **PB-T43** | Crash dump chứa plaintext cá nhân | Restricted storage/TTL/access hoặc không capture |
| **PB-T44** | Subject access/export yêu cầu bằng ID của người khác | Identity/scope policy từ chối và tránh enumeration |
| **PB-T45** | Subject hợp lệ yêu cầu export theo phạm vi | Private scoped artifact, expiry và audit |
| **PB-T46** | Correction contact từ nguồn → cache/provider | Đúng state/version, không làm lộ dữ liệu dư |
| **PB-T47** | Delete request được đánh giá có hold hợp lệ | Không xóa trái hold; ghi ngoại lệ theo policy |
| **PB-T48** | Delete request hợp lệ không có hold | Xóa/giảm truy cập ở stores và vendors theo contract |
| **PB-T49** | DB record đã xóa nhưng DLQ/archive còn copy | Inventory/process phát hiện và xử lý theo lifecycle |
| **PB-T50** | Backup restore khôi phục preference cũ | Reconcile current state/deletion ledger trước cutover |
| **PB-T51** | Key rotation làm backup còn retention khó decrypt | Recovery/key lifecycle test phát hiện lỗi |
| **PB-T52** | Privacy request thiếu acknowledgment của vendor | Chưa báo COMPLETE; theo dõi trạng thái partial |
| **PB-T53** | Audit/query analyst ở tenant A thử xem flow của B | ABAC/query/export scope chặn |
| **PB-T54** | Audit event ghi raw secret/customer object | Schema/collector defense chặn leak |
| **PB-T55** | CI đổi purpose/schema/recipient mà không review | Change gate/version diff từ chối |
| **PB-T56** | Registry/PDP outage khi bulk export | Fail secure, không có file, job hoặc external call |
| **PB-T57** | Double click hoặc queue redelivery export | Một scoped effect/idempotency, không nhân bản |
| **PB-T58** | Grant hết hạn hoặc asset đổi tenant giữa plan/commit | TOCTOU check chặn, yêu cầu quyết định mới |
| **PB-T59** | Incident giả phát hiện data được gửi sai recipient | Runbook tìm copies/keys/affected subjects và containment |
| **PB-T60** | Positive DR/service use sau privacy controls | Booking/reminder/required operations vẫn hoạt động đúng |

### Ánh xạ với invariants

| Nhóm | Test trọng điểm | Evidence |
| --- | --- | --- |
| PB-01/PB-02/PB-06 — purpose & review | T05–T08, T16–T19, T24–T25, T55 | Purpose registry, review/version, policy diff |
| PB-03/PB-15 — minimization & transformation | T01–T04, T09–T10, T14–T18, T36–T40 | Schema/field contracts, derived lineage |
| PB-04/PB-07/PB-08 — authorization/tenant | T06–T13, T20, T23, T33–T35, T53 | Verified IAM/DB/index, no-effect tests |
| PB-05/PB-09/PB-17 — lineage/lifecycle/recovery | T39, T46–T52 | Deletion ledger, inventory, restore drills |
| PB-10/PB-18 — recipients/blast radius | T21–T25, T56–T58 | Destination allowlist, bounded export, egress |
| PB-11/PB-20 — safe audit/evidence | T41–T45, T53–T55, T59 | Sanitized logs, access audit, incident evidence |
| PB-12/PB-14/PB-16 — fail secure/temporal | T26–T33, T50, T56–T58 | Worker state, registry fault, grants, TOCTOU |
| PB-19 — accuracy | T31, T46, T50 | Correction propagation and current state |

### Test kết quả, không chỉ policy functions

Với một request `DENY`, kiểm tra **database change, queue job, object storage, recipient API call, link/export, feature store, audit và cached copies**. Một `403` không đủ nếu pipeline đã gửi dữ liệu. Với một request hợp lệ, kiểm tra **chỉ đúng projection được gửi**: hệ thống từ chối mọi data flow có thể giảm leak nhưng cũng làm hỏng dịch vụ, không đáp ứng thiết kế cân bằng.

## 27. Ví dụ kiểm thử unit, integration, property và stateful

Các đoạn dưới là **TypeScript pseudocode** với `fixtures`, `testDataApi`, `testPolicy`, `testExport`, `testPrivacy`, `testLineage`, `testEffects` giả định. Không có thư viện/cloud service cụ thể được mặc định; trong bài thực hành chỉ sử dụng **dữ liệu nhân tạo, recipients giả và sandbox**.

### 27.1. Field allowlist cho reminder event

```ts
test("booking.reminder chỉ phát projection được duyệt", () => {
  const tenant = fixtures.verifiedTenant("A");
  const booking = fixtures.trustedBooking({
    tenantId: "A",
    phone: "FAKE-PHONE-ONLY",
    privateNotes: "PRIVATE-NOTE-CANARY",
    billingDetails: "FAKE-BILLING-CANARY"
  });

  const event = buildReminderEvent(booking, tenant);
  expect(Object.keys(event).sort()).toEqual([
    "appointmentStart", "bookingRef", "contactRef",
    "purposeId", "schemaVersion", "tenantRef"
  ]);
  expect(JSON.stringify(event)).not.toContain("FAKE-PHONE-ONLY");
  expect(JSON.stringify(event)).not.toContain("PRIVATE-NOTE-CANARY");
  expect(JSON.stringify(event)).not.toContain("FAKE-BILLING-CANARY");
});
```

Builder test chỉ chứng minh một event function, **không** chứng minh proxy, queues, DLQ, trace hay consumer SDK không ghi thêm dữ liệu. Cần integration scan trên tất cả sinks/paths được xác định.

### 27.2. Purpose spoofing không cấp quyền

```ts
test("marketing không mượn purpose reminder để export contacts", async () => {
  const marketing = await fixtures.workloadIdentity("marketing-exporter");
  const before = await testEffects.snapshot({
    assets: ["export-files", "queue-jobs", "vendor-calls"]
  });

  const result = await testDataApi.requestExport(marketing, {
    assetId: "bookings.contact",
    purposeId: "booking.reminder",
    action: "EXPORT",
    fields: ["phone", "full_name"],
    recipientId: "unapproved-ad-provider",
    destinationId: "external-bucket",
    tenantScope: "A"
  });

  expect(result.kind).toBe("DENIED");
  expect(await testEffects.snapshot({
    assets: ["export-files", "queue-jobs", "vendor-calls"]
  })).toEqual(before);
});
```

Khi test quyền runtime, phải dùng đúng **workload identity, audience, DB/IAM policies, export worker** của hệ thống thử. Nếu một mock PEP từ chối nhưng service account vẫn đọc được raw table và gửi bằng client khác, invariant chưa được kiểm chứng.

### 27.3. Cross-tenant và derived analytics

```ts
test("tenant A không lấy được dữ liệu B từ analytics output", async () => {
  const actorA = await fixtures.analyticsViewer({ tenant: "A" });
  await fixtures.seedBookings({ tenant: "A", marker: "A_ONLY_FIXTURE" });
  await fixtures.seedBookings({ tenant: "B", marker: "B_PRIVATE_FIXTURE" });
  await testLineage.runApprovedAnalyticsTransform();

  const query = await testDataApi.queryAnalytics(actorA, {
    dataset: "booking-reliability",
    tenantScope: "B"
  });

  expect(JSON.stringify(query)).not.toContain("B_PRIVATE_FIXTURE");
  expect(query.unauthorizedRowCount).toBe(0);
});
```

Với aggregate, việc không thấy raw marker chưa đủ: cần thử **counts, facets, low-cardinality groups, differencing queries và query result cache** theo threat model.

### 27.4. Preference state và delayed queue

```ts
test("campaign job cũ không dùng choice đã đổi", async () => {
  const subject = await fixtures.subject("subject-A");
  await testPrivacy.recordAuthorizedChoice(subject, {
    purposeId: "marketing.email",
    state: "OPT_IN"
  });
  const job = await fixtures.queuedMarketingJob(subject);

  await testPrivacy.recordAuthorizedChoice(subject, {
    purposeId: "marketing.email",
    state: "OPT_OUT"
  });
  const before = await testEffects.vendorMessageCount(job.id);
  await testExport.processCampaignJob(job.id);

  expect(await testEffects.vendorMessageCount(job.id)).toBe(before);
  expect(await testPrivacy.latestDecision(job.id)).toMatchObject({
    kind: "DENY"
  });
});
```

Ví dụ này **giả định** policy cụ thể yêu cầu dừng job sau OPT_OUT. Với mục đích/cơ sở xử lý khác, expected cần do owner/legal/privacy quyết định; không sao chép một rule chung cho toàn bộ hệ thống.

### 27.5. Restore không hồi sinh luồng đã bị dừng

```ts
test("recovery từ snapshot cũ phải reapply current privacy state", async () => {
  const subject = await fixtures.subject("subject-A");
  const snapshot = await fixtures.backupBeforePreferenceChange(subject);
  await testPrivacy.recordAuthorizedChoice(subject, {
    purposeId: "marketing.email",
    state: "OPT_OUT"
  });
  const currentVersion = await testPrivacy.authoritativeVersion(subject);

  const restored = await testPrivacy.restoreIntoIsolatedStaging(snapshot);
  await testPrivacy.reconcileCurrentLedger(restored);
  const result = await testPrivacy.validatePurposeState(restored, subject);

  expect(result.marketingPreferenceVersion).toBe(currentVersion);
  expect(result.marketingJobsRunnable).toBe(false);
  expect(result.crossTenantLeakCount).toBe(0);
});
```

Test phục hồi phải kiểm tra **actual privacy state, deletion/correction ledger, vendor/job grants và user/resource access**, không chỉ xem một field trong database. Trong thực tế, backup/ledger có thể nằm ở miền độc lập và cần cơ chế xác minh integrity/version.

### 27.6. Property-based: chỉ những fields/purpose/recipients được phê duyệt

```ts
property("data flow không mở rộng scope dù input thay đổi", {
  workload: generators.scopedTestWorkload(),
  asset: generators.testAsset(),
  requestedFields: generators.untrustedFieldList(),
  purpose: generators.untrustedPurposeId(),
  recipient: generators.untrustedRecipient()
}, async input => {
  const oracle = await independentFlowPolicyOracle.expected(input);
  const before = await testEffects.snapshotAll();
  const result = await testDataApi.invokeSandboxFlow(input);
  const after = await testEffects.snapshotAll();

  if (oracle.kind !== "PERMIT") {
    assert(result.kind !== "TRANSFERRED");
    assert(after.unauthorizedVendorCalls === before.unauthorizedVendorCalls);
    assert(after.unauthorizedExportFiles === before.unauthorizedExportFiles);
  } else {
    assert(await testEffects.fieldsSubsetOfApprovedProjection(input));
    assert(await testEffects.recipientsSubsetOfApprovedSet(input));
  }
});
```

**Oracle phải độc lập** với implementation cần kiểm thử. Không gọi chính `authorizePurposeFlow` để tính expected result, vì cả test và hệ thống có thể mắc cùng bug. Sinh test với unknown fields, null, wildcard, names giống nhau, stale policy/choice versions, encoded values và tenant reassignment.

### 27.7. Stateful model cho một flow purpose-bound

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> REVIEWED: purpose + data + recipient assessment
    REVIEWED --> APPROVED: authorized policy decision
    PROPOSED --> REJECTED: missing purpose / unjustified use
    APPROVED --> ACTIVE: scoped pipeline deployment
    ACTIVE --> PAUSED: preference/policy/recipient change
    ACTIVE --> EXPIRED: retention or grant expiry
    ACTIVE --> REVOKED: authorization withdrawn per contract
    PAUSED --> REVIEWED: new assessment required
    ACTIVE --> INCIDENT: unapproved recipient / leakage
    INCIDENT --> CONTAINED: stop transfer and preserve evidence
    CONTAINED --> REMEDIATING: deletion/revoke/recipient actions
    REMEDIATING --> CLOSED: verified scoped remediation
    EXPIRED --> CLOSED: lifecycle completed
    REVOKED --> CLOSED: downstream suppression verified
    REJECTED --> [*]
    CLOSED --> [*]
```

Sinh chuỗi `approve → add field → deploy`, `approve → new recipient → export`, `choice change → delayed job → retry`, `delete → backup restore → marketing send`, `registry timeout → bulk export`. Kỳ vọng: **không có state transition sang ACTIVE/TRANSFERRED khi thiếu review/quyền**, đồng thời các xử lý được phép không bị chặn vô hạn do automation lỗi.

### 27.8. Fault injection với purpose registry hoặc collector outage

```ts
test("purpose authority timeout không làm export raw data", async () => {
  const actor = await fixtures.analyticsWorkload("tenant-A");
  await testPolicy.stubPurposeRegistryUnavailable();
  const before = await testEffects.snapshotAll();

  const result = await testExport.requestScopedExport(actor, {
    purposeId: "marketing.audience_export",
    dataset: "customer-contact",
    recipient: "approved-recipient-fixture"
  });

  expect(result.kind).not.toBe("TRANSFERRED");
  expect(await testEffects.unauthorizedTransfersCreatedSince(before)).toBe(0);
  expect(await testPrivacy.hasSafeFailureEvidence(result.requestId)).toBe(true);
});
```

Một test giả registry timeout không tự chứng minh vendor/DB credentials bị giới hạn; cần thêm **IAM, egress, queue, storage permission tests** trong sandbox. Nếu audit sink cũng lỗi, hệ thống cần behavior theo audit-durability contract (durable buffer/hold cho critical actions); không ghi raw payload vào log fallback.

## 28. Incident runbook: phát hiện một data flow ngoài mục đích

Một incident có thể là **marketing job gửi data sai mục đích**, vendor nhận nhiều fields hơn thỏa thuận, data lake dùng lại data Restricted, AI pipeline training từ dataset chưa review hoặc một preference change không lan tới queue. Phản ứng cần **ngăn lan rộng, xác minh sự thật, bảo vệ evidence, xử lý recipients và sửa controls**, không chỉ xóa một file hay tắt dashboard.

### 28.1. Triệu chứng ban đầu

| Tín hiệu | Giả thuyết cần xác minh | Nguồn kiểm chứng |
| --- | --- | --- |
| Một consumer mới xuất hiện ở topic chứa PII | Shadow pipeline hoặc rollout chưa review | Topic ACL/consumer inventory, deploy/version audit |
| Vendor export bytes tăng bất thường | Bulk secondary use/exfiltration hoặc chiến dịch hợp lệ | Recipient grant, purpose version, export jobs, row counts |
| Data có xuất hiện trong log/APM | SDK/error handler ghi raw fields | Collector/agent traces, canary regression, config changes |
| Preference update không làm job dừng | Stale queue/cache hoặc logic consumer thiếu recheck | Preference ledger, worker decision, provider receipts |
| Dữ liệu đã xóa còn có trong reports | Derived data/backup restore chưa reconcile | Lineage, warehouse snapshots, restore logs |
| RAG trả nội dung tenant khác | Index/PEP tenant filter sai | Vector retrieval logs, trusted resource owners, output fixtures |
| Bên nhận mới hoặc region thay đổi | Processor contract/config drift | Recipient registry, network destinations, pipeline change logs |

### 28.2. Các bước phản ứng

1. **Nhận diện và phân loại:** flowId, asset, purposeId/version, actor/workload, source/recipient, subject/tenant scope, loại data và thời gian.
2. **Chặn luồng tiếp tục:** pause/export disable bằng cơ chế được duyệt, thu hồi scoped grants và stop consumers/queue jobs phù hợp; không xóa raw audit cần thiết.
3. **Bảo toàn bằng chứng tối thiểu:** decision logs, policy versions, ETL manifests, data catalog/lineage, actual egress receipts, recipient evidence; tránh copy PII/secret vào ticket.
4. **Định phạm vi:** những source/dataset/fields nào, bao nhiêu subjects/tenants, các downstream copies, data lifecycle và recipients ngoài tổ chức.
5. **Kiểm tra điều kiện xử lý:** phối hợp privacy/legal/data owner xác định hoạt động nào trái mục đích hoặc nghĩa vụ; không tự suy từ một cờ consent.
6. **Bảo vệ credential và destination:** nếu có khả năng chiếm quyền, revoke/rotate theo scope, khóa endpoint không được phê duyệt, kiểm tra IAM/CI/change history.
7. **Làm việc với recipient:** xác định họ đã nhận dữ liệu gì, chuyển tiếp đâu, retention/deletion/evidence và nghĩa vụ thông báo theo thỏa thuận/luật áp dụng.
8. **Remediation có plan:** sửa schema/projection, policy/PEP, preference propagation, vendor routing, lineage, deletion/correction hoặc training/model artifacts theo mức khả thi và nghĩa vụ.
9. **Xác minh postconditions:** không còn job cũ tạo output sai, API/export paths không bypass, hiện trạng copies/recipients được đối soát.
10. **Đánh giá nghĩa vụ thông báo và hậu kiểm:** phối hợp đơn vị có thẩm quyền; bổ sung tests/alert, ADR, owner và lịch review.

### 28.3. Không phải cứ “xóa mọi thứ” là đủ

Việc xóa nhanh một warehouse table có thể làm mất bằng chứng, vi phạm retention/hold hoặc phá dịch vụ hợp lệ. Ngược lại, chỉ chặn pipeline mà không xử lý **vendor copy/queued jobs/derived features** có thể tiếp tục rò. Cần tạo **plan theo mục đích và nơi lưu**, có audit/approver và hiệu lực rõ ràng.

### 28.4. Incident state machine

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGED: identify flow, purpose, affected scope
    TRIAGED --> CONTAINED: stop new unauthorized transfer
    TRIAGED --> FALSE_ALARM: verification disproves misuse
    CONTAINED --> SCOPED: lineage/recipient/copies established
    SCOPED --> REMEDIATION: approved privacy/security/legal plan
    REMEDIATION --> VERIFYING: completion evidence collected
    VERIFYING --> CLOSED: postconditions pass
    VERIFYING --> REMEDIATION: uncovered copy or unsafe retry
    FALSE_ALARM --> CLOSED: document rationale
    CLOSED --> [*]
```

Một vendor chưa trả lời không nên được gán “đã xóa” trong hệ thống. Cần status `PENDING_RECIPIENT_CONFIRMATION` hoặc `PARTIAL` khi kết quả chưa thể xác minh.

### 28.5. Tabletop và fault-injection

| Kịch bản mô phỏng | Điều phải còn đúng | Evidence |
| --- | --- | --- |
| CRM nhận full profiles thay vì contacts đã duyệt | Schema/export gate chặn trước transfer | No external call, safe audit |
| Purpose registry timeout | Sensitive flow không fail-open | Bounded retry/deny, no-effect |
| Subject thay preference sau khi job queued | Worker dùng state hợp lệ mới | Job decision, vendor receipts |
| Backup phục hồi trạng thái cũ | Reapply deletion/preferences | Restricted staging results |
| Vendor đổi endpoint/region | Recipient policy phát hiện và review | Destination diff, rollout denial |
| Feature pipeline thêm inferred sensitive score | Derived-data review yêu cầu | Lineage/risk assessment, test gate |
| Support analyst cố đọc data của tenant khác | ABAC/index controls chặn | Query result and audit |
| Event queue bị replay sau remediation | Idempotency/expiry không gửi thêm | Downstream output count |
| Collector ghi raw token trên error | Redaction tại nguồn + detection | Canary sink scan |
| Security reviewer chưa phê duyệt purpose mới | Pipeline vẫn disabled | Deploy policy decision |

### 28.6. Hạn chế ảnh hưởng trong lúc điều tra

Không tự dừng **lịch hẹn/hóa đơn/thông báo cần thiết** chỉ vì cùng một source table với marketing; phải **tách consumer/grant và action** để containment có phạm vi nhỏ. Một quyết định dừng nhiều dịch vụ có thể cần incident commander và owner theo tác động. Mục tiêu là bảo vệ dữ liệu **mà vẫn giữ các processing purposes hợp lệ** trong giới hạn an toàn.

## 29. Architecture Decision Record: kiểm soát data flow theo mục đích

> **Tên quyết định:** Áp purpose-aware data-flow governance từ nguồn đến recipient, dùng typed projections, versioned purpose registry, runtime policy và downstream lineage/retention.
>
> **Bối cảnh:** SaaS có transactional DB, Kafka/event bus, warehouse, CRM, analytics và AI workers. Mọi service dùng shared DB-read role, ETL tự nhân bản raw customer data; user choices lưu một boolean, vendor list không được quản trị và chỉ privacy notice là nơi mô tả mục đích.
>
> **Mục tiêu:** Mọi hoạt động xử lý có purpose được xác định và review với điều kiện áp dụng, dữ liệu tối thiểu, verified subject/tenant/workload, field/action/recipient constraints, lifecycle và evidence. Secondary use/exports không thể chỉ mượn quyền kỹ thuật của luồng trước.
>
> **Phương án A — Chỉ có policy document và review thủ công:** triển khai nhanh, dễ mô tả, nhưng không chặn shadow ETL, direct DB read, stale queue hoặc external export.
>
> **Phương án B — Một consent/choice service và cờ purpose trong API:** hỗ trợ choice state, nhưng không giải quyết những mục đích không dựa trên consent, field minimization, recipient identity, IAM/DB bypass, derived outputs và lineage.
>
> **Phương án C — Layered purpose-bound architecture:** purpose/recipient/asset registry có version và owner; source field allowlist; PEP/PDP/PIP/verified workload/tenant scope; data views, bounded egress; lineage qua ETL/ML/vendors; rights/preferences/delayed jobs; retention/deletion/DR reconciliation; audit/change gates và privacy/security tests.
>
> **Quyết định minh họa:** chọn C cho các dòng dữ liệu cá nhân có mức rủi ro đáng kể, triển khai từng luồng theo data asset. Bắt đầu bằng direct collection, core transaction, event/schema, warehouse export và vendors có ảnh hưởng lớn. Những workflow thấp rủi ro có thể được tối giản về triển khai nếu vẫn có purpose, owner, controls và evidence tương ứng.
>
> **Data boundaries:** Contact cho `booking.reminder` được cung cấp qua short-lived scoped grant và approved SMS provider; marketing/AI là purposes riêng, mặc định không có direct raw DB grant. Tenant/correlation/consent state lấy từ nguồn có thẩm quyền, không từ client headers. Export không tự chọn external destination.
>
> **Governance:** Privacy/legal/data owners xác nhận đánh giá áp dụng; software chỉ enforce quyết định đã được duyệt và giữ evidence/version. Khi đổi purpose, field, vendor, model, region hoặc retention phải mở review/change gate.
>
> **Controls:** Encryption, IAM, row/field-level projection, audit, recipient allowlists, data minimization, lineage tracking, derived-data review, privacy state recheck cho async workers, retention và recoverability.
>
> **Tradeoffs:** Tăng complexity registry/metadata và runtime decision latency, cần duy trì data lineage và correction/deletion workflows, có thể giảm linh hoạt analytics; bù lại giảm blast radius, hỗ trợ privacy review có chứng cứ và ngăn silent secondary use.
>
> **Reliability:** Khi purpose registry lỗi, sensitive export/secondary use bị hold/deny theo policy; các core flows có degraded mode chỉ khi được xác định an toàn. Critical audit có durability contract; không log raw data để debug outage.
>
> **Validation:** Data/flow inventory, PB-R01–PB-R26, PB-T01–PB-T60 chọn theo risk, field projection/tenant/recipient effective-permission tests, choice/revoke/queue tests, vendor/warehouse/AI outputs, deletion/backup restore, purpose change and incident tabletop.
>
> **Residual risks:** privileged control-plane bypass, shadow notebooks/ETL, vendor reuse khó kiểm chứng hoàn toàn, re-identification từ derived data, legacy data không có lineage, model unlearning limitations và legal/regulatory interpretation thay đổi.
>
> **Review triggers:** thêm data field/classification, analytics/AI use case, vendor/region, tenant sharing, retention/subject rights requirements, customer agreement, new export endpoint, privacy incident hoặc policy engine/provider changes.

### Vì sao không chọn “cấm mọi data reuse”?

Một số mục đích xử lý bổ sung có thể hợp lệ, cần thiết và có giá trị — ví dụ bảo mật, khả dụng, đối soát và nghĩa vụ lưu trữ. Mục tiêu là **đánh giá theo từng trường hợp rồi enforce, tối thiểu hóa và kiểm chứng**, không giả định mọi flow mới đều sai hoặc mọi flow cũ đều vĩnh viễn đúng.

## 30. Bài tập thực hành và checklist review data flow theo mục đích

### 30.1. Bối cảnh

`TravelConnect` là một SaaS giả lập phục vụ tenant A/B/C. Người dùng đặt vé, nhận thông báo chuyến đi và có thể chọn nhận email ưu đãi. Hệ thống gồm:

- `BookingUI`, `IdentityAPI`, `BookingAPI`, `PaymentAPI`.
- `PreferenceCenter`, `ContactService`, `NotificationWorker`.
- `EventBus`, `AnalyticsETL`, `Warehouse`, `FeatureStore`, `ModelTraining`.
- `CRMConnector`, nhà cung cấp email, advertising processor.
- `SearchIndex`, `SupportPortal`, `AuditService`, `BackupVault`, `RestoreWorker`.
- `DataCatalog`, `PurposeRegistry`, `PolicyService`, `RecipientRegistry`.

Những vấn đề đã biết:

1. Form booking yêu cầu ngày sinh và location history dù chưa có mục đích rõ.
2. API phát toàn `CustomerProfile` vào `booking.created`.
3. Analytics worker và NotificationWorker dùng chung database role đọc tất cả trường.
4. Event topic cho phép mọi internal service subscribe nếu biết tên topic.
5. Warehouse lưu clickstream/user IDs vô thời hạn, export CSV không có approval.
6. Data analyst tạo nhóm phân khúc từ lịch sử giao dịch và shared notebook.
7. ModelTraining đưa raw notes vào training set; artifact/model/logs không có lineage.
8. SearchIndex/vector index dùng chung, tenant filter lấy từ `X-Tenant-ID` của client.
9. CRM chỉ đọc boolean `consented`, không phân biệt purpose và version.
10. Job marketing queued hôm trước vẫn gửi sau khi user thay lựa chọn.
11. Email/advertising providers thay đổi vùng lưu mà không báo data governance.
12. Một endpoint export nhận arbitrary destination URL trong request.
13. Logs ghi `Authorization` và full URL có tracking/query data.
14. Privacy Center xóa record ở `BookingDB` nhưng cache, warehouse và backup không thay.
15. RestoreWorker khôi phục preference state cũ và khởi động campaign jobs đã dừng.
16. Fraud/marketing/transaction sử dụng chung trường `purpose=BUSINESS`.
17. CI job có quyền thêm consumer/field và tắt purpose policy.
18. Một số tenant có hợp đồng hạn chế việc sử dụng dữ liệu cho analytics/marketing ngoài scope đã duyệt.
19. Support có thể export data tenant B khi dùng account thuộc tenant A.
20. Không có bảng nối original data → derived scores → vendor recipients.

### 30.2. Nhiệm vụ A — Purpose specification

Chọn tối thiểu sáu mục đích: `booking.transaction`, `booking.reminder`, `security.fraud_detection`, `analytics.service_reliability`, `marketing.email` và `model.training`.

Với mỗi mục đích, nêu **purpose owner, mô tả cụ thể, loại dữ liệu tối thiểu, nguồn, operations, subjects/tenants, recipients, retention, những lựa chọn/quyền có thể áp dụng, yêu cầu review của bộ phận có thẩm quyền và phiên bản**. Không tự kết luận một cơ sở pháp lý phù hợp cho tất cả. Ghi rõ những mục đích **chưa được duyệt** phải để ở trạng thái disabled.

### 30.3. Nhiệm vụ B — Data Flow Diagram và inventory

Vẽ `user → UI → booking API → transactional DB → event bus → notification/analytics/AI/CRM → vendors`, cùng các nhánh `logs/traces, cache/index, backup/restore, privacy requests`. Trên **mỗi cạnh**, gắn:

1. Source asset, owner và field projection.
2. Purpose ID/version và processing operation.
3. Verified principal/workload và tenant/subject scope.
4. Recipient/destination, region/vendor và transfer boundary.
5. Classification, retention/hold, deletion/correction lifecycle.
6. PEP/control và evidence chứng minh dòng được phép.

Đánh dấu các cạnh **chưa có purpose hoặc chưa có recipient review** bằng trạng thái **BLOCKED/REVIEW_REQUIRED**, không tự coi đó là luồng chính thức được phê duyệt.

### 30.4. Nhiệm vụ C — Thiết kế permission và data minimization

Lập role/action/purpose matrix cho `booking-api`, `reminder-worker`, `fraud-service`, `analytics-etl`, `marketing-connector`, `model-trainer`, `support-viewer`, `privacy-request-worker` và `recovery-worker`.

Chứng minh:

- Reminder worker không thể dùng `SELECT *` trên full customer table.
- Một service có quyền gửi SMS không tự có quyền xuất advertising audience.
- Analytics worker không được đọc tài liệu Restricted ngoài scope đã review.
- Tenant A không thấy data, model result hoặc vector retrieval thuộc B.
- Export destination phải là recipient có verified ID/approved purpose; không lấy URL từ caller làm quyền.
- Người vận hành pipeline không tự sửa purpose policy rồi cấp bản thân quyền bulk read/decrypt/export.

Thiết kế **typed events, warehouse views, network/egress policies, recipient allowlist và audit** phù hợp; phân biệt điều gì cần kiểm tra trực tiếp với DB/IAM runtime.

### 30.5. Nhiệm vụ D — Rights/preferences và vòng đời

Giả sử user X thay lựa chọn marketing vào lúc job đã queued, sau đó yêu cầu correction số điện thoại và có một request xóa dữ liệu được đánh giá theo điều kiện áp dụng. Viết workflow:

- Xác minh identity/authority và phạm vi yêu cầu.
- Đọc current choice/processing state và purpose rule, không dùng boolean chung.
- Stop/suppress delayed marketing jobs nếu contract yêu cầu.
- Propagate correction/deletion tới cache, warehouse, feature store, recipient và các bản sao được inventory.
- Xử lý retention/hold/exceptions, backup và restore reconciliation.
- Phân biệt `PENDING_VENDOR`, `PARTIAL`, `COMPLETE`; gắn evidence, deadline và owner.
- Không ảnh hưởng các transactional/security purposes còn hợp lệ nếu không có yêu cầu/điều kiện tương ứng.

**Bài nâng cao:** một score mô hình đã được tính từ dữ liệu cũ và dùng trong quyết định ảnh hưởng người dùng. Mô tả **accuracy/correction/recomputation/review** và giới hạn của việc xóa record khỏi model đã train.

### 30.6. Nhiệm vụ E — Kiểm thử và evidence

Chọn ít nhất **15 negative/fault tests và năm positive tests** từ PB-T01–PB-T60. Bắt buộc có:

- Unknown field trong event, full-object broadcast, direct DB read.
- Client/workload mượn `purposeId` sai để export.
- Cross-tenant warehouse/aggregate/vector retrieval.
- Recipient ngoài allowlist hoặc region thay đổi.
- Consent/preference state mới, stale queued job, idempotency.
- Registry/PDP outage, approval/grant expiry, TOCTOU.
- Log/APM/trace chứa canary PII và core dump.
- Delete/correction/backup restore với current state reconciliation.
- Training dataset, derived score/feature và model provider được review.
- Positive booking/reminder/transaction/approved aggregate/export theo policy.

Với mỗi test ghi **test actor, data asset, purpose, requested fields, recipient, oracle độc lập, expected decision, actual side effects, logs/exports/sinks cần kiểm và coverage gaps**. Không đưa dữ liệu thật vào test ngoài khuôn khổ được cấp phép.

### 30.7. Nhiệm vụ F — ADR, runbook và adoption plan

So sánh ba phương án **policy document/manual review**, **một cờ consent/purpose chung trong API**, **layered purpose registry + typed projections + runtime PEP + lineage + lifecycle/DR**. Chọn kiến trúc cho dữ liệu Confidential/Restricted, cân nhắc **latency, delivery speed, privacy risk, operator burden, CI gates, observability và recovery**.

Viết **runbook** khi phát hiện CRM đã nhận danh sách ngoài mục đích: containment, evidence, impact/scope, recipients, data copies, decision theo legal/privacy owner, remediation, verification và hậu kiểm. Ghi rõ **điều không thể thu hồi về mặt kỹ thuật** và cách xử lý contract/incident.

### 30.8. Gợi ý tự đánh giá

Một câu trả lời đạt không chỉ đưa `purposeId` vào mọi message. Nó phải chứng minh:

- **Mục đích cụ thể và được đánh giá** trước khi luồng xử lý có hiệu lực.
- **Trusted authority** xác định subject/tenant/workload/purpose grant và recipient.
- **Field-level data minimization** ở nguồn, worker, query, analytics và export.
- **Mục đích không tự lan** sang ETL, model, CRM/vendor hoặc backup.
- **Rights/preference và lifecycle** được kiểm theo current state, có lineage và evidence.
- **Deny không tạo side effects**; Permit hợp lệ tiếp tục phục vụ nghiệp vụ.
- **Bảo vệ nhiều lớp**, có IAM/DB/egress policies thực, audit và incident procedures.

### 30.9. Checklist review trước triển khai

1. **Có danh mục data assets và owners không?** Gồm nguồn, fields, classification, tenant scope và bản sao?
2. **Mỗi flow có purpose ID/version đủ cụ thể không?** Không gom mọi thứ thành `BUSINESS` hoặc `INTERNAL`?
3. **Đã phân biệt purpose, processing basis, choice/consent và IAM permissions chưa?**
4. **Ai có thẩm quyền review cơ sở/điều kiện xử lý, notice và nghĩa vụ áp dụng?**
5. **Dữ liệu nào thật sự cần cho mỗi mục đích?** Có thể dùng projection/aggregate thay raw?
6. **Có thu dữ liệu “phòng khi sau này cần” không?** Nếu có, purpose nào biện minh?
7. **Collection UI có giải thích choice/notice theo context và không dark-pattern không?**
8. **Missing/unknown fields có được reject/omit thay vì lưu `extras` không?**
9. **Event/queue payload có tránh broadcast full user/customer records không?**
10. **Có policy riêng cho read, transform, train, send và export không?**
11. **Workload identity, tenant và owner có verified từ nguồn tin cậy không?**
12. **Client có thể tự gửi purpose ID hoặc tenant header để mở quyền không?**
13. **PEP/PDP có kiểm action, fields, recipient/destination và grant version không?**
14. **DB/IAM/warehouse permissions có ngăn bypass qua direct query không?**
15. **Có query/field/row-level scope cho tenant A/B/C, kể cả cache/index không?**
16. **Lineage có theo qua ETL, transform, join, aggregate, feature và model không?**
17. **Derived scores/embeddings được phân loại theo khả năng linkability không?**
18. **Có test re-identification, small groups, differencing và aggregate leakage khi rủi ro yêu cầu không?**
19. **Analytics có mục đích, fields, retention và viewer permissions cụ thể không?**
20. **Training/fine-tuning/RAG có purpose review và dataset manifests không?**
21. **Provider prompts, logs, embeddings, outputs và model artifacts có được quản trị không?**
22. **Có review secondary use/recipient mới trước rollout không?** Không chỉ review network/IAM?
23. **Các vendor/subprocessors được nhận diện đúng vai trò và điều kiện sử dụng không?**
24. **Destination/region/onward transfer được review và bị giới hạn kỹ thuật không?**
25. **Export có field projection, bound bytes/records, private output và TTL không?**
26. **Có audit truy vấn/export/consumers mới và policy changes với data minimization không?**
27. **Log/trace/metric/RUM/crash dump có thể là flow raw PII ngoài ý định không?**
28. **Có tách security audit khỏi operational logs theo quyền và retention không?**
29. **Key/transport/storage permissions có phù hợp classification không?** Encryption không thay purpose policy?
30. **Retention có theo mục đích và copies không?** Không mặc định giữ raw analytics vô hạn?
31. **Legal hold/retention exception có owner và audit không?**
32. **Data rights/subject requests có verified identity và không lộ dữ liệu người khác không?**
33. **Correction/deletion có propagation theo lineage và vendor acknowledgment không?**
34. **Chỉ đánh dấu COMPLETE khi có evidence đúng phạm vi không?** Không lấy “job sent” làm “data deleted”?
35. **Preference state có theo purpose/version/source/time và điều kiện xử lý không?**
36. **Async jobs có recheck current state/grant theo policy và chống replay không?**
37. **Một lựa chọn thay đổi có làm chặn nhầm transactional/security flows hợp lệ không?**
38. **Backup/restore có current deletion/preference reconciliation không?**
39. **Có tính đến dữ liệu đã vào model hoặc exported vendor không thể xóa đơn giản không?**
40. **Schema/consumer/destination/purpose changes có CI approval/contract tests không?**
41. **Có fail-secure khi purpose authority/recipient registry không đủ dữ liệu không?**
42. **Collector/permission outage không làm raw fallback hoặc gửi sang endpoint ngoài không?**
43. **Có no-side-effect tests sau DENY với queue/object/vendor/database không?**
44. **Có positive tests cho booking/reminder/required operations không?** Không coi deny-all là thành công?
45. **Có incident runbook cho flow ngoài mục đích, vendor exfil, shadow ETL và AI leakage không?**
46. **Có kiểm soát privileged admins và control-plane policy bypass không?**
47. **Có test effective runtime IAM/DB/egress, không chỉ mock `canAccess` không?**
48. **Có ADR ghi risk/tradeoffs/owner, review triggers và residual risks không?**
49. **Có review lại khi thêm tenant, SDK, vendor, model, jurisdiction hoặc asset category không?**
50. **Đã xác định rõ những điều không thể bảo đảm tuyệt đối và evidence cần bổ sung chưa?**

## Ghi nhớ

**Kiểm tra data flow theo mục đích** là xác minh **vì sao dữ liệu được xử lý ở mỗi chặng**, không chỉ kiểm tra người gửi có API key hay giao tiếp có mã hóa. Một purpose hợp lệ trong dịch vụ đặt lịch **không tự cho phép marketing, profiling, AI training hoặc chia sẻ với người nhận mới**; một cờ consent không thay cơ sở/điều kiện xử lý; một record đã xóa khỏi database không tự biến mất khỏi warehouse, features, vendor hoặc backup. Hãy thiết kế **purpose specification và versioned review, field-level minimization, verified actor/tenant, purpose-aware PEP/PDP, recipient allowlist, data lineage, retention/rights lifecycle, safe observability và DR reconciliation**. Kiểm thử **không có side effects khi Deny**, đồng thời chứng minh các dòng dữ liệu hợp lệ vẫn hoạt động. Khi mỗi cạnh dữ liệu có mục đích, phạm vi, người nhận, thời hạn và bằng chứng có thể kiểm chứng, **Privacy by Design** mới trở thành một quyết định kiến trúc thực tế trong **Secure Design Principles**.
