# So khớp mảng theo từng phần tử và giới hạn kích thước

## Mục tiêu bài học

Trong kiểm thử hợp đồng với **Pact**, response thường chứa danh sách sản phẩm, dòng đơn hàng, quyền, địa chỉ hoặc kết quả tìm kiếm. Nếu so sánh toàn bộ mảng bằng giá trị cố định, hợp đồng dễ vỡ khi dữ liệu thay đổi hợp lệ. Nếu chỉ kiểm tra rằng response có một mảng, hợp đồng lại quá lỏng và có thể bỏ sót phần tử sai cấu trúc hoặc số lượng không được phép.

Sau bài này, bạn có thể:

- Phân biệt so khớp mảng theo giá trị/vị trí với so khớp theo mẫu cho từng phần tử.
- Dùng các matcher mảng của Pact JVM như each-like, min, max và min-max để diễn tả số phần tử được chấp nhận.
- Hiểu vai trò của ví dụ mẫu, quy tắc matching và provider state trong consumer test và provider verification.
- Xử lý mảng rỗng, mảng lồng nhau, thứ tự, phần tử không hợp lệ và các biên kích thước.
- Chọn mức ràng buộc vừa đủ để bảo vệ nhu cầu thực tế của consumer mà không khóa cứng dữ liệu biến động.

## 1. Vì sao mảng cần quy tắc khớp riêng?

Giả sử dịch vụ Catalog cung cấp danh sách sản phẩm cho Checkout:

~~~http
GET /api/v1/catalog/items HTTP/1.1
Accept: application/json
~~~

Response có thể trông như sau:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "sku": "sku-42",
      "name": "Coffee",
      "priceMinor": 199000,
      "available": true
    },
    {
      "sku": "sku-57",
      "name": "Tea",
      "priceMinor": 89000,
      "available": true
    }
  ]
}
~~~

Checkout cần biết mỗi phần tử có SKU, tên, giá và trạng thái còn hàng. Số sản phẩm thực tế phụ thuộc dữ liệu và bộ lọc; hôm nay có hai sản phẩm, ngày mai có thể có bảy. Hợp đồng nên bảo vệ **cấu trúc và giới hạn mà client phụ thuộc**, chứ không nên mặc định rằng danh sách luôn có đúng hai SKU mẫu.

Có ba khía cạnh khác nhau:

1. **Kiểu và cấu trúc:** items phải là array; từng phần tử phải là object có các trường cần thiết với kiểu phù hợp.
2. **Số lượng:** mảng có thể phải có ít nhất một phần tử, không vượt quá một giới hạn, hoặc nằm trong một khoảng.
3. **Ngữ nghĩa của danh sách:** thứ tự có ý nghĩa hay không, có cho phép trùng phần tử không, có thể rỗng không, và các phần tử có cùng một cấu trúc hay thuộc nhiều biến thể.

Một matcher chỉ giải quyết các điều kiện mà nó được thiết kế để kiểm tra. Matcher kiểu dữ liệu không tự chứng minh rằng danh sách đã sắp xếp đúng, không có SKU trùng, hoặc giá của từng sản phẩm thỏa quy tắc nghiệp vụ.

## 2. Hai cách nhìn về mảng trong Pact

### 2.1. So khớp cố định

Khi không khai báo matcher thích hợp, Pact so sánh response theo nội dung ví dụ của hợp đồng. Với mảng, nội dung và thứ tự phần tử trong ví dụ trở thành một phần của kỳ vọng. Cách này phù hợp khi **danh sách cụ thể là điều consumer yêu cầu**, ví dụ API trả về hai mục cấu hình cố định hoặc một tập lựa chọn có thứ tự đã được quy định.

Ví dụ response mong đợi:

~~~json
{
  "priorityLabels": ["URGENT", "NORMAL"]
}
~~~

Nếu thứ tự là một cam kết, việc provider trả về NORMAL trước URGENT có thể là thay đổi quan sát được. So khớp cố định sẽ giúp phát hiện thay đổi này. Tuy nhiên, nếu mảng chứa dữ liệu từ database, danh sách tăng giảm tự nhiên, việc khóa cứng từng phần tử làm test thất bại dù API vẫn đáp ứng consumer.

### 2.2. So khớp theo mẫu cho từng phần tử

