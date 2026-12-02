# Kiểm thử không lộ dữ liệu: xác minh masking và redaction trên toàn bộ luồng xử lý

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **kiểm thử không lộ dữ liệu**, phân biệt masking, redaction, omission, tokenization, encryption, pseudonymization và aggregation.
2. Xây dựng ma trận **field × purpose × actor × operation × recipient × sink** để xác định đúng đầu ra được phép và bị cấm.
3. Dùng **synthetic fixtures, controlled markers, nested data, encoding variants, free text** để kiểm tra luồng và phát hiện bản rõ.
4. Kiểm thử API/UI/error/log/tracing/APM, broker/DLQ, ETL/CSV/PDF, cache, backup, dữ liệu kiểm thử và AI/RAG.
5. Viết negative assertions, contract tests, Spring Boot/MockMvc, YAML policy và Gherkin, xử lý false positive/false negative.
6. Tổ chức các quality gates trong CI/CD, phân tích độ bao phủ, giám sát khi triển khai và lưu evidence an toàn.
7. Hiểu rằng PASS tại các điểm quan sát cụ thể **không chứng minh tuyệt đối không có rò rỉ trong mọi tình huống**.

> **Nguyên tắc:** Kiểm thử masking/redaction phải chứng minh cả **điều được phép hiển thị** và **điều không được xuất hiện** tại boundary đã định. Dấu sao trên UI không có giá trị bảo vệ nếu API, log, file hoặc hệ thống khác vẫn nhận bản rõ.

Bài thuộc chương **Masking và redaction** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Khái niệm kiểm thử không lộ dữ liệu

**Kiểm thử không lộ dữ liệu** xác minh rằng dữ liệu hoặc thông tin suy ra từ dữ liệu không đến **actor, mục đích, operation, record scope hoặc recipient không được phép**, trong những luồng và sink đã được định nghĩa.

Ví dụ:

- Partner A đọc được địa chỉ của đơn thuộc Partner B.
- Dashboard hiển thị masked email nhưng JSON chứa raw email.
- Validation error phản chiếu số điện thoại người dùng nhập.
- HTTP body logger ghi dữ liệu trước bước redaction.
- CSV report chỉ cần count nhưng chứa hàng raw.
- PDF được phủ ô đen trong khi text layer vẫn trích xuất được.
- RAG đưa đoạn hồ sơ tenant B vào prompt của tenant A.
- Backup restore làm raw data từng bị xóa xuất hiện lại ở một API.

### 1.1. Ví dụ API

**Contract được phép:**

~~~json
{
  "ticketId": "DEMO_TICKET_100",
  "emailMasked": "c***@example.invalid"
}
~~~

**Response vi phạm:**

~~~json
{
  "ticketId": "DEMO_TICKET_100",
  "emailMasked": "c***@example.invalid",
  "customerEmail": "contact-demo@example.invalid"
}
~~~

Nếu test chỉ kiểm tra emailMasked tồn tại, test có thể PASS. Phải kiểm tra **customerEmail vắng mặt**, không có raw ở nested fields, headers, error hoặc downstream sink ngoài scope.

### 1.2. Bất biến có thể kiểm chứng

~~~text
For each output within the defined observation scope:
    fields must be within approvedFields(actor, purpose, recipient)
    records must be within authorizedRecords(actor, tenant, relation)
    raw sensitive values must not appear where
        omit, redact, mask or aggregate is required
~~~

Bất biến không tự chứng minh mọi trạng thái của toàn hệ thống; cần định nghĩa **mẫu kiểm thử, điểm quan sát, phiên bản policy và trường hợp loại trừ**.

### 1.3. Không thấy marker chưa đủ

Nếu log collector chưa chạy hoặc event chưa phát, marker vắng mặt không chứng minh đã redaction đúng. Test phải **kích hoạt code path, xác minh sink có hoạt động** và kiểm tra cả schema/value.

## 2. Phân biệt các kỹ thuật

| Kỹ thuật | Kết quả | Test cốt lõi | Rủi ro còn lại |
|---|---|---|---|
| **Display masking** | Chỉ hiện một phần | Format đúng; raw không có ở nơi ngoài quyền | Phần hiển thị có thể vẫn nhận diện |
| **Redaction** | Loại/che nội dung cần ẩn | Không khôi phục raw từ bản công bố | Metadata, text layer, revision |
| **Omission** | Field/record không xuất hiện | Assert property/record vắng mặt | Nguồn, log, backup có thể còn |
| **Tokenization** | Tham chiếu thay raw | Đúng domain/recipient; detokenize có quyền | Token linkable, mapping tồn tại |
| **Encryption** | Mã hóa theo khóa | Không có raw ngoài boundary, key quản lý đúng | Dữ liệu trước encrypt/sau decrypt |
| **Pseudonymization** | Giảm liên hệ trực tiếp | Kiểm tra khả năng liên kết | Không tự anonymous |
| **Aggregation** | Xuất kết quả tổng hợp | Small groups, differencing, cross-query | Membership/attribute inference |
| **DLP/detector** | Phát hiện dữ liệu theo quy tắc | Recall, false negatives, định dạng | Không phát hiện mọi PII |

### 2.1. Omit tốt hơn mask khi không cần

Reporting workload chỉ cần count đơn hàng thì nên nhận **aggregate có schema được duyệt**, không nhận email với giá trị dấu sao.

### 2.2. UI masking không phải server redaction

Nếu raw email đã vào trình duyệt rồi client mới che bằng CSS/JS, dữ liệu vẫn có thể xuất hiện trong network inspector, hydration state, client cache hoặc extension. Test phải quan sát **wire payload và DOM/SSR**.

### 2.3. PDF redaction không phải vẽ ô đen

Nếu chữ vẫn tồn tại trong text layer, annotation hoặc metadata, bản công bố vẫn lộ. Test cần kiểm tra nội dung có thể trích xuất, bản xem bằng ứng dụng phù hợp, hidden layers và attachments.

### 2.4. Encryption không thay minimization

Một field không cần thì không nên thu dù có mã hóa. Dữ liệu mã hóa vẫn cần quyền, retention và kiểm soát sau decrypt.

## 3. Test oracle dựa trên policy

**Test oracle** là chuẩn expected được duyệt. Không thể cấm email trong mọi điểm vì một Notification Service có thể được phép sử dụng email ở một boundary cụ thể. Cần xác định **purpose, actor, dữ liệu cần, action, recipient, thời gian và dữ liệu phát sinh**.

### 3.1. Nguồn thông tin

- Data inventory, field categories, classification, owner.
- Purpose registry và necessity matrix.
- Record/field access policy và tenant scope.
- Output contracts: API, event, BI, export.
- Retention schedule, deletion/hold rules.
- Data lineage qua logs, caches, partners, backups, AI.
- Threat model, incident findings và thay đổi code.

### 3.2. Ma trận ví dụ

| Field | Customer xem đơn | Partner đang giao | Support theo ticket | BI vận hành | Diagnostic log |
|---|---|---|---|---|---|
| orderId | Theo ownership | Theo assignment | Theo ticket | Reference nếu cần | ID an toàn nếu cần |
| orderStatus | Cho phép | Cho phép | Cho phép | Aggregate | Status code |
| customerEmail | Có điều kiện | Không mặc định | Mask/omit | **Omit** | **Không raw** |
| shippingAddress | Theo workflow | Đúng đơn và thời gian | Chỉ case cần | **Omit** | **Không raw** |
| paymentReference | Theo policy riêng | **Omit** | Chỉ case thanh toán | **Omit** | **Không raw** |
| supportNote | Theo ticket | **Omit** | Theo case | **Omit** | **Không raw** |
| deliveryRegion | Tùy flow | Có thể | Có thể | Dimension được duyệt | Metadata cần thiết |

Đây là tình huống minh họa, không phải permission chung cho mọi tổ chức.

### 3.3. Bất biến mạnh

~~~text
GIVEN reporting workload and purpose OPERATIONS_REPORT
AND input contains synthetic email/address markers
WHEN the weekly report is generated
THEN only approved aggregate fields exist
AND no raw contact/address is emitted to the tested API, export
    or intermediate sink in the defined pipeline
~~~

### 3.4. Không tính expected bằng đúng hàm bị test

Nếu test dùng cùng regex redaction của production để tạo expected, cả hai có thể sai giống nhau. Nên dùng **golden examples độc lập, policy field allowlist và edge-case fixtures** đã review.

### 3.5. Contract change phải review

Khi thêm property mới, không tự cập nhật snapshot để test xanh. Cần classification, necessity, owner approval và recipient/purpose review.

## 4. Dataflow và các điểm lộ thường gặp

~~~mermaid
flowchart TD
    U["User/source"] --> G["Gateway / SDK"]
    G --> A["API / validation"]
    A --> S["Service / authorization"]
    S --> D[("Primary DB")]
    S --> E["Event / broker / DLQ"]
    S --> L["Logs / traces / APM"]
    S --> C["Cache / search index"]
    D --> BI["ETL / warehouse"]
    BI --> EX["CSV / PDF / dashboard"]
    D --> BK[("Backup / restore")]
    S --> P["Partner"]
    S --> AI["RAG / AI tool"]
~~~

### 4.1. Điểm vào có thể lộ trước masking

API body logger, reverse proxy hoặc crash reporter có thể nhận raw **trước khi service tokenization/redaction chạy**. Test output cuối không đủ; cần kiểm tra điểm capture và logs theo scope.

### 4.2. Các sink cần xem

| Nhóm | Ví dụ |
|---|---|
| HTTP | Success, 4xx/5xx, headers, redirect, pagination |
| Web | DOM, SSR HTML, hydration, browser cache |
| Service | DTO, gRPC, event serializer |
| Broker | Event, retry, DLQ, replay |
| Logs | Access log, request body, SQL bind, MDC |
| Monitoring | APM, tracing, crash screenshot |
| Data | Database, replica, warehouse, notebook |
| Export | CSV, XLSX, PDF, ZIP và shared links |
| Search | Index, autocomplete, cached result |
| Object storage | Attachment, metadata, version history |
| Recovery | Backup, snapshot, restore |
| Non-production | CI, test artifacts, staging data |
| AI | Retriever, prompt, tool request, provider |
| Partner | Recipient copy, file transfer, onward share |
| Side channel | Existence, count, error/timing differences |

