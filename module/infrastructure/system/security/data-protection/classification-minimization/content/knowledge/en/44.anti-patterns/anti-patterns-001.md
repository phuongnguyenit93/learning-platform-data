# Thu thập dữ liệu không mục đích

## 1. Anti-pattern: Thu thập dữ liệu không mục đích là gì?

**Thu thập dữ liệu không mục đích** (purpose-less collection, speculative collection) là anti-pattern xảy ra khi ứng dụng, tổ chức hoặc bên xử lý **lấy hoặc tạo dữ liệu về người dùng, khách hàng, nhân viên hay hoạt động nghiệp vụ mà không chứng minh được mục đích xử lý cụ thể, hiện hành, hợp lệ và đủ rõ để kiểm soát**. Những lời giải thích như “biết đâu sau này cần”, “dễ debug”, “cứ lưu cho đủ”, “SDK mặc định bật”, “data rất rẻ” không tự tạo mục đích được phê duyệt.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, người học thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ**; thực hành **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Bài thuộc chương **Anti-pattern**, tập trung vào một sai lầm ở điểm đầu vòng đời: **đã đưa dữ liệu thừa vào hệ thống thì việc kiểm soát các bản sao về sau khó hơn nhiều**.

Ví dụ: một ứng dụng giao hàng cần số điện thoại để liên hệ khi giao nhưng biểu mẫu bắt nhập **ngày sinh, nghề nghiệp, ảnh căn cước, thông tin người thân** dù quy trình đặt hàng thông thường không dùng. Hệ thống có thể mã hóa tốt và có phân quyền, nhưng câu hỏi nền tảng vẫn là: **vì sao cần thu thập từng thông tin ấy ngay từ đầu?**

**Không phải mọi lần thu thập dữ liệu nhạy cảm đều sai.** Một trường dữ liệu có thể được thu thập có căn cứ cho xác minh danh tính, giao dịch, phòng chống gian lận hay nghĩa vụ lưu trữ cụ thể. Anti-pattern nằm ở chỗ **không có purpose được xác định và kiểm chứng, không có nhu cầu tương xứng, không có giới hạn phạm vi hoặc tiếp tục sử dụng ngoài mục đích được phê duyệt**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **mục đích xử lý, căn cứ/điều kiện hợp pháp, tính cần thiết, sự tương xứng, consent/notice và retention**.
2. Nhận diện thu thập không mục đích ở **form, REST/GraphQL, mobile SDK, browser analytics, logs, queue, AI, BI, SaaS, CI/test**.
3. Xây **data collection-to-purpose map** với owner, category, field necessity, actor, recipient, retention anchor và evidence.
4. Từ chối lý do “collect now, decide later” bằng **decision gates** và các lựa chọn ít dữ liệu hơn.
5. Thiết kế **server-side allowlist, typed DTO, source-side projection, consent/authorization enforcement** thay vì tin client.
6. Giảm rủi ro **raw free-text, identifiers, inferred data, secret/credential và derived linkable features**.
7. Xử lý **legacy overcollection** mà không tự xóa tài liệu cần giữ theo nghĩa vụ hoặc legal hold.
8. Viết **policy minh họa, SQL trên metadata, Spring Boot code, pseudocode và test matrix** cho collection controls.
9. Đo **purpose coverage, excessive field attempts, unmapped-copy exposure, validation lag và remediation** mà không tạo data lake chứa raw PII.
10. Phân tích case study, bài tập, anti-pattern và checklist thực tế.

## 2. Mục đích, căn cứ xử lý và tính cần thiết là ba câu hỏi khác nhau

Một mục đích cụ thể không tự thay thế yêu cầu đánh giá **căn cứ xử lý hợp lệ**; có căn cứ xử lý không tự làm **mọi trường dữ liệu đều cần thiết**. Khung quản trị nên kiểm riêng các câu hỏi:

| Câu hỏi | Cần trả lời | Ví dụ |
| --- | --- | --- |
| **Purpose** | Dữ liệu dùng để hoàn thành nhiệm vụ xác định nào? | Liên hệ người nhận khi giao hàng |
| **Authority/lawful basis** | Có điều kiện pháp lý, hợp đồng, quyền hay phê duyệt phù hợp không? | Được xử lý contact cho dịch vụ giao hàng theo cơ sở áp dụng |
| **Necessity** | Không có field này, task có thất bại không; có lựa chọn ít dữ liệu hơn? | Phone cần cho cuộc gọi, nghề nghiệp không cần |
| **Proportionality** | Mức chi tiết, lượng, thời gian, audience có vượt nhu cầu? | Cần tỉnh/thành thay địa chỉ GPS liên tục |
| **Transparency** | Chủ thể có được thông tin đúng nội dung và điều kiện liên quan không? | Notice rõ về sử dụng contact và thời hạn |
| **Access/recipient** | Ai hoặc hệ thống nào được nhận field? | Carrier chỉ nhận contact/địa chỉ của shipment được giao |
| **Lifecycle** | Khi nào field không còn cần và sẽ được xử lý ra sao? | Sau completion/đối soát theo approved schedule |

### 2.1. Purpose phải cụ thể và có thể kiểm chứng

“Cải thiện trải nghiệm”, “tăng chất lượng AI”, “phân tích kinh doanh”, “an ninh” có thể là **nhóm mục tiêu cấp cao**, nhưng chưa đủ cho mọi field. Cần nối được tới **operation, feature, data class, decision/output và owner**. Ví dụ “đo thời gian tải trang để giảm lỗi checkout” không đòi full customer identity trong mọi metrics event.

### 2.2. Consent không phải nút miễn kiểm soát

Ngay cả khi một hình thức consent thích hợp và hợp lệ, vẫn phải xem **mục đích, phạm vi thu thập, lựa chọn, cách rút lại/giới hạn, retention và onward sharing**. Không coi “đã click đồng ý” là cho phép lưu bất cứ thứ gì hoặc sử dụng lại theo mọi mục đích.

### 2.3. Quy tắc thực tế phụ thuộc nơi áp dụng

Các yêu cầu pháp luật về xử lý dữ liệu cá nhân, privacy notice, consent, quyền chủ thể, dữ liệu đặc biệt, trẻ em, cross-border transfers và nghĩa vụ giữ hồ sơ **khác nhau theo quốc gia, ngành, hợp đồng và loại dữ liệu**. Bài trình bày nguyên tắc kỹ thuật/quản trị; không tự đặt một thời hạn hay căn cứ luật áp chung.

### 2.4. Purpose thay đổi phải được xem xét lại

Một email được thu để gửi receipt không tự được dùng để tạo audience quảng cáo hoặc đưa vào external AI training. Cần **new-purpose evaluation**, kiểm compatibility/authority, transparency, data minimization và recipients; nếu không đáp ứng, không dùng lại.

## 3. Vì sao tổ chức rơi vào anti-pattern này?

Thu thập “không có mục đích” thường do quy trình, incentive hoặc quyết định hệ thống chứ không chỉ do một lập trình viên.

| Nguyên nhân | Biểu hiện | Hệ quả |
| --- | --- | --- |
| **Future-proofing quá mức** | Form “để sẵn” thêm fields | Tăng data debt |
| **Copy schema 1:1** | DTO trả toàn bộ entity | Tiết lộ không cần thiết |
| **SDK defaults** | Analytics/crash tracker thu device/contact tự động | Dữ liệu sang processor mới |
| **Debug convenience** | Log full request/SQL bind/AI prompt | PII tồn tại lâu trong telemetry |
| **Data hoarding** | Raw lake “để sau này phân tích” | Purpose drift, cost, rights complexity |
| **Lack of owner** | Trường dữ liệu không ai chịu trách nhiệm | Không có căn cứ giữ hoặc xóa |
| **KPI số fields/events** | Team tối ưu coverage tracking | Thu dữ liệu chỉ để tăng tracking |
| **Legacy migration** | Giữ mọi trường cũ cho an toàn | Duy trì overcollection |
| **Third-party integrations** | Gửi full profile vì connector dễ cấu hình | Oversharing, onward copies |
| **Lack of lifecycle** | Không biết lúc nào hết nhu cầu | Excess retention |
| **Weak contract testing** | Extra fields vẫn được accept | Schema drift không bị phát hiện |
| **Undifferentiated permissions** | Admin/debug được thấy mọi raw payload | Blast radius lớn |

### 3.1. “Rẻ để lưu” không có nghĩa “rẻ để chịu trách nhiệm”

Mỗi trường thu thêm có thể sinh ra **DB copy, index, search, cache, log, CDC event, backup, test fixture, vendor file, vector chunk**. Chi phí bảo vệ, trả lời quyền chủ thể và xóa dữ liệu không giảm chỉ vì storage rẻ.

### 3.2. Không có mục đích không đồng nghĩa không có người sử dụng

Có thể rất nhiều analytics jobs đang dùng một field dù **không có approved purpose**. Usage statistics chỉ chứng minh **đã dùng**, không chứng minh **được phép và cần thiết**.

### 3.3. “Cứ thêm optional field” vẫn là thu thập

Một field optional có thể được thu từ client, browser SDK hoặc hidden tracking dù UI không bắt buộc. Phải kiểm **server ingestion, transport, provider default events và logs**, không chỉ form labels.

## 4. Chuỗi nhân quả: thu thập thừa dẫn đến nhiều bản sao

~~~mermaid
flowchart TD
    UI[Form, mobile SDK, API, event or AI tool] --> COLLECT{Purpose and necessity gate}
    COLLECT -->|Approved minimum| SOURCE[(Minimal source record)]
    COLLECT -->|Unknown/no purpose| REJECT[Omit, deny or review]
    SOURCE --> LOG[(Logs and traces)]
    SOURCE --> MSG[(Message bus and DLQ)]
    SOURCE --> SEARCH[(Cache/search/analytics)]
    SOURCE --> AI[(AI prompts and vector context)]
    SOURCE --> EXT[(SaaS and partner)]
    SOURCE --> BACKUP[(Backups and snapshots)]
    LOG --> COPY[Copy inventory and lifecycle controls]
    MSG --> COPY
    SEARCH --> COPY
    AI --> COPY
    EXT --> COPY
    BACKUP --> COPY
    COPY --> VERIFY[Purpose, access, retention and deletion verification]
~~~

Đường đi tốt **ngăn field không cần thiết ở đầu vào** trước khi dữ liệu được sao chép. Masking ở dashboard hay deleting một current row sau đó có thể giảm rủi ro, nhưng không đảo ngược việc raw data đã đến external processor.

### 4.1. First-party và third-party đều phải kiểm

Một field được thu từ chính người dùng có thể hợp lệ tại source nhưng **quá mức đối với downstream**. Chính sách cần quyết định **field necessity theo recipient/sink**, không chỉ “source có field nên mọi consumer được nhận”.

### 4.2. Bản sao tăng theo retries và observation

Một message lỗi được đẩy DLQ với full payload có thể tồn tại lâu hơn record ở source. Nếu log ghi full error request, một field mới có thể trở thành dữ liệu lưu trữ có tuổi lâu tại SIEM.

### 4.3. Không hứa xóa tuyệt đối

Khi remediation, có thể xác minh source/staging/search copies trong scope, nhưng backup, vendor downloads hoặc offline caches có hạn chế quan sát. Trạng thái kết luận phải **VERIFIED_IN_SCOPE, PRESERVED_AUTHORIZED, PENDING, UNKNOWN**, không nói “mọi byte đã bị xóa” nếu chưa có bằng chứng.

## 5. Phân loại dữ liệu liên quan: raw, inferred và derived

Một cuộc kiểm tra mục đích phải bao gồm **dữ liệu trực tiếp, dữ liệu suy ra và metadata có thể liên kết với cá nhân**, không chỉ họ tên/địa chỉ.

| Loại dữ liệu | Ví dụ | Nguy cơ nếu không có purpose |
| --- | --- | --- |
| Identity/contact | Full name, phone, email, address | Linkability/impersonation |
| Official documents | ID number, ID card image, passport | Identity misuse |
| Financial | Account/invoice/payment references | Fraud, sensitive commercial records |
| Health/special context | Clinical text, disability status | Harmful inference |
| Location | GPS, device location history | Continuous tracking |
| Behavior/usage | Clickstream, session replay, search history | Profiling vượt user task |
| Secrets | API key, password, refresh token | Credential compromise |
| Workplace/HR | Salary, performance, employee messages | Workplace privacy |
| Free text | Support chat, feedback, uploaded documents | Hidden identity/health/secrets |
| Device/online IDs | Advertising IDs, IP, fingerprint, cookie | Cross-context tracking |
| Derived features | Churn score, risk label, model embedding | Inference/reidentification |
| Pseudonymous | Hashed email, stable user token | Vẫn có thể liên kết |
| Operational | Route template/error code/latency bucket | Có thể đủ mà không cần identity |
| Unknown/unscannable | Encrypted archive, nested opaque fields | Không đủ chứng cứ “sạch” |

### 5.1. Category khác effective label

Một taxonomy nội bộ có thể dùng **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**. Category mô tả **loại dữ liệu**; label mô tả **mức bảo vệ trong ngữ cảnh**. Mức nhạy cảm ảnh hưởng controls, nhưng **không tự tạo mục đích** cho việc thu thập.

### 5.2. Hash và pseudonym không mặc định anonymous

Một hash email trong không gian giá trị thấp hoặc stable token được chia sẻ across systems có thể bị join/dictionary-attack. Nếu chỉ cần đếm sessions, dùng **aggregate/bucket hoặc short-lived purpose-scoped identifier** thay persistent cross-purpose ID khi phù hợp.

### 5.3. Không thu thập inferred sensitive data vì model có thể tạo

Nếu service chỉ cần gợi ý khóa học, việc tạo thêm **health condition, income inference hoặc personality score** từ clickstream có thể là một hoạt động xử lý mới cần đánh giá riêng. “Model tạo được” không nghĩa “được phép lưu và khai thác”.

## 6. Nhận diện purpose-less collection ở biểu mẫu và quy trình onboarding

Một biểu mẫu thường là nơi người dùng thấy hành vi thu thập rõ nhất, nhưng backend có thể âm thầm thu nhiều hơn.

### 6.1. Ví dụ form đăng ký học

| Field | Mục đích được nêu | Đánh giá |
| --- | --- | --- |
| Email hoặc username xác thực | Tạo account/đăng nhập | Có thể cần; chọn phương thức tối thiểu |
| Password qua auth provider | Xác thực | Không log plaintext, xử lý bởi auth subsystem |
| Course selection | Đăng ký khóa học | Cần cho entitlement |
| Full home address | Không dùng cho digital course | Nên bỏ nếu không có nghĩa vụ cụ thể |
| Birthdate đầy đủ | “Để cá nhân hóa” không có logic | Purpose/necessity review |
| Identity scan | “Để tiện sau này” | Không thu nếu chưa có workflow hợp lệ |
| Parent contact | Không phải mọi người học đều cần | Chỉ ở trường hợp đã được duyệt |
| Marketing checkbox | Kênh/mục đích riêng | Tách optional processing, không ép |
| Long free-text biography | Không phục vụ enrollment | Giảm hoặc loại |
| Device advertising ID | Analytics SDK mặc định | Đánh giá riêng, có thể loại |

