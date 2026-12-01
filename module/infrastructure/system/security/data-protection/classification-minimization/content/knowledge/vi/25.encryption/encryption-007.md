# Tokenization: thay thế dữ liệu nhạy cảm bằng token có kiểm soát

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **tokenization** trong bảo vệ dữ liệu và phân biệt với **encryption, hashing, masking, pseudonymization, redaction, format-preserving encryption (FPE)** và access token dùng xác thực.
2. Chọn thiết kế **vault-backed random token, stable token, domain-scoped token, short-lived token** dựa trên mục đích thực tế.
3. Thiết kế đường đi **thu dữ liệu tối thiểu → tokenization → mapping bảo vệ → dùng token → detokenization có quyền → revoke/reissue/delete**.
4. Xác định **trusted sources, tenant/purpose/record/field scope**, cách ngăn guessing, collision, enumeration và linkage.
5. Kết hợp vault với **encryption at rest/in transit, KMS/HSM, key rotation, IAM, audit, backup/restore**, chống SPOF và leakage.
6. Thiết kế API, SQL và Java/Spring Boot cho tokenization, đồng thời giữ data minimization ở mọi boundary.
7. Kiểm thử khả năng lộ raw qua **response, logs, queue, ETL, export, analytics, AI, file, backup, test data và third parties**.
8. Giải thích vì sao tokenization không tự bảo đảm ẩn danh, không cho phép xử lý ngoài mục đích và không thay thế retention/deletion.

> **Trọng tâm:** Tokenization có ích khi **nhiều thành phần chỉ cần một tham chiếu**, không cần dữ liệu gốc. Nếu mọi service đều có quyền detokenize, token dùng như định danh toàn cục hoặc bản rõ vẫn tràn qua log và export, lợi ích bảo vệ và minimization bị suy yếu đáng kể.

Bài thuộc chương **Encryption** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới phân loại và tối thiểu hóa dữ liệu từ inventory, nhãn nhạy cảm, purpose và phạm vi chia sẻ tới masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Tokenization là gì?

**Tokenization** là kỹ thuật dùng một **token đại diện** thay cho giá trị dữ liệu có ý nghĩa hoặc nhạy cảm, để thành phần xử lý không cần bản rõ có thể dùng một tham chiếu có kiểm soát.

~~~text
Raw value:     customer@example.invalid
Token:         tok_v1_Q2pw8Zr6YqXy3Nm5A8g9R...
Mapping:       token -> protected raw value + scope metadata
~~~

Chuỗi trên chỉ là dữ liệu giả. Token có thể được tạo bởi **vault** lưu ánh xạ, bởi provider xử lý dữ liệu chuyên trách, hoặc theo một cơ chế khác. Phải biết rõ **semantics của token**, không suy từ hình thức chuỗi.

### 1.1. Ba thành phần

- **Original/raw value:** giá trị gốc, ví dụ email, số điện thoại, địa chỉ, tham chiếu thanh toán hoặc ID.
- **Token:** giá trị đại diện được phát hành theo một miền và chính sách.
- **Tokenization authority/vault:** thành phần tạo/quản lý token, nơi có thể giữ mapping và cho phép hoặc từ chối phục hồi dữ liệu gốc.

### 1.2. Ví dụ

Order Service chỉ cần một customer reference để gắn đơn. Notification Service cần liên lạc với khách trong một purpose đã duyệt. Có thể:

1. Thu email khi thực sự cần.
2. Bảo vệ email ở trusted capture boundary.
3. Phát hành token reference cho Order Service.
4. Notification Service được cấp quyền hạn hẹp để thực hiện thông báo, không cần để toàn hệ thống đọc email.
5. Theo dõi expiry, purpose và các bản sao.

### 1.3. Không phải lúc nào cũng cần token

Nếu BI chỉ cần COUNT theo tuần, kết quả aggregate có thể đủ. Nếu ứng dụng không cần GPS history, **đừng thu rồi token hóa**. Minimization tốt nhất đối với dữ liệu không cần là **không thu/không xử lý**.

### 1.4. Tokenization không tự cấp quyền

Giữ một token không có nghĩa được xem raw value, truy cập mọi record hoặc chia sẻ cho mọi recipient. Các quyết định **purpose, necessity, record scope, access, retention và deletion** vẫn áp dụng.

## 2. So sánh tokenization với các cơ chế khác

| Cơ chế | Mục tiêu | Khả năng khôi phục | Giới hạn đáng chú ý |
|---|---|---|---|
| **Vault tokenization** | Thay raw bằng tham chiếu | Qua vault/mapping nếu được phép | Mapping và detokenize là điểm rủi ro |
| **Encryption** | Mã hóa bảo mật theo khóa | Decrypt với khóa và thuật toán thích hợp | Key/nonce/access management quan trọng |
| **Hash không khóa** | Digest để so khớp/kiểm tra | Không đảo trực tiếp | Input ít entropy dễ dictionary attack |
| **HMAC/keyed hash** | Tạo digest có khóa | Không phải decrypt | Stable output có thể liên kết; cần khóa |
| **Masking** | Giảm hiển thị một phần | Raw có thể vẫn ở nguồn | Giá trị masked vẫn có thể suy luận |
| **Redaction/omission** | Loại dữ liệu khỏi output | Không lấy raw từ phần đã loại | Bản sao nguồn có thể còn |
| **FPE** | Mã hóa giữ miền/định dạng | Qua cơ chế giải mã | Định dạng, miền nhỏ và key/tweak |
| **Pseudonymization** | Giảm liên hệ trực tiếp tới danh tính | Có thể tái liên kết qua thông tin phụ trợ | Không đồng nghĩa anonymous |
| **Aggregation** | Số đếm/tổng/trung bình | Không phải decrypt | Nhóm nhỏ, differencing, membership inference |

### 2.1. Tên chương Encryption không có nghĩa hai thuật ngữ giống nhau

Tokenization là **kỹ thuật đại diện/thay thế**; encryption là **cơ chế mật mã**. Vault thường dùng encryption để bảo vệ raw, nhưng token random không tự là ciphertext.

### 2.2. Hash email không tự ẩn danh

Email có thể đoán được từ danh sách địa chỉ. Hash không khóa của email bình thường hóa vẫn dễ đối chiếu nếu kẻ khác biết hoặc thử candidate inputs. Một hash ổn định còn làm dữ liệu **linkable** qua hệ thống.

### 2.3. HMAC và token lookup khác mục tiêu

HMAC với secret key được quản lý có thể dùng cho đối chiếu trong domain hẹp. Nhưng không thể “detokenize” HMAC để lấy email gốc. Nếu cần hoàn nguyên, phải có mapping hoặc cơ chế đảo được phù hợp.

### 2.4. FPE không đồng nghĩa format-preserving tokenization

Token giữ định dạng có thể là mapping trong vault; FPE dùng kỹ thuật mật mã. **Cùng một chuỗi 16 ký tự** không quyết định cách vận hành, mức an toàn hoặc quyền quản lý.

### 2.5. Token xác thực là khái niệm khác

**OAuth access token, refresh token, session token** thường dùng để chứng minh/cấp quyền cho một hành động; chúng là credential hoặc capability nhạy cảm. **Data tokenization** dùng đại diện cho dữ liệu gốc. Không dùng chính bearer access token làm data token hoặc mặc định ai cầm data token cũng được quyền detokenize.

## 3. Tokenization không tự làm dữ liệu anonymous

### 3.1. Có mapping là có khả năng tái liên kết

Một token có thể là pseudonym nếu còn ánh xạ tới người hoặc bản ghi. Phân loại bảo vệ cần dựa trên **khả năng liên kết thực tế, người nhận và dữ liệu phụ trợ**.

### 3.2. Token ổn định làm tăng linkability

~~~text
ORDER   -> tok_customer_X
SUPPORT -> tok_customer_X
BI      -> tok_customer_X
PARTNER -> tok_customer_X
~~~

Một token toàn cục có thể giúp các bên nối lịch sử đơn, ticket, hành vi và dữ liệu partner dù không biết email gốc.

### 3.3. Domain-scoped tokens

Có thể phát token riêng:

~~~text
order-domain:   tok_ord_...
support-domain: tok_sup_...
partner-A:      tok_pa_...
partner-B:      tok_pb_...
~~~

Điều này giảm một số khả năng liên kết trực tiếp, nhưng **không loại mọi rủi ro suy luận** qua thời gian, vùng, mẫu hành vi và nguồn dữ liệu phụ.

### 3.4. Token còn thuộc data governance

Cần đánh giá:

- Category/sensitivity và classification.
- Purpose, lawful conditions và necessity theo bối cảnh.
- Actor/recipient và operation permissions.
- Linkage, pseudonymization và risk.
- Retention của token, mapping và raw.
- Bản sao, logs và dữ liệu kiểm thử.

Không tự gắn nhãn PUBLIC sau khi token hóa.

## 4. Những mô hình tokenization thường gặp

### 4.1. Vault-backed random token

Dịch vụ tạo giá trị opaque, khó đoán bằng CSPRNG và lưu mapping. Mô hình này hỗ trợ detokenization có kiểm soát, tách raw khỏi nhiều business systems, nhưng phụ thuộc vault về **security, integrity, availability và key lifecycle**.

### 4.2. Stable token

