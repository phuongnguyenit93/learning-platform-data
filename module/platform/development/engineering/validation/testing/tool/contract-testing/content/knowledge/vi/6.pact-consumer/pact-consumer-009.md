# Kiểm thử xử lý mã lỗi và phản hồi không có dữ liệu

## 1. Mục tiêu và bối cảnh

Trong contract testing, một consumer có thể hoạt động tốt khi provider trả **200 OK với JSON đầy đủ**, nhưng lại thất bại khi nhận **404 Not Found**, **409 Conflict**, **503 Service Unavailable** hoặc một phản hồi thành công **không có body**. Những nhánh này thường quan trọng ngang nhánh thành công: checkout-service cần biết nên báo sản phẩm không tồn tại, thông báo hết hàng, thử lại có kiểm soát hay tiếp tục khi xóa thành công.

Bài thuộc chương **Pact consumer** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Trong phạm vi Java/Spring, Pact JVM, Pact Broker và Spring Cloud Contract, ta tập trung vào cách **consumer định nghĩa interaction lỗi/không dữ liệu, gọi client thật qua Pact mock server và xác minh hành vi xử lý**. Sau đó pact được provider verify trên dịch vụ thật, quản lý theo phiên bản và đưa vào CI/CD.

Tình huống xuyên suốt: **checkout-service** gọi **inventory-service**. Consumer có ba nhu cầu khác nhau:

- Tìm một SKU cụ thể: nếu không tồn tại, hiển thị “Không tìm thấy sản phẩm”.
- Liệt kê SKU theo kho: nếu không có phần tử nào, hiển thị danh sách rỗng hợp lệ.
- Hủy một reservation: nếu thành công và không có nội dung trả về, kết thúc thao tác mà không cố parse JSON.

Những trường hợp này đều có thể khiến ứng dụng “không có dữ liệu để hiển thị”, nhưng **không có cùng ngữ nghĩa HTTP**.

Sau bài học, bạn có thể:

1. Phân biệt 404, 200 với danh sách rỗng, 204 và các kiểu body rỗng/thiếu/null.
2. Chọn mã lỗi và error body theo điều consumer thật sự xử lý.
3. Viết Pact consumer interactions và JUnit 5 tests cho cả error path và no-content path.
4. Kiểm thử cách HTTP client Spring phân loại lỗi thay vì chỉ kiểm tra mock trả đúng status.
5. Xác định provider state, matcher và cách chuyển pact đến provider verification và Pact Broker.

## 2. Trạng thái HTTP và ý nghĩa nghiệp vụ không giống nhau

Khi API không trả bản ghi mong đợi, cần hỏi **request nhằm lấy một tài nguyên cụ thể hay một tập hợp**, và hành vi API đã được thỏa thuận là gì.

| Tình huống | Response mẫu | Ý nghĩa đối với consumer |
| --- | --- | --- |
| GET một SKU không tồn tại | **404 Not Found** và có thể có error body | Tài nguyên được hỏi không tồn tại theo API; có thể hiển thị lỗi có ngữ nghĩa. |
| GET danh sách SKU theo kho không có phần tử | **200 OK** với **[]** | Truy vấn thành công; kết quả là danh sách rỗng. |
| GET danh sách dạng envelope không có phần tử | **200 OK** với **{"items":[]}** | Truy vấn thành công; giữ nguyên cấu trúc envelope. |
| DELETE reservation thành công, không trả dữ liệu | **204 No Content** | Thao tác hoàn tất, không có response body để deserialize. |
| GET trả JSON literal **null** | **200 OK**, body **null** | Có body JSON với giá trị null; consumer phải biết cách xử lý. |
| GET trả 200 nhưng body không có byte nào | **200 OK**, body trống | Khác JSON null hoặc []; nếu API hứa JSON object thì đây là bất thường. |
| Request có cú pháp sai | **400 Bad Request** | Client gửi request không hợp lệ ở tầng cú pháp hoặc giao thức, tùy contract. |
| Request hợp lệ về cú pháp nhưng vi phạm quy tắc nghiệp vụ | **409 Conflict** hoặc **422 Unprocessable Content** theo API | Consumer cần đọc loại lỗi đã thỏa thuận, không tự giả định một mã duy nhất cho mọi API. |
| Phụ thuộc tạm thời không phục vụ được | **503 Service Unavailable** | Có thể cần hiển thị tình trạng tạm thời hoặc retry an toàn theo chính sách. |

**Không có quy tắc “không tìm thấy dữ liệu thì luôn trả 204 hoặc 404”.** Ví dụ GET /api/stocks?warehouse=HCM-01 trả 200 và [] khi kho không có SKU là một thiết kế nhất quán cho API danh sách. Trong khi đó GET /api/stocks/SKU-MISSING có thể trả 404 vì tài nguyên đơn lẻ không tồn tại. Điều phải kiểm thử là **contract cụ thể mà consumer phụ thuộc**.

### Ba thứ khác nhau thường bị đánh đồng

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

null
~~~

~~~http
HTTP/1.1 204 No Content
~~~