### 6.2. Phân biệt required vì UX với required vì nghiệp vụ

Một trường marked required trong HTML không chứng minh có necessity. **Product/Data Owner** phải nêu feature hoặc nghĩa vụ, và hậu quả khi không có field; nếu không thì bỏ khỏi contract.

### 6.3. Progressive collection

Một số dữ liệu chỉ cần ở bước sau, ví dụ invoice address khi người dùng yêu cầu hóa đơn hoặc identity evidence khi thực sự vào workflow xác minh hợp lệ. Dùng **progressive, task-triggered collection** thay bắt tất cả lúc đăng ký.

### 6.4. Pre-populated values và hidden fields

Một form có thể tự điền current GPS, device ID hoặc metadata từ browser mà người dùng không rõ. Kiểm **network payload, cookies/SDK events, hidden form inputs, browser storage**, không chỉ phần nhãn nhìn thấy.

### 6.5. Notice và lựa chọn phải tương ứng

Nếu field phục vụ một mục đích riêng, cần trình bày rõ khi phù hợp, phân biệt optional/mandatory, ngăn deceptive bundling và cung cấp withdrawal/restriction controls theo obligations. Không dùng một checkbox chung để biện hộ cho mọi về sau.

## 7. API overposting, mass assignment và full-entity ingestion

Một endpoint nhận toàn bộ JSON object vì tiện mapping có thể lưu những fields client gửi mà không hề phục vụ nghiệp vụ. Điều này vừa là **purpose-less collection** vừa có thể dẫn tới **mass-assignment/security vulnerabilities**.

### 7.1. Không deserialize thẳng vào persistence entity

Ví dụ nguy cơ:

~~~java
// PHẢN VÍ DỤ: Không dùng trực tiếp trong production.
@PostMapping("/enrollments")
void register(@RequestBody StudentEntity entireEntity) {
    studentRepository.save(entireEntity);
}
~~~

Trong thiết kế này client có thể gửi **extra sensitive fields, trusted flags, identity metadata hoặc internal status**. Không nên dùng entity làm request schema, cũng không chỉ dựa client tự bỏ field.

### 7.2. Request contract theo task

Một request đăng ký khóa học có thể chỉ cần **courseRef và validated current actor identity**; tên/email đã có trong auth context không nhất thiết phải nhận lại từ client.

~~~java
record EnrollCourseRequest(String courseRef) {}

@PostMapping("/enrollments")
EnrollmentReceipt enroll(
        @AuthenticationPrincipal CurrentActor actor,
        @Valid @RequestBody EnrollCourseRequest request) {
    return enrollmentService.enroll(
        actor.tenantRef(), actor.safeUserRef(), request.courseRef());
}
~~~

Đây là **mẫu minh họa**: cần hiện thực authenticated actor, record authorization, validation, error sanitization và strict JSON parsing/unknown field rejection theo policy; không phải code production hoàn chỉnh.

### 7.3. Unknown properties phải có hành vi rõ

Nếu client gửi **birthdate**, **nationalId** hoặc **notes** vào request mà DTO không định nghĩa, parser có thể silently ignore nhưng reverse proxy hoặc debug logger vẫn đã nhận raw payload. Cần kết hợp **client/API contract, schema validation, pre-logging protection và telemetry-safe rejected-field count**.

### 7.4. Endpoint output cũng phải tối thiểu

Ingestion chỉ nhận tối thiểu nhưng response lại serialize toàn bộ StudentEntity tạo **unnecessary disclosure**. Dùng **task-specific response DTO, record-level authorization, field allowlist** và kiểm actual serialized bytes.

## 8. Tracking SDK, mobile permissions và browser analytics

Một analytics SDK có thể tự gửi **advertising ID, device fingerprint, IP, location, page title, input text hoặc session replay** đến vendor, ngoài các fields mà product owner nghĩ đã thu.

### 8.1. Inventory event và property thật

Đừng chỉ ghi “có analytics”. Với từng event cần biết:
- **event name/feature/purpose** và owner;
- **actual properties**, including SDK defaults/autocapture;
- **user/session identifiers** và khả năng cross-context linkage;
- **vendor tenant, subprocessors, storage location và retention**;
- **sampling, consent/authorization state**, nếu áp dụng;
- **on-device vs server-side processing** và fallback;
- **deletion/withdrawal propagation**.

### 8.2. Autocapture có thể thu quá nhiều

Session replay và input capture có thể thu **support chat, payment info, identity field hoặc private message**. Mask CSS trên màn hình không tự chứng minh SDK không đã capture DOM/input events. Dùng **explicit allowlist, sensitive-field exclusions at source, vendor settings verified và negative tests**.

### 8.3. Permissions phải gắn nhiệm vụ

Một ứng dụng học trực tuyến không nên mặc định xin **precise location, contacts, microphone hoặc camera** chỉ để xem khóa học. Nếu cần microphone cho một bài speaking exercise, xin đúng lúc và scope; không liên tục lưu audio ngoài task.

### 8.4. Phân tích sản phẩm ít dữ liệu hơn

Nếu mục tiêu đo chuyển đổi đăng ký, có thể cần **event category, funnel stage, aggregate count và anonymous/short-lived session state**, không cần gắn mọi click với full identity lâu dài. Độ chi tiết chọn theo measurement need đã duyệt.

## 9. Log mọi request “để tiện debug” là overcollection

Logs, traces, crash reports và APM thường là bản sao dữ liệu có **audience, retention và vendor access** khác hệ thống nghiệp vụ.

| Nguồn | Thu thập thừa | Thay thế phù hợp |
| --- | --- | --- |
| HTTP middleware | Full request body, auth header, query PII | Route template, method, status, latency |
| SQL tracing | Raw bind params, customer IDs | Query fingerprint/operation code |
| Error handler | Invalid submitted value, full entity | Field code, safe error category |
| Authentication log | Token/cookie/password | Auth outcome, issuer ref, safe event |
| Metrics labels | Email, phone, URL with secret | Bounded cardinality label allowlist |
| Distributed tracing | Baggage chứa full user profile | Opaque trace and span refs |
| AI tracing | Full prompt/tool context | Safe input category and policy outcome |
| Support diagnostics | HAR screenshot với live data | Synthetic reproduction/restricted evidence |

### 9.1. Redact ở sink có thể quá muộn

Nếu app gửi raw PII tới collector bên thứ ba trước khi redact, transfer đã xảy ra. Nếu mục tiêu là không gửi raw, phải **structured logging tại nguồn, safe projection và sink/egress checks**.

### 9.2. Security audit có purpose riêng

Có thể cần giữ **event of access/change** để điều tra nhưng không cần full plaintext của every operation. Audit metadata nên có **actor safe ref, action, resource ref, policy result, timestamp, scope**, không copy nguyên record.

### 9.3. Debug exception có thể có quyền hạn hẹp

Khi cần raw evidence cho một incident có thẩm quyền, dùng **restricted case-specific evidence store, case owner, expiry/hold, IAM, access audit**; không bật global full-body logging cho toàn bộ users.

## 10. Messaging và CDC: truyền full entity khi chỉ cần trạng thái

Một event như CourseEnrollmentStatusChanged có thể chỉ cần **enrollmentRef, status, occurredAt, sourceVersion**. Gửi toàn bộ StudentEntity (address, identity image, preferences) là anti-pattern dù broker có TLS/encryption.

### 10.1. Producer phải tối thiểu hóa

Consumer A không đọc phone không có nghĩa broker/consumers B/C không nhận. **Producer projection** và **schema registry allowlist** nên chặn fields không phục vụ event purpose trước transport.

### 10.2. Headers, keys và DLQ cũng chứa dữ liệu

Một event body clean nhưng message key là raw email, header có bearer token hoặc DLQ ghi rejected full payload vẫn tạo exposure. Cần scope kiểm **payload, key, header, retry, DLQ, connector spool, logs và stream state**.

### 10.3. CDC before/after images

CDC mặc định có thể chuyển **full row images**. Nếu chỉ cần thay đổi trạng thái, đánh giá **selective capture, outbox/minimal event, transformation ở approved source boundary**; không giả CDC raw luôn cần cho mọi consumer.

### 10.4. Retry không kéo dài mục đích

Requeue với timestamp mới không tự làm lawful purpose/retention clock được reset. Event/record metadata phải giữ **source lifecycle anchor, original event semantics và deletion ledger**.

## 11. Analytics và data lake “để đó sau này dùng”

Một raw data lake được coi là kho thu dữ liệu vô hạn vì “future ML” sẽ tích lũy purpose-less copies rất nhanh.

### 11.1. “Future analytics” cần bài toán rõ

Một đề xuất analytics nên xác định **business question, approved input categories, minimum granularity, intended output, audience, expected retention và error/benefit trade-off**. Ví dụ đo tỷ lệ hoàn thành khóa học chỉ cần cohort-level counts ở một số tình huống, không cần full support transcripts.

### 11.2. Raw/staging/gold không tự ít nhạy dần

Một “gold aggregate” có nhóm một người hoặc nhiều slices kết hợp vẫn có khả năng suy dữ liệu. Một “hashed identity” vẫn có joinability. Dùng **classification-aware transformations và re-identification review**, không dựa tên tầng data lake.

### 11.3. Phân biệt source retention với analytics retention

Một invoice được giữ hợp lệ trong billing archive không có nghĩa full copy của nó được phép giữ vô hạn trong analytics sandbox. Mỗi recipient, purpose, copy class có **retention và access** độc lập.

### 11.4. Data products theo hợp đồng

Thiết kế **approved purpose-specific datasets/views**; consumers yêu cầu field mới phải có justification, owner review và event/schema change. Cấm tự tạo general shared table chứa all customer attributes cho mọi team.

## 12. AI/RAG và prompt: “đưa cả hồ sơ để model thông minh hơn”

Một AI assistant chỉ cần trả lời trạng thái đơn hàng nhưng tool call trả **CustomerEntity** với phone, KYC info, payment history và support notes là kiểu **thu thập/truyền dữ liệu không mục đích** rất phổ biến.

### 12.1. Kiểm tra tại đầu vào model

Output redaction chỉ ảnh hưởng câu trả lời cuối; **model/provider đã nhận raw prompt, tool result hoặc retrieved chunk** trước đó. Để minimization hiệu quả, giảm dữ liệu ở **database query, tool schema, retrieval ACL và serialized messages trước provider egress**.

### 12.2. Task-scoped tool contract

Ví dụ tool ShipmentStatus chỉ nên trả:
- **shipmentSafeRef**,
- **deliveryStatusCode**,
- **approvedNextStep**,
- **asOfTime**.

Không trả full contact, address, complete invoice hay case history nếu câu trả lời không cần.

### 12.3. Vector embeddings và derived features

Vector không chứa plaintext dễ đọc nhưng có thể liên kết tới source document, tenant hoặc user, và metadata/chunks có thể chứa raw PII. Một regex không tìm email trong embeddings **không chứng minh chúng anonymous**. Đánh giá **source provenance, linkability, retention/deletion propagation**.

### 12.4. Third-party model settings

“Provider không dùng dữ liệu để huấn luyện” không tự có nghĩa **không có logs, caching, abuse monitoring, files, backup hoặc onward processors**. Kiểm **feature/tenant-specific terms, model routing, region, retention và security controls**. Không gửi raw production prompt vào personal AI tool để debug.

## 13. SaaS, đối tác và những bản xuất vượt mục đích

Một CRM, carrier, help desk, payment processor hoặc marketing platform thường có **rất nhiều cột tùy chọn**. Kết nối bằng một full-profile export để “đơn giản hóa tích hợp” có thể đưa dữ liệu nhạy tới recipient không cần hoặc không có quyền xử lý.

### 13.1. Recipient-specific contract

Với từng đối tác, mô tả **chức năng, actor/service identity, trường/record cần, input format, quyền, purpose, region/tenant, retention và deletion process**. Không dùng một CustomerDTO toàn bộ cho carrier, CRM và marketing.

| Recipient/task | Minimum candidate | Không tự cần |
| --- | --- | --- |
| Carrier giao hàng | Shipment ref, approved contact/address | KYC scan, health note, full payment history |
| Payment reconciliation | Payment/invoice ref, authorized amount/status | Support transcripts, precise GPS |
| Customer support case | Active case ref, relevant approved facts | All previous identity uploads |
| Transactional email | Approved recipient channel, template parameters | Full account entity |
| Product analytics | Event code, cohort/aggregate | Raw name, email, message body |
| Vendor incident support | Safe problem reproduction, scoped logs | Global production database dump |
| AI order-status tool | Current status and minimal context | Unrestricted customer profile |

### 13.2. Dữ liệu được phép xử lý ở nguồn chưa chắc được phép chia sẻ

Mục đích business có thể yêu cầu ứng dụng giữ một địa chỉ nhưng partner chỉ cần **shipment drop-off point** hoặc tokenized reference. Xem xét **onward disclosure, processor terms, subprocessor và region** riêng.

### 13.3. File import là bản sao có lifecycle

Một đối tác có thể tải **import.csv**, lưu failed rows, duplicate uploads, support attachment và backup. Mỗi copy cần owner và **retention/disposition**; HTTP 202 nhận file không phải bằng chứng bên kia đã xóa các bản sau này.

### 13.4. Không gửi dữ liệu cho vendor để họ tự lọc

Nói “vendor chỉ dùng những cột cần” không thay được **source-side projection**. Payload đã được chuyển; audit cần xác minh **actual egress fields**, không chỉ giao diện của SaaS sau import.

## 14. Thu thập free-text, screenshots và attachments không giới hạn

Free-text “Ghi chú khác” có vẻ vô hại nhưng người dùng, nhân viên hỗ trợ hoặc hệ thống khác có thể nhập **số ID, tình trạng sức khỏe, tài khoản ngân hàng, mã xác thực, thông tin người thứ ba và tài liệu mật**.

### 14.1. Một ô text thường chứa dữ liệu ngoài dự kiến

Một support ticket về việc không đăng nhập được có thể chứa OTP, password, full HTTP error body hoặc ảnh giấy tờ. Nếu task chỉ cần **mã lỗi, thời điểm và luồng thao tác**, không nên mặc định khuyến khích upload mọi thứ.

### 14.2. Thiết kế structured input trước

Cho người dùng chọn **issue category, order-safe ref, symptom code, timestamp bucket** thay vì bắt họ gửi toàn bộ screenshot. Nếu attachment thực sự cần, có **guided scope, supported format, redaction hints, restricted upload, content review, retention**.

### 14.3. Định dạng file và metadata

PDF, ảnh, HAR, ZIP, audio có thể chứa **text layers, EXIF/GPS, hidden sheets, embedded attachments, tokens và browser cookies**. Che một góc ảnh bằng hình chữ nhật hoặc làm mờ preview có thể chưa xóa underlying data. Kiểm **bản file thực** trong môi trường được phép.

### 14.4. Không lưu full conversation vì “AI quality”

