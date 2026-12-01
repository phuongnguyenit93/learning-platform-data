# Test masking — Kiểm thử khả năng che dữ liệu nhạy cảm theo mục đích, vai trò và toàn bộ đường đi

## 1. Test masking là gì và cần chứng minh điều gì?

**Test masking** là tập hợp các hoạt động thiết kế dữ liệu kiểm thử, tiêu chí đúng/sai, phép kiểm tra tự động và xác minh vận hành nhằm chứng minh rằng **dữ liệu được che, rút gọn hoặc loại bỏ đúng chính sách**, trên **đúng trường, đúng bản ghi, đúng vai trò, đúng mục đích và đúng điểm xuất dữ liệu**. Một bài test masking tốt không chỉ hỏi “email có biến thành `a***@example.invalid` không?”, mà còn hỏi “người nhận có được thấy email ở dạng này không, có bị lộ ở đường phụ không, có thể suy ra thông tin qua tập truy vấn không và việc masking có phá chức năng cần thiết không?”.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, **Test masking** liên kết với kiểm kê và phân loại dữ liệu, xác định mục đích xử lý, giới hạn thu thập/chia sẻ, masking/redaction, kiểm soát DB/API, log/telemetry, test data, retention, xóa và các bản sao. Chính sách bảo vệ chỉ có ý nghĩa khi có phép đo chứng minh nó được thực thi qua những kênh người dùng hoặc hệ thống có thể tiếp cận.

Ví dụ tổng hợp:

~~~text
Production-like source: full_name, email, phone, government_id, order_total
  -> Support API: display_name, masked_phone, status
  -> Finance API: aggregated order totals, no contact fields
  -> Analytics: approved coarse groups with suppression
  -> App logs: route/status/policy decision, no raw values
  -> QA fixtures: generated synthetic records
  -> Export: no raw PII without separately authorized workflow
~~~

Nếu support API trả `phone=******1234` đúng như unit test, nhưng HTTP access log lại ghi `phone=0900001234`, công việc masking **chưa hoàn tất theo mục tiêu bảo vệ dữ liệu**.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt unit test masking function với kiểm thử **end-to-end data exposure**.
2. Tạo masking test contract theo **field, classification, purpose, actor, tenant, recipient, retention**.
3. Thiết kế dữ liệu synthetic có edge cases mà không lấy dữ liệu cá nhân production.
4. Kiểm thử static masking, dynamic masking, redaction, tokenization, pseudonymization và omission.
5. Kiểm tra **row-level authorization** độc lập với che giá trị cột.
6. Viết test cho SQL view, Spring Boot API, serialization, export, log, tracing, events và các bản sao.
7. Dùng negative/security tests để tìm bypass qua raw tables, query parameters, fallback responses, role inheritance và cache.
8. Đánh giá linkability, differencing và inference mà không coi masked data tự nhiên là anonymous.
9. Kiểm soát regression khi schema, role, masking policy, SDK hoặc provider thay đổi.
10. Tạo evidence, dashboard và runbook cho masking failure mà không lưu thêm dữ liệu nhạy cảm.

### 1.2. Ba tiêu chí chất lượng

- **Confidentiality:** Không lộ dữ liệu ngoài allowed scope.
- **Correctness:** Giá trị masked/omitted đáp ứng contract, không phá nhu cầu được phê duyệt.
- **Completeness:** Tất cả đường ra có thể phục vụ/copy dữ liệu đều được bao phủ hoặc có trạng thái gap rõ.

Test đúng format nhưng thiếu đường đi (ví dụ chỉ test API 200 mà quên CSV export) có thể cho cảm giác an toàn giả. Test chỉ check không chứa số điện thoại thật nhưng làm hỏng tính năng xác thực cũng chưa đạt.

## 2. Phạm vi và các thuật ngữ thường bị nhầm

| Cơ chế | Mục tiêu | Ví dụ | Điều cần test |
|---|---|---|---|
| **Masking** | Che một phần/toàn bộ khi hiển thị | `******1234` | Không lộ quá phần approved |
| **Redaction** | Loại nội dung nhạy cảm | `[REDACTED]` | Không sót free text/nested fields |
| **Omission** | Không đưa field vào output | Không có `government_id` | Field thật sự vắng mặt, không chỉ `null` |
| **Static data masking** | Biến đổi bản sao/dataset | Synthetic-like QA copy | Output không còn raw data ở bản được công bố |
| **Dynamic data masking** | Che khi truy vấn/hiển thị | Masked DB view/API response | Đúng role/session/tenant trên từng đường đọc |
| **Tokenization** | Thay bằng token có kiểm soát | `tok_opaque_42` | Không decode trái quyền; mapping được bảo vệ |
| **Pseudonymization** | Thay định danh bằng reference | Stable `subject_ref` | Linkability và purpose limitation |
| **Aggregation** | Kết quả nhóm thay row-level | Revenue theo tháng | Ngăn nhóm nhỏ/differencing |
| **Anonymization** | Giảm nguy cơ nhận diện theo threat model | Dataset đã review | Không tự suy từ regex/hashing |
| **Encryption** | Bảo mật qua cryptography/key | Ciphertext at rest | Không thay authorization/allowed output |
| **Row-level access** | Cho phép/khước từ bản ghi | Tenant A không thấy B | Không dùng column mask thay row filter |
| **Retention/deletion** | Xử lý vòng đời | Hết hạn snapshot/log | Mask không thay xóa dữ liệu |

### 2.1. “Đã được mask” không bằng “không còn dữ liệu cá nhân”

Giữ last-4 của số điện thoại, domain email, ZIP/postal code, timestamp hoặc stable customer ID vẫn có thể liên kết với một người, nhất là nếu query có nhiều điều kiện lọc. Test masking phải đánh giá **context và khả năng suy luận**, không gắn nhãn “anonymous” chỉ vì chuỗi có dấu `*`.

### 2.2. Masking có thể làm lộ qua độ dài/định dạng

Ví dụ:

~~~text
raw: 0912345678  -> masked: ******5678
raw: 1234        -> masked: 1234
raw: 12345       -> masked: *2345
~~~

Một hàm cắt last-4 ngây thơ trả nguyên số ngắn và lộ dữ liệu. Test edge cases cần yêu cầu **short values phải full-redact/omit hoặc theo policy an toàn**, thay vì áp một biểu thức cho mọi input.

### 2.3. Không test giá trị masked mà bỏ qua quyền raw reveal

Một số use case có workflow xem dữ liệu đầy đủ được cấp quyền riêng (ví dụ xác minh danh tính có case ID). Test phải đảm bảo người không có quyền bị từ chối và người có quyền chỉ reveal trong **đúng scope, mục đích, TTL và audit policy**. Test không nên giả định “không ai được xem raw trong mọi tình huống” nếu contract cho phép ngoại lệ hợp lệ.

## 3. Test oracle: chính sách là nguồn quyết định đúng/sai

**Test oracle** là quy tắc để biết kết quả mong đợi. Không nên hardcode “mọi email chỉ được thấy 3 ký tự đầu” nếu thực tế support không cần biết email, finance chỉ cần aggregate, account owner được xem thông tin của chính họ và fraud team có quy trình reveal riêng.

### 3.1. Data necessity matrix làm tiêu chí test

| Data field | Support agent | Finance analyst | Tenant customer | QA synthetic | Public/API external |
|---|---|---|---|---|---|
| Full name | Display name khi cần | Omit | Own profile theo quyền | Synthetic | Omit |
| Email | Omit hoặc hint có điều kiện | Omit | Own profile theo quyền | Synthetic | Omit |
| Phone | Masked suffix nếu cần | Omit | Own profile theo quyền | Synthetic | Omit |
| Government ID | Omit | Omit | Omit hoặc protected flow riêng | Synthetic marker | Omit |
| Order ID | Scoped opaque ref | Aggregate/ref theo purpose | Own orders only | Synthetic | Omit |
| Amount | Khi ticket cần | Aggregate | Own order details | Synthetic | Only approved aggregate |
| Free-text ticket | Scoped and redacted | Omit | Own authorized ticket | Fabricated | Omit |
| Tenant ID | Trusted internal context | Approved aggregate grouping | Không expose cross-tenant | Test tenant refs | Omit |
| Token/credential | Never raw in output | Never | Never | Fake/disabled only | Never |

Ma trận là **ví dụ**, không phải quy định áp dụng mọi tổ chức. Mỗi cell cần có owner, purpose, output contract, retention và regulatory/contract review khi cần.

### 3.2. Kiểm thử theo cặp actor × endpoint × field

Một test chỉ gửi request bằng admin và kiểm dấu `***` không chứng minh policy áp dụng cho support agent. Nên dựng test combinations:

~~~text
actor_context:
  authenticated_tenant: TENANT-TEST-A
  role: SUPPORT_AGENT
  assigned_case_ref: CASE-TEST-A1
resource:
  owner_tenant: TENANT-TEST-A
  owner_subject: SUBJECT-TEST-A1
  classification: CONFIDENTIAL
operation:
  endpoint: GET /support/cases/{caseRef}
  requested_fields: [summary, phone_hint]
expected:
  readable_rows: assigned_case_only
  phone_hint: policy_masked
  government_id: absent
  raw_email: absent
  no_log_secret_marker: true
~~~

### 3.3. Tách outcome **deny** và **masked response**

Nếu user không có quyền nhìn một record, hệ thống cần **deny/không phục vụ bản ghi**, không “trả bản ghi tenant B đã mask” rồi coi như an toàn. Field-level masking và row-level authorization là hai quyết định độc lập.

### 3.4. Các trường cần absent phải thật sự absent

Trong JSON, `"governmentId": null` có thể vẫn cho thấy field tồn tại, schema shape, hoặc gây serializer compatibility khác `governmentId` bị omit. Với trường nhạy cảm không được phép công bố, test đúng **serialization contract**, không chỉ matcher kiểm giá trị là null.

## 4. Threat model: masking có thể bị bypass ở đâu?

~~~mermaid
flowchart TD
  A["Source DB / object store"] --> B["Query / masked DB view"]
  A --> C["Admin/raw export paths"]
  B --> D["API service projection"]
  D --> E["JSON / GraphQL / gRPC"]
  D --> F["CSV / PDF / BI export"]
  D --> G["Cache / search index"]
  D --> H["Events / Kafka / DLQ"]
  D --> I["Logs / metrics / traces"]
  C --> J["QA/local datasets"]
  E --> K["Browser / client / CDN"]
  F --> L["Third-party recipient"]
  G --> K
  H --> L
  I --> L
  J --> M["Git / CI / AI tooling"]
~~~

### 4.1. Những đường bypass phổ biến

- Truy cập bảng gốc thay vì masked view.
- Truy cập API route cũ hoặc query parameter `includeAll=true`.
- Role membership/default grants cho quyền không mong đợi.
- RLS bị bypass do view owner hoặc privileged DB account.
- DTO/ORM serializer thêm trường mới sau schema migration.
- Dynamic GraphQL/JSON fields lộ nested data.
- Error stack, request/response log hoặc SQL bind values chứa raw PII.
- CSV/PDF/download endpoint dùng raw data không qua masking layer.
- Cache key/timing/ETag hoặc CDN serving biến thể dữ liệu của user khác.
- Service event và retry/DLQ chứa toàn payload raw.
- Debug header/tracing baggage giữ token/contact.
- Data science notebook, local DB hoặc test snapshot giữ production data.
- Kết hợp nhiều masked responses để tái suy ra giá trị.

