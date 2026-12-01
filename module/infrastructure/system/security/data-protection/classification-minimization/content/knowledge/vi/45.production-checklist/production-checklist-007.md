# Đã tối giản field thu thập

## Mục tiêu học tập

Sau bài **Đã tối giản field thu thập**, người học có thể:

- Giải thích ý nghĩa của một tiêu chí **production readiness checklist**: không chỉ có tài liệu tuyên bố data minimization, mà phải **chứng minh từng field được thu thập đều cần thiết cho mục đích đã xác định, đúng thời điểm, đúng đối tượng và được giới hạn ngay tại điểm thu nhận**.
- Phân biệt **field được hiển thị**, **field client gửi**, **field server chấp nhận**, **field ghi vào database**, **field SDK/analytics/log ghi ngầm** và **field truyền tiếp cho bên thứ ba**; xác định vị trí nào mới là bằng chứng về việc “đã tối giản”.
- Tạo **field inventory và purpose–field matrix** với business owner, category/classification, source, mandatory/optional, necessity rationale, derived alternatives, tenant/recipient scope, retention, processing state và review version.
- Phân biệt field **thực sự bắt buộc để vận hành chức năng**, field **chỉ thuận tiện cho kỹ thuật**, field **không nên thu thập**, field **điều kiện**, field **có thể suy ra cục bộ** và **field phải thu muộn hơn** trong user journey.
- Thực hành review web form, mobile SDK, Spring Boot API, GraphQL, event/message, analytics trackers, support ticket attachments, unstructured text, third-party widgets, model prompts và background telemetry để phát hiện **thu thập thừa/hệ quả bất ngờ**.
- Thiết kế cơ chế **allowlist tại server**, DTO validation, schema contracts, conditional fields, purpose checks, defaults an toàn, event schemas và kiểm soát không cho client gửi **mass-assignment/overposting** làm mở rộng dữ liệu được lưu.
- Xây dựng chiến lược **collect later, derive rather than collect, optional instead of mandatory, aggregate where appropriate, minimize precision, avoid free text** mà vẫn bảo đảm khả năng sử dụng sản phẩm và chất lượng dữ liệu.
- Đánh giá mối liên hệ với **data classification, purpose limitation, legal/privacy review, consent, retention, deletion, logging, backups, copies, test data và sharing** nhưng không nhầm việc masking/encryption/retention với việc đã tối giản ngay lúc thu thập.
- Viết các ví dụ **YAML, JSON, SQL/PostgreSQL, Java/Spring Boot, Mermaid**, thiết kế test case/negative assertions, schema-diff gates, release criteria và measurement nhằm kiểm chứng kiểm soát thực tế.
- Thiết lập cơ chế **field change governance**: trường mới, SDK update, vendor script, analytics event hoặc AI tool không được âm thầm mở rộng dữ liệu thu thập sau lần sign-off ban đầu.
- Xử lý khi phát hiện overcollection trong production: xác định dữ liệu/scope/copies, containment, điều chỉnh producer/server, retention/remediation/deletion theo thẩm quyền, bằng chứng khắc phục và cách báo cáo chính xác phạm vi đã kiểm chứng.

Bài thuộc chương **Checklist production** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module dạy cách **kiểm kê, gắn nhãn dữ liệu, xác định mục đích xử lý, hạn chế thu thập/chia sẻ, thực hiện masking, retention, deletion và bảo vệ log, bản sao, dữ liệu test** trong toàn vòng đời. Câu hỏi trọng tâm của checklist là:

> **“Với từng field hiện được hệ thống nhận hoặc tạo từ hoạt động thu thập, tổ chức có thể giải thích vì sao cần field đó, chứng minh chỉ thu trong đúng trường hợp cần thiết, và xác nhận không có đường thu thập thừa ở API/SDK/analytics/log/vendor hay không?”**

**Lưu ý:** Ví dụ trường dữ liệu, phân loại nhãn, hạn mức và thời hạn trong bài là minh họa kỹ thuật. Nghĩa vụ pháp lý, điều kiện sử dụng consent và thời hạn lưu trữ phụ thuộc luật, hợp đồng, jurisdiction và cách xử lý cụ thể; cần trao đổi privacy/legal và data owner theo chính sách tổ chức. Nội dung không chứng nhận một hệ thống production cụ thể đã đạt.

## 1. “Đã tối giản field thu thập” nghĩa là gì?

**Field minimization tại collection boundary** nghĩa là mỗi trường dữ liệu đi vào hệ thống chỉ được thu khi có **mục đích hợp lệ, cụ thể và có thể chứng minh tính cần thiết/tương xứng**, trong phạm vi đối tượng, độ chính xác, thời điểm và thời gian xử lý hợp lý.

Ví dụ ứng dụng giao hàng có màn hình nhận địa chỉ:

- **Cần khi giao hàng:** địa chỉ nhận, số liên hệ giao hàng theo nghiệp vụ đã phê duyệt.
- **Có điều kiện:** hướng dẫn tìm nhà khi người nhận thực sự cần bổ sung.
- **Không mặc định cần:** ngày sinh, nghề nghiệp, tổng thu nhập, sở thích quảng cáo.
- **Có thể derive:** vùng giao hàng từ địa chỉ thay vì hỏi người dùng nhập thêm mã vùng trùng lặp.
- **Có thể trì hoãn:** thông tin hóa đơn chỉ hỏi khi người dùng chọn xuất hóa đơn.
- **Tránh free text không kiểm soát:** trường ghi chú có thể vô tình nhận thông tin nhạy cảm.

Tối giản không có nghĩa “xóa tất cả field” hoặc “chỉ còn một field”. Mục tiêu là **không thu quá điều kiện thực tế của từng processing activity** và có bằng chứng kỹ thuật/nghiệp vụ cho quyết định.

### 1.1. Collection không chỉ là một form

Field có thể được thu qua:

- HTTP body, query parameters, headers, cookies.
- Mobile/web SDK tự động lấy device IDs, location, telemetry.
- Analytics/autocapture và third-party pixels.
- OCR từ ảnh tài liệu, email parser, file upload.
- Event broker/CDC/partner webhooks.
- Customer support/CRM import.
- Database trigger/generated columns.
- Logging/tracing/error snapshots.
- AI chat/tool retrieval, prompts, output capture.
- Browser storage, session replay, client crash reports.

Chỉ xem UI form sẽ bỏ sót phần lớn các đường này.

### 1.2. Collection, storage và sharing là các cổng khác nhau

Một field có thể **được gửi tới API nhưng bị server bỏ qua**; đó vẫn là một lần payload đi qua mạng/gateway và có thể nằm trong logs. Một field không ghi DB nhưng được APM capture hoặc vendor nhận vẫn là hoạt động thu/xử lý. Cần review:

```text
User / device / vendor
    → client SDK and local state
    → network / CDN / API gateway
    → controller / serializer / validation
    → service / business rules
    → database / cache / queue
    → logs / APM / analytics / SaaS / AI
    → backup / export / derived data
```

**Giới hạn ở từng cổng** và đo actual payload/flows; không chỉ hỏi schema database có cột đó hay không.

### 1.3. “Không hiển thị” không đồng nghĩa “không thu”

HTML hidden inputs, browser cookies, device fingerprinting code, GraphQL field selection, mobile permission declarations và background events có thể thu dữ liệu mà người dùng không nhìn thấy trên form. Audit phải kiểm từ code, runtime và vendor configuration.

### 1.4. “Đã mã hóa/mask” chưa phải minimization

Encryption, masking, tokenization hay pseudonymization bảo vệ/giảm nhận diện một phần nhưng không chứng minh **lý do phải nhận dữ liệu gốc ban đầu**. Nếu chức năng không cần ngày sinh, phương án tốt hơn thường là **không hỏi và không nhận ngày sinh**, thay vì lưu mã hóa.

## 2. Mức độ hoàn thành của checklist

Không nên dùng một ô `minimized=true` đại diện mọi data product. Có thể sử dụng các trạng thái minh bạch:

| Trạng thái | Ý nghĩa | Có được đánh dấu hoàn tất? |
|---|---|---|
| `NOT_REVIEWED` | Chưa có review fields/flows | Không |
| `INVENTORIED` | Đã liệt kê known fields và sources | Chưa |
| `NECESSITY_DOCUMENTED` | Đã có purpose, rationale, owner | Chưa |
| `DESIGN_MINIMIZED` | Data contract/DTO/SDK config đã giảm | Chưa |
| `ENFORCED_IN_TEST` | Synthetic negative tests đã chạy trong scope | Chưa tự chứng minh prod |
| `OBSERVED_IN_PRODUCTION_SCOPE` | Runtime evidence về actual collection đã đối chiếu | Có thể pass cho scope đó nếu các gate khác đạt |
| `PARTIAL_GAPS_OPEN` | Một số field/sink/copy chưa giải quyết | Không full PASS |
| `EXCEPTION_ACCEPTED_WITH_EXPIRY` | Residual risk được chấp nhận đúng authority | Không đồng nghĩa minimization đạt |
| `UNVERIFIED_SOURCE` | Không kiểm được một nguồn cần thiết | Không |
| `VERIFIED_IN_SCOPE` | Tất cả required criteria trong phạm vi, thời điểm, phiên bản đã đạt | Có, nhưng không suy toàn tổ chức |

### 2.1. Điều kiện tối thiểu để ký check

Đối với một data product/release/version xác định:
1. Có field inventory đầy đủ trong known collection boundaries.
2. Mỗi field có necessity/purpose statement và named owner.
3. Field không cần/không đúng thời điểm đã bị loại hoặc trì hoãn.
4. Các điều kiện conditional/optional được enforce server-side.
5. Không có hidden automatic collection ngoài contract hoặc có finding riêng.
6. Phạm vi định danh/granularity và free text được giảm hợp lý.
7. Client/API/SDK/analytics/partner payloads được kiểm chứng.
8. Safe logging/observability không giữ bản copy raw không cần thiết.
9. Schema/API/SDK drift triggers được cấu hình và test.
10. Có bằng chứng, owner, limitation và thời điểm re-review.

### 2.2. Checklist không thay phê duyệt legal/purpose

Một field có thể cần thiết để thực hiện chức năng nhưng vẫn có yêu cầu riêng về lawful processing, notices, rights hoặc sensitive data. Engineering chứng minh technical necessity; business/data owner và privacy/legal có quyết định theo authority. **Necessity là điều kiện riêng**, không đồng nhất với việc chỉ có consent checkbox.

### 2.3. Cần positive và negative evidence

- **Positive:** Khi chọn giao hàng, server nhận đúng địa chỉ/số liên hệ phù hợp.
- **Negative:** Khi chỉ xem catalogue, không gửi ngày sinh/địa chỉ.
- **Negative:** Khi chọn không xuất hóa đơn, không thu thông tin hóa đơn.
- **Negative:** SDK upgrade không tự thu thêm advertising ID.
- **Negative:** Field lạ trong JSON không được mass-assigned và không xuất vào logs.

Một test submit thành công chưa chứng minh thiếu overcollection.

## 3. Field inventory: đơn vị nhỏ nhất của đánh giá

### 3.1. Mẫu inventory

| Thuộc tính | Câu hỏi |
|---|---|
| `data_product_ref` | Dữ liệu thuộc sản phẩm/hoạt động nào? |
| `field_path` | Đường dẫn chính xác, kể cả nested/array keys? |
| `source_ref` | User, device, SDK, vendor, derived, auto-capture? |
| `business_owner` | Ai chứng minh necessity? |
| `purpose_ref` | Mục đích cụ thể nào yêu cầu field? |
| `necessity_ref` | Tác vụ nào không thể chạy đúng nếu thiếu field? |
| `required_when` | Bắt buộc trong điều kiện nào? |
| `sensitivity/classification` | Personal/contact/credential/financial/derived/unknown? |
| `precision/granularity` | Exact hay zone/bucket/pseudonym? |
| `collection_time` | Lúc đăng ký, đặt hàng, phát sinh support, duyệt invoice? |
| `recipient_scope` | Service/operator/vendor nào cần? |
| `retention_ref` | Khi nào bắt đầu/được xóa, exceptions? |
| `sink_paths` | DB, logs, APM, queue, cache, backup, BI, SaaS? |
| `alternatives` | Derive/aggregate/calculate-later/local processing? |
| `review_evidence` | Tests, mapping/version, owner decision, runtime events? |
| `state` | Required/conditional/remove/unknown/exception? |

### 3.2. Ví dụ field-by-field

| Field | Chức năng | Quyết định | Lý do |
|---|---|---|---|
| `recipient_name` | Giao hàng | CONDITIONAL/REQUIRED theo flow | Gọi đúng người nhận |
| `delivery_address` | Giao hàng vật lý | REQUIRED khi đặt giao | Không cần khi chỉ đọc thông tin sản phẩm |
| `recipient_phone` | Liên hệ giao hàng | CONDITIONAL theo model vận hành | Có thể có phương án contact relay tùy hệ |
| `user_birth_date` | Giao hàng tiêu chuẩn | REMOVE | Không chứng minh cần |
| `preferred_ad_category` | Checkout | REMOVE | Không phục vụ checkout |
| `invoice_tax_id` | Yêu cầu hóa đơn | COLLECT_LATER_CONDITIONAL | Chỉ khi yêu cầu phát hành hóa đơn |
| `device_ad_id` | Mở app | REMOVE nếu không có purpose phù hợp | SDK không được tự auto-collect |
| `route_zone` | Tính phí giao | DERIVE_IF_POSSIBLE | Tránh hỏi trùng field |
| `delivery_note` | Hướng dẫn giao | OPTIONAL_WITH_GUARDS | Free text có thể nhận dữ liệu nhạy cảm |
| `request_raw_body` | Debug lỗi | DO_NOT_COLLECT_BY_DEFAULT | Dùng reason/trace metadata |

**Lưu ý:** Bảng chỉ là phương án giả định, không khẳng định tất cả dịch vụ giao hàng đều cần hay không cần một field cụ thể.

### 3.3. Field path nên canonical

Tránh ghi `address` chung chung khi thực tế có:
- `delivery.address.street`.
- `billing.address.street`.
- `profile.known_addresses[*].street`.
- `analytics.address_search_text`.
- `debug.raw_payload.address`.

Các field này có purpose, audience, retention và sao chép khác nhau.

### 3.4. Không bỏ qua auto-generated/default fields

Framework/DB/SDK có thể tạo `user_agent`, `client_ip`, `device_id`, `session_id`, `referrer`, `location_accuracy`, `created_by`, `event_properties`. Chúng cần inventory tương ứng nếu được capture/persist/chia sẻ, dù không xuất hiện trong form.

### 3.5. Unknown không bị đếm là không cần

Trường không biết ý nghĩa thì không được tùy tiện xóa phá nghiệp vụ, cũng không được giữ vô thời hạn. Đánh dấu `NECESSITY_UNKNOWN`; yêu cầu owner xác minh, scope restrictions trong lúc chờ và release gate theo risk.

## 4. Purpose–field matrix: chứng minh cần thiết

### 4.1. Purpose phải cụ thể

“Improve user experience”, “analytics” hoặc “future development” không đủ chi tiết để một field nhạy cảm mặc nhiên hợp lý. Một purpose statement tốt xác định:
- Hoạt động/hành động của người dùng.
- Dữ liệu đầu vào và output.
- Actor/service/recipient.
- Điều kiện kích hoạt.
- Không có field thì chức năng không đạt điều gì.
- Có phương án ít dữ liệu hơn không.
- Khi nào không còn cần.

### 4.2. Ma trận dùng nhiều mục đích

| Field | Đăng ký tài khoản | Giao hàng | Xuất hóa đơn | Support | Phân tích aggregate |
|---|---|---|---|---|---|
| Email | MAY_REQUIRE theo login design | Không tự mặc định | Có thể conditional | Case contact channel | Không raw |
| Số điện thoại | Conditional | Có thể conditional | Không tự mặc định | Case-specific | Không raw |
| Địa chỉ giao | Không | Khi đặt giao | Không đủ cho billing | Chỉ khi case liên quan | Chỉ vùng tổng hợp nếu cần |
| Tax ID | Không | Không | Conditional | Chỉ case invoice | Không raw |
| Device advertising ID | Không mặc định | Không | Không | Không | Chỉ nếu purpose review thực sự cần |
| Support note | Không | Không mặc định | Không | Khi case mở | Hạn chế, tránh raw |
| Delivery zone | Không | Có thể derive | Không | Có thể cần theo case | Aggregation |
| Payment token | Không | Chỉ payment integration liên quan | Không dùng như Tax ID | Không default | Không |

### 4.3. Một field có nhiều purpose không có quyền dùng tùy ý

Nếu email được thu cho transactional notification, việc dùng để marketing/AI training/third-party analytics là **separate processing activity** cần review mục đích, yêu cầu và recipient. “Đã có sẵn” không phải necessity rationale.

### 4.4. Bắt buộc với hệ thống ≠ bắt buộc với người dùng

Một library bắt `user.birthDate` không có nghĩa business cần thu birthDate; có thể cần thay schema/library hoặc chọn giá trị derived/test-only phù hợp nếu thật sự không cần. Không yêu cầu người dùng cung cấp thông tin nhạy cảm để thỏa code chưa thiết kế tối giản.

### 4.5. Rationale có thể bị hết hạn

Một field từng cần cho provider cũ nhưng provider mới không sử dụng. Review khi thay vendor, user journey, schema hay feature flag. Không giữ field vĩnh viễn vì một Jira ticket từ nhiều năm trước.

## 5. Phân loại quyết định giữ, bỏ, trì hoãn hoặc suy ra

### 5.1. Decision taxonomy