Phản hồi thứ nhất có body là **JSON array rỗng**, thứ hai có body là **JSON null**, thứ ba **không có body**. Một DTO Java kiểu List, Optional hoặc object thông thường có thể xử lý ba trường hợp theo ba cách khác nhau. Pact consumer test phải thể hiện sự khác biệt ấy, vì mock trả dữ liệu rỗng sai kiểu cũng có thể làm test xanh giả hoặc khiến client lỗi lúc chạy thật.

## 3. Chọn nhóm mã lỗi phù hợp với hành vi consumer

Một mã lỗi HTTP chỉ nên trở thành interaction trong pact khi **consumer có hành vi phụ thuộc vào nó**. Danh sách dưới đây giúp định hướng, không thay thế hợp đồng riêng của từng API.

| Status | Trường hợp điển hình | Hành vi consumer nên kiểm thử |
| --- | --- | --- |
| **400 Bad Request** | Payload sai cú pháp, thiếu dữ liệu theo quy tắc API | Hiển thị lỗi đầu vào hoặc ghi nhận lỗi lập trình client; không retry mù quáng. |
| **401 Unauthorized** | Chưa có thông tin xác thực hợp lệ | Chuyển sang luồng xác thực hoặc làm mới token nếu cơ chế cho phép; chú ý header WWW-Authenticate. |
| **403 Forbidden** | Có danh tính nhưng không được phép truy cập | Thông báo thiếu quyền; không coi là “tài nguyên không tồn tại” mặc định. |
| **404 Not Found** | SKU hoặc reservation được hỏi không tồn tại | Trả kết quả “không tìm thấy” hoặc thông báo lỗi nghiệp vụ đúng loại. |
| **409 Conflict** | Giữ hàng xung đột với trạng thái tồn kho hiện tại | Cho phép người dùng điều chỉnh đơn hoặc kiểm tra tồn kho lại. |
| **422 Unprocessable Content** | Payload có cú pháp hợp lệ nhưng nội dung không xử lý được theo quy tắc API | Hiển thị vấn đề xác thực dữ liệu theo schema lỗi của API. |
| **429 Too Many Requests** | Vượt hạn mức | Tôn trọng Retry-After khi có và áp dụng retry/backoff có giới hạn. |
| **500 Internal Server Error** | Provider gặp lỗi ngoài dự kiến | Không biến thành “không có dữ liệu”; hiển thị hoặc ghi nhận lỗi hệ thống. |
| **503 Service Unavailable** | Provider không sẵn sàng, có thể tạm thời | Retry hoặc fallback nếu thao tác an toàn và đã có chính sách tương ứng. |

Không buộc mọi provider dùng cùng một status cho cùng một quy tắc nghiệp vụ; ví dụ “không đủ tồn kho” có thể được thiết kế là 409 hoặc 422. **Consumer test dùng đúng mã đã công bố** và phải được cập nhật có chủ đích khi hai phía thống nhất đổi contract.

Phân biệt **lỗi HTTP có response** với **lỗi mạng không nhận được response**. Timeout, DNS failure, kết nối bị từ chối không phải là HTTP 503. Pact interaction HTTP có thể mô tả response 503; việc mô phỏng timeout, reset kết nối hay backoff thường cần các bài test resilience riêng, có thể sử dụng WireMock hoặc công cụ phù hợp.

## 4. Thiết kế error body đủ ổn định cho consumer

Ví dụ GET một SKU không tồn tại:

~~~http
GET /api/stocks/SKU-MISSING HTTP/1.1
Accept: application/json, application/problem+json
~~~

Một error response có cấu trúc:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stock-not-found",
  "title": "Không tìm thấy tồn kho",
  "status": 404,
  "code": "STOCK_NOT_FOUND",
  "detail": "Không tìm thấy sản phẩm theo mã SKU-MISSING"
}
~~~

Đây là một ví dụ dùng kiểu **Problem Details**; các trường type, title, status, detail được biết đến trong chuẩn Problem Details (RFC 9457), còn **code** là trường mở rộng do API ví dụ thỏa thuận. Không phải API nào cũng dùng application/problem+json; nếu provider dùng một schema lỗi riêng, hãy kiểm thử theo schema đã thống nhất.

### Chọn matcher theo điều consumer phụ thuộc

| Thành phần | Quy tắc gợi ý | Tại sao |
| --- | --- | --- |
| HTTP status 404 | Equality | Client cần phân biệt lỗi “không tìm thấy”. |
| Content-Type | Loại nội dung đã thống nhất | Client cần giải mã error body. |
| type | Giá trị hoặc định dạng URI đã cam kết | Có thể dùng làm mã loại vấn đề ổn định. |
| code | Equality STOCK_NOT_FOUND | Client phân nhánh theo mã nghiệp vụ này. |
| title/detail | String; không khóa cứng câu chữ nếu không cần | Thông báo có thể đổi ngôn ngữ, bổ sung thông tin. |
| status bên trong body | 404 nếu API có cam kết và consumer sử dụng | Tránh nội dung lỗi mâu thuẫn với HTTP status. |

Nếu consumer chỉ hiển thị detail, có thể chỉ cần biết đây là string; không nên bắt buộc provider giữ nguyên từng chữ trong bản dịch thông báo. Nếu consumer phân nhánh theo code, matcher chỉ kiểm tra “code là string” sẽ **quá lỏng** và có thể để lỗi lọt qua.