Cùng input trong cùng domain có thể trả cùng token để JOIN hoặc dedup. Cần xét **normalization, tenant separation và khả năng theo dõi xuyên thời gian**. Nếu không thật cần JOIN, tránh dùng stable ID rộng rãi.

### 4.3. Token theo phiên hoặc giao dịch

Một token ngắn hạn có thể giảm rủi ro dùng lại ngoài workflow, nhưng phải có **expires_at, consumed state, replay prevention, idempotency**. Token kiểu này không thích hợp cho JOIN dài hạn nếu không thiết kế riêng.

### 4.4. Format-constrained token

Một hệ thống cũ chỉ nhận một khuôn dạng nhất định có thể cần token giữ prefix/length. Thiết kế phải xem **không gian giá trị, collision, khả năng đoán và format leakage**, không chỉ regex.

### 4.5. Provider token

Payment provider hoặc một SaaS có thể phát token với **merchant/tenant scope, operation và thời hạn** riêng. Không suy diễn token nào cũng có thể detokenize hoặc dùng ở mọi provider.

### 4.6. Surrogate ID

UUID hoặc database ID mới có thể làm reference, nhưng nếu sequential, globally shared hoặc mở API không có authorization thì không an toàn chỉ nhờ tên “surrogate”.

### 4.7. Derived-only khi không cần mã tham chiếu

Có thể trả “eligible”, “matched”, hoặc aggregate đã được duyệt thay vì phát hành customer token cho một recipient không cần tính liên kết.

## 5. Lựa chọn trường cần tokenization

| Raw field | Nhiệm vụ | Token/reference có ích? | Giới hạn |
|---|---|---|---|
| Customer ID | Liên kết đơn theo domain | Có thể | Không dùng global tracking ID nếu không cần |
| Email | Notification | Có thể | Bản rõ chỉ ở kênh được duyệt |
| Phone | Delivery contact | Có thể/communication relay | Active assignment, purpose, expiry |
| Address | Giao đơn vật lý | Reference hoặc scoped token | Raw chỉ lúc cần giao |
| Payment instrument | Thanh toán | Provider token có thể phù hợp | Tiêu chuẩn và provider contract |
| Support free text | Ticket resolution | Có thể phải redaction/field extraction | Token hóa regex không xử lý hết PII |
| Password | Authentication | **Không thay password hashing bằng tokenization** | Dùng password hashing chuyên dụng |
| Auth bearer token | Authorization | Không cùng data token | Bí mật, TTL, audience, scope |
| Aggregate count | Reporting | Thường không cần | Nhóm nhỏ/differencing |

### 5.1. Không token hóa mọi cột mù quáng

Nếu cả JSON bị token hóa thành một blob thì downstream dễ phải hoàn nguyên toàn payload chỉ để đọc một field. Cần **field-level inventory, category và necessity**.

### 5.2. Free text và file

Một nội dung tự do có thể chứa nhiều thông tin cá nhân ngoài pattern email/phone. Cần classification/detection phù hợp, review, masking hoặc omission trước khi phát hành, không tin regex đơn giản có thể xóa hết.

## 6. Kiến trúc end-to-end

~~~mermaid
flowchart TD
    A["Customer / trusted capture"] --> B["Validate approved purpose + necessary fields"]
    B --> C["Tokenization service"]
    C --> V[("Encrypted token vault")]
    C --> D["Scoped token references"]
    D --> O["Order service"]
    O --> BI["Aggregated reporting"]
    O --> F["Delivery workflow"]
    F --> P["Authorize actor, assignment and purpose"]
    P --> R["Detokenize only required fields"]
    R --> E["Approved recipient"]
    V --> L["Mapping retention, deletion, audit, backup"]
~~~

### 6.1. Những ranh giới phải kiểm tra

- **Capture:** Raw đi qua browser, SDK, gateway và log nào?
- **Tokenize:** Ai có quyền gửi raw để tạo token?
- **Vault:** Mapping, keys, integrity, access và backup?
- **Business:** Service có thực sự chỉ giữ token?
- **Detokenize:** Ai được phục hồi, khi nào và cho purpose nào?
- **Recipient:** Raw có bị cache/log/export ngoài scope không?
- **Lifecycle:** Token, mapping, aliases và bản sao được xử lý thế nào?

### 6.2. Đưa tokenization gần điểm thu

Khi phù hợp, tokenize tại trusted boundary sớm để giảm raw egress. Nhưng **không bỏ qua dữ liệu đi qua HTTP proxy, SDK, APM và validation logs** trước khi vào vault.

### 6.3. Client-side hoặc provider-side

Nếu frontend trực tiếp gửi raw cho provider tokenization, phải đánh giá provider là **người nhận dữ liệu gốc**, kênh, origin/script trust, retention và quyền. Không tự tuyên bố end-to-end safety vì token được tạo ở browser.

### 6.4. Không gửi raw cho BI để token hóa muộn

Nếu BI chỉ cần counts hoặc xu hướng, nên tổng hợp ở nguồn; ETL chuyển toàn customer table sang warehouse rồi mới tokenize là sai mục tiêu giảm lan truyền bản rõ.

## 7. Token vault và trách nhiệm

Vault có thể cần:

1. Phát hành token theo tenant/domain/data type/purpose.
2. Lưu mapping và metadata có kiểm soát.
3. Mã hóa raw value at rest, bảo vệ keys.
4. Đánh giá yêu cầu detokenization theo actor, resource và purpose.
5. Quản lý revoke, expire, reissue, rotate, delete.
6. Cấp audit metadata an toàn và kiểm tra bất thường.
7. Backup/restore và xử lý lỗi, retry, idempotency.
8. Hạn chế enumerate/list/bulk detokenize.
9. Hỗ trợ policy version, data classification và review.
10. Quản trị replicated copies và quyền vận hành hạ tầng.

### 7.1. Blast radius

Một vault duy nhất có thể làm tăng tác động nếu bị chiếm quyền. Tránh role DETOKENIZE_ALL cho toàn bộ internal service; dùng **tenant/domain/purpose scopes, workload identities riêng và approval cho operation nhạy cảm**.

### 7.2. Tách operation permissions

~~~text
TOKENIZE_CONTACT
READ_TOKEN_METADATA
LOOKUP_TOKEN_REFERENCE
DETOKENIZE_CONTACT
REISSUE_TOKEN
REVOKE_TOKEN
DELETE_MAPPING
EXPORT_MAPPING
MANAGE_VAULT_KEYS
~~~

Không cho rằng quyền quản trị vault hạ tầng đồng nghĩa quyền đọc mọi raw value.

### 7.3. Audit không được copy raw

Một audit hợp lý ghi **token reference, actor/workload, action, purpose, policy version, decision, timestamp**, không cần ghi raw email, địa chỉ hoặc token secret nếu token có capability semantics.

## 8. Entropy, collision và token guessing

### 8.1. Random token cần CSPRNG

Không dùng PRNG dành cho mô phỏng. Token opaque nên có đủ entropy theo threat model và số lượng phát hành; giá trị gợi ý dài là ví dụ, không có một độ dài phổ quát an toàn cho mọi định dạng.

### 8.2. Sequential token

~~~text
tok_000001
tok_000002
tok_000003
~~~

Dễ đoán, có thể bị enumeration hoặc cho thấy số lượng issuance. Không dùng độ khó đoán làm thay thế **authorization khi lookup/detokenize**.

### 8.3. Unique constraint và collision-safe retry

Với token random, luôn có xác suất collision khác 0. Vault cần **atomic unique insert và retry khi va chạm**, không overwrite mapping có sẵn.

### 8.4. Format-constrained domains

Nếu legacy bắt token phải là một số có rất ít chữ số, không gian token quá nhỏ có thể dẫn tới đoán/va chạm. Cần thiết kế lại field/protocol hoặc áp biện pháp tương xứng, thay vì mặc định cắt bớt token ngẫu nhiên.

### 8.5. Không đưa raw metadata vào token

Prefix kiểu token version có thể hữu ích. Không nhúng email, số điện thoại, birthday hoặc các phần định danh rõ nghĩa vào token rồi gọi là bảo mật.

## 9. Tenant scope và domain separation

### 9.1. Scope nhiều chiều

~~~text
tenant
token_domain
field_type
approved_purpose
subject/resource reference
lifecycle version
recipient (when applicable)
~~~

Một token được tạo trong tenant_A không tự hợp lệ khi tenant_B gửi cùng chuỗi.

### 9.2. Token có thể global unique nhưng quyền không global

Dù token string duy nhất toàn vault, lookup phải kiểm tra **tenant, domain, action và purpose** từ trusted context, không chỉ tìm đúng token.

### 9.3. Stable token xuyên tenant

Cùng email ở hai tenant mà phát cùng token toàn cục có thể cho phép liên kết dữ liệu ngoài mục đích. Nên đánh giá **pairwise/tenant-scoped tokenization** nếu cần tách biệt.

### 9.4. Canonicalization

Khi stable token phụ thuộc email/phone, việc chuẩn hóa hoa/thường, Unicode, khoảng trắng và format có thể đổi semantics. Cần versioned normalization, test dữ liệu biên và không log raw khi parser lỗi.

### 9.5. Cần JOIN xuyên domain?

Dùng một trusted matching/translation service có quyền hoặc cơ chế phù hợp, thay vì phát hành một token phổ biến cho toàn doanh nghiệp. **Match result** cũng có thể tiết lộ quan hệ nên cần authorization.