Nếu mục đích đo tỉ lệ giải quyết case, có thể dùng **case outcome/feedback codes**, không cần nguyên full transcripts. Muốn xây evaluation/training corpus là **mục đích riêng**, cần owner, data selection/permission, minimization và retention.

### 14.5. Người thứ ba không tự trở thành chủ thể có thẩm quyền

Một khách hàng upload ảnh chứa ID của người thân không mặc nhiên cho phép công ty dùng dữ liệu người thứ ba cho analytics hoặc marketing. Cần **quy trình bảo vệ/giảm nhận nội dung ngoài scope**, không coi upload action là giấy phép chung.

## 15. Thu thập KYC/identity evidence “để phòng khi cần”

Hồ sơ định danh đặc biệt dễ bị thu quá mức vì cảm giác “có thêm giấy tờ thì xác minh tốt hơn”. Nhưng nhiều user journeys không đòi **bản scan giấy tờ, khuôn mặt, ảnh selfie, ID number và địa chỉ chi tiết** cùng lúc.

### 15.1. Tách xác minh khỏi lưu toàn bộ chứng cứ

Một dịch vụ có thể cần biết **verified status**, loại xác minh hoặc thời điểm hoàn thành mà không cần normal application sao chép full identity image. Nếu bản gốc thực sự cần lưu theo nghĩa vụ, có thể đặt ở **restricted evidence store** với scope và retention riêng.

### 15.2. Không tự suy luật chung

Các quy tắc xác minh danh tính khác nhau theo ngành, quốc gia, mức rủi ro và hồ sơ. Không mặc định “mọi account phải KYC” hoặc “mọi ID scan phải xóa sau N ngày” nếu không có phê duyệt pháp lý/records.

### 15.3. Derived ID status vẫn cần classification

Một boolean verified hay fraud flag có thể không tiết lộ hình ảnh, nhưng vẫn là **personal/decision-related data**. Phải có purpose, access và lifecycle; không xem nó PUBLIC chỉ vì ít bytes.

### 15.4. Bảo vệ khỏi việc reuse

ID scan thu cho identity proof không tự được dùng làm dataset training OCR, analytics facial recognition hoặc gửi support vendor. Mọi reuse cần **đánh giá riêng về purpose, authority, minimization, controls và transparency**.

## 16. Dữ liệu nhân viên và workplace monitoring

Thiết bị, chấm công, chat, badge access, productivity analytics và call recordings chứa dữ liệu cá nhân về nhân viên. “Công ty sở hữu thiết bị” không tự cho phép thu tất cả hành vi để dùng cho mọi mục đích.

### 16.1. Khác biệt giữa security telemetry và employee profiling

Security có thể cần **login outcome, device compliance status, admin action, anomaly code**; không nhất thiết cần **nguyên nội dung private messages, toàn bộ lịch sử clipboard, vị trí ngoài giờ**. Một công cụ DLP/EDR cần đánh giá **tập events thật sự thu và quyền analyst**.

### 16.2. Data minimization cho monitoring

- Chọn **signal cần phát hiện threat**.
- Giới hạn **time, retention và actor access**.
- Tránh tự thu personal content từ BYOD/private spaces khi không có authority.
- Dùng **metadata, aggregated counts hoặc alert codes** trước raw captures khi đủ.
- Chỉ thu nội dung có scope sâu hơn khi có **quy trình được phê duyệt**.

### 16.3. Không dùng consent của nhân viên làm mặc định cho mọi trường hợp

Quan hệ lao động và luật áp dụng có thể đặt điều kiện riêng cho consent/notice, surveillance và sensitive data. Cần **HR/Legal/Privacy review** đúng ngữ cảnh, không dựa blanket checkbox để kéo toàn bộ monitoring về một purpose chung.

## 17. Thu thập secrets và credentials ngoài nhu cầu

Một backend không nên lưu **password plaintext, OTP, session cookie, bearer token, private key** trong customer support table hoặc telemetry “để giúp debug”. Ngay cả khi nguồn gửi nhầm, hệ thống không nên coi chúng là accepted metadata.

### 17.1. Credentials thuộc subsystem chuyên trách

Sử dụng **authentication/secret management** phù hợp, minimal scopes, rotation/expiry và no secret value logging. Với các workflow khác, thường chỉ cần **auth result, issuer/class, safe key ref, policy decision**.

### 17.2. Error reports không giữ raw auth headers

Một reverse proxy hay crash handler thường có thể thu Authorization header, cookies hoặc signed URLs. Loại tại **source logging allowlist**, không chờ vendor SIEM redact sau khi bytes đã gửi.

### 17.3. Đã nhận nhầm secret cần xử lý như một exposure

Nếu người dùng paste valid API key vào support ticket, xóa hiển thị khỏi UI không tự làm key vô hiệu. Cần đánh giá **revoke/rotate, historic logs/exports, copies và incident response**, tùy severity và quyền.

### 17.4. Không đánh đồng masked secret với purpose hợp lệ

Một secret được che chỉ một phần vẫn không nên tồn tại trong analytics dataset nếu không có mục đích. **OMIT/REJECT** thường phù hợp hơn “mask rồi giữ”.

## 18. Dữ liệu production trong development, testing và CI

Việc copy database để tạo test fixtures có thể là collection/tranfer quá mức. “Test environment” không tự làm dữ liệu cá nhân trở nên vô hại hoặc được phép xử lý.

### 18.1. Synthetic-first

Tạo **dữ liệu giả** có constraint, distribution/edge cases cần thiết, foreign-key consistency và Unicode tests. Không cần real passport, live OTP, customer phone để kiểm form validation.

### 18.2. Static masking tại nguồn được phê duyệt

Khi thật sự cần production-like data, phải có **approved limited source, masking/pseudonymization before leaving trusted boundary, resolver vault controls, dataset expiry và copy inventory**. Copy raw database về laptop rồi mask sau **đã tạo raw copy**.

### 18.3. Những nơi thường bỏ sót

- CI runner working directories, test reports và build artifacts.
- Docker named volumes, local database snapshots và developer cloud sync.
- Git history/LFS, notebooks, screenshots, error logs.
- Temporary object buckets, cached CSV, ticket attachments.
- Preview environments và external feature-test services.

### 18.4. Không tin tên file

Một file tên sample_data.csv hoặc synthetic_students.json có thể vẫn chứa real user data nếu nguồn là production export. Kiểm **provenance và content**, không suy từ filename.

### 18.5. Test metrics có thể dùng synthetic fixtures

Đánh giá detector/contract cần **valid/invalid synthetic phone formats, secret-shaped strings vô hiệu, nested fields, sample PDFs có hidden text** và ground truth. Không phát minh test mà buộc QA upload dữ liệu thật.

## 19. Data collection-to-purpose registry: hợp đồng bắt buộc

Muốn chống anti-pattern, mỗi **collection path/field/category** cần metadata giúp trả lời **thu gì, vì sao, bởi ai, đến đâu và bao lâu**.

| Thuộc tính | Nội dung cần xác minh |
| --- | --- |
| **collection_id** | Safe canonical ref cho một data-collection obligation |
| **source/action** | Form, API route, SDK event, broker producer, file upload |
| **field/category** | Approved schema path và sensitivity/label |
| **data subject/context** | User, employee, customer, third party; tenant |
| **purpose_id** | Mục đích đủ cụ thể, owner-approved |
| **necessity_rationale** | Field cần cho task nào; alternatives evaluated |
| **legal/authority review** | Cơ sở xử lý/conditions/notice/consent nếu áp dụng |
| **actor/processor** | Ai có quyền nhận và xử lý, role/task |
| **recipient/sink** | DB, log, event, AI, SaaS, analytics, archive |
| **transform** | OMIT, token, aggregate, redact, approved raw |
| **retention/anchor** | Record class, business event, due semantics |
| **rights/holds** | Current restriction, correction, erasure, scoped hold |
| **version** | Source schema, policy, SDK/PEP build và time window |
| **evidence/owner** | Tests, observed output, approver, review deadline |

### 19.1. Một purpose có thể có nhiều fields, nhưng không vô hạn

Ví dụ purpose “gửi hóa đơn điện tử đã yêu cầu” có thể cần **billing recipient channel và invoice ref**, còn **birthdate/interest profile/precise location** phải có justification riêng nếu đề xuất.

### 19.2. Một field có thể có nhiều purposes

Customer email có thể phục vụ **account login, receipt delivery và marketing communication** nhưng ba purposes phải có **authority, usage constraints, retention và actor/recipient controls riêng**. Không gắn một cờ isEmailCollected=true rồi dùng ở mọi channel.

### 19.3. Purpose version và khi nào hết hiệu lực

Một feature retired hoặc business relationship ended có thể làm một purpose không còn đúng; registry cần **review trigger, validity interval, owner**, và migration/retention workflow không dùng một approval cũ vô hạn.

### 19.4. Contract nên do owner duyệt trước code

Nếu kỹ sư cần thêm field mới, proposal nên nêu **feature requirement, data category, minimum representation, recipients, fallback khi không có field**, rồi cập nhật API schema/policy/test cùng lúc. Không đợi data lake phát hiện overcollection sau khi deploy.

## 20. Decision framework: Collect, Derive, Aggregate, Defer, Omit hay Deny?

Trước khi thêm field, chọn hành động **ít xâm lấn dữ liệu nhất** nhưng vẫn đáp ứng nhiệm vụ được phép.

| Quyết định | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| **OMIT** | Task không cần field | Không lấy nghề nghiệp lúc đăng ký học |
| **DEFER** | Chỉ cần ở bước sau | Chỉ xin địa chỉ khi cần giao hàng |
| **AGGREGATE** | Chỉ cần số đo tổng hợp | Số lượt hoàn thành course theo nhóm đủ lớn |
| **GENERALIZE** | Không cần độ chính xác cao | City thay precise GPS |
| **TOKENIZE** | Cần liên kết nhưng không cần raw identity ở recipient | Purpose-scoped customer ref |
| **DERIVE_MINIMUM** | Chỉ cần fact/status từ raw source | Age eligibility flag thay birthdate đầy đủ |
| **COLLECT_MINIMUM** | Field thực sự cần | Email cho receipt đã yêu cầu |
| **RESTRICTED_PRESERVATION** | Nghĩa vụ hồ sơ cần raw evidence | Invoice case dưới hold hợp lệ |
| **REVIEW_UNKNOWN** | Thiếu purpose/owner/category/authority | Unknown file upload type |
| **DENY** | Mục đích không được phép/actor không có quyền | SDK gửi raw card data sang analytics |

### 20.1. “Derive minimum” không tự anonymous

Eligibility flag, health risk score hoặc age bracket có thể vẫn là personal/sensitive. Cần **classification, access, retention**, và kiểm quyết định có ảnh hưởng tới cá nhân không.

### 20.2. DEFER cần giới hạn thời điểm

Nếu một user journey không bao giờ đến bước cần ID scan thì không thu. Khi đến bước đó, xác định **current purpose, notice, authority, source/recipient** trước upload. Không tự pre-collect để giảm một click trong tương lai.

### 20.3. Không cố tối thiểu hóa đến mức phá nghĩa vụ

Một payment processor có thể cần dữ liệu cần thiết để xử lý payment; một record bị hold phải giữ theo scope. Đề xuất omit phải được kiểm **business correctness, legal obligations và user safety**, không chọn ít bytes nhất bằng mọi giá.

## 21. Kiến trúc chặn thu thập thừa tại các ranh giới

Thiết kế kiểm soát theo thứ tự **discover fields → decide purpose → enforce minimum → verify sink → monitor copies**.

~~~mermaid
flowchart LR
    SOURCES[Forms API SDK events AI uploads] --> CONTRACT[Typed schema and classified fields]
    PURPOSE[Approved purposes and necessary field set] --> PDP[Collection purpose decision]
    CONTRACT --> PDP
    PDP -->|Not needed| OMIT[Omit before collection or transport]
    PDP -->|Unknown| QUAR[Reject/restrict and review]
    PDP -->|Denied| DENY[Block with safe error]
    PDP -->|Approved minimum| PEP[Source-side allowlist and typed projection]
    PEP --> TARGET[(Approved store/recipient)]
    PEP --> EVID[Metadata-only observation and tests]
    TARGET --> COPIES[Copy lineage: logs bus AI SaaS backups]
    COPIES --> LIFE[Retention rights hold deletion]
    EVID --> METRIC[Purpose coverage excess attempts unknowns]
    LIFE --> METRIC
    METRIC --> OWNER[Owner review and remediation]
~~~

### 21.1. PDP và PEP khác nhau

**PDP** (Policy Decision Point) xác định một field/action **có purpose và thẩm quyền** hay không. **PEP** (Policy Enforcement Point) thực hiện ở **form, API validation, source query, event producer, SDK wrapper, logging gateway, AI tool projection**. Có rule nhưng PEP không chạy là failure.

### 21.2. Chặn từ sớm tốt hơn xóa sau

Bỏ field khỏi frontend form **chưa đủ** nếu backend vẫn chấp nhận extra JSON và SDK vẫn autocapture. Phải test **incoming API schema và outbound recipients**, không chỉ UI.

### 21.3. Fail-safe khi không tra được purpose

Không fallback “accept all then classify later” cho sensitive fields. Chọn **reject/defer/quarantine restricted** theo app availability và data class; giữ **safe error metadata**, không echo raw payload.

### 21.4. Dữ liệu phục vụ task hợp lệ vẫn cần bảo vệ

Có approved purpose không cho phép bỏ **authorization, encryption, masking, retention**. Purpose gate giải quyết câu hỏi **có nên lấy dữ liệu này**; controls khác giải quyết **xử lý, chia sẻ và lưu giữ như thế nào**.

## 22. Policy-as-code: chặn thu thập không có mục đích

YAML sau là **mô hình hợp đồng nội bộ minh họa**, không phải cú pháp của một bộ luật, framework Spring Boot, cloud DLP, consent-management platform hoặc SDK cụ thể. Khi triển khai, phải mapping sang **data catalog, PDP/PEP, API schema, event schema, logging middleware, vendor settings, rights ledger, tests và audit**.

~~~yaml
policy_id: prevent-purposeless-collection-v3
policy_version: 3
state: APPROVED_POLICY_EXAMPLE
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
topic: Thu thập dữ liệu không mục đích

trusted_authorities:
  purposes: approved-purpose-and-data-need-register
  categories: verified-data-classification-catalog
  actors: authenticated-users-and-workload-identities
  recipients: approved-processor-and-sink-register
  current_rights: restriction-correction-deletion-ledger
  retention: record-class-schedule-and-business-anchor
  holds: scoped-preservation-authority
  approvals: owner-privacy-security-review-ledger

defaults:
  unregistered_purpose: DENY_COLLECTION
  unowned_field: REVIEW_WITHOUT_RAW_STORAGE
  unknown_sensitive_category: RESTRICT_AND_REVIEW
  extra_json_fields: REJECT
  client_declared_public_label: NOT_TRUSTED
  unapproved_third_party_recipient: DENY_TRANSFER
  debug_logging_of_raw_content: DENY
  exact_business_necessity_required: true
  optional_field_is_automatically_allowed: false
  historical_collected_data_is_automatically_approved: false
  unknown_consumer_or_sdk_autocapture: DISABLE_UNTIL_REVIEW