Hãy tránh đưa stack trace, SQL query, bearer token, thông tin cá nhân hoặc chi tiết hạ tầng vào fixture và error body được publish dưới dạng pact artifact.

### Lỗi có thể không có body

Không phải response 404/403/500 nào cũng phải có JSON. HTTP cho phép nhiều cách biểu diễn lỗi theo ngữ nghĩa status; điều quyết định là **API có cam kết error body hay không**. Nếu contract quy định 404 không body, consumer phải xử lý status mà không cố deserialize JSON. Nếu contract quy định error body chuẩn, một response 404 nhưng thiếu body có thể là vi phạm tích hợp.

## 5. Xác định provider state trước khi viết Pact

Ở phía consumer, Pact mock server không cần inventory-service hay database thật. Nhưng **provider state** khai báo điều kiện để provider verification về sau có thể dựng fixture tái lập được.

| Interaction | Provider state | Kỳ vọng |
| --- | --- | --- |
| GET /api/stocks/SKU-MISSING | “SKU-MISSING không tồn tại” | 404 + error body theo contract. |
| GET /api/stocks?warehouse=HCM-EMPTY | “Kho HCM-EMPTY không có SKU” | 200 + JSON array rỗng. |
| DELETE /api/reservations/RSV-701 | “RSV-701 tồn tại và được phép hủy” | 204, không có body. |
| GET /api/stocks/SKU-TEMP | “Inventory tạm không phục vụ yêu cầu” hoặc điều kiện test phù hợp | 503 + lỗi tạm thời nếu API có contract này. |

Tên state phải mô tả điều kiện **trước request**, không phải lặp lại “provider trả 404”. Khi provider verifier chạy, handler cho state có trách nhiệm chuẩn bị bản ghi, xóa dữ liệu mục tiêu khỏi database test hoặc cấu hình lỗi giả lập theo đúng hệ thống test. Không xóa dữ liệu chung của môi trường thật để dựng scenario.

Với DELETE, cần tránh tình huống interaction đầu tiên xóa một reservation làm interaction sau không còn state hợp lệ. Dựng lại dữ liệu hoặc cô lập transaction/fixture cho từng tương tác.

## 6. Pact consumer interaction cho 404 Not Found

Ví dụ sử dụng Pact JVM JUnit 5 trong dự án Java/Spring. Tọa độ dependency, import và API cụ thể cần phù hợp với phiên bản Pact JVM của dự án; các đoạn dưới minh họa cách tổ chức test.

~~~java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact missingStockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING không tồn tại")
        .uponReceiving("GET một SKU không tồn tại")
        .path("/api/stocks/SKU-MISSING")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue(
                "type",
                "https://api.example.test/problems/stock-not-found")
            .stringType("title", "Không tìm thấy tồn kho")
            .integerValue("status", 404)
            .stringValue("code", "STOCK_NOT_FOUND")
            .stringType(
                "detail",
                "Không tìm thấy sản phẩm theo mã SKU-MISSING"))
        .toPact();
}
~~~

Interaction này bảo vệ **status 404**, định dạng JSON của lỗi và **code STOCK_NOT_FOUND**. Trong consumer test, mock server trả một detail cụ thể để client xử lý. Trong provider verification, matcher type cho title/detail cho phép provider thay đổi nội dung câu chữ mà không vô tình phá vỡ hợp đồng.

**Điều thường bị bỏ qua:** interaction ở trên **mới mô tả phản hồi**. Để tạo pact đáng tin cậy, JUnit test phải dùng **HTTP client thật của checkout-service**, gửi request đến Pact mock server và kiểm tra hành vi xử lý 404. Chỉ có phương thức @Pact chưa chứng minh consumer xử lý đúng lỗi.

## 7. Xử lý 404 thành một kết quả nghiệp vụ trong Spring RestClient

Đối với API lookup trong ví dụ, một lựa chọn ứng dụng là trả **Optional.empty()** khi error code xác nhận SKU không tồn tại. Với 500/503 hoặc lỗi lạ, client **không được trả Optional.empty()**, vì làm vậy sẽ che sự cố provider thành “không tìm thấy dữ liệu”.

DTO cho tình huống này:

~~~java
public record StockResponse(String sku, int available, boolean backorder) {}

public record ApiProblem(
    String type,
    String title,
    int status,
    String code,
    String detail
) {}
~~~

Một HTTP client có thể dùng **RestClient.exchange(...)** để tự xử lý status trước khi giải mã body. Cách này phù hợp khi 404 là kết quả nghiệp vụ hợp lệ nhưng 503 phải đi vào luồng lỗi:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Optional;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient rest;
    private final ObjectMapper mapper;

    public InventoryClient(String baseUrl, ObjectMapper mapper) {
        this.rest = RestClient.builder().baseUrl(baseUrl).build();
        this.mapper = mapper;
    }

    public Optional<StockResponse> findStock(String sku) {
        return rest.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(
                MediaType.APPLICATION_JSON,
                MediaType.parseMediaType("application/problem+json"))
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();

                if (status == 200) {
                    StockResponse stock = mapper.readValue(
                        response.getBody(), StockResponse.class);
                    return Optional.of(stock);
                }

                if (status == 404) {
                    ApiProblem problem = mapper.readValue(
                        response.getBody(), ApiProblem.class);
                    if (!"STOCK_NOT_FOUND".equals(problem.code())) {
                        throw new IllegalStateException(
                            "Unexpected 404 problem code: " + problem.code());
                    }
                    return Optional.empty();
                }

                if (status == 503) {
                    throw new IllegalStateException(
                        "Inventory temporarily unavailable");
                }

                throw new IllegalStateException(
                    "Unexpected inventory HTTP status: " + status);
            });
    }
}
~~~