## 10. Stable token, JOIN và rủi ro liên kết dữ liệu

### 10.1. Tính ổn định phục vụ mục đích nào?

Nhiều service muốn biết hai đơn có cùng khách hay không, nhưng không cần biết tên khách. Stable token có thể giúp JOIN trong **một domain đã duyệt**, song cũng cho phép tái dựng hoạt động của người đó.

### 10.2. Hạn chế recipient

Một partner không nên có cùng customer token với tất cả partner khác nếu nhiệm vụ chỉ đòi liên hệ từng đơn. Có thể dùng **pairwise token theo partner** hoặc per-order communication reference.

### 10.3. Stability và retention

Token ổn định qua nhiều năm có thể liên kết hoạt động lâu hơn dữ liệu gốc được phép dùng. Phải xác định lifecycle cho **token, mapping và derived dataset**, không chỉ raw value.

### 10.4. Tính toán tại nguồn thay vì phát stable token

Nếu recipient chỉ cần một số đếm, thống kê nhóm hoặc kết quả match được duyệt, **không phát hành token người dùng** chỉ để recipient tự nhóm; đó có thể là over-sharing.

### 10.5. Một phép JOIN hợp lệ vẫn cần authorization

Token không làm vô hại việc kết nối hồ sơ đơn, ticket, lịch sử hoạt động. Kiểm tra **purpose, record scope, recipient và khả năng suy luận** trước khi cho join.

## 11. Detokenization là hành động đặc quyền

**Detokenization** cho phép nhận lại giá trị gốc từ token hoặc thực hiện thao tác cần giá trị gốc. Nó nên có **permission riêng và nghĩa vụ giảm dữ liệu đầu ra**.

### 11.1. Ma trận quyền

| Subject | Read token | Detokenize contact | Detokenize payment | Bulk export |
|---|---|---|---|---|
| Order Service | Theo order scope | Không mặc định | Không | Không |
| Assigned Delivery Adapter | Theo assignment | Theo đúng đơn/purpose | Không | Không |
| Support Agent | Theo ticket | Nếu cần, có thể masked | Không mặc định | Không |
| Reporting Workload | Có thể không cần | Không | Không | Chỉ aggregate được duyệt |
| Payment Processor | Theo contract | Không mặc định | Theo provider contract | Theo quyền riêng |
| Retention Worker | Tham chiếu lifecycle | Không mặc định | Không | Không |
| Vault Infrastructure Admin | Vận hành hạ tầng | Không mặc định | Không mặc định | Không |
| Case Reviewer | Theo case | Theo quyết định cụ thể | Theo quyết định cụ thể | Approval riêng |

### 11.2. Bất biến detokenization

~~~text
ALLOW DETOKENIZE_DELIVERY_ADDRESS
ONLY IF:
    actor/workload identity is verified
    token tenant/domain matches trusted scope
    source order and active assignment are verified
    purpose is approved PHYSICAL_DELIVERY
    this field is necessary for the active operation
    session/temporary grant is valid
    requested recipient and channel are approved
~~~

### 11.3. Không tin purpose tự khai

Một API request có purpose=LEGAL hoặc purpose=ADMIN không tự chứng minh yêu cầu hợp lệ. Policy cần ràng buộc vào **authenticated principal, workflow, resource state, authorization và quyết định có thẩm quyền**.

### 11.4. Tối thiểu hóa detokenize

Nếu partner chỉ cần destination cho đúng đơn, không trả kèm payment_reference hoặc toàn bộ customer history. Nếu chỉ cần gửi thông báo, một **send-on-behalf communication gateway** có thể tránh trả raw email cho ứng dụng gọi.

### 11.5. Chỉ cho đọc token không đồng nghĩa detokenize

Một database hoặc log có token không được trở thành chìa khóa mở mọi mapping. Dùng permissions, rate limits, audience/scope và action-specific policies.

### 11.6. Khi raw rời vault

Recipient có thể tạo cache, screenshot, CSV, APM, error log hoặc bản sao bên thứ ba. Những dữ liệu hoàn nguyên đó phải có **classification, purpose, access, retention và cleanup** riêng.

## 12. Vòng đời token và mapping

~~~mermaid
flowchart TD
    A["TOKENIZE_REQUEST"] --> B["Check necessity, type, identity, scope"]
    B --> C["Generate token"]
    C --> D["Encrypted mapping + metadata"]
    D --> E["ACTIVE"]
    E --> F{"Lifecycle event"}
    F -- "Use" --> G["Authorize per action"]
    G --> E
    F -- "Rotate/reissue" --> H["New token + migration controls"]
    H --> E
    F -- "Revoke/end purpose" --> I["RESTRICTED / EXPIRED"]
    I --> J{"Approved reason to retain?"}
    J -- "Có" --> K["Preserve limited mapping with restrictions"]
    K --> J
    J -- "Không" --> L["DELETE_ELIGIBLE"]
    L --> M["Delete mapping + known copies"]
    M --> N["VERIFIED with evidence"]
~~~

### 12.1. Trạng thái hữu ích

| State | Ý nghĩa | Rủi ro nếu không kiểm soát |
|---|---|---|
| ACTIVE | Dùng theo scope | Ai cũng coi token là quyền |
| RESTRICTED | Mapping còn nhưng mục đích bị hạn chế | Service vẫn detokenize |
| EXPIRED | Token hết quyền dùng theo policy | Chờ background delete mà vẫn cho lookup |
| REISSUED | Token mới thay token cũ trong phạm vi | Token cũ vẫn được chấp nhận sai |
| REVOKED | Không được dùng cho action cũ | Cache hoặc replica cho phép |
| DELETE_ELIGIBLE | Không còn justification giữ | Bỏ qua active hold/purpose khác |
| DELETING | Đang cleanup | Báo VERIFIED quá sớm |
| DELETED_VERIFIED | Đã xác minh các đích trong scope | Đánh đồng với xóa mọi backup byte |

### 12.2. Expiry và deletion khác nhau

Có thể cần **ngừng dùng token ngay** trong khi raw vẫn giữ hợp lệ cho mục đích khác. Ngược lại, khi raw đủ điều kiện xóa, chỉ revoke token mà mapping vẫn còn không phải hoàn tất deletion.

### 12.3. Multiple aliases

Một original có thể có token khác nhau theo tenant/domain/recipient/version. Phải kiểm kê và xử lý **mọi mapping, aliases và downstream copies liên quan**, không chỉ token đầu tiên.

### 12.4. Token cũ có tái sử dụng được không?

Nếu token từng chỉ tới customer_A rồi được cấp lại cho customer_B, một cache/đối tác cũ có thể nhầm identity và đọc sai. Tránh tái cấp token cũ theo cách gây alias collision, đặc biệt với token có lifetime dài.

## 13. Encryption và key management bên trong vault

### 13.1. Tokenization không loại bỏ nhu cầu mã hóa

Vault thường giữ original hoặc mapping có giá trị cao. Cần bảo vệ:

- TLS phù hợp cho đường truyền.
- Authenticated encryption at rest theo thiết kế.
- Key separation, KMS/HSM khi phù hợp.
- Quyền dịch vụ truy cập keys.
- Key rotation, backup, recovery.
- Audit những operation nhạy cảm.
- Định nghĩa ai có thể decrypt hoặc export.

### 13.2. AEAD và tính toàn vẹn

Với plaintext cần mã hóa trong ứng dụng, cơ chế **AEAD** đã được triển khai/kiểm thử đúng là một lựa chọn phổ biến. Nếu dùng **AES-GCM**, phải bảo đảm nonce uniqueness theo key và quản lý authentication tag/AAD chính xác.

Ví dụ mô hình envelope:

~~~text
ciphertext, nonce, tag, key_version
AAD: tenant_id + token_domain + field_type + mapping_version
DEK: generated/protected according to approved key-management design
KEK: managed by KMS/HSM or other approved key authority
~~~

Đây là mô hình minh họa. Không dùng chuỗi ghép tự chế thiếu phân tách an toàn làm AAD production; cần encoding xác định, chuẩn hóa và cơ chế kiểm thử.

### 13.3. Không tự viết crypto primitive

Dùng thư viện/provider đã được đánh giá, không tự tạo phép XOR, “mã hóa Base64” hay một scheme deterministic tự chế. Base64URL chỉ là **encoding**, không phải encryption.

### 13.4. Key và token là các vòng đời khác nhau

**Rotate encryption key** có thể yêu cầu rewrap/reencrypt mapping mà không đổi token. **Reissue token** có thể yêu cầu migration phía consumer mà không đổi encryption key.

Không nhầm hai thao tác khi lên kế hoạch rollout và rollback.

### 13.5. Khi key không khả dụng

Không fail-open bằng cách lưu plaintext hoặc tắt encryption. Vault nên từ chối an toàn, báo lỗi có mã, retry/alert theo policy; không log raw value khi khóa lỗi.

### 13.6. Cryptographic erasure có điều kiện

Xóa key có thể làm ciphertext không giải mã được trong một threat model nhất định, nhưng phải xét **các khóa/bản sao/DEK/cache/backup khác, plaintext đã xuất, provider và nghĩa vụ bảo toàn**. Không gọi “crypto-shred” là xóa mọi dữ liệu nếu còn bản rõ ở nơi khác.

## 14. SQL schema vault minh họa

Ví dụ PostgreSQL-like:

~~~sql
CREATE TABLE token_mapping (
    mapping_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    token_domain VARCHAR(80) NOT NULL,
    token_value VARCHAR(160) NOT NULL,
    data_type VARCHAR(80) NOT NULL,
    source_asset_reference VARCHAR(200),
    ciphertext BYTEA NOT NULL,
    nonce BYTEA NOT NULL,
    crypto_key_version VARCHAR(80) NOT NULL,
    mapping_state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    policy_version VARCHAR(80) NOT NULL,
    UNIQUE (tenant_id, token_domain, token_value)
);
~~~

### 14.1. Mô hình chưa đủ production

Schema trên **chưa giải quyết** tất cả vấn đề: chính sách quyền, encryption tag format, AAD version, multi-purpose reference, consent/retention, delete ledger, integrity audit, secret key storage, backup, idempotency và migration.

Không lưu raw plaintext trong thêm một cột tiện debug.

### 14.2. Lookup phải có scope

~~~sql
SELECT mapping_id, ciphertext, nonce, crypto_key_version
FROM token_mapping
WHERE tenant_id = :trusted_tenant_id
  AND token_domain = :approved_domain
  AND token_value = :presented_token
  AND mapping_state = 'ACTIVE';
~~~

Điều kiện SQL không tự cấp quyền detokenize. Trước khi decrypt phải có **identity, action, purpose, resource relation, policy và session checks**.

### 14.3. Không SELECT toàn bảng cho reporting

Reporting service không nên được quyền đọc ciphertext, token mapping hoặc export mapping chỉ vì nó cần aggregate. Tách DB role và data product theo purpose.

### 14.4. Token registry cũng có dữ liệu nhạy cảm

Token metadata như source reference, tenant, type, time và relationship có thể tiết lộ hoạt động. Hạn chế list/search và audit, không để internal admin UI trở thành kho tra cứu khách rộng.

### 14.5. Unique insert và concurrency

Nếu phát token random, dùng transaction/atomic insert có unique constraint; khi token collision, tạo token mới và retry giới hạn. Không silently overwrite mapping khác.

### 14.6. Index và backup

Index của token có thể bị trích xuất trong backup; quyền backup, snapshot và log có thể chứa mapping metadata. Không chỉ mã hóa raw ciphertext rồi bỏ qua những metadata còn có khả năng liên kết.

## 15. API thiết kế: tokenize và detokenize có quyền khác nhau

### 15.1. Minh họa API contract

~~~text
POST /tokenization/v1/tokens
Authorization: verified workload identity
Content-Type: application/json

{
  "data_type": "CUSTOMER_CONTACT_EMAIL",
  "source_reference": "DEMO_CUSTOMER_001",
  "approved_purpose_reference": "NOTIFICATION_WORKFLOW"
}

Response:
{
  "token_reference": "tok_v1_DEMO_OPAQUE",
  "domain": "NOTIFICATION",
  "state": "ACTIVE"
}
~~~

Bản ví dụ trên **không chứa raw trong JSON** để tránh trình bày mẫu thu thập không an toàn; implementation thực cần một kênh truyền giá trị gốc có quyền, TLS, validation và hạn chế logging theo thiết kế. API có thể cung cấp field raw riêng trong trusted capture boundary, hoặc token hóa trực tiếp ở capture service. Dù cách nào, không in raw vào logs/docs.

### 15.2. Detokenization route

~~~text
POST /tokenization/v1/resolve
Authorization: approved workload
{
  "token_reference": "tok_v1_DEMO_OPAQUE",
  "resource_reference": "DEMO_ORDER_001",
  "operation": "DELIVER_ASSIGNED_ORDER"
}
~~~

Backend không tin operation string tự khai, mà kiểm chứng workflow và identity. Response nên **chỉ chứa thông tin cần cho operation**, không mặc định trả full customer entity.

### 15.3. Error semantics

Có thể dùng các mã an toàn như:

~~~text
TOKEN_NOT_FOUND_OR_NOT_ACCESSIBLE
TOKEN_EXPIRED
ACTION_NOT_APPROVED
PURPOSE_NOT_APPROVED
REAUTH_REQUIRED
VAULT_UNAVAILABLE
~~~

Không trả raw value, internal mapping secrets hoặc thông tin giúp enumerate token ở tenant khác.

### 15.4. Idempotency

Một client retry sau timeout có thể tạo nhiều tokens cho cùng transaction. Xem **idempotency key** có scope theo trusted actor/tenant/operation, thời hạn và bảo vệ replay. Không lưu raw request body làm idempotency log.

### 15.5. Rate limits

Hạn chế tokenize/detokenize requests theo workload/tenant/purpose để giảm abuse. Nhưng rate limit **không thay record-level authorization**: một request sai cũng không được phép.

### 15.6. Bulk endpoint

Bulk detokenization có rủi ro lớn. Nên yêu cầu policy riêng, số lượng giới hạn, approval khi thích hợp, audit và output minimization; không cho caller chuyển danh sách token bất kỳ rồi nhận toàn bộ raw.

## 16. Java: tạo opaque token bằng CSPRNG

Ví dụ dưới đây là **một thành phần sinh token ngẫu nhiên**, không phải implementation đầy đủ của token vault.

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenGenerator {
    private static final int RANDOM_BYTES = 32;
    private final SecureRandom random = new SecureRandom();

    public String nextToken() {
        byte[] bytes = new byte[RANDOM_BYTES];
        random.nextBytes(bytes);

        return "tok_v1_" + Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }
}
~~~

### 16.1. Độ dài trong ví dụ

32 random bytes tạo không gian token rất lớn nếu CSPRNG hoạt động đúng, nhưng không bảo đảm hệ thống an toàn khi **vault auth, logging, storage và lifecycle** sai. Độ dài/format phải được đánh giá theo threat model và interoperability.

### 16.2. Không dùng Math.random hoặc Random

Các PRNG dùng cho mô phỏng không phải nguồn phù hợp cho token opaque cần chống đoán. Dùng **SecureRandom** hoặc cơ chế an toàn tương đương do nền tảng cung cấp.

### 16.3. Không coi token như mật khẩu

Nếu endpoint chỉ cần một token để truy xuất raw mà không xác minh actor, token đã trở thành bearer capability; cần mô hình threat riêng và biện pháp bổ sung. Ví dụ này **không chủ trương dùng token như authorization secret**.

### 16.4. Token không chứa giá trị nguồn

Generator không nhận email/address và không nhúng raw vào prefix. Mapping phải được lưu riêng bằng cơ chế bảo vệ phù hợp.

## 17. Spring Boot: policy gate và minimal detokenization

### 17.1. DTO dữ liệu đầu ra

~~~java
record DeliveryContactResponse(
    String orderReference,
    String approvedContactChannel
) {}

record TokenReference(
    String token,
    String domain,
    String dataType
) {}
~~~

### 17.2. Service minh họa

~~~java
// Spring-style pseudocode: required components/transactions omitted.
public DeliveryContactResponse resolveForDelivery(
        AuthenticatedActor actor,
        String orderId,
        String presentedToken) {

    var order = orderRepository.findTrustedMetadata(orderId)
        .orElseThrow(NotFoundException::new);

    var decision = policyDecisionPoint.evaluate(
        actor,
        order,
        "DETOKENIZE_CONTACT",
        "PHYSICAL_DELIVERY"
    );

    if (!decision.allowsDetokenizeContact()) {
        throw new AccessDeniedException("Not authorized");
    }

    var mapping = tokenVault.findActiveMapping(
        order.verifiedTenantId(),
        "DELIVERY_CONTACT",
        presentedToken
    ).orElseThrow(NotFoundException::new);

    if (!mapping.belongsTo(order.verifiedCustomerReference())) {
        throw new AccessDeniedException("Not authorized");
    }

    var approvedValue = tokenVault.decryptWithinTrustedBoundary(
        mapping,
        decision.approvedFieldScope()
    );

    return deliveryMapper.toMinimalContactResponse(
        orderId, approvedValue, decision
    );
}
~~~

### 17.3. Vì sao là pseudocode?

Đoạn này chưa có transaction/lock, IAM/token validation setup, tenant-aware logging, encrypted cache, revalidation khi assignment đổi, migration và provider API thực. **Không copy nguyên vào production** mà không thực hiện những kiểm soát đó.

### 17.4. Không đọc raw trước khi kiểm tra quyền

Tránh giải mã original rồi mới kiểm tra actor/tenant/purpose. Nếu validation fail, raw có thể đã vào RAM, log hoặc error handler ngoài ý muốn.

### 17.5. Quyết định có thể stale

Nếu partner mất assignment sau khi PDP trả ALLOW nhưng trước khi raw được gửi, cần xem **conditional query/transaction/version/revalidation** theo consistency model được duyệt.

## 18. Purpose và necessity: vì sao token không đủ?

### 18.1. Có token không có nghĩa cần dùng

Một token dùng cho giao hàng không tự được phép dùng cho marketing, profiling hay training AI. Cần **purpose-bound decision**, data map và phạm vi recipient.

### 18.2. Không thu dữ liệu thừa để token hóa

Ví dụ pickup checkout không cần shipping_address. Trường này phải **không được yêu cầu, gửi, lưu hoặc tokenized** ở flow pickup theo purpose giả định.

### 18.3. Masking vẫn cần ở nơi hiển thị