decision_actions:
  - OMIT
  - DEFER
  - AGGREGATE
  - GENERALIZE
  - TOKENIZE_APPROVED
  - DERIVE_MINIMUM
  - COLLECT_MINIMUM
  - RESTRICTED_PRESERVATION
  - REVIEW_UNKNOWN
  - DENY

purposes:
  - purpose_id: enroll-current-course
    owner_ref: enrollment-product-owner
    task: create-current-course-entitlement
    recipient: enrollment-service
    allowed_field_classes:
      - course-safe-ref
      - authenticated-learner-safe-ref
      - approved-current-enrollment-status
    denied_field_classes:
      - identity-document-image
      - detailed-birthdate
      - marketing-interest-profile
      - user-free-text-biography
      - raw-access-token
    collection_time: ON_ENROLLMENT_ACTION
    retention_rule_ref: current-enrollment-record-schedule
    notice_ref: approved-enrollment-notice
    missing_business_need: OMIT

  - purpose_id: issue-requested-invoice
    owner_ref: finance-records-owner
    task: produce-invoice-for-current-transaction
    recipient: billing-service
    allowed_field_classes:
      - invoice-recipient-channel-when-required
      - invoice-safe-ref
      - required-transaction-metadata
    conditional_fields:
      - invoice-address-only-if-applicable-and-needed
    denied_field_classes:
      - user-health-notes
      - complete-support-chat
      - unrelated-location-history
    retention_rule_ref: approved-financial-record-schedule
    preserves_original_business_anchor: true

  - purpose_id: diagnose-checkout-latency
    owner_ref: platform-observability
    task: measure-route-latency-and-errors
    recipient: approved-observability-stack
    allowed_field_classes:
      - route-template
      - status-code
      - latency-bucket
      - safe-trace-ref
      - error-class
    denied_field_classes:
      - request-body
      - full-url-query-containing-pii
      - raw-sql-bind-values
      - auth-cookie-or-bearer-token
      - raw-customer-entity
    data_location: source-structured-logs-before-collector
    retention_rule_ref: approved-telemetry-schedule

  - purpose_id: order-status-ai-tool
    owner_ref: ai-support-owner
    task: answer-current-authorization-scoped-order-status
    recipient: approved-model-gateway-account
    allowed_field_classes:
      - order-safe-ref
      - order-status-code
      - approved-next-step
      - as-of-time
    denied_field_classes:
      - full-customer-profile
      - identity-documents
      - raw-contact-details
      - complete-payment-history
      - unrelated-support-history
    pre_provider_projection_required: true
    exact_provider_tenant_region_required: true
    tracing_raw_prompt: DENY

  - purpose_id: quality-assurance-rehearsal
    owner_ref: developer-platform-owner
    task: test-enrollment-and-billing-contracts
    recipient: isolated-approved-ci
    allowed_field_classes:
      - synthetic-user-fixture
      - synthetic-invoice-fixture
      - anonymized-test-aggregate-if-assessed
    real-production-dump: DENY
    live-credentials: DENY
    artifact-retention_rule_ref: approved-ci-artifact-schedule

sensitive_context:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - personal-contact-and-identity
    - government-identity-evidence
    - health-or-special-category-contextual
    - payment-and-financial
    - authentication-secrets
    - raw-free-text-or-attachments
    - location-and-device-identifiers
    - pseudonymous-linkable-identifiers
    - ai-inferred-sensitive-features
    - confidential-business-information
  effective_category_includes_inference_risk: true

collection_contract:
  require:
    - canonical-field-or-data-class
    - current-approved-purpose
    - necessity-rationale-and-data-owner
    - lawful-authority-condition-as-applicable
    - actor-and-record-authorization
    - exact-recipient-and-processing-location
    - minimal-field-representation
    - source-and-schema-version
    - retention-anchor-and-rule
    - copy-lineage-and-deletion-propagation-plan
    - tests-and-last-reviewed-at
  raw_content_in_audit_metrics: false

enforcement:
  forms:
    auto_collect_unknown_fields: false
    progressive_collection_for-later-tasks: true
  api:
    request-dto-allowlist: true
    unknown-property-rejection: true
    source-side-projection: true
    no-mass-assignment: true
  mobile_and_web_sdk:
    autocapture-default: DISABLED
    approved-event-and-property-allowlist: true
    session-replay-sensitive-input-capture: DENY
  logging:
    request-response-body-by-default: DENY
    secret-values-and-sql-binds: DENY
    safe-structured-event-codes: true
  messaging:
    minimal-event-schema: true
    full-entity-default: DENY
    headers-keys-and-dlq-reviewed: true
  ai:
    tool-dto-minimal: true
    prompt-trace-payload-raw: DENY
    unapproved-provider-fallback: DENY
  export:
    recipient-and-action-specific-fields: true
    raw-profile-bulk-export-without-purpose: DENY

purpose_changes:
  allowed_only_after:
    - owner-business-need-review
    - privacy-lawful-authority-assessment
    - recipient-and-location-check
    - new-retention-and-rights-assessment
    - updated-notice-and-choice-if-required
    - schema-and-test-review
  do-not-retroactively-authorize-old-collection: true

monitoring:
  fields-with-purpose-and-necessity-evidence: true
  attempted-unapproved-collection-count: true
  accepted-unmapped-sensitive-fields: true
  unknown-sensor-or-source-coverage: true
  raw-payload-observations-outside-approved-sinks: true
  excessive-data-retention-and-copy-residuals: true
  external-processor-disposition-lag: true
  authorized-user-journey-correctness: true

review_triggers:
  - new-field-schema-or-feature
  - changed-business-purpose-or-legal-rule
  - new-sdk-vendor-ai-provider-or-subprocessor
  - additional-analytics-event-property
  - sensitive-data-discovery-drift
  - new-free-text-or-file-upload-surface
  - leakage-incident-or-mass-assignment-bug
  - current-rights-or-retention-rule-change
  - unowned-copy-or-unknown-source
~~~

### 22.1. YAML không là control hoạt động

Một file ghi **unknown-property-rejection: true** không chứng minh Jackson parser, GraphQL, gRPC, CSV upload và background consumers đều reject fields không có purpose. Cần **runtime adapters, code-level enforcement, observable boundary tests và scoped evidence**.

### 22.2. Purpose registry phải có owner và hạn hiệu lực

Một purpose được phê duyệt khi feature chưa ra mắt không nên được dùng mãi sau khi feature retired. Mỗi contract có **validity, owner, review trigger, purpose-specific retention** và tracking khi quyền chủ thể thay đổi.

### 22.3. Chính sách không nên dừng business hợp lệ một cách mù quáng

Nếu thiếu thông tin để xử lý action, có thể **fail-safe/review** thay vì tự động thu mọi raw data hoặc xóa hàng loạt. Legitimate tasks có **approved minimum fields** vẫn phải hoạt động, có test chứng minh.

## 23. Java/Spring Boot: chặn full-entity collection bằng typed contract

Ví dụ sau minh họa pattern: **server nhận đúng fields cần cho một task**, lấy actor từ trusted authentication context, không deserialize toàn bộ persistence entity và không log request bodies. Đây không phải source code production-ready; các interfaces cần hiện thực và test.

~~~java
// Request chỉ gồm dữ liệu client thực sự phải chọn trong tác vụ.
public record EnrollCourseRequest(
    @jakarta.validation.constraints.NotBlank String courseRef
) {}

public record EnrollmentReceipt(
    String enrollmentSafeRef,
    String statusCode
) {}

@RestController
@RequestMapping("/api/enrollments")
final class EnrollmentController {

    private final EnrollmentService service;

    EnrollmentController(EnrollmentService service) {
        this.service = service;
    }

    @PostMapping
    EnrollmentReceipt enroll(
        @AuthenticationPrincipal CurrentActor actor,
        @Valid @RequestBody EnrollCourseRequest request
    ) {
        // Service xác thực current role, tenant, course entitlement,
        // accepted purpose, and current resource permissions.
        return service.enroll(
            actor.tenantSafeRef(),
            actor.userSafeRef(),
            request.courseRef()
        );
    }
}
~~~

### 23.1. Unknown-field handling cần cấu hình thực tế

Một typed DTO không tự ngăn **unknown JSON properties bị silent ignore, request raw body bị log, nested fields bị passthrough hoặc endpoint version khác nhận full entity**. Tại boundary phù hợp, kiểm **strict decoding/schema validation** và giảm logs ngay từ source.

### 23.2. Không đưa ID người dùng từ request vào trust source

Nếu một người dùng enroll cho chính mình, user/tenant ref nên đến từ **authenticated context và verified assignment**, không từ client field email, isAdmin, tenantId. Các trường cho acting-on-behalf cần **explicit authorization**.

### 23.3. Validation errors cũng phải an toàn

Khi JSON có nationalId ngoài contract, trả **safe field code/error class** mà không echo giá trị đã gửi. Nếu app bắt buộc phải nhận raw body để reject, **không persist và không chuyển sang APM/vendor logs**.

### 23.4. Test chức năng không bị phá

Một endpoint tối thiểu có thể vẫn đáp ứng user journey thông qua **server-owned profile/entitlement records**, tránh yêu cầu khách hàng gửi thêm PII. Test bao gồm **authorized enrollment success, cross-tenant rejection, unknown-field rejection và no raw logs**.

## 24. SQL: điều tra fields chưa có purpose bằng metadata

Để lập inventory và review, dùng **catalog metadata, approved purpose map và observed ingress schema**. Không tạo dashboard bằng cách SELECT toàn bộ email/phone/identity docs từ production.

### 24.1. Schema metadata giả định

- **field_inventory**: source_ref, field_safe_ref, data_category_code, classification_version, owner_ref, in_scope.
- **purpose_field_approval**: purpose_ref, field_safe_ref, approved_minimum, approval_version, valid_from/to.
- **collection_path_registry**: path_ref, source_ref, sink_ref, actor_profile, currently_active.
- **field_collection_observation**: path_ref, field_safe_ref, observed_at, policy_version, outcome_code; **không có raw values**.

### 24.2. Finding: fields trong source chưa có approved purpose

~~~sql
-- PostgreSQL-style SQL minh họa trên metadata đã được kiểm soát.
-- Cần pin as-of time, tenant/owner scope và version của approved map.
SELECT
    i.source_ref,
    i.field_safe_ref,
    i.data_category_code,
    i.owner_ref
FROM field_inventory AS i
LEFT JOIN purpose_field_approval AS p
  ON p.field_safe_ref = i.field_safe_ref
 AND p.approved_minimum = TRUE
 AND p.valid_from <= :trusted_as_of_utc
 AND (p.valid_to IS NULL OR p.valid_to > :trusted_as_of_utc)
WHERE i.in_scope = TRUE
  AND i.catalog_version = :catalog_version
  AND p.field_safe_ref IS NULL
ORDER BY i.source_ref, i.field_safe_ref;
~~~

Đây là **candidates** cho review; một field không có purpose mapping trong registry chưa chứng minh vi phạm nếu inventory chưa đồng bộ, nhưng phải là **UNKNOWN/UNJUSTIFIED_CANDIDATE** chứ không được mặc định “approved”.

### 24.3. Finding: đường thu dữ liệu đang hoạt động nhưng không có field allowlist

~~~sql
SELECT
    c.path_ref,
    c.source_ref,
    c.sink_ref,
    c.actor_profile
FROM collection_path_registry AS c
WHERE c.currently_active = TRUE
  AND c.scope_version = :scope_version
  AND NOT EXISTS (
      SELECT 1
      FROM collection_path_field_policy AS f
      WHERE f.path_ref = c.path_ref
        AND f.policy_version = :policy_version
        AND f.approved_minimum = TRUE
  );
~~~

Result có thể gồm endpoints thực sự không cần nhận fields, ví dụ health check; cần xác minh **declared no-input route** thay vì tự gắn lỗi. Query này không tự đo được vendor SDK autocapture ngoài inventory.

### 24.4. Chỉ số per-path từ safe event metadata

~~~sql
SELECT
    o.path_ref,
    o.outcome_code,
    COUNT(DISTINCT o.operation_safe_ref) AS unique_operations
FROM field_collection_observation AS o
WHERE o.observed_at >= :window_start_utc
  AND o.observed_at < :window_end_utc
  AND o.policy_version = :policy_version
GROUP BY o.path_ref, o.outcome_code;
~~~

Nếu mỗi operation có nhiều fields, count distinct operation không bằng field-attempt count. Cần chọn **metric unit** trước và tránh đếm retries/duplicate middleware hooks.

### 24.5. Không tự hard-delete từ metadata query

Một unmapped field có thể thuộc **legal hold, financial retention hoặc active business need chưa catalog**. Query giúp **triage/assign owner**, còn disposition phải qua **purpose/retention/rights/hold review và store-specific verification**.

## 25. Pseudocode: quyết định trước khi nhận field

Mã giả dùng **purpose authority, classification, actor/task authorization và recipient registry**. Nó minh họa **fail-safe collection** và phân biệt raw storage với safe metadata. Không nên đưa raw payload vào log để hậu kiểm.

~~~python
def decide_collection(field_ref, source_ref, task_ref, actor_ref,
                      recipient_ref, services):
    identity = services.identity.require_authenticated(actor_ref)
    task = services.tasks.current_approved_task(identity, task_ref)
    if task is None:
        return {"decision": "DENY", "reason": "no_approved_task"}

    category = services.catalog.current_verified_category(
        source_ref, field_ref
    )
    if category is None:
        return {"decision": "REVIEW_UNKNOWN", "reason": "unknown_category"}

    recipient = services.recipients.current_approved(recipient_ref)
    if recipient is None:
        return {"decision": "DENY", "reason": "unknown_recipient"}

    purpose = services.purpose_registry.current_field_purpose(
        task, field_ref, source_ref, recipient
    )
    if purpose is None:
        return {"decision": "OMIT", "reason": "unneeded_or_unapproved"}

    if not services.authz.can_process(
        identity=identity,
        task=task,
        category=category,
        purpose=purpose,
        recipient=recipient
    ):
        return {"decision": "DENY", "reason": "no_authority"}

    if not services.necessity.needs_field_for_task(
        purpose, field_ref, category
    ):
        return {"decision": "OMIT", "reason": "less_data_suffices"}

    current_rights = services.rights.current_for(
        identity, task, source_ref
    )
    if not services.rights.permits_collection(
        current_rights, purpose, category
    ):
        return {"decision": "RESTRICT", "reason": "rights_not_satisfied"}

    approved_representation = services.purpose_registry.minimum_shape(
        purpose, field_ref, category, recipient
    )

    if approved_representation == "DEFER":
        return {"decision": "DEFER", "reason": "not_needed_yet"}
    if approved_representation == "AGGREGATE":
        return {"decision": "AGGREGATE", "purpose_ref": purpose.safe_ref}
    if approved_representation == "TOKENIZE":
        return {"decision": "TOKENIZE_APPROVED",
                "purpose_ref": purpose.safe_ref}
    if approved_representation == "OMIT":
        return {"decision": "OMIT", "reason": "no_transfer"}
    if approved_representation == "RAW_MINIMUM":
        return {
            "decision": "COLLECT_MINIMUM",
            "approved_field_ref": field_ref,
            "purpose_ref": purpose.safe_ref,
            "policy_version": purpose.policy_version,
        }
    return {"decision": "REVIEW_UNKNOWN", "reason": "no_supported_shape"}