Trong ứng dụng thật, có thể thay IllegalStateException bằng kiểu exception miền nghiệp vụ rõ ràng (ví dụ InventoryUnavailableException), hoặc dùng result type để truyền thông tin lỗi lên tầng use case. Đoạn mã cố ý giữ ngắn để làm rõ **404 → kết quả không tìm thấy; 503 → lỗi hệ thống**, cùng cách đọc error body.

Nếu ứng dụng dùng RestClient với **retrieve()**, cần nhớ rằng hành vi mặc định thường ném exception cho 4xx/5xx. Khi đó phải dùng status handler hoặc bắt ngoại lệ thích hợp để xử lý lỗi. Ví dụ dùng **exchange(...)** nhằm làm rõ status và đọc body tại cùng một điểm, tránh để 404 tự động thành exception ngoài mong đợi.

**Ranh giới quan trọng:** Client ở đây chỉ chuyển 404 thành Optional.empty khi 404 có **code STOCK_NOT_FOUND** theo contract. Một 404 do sai route, sai gateway hoặc thiếu endpoint là lỗi khác và không nên bị lặng lẽ coi là SKU không tồn tại.

## 8. JUnit 5: kiểm thử nhánh 404 qua Pact mock server

Đặt phương thức @Pact missingStockPact(...) ở trên vào lớp test. Ví dụ JUnit 5:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryErrorPactTest {

    // Khai báo @Pact missingStockPact(...) tại đây.

    @Test
    @PactTestFor(pactMethod = "missingStockPact")
    void skuKhongTonTaiDuocXuLyDung(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl(), new ObjectMapper());

        Optional<StockResponse> result = client.findStock("SKU-MISSING");

        assertTrue(result.isEmpty());
    }
}
~~~

Pact extension dựng mock server, client gửi HTTP request thực, server kiểm tra request có khớp interaction rồi trả 404 với error body ví dụ. Assertion **isEmpty()** kiểm tra cách client chuyển loại lỗi đã công bố thành kết quả “không tìm thấy”.

Trong thực tế, cần có bài test cho trường hợp 200 trả StockResponse và các lỗi khác để tránh việc triển khai client **luôn trả Optional.empty()** bất kể status. Một test lỗi đơn lẻ chỉ xác minh nhánh được mô tả.

Ngoài việc assert Optional.empty, một consumer có thể cần xác minh use case trên tầng cao hơn, ví dụ màn hình không thêm sản phẩm không tồn tại vào giỏ hàng. Contract test thường tập trung vào **ranh giới HTTP và mapping ứng dụng**, còn UI/business flow có thể được test ở lớp phù hợp.

## 9. Phản hồi danh sách rỗng: 200 OK với []

Một API danh sách có thể trả:

~~~http
GET /api/stocks?warehouse=HCM-EMPTY HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

Đây là **thành công với dữ liệu rỗng**: không nên coi nó như 404 nếu hợp đồng danh sách quy định kết quả rỗng hợp lệ. Nếu consumer dùng một danh sách để hiển thị, kết quả mong đợi là **List rỗng**, không phải exception “API không tồn tại”.

Pact DSL có thể mô tả interaction:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact emptyWarehousePact(PactDslWithProvider builder) {
    return builder
        .given("Kho HCM-EMPTY không có SKU")
        .uponReceiving("GET danh sách tồn kho của kho rỗng")
        .path("/api/stocks")
        .query("warehouse=HCM-EMPTY")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body("[]")
        .toPact();
}
~~~

Đoạn **body("[]")** đưa ra phản hồi JSON array rỗng cho chính tình huống kho không có SKU. Ở các interaction danh sách có phần tử, cần matcher cấu trúc phần tử (ví dụ code và available đúng kiểu). Không dùng một interaction rỗng duy nhất để khẳng định consumer đã xử lý mọi trường hợp danh sách.

### Consumer test không được nhầm rỗng thành lỗi

Nếu client dùng ObjectMapper với Java List, một phép xử lý đúng cho response 200 có thể là:

~~~java
// Pseudocode cho phần đọc body sau khi đã kiểm tra status == 200:
List<StockResponse> stocks = mapper.readValue(
    response.getBody(),
    new com.fasterxml.jackson.core.type.TypeReference<List<StockResponse>>() {});

assertTrue(stocks.isEmpty());
~~~

Để gắn vào Pact test, dùng phương thức thực của InventoryClient như **listStocks("HCM-EMPTY")** gọi endpoint qua mockServer.getUrl(), sau đó assert danh sách trả về rỗng. Không đọc trực tiếp body từ Pact test thay cho việc gọi client nếu mục tiêu là kiểm tra cách consumer deserialize.

Nếu API dùng envelope:

~~~json
{
  "items": [],
  "totalElements": 0,
  "hasNext": false
}
~~~