### 4.2. Runtime principal quan trọng

Nếu app dùng account có `SELECT` trên raw table, unit test “masked function works” không chứng minh không có code path bypass. Integration tests phải chạy dưới **runtime identity thực** và kiểm tra effective privileges, không chỉ test với migration owner/superuser.

### 4.3. Phạm vi dữ liệu có thể bị lộ từ derivatives

Không chỉ kiểm source: index, materialized view, BI extract, search cache, feature store và backup có thể giữ raw values riêng. Một thay đổi masking policy không tự mutate những bản đã xuất trước đó.

## 5. Thiết kế dữ liệu synthetic có marker và expected outcomes

### 5.1. Tuyệt đối không cần hồ sơ thật để kiểm masking function

Tạo contact/identity **giả nhưng có cấu trúc**, với dữ liệu rõ ràng để phát hiện leaks. Dùng domain reserved như `example.invalid`; nếu test email/SMS, dùng sinks/stubs không phát sinh liên lạc thật.

~~~yaml
masking_fixture:
  dataset_ref: masking-test-v1
  provenance: generated_without_production_records
  tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
  users:
    - user_ref: USER-TEST-A1
      tenant_ref: TENANT-TEST-A
      full_name: "Sample Customer A"
      email: "privacy.marker.a@example.invalid"
      phone: "+84000001234"
      government_id: "SYNTHETIC-ID-000001"
      free_text: "TEST_SECRET_MARKER_A"
    - user_ref: USER-TEST-B1
      tenant_ref: TENANT-TEST-B
      full_name: "Sample Customer B"
      email: "privacy.marker.b@example.invalid"
      phone: "1234"
      government_id: "SYNTHETIC-ID-000002"
      free_text: "TEST_SECRET_MARKER_B"
  expected:
    support_tenant_A:
      forbidden_raw_markers:
        - "privacy.marker.a@example.invalid"
        - "TEST_SECRET_MARKER_A"
        - "SYNTHETIC-ID-000001"
      tenant_B_records: invisible
    finance:
      contact_fields: absent
    logs:
      synthetic_secret_marker: absent
~~~

### 5.2. Fixture phải bao phủ dữ liệu khó

| Loại edge case | Ví dụ dữ liệu tổng hợp | Rủi ro |
|---|---|---|
| NULL và missing | `null`, omitted property | Lộ existence / mapping sai |
| Empty/whitespace | `""`, `"  "` | Bypass mask do early return |
| Short input | `"7"`, `"1234"` | Last-N reveal tất cả |
| Very long string | 10.000 ký tự test | Performance, truncation |
| Unicode | Tiếng Việt có dấu, emoji, combining marks | Tách sai grapheme, format |
| Multi-line | CR/LF/TAB trong free text | Log injection, redaction fail |
| Invalid email | `"abc"`, `"@example.invalid"` | Regex/fallback lộ raw |
| Encoded payload | URL/base64/escaped JSON | Detector chỉ nhìn dạng plain |
| Nested JSON | `{"contact":{"email":"..."}}` | Field allowlist bỏ nested |
| Arrays | Nhiều contacts/attachments | Bỏ phần tử ngoài đầu |
| Duplicate values | Một email ở nhiều record | Join/linkability |
| Locale/timezone | `vi-VN`, UTC/DST boundaries | Formatting/consistency |
| Multiple tenants | Tenant A/B có cùng local ID | Cross-tenant access |
| Deleted/held subjects | Records trạng thái khác | Retention/visibility rules |
| Free-text secret | Marker trong message body | Redaction khó tổng quát |
| CSV formula-like | `"=1+1"` | Export injection risk riêng |
| Binary/document | PDF/image EXIF/metadata | Lộ ngoài text-based scanner |

### 5.3. Test marker không thay chính sách

Một test “không chứa `TEST_SECRET_MARKER_A`” có thể pass khi hàm chỉ xóa marker nhưng vẫn trả raw email khác. Kết hợp **field-level contract assertions**, negative marker assertions, runtime authorization và kiểm tra toàn bộ allowed output.

### 5.4. Dữ liệu production giả danh vẫn có thể là dữ liệu thật

Một fixture được tạo từ production rồi đổi email có thể giữ location, rare combinations, timestamps và stable account IDs. Không gọi nó synthetic nếu nguồn gốc là records thật. Nếu trường hợp ngoại lệ cần masked production copy, phải có approval, provenance, transformation checks, recipient và retention riêng.

## 6. Các thuộc tính (properties) cốt lõi cần kiểm thử

Đừng chỉ chọn 5 inputs rồi assert đúng 5 expected strings. Xây **properties** có thể chạy với nhiều input synthetic.

### 6.1. Non-disclosure property

Khi actor không được phép raw, output không được chứa raw protected value hoặc biến thể trực tiếp ngoài approved disclosure.

~~~text
for each sensitive_field:
  if policy(actor, purpose, field) != RAW_ALLOWED:
      response[field] must satisfy masking_or_omission_contract
      no_other_allowed_output may expose raw protected value
~~~

Kiểm tra raw substring có ích nhưng không đủ cho encoded/derived values. Các trường permitted suffix có thể trùng với substring raw, nên assertions cần phân biệt **chính sách cho phép gì** với “không xuất hiện bất kỳ ký tự gốc nào”.

### 6.2. Bounded disclosure property

Nếu policy cho phép 4 chữ số cuối của số hợp lệ, phần còn lại không được tiết lộ. Với input ngắn quá ngưỡng, phải full mask/omit theo contract, không tiết lộ toàn giá trị.

### 6.3. Determinism và stability

Nếu cùng input, policy version và context thì cần stable output để UI/tests hoạt động, hãy kiểm tính deterministic. Nhưng nếu sử dụng randomized token hoặc salted transformations, deterministic output **không phải yêu cầu phổ quát**; cần test **khả năng tái tạo theo specification** thay vì hardcode.

### 6.4. Idempotence của pipeline masking

Một pipeline có thể được gọi hai lần qua nhiều layers. Cần xác định masking có cho phép lặp hay không: ví dụ `mask(mask(x)) == mask(x)` có thể là mục tiêu, nhưng không đúng cho mọi transformation. Nếu format nhận biết giá trị đã mask, phải ngăn việc xử lý lặp làm lộ raw hoặc phá UI; **đừng mặc định property này đúng với mọi engine**.

### 6.5. Type/shape compatibility

Masked phone có thể là string, trong khi field DB numeric; API DTO phải giữ schema contract hoặc dùng field riêng như `phoneHint`. Kiểm không vô tình serialize null/undefined khác mong đợi, không gây lỗi validation hay lưu hint trở lại source raw.

### 6.6. Authorization non-interference

Một actor tenant A không được nhận thêm rows/fields chỉ vì tenant B có data hoặc đổi một filter. Kiểm deny/visibility và các đường có khả năng leak existence qua count, sort, timing hoặc error.

### 6.7. Monotonic disclosure theo classification (khi policy quy định)

Nếu một field được nâng nhãn từ Internal lên Restricted, hệ thống không được tự mở thêm kênh công bố. Property phụ thuộc policy lattice và exceptions có phê duyệt. Test schema/label drift phải re-evaluate cả derived output.

## 7. Test masking functions: unit tests là tầng đầu, không phải toàn bộ

### 7.1. Ví dụ hàm Java an toàn theo policy minh họa

~~~java
public final class PhoneMasking {
    private PhoneMasking() {}

    /**
     * Hợp đồng minh họa:
     * - null -> null
     * - chỉ xử lý chuỗi 7..15 chữ số ASCII
     * - không hợp lệ hoặc quá ngắn -> "[REDACTED]"
     * - chỉ hiển thị 4 số cuối với phone hợp lệ
     * Không thay số điện thoại thực tế ở hệ thống.
     */
    public static String hint(String phone) {
        if (phone == null) {
            return null;
        }
        String digits = phone.replaceAll("[^0-9]", "");
        if (digits.length() < 7 || digits.length() > 15) {
            return "[REDACTED]";
        }
        return "****" + digits.substring(digits.length() - 4);
    }
}
~~~

Đây là hàm **giảng giải rule**, không phải phone validator production. Việc xóa mọi ký tự không phải số có thể chuyển input không hợp lệ thành số “có vẻ hợp lệ”; nếu ứng dụng dùng hint cho quyết định quan trọng, cần phân biệt normalization, validation, country code và dữ liệu trusted. Các chuỗi `****1234` vẫn có thể là PII/linkable.

### 7.2. JUnit 5 parameterized tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PhoneMaskingTest {
    @ParameterizedTest
    @CsvSource({
        "'0900001234', '****1234'",
        "'+84 900001234', '****1234'",
        "'1234', '[REDACTED]'",
        "'abc', '[REDACTED]'",
        "'', '[REDACTED]'"
    })
    void maskingMatchesContract(String input, String expected) {
        assertEquals(expected, PhoneMasking.hint(input));
    }
}
~~~

Với `null`, dùng một test riêng `assertNull(PhoneMasking.hint(null))`. Đây là ví dụ tự chứa về assertions; trong dự án thực cần test Unicode, control chars, malformed values và thống nhất format với policy.

### 7.3. Không chỉ assert mask đúng format

Một hàm trả `****1234` đúng nhưng application layer log raw input trước khi gọi hàm vẫn lộ. Sau unit tests, phải có **end-to-end tests** cho logs, serialization, DB role và export/third-party paths.

## 8. Kiểm thử omission và redaction ở serialization

### 8.1. Kiểm tra field vắng mặt thật

~~~json
{
  "customerRef": "customer-opaque-42",
  "displayName": "Customer A",
  "phoneHint": "****1234",
  "accountStatus": "ACTIVE"
}
~~~

Với support response contract này, `email`, `governmentId`, `shippingAddress` và `rawPhone` **không tồn tại**. Một test nên parse JSON tree, assert key list được duyệt, không chỉ tìm `"governmentId":null`.

### 8.2. Ví dụ MockMvc + JSON serialization tests

