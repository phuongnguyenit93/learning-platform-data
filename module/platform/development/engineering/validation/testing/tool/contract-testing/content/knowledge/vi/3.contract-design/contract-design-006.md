# Tình huống thành công, không có dữ liệu và lỗi có ý nghĩa với consumer

## 1. Vì sao một hợp đồng không nên chỉ có happy path?

Trong kiểm thử hợp đồng (*contract testing*), consumer và provider thống nhất những tương tác mà consumer thực sự sử dụng: request được gửi ra sao, response có cấu trúc nào và điều kiện nghiệp vụ nào tạo ra response đó. Một hợp đồng chỉ kiểm tra trường hợp trả về `200 OK` với dữ liệu hợp lệ thường chưa đủ. Khi vận hành, consumer còn phải xử lý **không tìm thấy dữ liệu**, **danh sách rỗng**, **điều kiện nghiệp vụ không thỏa mãn** hoặc **lỗi từ provider**.

Ví dụ, `order-service` gọi `inventory-service` để quyết định có thể đặt một sản phẩm hay không. Ba kết quả có vẻ tương tự nhưng dẫn đến các hành động khác nhau:

- Sản phẩm tồn tại và còn hàng: cho phép tiếp tục bước đặt hàng.
- Sản phẩm tồn tại nhưng số lượng bằng 0: thông báo hết hàng; không được coi là sản phẩm không tồn tại.
- Mã sản phẩm không có trong danh mục: báo SKU không hợp lệ hoặc đã bị xóa; không được tự động hiểu là hết hàng.

Nếu hợp đồng chỉ mô tả trường hợp đầu tiên, provider có thể thay đổi cách biểu diễn hai trường hợp còn lại mà consumer không được cảnh báo. Thiết kế hợp đồng vì vậy phải bắt đầu từ **những quyết định mà consumer phải đưa ra**, rồi chọn một tập tương tác nhỏ đủ bảo vệ các quyết định đó.

Bài này thuộc phần **Thiết kế hợp đồng** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Các ví dụ dùng HTTP JSON trong Java/Spring, liên hệ Pact, Pact Broker và Spring Cloud Contract để xây dựng các trường hợp kiểm tra được, cô lập dữ liệu và đưa verification vào CI/CD. Các giá trị response dưới đây là thỏa thuận giả định của hệ thống minh họa; không phải quy ước bắt buộc cho mọi API.

## 2. Từ hành vi consumer đến ma trận tình huống

Không nên liệt kê hàng loạt mã HTTP rồi viết test cho đủ số lượng. Cách hiệu quả hơn là tìm từng nhánh xử lý của consumer và đặt câu hỏi: **nhánh này phụ thuộc vào điều gì do provider gửi về?**

Với `order-service`, lập ma trận như sau:

| Tình huống nghiệp vụ | Request tiêu biểu | Response đã thống nhất | Hành động cần thiết ở consumer |
|---|---|---|---|
| Có dữ liệu và còn hàng | `GET /v1/inventory/SKU-42` | `200`, `available=true`, `quantity=5` | Cho phép người dùng tiếp tục đặt hàng với số lượng hợp lệ |
| Có dữ liệu nhưng hết hàng | `GET /v1/inventory/SKU-EMPTY` | `200`, `available=false`, `quantity=0` | Hiển thị hết hàng; không gửi yêu cầu giữ hàng |
| Không có tài nguyên theo khóa | `GET /v1/inventory/UNKNOWN` | `404`, `code=SKU_NOT_FOUND` | Thông báo mã không tồn tại; không coi là lỗi hệ thống |
| Truy vấn tập hợp không có phần tử | `GET /v1/inventory?warehouse=WH-EMPTY` | `200` và mảng `[]` | Hiển thị trạng thái danh sách trống |
| Yêu cầu giữ nhiều hơn số lượng còn lại | `POST /v1/reservations` | `409`, `code=INSUFFICIENT_STOCK` | Dừng giữ hàng; mời người dùng chỉnh số lượng |
| Provider trả lỗi tạm thời được chuẩn hóa | `GET /v1/inventory/SKU-42` | `503`, mã lỗi/`Retry-After` nếu đã cam kết | Kích hoạt chính sách xử lý lỗi tạm thời của client, có giới hạn |

Không phải mọi consumer đều cần tất cả các dòng. Chỉ chọn tình huống có **hành vi consumer thực sự**, có thể mô tả bằng request/response và có cách xác minh provider. Trạng thái mạng đứt kết nối, DNS lỗi hoặc request timeout không nhất thiết tạo ra một HTTP response; các trường hợp đó thường thuộc kiểm thử khả năng phục hồi (*resilience testing*) của client thay vì tương tác response thông thường của contract test.

