# Biểu thức chính quy cho đường dẫn, header và nội dung

## 1. Khi nào Pact cần biểu thức chính quy?

Một consumer HTTP thường gọi cùng endpoint với nhiều định danh khác nhau và nhận các giá trị thay đổi ở mỗi request. Ví dụ, `order-service` gọi `inventory-service` để xem tồn kho của SKU, nhận mã truy vết từ header và đọc các trường JSON:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001

HTTP/1.1 200 OK
Content-Type: application/json
X-Trace-Id: trace-8F20

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5,
  "warehouseCode": "WH-HN"
}
~~~

Giá trị SKU, correlation ID, trace ID và mã kho có thể thay đổi, nhưng **định dạng** của chúng vẫn cần tuân thủ một giao ước. Nếu contract test khóa cứng mọi giá trị, provider verification có thể thất bại với những thay đổi vô hại. Nếu kiểm tra quá lỏng, chẳng hạn chấp nhận mọi chuỗi, test lại bỏ sót giá trị sai định dạng gây lỗi cho consumer.

**Biểu thức chính quy** (*regular expression*, viết tắt là *regex*) giúp mô tả những chuỗi hợp lệ tại ba vị trí thường gặp:

1. **Đường dẫn (path):** định dạng URI thực tế có prefix cố định và phần path parameter biến đổi.
2. **Header:** giá trị như `Content-Type`, correlation ID hoặc trace ID theo một mẫu được thống nhất.
3. **Nội dung (body):** những trường **chuỗi** trong JSON có định dạng như SKU, mã lỗi, mã kho hoặc định danh giao dịch.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, nội dung này phục vụ consumer Pact JVM và provider verification trong Java/Spring, cũng như việc đưa hợp đồng qua Pact Broker vào CI/CD. Bài tập trung vào **cách viết matcher vừa đủ chặt, hiểu giới hạn của matcher và đọc được tác động của chúng lên hai phía**. Regex không thay thế các matcher kiểu dữ liệu, kiểm tra nghiệp vụ hay kiểm thử bảo mật.

## 2. Trước tiên, phân biệt example, matcher và assertion

Đây là sự phân biệt quan trọng nhất khi dùng regex trong Pact.

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Giá trị ví dụ** (*example*) | `"SKU-42"` | Giá trị cụ thể để Mock Server dùng trong tương tác và verifier dùng khi phát request phù hợp |
| **Matching rule** | `^SKU-[0-9]{1,8}$` | Quy định tập giá trị được phép khớp, thay vì khóa cứng một chuỗi |
| **Assertion ở consumer** | `assertEquals("SKU-42", result.sku())` | Xác nhận client thật đã đọc/diễn giải đúng giá trị ví dụ được mock trả |
| **Provider state** | `SKU-42 exists with five units` | Chỉ dẫn phía provider chuẩn bị dữ liệu test tương ứng trước verification |
| **Kiểm thử nghiệp vụ phía provider** | `available=true` khi tồn kho dương | Kiểm tra invariant nghiệp vụ, không tự phát sinh từ một regex |

Ví dụ, Pact có thể sinh response mẫu `{"sku":"SKU-42"}` và kèm matcher `^SKU-[0-9]{1,8}$`. Consumer JUnit test thấy `SKU-42` và assert đã đọc được chuỗi này. Khi verifier kiểm tra provider thật, `SKU-73` cũng có thể thỏa **matching rule** nếu các điều kiện khác phù hợp. Assertion của JUnit ở consumer **không tự động** buộc provider phải trả chính xác `SKU-42`.

Ngược lại, nếu consumer phân nhánh theo mã lỗi cố định `SKU_NOT_FOUND`, việc dùng matcher nhận bất kỳ chuỗi viết hoa nào có thể làm hợp đồng quá lỏng. Khi giá trị cố định quyết định hành vi, hãy dùng **so khớp giá trị chính xác**, không dùng regex chỉ để cho “linh hoạt”.

## 3. Những thành phần regex cần nắm

Các ví dụ sau dùng cú pháp regex theo phong cách Java. Bộ máy regex và khả năng serialize vào Pact có thể khác giữa ngôn ngữ/implementation; nên chọn cú pháp đơn giản, phổ biến và tương thích với Pact JVM cùng Pact specification đang sử dụng.

| Ký hiệu | Ý nghĩa | Ví dụ ứng dụng |
|---|---|---|
| `^` | Neo đầu chuỗi | `^SKU-` yêu cầu bắt đầu bằng `SKU-` |
| `$` | Neo cuối chuỗi | `[0-9]+$` yêu cầu kết thúc bằng chữ số |
| `[A-Z]` | Một chữ hoa ASCII | Mã kho |
| `[0-9]` | Một chữ số ASCII | Phần số của SKU |
| `[^/]` | Một ký tự không phải dấu `/` | Một segment trong path |
| `{2}` | Đúng hai lần | `[A-Z]{2}` cho mã vùng |
| `{1,8}` | Từ một đến tám lần | Giới hạn độ dài phần số |
| `+` | Một lần trở lên | `[0-9]+` cho phần số không rỗng |
| `?` | Không hoặc một lần | Tham số tùy chọn |
| `(?:...)` | Nhóm không bắt giá trị | Dùng để nhóm một lựa chọn hoặc phần tùy chọn |
| `|` | Hoặc | `(?:HN|DN|HCM)` |
| `\\.` trong chuỗi Java | Ký tự dấu chấm literal | Phân biệt `.` với “bất kỳ ký tự” |
| `\\s` trong chuỗi Java | Khoảng trắng theo quy tắc regex | Dùng cẩn thận với header |