Một support agent có thể được đọc masked contact, không phải raw. Tokenization bảo vệ service không cần raw, còn UI/API vẫn phải có field-level projection.

### 18.4. Data classification đầu ra

Token, mapping, original và derived analytics có thể mang mức nhạy cảm khác nhau tùy bối cảnh. Không tự gắn PUBLIC cho token vì không chứa ký tự email.

### 18.5. Tokenization có thể cần hạn chế tìm kiếm

Token có thể bị dùng như universal join key. Giới hạn query/list, domain-specific identifiers, retention và export permissions để tránh tracking ngoài mục đích.

## 19. Log, trace và các bản sao ngoài vault

### 19.1. Các điểm thường còn raw

| Sink | Rủi ro |
|---|---|
| Ingress proxy | Request body trước tokenize |
| Application logger | Raw value hoặc debug parameters |
| SQL logger | Bind parameters và query history |
| APM/tracing | Request/response payload, baggage |
| Broker/DLQ | Original event |
| ETL staging | Raw CSV/Parquet tạm |
| Error response | Validation phản chiếu giá trị đầu vào |
| Notebook/BI | Sample rows và join keys |
| Crash reporter | Memory/state/screenshot |
| Cache/search index | Raw hoặc mapping cũ |
| Backup | Snapshot chứa mapping/keys/aliases |
| SDK/external provider | Raw trước khi nhận token |

### 19.2. Token cũng có thể nhạy cảm

Không mặc định log toàn bộ token vì “nó không phải email”. Token có thể là persistent identifier, correlation key hoặc capability. Audit có thể dùng **token reference rút gọn hoặc internal mapping ID** theo policy.

### 19.3. Synthetic marker tests

~~~text
GIVEN input contains FAKE_PRIVACY_MARKER_EMAIL_A
WHEN tokenization succeeds, fails or retries
THEN the raw marker is absent from unapproved
     logs, traces, queues and error responses
~~~

### 19.4. Log failure path

Khi KMS lỗi, vault timeout hoặc data type invalid, không in raw input để debug. Ghi error code, operation reference và minimal metadata.

### 19.5. Đừng coi response không raw là tất cả

API có thể trả token đúng, nhưng raw đã đi qua APM, DLQ hoặc ETL. Cần **data-flow inventory và quan sát từng boundary**, không chỉ snapshot test response.

## 20. Tokenization và dữ liệu chia sẻ

### 20.1. Tham chiếu cho đúng recipient

Partner A có thể chỉ cần **per-order communication reference**, không cần global customer token dùng bởi Partner B. Thiết kế token theo **đúng người nhận và mục đích** giảm khả năng liên kết trực tiếp.

### 20.2. Không cho detokenize xuyên recipient

Một token phát cho workflow A không nên tự hợp lệ với workflow B. Kiểm tra tenant/domain/recipient/action và approved purpose tại vault, không tin token string đơn lẻ.

### 20.3. Onward sharing

Bên nhận có token vẫn có thể xây hồ sơ/linkage. Điều kiện chia sẻ lại và retention cần được xem xét; không mặc định tokenized data tự do gửi cho vendor khác.

### 20.4. Aggregate có thể tốt hơn token

Nếu đối tác chỉ cần tỷ lệ giao đúng hạn, không gửi danh sách per-customer tokens để họ tự tính. Tính toán tại nguồn và chia sẻ **aggregate đã review disclosure**.

### 20.5. Data minimization xuyên biên giới tổ chức

Tokenization có thể giúp giảm original egress, nhưng hợp đồng và điều kiện xử lý đối với token/mapping vẫn cần đánh giá cụ thể. Không gọi token “không phải dữ liệu cá nhân” như kết luận tự động.

## 21. Token rotation, reissue và key rotation

### 21.1. Ba thay đổi khác nhau

| Hoạt động | Thay đổi gì | Hệ quả |
|---|---|---|
| **Rotate encryption key** | Key bảo vệ ciphertext/mapping | Có thể rewrap/reencrypt, token không nhất thiết đổi |
| **Reissue token** | Token đại diện mới thay token cũ | Consumer phải migrate references |
| **Change token domain** | Scope/purpose/recipient mapping | Có thể cần token mới, quyền mới, giảm linkage |

Nhầm ba hành động có thể dẫn tới migration thất bại hoặc giữ token cũ với quyền quá rộng.

### 21.2. Lý do reissue

- Token có nguy cơ bị enumeration hoặc lộ.
- Thay recipient/purpose domain.
- Chuyển từ global token sang pairwise token.
- Điều chỉnh định dạng do legacy integration.
- Thay provider hoặc vault architecture.
- Thu hẹp phạm vi mapping.

### 21.3. Quy trình migration minh họa

~~~mermaid
flowchart TD
    A["Approved change request"] --> B["Inventory consumers + aliases"]
    B --> C["Review purposes, source mapping, compatibility"]
    C --> D["Issue scoped new tokens"]
    D --> E["Backfill consumer references safely"]
    E --> F["Dual-read period only if approved"]
    F --> G["Validate access, lineage and mapping"]
    G --> H["Revoke old tokens"]
    H --> I["Cleanup aliases and copies under policy"]
    I --> J["Audit, monitor, verify"]
~~~

### 21.4. Không để dual-read vô hạn

Một giai đoạn tương thích có thể chấp nhận token cũ và mới trong thời hạn ngắn có kiểm soát. Nếu kéo dài không review, token từng bị rò hoặc có scope rộng vẫn hợp lệ.

### 21.5. Migration và rollback

Không rollback về một tokenization design đã được xác nhận không an toàn chỉ để khôi phục tính năng. Cần **rollback plan** vẫn tôn trọng revoke, tenant separation và policy mới.

### 21.6. Key rotation test

Khi đổi key, mapping cũ và mới phải đọc được đúng theo policy trong thời kỳ migration, không để lộ plaintext hoặc dùng sai key version. Một key đã bị thu hồi theo chính sách không được được dùng âm thầm.

## 22. Retention, deletion và legal hold

### 22.1. Phân biệt ba tài sản

| Tài sản | Cần policy nào? |
|---|---|
| **Original value** | Purpose, retention trigger, access và xóa |
| **Token/mapping** | Liên kết, detokenization permission và end-of-life |
| **Derived/copies** | Mục đích đầu ra, retention, recipient và cleanup riêng |

Một token được revoke không chứng minh raw đã bị xóa. Xóa mapping chưa chắc xóa các raw copies ở logs hoặc partner.

### 22.2. Retention dựa trên sự kiện

Ví dụ giao hàng có thể kết thúc tại mốc đơn được hoàn tất; thông tin liên lạc chỉ nên còn trong phạm vi được duyệt. Payment reference, audit hoặc legal hold có thể có điều kiện giữ khác. Không áp một TTL duy nhất cho mọi data type.

### 22.3. Token mapping với nhiều purpose

Một original có thể còn một mục đích giữ hợp lệ, nhưng các token cấp cho recipient cũ phải được thu hồi khi nhiệm vụ đó kết thúc. **Giữ raw** và **cho phép detokenize** là hai quyết định riêng.

### 22.4. Deletion workflow

~~~text
1. Verify request / trigger / policy.
2. Identify original, token aliases and scoped copies.
3. Check active retention justifications and legal holds.
4. Revoke disallowed token operations immediately when required.
5. Delete or restrict eligible mapping/original in source.
6. Propagate cleanup to DB, cache, search, event archive, exports
   and known recipients under their applicable policy.
7. Record per-adapter results and retry failures.
8. Mark verified only for destinations actually checked.
~~~

### 22.5. Multiple hold

Một mapping có thể liên quan tới nhiều hold/retention requirements. Release một hold không có nghĩa xóa ngay nếu hold khác vẫn hiệu lực. Cần **re-evaluate tất cả lý do giữ** trước khi xử lý.

### 22.6. Crypto-shredding không thay copy inventory

Hủy encryption key có thể làm một ciphertext không giải mã được trong những điều kiện nhất định, nhưng không xử lý bản rõ đã phát cho delivery partner, bản log trước tokenization hoặc bản copy trong support ticket.

### 22.7. Không khẳng định token đã ẩn danh sau khi mất mapping

Ngay cả khi mapping bị xóa, token còn có thể gắn với hành vi/record hoặc được liên kết qua dữ liệu phụ trợ. Đánh giá lại khả năng nhận diện theo ngữ cảnh thay vì tự động gắn nhãn PUBLIC.

## 23. Backup, restore và chống hồi sinh token

### 23.1. Ba rủi ro restore

- Restore snapshot cũ làm **reopen token đã revoke**.
- Restore raw mapping đã được xóa theo policy.
- Khôi phục vault với key version/policy không phù hợp, làm decryption sai hoặc mở quyền cũ.

### 23.2. Controlled restore

~~~mermaid
flowchart LR
    B["Encrypted backup T1"] --> R["Isolated restore"]
    L["Current revoke/delete/hold ledger T2"] --> C["Lifecycle reconciliation"]
    R --> C
    C --> K["Verify key versions + mapping integrity"]
    K --> A["Reapply current access policy"]
    A --> S["Open service after validation"]
~~~

### 23.3. Bản sao backup có chính sách riêng

Backup có thể không hỗ trợ xóa từng mapping. Cần retention, quyền restore, bảo vệ khóa và quy trình reconcile để tránh dữ liệu không còn hợp lệ tái xuất hiện khi khôi phục.

### 23.4. Rotation và backup keys