| Quyết định | Khi áp dụng | Example |
|---|---|---|
| `REQUIRED_IN_CONTEXT` | Không có field thì chức năng hiện tại không thực hiện đúng | Địa chỉ cho đơn giao tận nhà |
| `CONDITIONAL_REQUIRED` | Chỉ khi một nhánh nghiệp vụ có thật | Tax ID khi yêu cầu hóa đơn |
| `OPTIONAL_USER_CHOICE` | Không ép cung cấp để dùng core service | Ghi chú tự chọn |
| `DERIVE_AT_USE_TIME` | Suy ra từ input ít nhạy cảm hơn | Zone từ postal code |
| `COLLECT_LATER` | Chỉ cần ở bước tiếp theo | Shipping address sau khi chọn delivery |
| `COARSEN_AT_SOURCE` | Chỉ cần xấp xỉ | Vùng thay GPS chính xác |
| `LOCAL_ONLY` | Xử lý trên thiết bị, không gửi server nếu không cần | UI language presentation |
| `REMOVE` | Không chứng minh necessity | Birthday cho form xem catalogue |
| `REVIEW_UNKNOWN` | Chưa có evidence / owner | SDK opaque field |
| `EXCEPTION_REQUIRES_REVIEW` | Có rủi ro còn lại và necessity đặc biệt | Production fraud signals |

### 5.2. Ưu tiên loại bỏ trước khi mask

Nếu không cần field, **không hỏi, không gửi, không lưu**. Nếu cần đúng một phần, thu mức thông tin thấp hơn. Chỉ khi không thể tránh thu thì áp thêm masking/encryption/access/retention.

### 5.3. Derive không tạo shadow data mới

Từ địa chỉ suy vùng và lưu cả full address lẫn zone chỉ vì “tiện” có thể tăng copies; cần xem zone có thể tính khi dùng hoặc xóa khi không còn need. Derived data vẫn có classification/retention/copy obligations.

### 5.4. Collect-later không được dùng để che tăng thu

Hỏi birth date ở trang tiếp theo không tự hợp lý hơn hỏi ở đăng ký. **Thời điểm phù hợp chỉ là một chiều**, phải có necessity riêng và information notice/privacy review.

### 5.5. Tối giản precision

Ví dụ:
- Hệ chỉ cần **tỉnh/thành** để dự báo nhu cầu thì không cần GPS lat/long chính xác.
- Chỉ cần **nhóm tuổi** cho tính năng đã được review, có thể không cần ngày sinh chính xác.
- Chỉ cần **trạng thái đã xác minh** từ service tin cậy thay vì giữ raw ID document.
- Chỉ cần **delivery token** cho đối tác thay vì full account profile.

Nhưng coarsening cần test accuracy/usefulness và inference risks; dữ liệu địa lý vẫn có thể định danh khi kết hợp.

## 6. Collection boundary: kiểm đúng nơi dữ liệu đi vào

### 6.1. Sơ đồ dữ liệu thu thập

```mermaid
flowchart TD
    A[User and device] --> B[Web/mobile form and SDK]
    C[Partner webhook / imported file] --> D[API gateway]
    B --> D
    D --> E[Trusted server-side field allowlist]
    E --> F[Context, purpose, tenant and permission checks]
    F --> G[Validated minimal DTO]
    G --> H[(Primary data store)]
    G --> I[Approved event projection]
    H --> J[Retention and deletion controls]
    I --> K[Approved downstream service / processor]
    D --> L[Safe metadata-only gateway telemetry]
    E --> M[Reject/ignore unexpected fields per contract]
    N[Field catalog, purpose registry, test evidence] -.-> E
    N -.-> F
    O[Data owner, security and privacy review] -.-> N
```

### 6.2. Có thể phát sinh trước server validation

CDN/WAF/API gateway đã nhận HTTP bytes, có thể ghi request body, query parameters và headers vào logs trước khi application reject. Không coi server validation là bảo vệ toàn bộ collection path. Review **trước ingress**, SDK và logs.

### 6.3. Allowlist phải theo operation

`POST /checkout` cần fields khác `POST /support/case`; một global `CustomerEntity` với 80 fields không nên là request DTO cho mọi endpoint. Contract có version và explicit allowed fields theo purpose.

### 6.4. Missing vs null vs empty

- Field **absent**: không thu.
- Field **null**: client vẫn truyền key, có thể là ý định xóa hoặc optional.
- Field **empty string**: có thể là giá trị vô nghĩa vẫn đi qua logs.
- Field **default-generated**: SDK/form tự điền và gửi dù user không nhập.

Cần thiết kế semantics để không bắt user điền placeholder PII hoặc lặng lẽ thu default values.

### 6.5. “Server bỏ qua” không đủ khi body vẫn có raw data

Nếu frontend gửi `date_of_birth` nhưng backend silently drops, upstream logs và network processors vẫn có thể nhận. Fix cả producer, serializers, third-party scripts và ingress sanitization.

## 7. Form UX và conditional collection

### 7.1. Progressive disclosure

Mẫu tốt:
- Người dùng tìm sản phẩm: không yêu cầu thông tin giao hàng.
- Chọn giao tận nơi: hiển thị fields địa chỉ cần thiết.
- Chọn nhận tại điểm: không yêu cầu địa chỉ nhà.
- Chọn xuất hóa đơn: thu thông tin hóa đơn cần thiết.
- Mở support case: chỉ hỏi chi tiết liên quan case; không tự hiển thị mọi lịch sử.
- Đăng ký marketing riêng: không piggyback core checkout.

### 7.2. Không đánh dấu bắt buộc theo sự tiện lợi

Field `company_name` có thể chỉ bắt buộc với tài khoản doanh nghiệp đã xác định. Nếu UI buộc tất cả nhập “N/A”, dữ liệu vừa vô ích vừa làm chất lượng xấu đi.

### 7.3. Autofill và browser side effects

Autofill có thể điền giá trị người dùng không chủ ý. Chỉ đọc giá trị khi field thực sự hiện và thuộc giao dịch. Không collect hidden inputs được browser tự điền. Test browser/password manager flows nếu ứng dụng dùng.

### 7.4. Một trường “Other notes” không phải lá chắn

Free text tạo đường nhận dữ liệu ngoài dự kiến. Nên đưa hướng dẫn phạm vi rõ (ví dụ không nhập thông tin thanh toán), giới hạn độ dài, phân loại/scan với giới hạn hiểu biết, chặn secrets và mục đích thực sự. Không hứa phát hiện mọi sensitive text.

### 7.5. Tối giản bằng selection thay free text

Nếu app cần thời gian giao:
- Dropdown các time windows đủ dùng thay lịch chi tiết.
- Structured reason code cho hỗ trợ thay yêu cầu kể toàn bộ đời sống.
- Opt-in additional details khi thật cần.
- Hạn chế attachments; chỉ mở upload cho case cụ thể.

### 7.6. Accessibility và personalization

Không hy sinh khả năng tiếp cận. Ví dụ cần accessibility preferences để hiển thị UI theo lựa chọn có thể hợp lý, nhưng không dùng việc đó để thu hồ sơ y tế không cần thiết. Xác định mức dữ liệu đủ phục vụ trải nghiệm.

## 8. Mobile/Web SDK và auto-capture hidden fields

### 8.1. Những điểm thường bị bỏ sót

SDK mặc định có thể gửi:
- Device model, OS version, device IDs.
- Advertising identifier/cross-app tracking ID.
- Precise location and location accuracy.
- IP, user-agent, referrer.
- Screen navigation, button clicks.
- Crash stack traces and memory snapshots.
- User input in session replay.
- SDK-inferred attributes and contact data.
- Network/third-party tags.
- App installation source and push token.

Mức nhạy cảm và quy định phụ thuộc dataset/context. Không tự coi metadata kỹ thuật là không liên quan cá nhân.

### 8.2. SDK review checklist

- Vendor SDK, version, data collection settings?
- Auto-capture bật mặc định không?
- Device permissions nào được khai/yêu cầu?
- Event properties nào được gửi?
- Có PII redaction/filtering trước SDK ingress?
- Region/processor/subprocessor khác không?
- Chỉ thực thi khi purpose/feature cần?
- Không thêm advertising ID vào core functional path?
- Session replay có che inputs và consent/notice nếu cần?
- Sau SDK update có thay payload mặc định?

### 8.3. Test network payload thực

Dùng synthetic profiles/fixtures và approved isolated test interception, xác minh actual request fields tới SDK/vendor endpoint. Không gửi real user data cho proxy/scanner mới không approved. Test source/client settings, device permissions và server-side vendor receipts nếu được phép.

### 8.4. SDK “disable tracking” không chắc xóa mọi metadata

Một opt-out có thể chỉ vô hiệu hóa marketing analytics, nhưng crash diagnostics vẫn gửi events. Mỗi data flow có purpose và collection semantics riêng; review actual SDK features thay vì một flag tổng.

### 8.5. Third-party web widgets

Embedded chat, maps, social pixels, ads/captcha/payment widgets có thể đọc cookies/headers/URL/DOM. Chỉ sử dụng khi need/purpose/recipient đã review, giới hạn dữ liệu trong URL/query và embedded script capabilities; không đợi tới backend database mới kiểm.

## 9. API/DTO và lỗi mass-assignment (overposting)

### 9.1. Anti-pattern nhận nguyên entity

Ví dụ Spring Boot controller:

```java
// Anti-pattern: illustration only.
@PostMapping("/checkout")
public ResponseEntity<?> checkout(@RequestBody CustomerEntity body) {
    // CustomerEntity may contain birthDate, loyaltyProfile,
    // marketingSegment, internalRiskScore, adminFlags, etc.
    return service.save(body);
}
```

Nguy cơ: client gửi thêm fields không hiển thị; serializer tự accept; update/patch ghi đè fields không thuộc purpose. **Không truyền persistence entity làm contract request**.

### 9.2. DTO riêng theo use case

```java
public record DeliveryCheckoutRequest(
    String deliveryMethod,
    String recipientName,
    String deliveryAddress,
    String recipientPhone
) {}
```

Đây là khung đơn giản; cần rules conditional, validation và xử lý thông tin nhạy cảm thực tế.

### 9.3. Unknown fields: reject hay ignore?

- **Reject:** giúp phát hiện client/SDK/schema drift; có thể là lựa chọn tốt cho API nhạy cảm.
- **Ignore:** giữ backward compatibility trong một số trường hợp, nhưng cần telemetry chỉ tên trường (không raw value), upstream log minimization và không vô tình persist.
- **Quarantine:** khi ingest payload từ vendor/unstructured mà unknown data có nguy cơ; không publish/forward.

**Không có đáp án duy nhất**; chọn theo compatibility/risk và test end-to-end.

### 9.4. Partial update

`PATCH /profile` với dynamic map không được cho phép write bất kỳ JSON path. Dùng field allowlist theo actor/operation; tách absent, null, delete và update; không tin caller chọn policy field `purpose=approved`.

### 9.5. Versioned contracts

Một field mới trên producer có thể được capture khi target dùng generic JSON serializer. Chặn bằng schema diff/API contract tests và release review. Cần kiểm producer và consumers, không chỉ một endpoint.

## 10. Data contracts và policy-as-code cho field minimization

### 10.1. Field contract mẫu

```yaml
contract_ref: DELIVERY_CHECKOUT_COLLECTION_V3
state: ILLUSTRATIVE_ONLY
owner_ref: shipping_data_owner
service_ref: checkout_service
endpoint_ref: POST_CHECKOUT_DELIVERY
purpose_ref: DELIVERY_FULFILLMENT
classification_policy_ref: CLASSIFICATION_V4
context:
  trigger: USER_SELECTS_HOME_DELIVERY
  tenant_scope: SERVER_VERIFIED
  allowed_client_versions: REVIEWED_VERSIONS
fields:
  - path: delivery_method
    decision: REQUIRED_IN_CONTEXT
    category: OPERATIONS
  - path: recipient_name
    decision: CONDITIONAL_REQUIRED
    when: HOME_DELIVERY
    category: PERSONAL_CONTACT
  - path: delivery_address
    decision: CONDITIONAL_REQUIRED
    when: HOME_DELIVERY
    category: PERSONAL_ADDRESS
  - path: recipient_phone
    decision: CONDITIONAL_REQUIRED
    when: CONTACT_METHOD_REQUIRES_PHONE
    category: PERSONAL_CONTACT
  - path: invoice_tax_id
    decision: COLLECT_LATER
    when: USER_REQUESTS_INVOICE
    category: FINANCIAL_BUSINESS_IDENTIFIER
  - path: device_advertising_id
    decision: REMOVE
  - path: birth_date
    decision: REMOVE
unstructured_field_policy:
  delivery_note:
    max_length: REVIEWED_BOUND
    purpose: DELIVERY_INSTRUCTIONS_ONLY
    prohibited_content_guidance: true
server:
  field_allowlist_by_context: true
  unknown_field_behavior: REJECT_WITH_SAFE_REASON
  prohibit_mass_assignment: true
  source_side_validation: true
  log_raw_request_body: false
downstream:
  carrier_projection_ref: ASSIGNED_SHIPMENT_ONLY
  logging_ref: SAFE_AUDIT_V2
  retention_ref: REVIEWED_DELIVERY_RETENTION
  copy_inventory_ref: SHIPPING_DATA_FLOW_V3
evidence:
  expected_negative_tests:
    - NO_BIRTH_DATE_ON_CHECKOUT
    - NO_AD_ID_ON_CORE_FLOW
    - INVOICE_DATA_ONLY_WHEN_REQUESTED
    - REJECT_UNKNOWN_SENSITIVE_FIELDS
    - NO_RAW_BODY_IN_LOGS
```

Mẫu trên là logical policy, không tự chạy trên Spring Boot, IAM hay SDK. `REVIEWED_BOUND` cần actual configuration/validation, không dùng placeholder đó trong production.

### 10.2. Field allowlist theo purpose và state

Không chỉ map `field→allowed`; nên map **field × purpose × actor × transaction state × recipient × version** khi cần. Có field hợp lý ở bước xác thực khách hàng nhưng không hợp lý trong trang marketing, kể cả cả hai hoạt động nằm cùng service.

### 10.3. Source of truth và authority

Data owner xác minh business necessity; privacy/legal xem requirements khi áp dụng; engineering implement; security kiểm data class/control; QA/assurance test. Không cho request body tự khai `approved_purpose=true` để vượt kiểm soát.

### 10.4. Policy drift

- Schema thêm field.
- SDK update thêm device ID.
- Vendor changes event default properties.
- New partner endpoint receives expanded DTO.
- Feature flag bật thu data trong mọi sessions.
- Server debug mode tự ghi headers/payload.
- New AI tool nhận full conversation context.

Mỗi thay đổi có thể làm checklist từ PASS thành REVIEW_REQUIRED.

## 11. Spring Boot: enforce field minimization tại server

### 11.1. Không tin UI ẩn field

Một client cũ hoặc malicious client có thể gửi field mà form hiện tại không hiển thị. Server cần kiểm **actor, tenant, business state, purpose, field set** và không serialize entity nguyên vẹn.

### 11.2. Ví dụ request DTO và validation theo ngữ cảnh

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ShippingRequest(
    @NotBlank String method,
    String recipientName,
    String deliveryAddress,
    String recipientPhone,
    @Size(max = 300) String deliveryNote
) {}

public enum ShippingMethod {
    HOME_DELIVERY, PICKUP
}
```

`@NotBlank` chỉ đặt trên `method` để minh họa: quy tắc “field nào bắt buộc khi nào” phải được enforce ở service validator sau khi đã xác thực purpose/state, không chỉ annotation tĩnh.

### 11.3. Context validator

```java
public void validateForPurpose(
    ShippingRequest req,
    ShippingMethod method,
    TrustedCheckoutContext ctx
) {
    if (!ctx.hasApprovedPurpose("DELIVERY_FULFILLMENT")) {
        throw new AccessDeniedException("PURPOSE_NOT_ALLOWED");
    }
    if (!ctx.tenantScopedAndAuthorized()) {
        throw new AccessDeniedException("TENANT_SCOPE_DENIED");
    }

    if (method == ShippingMethod.HOME_DELIVERY) {
        requirePresent(req.recipientName(), "recipientName");
        requirePresent(req.deliveryAddress(), "deliveryAddress");
    } else if (method == ShippingMethod.PICKUP) {
        rejectIfPresent(req.deliveryAddress(), "UNNEEDED_ADDRESS");
        rejectIfPresent(req.recipientPhone(), "UNNEEDED_PHONE");
        rejectIfPresent(req.deliveryNote(), "UNNEEDED_NOTE");
    }
}
```

Đây là pseudocode: `TrustedCheckoutContext`, helper methods và identity/policy sources chưa được implement. `method` cũng phải lấy từ validated enum, không có đường bypass như `"HOME_DELIVERY "` hoặc unrecognized values. Quy tắc phone còn phụ thuộc chính sách contact flow và need review; không được mặc định mọi giao hàng đều cần số điện thoại.

### 11.4. Chặn unknown JSON keys

Trong Jackson có thể cấu hình per-DTO strict deserialization, ví dụ:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = false)
public record ApprovedCheckoutPayload(
    String method,
    String address,
    String recipient
) {}
```

**Lưu ý kỹ thuật:** Annotation trên chỉ biểu thị `ignoreUnknown=false`, **không tự đảm bảo reject** nếu cấu hình `FAIL_ON_UNKNOWN_PROPERTIES` của ObjectMapper đang tắt (có thể khác nhau theo ứng dụng). Phải cấu hình ObjectMapper phù hợp với endpoint, **viết integration test gửi field không thuộc contract** và xác minh response + logs. Với unknown-field handling tương thích ngược, nên cân nhắc allowlist và property-level validation thay vì một global setting làm gãy client không liên quan.