thì chuyển sang **[]** là thay đổi cấu trúc, không phải hai cách trả rỗng tương đương. Pact phải mô tả đúng JSON shape mà consumer đang đọc.

## 10. 204 No Content: thành công mà không có body

Sau khi hủy một reservation, API có thể cam kết:

~~~http
DELETE /api/reservations/RSV-701 HTTP/1.1
~~~

~~~http
HTTP/1.1 204 No Content
~~~

Theo ngữ nghĩa HTTP, **204 không có response content**. Trả 204 kèm **{}**, **[]** hoặc **null** ở body là không nhất quán với ý nghĩa của status, ngay cả khi những giá trị đó là JSON hợp lệ.

Tương tác Pact:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact cancelReservationPact(PactDslWithProvider builder) {
    return builder
        .given("RSV-701 tồn tại và được phép hủy")
        .uponReceiving("DELETE reservation thành công không có body")
        .path("/api/reservations/RSV-701")
        .method("DELETE")
        .willRespondWith()
        .status(204)
        .toPact();
}
~~~

**Không khai báo JSON body hoặc yêu cầu Content-Type application/json** cho interaction 204. Consumer test cần gọi phương thức xóa thật và khẳng định nó kết thúc đúng khi nhận 204; không bắt client parse một object không tồn tại.

Ví dụ xử lý trong Spring RestClient:

~~~java
public void cancelReservation(String id) {
    rest.delete()
        .uri("/api/reservations/{id}", id)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            if (status == 204) {
                return null; // Không đọc body.
            }
            throw new IllegalStateException(
                "Cannot cancel reservation; HTTP " + status);
        });
}
~~~

Phương thức này minh họa một phần InventoryClient ở trên. Consumer test:

~~~java
@Test
@PactTestFor(pactMethod = "cancelReservationPact")
void huyReservationKhongCanBody(MockServer mockServer) {
    InventoryClient client =
        new InventoryClient(mockServer.getUrl(), new ObjectMapper());

    assertDoesNotThrow(() -> client.cancelReservation("RSV-701"));
}
~~~

Trong Java/Spring, các API hủy thực tế có thể trả 200 với body, 202 nếu xử lý bất đồng bộ hoặc 404 khi reservation không tồn tại. **Không mặc định mọi DELETE đều trả 204**; điều được kiểm thử là contract đã thống nhất. Với 204, client vẫn có thể đọc status và header liên quan, nhưng không nên deserialize body JSON.

### Giới hạn kiểm thử tính trống của body

Một Pact interaction chỉ khai báo status 204 và không khai báo body thể hiện kỳ vọng ở tầng hợp đồng. Nếu nhóm cần kiểm tra nghiêm ngặt việc provider không phát byte nội dung hoặc header sai ngữ nghĩa HTTP, có thể bổ sung test HTTP trực tiếp trên provider. Hãy dựa vào hành vi matching của phiên bản Pact đang dùng; không tự suy rằng mọi thư viện đều xử lý trường body vắng mặt theo một cách giống nhau.

## 11. Lỗi 503, 429 và chính sách retry: không đổi thành “không tìm thấy”

Giả sử inventory-service trả:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://api.example.test/problems/unavailable",
  "title": "Inventory tạm thời không phục vụ",
  "status": 503,
  "code": "INVENTORY_UNAVAILABLE"
}
~~~

Pact interaction có thể kiểm tra **503**, mã lỗi và Retry-After nếu consumer phụ thuộc vào thông tin ấy. Consumer cần chuyển response này thành một lỗi tạm thời hoặc cơ chế retry có kiểm soát; **không trả Optional.empty()** như 404 STOCK_NOT_FOUND.

Việc có nên retry phụ thuộc vào method, tính idempotent, idempotency key của POST, giới hạn số lần, backoff và ngân sách thời gian của request. Không tự động retry mọi thao tác chỉ vì nhận 5xx. Đối với 429, Retry-After cũng có thể được API dùng để báo khoảng thời gian chờ; consumer phải xử lý theo chính sách đã định.

Ví dụ kiểm tra nhánh phân loại lỗi:

~~~java
@Test
@PactTestFor(pactMethod = "temporarilyUnavailablePact")
void provider503KhongBiHieuLaSkuKhongTonTai(MockServer mockServer) {
    InventoryClient client =
        new InventoryClient(mockServer.getUrl(), new ObjectMapper());

    assertThrows(
        IllegalStateException.class,
        () -> client.findStock("SKU-TEMP"));
}
~~~

Test này cần một phương thức **@Pact temporarilyUnavailablePact(...)** mô tả request GET /api/stocks/SKU-TEMP và response 503, cùng status/header/body đúng API. Khi đưa vào dự án thật, nên assert **loại exception chuyên biệt** để phân biệt “tạm thời không phục vụ” với lỗi parse JSON hay lỗi lập trình. Ví dụ trên chỉ minh họa điểm khác biệt với Optional.empty().

**Phạm vi của Pact:** kiểm tra response lỗi HTTP và consumer xử lý status/body. Các đặc tính như chờ đúng 3 giây, jitter, retry nhiều lần, timeout, circuit breaker hoặc fault kết nối thường cần các test bổ sung với công cụ mô phỏng thời gian/mạng phù hợp.

## 12. Null, field thiếu và body rỗng: các bẫy deserialize

