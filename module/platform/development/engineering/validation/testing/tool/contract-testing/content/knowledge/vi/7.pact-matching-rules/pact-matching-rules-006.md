# Trường hợp mảng rỗng, thứ tự và biến thể cấu trúc

## 1. Mục tiêu và bối cảnh của bài học

Trong kiểm thử hợp đồng giữa các microservice, một JSON array không đơn giản chỉ là “một danh sách”. Consumer có thể phụ thuộc vào việc danh sách **được phép rỗng hay bắt buộc có phần tử**, **thứ tự phần tử có ý nghĩa hay không**, và **mỗi phần tử có cùng một cấu trúc hay có nhiều biến thể hợp lệ**. Nếu chỉ viết một mẫu JSON có hai phần tử rồi kiểm tra equality, hợp đồng dễ quá chặt. Nếu chỉ kiểm tra dữ liệu là array, hợp đồng có thể quá lỏng và bỏ qua nhiều thay đổi phá vỡ tích hợp.

Bài thuộc chương **Quy tắc khớp Pact** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Trong quy trình kiểm thử hợp đồng Java/Spring với Pact JVM, Pact Broker và Spring Cloud Contract, consumer viết interaction và matcher; Pact mock server phục vụ consumer test; provider verification kiểm tra dịch vụ thật theo pact đã sinh. Bài này tập trung vào **cách thiết kế matcher cho mảng**, kết nối với dữ liệu test cô lập, thay đổi cấu trúc JSON và CI/CD.

Sau bài học, bạn có thể:

1. Phân biệt array rỗng, array có phần tử, null, field vắng mặt và không có response body.
2. Chọn equality, matcher theo kiểu, matcher số lượng phần tử và matcher cho biến thể cấu trúc đúng nhu cầu consumer.
3. Xác định khi nào thứ tự là cam kết của API và khi nào đóng cứng thứ tự gây lỗi kiểm thử giả.
4. Viết ví dụ Pact JVM/JUnit 5 cho trường hợp danh sách rỗng và không rỗng.
5. Nhận diện giới hạn của matching rules khi cần kiểm tra sắp xếp, uniqueness hoặc quan hệ giữa các phần tử.
6. Kiểm tra tương thích các thay đổi JSON array khi provider được triển khai theo phiên bản.

## 2. Tình huống xuyên suốt: API danh sách tồn kho

Giả sử **checkout-service** gọi **inventory-service** để liệt kê các SKU trong một kho:

~~~http
GET /api/stocks?warehouse=HCM-01 HTTP/1.1
Accept: application/json
~~~

Phản hồi thành công theo một cấu trúc envelope:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "sku": "SKU-123",
      "available": 7,
      "backorder": false
    },
    {
      "sku": "SKU-124",
      "available": 0,
      "backorder": true
    }
  ],
  "totalElements": 2,
  "hasNext": false
}
~~~

Giả định nghiệp vụ của bài:

- Checkout hiển thị tất cả phần tử trong **items**.
- Khi **items** rỗng, checkout hiển thị trạng thái “Chưa có sản phẩm”, **không coi đó là lỗi mạng**.
- Mỗi item cần **sku** là string, **available** là integer và **backorder** là boolean.
- Checkout dùng **hasNext** để quyết định có tải trang tiếp theo hay không.
- Ở endpoint mặc định, checkout **không phụ thuộc vào thứ tự** item. Tuy nhiên, nếu có tham số **sort=available,desc**, kết quả phải theo thứ tự số tồn giảm dần.
- Trong phiên bản mở rộng của API, một danh sách có thể gồm **item vật lý** và **item ảo** với các trường khác nhau; cần quyết định cách biểu diễn loại phần tử.

Các giả định này làm cơ sở chọn matching rules. Không nên áp một quy tắc array duy nhất cho mọi endpoint hay mọi provider state.

## 3. Bốn trạng thái “không có dữ liệu” không tương đương

Xem các phản hồi sau:

**A — Field items có array rỗng:**

~~~json
{
  "items": [],
  "totalElements": 0,
  "hasNext": false
}
~~~

**B — Field items bằng JSON null:**

~~~json
{
  "items": null,
  "totalElements": 0,
  "hasNext": false
}
~~~

**C — Field items hoàn toàn vắng mặt:**

~~~json
{
  "totalElements": 0,
  "hasNext": false
}
~~~

**D — Không có HTTP response body:**

~~~http
HTTP/1.1 204 No Content
~~~

Trong Java/Spring, nếu DTO nhận có kiểu **List<StockItem> items**, các trường hợp A, B và C có thể khiến mapper tạo các kết quả khác nhau. B có thể ánh xạ thành null, C có thể nhận default hoặc null tùy cách cấu hình DTO/Jackson, còn A là list có **size bằng 0**. D yêu cầu client xử lý HTTP status không có body, chứ không thể đọc ra một StockListResponse JSON thông thường.

| Trạng thái | Có JSON body? | Kiểu tại JSON path $.items | Kiểm thử consumer cần xác nhận |
| --- | --- | --- | --- |
| A: [] | Có | Array độ dài 0 | Consumer đọc được list rỗng và xử lý trạng thái không có sản phẩm. |
| B: null | Có | Null | Chỉ hợp lệ nếu hợp đồng cho phép nullable và client có xử lý. |
| C: field vắng mặt | Có | Không tồn tại | Chỉ hợp lệ nếu field tùy chọn và client hiểu quy tắc mặc định. |
| D: 204 | Không | Không áp dụng | Client không cố parse JSON; status phù hợp đúng endpoint. |

**Nguyên tắc:** Không tự chuyển “200 + []” thành “204” chỉ vì cả hai đều không chứa bản ghi. Đó là thay đổi response shape và có thể làm client deserialize thất bại. Tương tự, array rỗng khác với **{}**, JSON literal **null** và chuỗi rỗng.