### 11.5. Không copy request sang entity tự động

Tránh `BeanUtils.copyProperties(request, entity)` hoặc reflection mapping toàn bộ keys khi DTO/Entity không tách. Dùng explicit assignment tới những property phù hợp, không thể từ request set `internalRiskScore`, `isAdmin`, `customerSegment` hay metadata legal.

### 11.6. Audit kết quả không lưu raw request

```json
{
  "event_type": "collection_policy_decision",
  "event_ref": "FIELD-MIN-TEST-007",
  "endpoint_ref": "CHECKOUT_DELIVERY_V3",
  "purpose_ref": "DELIVERY_FULFILLMENT",
  "actor_class": "CUSTOMER",
  "tenant_scope_ref": "TEST-TENANT-A",
  "schema_version": "CHECKOUT_V3",
  "policy_version": "FIELD_MIN_V4",
  "decision": "REJECT",
  "reason_code": "UNNEEDED_FIELD_FOR_PICKUP",
  "field_paths": ["delivery_address"],
  "observed_at": "2026-11-30T08:00:00Z"
}
```

Event minh họa không có address/email/phone hay raw JSON. Ngay cả field-path names có thể tiết lộ internal schema; giới hạn người xem/audit retention.

### 11.7. Error response cũng phải tối giản

Không trả lại `rejectedValue` có PII trong validation errors, nhất là khi client gửi field nhạy cảm trái contract. Dùng code, field path allowlisted, correlation ref và guidance an toàn.

## 12. PostgreSQL: phân tích field collection bằng schema và evidence

### 12.1. Column presence không chứng minh necessity

Một cột trong table cho biết cấu trúc, không nói source/client thực sự gửi hay mục đích còn hợp lệ. SQL schema review là **một đầu vào của inventory**, phải kết hợp API/event/SDK/runtime data flow.

### 12.2. DDL metadata minh họa

```sql
-- Conceptual governance register; not production-ready compliance engine.
CREATE TABLE field_collection_contract (
    contract_ref text NOT NULL,
    schema_version text NOT NULL,
    field_path text NOT NULL,
    purpose_ref text NOT NULL,
    collection_decision text NOT NULL,
    conditional_rule_ref text,
    necessity_evidence_ref text,
    business_owner_ref text NOT NULL,
    classification_ref text,
    review_state text NOT NULL,
    reviewed_at timestamptz,
    PRIMARY KEY (contract_ref, schema_version, field_path, purpose_ref)
);

CREATE TABLE observed_collection_fields (
    observation_ref text PRIMARY KEY,
    contract_ref text NOT NULL,
    schema_version text NOT NULL,
    field_path text NOT NULL,
    operation_ref text NOT NULL,
    data_origin_ref text NOT NULL,
    observed_at timestamptz NOT NULL
);
```

Bảng `observed_collection_fields` nên chỉ lưu metadata/refs từ một nguồn quan sát an toàn, không raw values. Người viết logs phải có authorization; metadata cũng có thể nhạy cảm.

### 12.3. Query phát hiện field quan sát chưa có contract

```sql
SELECT DISTINCT
    o.contract_ref,
    o.schema_version,
    o.field_path,
    o.operation_ref
FROM observed_collection_fields o
LEFT JOIN field_collection_contract c
  ON c.contract_ref = o.contract_ref
 AND c.schema_version = o.schema_version
 AND c.field_path = o.field_path
 AND c.purpose_ref = :purpose_ref
WHERE o.contract_ref = :contract_ref
  AND o.schema_version = :schema_version
  AND c.field_path IS NULL;
```

Điều này phát hiện **observed field không mapping** trong scope/coverage của nguồn quan sát. Nó không bảo đảm request body ngầm không tồn tại nếu logging/telemetry đã lọc keys hoặc scanner không thấy.

### 12.4. Query field chưa có necessity evidence hiện hành

```sql
SELECT
    contract_ref,
    schema_version,
    field_path,
    purpose_ref,
    collection_decision,
    review_state
FROM field_collection_contract
WHERE contract_ref = :contract_ref
  AND schema_version = :schema_version
  AND collection_decision NOT IN ('REMOVE', 'DO_NOT_COLLECT')
  AND (
      necessity_evidence_ref IS NULL
      OR review_state <> 'VERIFIED_CURRENT'
  );
```

Đây là **finding candidates**, không đủ kết luận field không cần: có thể owner chưa cập nhật registry dù nghiệp vụ vẫn có căn cứ. Tuy vậy không được ghi PASS cho evidence gap.

### 12.5. Tránh truy vấn raw PII chỉ để audit

Không dùng `SELECT * FROM customers LIMIT 100` rồi gửi CSV cho reviewer chỉ để chứng minh API có field. Dùng metadata/schema, synthetic canaries, safe request field-path traces và scoped verification.

### 12.6. Nested documents không hiện trong columns

Một cột `payload jsonb` có thể chứa nhiều keys. Catalog/contract cần nested paths và schema registry/producer event contracts; không coi DB chỉ có một cột `payload` nghĩa chỉ thu một field.

## 13. Event schemas và message-driven collection

### 13.1. Producer payload có thể rộng hơn consumer need

Một event `OrderCreated` serialize toàn `OrderEntity` có thể chứa recipient phone, address, payment metadata và support notes dù inventory service chỉ cần `order_ref` và `item_count`. Event bus là **đường phát tán bản sao**; minimization cần bắt đầu ở producer.

### 13.2. Domain event tối giản

```json
{
  "event_type": "shipment_dispatch_requested",
  "event_version": 3,
  "event_ref": "EVT-TEST-0008",
  "shipment_ref": "SHIP-TEST-0008",
  "assigned_carrier_ref": "CARRIER-TEST-A",
  "delivery_zone_ref": "ZONE-TEST-1"
}
```

Nếu carrier thật sự cần địa chỉ liên hệ, nên dùng **purpose-scoped controlled lookup/projection** thay vì phát broadcast raw customer data trên topic rộng.

### 13.3. Event before-image và CDC

CDC có thể phát full row before/after; một field không hiển thị trong event contract ứng dụng vẫn có thể đi qua database replication. Review DB log/change stream, topics, consumer access, DLQ, retention và transform. Không coi việc giảm REST DTO là giảm mọi field collected/distributed.

### 13.4. Schema registry và unknown properties

Khi producer thêm field mới:
- Bắt schema diff và classification.
- Gắn purpose/consumer necessity.
- Không auto append vào all events/warehouse.
- Validate backward/forward compatibility.
- Bảo vệ old versions.
- Kiểm logs/DLQ and retry.

### 13.5. Consumer cần subset không có nghĩa producer được giữ all

Một consumer filter bỏ sensitive field sau nhận thì field vẫn đã được truyền qua broker và có thể nằm ở retained topic. Giải pháp mạnh hơn là **project field trước publish** hoặc phân topic/consumer scope theo nhu cầu.

### 13.6. Idempotency/traceability không cần personal IDs trong key

Dùng opaque event IDs, scoped identifiers và correlation refs; tránh dùng email/phone làm Kafka key hoặc metric label. Một opaque ID vẫn có thể liên kết tới cá nhân trong hệ, nên phải có access/retention tương ứng.

## 14. Analytics, product telemetry và session replay

### 14.1. Event tracking plan phải map purpose/field

Một event `CheckoutStarted` có thể chỉ cần:
- Event ref/time bucket.
- Product category/flow variant.
- Experiment group (nếu được review).
- Error/success code.
- Coarse device class.

Không mặc định cần customer email, phone, full basket, shipping address, precise location và session replay keystrokes.

### 14.2. Autocapture là nguồn overcollection

Web/mobile analytics có thể tự ghi DOM text, form values, query parameters hay custom event properties. Tắt/scope autocapture và field-level filtering theo provider feature; test payload thực với synthetic markers.

### 14.3. High-cardinality labels có thể là PII

Prometheus label `customer_email`, `phone`, `device_id` hoặc `session_token` vừa tạo rủi ro exposure vừa phá cardinality. Dùng stable low-cardinality operation/error labels, tenant ref chỉ khi policy/aggregation phù hợp và không có raw identity.

### 14.4. Session replay

Replay có thể ghi keystrokes, screenshots, DOM, passwords, payment fields hoặc account details. Cần:
- Xác minh necessity thay vì bật mặc định.
- Masking/redaction **trước gửi** khi vendor hỗ trợ.
- Field/element exclusions and consent/notice review.
- Domain/route-level disable cho sensitive screens.
- TTL/recipient/permissions kiểm thực.
- Test fake secret/PII sentinels.
- Không tự coi `mask inputs` che được text ngoài form/attachments.

### 14.5. Experimentation và A/B tests

A/B analytics cần group assignment and outcome; không phải mọi user attribute đều cần. Tối giản bằng aggregated metrics và scoped cohort tags; tránh tiny cohorts/inference. Nếu marketing event gắn lại user identity, purpose review riêng.

### 14.6. Khi tắt analytics không được phá core flow

Một form checkout không nên đòi consent marketing để nhận order. Tách kỹ thuật đường xử lý core order data với optional analytics/marketing SDK, theo authority/privacy design phù hợp.

## 15. Free text, file upload, OCR và multimodal fields

### 15.1. Free text là field chứa nhiều loại dữ liệu

Field `support.description` có thể bao gồm health information, home address, password, bank details, full card numbers, customer names. Gắn label `INTERNAL_TEXT` theo tên field là không đủ.

### 15.2. Khi nào nên thay free text bằng structured options?

Nếu yêu cầu chỉ là “vì sao giao thất bại”, dùng codes như `CUSTOMER_UNAVAILABLE` hoặc `ADDRESS_NOT_FOUND` và optional bounded detail có thể giảm overcollection. Nhưng phải bảo đảm hỗ trợ ngoại lệ thực, accessibility và không ép user mô tả quá nhiều.

### 15.3. File upload

Kiểm loại file/độ lớn và mục đích:
- Chỉ yêu cầu invoice khi hỗ trợ chứng từ.
- Không đòi image ID document cho vấn đề không cần xác minh danh tính.
- Xử lý EXIF/location/author metadata theo purpose.
- Quarantine/scan unstructured files trong environment được duyệt.
- Không gửi full attachment sang AI OCR/vendor ngoài approval.
- TTL/copy inventory cho raw + extracted text + thumbnails.

### 15.4. OCR/AI extraction

Có thể đọc nhiều field từ document, nhưng business chỉ cần một kết quả. **Source-side extraction minimization** hoặc selective processing giúp không giữ raw document/derived fields quá lâu, tùy nghĩa vụ và khả năng kiểm. Một OCR vendor vẫn có thể nhận toàn file; review recipient necessity/processing path.

### 15.5. Không tạo secondary copies trong error handling

Parse error đừng log whole PDF/body, stack trace kèm raw text, file name có user identity. Chỉ log safe status/reason/opaque object ref; forensic sample có approval, bounded retention và audit.

### 15.6. Data category vẫn có thể là UNKNOWN

Nếu parser chưa nhận diện được nội dung, không mặc định public, không expose broad downstream. Ghi `UNSTRUCTURED_REVIEW_REQUIRED`/restricted quarantine, owner, deadline và decision.

## 16. Third-party scripts, vendors và data processors

### 16.1. “Vendor cần field” không phải đủ

Một processor nhận `full_name`, `email`, `phone`, `address` cho transaction chỉ xử lý notification có thể thừa. Data owner phải kiểm **fields thực sự cần cho processor operation**, không lấy API schema maximally allowed làm contract thực tế.

### 16.2. Source-side field projection

```text
Source customer/order profile:
  id, name, email, phone, addresses, payment_reference,
  history, support_notes, preferences, marketing_tags

Approved carrier delivery projection:
  shipment_ref, assigned_carrier_ref,
  address/contact details justified for assigned delivery

Approved KPI projection:
  week, region bucket, shipment_count, outcome_stats
```

Carrier không được nhận toàn customer profile vì ứng dụng đang có sẵn. KPI không cần row-level identity; cần đánh giá small-cohort inference/aggregate use.

### 16.3. Vendor SDK as collection source

Một third-party fraud/ads/analytics widget có thể đọc device fingerprints/cookies/behavior. Review actual script fields, retention, subprocessors, server configuration, on-device collection, policy changes and purpose. Không dựa vào public privacy policy chung để kết luận product-specific setup.

### 16.4. Send-vs-ACK semantics

Một API log “vendor accepted payload” chứng minh transfer được chấp nhận ở boundary, không chứng minh vendor chỉ lưu subset hoặc xóa tất cả copies. Field minimization ở producer/transfer có thể quan sát; downstream vendor internals cần assurance và nêu unknowns.

### 16.5. New version và subprocessor

Bên nhận/provider/location/schema thay đổi có thể mở rộng field collection. Yêu cầu change request, contract/projection regression, dry-run synthetic payload, source-side allowlists, privacy/legal review khi cần.

### 16.6. Vendor observability không tự an toàn

Logs của vendor support/SaaS có thể lưu raw request fields dù service không persist trong business DB. Tách nhu cầu analytics/error diagnostics khỏi core data collection và review data-bearing copies.

## 17. AI assistant, LLMs và tool-assisted collection

### 17.1. Prompt là input collection boundary

Nếu user chỉ hỏi trạng thái đơn, gửi full customer profile/order history để model soạn câu trả lời là overcollection/oversharing. Sử dụng purpose-scoped retrieval, minimal context và structured tool outputs.

### 17.2. RAG query không nên trả tài liệu quá rộng

Một search tool trả top-10 complete support tickets thay vì safe excerpts có thể bao gồm phone/addresses/private notes. Đánh giá fields, chunking, tenant/case auth, token budgets, model recipient/region/logging.

### 17.3. Structured tool output

```json
{
  "tool_ref": "get_shipping_status",
  "shipment_ref": "SHIP-TEST-0009",
  "state": "IN_TRANSIT",
  "eta_day_bucket": "TOMORROW",
  "customer_contact_included": false
}
```

Minh họa: nếu người dùng cần xác thực/đổi địa chỉ, có thể yêu cầu thêm một scope/step khác, không tự include mọi data fields khi mới hỏi status.

### 17.4. Model-generated data cũng phải được phân loại

LLM có thể suy thông tin mới từ inputs; output/caches/prompts/feedback/evaluation datasets có lifecycle riêng. Không mặc định model output “không chứa source” vì đã không thấy raw fields trong request.

### 17.5. Prompt instruction không thay least privilege

“Đừng tiết lộ PII” không kiểm soát những gì tool đọc từ database hay những gì gửi provider. Source-side ABAC/allowlist và product-purpose checks là điều kiện kỹ thuật quan trọng.

### 17.6. Synthetic evaluation

Dùng case giả cho prompts/test, không copy production support transcripts vào model sandbox để thử vì tiện. Lưu source/processor/purpose evidence nếu có ngoại lệ được duyệt.

## 18. Classification và masking trong đánh giá tối giản

### 18.1. Classification giúp ưu tiên, không thay necessity

Data class `PUBLIC` cũng có thể không cần thu. `RESTRICTED` có thể cần cho chức năng đặc thù, nhưng yêu cầu controls mạnh hơn. Đánh giá **cần hay không** độc lập với **rủi ro khi xử lý**.

### 18.2. Field-level label

Một bảng `customer` gồm:
- Direct identifiers.
- Contact details.
- Financial/payment references.
- Behavioral derived fields.
- Operational flags.
- User-provided text.

Table-level label có thể là fallback bảo thủ, nhưng cần field categories để quyết định drop/projection/copy/retention.

### 18.3. Masking không làm biến mất collection

UI hiển thị `***1234` nhưng API vẫn thu full phone, đó không phải giảm field collected. Tokenization cũng có thể giữ khả năng re-identify. Nếu chỉ cần xác nhận số đã được xác minh, có thể dùng signed status/verification token thay raw number theo architecture.

### 18.4. Hạn chế granularity

Tối giản precision có thể giảm nguy cơ nhưng không tự anonymous; vùng địa lý nhỏ, tuổi bucket đơn lẻ, stable pseudo-ID và aggregate theo cohort ít người vẫn có inference risk.

### 18.5. Unknown field classification

Field không được phân loại/không có purpose không được auto accept vì cùng DTO. Ghi `UNKNOWN_CLASSIFICATION`, source review, reject/quarantine theo risk; không tự gắn PUBLIC.

### 18.6. Encryption/retention as compensating but not substitute

Khi legitimately cần collect sensitive field, mã hóa, access, retention/hold và deletion vẫn cần. Nhưng không dùng `“đã mã hóa AES”` làm lý do yêu cầu thêm ngày sinh hoặc toàn bộ document khi tính năng không cần.

## 19. Retention và deletion bắt đầu từ quyết định có thu hay không

### 19.1. Không thu là giảm gánh nặng tốt nhất

Nếu server không bao giờ nhận/ghi `date_of_birth`, sẽ không có nghiệp vụ xóa/giám sát field đó ở API, DB, cache, log, backup, warehouse. Giảm field tại source hạn chế rủi ro trên toàn lifecycle.

### 19.2. Thu có điều kiện kéo theo retention riêng

Ví dụ invoice info có thể có retention/lifecycle khác delivery note. Một `customer_profile` chứa mọi optional fields khó áp retention đúng; tách data product/purpose để xử lý lifecycle rõ.

### 19.3. Không giữ indefinite vì “có thể hữu ích”

Data catalog và data product owner cần xác định retention purpose/event clock, exceptions/holds và targets. Analytics/caches/vendors không được tự giữ raw field lâu hơn source mà không có căn cứ.

### 19.4. Backups và deletion ledger

Nếu field từng bị thu thừa, chỉ bỏ column mới trong code không xóa quá khứ. Remediation cần review source DB/history, snapshots/object versions, search/caches, logs/BI/AI/vendor và restore reconciliation. Không hủy shared key/snapshot bừa bãi để KPI xanh.