Xem ba cách trả về của một endpoint danh sách:

~~~json
{"items":[]}
~~~

~~~json
{"items":null}
~~~

~~~json
{}
~~~

Ba phản hồi đều có thể khiến UI không hiển thị phần tử, nhưng **khác nhau ở cấu trúc**:

- **items = []**: field có mặt, là array rỗng; thao tác lặp thường an toàn.
- **items = null**: field có mặt nhưng giá trị là null; vòng lặp có thể gây NullPointerException nếu consumer không kiểm tra.
- **items vắng mặt**: field không tồn tại; mapper có thể đặt giá trị null hoặc dùng default theo cấu hình.

Tương tự, **HTTP 200 với body rỗng** khác **HTTP 200 với JSON literal null**. Một parser như ObjectMapper.readValue không nên được gọi trên body không có dữ liệu nếu client cần kiểm soát trường hợp đó. Nếu contract quy định 200 luôn có JSON body, response 200 trống là tình huống bất thường cần phát hiện.

Với số và boolean:

~~~json
{"available":0,"backorder":false}
~~~

khác:

~~~json
{"available":"0","backorder":"false"}
~~~

Một client có thể vô tình phụ thuộc vào cơ chế ép kiểu của Jackson. Contract testing nên khẳng định đúng kiểu JSON đã thỏa thuận thay vì để serializer/deserializer quyết định một cách ngẫu nhiên.

### Xử lý kiểu Optional không đồng nghĩa nullable

**Optional.empty() trong Java là quyết định biểu diễn của consumer**, không phải một kiểu dữ liệu JSON được provider gửi. Một API có thể chọn 404 để thể hiện không tìm thấy; client chuyển 404 thành Optional.empty(). API khác có thể trả 200 với một schema khác, và client phải thực hiện theo hợp đồng của API đó.

Không viết quy tắc “mọi response không có data đều trở thành Optional.empty()”, vì như vậy sẽ gộp cả lỗi 500/503 và vi phạm schema thành trường hợp bình thường.

## 13. Giữ hợp đồng đủ chặt nhưng không khóa vào dữ liệu động

Các lỗi thường gặp khi chọn matcher:

| Cách viết | Vấn đề | Cách chọn tốt hơn |
| --- | --- | --- |
| Mọi error code chỉ cần là string | Consumer có thể không hiểu mã mới. | Equality hoặc tập giá trị code mà consumer hỗ trợ trong scenario. |
| Detail phải bằng đúng câu tiếng Việt mẫu | Đổi câu chữ hợp lệ cũng làm test đỏ. | Type matcher cho detail nếu consumer chỉ hiển thị. |
| 404 được xem như thành công chung của mọi GET | Có thể che lỗi gọi sai endpoint. | Phân biệt 404 theo loại resource, error code và request cụ thể. |
| 200 [] và 204 được xem như một response | Mất thông tin khác biệt giữa JSON array và body vắng mặt. | Tạo interaction theo đúng ngữ nghĩa từng endpoint. |
| 503 được map thành danh sách rỗng | Che outage thành “không có tồn kho”. | Retry/fallback hoặc báo lỗi riêng có kiểm soát. |
| Provider test luôn dùng một database state | Test có thể bỏ qua tình huống không tồn tại/không dữ liệu. | Dựng provider state riêng cho từng interaction. |
| Sao chép toàn bộ error body vào equality | Quá chặt với timestamp, trace ID, detail động. | Khóa code/status quan trọng, dùng type/format cho field động. |

Một error response có thể có trường **requestId** hoặc **traceId** để hỗ trợ quan sát. Nếu consumer chỉ ghi log, hãy kiểm tra type/format thay vì buộc provider luôn dùng cùng ID. Nếu consumer dùng một trường để phân nhánh nghiệp vụ, hãy mô tả sự phụ thuộc đó rõ ràng.

## 14. Provider verification cho các interaction lỗi

Sau khi consumer test tạo pact, provider verification phải xác minh **inventory-service thật** trong từng state:

~~~text
Consumer:
checkout-service --> Pact mock server
         |               |
         |               +--> 404 problem JSON
         |               +--> 200 []
         |               +--> 204 no content
         |
         +--> pact file

Provider:
Pact verifier --> inventory-service thật --> response thực
      |
      +--> setup state không có SKU / kho rỗng / reservation tồn tại
      +--> đối chiếu response theo từng interaction
~~~

Trong ứng dụng Spring Boot, provider state có thể được dựng bằng repository, fixture, transaction hoặc một database test riêng. Những nguyên tắc quan trọng:

1. **Độc lập:** state của interaction 404 không phụ thuộc interaction 200 chạy trước.
2. **Tái lập:** cùng một state tạo ra hành vi được mô tả, không dựa vào dữ liệu đang thay đổi trên môi trường chung.
3. **Có giới hạn:** reset fixture không xóa dữ liệu production hoặc database dùng chung.
4. **Phù hợp status:** không tự coi một phản hồi 500 là do hợp đồng sai nếu provider không thể khởi động hoặc dependency test bị lỗi.
5. **Kiểm tra thực thể thật:** Pact verifier gọi endpoint của inventory-service, không được chỉ gọi một stub mô phỏng chính provider.