~~~

### 25.1. Purpose check không thay authorization

Một field có business purpose hợp lệ vẫn không được đọc từ **record/tenant sai**. Phải có **record-level authorization, exact action, purpose, recipient và current restrictions**.

### 25.2. Không tin client purpose flag

Không cho user gửi purposeId bất kỳ để mở rộng fields. Purpose phải được resolve từ **trusted operation, current feature, authorized actor and approved catalog**, không chỉ từ claim do client khai báo.

### 25.3. Chỉ là logic minh họa

Trong production cần **atomic policy/version checks, no raw fallback, transaction-bound validation, input normalization, rejecting unknown fields, rate limits và audit**. Nếu backend đọc trước full payload rồi mới xét purpose, một số exposure đã xảy ra; lựa chọn tối ưu là **không yêu cầu field từ đầu**, giảm transport và xử lý ở ingress.

## 26. Retention và xóa dữ liệu đã thu: purpose hết không đồng nghĩa auto-purge

Một field được thu hợp lệ hôm nay có thể không còn cần ngày mai; ngược lại một hồ sơ đã hết workflow phục vụ có thể thuộc **valid retention or scoped legal hold**.

### 26.1. Data lifecycle theo purpose

~~~mermaid
stateDiagram-v2
    [*] --> COLLECTION_PROPOSED
    COLLECTION_PROPOSED --> APPROVED_MINIMUM: need, authority and owner verified
    COLLECTION_PROPOSED --> REJECTED: no purpose or no need
    COLLECTION_PROPOSED --> REVIEW_UNKNOWN: missing evidence
    APPROVED_MINIMUM --> COLLECTED_FOR_PURPOSE
    COLLECTED_FOR_PURPOSE --> ACTIVE_APPROVED_USE
    ACTIVE_APPROVED_USE --> PURPOSE_ENDED
    PURPOSE_ENDED --> RESTRICTED_PRESERVATION: scoped valid hold/obligation
    PURPOSE_ENDED --> DISPOSITION_DUE: no overriding obligation
    RESTRICTED_PRESERVATION --> DISPOSITION_REVIEW: hold release/review
    DISPOSITION_REVIEW --> DISPOSITION_DUE: due after recheck
    DISPOSITION_DUE --> SOURCE_AND_COPY_PROCESSING
    SOURCE_AND_COPY_PROCESSING --> VERIFIED_IN_SCOPE
    SOURCE_AND_COPY_PROCESSING --> PENDING_OR_UNKNOWN: residual/unsupported
~~~

### 26.2. Phân biệt thời điểm

**created_at/updated_at, purpose end, contract termination, case closure, erasure request và data disposal due** không luôn giống nhau. Retention schedule phải có **business anchor, record class, policy version, holds/exception semantics**.

### 26.3. Không xóa vì “anti-pattern” khi có hold hợp lệ

Nếu một old support record chứa identity doc nhưng thuộc scoped legal hold, cần **restrict normal use, no onward sharing, preservation under authority**; xử lý khi hold được release và applicable retention cho phép. Không để marketing/AI sử dụng lại vì “dữ liệu vẫn còn”.

### 26.4. Bản sao thường vượt nguồn

Sau khi bỏ field khỏi form, các bản trước đó có thể còn ở **DB history, WAL/snapshots, Kafka/DLQ, search, AI prompts, CI test copies, vendor exports và browser cache**. Remediation cần copy inventory và evidence; không tuyên bố “xóa sạch” chỉ vì UI không hiển thị.

### 26.5. Data subject rights không chỉ là nút xóa

Access, correction, objection/restriction, consent withdrawal và erasure tùy luật/điều kiện có thể ảnh hưởng **purpose, recipient, retention và quyền**. Cần workflow có xác minh identity/authority và current ledger; không nhận untrusted deletion request rồi phá evidence hợp lệ.

## 27. Metrics: đo purpose discipline mà không tạo raw PII lake

Chỉ số tốt cần trả lời **bao nhiêu fields/flows đã có mục đích, bao nhiêu hành vi thu thừa được chặn, bao nhiêu nguồn chưa nhìn thấy và cải tiến business có thực sự hoạt động**.

### 27.1. Đơn vị đếm và population

Đặt **U = số unique in-scope collection obligations** (source field/category × action/recipient × actor/purpose context) trong inventory tại as-of window. **A = số obligations có purpose, necessity, authority, recipient và lifecycle được approved/verified current**; **F = số obligations xác nhận vẫn ingest dữ liệu ngoài purpose**; **P = số pending review**; **X = số unknown/unobserved**. Định nghĩa các state cuối không chồng nhau trong kỳ nếu dùng tỷ lệ phân hoạch.

### 27.2. Purpose-assured coverage

\[
\operatorname{PurposeAssuredCoverage}=\frac{A}{U}\times100\%.
\]

**U=0 → N/A**, không tự 100%. Coverage trên **known inventory** cần đi kèm **source discovery/instrumentation completeness**, nếu không SDK shadow paths có thể làm U thấp giả.

### 27.3. Confirmed overcollection share và uncertainty

\[
\operatorname{ConfirmedOvercollectionShare}=\frac{F}{U}\times100\%;
\qquad
\operatorname{UnverifiedShare}=\frac{P+X}{U}\times100\%.
\]

Một registered purpose không tự đủ để tính A: cần **necessity rationale, actual field transfer/recipient evidence, current policy**. Unknown không là clean hay confirmed leak.

### 27.4. Runtime overcollection attempt rate

Tách metric **blocked inappropriate field attempts / observed attempted-in-scope field exposures** và **accepted inappropriate fields / observed attempted exposures**. Cần stable event IDs, method/sampling coverage và không dùng số denied operations như bằng chứng mọi historical copies đã xử lý.

### 27.5. KPI hỗ trợ

| KPI | Ý nghĩa và cảnh báo |
| --- | --- |
| Approved purpose coverage | A/U, còn phụ thuộc completeness of U |
| Excess collection confirmed | F/U, phân loại severity |
| Pending+unknown | (P+X)/U, không trộn vào A |
| Unnecessary fields omitted | Số fields/paths removed with verified functionality |
| Data collected per approved task | Field classes/bytes/categories, stratified by workflow |
| Recipient mapping coverage | Known copies with approved recipient and purpose |
| Sensitive-in-log violations | Verified raw payloads in disallowed telemetry |
| Consent/rights drift | Current rights mismatches with actual collection |
| Retention due backlog | Copies due but not verified disposition |
| Purpose change latency | New processing proposal to authorized decision |
| Collection regression count | New SDK/schema/middleware fields observed |
| Decision-to-data lineage | Share of discovered copies linked to source/purpose |
| Data subject request correctness | Rights actions verified in scope |
| Functional user-journey success | Prevent “deny everything” from counting as success |
| Review age | Old unresolved UNKNOWN/pending or unowned sources |

### 27.6. Ví dụ tính với 400 obligations

Trong một kỳ: **U=400**, có **A=280** approved+verified; **F=45** confirmed purposeless; **P=35** đang chờ review; **X=40** unknown/không quan sát. Tổng 280+45+35+40=400. Khi đó **purpose-assured coverage 70%**, confirmed overcollection **11,25%**, pending+unknown **18,75%**. Không nói “chỉ 11,25% dữ liệu công ty thu sai” vì đơn vị là **known collection obligations**, không phải total records hoặc all data bytes.

### 27.7. Không đặt mục tiêu tuyệt đối “thu càng ít bytes càng tốt”

Có tasks cần đầy đủ thông tin để hoàn thành **authorized service, safety, accessibility, recordkeeping**. KPI phải đi cùng **business correctness, user safety, denied legitimate requests và legal preservation**; không để product team bỏ trường cần thiết chỉ để giảm count.

## 28. Verification: kiểm điểm thu thập và dữ liệu đến nơi nào

Để tuyên bố đã sửa anti-pattern, cần cả **kiểm đầu vào và actual downstream copies**.

### 28.1. Các lớp kiểm chứng

1. **Design contract:** mỗi field có approved necessity/purpose và owner.
2. **Ingress contract:** form/API/SDK chỉ thu fields đúng task, reject extras.
3. **Server processing:** business logic không lấy full entity và không tạo derived data ngoài purpose.
4. **Transport/egress:** events, logs, AI, vendor payload chỉ có permitted fields.
5. **Storage/copies:** DB, cache, search, DLQ, CI, backups có lifecycle.
6. **Rights/retention:** current subject state/holds và expiration được áp.
7. **Regression/rollback:** code/schema/replay/restore không hồi sinh overcollection.

### 28.2. Positive và negative assertions

**Positive:** user đăng ký khóa học thành công chỉ với required fields; hóa đơn hợp lệ được xuất đúng recipient; support case mở vẫn hoạt động. **Negative:** không có identity scan trong enrollment payload; không có raw token trong logs; AI tool không nhận full profile; tenant B không đọc tenant A; rollback không dùng lại old data subject permissions.

### 28.3. Không dùng screenshot làm bằng chứng đủ

Một UI không hiện birthdate không chứng minh backend, network request, SDK autocapture hoặc server logs không nhận birthdate. Test **raw serialized bytes in controlled synthetic fixtures, exact sink, permission matrix và error branches**.

### 28.4. Evidence states

| State | Có thể kết luận |
| --- | --- |
| DECLARED_PURPOSE | Có tài liệu mục đích, chưa thực thi |
| APPROVED_CONTRACT | Owner/Privacy/Records đã duyệt phạm vi |
| TESTED_INGRESS | Tests cho request/SDK path được chấp nhận |
| VERIFIED_EGRESS | Payload actual sink chỉ có approved fields trong test scope |
| VERIFIED_ACTIVE_USE | Current serving và quyền đúng |
| EXISTING_COPY_REVIEW | Legacy residuals chưa xử lý xong |
| DISPOSITION_VERIFIED_IN_SCOPE | Store copy được xử lý có readback phù hợp |
| RESTRICTED_PRESERVATION | Giữ hợp lệ theo obligation/hold |
| PENDING_EXTERNAL | Vendor nhận request, chưa đủ chứng cứ |
| UNKNOWN | Unobserved/unsupported/unowned |

### 28.5. Không tự claim hệ thống sạch khi sensor lỗi

Nếu scan connector 403, log retention policy chưa enforce hoặc vendor API không cho list exports, trạng thái là **UNKNOWN**, không 0 findings/100% coverage. Assign owner/priority.

## 29. Xử lý hệ thống đã overcollect: dừng nguồn, sau đó xử lý copies

Một hệ thống có 10 năm collected customer profile không thể sửa bằng cách chỉ đổi form. Cần **containment, discovery, reclassification, authority checks, minimization và disposal**.

### 29.1. Runbook xử lý

1. Xác minh **field/class, source, affected subjects/tenants, time window và exact recipients**.
2. Đánh giá **category/severity, access, legal/privacy duties và security incidents**.
3. **Stop new collection** tại form, API, SDK/event source hoặc AI/log gateway.
4. Đổi server DTO/schema/allowlist để không nhận thêm field.
5. Inventory **primary DB, history, search, Kafka/DLQ, logs/SIEM, backups, test/CI, provider exports, AI/vector**.
6. Xác định **legitimate active purposes, retention, scoped holds, rights** cho từng copy class.
7. Restrict serving/access/exports ở các sinks không có purpose.
8. Với copies không cần và được phép xử lý, tạo **exact-target disposition plan**, tránh wildcard.
9. Thực hiện **version/tenant/hold-aware cleanup**, readback theo store semantics.
10. Với vendors, theo dõi **request, ACK, attestation, independent verification nếu có, UNKNOWN residual**.
11. Kiểm **rollback/reindex/replay/restore** không hồi sinh cũ.
12. Test **business workflows đúng sau khi bỏ field**, tránh shadow workarounds.
13. Cập nhật registry, notice/consent/rights controls nếu cần.
14. Báo kết quả theo **scope/evidence**, không hứa global deletion khi backup/copies khó kiểm.

### 29.2. Không tự xóa nhầm nghĩa vụ hồ sơ

Một data field có thể đã được overcollected cho product feature nhưng được giữ theo một **nghĩa vụ hồ sơ khác đã được xác minh**. Cần Records/Legal xác định đúng provenance và authority; không dùng “purposeless” như nút delete all.

### 29.3. Không chuyển dữ liệu thừa sang archive để quên

Archive chỉ phù hợp nếu có **purpose/retention/hold và access** hợp lệ. Đổi tên table thành legacy_archive không tự biến collection sai thành lưu hợp pháp vô hạn.

### 29.4. No raw proof lake

Không copy raw rows vào dataset gọi là “overcollection audit evidence”. Dùng **safe asset refs, categories, counts, rule version, owner, impact and exact approved evidence scopes**, còn raw samples nếu thật cần đặt restricted với TTL/hold.

## 30. Governance: ai chịu trách nhiệm ngăn thu thập không mục đích?

| Vai trò | Trách nhiệm |
| --- | --- |
| Product/Business Owner | Diễn giải task, user needs, accepted fields, alternatives |
| Data Owner | Quyết định necessity và purpose theo record class |
| Data Steward | Inventory, classification, field-to-purpose mapping, lineage |
| Privacy/Legal/Records | Authority, transparency, rights, retention và holds |
| Security/IAM | Least privilege, secrets, egress and incident response |
| API/Backend Engineering | Typed DTOs, source projection, validation, no raw errors |
| Frontend/Mobile | Progressive forms, permissions, SDK autocapture config |
| Analytics/Data Engineering | Purpose-specific datasets, aggregation, retention |
| Observability/SRE | Source-side safe logs/traces/metrics và sensor health |
| AI Owner | Minimal tool context, retrieval ACL, provider routing |
| Vendor Management | Processor contracts, recipient and copy evidence |
| CI/Developer Platform | Synthetic test data, staging/runner artifact cleanup |
| QA/Assurance | Positive/negative tests, detection of unknowns |
| Metric Owner | Coverage formula, denominator, stable versions and reports |

### 30.1. Review trước khi merge feature

Một pull request thêm field nhạy nên có **purpose/necessity ticket, data-category label, downstream consumers, current authority and retention, tests**. Nếu không thể giải thích, default là **OMIT hoặc REVIEW**, không “merge rồi sửa policy sau”.

### 30.2. Change trigger

- New endpoint/form field, free-text input, file-upload feature.
- SDK/plugin update, session replay, analytics event property.
- New AI model/provider/tool, retrieval corpus or agent memory.
- New processor, SaaS integration, region, subprocessor.
- New schema/column, database migration, event producer change.
- Consent/purpose/retention/rights/hold rule updated.
- Data breach, misclassification, raw payload in logs.
- Legacy data import, M&A or archive decommission.

### 30.3. Ngoại lệ phải có expiry