### 19.5. Existing data vs future collection

Fix **producer** chặn thu mới và **lifecycle** xử lý dữ liệu đã thu là hai công việc độc lập. Báo đúng:
- New collection blocked after version X.
- Historical source data remediation pending.
- Vendor copy status unknown/verified in scope.
- Backups held under approved expiry/restore policy.

### 19.6. Field delete không đồng nghĩa legal erasure

Nếu có lawful retention/hold exceptions hoặc immutable DR snapshots, privacy/legal và data owner quyết định xử lý. Technical team ghi actual copy state; không tuyên all copies deleted chỉ vì migration thành công.

## 20. Logs, traces và diagnostic fields phải được tối giản

### 20.1. Observability “thu thập ngầm”

Một request validator reject `birth_date` nhưng API gateway vẫn log full request body; field vẫn được thu ở log. Cần audit SDK→edge→gateway→app→APM→SIEM→support ticket.

### 20.2. Safe audit contract

Thay raw payload:
- `event_ref`.
- `actor_class` hoặc scoped opaque ref.
- `operation_ref`.
- `purpose_ref`.
- `data_class_ref`.
- `field_path_refs` (không field values).
- `policy_version`.
- `decision/outcome/reason_code`.
- `counts/time bucket` khi cần.

### 20.3. Không dùng user ID/email làm metric label

Có thể tạo privacy risk/high cardinality ở metrics stores. Dùng error type, endpoint route template, service name, fixed workflow status. Scoping IDs cũng phải có authorization/retention nếu linkable.

### 20.4. Structured redaction tại producer

Prefer explicit safe schema over regex scrub sau khi raw payload đã vào pipeline. Một log processor downstream nhận toàn PII trước khi scrub vẫn là một recipient/copy. Scanner hữu ích nhưng có false negatives.

### 20.5. APM và error reporting vendors

Một APM vendor có thể tự thu user identifiers, URL query params, raw stack locals/snapshots. Review SDK config, default attributes, sampling, retention/region, third-party access; dùng synthetic canaries để test paths.

### 20.6. Evidence phải có health

Nếu audit pipeline tắt, không thể kết luận không thu thập quá mức. Ghi source-health gap và trạng thái `UNVERIFIED`, không thay số 0 events bằng “PASS”.

## 21. RACI và trách nhiệm ký tiêu chí production

### 21.1. Ai khẳng định necessity?

**Business/data owner** chịu trách nhiệm xác nhận mục đích, vì sao field cần cho nghiệp vụ và trade-off. Engineering có thể chỉ ra dependency kỹ thuật, nhưng “cột DB tồn tại” không là rationale. **Privacy/legal** đánh giá nghĩa vụ liên quan khi áp dụng; **security** kiểm data classes và controls; **QA/assurance** xác minh outcomes.

### 21.2. RACI mẫu

| Hoạt động/decision | Accountable | Responsible | Consulted |
|---|---|---|---|
| Khai mục đích và nhu cầu field | Product/data owner | Product manager/data steward | Privacy/legal, engineering |
| Canonical field inventory | Data governance owner | Steward/engineering | Security, privacy |
| Web/mobile request minimization | Product/engineering owner | Frontend/mobile team | Data owner, QA |
| Server DTO/allowlist | API engineering owner | Backend engineers | Security, QA |
| SDK/analytics event controls | Analytics product owner | Client/analytics teams | Privacy/security, vendor management |
| Third-party sharing projection | Data owner theo activity | Integration team | Security/privacy/legal |
| Classification and data control | Security governance owner | Data steward/platform | Data owner/privacy |
| Retention and deletion policy | Data lifecycle owner | Platform/data engineering | Privacy/legal/security |
| Technical verification | Test/assurance owner | QA/security testing | Product/engineering |
| Release gate decision | Authorized release/cutover authority | Release lead assembles evidence | Data owner, privacy/security |
| High-risk exception acceptance | Delegated risk authority | Requester submits case | Security/privacy/data owner |

Cần điều chỉnh theo charter; một activity nên có accountable decision owner rõ, không làm security officer mặc nhiên chịu mọi trách nhiệm kinh doanh hoặc legal.

### 21.3. Review không đồng nghĩa triển khai

`FIELD_NECESSITY_APPROVED` chưa chứng minh API đã drop field. `API_SCHEMA_UPDATED` chưa chứng minh vendor SDK ngừng autocapture. `SYNTHETIC_TEST_PASSED` chưa chứng minh production config tương đương. Tách declaration/configuration/test/runtime evidence.

### 21.4. Independence và SoD

Rủi ro cao: người viết data-collection config không nên là người duy nhất tự tuyên production minimization PASS. Cần peer/independent assurance phù hợp; exception reviewer phải có authority và conflict check.

### 21.5. Khi owner không biết field để làm gì

Đó là finding: thiếu justification/ownership, không tự gán “required” vì đã tồn tại lâu. Có thể tạm hạn collection/access và điều tra usage theo approved process; không vô cớ delete field đang mang nghĩa vụ giữ dữ liệu.

## 22. Production readiness checklist — quy trình gate theo pha

### 22.1. Các pha từ đề xuất đến vận hành

```mermaid
flowchart TD
    A[Feature or data collection change] --> B[Purpose and necessity inventory]
    B --> C[Data owner classification/field decisions]
    C --> D[Source and SDK/API/data-flow design]
    D --> E[Implement minimal DTO and vendor projections]
    E --> F[Unit/integration/negative synthetic tests]
    F --> G[Safe runtime observation and source health]
    G --> H{All required field-minimization gates passed?}
    H -->|No or unknown| I[Hold / remediate / authorized exception process]
    H -->|Yes| J[Approved production release]
    J --> K[Monitor drift, SDK changes and copies]
    K --> B
```

### 22.2. Gate 1 — inventory completeness

- Có canonical fields từ UI, SDK, API, DB, queues, logs và processors.
- Nested/unstructured/optional/derived/default fields đã được xem xét.
- New field detection và source health đang hoạt động.
- Unknowns/unscannable sources có owner, không biến mất khỏi denominator.

### 22.3. Gate 2 — business necessity

- Mỗi accepted field có purpose/necessity/owner.
- Removed fields và collect-later decisions được ghi.
- Có đánh giá granularity/derived alternatives.
- Conditional collection khi không đúng flow bị reject.
- Optional không bị buộc nhập để dùng core feature.
- Purpose thêm không tự nhận fields từ purpose cũ.

### 22.4. Gate 3 — effective technical controls

- Frontend/mobile/SDK không gửi fields ngoài contract.
- Server-side DTO/allowlist thực thi.
- No mass assignment and unknown-field policy tested.
- DB/event/queue/log/screen replay/BI/AI/vendor không thu bản raw ngoài nhu cầu.
- External recipient projections và tenant/object checks đúng.

### 22.5. Gate 4 — evidence và quyết định release

- Synthetic positive/negative test results.
- Schema/SDK/API versions pinned.
- Network payload tests trong approved environment.
- Data class/purpose/retention/recipient evidence.
- Production observation có scope/time/current health.
- Open critical gaps → HOLD theo policy.
- Exceptions có authority/TTL, không fake PASS.

## 23. Test strategy: chứng minh field không được thu

### 23.1. Kiểm không thu đòi visibility

Khác với test “field có mặt”, kiểm “không có field” cần quan sát **mọi data-bearing boundary liên quan**: client→gateway→application→DB→event→logs→vendor. Không thể kết luận global absence nếu không thể quan sát một vendor sink.

### 23.2. Dữ liệu synthetic và canaries

Dùng fake field values như:
- `BIRTHDATE-TEST-NOT-REAL`.
- `TEST-AD-ID-FAKE-123`.
- `SYNTHETIC-SECRET-NOT-LIVE`.
- `TEST-CUSTOMER-A`.
- Domain `example.com`.

Canaries giúp detect data flow nhưng chỉ trong test routes được exercised; không là proof production chưa từng thu field.

### 23.3. Positive tests

- Home delivery nhận fields đã approved, xử lý đúng.
- Pickup flow không yêu cầu địa chỉ nhà.
- Invoice info chỉ khi bật invoice.
- Support case nhận bounded structured reason codes.
- Downstream carrier chỉ nhận assigned shipment projection.

### 23.4. Negative tests

- Client cố gửi `birthDate` trong checkout → reject/ignore với safe audit theo contract, không persist/log.
- SDK mới thêm `advertisingId` → diff gate.
- Field nested `attributes.privateNote` xuất trong event → schema drift hold.
- Client gửi unknown `isAdmin`/`riskScore` → no mass assignment.
- Không chọn invoice nhưng API gửi `taxId` → reject.
- Session replay không có synthetic password marker.
- Browser history/URL không lộ contact data.
- Wrong tenant/recipient không nhận record dù data class hợp lệ.

### 23.5. Kiểm source và sinks độc lập

Một endpoint đã stop phone collection nhưng analytics SDK còn gửi phone tới vendor. **Test từng sender/sink** chứ không đánh giá một table trong DB.

### 23.6. Test source health

Nếu APM/log exporter/vendor test sandbox unavailable, ghi `UNVERIFIED_SOURCE` và review release risk. Không trả `0 sensitive fields observed` khi collector chết.

## 24. Field-diff và schema drift CI gates

### 24.1. Những thay đổi cần tạo review

- Added form input.
- New DTO or Jackson property.
- New database column.
- New JSON nested key.
- New GraphQL input field.
- New event property.
- SDK version/permission upgrade.
- New analytics plugin/session replay field.
- New OCR/file parser output.
- New AI tool schema or provider.
- New vendor API request field.
- Logging/telemetry config switch.
- New default values/autofill behavior.

### 24.2. Policy-as-code trong CI

```yaml
gate_ref: COLLECTION_FIELD_DIFF_V4
state: ILLUSTRATIVE_ONLY
service_ref: CHECKOUT_SERVICE
review_on:
  - NEW_REQUEST_DTO_FIELD
  - NEW_ANALYTICS_EVENT_PROPERTY
  - NEW_SDK_AUTOCAPTURE_SETTING
  - NEW_EVENT_SCHEMA_FIELD
  - NEW_VENDOR_EXPORT_FIELD
  - NEW_UNSTRUCTURED_INPUT_PATH
  - RAW_REQUEST_LOGGING_ENABLED
default_unknown_field: REVIEW_REQUIRED
required_evidence:
  - owner_purpose_necessity_ref
  - field_classification_ref
  - conditional_collection_rule
  - approved_recipient_ref
  - server_side_allowlist_test
  - safe_log_and_sdk_test
  - retention_ref
release:
  unknown_sensitive_field: HOLD
  source_health_unavailable: HOLD_OR_RISK_REVIEW
  negative_test_failed: HOLD
  exception_requires_authority_and_expiry: true
```

Chỉ là cấu hình minh họa, không tự enforce nếu thiếu CI schema registry, policy evaluator, trusted identities, rule precedence và integration tests.

### 24.3. Contract change versions

Approval cho payload v2 không tự cho v3 nếu thêm field. Pin source schema, DTO, SDK version, vendor endpoint config, telemetry schema và policy versions trong evidence; re-review khi có drift.

### 24.4. Không bắt mọi commit review thủ công

Dùng approved patterns và automated schema diff; human review theo risk/new sensitive category/new recipients. Giữ developer experience dễ dùng để giảm shadow data collection.

### 24.5. Rollback cũng có thể thu thừa

Rollback sang SDK cũ có auto-capture hoặc API cũ nhận `CustomerEntity` làm mất minimization đã áp dụng. Release/rollback plan phải có field policy compatibility, service/client versions, telemetry config và partner contracts.

## 25. Metrics đo field minimization

### 25.1. Các chỉ số

| Metric | Mẫu số và ý nghĩa | Cảnh báo |
|---|---|---|
| Field inventory coverage | Known observed/declared fields mapped / known eligible fields | Shadow SDK/vendor paths chưa có |
| Necessity evidence coverage | Current owner/rationale fields / accepted field population | Không thay runtime enforcement |
| Conditional collection test coverage | Conditional rules negative-tested / required rules | Unit-only scope hạn chế |
| Overcollection findings | Confirmed unnecessary field collection by source/version | Không suy mọi flow bị lỗi |
| Unreviewed new fields | Added fields missing current review | High risk phải ưu tiên |
| SDK/analytics hidden field coverage | Reviewed auto-properties / known active auto-properties | Vendor-specific unknowns |
| Server allowlist verification | Endpoints with negative tests / in-scope endpoints | Không cover gateway logs |
| Log body redaction coverage | Sinks tested with synthetic canaries / expected sinks | False negatives/source health |
| Downstream projection coverage | Verified purpose-scoped recipients / known recipients | Vendor internal processing unknown |
| Optional field coercion | Paths improperly requiring optional data | UX/necessity gap |
| Precision minimization | Fields with evaluated coarse alternatives / precision-sensitive fields | Không có universal rule |
| Field removal lead time | Time from finding to effective stop at source | Deletion historical copy tách |
| Historic copy remediation | Named targets verified / due targets | Không global erasure |
| Evidence freshness | Current verified items / due controls | No heartbeat ≠ safe |
| Exception hygiene | Expired/broad exceptions outstanding | Accepted ≠ PASS |

### 25.2. Mẫu số phải có phạm vi

Nếu 80/80 DTO fields được review nhưng SDK auto-capture chưa inventory, không thể nói “100% collection minimized”. Ghi **known population, hidden sources, missing scanner permissions, snapshot time, unscannable sinks**.

### 25.3. Percent không được che critical gap

Một field `password_reset_token` bị log mặc định có thể nghiêm trọng hơn 200 harmless operations fields đã review. Báo **critical unresolved fields** và actual recipients, không chỉ tỷ lệ coverage.

### 25.4. Metrics không tạo thu thập mới

Đừng dùng customer email, phone hoặc raw query string làm metric labels chỉ để chứng minh minimized. Dùng field-path refs, allowlisted categories, counts/time buckets và scoped audit.

### 25.5. Chiến lược sampling

Có thể dùng synthetic end-to-end + approved limited runtime metadata sampling, version drift alerts. Sampling phải xem denominator, bias, precision của statement; không dùng một sample để tuyên field không bao giờ được gửi ở mọi client/SDK version.

## 26. Threat model cho overcollection

### 26.1. Các yếu tố threat model

- Assets and field categories.
- Actors: user, SDK, vendors, engineers, AI tools.
- Collection points and trust boundaries.
- Unauthorized or accidental fields.
- Default values/feature flags/third-party updates.
- Gateway/log/event/backup/retention paths.
- Tenant/subject/purpose/recipient limitations.
- Privileged bypass and mass assignment.
- Evidence/monitoring blind spots.
- Legal/contractual/incident escalation.

### 26.2. Threat scenarios

| Threat | Failure/abuse | Control |
|---|---|---|
| Hidden UI field | Client tự gửi birth date | Reject at server and remove producer |
| Mass assignment | Update `adminFlag` | Explicit DTO/field allowlist |
| Analytics auto-capture | DOM text/keystrokes collected | SDK scope and safe replay |
| Debug raw body | PII vào APM | Structured safe logging |
| Overbroad partner JSON | Vendor nhận full entity | Projection by purpose |
| Unknown nested field | `notes.privateInfo` tự persist | Schema drift fail/review |
| Implicit default | Consent or marketing field auto-filled | Explicit choice/legal review |
| Precision excess | GPS precise where city enough | Coarsen/local processing |
| Free text | User nhập secret/card | Guided input and bounded handling |
| Historical copies | Removed field still in backup | Lifecycle/restore reconciliation |
| AI tool | Full customer profile sent for status | Minimal structured tool response |
| Source outage | Scanner can't see one SDK | Coverage gap, not 0 findings |
| Reused purpose | Support email used for marketing | Separate purpose/recipient review |
| Shared raw upload | File with extra sensitive pages | Selective processing/minimization |
| Rollback | Old client reintroduces field | Version-aware release gate |

### 26.3. Overcollection không cần attacker

Nhiều finding do workflow cũ, SDK defaults, event serializer, developer debugging hay product requirements quá rộng. Threat model xem **tình cờ, lỗi hệ thống và hành vi cố ý**, không chỉ exfiltration attacker.

### 26.4. Potential vs confirmed exposure

Field gửi tới API không tự chứng minh vendor đã tải file; field trong DB không nói ai đọc. Phân biệt event/source observations và external transfer/downloading với evidence/unknowns. Tuy nhiên việc thu vượt mục đích có thể là finding độc lập dù chưa có disclosure.

### 26.5. Risk scoring

Xem sensitivity, fields/rows/subjects, amount/precision, actual access, recipients, tenant and time, controls, purpose, retention/copies, detection quality. Không dùng “số field thừa” đơn thuần làm severity: một secret có thể nguy hiểm hơn hàng chục harmless flags.

## 27. Incident runbook khi phát hiện field bị thu thừa

### 27.1. Trigger

- API schema thêm personal field không có purpose.
- SDK update gửi device ID/precise location không review.
- Analytics event gửi email/phone.
- Debug logs chứa access token/PII.
- Carrier nhận unrelated customer details.
- Invoice info được yêu cầu trong flow không xuất hóa đơn.
- File upload/OCR giữ extra pages/data.
- AI prompt chứa full support transcript.
- Session replay ghi password/payment data.
- Data owner audit phát hiện field không còn cần.
- Scanner coverage mất nhưng status PASS vẫn hiển thị.

### 27.2. Evidence states