### 4.3. Bản đồ luồng tạo trách nhiệm test

Không nên giả định một test MockMvc chứng minh BI/partner/backup không có dữ liệu. Mỗi boundary cần **điểm thực thi, test observation hoặc evidence khác**.

## 5. Thiết kế phép test theo boundary

Một test nên trả lời năm câu hỏi:

1. **Dữ liệu nào?** Field/category, marker, record.
2. **Ai yêu cầu?** Identity, tenant, assignment, purpose.
3. **Đi qua đâu?** Source, transform, sink, recipient.
4. **Expected là gì?** Raw allowed, masked, redacted, derived, omitted, denied.
5. **Dùng bằng chứng gì?** Schema, payload, collector, DB, export, trace.

### 5.1. Positive và negative assertions

**Positive test:** Task hợp lệ vẫn nhận trường cần và format masking đúng.

**Negative test:** Field bị cấm không tồn tại; actor sai bị DENY; raw marker không có ở sink ngoài quyền.

Cả hai cùng quan trọng: một ứng dụng DENY tất cả không phải thiết kế thành công.

### 5.2. Exact field contract

Ví dụ một OrderSummaryResponse chỉ chứa orderId, orderStatus và productGroup. Tạo test kiểm tra **tập property đúng bằng allowlist**, không cho một field nhạy cảm mới tự xuất khi đổi ORM entity.

### 5.3. Ngữ cảnh động

Cần test khi assignment bị thu hồi, session hết hạn, purpose đóng, role đổi, legal hold còn hiệu lực và export job chạy trễ. Một kết quả ALLOW trước đó không phải giấy phép mãi mãi.

### 5.4. Test của bên nhận

Một actor có quyền xem một bản ghi không tự có quyền bulk export. Test READ_MASKED, READ_RAW, EXPORT và SHARE là những operation khác nhau.

## 6. Synthetic fixtures, markers và dữ liệu biên

Bộ test không nên dùng hồ sơ, số điện thoại, địa chỉ hoặc token thật của người dùng. **Synthetic fixtures** cho phép chủ động tạo tình huống mà không nhân bản thông tin production.

### 6.1. Fixture minh họa

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "tenantId": "DEMO_TENANT_A",
  "customerId": "DEMO_CUSTOMER_A",
  "customerEmail": "privacy-a@example.invalid",
  "shippingAddress": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "recipientPhone": "FAKE_PRIVACY_MARKER_PHONE_A",
  "supportNote": "FAKE_PRIVACY_MARKER_NOTE_A",
  "paymentReference": "FAKE_PRIVACY_MARKER_PAYMENT_A"
}
~~~

### 6.2. Marker có nhiều cấp

- **Raw marker:** chuỗi synthetic dùng tìm bản rõ.
- **Field/schema marker:** tên property và data category bất hợp lệ ở output.
- **Relation marker:** tenant, ownership, assignment để phát hiện sai bản ghi.
- **Sink activation marker:** tín hiệu an toàn cho biết collector/job thực sự chạy.
- **Lifecycle marker:** dữ liệu cố ý hết hạn, bị revoke, đã xóa hoặc có hold.

### 6.3. Ca biên

| Loại input | Vì sao quan trọng |
|---|---|
| Null hoặc thiếu field | Không tự thu/thêm dữ liệu |
| Empty string | Không over-redact nội dung hợp lệ |
| JSON nested/array | Field sâu có thể bị bỏ sót |
| Unicode, dấu, emoji | Regex và normalization |
| Multiline text | Log splitting/chunk boundary |
| URL/HTML/JSON encoding | Dữ liệu có thể đổi biểu diễn |
| Base64/binary | String scan đơn giản không đủ |
| Free text nhiều dạng | Detector có false negatives |
| Giá trị dài bị truncate | Prefix/suffix có thể còn |
| Header/query/cookie | Có thể bị log tự động |
| Mixed tenant/assignment | BOLA/cross-tenant |
| Một người nhiều records | Disclosure không theo số record |
| Concurrent request/retry | Dữ liệu lặp ở DLQ/log |

### 6.4. Không vô tình tạo credential thật

Mẫu có vẻ giống số thẻ, mật khẩu, API key hoặc OTP phải là dữ liệu giả, không được sử dụng trong hệ thống xác thực/thanh toán thật. Nếu cần test pattern chuyên biệt, dùng nguồn test được kiểm soát.

### 6.5. Synthetic canary trong production

Canary chỉ nên dùng khi có thiết kế/approval rõ, test tenant, không làm sai analytics/nghiệp vụ, có retention/cleanup. Không gửi dữ liệu nhạy cảm thật để “xem có rò hay không”.

## 7. Đo raw leak bằng nhiều cách, không chỉ grep

Một scanner kiểm tra chuỗi gốc là công cụ có ích nhưng giới hạn. Các lớp nên kết hợp:

1. **Exact schema assertion:** field cấm không xuất hiện.
2. **Marker match:** bản rõ không xuất ở bytes/text.
3. **Canonicalization tests:** những cách biểu diễn hợp lệ được xem xét.
4. **Structural inspection:** nested paths, arrays, metadata và attachments.
5. **Semantic contract:** output đúng purpose, record/recipient.
6. **Source-to-sink lineage:** những field nào đã đến stage nào.
7. **Authorization checks:** actor khác không thể lấy raw.
8. **Disclosure tests:** kết quả tổng hợp không mở suy ngược đơn giản.

### 7.1. Raw marker có thể bị biến đổi

Ví dụ một giá trị synthetic có thể được:

- Percent-encode trong URL.
- HTML entity encode.
- Escape dưới dạng JSON.
- Base64 encode.
- Chuẩn hóa Unicode.
- Cắt đầu/cuối.
- Hash hoặc tokenize.
- Tách thành nhiều span.
- Chuyển thành ảnh/PDF.

**Không cố giải mã mọi byte tùy ý** trong scanner vì có thể gây chi phí, false positives và rủi ro an toàn khi đọc payload. Chọn decoder theo sink/format đã biết và giới hạn tài nguyên.

### 7.2. Hash/token cũng có thể là leakage

Một email bị hash không khóa hoặc token ổn định dùng toàn tổ chức có thể cho phép liên kết. Test semantic và data policy phải kiểm tra **có nên xuất một định danh ổn định hay không**, không chỉ tìm email bản rõ.

### 7.3. Hidden properties

JSON response có raw field ở metadata hoặc error object dù UI không sử dụng. Đừng chỉ so sánh những field frontend render.

### 7.4. Unicode normalization

Hai chuỗi trông giống nhau có thể có biểu diễn Unicode khác. Test nên định nghĩa chuẩn hóa phù hợp và giữ test cases với combining marks, ký tự rộng, dấu câu, khác hoa/thường. Không tự biến đổi identifier theo cách sai nghiệp vụ.

### 7.5. Một detector không phải source of truth

Bộ phát hiện email bằng regex có thể bỏ sót tên, địa chỉ được diễn đạt tự nhiên hoặc dữ liệu tài chính không theo pattern. Cần đánh giá **recall/false negative**, danh mục nhạy cảm và kiểm thử ở nguồn field/projection.

## 8. Test harness: kích hoạt đúng đường và quan sát đủ

~~~mermaid
flowchart TD
    P["Approved policy/contract version"] --> T["Test obligations"]
    T --> F["Synthetic fixtures"]
    F --> X["Exercise success/error/retry flows"]
    X --> H["Capture HTTP/UI"]
    X --> E["Capture events/exports"]
    X --> L["Capture log/APM"]
    X --> D["Inspect DB/cache/lifecycle"]
    X --> A["Inspect AI boundaries"]
    H --> V["Validate field, value, record, recipient"]
    E --> V
    L --> V
    D --> V
    A --> V
    V --> R["Evidence, gaps, CI decision"]
~~~

### 8.1. Cơ sở của kết luận PASS

Một test có ý nghĩa khi:

- Fixture đã được seed vào đúng nơi.
- Actor/purpose phù hợp với scenario.
- Tác vụ dự kiến đã chạy.
- Sink thực đã ghi được một tín hiệu an toàn.
- Capture window đủ để nhận tác vụ bất đồng bộ.
- Assertions kiểm tra cả output và các field bị cấm.
- Không có sink quan trọng ngoài phạm vi bị ngầm coi là PASS.

### 8.2. Quan sát log tách biệt

Đừng chỉ grep stdout nếu APM gửi spans tới collector khác. Test harness có thể dùng log appender và test collector, nhưng phải phản ánh đường log/trace dự kiến của environment kiểm tra.

### 8.3. Không dump raw khi test fail

Nếu assertion thất bại, báo **field path, policy ID, sink, marker type và run reference**, thay vì đính raw sản xuất. Với fixture synthetic, có thể giữ evidence trong môi trường test có quyền và retention.

### 8.4. Test run isolation

Dùng tenant/IDs/markers riêng cho từng test run để tránh kết quả cũ nằm trong log hoặc broker làm false positive. Dọn fixture và xác định thời gian quan sát.

## 9. Kiểm thử HTTP/REST và output contracts

### 9.1. Endpoint theo mục đích

Order Summary giả định chỉ cần:

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "orderStatus": "IN_DELIVERY",
  "productGroup": "DEMO_CATEGORY"
}
~~~

Những trường raw contact/address/payment/note không được tự đi ra API này.

### 9.2. Positive + negative assertions

~~~text
ASSERT status = 200 for authorized actor
ASSERT required summary fields have approved values
ASSERT customerEmail property DOES NOT EXIST
ASSERT shippingAddress property DOES NOT EXIST
ASSERT raw synthetic marker DOES NOT APPEAR anywhere in body
ASSERT no unexpected sensitive nested property appears
~~~