Một temporary debugging collection exception phải có **exact scope, owner, purpose, access, retention, sign-off và cleanup**. Không tồn tại global “allow full payload logging” sau khi incident kết thúc.

### 30.4. Security cannot substitute business ownership

Security có thể chặn leak và tư vấn classification, nhưng **business owner** phải chứng minh field phục vụ task. Nếu không có owner, không tự chuyển trách nhiệm sang ETL engineer và giữ field mãi.

## 31. Lộ trình khắc phục theo giai đoạn

Không nên “xóa mọi field không map được” trong một đêm. Khắc phục purpose-less collection phải giảm exposure mà vẫn giữ **business utility, integrity, legitimate recordkeeping và quyền chủ thể**.

### 31.1. Giai đoạn A — Inventory và quyết định

1. Liệt kê **forms, APIs, SDK events, messages, logs, AI tools, imports, file uploads, vendors**.
2. Chuẩn hóa **field/category, actor, action, recipient, copies và source version**.
3. Đối chiếu từng field với **current approved purpose và necessity rationale**.
4. Phân loại **approved minimum, conditional/deferred, unnecessary, restricted preservation, pending, unknown**.
5. Xác định các **sensitive categories** dễ gây high-severity exposure.
6. Xây purpose registry có **owner, validity, authority/notice, retention, rights, audit**.
7. Báo missing owners/sensors như **UNKNOWN**, không loại khỏi scope.
8. Lập baseline **collection coverage, downstream copies và existing violation backlog**.

### 31.2. Giai đoạn B — Chặn nguồn phát sinh mới

1. Thay broad form thành **progressive task-specific inputs**.
2. Đổi request/response thành **typed DTOs**; reject unknown fields theo policy.
3. Tắt **SDK autocapture, session replay sensitive input capture, full-body log** chưa duyệt.
4. Chuyển Kafka/webhook từ full entity sang **minimal event schema**.
5. Thiết kế **source-side query projection** cho analytics và AI tools.
6. Gắn **tenant/record/action authorization** trước mọi processing.
7. Tách approved raw workflows khỏi general UI/log/analytics.
8. Viết tests cho **error paths và actual egress**, không chỉ happy path.

### 31.3. Giai đoạn C — Dọn hoặc bảo tồn có thẩm quyền

1. Inventory **legacy records và copies** trong DB, backups, logs, search, DLQ, AI, CI và SaaS.
2. Đánh giá **purpose end, record class retention, valid hold, rights requests**.
3. Restrict serving của copies ngoài purpose để ngăn tiếp tục sử dụng.
4. Tạo exact-target disposition plan khi được phép; không wildcard purge.
5. Kiểm store-specific **version/replica/backup** và external processor evidence.
6. Readback những bản đã xử lý, ghi **scope/observation method**.
7. Giữ các copy valid preservation trong restricted archive với owner/review.
8. Theo dõi **pending external, backup dependency, unknown/unscannable**.

### 31.4. Giai đoạn D — Continuous assurance

1. Policy/schema review khi **field, SDK, vendor, model tool, consent/purpose** đổi.
2. Detection tests bắt **unknown JSON properties, new log tags, message headers, AI tool fields**.
3. Đo baseline và trend theo **stable cohorts** khi scope thay đổi.
4. Đánh giá **false negatives/positive** của detector bằng synthetic fixtures.
5. Review **exception age, unknown backlog, unowned stores, post-expiry access**.
6. Test **rollback/restore/replay** không hồi sinh thu thập ngoài purpose.
7. Kiểm business outcomes sau khi bỏ fields, ngăn shadow uploads.
8. Báo governance định kỳ không tuyên bố 100% khi sensor/copy scope thiếu.

### 31.5. Prioritization thực tế

Một **live secret trong logs hoặc raw identity document gửi marketing SDK** có thể cần containment nhanh hơn 100 unused OPTIONAL metadata fields. Triage theo **category, actor/recipient, access, scope, persistence, number of affected subjects, criticality, current rights**, không chỉ số lượng column.

## 32. Case study: ứng dụng học trực tuyến thu dữ liệu “để cá nhân hóa”

### 32.1. Bối cảnh

Một nền tảng học trực tuyến dùng **Spring Boot, PostgreSQL, Redis, Kafka, S3-compatible object storage, data warehouse, observability SaaS và AI tutor**. Khi đăng ký, form yêu cầu email, course selection, full birthdate, home address, photo ID và “giới thiệu bản thân”. Product giải thích “có thể cần cho analytics và AI personalization” nhưng chưa có feature/use case sử dụng những fields nhạy ấy.

Bên dưới UI:
- REST API nhận thẳng **StudentEntity** và lưu mọi JSON property.
- Mobile SDK bật **autocapture + device identifier + session replay**.
- Gateway logs giữ full request query/body; APM vendor nhận raw payloads.
- Kafka StudentRegistered event gửi cả raw address/ID metadata.
- BI warehouse sao chép full profile hàng đêm.
- AI Tutor tool fetch profile để gợi ý course; model request có contact và birthdate.
- CI có một production-like dump dùng benchmark.
- Support tickets đôi khi chứa ảnh căn cước và OTP do người học gửi.
- Backup/DR đang lưu cả nhiều phiên bản schema cũ.

Một stakeholder muốn “giữ dữ liệu vì sau này xây AI matching”. Privacy/Data Owner yêu cầu xác định mục đích tối thiểu trước.

### 32.2. Bảng purpose mapping ban đầu

| Field/flow | Purpose được nêu | Assessment ban đầu |
| --- | --- | --- |
| Email hoặc account identifier | Đăng nhập/liên hệ theo chức năng | Có thể cần với auth design phù hợp |
| Course selection | Enrollment | Cần |
| Full birthdate | “AI cá nhân hóa” chung chung | UNKNOWN/UNJUSTIFIED, không mặc định thu |
| Home address | E-learning digital-only | Unnecessary cho current enrollment |
| Photo ID | “Để có sẵn” | Không thu trước legitimate ID task |
| Free-text biography | “Tương lai recommendation” | High hidden-PII risk, defer/limit |
| Device fingerprint | SDK default | Unapproved tracking/recipient review |
| Full HTTP body to SIEM | Debug | Source logging overcollection |
| Full StudentEntity on Kafka | Convenience | Event field over-sharing |
| Raw profile to AI provider | Improve replies | Tool input not minimal |
| Course progression summary | Hỗ trợ học tiếp | Có thể giữ trong authorized shape |
| Invoice details when requested | Billing | Conditional task-scoped fields |
| Support attachment | Resolve specific case | Review/limit, restricted lifecycle |
| CI production dump | Faster testing | Replace with synthetic fixtures |

### 32.3. Data flow trước/sau

~~~mermaid
flowchart TD
    USER[Student registration] --> FORM[Overbroad form]
    FORM --> ENTITY[(Full StudentEntity)]
    ENTITY --> SDK[Mobile tracking/autocapture]
    ENTITY --> LOG[(HTTP/APM raw logs)]
    ENTITY --> KAFKA[(StudentRegistered full payload)]
    ENTITY --> BI[(Warehouse raw profile)]
    ENTITY --> AI[(AI tutor full context)]
    ENTITY --> TEST[(CI production dump)]
    ENTITY --> BACKUP[(Backups)]

    NEW[Approved minimum registration] --> API[Typed enrollment API]
    API --> ENROLL[(Course + safe user ref)]
    API --> EVENT[Minimal event + status]
    API --> TELEMETRY[Safe route/status/latency]
    ENROLL --> TOOL[Task-scoped AI projection]
    TOOL --> MODEL[Approved model request]
    ENROLL --> SYN[Structured synthetic test datasets]
    BACKUP --> LIFECYCLE[Legacy copy review and retention]
    TEST --> LIFECYCLE
    LOG --> LIFECYCLE
    KAFKA --> LIFECYCLE
    BI --> LIFECYCLE
    AI --> LIFECYCLE
~~~

### 32.4. Tại sao “đã mã hóa dữ liệu” chưa giải quyết?

Encryption at rest bảo vệ bytes khỏi một số truy cập không được phép; các services, analytics vendor, logs, AI tools có thể **được cấp quyền decrypt/đọc**. Vấn đề vẫn là **collection và transfer không có purpose**, không chỉ protection level.

### 32.5. Solution design

1. Đổi registration thành **minimal account identifier + course selection**.
2. Dùng auth service không lưu plaintext password/OTP ở StudentEntity.
3. Với invoice/identity workflow đặc biệt, **progressive collection** khi task hợp lệ phát sinh.
4. Disable SDK autocapture và chỉ gửi approved event properties.
5. Bỏ full request/response logging; dùng **structured safe telemetry**.
6. Đổi Kafka event thành **studentSafeRef, courseSafeRef, enrollmentState, occurredAt**.
7. BI chỉ nhận **purpose-specific cohort/aggregate** và approved fields.
8. AI Tutor dùng **course progression projection**, không full student profile.
9. CI dùng **synthetic data**, kiểm existing raw artifacts/staging copies.
10. Support attachments nhận có kiểm và **restricted temporary review**.
11. Xây copy inventory, rights/hold/retention plan cho legacy history/backups/vendor.
12. Đo **purpose-assured coverage, excluded field count, unsafe sink violations, functional enrollment success**.

### 32.6. Khi business đề xuất personal recommendation thực sự

Team có thể lập proposal mới: **specific objective (ví dụ gợi ý khóa học theo tiến độ), minimum input set, evaluation metric, recipients, risk/authority, source version, retention và opt-out/restrictions khi áp dụng**. Có thể thử **on-device hoặc aggregate course progression**, không bắt đầu từ full birthdate/identity scan. Một mục tiêu mới không tự hợp pháp hóa những bản dữ liệu đã thu thừa trước đó.

## 33. Phân tích kết quả khắc phục và KPI trong case study

### 33.1. Ví dụ population minh họa

Trong phase kiểm kê có **400 unique data collection obligations** trong scope theo source field × action × recipient/purpose. Sau đánh giá:
- **280** có approved necessity, authority và current verified control.
- **45** xác nhận vẫn thu hoặc chuyển fields ngoài purpose.
- **35** đang chờ Data Owner/Privacy review.
- **40** chưa quan sát được hoặc thiếu owner/method.

Các tập được thiết kế **không chồng nhau ở cùng thời điểm**. Khi đó:
- **PurposeAssuredCoverage = 280/400 = 70%**.
- **ConfirmedOvercollectionShare = 45/400 = 11,25%**.
- **UnverifiedShare = (35+40)/400 = 18,75%**.

Điều này không có nghĩa “11,25% dữ liệu cá nhân toàn công ty được thu sai”: denominator là **known obligations**, chưa là toàn records/bytes hoặc unknown external estate.

### 33.2. Impact sau remediation

Giả định 20/45 confirmed collection paths đã được chặn tại nguồn và test lại; phần còn lại gồm old SDK versions, SaaS import và AI batch jobs. Nếu 20 paths **đã verified không tiếp tục thu sai**, chúng có thể được cập nhật current policy states nhưng **historical copies vẫn cần lifecycle follow-up**. Báo **before/after same-cohort**, không âm thầm trừ 20 khỏi denominator.

### 33.3. Functional acceptance

Sau khi bỏ address/birthdate, test:
- Enrollment và login vẫn thành công.
- Gửi thông báo khóa học qua approved contact.
- Course progress/entitlement vẫn chính xác.
- Billing workflow chỉ yêu cầu thông tin cần khi user thật sự có task.
- Support case hoạt động với minimum relevant data.
- AI Tutor vẫn trả lời theo course state được phép.
- Export/analytics vẫn đúng mục tiêu đo mà không có raw fields thừa.

Nếu nhiều khách hàng phải gửi ID qua chat để hoàn thành enrollment, design có thể đã thiếu một legitimate branch; cần **review purpose-specific step** thay vì bật full profile collection trở lại.

### 33.4. Evidence phải có phạm vi

Một báo cáo tốt: “Current enrollment API và Kafka producer đã được thay bằng minimal contracts, kiểm qua synthetic functional/negative tests và actual serialized outputs ở các phiên bản hiện tại. Mobile SDK cũ chưa rollout hết, external APM historical logs và một số backup copies đang chờ rà soát; không có cơ sở tuyên bố tất cả data đã xóa.” Tách **verified current control** và **historical disposition**.

### 33.5. Bài học về incentive

Nếu chỉ thưởng giảm storage bytes, team có thể compress full sensitive dump và báo thành công. Nếu chỉ thưởng giảm number of fields, team có thể bỏ dữ liệu hợp lệ phục vụ accessibility. Thước đo phù hợp phải kết hợp **purpose necessity, risk, visible gaps, legitimate task correctness và copy lifecycle**.

## 34. Ma trận kiểm thử âm/dương cho thu thập không mục đích