## 4. Matcher Pact cho array giải quyết những vấn đề gì?

Pact lưu **example body** để mock server trả cho consumer test và lưu **matching rules** để provider verifier biết những phần nào phải so khớp chính xác hoặc theo quy tắc.

| Cách mô tả | Điều bảo vệ | Giới hạn quan trọng |
| --- | --- | --- |
| Giá trị array cụ thể, không có matcher nới lỏng | Các phần tử, giá trị và cách sắp đặt theo ví dụ, tùy quy tắc đối chiếu JSON của Pact | Dễ quá chặt khi ID, số lượng, thứ tự là dữ liệu động. |
| Matcher theo **type** cho array/phần tử | Cấu trúc kiểu JSON | Không tự bảo đảm không rỗng, tính duy nhất hay quy tắc sắp xếp. |
| **eachLike** và các biến thể cho số lượng | Các phần tử phải phù hợp schema mẫu; có thể quy định tối thiểu/tối đa | Không tự chứng minh quan hệ giữa hai phần tử hoặc thứ tự nghiệp vụ. |
| **minArrayLike** với min > 0 | Một array có ít nhất số phần tử quy định và mỗi phần tử khớp mẫu | Không phù hợp để xác minh state rỗng. |
| **arrayContains** hoặc quy tắc tương đương khi phiên bản hỗ trợ | Danh sách chứa các biến thể hoặc ví dụ phần tử cần hiện diện, không buộc vị trí cố định | Cần kiểm tra Pact Specification, thư viện và cách hỗ trợ của verifier. |
| Test nghiệp vụ bổ sung | Sort, uniqueness, tổng số phần tử, tổng giá trị, quan hệ giữa field | Không tự xuất hiện trong pact chỉ vì body là JSON array. |

**Cảnh báo về phiên bản:** Pact Specification và Pact JVM có nhiều phiên bản; tên DSL và cách biểu diễn matching rules cho array có thể thay đổi. Các đoạn Java trong bài là mẫu triển khai theo phong cách Pact JVM, không cam kết rằng mọi tổ hợp dependency đều có cùng API. Khi chọn **eachLike, minArrayLike, arrayContains, min/max** hoặc các matcher nâng cao, cần sử dụng phiên bản consumer và provider verifier hiểu được cùng quy tắc đó.

## 5. Trường hợp mảng rỗng: một interaction riêng có ý nghĩa

Giả sử kho **HCM-EMPTY** không có mặt hàng. Hợp đồng quy định response:

~~~http
GET /api/stocks?warehouse=HCM-EMPTY HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "totalElements": 0,
  "hasNext": false
}
~~~

Một Pact interaction có thể khai báo **body JSON cụ thể** cho đúng state này:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact emptyWarehousePact(PactDslWithProvider builder) {
    return builder
        .given("Kho HCM-EMPTY không có SKU")
        .uponReceiving("GET danh sách tồn kho rỗng")
        .path("/api/stocks")
        .query("warehouse=HCM-EMPTY")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body("""
            {
              "items": [],
              "totalElements": 0,
              "hasNext": false
            }
            """)
        .toPact();
}
~~~

Ở đây, dùng một JSON body không có matcher nới lỏng nhằm diễn đạt một **trường hợp thật sự phải rỗng**. Đó không có nghĩa mọi phản hồi GET /api/stocks ở mọi kho đều phải có items rỗng. Hợp đồng này gắn với **provider state kho không có SKU**, để provider verifier kiểm tra đúng nhánh không dữ liệu.

Nếu API danh sách không có envelope mà trả array tại gốc:

~~~json
[]
~~~

thì interaction tương ứng có thể dùng body trực tiếp là **[]**. Không được mô tả **{"items":[]}** cho một consumer đang deserialize **List<StockItem>** từ root array.

### Mảng rỗng có bảo vệ được kiểu item không?

**Không đủ.** Trong array rỗng không có phần tử để quan sát kiểu trường **sku**, **available** hay **backorder**. Test rỗng kiểm chứng **shape và hành vi khi không có dữ liệu**. Để bảo vệ cấu trúc phần tử, cần thêm interaction **có ít nhất một item**, dùng matcher cho các field mà consumer đọc.

Hai interaction khác nhau bổ trợ nhau:

- **Rỗng:** items phải là array rỗng khi provider state quy định không có SKU.
- **Không rỗng:** items phải là array các object đúng schema khi provider state quy định có dữ liệu.

Chỉ có test rỗng thì vẫn có thể bỏ lọt lỗi provider trả item sai kiểu. Chỉ có test không rỗng thì có thể bỏ lọt lỗi client không xử lý items rỗng.

## 6. Trường hợp không rỗng: matcher cho mỗi phần tử

Khi kho có ít nhất một SKU, checkout cần một danh sách các object cùng schema. Thay vì đóng cứng đúng hai SKU và đúng hai giá trị tồn, dùng **minArrayLike** để diễn đạt số lượng tối thiểu và schema mẫu.

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact warehouseHasStockPact(PactDslWithProvider builder) {
    return builder
        .given("Kho HCM-01 có ít nhất một SKU")
        .uponReceiving("GET danh sách tồn kho không rỗng")
        .path("/api/stocks")
        .query("warehouse=HCM-01")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .minArrayLike("items", 1)
                .stringType("sku", "SKU-123")
                .integerType("available", 7)
                .booleanType("backorder", false)
            .closeObject()
            .closeArray()
            .integerType("totalElements", 1)
            .booleanType("hasNext", false))
        .toPact();
}
~~~

Đọc ngữ nghĩa:

- **items** phải là array; tùy định nghĩa matcher đang sử dụng, **minArrayLike("items", 1)** yêu cầu số lượng tối thiểu là một.
- Mỗi phần tử phải theo mẫu object có **sku là string**, **available là integer**, **backorder là boolean**.
- Giá trị ví dụ SKU-123 và 7 giúp Pact mock server dựng response cho consumer test, không bắt buộc provider thật luôn trả đúng SKU-123 hay 7.
- **totalElements** và **hasNext** được kiểm tra kiểu; chỉ matcher kiểu **không bảo đảm** totalElements bằng độ dài items hay hasNext chính xác theo thuật toán phân trang.

**Đối chiếu với mảng rỗng:** matcher với min = 1 phải làm response **items: []** thất bại trong provider state “có ít nhất một SKU”. Ở state “kho rỗng”, interaction khác kiểm tra **items: []** hợp lệ. Hai trạng thái không mâu thuẫn vì chúng mô tả các điều kiện khác nhau.

### Cẩn thận khi chọn số lượng tối thiểu

Nếu API cho phép mảng rỗng trong điều kiện bình thường, áp **minArrayLike với min 1** cho mọi response có thể là quá chặt. Ngược lại, nếu consumer dùng **items.get(0)** mà không kiểm tra rỗng, một matcher cho phép 0 phần tử sẽ không bảo vệ giả định đó.

Quyết định đúng cần dựa trên behavior và provider state. Ví dụ **GET danh sách theo kho** có thể hợp lệ khi rỗng, trong khi **GET các tùy chọn giao hàng đã được xác thực là luôn có ít nhất một lựa chọn** có thể cần min 1 trong những điều kiện nhất định.

## 7. Kiểm thử client Java/Spring với cả hai trường hợp

Định nghĩa DTO:

~~~java
import java.util.List;

public record StockItem(
    String sku,
    int available,
    boolean backorder
) {}

public record StockListResponse(
    List<StockItem> items,
    int totalElements,
    boolean hasNext
) {}
~~~

HTTP client trong checkout-service có thể sử dụng Spring RestClient:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient rest;

    public InventoryClient(String baseUrl) {
        this.rest = RestClient.builder().baseUrl(baseUrl).build();
    }

    public StockListResponse getStockByWarehouse(String warehouse) {
        return rest.get()
            .uri(builder -> builder
                .path("/api/stocks")
                .queryParam("warehouse", warehouse)
                .build())
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(StockListResponse.class);
    }
}
~~~

Trong consumer Pact test, khởi chạy mock server và truyền **mockServer.getUrl()** cho client. Hai phương thức JUnit 5 minh họa:

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class StockListConsumerPactTest {

    // Đặt hai phương thức @Pact emptyWarehousePact(...)
    // và warehouseHasStockPact(...) ở cùng lớp test.

    @Test
    @PactTestFor(pactMethod = "emptyWarehousePact")
    void hienThiKhoRong(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockListResponse response = client.getStockByWarehouse("HCM-EMPTY");

        assertNotNull(response);
        assertNotNull(response.items());
        assertTrue(response.items().isEmpty());
        assertEquals(0, response.totalElements());
        assertFalse(response.hasNext());
    }

    @Test
    @PactTestFor(pactMethod = "warehouseHasStockPact")
    void docDuocMangCoPhanTu(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockListResponse response = client.getStockByWarehouse("HCM-01");

        assertNotNull(response);
        assertNotNull(response.items());
        assertFalse(response.items().isEmpty());
        assertNotNull(response.items().get(0).sku());
    }
}
~~~

Ví dụ giả định đã khai báo các import Pact JVM JUnit 5, JUnit assertions và DTO như trên, cùng cấu hình Jackson cho RestClient. Mục tiêu là **gọi client thật qua Pact mock server**, không chỉ so sánh hai chuỗi JSON trong JUnit.

**Hai tầng kiểm tra khác nhau:**

1. Trong consumer test, response ví dụ được mock server trả và assertion xác nhận cách client deserialize/xử lý.
2. Khi provider verification chạy, matcher trong pact đánh giá response của inventory-service thật dưới từng provider state.

Nếu response trong Pact mock server là mảng rỗng, test JUnit chỉ chứng minh client xử lý được ví dụ rỗng. **Chưa thể kết luận provider thật đã trả mảng rỗng** cho kho này nếu provider verification chưa chạy.

## 8. Cardinality: 0, 1, nhiều phần tử và số lượng tối thiểu

Khi thiết kế array, đừng chỉ hỏi “đây có phải array không?”. Hãy xác định số lượng nào **consumer cần có khả năng xử lý** và số lượng nào **provider cam kết**.

| Điều kiện cần thiết | Tình huống tiêu biểu | Hướng thể hiện/test |
| --- | --- | --- |
| Chính xác 0 phần tử | Kho test được xác định không có SKU | Interaction riêng có items: [] và state kho rỗng. |
| Ít nhất 1 phần tử | State có SKU; consumer cần hiển thị dữ liệu | Matcher theo phần tử với min = 1. |
| Có thể 0 hoặc nhiều | API danh sách nói chung | Consumer test cả rỗng và không rỗng; matcher/interaction phù hợp từng state. |
| Chính xác 1 phần tử | API quy định chỉ trả đúng một lựa chọn trong điều kiện này | Constraint số lượng chính xác nếu thật sự là cam kết. |
| Tối đa N phần tử | Pagination page size không vượt N | Matcher số lượng giới hạn nếu phiên bản hỗ trợ, và/hoặc test provider riêng. |

Một matcher **type** cho array hoặc một ví dụ có hai item không tự chứng minh server tuân thủ giới hạn page size. Nếu contract yêu cầu tối đa 20 item/trang, cần diễn đạt bằng matcher hỗ trợ giới hạn hoặc kiểm tra ở lớp test provider phù hợp.

### Số lượng response và metadata có nhất quán không?

Xem response:

~~~json
{
  "items": [
    {"sku":"SKU-123","available":7,"backorder":false}
  ],
  "totalElements": 0,
  "hasNext": false
}
~~~