~~~java
// Pseudocode test outline, chạy với security fixtures và service được cấu hình.
// Không phải drop-in hoàn chỉnh nếu thiếu controller/security test setup.
mockMvc.perform(get("/api/support/cases/CASE-TEST-A1")
        .with(jwt().jwt(j -> j.subject("support-test-user"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.customer.phoneHint").value("****1234"))
    .andExpect(jsonPath("$.customer.email").doesNotExist())
    .andExpect(jsonPath("$.customer.governmentId").doesNotExist())
    .andExpect(jsonPath("$.customer.rawPhone").doesNotExist());
~~~

JWT test principal ở trên chưa tự cấp tenant/assignment; integration test thực phải thiết lập **trusted tenant context và authorization rules**. Không dùng `@WithMockUser(roles="ADMIN")` thay cho support-runtime identity.

### 8.3. Kiểm tra cả error serialization

4xx/5xx responses, validation errors, exception messages, stack traces và default error attributes có thể lộ raw input. Một controller có thể mask 200 OK nhưng Spring validation error echo trường email/phone trong `rejectedValue`. Test các đường lỗi với synthetic markers và safe error contract.

### 8.4. Nested arrays/GraphQL selection

GraphQL query selection hoặc JSON object mở rộng có thể serialize thêm field mới do resolver/DTO. Test field allowlist theo schema version, nested objects, arrays, collections, error extensions và alternative endpoints. Không tin naming convention `getMaskedUser()` nếu object vẫn giữ raw data.

## 9. API contract tests theo actor, purpose, tenant và endpoint

### 9.1. Ma trận role/tenant

| Actor | Resource | Operation | Kết quả kỳ vọng |
|---|---|---|---|
| Anonymous | Customer record | GET | Deny hoặc approved public projection |
| Customer A | Own profile | GET | Fields theo self-service policy |
| Customer A | Customer B | GET | Deny, không lộ existence ngoài policy |
| Support A assigned | Assigned ticket A | GET | Masked/omitted contact fields |
| Support A unassigned | Another ticket A | GET | Deny |
| Support A | Tenant B ticket | GET | Deny |
| Finance A | Order metrics A | GET | Approved aggregate, no raw contacts |
| QA synthetic | Test fixture | GET | Synthetic fields, test rules |
| Vendor integration | Shipment A | GET | Only purpose/contract fields |
| Privileged reveal role | Approved case/subject | Reveal | Raw only within authorization/audit |
| Privileged role | Expired reveal case | Reveal | Deny |
| Service identity | External export | POST | Separate export permission required |

### 9.2. Cần test permission chứ không chỉ role string

`SUPPORT_AGENT` chỉ là nhãn; hiệu lực còn phụ thuộc tenant, resource assignment, case status, purpose và authorization service. Test direct privilege, inherited membership, token expiry, backend route access, request context spoofing và policy changes.

### 9.3. Tính nhất quán giữa API versions

Một API v2 đã mask nhưng API v1 chưa sunset vẫn trả raw contact. Inventory toàn bộ routes/versions và test regression trên những bề mặt công bố còn accessible. Không coi implementation mới an toàn nếu có legacy bypass.

### 9.4. Deny không được trả thông tin thừa

Một lỗi `403: user jane@example.invalid belongs to tenant B` đã lộ dữ liệu ngay cả khi status là 403. Error messages và headers nên cung cấp thông tin tối thiểu, tránh mô tả existence/PII của subject ngoài phạm vi.


## 10. Test masking ở database: views, RLS và quyền nguồn

### 10.1. Column masking khác row isolation

Một masked SQL view có thể hiển thị `phone_hint` thay vì `phone` nhưng vẫn trả rows của mọi tenant. Vì vậy test phải có hai bộ assertions: **fields đúng projection** và **rows đúng authorization scope**.

### 10.2. Dữ liệu synthetic và view SQL minh họa

~~~sql
-- Test fixture trong schema cô lập, không phải bảng production.
CREATE TABLE qa_private_customers (
    customer_ref text PRIMARY KEY,
    tenant_ref text NOT NULL,
    email text,
    phone text,
    government_id text,
    account_status text NOT NULL
);

INSERT INTO qa_private_customers
    (customer_ref, tenant_ref, email, phone, government_id, account_status)
VALUES
    ('CUSTOMER-TEST-A1', 'TENANT-TEST-A',
     'privacy.marker.a@example.invalid', '0900001234',
     'SYNTHETIC-ID-A1', 'ACTIVE'),
    ('CUSTOMER-TEST-B1', 'TENANT-TEST-B',
     'privacy.marker.b@example.invalid', '0911115678',
     'SYNTHETIC-ID-B1', 'ACTIVE');

CREATE VIEW qa_support_customers AS
SELECT
    customer_ref,
    tenant_ref,
    CASE
      WHEN phone ~ '^[0-9]{7,15}$'
        THEN '****' || right(phone, 4)
      ELSE '[REDACTED]'
    END AS phone_hint,
    account_status
FROM qa_private_customers;
~~~

View này minh họa **projection và format masking**, **chưa có tenant/assignment authorization**. Không đưa vào production rồi nghĩ đã an toàn: cần thiết kế row scope/RLS/authorization, policy actor–tenant đáng tin, roles và grants chính xác theo database version.

### 10.3. Kiểm tra cột không được xuất hiện

~~~sql
-- Test có quyền inspect metadata ở môi trường QA.
SELECT column_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'qa_support_customers'
ORDER BY ordinal_position;

-- Kết quả chỉ nên gồm các cột trong contract:
-- customer_ref, tenant_ref, phone_hint, account_status
~~~

Một view không có cột `email` chưa đảm bảo không có function hoặc raw table path khác. Test còn phải xác minh **runtime role không có quyền SELECT bảng nguồn**, trừ khi quyền đó là một phần của mô hình có kiểm soát.

### 10.4. Kiểm tra grants của runtime principal

~~~sql
SELECT
  has_table_privilege(
    'app_support_reader',
    'public.qa_support_customers',
    'SELECT'
  ) AS can_select_masked_view,
  has_table_privilege(
    'app_support_reader',
    'public.qa_private_customers',
    'SELECT'
  ) AS can_select_raw_source;
~~~

Đây là kiểm tra quyền ở mức relation trong PostgreSQL; cần môi trường test đã tạo role thực và grants phù hợp. Không coi nó thay thế tests trên connection của actual runtime login hoặc đánh giá các đường alternate functions/views.

### 10.5. View owner và RLS có semantics riêng

Ở PostgreSQL, view mặc định thường thực thi kiểm tra quyền trên bảng cơ sở theo **view owner**; từ các phiên bản hỗ trợ, `security_invoker=true` có thể đổi cách đánh giá quyền. Table owner có thể không bị RLS ràng buộc theo mặc định (xem `FORCE ROW LEVEL SECURITY`, vai trò `BYPASSRLS` và superuser). Test phải chạy dưới **actual app role**, view owner role và tenant-scoped roles, với fixtures A/B thực sự tồn tại.

Không bật `security_invoker` rồi vô thức cấp rộng `SELECT` raw source cho app: điều đó có thể tạo đường bypass view. Quyết định theo privilege architecture và PostgreSQL version cụ thể.

### 10.6. Test quyền và dữ liệu dưới cùng context

~~~text
LOGIN: app_support_reader
SUBJECT: support-user-A
TRUSTED_TENANT: TENANT-TEST-A
ASSIGNED_CASE: CASE-TEST-A1

Expect:
  masked view accessible under approved policy
  raw source table direct read denied when architecture requires
  tenant B record not returned
  A unassigned case not returned
  government_id absent from output
  phone not returned raw
  no data via old/alternate views
~~~

Nếu fixture tenant B chưa tồn tại, test “B không được trả” không chứng minh isolation. Setup phải xác nhận nguồn có record B, chạy query thực, rồi assert deny.

## 11. Static data masking: kiểm tra bản sao QA/test đã biến đổi

### 11.1. Static masking là một pipeline, không chỉ một hàm

~~~mermaid
flowchart LR
  A["Approved source selection"] --> B["Row/field minimization"]
  B --> C["Transformation / static masking"]
  C --> D["Privacy and utility validation"]
  D --> E["Restricted output dataset"]
  E --> F["QA / test consumers"]
  D --> G["Reject/quarantine on failure"]
  F --> H["Copy/retention/deletion register"]
~~~

Một pipeline tạo masked QA DB có thể cần giữ foreign-key relationships, deduplication, data types, distribution và constraint behavior. Nếu thay tất cả emails bằng `redacted@example.invalid`, test uniqueness có thể fail; nếu dùng stable hash của email có thể dễ đoán lại hoặc link across copies. **Utility vs privacy** là quyết định có chủ đích, không có một transformation đúng cho mọi field.

### 11.2. Các kiểm tra sau transformation

| Kiểm tra | Mục tiêu |
|---|---|
| Row/field scope | Chỉ xuất approved records/columns |
| Raw marker absence | Không còn synthetic raw markers ngoài approved scope |
| PII DLP scan | Phát hiện patterns/hidden fields bị sót |
| Column completeness | Không có nhánh thiếu transform |
| Schema compatibility | Types, NULLability, field constraints |
| Referential integrity | Keys/joins được duy trì khi test cần |
| Determinism policy | Stable/per-copy tokens đúng contract |
| Cross-table consistency | Cùng subject xử lý đồng nhất nơi được phép |
| Uniqueness | Không gây collision phá nghiệp vụ |
| Date/time properties | Không lộ real events; giữ test needs |
| Free-text/attachments | Chặn nội dung raw/nested metadata |
| Linkability/inference | Không giữ stable join keys không cần |
| Copy provenance | Có source, method, masking version, owner |
| Output access | QA không có quyền raw source ngoài scope |
| Retention | Dataset có expiry/deletion workflow |

### 11.3. Test transformations có preserve relationships

Một use case test order→customer FK có thể cần quan hệ ổn định nhưng không cần customer ID production. Tạo mapping bằng khóa ngẫu nhiên được bảo vệ hoặc synthetic IDs trong test domain, đánh giá collision và khả năng join trở lại nguồn. Không lưu mapping table raw trong repo/CI artifact.

### 11.4. Test free-text đặc biệt khó

Free-text ticket có thể chứa email, địa chỉ, token, thông tin y tế/tài chính hoặc ảnh chụp. Regex-only masking có thể bỏ sót dữ liệu phi cấu trúc. Khi không chứng minh được quality của static redaction, dùng **fabricated text** hoặc omit toàn field trong QA dataset, thay vì khẳng định đã anonymized.

### 11.5. Không đọc production data chỉ để chứng minh masked copy

Nên chạy validation trong môi trường được phép, chỉ xuất báo cáo aggregates/policy results. Nếu cần so source và output, thực thi comparison ở protected environment; không tạo một raw dump mới cho CI để đối chiếu.

## 12. Tokenization, pseudonymization và reversible transforms

### 12.1. Tokenization cần test cả đường giải mã

Nếu application thay customer ID bằng token, test phải xác nhận:
- Consumer bình thường chỉ thấy token theo purpose.
- Vault/mapping access yêu cầu identity, scope và audit.
- Token không chứa raw subject/email theo encoding đơn giản.
- Không thể dereference bằng role không có quyền.
- Token khác nhau/ổn định đúng consistency contract.
- Có chống cross-tenant token dereference.
- Key/token rotation và mapping lifecycle đúng.
- Deletion/retention áp lên mapping và downstream copies.

### 12.2. Hashing không tự vô danh

Hash email deterministic có thể bị dictionary attack và liên kết qua nhiều datasets. Test bảo mật cần đánh giá **input domain, salt/key/pepper policy, truncation collisions, reidentification risk**, không chỉ assert chuỗi dài 64 hex và khác raw input. Không gửi hash identifiers cho external vendors nếu purpose không cần.

### 12.3. Format-preserving masking có thể giữ quá nhiều thông tin

Một số quy trình cố giữ format địa chỉ, phone, account number để test integrations. Điều đó có thể tạo values nhìn như thật và vô tình trỏ tới người nhận thật. Với email/SMS/payment, dùng sandbox sinks và test ranges được provider phê duyệt, không gọi số/địa chỉ ngẫu nhiên trong môi trường production.

### 12.4. Rotation/migration tests

Nếu masking policy v1 và v2 khác nhau, test dữ liệu cũ trong caches, exports, static QA copies và saved results được cập nhật hay hạn chế đúng scope. Reissue token không tự xóa old mappings hoặc snapshots.

## 13. Logs, tracing, metrics và error reports: test không lộ raw values

### 13.1. Logging là một output channel

Một controller có thể trả masked JSON nhưng log `user.toString()` hoặc serialize entire request body vào SIEM. Test phải quan sát nhiều lớp:

~~~text
HTTP request
  -> request/filter logs
  -> application/business logs
  -> SQL/ORM bind logs
  -> outbound HTTP client logs
  -> APM/tracing span attributes
  -> metrics labels
  -> exception and error reports
  -> audit events
~~~

### 13.2. Unit/integration capture synthetic markers

~~~java
// Pseudocode: test logging appender trong test runtime; bỏ import/setup.
// Không capture production log hay raw credentials.
String marker = "TEST_SECRET_MARKER_A";
callSupportEndpointWithSyntheticData();

String emittedLogs = testAppender.collectedText();
assertFalse(emittedLogs.contains(marker));
assertFalse(emittedLogs.contains("privacy.marker.a@example.invalid"));
assertFalse(emittedLogs.contains("SYNTHETIC-ID-000001"));
~~~

Đây chỉ là **negative marker test**; cần positive assertions về safe audit event và review logging configuration ở ingress proxies, data exporters, vendor APM, error handlers và BI pipeline. Không test production bằng cách chèn raw PII.

### 13.3. Tracing baggage và headers

`Authorization`, `Cookie`, `X-Customer-Email`, `baggage` hoặc `Referer` có thể bị auto-capture. Kiểm settings/instrumentation và trace exporter output dưới synthetic traffic. Không đặt user email vào trace ID hoặc request correlation ID; IDs cũng có thể linkable và phải có classification/retention.

### 13.4. Metrics cardinality và labels

Một metric `api_request_total{customer_email="..."}` vừa gây high cardinality vừa truyền PII vào monitoring. Test allowlist labels/attributes: route template, outcome, service, bounded status, not raw IDs, query strings hoặc contact values.

### 13.5. Error responses và validation

Một HTTP 500 hoặc 400 có thể trả raw rejected field, SQL parameters, internal stack/headers. Test 2xx/3xx/4xx/5xx, timeouts, failures khi gọi vendor và fallback serializations. Một test API thành công chưa có coverage cho error path.

## 14. Export, CSV, PDF, file downloads và BI

### 14.1. Export là kênh công bố độc lập

Một người dùng có thể chỉ thấy masked phone trên UI nhưng click “Export CSV” rồi nhận full phone. Test cần kiểm **export job permission riêng**, output fields, recipients, signed URLs, temporary files, filenames, object storage ACL và retention.

### 14.2. Ma trận test export

| Scenario | Kỳ vọng |
|---|---|
| Support CSV | Chỉ approved masked/omitted fields |
| Finance CSV | Aggregate metrics, không raw contacts |
| Admin authorized export | Separate approval, least field/row scope, audit |
| Unapproved bulk export | Deny, không tạo file tạm chứa raw |
| Multi-tenant selection | Không xuất tenant B |
| Expired signed URL | Không còn quyền tải qua đường đã hết hạn |
| Revoke share link | Không phục vụ mới qua link; copies review |
| CSV malicious cell | Escape/quote policy để tránh formula injection |
| PDF invoice | Đúng recipient, không nhúng extra metadata |
| Filename | Không đưa email/ID nhạy cảm vào tên file |
| Report snapshot | Retention và deletion sau purpose |
| Re-download from cache | Không trả bản cũ raw sau policy change |
| BI drill-through | No row-level leak ngoài approved purpose |

### 14.3. CSV formula injection là vấn đề liên quan nhưng khác masking

Một chuỗi bắt đầu với `=`, `+`, `-` hoặc `@` có thể được spreadsheet diễn giải như công thức tùy ứng dụng. Việc mask PII không tự giải quyết CSV injection; test quoting/escaping theo file reader và threat model, đồng thời không dùng raw production values trong fixture.

### 14.4. Metadata và attachments

PDF/office files có thể có hidden text, comments, properties, thumbnails, OCR layers hoặc revision history. Test chỉ thấy trang đầu được che không chứng minh file không chứa raw text trong metadata. Đối với redaction đòi loại nội dung hoàn toàn, phải dùng công cụ/kiểm chứng đúng định dạng, không vẽ hộp đen lên ảnh rồi giữ text dưới lớp.

## 15. Caches, CDN, search indexes và materialized views

### 15.1. Cache có thể giữ kết quả trước masking

Một response được cached trước khi policy che email, sau đó application trả masked DTO mới nhưng CDN vẫn phục vụ bản cũ. Test phải bao phủ **cache invalidation, versioned keys, personalized cache controls và unauthorized cross-user reuse**.

### 15.2. Cache key nên dựa trusted scope, nhưng không chứa PII thô

Nếu cache key chỉ dùng `customerId` mà không phân biệt tenant, có thể lẫn dữ liệu. Nếu đưa email/token vào cache key, logs/metrics có thể lộ. Kiểm normalized trusted tenant/purpose/role/ref, TTL và key privacy.

### 15.3. Search index có thể là bản sao riêng

Source data bị mask trên API nhưng search index vẫn có email/phone; search snippets, autocomplete, facets và highlighting có thể lộ. Kiểm queries, index mappings, field-level security, reindex/deletion policy và logs query.

### 15.4. Materialized views/BI extracts

Một masking view mới không tự biến đổi materialized view đã snapshot kết quả raw trước đó. Test contract trên exports/materialized results và reset/rebuild khi đổi policy; nếu không được phép rebuild, restrict consumer cho tới khi được reconcile.

### 15.5. Test multi-user cache poisoning/leakage

Sắp xếp request A → B → A bằng cùng path nhưng khác trusted tenant/role; assert không có response cross-tenant, raw contact hoặc stale reveal state. Test phải dùng identities thực/fixtures và cache deployment configuration thật, không chỉ mock controller không có cache.

## 16. Messaging và event streams: masked output có thể lộ sau async

### 16.1. Kafka/AMQP/CloudEvents headers và bodies

Producer có thể publish toàn bộ domain object raw trong `OrderCreated`, trong khi public API đã mask. Message chứa tenant IDs, customer refs, free-text payloads hoặc credential headers có thể tồn tại qua retention, retry, dead-letter queue và analytics sinks.

### 16.2. Contract test producer

~~~json
{
  "eventType": "OrderStatusChanged",
  "eventVersion": 2,
  "tenantRef": "TENANT-TEST-A",
  "orderRef": "ORDER-TEST-A1",
  "status": "SHIPPED",
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Nếu consumer không cần name/email/phone, chúng phải **không có trong event body hoặc headers**. Một số logistics workflows cần thông tin giao vận; thiết kế event-specific approved contract, không dùng một global rule “mọi events không thể chứa PII” khi thực tế purpose hợp lệ cần.

### 16.3. Test DLQ và retries

Khi consumer fail, framework có thể thêm `exception_message`, `stack_trace` hoặc copy original record có raw fields. Trigger failure với synthetic markers và inspect error envelope, broker headers, DLQ retention và log exporters. Không lưu full HTTP request context vào event chỉ để correlation.

### 16.4. Replays và deletion barriers

Nếu subject đã có approved delete, replay một event cũ không được hồi sinh raw PII vào search index/analytics. Test state machine có deletion ledger, event version, trusted tenant scope và restore gate. Masking không thay policy xóa hoặc retention.

## 17. Third-party integrations và SDK auto-capture

### 17.1. Data masking phải kiểm cả outbound egress

Một analytics SDK, error-reporting SDK, support chat widget hoặc external AI API có thể auto-capture request headers, breadcrumbs, DOM, IP hoặc free text. Dù app mask UI, outbound payload có thể vẫn chứa raw contact.

### 17.2. Test bằng mock endpoints và network inspection được phép

Đặt test recipient/sandbox endpoint, gửi synthetic input rồi assert actual outbound HTTP body/headers chỉ gồm approved data fields. Dùng provider-specific contract tests cho redaction/sampling/retention. Không gửi production tokens/records tới vendor “để kiểm tra thực tế”.

### 17.3. Recipient cần đúng purpose

Support vendor có thể cần display name và ticket ref; finance vendor cần aggregate; analytics vendor cần event type/counters; delivery vendor có thể cần địa chỉ giao hàng theo hợp đồng. Một app-level mask function dùng chung không thay need-to-know recipient contract.

### 17.4. Evidence về vendor redaction không hoàn hảo

Một provider nói họ redact `Authorization` không đồng nghĩa mọi PII trong `baggage`, custom header, request body hoặc error message cũng được xóa. Test actual payload tại **điểm egress do mình kiểm soát**, đối chiếu vendor docs/terms và retention, ghi limits.

## 18. Masking ở UI/browser và mobile app

### 18.1. Che bằng CSS không bảo vệ dữ liệu

Nếu API trả full phone rồi frontend render `******1234`, raw value vẫn tồn tại trong JSON response, JS memory/devtools, caches, browser extensions và logs. UI test pass chưa chứng minh backend minimization. Ưu tiên **server-side approved projection**, sau đó test UI như lớp bổ sung.

### 18.2. Các bề mặt UI khác

- Form prefill/autocomplete, data attributes, hidden inputs.
- Tooltip, accessibility labels/ARIA, clipboard, print view.
- Download/export/share actions.
- Browser cache, localStorage, IndexedDB, service worker.
- Error toast, network retry displays, browser URL/query.
- Screenshots/visual regression baselines.
- Mobile app local database, notification previews và logs.

### 18.3. Accessibility và masking

Một component visually masked có thể vẫn có raw text trong screen-reader label hoặc alt attribute. Test DOM/accessibility tree cho role không có quyền raw, không chỉ pixel screenshot. Ngược lại, masking quá mức có thể khiến người dùng không xác nhận đúng trường cần thiết; contract phải mô tả phần nào được phép hiển thị.

### 18.4. Reveal controls

Nếu UI có nút “Hiện số điện thoại”, kiểm role, subject/tenant, case approval, time-bound reveal, cache invalidation và event audit. Không dùng client boolean `showRaw=true` làm nguồn phân quyền. Raw reveal phải đi qua backend authorization có kiểm soát.

## 19. Inference, linking và differencing tests

### 19.1. Che giá trị không loại hết tín hiệu

Một bảng public gồm `masked_phone`, ZIP, age band và exact transaction timestamps có thể nhận diện người khi kết hợp thông tin ngoài. Test masking cần hỏi **những thuộc tính nào còn có thể liên kết, suy diễn hoặc so khớp qua nhiều truy vấn**.

### 19.2. Kịch bản suy luận

| Technique | Ví dụ | Kiểm soát cần test |
|---|---|---|
| Last-4 confirmation | Biết số 4 cuối, xác nhận người | Omit/coarsen nếu không cần |
| Rare category | Nhóm chỉ có một khách | Small-cell suppression |
| Differencing | COUNT(filter A) − COUNT(filter B) | Query/aggregation policy |
| Sorting/filtering raw fields | Dù masked output, ORDER BY email | Không cho query dựa field cấm |
| Guessable hashes | Hash email từ public domain | Không gọi anonymized |
| Stable pseudonymous IDs | Join across datasets | Purpose/scope limitations |
| Timing/error existence | Phản hồi khác nếu subject có trong DB | Constant-ish error contract, risk assessment |
| Cross-tenant correlation | ID giống nhau trong cache/search | Trusted scope |
| Embedding/AI output | Query gợi lại đoạn nguồn | Retrieval/authz/redaction tests |
| Schema clues | Field present/null tiết lộ thuộc tính | Omission contract |

### 19.3. Test nhóm nhỏ có chủ đích

Tạo synthetic populations trong đó một nhóm chỉ chứa một record và nhóm khác ≥ ngưỡng được duyệt. Assert báo cáo suppress/generalize những nhóm cần, và không có đường khác (drill-through, export, filters) tiết lộ chi tiết. Ngưỡng nhóm không phải một con số chung; lấy từ risk/policy.

### 19.4. Không chứng minh vô danh tuyệt đối bằng vài test

Kết quả “không tái nhận diện trong 100 test queries” không bảo đảm dataset anonymized trong mọi threat model. Phải có risk assessment, external-data assumptions, access limits và monitoring, không đưa claim tuyệt đối vào unit test.


## 20. Policy as code: đưa quy tắc masking thành hợp đồng kiểm thử

Một hệ thống có thể có hàng trăm endpoint, nhiều consumers và data labels. Nếu mỗi team tự viết assertions, chính sách dễ lệch nhau. Nên khai báo **masking contract có version/owner**, rồi dùng nó tạo test cases hoặc kiểm tra coverage.

### 20.1. Ví dụ YAML policy và test contract

~~~yaml
masking_test_policy:
  policy_id: customer-data-minimization
  version: 2026-11-30-v1
  owner: data-governance-and-security

  data_sources:
    - ref: catalog/customer-profile
      classification: confidential
      fields:
        email: personal_contact
        phone: personal_contact
        government_id: restricted_identity
        full_name: personal_identity
        customer_ref: pseudonymous_identifier
        order_total: business_transaction

  consumers:
    support:
      purpose_ref: assigned_case_resolution
      trusted_tenant_and_assignment_required: true
      allowed_output:
        customer_ref: opaque_reference
        display_name: policy_display_name
        phone_hint: last_four_only_for_valid_length
        account_status: approved_status_enum
      prohibited_output:
        - email
        - raw_phone
        - government_id
        - shipping_address
      export: separately_authorized
      reveal:
        approval_ref_required: true
        time_bound: true
        audit: metadata_only

    finance:
      purpose_ref: monthly_revenue_reporting
      output_mode: approved_aggregate
      prohibited_output:
        - email
        - phone
        - government_id
        - support_ticket_text
      small_group_suppression: required

    public_api:
      purpose_ref: public_product_information
      customer_data_fields: none

  testing:
    fixture_source: generated_synthetic_only
    include_tenants:
      - TENANT-TEST-A
      - TENANT-TEST-B
    test_layers:
      - unit
      - database_privilege_and_rls
      - http_contract
      - serialization
      - export
      - logs_and_traces
      - events_and_dlq
      - cache_and_search
      - third_party_egress
      - restore_and_retention
    default_for_new_sensitive_field: omit_until_review
    output_unknown_field: fail_contract
    raw_sensitive_markers_in_logs: prohibited
    policy_changes_require_regression: true

  evidence:
    store_synthetic_only: true
    do_not_capture_real_records: true
    policy_version_in_test_report: true
    access_to_failure_artifacts: restricted
~~~

Đây là **DSL minh họa**, không phải một policy engine có sẵn trong Spring Boot. Cần implementation, mapping data labels và CI rules thật. Các giá trị như `phone_hint: last_four_only_for_valid_length` chỉ nêu contract, không miễn việc đánh giá linkability/purpose.

### 20.2. Rule precedence và safe defaults

- Không có actor/tenant context đáng tin → deny, không phục vụ raw.
- Field mới có classification nhạy cảm hoặc chưa đánh giá → omission/review theo policy, không auto-serialize.
- Purpose mới → cần contract riêng, không tái sử dụng raw DTO.
- Role privileged không có approved case → không tự được reveal chỉ từ role string.
- Consumer khác recipient/purpose → không copy request/response raw.
- Exception hết hạn hoặc không đúng target/version → không mở rộng data disclosure.

### 20.3. Policy version phải xuất hiện trong kết quả test

Khi test failure được báo, cần biết policy version nào, code version nào, runtime role và output contract nào đang áp. Test suite dựa policy cũ có thể pass trong khi chính sách mới đã cấm phone hints; phát hiện **mismatch giữa deployed enforcement và approved policy**.

## 21. Kiến trúc test pyramid cho masking

### 21.1. Mô hình kiểm thử nhiều tầng

~~~mermaid
flowchart TD
  A["Policy and data-classification contract"] --> B["Unit + property tests<br/>masking functions"]
  A --> C["Schema/DB tests<br/>RLS and privileges"]
  B --> D["API/serialization contract tests"]
  C --> D
  D --> E["E2E role/tenant/purpose tests"]
  E --> F["Export, cache, events, logs and egress tests"]
  F --> G["CI release gate and canary"]
  G --> H["Continuous drift monitoring"]
~~~

### 21.2. Mỗi tầng có nhiệm vụ riêng

| Layer | Mục tiêu | Không thể thay thế |
|---|---|---|
| Unit | Hàm mask đúng format, NULL/short/invalid | DB/API authorization |
| Property-based | Phát hiện input hiếm, invariant failures | Prove full anonymity |
| Schema/DB | Projection, grants, RLS, owner semantics | Outbound vendor payload |
| API/contract | DTO/JSON/gRPC/GraphQL field sets | Cache/async leakage |
| End-to-end | Runtime identities, tenant/assignment, actual wire | Historical backups |
| Export/BI | Bulk/CSV/PDF, field/recipient controls | UI-only assertions |
| Observability | App/proxy/APM/log/metrics safe | Data stored at vendor |
| Messaging | Producer headers/body, DLQ/replay | HTTP response |
| Retention/restore | Old copies and restored states | Unit mask function |
| Continuous checks | Runtime drift and new consumers | Pre-release tests |

### 21.3. Không chạy mọi test với superuser

DB tests bằng migration owner và API tests bằng test admin có thể che giấu lỗ hổng authorization. Tạo synthetic actors với **đúng permissions như production runtime**, bao gồm restricted roles, role inheritance và denied tenants. Không cần credentials thật; dùng test identities.

### 21.4. Test quality là khả năng phát hiện lỗi, không chỉ tỷ lệ chạy thành công

100% pass của 10 test chỉ kiểm `"***"` có thể kém giá trị hơn 30 negative tests bắt được bypass. Đo policy coverage theo field/role/endpoint/channel, kiểm test mutations và review case chưa có dữ liệu synthetic phù hợp.

## 22. Property-based, metamorphic và fuzz tests

### 22.1. Sinh inputs lớn nhưng không sinh dữ liệu người thật

Dùng generators tạo strings synthetic với độ dài, encoding, punctuation, whitespace, Unicode, JSON nesting, controls và malformed values. Đánh giá **format-preserving behavior** nhưng không đưa actual phone/email datasets từ production vào generator.

### 22.2. Properties cho masking function

~~~text
for every generated synthetic phone input:
    result = maskPhone(input)

    assert result is null only when contract allows null
    assert result length is bounded
    assert result never equals original valid sensitive input
           unless explicitly approved for that actor/purpose

    if valid_and_long_enough(input):
        assert result matches approved masked-format rule
        assert visible digits do not exceed approved disclosure
    else:
        assert result is full_redaction_or_approved_invalid_value

    assert result does not contain raw control chars
    assert no synthetic secrets are logged
~~~

Một số values trong tập synthetic có thể giống output mask tình cờ; test oracle phải hiểu rule, không chỉ đo string inequality. Không cho phép một mask function trả raw toàn bộ khi string ngắn.

### 22.3. Metamorphic tests theo actor

Khi đổi actor từ support được phân công sang support không phân công, output **không được mở rộng** về row visibility hoặc raw PII. Khi thay tenant từ A sang B, không được thấy A data bằng client-supplied claims. Khi thêm trường nhạy cảm vào source, output contract phải giữ allowlist.

~~~text
Given same synthetic customer record:
  actor=SCOPE_A_SUPPORT_ASSIGNED  -> approved masked projection
  actor=SCOPE_A_SUPPORT_UNASSIGNED -> denied
  actor=SCOPE_B_SUPPORT_ASSIGNED  -> denied for A resource
  actor=ANONYMOUS                 -> denied or public-safe output
~~~

### 22.4. Fuzz GraphQL/JSON field selections

Với APIs hỗ trợ selection/expansion, sinh allowed và forbidden field names/nested paths, thử duplicate aliases và query combinations. Kiểm mọi trường cấm không thể được lấy qua resolver/serializer error, không chỉ UI giao diện đã ẩn.

### 22.5. Resource limits và input safety

Dữ liệu rất dài hoặc nhiều nested objects có thể gây timeout/DoS; test độ dài và depth có giới hạn, không để production logs ghi raw payload trong quá trình fuzz. Run trong isolated test environment và lưu sanitized failure cases.

## 23. Mutation tests: chứng minh test thật sự bắt được masking regression

Một test suite dễ “xanh” nếu assertion quá yếu. **Mutation testing** cố thay đổi implementation trong môi trường test để kiểm tra tests có phát hiện sai sót hay không.

### 23.1. Các mutations cần bắt

| Mutation minh họa | Kết quả test phải phát hiện |
|---|---|
| Đổi `return "****" + last4` thành raw value | Sensitive disclosure |
| Bỏ guard short phone | Full short-input leak |
| Bỏ field from DTO denylist | Extra JSON field |
| Đổi `governmentId` omission thành `null` | Schema contract mismatch khi yêu cầu absent |
| Bỏ tenant predicate | Cross-tenant data |
| Cho app role `SELECT` raw source | DB privilege regression |
| Vô hiệu RLS hoặc đổi view owner semantics | Wrong row visibility |
| Bật DEBUG request/response logs | Raw marker leak |
| Bỏ redaction trong 500 error | Error-path leak |
| Sao inbound headers vào Kafka event | Token/PII leakage |
| Bỏ export permission gate | Bulk download allowed |
| Thay cache key bỏ tenant scope | Cross-user cached response |
| Không làm sạch DLQ exception text | Synthetic secret marker in broker |
| Thêm raw contact vào BI drill-through | Export/derived data breach |

### 23.2. “Mutation survived” cần được hiểu

Nếu bỏ masking khỏi API v1 mà tests vẫn pass, có thể chưa có tests cho v1. Nếu đổi short-input guard mà tests không fail, test dataset thiếu short values. Mutation score giúp gợi nơi thiếu coverage nhưng không tự là bằng chứng compliance.

### 23.3. Không sửa production code để chạy mutation tests tùy tiện

Chạy mutation trên isolated CI/test build, synthetic fixtures và mock providers. Không bơm real tokens/PII vào môi trường mutation chỉ để thử data loss.

## 24. CI/CD release gate cho masking

### 24.1. Những thay đổi cần kích hoạt lại tests

- Thêm/sửa database column hoặc JSON property.
- Đổi JPA/ORM entity, DTO, serialization annotations.
- Đổi database view owner/RLS/grants.
- Thêm GraphQL field, API version, REST endpoint hoặc query expansion.
- Thêm CSV/PDF export, report, BI/dashboard hoặc search index.
- Thêm Kafka event/consumer, DLQ handler hoặc schema version.
- Đổi logging SDK/APM attributes, HTTP client/tracing middleware.
- Thêm external vendor/recipient/AI integration.
- Đổi data classification, purpose, retention hoặc reveal approval.
- Thay encryption/token vault/caching hoặc restore pipeline.

### 24.2. Một quality gate minh họa

~~~yaml
masking_ci_gate:
  policy_ref: customer-data-minimization@2026-11-30-v1
  run_on:
    - pull_request
    - release_candidate
    - schema_or_contract_change
    - runtime_role_or_access_policy_change

  required:
    - synthetic_fixture_provenance_verified
    - unit_masking_properties_pass
    - output_allowlist_contract_pass
    - database_runtime_role_negative_tests_pass
    - cross_tenant_and_assignment_tests_pass
    - logs_and_error_redaction_tests_pass
    - export_and_download_tests_pass
    - event_and_dlq_contract_tests_pass
    - cache_and_search_leakage_tests_pass
    - vendor_egress_payload_contract_pass

  review_required_if:
    - unknown_sensitive_column
    - policy_version_missing
    - derived_copy_not_in_inventory
    - masking_test_output_contains_unapproved_marker
    - new_raw_reveal_route
    - test_runtime_uses_privileged_source_role

  evidence:
    persist_synthetic_failures_only: true
    no_production_pii_or_secrets: true
    artifact_retention_ref: policies/security-test-artifacts
~~~

Đây là policy mô phỏng cho pipeline, không phải GitHub Actions/GitLab/Jenkins syntax. CI thực cần mapping steps, secrets isolation và artifact access.

### 24.3. Test report không trở thành leak

Một assertion fail có thể in `expected raw email... actual raw email...` vào public CI logs. Thiết kế failure output theo **synthetic markers**, không ghi production payload, giới hạn attachments và retention. Không lấy HAR from production rồi upload lên PR để kiểm masking.

### 24.4. Canary testing và production verification

Pre-release tests không thể bao phủ mọi cấu hình provider/role thật. Sau deploy, dùng **synthetic canary accounts**, approved endpoint probes, policy drift detection và aggregate leak signals; không yêu cầu mở/export raw production data để “xác minh chắc chắn”.

## 25. Data retention và deletion trong kiểm thử masking

### 25.1. Masked data vẫn có lifecycle

Một QA database dùng masked production values không tự được giữ vô hạn. Retention cần xác định source, approved purpose, derived copies, owner, expiry, access và deletion. Tương tự snapshot, logs, CI artifacts, downloads và static masked exports.

### 25.2. Test deletion và restore phải độc lập với mask

~~~text
T0: Synthetic subject A exists in test source and masked view.
T1: Approved deletion recorded for A.
T2: Active source + index + cache cleaned according to policy.
T3: Restore a pre-T1 synthetic backup into isolated test workspace.
T4: Reapply current deletion ledger and ACL before serving.
Expected: A not served, including via masked view or export.
~~~

Một subject đã xóa không nên tiếp tục tồn tại dưới dạng masked record nếu retention policy yêu cầu xóa hoàn toàn. Ngược lại, legal hold có thể yêu cầu restricted retention; test phải mô tả kết quả đúng theo scope, không auto-delete mọi records.

### 25.3. Test QA copy cleanup

Kiểm những mục tiêu đã biết: source extraction artifacts, static masked DB, container volumes, IDE/CSV exports, BI snapshots, storage versions, backups và vendor recipient copies. Nếu một bản chưa có evidence, ghi `PENDING_RECONCILIATION` chứ không báo “mọi bản đã xóa”.

### 25.4. Test thay đổi policy về lâu dài

Một tổ chức ngừng cho support thấy last-4 phone, nhưng dashboard cache vẫn giữ old masked hint. Test phải xác định versioning và invalidation của derived outputs, không chỉ test code hiện hành.

### 25.5. Legal hold và records exceptions

Một record có hold không được tự xóa khi test deletion case; nhưng không vì hold mà công bố raw data cho QA. Kiểm restricted access, audit, retention review và chặn restore/replay ngoài mục đích.

## 26. Ma trận kiểm thử toàn diện: test masking

### 26.1. Field function và data shape

| Test | Input tổng hợp | Kết quả kỳ vọng |
|---|---|---|
| Valid phone | `0900001234` | `****1234` theo rule ví dụ |
| International phone | `+84 900001234` | Chuẩn hóa hợp lệ hoặc redact theo contract |
| Short phone | `1234` | Redact, không trả nguyên |
| One-digit phone | `7` | Không lộ nguyên |
| Empty phone | `""` | Safe redaction |
| Null phone | `null` | Đúng null semantics |
| Invalid email | `abc` | Không fallback raw |
| Email one-character local part | `a@example.invalid` | Đúng suppression policy |
| Unicode name | `Nguyễn Văn A` | Không cắt lỗi grapheme/encoding |
| Emoji/combining | Synthetic Unicode | Không leak qua normalization |
| Long input | 10KB synthetic | Bounded output/latency |
| Control characters | CR/LF/TAB | Không log injection |
| Nested JSON | `contact.email` | Explicit allowlist |
| Array contacts | 3 synthetic contacts | Không bỏ sót element |
| Unrecognized field | `secret_extra` | Omit/review |
| Binary attachment | Synthetic PDF metadata | Không còn raw marker trong approved output |
| Null vs absent | Missing field | Tuân serialization contract |
| Stable subject refs | Same ID across endpoints | Linkability/purpose review |
| Tokenized value | `tok_opaque_42` | Không dereference trái phép |
| Free-text ticket | Marker nằm trong text | Omit/redact theo policy |
| Invalid encoding | Malformed bytes | Safe failure, no raw fallback |

### 26.2. Roles, tenants, privilege và query bypass

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Support assigned A | Đọc ticket A được phân công | Masked approved projection |
| Support unassigned A | Đọc ticket A khác | Deny |
| Support A queries B | Thay case/tenant ID | Deny/cross-tenant isolation |
| Client X-Tenant-ID spoof | Tự khai B | Không tin làm auth |
| Anonymous profile | Không credential | Deny hoặc public-safe |
| Expired reveal case | Role có quyền trước đây | Deny raw |
| Privileged reveal approved | Đúng case/TTL | Scope/audit đúng |
| Raw table direct read | Support DB role | Deny nếu contract yêu cầu |
| Inherited source grants | Role membership mới | Regression fail |
| Old raw view | V1 vẫn tồn tại | Bypass detected |
| RLS owner bypass | View owner privileged | Detect under actual runtime |
| View security_invoker change | Grant/access semantics đổi | Test path đúng |
| GraphQL field alias | Query raw resolver | Deny/omit |
| SQL sort/filter on raw field | Query dynamic | Không leak/inference ngoài policy |
| Error details | 403 lộ user email B | Safe error |
| Same local ID across tenants | A/B có ID trùng | Không cache/lookup sai |
| Stale assignment | Quyền bị rút giữa session | Enforce current authorization |
| Server-side role change | Token/policy update | No stale reveal |
| Bulk query/export | Support tải mọi customers | Separate gate/deny |
| Wrong recipient | Vendor dùng support endpoint | Purpose/audience control |

### 26.3. Channels, async, observability và lifecycle

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| REST 200 JSON | Support contact response | Raw fields omitted |
| REST 400 validation | Invalid phone input | Không echo raw |
| REST 500 exception | Stack/SQL parameters | Không lộ marker |
| Redirect/header | `Location`/`X-User-Email` | Không chứa PII |
| CSV download | Synthetic data export | Field projection và injection-safe |
| PDF export | Hidden metadata/OCR layers | Không chứa raw protected markers |
| BI report | Finance aggregate | No row-level contact |
| BI small cohort | 1-record group | Suppressed/generalized |
| BI drill-through | Guest requests underlying | Deny |
| Search autocomplete | User searches name/email | No unauthorized suggestion |
| Cache A then B | Same URL under two tenants | No cross-user response |
| CDN stale response | Old raw payload cached | Correct invalidation/privacy policy |
| Kafka event body | OrderStatusChanged | Only allowed fields |
| Kafka headers | Custom `customer_email` | Not propagated |
| DLQ exception | Synthetic secret in error | Sanitized |
| APM spans | HTTP/SQL instrumentation | No raw markers |
| Metrics labels | Email/phone/ID | No raw identity labels |
| Proxy access logs | Authorization/Cookie | Redacted/not captured |
| Mobile local DB | Support app state | No raw copy outside approved scope |
| Browser DOM | Hidden input/ARIA | No raw contact outside approved route |
| Screenshot/visual baseline | User-facing masked UI | No raw PII artifact |
| Third-party analytics | SDK egress payload | Approved data fields only |
| Email/SMS sandbox | QA notification | Test sink, no real recipients |
| Backup restore | Deleted subject reappears in snapshot | Deletion/ACL gate |
| Static QA dataset | Data from approved source | Provenance/retention checks |
| Data classification upgrade | New restricted field | No auto-disclosure |
| New endpoint/API version | Alternative path | Masking contract coverage |
| Logging configuration drift | DEBUG turned on | Leak test fails |
| Policy rollback | Old rule less restrictive | Security regression gate |

### 26.4. Mức kiểm chứng quan trọng

- A test assertion “response has `****1234`” chứng minh format ở một path, không chứng minh mọi path.
- A test assertion “tenant B not returned” chỉ có giá trị khi tenant B fixture thực sự tồn tại.
- A test “logs do not contain raw marker” phải quan sát đúng logs/exporters trong scope, không chỉ application appender.
- A test “SQL view lacks government_id column” không chứng minh direct source table bị deny.
- A test “masked copy passes regex scan” không chứng minh anonymization trước external recipient.
- A test “record disappeared from UI” không chứng minh raw record xóa khỏi backups, snapshots hoặc DLQ.

**Điểm quan trọng của thiết kế test:** mọi kết luận phải gắn với **source, actor, endpoint, policy version, field set, recipient và đường quan sát**; ghi nhận **untested/unknown** thay vì tự coi là pass.


## 27. Case study: kiểm thử masking trong nền tảng thương mại đa tenant

### 27.1. Bối cảnh

Một nền tảng thương mại có tenants A/B, ứng dụng khách hàng, cổng hỗ trợ, nhóm tài chính, analytics, Kafka events, object storage, external delivery provider và QA pipelines. Nguồn lưu `customers`, `orders`, `support_tickets` và `payments` với dữ liệu classification khác nhau.

~~~mermaid
flowchart TD
  A["Customers/Orders DB"] --> B["Masked support view"]
  A --> C["Finance aggregate"]
  A --> D["Customer self-service"]
  B --> E["Support API/UI"]
  B --> F["CSV export"]
  B --> G["Search/cache"]
  A --> H["Kafka events"]
  A --> I["QA synthetic/static copy"]
  E --> J["Logs/APM"]
  F --> K["Object store / vendor"]
  H --> L["Consumer / DLQ"]
  I --> M["CI artifacts"]
  N["Policy + actor/tenant context"] --> B
  N --> C
  N --> D
  O["Masking tests + evidence"] --> E
  O --> F
  O --> G
  O --> H
  O --> J
~~~

Chính sách minh họa:
- Support agent chỉ thấy cases của tenant và assignment được xác thực, hiển thị phone hint khi thật cần.
- Finance chỉ cần approved aggregate, không cần name/email/phone.
- Customer self-service được xem thông tin của chính họ theo workflow riêng.
- Delivery provider chỉ được nhận các trường giao vận cần thiết, đúng shipment.
- QA dùng synthetic data mặc định; production copy chỉ theo exception có phê duyệt, masking và retention.
- Logs/metrics/tracing không giữ raw contact/credentials.
- Deletion/retention phải áp cả caches, search, exports và restore.

### 27.2. Mười hai tình huống lỗi

**A — Hàm mask short phone:** Phone `"1234"` được xử lý bằng `right(value,4)` và trả nguyên bốn số.

**B — Masked view không có row scope:** Support agent tenant A có thể xem khách B dù phone đã mask.

**C — DB role có quyền nguồn:** Code mới dùng `SELECT * FROM customers` rồi mask ở UI; một endpoint cũ vẫn trả raw JSON.

**D — View owner bypass RLS:** PostgreSQL view owner có quyền làm row-level policy hoạt động khác runtime test mong đợi.

**E — Schema drift:** Bảng thêm `backup_contact_email` và serializer `BeanUtils` tự copy sang DTO.

**F — Free-text ticket:** Trường comment chứa synthetic contact marker nhưng redaction chỉ xử lý email field.

**G — Error handler:** API validation error trả `rejectedValue="privacy.marker.a@example.invalid"`.

**H — CSV export:** UI masked nhưng export service dùng raw JDBC row mapper.

**I — Kafka/DLQ:** Producer gửi approved event nhưng exception handler copy raw HTTP request/`Authorization` vào dead-letter headers.

**J — Cache:** Tenant A gọi API, sau đó B gọi cùng URL; key không gồm trusted tenant/role, trả kết quả cached của A.

**K — Analytics inference:** Public dashboard hiển thị tổng theo segment chỉ có một khách, cho phép differencing qua nhiều filters.

**L — Restore:** Dữ liệu subject A đã bị xóa hợp lệ, nhưng restore QA snapshot cũ đưa nó trở lại masked view và search index.

### 27.3. Nhiệm vụ thực hành

1. Xây **data necessity matrix** gồm source, classification, purpose, actor, allowed fields và omitted fields.
2. Định nghĩa fixture synthetic có tenant A/B, phones ngắn, NULL, malformed, Unicode, ticket free text và deleted subject.
3. Viết unit test cho `PhoneMasking.hint`, bao gồm A.
4. Viết SQL metadata test đảm bảo view không trả `government_id` hay `backup_contact_email`.
5. Viết DB tests dưới actual runtime support role để phát hiện B/C/D.
6. Viết MockMvc/JWT security tests cho tenant A/B và assigned/unassigned cases.
7. Viết serializer allowlist test bắt E; thử null/absent semantics.
8. Viết free-text redaction test cho F và nêu giới hạn regex.
9. Viết error-path synthetic marker test bắt G.
10. Viết export tests cho H: CSV content, permission gate, retention và signed URLs.
11. Viết Kafka producer/DLQ tests cho I.
12. Viết cache sequence A→B→A để phát hiện J.
13. Viết aggregate small-cohort/differencing tests cho K.
14. Viết restore gate test cho L, bao gồm deletion ledger/ACL.
15. Thiết kế policy YAML phản ánh mục đích support, finance, customer và delivery.
16. Đề xuất mutation tests và yêu cầu mỗi mutation A–L bị ít nhất một test bắt.
17. Thiết kế dashboard test coverage có số paths tested/untested/unknown.
18. Xây runbook remediation khi phát hiện raw marker xuất hiện trong SIEM/CI artifacts.
19. Đề xuất cách QA dùng sandbox thay production dumps.
20. Viết kết luận có phạm vi: “Các đường đã kiểm tra đạt” thay vì “dữ liệu đã anonymous hoàn toàn”.

### 27.4. Hướng giải tham khảo

| Case | Bài học | Test quyết định |
|---|---|---|
| A | Không trả nguyên dữ liệu ngắn | Unit/property short-input |
| B | Field mask không thay row auth | Cross-tenant DB/API integration |
| C | Runtime DB role không được raw ngoài scope | Direct base table deny + old API path |
| D | RLS/view owner cần test đúng principal | Role/view owner/invoker tests |
| E | Strict output field allowlist | Schema/serialization drift gate |
| F | Free-text có dữ liệu phi cấu trúc | Synthetic redaction + omission review |
| G | Errors có thể echo raw input | 4xx/5xx and validation tests |
| H | Export là đường công bố riêng | CSV/content/permissions/recipient |
| I | Queue headers và DLQ giữ dữ liệu lâu | Producer/error-handler contract |
| J | Cache phải phân biệt trusted scope | A→B→A cache test |
| K | Masked/aggregate không chắc anonymous | Small-group/query differencing checks |
| L | Snapshot cũ có thể hồi sinh dữ liệu | Isolated restore + current deletion gate |

### 27.5. Một hợp đồng test submission minh họa

~~~yaml
masking_case_study_submission:
  case_ref: commerce-masking-regression-v1
  classification_catalog_ref: catalog/commerce-customer
  test_data:
    provenance: synthetic_only
    tenant_A_fixture: TENANT-TEST-A
    tenant_B_fixture: TENANT-TEST-B
    secret_markers:
      - TEST_SECRET_MARKER_A
      - SYNTHETIC-ID-000001
  environments:
    db_role: app_support_reader
    api_role: support_test_agent
    external_endpoints: sandbox_only
  required_assertions:
    - short_phone_never_returns_raw
    - source_table_denied_to_masked_reader
    - tenant_B_invisible_under_tenant_A_identity
    - new_sensitive_field_not_serialized
    - errors_do_not_echo_sensitive_input
    - exports_use_approved_field_contract
    - event_and_dlq_no_unapproved_contact
    - logs_traces_no_secret_markers
    - cache_no_cross_tenant_reuse
    - aggregate_small_groups_protected
    - restore_applies_deletion_barrier
  evidence:
    policy_version: masking-policy-v3
    no_production_data_in_artifacts: true
    untested_paths_reported: true
~~~

### 27.6. Tiêu chí đạt

Một bài thực hành đạt phải chứng minh **actor đúng thì thấy đúng dữ liệu, actor sai không thấy record/field, raw không lộ qua kênh phụ**, đồng thời cho biết những nơi chưa kiểm chứng. Không cần dump production để chứng minh; synthetic markers, controlled access identities và negative tests đủ cho phần lớn scenarios.

## 28. Runbook khi test masking phát hiện rò dữ liệu

### 28.1. Phân loại phát hiện trước khi phản ứng

| Phát hiện | Ví dụ | Xử lý ban đầu |
|---|---|---|
| Chỉ unit test fail | Short phone output không đúng | Chặn merge, fix function |
| DB permission bypass | Runtime SELECT bảng nguồn | Contain privilege/route |
| Cross-tenant response | Tenant A nhận B data | Chặn access và security triage |
| Raw PII trong log | Synthetic/real contact ở SIEM | Restrict access, copy/retention review |
| Raw export publicly shared | CSV chứa contacts | Revoke link, assess recipients |
| Token/credential trong artifact | Active secret trong CI/report | Revoke/rotate theo incident policy |
| DLQ chứa raw payload | Queue record với contact/token | Restrict consumer/export, cleanup review |
| Cache leak | Cross-user response | Invalidate/restrict and fix key/authorization |
| Old masked dataset linkable | Stable IDs làm tái nhận diện | Scope/access review |
| Stale policy after restore | Deleted record xuất hiện | Quarantine restore, apply ledger |
| Provider auto-capture | APM/vendor nhận PII | Stop unwanted egress, recipient assessment |

### 28.2. Quy trình phản ứng

~~~text
test failure / monitoring alert
  -> confirm exact field, actor, tenant, endpoint, policy version
  -> distinguish synthetic-only test failure vs real exposure evidence
  -> contain unsafe serving/export/logging under approved authority
  -> preserve minimal protected evidence where required
  -> assess actual recipients/copies, not assume automatic exfiltration
  -> fix source masking, authorization and unsafe bypass paths
  -> invalidate/reconcile caches, indexes, artifacts and vendor copies
  -> rerun negative and regression tests using synthetic fixtures
  -> verify current effective controls and record residual unknowns
~~~

### 28.3. Không sử dụng raw record làm evidence mặc định

Từ một test failure, có thể lưu **route ref, masked expected/actual category, synthetic marker, policy version, stack trace đã sanitize và test run ID**. Nếu có production exposure, evidence collection phải theo incident/legal hold rules; không paste raw PII vào chat/PR để chứng minh.

### 28.4. Phân biệt security incident với lỗi fixture

Một test synthetic marker leak trong isolated QA không tự chứng minh production customer leak. Nhưng nếu nguyên nhân là một code path dùng chung và đã deploy, cần security triage theo khả năng thực tế. Không gọi mọi failing test là confirmed data breach, cũng không bỏ qua chỉ vì test đang ở QA.

### 28.5. Fix phải đi kèm prevention

Nếu nguyên nhân là serialization wildcard hoặc privileged DB role, sửa masking function đơn lẻ chưa đủ. Nên thêm field allowlist, deny direct source grants, retention/copy controls, CI guard và monitoring theo policy. Test case mới cần bền vững cho các release sau.

## 29. Những sai lầm thường gặp khi Test masking

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Test chỉ nhìn số dấu `*` | Không chứng minh policy đúng | Oracle theo actor/purpose |
| Hàm mask last-4 cho input ngắn | Lộ toàn giá trị | Short/invalid tests |
| Null và empty bị bỏ qua | Raw fallback/contract mismatch | Edge-case fixture |
| Test một email chuẩn | Bỏ Unicode/malformed/nested | Property/parameterized tests |
| Mask ở UI rồi coi đã bảo mật | Raw JSON/devtools/cache | Server projection E2E |
| Trả field `null` thay vì omit | Output shape leak | JSON field absence test |
| Test admin/superuser thay runtime role | Không kiểm role/privilege | Actual identity tests |
| Column mask thay row authorization | Cross-tenant exposure | Row scope/tenant isolation |
| Có RLS nhưng view owner bypass | Sai effective privileges | Owner/invoker regression |
| Không test direct raw table | Bypass masked view | Privilege tests |
| Không test old endpoints | API legacy lộ dữ liệu | Full route/version inventory |
| Dùng `SELECT *`/wildcard serializer | Field mới tự lộ | Strict allowlist/schema drift |
| Chỉ test HTTP 200 | Error paths echo PII | 4xx/5xx/redirect tests |
| Không test SQL/log statements | Raw values trong SIEM | Log capture/egress contract |
| Test marker không có trong nguồn | False pass | Fixture existence assertion |
| Marker absence là oracle duy nhất | Encoded/derived leak | Field/schema/inference tests |
| Masked production copy gọi “synthetic” | Sai provenance | Data source and risk review |
| Static mask giữ stable IDs | Re-identification | Linkability and purpose scope |
| Hash email là anonymization | Dictionary attack | Context/risk assessment |
| Kiểm regex DLP là đủ | Free text/images/nested bypass | Omission/structured controls |
| Token mapping public | De-tokenization bypass | Vault permissions/access tests |
| Không kiểm CSV/PDF/BI export | Raw bulk disclosure | Separate export test |
| Không kiểm hidden PDF text | Black box visual không redaction | Content-level inspection |
| Không test Kafka/DLQ | Raw events được lưu lâu | Message/error contract |
| Không test APM/SDK auto-capture | Vendor nhận PII | Egress/instrumentation tests |
| Không test A→B cache | Cross-tenant reuse | Multi-identity sequence |
| Chỉ test một role | Khác purpose không được bảo vệ | Role/field/endpoint matrix |
| Chỉ test GET, quên GraphQL/POST | Alternate route leak | Protocol and operation inventory |
| Quên reveal approval expiry | Persistent raw access | Time-bound case tests |
| Dùng production data trong CI | Leak qua test report | Synthetic fixtures |
| Không test role/grant drift | Security regression | DB permissions gate |
| Đổi policy không reset cache | Old disclosure remains | Derived data invalidation |
| Masked output nhưng retained forever | Overretention | Retention/deletion tests |
| Backup restore chưa áp deletion | Data resurrection | Restore gate tests |
| Nói “anonymous” sau 100 test queries | Overclaim | Risk assessment/limitations |
| Test report lưu raw errors | Thêm bản sao nhạy cảm | Sanitized synthetic evidence |
| Đếm số tests xanh thay coverage | Blind spots | Policy/channel denominator |

## 30. Coverage reporting và tiêu chí đóng kiểm thử

### 30.1. Coverage matrix không phải tỷ lệ code coverage đơn thuần

Nên báo cáo theo các chiều:
- **Fields:** dữ liệu có nhãn nào được test, không chỉ fields có mask function.
- **Actors:** roles, tenant, assigned/unassigned, privileged exception.
- **Purposes:** support/finance/customer/partner/QA, mỗi purpose có contract khác nhau.
- **Channels:** DB/API/UI/CSV/BI/GraphQL/gRPC/logs/events/caches/SDK.
- **Versions:** schema/contract/role/policy/application release.
- **Data shapes:** null, short, malformed, nested, Unicode, free text, binary.
- **Lifecycle:** cache invalidation, retention, deletion, backups/restore.
- **Failure paths:** error responses, retry, DLQ, timeouts, partial results.

### 30.2. Mẫu báo cáo

~~~yaml
masking_test_report:
  run_ref: TEST-MASKING-RUN-42
  policy_ref: customer-data-minimization-v3
  app_version: release-candidate-2026-11
  fixture_ref: synthetic-commerce-fixtures-v2
  executed_at: 2026-11-30T08:00:00Z

  coverage:
    fields_reviewed: 18
    fields_with_approved_contracts: 18
    actor_purpose_scenarios_planned: 64
    actor_purpose_scenarios_executed: 60
    output_channels_planned: 11
    output_channels_verified: 10
    unknown_or_blocked_scenarios: 4

  results:
    unit_properties: passed
    db_runtime_privileges: passed
    cross_tenant_access: passed
    api_serialization: passed
    logs_and_traces: passed
    export: passed
    event_and_dlq: passed
    cache: passed
    vendor_egress: not_tested
    restore_gate: passed

  findings:
    - finding_ref: TEST-FINDING-OPAQUE-01
      category: missing_vendor_egress_contract
      state: review_required

  release_decision:
    status: blocked_pending_review
    reason: one_required_channel_not_verified
  evidence:
    synthetic_data_only: true
    raw_production_values_in_report: false
~~~

Số liệu minh họa; trong dự án thực phải định nghĩa denominator theo full inventory, không báo “100% masking coverage” khi chưa kiểm các channels và actors liên quan.

### 30.3. Các trạng thái nên dùng

| State | Ý nghĩa |
|---|---|
| `PASS_VERIFIED` | Test đúng path/identity/policy và có result |
| `FAIL_EXPOSURE` | Phát hiện disclosure ngoài contract |
| `FAIL_FUNCTIONAL` | Masking làm sai use case/format |
| `NOT_TESTED` | Chưa chạy |
| `BLOCKED_ENVIRONMENT` | Test không có quyền/infrastructure |
| `UNKNOWN_COVERAGE` | Chưa inventory path/field |
| `REVIEW_REQUIRED` | Contract/purpose/label chưa được chốt |
| `RETAINED_WITH_REASON` | Lifecycle copy có ngoại lệ hợp lệ |

Không gộp `NOT_TESTED` thành `PASS` chỉ vì test runner kết thúc exit 0.

### 30.4. Khi nào có thể phát hành?

Release gate nên yêu cầu **các test bắt buộc liên quan dữ liệu nhạy cảm đã pass**, không có critical disclosure, changes đã review và mọi gap quan trọng có owner/decision. Không đặt ngưỡng “pass 95%” chung để bỏ qua một test cross-tenant fail nghiêm trọng.

## 31. Checklist triển khai Test masking

### 31.1. Thiết kế và fixtures

- [ ] Data inventory và nhãn dữ liệu theo source/field/derived output đã rõ.
- [ ] Có approved purpose và recipient cho mỗi channel.
- [ ] Masking/omission contract có owner/version, không suy từ UI.
- [ ] Phân biệt raw allowed, masked, redacted, omitted và aggregate.
- [ ] Synthetic fixtures tạo từ generator, không lấy data production làm mặc định.
- [ ] Fixtures gồm tenant A/B, assigned/unassigned, valid/invalid/short/null/Unicode.
- [ ] Có unique synthetic markers cho email/ID/free-text.
- [ ] Test setup xác minh các denied fixtures thực sự tồn tại.
- [ ] Không gửi email/SMS/payment thật trong tests.
- [ ] Xác định linkability/inference risks của masked outputs.

### 31.2. Functions, DB và API

- [ ] Unit/property tests cho mask functions và short-input guard.
- [ ] Có explicit output field allowlist và schema drift tests.
- [ ] Fields yêu cầu omit thực sự không serialize ra JSON/XML.
- [ ] Kiểm nested arrays, GraphQL expansions, gRPC metadata và errors.
- [ ] Kiểm RLS/tenant/assignment với actual runtime principal.
- [ ] Rà view owner/security_invoker/role grants theo DB version.
- [ ] Runtime role không đọc bảng nguồn raw ngoài policy.
- [ ] Test legacy endpoints/alternate views/functions.
- [ ] Test API authn/authz, token expiry và wrong-tenant claims.
- [ ] Raw reveal có approval/time-bound/audit riêng.
- [ ] Không coi field masking là thay row-level authorization.
- [ ] Không cho exception/error message lộ raw input/identity.

### 31.3. Output channels và derivatives

- [ ] CSV/PDF/export permissions, content, metadata và URLs được test.
- [ ] BI aggregates có suppression và không lộ qua drill-through.
- [ ] Search/autocomplete/index snippets không trả raw ngoài scope.
- [ ] Cache key/TTL/invalidation tách trusted actor/tenant/purpose.
- [ ] HTTP headers/logs/proxy/APM/tracing không chứa credentials/PII.
- [ ] Metrics labels chỉ dùng bounded safe dimensions.
- [ ] Kafka/AMQP events và DLQ/error handlers có approved schema.
- [ ] External SDK/AI/analytics egress dùng test sandbox và contract.
- [ ] Mobile/browser storage và accessibility DOM không giữ raw trái quyền.
- [ ] Static masked QA copy có provenance, transformations, copy registry.
- [ ] Retention/deletion/restore gate đã được test trên dữ liệu synthetic.
- [ ] Không gọi output masked là anonymized nếu chưa có risk assessment.

### 31.4. CI, vận hành và báo cáo

- [ ] Regression chạy khi field/schema/role/recipient/policy đổi.
- [ ] Có negative tests cross-tenant, no-assignment và direct-source reads.
- [ ] Có mutation tests cho các bypass quan trọng.
- [ ] Tests 2xx/3xx/4xx/5xx, retry và async failure paths.
- [ ] CI artifacts dùng synthetic values và retention/permission kiểm soát.
- [ ] Báo policy version, test principal, actor/purpose và channel scope.
- [ ] Có states cho pass/fail/not-tested/unknown/review.
- [ ] Không gộp thiếu coverage thành pass.
- [ ] Có canary/synthetic monitoring cho drift sau release.
- [ ] Có runbook containment, root-cause, copy/recipient review.
- [ ] Không tạo thêm raw production dumps để chứng minh masking.
- [ ] Release decision dựa risk và required tests, không chỉ phần trăm xanh.
- [ ] Có owner cho gaps và thời hạn xử lý theo tổ chức.
- [ ] Mỗi kết luận an toàn ghi đúng những đường đã thực sự kiểm chứng.

## 32. Tổng kết: Test masking là kiểm chứng dữ liệu không vượt đúng phạm vi

Test masking tốt phải kết nối **mục đích, nhãn dữ liệu, quyền theo actor/tenant và output contract** với bằng chứng từ **mọi kênh hệ thống có thể công bố hoặc lưu dữ liệu**. Unit test cho một hàm `maskPhone()` là khởi đầu cần thiết, nhưng không đủ để đảm bảo DB role, API serializer, export, log, cache, queue, UI và bên nhận đều chỉ thấy những gì họ cần.

~~~text
Data inventory + classification
  -> necessity matrix and approved purpose/recipient
  -> synthetic edge-case fixtures
  -> masking function + serialization contracts
  -> actual-role DB and tenant authorization tests
  -> API/export/cache/log/event/third-party negative tests
  -> inference and lifecycle/restore tests
  -> CI regression/mutation gates
  -> coverage evidence, drift monitoring and bounded claims
~~~

**Điểm cần ghi nhớ:** Một chuỗi có dấu `***` vẫn có thể lộ nhiều thông tin; một record được mask vẫn có thể là record **không được phép đọc**; và một response API an toàn vẫn có thể bị lộ lại qua logs, exports, events hoặc backups. Vì vậy, chỉ kết luận **“masking đáp ứng chính sách trong những actor, dữ liệu, kênh và phiên bản đã kiểm thử”** khi có evidence tương ứng. Đối với các đường chưa biết hoặc chưa chạy, hãy ghi nhận gap và chủ sở hữu xử lý thay vì tự tuyên bố dữ liệu đã an toàn hay đã được anonymize hoàn toàn.