### Ba nhóm cốt lõi

1. **Thành công có dữ liệu:** request hợp lệ và provider trả thông tin để consumer thực hiện bước tiếp theo.
2. **Không có dữ liệu:** request được hiểu đúng nhưng kết quả không chứa thực thể mà consumer đang tìm, hoặc một tài nguyên cụ thể không tồn tại. Cần phân biệt các ý nghĩa này trong thiết kế API.
3. **Lỗi có ý nghĩa với consumer:** provider báo một điều kiện mà consumer cần phân loại, thông báo, yêu cầu sửa đầu vào, dừng thao tác hay thử lại theo chính sách.

Điểm chung là hợp đồng cần bảo vệ **ngữ nghĩa**, không chỉ xác nhận “đã nhận một mã trạng thái nào đó”.

## 3. Thiết kế tình huống thành công có dữ liệu

Hãy bắt đầu với giao diện tra cứu tồn kho. Consumer dùng các trường `sku`, `available` và `quantity` để quyết định cho phép đặt hàng.

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Một contract test cho tình huống này nên làm rõ:

- **Request:** `GET`, đường dẫn, query parameter và header nào là điều consumer thật sự gửi.
- **Provider state:** `SKU-42` có bản ghi tồn kho phù hợp, với số lượng dương trong môi trường kiểm thử.
- **Response status:** `200` là thỏa thuận của tương tác thành công này.
- **Body:** các trường consumer sử dụng phải tồn tại, đúng kiểu và, nếu quan trọng, đúng giá trị hoặc quy tắc.
- **Hành vi consumer:** client giải mã được response; logic nghiệp vụ chuyển sang trạng thái “có thể tiếp tục”, thay vì chỉ kiểm tra HTTP client không ném exception.

Không nên ràng buộc các trường metadata mà consumer không đọc, ví dụ `updatedBy` hoặc `internalWarehouseRowId`. Điều đó khiến test thất bại khi provider thay đổi chi tiết không ảnh hưởng consumer. Ngược lại, dùng matcher chỉ kiểm tra `boolean` cho `available` sẽ không phân biệt `true` và `false` nếu điều kiện nghiệp vụ trong interaction yêu cầu **chắc chắn còn hàng**.

### Thành công có dữ liệu vẫn có các nhánh nghiệp vụ

Một SKU tồn tại nhưng hết hàng có thể vẫn là phản hồi `200` hợp lệ:

~~~http
GET /v1/inventory/SKU-EMPTY HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-EMPTY",
  "available": false,
  "quantity": 0
}
~~~

Đây là **dữ liệu có ý nghĩa “hết hàng”**, không đồng nghĩa với “không có dữ liệu”. Nếu consumer cần phân biệt hai trường hợp, hãy viết hai interaction có provider state riêng. Việc gom “không tồn tại”, “tồn tại nhưng hết hàng” và “provider lỗi” về cùng một giá trị `null` trong client sẽ làm mất thông tin nghiệp vụ.

## 4. “Không có dữ liệu” không phải một mã trạng thái duy nhất

“Không có dữ liệu” có thể có nhiều nghĩa. Hợp đồng phải bảo vệ nghĩa đã được nhóm API và consumer thống nhất; không thể tự suy rằng mọi trường hợp đều phải trả `404` hoặc `204`.

### 4.1. Tìm một tài nguyên theo định danh nhưng tài nguyên không tồn tại

Với `GET /v1/inventory/UNKNOWN`, nếu API coi SKU như một tài nguyên riêng, một thỏa thuận hợp lý là:

~~~http
GET /v1/inventory/UNKNOWN HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "SKU does not exist"
}
~~~

Nếu consumer phân loại lỗi bằng `code`, hợp đồng nên giữ ổn định giá trị `SKU_NOT_FOUND`. Trường `message` có thể chỉ phục vụ người đọc log hoặc hiển thị, nên cần quyết định liệu consumer có thực sự phụ thuộc vào chính xác câu chữ hay không. Trường hợp không phụ thuộc, ràng buộc tuyệt đối từng ký tự của `message` dễ tạo test mong manh.

Consumer có thể biểu diễn kết quả này bằng một kiểu `NotFound`, `Optional.empty()` hoặc domain error tùy thiết kế. Dù chọn cách nào, cần phân biệt **không tìm thấy tài nguyên** với lỗi kết nối hoặc lỗi server.

### 4.2. Truy vấn một danh sách không có phần tử

Với endpoint truy vấn tập hợp, `GET /v1/inventory?warehouse=WH-EMPTY` có thể trả `200 OK` và mảng rỗng:

~~~http
GET /v1/inventory?warehouse=WH-EMPTY HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

Request thành công; tập kết quả chỉ có **0 phần tử**. Consumer có thể hiển thị “Kho chưa có sản phẩm nào”. Đây không phải cùng ý nghĩa với `404` của một SKU cụ thể. Nếu API dùng đối tượng phân trang như `{"items":[],"total":0}`, hợp đồng phải phản ánh đúng cấu trúc đó; không tự đổi từ object sang array.

### 4.3. Thành công nhưng không có body

`204 No Content` phù hợp với một số thao tác thành công mà provider chủ ý **không trả response body**, ví dụ xóa hoặc cập nhật một tài nguyên theo giao ước. `204` không có body để consumer parse thành JSON. Không dùng `204` thay cho `200 []` chỉ vì danh sách đang rỗng, trừ khi cả hai bên đã thiết kế và xử lý rõ sự khác biệt đó.

| Trạng thái/biểu diễn | Ý nghĩa có thể có trong API minh họa | Điều consumer cần kiểm tra |
|---|---|---|
| `200` + object | Có thực thể và dữ liệu để xử lý | Parse đúng các trường quan trọng |
| `200` + `[]` | Truy vấn tập hợp hợp lệ nhưng không có phần tử | Hiển thị empty state, không xử lý như lỗi |
| `200` + object phân trang có `items=[]` | Danh sách trống nhưng vẫn có metadata phân trang | Đọc đúng `items` và `total` |
| `404` + error code | Tài nguyên theo định danh không tồn tại | Tạo trạng thái “không tìm thấy” |
| `204` + body rỗng | Thao tác thành công và không có nội dung trả về | Không cố giải mã JSON |

Trong JSON, `null`, `[]`, `{}`, thuộc tính bị thiếu và một chuỗi rỗng `""` cũng là các biểu diễn khác nhau. Đừng dùng matcher quá rộng khiến provider âm thầm đổi giữa các biểu diễn này trong khi consumer vẫn phụ thuộc vào cấu trúc cụ thể.

## 5. Lựa chọn lỗi thực sự có ý nghĩa với consumer

Không phải mọi lỗi có thể xảy ra đều cần một Pact interaction riêng. Hãy chọn lỗi **làm consumer thay đổi cách xử lý**, lỗi đã được provider biểu diễn qua giao diện công khai và có thể dựng được điều kiện kiểm tra.

| Nhóm lỗi | Response theo thỏa thuận minh họa | Hành vi consumer | Nên đưa vào hợp đồng khi nào? |
|---|---|---|---|
| Đầu vào không hợp lệ | `400` hoặc `422` + `INVALID_QUANTITY` | Yêu cầu người dùng/sản phẩm sửa đầu vào | Consumer dựa vào status hoặc code để hiển thị lỗi cụ thể |
| Không tồn tại | `404` + `SKU_NOT_FOUND` | Báo tài nguyên không tìm thấy | Consumer cần phân biệt với hết hàng và lỗi server |
| Xung đột nghiệp vụ | `409` + `INSUFFICIENT_STOCK` | Dừng thao tác giữ hàng, đề nghị thay số lượng | Code điều khiển nhánh nghiệp vụ thực tế |
| Không được xác thực/cấp quyền | `401` hoặc `403` | Đăng nhập lại hoặc hiển thị không có quyền theo chính sách | Consumer cần phân biệt xác thực với quyền truy cập |
| Giới hạn tần suất | `429`, có thể có `Retry-After` | Giảm tốc/hoãn yêu cầu theo policy | Retry/backoff của consumer dùng header hoặc status |
| Lỗi dịch vụ tạm thời | `503`, có thể có error code/header | Hiển thị tạm không khả dụng hoặc retry có giới hạn | Provider có response lỗi có thể xác minh lặp lại và consumer thật sự đọc nó |

Mã trạng thái và error code phải phản ánh **giao ước thực tế của API**. Không phải mọi API đều dùng `422` cho validation, `409` cho thiếu hàng hoặc trả `Retry-After`. Hai nhóm cần thống nhất một quy ước, ghi vào hợp đồng và thiết kế client theo quy ước đó.

### Ví dụ: xung đột khi yêu cầu giữ hàng

Giả sử `order-service` yêu cầu giữ 3 sản phẩm, nhưng provider state chỉ còn 1. Hệ thống thống nhất phản hồi:

~~~http
POST /v1/reservations HTTP/1.1
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 3
}

HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "INSUFFICIENT_STOCK",
  "message": "Requested quantity exceeds available stock"
}
~~~