Nó có thể hợp lệ hoặc không tùy ngữ nghĩa **totalElements**: tổng số kết quả trên toàn bộ trang, số phần tử trang hiện tại hay một chỉ số khác? Nếu API định nghĩa totalElements là **tổng tất cả bản ghi khớp điều kiện**, ví dụ trên thường mâu thuẫn vì đang trả ít nhất một item nhưng tổng lại là 0.

Matcher **integerType("totalElements", 1)** chỉ bảo đảm kiểu, **không bảo đảm quan hệ** totalElements với độ dài items. Tương tự, matcher cho hasNext là boolean không tự chứng minh hasNext đúng với số trang còn lại.

Đây là ví dụ cho **ràng buộc liên trường**: cần hiểu nghĩa nghiệp vụ, có thể bổ sung test provider hoặc assertion trong test tích hợp. Không tự tuyên bố Pact array matcher có thể diễn đạt mọi phép tổng hợp.

## 9. Thứ tự phần tử: khi nào phải bảo vệ, khi nào phải bỏ qua?

JSON array là một chuỗi phần tử **có thứ tự ở tầng dữ liệu**. Nhưng API có thể **cam kết thứ tự** hoặc **không cam kết thứ tự**. Hai điều này khác nhau:

**Trường hợp không cam kết thứ tự:**

~~~json
{"items":[{"sku":"SKU-123","available":7},{"sku":"SKU-124","available":0}]}
~~~

và

~~~json
{"items":[{"sku":"SKU-124","available":0},{"sku":"SKU-123","available":7}]}
~~~

Nếu checkout dùng map theo sku hoặc duyệt tất cả item để hiển thị và tự sắp xếp, hai response có thể tương đương về ý nghĩa. Một pact khóa cứng vị trí SKU-123 ở index 0 sẽ quá chặt.

**Trường hợp có cam kết thứ tự:**

~~~http
GET /api/stocks?warehouse=HCM-01&sort=available,desc
~~~

Nếu API quy định **available giảm dần**, response [7, 0] đúng, còn response [0, 7] sai. Consumer có thể lấy item đầu tiên làm SKU ưu tiên hoặc hiển thị theo thứ tự provider đã sắp.

| Câu hỏi | Không phụ thuộc thứ tự | Phụ thuộc thứ tự |
| --- | --- | --- |
| Consumer sử dụng array thế nào? | Duyệt, lọc, nhóm, sắp lại. | Lấy phần tử đầu, phân trang theo thứ tự, hiển thị top-N. |
| Provider có quyền đổi thứ tự? | Có nếu API không cam kết order. | Không tùy ý; phải tuân theo sort/rank được công bố. |
| Matcher theo mỗi phần tử có đủ không? | Có thể đủ để bảo vệ schema nếu các phần tử cùng kiểu. | Không đủ để chứng minh quan hệ sorted. |
| Test bổ sung | Kiểm tra mọi item đọc được; không assert index tùy tiện. | Kiểm tra thứ tự bằng dữ liệu phân biệt rõ và điều kiện nghiệp vụ. |

### Chọn matcher không phụ thuộc vị trí

Với danh sách **cùng một schema**, **eachLike/minArrayLike** thường phù hợp hơn một mảng giá trị cụ thể: nó kiểm tra mỗi item có các field và kiểu đã định mà không buộc ID ở một index nhất định. Nhưng đừng suy rằng **mọi array matcher** đều là matcher “bỏ qua thứ tự”; quy tắc so khớp thực tế tùy loại matcher và phiên bản Pact.

Nếu consumer **cần chắc chắn các item có mã cụ thể xuất hiện bất kể thứ tự**, matcher chỉ yêu cầu **sku là string** sẽ quá lỏng. Cần cơ chế so khớp membership/variant phù hợp nếu thư viện hỗ trợ, hoặc một test provider đảm bảo tập ID theo provider state. **Không nên dùng equality trên cả array rồi gọi đó là order-insensitive.**

### Kiểm thử sorting không chỉ là kiểm tra kiểu dữ liệu

Ví dụ một kết quả có thể được consumer xử lý:

~~~java
List<StockItem> sorted = client.getStockSortedByAvailable("HCM-01");

assertEquals(2, sorted.size());
assertTrue(sorted.get(0).available() >= sorted.get(1).available());
~~~

Assertion trên là **logic test với phản hồi mẫu từ mock server**. Nếu mock trả đúng thứ tự đã viết, assertion xanh chứng minh client đọc được thứ tự của ví dụ. Nó **không chứng minh provider thật luôn sắp giảm dần**. Để kiểm tra provider, dựng fixture có ít nhất hai số lượng khác nhau rồi chạy verification/test provider trên response thật; nếu matching rules của pact không biểu diễn được quan hệ toán học, viết một bài test provider bổ sung.

Với dữ liệu sắp xếp, cũng cần thỏa thuận quy tắc **tie-break** khi hai phần tử có available bằng nhau. Nếu API không hứa thứ tự giữa các item bằng nhau, khóa cứng thứ tự của chúng sẽ gây test đỏ không cần thiết.

## 10. Phân biệt thứ tự mảng với thứ tự key trong object

Hai object JSON sau tương đương về dữ liệu khi client đọc theo tên field:

~~~json
{"sku":"SKU-123","available":7}
~~~

~~~json
{"available":7,"sku":"SKU-123"}
~~~

Thứ tự key của object JSON thường **không phải cam kết API**. Consumer deserialize thành record hoặc map theo key, không nên yêu cầu thứ tự key phải giống chuỗi JSON mẫu.

Ngược lại, hai array có giá trị ở index khác nhau là hai chuỗi có thứ tự khác nhau. Nếu API có cam kết sorting, khác biệt ấy có thể là breaking change. **Đừng dùng so khớp chuỗi JSON thô** để kiểm tra cấu trúc; điều đó dễ gây false failure vì dấu cách hoặc thứ tự key.