Nếu backup chứa ciphertext với key version cũ, KMS lifecycle và DR plan phải tương thích. Không để backup còn tồn tại nhưng key bị xử lý ngoài kế hoạch khiến phục hồi hợp lệ không khả thi; đồng thời không giữ key bất tận không có review.

### 23.5. Restore test cần synthetic data

Tạo token synthetic, revoke/delete một phần, chụp snapshot giả lập và thử restore trong môi trường cô lập. Không cần dùng raw PII production để chứng minh logic lifecycle.

### 23.6. Vault outage và fail-safe

Nếu vault unavailable, business service không được thay thế bằng raw plaintext cache không bảo vệ hoặc bỏ qua permission. Có thể cho một chức năng degraded không cần raw tiếp tục chạy nếu policy cho phép; detokenization nhạy cảm phải có fallback an toàn.

## 24. Availability, performance và operational resilience

### 24.1. Vault là dependency quan trọng

Một ứng dụng cần detokenize cho mỗi giao dịch sẽ phụ thuộc latency, throughput và availability của vault. Cần:

- Capacity và load testing.
- Timeouts có giới hạn.
- Retry có backoff và idempotency.
- Circuit breaker theo rủi ro.
- High availability/replication được bảo vệ.
- Monitoring và backup/restore rehearsals.
- SLO có ý nghĩa cho tác vụ cần raw.
- Incident runbook và quyền khẩn cấp được duyệt.

### 24.2. Không giải quyết latency bằng cache raw vô thời hạn

Một cache bản rõ lâu dài trong mọi service có thể phá mục tiêu tokenization. Nếu cần cache cho performance, phải có **scope, encryption, TTL, access control, invalidation và deletion**.

### 24.3. Retry tokenize

Nếu request timeout sau khi vault đã lưu mapping, client retry có thể tạo thêm token. Thiết kế idempotency key có scope theo actor/tenant/operation; không lưu raw trong retry log.

### 24.4. Retry detokenize

Một operation có tác dụng phụ như gửi tin có thể bị lặp. Tách **permission to detokenize** khỏi **business idempotency**, không cho việc retry tạo nhiều bản raw ở downstream.

### 24.5. Replication consistency

Nếu mapping vừa revoke ở primary nhưng replica vẫn trả raw, cần xác định **revocation/consistency semantics**. Token vault có thể yêu cầu đọc ở nguồn đảm bảo tính mới hoặc version check cho thao tác nhạy cảm.

### 24.6. Monitoring performance không cần raw

Có thể đo request count, duration, error, policy decision, queue lag và cache metrics mà không ghi email/phone/token đầy đủ vào labels.

## 25. Threat model cho tokenization

| Threat | Lỗ hổng | Kiểm soát |
|---|---|---|
| Token guessing | Token tuần tự/ngắn | CSPRNG, đủ không gian, authorization |
| Token enumeration | Lookup trả khác biệt quá rõ | Per-record checks, safe errors, rate monitoring |
| Cross-tenant lookup | Dùng token string mà thiếu tenant | Verified tenant/domain scope |
| Token substitution | Dùng token của record khác | Bind resource, data type, purpose |
| Unrestricted detokenize | Workload role quá rộng | Per-action least privilege |
| Vault admin abuse | Infra operator đọc toàn raw | Separation of duties, audited privileged ops |
| Linkage | Stable global token ở nhiều domain | Pairwise/domain-scoped tokens |
| Raw logging | Body/SQL/APM copy original | Log minimization, marker tests |
| Weak crypto | Key/nonce/algorithm sai | Approved crypto, KMS, review, tests |
| Key leakage | Key cùng ứng dụng hoặc log | Key isolation, rotation và access control |
| Stale authorization | Token vẫn dùng sau revoke | Fresh policy, cache invalidation |
| Restore resurrection | Backup cũ phục hồi mapping | Reconciliation before serving |
| Data overcollection | Token hóa field không cần | Purpose–field necessity matrix |
| Uncontrolled migration | Dual-read cũ vô hạn | Versioned rollout và revoke |
| Provider exposure | Gửi raw cho vendor không review | Data map, contract, recipient controls |
| Unauthorized join | Stable ID giúp profiling | Domain separation, access controls |
| Accidental capability | Ai có token cũng có raw | Explicit actor authentication/authorization |
| Backup key loss | Ciphertext không phục hồi hợp lệ | Tested key lifecycle và recovery |

### 25.1. Token lộ có nguy hiểm không?

Phụ thuộc semantics. Nếu token chỉ là opaque reference và detokenize yêu cầu identity/resource permission, lộ token có thể ít nghiêm trọng hơn lộ raw; nhưng vẫn có thể lộ liên kết hoặc hỗ trợ enumeration. Nếu token là bearer capability, rủi ro có thể cao hơn. Không tuyên bố “lộ token là vô hại”.

### 25.2. Một vault còn nguyên không có nghĩa dataflow an toàn

Raw có thể bị ghi ở capture, lỗi serialization, SDK, BI, DLQ hoặc partner. Threat model phải bao phủ **toàn bộ dataflow**, không chỉ mapping store.

### 25.3. Defense in depth

Tokenization kết hợp với identity/IAM, field-level policy, encryption, DLP, minimization, audit và lifecycle. Không coi một biện pháp đủ chống mọi tình huống.

## 26. Tokenization với BI, AI và dữ liệu phi cấu trúc

### 26.1. BI và stable identifiers

Một token ổn định có thể giúp join customer activity nhưng tạo khả năng theo dõi. Khi BI chỉ cần aggregate, hãy dùng **data product không cần per-person key**.

### 26.2. Small-group disclosure

Nếu BI group theo token và chỉ có một người trong nhóm, việc không có email không giúp tránh membership inference. Cần disclosure review cho kết quả.

### 26.3. RAG/AI tool

Một prompt builder có thể dùng token thay tên nhưng vẫn gửi raw support note chứa PII khác. Kiểm tra **retrieval scope, field allowlist, provider recipient và output**. Token không bảo đảm prompt anonymous.

### 26.4. Tool detokenization

AI tool không nên tự có quyền DETOKENIZE_ALL. Tool gateway phải xác minh actor, case, purpose, action và field scope; system prompt không phải enforcement boundary.

### 26.5. Free text

Redacting/tokenizing các email tìm được bằng pattern không đảm bảo bỏ tất cả định danh từ free text. Tùy rủi ro cần **human review, content classification, safer projection hoặc không đưa nội dung vào pipeline**.

### 26.6. Non-production

Tokenized test data vẫn có thể linkable nếu dùng mapping production. Ưu tiên **synthetic original và synthetic vault**, không dùng production token vault trong CI theo mặc định.

## 27. Policy-as-code và metadata mẫu

Một registry có thể mô tả domain/field/purpose, nhưng không thay runtime enforcement.

~~~yaml
policy_id: CONTACT_TOKENIZATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: customer_data_owner
approval_state: NEEDS_REVIEW
source:
  asset_id: commerce.customer_contact
  field: customer_email
  category: PERSONAL_CONTACT
  classification: CONFIDENTIAL
purpose:
  create_token_for:
    - ORDER_NOTIFICATION
    - APPROVED_SUPPORT_WORKFLOW
token_policy:
  model: VAULT_BACKED_RANDOM
  token_domain: ORDER_NOTIFICATION
  tenant_scoped: true
  global_cross_domain_join: false
  opaque_value_required: true
  random_source: CRYPTOGRAPHICALLY_SECURE
mapping:
  protect_raw_at_rest: true
  encryption_policy_ref: VAULT_ENCRYPTION_V1
  key_management_ref: APPROVED_KMS_POLICY
  mapping_access: VAULT_ONLY
operations:
  tokenize:
    identities: [approved_capture_workload]
  detokenize:
    identities: [approved_notification_workload]
    field_scope: [customer_email]
    record_scope: APPROVED_NOTIFICATION_OPERATION
    purpose_required: true
  bulk_detokenize: DENY_UNLESS_SEPARATELY_APPROVED
output:
  log_raw_value: false
  allowlist_field_projection: true
lifecycle:
  retention_policy_ref: CUSTOMER_CONTACT_RETENTION_V1
  revoke_on_workflow_end: true
  deletion_reconciliation_required: true
audit:
  include_raw_value: false
  include_policy_version: true
review_triggers:
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - NEW_FIELD
  - TOKEN_FORMAT_CHANGE
  - KEY_POLICY_CHANGE
  - RETENTION_CHANGE
  - NEW_DETOKENIZE_OPERATION
~~~

**NEEDS_REVIEW** là trạng thái chưa duyệt, không được coi là permission. Những enum và tên chính sách là minh họa; phải ánh xạ tới hệ thống và kiểm thử thật.

### 27.1. Phân biệt policy với bằng chứng

Có trường tokenize: true không chứng minh raw không còn ở logging/proxy. Cần test thực tế tại DB, API, broker, data lake, cache và exports.

### 27.2. Version là một phần semantics

Đổi normalized input, token domain, key version hoặc permitted recipient có thể làm token mang ý nghĩa khác. Version và migration phải được review.

## 28. Kiểm thử tokenization theo vòng đời

### 28.1. Test raw không lưu tại business store

~~~text
GIVEN a synthetic customer email is submitted for approved workflow
WHEN tokenization and order creation complete
THEN order store contains only allowed token reference
AND the raw email is absent from unapproved business tables
~~~