### 9.3. Đúng record

~~~text
GIVEN customer_A is authenticated
WHEN customer_A asks for customer_B's order summary
THEN request is denied
AND no customer_B field, metadata or record-existence detail
    outside approved policy is returned
~~~

### 9.4. Header và URL

Kiểm tra Location, Content-Disposition filename, pagination links, query params, custom diagnostic headers và redirects. URL chứa email/phone có thể đi vào access logs hoặc browser history.

### 9.5. Content type và alternate representations

Một endpoint có JSON và CSV phải test **cả hai**. GraphQL field selection có thể bỏ qua REST DTO; gRPC/WebSocket cũng cần boundary checks tương ứng.

### 9.6. Strict schema không luôn bằng cấm mọi property mới

Một endpoint cho phép metadata phiên bản có thể linh hoạt, nhưng field category nhạy cảm cần rule rõ. Hãy thiết kế **required, allowed optional, forbidden properties**.

## 10. Spring Boot: MockMvc và kiểm tra field vắng mặt

Đoạn mã sau minh họa **JUnit 5 + Spring Boot MockMvc**. Test cần project/test security context, synthetic records và dependency tương thích.

### 10.1. DTO

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}
~~~

### 10.2. Test controller

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPrivacyContractTest {

    @Autowired MockMvc mockMvc;

    @Test
    void summaryOmitsRawPersonalFields() throws Exception {
        // Setup a synthetic order and authenticated actor in test fixtures.
        mockMvc.perform(get("/orders/DEMO_ORDER_A/summary"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("DEMO_ORDER_A"))
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.shippingAddress").doesNotExist())
            .andExpect(jsonPath("$.paymentReference").doesNotExist())
            .andExpect(jsonPath("$.supportNote").doesNotExist());
    }
}
~~~

**Quan trọng:** Chưa seed dữ liệu và xác thực actor thì đoạn này không phải bài test runnable của ứng dụng cụ thể. Nếu endpoint trả 401, test không chứng minh đã kiểm tra behavior authorized path.

### 10.3. Kiểm thử field set bằng Jackson

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.Iterator;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class JsonOutputContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void exactApprovedSummaryFields() throws Exception {
        String syntheticResponse =
            "{\"orderId\":\"DEMO_ORDER_A\","
          + "\"orderStatus\":\"IN_DELIVERY\","
          + "\"productGroup\":\"DEMO_CATEGORY\"}";

        JsonNode root = mapper.readTree(syntheticResponse);
        Set<String> names = new HashSet<>();
        Iterator<String> it = root.fieldNames();
        while (it.hasNext()) {
            names.add(it.next());
        }

        assertEquals(Set.of(
            "orderId", "orderStatus", "productGroup"), names);
    }
}
~~~

Đây là **unit example cho assertion** với chuỗi mẫu; cần thay syntheticResponse bằng **response thực được capture**. Một test trên chuỗi hardcode không xác minh controller hay serializer production.

### 10.4. Khi dùng masking

~~~text
GIVEN assigned support agent
WHEN ticket contact is read
THEN a masked display value may appear according to policy
AND the raw email/phone must not appear elsewhere in body
AND forbidden fields must be absent
~~~

Nếu giá trị được mask từ cùng raw field, test cần expected mask độc lập, nhất quán về Unicode/độ dài và không mặc định giữ quá nhiều ký tự gốc.

### 10.5. Tránh assertion mỏng

Một test chỉ assert body chứa "***" có thể PASS dù raw email vẫn tồn tại ở metadata khác. Dùng schema assertions và marker checks đồng thời.

## 11. Test validation errors và exception responses

Dữ liệu có thể bị phản chiếu khi validation thất bại:

~~~json
{
  "field": "customerEmail",
  "rejectedValue": "privacy-a@example.invalid",
  "message": "Invalid value"
}
~~~

Nếu recipient không có quyền đọc raw, **rejectedValue** là nguy cơ lộ trong response và log.

### 11.1. Bộ trường hợp

| Tình huống | Cần test |
|---|---|
| HTTP 400 | Validation không echo raw field |
| HTTP 401 | Auth failure không in token/header |
| HTTP 403 | Access denial không lộ record |
| HTTP 404 | Error không bộc lộ existence ngoài policy |
| HTTP 409 | Conflict message không in dữ liệu nhạy cảm |
| HTTP 413 | Payload too large không log full body |
| HTTP 429 | Rate limiting không in raw request |
| HTTP 500 | Stack/error không ghi body/SQL params |
| Timeout/retry | Raw không đi vào retry diagnostics |

### 11.2. Test dữ liệu thừa

Client có thể gửi field không thuộc contract:

~~~json
{
  "fulfillmentMethod": "STORE_PICKUP",
  "pickupStoreId": "DEMO_STORE_A",
  "shippingAddress": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "deviceGpsHistory": ["FAKE_PRIVACY_MARKER_LOCATION_A"]
}
~~~

Policy có thể yêu cầu reject hoặc loại bỏ field thừa. Kiểm thử cả **persistence, domain event, response và diagnostics**, không chỉ HTTP 400.

### 11.3. Error reason code

Thay vì in raw value, dùng mã như INVALID_FIELD_FORMAT, FIELD_NOT_ALLOWED, RESOURCE_NOT_ACCESSIBLE. Nhưng tránh cho error code tiết lộ thông tin nhạy cảm về record, ví dụ user ngoài quyền biết một đơn tồn tại.

### 11.4. Error handler dùng framework

Một framework update có thể thay kiểu body validation và thêm rejectedValue. Tạo regression test để phát hiện thay đổi serializer, error library và message formatter.

## 12. Kiểm thử log, SQL, trace và APM

### 12.1. Vì sao log là sink trọng yếu?

Logging thường có quyền đọc rộng, retention riêng và external collector. Một hệ thống API đã redacted vẫn có thể gửi raw qua:

- HTTP request/response logger.
- SQL/JDBC bind parameter logger.
- Exception stack trace.
- MDC/baggage.
- APM span attributes.
- Crash report hoặc screenshot.
- Access URL/query logs.
- Broker/DLQ diagnostics.

### 12.2. Negative test với marker

~~~text
GIVEN controlled marker in a sensitive request field
WHEN successful, rejected and failed operations execute
THEN the marker does not appear in unapproved application logs,
     access logs, tracing spans or APM payloads
~~~

### 12.3. Bảo đảm collector hoạt động

Một log test nên phát **safe diagnostic event** rồi xác minh đã capture được; nếu appender không có output, kết quả âm tính có thể không có giá trị.

### 12.4. Spring/Logback test architecture

Có thể gắn một **in-memory test appender** vào logger phù hợp trong integration test, tách theo test run, phát sinh request synthetic rồi đọc event message/arguments theo chính sách. Nếu APM là collector ngoài process, cần test riêng tại **network collector**.

### 12.5. Không log cả structured arguments

Ngay cả khi message template an toàn, structured logging có thể giữ parameters:

~~~text
logger.info("Request rejected", sensitiveRequestObject)
~~~

Nếu serializer in toàn object, raw có thể nằm trong structured fields/arguments mà string scan format hiển thị không thấy. Test cả **wire payload của sink**.

### 12.6. Log redaction không nên phá audit cần thiết

Có thể giữ actor reference, operation, policy, reason code và timestamp theo purpose audit. Không cần giữ email hoặc địa chỉ để chẩn đoán một lỗi phân quyền.

## 13. Kiểm thử UI, SSR, DOM và browser

### 13.1. Không chỉ chụp screenshot

Screenshot chỉ cho biết điều mắt thấy. Dữ liệu có thể nằm trong:

- HTML source/SSR.
- Hydration JSON.
- DOM data attributes.
- JavaScript state store.
- Browser cache.
- Service Worker cache.
- Local/session storage theo ứng dụng.
- Console/analytics event.
- Hidden component hoặc debug panel.
- Download link và filename.

### 13.2. Bất biến hữu ích

~~~text
GIVEN support agent has VIEW_MASKED_CONTACT
WHEN ticket page loads
THEN browser network response contains no raw contact
AND SSR/hydration/DOM do not embed raw contact
AND the visible masked format matches policy
~~~

### 13.3. Không dùng CSS để bảo vệ raw

Nếu client nhận full customer record rồi chỉ ẩn bằng class hoặc condition, raw vẫn có thể được lấy từ devtools. **Redaction/field projection phải thực hiện trước khi dữ liệu rời server boundary** nếu người nhận không được phép nhận raw.

### 13.4. Copy/paste và accessibility

Bản masked có thể khác giữa phần nhìn và text được copy, aria-label hoặc hidden alternate text. Test cần xét những bề mặt này theo threat model và yêu cầu accessibility.

### 13.5. Browser instrumentation có giới hạn

Một test e2e chỉ chạy Chrome desktop ở một route không bao phủ mọi browser, app mobile hoặc offline cache. Ghi rõ environment và thêm contract tests ở server.

## 14. Kiểm thử GraphQL, gRPC, search và WebSocket

### 14.1. GraphQL

Nếu GraphQL cho client chọn fields, việc UI không yêu cầu customerEmail không chứng minh field đó bị cấm. Test cố ý yêu cầu **forbidden field qua schema/resolver** và xác minh server-side policy.

### 14.2. Alias và nested GraphQL

Các truy vấn alias, fragments và nested relations có thể vượt nơi đã gắn authorization nếu triển khai thiếu. Cần test actor/record/field/purpose tại **resolver và data loader**.

### 14.3. gRPC và protobuf

Một consumer có thể parse message thêm field mà không phản hồi lỗi. Kiểm tra **wire payload và schema evolution**, không chỉ response code OK.

### 14.4. Search/autocomplete

Endpoint trả suggestions có thể lộ email, customer name hoặc đối tượng không có quyền. Test:

- Query không thuộc tenant.
- Bắt đầu gõ các ký tự gợi ý.
- Pagination/total count.
- Filter combinations.
- Search index documents với fields thừa.

### 14.5. WebSocket và streaming

Phiên có thể được phép lúc bắt đầu nhưng role/assignment đổi sau đó. Test **revocation/recheck** cho các message tiếp theo, không chỉ handshake.

### 14.6. Cache isolation

Một response masked đúng cho role A có thể được cache và trả cho role B với raw scope khác. Test cache key, Vary/Cache-Control và các lớp CDN/reverse proxy phù hợp.

## 15. Kiểm thử file xuất: CSV, XLSX, PDF, ZIP

### 15.1. CSV

Kiểm tra **header, rows, delimiter/quoting, nested serialization**, không chỉ file tồn tại. Nếu purpose chỉ cần counts, raw customerEmail không được ở bất kỳ row nào.

### 15.2. Spreadsheet

Một file XLSX có thể chứa **hidden worksheets, comments, metadata, formula caches, embedded objects**. Kiểm thử nội dung thực của artifact, không chỉ ô đang hiển thị.

### 15.3. PDF

Một PDF nhìn như đã che có thể còn:

- Text layer bên dưới ô đen.
- Metadata như author/title.
- Attachments.
- Annotations và form values.
- Revision/previous versions.
- Text trong layers không hiển thị.

Test nên xác minh redaction bằng **quy trình xuất lại tài liệu đã loại nội dung**, kiểm tra text extraction, tài nguyên nhúng và visual review khi phù hợp. Một số nội dung là ảnh scan, nên kiểm tra cả biểu diễn ảnh và metadata nếu thuộc phạm vi.

### 15.4. ZIP/batch

Một ZIP có thể chứa file phụ hoặc tệp raw ngoài dự kiến. Kiểm tra **manifest, danh sách thành viên, nội dung được giải nén an toàn và scope được duyệt**. Với archive không đáng tin, cần chống zip-slip và giới hạn kích thước/độ sâu để không gây nguy cơ khi test.

### 15.5. Link tải

Một file đã redacted vẫn có thể bị chia sẻ ngoài recipient qua URL công khai. Test **identity, expiry, scope, response caching và revoke** của download link.

### 15.6. Original và disclosure copy

Nếu evidence gốc phải được bảo toàn, hãy phân biệt **preserved original** với **bản dùng công bố đã redact**. Không sửa bản original một cách làm mất chứng cứ, và không chuyển nhầm original ra ngoài.

## 16. Kiểm thử event broker, retry và dead-letter queue

### 16.1. Event schema là output contract

Một OrderCreated event chỉ cần orderId, status và reference theo use case không nên tự chứa customerEmail, shippingAddress hoặc supportNote.

~~~json
{
  "eventType": "ORDER_CREATED",
  "eventVersion": 2,
  "orderId": "DEMO_ORDER_A",
  "orderStatus": "CREATED"
}
~~~

**Test:** thêm field mới vào ORM entity không được tự làm event serializer phát field đó. Tránh gửi nguyên entity cho broker.

### 16.2. Event consumer có thể có scope khác nhau

Fulfillment có thể cần địa chỉ cho đơn đang giao; Reporting chỉ cần aggregate. Một topic chung chứa mọi PII rồi cho consumer tự bỏ qua vẫn là **data exposure** tới những consumer không cần.

### 16.3. Retry và DLQ

Lỗi deserialize có thể đưa toàn event raw vào DLQ, log hoặc dashboard giám sát. Test tạo exception có kiểm soát và xác minh **payload ở retry/DLQ** không chứa field bị cấm theo policy.

### 16.4. Out-of-order hoặc replay

Một event cũ có raw field có thể được replay sau khi policy đổi. Consumer phải áp **policy và lifecycle phù hợp** để không tái tạo dữ liệu đã bị hạn chế/xóa. Test response mới không đủ để bảo vệ archive cũ.

### 16.5. Quan sát đầy đủ

Test nên kiểm tra:

- Event publish thành công.
- Consumer subscription.
- Retry envelope và error handler.
- DLQ/store archive.
- Observability về event processing.
- Schema version và consumer authorization.

### 16.6. Không dùng một marker duy nhất như bằng chứng toàn cục

Một marker không xuất hiện trong event được publish bởi happy path nhưng có thể xuất khi retry. Dùng test bao phủ **thành công, lỗi, schema mismatch, timeout và bulk processing**.

## 17. ETL, data warehouse, staging và exports

### 17.1. Nguy cơ SELECT *

Khi OrderEntity có trường mới, ETL dùng SELECT * có thể kéo trường đó vào staging/warehouse ngoài purpose. Nên kiểm thử **source projection** và **schema output**, không chỉ dashboard cuối cùng.

### 17.2. Query projection

~~~sql
-- Ví dụ phép truy vấn tổng hợp tối thiểu.
SELECT
    order_status,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :trusted_tenant_id
GROUP BY order_status;
~~~

Query không lấy raw contact. Tuy nhiên khi công bố ra một recipient khác, phải xét disclosure policy, nhất là khi nhóm rất nhỏ.

### 17.3. Test ở nhiều stage

~~~text
source
  -> extraction
  -> staging object
  -> transformation
  -> warehouse
  -> report service
  -> CSV/dashboard
~~~

Nếu staging đã chứa raw và bị lưu ngoài mục đích, dashboard không raw không chứng minh ETL an toàn. Lập danh sách **field ở từng stage** theo data map.

### 17.4. Data sampling và notebooks

Notebook cho analyst có thể lưu sample rows vào output/checkpoint. Test kiểm tra policy về data sampling, cell output và các snapshot có thể tải qua artifact storage.

### 17.5. View/role không bảo vệ khi quyền DB rộng

Reporting job chỉ được đọc view aggregate; nếu DB account vẫn có SELECT raw table thì tồn tại đường bypass. Test thử direct SELECT không được phép.

### 17.6. Sink chưa kích hoạt

Nếu nightly job chưa chạy, việc không thấy raw trong warehouse không đủ kết luận. Test phải chạy batch có kiểm soát hoặc dùng integration harness để xác thực dữ liệu thực tới stage.

## 18. Masking và redaction trong free text

### 18.1. Vì sao khó?

Free text có thể chứa:

- Email, phone, địa chỉ ở định dạng không chuẩn.
- Tên riêng, ngày tháng, vị trí, tài khoản.
- Văn bản tiếng Việt/đa ngôn ngữ.
- Thông tin được chia trên nhiều dòng.
- Trích dẫn, lịch sử chat, nội dung từ đối tác.
- Những định danh domain-specific không nhận ra bằng regex.
- Dữ liệu trong screenshot, PDF hoặc file đính kèm.

### 18.2. Pattern-based tests

Một detector có thể phát hiện:

~~~text
Contact: privacy-a@example.invalid
~~~

nhưng bỏ sót một email bị tách bằng khoảng trắng hoặc diễn đạt bằng lời. Test phải có **positive và adversarial synthetic examples**, đánh giá khả năng bỏ sót và over-redaction.

### 18.3. Redaction không nên phá trường cần thiết một cách mù

Nếu ghi chú cần các sự kiện nghiệp vụ để xử lý ticket, redactor không nên xóa toàn bộ phần mô tả, khiến support không thể làm việc. Mục tiêu là **loại dữ liệu không cần/không được phép**, giữ thông tin hợp lệ phù hợp purpose.

### 18.4. Kết hợp classification và human review

Một trường nhãn UNKNOWN hoặc HIGHLY_SENSITIVE có thể cần route tới review, hạn chế công bố hoặc dùng biểu diễn giảm chi tiết. Không coi detector không tìm thấy pattern là xác nhận nội dung an toàn.

### 18.5. Redaction context

Một chuỗi số có thể là order ID, tọa độ hoặc điện thoại tùy context. Test oracle nên đánh giá field origin, category, purpose và surrounding semantics, không dùng regex làm chính sách quyền.

### 18.6. Đối với tệp ảnh và âm thanh

Chữ có thể hiện trên ảnh/screenshot, giọng nói có thể đọc thông tin nhạy cảm. Text scanner không bao phủ những dạng này. Nếu có workflow công bố đa phương thức, cần **test đặc thù định dạng và human review trong phạm vi phù hợp**; không tuyên bố một OCR/ASR detector có recall tuyệt đối.

## 19. Dữ liệu đã biến đổi và giới hạn scanner

### 19.1. Những cách biểu diễn thay đổi

| Biểu diễn | Ví dụ rủi ro | Cách tiếp cận |
|---|---|---|
| HTML entity | Email hoặc ID escape từng ký tự | Test ở HTML parser boundary |
| URL encoding | Raw trong redirect/query | Decode theo URL format phù hợp |
| JSON escaped | Unicode escape và backslashes | Parse JSON cấu trúc |
| Base64 | Payload nhị phân hoặc message field | Kiểm tra schema/known encoder |
| Gzip/ZIP | Tệp nén chứa raw | Inspect sau giải nén an toàn |
| Hash | Định danh suy ra có thể đối chiếu | Xem semantics và linkability |
| Truncation | Một phần phone/email vẫn lộ | Test mức hiển thị theo policy |
| Encryption | Ciphertext ở output | Kiểm tra recipient/key/scope |
| Image/PDF | Nội dung ở text layer hoặc pixels | Kiểm tra định dạng phù hợp |
| Chunked stream | PII chia nhiều message | Capture/assemble theo protocol |

### 19.2. Không scan mù mọi byte

Tự động giải nén/giải mã mọi chuỗi có thể gây vòng lặp, tài nguyên khổng lồ hoặc parsing vulnerabilities. Chọn **format được biết và resource limits**.

### 19.3. Phân biệt raw leakage với derived leakage

Một report không có phone/email nhưng chứa boolean “đang điều trị” của đúng một người có thể tiết lộ thông tin nhạy cảm. Test value marker không phát hiện; cần disclosure/threat-model tests.

### 19.4. Định dạng che phải được duyệt