Pact làm việc với cấu trúc JSON và matching rules. Dù vậy, khi viết test phụ trợ hoặc snapshot, hãy bảo đảm phương pháp assert không biến chi tiết serialization vô nghĩa thành yêu cầu hợp đồng.

## 11. Các biến thể cấu trúc: root array, envelope, object hay null

Cùng một tập bản ghi có thể được biểu diễn bằng hai kiểu API:

**Root array:**

~~~json
[
  {"sku":"SKU-123","available":7}
]
~~~

**Envelope:**

~~~json
{
  "items": [
    {"sku":"SKU-123","available":7}
  ],
  "totalElements": 1
}
~~~

Nếu client deserialize trực tiếp thành **List<StockItem>**, việc provider chuyển từ root array sang envelope sẽ làm client không còn nhận đúng cấu trúc. Ngược lại, DTO **StockListResponse** chờ field items sẽ không thể tự hiểu root array.

**Chỉ thay shape nhưng giữ HTTP 200 vẫn có thể là breaking change.** Pact phải đặt matcher ở đúng JSON path, ví dụ **$.items[*].sku** cho envelope hoặc **$[*].sku** cho root array.

Các biến thể quan trọng khác:

| Thay đổi | Rủi ro |
| --- | --- |
| items: [] → items: null | List được chuyển thành null; consumer có thể lỗi khi duyệt. |
| Bỏ field items | Consumer không có dữ liệu bắt buộc; default mapping có thể không đúng. |
| Một item object → item string | Sai schema; DTO không deserialize đúng. |
| available integer → "7" string | Có thể gây lỗi kiểu hoặc ép kiểu ngầm không mong muốn. |
| Array root → object envelope | Thay đổi JSON shape cấp cao. |
| Thêm field trong item | Thường tương thích nếu consumer bỏ qua field lạ, nhưng phụ thuộc cấu hình deserializer. |
| Đổi tên items → data | Consumer đang đọc JSON path cũ không còn tìm thấy dữ liệu. |

JSON matcher **type** bảo vệ cấu trúc và kiểu, nhưng không tự giải quyết mọi biến thể nullable/optional. Cần định nghĩa rõ trường nào **luôn có**, trường nào có thể **vắng mặt**, trường nào được phép **null** và kiểu của nó trong từng trường hợp.

### Đừng trộn schema bằng một matcher quá rộng

Nếu API lúc trả **items: []**, lúc trả **items: {}** chỉ vì không có dữ liệu, một matcher như “field items tồn tại” có thể làm test xanh giả. Hãy thống nhất một shape rõ ràng để consumer xử lý hoặc định nghĩa các biến thể được cho phép một cách có chủ đích.

## 12. Mảng có các item không cùng cấu trúc

Giả sử API trả danh sách hai loại sản phẩm:

~~~json
{
  "items": [
    {
      "kind": "PHYSICAL",
      "sku": "SKU-123",
      "available": 7,
      "warehouse": "HCM-01"
    },
    {
      "kind": "VIRTUAL",
      "sku": "GIFT-001",
      "available": 9999,
      "activationRegion": "VN"
    }
  ]
}
~~~

Consumer dùng **kind** để phân nhánh:

- PHYSICAL bắt buộc có **warehouse**.
- VIRTUAL bắt buộc có **activationRegion**.
- Cả hai có **sku** và **available**.

Một matcher **eachLike** với mẫu PHYSICAL cho mọi item có thể quá chặt: nó đòi cả item VIRTUAL cũng có warehouse. Ngược lại, một matcher chỉ kiểm tra sku là string và bỏ qua kind thì quá lỏng: consumer có thể không biết phải xử lý cấu trúc nào.

### Thiết kế hợp đồng cho biến thể hợp lệ

Có thể chọn một trong các cách:

1. **Tách endpoint hoặc trường hợp riêng** nếu API vốn phân chia vật lý/ảo theo request. Ví dụ filter kind=PHYSICAL hoặc kind=VIRTUAL.
2. **Định nghĩa từng biến thể có discriminator** (kind) và các field tương ứng, nếu phiên bản Pact hỗ trợ matcher kiểm tra sự hiện diện của nhiều biến thể trong array (ví dụ arrayContains).
3. **Dùng matcher cơ bản cho field chung** và thêm test provider/consumer để kiểm tra ràng buộc của mỗi biến thể; ghi rõ rằng test bổ sung bảo vệ những điều Pact matcher chưa diễn đạt.

Các cách này phải phản ánh **giao kèo API thực sự**. Nếu array có thể chỉ chứa PHYSICAL ở một lần gọi và chỉ chứa VIRTUAL ở lần khác, không nên buộc mọi response phải chứa **cả hai loại** chỉ vì fixture ví dụ có đủ. **arrayContains** với cả hai mẫu sẽ buộc có những biến thể đó trong response được kiểm tra; điều kiện này chỉ phù hợp khi provider state và API thật sự cam kết sự hiện diện của chúng.

### Matcher biến thể không thay cho kiểm thử parser

Ngay cả khi Pact xác nhận mỗi item có kind hợp lệ, consumer vẫn cần test cách chuyển:

~~~text
kind = PHYSICAL -> PhysicalStockItem (warehouse)
kind = VIRTUAL  -> VirtualStockItem (activationRegion)
kind = UNKNOWN  -> xử lý lỗi hoặc fallback theo thiết kế
~~~

Nếu consumer dùng Jackson polymorphic deserialization, hãy kiểm thử DTO, discriminator và cách xử lý loại chưa hỗ trợ. Pact không tự bảo đảm application code đã parse đúng từng subtype chỉ vì JSON matching rule hợp lệ.

## 13. Array với field optional, nullable và phiên bản schema

Trong API thực tế, item có thể có field tùy chọn:

~~~json
{
  "items": [
    {"sku":"SKU-123","available":7,"promotionCode":"SAVE10"},
    {"sku":"SKU-124","available":0}
  ]
}
~~~

Nếu promotionCode thực sự tùy chọn, consumer phải xử lý cả **có field** và **không có field**. Matcher yêu cầu promotionCode xuất hiện trên **mọi item** sẽ quá chặt. Nhưng matcher bỏ qua promotionCode hoàn toàn cũng có thể quá lỏng nếu consumer có nhánh nghiệp vụ đọc trường này.

Tương tự:

~~~json
{"sku":"SKU-123","promotionCode":null}
~~~

khác với việc không có promotionCode. Một schema hợp đồng rõ ràng cần xác định **vắng mặt** và **null** có tương đương về nghiệp vụ hay không. Không tự coi chúng tương đương vì trong Java cả hai đôi khi có thể ánh xạ về null.

**Chiến lược test:** tạo interaction hoặc tình huống có thể tái lập cho item có promotionCode, item thiếu promotionCode và item null nếu API cho phép. Consumer test kiểm tra hành vi từng trường hợp. Provider verification và matcher phải phù hợp với các dạng được cam kết. Hãy dựa vào khả năng hỗ trợ optional/null của phiên bản Pact, không thay chúng bằng regex match mọi thứ.

### Thêm field mới có phá vỡ hợp đồng không?

Thông thường consumer có thể bỏ qua field JSON mới trong object. Tuy nhiên, Jackson có thể được cấu hình **FAIL_ON_UNKNOWN_PROPERTIES**, hoặc consumer có cơ chế ánh xạ nghiêm ngặt. Do đó, “thêm field là tương thích” chỉ đúng khi consumer thật sự chấp nhận field mới và công cụ matching không yêu cầu toàn bộ object phải giống hệt.

Đây là lý do Pact consumer test nên dùng **HTTP client thật của ứng dụng**, không chỉ kiểm tra JSON body bằng một parser đơn giản khác với cấu hình production.

## 14. Pact matching rule không phải bộ kiểm tra mọi bất biến dữ liệu

Ngoài kiểu và số lượng phần tử, nhiều hệ thống còn có **ràng buộc quan hệ**:

- Không có hai item cùng SKU trong cùng một trang.
- Mỗi item phải thuộc warehouse đã yêu cầu.
- **totalElements** phải phù hợp với ngữ nghĩa của phân trang.
- Các giá trị available phải được sắp giảm dần khi sort=available,desc.
- Nếu kind=VIRTUAL thì phải có activationRegion; nếu kind=PHYSICAL thì phải có warehouse.
- Trong giỏ hàng, tổng các line amount phải bằng totalAmount.

Không phải mọi yêu cầu này đều được biểu diễn đầy đủ bằng **eachLike, minArrayLike, type hoặc regex**. Một type matcher cho sku có thể chấp nhận hai item cùng SKU. Một integer matcher cho available có thể chấp nhận số âm nếu contract nghiệp vụ không cho phép.

Khi thiếu matcher tương ứng:

1. Xác định rõ **điều kiện consumer thực sự cần**.
2. Giữ matching rules bảo vệ phần kiểu/shape có thể diễn đạt.
3. Bổ sung **assertion trong consumer test** cho cách consumer dùng dữ liệu mẫu.
4. Bổ sung **provider test/integration test** cho bất biến phải đúng với response thực và các fixture đại diện.
5. Không tuyên bố provider được kiểm tra bất biến đó chỉ vì Pact verification đã xanh với matcher kiểu.

Ví dụ, Pact verifier có thể xác nhận array chứa các object đúng schema nhưng **không xác nhận** response tuân theo sort query nếu matching rules chỉ mô tả kiểu phần tử. Phạm vi bằng chứng cần được ghi rõ trong test và review hợp đồng.

## 15. Provider state: chìa khóa để kiểm thử rỗng, nhiều phần tử và order

Mỗi tình huống nên có provider state độc lập:

| Tình huống | Provider state đề xuất | Dữ liệu test |
| --- | --- | --- |
| Danh sách rỗng | “Kho HCM-EMPTY không có SKU” | Không có item cho kho này. |
| Danh sách có dữ liệu | “Kho HCM-01 có ít nhất một SKU” | Có SKU-123 với available integer. |
| Kiểm tra thứ tự | “Kho HCM-SORT có SKU tồn 1, 7 và 3” | Ba item với giá trị phân biệt, sort giảm dần mong 7, 3, 1. |
| Biến thể cấu trúc | “Kho HCM-MIX có hàng vật lý và hàng ảo” | Có item PHYSICAL và VIRTUAL với field đúng loại. |
| Field tùy chọn | “Kho HCM-OPTION có item có và không có promotionCode” | Fixture thể hiện cả hai trường hợp. |

Khi chạy **Pact consumer test**, mock server trả example body theo interaction; nó **không tự dựng các bản ghi trên database provider**. Trong **provider verification**, handler cho state chuẩn bị fixture của inventory-service thật để response có ý nghĩa.

Nếu test rỗng thất bại do kho HCM-EMPTY vô tình có item từ một test khác, đó có thể là **lỗi cô lập dữ liệu**, không phải lý do bỏ matcher array rỗng. Nếu sort test thất bại vì fixture chỉ có hai giá trị bằng nhau, fixture chưa đủ để phát hiện lỗi sorting.

Với ứng dụng Spring, nên dùng database/test schema riêng, transaction rollback hoặc fixture có thể reset theo state. Không sử dụng database production, không phụ thuộc thứ tự thực thi và không để hai test cùng sửa dữ liệu dùng chung khiến verification chập chờn.

## 16. Spring Cloud Contract và WireMock: góc nhìn tương ứng