Trường quan trọng với consumer có thể là `code=INSUFFICIENT_STOCK`. Nếu provider đổi thành `INVENTORY_CONFLICT` mà client chỉ nhận giá trị cũ, việc xác minh hợp đồng phải phát hiện được. Nếu client chỉ phân loại bằng `409` và không đọc `code`, không nhất thiết cần ràng buộc nội dung cụ thể của `message`.

Tương tác này có provider state như “`SKU-42 has one unit available`”. Không nên dựa vào một bản ghi tồn kho ngẫu nhiên trong database dùng chung: kết quả dễ thay đổi khi test chạy lặp lại hoặc song song.

### Khi nào không nên đưa một lỗi vào HTTP contract?

Lỗi timeout do mất kết nối, DNS không phân giải hoặc socket bị đóng xảy ra **trước khi có HTTP response**; không thể giả định provider sẽ trả `503` cho mọi lần mất kết nối. Hãy kiểm tra logic retry, circuit breaker, timeout và fallback ở các bài kiểm thử resilience/component phù hợp.

Với một request có tác dụng phụ như `POST /v1/reservations`, retry tự động còn có thể tạo thao tác trùng lặp. Nếu cần retry, phải xét tính idempotent, idempotency key và quy ước xử lý request lặp lại; không mặc định mọi lỗi `5xx` đều an toàn để thử lại.

## 6. Một mô hình hóa kết quả rõ ràng trong consumer

Consumer nên chuyển response kỹ thuật thành kết quả ứng dụng có ngữ nghĩa. Ví dụ biểu diễn quyết định trong `order-service`:

~~~mermaid
flowchart TD
    A[Order Service gọi Inventory API] --> B{Kết quả trả về}
    B -->|200, available true| C[Đủ điều kiện tiếp tục]
    B -->|200, available false| D[Báo hết hàng]
    B -->|404 SKU_NOT_FOUND| E[Báo SKU không tồn tại]
    B -->|409 INSUFFICIENT_STOCK| F[Yêu cầu giảm số lượng khi giữ hàng]
    B -->|503/timeout| G[Xử lý không khả dụng theo chính sách]
    B -->|Response không đúng hợp đồng| H[Báo lỗi tích hợp hoặc xử lý an toàn]
~~~

Sơ đồ gộp kết quả từ **hai endpoint**: lookup tồn kho và tạo reservation. Một response `409` của thao tác giữ hàng không nhất thiết là một response hợp lệ của endpoint tra cứu tồn kho. Khi viết hợp đồng, hãy gắn mỗi interaction với đúng request và provider state, không gom chúng thành danh sách mã HTTP toàn cục.

Trong mã Java/Spring, có thể ánh xạ response sang kiểu domain riêng như `AvailableStock`, `OutOfStock`, `UnknownSku`, `InsufficientStock` và `TemporarilyUnavailable`. Bài test consumer nên xác nhận kết quả domain hoặc hành vi hiển thị tương ứng, thay vì chỉ assert “không có exception”.

Một bảng kiểm thử phía consumer:

| Input được mock/stub | Điều cần assert ở consumer | Điều không nên làm |
|---|---|---|
| `200`, `available=true` | Có kết quả đủ hàng, cho phép bước kế tiếp | Chỉ assert response khác `null` |
| `200`, `available=false` | Phân loại hết hàng | Nhầm với mã sản phẩm không tồn tại |
| `404`, `SKU_NOT_FOUND` | Trả kết quả “không tìm thấy” | Retry vô hạn như lỗi server |
| `200 []` ở endpoint danh sách | Trả danh sách trống đúng kiểu | Parse thành một object hoặc coi như exception |
| `409`, `INSUFFICIENT_STOCK` ở endpoint giữ hàng | Phân loại lỗi nghiệp vụ | Âm thầm tạo reservation thành công |
| `503` hoặc lỗi mạng | Áp dụng chính sách xử lý lỗi tạm thời tương ứng | Nuốt lỗi và trả “hết hàng” giả |

## 7. Viết tương tác bằng Pact trong Java

Pact là một công cụ phổ biến cho **consumer-driven contract testing**. Phía consumer định nghĩa tương tác, kiểm tra HTTP client của mình với mock provider và xuất bản hợp đồng để provider xác minh. Với Java/JUnit 5, phần khai báo tương tác HTTP có thể có cấu trúc như sau:

~~~java
@Pact(consumer = "order-service")
RequestResponsePact productNotFound(PactDslWithProvider builder) {
    return builder
        .given("SKU UNKNOWN does not exist")
        .uponReceiving("an inventory lookup for an unknown SKU")
        .path("/v1/inventory/UNKNOWN")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "SKU_NOT_FOUND")
            .stringType("message", "SKU does not exist"))
        .toPact();
}
~~~