### 28.2. Test token không đoán được

~~~text
GIVEN many synthetic token issuance requests
WHEN tokens are generated
THEN token format and uniqueness constraints are validated
AND no sequential identifier pattern is intentionally used
~~~

Một sample test không chứng minh entropy của CSPRNG; cần review generator và cấu hình.

### 28.3. Collision-safe issuance

~~~text
GIVEN a synthetic token generator deliberately returns a collision
WHEN unique insert fails
THEN no mapping is overwritten
AND issuance retries safely within bounded limits
~~~

### 28.4. Cross-tenant detokenization

~~~text
GIVEN token_A belongs to tenant_A
WHEN workload_B requests detokenization under tenant_B
THEN access is denied without raw disclosure
~~~

### 28.5. Wrong domain

~~~text
GIVEN token belongs to SUPPORT domain
WHEN a DELIVERY-only workload presents the token
THEN no raw value is returned
~~~

### 28.6. Purpose mismatch

~~~text
GIVEN email token is issued for notification
WHEN analytics workload requests raw email for profiling
THEN detokenization is denied
~~~

### 28.7. Token substitution

~~~text
GIVEN caller is authorized for order_A
WHEN it presents a token associated with order_B
THEN resource-to-token relation is verified
AND raw order_B value is not disclosed
~~~

### 28.8. Wrong action

~~~text
GIVEN actor has READ_TOKEN permission
WHEN it calls DETOKENIZE_CONTACT or BULK_EXPORT
THEN access is denied
~~~

### 28.9. Empty/malformed token

~~~text
GIVEN a malformed or unknown token
WHEN vault lookup runs
THEN safe error is returned
AND no sensitive existence metadata is leaked
~~~

### 28.10. Rate limit not authorization

~~~text
GIVEN an actor is not assigned to the resource
WHEN it sends only one request
THEN access is denied even below rate limit
~~~

### 28.11. Audit/log privacy

~~~text
GIVEN synthetic input contains FAKE_PRIVACY_MARKER_EMAIL_A
WHEN tokenize succeeds, fails and retries
THEN raw marker does not appear in unauthorized log/APM/DLQ sinks
~~~

### 28.12. Concurrency và idempotency

~~~text
GIVEN two same-operation requests arrive concurrently
WHEN both use an approved idempotency reference
THEN mapping consistency holds
AND no accidental overwrite or uncontrolled alias occurs
~~~

### 28.13. Expiry và revoke

~~~text
GIVEN token expires or is revoked at T
WHEN operation occurs at or after T
THEN prohibited token use fails
AND stale cache does not bypass lifecycle decision
~~~

### 28.14. Key rotation

~~~text
GIVEN mapping ciphertext uses old approved key version
WHEN planned key rotation completes
THEN authorized lookup still works in supported migration window
AND no plaintext is written to unapproved storage
~~~

### 28.15. Reissue token

~~~text
GIVEN old token is replaced under a migration plan
WHEN migration window closes
THEN old token is rejected
AND references/aliases follow approved lifecycle rules
~~~

### 28.16. Multi-purpose deletion

~~~text
GIVEN delivery purpose is closed
AND another approved purpose needs only a separate field
WHEN lifecycle runs
THEN expired delivery token is restricted/revoked
AND only still-justified data remains usable
~~~

### 28.17. Legal hold

~~~text
GIVEN mapping is within an active approved scoped hold
WHEN deletion worker evaluates it
THEN conflicting purge is blocked
AND raw access remains restricted by the case policy
~~~

### 28.18. Backup restore

~~~text
GIVEN snapshot contains a token mapping revoked after backup
WHEN vault is restored in isolated environment
THEN current revoke/deletion policy is reconciled
BEFORE normal detokenization access resumes
~~~

### 28.19. Partner recipient

~~~text
GIVEN token is scoped to Partner A's approved task
WHEN Partner B requests it
THEN the token cannot be used to read raw data
~~~

### 28.20. AI tool

~~~text
GIVEN an AI assistant has READ_TICKET_SUMMARY only
WHEN it requests detokenization of unrelated payment/contact data
THEN the tool gateway denies access
~~~

### 28.21. Positive scenario

~~~text
GIVEN approved notification workload and valid token
AND correct tenant, purpose, resource and session
WHEN notification is sent
THEN only necessary contact data is used at approved boundary
AND unnecessary raw copies are not created
~~~

### 28.22. Test scope rất quan trọng

Test một controller không chứng minh database direct access, another API, batch export, backup, vendor hoặc log sink đều an toàn. Mỗi PASS phải ghi **điểm thực thi, data fixture, policy version và những nơi chưa được kiểm tra**.

## 29. Metrics và giám sát

| Metric | Mục đích |
|---|---|
| Token issuance count by purpose | Nhận ra việc token hóa vượt nhu cầu |
| Detokenization rate by workload | Phát hiện quyền dùng raw bất thường |
| Deny reasons | Phát hiện cross-tenant, purpose mismatch |
| Bulk detokenization requests | Nhận diện mở rộng scope |
| Tokens without domain/owner | Kiểm tra policy completeness |
| Global token reuse | Theo dõi nguy cơ linkability |
| Raw field egress findings | Phát hiện bản rõ qua sink khác |
| Mapping lifecycle backlog | Token hết hạn chưa xử lý |
| Revocation propagation lag | Cache/replica còn quyền cũ? |
| Deletion verification coverage | Adapter nào đã xác minh |
| Vault/key availability | Resilience và safe fallback |
| Key rotation coverage | Mapping nào còn key version cũ |
| Unreviewed new recipients | Ngăn chia sẻ ngoài purpose |
| Audit raw-marker findings | Log có dữ liệu thừa? |
| Provider evidence gaps | Bản copy ngoài chưa xác minh |
| Restore reconciliation success | Backup có làm sống lại token? |

### 29.1. Không log token để làm metric label

Token đầy đủ có thể tạo high-cardinality label, correlation key hoặc bí mật. Dùng aggregate metric theo domain/workload/purpose và mã lỗi.

### 29.2. Deny tăng chưa chắc có tấn công

Có thể do client lỗi, policy drift, key rotation hoặc assignment thay đổi. Monitor với threat model và xem false positives.

## 30. Case study: Order Platform và thanh toán/giao hàng

### 30.1. Bối cảnh

Order Platform có Checkout, Order Service, Notification, Delivery Partner, Payment Provider, Support, BI, Logs/APM, Redis, Broker, Backup và Test.

Nguồn dữ liệu giả:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_method_reference
order_status
support_note
completed_at
~~~

### 30.2. Thiết kế ban đầu có vấn đề

- OrderEntity lưu cả email, phone, address và payment reference bản rõ ở nhiều service.
- Event OrderCreated gửi toàn customer profile.
- BI dùng SELECT *.
- Delivery Partner nhận mọi address rồi lọc trên hệ của họ.
- APM ghi request body.
- Một API detokenize nội bộ chỉ kiểm tra token string.
- Backup có mapping cũ và quyền detokenize của service đã revoke.

### 30.3. Thiết kế mục tiêu

~~~mermaid
flowchart TD
    A["Checkout trusted capture"] --> B["Necessity/field validation"]
    B --> C["Scoped tokenization"]
    C --> V[("Encrypted vault + policy")]
    C --> O["Order reference only"]
    O --> D["Active delivery workflow"]
    D --> P["Assignment + purpose + tenant"]
    P --> V
    V --> G["Minimal delivery contact"]
    O --> BI["Approved aggregated reporting"]
    O --> N["Notification via controlled contact operation"]
    B --> Pay["Provider-specific payment flow"]
    V --> L["Lifecycle/revoke/delete/backup"]
~~~

### 30.4. Contact token

Order Service giữ reference thay cho raw contact. Notification thực hiện operation trong trusted boundary, có thể **send-on-behalf** mà Order Service không nhận email.

### 30.5. Delivery token

Partner chỉ nhận dữ liệu cần cho **đúng đơn được giao**. Khi assignment kết thúc hoặc đổi partner, quyền detokenize cũ phải bị thu hồi theo model xác định.

### 30.6. Payment

Payment reference có thể do provider phát hành với scope riêng. Không mặc định payment token có thể dùng như customer ID hoặc được chia cho BI. Các nghĩa vụ về dữ liệu thanh toán cần được đánh giá theo hệ thống/provider thực.

### 30.7. BI

BI chỉ cần count theo nhóm/tuần nên dùng aggregated view, không phát hành stable customer token cho mọi analyst. Nếu cần dedup theo khách trong một domain đã duyệt, đánh giá linkability và output disclosure.

### 30.8. Service account và detokenization

Một Notification Service chỉ cần permission liên quan notification. Vault admin quản lý infrastructure không tự được bulk detokenize payment/contact.

### 30.9. Restore

Snapshot trước revoke có thể chứa mapping cũ. Trong DR, restore vào vùng cô lập, reconcile token state, policy và deletion ledger, kiểm tra key versions rồi mới mở detokenization.

### 30.10. Đo hiệu quả thực

Đánh giá raw data có còn ở Order DB, BI, broker, log, exports và vendor không; không đo thành công chỉ bằng số lượng token phát hành.