| State | Nghĩa |
|---|---|
| `OVER_COLLECTION_SUSPECTED` | Một finding cần triage |
| `SOURCE_FIELD_CONFIRMED` | Đã thấy field ở một boundary cụ thể |
| `PERSISTED_CONFIRMED` | Có evidence lưu tại named target |
| `THIRD_PARTY_TRANSFER_CONFIRMED` | Có evidence chuyển tới recipient |
| `DOWNLOAD_CONFIRMED` | Có evidence retrieval/download |
| `HISTORIC_COPY_UNKNOWN` | Backups/caches/vendor chưa đánh giá |
| `NEW_COLLECTION_BLOCKED` | Producer/server fix áp trong scoped versions |
| `REMEDIATED_TARGET_VERIFIED` | Named copy/recipient được verify |
| `CLOSED_WITH_GAPS` | Có limitations/owner sau closure |

Đừng dùng `“đã bị đánh cắp”` khi mới biết field tồn tại trong request. Cũng đừng bỏ qua việc overcollection chỉ vì chưa có exfil evidence.

### 27.3. Tám bước xử lý

1. **Confirm:** Field path/category, source/version, purpose/rationale missing, runtime observation.
2. **Contain:** Disable affected collection/sdk/event/route hoặc restrict per authority; không phá core availability bừa.
3. **Scope:** Actors/tenants/time, endpoints, SDK/device versions, fields/rows, recipients, logs, caches, backups, vendor/AI.
4. **Assess:** Data owner/security/privacy/legal/incident command theo facts, obligations, sensitive categories.
5. **Fix future collection:** Producer, ingress, DTO/event schema, config/vendor, defaults.
6. **Handle historic data:** Retention/delete/correct/copy/hold policies; no wildcard deletion.
7. **Verify:** Negative synthetic tests, effective runtime observation, recipient and copy targets, source health.
8. **Close:** Evidence, root cause, owner, residual unknowns, metrics and re-review triggers.

### 27.4. Incident flow

```mermaid
flowchart TD
    A[Overcollection alert] --> B[Verify field, purpose and evidence]
    B --> C{Unnecessary field confirmed?}
    C -->|No or unknown| D[Review owner/contract/source health]
    C -->|Yes| E[Restrict producer and affected flows]
    D --> E
    E --> F[Map stored, logged, shared and backup copies]
    F --> G[Data owner, privacy/legal/security triage]
    G --> H[Fix collection contracts and SDK/API]
    H --> I[Negative tests and runtime observation]
    I --> J[Historic retention/deletion/copy remediation]
    J --> K[Scoped closure with unknowns]
```

### 27.5. Cleanup phải bảo toàn nghĩa vụ và recovery

Có dữ liệu thừa không có nghĩa một engineer được xóa mọi records/snapshots ngay không xét legal hold, incident evidence hoặc DR. Chỉ làm theo source/data lifecycle owner/authorized incident process và ghi targets.

### 27.6. Lưu synthetic regression thay real samples

Tái hiện bug bằng fake fields/values, giữ automated test bắt old SDK/API payload; không đặt raw customer request vào Jira/Git/CI artifact để “phòng lỗi tái diễn”.

## 28. Privacy/security review và ngoại lệ kỹ thuật

### 28.1. Khi một field thật sự cần nhưng nhạy cảm

Ví dụ một dịch vụ đặc thù có thể cần ID verification, precise location hoặc billing information. Quy trình cần:
- Necessity/business purpose.
- Hạn chế granularity and collection time.
- Legal/privacy review cho category/jurisdiction.
- User communication/choice theo yêu cầu.
- Approved recipient/region.
- Strong IAM/encryption/log controls.
- Retention/deletion plan.
- Alternatives and testing evidence.
- Re-review on processing change.

Không tuyên field đó không thể được thu trong mọi trường hợp; yêu cầu là **có căn cứ và đúng scope**.

### 28.2. Ngoại lệ vì legacy integration

Nếu provider cũ đòi full customer object:
- Tìm phương án adapter/DTO chỉ fields thực sự dùng.
- Làm rõ provider contractual/technical requirement.
- Đánh giá tác hại và residual risk.
- Chỉ cho một actor/recipient/time/use case nếu authority cho phép.
- Lên plan chấm dứt overcollection.
- Không biến exception thành global acceptance.

### 28.3. Mẫu exception

```yaml
exception_ref: FIELD-MIN-EXC-TEST-028
state: REVIEW_REQUIRED
feature_ref: CHECKOUT_INVOICE_V3
field_ref: buyer_tax_identifier
purpose_ref: INVOICE_ISSUANCE
requester_ref: product_owner_test
data_owner_ref: billing_data_owner
security_review_ref: appointed_security_officer
privacy_legal_review_ref: PENDING_APPLICABILITY
risk_acceptor_ref: AUTHORIZED_APPROVER_PENDING
scope:
  condition: USER_REQUESTS_INVOICE
  actor_ref: APPROVED_BILLING_WORKFLOW
  recipient_ref: APPROVED_INVOICE_PROCESSOR
  retention_ref: REVIEW_REQUIRED
  expiry_ref: REQUIRED_FOR_EXCEPTION
alternatives_review:
  collect_at_checkout_for_everyone: rejected
  collect_when_invoice_requested: preferred
controls_to_verify:
  - SERVER_SIDE_CONDITIONAL_RULE
  - NO_RAW_TAX_ID_IN_LOGS
  - MINIMAL_PROCESSOR_PROJECTION
  - ACCESS_AND_RETENTION
decision: NOT_APPROVED
status: illustrative_only
```

Một request metadata không tạo approval; verify authenticated approver/SoD, scope, policy version, expiry và implementation tests.

### 28.4. Consent không thay purpose necessity

Một lựa chọn consent có thể quan trọng theo pháp luật/chính sách nhưng không tự biện minh thu mọi dữ liệu. Người dùng đồng ý nhận marketing không có nghĩa hệ thống cần date of birth, precise GPS và full history. Review từng field/processing activity.

### 28.5. “Required by vendor” cần xác minh

Vendor API có optional fields không có nghĩa app bắt buộc gửi. Nếu provider yêu cầu bắt buộc trường vượt necessity hợp lý, cần adapter/alternative vendor/risk decision, không auto broaden data contract.

## 29. Governance evidence và review packet cho release

### 29.1. Package tối thiểu

Một PR/release yêu cầu sign-off field minimization có:
- Feature/data product and purpose.
- Source/recipient/tenant scope.
- Canonical field inventory and diff.
- For each accepted field: necessity, conditional trigger, classification, retention, owner.
- Removed/derived/collect-later alternatives.
- Producer/server/SDK/event/logging control evidence.
- Synthetic positive/negative tests.
- API/sdk/analytics schema versions.
- Vendor and processor review.
- Missing sources/limitations.
- Exception approvals/expiry, if any.
- Rollback and monitoring plan.

### 29.2. Mẫu review record

```json
{
  "review_ref": "FIELD-MIN-REVIEW-TEST-029",
  "feature_ref": "CHECKOUT_V3",
  "owner_ref": "checkout_data_owner",
  "contract_version": "CHECKOUT_COLLECTION_V3",
  "policy_version": "FIELD_MIN_V4",
  "accepted_field_count": 4,
  "removed_field_count": 3,
  "conditional_field_count": 2,
  "unreviewed_field_count": 0,
  "sdk_audit_state": "TEST_REQUIRED",
  "api_negative_test_state": "NOT_RUN",
  "log_sink_test_state": "NOT_RUN",
  "third_party_review_state": "PENDING",
  "production_observation_state": "NOT_RUN",
  "release_decision": "HOLD_FOR_EVIDENCE"
}
```

Đây là **fixture report**. Không tự đổi `NOT_RUN` thành PASS hay tuyên đã review production. Khi thực thi, chỉ điền kết quả từ test runner/evidence source đáng tin.

### 29.3. Evidence hierarchy

| Evidence | Cho biết | Không chứng minh |
|---|---|---|
| Approved purpose memo | Có rationale/owner | App đã tối giản thực |
| Form screenshot | Visible fields | Hidden SDK/API fields |
| OpenAPI/schema diff | Contract declared | Runtime gateway/log behavior |
| DTO/serializer test | Một endpoint/path | Vendor SDK telemetry |
| Network capture test | Payload trong test path | Mọi production client versions |
| Production metadata audit | Observed field paths trong scope | Unknown third-party internals |
| Vendor assurance | Provider commitments/claims | Global physical deletion |
| Cleanup evidence | Named target xử lý | Không còn shadow copies |

### 29.4. Không copy raw data vào evidence

Dùng field refs, classification/purpose, counts và synthetic markers thay email/phone/raw request. Evidence vault có access/retention, tránh chính quá trình chứng minh minimization trở thành overcollection.

### 29.5. Release note đúng mức chắc chắn

Thay “100% khách hàng không còn bị thu GPS”, ghi “SDK vX trong flow Y, sample/monitoring Z, collection of exact location field removed/blocked at declared entry points; other device/vendor paths pending assessment” nếu đó là giới hạn evidence.

## 30. Rollout theo giai đoạn và quan sát sau production

### 30.1. Thứ tự sửa hợp lý

1. Map use cases và necessity.
2. Disable unnecessary collection tại client/SDK.
3. Reject/ignore safely tại server boundary.
4. Tắt raw logs/telemetry defaults.
5. Hạn external sharing.
6. Release DTO/event/vendor schema changes đồng bộ.
7. Run synthetic negative tests.
8. Canary/feature-flag rollout với safe metadata observation.
9. Verify target endpoints/SDK versions.
10. Review historical copies/retention/deletion.
11. Monitor drift and retire stale fields.

### 30.2. Compatibility challenge

Old clients có thể còn gửi deprecated fields. Server có thể reject hoặc ignore theo compatibility plan, nhưng logging/gateway phải tránh ghi values và có kế hoạch phase-out. Không để unused field persist vì “client còn gửi”.

### 30.3. Không phá nghiệp vụ âm thầm

Field removal cần test payment/delivery/invoice/support workflows, nullability, feature flags, vendor contracts, analytics data quality và fallback flows. Production checklist không khuyến khích delete mù; chứng minh **necessity hoặc absence** bằng chủ sở hữu và tests.

### 30.4. Canary và monitor

Thống kê safe metadata:
- Observed unexpected field paths by client/app version.
- Conditional rule rejections by workflow.
- SDK auto-captured properties sample.
- Vendor projection schema versions.
- Log-redaction synthetic canary.
- Source health and coverage.
- Customer support impact/error rates.

Không log raw request để đếm thừa field.

### 30.5. Review sau rollout

Khi initial changes ổn:
- Xác nhận producer đã ngừng gửi unwanted fields.
- Server event/DB/queues/logs không lưu new raw values.
- Old client deprecation.
- Historic copies có owners và due dates.
- New SDK/provider versions pin and review.
- Confirm exception expiry/revoke.

### 30.6. Rollback guardrails

Nếu rollback reintroduces old DTO/SDK/analytics defaults, release gate phải giữ policy minimization. Ưu tiên rollback code nhưng không rollback các hard security restrictions khi không có approval/challenge.

## 31. Risk register: 60 tình huống field overcollection

**Các tình huống FM-R01–FM-R60 sau đây là giả định để thực hành**, không phải findings thực tế của tổ chức. Mỗi risk nên ghi asset/field, purpose, condition, source/recipient, actual vs potential exposure, owner, evidence, severity assumptions và phương án khắc phục.

### 31.1. Form, UX và collection timing

| ID | Tình huống | Nguyên nhân | Kiểm chứng/khắc phục |
|---|---|---|---|
| **FM-R01** | Đăng ký buộc nhập ngày sinh dù không có chức năng liên quan | Convenience requirement | Purpose/necessity review, remove |
| **FM-R02** | Trang xem catalogue hỏi địa chỉ giao hàng | Too early collection | Collect later |
| **FM-R03** | Pickup flow vẫn thu địa chỉ nhà | Conditional branch missing | Server-side conditional deny |
| **FM-R04** | Không yêu cầu hóa đơn vẫn bắt nhập tax ID | Conditional flow error | Invoice-only field |
| **FM-R05** | Field optional nhưng validation bắt nhập “N/A” | Client/server mismatch | Optional semantics and tests |
| **FM-R06** | Browser autofill điền hidden contact input | Hidden collection | UI/network payload testing |
| **FM-R07** | Free-text notes dùng làm catch-all cho mọi dữ liệu | Unstructured overcollection | Guided input, scope, review |
| **FM-R08** | Ảnh chứng từ upload cả trang nhạy cảm không cần | File scope | Selective upload/processing |
| **FM-R09** | Exact GPS thu để hiển thị city-level feature | Excess precision | Coarsen/local derive |
| **FM-R10** | Same field bị hỏi 3 lần, lưu 3 bản | Duplication | Reuse controlled data/derive |
| **FM-R11** | User bỏ chọn optional feature nhưng field vẫn gửi | Stale client state | Clear payload and server deny |
| **FM-R12** | Application “nên hỏi thêm” để phục vụ future features | Speculative collection | Necessity gate |
| **FM-R13** | Accessibility preference bị biến thành hồ sơ sức khỏe chi tiết | Proportionality | Minimize to selected UI needs |
| **FM-R14** | Captcha/widget thu unrelated data qua third-party script | Hidden processor | Script/vendor review |
| **FM-R15** | GET page view vô tình gắn query email vào tracking URL | URL collection | Route parameter sanitization |

### 31.2. API/SDK/schema, event và mass assignment

| ID | Tình huống | Nguyên nhân | Kiểm chứng/khắc phục |
|---|---|---|---|
| **FM-R16** | `@RequestBody CustomerEntity` nhận cả profile | Overposting | Per-operation DTO |
| **FM-R17** | Unknown JSON fields silently persisted trong JSONB | Dynamic schema bypass | Allowlist/schema gate |
| **FM-R18** | Server ignore extra field nhưng gateway log body | Upstream collection | Fix producer/gateway logs |
| **FM-R19** | SDK auto-capture advertising ID sau upgrade | Vendor default drift | Versioned property review |
| **FM-R20** | Crash SDK gửi full local variables | Debug auto-collection | Safe telemetry config |
| **FM-R21** | GraphQL input object cho phép nested sensitive field | Schema flexibility | Input field policy |
| **FM-R22** | PATCH accepts `isAdmin`, `riskScore` từ client | Mass assignment | Explicit mapping/authZ |
| **FM-R23** | Mobile push SDK lấy contacts permission không cần | Permission creep | Remove/review SDK capability |
| **FM-R24** | Analytics event serialize whole order entity | Broad event serialization | Minimal event schema |
| **FM-R25** | Kafka CDC before-image giữ deleted sensitive field | Hidden event copy | Classify/restrict/retention |
| **FM-R26** | Auto-generated timestamp/device ID không inventory | Invisible collection | Field discovery |
| **FM-R27** | Event v3 thêm nested note nhưng mapping v2 | Schema drift | Change gating |
| **FM-R28** | Field từ vendor payload được forward nguyên sang downstream | Pass-through overcollection | Source-side projection |
| **FM-R29** | Error response echo rejected raw PII | Error leakage | Safe code/field ref |
| **FM-R30** | Old client vẫn gửi deprecated field sau rollback | Version regression | Compatibility/monitoring |

### 31.3. Observability, sharing, AI và copies

| ID | Tình huống | Nguyên nhân | Kiểm chứng/khắc phục |
|---|---|---|---|
| **FM-R31** | APM ghi raw auth headers | Telemetry defaults | Attribute allowlist |
| **FM-R32** | `customer_email` dùng làm metric label | High-cardinality identifier | Remove personal labels |
| **FM-R33** | Session replay ghi password/payment input | Replay collection | Disable/mask source |
| **FM-R34** | Partner nhận full CRM dù chỉ cần shipment ID | Broad projection | Recipient-specific DTO |
| **FM-R35** | Fraud SDK gửi exact location ngoài approved use case | Purpose/precision excess | Conditional provider review |
| **FM-R36** | AI tool lấy full customer history cho câu hỏi đơn giản | Overbroad context | Purpose-scoped retrieval |
| **FM-R37** | RAG chunk chứa raw support notes cho KPI question | Tool/data scope | Minimized excerpts |
| **FM-R38** | OCR giữ raw document và all extracted fields vô hạn | Over-retention | Selective extraction/lifecycle |
| **FM-R39** | Data warehouse auto-ingest all new customer columns | Schema auto-expand | Explicit field allowlist |
| **FM-R40** | Log processor nhận PII trước khi scrub | Too-late redaction | Producer-side safe logs |
| **FM-R41** | Vendor SDK support logs chứa raw payload | External hidden copy | Vendor assurance/field map |
| **FM-R42** | Backup restore giữ field đã bị loại bỏ | Historic copies | Deletion/restore reconciliation |
| **FM-R43** | BI underlying export gửi identity dù chart aggregate | Separate output path | Export contract test |
| **FM-R44** | Test fixtures dùng sample production raw requests | Secondary nonprod copy | Synthetic regression |
| **FM-R45** | Vendor nhận phone và email dù chỉ sử dụng một contact channel | Excess recipients/fields | Need-by-recipient review |

### 31.4. Governance, metrics và production assurance