Đây là **đoạn khai báo interaction** minh họa, cần đặt trong lớp consumer test có cấu hình Pact/JUnit tương ứng. Test method đi kèm phải thật sự gọi HTTP client đang được ứng dụng dùng qua URL của Pact mock server, rồi assert client phân loại đúng `SKU_NOT_FOUND`. Việc chỉ khai báo một pact, không thực hiện lời gọi client, chưa chứng minh logic consumer hoạt động.

Trong ví dụ:

- `given(...)` đặt tên cho trạng thái mà provider phải chuẩn bị khi xác minh hợp đồng.
- `uponReceiving(...)` diễn đạt tình huống ở ranh giới và giúp đọc báo cáo verification.
- `path`, `method`, `status` và `headers` là phần giao ước HTTP.
- `stringValue("code", "SKU_NOT_FOUND")` thể hiện mã lỗi mà consumer cần giữ cố định.
- `stringType("message", ...)` minh họa trường được yêu cầu có kiểu chuỗi, không ràng buộc toàn bộ câu chữ.

Các phiên bản Pact JVM có thể khác nhau về package, API hoặc cấu hình test runner. Khi triển khai thực tế cần dùng dependency và cách khai báo khớp với phiên bản dự án. Nguyên tắc thiết kế vẫn là **matcher thể hiện chính xác nhu cầu của consumer**.

### Không dùng chung matcher cho mọi tình huống

Với response thành công, ta có thể dùng các matcher kiểu cho SKU, quantity, đồng thời yêu cầu giá trị `available=true` nếu đó là trạng thái mà consumer dựa vào. Với lỗi không tìm thấy, `code` có thể cần so khớp chính xác. Với trường sinh ngẫu nhiên như `requestId`, nếu consumer chỉ truyền tiếp để truy vết, nên ưu tiên matcher kiểu hoặc định dạng thay vì cố định giá trị giả lập.

Ngược lại, không nên biến mọi trường thành “chỉ cần đúng kiểu” khi consumer dựa vào giá trị cụ thể. Ví dụ, matcher boolean chấp nhận cả `true` và `false` sẽ không bảo vệ interaction “SKU còn hàng” nếu nhánh consumer cần chắc chắn `true`.

### Hai bước khác nhau: consumer test và provider verification

~~~mermaid
flowchart LR
    A[Consumer: định nghĩa 200, 404, 409 có ý nghĩa] --> B[Chạy client với Pact mock server]
    B --> C[Publish pact với version]
    C --> D[Provider tải các tương tác]
    D --> E[Chuẩn bị provider state]
    E --> F[Chạy verification trên ứng dụng Spring thật]
    F --> G{Có đúng hợp đồng?}
    G -->|Có| H[Ghi kết quả tương thích]
    G -->|Không| I[Hiện interaction bị phá vỡ]
~~~

Consumer test xanh chỉ chứng minh consumer tương tác phù hợp với mock theo hợp đồng. Provider verification xanh mới bổ sung bằng chứng rằng phiên bản provider cụ thể đáp ứng hợp đồng. Một tương tác `404` yêu cầu provider có trạng thái “SKU không tồn tại”; tương tác `200` cần trạng thái SKU tồn tại, dữ liệu sẵn sàng; tương tác `409` cần điều kiện nghiệp vụ gây xung đột.

## 8. Thiết kế trường hợp tương tự với Spring Cloud Contract

Spring Cloud Contract cũng cho phép mô tả request/response bằng hợp đồng, từ đó **sinh kiểm thử provider** và **stub** cho consumer. Ví dụ nội dung YAML minh họa một contract cho SKU không tồn tại:

~~~yaml
name: inventory-sku-not-found
request:
  method: GET
  url: /v1/inventory/UNKNOWN
response:
  status: 404
  headers:
    Content-Type: application/json
  body:
    code: SKU_NOT_FOUND
    message: SKU does not exist
~~~

Khi được đặt đúng cấu trúc dự án và cấu hình plugin tương ứng, contract DSL là nguồn để sinh test ở provider và stub dùng ở consumer. Cách tổ chức matcher, test base class và vị trí lưu contract có thể tùy phiên bản Spring Cloud Contract. Dữ liệu provider cho tình huống “`UNKNOWN` không tồn tại” cần được chuẩn bị trong môi trường chạy test sinh ra.

Nếu consumer chỉ phụ thuộc vào `code` thì có thể thiết kế matcher linh hoạt cho `message`, thay vì ràng buộc từng ký tự. Không nên viết một contract độc lập với hành vi thực của consumer, rồi xem việc build provider xanh là bằng chứng consumer xử lý đúng: consumer cần kiểm thử code của mình trước stub theo tương tác đã thống nhất.