Trong **Spring Cloud Contract (SCC)**, contract DSL có thể được dùng để sinh test provider và stub thường chạy qua **WireMock/Stub Runner**. Ví dụ phản hồi **danh sách rỗng**:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'warehouse_empty'
    request {
        method 'GET'
        url '/api/stocks?warehouse=HCM-EMPTY'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            items: [],
            totalElements: 0,
            hasNext: false
        )
    }
}
~~~

Contract trên mô tả một **response mẫu có items rỗng** trong state/request cụ thể. Đối với danh sách có dữ liệu, SCC có bodyMatchers để diễn đạt kiểu, số lần xuất hiện hoặc pattern tùy DSL/phiên bản; hãy dùng matcher được bộ sinh test của dự án hỗ trợ thay vì khẳng định mọi biến thể matcher đều có cùng tên như Pact JVM.

So sánh:

| Vấn đề | Pact | Spring Cloud Contract / WireMock |
| --- | --- | --- |
| Nguồn interaction | Consumer viết Pact DSL và chạy mock server. | Contract DSL do nhóm quản lý, thường ở provider hoặc repo dùng chung. |
| Stub cho consumer | Pact mock server dùng response mẫu từ interaction. | Stub sinh từ contract, thường được phục vụ bằng WireMock. |
| Kiểm tra provider | Pact provider verification dùng pact file và provider states. | Test provider được SCC sinh từ DSL. |
| Mảng rỗng | Interaction với body [] hoặc items: []. | Contract response có array rỗng được dùng trong generated test/stub. |
| Kiểu/số lượng item | Matcher Pact cho array/phần tử. | bodyMatchers/matcher theo khả năng của SCC. |
| Quản lý phiên bản | Pact Broker lưu pact và kết quả verify theo version. | Contract/stub artifact có version trong build/repository của nhóm. |

**WireMock trả một JSON mẫu không tự chứng minh provider thật tương thích**. Với Pact, cần provider verification; với SCC, cần chạy provider tests được sinh từ contract. Không được coi một stub JSON có items rỗng là bằng chứng API thật đã xử lý trường hợp rỗng.

## 17. Ma trận thay đổi tương thích cho JSON array

Giả sử checkout-service đang phụ thuộc vào các quy tắc bài học đã mô tả:

| Thay đổi provider | Kết quả mong đợi | Giải thích |
| --- | --- | --- |
| HCM-EMPTY vẫn trả 200 với items: [] | Qua | Đúng provider state và cấu trúc rỗng. |
| HCM-EMPTY trả items: null | Trượt | JSON null khác array rỗng. |
| HCM-EMPTY bỏ field items | Trượt khi field bắt buộc | Consumer không nhận được danh sách theo contract. |
| HCM-EMPTY đổi thành 204 | Trượt nếu contract là 200 + JSON | Mã status và body semantics đã thay đổi. |
| HCM-01 có thêm một SKU cùng schema | Qua với matcher array cho phép nhiều item | Không cần khóa đúng số lượng nếu consumer không phụ thuộc số lượng cố định. |
| HCM-01 trả available là "7" | Trượt | String khác integer theo matcher và DTO. |
| HCM-01 trả items: [] dù state có SKU | Trượt với min 1 | Vi phạm cardinality đã cam kết trong state này. |
| HCM-01 đổi thứ tự khi API không cam kết order | Nên qua nếu matcher không khóa vị trí | Không biến chi tiết tùy ý thành breaking change. |
| sort=available,desc trả [1, 7, 3] | Phải được phát hiện bằng test order thích hợp | Matcher type đơn thuần có thể không phát hiện. |
| Thêm field category vào mỗi item | Thường tương thích | Nếu client bỏ qua field lạ và matcher không cấm. |
| Root array chuyển thành envelope | Phá vỡ với client đọc root array | DTO/JSON path không còn khớp. |
| Item VIRTUAL thiếu activationRegion | Phá vỡ nếu consumer cần field này | Matcher/type theo biến thể hoặc test provider phải phát hiện. |
| Hai item có cùng SKU | Tùy contract | Nếu yêu cầu uniqueness, cần test bất biến; matcher kiểu không đủ. |

Những dòng “nên qua” hoặc “thường tương thích” chỉ đúng theo **hành vi consumer, provider state và matcher đã chọn**. Không suy ra tất cả thư viện có cùng hành vi với unexpected fields hoặc cùng cơ chế matcher mảng.

## 18. Đưa matching rules vào CI/CD và Pact Broker

Một quy trình với Pact thường gồm:

1. **Consumer CI** chạy Pact tests với HTTP client Java/Spring thật, sinh pact file gồm interaction rỗng và không rỗng cùng matcher.
2. CI **publish pact** lên Pact Broker với consumer version/commit và branch tương ứng. Nếu dùng matcher nâng cao, bảo đảm pact specification/toolchain phiên bản dùng trong hệ thống hỗ trợ.
3. **Provider CI** lấy pact cần xác minh, thiết lập provider states riêng cho kho rỗng, kho có item và biến thể đã khai báo; chạy provider verification trên inventory-service thật.
4. Provider publish **kết quả verification gắn với provider version**. Một kết quả xanh không tự áp dụng cho mọi phiên bản provider khác.
5. Trước triển khai, dùng **can-i-deploy** để kiểm tra tổ hợp phiên bản có bằng chứng tương thích với môi trường đích.

Nếu consumer chuyển từ root array sang envelope, đó là thay đổi schema quan sát được. Pact mới cần được kiểm tra với các phiên bản provider có thể triển khai; không nên chỉ dựa vào consumer mock test xanh hoặc verification của pact cũ.

**Contract drift** có thể xảy ra khi consumer test vẫn dùng response mẫu cũ hoặc provider verification không chạy trên bản mới. Quản lý version và trạng thái verification giúp nhận ra sự lệch này. Tuy nhiên, Broker không tự biết rằng sorting sai nếu không có contract/test mô tả nghĩa sorting.

