# Quản lý payload mẫu, snapshot và golden file có xem xét

> **Chương:** Dữ liệu và hợp đồng  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Ngữ cảnh:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **payload mẫu** (input/output example), **fixture**, **snapshot**, **golden file** và **assertion/oracle** trong kiểm thử tích hợp.
2. Chọn dữ liệu nào cần lưu thành golden file, dữ liệu nào nên kiểm tra bằng assertion riêng, và phần nào không nên đưa vào snapshot.
3. So sánh JSON theo **ngữ nghĩa hợp đồng** mà không che giấu việc mất trường, đổi kiểu, thay `null` thành không có trường hay thay thứ tự mảng có ý nghĩa.
4. Thiết kế các snapshot ổn định đối với UUID, thời gian, port động, database-generated ID và dữ liệu bất đồng bộ, mà không làm giảm độ nhạy phát hiện hồi quy.
5. Tạo ví dụ JUnit 5/Spring MVC đọc golden file từ test resources và kiểm tra dữ liệu thật đi qua API; phân biệt kiểm thử web contract với kiểm thử PostgreSQL/Kafka tích hợp.
6. Thiết lập quy trình **review có người chịu trách nhiệm** đối với thay đổi golden: phân tích diff, đối chiếu requirement/contract version, phê duyệt và lưu dấu vết.
7. Ngăn hiện tượng “approve all snapshots” vô thức, che giấu lỗi do schema/API/event đổi hoặc fixture không được cô lập.
8. Áp dụng kiểm soát dữ liệu nhạy cảm, kích thước file, quy ước đặt tên và quy trình CI để bảo trì bộ test lâu dài.

## 1. Vì sao payload mẫu và golden file dễ tạo cảm giác an toàn giả?

Giả sử một dịch vụ Orders tiếp nhận `POST /orders` và trả:

```json
{
  "orderId": "b93b8e7a-0e59-4111-bc49-64dcad1ab303",
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

Lần chạy đầu, người viết test lưu nguyên response vào file `order-success.json` và dùng nó làm expected JSON cho các lượt sau. Lượt tiếp theo, API đổi `status` từ `ACCEPTED` sang `CREATED`, thêm `discount` hoặc trả thiếu `currency`. Snapshot test báo khác biệt.

**Khác biệt không tự trả lời “đây là bug hay thay đổi hợp lệ”.** Người review phải đối chiếu hợp đồng và yêu cầu nghiệp vụ. Nếu cập nhật golden file bằng cách chép thẳng output hiện tại rồi cho CI xanh, test có thể ghi nhận bug làm chuẩn mới.

Ngược lại, nếu snapshot chứa `orderId` sinh ngẫu nhiên, `createdAt` theo đồng hồ thực, mapped port của Testcontainers hoặc header thay đổi từng lần gọi, test báo lỗi liên tục dù hành vi nghiệp vụ không đổi. Người bảo trì có thể bắt đầu bỏ qua mọi diff — chính điều đó biến golden thành “ảnh chụp để trang trí” thay vì oracle có giá trị.

**Nguyên tắc trung tâm:** Golden file là **kỳ vọng đã được xem xét**, không phải “output gần nhất đã từng chạy”. Một cập nhật golden phải đi kèm lý do thay đổi kỳ vọng.

### Đường kiểm chứng trong module integration test

```mermaid
flowchart LR
    REQ["Requirement / API-event contract"] --> GOLD["Golden file được review"]
    REQ --> CASE["Test scenario + fixture"]
    CASE --> APP["API / service / DB / messaging thực"]
    APP --> OBS["Observed payload + side effects"]
    GOLD --> CMP["Comparator theo chính sách"]
    OBS --> CMP
    CMP --> RESULT["PASS hoặc diff cần phân tích"]