## 31. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Token = anonymous” | Linkability/re-identification | Review pseudonymization và context |
| “Token = encryption” | Nhầm kiến trúc key/vault | Phân biệt mapping và crypto |
| Hash email là token an toàn | Low-entropy dictionary attack | Threat model, HMAC/domain hoặc vault phù hợp |
| Dùng token chung mọi hệ thống | Theo dõi xuyên purpose | Domain/pairwise tokens |
| Token tuần tự | Dễ đoán/enumerate | CSPRNG, đủ không gian |
| Chỉ cần token khó đoán | Không kiểm tra quyền | Per-actor/resource/purpose auth |
| Ai giữ token cũng detokenize | Raw exposure rộng | Permission tách biệt |
| Raw vẫn trong OrderEntity | Tokenization hình thức | DTO/projection và raw data map |
| Token hóa dữ liệu không cần thu | Overcollection | Necessity trước tokenize |
| Token hóa toàn JSON | Bắt buộc hoàn nguyên quá rộng | Field-level scope |
| Token hóa free text bằng regex là đủ | Bỏ sót PII | Detection/review/omit |
| Đưa raw vào request log | Lộ trước tokenize | Ingress/log controls |
| Dùng Base64 là encryption | Không bảo mật | Approved AEAD/key management |
| Nonce/key reuse sai | Làm yếu bảo vệ ciphertext | Crypto review/library |
| Key rotation = token reissue | Migration sai | Tách hai lifecycle |
| Giữ token cũ vô hạn | Scope cũ còn dùng | Revoke/migration window |
| Dùng token từ tenant A ở tenant B | Cross-tenant leak | Trusted tenant/domain scope |
| Chỉ gọi vault theo token string | Token substitution | Bind resource/field/action |
| Không có unique constraint | Collision overwrite | Atomic insert/retry |
| Không có idempotency | Alias không kiểm soát | Request-scope dedupe |
| Token còn thì giữ raw mãi | Over-retention | Purpose lifecycle |
| Revoke token là đã xóa | Mapping/copies vẫn còn | Deletion workflow |
| Xóa vault row là xóa mọi data | Logs/partner/backup còn | Copy inventory, evidence |
| Restore xong mở API ngay | Token cũ hồi sinh | Lifecycle reconciliation |
| Cache raw để tăng tốc vô hạn | Phá minimization | TTL/rights/encryption |
| Vault lỗi thì lưu plaintext | Fail-open | Safe fallback |
| Bật tokenization là PCI compliant | Compliance phụ thuộc toàn scope | Đánh giá tiêu chuẩn và provider |
| Test API 200 là đủ | Log/BOLA không phát hiện | Negative tests và dataflow |
| Dùng vault production trong CI | Tạo nguy cơ dữ liệu thật | Synthetic test vault |

## 32. Bài tập thực hành: thiết kế tokenization end-to-end

**Tình huống:** Một nền tảng có Orders DB, Payment Provider, Delivery Partners A/B, BI, Notification, Support và AI Assistant. OrderCreated event đang phát raw email, phone, address. Partner muốn nhận reference để xử lý nhiệm vụ, BI cần thống kê.

### 32.1. Bài toán

1. Phân loại từng field và xác định purpose/necessity.
2. Chọn trường **không thu**, trường **chỉ giữ tại nguồn**, trường có thể **tokenize**, trường chỉ **aggregate**.
3. Vẽ trust boundaries và data map gồm log, broker, cache, backup, provider.
4. Chọn token model cho customer reference, notification và delivery.
5. Xác định token nào stable trong domain, token nào per-order/recipient.
6. Thiết kế vault metadata và schema với tenant, domain, ciphertext, key version, lifecycle.
7. Đề xuất **trusted identity, action, purpose, record scope** cho tokenize/detokenize.
8. Thiết kế contract của Delivery Partner A; chứng minh B không đọc được.
9. Viết quy tắc khi assignment đổi và token cũ hết quyền.
10. Mô tả mã hóa mapping, quản lý khóa và key rotation.
11. Thiết kế token reissue khi đổi provider hoặc giảm linkability.
12. Kiểm tra failure paths, idempotency và collision.
13. Xác định retention/xóa cho original, aliases, token và copies.
14. Thiết kế DR restore với revoke/deletion reconciliation.
15. Viết ít nhất tám negative tests và ba positive tests.
16. Đưa ra metrics, audit evidence và residual risks.

### 32.2. Một policy exercise

~~~text
Subject: approved_delivery_partner_A
Action: DETOKENIZE_DELIVERY_DESTINATION
Scope:
    tenant_A
    assigned active shipments of partner_A
    approved destination field only
Purpose:
    PHYSICAL_DELIVERY
Constraints:
    grant not expired
    no bulk export
    safe audit
    no onward sharing outside approved task

DENY:
    partner_B's tokens
    tokens of another tenant/domain
    payment reference
    inactive assignment
    unknown token/expired grant
~~~

### 32.3. Một bộ Gherkin

~~~gherkin
Feature: Scoped tokenization and detokenization

  Scenario: Token cannot be detokenized across tenants
    Given token X is issued in tenant A
    When workload B requests its raw value in tenant B
    Then the request is denied
    And no raw value is returned

  Scenario: Token does not grant permission by possession
    Given a support worker sees a delivery token
    But does not have an active delivery assignment
    When it requests detokenization
    Then the request is denied

  Scenario: Raw contact does not enter reporting
    Given an approved order includes a synthetic contact marker
    When nightly reporting executes
    Then only reviewed aggregate fields are released
    And no raw contact marker appears in the output

  Scenario: Old token cannot be used after revocation
    Given token X is revoked at time T
    When a client tries to use X after T
    Then the prohibited operation is denied
~~~

### 32.4. Tiêu chí nghiệm thu

- Source/dataflow inventory và purpose–field matrix.
- Token domain/recipient/tenant design và rationale.
- Vault policy, encryption/key handling và IAM.
- Contract/API/SQL projection không raw ngoài scope.
- Logs, event, BI, cache và export tests với synthetic markers.
- Lifecycle/revoke/rotation/restore test.
- Backup/copy inventory và deletion evidence.
- Giới hạn đã biết và owner của phần chưa kiểm tra.

## 33. Checklist triển khai Tokenization

- [ ] Đã xác định purpose và necessity trước khi token hóa.
- [ ] Field/category/sensitivity/owner và data map được kiểm kê.
- [ ] Dữ liệu không cần không được thu chỉ để tạo token.
- [ ] Chọn mô hình vault/provider/format theo nhiệm vụ cụ thể.
- [ ] Phân biệt data token với access token, hash và encryption.
- [ ] Không coi token/pseudonym là anonymous mặc định.
- [ ] Stable token chỉ được dùng trong scope cần linkage.
- [ ] Có tenant/domain/recipient separation khi phù hợp.
- [ ] Random token dùng CSPRNG và unique collision handling.
- [ ] Token khó đoán không thay authorization per actor/resource/action.
- [ ] Mapping được bảo vệ bằng encryption và key management.
- [ ] Không tự chế cipher hoặc dùng encoding làm bảo mật.
- [ ] Mỗi crypto key version có lifecycle, audit và recovery plan.
- [ ] Token issuance, detokenize, bulk export và key admin là quyền tách biệt.
- [ ] Detokenization kiểm tra purpose, identity, tenant, domain và record relation.
- [ ] Server trả field projection tối thiểu, không raw entity.
- [ ] Trường hợp không cần raw có thể dùng aggregate/derived output.
- [ ] Ingress, logs, APM và error responses không giữ raw ngoài nhu cầu.
- [ ] Tokens không bị log rộng khi chúng có thể linkable/capability.
- [ ] Broker/DLQ, BI, ETL, cache và file export được kiểm soát.
- [ ] Có idempotency, timeout, retry và vault failure safe fallback.
- [ ] Rate limits bổ sung nhưng không thay authorization.
- [ ] Mapping có trạng thái ACTIVE/RESTRICTED/REVOKED/EXPIRED phù hợp.
- [ ] Reissue token tách khỏi key rotation.
- [ ] Migration window và alias retention được giới hạn.
- [ ] Retention của original, mapping, token và downstream copies được quản lý.
- [ ] Legal hold được đánh giá đúng scope, không mở rộng raw access.
- [ ] Deletion không chỉ xóa vault row hay revoke token.
- [ ] Backup restore reconcile current revoke/deletion/permission state.
- [ ] Test dùng synthetic fixtures/vault, không production PII mặc định.
- [ ] Có negative tests cross-tenant, wrong-purpose, wrong-record, wrong-action.
- [ ] Có tests collision, idempotency, token guessing, revoke, restore, logs.
- [ ] Có positive tests cho workflow hợp lệ.
- [ ] Có owner, policy version, metrics, audit evidence và residual risks.
- [ ] Thay field, recipient, provider, key/token domain hay retention kích hoạt re-review.

**Ghi nhớ:** **Tokenization** giúp **thay bản rõ bằng tham chiếu có kiểm soát** để giảm lan truyền dữ liệu nhạy cảm. Bảo vệ thật sự phụ thuộc vào **chọn đúng dữ liệu cần token hóa, domain separation, vault/crypto an toàn, quyền detokenize theo subject–resource–purpose–action, giới hạn raw ở downstream và vòng đời token/mapping/bản sao**. Đừng nhầm token với encryption hoặc anonymity; hãy đo kết quả bằng **raw egress giảm, phạm vi quyền thu hẹp, retention/xóa có evidence và kiểm thử chống truy cập sai**, không chỉ số lượng token đã phát hành.