Với cả Pact và Spring Cloud Contract, hai nguyên tắc không đổi: **chọn trường hợp dựa trên nhánh xử lý có ý nghĩa với consumer**, và **xác minh provider thực tế thực hiện đúng nhánh đó**.

## 9. Cô lập dữ liệu cho các tình huống success, empty và error

Nếu các tình huống được xác định bằng trạng thái dữ liệu, provider verification phải thiết lập trạng thái tương ứng một cách tái lập được. Không nên dùng cơ sở dữ liệu test dùng chung đang chứa dữ liệu ngẫu nhiên rồi giả định `SKU-42` sẽ luôn có tồn kho bằng 5.

| Interaction | Trạng thái provider cần tạo | Cách tránh phụ thuộc dữ liệu |
|---|---|---|
| Lookup còn hàng | `SKU-42` tồn tại, số lượng 5 | Tạo fixture riêng trước interaction |
| Lookup hết hàng | `SKU-EMPTY` tồn tại, số lượng 0 | Dùng SKU riêng, bảo đảm không bị các test khác sửa |
| SKU không tồn tại | `UNKNOWN` không có bản ghi | Xóa fixture cũ của SKU thử nghiệm, hoặc dùng database test cô lập |
| Danh sách kho trống | Kho `WH-EMPTY` không có sản phẩm | Namespace/kho thử riêng, kiểm tra không có bản ghi trôi nổi |
| Không đủ hàng khi giữ hàng | SKU có số lượng nhỏ hơn số lượng yêu cầu | Reset số lượng tồn kho và dữ liệu reservation trước từng interaction |
| Lỗi tạm thời được trả bằng HTTP | Provider ở trạng thái lỗi đã kiểm soát theo giao ước | Dùng chế độ test hoặc dependency giả lập có thể tái tạo, tránh dựa vào sự cố ngẫu nhiên |

Trong Pact, tên provider state qua `given(...)` được ánh xạ với handler bên provider, thường dùng `@State`. Với Spring Cloud Contract, dữ liệu được chuẩn bị qua cấu hình test, base class hoặc fixture phục vụ các test sinh ra. Trong hệ sinh thái Java/Spring, có thể dùng database test riêng, repository setup, rollback khi phù hợp hoặc Testcontainers để có môi trường dễ tái lập.

Các quy tắc hữu ích:

1. Chuẩn bị trạng thái **trước từng interaction**, không dựa vào thứ tự chạy test.
2. Đặt tên state theo ý nghĩa nghiệp vụ: “SKU không tồn tại”, “SKU còn 1 đơn vị”, “kho trống”.
3. Tránh dùng chung SKU hoặc reservation ID khi các test có thể chạy song song.
4. Dọn dữ liệu hoặc tái tạo cơ sở dữ liệu sau test để có thể chạy lại cùng kết quả.
5. Không dùng dữ liệu production hoặc thao tác thủ công trên hệ thống thật làm tiền điều kiện.

Nhờ đó, nếu verification `404` bỗng thất bại, nhóm có thể điều tra tương thích của response thay vì phải đoán test đã vô tình đọc trúng một bản ghi do lượt kiểm thử trước tạo ra.

## 10. Giữ hợp đồng đủ chặt nhưng không giòn

Contract testing không có mục tiêu sao chép toàn bộ response vào một snapshot rồi kiểm tra bằng phép so sánh chuỗi. Hợp đồng cần bắt đúng quy tắc consumer phụ thuộc:

| Chi tiết response | Khi nên kiểm tra chính xác | Khi nên dùng matcher linh hoạt |
|---|---|---|
| Mã trạng thái | Consumer phân nhánh `200`, `404`, `409` | Không nên làm lỏng nếu status điều khiển hành vi |
| Mã lỗi `code` | Client ánh xạ `SKU_NOT_FOUND` hoặc `INSUFFICIENT_STOCK` | Nếu client chỉ nhìn status và code không được dùng |
| Kiểu trường | Client cần số nguyên, boolean, mảng hoặc object | Giá trị mẫu thay đổi hợp lệ nhưng kiểu phải ổn định |
| Số lượng tồn kho | Interaction giả định chính xác `quantity=0` hoặc `available=true` để chọn nhánh | Khi client cần số nguyên không âm và giá trị thực tế có thể thay đổi |
| `message` người đọc | Khi ứng dụng thực sự phân nhánh theo chuỗi (nên hạn chế) | Khi chỉ hiển thị hoặc ghi log; thường nên kiểm tra kiểu/hiện diện |
| Timestamp/request ID | Nếu định dạng là giao ước | Khi giá trị thay đổi theo từng request; dùng matcher kiểu/định dạng |