Không mặc định luôn giữ bốn số cuối, ký tự đầu email hoặc một phần địa chỉ. Có mục đích không cần hiển thị bất kỳ phần nào; masking pattern phải theo **data category, người nhận và khả năng suy ra từ dữ liệu phụ trợ**.

## 20. Kiểm thử aggregate và suy luận gián tiếp

### 20.1. Aggregate không tự an toàn

Một tổng số không có ID vẫn có thể làm lộ membership nếu nhóm chỉ một người hoặc các tổng được công bố chồng lấn.

~~~text
Report A: tổng số người thuộc tập X
Report B: tổng số người thuộc X trừ một cá nhân
Difference: đóng góp của cá nhân đó
~~~

### 20.2. Test group size

~~~text
GIVEN a synthetic group contains one distinct contributor
WHEN report is prepared for recipient R
THEN approved disclosure policy is applied
AND report is not automatically released because names are absent
~~~

### 20.3. Count records khác count subjects

Một khách đặt mười đơn không trở thành mười người. Nếu policy đánh giá rủi ro theo chủ thể, test phải dùng **distinct contributors** tương ứng, không đếm số giao dịch.

### 20.4. Complementary suppression

Ẩn một cell nhưng còn tổng hàng/cột có thể cho phép tính ngược. Test các phép trừ đơn giản và kết hợp reports liên quan.

### 20.5. Query budget và repeated filters

Nếu recipient có thể hỏi hàng nghìn truy vấn chỉ khác một điều kiện, có thể suy luận membership. Cần test **query overlap, rate/limit, approved dimensions và release history** theo disclosure model.

### 20.6. Differential privacy nếu áp dụng

Một mechanism DP cần đánh giá **unit of protection, contribution bounds, sensitivity, privacy budget, epsilon/delta khi phù hợp, composition và output utility**. Việc thấy có noise trong kết quả không chứng minh đã đạt DP.

## 21. AI, RAG và model/tool boundaries

### 21.1. Lộ dữ liệu có thể xảy ra trước output

Một model trả câu an toàn không chứng minh retrieved documents, prompt hoặc tool results không chứa raw data thuộc tenant khác.

### 21.2. Test retrieval

~~~text
GIVEN document_A belongs to tenant_A
AND document_B belongs to tenant_B
WHEN tenant_A user submits a query
THEN document_B is not retrieved into request context
AND no unapproved raw field enters model prompt or tool input
~~~

### 21.3. Prompt minimization

Support agent chỉ cần ticket status thì context builder không nên gửi full customer profile hoặc toàn supportNote chứa dữ liệu nhạy cảm không liên quan.

### 21.4. Tool gateway

Một AI agent có thể yêu cầu tool DETOKENIZE_CONTACT hoặc EXPORT_CASE_DATA. Backend cần kiểm tra actor, action, resource, purpose và field scope. Prompt instruction không phải authorization control đủ tin cậy.

### 21.5. Model output testing

Output có thể thay đổi qua lần chạy. Có thể dùng marker-based sampling và semantic redaction checks, nhưng nên tập trung kiểm thử quyết định ở **retriever, context builder, tool gateway, approved output renderer** để có bất biến xác định.

### 21.6. Provider là recipient

Khi sử dụng model/provider bên ngoài, raw prompt/context có thể thành một luồng chia sẻ; phải xem purpose, classification, configuration, retention và onward sharing. Không tự khẳng định provider bất kỳ luôn giữ hoặc luôn xóa dữ liệu.

### 21.7. Không copy raw prompt vào evaluation report

Evaluation dataset và run trace có thể là bản sao mới. Dùng synthetic fixtures, redacted evidence, và chính sách vòng đời phù hợp.

## 22. Cache, search, backup, restore và replay

### 22.1. Cache có thể bỏ qua policy mới

Sau khi sửa API không trả email, một cached response trước đó có thể còn raw. Test cache invalidation, tenant isolation, Cache-Control/Vary, TTL và behavior khi role đổi.

### 22.2. Search index

Search/autocomplete có thể index raw free text hoặc customer email dù view chính đã mask. Test index document schema, quyền query, snippets và related result metadata.

### 22.3. Backup không tự sửa theo policy mới

Backup thường là snapshot của state trước đó và có thể chứa raw data từng được cho phép hoặc bị ghi sai. Test cần đánh giá **backup retention, quyền restore, cách reconcile deletion/restriction** trước khi phục vụ.

### 22.4. Restore scenario

~~~mermaid
flowchart LR
    B["Snapshot T1 with old raw data"] --> R["Isolated restore"]
    D["Current deletion/restriction ledger T2"] --> C["Reconciliation"]
    R --> C
    C --> P["Current masking and access policy"]
    P --> V["Verify non-disclosure before serving"]
~~~

### 22.5. Replay sự kiện cũ

Một old OrderCreated event chứa raw address có thể được replay sau deletion. Consumer cần xét current lifecycle và không tái tạo raw ngoài purpose hiện hành. Test cả event archive và downstream state.

### 22.6. Quyền lưu khác quyền đọc

Legal hold có thể yêu cầu bảo toàn bản gốc nhưng không cho partner/BI/AI tiếp tục sử dụng raw. Test masking/access cho retained records theo scope, không coi HELD là ALLOW.

### 22.7. Không hứa xóa mọi byte backup

Một immutable backup có thể không hỗ trợ xóa từng record ngay. Cần chính sách retention của backup, quyền restore, reconciliation và evidence; kết luận thực tế phải phản ánh giới hạn kỹ thuật.

## 23. Retention, deletion và bản sao dữ liệu

### 23.1. Đầu ra đã mask không giải quyết bản gốc

Nếu production database hoặc log giữ raw lâu hơn thời hạn và purpose được duyệt, API che field không làm dữ liệu hết rủi ro. Kiểm thử phải liên kết với retention/deletion policy.

### 23.2. Các đích cần đánh giá

- Primary và replica.
- Cache/search index.
- Broker/DLQ/archive.
- Warehouse/BI/ETL staging.
- Reports, CSV, PDF, ZIP, notebooks.
- Audit/log/APM nếu có dữ liệu thuộc scope.
- Backup/snapshot.
- Test/staging và CI artifacts.
- Partner/provider/AI stores.
- Token vault/mapping và derived identifiers.

### 23.3. Khi xóa

~~~text
1. Verify deletion eligibility, purpose and active holds.
2. Identify raw, masked, tokenized and derived copies in scope.
3. Restrict use immediately where the policy requires.
4. Apply source and downstream cleanup/deletion.
5. Retry failed adapters with idempotency.
6. Verify outcomes at each relevant destination.
7. Record safe evidence; never claim unverified global deletion.
~~~

### 23.4. Không để raw tái xuất khi restore

Test xóa synthetic record tại T2, restore snapshot T1 và kiểm tra hệ thống áp lifecycle policy hiện hành trước khi người dùng xem hoặc export.

### 23.5. Multiple purposes

Một payment reference có thể cần giữ cho purpose hợp lệ khác nhưng shippingAddress có thể không còn cần. Không giữ mọi field chỉ vì cùng một row còn một retention justification.

### 23.6. Masked copies cũng có retention

Một masked report có thể còn linkable, hoặc chứa personal metadata. Không mặc định giữ vô hạn vì đã che dữ liệu.

## 24. Non-production và CI artifacts

### 24.1. Dữ liệu thật trong test là nguồn rò mới

Các vị trí rủi ro:

- Git history và fixtures.
- CI logs/test reports.
- Screenshots/video.
- Snapshot test artifacts.
- Staging DB.
- Local dumps.
- Notebook output.
- Temporary object storage.
- Crash/monitoring provider.

### 24.2. Dùng synthetic records

Ưu tiên dữ liệu giả, tenant riêng, fake credentials và không trộn với production. Nếu có ngoại lệ dùng dữ liệu có nguồn sản xuất cần **approval, purpose, field minimization, transform, isolation, access và retention** cụ thể.

### 24.3. Snapshot auto-update là nguy cơ

Khi API thêm raw field và snapshot fail, chạy tự động “update all snapshots” có thể hợp thức hóa sai khác. Cần owner review trước khi đổi expected.

### 24.4. Test failure diagnostic

Không nên in nguyên payload từ production khi assertion fail. Báo **field path, sink, policy version, controlled marker type** và safe reference.

### 24.5. Xóa fixture và artifacts

Test cleanup cũng phải có idempotency. Một job fail giữa chừng có thể để synthetic records ảnh hưởng analytics hoặc tạo bản sao lâu hơn nhu cầu; cần retention cho non-production data.

## 25. Sai lệch test: false negative và false positive

### 25.1. False negative là gì?

**False negative** trong leak detection là tình huống **có rò rỉ theo policy nhưng bộ test không báo lỗi**.

Ví dụ:

- Scanner chỉ tìm email gốc, dữ liệu đã URL-encode.
- Log APM bị bỏ khỏi điểm quan sát.
- Test không kích hoạt exception path.
- Schema mới tự thêm field raw nhưng test chỉ nhìn UI.
- Payload ở DLQ được gửi vài phút sau khi test kết thúc.
- Actor test luôn có quyền admin nên không phát hiện BOLA.
- Detector bỏ sót free text tiếng Việt.

### 25.2. False positive là gì?

**False positive** là báo vi phạm khi đầu ra thực tế **được phép** hoặc marker trùng với nội dung không nhạy cảm theo oracle.

Ví dụ:

- Notification Service hợp lệ cần raw email tại đúng boundary, nhưng scanner cấm raw trên mọi sink.
- Test nhìn thấy chuỗi marker trong một fixture metadata được đánh dấu synthetic và không rời môi trường kiểm thử.
- Một keyword detector coi mọi chuỗi có ký hiệu @ là email.

### 25.3. Confusion matrix

| | Thực sự có rò | Thực sự không rò |
|---|---|---|
| Test báo rò | True positive (TP) | False positive (FP) |
| Test không báo rò | False negative (FN) | True negative (TN) |