Khi mỗi phần tử có cùng cấu trúc nhưng giá trị thay đổi, dùng matcher kiểu **each-like**. Ý nghĩa là: ví dụ đầu vào mô tả hình dạng một phần tử; các matcher bên trong được áp dụng cho từng phần tử thực tế của mảng.

Ví dụ mẫu:

~~~json
{
  "items": [
    {
      "sku": "sku-42",
      "name": "Coffee",
      "priceMinor": 199000,
      "available": true
    }
  ]
}
~~~

Hợp đồng có thể chấp nhận một hoặc nhiều phần tử, miễn mỗi phần tử thỏa cấu trúc đã khai báo. SKU thực tế có thể là sku-57, tên có thể là Tea và giá có thể thay đổi; matcher kiểu dữ liệu vẫn kiểm tra các trường cần thiết.

Điều này **không có nghĩa** Pact bỏ qua toàn bộ mảng. Pact vẫn kiểm tra:

- Giá trị tại đường dẫn được gắn matcher có đúng kiểu hoặc điều kiện đã khai báo không.
- Những trường được mô tả trong ví dụ có xuất hiện và khớp theo matcher tương ứng không.
- Mảng có thỏa giới hạn kích thước được đặt ra không.
- Các trường không có matcher riêng vẫn được xử lý theo quy tắc mặc định của Pact.

Với mảng đồng nhất, each-like thường là lựa chọn phù hợp. Với mảng có các loại phần tử khác cấu trúc (ví dụ một kết quả có thể là Product hoặc Bundle), một mẫu duy nhất có thể quá chặt hoặc không diễn đạt được các biến thể. Khi dùng Pact Specification V4, xem xét matcher **array-contains** cho các biến thể; nếu không, tạo các interaction riêng phù hợp với hành vi consumer cần kiểm tra.

## 3. Giới hạn số phần tử: min, max và min-max

Một mảng có thể đúng cấu trúc nhưng sai số lượng. Ví dụ Checkout chỉ hiển thị tối đa 20 sản phẩm mỗi trang; response có 200 sản phẩm có thể gây tải lớn, lỗi phân trang hoặc làm client xử lý sai.

Pact JVM cung cấp các cách khai báo array-like với giới hạn kích thước. Tên API cụ thể có thể khác nhẹ theo phiên bản Pact JVM, nhưng các dạng thường dùng gồm:

| Dạng matcher | Ý nghĩa | Ví dụ yêu cầu |
| --- | --- | --- |
| each-like / eachLike | Áp dụng mẫu phần tử cho từng phần tử; mặc định cần tối thiểu một ví dụ/phần tử | Mỗi item có sku và price |
| min-array-like / minArrayLike | Đặt số phần tử tối thiểu | Danh sách kết quả phải có ít nhất 1 item |
| max-array-like / maxArrayLike | Đặt số phần tử tối đa | Một trang không có quá 20 item |
| min-max-array-like / minMaxArrayLike | Đặt cả cận dưới và cận trên | Một trang có từ 1 đến 20 item |

### 3.1. Chỉ đặt cận dưới

Nếu consumer cần ít nhất một phần tử, nhưng không có giới hạn trên trong hợp đồng:

~~~java
new PactDslJsonBody()
    .minArrayLike("items", 1)
        .stringType("sku", "sku-42")
        .stringType("name", "Coffee")
        .numberType("priceMinor", 199000)
    .closeObject()
    .closeArray();
~~~

Kết quả mẫu chứa một item; quy tắc min cho biết response thực tế không được có ít hơn một item. Mảng có nhiều item hơn vẫn được chấp nhận nếu các phần tử đều khớp mẫu.

### 3.2. Chỉ đặt cận trên

Nếu danh sách có thể rỗng nhưng không được vượt quá 20 phần tử, có thể dùng matcher max-array-like:

~~~java
new PactDslJsonBody()
    .maxArrayLike("items", 20)
        .stringType("sku", "sku-42")
        .numberType("priceMinor", 199000)
    .closeObject()
    .closeArray();
~~~