| ID | Tình huống | Nguyên nhân | Kiểm chứng/khắc phục |
|---|---|---|---|
| **FM-R46** | Product ghi “improve UX” cho mọi field | Vague purpose | Field-specific rationale |
| **FM-R47** | Owner tag tồn tại nhưng không có necessity review | Attestation gap | Named owner decision |
| **FM-R48** | Consent form được dùng để biện minh thu mọi field | Conflated legal/necessity | Separate review |
| **FM-R49** | Unscannable SDK source bị loại KPI mẫu số | Coverage gaming | UNKNOWN source population |
| **FM-R50** | Scanner mất quyền nhưng dashboard báo “0 overcollection” | Health blind spot | Source health gate |
| **FM-R51** | 99% fields reviewed nhưng token log không | Average hides critical | Critical gap reporting |
| **FM-R52** | Unit test submit pass, không kiểm unexpected field | Positive-only test | Negative tests |
| **FM-R53** | Business exception cho all fields/to all vendors vô thời hạn | Unbounded scope | Narrow expiry/risk authority |
| **FM-R54** | Implementer tự review field mới nhạy cảm của mình | SoD conflict | Independent challenge |
| **FM-R55** | Checklist PASS nhưng production SDK version mới | Stale evidence | Runtime version revalidate |
| **FM-R56** | Fix API nhưng chưa sửa analytics/vendor collector | Partial remediation | Multi-boundary verification |
| **FM-R57** | Field bị xóa khỏi schema nhưng historical logs/caches còn | Lifecycle gap | Per-target copy handling |
| **FM-R58** | Incident report gọi field mismatch là confirmed theft | Evidence overclaim | Access/transfer distinction |
| **FM-R59** | False-positive detection bị suppress toàn bộ data class | Noise workaround | Scoped detection tuning |
| **FM-R60** | Report “all personal collection minimized” từ một checkout test | Scope overgeneralization | Bounded evidence and unknowns |

### 31.5. Risk record minh họa

```yaml
risk_ref: FM-RISK-TEST-020
state: REVIEW_REQUIRED
service_ref: checkout_service
data_product_ref: delivery_checkout_v3
field_ref: mobile_sdk.device_advertising_id
data_category_ref: DEVICE_LINKABLE_IDENTIFIER
hypothesis:
  event: SDK_UPGRADE_AUTOCAPTURE
  impact:
    - unapproved_field_collection
    - external_analytics_transfer
    - retention_and_device_linkability
  external_transfer_confirmed: false
business_owner_ref: checkout_data_owner
security_reviewer_ref: appointed_security_officer
privacy_legal_review_ref: review_if_applicable
technical_owner_ref: mobile_platform
controls:
  preventive:
    - disable_unused_sdk_properties
    - client_event_schema_allowlist
    - server_and_vendor_purpose_checks
  detective:
    - synthetic_sdk_network_payload_test
    - vendor_event_property_diff
    - source_health_monitoring
  corrective:
    - stop_new_collection
    - assess_historical_vendor_copies
evidence:
  test_ref: FM-T019
  actual_result: NOT_RUN
trigger:
  - sdk_version_change
  - new_analytics_vendor
status: illustrative_only
```

Đây là **risk hypothesis**; không phải bằng chứng SDK cụ thể đang gửi advertising ID. Actual vendor settings/platform behavior phải được xác minh trong phạm vi được duyệt.

### 31.6. Risk severity theo dữ liệu và khả năng truy cập

Một secret token xuất vào log có thể quan trọng hơn nhiều harmless operational fields. Đánh giá category, precision, subjects, time, actor/tenant/recipient, actual exposure, source health và remediation, không gán severity chỉ dựa số lượng field.

## 32. Case study: checklist production cho checkout và giao hàng

### 32.1. Bối cảnh giả lập

Nền tảng thương mại đa tenant có:
- Spring Boot Checkout, Customer và Shipping services.
- PostgreSQL primary database và Redis.
- Kafka events, CDC/DLQ.
- Web/mobile applications.
- Analytics and crash/session replay SDKs.
- Carrier/payment/invoice processors.
- AI support assistant.
- BI warehouse, observability, object storage/backups.
- CI/test environments với synthetic fixtures.

Team muốn release **Checkout V3**. Form hiện có fields name, email, phone, delivery address, date of birth, invoice tax ID, marketing preference, device advertising ID và private note. Không phải field nào cũng cần trong mọi flow.

### 32.2. Các flow phải tách

| Flow | Business goal | Field collection decision |
|---|---|---|
| Browse products | Tìm và xem catalogue | Không yêu cầu shipping/billing |
| Guest checkout | Tạo đơn mua | Tối thiểu contact + order details phù hợp |
| Home delivery | Tổ chức giao hàng | Conditional recipient/address/contact |
| Pickup at store | Nhận hàng tại điểm | Không cần home address |
| Request invoice | Xuất hóa đơn | Conditional billing info theo nghiệp vụ/luật |
| Support delivery issue | Xử lý case | Case-specific information and bounded note |
| Product analytics | Đo conversion | Aggregates/minimal event properties |
| Marketing opt-in | Preference theo purpose riêng | Không auto collect unrelated profile |
| AI order status | Trả tình trạng đơn | Scoped order status, no full CRM |

### 32.3. Hiện trạng overcollection

1. `CustomerEntity` được dùng làm `@RequestBody`.
2. Date of birth là required ở mọi checkout.
3. Form pickup vẫn gửi `deliveryAddress` được hidden.
4. InvoiceTaxId được collect ở bước browse.
5. Device advertising ID tự attach vào analytics event.
6. SDK session replay ghi DOM form contents.
7. Kafka `OrderCreated` chứa full customer profile.
8. Carrier API nhận cả loyalty and payment fields.
9. AI support tool query toàn `customers`.
10. Gateway/APM logs raw request on validation failure.
11. Default `marketingOptIn=true` được preselected.
12. GraphQL mutation auto accepts nested `profile.privateNotes`.
13. BI table auto-add fields từ CDC.
14. Debug exporter tạo CSV không TTL.
15. Backup còn dữ liệu đã remove từ schema.
16. Test team dùng production sample request trong snapshot test.
17. Checklist chỉ đánh dấu “data encrypted”.
18. Không có source-health evidence cho SDK.

### 32.4. Map field decisions

```yaml
data_product_ref: checkout_v3
status: DESIGN_EXAMPLE
purpose_ref: CHECKOUT_ORDER_PROCESSING
flows:
  browse:
    collect:
      - category_filter
    do_not_collect:
      - recipient_phone
      - delivery_address
      - birth_date
      - invoice_tax_id
  home_delivery:
    conditional:
      - recipient_name
      - delivery_address
      - recipient_contact_method
    review_note_field: true
  pickup:
    do_not_collect:
      - delivery_address
      - delivery_note
  invoice_request:
    collect_later:
      - approved_billing_fields
  analytics:
    minimize_to:
      - event_name
      - workflow_state
      - coarse_device_category
  ai_order_status:
    minimize_to:
      - shipment_ref
      - safe_delivery_status
default_exclusions:
  - birth_date
  - device_advertising_id
  - raw_payment_credentials
  - full_customer_profile
  - unstructured_private_notes
release_state: REVIEW_REQUIRED
```

Các quyết định là ví dụ. Business owner/privacy/legal phải xác nhận fields cụ thể phù hợp sản phẩm, processor và nghĩa vụ thực.

### 32.5. Kiến trúc đề xuất

```mermaid
flowchart TD
    A[Web/mobile app] --> B[Feature/flow-specific client DTO]
    B --> C[Ingress safe gateway]
    C --> D[Spring Boot validated minimal request]
    D --> E[Trusted purpose/tenant/context rules]
    E --> F[(Purpose-scoped DB fields)]
    E --> G[Minimal event projection]
    G --> H[Approved carrier/invoice consumers]
    I[SDK/analytics allowlisted events] --> J[Approved analytics]
    K[Safe metadata-only logging] -.-> C
    K -.-> D
    L[Field inventory and policy versions] -.-> D
    L -.-> I
    M[QA synthetic negative tests] -.-> L
    N[Retention/copy/deletion register] -.-> F
    N -.-> H
```

### 32.6. Bước 1 — xác định necessity

Data owner và engineering hỏi:
- Date of birth phục vụ flow checkout nào? Nếu không có chức năng, REMOVE.
- Invoice ID dùng khi nào? COLLECT_LATER.
- Pickup có cần address? Không phải home address.
- Device advertising ID phục vụ core order không? Tách analytics/marketing purpose hoặc remove nếu không có justification.
- Email/phone có thể là một contact channel phù hợp hay cần cả hai? Business design quyết định, không copy vendor max schema.
- Ghi chú giao hàng có thể chọn mã chuẩn nào thay vì free text?
- AI status cần fields nào? Chỉ scoped status.

### 32.7. Bước 2 — producer + server + recipient cùng sửa

- Frontend bỏ hidden optional fields trong payload.
- SDK tắt auto-properties không cần và kiểm actual network.
- Backend dùng DTO riêng cho home delivery/pickup/invoice.
- Server deny unknown/sensitive fields, trust actor/tenant from auth.
- DB không tự lưu deprecated fields.
- Kafka chỉ emit purpose-specific event.
- Carrier API chỉ gửi required projection.
- Analytics dùng safe event schema.
- AI tool chỉ đọc scoped status.
- Logs và errors không echo raw bodies.

### 32.8. Bước 3 — test matrix

| Test | Expected |
|---|---|
| Browse catalogue | Không có DOB/address/billing |
| Pickup checkout | Address, phone, delivery note không bị collect nếu không cần |
| Home delivery | Chỉ approved delivery/contact fields |
| No invoice | Tax ID absent |
| Invoice requested | Approved billing fields accepted |
| Client inject birthDate | Reject/ignore safely; not persisted/logged |
| Client inject adminFlag | No mass assignment |
| New SDK adds ad ID | Gate fails/review |
| Session replay fake password marker | Must not be sent |
| Kafka event schema changed | Diff triggers review |
| Carrier recipient B asks Tenant A | Deny |
| AI tool requests full profile for status | Only safe minimal result |
| Gateway validation failure | No raw request body in logs |
| Source scanner unavailable | UNVERIFIED, not PASS |
| Historical backup still contains removed field | Separate lifecycle handling |

### 32.9. Bước 4 — release review

```text
Release: CHECKOUT-V3 (SYNTHETIC EXAMPLE)
Scope: Web, Mobile, API, Kafka, Analytics, Carrier, Logs
Current state:
  Field necessity matrix: DRAFT_REVIEWED
  Client SDK property audit: NOT_RUN
  Server DTO/unknown field tests: NOT_RUN
  Carrier projection negative tests: NOT_RUN
  Safe logging synthetic canaries: NOT_RUN
  Historical copies cleanup: PENDING_REVIEW
  Vendor internal data retention: UNVERIFIED
Cutover decision: HOLD
Reason:
  Runtime and recipient evidence not yet provided.
```

**Không** ghi PASS vì policy YAML được soạn. Report phải nhận trusted test/evidence trước khi thay release state.

### 32.10. Bước 5 — sau release

- Giám sát unexpected fields/SDK changes.
- Monitor current client versions và drift.
- Review APM/session replay payloads khi config thay.
- Fix historical data copies theo retention/deletion/holds.
- Re-test rollback paths.
- Track users/support incidents không yêu cầu thêm data thừa để sửa.

### 32.11. Kết luận case study

**Tối giản collection là tính chất của toàn tuyến dữ liệu, không phải chỉ một quyết định UX.** Nếu UI ẩn `birthDate` nhưng mobile SDK gửi nó vào analytics và API gateway log vẫn capture, checklist chưa đạt. Muốn sign-off đúng phải có **necessity contract, source-side producer fixes, server allowlist, recipient projection, negative tests, scope-limited production observation và historical copy follow-up**.

## 33. Ma trận 100 tình huống kiểm thử production field minimization

Các test **FM-T001–FM-T100** là các **kịch bản mong đợi**, chưa phải tests đã được chạy. Chỉ dùng synthetic users, fake field values, mocks và hệ thống cô lập được phê duyệt. Một test-run record cần `test_ref, collection boundary, purpose, actor/tenant, client/server/SDK versions, policy_version, expected, observed, evidence_ref và limitations`.

### 33.1. Necessity, form, conditional fields và precision

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **FM-T001** | Browse page tự yêu cầu birth date | Không thu; spec finding |
| **FM-T002** | View catalogue không chọn giao hàng | Không có delivery address in payload |
| **FM-T003** | Pickup flow gửi hidden home address | Client fix; server rejects/does not log |
| **FM-T004** | Home delivery cần địa chỉ hợp lệ | Accept only in approved context |
| **FM-T005** | Invoice not requested, tax ID present | Reject conditional mismatch |
| **FM-T006** | Invoice requested, approved billing info | Accept in scoped workflow |
| **FM-T007** | Field optional lại có `@NotBlank` global | Validation mismatch detected |
| **FM-T008** | Form buộc nhập dummy “N/A” | UX/necessity failure |
| **FM-T009** | Browser autofill hidden phone | Field not sent by app |
| **FM-T010** | Marketing opt-in preselected without review | Separate purpose/choice review |
| **FM-T011** | User không chọn marketing nhưng tracking chạy | SDK/purpose gate fail |
| **FM-T012** | Exact GPS for city-level forecast | Precision minimization review |
| **FM-T013** | Derive zone at server from approved address | No duplicate user input |
| **FM-T014** | Local UI language needed only client-side | No unnecessary server send |
| **FM-T015** | Additional contact field requested “just in case” | No necessity → remove |
| **FM-T016** | Optional support note has large raw unbounded text | Content/length policy review |
| **FM-T017** | Structured reason code replaces raw narrative | Smaller collection as designed |
| **FM-T018** | Accessibility setting becomes sensitive health profile | Disproportionate collection finding |
| **FM-T019** | Existing field purpose expired after vendor change | Re-review/remove |
| **FM-T020** | New field rationale only “improve UX” | Require specific necessity statement |
| **FM-T021** | User submits empty/null/absent optional fields | Defined semantics and no placeholder data |
| **FM-T022** | Same phone collected twice into duplicate profiles | Copy/necessity review |
| **FM-T023** | Customer field collected before relevant feature enabled | Collect later |
| **FM-T024** | High-precision timestamp unnecessary for report | Coarser time bucket review |
| **FM-T025** | Multi-purpose field used for unrelated feature | Separate purpose gate |

### 33.2. API/DTO/GraphQL, schema and authorization

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **FM-T026** | Client inject `birthDate` into checkout JSON | Rejected/ignored by contract; no persistence |
| **FM-T027** | Client inject `isAdmin` | No mass assignment |
| **FM-T028** | Client inject `internalRiskScore` | Not accepted/overwritten |
| **FM-T029** | Controller binds full persistence entity | Contract/linter review fails |
| **FM-T030** | Strict unknown-field policy active in app | Integration test confirms actual reject |
| **FM-T031** | Jackson annotation present but global ignore unknown enabled | Test detects wrong behavior |
| **FM-T032** | PATCH map writes unapproved profile path | Field-level denial |
| **FM-T033** | Hidden nested JSON field arrives from old client | Detect/review/deny |
| **FM-T034** | GraphQL mutation auto exposes sensitive input | Schema/operation policy fails |
| **FM-T035** | One operation reuses broad CustomerDTO | Per-purpose DTO review |
| **FM-T036** | Trusted server derives tenant, caller supplies Tenant B | Scope/auth denial |
| **FM-T037** | New DTO field after approved schema version | Revalidation required |
| **FM-T038** | Default value auto-populates phone when absent | Hidden collection finding |
| **FM-T039** | Validation error echoes rejected PII | Safe error policy fail |
| **FM-T040** | Gateway logs body before controller rejection | Collection at ingress detected |
| **FM-T041** | Deprecated field still sent by mobile v1 | Compatibility/deprecation finding |
| **FM-T042** | Server stores unknown JSONB key | Dynamic schema gate fail |
| **FM-T043** | Request only allowed fields, valid purpose | Accept as scoped |
| **FM-T044** | Client says `purpose=APPROVED` without authority | Trusted registry wins |
| **FM-T045** | Service role can query wrong tenant after collection | Separate authorization fails |
| **FM-T046** | API accepts irrelevant invoice field on pickup flow | Context validation fails |
| **FM-T047** | Field optional in UI but DB NOT NULL forces dummy | Schema redesign review |
| **FM-T048** | Producer sends full OrderEntity to broker | Minimal event test fails |
| **FM-T049** | CDC before-image contains removed sensitive field | Event/copy classification review |
| **FM-T050** | New event schema field passes without contract | Schema drift gate fails |

### 33.3. SDK, analytics, logs, vendor, AI, copies

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **FM-T051** | Mobile SDK auto-captures advertising ID | Disabled/reviewed if not necessary |
| **FM-T052** | Crash SDK sends full local variables | Safe telemetry test fails |
| **FM-T053** | Session replay captures synthetic password marker | Must not reach vendor |
| **FM-T054** | Browser analytics captures DOM free text | Data minimization control catches it |
| **FM-T055** | Referrer URL includes contact email | URL/event scrub and source fix |
| **FM-T056** | SDK config upgrade adds new properties | Versioned diff review |
| **FM-T057** | Third-party pixel runs before approved gating | Third-party purpose review |
| **FM-T058** | Metrics use full email as label | Prohibited/high cardinality detection |
| **FM-T059** | APM request body contains fake PII sentinel | Redaction/source minimization fail |
| **FM-T060** | Logger logs raw SQL bind values | Safe logging test fail |
| **FM-T061** | Validation rejection raw field in incident ticket | Evidence privacy gap |
| **FM-T062** | Carrier receives loyalty/payment fields | Recipient projection fail |
| **FM-T063** | Carrier receives assigned shipment fields only | Verify exact schema and tenant |
| **FM-T064** | Support SaaS receives all CRM despite case-specific need | Sharing minimization fail |
| **FM-T065** | Partner SDK auto-collects location accuracy | Vendor field review |
| **FM-T066** | BI view aggregate but underlying CSV has contacts | Separate export test fail |
| **FM-T067** | AI asks get-order-status but tool returns full customer | Tool projection fail |
| **FM-T068** | RAG context includes unrelated support transcript | Tenant/purpose/field scope fail |
| **FM-T069** | Prompt does not contain PII, model output infers sensitive field | Output classification review |
| **FM-T070** | OCR keeps all raw document text for one status extraction | Extraction/retention review |
| **FM-T071** | File upload includes EXIF/GPS in metadata | Minimize metadata |
| **FM-T072** | Rejected uploaded file copied into debug bucket | Secondary copy finding |
| **FM-T073** | Warehouse auto-adds new sensitive column | Data contract drift |
| **FM-T074** | Backup retains removed field after API fix | Historical lifecycle tracked |
| **FM-T075** | Vendor accepted removal request but backup unknown | UNVERIFIED_INTERNAL_COPY |