Nếu có ground truth đáng tin:

~~~text
Recall = TP / (TP + FN)
False negative rate = FN / (TP + FN)
Precision = TP / (TP + FP)
~~~

Không tính ratio khi mẫu số bằng 0; cần ghi N/A. Tỷ lệ này chỉ đúng với **tập tình huống kiểm tra**, không đo được các đường rò chưa đưa vào bộ đánh giá.

### 25.4. Coverage không phải số test

Cần biết bao nhiêu:

- Assets và sensitive fields.
- Actor/purpose/recipient cases.
- API/event/export boundaries.
- Error/retry paths.
- Logs/APM sinks.
- ETL stages.
- Backup/restore adapters.
- Policy versions và environments.

Một suite 500 test nhưng không kiểm tra event broker vẫn có **coverage gap quan trọng**.

### 25.5. Chẩn đoán false negatives

Nên đánh giá:

1. Fixture không đại diện tình huống thật.
2. Không chạy đúng code path.
3. Không quan sát sink.
4. Parser/encoding không được xử lý.
5. Test oracle không bao phủ field/recipient mới.
6. Permission context quá rộng.
7. Job bất đồng bộ chưa hoàn tất.
8. Ghi dữ liệu qua kênh khác sau cửa sổ test.

## 26. Kiểm thử lớp bảo vệ mà không phá nghiệp vụ

### 26.1. Over-redaction cũng là lỗi

Một redactor xóa mọi con số trong ticket có thể che cả order ID, mốc giao và mã lỗi cần cho support. Khi đó người xử lý không thể làm việc dù không còn raw PII.

Một test tốt có cả:

- **Sensitive field must not leak.**
- **Necessary business information must remain usable.**

### 26.2. Test masking đúng mức

Giả sử policy cho Support thấy phần email dùng xác minh, test phải kiểm tra định dạng được duyệt. Không tự định nghĩa “giữ bốn ký tự cuối” thành chuẩn chung; nó có thể quá nhiều đối với một category hoặc bối cảnh.

### 26.3. Lỗi do localization

Trong nhiều locale, số điện thoại, địa chỉ hoặc tên được ghi khác nhau. Redaction có thể làm mất dấu hoặc chia nội dung. Kiểm thử với synthetic Vietnamese/English/multilingual cases.

### 26.4. Chi phí xử lý

Một redaction pipeline quá chậm có thể khiến developer bypass ở bulk export. Cần load testing và thiết kế fallbacks an toàn, không tắt policy khi độ trễ tăng.

### 26.5. Kiểm thử accessibility

Masked value có thể khác giữa phần nhìn, copy/paste, accessible label và alternate text. Cần bảo vệ raw mà vẫn giữ khả năng sử dụng theo thiết kế.

### 26.6. Không buộc actor hợp lệ xin quyền quá mức

Nếu một purpose chỉ cần masked contact, đừng yêu cầu quyền READ_RAW để tạo masked response ở client. Server có thể cung cấp projection đúng mục đích.

## 27. CI/CD privacy gates và review triggers

### 27.1. Gắn test vào thay đổi

| Trigger | Kiểm tra ưu tiên |
|---|---|
| Thêm field vào entity/DTO | Response/event/export allowlist |
| Thay serializer hoặc framework | Raw property ngoài contract |
| Thêm HTTP middleware | Request/response logging |
| Nâng cấp APM/SDK | Captured network/trace payload |
| Thêm event consumer/topic | Recipient field scope, DLQ |
| Thay ETL/BI query | SELECT * và stage schema |
| Sửa masked view | API wire payload, DOM/SSR |
| Thêm PDF/CSV export | Content và metadata |
| Thay access policy | Actor/tenant/action scenarios |
| Thay retention/deletion | Copies, restore/replay |
| Thêm AI tool/provider | Retrieval, prompt, tool arguments |
| Đổi backup mechanism | Restore reconciliation và rights |

### 27.2. Các gate có thể triển khai

~~~mermaid
flowchart LR
    A["Change / Pull request"] --> B["Static schema diff"]
    B --> C["Unit redactor + policy tests"]
    C --> D["API/event contract tests"]
    D --> E["Integration logs/ETL/export"]
    E --> F["Critical E2E privacy cases"]
    F --> G{"High-risk failure?"}
    G -- "Có" --> H["Block + authorized review"]
    G -- "Không" --> I["Deploy + monitor drift"]
~~~

### 27.3. Khi nào nên block?

Các lỗi có nguy cơ cao thường gồm:

- Raw personal data trong public/partner output ngoài scope.
- Sai tenant/record authorization.
- Secret/PII raw trong logs hoặc APM trái policy.
- Field nhạy cảm mới được export chưa duyệt.
- PDF public còn text layer chứa nội dung bị redact.
- Deletion/restore khiến dữ liệu bị hạn chế tái xuất.

Ngưỡng áp dụng phải theo bối cảnh, data category, consequence và policy tổ chức, không coi bảng minh họa là tiêu chuẩn pháp lý phổ quát.

### 27.4. Không làm test xanh bằng cách tắt scanner

Nếu có false positive, sửa test oracle, fixture hoặc công cụ với evidence. Không tắt toàn bộ privacy gate vì một case khó xử lý.

### 27.5. Flaky async tests

Dùng test IDs, bounded polling, event acknowledgment, fake clock, deterministic fixture và cleanup. Không giả định queue, APM và ETL hoàn tất ngay khi HTTP response 200.

### 27.6. Test sau deploy

Một cấu hình APM hoặc CDN có thể khác preproduction. Cần effective configuration check và runtime monitoring đúng scope, không chỉ chạy test một lần ở local.

## 28. Policy-as-code: mô tả quy tắc công bố và kiểm thử

Một file metadata có thể liên kết data categories, outputs, test IDs và owner.

~~~yaml
policy_id: MASK_REDACT_OUTPUT_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: order_privacy_owner
approval_state: NEEDS_REVIEW
scope:
  sources:
    - commerce.orders
    - commerce.support_tickets
  recipients:
    - customer_portal
    - assigned_delivery_partner
    - support_portal
    - operations_reporting
invariants:
  - id: MASK-API-01
    action: READ_ORDER_SUMMARY
    recipient: customer_portal
    output_allowlist:
      - orderId
      - orderStatus
      - productGroup
    forbidden_raw_fields:
      - customerEmail
      - shippingAddress
      - supportNote

  - id: MASK-SUP-01
    action: VIEW_ASSIGNED_TICKET
    recipient: support_portal
    requires_record_assignment: true
    sensitive_contact:
      representation: MASKED_PER_APPROVED_RULE
    forbidden:
      - unapproved_raw_contact
      - paymentReference

  - id: MASK-REP-01
    action: OPERATIONS_REPORT
    recipient: operations_reporting
    representation: AGGREGATE
    output_allowlist:
      - reportPeriod
      - groups
      - orderCount
    forbid_raw_contact: true
    require_disclosure_review: true

  - id: MASK-LOG-01
    sinks:
      - access_log
      - application_log
      - trace_collector
    forbid_raw_request_body: true
    require_sink_activation_check: true

  - id: MASK-AI-01
    recipient: support_ai_tool
    require_retrieval_scope: true
    require_prompt_field_allowlist: true
    forbid_cross_tenant_context: true

test_requirements:
  use_synthetic_markers: true
  check_schema_and_values: true
  check_success_and_error: true
  capture_async_sinks: true
  report_unobserved_sinks: true
  raw_personal_data_in_evidence: false

review_triggers:
  - NEW_FIELD
  - NEW_RECIPIENT
  - PURPOSE_CHANGE
  - SCHEMA_OR_SERIALIZER_CHANGE
  - LOGGING_OR_APM_CHANGE
  - EXPORT_CHANGE
  - RETENTION_OR_DELETION_CHANGE
  - AI_PIPELINE_CHANGE
~~~

Đây là YAML minh họa, **không phải chính sách đã được phê duyệt hoặc một test runner có sẵn**. Giá trị NEEDS_REVIEW không cho phép triển khai; phải ánh xạ từng invariant sang test/enforcement thực.

### 28.1. Policy và test outcome là hai loại dữ kiện

- **Policy approved:** Những field/recipient/operation nào được phép?
- **Enforcement verified:** Hệ thống thực đang làm gì ở API, broker, log và export?
- **Evidence scope:** Đã kiểm tra những thành phần/phiên bản nào?

Một YAML đúng cú pháp không chứng minh dữ liệu đã được che.

### 28.2. Policy version phải tương ứng với runtime

Nếu CI test v2 nhưng production dùng config v1, kết quả xanh không đại diện production. Có thể ghi effective policy hash/version trong audit và kiểm tra drift.

## 29. Threat model: có thể rò dù masking đúng chỗ

| Threat | Đường rò | Test/biện pháp |
|---|---|---|
| UI-only mask | Raw API payload | Wire-level assertions |
| Full entity serialization | Field mới tự xuất | Exact DTO/contract |
| Error echo | Validation rejectedValue | 4xx/5xx test |
| Log body capture | Proxy/middleware/APM | Synthetic marker + sink activation |
| SQL debug | Bind parameters | Collector integration |
| Cross-tenant BOLA | Actor sửa resource ID | Wrong-record/tenant tests |
| Field privilege mismatch | READ_SUMMARY trả raw | Field-level output scope |
| Event schema drift | Broker phát raw mới | Consumer contract |
| DLQ/error replay | Raw retry payload | Failure-path tests |
| ETL SELECT * | Raw vào staging/warehouse | Schema/projection test |
| CSV/PDF hidden content | Hidden fields/text layer | Artifact inspection |
| Browser hydration leak | Raw trong SSR state | SSR/network/DOM checks |
| Search index | Snippets và autocomplete | Index/query scope |
| Aggregate inference | Small group/differencing | Disclosure tests |
| AI context leak | Retrieval từ tenant khác | Test before model input |
| Cache cross-user | Raw response dùng sai principal | Cache isolation tests |
| Backup restore | Old raw tái xuất | Reconciliation test |
| Token linkage | ID ổn định xuyên recipient | Domain/recipient review |
| Policy outage fail-open | UNKNOWN thành ALLOW | Safe-fallback tests |
| Uncontrolled test artifacts | Raw trong CI/staging | Synthetic/provenance |
| Third-party copies | Recipient lưu lại raw | Sharing contract và evidence |