Tránh các lỗi thiết kế sau:

- **Chỉ kiểm tra response thành công:** provider thay đổi body lỗi mà không bị phát hiện.
- **Xem `404`, `200 []` và `204` như nhau:** consumer có thể cố parse body không tồn tại hoặc hiển thị sai trạng thái.
- **Coi hết hàng là không tìm thấy:** làm sai quyết định nghiệp vụ.
- **So khớp cứng toàn bộ error message:** chỉnh sửa câu chữ không ảnh hưởng logic nhưng làm test đỏ.
- **Chỉ kiểm tra kiểu của error code:** provider có thể đổi mã lỗi mà client đang phân nhánh.
- **Bịa test cho mọi mã HTTP:** nhiều interaction không có nhánh xử lý trong consumer thật, tạo chi phí duy trì không cần thiết.
- **Trả `null` cho mọi lỗi ở client:** làm mất thông tin để phân biệt dữ liệu trống, lỗi nghiệp vụ và lỗi tạm thời.

Một cách nhìn thiết thực: nếu đổi một chi tiết mà consumer **không nhận ra** thì hợp đồng thường không cần khóa chi tiết đó; nếu đổi một chi tiết mà consumer **chuyển sai nhánh xử lý**, hợp đồng phải bảo vệ nó.

## 11. Quản lý phiên bản và xác minh các trường hợp trong CI/CD

Hợp đồng chứa cả success, empty và error nên được quản lý cùng phiên bản của consumer. Khi thay đổi mã lỗi hoặc ngữ nghĩa `404`, provider verification phải chạy với những hợp đồng có liên quan đến phiên bản consumer đang sử dụng.

Một quy trình Pact phổ biến:

1. Consumer CI chạy unit test và consumer contract test cho các nhánh có ý nghĩa; nếu xanh, xuất bản pact gắn với version/branch của consumer lên Pact Broker.
2. Provider CI lấy hợp đồng phù hợp, tạo các provider state, chạy verification trên ứng dụng provider và công bố kết quả xác minh.
3. Trước khi triển khai, pipeline đánh giá khả năng tương thích với các phiên bản đang triển khai bằng thông tin trong Broker (ví dụ cơ chế `can-i-deploy` khi được cấu hình và cập nhật đầy đủ).
4. Sau triển khai, ghi nhận phiên bản đã triển khai để các quyết định tiếp theo dựa trên trạng thái thực tế.

Với Spring Cloud Contract, pipeline thường chạy các test provider được sinh ra từ contract DSL, đóng gói stub và công bố đúng artifact/version để consumer CI kiểm tra các nhánh xử lý. Dù dùng công cụ nào, cần tránh việc consumer đang sử dụng stub/hợp đồng cũ nhưng provider đã thay đổi giao diện mới mà không có bước xác minh tương thích.

**Ví dụ thay đổi phá vỡ:** provider sửa lỗi SKU không tồn tại từ `404 {"code":"SKU_NOT_FOUND"}` thành `200 {"available":false}`. Nếu consumer phân biệt “không tồn tại” với “hết hàng”, đây là thay đổi ngữ nghĩa. Verification phải báo sai khác với hợp đồng của consumer vẫn dùng response cũ. Nếu cần chuyển đổi, nhóm có thể duy trì giao diện tương thích trong thời gian nâng cấp client hoặc phối hợp phiên bản API và lịch triển khai; không tự sửa kỳ vọng test cho khớp provider mới khi chưa kiểm tra consumer.

## 12. Quy trình thiết kế một tập tình huống tối thiểu

Khi chuẩn bị bài contract test mới, áp dụng lần lượt:

1. **Xác định một ranh giới.** Ghi consumer, provider và endpoint/message cụ thể.
2. **Liệt kê nhánh xử lý của consumer.** Khi nào tiếp tục, hiển thị empty state, dừng thao tác, yêu cầu sửa dữ liệu hoặc áp dụng retry?
3. **Chọn tình huống đại diện.** Ưu tiên một success, một empty/not found có ý nghĩa và một lỗi nghiệp vụ/điều kiện biên mà client thực sự xử lý.
4. **Mô tả request và response.** Thống nhất method, path, status, header, body và các giá trị phải giữ chính xác.
5. **Chuẩn bị provider state.** Mỗi tình huống có dữ liệu/điều kiện rõ, độc lập và có thể chạy lại.
6. **Viết consumer test.** Gọi client thật với mock/stub và assert kết quả nghiệp vụ của từng nhánh.
7. **Viết provider verification.** Chạy các interaction trên ứng dụng provider trong môi trường test.
8. **Đưa vào CI và gắn version.** Chia sẻ hợp đồng hoặc stub, hiển thị sai lệch và đánh giá tương thích trước khi triển khai.