Hãy kiểm tra cách phiên bản Pact JVM đang dùng biểu diễn mảng rỗng với matcher này. Nếu API hoặc phiên bản cụ thể không cho phép ví dụ mẫu phù hợp với trường hợp rỗng, mô tả interaction rỗng riêng bằng mảng rỗng cố định, và interaction không rỗng bằng each-like. Không suy luận rằng một ví dụ each-like mặc định sẽ tự chấp nhận mảng rỗng.

### 3.3. Đặt cả cận dưới và cận trên

Đối với API phân trang, hợp đồng có thể yêu cầu từ 1 đến 20 sản phẩm trong một response không rỗng:

~~~java
new PactDslJsonBody()
    .minMaxArrayLike("items", 1, 20)
        .stringType("sku", "sku-42")
        .stringType("name", "Coffee")
        .numberType("priceMinor", 199000)
        .booleanType("available", true)
    .closeObject()
    .closeArray();
~~~

Ở đây:

- Response có 1 item: thỏa giới hạn số lượng.
- Response có 20 item: thỏa giới hạn số lượng.
- Response có 0 item: vi phạm cận dưới.
- Response có 21 item: vi phạm cận trên.
- Dù số lượng nằm trong khoảng, chỉ cần một item sai cấu trúc hoặc kiểu trường là verification vẫn phải thất bại.

Nếu cần **đúng N phần tử**, có thể dùng min-max với cận dưới và cận trên đều bằng N nếu phiên bản DSL hỗ trợ, hoặc dùng mảng cố định với so khớp mặc định. Chọn cách thể hiện sao cho người đọc hiểu rõ kích thước cố định là cam kết API, không chỉ là số lượng trong dữ liệu ví dụ.

## 4. Ví dụ Pact JVM hoàn chỉnh cho API phân trang

Giả sử Catalog có endpoint lấy trang đầu tiên, mỗi trang chứa tối đa 20 sản phẩm. Checkout cần một trang không rỗng và cần các trường sku, name, priceMinor, available.

Ví dụ consumer Pact test dùng Pact JVM JUnit 5 và Java DSL. Import và dependency được lược bỏ; hãy đối chiếu API builder với phiên bản Pact JVM của dự án:

~~~java
@ExtendWith(PactConsumerTestExt.class)
class CatalogContractTest {

    @Pact(consumer = "checkout", provider = "catalog")
    RequestResponsePact catalogPage(PactDslWithProvider builder) {
        PactDslJsonBody response = new PactDslJsonBody()
            .minMaxArrayLike("items", 1, 20)
                .stringType("sku", "sku-42")
                .stringType("name", "Coffee")
                .numberType("priceMinor", 199000)
                .booleanType("available", true)
            .closeObject()
            .closeArray()
            .integerType("page", 0)
            .integerType("pageSize", 20);

        return builder
            .given("catalog has products for the first page")
            .uponReceiving("checkout requests the first catalog page")
            .path("/api/v1/catalog/items?page=0")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(response)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "catalogPage")
    void checkoutCanReadCatalogPage(MockServer mockServer) {
        // Trong dự án thật, cấu hình CatalogClient dùng base URL
        // của mockServer để kiểm tra chính client production.
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        CatalogPage page = client.getPage(0);

        assertNotNull(page);
        assertFalse(page.items().isEmpty());
        assertTrue(page.items().size() <= 20);
        assertNotNull(page.items().get(0).sku());
    }
}
~~~

Ví dụ này tập trung vào ý nghĩa matcher, không phải một lớp CatalogClient hoàn chỉnh. Các phương thức builder như minMaxArrayLike, closeObject, closeArray và booleanType cần có trong phiên bản Pact JVM được chọn. Nếu phiên bản dự án dùng tên hoặc overload khác, điều chỉnh cú pháp theo API tương ứng mà vẫn giữ nguyên ý nghĩa min=1, max=20 và matcher cho từng item.

Điều quan trọng là consumer test phải chạy **client thực của Checkout** qua mock server Pact. Nếu test chỉ tạo một JSON thủ công rồi parse bằng ObjectMapper, nó không chứng minh Pact mock server và client tích hợp đúng với nhau.

## 5. Ví dụ mảng lồng nhau

Response đơn hàng thường có mảng đơn hàng và trong mỗi đơn hàng có mảng dòng hàng:

~~~json
{
  "orders": [
    {
      "orderId": "ord-100",
      "lines": [
        {
          "sku": "sku-42",
          "quantity": 2
        }
      ]
    }
  ]
}
~~~

Nếu Checkout chỉ xử lý đơn hàng có ít nhất một dòng và không quá 50 dòng, có thể mô tả giới hạn ở cả hai cấp:

~~~java
new PactDslJsonBody()
    .minMaxArrayLike("orders", 1, 10)
        .stringType("orderId", "ord-100")
        .minMaxArrayLike("lines", 1, 50)
            .stringType("sku", "sku-42")
            .numberType("quantity", 2)
        .closeObject()
        .closeArray()
    .closeObject()
    .closeArray();
~~~

Mỗi matcher giới hạn một mảng tại một đường dẫn khác nhau:

- orders: từ 1 đến 10 đơn hàng.
- lines trong từng order: từ 1 đến 50 dòng.
- Mỗi line phải có sku dạng chuỗi và quantity dạng số theo matcher đã chọn.

Không nên nhầm hai giới hạn này với giới hạn tổng số dòng của cả response. Nếu có 10 đơn hàng, mỗi đơn có tối đa 50 dòng, tổng số line có thể lên đến 500. Muốn giới hạn tổng số phần tử, API cần biểu diễn hoặc kiểm tra quy tắc đó ở một cấp thích hợp; hai matcher lồng nhau không tự áp đặt một tổng chung.

Với JSON path trong matching rules, mảng lồng nhau thường được mô tả bằng wildcard cho từng cấp, ví dụ:

~~~text
$.orders[*].lines[*].sku
$.orders[*].lines[*].quantity
~~~

Đường dẫn chính xác trong Pact file được sinh bởi DSL; không tự sửa file Pact JSON được sinh. Khi điều tra lỗi, xem matcher áp dụng ở cấp array nào và các matcher trường con có được gắn vào đúng đường dẫn wildcard hay không.

## 6. Phần tử nào được kiểm tra và thứ tự có ý nghĩa gì?

### 6.1. Mẫu chung cho mọi phần tử

Với each-like, một phần tử mẫu mô tả cấu trúc cần có ở mỗi phần tử thực tế. Ví dụ mẫu:

~~~json
{
  "items": [
    {
      "sku": "sku-42",
      "priceMinor": 199000
    }
  ]
}
~~~

Các response sau có thể hợp lệ nếu matcher cho phép giá trị động và số lượng:

~~~json
{
  "items": [
    {"sku": "sku-57", "priceMinor": 89000},
    {"sku": "sku-81", "priceMinor": 250000}
  ]
}
~~~

Nhưng nếu phần tử thứ hai thiếu sku hoặc priceMinor có kiểu chuỗi thay vì số, matcher của từng phần tử sẽ phát hiện sai khác.

### 6.2. Each-like không phải matcher sắp xếp

Nếu mỗi phần tử đều được so với cùng một mẫu, matcher này không thể diễn đạt điều kiện như:

- Phần tử đầu tiên luôn có giá cao nhất.
- createdAt phải giảm dần từ phần tử đầu đến cuối.
- Không có hai item cùng SKU.
- Tổng quantity của tất cả phần tử phải bằng một giá trị.

Đây là các **ràng buộc quan hệ giữa các phần tử** hoặc quy tắc nghiệp vụ. Hãy kiểm tra chúng bằng test nghiệp vụ/provider test riêng hoặc consumer test kiểm tra hành vi cần thiết. Nếu thứ tự cụ thể là một phần của giao diện, dùng ví dụ mảng cố định và so khớp thích hợp cho thứ tự đó; đừng kỳ vọng each-like sẽ tự kiểm tra sắp xếp.

### 6.3. Mảng chứa nhiều loại phần tử

Ví dụ API trả danh sách kết quả tìm kiếm gồm Product và Category, mỗi loại có cấu trúc khác nhau. Một mẫu each-like cho Product không thể đại diện đúng cho Category.

Các lựa chọn:

1. Nếu có thể, thiết kế response với một schema phần tử chung, có discriminator/type rõ ràng và các trường ổn định.
2. Với Pact Specification V4, cân nhắc array-contains để khai báo các biến thể phần tử cần có và quy tắc của từng biến thể. Xác nhận hỗ trợ của ngôn ngữ DSL và phiên bản Pact JVM trước khi áp dụng.
3. Nếu consumer chỉ quan tâm một nhánh cụ thể, tạo interaction riêng cho nhánh đó để hợp đồng không phải mô tả mọi biến thể của API.