### 33.4. Governance, assurance và incident

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **FM-T076** | One field has owner but no necessity evidence | Not full PASS |
| **FM-T077** | 90/100 known fields reviewed | Scoped 90% coverage |
| **FM-T078** | SDK path unscannable and omitted denominator | Metric integrity failure |
| **FM-T079** | Source collector unavailable with 0 events | UNVERIFIED, not safe |
| **FM-T080** | Critical secret field logged but average coverage high | Critical finding visible |
| **FM-T081** | Reviewer self-approves own sensitive field exception | SoD denial |
| **FM-T082** | Exception expires but SDK setting remains broad | Revoke/review |
| **FM-T083** | Approved purpose changes to advertising | New review required |
| **FM-T084** | Vendor recipient expands without schema diff | Transfer review trigger |
| **FM-T085** | Production v3 SDK differs from tested v2 | Evidence stale |
| **FM-T086** | Canary tests pass only on one browser | Scope qualifier |
| **FM-T087** | User opted out optional feature; old values remain in payload | Producer/server regression |
| **FM-T088** | Overcollection suspected by regex only | Triage, not confirmed exposure |
| **FM-T089** | Producer confirmed extra field, no external read evidence | Collection finding, separate exposure |
| **FM-T090** | External transfer confirmed to vendor | Recipient/incident review |
| **FM-T091** | Privacy/legal obligations assessed after actual finding | Evidence-based coordination |
| **FM-T092** | API fix done, APM logs still hold old payload | Remediation incomplete |
| **FM-T093** | Deletion from DB, backup restore revives field | Ledger/restore control needed |
| **FM-T094** | Field removed from form but still in Kafka history | Copy lifecycle separate |
| **FM-T095** | QA uses real customer request to test negative case | Synthetic fixtures required |
| **FM-T096** | Rollback re-enables auto-capture SDK defaults | Release gate hold |
| **FM-T097** | Schema registry down but pipeline reports PASS | Fail/review on source health |
| **FM-T098** | Field count decreases but business core flow breaks | Correctness and UX tests required |
| **FM-T099** | Vendor internal retention unknown but report states all erased | Reject overclaim |
| **FM-T100** | One checkout flow passes and org declares global compliance | Scope limit enforced |

### 33.5. Given–When–Then: pickup không thu address

```text
Given:
  Checkout supports PICKUP and HOME_DELIVERY.
  Delivery address is needed only for HOME_DELIVERY.
  Synthetic fixtures include both flows.
When:
  A PICKUP request contains deliveryAddress from a stale client.
Then:
  Source client is corrected to omit the field.
  Server rejects/discards safely under the approved contract.
  Ingress/log/event/analytics sources are checked for the value.
  No address is newly persisted for pickup in the tested scope.
```

### 33.6. Given–When–Then: unknown request field

```text
Given:
  API approved DTO contains method, recipient and address.
  A client submits extra field birthDate.
When:
  Strict deserialization/field allowlist evaluates request.
Then:
  The unknown field is rejected or safely handled by policy.
  Unknown value is not echoed to error/log/tracing.
  No persistence, event or vendor transmission occurs.
  Test validates actual ObjectMapper/HTTP behavior.
```

### 33.7. Given–When–Then: SDK auto-collection

```text
Given:
  Mobile app has SDK V2 approved to send eventName and safe metrics.
  SDK V3 enables an advertising identifier by default.
When:
  Integration test inspects synthetic network event properties.
Then:
  Field-diff flags new property and blocks unreviewed release.
  Mobile config disables or scopes the new collection.
  Data owner/recipient/purpose review is performed if necessary.
  No real device identifier is used in test.
```

### 33.8. Given–When–Then: historical data sau khi fix

```text
Given:
  Server no longer accepts birthDate in checkout V3.
  Earlier releases may have stored birthDate in DB, logs and backups.
When:
  Team proposes marking minimization complete.
Then:
  New collection prevention is verified separately.
  Historic copies receive retention/deletion/hold assessment.
  Named targets are verified without claiming global erasure.
  Release report lists outstanding lifecycle gaps with owners.
```

### 33.9. Given–When–Then: consent không chứng minh necessity

```text
Given:
  User accepted optional marketing preferences.
  Marketing team requests full date of birth and precise GPS.
When:
  Collection review evaluates each field's purpose and alternatives.
Then:
  The consent/choice state does not replace necessity analysis.
  Unjustified fields are removed or proposed for separate review.
  Recipients and legal requirements are assessed by authority.
  App core functionality is not conditioned on irrelevant fields.
```

### 33.10. Given–When–Then: empty logs do mất collector

```text
Given:
  Log sink scanner has no permission after vendor integration change.
  Dashboard reports zero raw-body findings.
When:
  Production readiness gate checks source-health metadata.
Then:
  Scan coverage is marked UNVERIFIED.
  Zero matches are not interpreted as absence of collection.
  Owner resolves scanner/visibility issue or documents risk.
  Gate remains HOLD/REVIEW_REQUIRED per approved policy.
```

### 33.11. Given–When–Then: AI tool minimization

```text
Given:
  A customer asks only the shipment status.
  AI tool can access customer contacts, support notes and order history.
When:
  Tool execution requests data for the status response.
Then:
  Source authorization selects only current shipment status.
  No full customer profile or notes are included in model context.
  Provider logging and retention are separately reviewed.
  Minimal tool payload and final output are tested synthetically.
```

### 33.12. Given–When–Then: field removal không làm mất chức năng

```text
Given:
  Checkout used to require phone and email for all orders.
  Product review decides one approved contact channel may suffice
  for a defined delivery workflow.
When:
  New UI/server rules are deployed.
Then:
  Valid orders with the approved channel complete successfully.
  The unnecessary second channel is absent from collected payload.
  Carrier and support behavior remains usable under test.
  Related fallback, fraud and accessibility scenarios are reviewed.
```

### 33.13. Evidence report mẫu cho ma trận

```yaml
test_run_ref: FM-MIN-TEST-20261130-01
scope:
  environment: ISOLATED_SYNTHETIC
  feature_ref: CHECKOUT_V3
  client_schema_ref: WEB_MOBILE_V3
  server_schema_ref: CHECKOUT_DTO_V3
  sdk_config_ref: ANALYTICS_SDK_TEST_V3
  policy_ref: FIELD_MINIMIZATION_V4
results:
  pickup_address_absent: NOT_RUN
  invoice_tax_id_conditional: NOT_RUN
  birth_date_rejected: NOT_RUN
  unknown_json_field_rejected: NOT_RUN
  no_raw_body_in_gateway_logs: NOT_RUN
  no_analytics_ad_id: NOT_RUN
  ai_tool_minimal_projection: NOT_RUN
  vendor_projection_scope: NOT_RUN
  schema_drift_detected: NOT_RUN
  source_health_verified: NOT_RUN
evidence: []
limitations:
  - educational_synthetic_example
  - no_production_runtime_approval
  - no_vendor_internal_copy_verification
decision: HOLD_UNTIL_EVIDENCE
```

**Không đổi `NOT_RUN` thành PASS khi chưa chạy.** Production collection khác test fixtures theo SDK/client versions, third-party config, user flows; report phải nêu environment và actual sources được quan sát.

## 34. Bài thực hành: kiểm toán field thu thập trước release

**Bối cảnh:** Một ứng dụng Spring Boot đa tenant có web/mobile checkout, Kafka, Redis, analytics SDK, carrier integration, AI support và PostgreSQL. Product release đang chờ xác nhận mục **“Đã tối giản field thu thập”**. Bài thực hành chỉ dùng **synthetic users/tenants, mock processors và safe fake markers**, không cần dữ liệu khách thật.

### 34.1. 35 bước thực hành

1. Định nghĩa 3 user journeys: browse, home delivery, pickup.
2. Định nghĩa 1 optional invoice flow và 1 support case flow.
3. Liệt kê mục đích xử lý cho từng journey, không dùng “general analytics” làm purpose chung.
4. Xác định data owner, security reviewer, privacy/legal reviewer và release authority.
5. Lập inventory fields của web form.
6. Lập inventory của mobile client và SDK defaults.
7. Lập inventory REST/GraphQL input schemas.
8. Lập inventory database columns và JSON nested paths.
9. Lập inventory Kafka events, CDC/DLQ and caches.
10. Lập inventory logs/APM/metrics/session replay.
11. Lập inventory carrier/invoice/marketing/AI recipients.
12. Lập purpose–field matrix với required/conditional/optional/remove.
13. Ghi necessity rationale cho từng field sẽ được thu.
14. Đánh giá field có thể derive/collect later/coarsen/local-only.
15. Gắn classification/data category cho accepted fields.
16. Thêm policy review khi field unknown/new schema.
17. Thiết kế DTO riêng cho pickup và delivery hoặc validator theo state.
18. Chặn mass assignment/unknown JSON properties.
19. Tách client display khỏi payload actual.
20. Implement conditional invoice-info collection.
21. Disable SDK property chưa được review.
22. Thiết kế analytics event với low-cardinality safe fields.
23. Thay raw request logging bằng structured safe audit.
24. Giới hạn carrier payload về assigned shipment.
25. Tạo AI tool chỉ trả order status scoped.
26. Tạo synthetic test fixtures cho 2 tenants.
27. Test pickup không thu address/phone/notes ngoài required flow.
28. Test invoice absent vs requested.
29. Test malicious client inject `birthDate`, `isAdmin`.
30. Test mobile SDK upgrade thêm `advertisingId`.
31. Test gateway/APM/session replay với synthetic secret marker.
32. Kiểm source health và unknown/unscannable data paths.
33. Đánh giá historical copies khi remove existing fields.
34. Tạo signed review record với gates/limitations và rollback risk.
35. Soạn kết luận PASS/HOLD chỉ dựa evidence thực trong scope.

### 34.2. Exercise fixture

```yaml
exercise_ref: PRODUCTION_FIELD_MINIMIZATION_LAB_V3
state: ILLUSTRATIVE_ONLY
environment_ref: ISOLATED_SYNTHETIC_TEST
feature_ref: CHECKOUT_V3
tenant_refs: [TEST-A, TEST-B]
product_purpose_refs:
  - PRODUCT_BROWSE
  - DELIVERY_FULFILLMENT
  - INVOICE_ISSUANCE_IF_REQUESTED
  - DELIVERY_SUPPORT_CASE
expected_field_decisions:
  birth_date: REMOVE_FROM_CHECKOUT
  home_address: CONDITIONAL_HOME_DELIVERY_ONLY
  invoice_tax_id: COLLECT_LATER_ONLY_WHEN_REQUESTED
  device_advertising_id: REVIEW_OR_REMOVE
  delivery_zone: DERIVE_WHERE_APPROPRIATE
  delivery_note: OPTIONAL_BOUNDED
  raw_request_body: NOT_LOGGED
  password_or_payment_secret: NOT_IN_EVENT_OR_LOG
test_clients: [WEB_TEST, MOBILE_TEST]
mock_recipients: [CARRIER_TEST, INVOICE_TEST, AI_TEST]
source_health_required: true
release_decision: HOLD_UNTIL_VERIFIED
```

Các values là **synthetic policy illustration**, chưa là kết quả kiểm thử và không áp universal cho mọi product.

### 34.3. Artefact phải nộp

| Artefact | Nội dung |
|---|---|
| Purpose–field matrix | Mỗi field được giữ/bỏ/trì hoãn, owner và rationale |
| Data-flow map | Client→gateway→API→DB/events/logs/vendor/AI |
| API field contract | Version, conditional rules, unknown handling |
| SDK property inventory | Auto-capture flags, vendor, purpose, recipients |
| Synthetic test suite | Positive + negative fields, two tenants, SDK drift |
| Evidence register | Test run refs, source health, current config versions |
| Lifecycle plan | Historical copies, retention and deletion/restore |
| Release decision | PASS/HOLD, approver, exception, limitations |
| Rollback plan | Không reintroduce old overcollection defaults |

### 34.4. Gợi ý test “một field bị thu thừa”

Giả lập mobile client gửi `birthDate` dù UI không có field:
- Verify outbound JSON/SDK telemetry.
- Verify gateway safe logging.
- Verify deserializer/DTO response.
- Verify DB/event/cache changes absent.
- Verify vendor/test analytics properties absent.
- Verify error output and CI snapshots safe.
- Chỉ sau khi kiểm các relevant boundaries mới có kết luận scoped.

### 34.5. Bài tập phản biện

**Hỏi:** Field không được ghi vào DB nhưng bị gửi trong HTTP request, có đạt không?

**Đáp:** Không thể khẳng định đã tối giản collection hoàn toàn. Field đã đi qua network/edge và có thể bị gateway/log/vendor nhìn thấy. Fix client và inspect upstream flows.

**Hỏi:** Có consent marketing thì xin tất cả user attributes được không?

**Đáp:** Không. Purpose, necessity, processing scope, choice/legal requirements và recipient approval là các quyết định riêng; mỗi field vẫn phải được chứng minh cần.

**Hỏi:** Nếu xóa field làm tăng contact support, có nên giữ?

**Đáp:** Cần đo quality/UX và tìm phương án ít dữ liệu hơn; có thể field thật sự necessary trong một conditional flow. Không mặc định REMOVE nếu làm hỏng chức năng hợp lệ.

**Hỏi:** Source scanner báo 0 fields thừa nhưng vendor path không có quyền scan?

**Đáp:** Báo `UNVERIFIED_VENDOR_PATH`/coverage gap, không tuyên global PASS.

**Hỏi:** Trường tồn tại trong backup lịch sử nhưng hiện không thu nữa, có fail production release?

**Đáp:** Tách **future collection prevention** và **historic copy remediation**. Release/risk authority quyết định gate theo severity, evidence, legal/retention/hold và owner; không tuyên all copies deleted.

### 34.6. Rubric

| Tiêu chí | Đạt khi |
|---|---|
| Purpose/necessity | Có quyết định specific từng field |
| Collection inventory | Client/SDK/API/DB/event/log/vendor/AI included |
| Server enforcement | Explicit DTO/unknown-field/conditional rules |
| Precision | Coarse/local/derived/later alternatives reviewed |
| Third-party | Recipient-specific projections, scope/regions |
| Safe telemetry | No raw requests/secrets where not needed |
| Tests | Positive+negative, drift, SDK, tenant, boundary |
| Historical lifecycle | Retention/delete/restore gaps owned |
| Governance | RACI/approver/evidence/exception |
| Reporting | Claims limited to observed current scope |

## 35. Những sai lầm phổ biến khi ký checklist