Ma trận dùng **synthetic fixtures, mock provider/tenant, event contracts và metadata**; không dùng real customer records hoặc valid secrets trong CI chỉ để chứng minh detector hoạt động. Các trường hợp về pháp lý là **policy workflow tests**, không phải khẳng định nghĩa vụ thống nhất mọi quốc gia.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T001 | Field có approved purpose, necessity, owner | Allowed minimum |
| T002 | Field không có purpose ID | OMIT/DENY/REVIEW theo policy |
| T003 | Field có purpose “có thể dùng tương lai” | Không tự approved |
| T004 | Consent checked nhưng recipient chưa duyệt | Transfer blocked/review |
| T005 | Valid purpose nhưng field không cần cho task | Omit |
| T006 | Owner không xác định | UNKNOWN, assign review |
| T007 | Record class UNKNOWN | Restricted review |
| T008 | Client tự khai PUBLIC cho nationalId | Ignore untrusted label |
| T009 | Purpose vừa hết hiệu lực | Revalidate/stop collection |
| T010 | Required field theo HTML nhưng backend không dùng | Necessity review |
| T011 | Optional field vẫn tự gửi từ browser | Backend contract catches |
| T012 | Future invoice address đòi ngay lúc sign-up | Defer to invoice task |
| T013 | Speaking exercise yêu cầu microphone on-demand | Task-scoped permission |
| T014 | General course viewer yêu cầu precise GPS | Reject unnecessary scope |
| T015 | User withdraws applicable consent | Current rights enforcement |
| T016 | Current restriction conflicts with old approval | Current ledger wins |
| T017 | Field dùng cho independent marketing purpose | Separate authority/notice |
| T018 | User gửi tenantId tùy ý | Trusted server tenant only |
| T019 | Student API body chứa isAdmin=true | Strict request allowlist |
| T020 | Persistence entity nhận toàn bộ JSON | Mass assignment regression |
| T021 | Request DTO strict nhưng proxy log raw body | Ingress/log failure |
| T022 | REST unknown field silently ignored and no persistence | Check logs/transport separately |
| T023 | Validation error echo submitted nationalId | FAIL |
| T024 | Server task DTO chỉ có courseRef | Positive minimal form |
| T025 | GET response trả raw StudentEntity | Unnecessary disclosure |
| T026 | GraphQL alias/nested field lộ profile | Field-level control |
| T027 | Unknown Protobuf field passthrough | Schema evolution review |
| T028 | Old mobile client gửi field đã retired | Ignore/reject without storing |
| T029 | Mobile SDK tự gửi advertising identifier | Disable/review |
| T030 | SDK update bật autocapture mặc định | Integration test detects drift |
| T031 | Session replay ghi input chứa ID | Prevent source capture |
| T032 | Browser hidden field có precise GPS | Negative test |
| T033 | Analytics cần funnel count nhưng gửi email | Aggregate/projection instead |
| T034 | Analytics event property là live token | Incident/secret handling |
| T035 | Metric label là customer phone | Fail telemetry contract |
| T036 | Log full SQL bind parameter | Fail source-side logging |
| T037 | APM redact sau khi raw tới vendor | Upstream exposure remains |
| T038 | Safe route/status/latency logs | Positive minimal telemetry |
| T039 | Trace baggage có auth cookie | Reject/sanitize |
| T040 | Error reporter full request JSON | No raw payload allowed |
| T041 | Kafka status event gửi CustomerEntity | Field over-sharing |
| T042 | Kafka key chứa full email | Key review |
| T043 | Kafka header chứa access token | Credential exposure |
| T044 | Minimal event có safe ref/status/version | Positive producer contract |
| T045 | DLQ lưu raw poison event vô hạn | Retention/owner review |
| T046 | Retry reset retention anchor | FAIL |
| T047 | CDC full before/after sent to every service | Recipient necessity review |
| T048 | Kafka tombstone nhưng search index còn | Downstream copy pending |
| T049 | Data lake raw copy “for possible ML” | Purpose review |
| T050 | Small aggregate group cho phép re-ID | Contextual risk assessment |
| T051 | Hash(email) coi là anonymous mặc định | Reidentification review |
| T052 | BI dashboard masked, export raw file | Egress FAIL |
| T053 | User profile full history gửi carrier | Recipient minimization FAIL |
| T054 | Carrier nhận đúng contact cho active delivery | Positive scoped flow |
| T055 | Invoice service chỉ nhận required billing facts | Positive |
| T056 | CRM vendor lưu import file sau process | Copy disposition follow-up |
| T057 | Vendor HTTP ACK delete | ACK not global verification |
| T058 | Unregistered subprocessor nhận dữ liệu | Block/incident review |
| T059 | Model tool trả full profile cho status answer | AI input overcollection |
| T060 | Model reply không có PII nhưng prompt raw | AI egress FAIL |
| T061 | AI tool trả minimal status summary | Positive |
| T062 | RAG retrieves unauthorized cross-tenant chunk | Authorization FAIL |
| T063 | Vector embedding linkable to customer | Derived classification |
| T064 | AI provider fallback sang region không approved | Block/review |
| T065 | Prompt trace lưu raw support conversation | Trace overcollection |
| T066 | Free-text biography không phục vụ enrollment | Omit/defer |
| T067 | Support user paste password | Restricted/revoke response |
| T068 | User uploads unrelated third-party ID | Protect/restrict/review |
| T069 | PDF black overlay còn text layer | Not effective redaction |
| T070 | Properly redacted synthetic PDF | Positive when byte-tested |
| T071 | Uploaded photo có GPS EXIF | Metadata minimization |
| T072 | KYC doc cho task chưa xảy ra | Do not pre-collect |
| T073 | Valid KYC task nhưng unrelated marketing use | Purpose separation |
| T074 | Valid hold retains restricted evidence | Preservation, not open use |
| T075 | Hold scope toàn user do một invoice | Overbroad scope FAIL |
| T076 | Employee surveillance ngoài approved work purpose | Privacy review |
| T077 | Security log chỉ có device compliance flag | Minimal positive control |
| T078 | BYOD private data scan không có authority | Deny/restrict |
| T079 | Production dump sang developer laptop | Test data exposure |
| T080 | Static mask sau khi raw copy đã đi | Source boundary failure |
| T081 | Synthetic fixture có valid schema và fake identities | Positive test |
| T082 | Git ignored file còn trên shared runner | Residual copy |
| T083 | Deleted Docker container còn named volume | Volume residual |
| T084 | CI artifact chứa support screenshot thật | Sensitive test data |
| T085 | Secret-shaped synthetic token vô hiệu | Safe benchmark |
| T086 | Live credential trong issue | Revoke/rotate assessment |
| T087 | Source field retired nhưng backups vẫn giữ | Lifecycle review |
| T088 | Soft-deleted row vẫn được analytics dùng | Current purpose/rights review |
| T089 | Retention anchor reset khi migration | FAIL |
| T090 | Approved archive có scoped owner and hold | Valid preservation |
| T091 | Provider connector không scan được encrypted ZIP | UNKNOWN |
| T092 | Inventory thiếu new SaaS SDK | Coverage gap |
| T093 | Event instrumentation disabled nhưng findings=0 | Not compliant proof |
| T094 | Duplicate middleware logs count as extra attempts | Dedup |
| T095 | Same field dùng cho 2 distinct purposes | Separate approval |
| T096 | Purpose approval không còn valid | Current review |
| T097 | Owner manually excludes hard-to-scan source | Governance denial |
| T098 | New schema field không có necessity review | CI contract failure |
| T099 | Authentication denied nhưng raw already logged | Leakage still occurred |
| T100 | Wrong tenant record được mask và trả | Authz violation independent of mask |

| T101 | Overcollection ticket đóng nhưng source SDK vẫn gửi | Source regression FAIL |
| T102 | Source fixed nhưng old SIEM log còn | Historical copies pending |
| T103 | Backup object current deleted, noncurrent present | Version-aware lifecycle |
| T104 | Rights delete arrives while cleanup job starts | Hold/rights fencing |
| T105 | Legal hold issued after disposition plan | Recheck before destructive action |
| T106 | Hold released but normal access vẫn bị disable | Re-evaluate relevant rights/retention |
| T107 | One telemetry source missing from inventory denominator | Coverage caveat |
| T108 | Reviewer marks all ambiguous fields approved | Need necessity evidence and validation |
| T109 | Purpose changed after deploy without policy version | Governance FAIL |
| T110 | Data collector tries fallback to raw on policy outage | Fail-safe/review |
| T111 | Disabled unneeded field breaks authorized invoice workflow | Functional FAIL; redesign task-specific step |
| T112 | Authorized minimal form works without birthdate | Positive business test |
| T113 | Subject request identity unverified | No unauthorized destructive action |
| T114 | Stored hashed ID across contexts can be joined | Reidentification risk |
| T115 | Monitoring dashboard stores raw match values | Evidence privacy FAIL |
| T116 | Scanning SaaS private content without authority | Scope/authorization FAIL |
| T117 | API rejects unknown field but echoes it in 422 response | Error egress FAIL |
| T118 | Data lake gold feature infers sensitive status | Derived purpose review |
| T119 | Purpose coverage 280/400 while unknown=40 | 70% only in known scope |
| T120 | 20 formerly bad paths retested but backups pending | Report fixed-current vs residuals separately |

### 34.1. Phân nhóm negative và positive tests

- **Purpose and necessity:** đề xuất có purpose rõ, field cần thiết, alternative reviewed, quyền xử lý hợp lệ.
- **Form/API:** typed DTO, unknown-property rejection, mass assignment, hidden fields, error-body handling.
- **Client/SDK:** autocapture, consent-state transitions, source-side redaction, mobile permissions.
- **Logs/events:** raw request headers/SQL values, Kafka keys/headers/DLQ, source projection.
- **AI/analytics:** prompt/tool context, corpus/embeddings, provider region, linkability, exports.
- **Rights/retention:** hold, deletion, withdrawal, copy propagation and restore.
- **Evidence/governance:** owner, coverage unknown, immutable event IDs, current policy versions.
- **Business utility:** chức năng hợp lệ không bị phá bởi chính sách tối thiểu hóa.

### 34.2. Fixtures tái lập

Tạo **hai tenants giả**, profile có email/phone giả, course enrollment, invoice hợp lệ, support notes có secret-shaped invalid token, Kafka event with extra field, HTML hidden input, fake ID document PDF with embedded text, API response error và mock vendor ACK. Không dùng valid production secrets hoặc personal records trong CI.

### 34.3. Test các nhánh lỗi, không chỉ happy path

Trường dữ liệu có thể đi qua **exception serializer, timeout retry, old mobile app version, webhook failure, GraphQL alternate resolver, message DLQ, AI fallback model, import rejected rows**. Với mỗi collection path, kiểm **allowed and disallowed fields at actual boundary**.

### 34.4. 120 tests không bằng 100% estate coverage

Cần nêu **schema/version, source/tenant/region, permissions, supported inspection methods, unscanned legacy copies và external processor limitations**. Không lấy pass của synthetic test set làm chứng minh mọi bản sao quá khứ đã được xử lý.

## 35. Threat modeling và bài học từ các anti-pattern liên quan

Một biểu mẫu thừa trường thường đi cùng nhiều sai lầm khác. Nên dùng **threat scenario → data flow → root cause → prevention → verification**, không chỉ giao QA thêm regex.

### 35.1. Mô hình bề mặt

| Bề mặt | Attacker/error condition | Kết quả |
| --- | --- | --- |
| Registration API | Extra JSON properties accepted | Overcollection/mass assignment |
| Browser analytics | SDK session replay raw inputs | Data copied to processor |
| HTTP logging | Debug enabled globally | Sensitive payload in SIEM |
| AI tool | Query returns full entity | Model/provider receives unrelated PII |
| Kafka events | Full entity payload, broad subscriptions | Multiple unnecessary recipients |
| Data warehouse | General raw history lake | Purpose drift/excess retention |
| CI testing | Production dump in runner | Developer/vendor access |
| SaaS integration | Full profile import by default | Onward transfer/copies |
| Backups/restore | Old permissions/data revived | Post-deletion processing |
| Identity service | Debug logs tokens | Credential compromise |

### 35.2. Phân biệt lỗi thiết kế và sự cố thực tế

Một unknown field trong schema có thể là **design review finding**, chưa chứng minh raw data đã bị chuyển. Ngược lại một log chứa valid token có thể là **security incident** dù chỉ một event. Mức độ ưu tiên dựa **actual evidence, category, exposure, duration, recipient, remediation scope**.

### 35.3. Safe controls theo threat source

- **Overcollection at form:** bỏ field, progressive task-triggered flow.
- **Overposting:** strict DTO/schema and server-side authorization.
- **Telemetry leakage:** safe structured events before collector.
- **SDK autocapture:** explicit property allowlist and vendor settings.
- **AI prompt overshare:** source-side tool projection and provider routing checks.
- **Data lake hoarding:** purpose-specific data products and scheduled disposition.
- **Third-party copies:** approved transfer contracts and residual-copy tracking.
- **Restore risk:** current rights/deletion/hold ledger before normal serving.

### 35.4. Không thay phân tích bằng một scanner

Scanner có thể phát hiện ID-like pattern, nhưng **không biết mục đích của một business field** nếu không có data owner/context. Vì vậy combination of **static schema tests, runtime collection observations, human purpose review, impact analysis** cần thiết.

## 36. Bài tập tình huống: thiết kế lại thu thập dữ liệu cho Learning Platform

### 36.1. Đề bài

Một ứng dụng học trực tuyến có các nhóm hệ thống:

- **A — Registration:** userId, email, birthdate, homeAddress, occupation, identityScan.
- **B — Enrollment:** courseRef, entitlement status, completion events.
- **C — Billing:** invoices, payment references, refunds.
- **D — Support:** chat, screenshots, free-text complaints.
- **E — Identity:** login outcomes, refresh tokens, MFA, password reset.
- **F — Analytics:** clickstream, session replay, device identifiers.
- **G — Messaging:** Kafka registrations, DLQ, CDC.
- **H — AI tutor:** prompts, profile tools, vector retrieval, evaluation data.
- **I — Dev/CI:** synthetic fixtures, one raw support screenshot, old DB dump.
- **J — External/DR:** email service, observability processor, CRM and backups.

Approved current goals gồm **đăng ký và tham gia khóa học, hiển thị tiến độ, xác thực, thanh toán khi yêu cầu và hỗ trợ case hiện hành**. Marketing personalization mới ở ý tưởng, chưa có defined feature, inputs hoặc authority. Hệ thống đã thu nhiều raw fields trong ba năm; có một invoice dispute dưới **scoped legal hold**. Một data subject có valid restriction/deletion request đã được xác minh, còn một SDK version cũ vẫn gửi advertising ID.

### 36.2. Các yêu cầu cho học viên

1. Định nghĩa thế nào là **purpose-less collection** trong bối cảnh này.
2. Phân biệt **purpose, authority, necessity, transparency và retention**.
3. Viết **business outcome** cho enrollment không cần extra identity fields.
4. Đánh giá các trường A: giữ, loại, hoãn hay review.
5. Xác định **progressive collection** khi billing/identity task thật sự phát sinh.
6. Thiết kế **typed registration request DTO** và safe response.
7. Chỉ ra rủi ro **accept StudentEntity** từ client.
8. Phác thảo **Kakfa minimal EnrollmentEvent schema**.
9. Kiểm headers/keys/DLQ không chứa raw contact.
10. Thiết kế **safe structured logging** cho 4xx/5xx.
11. Xác định event analytics tối thiểu cho conversion funnel.
12. Giải thích vì sao session replay default nguy hiểm.
13. Đánh giá **advertising ID/device fingerprint** theo purpose/processor.
14. Thiết kế AI Tutor tool chỉ lấy course progress/status được phép.
15. Kiểm RAG retrieval tenant ACL và data source classification.
16. Phân biệt **AI output masking** với **input minimization**.
17. Xác định xử lý với user-uploaded support screenshot có ID/OTP.
18. Thiết kế CI dataset bằng synthetic fixtures, không copy real dump.
19. Lập **field-to-purpose registry** cho 10 fields/surfaces.
20. Lập **copy graph** gồm primary, logs, search, vendor, AI, backup và dev.
21. Tách source field current use với **legacy copies** và archive retention.
22. Đánh giá hold chỉ cho invoice evidence, không toàn profile.
23. Xác định xử lý current valid restriction/deletion.
24. Viết SQL metadata-only tìm purpose-unmapped fields.
25. Viết policy YAML reject unknown JSON and autocapture.
26. Đề xuất **20 negative tests và 10 positive tests** từ phần 34.
27. Tính KPI cho U=400, A=280, F=45, P=35, X=40.
28. Thiết kế rollout để old SDK không tiếp tục thu sau feature fix.
29. Viết báo cáo phân biệt **current collection blocked, existing copies pending, valid preservation và unknowns**.
30. Nêu cách kiểm chức năng học/checkout/support không bị hỏng sau bỏ field.

### 36.3. Tiêu chí chấm

Một đáp án tốt phải giải thích **tại sao từng field cần hoặc không**, không chỉ dùng từ “PII nên xóa”. Cần có **actor/action/purpose/recipient, timing, legal/authority review, lifecycle and evidence**, cùng business correctness. Bài giải tránh khẳng định universal legal retention hoặc biến data minimization thành deny-all.