Không dùng each-like để làm cho một schema đa hình trở nên quá lỏng bằng cách bỏ hết các trường phân biệt. Consumer cần biết loại phần tử nào có thể xuất hiện và phải xử lý ra sao khi gặp loại mới.

## 7. Mảng rỗng, null và trường bị thiếu

Ba response dưới đây có nghĩa khác nhau:

~~~json
{"items": []}
~~~

~~~json
{"items": null}
~~~

~~~json
{}
~~~

- Mảng rỗng: trường items có tồn tại và là array, nhưng không có kết quả.
- null: trường có tồn tại nhưng giá trị không phải array.
- Trường bị thiếu: provider không gửi items.

Nếu consumer xử lý ba trường hợp khác nhau, hợp đồng phải giữ được sự khác biệt đó. Một matcher array không có nghĩa chấp nhận null hoặc thiếu trường.

Với API tìm kiếm, không có kết quả là hành vi hợp lệ. Có thể tạo interaction riêng:

~~~java
@Pact(consumer = "checkout", provider = "catalog")
RequestResponsePact emptyCatalog(PactDslWithProvider builder) {
    return builder
        .given("no products match the search")
        .uponReceiving("checkout searches for an unknown term")
        .path("/api/v1/catalog/items?q=not-found")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .array("items")
                .closeArray())
        .toPact();
}
~~~

Đây là minh họa DSL cho một mảng rỗng cố định; cú pháp khởi tạo array rỗng có thể khác theo phiên bản Pact JVM. Interaction không rỗng vẫn dùng each-like và giới hạn min/max riêng. Cách này giúp contract nói rõ: tìm thấy kết quả thì từng item có cấu trúc gì; không tìm thấy thì response là mảng rỗng.

Không nên khai báo min=1 cho endpoint có thể trả rỗng rồi ngạc nhiên khi provider verification thất bại. Ngược lại, không đặt min=0 chỉ để làm test xanh nếu consumer cần ít nhất một item để thực hiện thao tác tiếp theo.

## 8. Kiểm chứng các giới hạn kích thước ở phía provider

Consumer Pact test tạo contract và mock response theo ví dụ. **Provider verification** lấy contract đó và chạy interaction trên implementation provider thật với provider state phù hợp. Khi provider trả về mảng, Pact áp dụng matcher để kiểm tra kiểu, cấu trúc phần tử và giới hạn số lượng.

Ví dụ provider state cho trang Catalog:

~~~java
@State("catalog has products for the first page")
void firstPageHasProducts() {
    productRepository.deleteAll();
    productRepository.saveAll(List.of(
        product("sku-42", "Coffee", 199000),
        product("sku-57", "Tea", 89000)
    ));
}
~~~

Fixture phải tạo dữ liệu tách biệt, lặp lại được. Nếu test dùng chung database với test khác hoặc không xóa dữ liệu cũ, số lượng sản phẩm có thể thay đổi theo thứ tự chạy và gây lỗi ngẫu nhiên.

### Kiểm tra các biên

Với giới hạn 1 đến 20:

| Số phần tử thực tế | Kết quả theo matcher | Ý nghĩa |
| ---: | --- | --- |
| 0 | FAIL | Thấp hơn min=1 |
| 1 | PASS | Đúng cận dưới |
| 2 | PASS | Nằm trong khoảng |
| 20 | PASS | Đúng cận trên |
| 21 | FAIL | Vượt max=20 |

Provider state thông thường có thể tạo một response mẫu với hai item, nhưng điều đó chưa chắc đã kiểm tra được cận trên. Để kiểm chứng giới hạn tối đa, cần một interaction/state tạo đủ số phần tử sát biên hoặc vượt biên trong tình huống kiểm thử phù hợp. Nếu provider luôn tự giới hạn ở 20, response có 21 item phải bị matcher từ chối; nếu logic phân trang trả quá 20, provider verification phải phát hiện.

Không phải mọi cặp min/max đều cần năm interaction riêng. Chọn các tình huống mang lại bằng chứng có ích:

- Một interaction thành công với số lượng thông thường.
- Một interaction ở sát cận dưới nếu cận dưới có ý nghĩa nghiệp vụ.
- Một interaction ở sát cận trên nếu API cam kết hard limit.
- Một test âm hoặc provider test riêng để chứng minh implementation không trả vượt giới hạn.
- Interaction mảng rỗng riêng nếu endpoint cho phép không có kết quả.

Pact là công cụ kiểm tra hợp đồng tương tác, không phải công cụ đo hiệu năng. Max=20 diễn tả giới hạn response theo giao diện; nó không chứng minh endpoint xử lý nhanh khi database có hàng triệu bản ghi.

## 9. Cách chọn giới hạn có ý nghĩa với consumer

Không đặt giới hạn chỉ vì response mẫu tình cờ có một số lượng nhất định. Hãy tìm nguồn của con số:

| Nguồn giới hạn | Cách quyết định | Ví dụ |
| --- | --- | --- |
| API pagination | Provider công bố page size tối đa | Mỗi trang không quá 20 sản phẩm |
| UI/client capacity | Consumer chỉ hiển thị hoặc xử lý tối đa N item | Widget chỉ hỗ trợ tối đa 8 lựa chọn |
| Quy tắc nghiệp vụ | Quy trình không cho phép ít hơn/nhiều hơn một số phần tử | Một lệnh chuyển tiền phải có ít nhất một dòng |
| Kích thước batch | Giới hạn của endpoint nhận/gửi batch | Tối đa 100 mã tra cứu trong một request |
| Tính tùy chọn | Danh sách có thể không có phần tử | Tìm kiếm không có kết quả trả [] |

Phân biệt:

- **Giới hạn do provider cam kết:** mọi response của endpoint phải tuân thủ, ví dụ pageSize tối đa 20.
- **Giới hạn do consumer tự áp dụng:** client chỉ chọn hiển thị 8 mục nhưng API có thể trả nhiều hơn. Không biến giới hạn UI thành cam kết API nếu provider không có nghĩa vụ đó.
- **Giới hạn hiệu năng/vận hành:** max response body hoặc thời gian xử lý có thể cần kiểm tra ở lớp khác; matcher số phần tử không thay thế load test hoặc kiểm tra kích thước byte.

Nếu API trả metadata như totalCount, pageSize và items, cần hiểu quan hệ giữa chúng. Ví dụ totalCount có thể là 500 trong khi items chỉ có 20 phần tử của trang hiện tại. Không dùng matcher để buộc totalCount bằng kích thước items nếu hai trường mang ý nghĩa khác nhau.

## 10. Các lỗi matcher thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Provider trả 5 item nhưng Pact mong đúng 1 item | Mảng được khai báo bằng ví dụ cố định/equality | Dùng each-like nếu mọi phần tử có cùng cấu trúc và số lượng được phép thay đổi |
| Provider trả mảng rỗng nhưng verification fail | each-like/min=1 không cho phép zero elements | Tạo interaction rỗng riêng hoặc chọn matcher min=0 được phiên bản hỗ trợ |
| Response có 21 item vẫn pass | Không đặt max hoặc matcher không được gắn đúng cấp mảng | Dùng max/min-max và kiểm tra matching path |
| Một phần tử thiếu sku nhưng test vẫn pass | Matcher chỉ kiểm tra kiểu mảng, chưa mô tả cấu trúc phần tử | Đặt matcher cho từng trường bắt buộc trong object mẫu |
| Phần tử thứ hai có cấu trúc khác nhưng không được phát hiện | Dùng mẫu quá lỏng hoặc chỉ kiểm tra trường chung | Khai báo discriminator/biến thể và matcher phù hợp |
| Test phụ thuộc thứ tự database | Fixture không xác định hoặc test đang kiểm tra thứ tự ngầm | Sắp xếp fixture có chủ đích; chỉ khóa thứ tự nếu đó là cam kết |
| Mảng lồng nhau vượt giới hạn tổng nhưng từng mảng con đều hợp lệ | Đã đặt giới hạn riêng từng cấp, chưa có quy tắc tổng | Kiểm tra tổng bằng test nghiệp vụ/provider riêng |
| Test Pact xanh nhưng API production trả quá nhiều dữ liệu | Provider verification dùng fixture quá nhỏ, không chạm biên | Thêm state/interaction kiểm tra số lượng sát biên và vượt biên |
| Dùng matcher each-like cho danh sách nhiều loại phần tử | Một mẫu không mô tả các biến thể | Dùng schema chung, array-contains (V4) hoặc interaction riêng |