Một **Definition of Done** gợi ý cho tập tương tác đầu tiên:

| Nội dung | Bằng chứng hoàn thành |
|---|---|
| Có ít nhất một success có dữ liệu | Consumer đọc đúng dữ liệu cần dùng; provider trả response đúng hợp đồng |
| Có một tình huống không có dữ liệu có ý nghĩa | Consumer phân biệt được dữ liệu trống với “hết hàng” hoặc lỗi kết nối |
| Có ít nhất một lỗi được consumer xử lý | Lỗi được ánh xạ sang hành vi nghiệp vụ dự kiến, không chỉ assert status |
| Provider state tái lập được | Verification không phụ thuộc vào thứ tự test và dữ liệu dùng chung |
| Matcher phản ánh nhu cầu consumer | Thay đổi mã lỗi hoặc cấu trúc quan trọng làm verification thất bại |
| Kết quả có thể truy vết | Biết phiên bản hợp đồng, consumer, provider và interaction bị lỗi trong CI |

“Có ít nhất một” chỉ là gợi ý cho bộ test khởi đầu; không phải yêu cầu cứng cho mọi endpoint. Với một API chỉ có nhánh thành công, không nên tạo một lỗi giả để đủ bảng. Với API có nhiều nhánh nghiệp vụ quan trọng, cần thêm interaction tương ứng.

## 13. Bài tập tình huống

Một ứng dụng `checkout-service` dùng `GET /v1/coupons/{code}` của `promotion-service` để kiểm tra mã giảm giá. Hiện consumer phân biệt bốn tình huống:

- Mã hợp lệ, còn hạn và áp dụng được.
- Mã không tồn tại.
- Mã tồn tại nhưng hết hạn.
- Provider không thể xử lý tạm thời.

Hãy thiết kế ma trận gồm request, response, provider state và hành vi consumer cho từng trường hợp. Trước khi viết Pact hoặc Spring Cloud Contract:

1. Quyết định “mã hết hạn” là response thành công có trạng thái nghiệp vụ hay error response riêng, rồi ghi rõ quyết định đó dựa trên giao ước API.
2. Với “không tồn tại”, quyết định consumer cần status nào và error code nào để phân biệt với “hết hạn”.
3. Với provider tạm thời không khả dụng, phân biệt HTTP `503` có response được định nghĩa với timeout không nhận được response.
4. Xác định trường nào được match chính xác, trường nào chỉ cần kiểu hoặc định dạng.
5. Đề xuất cách tạo provider state cô lập và một thay đổi phá vỡ giao diện mà verification phải phát hiện.

Không có một bộ mã HTTP duy nhất đúng cho mọi API coupon. Tiêu chí đánh giá là **hợp đồng diễn đạt rõ sự khác biệt mà checkout-service cần và provider có thể xác minh lặp lại được**.

## 14. Ghi nhớ

- Thiết kế tình huống xuất phát từ **nhánh xử lý của consumer**, không xuất phát từ mong muốn bao phủ mọi mã HTTP.
- `200` có dữ liệu, `200 []`, `204` và `404` có ý nghĩa khác nhau; phải thống nhất rõ trong API và hợp đồng.
- “Tồn tại nhưng hết hàng” là kết quả nghiệp vụ có dữ liệu, không đương nhiên là “không tìm thấy”.
- Chọn lỗi có ý nghĩa như validation, resource not found và business conflict khi consumer thực sự phân loại hoặc phản ứng với chúng.
- Cố định status/code/giá trị nào điều khiển hành vi; dùng matcher linh hoạt cho phần được phép thay đổi.
- Mỗi interaction cần provider state tái lập; consumer test với mock/stub và provider verification trên ứng dụng thật cung cấp hai phần bằng chứng bổ sung.
- Timeout và mất kết nối thường cần kiểm thử khả năng phục hồi ngoài tương tác HTTP contract thông thường.
- Pact/Pact Broker hoặc Spring Cloud Contract giúp đưa các tương tác có ý nghĩa vào CI/CD, gắn phiên bản và phát hiện thay đổi phá vỡ tích hợp trước khi phát hành.

Một hợp đồng có chất lượng không phải hợp đồng có nhiều ví dụ nhất. Đó là hợp đồng bảo vệ **đúng những khác biệt mà consumer cần hiểu** giữa thành công, không có dữ liệu và lỗi, đồng thời có thể được provider xác minh ổn định qua các lần phát hành.