## 19. Bài tập: thiết kế đúng ba loại array

Một API đặt hàng trả:

~~~http
GET /api/shipping-options?orderId=ORD-508 HTTP/1.1
Accept: application/json
~~~

Khi không có lựa chọn vận chuyển:

~~~json
{"options":[],"currency":"VND"}
~~~

Khi có lựa chọn:

~~~json
{
  "options": [
    {"code":"STANDARD","fee":18000,"etaDays":4},
    {"code":"EXPRESS","fee":35000,"etaDays":1}
  ],
  "currency":"VND"
}
~~~

Với tham số **sort=fee,asc**, API cam kết phí vận chuyển tăng dần. Consumer dùng phần tử đầu tiên làm lựa chọn rẻ nhất.

### Yêu cầu

1. Định nghĩa một interaction cho danh sách rỗng và một interaction có lựa chọn.
2. Chọn matcher cho code, fee, etaDays. Fee là number hay integer theo giao kèo? Có cần giới hạn giá trị không âm?
3. Giải thích vì sao dùng min 1 cho mọi response sẽ sai nếu API cho phép options rỗng.
4. Chọn cách kiểm tra **sort=fee,asc** mà không đóng cứng giá trị phí vào một fixture duy nhất.
5. Nếu một loại shipping option mới có trường **pickupPoint** còn loại cũ không có, bạn sẽ xử lý biến thể schema thế nào?
6. Viết một consumer test xác nhận **options: []** dẫn đến UI/state “Chưa có lựa chọn vận chuyển”, không phải lỗi JSON.

### Định hướng đối chiếu

| Câu hỏi | Hướng giải quyết |
| --- | --- |
| Hai interaction | State không có lựa chọn → 200 + []; state có lựa chọn → 200 + array item đúng schema. |
| Matcher fee | Chọn integer nếu API biểu diễn số tiền bằng đơn vị VND nhỏ nhất dưới dạng số nguyên; thêm ràng buộc miền nếu consumer cần. |
| Min 1 | Chỉ đúng trong state đã cam kết có lựa chọn; sẽ từ chối state rỗng hợp lệ. |
| Order | Dựng ít nhất hai mức fee khác nhau, kiểm tra output thật tăng dần ở test provider; consumer test xác nhận client giữ đúng dữ liệu mẫu. |
| Biến thể | Dùng discriminator/interaction theo loại hoặc matcher biến thể hỗ trợ; test từng schema được consumer dùng. |
| No data | DTO trả array/list rỗng, không null/exception; UI hiển thị trạng thái phù hợp. |

### Bài tập phát hiện hợp đồng quá lỏng

Một pact chỉ kiểm tra:

~~~json
{"options":[]}
~~~

Hãy liệt kê những lỗi provider sẽ không được interaction này bao phủ: fee sai kiểu ở option có dữ liệu, etaDays vắng mặt, sắp xếp sai, option lặp code, loại mới không parse được, currency sai. Sau đó đề xuất **những interaction và lớp kiểm thử cần bổ sung**, thay vì cố biến interaction rỗng thành bài test mọi hành vi.

## 20. Checklist khi review matcher cho array

- [ ] Xác định rõ root array hay object envelope.
- [ ] Có interaction cho array rỗng nếu consumer phải xử lý trường hợp này.
- [ ] Có interaction không rỗng để bảo vệ schema từng item.
- [ ] Không coi [], null, field vắng mặt và body trống là tương đương.
- [ ] Chọn matcher type/equality/regex phù hợp cho các field được consumer đọc.
- [ ] Chỉ dùng min/max/cardinality khi số lượng thật sự là cam kết trong provider state tương ứng.
- [ ] Không khóa index hoặc thứ tự item nếu API không hứa order.
- [ ] Nếu API hứa sort, có test với dữ liệu phân biệt được thứ tự đúng/sai.
- [ ] Nếu có biến thể item, kiểm tra discriminator và schema của từng loại.
- [ ] Kiểm tra optional/nullable theo hành vi consumer; không nới tất cả thành bất kỳ JSON value.
- [ ] Không coi matcher kiểu là bằng chứng uniqueness, tổng, hoặc quan hệ liên trường.
- [ ] Pact consumer test gọi HTTP client Java/Spring thật qua Pact mock server.
- [ ] Provider states được dựng độc lập trong provider verification.
- [ ] Matcher nâng cao được hỗ trợ bởi cùng phiên bản Pact Specification/tooling trên hai phía.
- [ ] Pact artifact và kết quả verification gắn đúng version trong CI/CD.

## 21. Kết luận

Ba câu hỏi quyết định chất lượng hợp đồng cho JSON array là: **mảng có được phép rỗng không, thứ tự có mang ý nghĩa nghiệp vụ không, và mọi phần tử có cùng cấu trúc không?**

Với **Pact JVM**, hãy dùng interaction rỗng để bảo vệ phản hồi **[]** trong đúng provider state, matcher theo mẫu phần tử và cardinality cho danh sách có dữ liệu, và matcher biến thể khi công cụ hỗ trợ cùng schema API yêu cầu. Không biến ví dụ gồm hai SKU thành danh sách cố định nếu consumer chỉ cần cấu trúc; nhưng cũng không thay kiểm tra ràng buộc nghiệp vụ bằng một matcher type quá lỏng.

Trong Java/Spring, **consumer test** cần gọi client thật qua Pact mock server, còn **provider verification** phải kiểm tra inventory-service thật với state tái lập được. Những ràng buộc như sorting, uniqueness hoặc quan hệ tổng hợp có thể cần test bổ sung. Khi pact file và kết quả verification được gắn với phiên bản trên Pact Broker và CI/CD, nhóm có cơ sở phát hiện thay đổi phá vỡ tích hợp mà vẫn cho phép API phát triển ở những chi tiết consumer không phụ thuộc.