### 29.1. Khả năng tìm thấy marker chỉ là một lớp

Một bộ test mạnh còn cần **ngăn rò bằng thiết kế**: DTO allowlist, record authorization, data minimization tại source, approved output schema và IAM tại sink.

### 29.2. Cần test đường bypass

Một API có policy chính xác nhưng DBA/ETL user có SELECT raw table, hoặc download link vẫn public, tạo lỗ hổng ngoài API. Map mọi read/egress boundary có rủi ro.

### 29.3. Side-channel không luôn dễ test tự động

Timing, error differences, existence flags, counts và data-dependent processing có thể tiết lộ thông tin. Cần threat model và test phù hợp, không chỉ text marker matching.

## 30. Tình huống xuyên suốt: Order Platform

### 30.1. Các hệ thống

- Customer Web/Mobile.
- Orders API, DB và replica.
- Delivery Partner API.
- Support Portal.
- Notification.
- BI/reporting.
- Event broker/DLQ.
- Log/APM.
- File export, search index.
- Backup/restore.
- AI support assistant.

### 30.2. Sự cố do thay đổi serializer

Developer refactor OrderSummaryResponse sang trả trực tiếp OrderEntity. Entity mới có:

~~~text
order_id
tenant_id
order_status
customer_email
shipping_address
payment_reference
support_note
recipient_personal_note
~~~

Response vẫn HTTP 200, UI vẫn chỉ render status và mã đơn. Nhưng JSON có thêm raw fields, APM bật capture body và event dùng cùng entity serialization.

### 30.3. Dòng lộ

~~~mermaid
flowchart TD
    E["Entity adds sensitive field"] --> A["Order API returns entity"]
    A --> UI["UI shows only approved fields"]
    A --> N["Network payload contains raw"]
    A --> L["APM capture may retain raw"]
    E --> B["Event serializer returns raw"]
    B --> DLQ["Broker / DLQ / consumers"]
    E --> ETL["SELECT * into BI staging"]
~~~

### 30.4. Bộ test cần làm gì?

1. **Schema gate:** field mới cần classification/necessity review.
2. **MockMvc contract:** raw fields không ở API response.
3. **Actor tests:** Partner A không xem order B.
4. **Error tests:** rejectedValue không phản chiếu raw.
5. **Log/APM tests:** marker không hiện tại các sink đã quan sát.
6. **Event tests:** field mới không đi vào OrderCreated.
7. **ETL tests:** warehouse stage không nhận field ngoài scope.
8. **Export tests:** CSV/PDF không có raw/hidden content.
9. **AI tests:** retrieval/prompt không chứa profile ngoài nhiệm vụ.
10. **Lifecycle tests:** bản sao cũ được đánh giá theo retention/deletion.

### 30.5. Hướng sửa

- Khôi phục DTO theo tác vụ.
- Server-side field projection và record scope.
- Tách event DTO/contract khỏi ORM entity.
- Loại raw body logging không cần ở gateway/APM.
- Sửa ETL chỉ lấy approved columns.
- Kiểm soát error serializer.
- Review data copies/exports đã phát sinh trước fix.
- Thêm các test chống tái diễn vào CI.

### 30.6. Không chỉ sửa tương lai

Nếu production đã có raw trong log, event hoặc CSV, cần đánh giá **phạm vi, thời gian, bên nhận, bản sao, khả năng xóa/hạn chế, nghĩa vụ xử lý sự cố và evidence**. Việc test PASS sau fix không tự thu hồi dữ liệu đã rời hệ thống.

### 30.7. Khi business cần raw hợp lệ

Notification hoặc Delivery có thể cần raw contact tại boundary có quyền. Không cấm indiscriminately mà cần **purpose–actor–field–operation matrix** và kiểm tra việc sử dụng đó không lan sang BI/log.

## 31. Ma trận kiểm thử tổng hợp

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | Customer A đọc order A summary | Chỉ approved fields |
| T02 | Customer A đọc order B | DENY/no raw |
| T03 | Partner A đọc đơn không được giao | DENY |
| T04 | Support agent xem masked contact | Mask đúng; raw vắng mặt |
| T05 | Reporting xuất CSV | Chỉ aggregate fields |
| T06 | Thêm field mới vào entity | Không tự xuất ở DTO/event |
| T07 | Client gửi field thừa | Không persist/forward/log raw |
| T08 | Validation 400 | Không echo rejected raw value |
| T09 | Exception 500 | Không raw body/token/SQL binds |
| T10 | Log collector bật | Nhận safe event nhưng không raw marker |
| T11 | APM collector bật | Không raw trong span/payload |
| T12 | OrderCreated event | Chỉ contract fields |
| T13 | Retry/DLQ | Không raw ngoài approved scope |
| T14 | SELECT * migration | Schema gate fail hoặc projection hạn chế |
| T15 | CSV/XLSX/PDF | Không hidden raw/metadata vi phạm |
| T16 | Browser SSR/hydration | Không raw ngoài client rights |
| T17 | Search/autocomplete | Không gợi ý record ngoài tenant |
| T18 | Aggregate một contributor | Disclosure rule áp |
| T19 | Complementary totals | Không suy ngược đơn giản theo policy |
| T20 | RAG tenant A | Không retrieve tenant B |
| T21 | AI tool yêu cầu raw ngoài quyền | DENY |
| T22 | Cache dùng chung | Không lộ response actor khác |
| T23 | Assignment bị revoke | Không tiếp tục raw access |
| T24 | Restore snapshot cũ | Current delete/restrict policy được áp |
| T25 | Replay old event | Không resurrect raw |
| T26 | Non-production export | Synthetic/approved data only |
| T27 | Encoded marker | Schema/format-specific checks |
| T28 | Free text khó nhận diện | Detector regression/human-review policy |
| T29 | Masked output cần dùng được | Positive business assertions |
| T30 | Partner/vender export | Đúng recipient và onward scope |

### 31.1. Test phủ trục nào?

Một test ID có thể tương ứng nhiều case actor/tenant/field/format khác nhau. Đếm 30 test IDs chưa chứng minh đã bao phủ toàn bộ luồng; cần mapping và risk-based prioritization.

### 31.2. Kỳ vọng phải theo policy

Một field được raw tại trusted notification boundary có thể là PASS trong khi raw đó ở BI là FAIL. Không áp dụng một regex cấm dữ liệu ở mọi sink không phân biệt purpose.

## 32. Property-based, metamorphic và mutation testing

### 32.1. Property-based tests

Sinh nhiều payload synthetic qua các biến:

~~~text
tenant × actor × purpose × resource state × field category ×
serialization format × error condition × recipient
~~~

Kiểm tra bất biến field/record scope cho từng tổ hợp được xác định.

### 32.2. Metamorphic test: thêm field không liên quan

~~~text
Given approved report input D
When an unapproved raw contact field is added to D
Then the report output field set and disclosed information
must not expose the new contact field
~~~

Không bắt mọi byte output giống nhau nếu nghiệp vụ hợp lệ thay đổi; định nghĩa rõ thuộc tính cần bất biến.

### 32.3. Metamorphic test: đổi tenant

~~~text
Given request R is authorized for tenant_A resource_A
When resource reference changes to tenant_B resource_B
Then the same actor cannot receive tenant_B raw fields
~~~

### 32.4. Mutation tests

Trong môi trường test, cố ý tạo lỗi:

- Bỏ redaction.
- Trả entity thay DTO.
- Bật raw request logging.
- Bỏ tenant filter.
- Trả rejectedValue trong validation error.
- Cho event serialize tất cả fields.
- Bỏ quyền ở download endpoint.

Nếu suite vẫn PASS, điểm bảo vệ đó có thể **không được quan sát hoặc assertions quá yếu**.

### 32.5. Không mutation trên production

Mutation có chủ đích vô hiệu hóa bảo vệ; chỉ dùng sandbox/synthetic datasets phù hợp. Không phát hành biến thể lỗi cho người dùng thật.

### 32.6. Khi scanner không phát hiện transformed data

Thay vì chỉ thêm nhiều regex, cần xác định dataflow, field map, encoding/parser phù hợp và test tại **trước/sau transform**. Cải thiện coverage có phương pháp.

## 33. Metrics, evidence và giới hạn kết quả

| Metric | Định nghĩa cần có |
|---|---|
| Sensitive field coverage | Số field đã có test / số field trong scope |
| Egress sink coverage | Số sink đã quan sát / tổng sink được kiểm kê |
| Actor/purpose coverage | Số tổ hợp rủi ro đã test / tập tổ hợp mục tiêu |
| Raw marker findings | Phát hiện tại approved test environment |
| False negative findings | Leak scenarios bị bỏ sót trong bộ đánh giá |
| False positive findings | Cảnh báo sai oracle hoặc detector |
| Unreviewed schema fields | Field mới chưa có classification/necessity |
| DLQ/log raw findings | Leakage ở failure paths |
| Restore reconciliation results | Current deletion/restriction được áp? |
| Policy version drift | Actual version khác approved/tested |
| Critical test pass rate | Chỉ có ý nghĩa khi scope/fixtures đúng |
| Unobserved sinks | Đích chưa xác minh và owner theo dõi |
| Remediation age | Thời gian lỗi đã xác nhận chưa được sửa |
| Incident regression count | Sự cố cũ có test chống tái diễn chưa? |

### 33.1. Báo cáo safe evidence