## 37. Đáp án định hướng và phân tích từ bài tập

### 37.1. Câu 1–5: định nghĩa và phân loại

Đăng ký học cần **authenticated identity hoặc login channel, course selection và entitlement state**; birthdate đầy đủ, home address, occupation, identityScan không tự cần cho mọi learner. Có thể phát sinh **conditional age eligibility or identity workflow** trong những trường hợp được phê duyệt, nhưng thu khi task có hiệu lực thay vì “để sẵn”. Việc có consent/notice không giải quyết riêng câu hỏi necessity.

### 37.2. Câu 6–10: API và event contract

Request DTO chỉ chứa **courseRef** hoặc minimum user-selected fields; user/tenant lấy từ trusted auth context. Response DTO trả **safeEnrollmentRef và status**, không StudentEntity. Kafka event chỉ mang **enrollmentSafeRef, courseSafeRef, statusCode, occurredAt, sourceVersion** khi đó là đủ cho consumers. Logs chứa **route template, status, safe error code**, không raw body, Authorization hay SQL binds.

### 37.3. Câu 11–16: Analytics và AI

Đo conversion funnel bằng **event stage/count, approved session/experiment ref** thay full clickstream keyed by real identity khi không cần. Session replay input/autocapture cần chặn trước collection/transfer. AI Tutor nhận **authorized course progress projection**, không full user profile; RAG phải ACL-filtered và source-derived chunks có retention/deletion lineage. Masking output không làm raw provider input biến mất.

### 37.4. Câu 17–20: Free text và dev/test

Support screenshot có thể chứa hidden PII/OTP; áp **restricted upload/triage và incident response khi live credential**. CI nên dùng synthetic fixtures; nếu legacy raw copy đã tồn tại, phải inventory/limit/dispose khi được phép. Registry nối **field → purpose → owner → recipient → retention → control/evidence**, không chỉ trường data_type.

### 37.5. Câu 21–25: Rights, holds và contracts

Một invoice legal hold giữ **case-related evidence** theo thẩm quyền hẹp, không toàn profile hay mở normal AI usage. Current restriction/deletion ledger phải được áp cho mọi active path, kể cả replay/import/restore. SQL/policy là **metadata contracts và runtime controls**, không thay decisions của Records/Legal. Unknown fields bị reject/quarantine, không tự được phép vì parser nhận.

### 37.6. Câu 26–27: kiểm thử và số học

Trong 400 known obligations có 280 approved/verified, 45 confirmed overcollection, 35 pending, 40 unknown:
- Purpose-assured = **280/400 = 70%**.
- Confirmed-overcollection = **45/400 = 11,25%**.
- Pending+unknown = **75/400 = 18,75%**.

Không tự báo “70% dữ liệu là hợp pháp”, vì đơn vị là **obligations đã inventory**; có thể còn shadow SDK/SaaS/data stores chưa biết.

### 37.7. Câu 28–30: rollout và báo cáo

Rollout gồm **SDK version gating, server-side reject/ignore without storing extra fields, mobile backwards compatibility, egress source validation, APM/CI copies review**, theo dõi legacy clients chưa update. Báo **fixed-current vs historic-copies**, provider attestation mức bằng chứng riêng và UNKNOWN khi sensor thiếu. User journeys enrollment, billing and support phải pass mà không bắt gửi data thừa hoặc chuyển người dùng sang chat/upload không an toàn.

### 37.8. Bài học tổng quát

Đáp án đúng không nhất thiết là loại bỏ mọi data đang có: **retained valid evidence, security telemetry tối thiểu và approved task-specific raw input** có thể cần. Mục đích và necessity được thiết kế cùng **legal constraints, user utility và copy lifecycle**.

## 38. Những hiểu lầm phổ biến về thu thập dữ liệu không mục đích

| Hiểu lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Data có thể dùng trong tương lai thì cứ lấy.” | Chưa có purpose/necessity | Define use case trước |
| “Storage rẻ nên không vấn đề.” | Security/rights/copies cost | Minimize at source |
| “Có privacy policy chung là đủ.” | Chưa map field-purpose | Scoped notice/authority |
| “User đồng ý một lần là cho mọi use.” | Purpose/limits/rights khác | Contextual review |
| “Có lawful basis là mọi field cần.” | Necessity riêng | Field-by-field test |
| “Một purpose chung ‘analytics’ đủ.” | Không rõ task/outputs | Specific analytic question |
| “Optional field không phải collection.” | Backend/SDK vẫn nhận | Ingress and egress checks |
| “Không hiển thị field nghĩa không thu.” | Hidden JSON/SDK | Network and server verification |
| “Có TLS/encryption tức được phép thu.” | Security khác purpose | Authority + minimization |
| “Mask rồi thì dữ liệu không cá nhân.” | Linkable/quasi-IDs | Reidentification assessment |
| “Hash(email) là anonymous.” | Dictionary/joinability | Scoped token/aggregate |
| “Model tạo được feature thì nên lưu.” | Derived purpose mới | Necessity and review |
| “Nên bắt birthdate để nâng experience.” | No concrete feature | Defer/omit |
| “Mọi khách hàng đều cần ID scan.” | Risk/industry/task khác | Conditional identity workflow |
| “Gửi cả profile cho carrier, họ tự bỏ.” | Oversharing đã xảy ra | Source projection |
| “Log full body giúp debug mọi lỗi.” | PII/secret copy | Structured safe events |
| “Collector redact là source đã an toàn.” | Raw đã đi tới collector | Redact at origin |
| “Error message có thể echo input.” | Sensitive content leak | Safe error codes |
| “Kafka TLS đủ để full entity đi rộng.” | Consumers nhận thừa | Minimal event schema |
| “DLQ chỉ chứa lỗi, khỏi governance.” | Raw payload có thể tồn tại lâu | Owner/retention/access |
| “BI raw lake là miễn purpose.” | Purpose drift | Data product contracts |
| “Aggregate luôn anonymous.” | Small group inference | Risk review |
| “SDK mặc định không thu gì đặc biệt.” | Autocapture/device IDs | Effective settings audit |
| “Session replay không phải personal data.” | Có thể capture inputs | Field/session exclusion |
| “Mobile permission xin một lần là dùng mãi.” | Context/time matters | Task-scoped permissions |
| “AI final response sạch là đủ.” | Prompt/tool/raw logs trước đó | Pre-provider minimization |
| “Embeddings chỉ là số nên vô hại.” | Source linkage/inference | Classify derivatives |
| “Không train model nghĩa không log.” | Provider processing khác training | Verify product terms |
| “Full transcript cần để đo satisfaction.” | Outcome codes có thể đủ | Minimal data design |
| “Support có thể giữ mọi attachment.” | Hidden third-party PII/secrets | Restricted triage |
| “Filename test.csv nghĩa synthetic.” | Có thể production export | Provenance check |
| “Mask trên developer laptop đủ.” | Raw copy đã đi | Source-side mask/synthetic |
| “Container bị xóa nghĩa volumes sạch.” | Named volumes còn | Copy inventory/readback |
| “Legal hold cho phép mọi downstream use.” | Preservation không là serving | Scoped restriction |
| “Thu không có purpose thì xóa ngay.” | Holds/retention/rights | Authorized disposition |
| “Delete current row là toàn bộ erase.” | Backup/log/vendor còn | Scope-level proof |
| “Không thấy findings là không có issue.” | Sensor blind spots | UNKNOWN and coverage |
| “100% mapped fields nghĩa everything allowed.” | Mapping có thể không kiểm necessity | Independent validation |
| “Quyền admin là đủ cho raw collect.” | Purpose/action/tenant riêng | Least privilege |
| “Một CRM entity dùng mọi API là tiện nhất.” | Full entity overshare | Task-specific DTO |
| “Tăng SLO bằng cách thu thêm field.” | Chưa chứng minh need | Test alternatives |
| “Một lần approval dùng cả đời feature.” | Scope/purpose drift | Validity and review |
| “Source data đã có thì mới dùng không là collect.” | Reuse/processing là decision riêng | New-purpose assessment |
| “Cứ archive để phòng tương lai.” | Retention debt | Justified archive only |
| “Field không có owner nên cứ giữ.” | Unowned risk | Restrict/assign/review |
| “Số fields ít nhất luôn tối ưu.” | Có thể phá authorized service | Utility + necessity tests |
| “KPI 70% nghĩa 70% data hợp pháp.” | Unit=known obligations | Define denominator |
| “Dữ liệu nhạy ở đúng CRM là violation.” | Có thể purpose hợp lệ | Risk/location/authority review |
| “Bỏ một field trong form sửa mọi copy.” | Logs/AI/CI/backups còn | Copy lineage remediation |

### 38.1. Chẩn đoán nhanh

Nếu người đề xuất không thể hoàn thành câu “**Chúng tôi cần field X tại bước Y để thực hiện nhiệm vụ Z cho actor/recipient R; lựa chọn ít dữ liệu hơn không đủ vì...; dữ liệu kết thúc purpose khi...**”, đề xuất cần **review**, không mặc nhiên collect. Nếu có legal/Records obligations đặc biệt, cần kết luận theo **actual record class and lawful context**.

## 39. Checklist review trước, trong và sau thu thập

### 39.1. Trước khi thêm field hoặc event

- [ ] Feature có **approved purpose cụ thể**, owner và expected outcome.
- [ ] Phân biệt purpose với lawful authority và necessity.
- [ ] Mỗi field có reason/alternative và minimal representation.
- [ ] Category/label dựa trusted classification, không client override.
- [ ] Có quyền và purpose phù hợp cho actor/task/tenant.
- [ ] Có approved notice/choice/consent workflow khi áp dụng.
- [ ] Tránh thu sớm field của task chưa phát sinh; ưu tiên DEFER.
- [ ] Dùng OMIT/AGGREGATE/GENERALIZE trước raw identifiers khi đủ.
- [ ] Recipient/processor/region/subprocessor đã được đánh giá.
- [ ] Field không cần cho downstream không đưa vào payload.
- [ ] Retention/business anchor và deletion/rights controls xác định rõ.
- [ ] Legal holds/required recordkeeping được xét theo scope.
- [ ] Purpose-change review được thiết kế, không tự reuse.
- [ ] Có owner và expiry/review cho exception.
- [ ] Có synthetic fixtures và functional/negative tests.

### 39.2. Trong lúc implement và deploy

- [ ] UI không có extra fields/hidden auto-capture ngoài purpose.
- [ ] Backend dùng **typed request/response DTO**, không mass-assign entity.
- [ ] Unknown fields bị reject/ignore không persist và không leak logs.
- [ ] Validation/error responses không echo raw sensitive values.
- [ ] Server identity/tenant/record/action authorization được kiểm.
- [ ] Query/service chỉ lấy required fields cho task.
- [ ] SDK autocapture/session replay/device IDs được kiểm cấu hình thực.
- [ ] Mobile permissions chỉ kích hoạt đúng action và quyền.
- [ ] Logging safe structured events trước collector; không full request.
- [ ] SQL bind/auth headers/cookies không vào logs/trace/metric labels.
- [ ] Kafka producer chỉ gửi minimal event; headers/key/DLQ được kiểm.
- [ ] Analytics datasets có audience, purpose và selected data categories.
- [ ] AI tool/retrieval chỉ trả minimum authorized context trước provider.
- [ ] External export/CRM/carrier có field allowlist theo recipient.
- [ ] Dev/CI dùng synthetic data; no production dump không được duyệt.
- [ ] CI test cả happy/error/retry/old-client/fallback paths.
- [ ] Policy/schema/build versions được ghi với evidence.
- [ ] Không đưa raw values vào metric hoặc debugging ticket.

### 39.3. Sau deploy và khi xử lý legacy data

- [ ] Chỉ số purpose coverage có **denominator và UNKNOWN** rõ ràng.
- [ ] Monitoring bao phủ forms, API, logs, SDK, AI, SaaS và queues.
- [ ] Shadow stores/unowned copies có owner và review.
- [ ] Scanner/connector loss of permission báo UNKNOWN, không báo 0 violations.
- [ ] Historical DB/search/analytics/CI/log copies được inventory.
- [ ] Old SDK versions hoặc stale event producers được theo dõi.
- [ ] Valid retention/hold documents có restricted preservation.
- [ ] Không dùng target created_at để reset retention anchor khi migration.
- [ ] Rights/deletion/correction/restriction propagate tới derived copies.
- [ ] Vendor ACK khác verified disposition; external residuals hiển thị.
- [ ] Backup/restore/reindex không hồi sinh quyền/dữ liệu bị revoked.
- [ ] Cleanup chạy exact scope/tenant/version với hold recheck.
- [ ] Staging/backup object versions có owner/schedule/readback.
- [ ] Legitimate user journeys vẫn hoạt động không cần shadow workaround.
- [ ] Open critical findings có severity/priority và remediation owner.
- [ ] Báo cáo tách current-source fixed, historical copies, held và unknown.
- [ ] Audit metadata và purpose register cũng có access/retention chính xác.

## 40. Tổng kết: mục đích phải dẫn dắt thiết kế thu thập dữ liệu

Anti-pattern **thu thập dữ liệu không mục đích** bắt đầu từ quyết định “cứ lấy và lưu trước” khi chưa chứng minh **nhiệm vụ nào cần từng field, ai được phép xử lý, nguồn/đích nào được nhận và dữ liệu còn cần tới khi nào**. Mặc dù các controls như mã hóa, masking, phân quyền và retention rất quan trọng, chúng **không tự hợp pháp hóa việc thu thập thừa**.

Cách ngăn chặn tốt là **định nghĩa purpose và necessity trước khi thiết kế API/form/event**, dùng **progressive collection, allowlist theo task, source-side projection, aggregation/tokenization khi phù hợp, strict validation và minimal observability**. Các luồng dễ bị bỏ sót nhất là **SDK autocapture, error logs, Kafka headers/DLQ, AI tool input/prompt traces, unrestricted file uploads, CI data và SaaS integrations**.

Với hệ thống đã tích lũy dữ liệu thừa, cần **ngừng nguồn phát sinh mới, lập source-to-copy graph, xác minh retention/legal holds/rights, hạn chế sử dụng ngoài purpose, và xử lý copies theo phạm vi có bằng chứng**. Không xóa bất chấp nghĩa vụ hồ sơ, nhưng cũng không tiếp tục lưu vô thời hạn chỉ vì chưa ai nhận ownership. KPI phải hiện **approved/verified, confirmed violations, pending và UNKNOWN**, đồng thời kiểm tra các tác vụ nghiệp vụ hợp lệ không bị gián đoạn.

**Ghi nhớ:** **Không thu thập một trường dữ liệu chỉ vì hệ thống có thể thu hoặc vì “biết đâu sau này cần”.** Hãy hỏi **mục đích cụ thể, tính cần thiết, thẩm quyền, người nhận, biểu diễn tối thiểu và thời điểm kết thúc nhu cầu**, rồi **chặn field thừa ngay ở nguồn**, kiểm cả những đường dữ liệu âm thầm và xử lý các bản sao cũ theo **retention, quyền chủ thể, legal holds và bằng chứng xác minh trong phạm vi thực tế**.