Ví dụ quy tắc cho SKU trong hệ thống minh họa:

~~~regex
^SKU-[0-9]{1,8}$
~~~

| Giá trị | Kết quả theo quy tắc minh họa | Giải thích |
|---|---|---|
| `SKU-42` | Khớp | Prefix đúng, phần sau có hai chữ số |
| `SKU-7` | Khớp | Có một chữ số |
| `SKU-00042` | Khớp | Regex chưa cấm số 0 ở đầu |
| `SKU-` | Không khớp | Thiếu phần số |
| `SKU-ABC` | Không khớp | Phần sau không phải chữ số |
| `sku-42` | Không khớp | Phân biệt chữ hoa/chữ thường |
| `SKU-123456789` | Không khớp | Quá tám chữ số |
| `XSKU-42` | Không khớp | Không bắt đầu đúng prefix |

Regex này **không phải chuẩn chung cho mọi SKU**. Nếu định danh thực tế có chữ cái, dấu gạch dưới hoặc độ dài khác, hãy thiết kế từ quy tắc API thật. Không tự “chuẩn hóa” dữ liệu nghiệp vụ theo một regex được chọn chỉ vì nó dễ viết.

### Vì sao nên neo cả đầu và cuối?

Với mẫu `SKU-[0-9]+` không có neo, một engine dùng chế độ tìm chuỗi con có thể chấp nhận `abc-SKU-42-extra`. Để thể hiện **toàn bộ giá trị** phải đúng định dạng, việc viết `^...$` giúp ý định rõ ràng hơn. Tuy nhiên, vẫn phải hiểu matcher của thư viện có dùng *full match* hay *search*, và kiểm tra đúng semantics của phiên bản Pact đang chạy.

Ký hiệu `.` không escape là **bất kỳ ký tự phù hợp theo chế độ regex**, không phải dấu chấm literal. Một định dạng như `v1.2` nên viết `v1\\.2` trong chuỗi Java nếu cần dấu chấm thật; trong khối regex thuần sẽ là `v1\.2`.

## 4. Regex cho đường dẫn HTTP

Giả sử consumer có endpoint:

~~~text
GET /v1/inventory/{sku}
~~~

Các phần cần phân biệt:

- `/v1/inventory/` là **segment cố định**, không được biến thành wildcard.
- `{sku}` là biến của route template Spring; request thực tế truyền `SKU-42`.
- Query parameter, nếu có, phải được mô tả riêng, không gộp vào matcher của path.
- Method `GET` vẫn là một phần hợp đồng độc lập, không được regex thay thế.

Một regex định hướng cho toàn bộ request path:

~~~regex
^/v1/inventory/SKU-[0-9]{1,8}$
~~~

Nó chấp nhận `/v1/inventory/SKU-42`, nhưng không nhận `/v2/inventory/SKU-42`, `/v1/inventory/SKU-42/details` hoặc `/v1/inventory/SKU-ABC`.

### Path matcher trong Pact JVM