## 11. Quy trình chẩn đoán khi provider verification báo lỗi mảng

Khi Pact verification fail, đọc lỗi theo thứ tự:

1. **Đường dẫn JSON:** lỗi nằm ở items, items[2].sku hay orders[0].lines? Xác định matcher gắn vào cấp mảng hay trường con.
2. **Kiểu thực tế:** provider trả array, object, string hay null? Kiểm tra serializer và response DTO.
3. **Số lượng:** actual length có thấp hơn min hoặc cao hơn max không? Kiểm tra pagination, filter và fixture.
4. **Phần tử lỗi:** chỉ số nào thiếu trường, sai kiểu hoặc không thỏa regex/giá trị?
5. **Nguồn contract:** matcher được sinh từ consumer test/version nào? Có đang xác minh Pact cũ hoặc nhầm provider version không?
6. **Provider state:** dữ liệu được seed đúng chưa, có dữ liệu tồn dư hoặc thứ tự chạy ảnh hưởng không?

Đừng vội nới matcher khi test fail. Trước tiên xác định response sai vì implementation lỗi, fixture sai, contract lỗi thời hay matcher đang mô tả một giới hạn không còn đúng. Nếu yêu cầu API đã thay đổi, cập nhật contract qua đúng quy trình version/review và xác minh consumer chịu ảnh hưởng.

## 12. Bài tập thực hành

Xây dựng contract cho endpoint Catalog trả danh sách sản phẩm theo trang:

~~~json
{
  "items": [
    {
      "sku": "sku-42",
      "name": "Coffee",
      "priceMinor": 199000,
      "available": true
    }
  ],
  "page": 0,
  "pageSize": 20
}
~~~

Thực hiện các bước:

1. Viết consumer Pact test cho response có từ 1 đến 20 sản phẩm; dùng matcher each-like cho từng item và matcher thích hợp cho page/pageSize.
2. Thay đổi giá trị sku, name và priceMinor của item thứ hai trong fixture provider. Xác nhận provider vẫn thỏa hợp đồng khi kiểu và cấu trúc đúng.
3. Bỏ trường sku ở một phần tử hoặc đổi priceMinor thành string. Xác nhận provider verification thất bại.
4. Tạo state trả về 21 sản phẩm. Xác nhận cận trên 20 được thực thi.
5. Tạo interaction tìm kiếm không có kết quả, trả items là mảng rỗng. Xác nhận interaction rỗng có quy tắc riêng, không làm yếu hợp đồng danh sách không rỗng.
6. Thử mảng orders chứa lines lồng nhau; đặt giới hạn riêng cho số orders và số lines mỗi order. Ghi rõ vì sao hai giới hạn không tương đương giới hạn tổng lines.
7. Nếu thứ tự kết quả là một cam kết, viết test riêng chứng minh thứ tự; không giả định each-like kiểm tra thứ tự sắp xếp.

**Tiêu chí đạt:** contract chấp nhận dữ liệu động hợp lệ, từ chối phần tử sai cấu trúc và số lượng ngoài giới hạn, phân biệt mảng rỗng với null/trường thiếu, và có thể tái lập kết quả nhờ provider state cô lập.

## Tổng kết

Trong Pact, matcher each-like giúp áp dụng một mẫu cấu trúc cho từng phần tử của mảng; min-array-like, max-array-like và min-max-array-like diễn tả số lượng tối thiểu, tối đa hoặc khoảng được phép. Hãy chọn matcher dựa trên cam kết thật của API: trường nào bắt buộc, mỗi phần tử có hình dạng gì, mảng có thể rỗng không, và giới hạn kích thước đến từ đâu. Kiểm thử thêm các biên bằng provider state phù hợp, giữ fixture cô lập và dùng test nghiệp vụ cho những điều kiện như thứ tự, tính duy nhất hoặc tổng số lượng mà matcher mảng không tự diễn đạt.