Nếu provider trả 404 do **không có route** hoặc **gateway không tìm thấy endpoint** trong khi Pact yêu cầu 404 STOCK_NOT_FOUND có body xác định, response đó sẽ không thỏa đầy đủ schema lỗi đã định. Đây là lý do kiểm tra cả error code/body có ích hơn chỉ kiểm tra số 404.

## 15. Spring Cloud Contract và WireMock trong cùng chủ đề

Với **Spring Cloud Contract (SCC)**, đội có thể mô tả một interaction lỗi bằng contract DSL, rồi sinh test provider và stub phục vụ consumer. Ví dụ minh họa:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'stock_not_found'
    request {
        method 'GET'
        url '/api/stocks/SKU-MISSING'
    }
    response {
        status 404
        headers {
            contentType('application/problem+json')
        }
        body(
            type: 'https://api.example.test/problems/stock-not-found',
            title: 'Không tìm thấy tồn kho',
            status: 404,
            code: 'STOCK_NOT_FOUND',
            detail: 'Không tìm thấy sản phẩm theo mã SKU-MISSING'
        )
        bodyMatchers {
            jsonPath('$.code', byEquality())
            jsonPath('$.status', byEquality())
            jsonPath('$.detail', byType())
        }
    }
}
~~~

SCC có thể sinh stub mà **WireMock/Stub Runner** dùng để phục vụ consumer test. Provider-side generated test sẽ kiểm tra phản hồi thật theo contract đã công bố. Trong hướng **Pact**, consumer chạy **Pact mock server** để tạo pact file, sau đó provider verification đọc pact. Hai công cụ có cơ chế artifact và DSL khác nhau; không suy rằng một WireMock stub viết tay tự sinh pact file hoặc tự tạo verification result trên Pact Broker.

Đối với response 204 trong SCC, contract nên mô tả status 204 và **không khai báo JSON body**. Với response 200 danh sách rỗng, body phải là JSON array rỗng hoặc envelope theo đúng API. Các ví dụ về SCC minh họa tư duy tương đương; khi thực hành cần kiểm tra phiên bản DSL và bộ sinh test của dự án.

## 16. Đưa error paths vào CI/CD và Pact Broker

Quy trình với Pact:

1. **Consumer CI:** chạy test cho 200, 404, 204 và các lỗi consumer thực sự xử lý; sinh pact artifact, gắn với consumer version/commit và branch rồi publish lên **Pact Broker**.
2. **Provider CI:** lấy các pact cần verify, dựng provider states độc lập, xác minh inventory-service thật và publish kết quả theo provider version.
3. **Deployment gate:** kiểm tra bằng **can-i-deploy** xem những phiên bản dự định triển khai đã có bằng chứng tương thích phù hợp với môi trường đích chưa.
4. **Giám sát thay đổi:** khi đổi status, error code, content type, body shape hoặc chính sách no-content, cập nhật contract và chạy lại các phía liên quan.

Ví dụ: checkout-service phiên bản A hiểu 404 với code STOCK_NOT_FOUND. Provider phiên bản B đổi response thành 200 với body null. Dù màn hình cuối cùng có thể vẫn hiển thị “không tìm thấy”, **tương tác HTTP đã thay đổi**. Consumer version A có thể vẫn mong 404 và bị lỗi khi parse null, nên cần verification và điều chỉnh rõ ràng trước khi triển khai.

Một test consumer xanh với Pact mock server **không chứng minh provider B tương thích**. Broker quản lý hợp đồng và verification result; nó không tự xác minh mọi bản provider nếu pipeline provider chưa chạy.

**Version có ý nghĩa:** kết quả verification trên provider B không mặc định đảm bảo provider C hoặc bản đang chạy ở production sẽ đáp ứng giống B. Cần thông tin phiên bản cụ thể cho từng artifact và deployment.

## 17. Chẩn đoán test thất bại và xanh giả

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Pact mock server không khớp interaction 404 | Sai method/path/query/header hoặc chưa gọi client. | Xem request thực tế, khớp lại request của contract. |
| Client ném exception ngoài dự kiến khi nhận 404 | Dùng retrieve() với handler mặc định, hoặc không parse error body đúng schema. | Thiết kế status handler hoặc dùng exchange để xử lý đúng loại lỗi. |
| Test 204 lỗi parse JSON | Client gọi deserializer dù không có body. | Kiểm tra status trước; nhánh 204 không đọc JSON body. |
| Test 200 [] trả null thay vì list rỗng | DTO/mapping hoặc logic fallback sai. | Bảo vệ shape trong contract và assert list thực sự rỗng. |
| Test 503 trả Optional.empty | Client đang gộp mọi lỗi thành “không tìm thấy”. | Phân loại lỗi tạm thời thành exception/result riêng. |
| Provider verification 404 thất bại | Provider state không xóa đúng SKU, route khác, code/body không khớp. | Kiểm tra fixture và mismatch status/header/body cụ thể. |
| Consumer Pact test xanh nhưng integration fail | Pact chưa bao phủ nhánh lỗi, hoặc provider chưa verify bản pact mới. | Bổ sung interaction có ý nghĩa; kiểm tra CI/Broker/version. |
| Chạy cả suite thì test lúc xanh lúc đỏ | Provider state, data test hoặc mock bị rò qua các lượt. | Cô lập dữ liệu và tránh phụ thuộc thứ tự thực thi. |