Với phiên bản Pact JVM DSL hỗ trợ `matchPath(regex, example)`, một interaction minh họa:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact inventoryWithSkuPath(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists and is available")
        .uponReceiving("a lookup by SKU")
        .method("GET")
        .matchPath(
            "^/v1/inventory/SKU-[0-9]{1,8}$",
            "/v1/inventory/SKU-42"
        )
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

Đây là **phần Pact DSL minh họa**, cần đặt trong lớp consumer test có Pact JVM/JUnit dependency và cấu hình phù hợp; tên API/mức hỗ trợ cần khớp phiên bản Pact đang dùng. Thứ tự ý nghĩa của hai đối số là **regex** rồi **example path**. `matchPath` không có nghĩa provider verifier sẽ phát ngẫu nhiên nhiều giá trị SKU; nó có một request mẫu cụ thể để xác minh provider.

**Điểm cần cân nhắc:** nếu consumer **bắt buộc** gọi đúng `/v1/inventory/SKU-42` trong interaction đó, matcher path trên lại có thể chấp nhận cả `/v1/inventory/SKU-43`. Khi yêu cầu là một request cố định, dùng:

~~~java
.path("/v1/inventory/SKU-42")
~~~

Hãy dùng regex path khi sự linh hoạt của giá trị segment là **giao ước có chủ đích**, không phải cách sửa một consumer test đang gửi sai SKU.

### Ma trận path hợp lệ và không hợp lệ

| Request path | Quy tắc `^/v1/inventory/SKU-[0-9]{1,8}$` | Ghi chú |
|---|---|---|
| `/v1/inventory/SKU-42` | Khớp | Example hợp lệ |
| `/v1/inventory/SKU-8` | Khớp | SKU khác nhưng cùng định dạng |
| `/v1/inventory/42` | Không | Thiếu prefix `SKU-` |
| `/v2/inventory/SKU-42` | Không | Đổi API version |
| `/v1/inventory/SKU-42/` | Không | Có dấu `/` cuối không nằm trong mẫu |
| `/v1/inventory/SKU-42/items` | Không | Thêm segment |
| `/v1/inventory/SKU-ABC` | Không | Sai định dạng ID |

Khi consumer gọi `GET /v1/inventory/SKU-42?warehouse=WH-HN`, matcher của path chỉ áp dụng cho `/v1/inventory/SKU-42`; `warehouse` là query parameter. Nếu consumer cần query, mô tả bằng công cụ query matching riêng, không nới regex path để nhận cả ký tự `?`.

### Có nên dùng `.*` cho toàn bộ path?

Không nên:

~~~regex
^/v1/.*$
~~~

Mẫu này có thể chấp nhận mọi endpoint bên dưới `/v1/`, kể cả route hoàn toàn khác. Một contract test xanh khi client gọi nhầm `/v1/orders` thay cho `/v1/inventory` là tín hiệu sai lệch nguy hiểm. Cần giữ các segment cố định trong regex và chỉ cho phép biến tại đúng vị trí.

## 5. Regex cho request header

Header có thể chứa thông tin giao thức, kiểu nội dung, định danh truy vết hoặc dữ liệu dành cho middleware. Nên chọn matcher dựa trên **điều consumer thực sự gửi và điều provider cần nhận**.

Ví dụ consumer gửi:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001
~~~

Giả sử giao ước của `X-Correlation-Id` là chuỗi bắt đầu bằng `req-`, tiếp theo là tám chữ số ngày rồi dấu `-` và ba chữ số thứ tự. Regex:

~~~regex
^req-[0-9]{8}-[0-9]{3}$
~~~

Một interaction Pact JVM có thể minh họa request header matcher:

~~~java
.uponReceiving("a request with correlation id")
.method("GET")
.path("/v1/inventory/SKU-42")
.matchHeader(
    "X-Correlation-Id",
    "^req-[0-9]{8}-[0-9]{3}$",
    "req-20261212-001"
)
.willRespondWith()
~~~

Đây là **đoạn DSL trích** để tập trung vào header matcher, không phải một phương thức Java hoàn chỉnh. `matchHeader` mô tả matcher cho giá trị header; nó không chứng minh header được hệ thống tracing hoặc provider nghiệp vụ xử lý đúng. Nếu production client thực sự tạo correlation ID, consumer test phải gọi đúng client đó để Mock Server nhận request mang header phù hợp.

### Content-Type và Accept: linh hoạt có kiểm soát

Với response JSON, provider có thể sử dụng:

~~~http
Content-Type: application/json
~~~

hoặc, khi giao ước cho phép:

~~~http
Content-Type: application/json; charset=UTF-8
~~~

Một regex minh họa cho hai dạng đó (bỏ qua khác biệt hoa/thường theo quy ước định dạng được chấp nhận):

~~~regex
(?i)^application/json(?:\s*;\s*charset=utf-8)?$
~~~

Trong **chuỗi Java**, dấu gạch chéo ngược phải được escape:

~~~java
.matchHeader(
    "Content-Type",
    "(?i)^application/json(?:\\s*;\\s*charset=utf-8)?$",
    "application/json"
)
~~~

Nếu đây là **response header matcher**, đoạn trên nằm **sau `willRespondWith()`** trong Pact DSL; nếu là request header, nó nằm ở phần request. Việc matcher ở đâu quyết định bên nào gửi header được đối chiếu tại bước nào.

Không có một regex `Content-Type` nào đúng cho mọi dịch vụ. API có thể thêm những tham số hợp lệ khác, hoặc yêu cầu `application/problem+json` cho response lỗi. Hãy nới lỏng đúng phần mà consumer chấp nhận, không tùy tiện dùng `^application/.*$` nếu client chỉ giải mã được JSON.

Tương tự, `Accept` có thể chứa nhiều media type với hệ số chất lượng (*quality*) và có cú pháp khác `Content-Type`. Nếu consumer không phụ thuộc vào chính xác toàn bộ chuỗi header, một regex quá cứng sẽ khiến test dễ gãy khi HTTP client thay đổi định dạng nhưng vẫn yêu cầu cùng loại nội dung.

### Tên header không phải giá trị header

Tên header HTTP được xử lý không phân biệt chữ hoa/thường theo ngữ nghĩa giao thức. Matcher regex trong Pact thường được dùng để **so khớp giá trị** của một header được định danh bằng tên; đừng viết regex với mục đích bắt buộc HTTP client phải viết `Content-Type` đúng kiểu chữ hoa/thường. Những hành vi cụ thể liên quan đến nhiều giá trị header, khoảng trắng hoặc chuẩn hóa dấu phẩy có thể khác theo client/implementation, cần kiểm tra theo phiên bản và giao ước API.

### Header nhạy cảm và dữ liệu động

Không nên ghi access token thật vào pact file. Nếu consumer gửi `Authorization: Bearer ...`, chỉ kiểm tra cú pháp khi nó là phần có ý nghĩa với ranh giới, dùng token giả không nhạy cảm và tách kiểm thử xác thực/phân quyền thật sang bài kiểm thử thích hợp. Regex kiểu `^Bearer .+$` **không chứng minh** chữ ký JWT đúng, token chưa hết hạn, hay provider đã xác thực thành công.

Đối với `X-Trace-Id` hoặc `X-Correlation-Id`, nên dùng mẫu ngắn, có giới hạn độ dài và ví dụ vô hại. Nếu ứng dụng dùng UUID, hãy cân nhắc matcher UUID chuyên dụng nếu phiên bản DSL hỗ trợ; không cần tự viết một regex phức tạp chỉ để nhận định dạng UUID.

## 6. Regex cho response header

Request header do consumer gửi thường được đối chiếu trong **consumer test** với Mock Server. Response header do provider phát ra thường được xác minh trong **provider verification**.

Ví dụ provider trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Trace-Id: trace-8F20
~~~

Nếu consumer phụ thuộc vào `X-Trace-Id` để gắn log, một matcher cụ thể có thể là:

~~~java
.willRespondWith()
.status(200)
.matchHeader("Content-Type", "(?i)^application/json$", "application/json")
.matchHeader("X-Trace-Id", "^trace-[A-F0-9]{4}$", "trace-8F20")
~~~

Lưu ý mẫu `trace-[A-F0-9]{4}` chỉ phục vụ ví dụ. Hệ thống thật có thể dùng UUID, W3C traceparent hoặc một định dạng khác. Không buộc provider đổi định dạng trace để khớp một bài test được nghĩ ra.

Nếu consumer **không đọc** `X-Trace-Id`, không nhất thiết phải đưa header đó vào Pact. Một thay đổi metadata không ảnh hưởng consumer không nên trở thành lý do để chặn triển khai provider.

## 7. Regex cho trường chuỗi trong JSON body

Đối với JSON, mục tiêu là **so khớp giá trị của một trường**, không dùng một regex khổng lồ cho toàn bộ JSON thô.

Ví dụ response:

~~~json
{
  "sku": "SKU-42",
  "warehouseCode": "WH-HN",
  "available": true,
  "quantity": 5,
  "requestId": "req-20261212-001"
}
~~~

Một đoạn DSL minh họa:

~~~java
PactDslJsonBody responseBody = new PactDslJsonBody()
    .stringMatcher("sku", "^SKU-[0-9]{1,8}$", "SKU-42")
    .stringMatcher("warehouseCode", "^WH-[A-Z]{2,3}$", "WH-HN")
    .booleanValue("available", true)
    .integerType("quantity", 5)
    .stringMatcher(
        "requestId",
        "^req-[0-9]{8}-[0-9]{3}$",
        "req-20261212-001"
    );
~~~

Ở đây:

- `stringMatcher` diễn đạt kỳ vọng cho **trường JSON string** có định dạng xác định.
- `booleanValue` dùng khi cần giá trị boolean được khai báo; không dùng regex `^(true|false)$` cho JSON boolean.
- `integerType` là matcher kiểu số nguyên với giá trị ví dụ `5`; không dùng regex `^[0-9]+$` cho JSON number.
- Nếu `available=true` là giá trị cụ thể consumer phụ thuộc, cần bảo đảm matcher/value expectation phù hợp; matcher chỉ kiểm tra kiểu boolean là chưa đủ để bảo vệ ý nghĩa “còn hàng”.

### Vì sao không regex toàn bộ JSON?

Hai payload này có cùng dữ liệu JSON theo những khía cạnh mà consumer có thể dùng:

~~~json
{"sku":"SKU-42","quantity":5}
~~~

~~~json
{
  "quantity": 5,
  "sku": "SKU-42"
}
~~~

Một regex áp lên chuỗi JSON thô có thể thất bại vì thứ tự trường, xuống dòng hoặc khoảng trắng, dù client đọc được dữ liệu đúng. Matching rules của Pact hoạt động trên cấu trúc body; hãy dùng matcher **từng trường**. Nếu response thật là text thuần, regex trên text có thể có chỗ dùng; còn nếu đã là JSON thì dùng cấu trúc JSON.

### Regex cho nested body và array

Ví dụ:

~~~json
{
  "item": {
    "sku": "SKU-42",
    "warehouse": {
      "code": "WH-HN"
    }
  },
  "tags": ["fragile", "express"]
}
~~~

DSL của Pact JVM cho phép xây dựng object lồng nhau và array theo API tương ứng. Hãy gắn matcher SKU vào `item.sku` và mã kho vào `item.warehouse.code`, thay vì một regex xuất hiện ở root body. Với array, cần làm rõ **kiểu phần tử, số lượng tối thiểu và quan hệ thứ tự** nếu consumer phụ thuộc chúng. Regex kiểm tra chuỗi trong từng phần tử không tự chứng minh array có ít nhất một phần tử hoặc đúng thứ tự.

Ví dụ minh họa về ý định:

~~~text
$.item.sku              -> ^SKU-[0-9]{1,8}$
$.item.warehouse.code   -> ^WH-[A-Z]{2,3}$
$.tags[*]               -> ^[a-z]{2,20}$
~~~

Các đường dẫn `$....` ở đây là **cách mô tả vị trí trường kiểu JSONPath**, không phải một file Pact có thể dán trực tiếp vào DSL. Khi viết mã, dùng đúng các hàm tạo object/array và matching rules mà phiên bản Pact JVM hỗ trợ.

## 8. Một interaction hoàn chỉnh kết hợp path, header và body

Ví dụ sau kết hợp các ý chính trong một consumer Pact test. Nó minh họa cách ba nhóm matcher cùng tồn tại mà không thay thế nhau:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact inventoryBySku(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("sku", "^SKU-[0-9]{1,8}$", "SKU-42")
        .booleanValue("available", true)
        .integerType("quantity", 5)
        .stringMatcher("warehouseCode", "^WH-[A-Z]{2,3}$", "WH-HN");

    return builder
        .given("SKU-42 is available in warehouse WH-HN")
        .uponReceiving("GET inventory by SKU with correlation id")
        .method("GET")
        .matchPath("^/v1/inventory/SKU-[0-9]{1,8}$",
                   "/v1/inventory/SKU-42")
        .matchHeader("Accept", "(?i)^application/json$", "application/json")
        .matchHeader("X-Correlation-Id",
                     "^req-[0-9]{8}-[0-9]{3}$", "req-20261212-001")
        .willRespondWith()
        .status(200)
        .matchHeader("Content-Type",
                     "(?i)^application/json(?:\\s*;\\s*charset=utf-8)?$",
                     "application/json")
        .body(body)
        .toPact();
}
~~~

Đây là ví dụ định hướng cho Pact JVM DSL; cần chọn dependency, import, JUnit extension và phiên bản DSL tương thích khi triển khai. Không nên dùng đoạn này làm bằng chứng chạy thực tế nếu chưa có test gọi client và cấu hình provider verification.

**Phía consumer**, JUnit phải khởi tạo client của `order-service` với base URL của Pact Mock Server và gọi phương thức thực:

~~~java
@Test
@PactTestFor(pactMethod = "inventoryBySku")
void readsInventoryFromPactMock(MockServer mockServer) {
    InventoryClient client = new InventoryClient(mockServer.getUrl());

    InventoryView view = client.lookup("SKU-42");

    assertAll(
        () -> assertEquals("SKU-42", view.sku()),
        () -> assertEquals(5, view.availableQuantity()),
        () -> assertTrue(view.canOrder())
    );
}
~~~

`InventoryClient` và `InventoryView` là ví dụ lớp của ứng dụng; đoạn này cần nằm trong test class có Pact consumer extension và dữ liệu request phù hợp. Client phải thực sự gửi `Accept` và `X-Correlation-Id` như interaction đã khai báo, nếu không Mock Server sẽ thấy request không khớp. Đừng thêm header vào mock chỉ để làm test xanh khi client thật không gửi.

**Phía provider**, verifier lấy pact, chuẩn bị provider state tương ứng rồi phát request mẫu. Regex response sẽ kiểm tra định dạng của những giá trị trả về. Regex path và request header mô tả kỳ vọng cho request consumer gửi; chúng không phải bài kiểm tra fuzzing toàn bộ các URL/header mà provider có thể chấp nhận.

## 9. Cơ chế matching khác nhau ở consumer test và provider verification

Đây là một điểm dễ gây hiểu nhầm trong quy trình Pact:

~~~mermaid
flowchart LR
    A["Consumer test tạo Pact interaction"] --> B["Pact Mock Server"]
    C["HTTP client thật gửi request"] --> B
    B --> D["Đối chiếu request path/header/body"]
    B --> E["Trả response ví dụ"]
    E --> F["Consumer deserialize và JUnit assert"]
    A --> G["Pact file có example + matching rules"]
    G --> H["Provider verification"]
    H --> I["Dùng request ví dụ và provider state"]
    I --> J["Đối chiếu response thật với matcher"]
~~~

| Đối tượng được đối chiếu | Bước chính | Regex bảo vệ điều gì? |
|---|---|---|
| Request path | Consumer test với mock | Client gửi URI có cấu trúc được chấp nhận |
| Request header | Consumer test với mock | Client gửi giá trị header đúng định dạng đã chọn |
| Request body | Consumer test với mock | Client gửi field có kiểu/định dạng khớp expectation |
| Response header | Provider verification | Provider thật trả header theo quy tắc hợp đồng |
| Response JSON body | Provider verification | Các trường thực tế có kiểu/định dạng được consumer yêu cầu |
| Consumer assertion trên response mẫu | JUnit trong consumer test | Client đọc dữ liệu từ mock đúng, không phải provider thật đã trả đúng một giá trị |

Trong Pact, provider verification có thể cần những quy tắc riêng đối với request được tạo từ example/generator. Không được suy rằng regex ở request sẽ làm verifier tự kiểm thử **mọi giá trị** mà regex cho phép. Với một SKU cụ thể, provider state phải dựng dữ liệu phù hợp với request ví dụ.

Nếu cần kiểm tra provider có xử lý toàn bộ miền SKU hợp lệ, bổ sung parameterized/component/property-based tests phía provider thay vì mong một Pact interaction có regex làm nhiệm vụ đó.

## 10. Kết hợp regex với matcher kiểu, giá trị chính xác và miền dữ liệu

Regex không phải lựa chọn mặc định cho mọi trường:

| Dữ liệu | Matcher nên ưu tiên | Vì sao? |
|---|---|---|
| SKU có định dạng chuỗi rõ | Regex hoặc exact value theo nhu cầu | Có cấu trúc tiền tố/phần số |
| `quantity: 5` | Integer matcher và/hoặc giá trị chính xác | JSON number không phải string |
| `available: true` | Boolean type hoặc exact true theo nhánh nghiệp vụ | Không dùng regex trên boolean |
| `currency: "USD"` | Exact value nếu consumer chỉ chấp nhận USD | `^[A-Z]{3}$` cho phép currency khác và có thể gây sai tiền |
| `error.code: "SKU_NOT_FOUND"` | Exact value khi consumer phân nhánh theo code | Regex rộng bỏ sót đổi tên lỗi |
| `requestId` | Regex có giới hạn hoặc format matcher | Giá trị thay đổi nhưng cấu trúc quan trọng |
| Email | Matcher/validation phù hợp miền chấp nhận | Một regex đơn giản không mô tả toàn bộ chuẩn địa chỉ email |
| UUID | Matcher UUID chuyên dụng nếu khả dụng | Tránh tự viết regex phức tạp không cần thiết |
| Timestamp | Matcher ngày/giờ nếu khả dụng | Regex chỉ kiểm tra hình thức, không chứng minh thời gian hợp lệ |
| Giá tiền decimal string | Regex về định dạng **và** test quy tắc nghiệp vụ | Regex không kiểm tra phép tính, currency hay rounding |

### Ví dụ về tiền

Giả sử API trả:

~~~json
{"amount":"19.99","currency":"USD"}
~~~

Nếu amount phải là decimal string không âm với **đúng hai chữ số** phần lẻ, có thể sử dụng:

~~~regex
^(0|[1-9][0-9]*)\.[0-9]{2}$
~~~

Trong Java string:

~~~java
.stringMatcher(
    "amount",
    "^(0|[1-9][0-9]*)\\.[0-9]{2}$",
    "19.99"
)
~~~

Regex này không xác minh amount dưới giới hạn tối đa, currency có đúng là USD hay phép tính tổng tiền đúng. Nếu giao ước yêu cầu `amount=19.99` trong một provider state cố định, chỉ match định dạng vẫn quá lỏng. Đối với các currency có scale khác nhau, cũng không được áp dụng cứng hai chữ số cho mọi API.

## 11. Escape regex qua Java, JSON và YAML

Regex có thể đi qua nhiều lớp biểu diễn:

1. **Regex thật** là ý định so khớp, ví dụ dấu chấm literal `\.`.
2. **Java source string** cần escape dấu gạch chéo ngược thành `"\\."`.
3. **JSON artifact Pact** cần escape backslash theo cú pháp JSON; khi xem file sinh ra, chuỗi có thể trông như `"\\."`.
4. **YAML** có quy tắc quote khác với JSON/Java; đặc biệt dấu gạch chéo ngược trong double-quoted scalar có thể cần escape. Với literal hoặc single-quoted YAML phải hiểu quy tắc của YAML và DSL cụ thể.

Ví dụ kiểm tra định dạng ngày `2026-12-12`:

~~~text
Regex (văn bản):      ^[0-9]{4}-[0-9]{2}-[0-9]{2}$
Chuỗi Java:          "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
Giá trị ví dụ:       "2026-12-12"
~~~

Mẫu này tránh cần backslash. Nếu dùng `\d` trong regex, chuỗi Java thường cần viết `"\\d"`. Dấu `\d` cũng có thể mang những khác biệt về Unicode giữa engine/cấu hình, nên `[0-9]` rõ hơn nếu giao ước chỉ cho phép chữ số ASCII.

### Regex không kiểm tra ngày hợp lệ

`^[0-9]{4}-[0-9]{2}-[0-9]{2}$` cũng nhận `2026-99-99`. Nếu provider cam kết timestamp ISO 8601 hợp lệ, hãy dùng kiểu, thư viện parse thời gian và các matcher ngày/giờ phù hợp. Regex chỉ là **lớp lọc hình thức**, không phải toàn bộ validation nghiệp vụ.

## 12. Đánh đổi giữa regex quá chặt và quá lỏng

### Quá lỏng: không phát hiện breaking change

~~~regex
.*
~~~

Mẫu này có thể chấp nhận chuỗi rỗng, chuỗi lỗi hoặc định dạng khác. Dùng `.*` cho `error.code` hoặc `sku` có thể khiến provider đổi giao diện quan trọng mà verification vẫn xanh.

Thay vào đó, xác định định dạng dựa trên nhu cầu consumer:

~~~regex
^SKU-[0-9]{1,8}$
~~~

Với mã lỗi consumer nhận đúng một giá trị, tốt hơn là exact match:

~~~text
SKU_NOT_FOUND
~~~

### Quá chặt: chặn thay đổi vẫn tương thích

Giả sử client chấp nhận JSON với `Content-Type: application/json` hoặc `application/json; charset=UTF-8`. Nếu hợp đồng cố định đúng chuỗi `application/json`, provider thêm charset hợp lệ có thể làm verification thất bại dù consumer vẫn parse tốt. Trong trường hợp đó, matcher có tùy chọn charset sẽ linh hoạt hơn.

Tương tự, nếu ID có thể dài từ 1 đến 12 chữ số theo API chính thức nhưng regex giới hạn 8, test sẽ cản trở trường hợp hợp lệ trong tương lai. Không thiết kế regex dựa trên duy nhất dữ liệu mẫu; phải xác định **miền được thỏa thuận**.

### Bảng dấu hiệu nên sửa matcher

| Dấu hiệu | Rủi ro | Cách sửa |
|---|---|---|
| Có `.*` ở đầu hoặc giữa path cố định | Chấp nhận route không liên quan | Giữ literal prefix/segment |
| Có `.+` cho error code | Chấp nhận bất kỳ lỗi nào | Dùng exact value hoặc enum cụ thể |
| Gắn exact timestamp trong response | Test đỏ vì dữ liệu động | Dùng matcher định dạng/kiểu thích hợp |
| Dùng regex cho số nguyên JSON | Mơ hồ giữa string và number | Dùng integer matcher |
| Regex header chỉ chấp nhận một cách viết charset nhưng client chấp nhận nhiều | Test giòn | Làm rõ giao ước media type rồi viết matcher tương ứng |
| Regex nhận cả chuỗi rỗng cho ID bắt buộc | Có thể tạo ID không hợp lệ | Dùng quantifier yêu cầu ít nhất một ký tự |
| Pattern dài, nhiều nhóm lồng và backtracking | Khó hiểu, nguy cơ chậm | Đơn giản hóa, giới hạn độ dài, tránh nhóm lặp nguy hiểm |

## 13. Hiệu năng và an toàn của regex

Matcher regex có thể chạy trên dữ liệu đến từ các response hoặc request khác nhau. Một số biểu thức có backtracking phức tạp có thể tiêu tốn nhiều thời gian trên chuỗi dài và không khớp, ví dụ dạng lặp lồng nhau như:

~~~regex
^(a+)+$
~~~

Với đầu vào `aaaa...ab` dài, một số engine backtracking có thể mất thời gian rất lớn. Dù contract test thường chạy trên dữ liệu kiểm soát được, việc giữ regex đơn giản vẫn quan trọng để test ổn định và tránh tạo mẫu xấu được sao chép sang validation production.

Nguyên tắc hữu ích:

- Neo vị trí cần khớp và giới hạn độ dài khi API có giới hạn thật.
- Dùng character class cụ thể thay vì `.*` hoặc `.+` nếu biết cấu trúc.
- Tránh nhóm lặp lồng nhau có nhiều cách khớp tương đương.
- Không dùng regex phức tạp thay cho parser JSON, URL, ngày giờ hoặc tiền tệ.
- Không đưa dữ liệu nhạy cảm vào ví dụ regex hay pact file.
- Khi biểu thức phức tạp, xác định vài giá trị hợp lệ và không hợp lệ để người bảo trì hiểu đúng điều kiện.

Một regex hợp đồng dễ bảo trì thường tốt hơn một biểu thức “thông minh” nhưng người khác không biết nó đang cho phép điều gì.

## 14. Kiểm tra đồng thời request, response và hành vi consumer

Ví dụ người học xây dựng một client Spring gọi:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001
~~~

Hệ thống kỳ vọng response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Một consumer contract test đầy đủ cần:

1. Dùng Pact DSL mô tả method/path/header của request và status/header/body của response.
2. Chọn matcher regex cho những chuỗi động thực sự có định dạng được thỏa thuận.
3. Gọi **HTTP client thật** qua Pact Mock Server để kiểm tra request được dựng đúng.
4. Assert DTO/domain result client đọc được, ví dụ SKU, quantity và khả năng đặt hàng.
5. Sinh pact và cho provider verification xác minh response thật bằng matching rules trong hợp đồng.

### Ví dụ lỗi thay đổi schema

Provider đổi response từ:

~~~json
{"sku":"SKU-42","available":true,"quantity":5}
~~~

sang:

~~~json
{"productId":"SKU-42","available":true,"quantity":5}
~~~

Nếu consumer còn phụ thuộc `sku`, đây là thay đổi giao diện đáng phát hiện. Regex trên **giá trị** `sku` không cho phép provider bỏ hẳn field `sku` rồi thay bằng tên mới. Matcher ở đúng vị trí trường trong body và kiểm tra trường bắt buộc giúp phát hiện thay đổi này. Nếu Pact chỉ kiểm tra “body là JSON bất kỳ”, lỗi có thể lọt qua.

### Ví dụ lỗi đổi định dạng

Provider giữ tên `sku` nhưng trả:

~~~json
{"sku":"S-42","available":true,"quantity":5}
~~~

Nếu giao ước SKU phải là `SKU-[0-9]+`, regex sẽ phát hiện. Nếu consumer không quan tâm prefix và chỉ coi SKU là chuỗi không rỗng, việc ràng buộc `SKU-` trong Pact có thể không cần thiết. **Độ chặt của regex phải xuất phát từ hành vi consumer**, không từ sở thích của người viết test.

## 15. Provider state, version và CI/CD khi dùng regex

Một interaction có regex path `^/v1/inventory/SKU-[0-9]{1,8}$` vẫn cần **giá trị ví dụ cụ thể** cho provider verification, chẳng hạn `/v1/inventory/SKU-42`. Provider state “SKU-42 tồn tại và còn 5 đơn vị” phải tạo dữ liệu phù hợp trong database test cô lập.

Nếu state chỉ chuẩn bị SKU-42, điều đó **không** chứng minh provider hỗ trợ SKU-7, SKU-99 hay mọi SKU khớp regex. Những trường hợp thuộc phạm vi component/integration test hoặc nhiều interaction nếu consumer thật sự có các nhánh xử lý khác nhau.

Một luồng Pact Broker trong CI/CD có thể là:

~~~mermaid
flowchart TD
    A["Consumer test với matcher path/header/body"] --> B["Sinh pact file"]
    B --> C["Publish pact + consumer version/branch"]
    C --> D["Provider lấy hợp đồng liên quan"]
    D --> E["Chuẩn bị state cho example request"]
    E --> F["Provider verification trên Spring API thật"]
    F --> G{"Response đáp ứng matcher?"}
    G -->|Không| H["Báo field/header/interaction khác biệt"]
    G -->|Có| I["Publish verification + provider version"]
    I --> J["Đánh giá tương thích phiên bản trước deploy"]
~~~

**Thay đổi matching rule là thay đổi nội dung hợp đồng.** Khi consumer nới regex để nhận định dạng mới hoặc siết regex để yêu cầu chuẩn hơn, pact mới phải được sinh từ consumer test và gắn với version của consumer. Provider cần xác minh hợp đồng đó theo quy trình release. Không chỉnh tay JSON của pact trong Broker để làm test xanh.

Pact Broker giúp lưu hợp đồng và verification theo version; nó không tự xác định regex nào là đúng nghiệp vụ. Quyết định sử dụng matcher rộng hay hẹp vẫn thuộc trách nhiệm của những nhóm sở hữu giao diện.

## 16. Liên hệ với Spring Cloud Contract

Spring Cloud Contract cũng có cơ chế matcher trong contract DSL để mô tả request/response và sinh provider test hoặc stub cho consumer. Khả năng nêu regex cho field/path/header phụ thuộc cú pháp DSL và phiên bản công cụ; không nên sao chép trực tiếp một chuỗi method của Pact JVM sang Spring Cloud Contract.

Tuy khác cách tổ chức, hai công cụ cùng yêu cầu:

- Có **example** hợp lệ để sinh response/stub và tạo điều kiện test.
- Có **quy tắc đối chiếu** thể hiện đúng giao diện công khai.
- Có **consumer test** gọi client thật để bảo vệ việc dựng request và đọc response.
- Có **provider test/verification** kiểm tra triển khai thật thỏa hợp đồng.
- Có **quản lý phiên bản** để phát hiện thay đổi phá vỡ tích hợp trước phát hành.

Nếu provider sinh stub theo contract nhưng consumer không assert dữ liệu đã parse, việc dùng regex đúng vẫn không bảo đảm client xử lý response hợp lệ. Matcher chỉ là một tầng trong chiến lược kiểm thử.

## 17. Bài tập: thiết kế ba nhóm matcher

Cho API của `shipping-service` được `order-service` sử dụng:

~~~http
GET /v1/shipments/SHP-20261212-007 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001

HTTP/1.1 200 OK
Content-Type: application/json
X-Trace-Id: trace-8F20

{
  "shipmentId": "SHP-20261212-007",
  "status": "IN_TRANSIT",
  "trackingCode": "TRK-987654",
  "estimatedDeliveryDate": "2026-12-15"
}
~~~

Giả sử theo API minh họa:

- Shipment ID phải là `SHP-` + ngày tám chữ số + `-` + ba chữ số.
- Tracking code là `TRK-` + sáu chữ số.
- `status` chỉ nhận `IN_TRANSIT`, `DELIVERED` hoặc `CANCELLED`, và consumer phân nhánh theo từng giá trị.
- Correlation ID và trace ID có định dạng như ví dụ.
- Ngày dự kiến phải là ngày lịch hợp lệ theo `yyyy-MM-dd`.

Hãy:

1. Viết regex cho path `/v1/shipments/{shipmentId}`, giữ cố định prefix và giới hạn chính xác các thành phần ID.
2. Viết matcher cho `X-Correlation-Id` ở request và `X-Trace-Id` ở response.
3. Viết `stringMatcher` cho `trackingCode` và giải thích vì sao ngày dự kiến cần thêm kiểm tra parse ngày, không chỉ regex `[0-9]{4}-[0-9]{2}-[0-9]{2}`.
4. Quyết định `status` nên dùng exact match hay regex cho tập enum; chứng minh lựa chọn bằng nhánh xử lý của consumer.
5. Đưa một Pact interaction có giá trị ví dụ cụ thể và provider state tái lập.
6. Nêu ba lỗi regex quá lỏng có thể bỏ qua và hai thay đổi hợp lệ bị regex quá chặt chặn nhầm.
7. Chỉ ra assertion của consumer về DTO/trạng thái giao hàng và bước provider verification tương ứng.

Một số mẫu khởi đầu (không thay cho việc xác nhận giao ước thật):

~~~regex
^/v1/shipments/SHP-[0-9]{8}-[0-9]{3}$
^TRK-[0-9]{6}$
^req-[0-9]{8}-[0-9]{3}$
^trace-[A-F0-9]{4}$
~~~

Với `status`, nếu interaction cố định mang ý nghĩa “đang giao”, exact `IN_TRANSIT` thường bảo vệ hành vi tốt hơn regex cho phép cả ba trạng thái. Nếu consumer xử lý tất cả ba nhánh, có thể tạo các interaction khác nhau với provider state và assertion tương ứng, không gom chúng vào một matcher rồi coi là đã bao phủ ba hành vi.

## 18. Checklist và kết luận

Trước khi đưa regex matcher vào Pact:

- [ ] Xác định rõ chuỗi này thuộc **path**, **request header**, **response header** hay **JSON field**.
- [ ] Viết được ít nhất một **example hợp lệ** và giải thích vì sao nó hợp lệ.
- [ ] Xác định miền giá trị từ giao ước API; không suy chỉ từ ví dụ.
- [ ] Giữ segment cố định của path, không dùng wildcard che giấu đổi endpoint.
- [ ] Dùng matcher kiểu cho JSON number/boolean thay vì biến chúng thành string regex.
- [ ] Chỉ dùng regex cho các chuỗi biến đổi có định dạng thực sự quan trọng với consumer.
- [ ] Giữ exact match cho mã lỗi, currency hoặc trạng thái cụ thể mà consumer phân nhánh.
- [ ] Kiểm tra escape giữa regex, Java string và artifact nếu có ký tự `\`.
- [ ] Tránh pattern quá rộng, lặp lồng phức tạp và giới hạn độ dài tùy tiện.
- [ ] Consumer test gọi **client thật** trên Pact Mock Server và assert dữ liệu đã đọc.
- [ ] Provider state chuẩn bị đúng dữ liệu theo example request.
- [ ] Provider verification được chạy và gắn version trong CI/CD khi sử dụng Pact Broker.
- [ ] Không mặc định một interaction có regex sẽ tự thử mọi đường dẫn/giá trị khớp.

**Ghi nhớ:** regex là công cụ để bảo vệ **định dạng của những chuỗi có thể thay đổi**, chứ không phải cơ chế “chấp nhận mọi thứ” hoặc cách thay thế kiểm thử nghiệp vụ. Khi thiết kế đúng cho path, header và JSON body, matcher giúp Pact vừa linh hoạt với dữ liệu hợp lệ vừa đủ chặt để phát hiện thay đổi phá vỡ tương thích giữa consumer và provider. Điều quan trọng nhất là luôn phân biệt **example được dùng khi test**, **quy tắc so khớp được ghi trong pact** và **hành vi client được JUnit assert**.