```

Golden trả lời **payload có còn đúng định dạng và giá trị hợp đồng?**; assertions tích hợp khác trả lời **transaction có commit, API có gọi dependency, broker có nhận event hay không?**. Không nên thay các assertions đó bằng một file JSON đẹp.

## 2. Thuật ngữ phải phân biệt

| Thuật ngữ | Là gì? | Ví dụ | Điều cần thận trọng |
|---|---|---|---|
| **Payload mẫu** | Ví dụ cấu trúc dữ liệu trên một boundary | JSON request/response HTTP, event JSON/Avro | Có thể minh họa mà chưa là oracle |
| **Fixture** | Tiền điều kiện của test, có thể gồm nhiều resource | Sản phẩm tồn kho, stub response, request ID | Dữ liệu thuộc scenario nào, sống bao lâu |
| **Snapshot** | Bản ghi trạng thái/đầu ra ở một thời điểm hoặc kết quả chuẩn hóa | Body JSON của response, tree representation | Nếu chụp quá rộng sẽ nhiễu thay đổi |
| **Golden file** | File expected output/snapshot **đã được review và chấp nhận** | `orders/v2/created-response.json` | Không cập nhật tự động không có review |
| **Test oracle** | Tiêu chí xác định kết quả đúng/sai | `201`, tổng tiền đúng, đúng một order/outbox | Snapshot chỉ là **một phần** oracle |
| **Contract** | Cam kết tại boundary giữa hai hệ thống/lớp | OpenAPI, JSON Schema, event schema, HTTP status | Có thể có nhiều phiên bản được hỗ trợ |
| **Baseline** | Trạng thái so sánh được phê duyệt cho một scenario | Golden v2 ở commit hiện tại | Không nhất thiết là output của bản production gần nhất |

Trong một số dự án, từ `snapshot` còn chỉ **snapshot database** hoặc backup toàn database. Bài này nói chủ yếu về **snapshot testing** (ghi expected output cho test), không mặc định là sao chụp dữ liệu DB ở cấp filesystem. Khi bàn về migration, có thể dùng một DB fixture legacy có schema/version rõ ràng, nhưng nó cần một quy trình kiểm thử khác.

### Ba cách dùng file JSON trong cùng scenario

```text
fixtures/http/orders/v2/create-request.json     # Input cho request
fixtures/http/inventory/available.json          # Stub response của provider
golden/http/orders/v2/created-response.json     # Expected response đã review
```

Các đường dẫn này là **gợi ý tổ chức project**, không phải yêu cầu tạo thêm file trong nhiệm vụ soạn bài hiện tại. Đặt cả ba file trong một thư mục `snapshots` mà không phân biệt vai trò rất dễ dẫn tới cập nhật nhầm input/stub/expected cùng lúc.

## 3. Thiết kế oracle trước khi chọn snapshot

Với tình huống “tạo đơn hợp lệ”, một test mạnh thường gồm nhiều loại oracle:

| Loại oracle | Cần chứng minh | Kỹ thuật |
|---|---|---|
| HTTP status/header | API trả `201`, Content-Type/hợp đồng lỗi đúng | Assert status và header trực tiếp |
| Payload shape/content | `status`, `currency`, `total.amount` đúng; không mất field | JSON golden/JSON Schema + assertions |
| Giá trị sinh động | `orderId` là UUID hợp lệ và liên hệ đúng row DB | Parse UUID, kiểm tra liên kết |
| Persistence | Có đúng một order với dữ liệu business chính xác | JDBC/repository trên PostgreSQL thật |
| Atomicity | Order và outbox cùng commit hoặc cùng rollback | Failure injection trước commit và query DB |
| Messaging | Event đúng schema đã được gửi/nhận qua broker | Kafka Testcontainers, serializer, consumer-side observation |
| Idempotency | Request/event trùng không tạo tác dụng phụ lặp | Replay cùng ID trong scenario, assert side effects |

**Một snapshot response không tự chứng minh** status, commit, outbox, broker acks, transaction isolation hoặc logic consumer. Một ví dụ unit test với service mock có thể trả đúng toàn bộ golden response mà không hề có hàng nào được ghi trong database.

### Đừng ghi kỳ vọng theo output sai rồi so khớp chính nó

Test anti-pattern:

```java
String actual = http.getForObject("/orders/123", String.class);
Files.writeString(expectedPath, actual);
assertThat(Files.readString(expectedPath)).isEqualTo(actual);
```

Đoạn trên **luôn tự tạo expected bằng actual ngay trong lần test**, nên mất giá trị phát hiện hồi quy. Test không được cập nhật golden trong nhánh kiểm thử bình thường. Nếu tool hỗ trợ chế độ `updateSnapshots`, chỉ chạy nó trong quy trình tạo candidate thay đổi được review và không bật trong gate CI.

## 4. Chọn phạm vi snapshot: nhỏ đủ ổn định, lớn đủ phát hiện lỗi

Một golden hợp lý là payload ở **một boundary có contract rõ ràng**:

- JSON response của API sau khi đã tách những field volatile ra để assert riêng.
- Event payload theo phiên bản producer/consumer.
- JSON của outbound HTTP request tới provider stub nếu mục tiêu là request formation.
- Kết quả một truy vấn có sắp xếp và loại bỏ những field không thuộc hợp đồng.

Tránh snapshot cả Spring application context, stack trace đầy đủ, log ngẫu nhiên, tất cả hàng của DB hoặc toàn bộ response headers mà không xác định field nào đáng tin. Những snapshot quá rộng thường có chi phí review cao hơn khả năng phát hiện bug.

### Ba mức so sánh

| Mức so sánh | Bắt lỗi gì? | Thường phù hợp khi | Nguy cơ |
|---|---|---|---|
| **Byte-for-byte** | Khoảng trắng, xuống dòng, field order, encoding | Chữ ký số, canonical wire format, file export có yêu cầu chính xác | Diff nhiễu nếu serialization không cam kết field order |
| **JSON semantic equality** | Thiếu/thừa field, khác type/value, thứ tự mảng | HTTP JSON response/event, khi object field order không quan trọng | Không phát hiện khác formatting nếu format thực sự là contract |
| **Partial assertions + schema** | Field/ràng buộc cốt lõi, allow optional fields theo schema | Payload rất lớn, tiến hóa có kiểm soát | Có thể bỏ sót field bất ngờ hoặc bị xóa nếu kiểm tra quá lỏng |

**JSON object key order** thông thường không mang nghĩa hợp đồng; một phép so sánh `JsonNode.equals` của Jackson không phụ thuộc thứ tự field trong object. **JSON array order** vẫn có ý nghĩa nếu API trả một danh sách được xếp theo ngày hoặc mức ưu tiên; không nên tự sort tất cả mảng trước khi so sánh.

### Ví dụ một golden có ý nghĩa

Input fixture:

```json
{
  "requestId": "req-fixture-001",
  "sku": "BOOK-001",
  "quantity": 2
}
```

Expected body (chỉ cho các field đã ổn định):

```json
{
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

Nếu response thật còn có `orderId`, `createdAt`, các field đó **không được âm thầm bỏ qua**. Chọn cách xử lý: (a) assert riêng dạng/quan hệ, (b) xóa **có kiểm soát** khỏi một bản copy trước khi so sánh golden, và (c) kiểm tra danh sách field được phép để phát hiện thừa/thiếu bất ngờ. Không xóa cả `total` chỉ vì nó đôi khi thay đổi: đó là business outcome quan trọng.

## 5. Quy tắc chọn dữ liệu mẫu đại diện

Một bộ payload mẫu tốt phải đáp ứng đúng **requirement và phân lớp dữ liệu**:

| Trường hợp | Payload/fixture | Câu hỏi test |
|---|---|---|
| Hợp lệ tối thiểu | Chỉ field bắt buộc | Service có chấp nhận request hợp đồng tối thiểu? |
| Hợp lệ đầy đủ | Có optional fields hợp lệ | Server có giữ và xử lý đúng field tùy chọn? |
| Thiếu field | Không có key `quantity` | Validation/error contract thế nào? |
| Explicit null | `"quantity": null` | Có khác với field vắng mặt không? |
| Sai type | `"quantity": "two"` | Jackson/conversion phản ứng ra sao? |
| Enum lạ | `"currency": "XYZ"` | Có từ chối giá trị không hỗ trợ? |
| Biên hợp lệ | `quantity=1` hoặc cận trên đã xác nhận | Đúng chính sách giới hạn |
| Biên không hợp lệ | `quantity=0` hoặc vượt cận | Có từ chối và không side effect? |
| Legacy | API/event payload ở schema v1 đã phát hành | Hệ thống còn cam kết chấp nhận v1? |
| Error upstream | Provider trả `404`/`429`/`503` | Retry/error mapping có đúng? |
| Unicode | SKU/tên chứa dấu/ký tự hợp lệ | Encoding và JSON serialization đúng? |

Đừng tự chọn cận trên hoặc enum từ cảm giác thông thường. Giá trị phải bám theo **hợp đồng và revision yêu cầu**. Một fixture `quantity=1000` không chứng minh vượt giới hạn nếu hệ thống không hề quy định giới hạn đó.

### Input động và golden tĩnh không nhất thiết mâu thuẫn

Để tránh va chạm request ID giữa các CI jobs, request thực có thể dùng `UUID.randomUUID()`. Golden vẫn có thể kiểm tra payload ổn định sau khi tách dynamic fields và assert riêng mối liên hệ. Nhưng **không bao giờ normalize request ID trong assertion idempotency đến mức không còn phát hiện được ID bị trả sai**.

## 6. Cấu trúc lưu trữ và tên file để reviewer hiểu được ý nghĩa

Một cấu trúc mẫu (không tạo ra file nào trong lượt soạn bài này):

```text
src/test/resources/
  fixtures/
    http/
      orders/
        v1/create-minimal.json
        v2/create-valid-vnd.json
        v2/create-with-null-currency.json
    provider/
      inventory/available-200.json
      inventory/unavailable-200.json
      inventory/upstream-503.json
    events/
      order-created/v1/valid.json
      order-created/v2/valid.json
  golden/
    http/
      orders/v2/create-accepted-body.json
      orders/v2/invalid-quantity-error.json
    events/
      order-created/v2/serialized-payload.json
    exports/
      orders/v2/daily-summary.csv
```

**Quy tắc đặt tên:**

1. Tên phản ánh `boundary + version + scenario + vai trò`, không dùng `response1.json`.
2. Một golden nên có **test owner/requirement** rõ qua test name hoặc tài liệu cạnh test.
3. Phân biệt `fixture request` với `golden expected response` để tránh cập nhật cùng lúc mà không chủ ý.
4. Giữ payload legacy riêng để kiểm tra backward compatibility; đừng ghi đè v1 bằng v2.
5. Chỉ commit **dữ liệu tổng hợp** hoặc đã được làm sạch theo chính sách; không commit token, cookie phiên, email/địa chỉ người thật, raw production dumps.

### Có nên đưa version vào tên golden?

Nên khi contract có version thật (API v1/v2, event schema v1/v2). Không cần tăng `golden-v127` mỗi lần thay whitespace hoặc assertion nội bộ; version của file expected không phải thay thế version chính thức của contract. Nếu code và schema vẫn cùng version nhưng requirement đổi, hãy giữ ID/revision thay đổi trong PR/traceability để reviewer biết vì sao baseline mới hợp lệ.

## 7. Tính xác định: nguồn gây nhiễu và chính sách chuẩn hóa

Trong integration tests, nhiều giá trị thay đổi nhưng không mang nghĩa nghiệp vụ đối với **một scenario cụ thể**:

| Giá trị | Vì sao thay đổi? | Giải pháp đúng phạm vi |
|---|---|---|
| `orderId` UUID mới | Database/service cấp ID | Assert UUID hợp lệ + quan hệ đúng; normalize bản copy nếu chỉ so stable body |
| `createdAt` | System clock | Inject `Clock` cố định, hoặc assert khoảng thời gian hợp lệ |
| `requestId` | Fixture riêng cho mỗi test/CI job | Assert echo/correlation khớp input, không bỏ hết so sánh |
| PostgreSQL mapped port | Testcontainers cấp động | Không đưa JDBC URL/port vào response golden |
| `traceId`/`spanId` | Observability middleware | Assert format/propagation riêng nếu thuộc contract |
| Thứ tự row SQL | Không có `ORDER BY` | Query có ordering rõ, hoặc so collection như set khi domain nói unordered |
| Thứ tự event bất đồng bộ | Scheduler, partitions, consumer concurrency | Correlate theo event ID; chỉ sort nếu contract không yêu cầu thứ tự |
| Giá trị tiền/tỷ giá | Dữ liệu tham chiếu hoặc service ngoài | Khóa fixture theo revision/quy tắc; không bỏ kiểm tra amount |
| Localized message | Locale/profile | Đặt locale cụ thể hoặc assert error code ổn định theo contract |

### Không phải field động nào cũng được xóa

Một `createdAt` có thể là field bảo đảm **thời gian tạo chính xác** hoặc event ordering. Trong tình huống ấy, việc xóa `createdAt` trước so sánh làm mất chính bằng chứng cần kiểm tra. Tốt hơn có thể dùng `Clock.fixed(...)`, kiểm tra instant cụ thể hoặc xác nhận thời gian nằm trong khoảng được cho phép.

**Quy tắc reviewer:** với mỗi field được bỏ qua/normalize, test phải giải thích **vì sao field ấy không phải oracle của scenario này**, và nếu quan trọng ở scenario khác thì chỉ ra test riêng.

## 8. Chọn comparator JSON không làm sai hợp đồng

Hai payload:

```json
{"status":"ACCEPTED","total":{"amount":250000,"currency":"VND"}}
```

và:

```json
{
  "total": {"currency":"VND","amount":250000},
  "status":"ACCEPTED"
}
```

thường tương đương **theo JSON object semantics**, dù khác thứ tự field/whitespace. Nhưng các thay đổi sau **không** nên bị một comparator quá lỏng bỏ qua:

- `"amount": 250000` thành `"amount": "250000"` (number thành string).
- `"currency": "VND"` thành `"currency": null`.
- Field `currency` bị xóa.
- Có thêm field `debugSecret` hoặc dữ liệu nhạy cảm bị vô tình xuất ra.
- Mảng `lineItems` bị đảo vị trí khi API quy định thứ tự.
- `250000` thành `250000.01` trong contract dùng số tiền nguyên.

### Ba nguyên tắc comparator

1. **Strict về field/type/value** ở phần đang kiểm chứng; chỉ bỏ qua object key order và format nếu contract không quan tâm.
2. **Kiểm tra metadata quan trọng riêng:** HTTP status, Content-Type, business key, event schema version, correlation ID.
3. **Canonicalization có thể kiểm toán:** chuẩn hóa **bản copy** của observed payload và expected payload theo cùng quy tắc, không sửa dữ liệu thật hoặc golden trong test run.

Một phép so sánh exact text là phù hợp với file CSV export có thứ tự cột/newline là contract, nhưng quá nhạy đối với JSON thông thường nếu serializer đổi thứ tự field mà không đổi nghĩa. Ngược lại, một phép “contains subset” có thể bỏ qua field sai hoặc field thừa, nên phải có lý do hợp đồng cho lựa chọn đó.

## 9. JUnit 5: đọc golden JSON từ classpath và so sánh có chủ đích

Đầu tiên hãy minh họa cách so sánh **đọc-only** từ test resources. Giả sử classpath có `golden/http/orders/v2/create-accepted-body.json` với nội dung đã được review:

```json
{
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

File không có `orderId` vì ID này được kiểm tra riêng. Test chỉ loại **đúng field đó** khỏi bản copy response; toàn bộ field khác vẫn bị so sánh strict. Không viết expected dựa theo actual.

### Helper đọc golden và so sánh JSON tree

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;
import static org.assertj.core.api.Assertions.assertThat;

final class GoldenJson {
    private GoldenJson() {}

    static JsonNode load(ObjectMapper mapper, String resource)
            throws IOException {
        try (InputStream in = Objects.requireNonNull(
                GoldenJson.class.getClassLoader()
                    .getResourceAsStream(resource),
                "Missing golden file: " + resource)) {
            return mapper.readTree(in);
        }
    }

    static void assertBodyWithoutGeneratedOrderId(
            ObjectMapper mapper,
            String responseBody,
            String resource) throws IOException {
        JsonNode parsed = mapper.readTree(responseBody);
        assertThat(parsed.isObject()).isTrue();

        ObjectNode actual = (ObjectNode) parsed;
        JsonNode id = actual.get("orderId");
        assertThat(id).isNotNull();
        assertThat(id.isTextual()).isTrue();
        // Không bỏ qua ID: kiểm tra định dạng và quan hệ với DB ở caller.
        java.util.UUID.fromString(id.asText());

        ObjectNode stable = actual.deepCopy();
        stable.remove("orderId");

        JsonNode expected = load(mapper, resource);
        assertThat(stable)
            .as("JSON body must match reviewed golden: " + resource)
            .isEqualTo(expected);
    }
}
```

**Tính chất của comparator:**

- `JsonNode.equals` so sánh cấu trúc và giá trị, không so khoảng trắng/thứ tự field của JSON object; các mảng vẫn cần đúng thứ tự.
- Phần `orderId` bị tách ra phải có kiểu string và parse được thành UUID; caller tiếp tục xác minh ID khớp database.
- **Field thừa không được bỏ qua:** nếu body có `debugSecret`, bản copy vẫn chứa nó và không bằng golden.
- **Field thiếu bị bắt:** nếu response mất `total.currency`, phép so sánh fail.
- Không có hành động tạo/sửa file golden khi chạy test.

Đây là helper minh họa, cần dependency Jackson/AssertJ/JUnit của dự án. Với JSON số, hành vi numeric equality còn phụ thuộc biểu diễn số và cấu hình deserialization; nếu contract yêu cầu phân biệt số nguyên, số thập phân hoặc sai số, hãy thêm assertion kiểu/giá trị phù hợp, không suy ra comparator chung luôn xử lý mọi trường hợp số theo chính sách nghiệp vụ.

### Không normalize quá mức

Sai lầm thường gặp:

```java
// Anti-pattern: xóa mọi field thay đổi cho đến khi không còn gì để so.
actual.remove("orderId");
actual.remove("status");
actual.remove("total");
actual.remove("currency");
// Assertion còn lại gần như không thể bắt lỗi nghiệp vụ.
```

Nếu `status` thay đổi do yêu cầu, phải thay expected sau review; nếu `total.amount` thay đổi do logic tính giá, test phải phát hiện. Normalize chỉ là **công cụ khử nhiễu có lý do**, không phải cách chữa test thất bại bằng việc bỏ yêu cầu.

## 10. Tích hợp HTTP → Spring → PostgreSQL và kiểm tra golden

Ví dụ sau mở **Spring Boot server ở cổng động**, dùng PostgreSQL Testcontainers và gửi request qua `TestRestTemplate`. Nó kiểm tra response golden đã review **và** dữ liệu đã commit, tránh sai lầm “payload đẹp nhưng persistence không xảy ra”.

**Hợp đồng giả định cho ví dụ:**

- `POST /orders` nhận `requestId`, `sku`, `quantity`.
- SKU test có `unit_price=125000`, `currency=VND`.
- Với quantity = 2, body trả `orderId` sinh ngẫu nhiên, `status=ACCEPTED`, `total.amount=250000` và `total.currency=VND`.
- Migration tạo `products(sku,status,unit_price,currency)`, `orders(id,request_id,sku,quantity)`, `outbox_events(aggregate_id,event_type)`.
- Các dependency ngoài như Inventory HTTP API được stub theo hợp đồng hoặc cấu hình test phù hợp; không mock `OrderService` và repository.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.io.IOException;
import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiGoldenIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void acceptedOrderMatchesGoldenAndPersists()
            throws IOException {
        String suffix = UUID.randomUUID().toString();
        String sku = "BOOK-" + suffix;
        String requestId = "it-" + suffix;

        // Given: chỉ seed dữ liệu parent/reference đã commit.
        jdbc.update(
            "INSERT INTO products(sku,status,unit_price,currency) " +
            "VALUES (?,?,?,?)",
            sku, "ACTIVE", 125000, "VND");

        // When: đi qua HTTP server và application service thực.
        ResponseEntity<String> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId,
                   "sku", sku,
                   "quantity", 2),
            String.class);

        // Then: HTTP contract + reviewed golden body.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getHeaders().getContentType())
            .isNotNull()
            .satisfies(mediaType ->
                assertThat(mediaType.isCompatibleWith(
                    MediaType.APPLICATION_JSON)).isTrue());

        String body = response.getBody();
        assertThat(body).isNotBlank();
        GoldenJson.assertBodyWithoutGeneratedOrderId(
            mapper, body,
            "golden/http/orders/v2/create-accepted-body.json");

        JsonNode json = mapper.readTree(body);
        UUID orderId = UUID.fromString(
            json.path("orderId").asText());

        // Oracle độc lập: ID trong response gắn đúng row đã commit.
        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id=? AND request_id=? AND sku=? AND quantity=?",
            Long.class, orderId, requestId, sku, 2);
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id=? AND event_type=?",
            Long.class, orderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1L);
        assertThat(outboxCount).isEqualTo(1L);
    }
}
```

**Lưu ý để chạy thật:** Đây là mã minh họa, không phải bài đã được compile/test trên một repository cụ thể. Dự án cần Spring Boot Test/JDBC, Jackson, AssertJ, JUnit Jupiter, PostgreSQL JDBC driver, Testcontainers và Docker-compatible runtime; phải có application/controller/service/schema migrations/fixture thực sự phù hợp. File golden nêu ở trên phải tồn tại trong **test resources của dự án**, được review trước khi test chạy. Trong nhiệm vụ biên soạn bài này không tạo các file ví dụ ấy.

### Ranh giới mà bài test chứng minh

| Thành phần | Có trong luồng? | Bằng chứng |
|---|---|---|
| HTTP socket đến Spring Boot | Có | `RANDOM_PORT` và `TestRestTemplate` |
| Jackson/Spring MVC/controller | Có | Body request/response đi qua web layer |
| OrderService và repository thật | Có **nếu không bị bean override** | DB row sau request |
| PostgreSQL | Có | Testcontainers + migrations + JDBC query |
| Outbox write | Có trong happy path | Row liên kết `aggregate_id` |
| Inventory provider thật | Chưa khẳng định | Phải nêu rõ stub hoặc real endpoint đã chọn |
| Kafka broker/consumer | **Chưa được chứng minh** | Outbox row không đồng nghĩa Kafka publish |

Một happy path có order và outbox không chứng minh **rollback khi outbox insert thất bại**. Muốn kiểm tra atomicity, cần tạo failure **trong cùng database transaction trước commit** rồi xác minh không còn partial rows. Nếu ứng dụng có publisher nền tiêu thụ outbox ngay sau commit, cần đồng bộ/điều chỉnh oracle theo mô hình outbox thật, không mặc định row còn mãi.

### Vì sao dùng `@DirtiesContext` trong ví dụ?

Spring TestContext có thể cache application context giữa các test classes, trong khi `static @Container` do JUnit Testcontainers extension quản lý theo vòng đời class. Nếu context cached tiếp tục dùng JDBC URL của container đã stop, các class kế tiếp có thể nhận `Connection refused`. `@DirtiesContext(AFTER_CLASS)` được dùng có chủ đích để tránh tái sử dụng context này sau khi class kết thúc. Trong suite lớn có thể thiết kế lifecycle container theo suite để tối ưu thời gian, thay vì đánh dấu mọi context dirty không cần thiết.

### Không lấy một golden làm toàn bộ assertion

Ngay cả khi full response khớp golden, JUnit vẫn cần kiểm tra status và database. Ngược lại, nếu test chỉ query DB mà không kiểm tra response shape, một thay đổi breaking của JSON contract vẫn có thể lọt. Các oracle **bổ sung** cho nhau.

## 11. Web slice và golden: có giá trị nhưng không chứng minh full integration

Nếu chỉ cần xác minh response mapping, dùng `@WebMvcTest` với service mock và payload mẫu là lựa chọn rẻ hơn. Ví dụ `OrderController` trả response từ `OrderService`:

```java
@WebMvcTest(OrderController.class)
class OrderControllerGoldenTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @MockitoBean OrderService service;

    @Test
    void mapsServiceResultToReviewedJson() throws Exception {
        UUID fixedId = UUID.fromString(
            "11111111-1111-4111-8111-111111111111");
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new CreateOrderResult(
                fixedId, "ACCEPTED", 250000, "VND"));

        String actual = mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"fixture-001",
                     "sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andReturn().getResponse().getContentAsString();

        JsonNode parsed = mapper.readTree(actual);
        assertThat(parsed.path("orderId").asText())
            .isEqualTo(fixedId.toString());

        GoldenJson.assertBodyWithoutGeneratedOrderId(
            mapper, actual,
            "golden/http/orders/v2/create-accepted-body.json");
    }
}
```

Đoạn này minh họa cấu trúc test, cần imports Spring MVC/Mockito và kiểu `CreateOrderResult` theo code thật. `@MockitoBean` có ở Spring Framework 6.2+; dự án Spring Boot cũ hơn thường dùng `@MockBean`. Nếu application có security, cần cấu hình authentication/CSRF test đúng, không vô hiệu hóa security rồi coi là đã kiểm chứng authorization.

**Kết luận đúng cho web slice:** controller/JSON serialization trả đúng payload khi service mock cung cấp một kết quả đã lập trình. **Kết luận không được phép:** đơn đã được ghi vào PostgreSQL hoặc event đã đến Kafka. Khi viết báo cáo, hãy nêu rõ service mock và database không thuộc đường thực thi.

## 12. Snapshot error response: ổn định nhưng không che giấu validation

Một golden error response có thể hữu ích khi API cam kết cùng một JSON error schema cho nhiều endpoint:

```json
{
  "code": "ORDER_INVALID_QUANTITY",
  "message": "Quantity must be at least 1",
  "details": {
    "field": "quantity",
    "rejectedValue": 0
  }
}
```

Hãy phân biệt:

- **HTTP status** (ví dụ `400`) phải được assert riêng; JSON body golden không chứa status của HTTP transport.
- **Error code** thường ổn định hơn message đã localize. Nếu message là contract, đặt locale cố định cho test; nếu không, tập trung code, field và schema.
- **Correlation ID** có thể là UUID động: assert định dạng và propagation, normalize có kiểm soát nếu nằm trong body.
- **Stack trace, exception class name, raw SQL** không nên lộ qua public error response; một golden mới xuất hiện những field ấy là **điểm cảnh báo cần review**, không phải chi tiết chấp nhận mặc định.
- Nếu request sai bị security filter từ chối trước validation, response có thể là `401/403` thay vì `400`; setup đúng principal/CSRF khi mục tiêu là validation.

Một error golden không được thay thế test **không phát sinh side effect**: khi API từ chối request invalid, vẫn cần kiểm tra không có order/outbox được commit nếu đó là invariant của hệ thống.

## 13. Golden event và khả năng tương thích messaging

Payload của Kafka không giống một response HTTP thông thường: ý nghĩa contract có thể nằm ở **topic, key, headers, schema ID, serializer và payload bytes**. Một golden chỉ lưu JSON body vẫn có thể bỏ sót lỗi event được gửi nhầm topic hoặc dùng sai Kafka key.

Giả sử `OrderCreated` v1 và v2 theo hợp đồng minh họa:

**Golden v1:**

```json
{
  "schemaVersion": 1,
  "eventId": "event-fixture-001",
  "orderId": "order-fixture-001",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

**Golden v2:**

```json
{
  "schemaVersion": 2,
  "eventId": "event-fixture-002",
  "orderId": "order-fixture-002",
  "currency": "VND",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

Hai file có chủ đích khác nhau. Khi producer chuyển sang v2, **đừng tự động thay thế v1 bằng v2** nếu consumer vẫn phải chấp nhận v1 trong giai đoạn tương thích.

### Chọn golden ở lớp nào?

| Lớp test | Golden/fixture | Chứng minh được | Chưa chứng minh |
|---|---|---|---|
| Serialization unit/JSON slice | Java event → JSON bytes/tree v2 | Mapper xuất đúng schema giả định | Kafka key, topic, broker, consumer |
| Producer adapter | Topic/key/headers + serialized value | Adapter chuẩn bị record đúng | Broker đã ack nếu chỉ mock producer |
| Kafka Testcontainers producer | Record thật được consumer test đọc | Producer/serializer/broker vận hành | Downstream consumer nghiệp vụ nếu không được kích hoạt |
| Kafka Testcontainers consumer | Raw event v1/v2 → listener thật | Deserializer/consumer và side effect theo fixture | API/outbox producer đã nối toàn luồng |
| HTTP → DB → outbox → Kafka → consumer | Message được sinh từ request và xử lý cuối luồng | Đường tích hợp đã quan sát trong môi trường test | Provider production/network failure modes chưa dựng |

Nếu dùng **Avro, Protobuf hoặc JSON Schema**, một file JSON pretty-print không thay thế được schema registry subject/version, wire framing hoặc binary serialization thực. Cần test ở format được sử dụng trên wire hoặc xác nhận compatibility bằng công cụ/schema policy tương ứng.

### Golden event khác data snapshot sau consumer

Một consumer có thể deserialize event đúng nhưng không ghi projection/notification vì transaction rollback hoặc idempotency bug. Do đó sau khi publish fixture v1/v2 qua Kafka Testcontainers cần **poll side effect theo event ID** với timeout:

```java
// Ví dụ assertion khi event thực đã được gửi qua Kafka test broker.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

Đoạn minh họa dùng Awaitility; cần repository/fixture thật. Nếu kiểm tra redelivery, phải xác nhận **lần giao lại đã được xử lý** rồi mới assert side effect logic không tăng. Một snapshot DB có một row ngay sau lần gửi đầu **không** chứng minh consumer đã xử lý lần thứ hai.

### Trường động trong event

Event ID, order ID, occurredAt có thể được sinh tự động. Hai chiến lược:

1. **Deterministic event factory** với `Clock.fixed(...)` và IDs test riêng trong serialization test để có golden chính xác.
2. **Real integration** tạo event động nhưng kiểm tra ID thuộc dạng/quan hệ hợp lệ, đối chiếu `orderId` trong event với row DB và so payload ổn định hoặc schema riêng.

Không chép event `eventId` cũ vào Kafka integration test chạy nhiều lần rồi vô tình kích hoạt deduplication của consumer; cùng event ID chỉ nên được dùng lại **trong scenario idempotency có chủ đích**.

## 14. Golden file và phiên bản contract: đừng cập nhật khi chưa rõ yêu cầu

Thay đổi payload có thể thuộc các nhóm:

| Loại thay đổi | Ví dụ | Cách xử lý expected |
|---|---|---|
| Thay đổi hợp lệ, tương thích | Thêm optional `discountCode` theo v2 contract | Review xem consumer cũ có chấp nhận; cập nhật golden v2 hoặc schema/optional assertion |
| Thay đổi breaking có version mới | Đổi `total.amount` từ number sang string ở API v3 | Tạo golden v3; giữ v2 nếu còn cam kết |
| Sửa bug | Trước đây tính thuế sai, giờ tính đúng | Đối chiếu rule; cập nhật expected với test chứng minh giá trị đúng |
| Hồi quy ngoài ý muốn | Field `currency` bị xóa khỏi JSON | **Không update golden**; sửa implementation |
| Thay đổi không thuộc contract | Thứ tự JSON keys thay đổi | Có thể không cần đổi golden nếu comparator semantic |
| Dữ liệu động gây nhiễu | `traceId` mỗi run khác nhau | Assert riêng, normalize có giới hạn |
| Provider ngoài đổi response | Inventory đổi field ở staging | Đối chiếu contract và quản lý tương thích; không “approve” theo output mới ngay |
| Schema DB migration | `orders.currency` thêm `NOT NULL` | Fixture và test migration cần cập nhật; không mặc định API golden phải đổi |

### Bốn trục version có thể lệch nhau

Một scenario có thể chạy PostgreSQL migrations tới V12, HTTP API v2, event `OrderCreated` v1 và requirement revision B. Đó là trạng thái hợp lý nếu hợp đồng/phương án triển khai định nghĩa như vậy.

```text
REQ-ORDER-01 revision B
        |
        +-- API v2 expected golden
        +-- DB migrations through V12
        +-- event schema v1/v2 compatibility fixtures
        +-- Order API integration test + Kafka consumer tests
```

Đừng đặt tên `v12` cho API golden chỉ vì DB migration đến V12. **Phiên bản API, event, database và requirement không buộc tăng cùng nhau**. Khi golden thay đổi, PR phải ghi rõ trục nào thật sự thay đổi.

### Khả năng tương thích là một yêu cầu, không phải giả định

Trước khi quyết định cho v1 golden thất bại sau khi v2 ra mắt, xác nhận:

- Client/consumer cũ có còn nằm trong thời hạn hỗ trợ không?
- Provider có thể triển khai trước consumer hoặc ngược lại không?
- Field mới là optional, nullable hay required?
- Serializer có bỏ qua unknown fields hoặc reject không?
- Có cơ chế version negotiation, endpoint riêng, schema registry compatibility mode?

Một JSON golden của event v1 không thể được cập nhật thành v2 rồi coi như đã chứng minh backward compatibility. Test phải **gửi raw v1 payload còn nguyên** qua consumer thật khi yêu cầu đó tồn tại.

## 15. Quy trình cập nhật golden file có review

Đây là trọng tâm của từ **“có xem xét”**: pipeline không được biến output mới thành chuẩn mới chỉ vì một lệnh update chạy thành công.

```mermaid
flowchart TD
    A["Test phát hiện diff"] --> B{"Payload changed for a valid requirement?"}
    B -->|"Không / chưa rõ"| C["Điều tra implementation, fixture, comparator"]
    C --> D["Sửa bug hoặc yêu cầu được xác nhận"]
    B -->|"Có"| E["Link requirement + contract version"]
    D --> E
    E --> F["Tạo candidate golden ở local, không auto-approve"]
    F --> G["Review diff + affected consumers + sensitive data"]
    G --> H{"Reviewer chấp thuận kỳ vọng mới?"}
    H -->|"Không"| C
    H -->|"Có"| I["Commit expected + test + schema/docs liên quan"]
    I --> J["CI chạy test đọc-only và báo cáo PASS"]
```

### Từng bước thực hành

1. **Ghi nhận failure:** test ID, expected path, actual payload, phần diff và môi trường (commit, API schema, DB image, profile).
2. **Phân loại thay đổi:** bug, requirement mới, schema evolution, dữ liệu động, lỗi fixture hoặc comparator.
3. **Tìm nguồn đúng:** OpenAPI/event schema, acceptance criteria, migration plan, client/consumer compatibility policy; không dùng output của một environment làm “nguồn chân lý” duy nhất.
4. **Sửa code hoặc fixture trước:** nếu khác biệt do bug, không động vào golden. Nếu expected cần thay đổi thật, ghi rõ quyết định.
5. **Tạo candidate expected** theo công cụ hỗ trợ ở môi trường local (không chạy trong CI gate); giữ diff tập trung.
6. **Review ở PR:** ít nhất người hiểu hợp đồng/nghiệp vụ phải xem các field thay đổi, loại giá trị/ý nghĩa và các client bị ảnh hưởng.
7. **Chạy lại test:** golden được đọc như expected bất biến; xác nhận cả negative cases và dữ liệu/side effects quan trọng.
8. **Lưu dấu vết:** PR hoặc commit nêu requirement ID, contract version, danh sách golden thay đổi và lý do.

### Mẫu diễn giải diff trong pull request

```text
Requirement: REQ-ORDER-04 revision C
Boundary: POST /orders API v2
Golden: golden/http/orders/v2/create-accepted-body.json
Change:
  - total.amount: 250000 -> 240000
  - total.currency: unchanged VND
Reason: khuyến mại 4% theo rule đã được phê duyệt
Fixture: BOOK-001 / quantity 2 / promotion P4
Compatibility: response schema không đổi kiểu; client cũ vẫn đọc number
Evidence:
  - API integration test PASS trên PostgreSQL
  - negative amount/discount tests PASS
Reviewer: domain/API owner xác nhận công thức và hiệu lực
Not proven: provider Inventory production / Kafka consumer
```

Tất cả ID/giá trị trong mẫu chỉ là ví dụ. Mục tiêu là reviewer **đọc diff theo ý nghĩa nghiệp vụ**, không chỉ “JSON khác hai dòng”.

### Quy tắc chặn “accept all”

- Không chạy chế độ update golden trong CI main/PR gate.
- Không tự động commit output của failing test làm expected.
- Không chấp nhận thay đổi hàng trăm golden do một script nếu không phân loại nguyên nhân theo nhóm.
- Không xóa assertion của field quan trọng chỉ để snapshot ổn định.
- Không cập nhật v1 khi requirement chỉ đổi v2.
- Nếu actual xuất hiện secrets/PII/stack trace, coi đó là **lỗi cần xử lý**, không thêm vào golden.

### Reviewer nên đọc gì?

| Nội dung review | Câu hỏi cụ thể |
|---|---|
| **Requirement/contract** | Giá trị mới có được chấp thuận hay không? |
| **Diff JSON** | Field nào thêm/xóa/đổi kiểu/nullability/giá trị? |
| **Behavioral oracle** | DB/event/HTTP status và các side effects có còn được assert độc lập? |
| **Compatibility** | Consumer v1, client mobile cũ hoặc đối tác có bị ảnh hưởng? |
| **Dữ liệu nhạy cảm** | Có token, cookie, email người thật, trace hoặc credential lọt vào file? |
| **Độ ổn định** | Có timestamp/UUID/port ngẫu nhiên không? Có normalize đúng phạm vi không? |
| **Khả năng bảo trì** | Snapshot có quá lớn, diff bị nhiễu, tên và version rõ không? |
| **Kiểm thử âm** | Các trường hợp lỗi có bị bỏ vì snapshot mới chỉ happy path không? |

Một thay đổi golden có thể là hành động sửa **kỳ vọng test**, nên cần mức review tương xứng với thay đổi production code. Với hợp đồng public, người chịu trách nhiệm API/consumer nên tham gia khi các field có thể breaking.

## 16. Tổ chức diff dễ đọc, không làm mờ lỗi quan trọng

### So JSON object theo cấu trúc

Khi expected và actual đều là JSON, báo cáo lỗi nên chỉ ra đường dẫn:

```text
Expected: $.total.currency = "VND"
Actual:   $.total.currency = null
Failure:  type/value mismatch at $.total.currency
```

Các thư viện như JSONassert, JsonUnit, AssertJ JSON support hoặc Jackson tree comparison có thể giúp so sánh và tạo diff. **Tùy chọn thư viện không thay cho policy**: cần quyết định có chấp nhận extra fields không, có quan tâm array order không, và field động nào được phép normalize.

Đặc biệt, chế độ so sánh “lenient” ở một số thư viện có thể bỏ qua field thừa hoặc khác thứ tự mảng. Nếu API contract yêu cầu **không có field ngoài schema**, hãy chọn strict behavior hoặc thêm assertion/schema validation để bắt extras.

### Sắp xếp tập kết quả đúng điều kiện

Một truy vấn `SELECT * FROM orders` không có `ORDER BY` **không có thứ tự được bảo đảm**. Nếu snapshot là danh sách các đơn hàng được sắp theo thời gian, SQL nên định nghĩa `ORDER BY created_at, id` và test nên kiểm tra đúng thứ tự ấy. Nếu contract thực sự định nghĩa tập không có thứ tự, so với tập có khóa unique hoặc sort **bản copy** theo stable key trước khi chụp golden.

**Không sort mảng lineItems vô điều kiện:** thứ tự item có thể là hợp đồng hiển thị hoặc thứ tự xử lý thanh toán.

### Khóa thời gian và định dạng

Nếu response có `occurredAt` và time zone, dùng một `Clock.fixed(...)` có injection thật hoặc assert ISO-8601/UTC theo contract. Một snapshot mặc định theo timezone của laptop rồi bị đổi ở CI là lỗi thiết lập test, không phải lý do bỏ kiểm tra thời gian.

```java
Clock testClock = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC);
// Inject vào component dùng Clock; không sửa system clock toàn JVM.
```

Nếu dữ liệu được tạo bởi PostgreSQL `CURRENT_TIMESTAMP` thay vì Clock của application, inject Java Clock **không kiểm soát được thời gian database**. Khi đó phải dùng chiến lược phù hợp: timestamp cố định trong fixture, dữ liệu có khoảng chấp nhận, hoặc thay nguồn thời gian ở lớp đúng; không mặc định mọi timestamp đều do cùng clock tạo.

## 17. Dữ liệu nhạy cảm, kích thước file và vòng đời retention

Snapshot có thể vô tình giữ nguyên PII, secret hoặc dữ liệu nội bộ từ môi trường live. Đây là rủi ro cả về bảo mật lẫn tính ổn định.

### Không nên commit

- Token `Authorization`, API keys, cookies/session IDs, client secrets.
- Email, số điện thoại, địa chỉ, dữ liệu thanh toán của khách hàng thật.
- Production database dumps hoặc response đầy đủ của người dùng thật.
- Stack traces chứa SQL/binding nhạy cảm hoặc đường dẫn hệ thống cá nhân.
- Nội dung quá lớn không liên quan đến oracle, khiến diff vô dụng.

### Thay bằng gì?

- **Synthetic fixture**: customer `customer-fixture-001`, SKU test có ý nghĩa, tài khoản giả trong namespace test.
- **Redaction trước khi ghi candidate** nếu buộc thu dữ liệu từ môi trường kiểm thử có thông tin nhạy cảm; xác nhận redaction không che trường đang kiểm chứng.
- **Structured assertions** trên token/ID thay vì ghi giá trị thực: kiểm tra header có dạng mong đợi, tính xác thực hoặc correlation nếu thuộc scope.
- **Test resources được version-control** cho golden nhỏ và có chủ đích; artifact CI lưu actual/diff trong phạm vi retention/permissions theo chính sách.

Khi một field nhạy cảm xuất hiện bất ngờ trong public response, test cần **fail** chứ không được “normalize rồi quên” để làm golden sạch. Việc loại field khỏi artifact và việc kiểm tra không leak dữ liệu là hai việc khác nhau: phải có assertion hoặc contract validation ngăn leak ở boundary.

### Khi nào nên tránh golden lớn?

Nếu payload hàng megabyte, chứa nhiều trường độc lập hoặc schema biến động thường xuyên, một file golden toàn phần có thể làm review khó. Hãy cân nhắc:

1. JSON Schema với constraints và assertions của các field nghiệp vụ chính.
2. Golden cho một projection ổn định: ví dụ phần public response, không phải toàn entity internal.
3. Một số golden nhỏ cho các dạng scenario có ý nghĩa thay vì một snapshot monolithic.
4. Contract tests ở provider/consumer boundary và integration tests cho side effect.

Đừng chuyển sang chỉ kiểm tra `response != null`. Mục tiêu là giảm **nhiễu**, không giảm khả năng phát hiện hồi quy.

## 18. CI: golden là input bất biến, actual là bằng chứng cần xử lý

Trong CI gate thông thường, test đọc golden đã commit từ repository, chạy application/dependency thật theo scope, thu actual payload và so sánh. CI **không** cập nhật golden để làm build xanh.

```mermaid
flowchart TD
    PR["Pull request + golden đã review"] --> BUILD["Compile / start test environment"]
    BUILD --> RUN["JUnit / Spring / Testcontainers"]
    RUN --> COMPARE["Compare actual với expected read-only"]
    COMPARE -->|"Bằng nhau"| PASS["PASS + test report"]
    COMPARE -->|"Khác nhau"| FAIL["FAIL + structured diff"]
    FAIL --> TRIAGE["Triage: bug, requirement, fixture, dynamic noise"]
    TRIAGE --> FIX["Code fix hoặc proposed golden change"]
    FIX --> REVIEW["Human review trong PR"]
    REVIEW --> PR
```

### Những điều cần có trong pipeline

| Khía cạnh | Cách kiểm soát |
|---|---|
| **Commit/code version** | Test và golden được lấy từ cùng revision đã checkout |
| **Java/build tool** | Dùng JDK/toolchain và Maven/Gradle wrapper phù hợp |
| **DB/broker** | Testcontainers với image version chủ đích và runtime container khả dụng |
| **Schema** | Migrations thật được áp dụng trước fixture, trừ bài kiểm tra nâng cấp schema |
| **Fixture** | Synthetic data, ID riêng cho test, không phụ thuộc thứ tự test khác |
| **Golden** | Chỉ đọc; thiếu file phải fail rõ, không tự generate |
| **Comparator** | Policy strict/semantic/normalization xác định trong test |
| **Report** | Class/method, expected path, semantic diff, status và DB/event oracle |
| **Dữ liệu nhạy cảm** | Actual/diff được redacted, artifact access và retention có kiểm soát |
| **Parallelism** | Namespace, topic/group, request ID, temporary files riêng |

Nếu dùng Maven Failsafe cho integration tests, ví dụ lệnh lọc một class trong project **đã cấu hình Failsafe**:

```bash
./mvnw "-Dit.test=OrderApiGoldenIT" verify
```

Nếu dự án dùng Gradle task `integrationTest` đã khai báo:

```bash
./gradlew integrationTest --tests "com.example.orders.OrderApiGoldenIT"
```

Đây chỉ là lệnh tham khảo, **không được chạy trong lượt viết tài liệu này**. Đường dẫn package/task/plugin thực tế thuộc cấu hình dự án. Với Maven `verify`, Surefire và các goals trước Failsafe vẫn có thể chạy; một filter Failsafe không đồng nghĩa toàn lệnh chỉ thực thi duy nhất một test. Luôn kiểm tra test reports để biết class/method được chọn thực sự chạy, không phải `0 tests` hoặc skipped.

### Khi thất bại, lưu bằng chứng gì?

Nên có:

```text
Test: OrderApiGoldenIT.acceptedOrderMatchesGoldenAndPersists
Boundary: POST /orders API v2
Golden: golden/http/orders/v2/create-accepted-body.json
Comparator: JSON semantic equality after explicitly removing orderId
Mismatch:
  $.total.currency expected "VND", observed null
Request correlation: it-... (test-generated; truncate/redact if needed)
DB state: 1 order committed, 1 outbox committed
Runtime: PostgreSQL test container + Spring profile test
Action: failure requires triage, not automatic golden update
```

Phần mô tả trên là **mẫu báo cáo**, không phải kết quả chạy test thật. Nếu actual chứa token hoặc PII, báo cáo chỉ giữ phần cần thiết và che giá trị nhạy cảm theo chính sách. Đừng in toàn bộ Authorization headers hay production payload để debug một JSON diff.

### Diff artifact có phải golden mới?

Không. Một file `actual.json` hoặc structured diff được CI đính kèm chỉ là **bằng chứng quan sát**. Nó không được xem là approved expected cho đến khi yêu cầu/hợp đồng được xác nhận, golden candidate được review và commit qua quy trình thay đổi.

## 19. Ma trận đã kiểm chứng và phần rủi ro còn lại

Các kỹ thuật snapshot/golden chỉ bao phủ **hình dạng và giá trị dữ liệu được so sánh**. Cần thể hiện các phần khác đã/chưa được kiểm tra để tránh tổng hợp sai coverage.

| Test | Dependency thật | Golden/fixture | Bằng chứng | Chưa được kiểm chứng |
|---|---|---|---|---|
| `@JsonTest` event v2 | Jackson mapper | Event v2 golden | JSON serialization theo cấu hình slice | Kafka wire format/broker/consumer |
| `@WebMvcTest` với service mock | MVC/controller | HTTP response golden | Routing và response mapping khi service mock trả kết quả | Nghiệp vụ, DB, provider |
| `@DataJpaTest` + PostgreSQL | Repository/JPA/PG | SQL/reference fixture | Mapping/query/constraint trong transaction test | HTTP/service orchestration, commit từ server |
| `@RestClientTest` + mock server | HTTP client adapter | Provider response fixture | Request/response mapping của adapter | Provider ngoài thực và network thật |
| `@SpringBootTest(RANDOM_PORT)` + PostgreSQL | HTTP, service, repository, DB | Reviewed response golden | HTTP + payload + DB rows đã commit | Kafka/Inventory nếu stub/vắng |
| Kafka Testcontainers + consumer thật | Broker/listener/DB side effect | Raw event v1/v2 fixture | Deserialize và processing theo event ID | API/outbox producer nếu gửi event bằng tay |
| HTTP → DB → Kafka → consumer | Các thành phần liên quan đều thật trong test | Payload golden và event oracle | Luồng business đã quan sát | Provider production, tải lớn, tình huống fail chưa được tạo |

### Tại sao hai golden tests PASS vẫn chưa nối được API và database?

Ví dụ `@WebMvcTest` mock service trả expected JSON, còn `@DataJpaTest` xác nhận repository query. Dù hai test đều PASS, `OrderService` thật có thể:

- Gọi sai repository hoặc quên ghi outbox.
- Bỏ qua điều kiện idempotency.
- Dùng transaction propagation sai làm commit một phần.
- Ánh xạ currency sai giữa HTTP DTO và entity.

Một integration test qua **public HTTP entry point** với service/repository/DB thật và oracle về dữ liệu đã commit là phép nối còn thiếu. Golden HTTP ở bài đó chỉ kiểm tra response; assertion DB mới xác nhận persistence.

### Khi nào golden toàn phần không thích hợp?

Một bảng báo cáo với hàng nghìn row và thứ tự không được cam kết có thể tốt hơn khi kiểm tra bằng SQL aggregate/invariants, một số row representative và schema assertion. Nếu quan trọng là tính đúng của phép tính tổng, một golden chụp mọi record dễ làm người review bỏ sót sai số. Chọn oracle sao cho **lỗi quan trọng hiển thị rõ**.

## 20. Những phản ví dụ cần nhận diện trong code review

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| `write(actual)` trước `assertEquals(expected, actual)` | Expected tự khớp actual, không phát hiện bug | Golden read-only trong test |
| Lệnh update snapshot chạy tự động ở CI | Một regression có thể được phê duyệt bằng máy | Candidate local + human PR review |
| Dùng production dump làm golden | PII/secrets, dữ liệu không ổn định, không rõ oracle | Synthetic fixture và contract-focused golden |
| Thêm tất cả fields vào ignore list sau mỗi failure | Test mất khả năng phát hiện hồi quy | Normalize duy nhất field volatile có lý do |
| Bỏ qua unknown fields trong response public | Có thể lộ field debug/secret hoặc breaking change | Strict JSON/schema và test negative |
| Sort mọi JSON arrays | Che lỗi thứ tự nghiệp vụ | Chỉ sort arrays được hợp đồng xác định unordered |
| So raw JSON string khi order keys không quan trọng | Diff nhiễu do serialization | Semantic JSON tree equality |
| Thay v1 golden bằng v2 | Mất regression test cho client/consumer cũ | Giữ golden từng version theo compatibility window |
| Dùng một event ID cố định cho mọi CI run | Consumer deduplication làm test xanh giả hoặc skip behavior | Event ID riêng; reuse chỉ cho scenario replay |
| Snapshot response rồi tuyên bố DB đã commit | HTTP body không chứng minh persistence | Query DB theo correlation/order ID sau request |
| Golden event JSON rồi tuyên bố Kafka hoạt động | Chưa test serializer/broker/listener | Kafka Testcontainers test với side effect |
| Không assert status/header | Body đúng nhưng `200` thay `201` vẫn PASS | Assert transport contract riêng |
| Golden quá lớn, thay đổi hàng nghìn dòng | Reviewer khó tìm thay đổi sai | Chia nhỏ theo contract/scenario và dùng projections |
| Golden chỉ có các field “dễ ổn định” | Bỏ các field nghiệp vụ quan trọng khỏi oracle | Assert giá trị business bằng golden hoặc assertion riêng |
| Chỉ test serialization của DTO v2 | Không chứng minh consumer hỗ trợ raw v1 | Giữ raw v1 payload và consumer integration test |

### Thay đổi golden đi kèm thay đổi production code có đáng nghi?

Không mặc định. Nếu yêu cầu thay đổi hợp lệ, cả implementation lẫn expected phải đổi. Tuy nhiên reviewer phải phân biệt:

- **Code mới đúng, golden mới đúng:** có yêu cầu/phê duyệt và bằng chứng.
- **Code mới sai, golden bị “đi theo” code:** test mất tác dụng.
- **Code cũ sai, golden cũ sai:** việc sửa cả hai phải có regression test phản ánh rule mới.
- **Golden đổi do nhiễu:** cần sửa fixture/comparator chứ không mặc định thay hợp đồng.

Vì vậy, golden diff là **một tín hiệu yêu cầu xem xét**, không phải thủ tục click Approve vô điều kiện.

## 21. Bài thực hành: review golden cho hệ thống Orders

**Bối cảnh:** Orders API v2 nhận `POST /orders`, kiểm tra Inventory, ghi `orders` và `outbox_events` trên PostgreSQL. Event `OrderCreated` v2 gửi qua Kafka. API cam kết:

- `status = ACCEPTED` khi đơn được tạo hợp lệ.
- `quantity=2`, đơn giá 125.000 VND ⇒ tổng 250.000 VND.
- `orderId` là UUID mới, trả về trong response và tương ứng với row DB.
- Nếu quantity không hợp lệ, trả HTTP `400`, không commit order/outbox.
- Event có `eventId` và `orderId` phù hợp, consumer không tạo thông báo lặp nếu event được giao lại.

### Nhiệm vụ A — Phân loại ba file

Cho ba file JSON:

```text
create-request.json:
  {"requestId":"req-demo","sku":"BOOK-001","quantity":2}

inventory-available.json:
  {"available":true}

create-response.json:
  {"status":"ACCEPTED","total":{"amount":250000,"currency":"VND"}}
```

Hãy chỉ ra file nào là input fixture, file nào là HTTP stub response và file nào là golden expected output. Đặt lại tên/đường dẫn theo boundary, version và mục đích.

**Gợi ý:** hai file đầu là dữ liệu điều kiện/thay thế provider; file cuối chỉ có thể là golden khi đã được review theo hợp đồng API v2.

### Nhiệm vụ B — Golden có trường động

Response thực:

```json
{
  "orderId": "84b6c3a2-e57c-4a08-b7e9-09e3b6fcb643",
  "status": "ACCEPTED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
```

Hãy viết assertion:

1. HTTP status đúng `201` và Content-Type hợp đồng.
2. `orderId` là UUID hợp lệ.
3. Body sau khi chỉ tách `orderId` khớp golden stable fields, không bỏ qua extra fields.
4. `orderId` liên kết đúng `orders.id` và `outbox_events.aggregate_id` đã commit.

**Không được:** xóa `status`/`total` khỏi bản so sánh hoặc tự cập nhật expected theo actual.

### Nhiệm vụ C — Review hai diff

**Diff 1:**

```text
$.total.amount
  expected: 250000
  actual:   240000
```

**Diff 2:**

```text
$.total.currency
  expected: "VND"
  actual:   null
```

Giả sử có một requirement revision mới quy định giảm giá 4% cho sản phẩm BOOK-001, nhưng **không hề thay đổi currency**.

Hãy kết luận: Diff 1 có thể là thay đổi hợp lệ **chỉ sau khi** xác nhận điều kiện khuyến mại/fixture và cách tính 4%; Diff 2 là dấu hiệu regression cần sửa, không được approve. Ghi lý do lên PR và thêm test âm cho currency null nếu hợp đồng yêu cầu.

### Nhiệm vụ D — Tương thích event

Producer v2 thêm `currency` vào event `OrderCreated`. Một client v1 vẫn nằm trong compatibility window.

1. Có được ghi đè `events/order-created/v1/valid.json` bằng v2 không?
2. Test nào chứng minh consumer mới chấp nhận raw v1 payload?
3. Một JSON golden v2 có chứng minh Kafka topic/key/headers đúng không?
4. Khi event có `occurredAt` động, nên inject `Clock` hay assert riêng? Trả lời theo contract thời gian.

**Gợi ý:** giữ v1 fixture; dùng raw v1 qua consumer test với Kafka Testcontainers; event JSON alone không kiểm chứng topic/key/broker; chọn clock/assert theo yêu cầu thật.

### Nhiệm vụ E — Thiết kế quy trình PR

Viết một mô tả PR ngắn gồm:

```text
Requirement/contract version:
Golden paths affected:
Changed fields and old -> new values:
Fixture scenarios:
Reason and compatibility impact:
Test evidence (HTTP, DB, Kafka if relevant):
Fields normalized/ignored and why:
Sensitive-data check:
Reviewer responsible for sign-off:
Residual risk:
```

**Điều kiện đạt:** reviewer có thể hiểu **vì sao expected thay đổi** mà không phải chạy code, có thể phân biệt bug với thay đổi hợp lệ, và thấy các phần rủi ro chưa được chứng minh.

## 22. Checklist review payload mẫu, snapshot và golden file

- [ ] Đã phân biệt fixture input, provider stub, snapshot actual và golden expected.
- [ ] Golden có nguồn hợp đồng/requirement và scenario rõ, không chỉ là output gần nhất.
- [ ] Tên file và đường dẫn gắn với boundary, version, behavior và vai trò.
- [ ] Có golden riêng cho các phiên bản API/event còn được cam kết hỗ trợ.
- [ ] Mỗi field bị normalize/bỏ qua có lý do và assertion riêng nếu cần.
- [ ] UUID/correlation ID, timestamp và port động không gây flaky hoặc bị bỏ qua sai.
- [ ] JSON comparator strict với những field/type/value và thứ tự mảng có ý nghĩa.
- [ ] Phân biệt field **vắng mặt**, `null` và giá trị sai kiểu theo contract.
- [ ] HTTP status, headers và validation được assert riêng khi cần.
- [ ] Không dùng raw pretty-print diff nếu object key order không thuộc contract.
- [ ] Không tự tạo/cập nhật golden trong đường chạy test hoặc CI gate bình thường.
- [ ] PR có diff tập trung, requirement ID, lý do và người review có thẩm quyền.
- [ ] Thay đổi breaking được kiểm tra về backward/forward compatibility.
- [ ] Golden event không được coi là bằng chứng đã publish/consume qua Kafka.
- [ ] Golden response không được coi là bằng chứng transaction đã commit.
- [ ] PostgreSQL/JPA tests dùng đúng database engine khi scope là SQL, constraint hoặc transaction.
- [ ] HTTP integration dùng public entry point, fixture riêng, DB query sau commit.
- [ ] Async consumer tests có event ID riêng, polling có giới hạn và oracle side effect.
- [ ] Snapshot không chứa secrets/PII, production dumps, stack trace nhạy cảm.
- [ ] Actual/diff artifacts của CI có quyền truy cập, redaction và retention phù hợp.
- [ ] CI thực thi đúng các tests (không 0 tests/skipped) và không tự approve snapshots.
- [ ] Review ghi rõ phần đã kiểm chứng và phần rủi ro ngoài scope còn lại.

## 23. Tổng kết

Quản lý payload mẫu, snapshot và golden file có xem xét là **quản lý những kỳ vọng được phép coi là đúng**, không chỉ là lưu JSON từ một lần test. Payload mẫu cung cấp dữ liệu đại diện, fixture dựng tiền điều kiện, snapshot ghi hình dạng đầu ra, còn golden được review đóng vai trò một phần oracle. **Golden chỉ đáng tin khi nó độc lập với output đang kiểm tra và được cập nhật qua phân tích hợp đồng, không qua nút “accept all”.**

Trong kiểm thử tích hợp, hãy kết hợp golden với assertions ở đúng ranh giới: Spring MVC/Jackson cho HTTP payload, PostgreSQL Testcontainers cho persistence và transaction, Kafka Testcontainers cho event producer/consumer, cùng fixture và ID độc lập để CI chạy lại ổn định. Kết quả cuối cùng cần trả lời được hai câu hỏi: **“Những giá trị nào đã được xác nhận là đúng?”** và **“Những tương tác nào vẫn chưa được kiểm chứng?”**.