Khi phát hiện mismatch, đừng nới matcher thành “bất kỳ status 4xx” hoặc “error code bất kỳ string” chỉ để test xanh. Hãy hỏi consumer **thực sự xử lý khác nhau** thế nào giữa các lỗi, rồi giữ các điều kiện tương ứng trong contract.

## 18. Bài tập thực hành

Giả sử checkout-service gọi API tạo reservation:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Các trạng thái hợp lệ theo thiết kế API ví dụ:

| State | Response | Hành vi checkout-service |
| --- | --- | --- |
| SKU-123 còn đủ hàng | **201 Created** và body reservation | Tiếp tục quy trình checkout. |
| SKU-123 không đủ hàng | **409 Conflict**, code OUT_OF_STOCK | Cho người dùng điều chỉnh số lượng. |
| SKU-123 không tồn tại | **404 Not Found**, code STOCK_NOT_FOUND | Báo SKU không hợp lệ, không tiếp tục checkout. |
| Inventory tạm unavailable | **503 Service Unavailable** | Trả lỗi tạm thời hoặc retry an toàn theo chính sách. |

Tự trả lời:

1. Với case 409, những thành phần request, status, header và body nào consumer cần Pact bảo vệ?
2. Nếu error detail thay đổi từ “Không đủ tồn kho” thành “Sản phẩm đã hết”, test có nên trượt không?
3. Nếu code OUT_OF_STOCK đổi thành STOCK_NOT_FOUND, consumer có thể xử lý sai nhánh nào?
4. Nếu 503 được client biến thành “sản phẩm không tồn tại”, rủi ro nghiệp vụ là gì?
5. Nếu DELETE /api/reservations/RSV-701 thành công với 204, có nên đợi JSON {"ok":true} không?
6. Nếu GET /api/reservations?owner=U-1 trả **200 với []**, consumer nên hiểu là lỗi hệ thống hay danh sách hợp lệ rỗng?

**Định hướng đối chiếu:** (1) Mô tả POST và body phù hợp, 409 cùng error code OUT_OF_STOCK. (2) Không, nếu consumer chỉ cần detail là string. (3) Consumer có thể báo sai nguyên nhân hoặc bỏ qua hành động điều chỉnh số lượng. (4) Che outage, đưa ra quyết định sai và không retry khi phù hợp. (5) Không, 204 không có body. (6) Danh sách rỗng là thành công nếu đúng contract endpoint đó.

### Bài tập nâng cao: phát hiện hợp đồng quá lỏng

Một test chỉ assert status code nằm trong khoảng 400–599 và body có field message dạng string. Thử đưa các response **404 STOCK_NOT_FOUND**, **409 OUT_OF_STOCK** và **503 INVENTORY_UNAVAILABLE** qua cùng matcher. Tất cả có thể qua, nhưng checkout xử lý ba tình huống khác nhau. Hãy viết **ba interaction riêng** hoặc các matcher đủ chính xác để bảo vệ đúng các nhánh consumer đang dùng.

## 19. Checklist trước khi hoàn tất consumer error contract

- [ ] Xác định sự khác biệt giữa không tìm thấy tài nguyên, danh sách rỗng và thao tác không trả body.
- [ ] Mỗi interaction có provider state cụ thể, dựng được và cô lập ở provider verification.
- [ ] Test sử dụng đúng HTTP client Java/Spring thật với URL của Pact mock server.
- [ ] Status và Content-Type được mô tả theo nhu cầu consumer.
- [ ] Error code dùng để phân nhánh được so khớp chính xác; detail động có matcher phù hợp.
- [ ] Không cố deserialize JSON khi response đã cam kết không có body.
- [ ] Phân biệt JSON [], {}, null, field thiếu và body trống.
- [ ] 404 nghiệp vụ được phân biệt với 404 do route/gateway không đúng.
- [ ] 500/503 không bị chuyển âm thầm thành “không có dữ liệu”.
- [ ] Nhánh 429/503 có chính sách retry riêng, an toàn và có giới hạn khi cần.
- [ ] Có test cho từng nhánh lỗi mà consumer thực sự xử lý, ngoài nhánh thành công.
- [ ] Pact artifact được tạo từ test thành công, publish theo consumer version/branch.
- [ ] Provider verification xác minh trên provider thật và ghi kết quả theo provider version.

## 20. Ghi nhớ

**Mã lỗi và phản hồi không có dữ liệu phải được kiểm thử như những tương tác có ngữ nghĩa riêng.** 404 cho một SKU không tồn tại, 200 với danh sách rỗng, 204 không có response content và 503 tạm không phục vụ dẫn đến **những hành vi consumer khác nhau**. Không gộp tất cả vào null, Optional.empty hoặc một lỗi chung.

Với Pact JVM, consumer định nghĩa **request, provider state, status, header, body và matching rules**, gọi HTTP client thật qua Pact mock server rồi assert nhánh xử lý. Pact file được sinh từ những interaction đã được kiểm thử; provider verification mới chứng minh provider thật có đáp ứng chúng hay không. Kết hợp quản lý version bằng Pact Broker và cổng CI/CD để phát hiện thay đổi phá vỡ tích hợp trước khi triển khai.