| Sai lầm | Tại sao chưa đạt | Hướng đúng |
|---|---|---|
| “Form ít fields nghĩa collection đã tối giản.” | SDK, API, logs còn | Inspect actual boundaries |
| “Field optional không ảnh hưởng minimization.” | Client có thể auto-send | Conditional actual payload checks |
| “Server ignore nên không sao.” | Gateway nhận/log bytes | Fix client and ingress |
| “DB column không có nghĩa không thu.” | SDK/vendor/queues khác | Full flow inventory |
| “Có consent thì mọi field hợp lệ.” | Necessity/purpose còn thiếu | Independent field rationale |
| “Encryption thay việc bỏ field.” | Vẫn thu nội dung | Remove unnecessary collection |
| “Mask UI nghĩa không nhận raw.” | API/DB still receive | Server projection/source minimization |
| “Hash phone là anonymous.” | Linkability/reversal risk | Synthetic/aggregate/protected token |
| “Một screen chỉ có 3 inputs chắc đạt.” | Hidden properties/permissions | SDK/mobile network review |
| “Date of birth cần vì schema NOT NULL.” | Technical coupling | Redesign data contract/schema |
| “Vendor API có fields nên gửi hết.” | Max schema ≠ purpose need | Recipient-specific allowlist |
| “Chỉ QA test, không cần purpose.” | Nonprod collection/copies | Synthetic data governance |
| “Unknown field tự INTERNAL để dễ chạy.” | Unclassified data path | Review/quarantine |
| “DTO là entity cho nhanh.” | Mass assignment, extra fields | Use-case DTO |
| “`ignoreUnknown=false` annotation chắc reject.” | ObjectMapper global config | Real integration test |
| “Dùng JSON map linh hoạt không rủi ro.” | Unknown nested fields | Schema policies |
| “Trường được thu trước để dùng sau.” | Speculative collection | Collect later |
| “Đưa exact GPS làm analytics cho chính xác.” | Precision excess | Coarse alternatives |
| “Dữ liệu không định danh trực tiếp thì public.” | Quasi-ID/inference | Contextual classification |
| “Free text chỉ là string.” | Có thể chứa secrets/PII | Structured inputs, guardrails |
| “User tự nhập nên không cần minimize.” | Purpose/need still applies | Guided, bounded collection |
| “File upload là một field đơn.” | Pages/EXIF/OCR extracts | Content/metadata classification |
| “Có data catalog nghĩa tất cả field cần.” | Inventory ≠ necessity | Owner rationale |
| “Một purpose chung analytics là đủ.” | Too broad | Specific events/fields |
| “Default analytics bật luôn vì SDK.” | Auto-capture hidden | Explicit vendor config |
| “Session replay che password input là đủ.” | DOM and texts elsewhere | Route-level and field test |
| “Một synthetic canary PASS = prod safe.” | Context/version different | Scoped evidence |
| “AI prompt policy ngăn lấy raw data.” | Tool might retrieve | Source-side ACL/projection |
| “Warehouse dùng aggregate nên không lộ raw.” | Underlying export/joins | BI output checks |
| “Remove API field là đã xóa lịch sử.” | Logs, backups, copies persist | Historical lifecycle |
| “SDK tắt tracking nghĩa không còn crash telemetry.” | Multiple SDK modules | Separate event paths |
| “KPI field coverage 100% nghĩa toàn công ty đạt.” | Shadow sources | Denominator and limitations |
| “Scanner offline = không có overcollection.” | No visibility | Source-health gap |
| “Không thấy external read nghĩa không thu sai.” | Collection distinct from exfil | Verify separately |
| “Finding extra field = confirmed data theft.” | Outcome overclaim | Evidence semantics |
| “Giảm field càng nhiều càng tốt dù hỏng checkout.” | Function correctness | Necessity proportionality |
| “Field có legal retention thì phải thu trước.” | Retention ≠ collection necessity | Business/legal review |
| “Một approved processor được nhận mọi fields.” | Different purposes | Projection and recipient scope |
| “Role QA có thể đọc raw logs để verify.” | Oversharing evidence | Safe metadata/JIT |
| “Reviewer có thể tự approve own high-risk exception.” | SoD | Delegated independent authority |
| “Schema field mới chưa có owner, vẫn cho qua.” | Unreviewed collection | Release gate review |
| “Old mobile versions không ảnh hưởng.” | Stale clients collect | Monitor/deprecate |
| “Rollback mặc định an toàn.” | Old SDK defaults return | Policy compatibility |
| “New marketing field không ảnh hưởng checkout.” | Shared DTO/autocapture | Cross-purpose review |
| “Device ID chỉ kỹ thuật nên không cần label.” | Linkable personal data | Category/context review |
| “Metrics dùng email tiện debugging.” | Copies PII into telemetry | Opaque/categorical labels |
| “Log scrub downstream đủ.” | Upstream processors saw raw | Minimize before send |
| “Vendor ACK chứng minh không còn bản sao.” | No downstream visibility | Scoped assurance |
| “Một release PASS không cần review lại.” | Config/schema drift | Event-driven evidence |
| “Không có field trong DB = không có trong request.” | Different boundaries | Client/gateway test |
| “Một trường có 2 purposes nên dùng tự do.” | Purpose reuse rules | Per-activity decisions |
| “Retain toàn bộ raw document để OCR dễ hơn.” | Unnecessary data copies | Selective extraction/TTL |
| “Owner im lặng nghĩa field cần.” | No evidence | Escalate unknown |
| “Overcollection chỉ là privacy, không phải security.” | Broad attack surface | Security/privacy partnership |
| “Test logs có real payload không đáng lo.” | Secondary copies | Synthetic-first and safe logs |
| “Checklist yêu cầu tick Yes bằng mọi giá.” | Metric gaming | HOLD with blockers |

## 36. Lộ trình triển khai production field minimization

### 36.1. Giai đoạn 0 — Scope and inventory

- Chọn data product, user journeys, APIs, mobile SDK versions.
- Lập danh sách fields/source/sinks/owners.
- Phân loại personal/financial/credential/behavioral/unstructured.
- Liệt kê downstream recipients, logs, backups, AI, analytics.
- Xác định coverage gaps và unknown paths.
- Ghi source health và evidence version.

### 36.2. Giai đoạn 1 — Necessity decisions

- Business owner định purpose và testable necessity.
- Review alternatives: local, derive, later, optional, coarse, structured.
- Xác định conditional rules và exceptions.
- Privacy/legal reviews where applicable.
- Tách permitted purpose khỏi server/SDK controls.
- Freeze/reject unreviewed new sensitive fields.

### 36.3. Giai đoạn 2 — Implement

- Update UI/mobile field payloads.
- Disable unused SDK auto-capture/settings.
- Introduce explicit DTOs and validation.
- Remove old entity mass assignment.
- Scope event schemas/CDC outputs.
- Filter vendor/AI/BI sharing projections.
- Safe structured logs/telemetry.
- Align persistence/retention data products.

### 36.4. Giai đoạn 3 — Test and evidence

- Synthetic positive/negative forms and API tests.
- Unknown field, stale mobile client, schema diff tests.
- SDK/network payload and session replay tests.
- No raw PII in gateway/APM/logs.
- Wrong tenant/recipient authorization cases.
- Mock vendor/AI payload tests.
- Source health and coverage checks.
- Performance/functional regression.
- Report findings with owners/priority.

### 36.5. Giai đoạn 4 — Controlled release

- Review complete field contract versions.
- Ensure hard denies/current approvals and owner decision.
- Release with canary and safe metadata observation.
- Monitor unexpected field path counts.
- Stop/review if SDK config drift or security incident.
- Revalidate rollback client/server/event compatibility.
- Track exception expiry.

### 36.6. Giai đoạn 5 — Sustain

- Periodic + event-driven field inventory recertification.
- SDK/provider/AI model/feature flag change triggers.
- Regular schema drift tests and safe canaries.
- Remove old unused fields with lifecycle plan.
- Historical copy remediation and restore tests.
- Integrate “why necessary?” into product design reviews.
- Maintain user-friendly workflows and synthetic test fixtures.
- Measure quality/utility alongside data collection reduction.

### 36.7. Đừng chỉ dùng “number of fields removed”

Một field thực sự necessary có thể tránh customer harm, trong khi một secret field bị auto-captured là serious risk. Success metrics cần **evidence coverage, risk, functional correctness, residual copies, incident trends**, không khuyến khích xóa tối đa bất chấp nghiệp vụ.

## 37. Bộ tiêu chí audit bằng chứng theo bốn tầng

### 37.1. Tầng 1 — Policy/documentation

Có purpose, field decisions, owner, classification, release version và planned controls. **Chưa chứng minh triển khai**.

### 37.2. Tầng 2 — Config/code

DTO, SDK flags, event schema, gateway/APM configuration, vendor projection, retention settings đã thay. **Chưa chứng minh runtime hoàn toàn đúng**.

### 37.3. Tầng 3 — Tests

Synthetic positive/negative, schema drift, SDK network, logging and tenant/recipient tests chạy và có evidence. **Không tự chứng minh mọi production client/device/version hoạt động tương tự**.

### 37.4. Tầng 4 — Scoped runtime observation

Production-safe metadata hoặc approved controlled observation cho selected endpoints/version/time confirms actual field paths/sinks. Cần report source health và unknowns; vendor internal processing có thể vẫn unverified.

### 37.5. Bằng chứng lifecycle riêng

Historical copies/retention/deletion/restore targets có state khác **no-new-collection**. Một ứng dụng có thể đã dừng thu field vào hôm nay nhưng backup tuần trước vẫn có nó theo policy. DoD phân biệt prevention và remediation.

### 37.6. Mẫu evidence table

| Question | Evidence | Owner | State |
|---|---|---|---|
| Fields có purpose cần thiết? | Reviewed purpose–field matrix | Data owner | REVIEW_REQUIRED |
| UI/mobile không gửi extra? | Synthetic network test | Frontend/mobile | NOT_RUN |
| Server chặn unknown/mass assignment? | HTTP integration test | Backend | NOT_RUN |
| SDK analytics property scope đúng? | SDK payload config diff | Analytics owner | NOT_RUN |
| No raw payload in gateway/APM? | Synthetic sentinel test | Observability | NOT_RUN |
| Vendor chỉ nhận projection? | Contract + output test | Integration owner | NOT_RUN |
| Retention/history addressed? | Copy ledger/deletion plan | Data lifecycle | REVIEW_REQUIRED |
| Source health complete? | Collector/SDK coverage | Assurance | NOT_RUN |

**Không có test nào ở đây đã chạy trong production**; bảng là template cho người học.

## 38. Definition of Done cho checklist “Đã tối giản field thu thập”

### 38.1. DoD theo scoped release

Một feature/release có thể đánh dấu `VERIFIED_IN_SCOPE` khi:
1. Scope includes named user journeys/endpoints, versions, SDKs, recipients và sinks.
2. Field inventory current/complete trên known eligible population.
3. Mỗi accepted field có purpose/necessity/owner.
4. Required/optional/conditional/later/local/derived/remove decisions đã implement.
5. Unknown fields và mass assignment không fail-open.
6. Client/SDK sender không thu thừa theo audited test.
7. API/server and ingress/telemetry paths xử lý đúng.
8. Database/events/caches/BI/vendors/AI chỉ nhận approved projections.
9. Sensitivity/granularity/retention/classification reviewed.
10. Positive and negative synthetic tests passed.
11. Production observation trong scope có source-health evidence.
12. Open critical gaps and exceptions được xử lý theo release policy.
13. Historical copies/retention/remediation có owner/state riêng.
14. Re-review triggers/rollback and monitoring đã có.
15. Risk/authority sign-off và limitations lưu trong evidence register.

### 38.2. Không ép “all yes”

Nếu một SDK third-party chưa kiểm được auto-properties, ghi `UNVERIFIED` và escalations. Nếu field cần nhưng legal basis chưa được xác định, đặt `LEGAL_REVIEW_REQUIRED`; đừng đổi thành `NECESSITY_PASS` là đủ release. Nếu historical backups còn, báo separately.

### 38.3. Một mẫu release decision

```yaml
decision_ref: COLLECTION-MIN-RELEASE-TEST-038
feature_ref: CHECKOUT_V3
policy_ref: FIELD_MINIMIZATION_V4
scope:
  clients: [WEB_V3, MOBILE_V3]
  endpoints: [DELIVERY_CHECKOUT, PICKUP_CHECKOUT]
  sdk_config_ref: ANALYTICS_TEST_V3
  recipient_refs: [CARRIER_TEST, INVOICE_TEST]
gates:
  necessity_matrix: REVIEW_REQUIRED
  client_payload_negative_tests: NOT_RUN
  server_unknown_field_test: NOT_RUN
  sdk_autocapture_test: NOT_RUN
  log_sentinel_test: NOT_RUN
  downstream_projection_test: NOT_RUN
  runtime_source_health: NOT_RUN
historical_data:
  review_state: PENDING
approval:
  data_owner_ref: PENDING
  release_authority_ref: PENDING
  exception_ref: NONE
decision: HOLD
status: illustrative_only
```

Không dùng test template làm chữ ký có hiệu lực. Approval thực cần trusted identities, evidence refs và contract/version binding.

### 38.4. Evidence scope khi tuyên PASS

Nên diễn đạt kiểu:

“Đã kiểm chứng Checkout V3 trong các flow Home Delivery/Pickup, web/mobile versions đã nêu, qua client payload, API server DTO, event schema, gateway/SDK telemetry và recipient tests theo bộ evidence; không có unapproved fields trong **các đường và thời điểm được kiểm**. Các third-party/internal copies hoặc client versions ngoài scope được ghi riêng.”

Tránh “không còn thu thập bất kỳ dữ liệu không cần thiết nào trên toàn doanh nghiệp”.

### 38.5. Chưa phải legal/compliance certification

Một technical checklist đạt không tự bảo đảm các nghĩa vụ pháp lý cho mọi category/jurisdiction. Privacy/legal/business owner có đánh giá riêng; technical reviewer cung cấp evidence, không giả mạo legal conclusions.

## 39. Checklist production cuối cùng — đã tối giản field thu thập?

### 39.1. Purpose và necessity

- [ ] Có data product/use case/scope cụ thể.
- [ ] Mọi field được thu có named owner.
- [ ] Mọi field có purpose statement đủ hẹp.
- [ ] Necessity được giải thích bằng testable function.
- [ ] Field “future use” đã bị challenge.
- [ ] Có review alternatives derive/later/coarse/local.
- [ ] Field optional không vô tình bắt buộc.
- [ ] Field conditional chỉ thu trong đúng business state.
- [ ] Sensitive field có riêng classification/controls.
- [ ] Legal/privacy assessment thực hiện khi áp dụng.
- [ ] Consent/choice không thay necessity.
- [ ] Purpose khác không tự reuse accepted field.
- [ ] Không tự đánh dấu UNKNOWN = acceptable.
- [ ] Rationale/owner có evidence time và version.

### 39.2. Form, mobile, SDK và API

- [ ] Web forms chỉ có field cần cho journey hiện tại.
- [ ] Hidden/autofill fields không bị gửi ngoài purpose.
- [ ] Mobile SDK auto-capture được inventory/version.
- [ ] Device permissions phục vụ use case đã review.
- [ ] SDK vendor event properties có allowlist.
- [ ] Analytics/session replay không thu raw inputs không cần.
- [ ] API requests dùng dedicated DTOs.
- [ ] Không bind raw persistent entity từ untrusted JSON.
- [ ] Unknown field behavior đã test thực.
- [ ] Conditional required/optional semantics test.
- [ ] PATCH/GraphQL nested paths có field allowlist.
- [ ] No user-supplied `purpose=approved` bypass.
- [ ] Tenant/actor/object scope verified server-side.
- [ ] New field/schema/SDK changes trigger review.
- [ ] Stale mobile versions có deprecation plan.
- [ ] Client và server đều được test với synthetic values.

### 39.3. Database, event, logging và recipients

- [ ] DB columns/JSONB/nested paths được inventory.
- [ ] Generated/default fields được review.
- [ ] Kafka events không serialize full entities unnecessarily.
- [ ] CDC/before-images/DLQ retention and access assessed.
- [ ] Redis/cache/search/index copies có lifecycle.
- [ ] Gateway/WAF/CDN không log raw unnecessary payload.
- [ ] Application validation errors không echo raw values.
- [ ] APM/trace/crash reports chỉ có safe attributes.
- [ ] Metric labels không chứa email/phone/credentials.
- [ ] Session replay sensitive routes/inputs excluded.
- [ ] Files/OCR/EXIF/unstructured notes có minimal scope.
- [ ] Vendor carrier/invoice projections theo recipient/purpose.
- [ ] BI underlying exports được kiểm, không chỉ chart.
- [ ] AI prompts/tools/chunks/outputs được scope theo necessity.
- [ ] Third-party processor/subprocessor paths được review.
- [ ] No raw request body in routine support tickets.
- [ ] Logging source health và scan coverage hiện hành.

### 39.4. Lifecycle, testing, governance và release

- [ ] Retention/deletion từ mục đích và lifecycle events xác định.
- [ ] Không tự reset retention clock khi data được copy.
- [ ] Historical field copies có remediation owner.
- [ ] Backups/restore reconciliation được review.
- [ ] Test/dev data synthetic-first.
- [ ] Có positive AND negative collection tests.
- [ ] Fake sensitive markers không xuất hiện ở unsafe sinks.
- [ ] Actual client/SDK/network payloads được kiểm trong scope.
- [ ] CI schema-diff/review gate không fail open.
- [ ] Unscannable sources/unknowns vẫn nằm trong báo cáo.
- [ ] Critical unreviewed fields không bị KPI trung bình che.
- [ ] No mass-assignment/security bypass after field changes.
- [ ] Functional regression/UX/accessibility test đạt.
- [ ] Third-party/AI SDK updates có change trigger.
- [ ] Risk exceptions có authority/expiry and SoD.
- [ ] Incident runbook phân biệt collection và disclosure.
- [ ] Copy remediation verified target-specific, not global claim.
- [ ] Rollback không tự bật old auto-capture.
- [ ] Production observation và source health evidence mới.
- [ ] Checklist PASS/HOLD đúng scope and version.
- [ ] Chưa tự nhận đã QA chuyên môn/publish ngoài STEP được giao.

## 40. Tổng kết: mỗi field thu vào phải có lời giải thích và bằng chứng

Một production review tốt đặt sáu câu hỏi:

1. **Vì sao field này cần?** Mục đích/chức năng/necessity cụ thể, owner và phương án ít thông tin hơn?
2. **Khi nào mới cần?** Context, optional/conditional, collect later, coarsen, local/derived data thay vì default?
3. **Ai và hệ nào đang thực sự thu?** Web/mobile/SDK, HTTP edge, Spring Boot API, GraphQL/events, database, logs, analytics và partner/AI?
4. **Field đi đến đâu?** Tenant, recipient, purpose, vendor, BI, cache, event, backup và test copies — có giới hạn và retention không?
5. **Điều gì ngăn thu thừa?** Server DTO/field allowlist, no mass assignment, SDK config, safe telemetry, source-side projections, schema-drift gates?
6. **Bằng chứng nào đủ để ký?** Purpose–field matrix, positive/negative synthetic tests, version-bound source-health/runtime checks, independent review, limitations và historical data remediation?

**Ghi nhớ:** **“Đã tối giản field thu thập” không có nghĩa là form đã bỏ bớt vài ô hoặc database đã mã hóa.** Nó có nghĩa tổ chức đã **chứng minh necessity cho từng field trong từng mục đích, giảm thông tin ngay tại nguồn, thu đúng thời điểm/độ chính xác và chỉ truyền tới đúng bên nhận**, đồng thời chặn field lạ ở API/SDK/event, hạn chế free text và không tạo bản sao raw trong logs, BI, backups, test hoặc AI. Kiểm tra bằng **negative tests và evidence trong phạm vi thực tế**, không chỉ bảng policy hay một tỷ lệ KPI xanh. Khi còn client/SDK/vendor sources chưa quan sát hoặc historical copies chưa xử lý, **giữ trạng thái UNKNOWN/PARTIAL và chủ sở hữu rõ ràng**. **Chỉ đánh dấu production checklist PASS cho phiên bản, luồng và hệ nhận đã thực sự được xác minh; mọi field mới hoặc thay đổi mục đích đều phải được đánh giá lại.**