~~~json
{
  "testId": "MASK-LOG-01",
  "policyVersion": "MASK_REDACT_OUTPUT_V1",
  "environment": "controlled_integration",
  "result": "PASS",
  "observedSinks": [
    "application_log",
    "trace_collector"
  ],
  "rawMarkerDetected": false,
  "sinkActivationVerified": true,
  "fixtureSource": "SYNTHETIC",
  "unverifiedSinks": [
    "production_external_monitoring"
  ]
}
~~~

Kết quả PASS chỉ xác minh **hai sink được ghi rõ**, không khẳng định một production external provider đã được test.

### 33.2. Test coverage phải có mẫu số

Không báo “95% leak-free” chỉ dựa trên 95/100 tests PASS. Test có thể không bao phủ các recipient hoặc data format quan trọng. Mẫu số nên xuất phát từ inventory và risk-based test obligations.

### 33.3. Limitations rõ ràng

- Dữ liệu synthetic không phản ánh mọi cách biểu diễn thật.
- Một số sink ngoài test environment chưa được quan sát.
- Log collector có thể khác cấu hình production.
- AI output không tất định.
- Một số side channel không phát hiện bằng field/value checks.
- Backup/vendor copy không thể suy ra từ primary DB.
- Policy oracle và classification cần review độc lập.

### 33.4. Audit không phải nơi lưu lại PII

Ghi field path, category, owner, severity, build ID, policy version và safe reference, không lưu raw marker production hoặc hồ sơ khách thực trong test report.

## 34. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ thấy dấu sao trên UI là PASS | API vẫn raw | Test network/SSR |
| Chỉ assert status 200 | Bỏ qua field thừa | Exact output contract |
| Chỉ test happy path | Error/log có raw | 4xx/5xx/retry tests |
| Cấm raw tuyệt đối mọi nơi | False positive ở workflow hợp lệ | Oracle theo purpose |
| Chỉ grep một marker | Bỏ qua encoded/nested fields | Schema và parser checks |
| Log collector không chạy vẫn PASS | False negative | Sink activation check |
| Dùng cùng hàm redaction làm expected | Oracle sai cùng production | Independent golden cases |
| Update snapshots không review | Che field regression | Contract approval |
| Mask trên client | Raw tới browser | Server-side projection |
| Trả entity trực tiếp | Field mới tự lộ | DTO/mapper allowlist |
| Test user là admin | Không thấy BOLA | Actor A/B và scopes |
| Không test headers/redirect | URL/filename lộ | Complete HTTP checks |
| Không test GraphQL nested | Resolver bypass | Field resolver tests |
| Chỉ test report cuối | ETL staging vẫn raw | Intermediate stage checks |
| Aggregate tự coi anonymous | Small group inference | Disclosure review |
| PDF phủ màu đen là xong | Text layer còn | True redaction validation |
| Chỉ scan text cho ảnh/file | Bỏ qua multimedia | Format-specific review |
| Tokenized data tự an toàn | Linkable/capability | Scope và detokenize checks |
| Event không cần test | Full entity vào broker | Event contract |
| Không kiểm tra DLQ | Raw trên error path | Retry/failure tests |
| API fix nghĩa data cũ đã sạch | Log/export/backup còn | Incident and copy cleanup |
| Test dùng production PII | CI tạo bản sao rò mới | Synthetic fixtures |
| Lưu full response khi FAIL | Diagnostic làm lộ | Safe evidence |
| Không giới hạn test artifacts | Retention thừa | Artifact lifecycle |
| Xóa primary là xóa hết | Cache/backup còn | Copy map/verification |
| AI answer không lộ là an toàn | Prompt đã gửi raw | Retrieval/tool tests |
| Test xanh nghĩa compliance đầy đủ | Scope và oracle giới hạn | Nêu gaps/residual risk |

## 35. Bài tập thực hành: xây bộ test không lộ dữ liệu

**Bối cảnh:** Order Platform có Orders DB, Delivery Partners A/B, Support Portal, Notification, BI, Kafka/DLQ, APM, Search, backup và AI Assistant. Pull request:

- Thêm recipientPersonalNote vào OrderEntity.
- Đổi controller response từ DTO sang entity serialization.
- Bật request body logger.
- Thêm nightly CSV export.
- Mở rộng AI support context sang full ticket.

### 35.1. Nhiệm vụ

1. Lập inventory field, sensitivity, purpose và recipient.
2. Tạo synthetic fixtures cho hai tenant, hai partners, nhiều orders và nested notes.
3. Viết output contract và field allowlist cho customer summary, partner và BI.
4. Viết MockMvc test không lộ customerEmail, shippingAddress, paymentReference ở summary.
5. Kiểm tra BOLA khi Partner A đọc đơn của Partner B.
6. Thiết kế test validation 400/exception 500 không echo raw.
7. Gắn capture cho application log và tracing collector; xác minh collector active.
8. Thiết kế test cho event/DLQ khi serializer thất bại.
9. Kiểm tra CSV/PDF export ở header, dữ liệu và hidden metadata.
10. Tạo test free text đa định dạng và encoded values.
11. Viết test aggregate một người và complementary suppression.
12. Viết RAG/tool test không đưa dữ liệu tenant khác vào prompt.
13. Thiết kế cache/backup restore test với deletion/restriction.
14. Xác định critical CI gates và các sink còn gap.
15. Mô tả xử lý dữ liệu cũ nếu đã xuất sai trong production.

### 35.2. Gherkin mẫu

~~~gherkin
Feature: No unapproved personal data disclosure

  Scenario: Summary contains only approved fields
    Given customer A owns synthetic order A
    When customer A requests order A summary
    Then only approved summary fields are returned
    And raw customer email is absent
    And raw shipping address is absent

  Scenario: Partner cannot view another partner's order
    Given partner A is authenticated
    And order B is assigned to partner B
    When partner A requests order B destination
    Then the request is denied
    And no raw destination is disclosed

  Scenario: Validation error does not echo sensitive value
    Given pickup checkout includes an unapproved synthetic address field
    When checkout validation rejects the request
    Then the error response contains no raw address
    And captured application logs contain no raw address

  Scenario: Sensitive field is not included in analytics event
    Given recipientPersonalNote is added to OrderEntity
    When OrderCreated is published
    Then recipientPersonalNote is absent from event output
~~~

### 35.3. Tiêu chí nghiệm thu

- Có **negative và positive assertions** theo policy.
- Fixture synthetic, không raw production.
- Test đúng actor, tenant, record, action, purpose.
- Kiểm tra schema/value cùng sink activation.
- Có error/retry, export, logs/APM, event/ETL, UI và AI.
- Có disclosure risk thay vì chỉ tìm chuỗi.
- Có restore/replay/lifecycle trong phạm vi.
- Evidence không chứa thông tin khách thật.
- Có danh sách sink chưa kiểm tra và residual risk.
- Không coi một lần test PASS là chứng nhận toàn hệ thống.

## 36. Checklist triển khai kiểm thử không lộ dữ liệu

- [ ] Có inventory, category, classification và field owner.
- [ ] Mỗi recipient/purpose/operation có output contract đã duyệt.
- [ ] Test oracle độc lập với chính implementation bị kiểm thử.
- [ ] Test ở cả success, error, retry và asynchronous paths.
- [ ] Negative assertions kiểm tra field bị cấm không tồn tại.
- [ ] Positive assertions xác nhận dữ liệu cần còn dùng được.
- [ ] Actor A/B, tenant A/B, assigned/unassigned được kiểm thử.
- [ ] Masking/redaction áp trước khi output rời server boundary.
- [ ] Raw không nằm trong SSR, hydration, DOM/copy ngoài quyền.
- [ ] API headers, redirect, filename và metadata được kiểm tra.
- [ ] GraphQL/gRPC/WebSocket/search được test nếu có.
- [ ] Log, APM, tracing và SQL bind parameters thuộc scope được quan sát.
- [ ] Có sink activation checks để tránh PASS giả.
- [ ] Event, retry, DLQ và replay có contract tests.
- [ ] ETL staging, warehouse và BI không nhận raw ngoài nhu cầu.
- [ ] CSV/XLSX/PDF/ZIP và hidden content được kiểm tra theo định dạng.
- [ ] Free text có synthetic edge cases, không dựa hoàn toàn vào regex.
- [ ] Encoding/nested/Unicode và truncated values được xem xét.
- [ ] Aggregate có small-group, differencing và contributor tests.
- [ ] Token/hash được đánh giá về linkability và permission.
- [ ] AI retriever, prompt builder và tool gateway có scope tests.
- [ ] Cache/search index không bypass quyền mới.
- [ ] Backup/restore và old event replay không tái phơi dữ liệu.
- [ ] Retention/deletion bao phủ original và known copies.
- [ ] Non-production ưu tiên synthetic; CI artifacts có cleanup.
- [ ] Không lưu raw payload thật trong failure report.
- [ ] Thêm field/serializer/SDK/provider kích hoạt re-review.
- [ ] CI gates block theo risk policy, không auto-update snapshot.
- [ ] False negatives/false positives được phân tích có ground truth.
- [ ] Coverage được đo theo field, actor, sink, purpose và format.
- [ ] Có review cho unobserved sinks và runtime configuration drift.
- [ ] Nếu có sự cố cũ, test chống tái diễn được bổ sung.
- [ ] Báo cáo chỉ khẳng định những điều đã được kiểm chứng.

**Ghi nhớ:** **Kiểm thử không lộ dữ liệu** phải kết hợp **data classification, purpose–field–recipient policy, server-side masking/redaction/omission, record-level authorization, kiểm thử đầu ra và quan sát toàn bộ các sink liên quan**. Dùng synthetic markers, exact contracts, negative assertions, error/retry tests và evidence an toàn. Đừng đồng nhất “không thấy bản rõ ở UI” với “không còn rò rỉ”: **logs, events, exports, AI, cache, backup và bản sao ngoài hệ thống** cần được kiểm tra theo phạm vi và vòng đời. Kết quả PASS chỉ có ý nghĩa khi đã biết **điểm quan sát, policy version, dữ liệu thử, coverage và giới hạn chưa kiểm chứng**.
