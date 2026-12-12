# Phương thức HTTP, đường dẫn và tham số đường dẫn

## 1. Ba thành phần tạo nên danh tính của một tương tác HTTP

Trong kiểm thử hợp đồng (*contract testing*), consumer và provider phải thống nhất **consumer gọi thao tác nào, ở đường dẫn nào và với định danh tài nguyên nào**. Phương thức HTTP (*HTTP method*), đường dẫn (*path*) và tham số đường dẫn (*path parameter*) thường là những phần đầu tiên của request cần được mô tả trong hợp đồng.

Giả sử `order-service` (consumer) cần tra cứu số lượng tồn kho từ `inventory-service` (provider):

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: inventory.internal
Accept: application/json
~~~

Request này có ba yếu tố đáng chú ý:

1. **Phương thức** `GET` thể hiện thao tác đọc mà consumer đang yêu cầu.
2. **Đường dẫn** `/v1/inventory/SKU-42` xác định tài nguyên hoặc chức năng mà provider công bố.
3. **Tham số đường dẫn** `SKU-42` là giá trị thực tế của biến `{sku}` trong route `/v1/inventory/{sku}`.

Nếu provider chỉ hỗ trợ `POST /v1/inventory/SKU-42` hoặc chuyển sang `GET /v2/inventory/SKU-42` mà consumer vẫn dùng request cũ, hai phía không còn tương thích. Việc cả consumer và provider đều vượt qua unit test riêng không đảm bảo một request như trên vẫn hoạt động. Contract test đưa chính tương tác đó vào bài kiểm tra có thể thực thi, giúp phát hiện thay đổi phá vỡ giao diện trước khi phát hành.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, các ví dụ sử dụng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Mục tiêu của bài này là thiết kế đúng phần **định tuyến request** trong hợp đồng để consumer gửi đúng phương thức, đúng đường dẫn và đúng giá trị biến; đồng thời provider xác minh được những kỳ vọng đó.

## 2. Phương thức HTTP là một phần của hợp đồng

Đường dẫn giống nhau không đồng nghĩa với cùng một thao tác. HTTP method xác định hành động được yêu cầu và mang ngữ nghĩa chuẩn mà client, server, cache, proxy và các thành phần trung gian có thể dựa vào.

| Phương thức | Ý nghĩa phổ biến | Ví dụ trong hệ thống đơn hàng | Điểm cần chú ý khi thiết kế hợp đồng |
|---|---|---|---|
| `GET` | Lấy biểu diễn tài nguyên | `GET /v1/inventory/SKU-42` | Kiểm tra đúng path; request không nên tạo hiệu ứng thay đổi trạng thái dự kiến |
| `HEAD` | Lấy metadata tương tự `GET` nhưng không trả response body | `HEAD /v1/products/SKU-42` | Nếu consumer dùng `HEAD`, cần mô tả rõ method; không tự giả định mọi API hỗ trợ |
| `POST` | Gửi dữ liệu để provider xử lý hoặc tạo tài nguyên theo giao diện | `POST /v1/reservations` | Body, kết quả tạo mới và cơ chế tránh thao tác trùng lặp có thể quan trọng |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên tại URI xác định theo giao ước | `PUT /v1/reservations/RSV-101` | Thống nhất ý nghĩa cập nhật và định danh; tính idempotent ở mức hiệu ứng được yêu cầu |
| `PATCH` | Áp dụng thay đổi một phần | `PATCH /v1/reservations/RSV-101` | Loại bản vá và body cần thỏa thuận; không mặc định idempotent |
| `DELETE` | Yêu cầu loại bỏ tài nguyên hoặc liên kết hiện tại | `DELETE /v1/reservations/RSV-101` | Kiểm tra đúng URI; hiệu ứng mục tiêu là idempotent dù mã response các lần gọi có thể khác |
| `OPTIONS` | Truy vấn tùy chọn giao tiếp được hỗ trợ | `OPTIONS /v1/inventory/SKU-42` | Chỉ đưa vào hợp đồng khi consumer thực sự phụ thuộc, chẳng hạn tương tác CORS cụ thể |

**Safe** và **idempotent** là hai khái niệm khác nhau:

- *Safe* nghĩa là phương thức được định nghĩa để **không yêu cầu thay đổi trạng thái** tài nguyên; `GET`, `HEAD`, `OPTIONS` là ví dụ phổ biến. Việc ghi log hoặc đo metrics khi đọc không làm chúng trở thành thao tác thay đổi nghiệp vụ.
- *Idempotent* nghĩa là gửi cùng yêu cầu nhiều lần có **hiệu ứng dự kiến lên trạng thái server giống một lần**. `GET`, `PUT` và `DELETE` có tính chất này theo ngữ nghĩa HTTP; `POST` và `PATCH` không được bảo đảm mặc định.
- Idempotent **không** có nghĩa response của lần đầu và lần lặp phải có cùng status. Ví dụ xóa tài nguyên lần đầu có thể trả `204`, lần sau `404`, tùy hợp đồng API, trong khi trạng thái cuối vẫn là không còn tài nguyên.

Contract test tập trung vào **method mà consumer thực sự gửi và response provider cam kết**. Nó không chứng minh mọi thuộc tính idempotency của một API chỉ bằng một interaction. Những thuộc tính cần kiểm tra ở mức chuỗi nhiều request hoặc đồng thời có thể cần integration test riêng.

### Method sai có thể dẫn đến lỗi gì?

Giả sử provider khai báo `GET /v1/inventory/{sku}` nhưng consumer gửi `POST /v1/inventory/SKU-42`. Tùy routing và cấu hình của provider, lời gọi có thể nhận `405 Method Not Allowed`, `404 Not Found` hoặc phản hồi khác. Không nên viết hợp đồng chỉ dựa trên dự đoán về một mã lỗi cố định cho mọi framework. Kỳ vọng cốt lõi là **consumer gửi `GET`**, và provider có thể tiếp nhận đúng request đó.

Nếu API thay `POST` bằng `PUT` để tạo reservation, việc tên đường dẫn không đổi không làm hai phiên bản trở nên tương thích. Hợp đồng cần ghi nhận thay đổi method như một thay đổi giao diện và xác minh các consumer đang dùng phiên bản cũ.

## 3. Đường dẫn: phân biệt URI và phần path

Một URL đầy đủ có thể gồm scheme, host, cổng, path, query string và fragment:

~~~text
https://inventory.example.test:8443/v1/inventory/SKU-42?warehouse=HN#detail
|---- scheme ----|host|port|---- path ---------|-- query --|fragment
~~~

Đối với hợp đồng HTTP request:

- **Host, scheme và cổng** thường là cấu hình môi trường hoặc base URL. Trong Pact mock test, địa chỉ này thường được thay bằng URL của mock server; provider verification trỏ đến server kiểm thử.
- **Path** của ví dụ là `/v1/inventory/SKU-42`. Đối với việc định tuyến, các segment cố định và vị trí biến là điều quan trọng.
- **Query string** `warehouse=HN` là một phần khác của request, cần được khai báo riêng nếu consumer sử dụng. Query parameter **không** phải path parameter.
- **Fragment** `#detail` là một phần tham chiếu phía client và thông thường không được gửi trong HTTP request tới server; không xem fragment là route mà provider nhận.

Ví dụ:

| Request | Path | Query parameters |
|---|---|---|
| `GET /v1/inventory/SKU-42` | `/v1/inventory/SKU-42` | Không có |
| `GET /v1/inventory/SKU-42?warehouse=HN` | `/v1/inventory/SKU-42` | `warehouse=HN` |
| `GET /v1/inventory?sku=SKU-42` | `/v1/inventory` | `sku=SKU-42` |

Hai request cuối có thể cùng đề cập một SKU nhưng là **hai giao diện khác nhau**. Nếu consumer đang gửi `/v1/inventory/SKU-42`, việc provider chỉ hỗ trợ `/v1/inventory?sku=SKU-42` là thay đổi đường dẫn phá vỡ tích hợp, trừ khi provider hỗ trợ song song cả hai.

### Những phần path cần thống nhất rõ

- Prefix như `/api` hoặc `/v1`: chuyển từ `/v1/...` sang `/v2/...` là thay đổi quan sát được ở giao diện.
- Segment cố định như `inventory` hay `reservations`: đổi tên từ số ít sang số nhiều có thể khiến route cũ không còn tồn tại.
- Số lượng và thứ tự segment: `/v1/warehouses/HN/inventory/SKU-42` khác `/v1/inventory/SKU-42/warehouses/HN`.
- Chữ hoa/chữ thường: path có thể được các framework, máy chủ và proxy xử lý khác nhau. Không tự giả định `/Inventory` và `/inventory` tương đương.
- Dấu gạch chéo cuối: `/v1/inventory/SKU-42` và `/v1/inventory/SKU-42/` có thể được định tuyến khác nhau. Nên dùng một quy ước rõ và kiểm tra request consumer gửi.

Đối với một API có gateway hoặc reverse proxy, nhóm cần thống nhất **đường dẫn nhìn thấy từ consumer**. Chẳng hạn gateway có thể nhận `/api/v1/inventory/SKU-42` nhưng chuyển đến Spring provider nội bộ ở `/v1/inventory/SKU-42`. Contract test phải kiểm tra đúng ranh giới mà nó tuyên bố bảo vệ; verification trực tiếp vào provider không tự chứng minh rewrite rule của gateway hoạt động.

## 4. Tham số đường dẫn: route template và giá trị thực

Một route template là mẫu định tuyến chứa vị trí biến. Ví dụ:

~~~text
Route:     /v1/inventory/{sku}
Request:   /v1/inventory/SKU-42
                         └─ sku = "SKU-42"
~~~

Ký hiệu `{sku}` trong định nghĩa Spring là **tên biến**. Nó không phải chuỗi literal mà consumer gửi tới server. Contract test của một interaction cần có **request thực** với một giá trị cụ thể, hoặc một quy tắc so khớp có thể tạo ra request mẫu hợp lệ.

Những đặc tính cần thiết kế gồm:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Vị trí biến | Biến nằm ở segment nào? | `/v1/warehouses/{warehouseId}/inventory/{sku}` |
| Giá trị hợp lệ | Chuỗi, số, UUID hoặc tập ký tự nào được phép? | `SKU-42` hoặc UUID |
| Ràng buộc cú pháp | Có chấp nhận khoảng trắng, chữ thường hoặc dấu `/` không? | SKU chỉ cho phép chữ/số và `-` |
| Quan hệ nghiệp vụ | Giá trị này xác định tài nguyên nào? | `sku` định danh sản phẩm, `warehouseId` định danh kho |
| Định dạng response khi không tìm thấy | Consumer xử lý thế nào nếu path hợp lệ nhưng không có tài nguyên? | `404` cùng mã lỗi đã thống nhất |
| Encoding | Giá trị đặc biệt được mã hóa trước khi ghép vào URL thế nào? | Khoảng trắng trong segment được mã hóa thành `%20` |

**Giá trị hợp lệ về cú pháp không đồng nghĩa tài nguyên tồn tại.** `SKU-999` có thể là SKU hợp lệ về định dạng nhưng chưa có trong database, dẫn đến `404` theo giao ước API. Ngược lại `SKU/999` chứa dấu `/` có thể vô tình trở thành hai path segments nếu không được xử lý đúng; đây là vấn đề cấu trúc request trước cả bước tra cứu dữ liệu.

### Hai tham số trong một đường dẫn

Giả sử cần tra tồn kho theo kho:

~~~http
GET /v1/warehouses/WH-HN/inventory/SKU-42 HTTP/1.1
Accept: application/json
~~~

Mẫu định tuyến là `/v1/warehouses/{warehouseId}/inventory/{sku}`. Trong Spring, `warehouseId` nhận `WH-HN` và `sku` nhận `SKU-42`. Nếu consumer đảo hai giá trị hoặc đổi thứ tự segment, provider có thể xử lý sai tài nguyên hoặc trả lỗi.

Khi viết hợp đồng, nên chọn một ví dụ cụ thể, có thể tái lập, nêu rõ **giá trị biến tương ứng với dữ liệu provider state**. Không nên để hai biến đều nhận cùng một chuỗi như `123` trong tất cả interaction, vì lỗi đảo vị trí có thể không được phát hiện trong consumer test.

## 5. Cách Spring Boot định tuyến method và path

Trong Spring MVC, controller thường khai báo phương thức và route qua annotation. Ví dụ provider `inventory-service`:

~~~java
@RestController
@RequestMapping("/v1/inventory")
class InventoryController {
    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @GetMapping("/{sku}")
    ResponseEntity<InventoryResponse> getInventory(
            @PathVariable("sku") String sku) {
        return inventoryService.find(sku)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

Mã trên là ví dụ cho **method + path + path parameter**: `@GetMapping("/{sku}")` kết hợp với `@RequestMapping("/v1/inventory")` tạo ra route `GET /v1/inventory/{sku}`. `@PathVariable("sku")` lấy segment tương ứng cho logic tra cứu. Response rỗng cho trường hợp `404` là một giao ước minh họa; nếu consumer yêu cầu error body, controller phải cung cấp body phù hợp.

Một thay đổi nhỏ trong provider:

~~~java
// Trước: consumer hiện tại gửi GET /v1/inventory/SKU-42
@GetMapping("/{sku}")

// Sau: chỉ còn GET /v1/inventory/by-sku/SKU-42
@GetMapping("/by-sku/{sku}")
~~~

Nếu chỉ thay mapping mà không giữ route cũ, consumer vẫn gửi `/v1/inventory/SKU-42` sẽ không còn khớp. Unit test của service nội bộ vẫn có thể thành công. Provider verification dựa trên hợp đồng cũ là nơi giúp phát hiện thay đổi này.

### Tên biến và tên segment khác nhau thế nào?

Đổi tên biến nội bộ `@PathVariable("sku")` thành `@PathVariable("productCode")` **không nhất thiết phá vỡ hợp đồng** nếu cấu trúc URI mà consumer thấy vẫn là `/v1/inventory/SKU-42` và ý nghĩa dữ liệu không đổi. Ngược lại, thêm segment literal `by-sku` vào URL là thay đổi quan sát được. Contract testing bảo vệ **giao diện bên ngoài**, không khóa cứng tên biến Java bên trong controller.

## 6. Mô tả method và path trong một Pact interaction

Trong Pact JVM, consumer tạo các tương tác với mock provider. Ví dụ sau mô tả request tra cứu SKU:

~~~java
@Pact(consumer = "order-service")
RequestResponsePact inventoryIsAvailable(PactDslWithProvider builder) {
    return builder
        .given("inventory SKU-42 is available")
        .uponReceiving("a GET request for inventory SKU-42")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body("""
            {"sku":"SKU-42","available":true,"quantity":5}
            """)
        .toPact();
}
~~~

Đây là phần **khai báo interaction**; trong dự án thực cần lớp Pact/JUnit và dependency đúng phiên bản. Test method phải gọi HTTP client **mà `order-service` thật sự sử dụng**, trỏ base URL về Pact mock server, rồi kiểm tra cách client xử lý response. Chỉ tạo pact từ DSL mà không gọi mã consumer không chứng minh được consumer xây dựng URL đúng.

Các thành phần liên quan trực tiếp tới chủ đề:

- `.method("GET")` ràng buộc phương thức mà mock provider mong đợi.
- `.path("/v1/inventory/SKU-42")` ràng buộc đường dẫn của interaction với giá trị path parameter cụ thể.
- `.given(...)` định nghĩa provider state cần được chuẩn bị khi xác minh trên provider thật; tên trạng thái không được gửi như một phần của HTTP request.
- `.uponReceiving(...)` đặt tên để người đọc báo cáo nhận biết tương tác.
- `.willRespondWith()` giúp mô tả status/body tối thiểu để consumer tiếp tục kiểm tra hành vi; trong bài này trọng tâm vẫn là method và path.

Nếu client gửi `GET /v1/inventory/SKU-43` hoặc `POST /v1/inventory/SKU-42` khi pact mong đợi request ở trên, mock server không có interaction phù hợp. Đây là tín hiệu sai khác phía consumer. Ở phía provider, verification phát lại request đã công bố và đối chiếu response với hợp đồng.

### Vì sao dùng path cụ thể trước khi mở rộng matcher?

Một interaction có thể dùng **một giá trị ví dụ** cho `{sku}`. Giá trị `SKU-42` nên được chọn sao cho provider state có thể tạo và xác minh rõ. Nếu muốn test nhiều SKU cùng định dạng, có thể dùng matcher cho path (tùy DSL/version Pact) nhưng cần bảo đảm:

1. Matcher chỉ chấp nhận cấu trúc path dự kiến, ví dụ route `/v1/inventory/{sku}`.
2. Có giá trị mẫu mà provider thật có thể xử lý khi verification.
3. Matcher không bỏ qua segment quan trọng hoặc nhận nhầm endpoint khác.
4. Những hành vi khác nhau như “SKU tồn tại” và “SKU không tồn tại” vẫn là các interaction/provider state riêng nếu consumer xử lý chúng khác nhau.

Một regex rất rộng như `.*/.*` có thể chấp nhận sai path và che giấu lỗi đổi route. Nếu SKU có dạng chữ hoa, số và gạch nối, có thể bắt đầu từ mẫu định hướng `^/v1/inventory/[A-Z0-9-]+$` rồi điều chỉnh theo **quy tắc ID thực**. Không nên tuyên bố một regex như vậy áp dụng cho mọi hệ thống: SKU có thể chứa ký tự khác, nên quy tắc phải được thống nhất giữa consumer và provider.

## 7. Trình bày cùng tương tác bằng Spring Cloud Contract

Spring Cloud Contract hỗ trợ mô tả hợp đồng phía provider bằng DSL; plugin có thể sinh provider test và stub cho consumer. Một contract YAML minh họa request với method và path cụ thể:

~~~yaml
name: inventory-available
request:
  method: GET
  url: /v1/inventory/SKU-42
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    sku: SKU-42
    available: true
    quantity: 5
~~~

Đoạn trên nhấn mạnh **`method: GET`** và **`url: /v1/inventory/SKU-42`**. Trong dự án thật, vị trí contract, plugin, base class và cơ chế tạo dữ liệu test cần cấu hình theo phiên bản Spring Cloud Contract đang dùng. Nếu muốn khớp động nhiều path, phải chọn matcher/DSL hỗ trợ và bảo đảm URL ví dụ dùng cho provider test là hợp lệ; một wildcard vô điều kiện không thay thế việc xác định route của consumer.

Khi consumer test với stub được sinh từ hợp đồng, việc gọi sai method/path phải được phát hiện. Khi provider chạy các bài test được sinh, mapping thật phải trả response phù hợp với request theo hợp đồng. Cách sở hữu hợp đồng khác Pact nhưng nguyên tắc vẫn là **giao diện bên ngoài quyết định kỳ vọng**.

| Khía cạnh | Pact | Spring Cloud Contract |
|---|---|---|
| Nơi thường định nghĩa interaction | Consumer mô tả điều mình cần | Provider hoặc nhóm phối hợp lưu DSL hợp đồng |
| Kiểm tra phía consumer | Test client thật trước mock provider của Pact | Test client trước stub được sinh từ contract |
| Kiểm tra phía provider | Provider verification phát lại các tương tác | Provider test được sinh từ hợp đồng |
| Method/path | Khai báo trong Pact interaction | Khai báo trong request của contract DSL |
| Chia sẻ/phiên bản | Pact Broker và version/branch của các bản dựng | Artifact/repository chứa contract và stub gắn với version |

Đối với một ranh giới, nhóm nên làm rõ nguồn hợp đồng được xem là có thẩm quyền và cách xử lý thay đổi để tránh duy trì các kỳ vọng không đồng bộ.

## 8. Path parameter: giá trị, mã hóa URL và lỗi biên

Path parameter không chỉ là chuỗi nội suy vào URL. Nếu consumer nhận ID từ đầu vào hoặc các nguồn bên ngoài, việc tạo URI cần tuân thủ quy tắc mã hóa theo **path segment**.

### Không ghép URL bằng chuỗi thiếu kiểm soát

Giả sử mã sản phẩm chứa khoảng trắng: `SKU 42`. Request có thể cần dạng mã hóa:

~~~text
Giá trị định danh:   SKU 42
URI path segment:    SKU%2042
Request path:        /v1/inventory/SKU%2042
~~~

Trong Java/Spring, ưu tiên sử dụng API dựng URI có hỗ trợ biến path và encoding phù hợp thay vì nối chuỗi tùy tiện. Ví dụ ý tưởng với Spring `UriComponentsBuilder`:

~~~java
URI target = UriComponentsBuilder
    .fromPath("/v1/inventory/{sku}")
    .encode()
    .buildAndExpand("SKU 42")
    .toUri();
// Ý định: biểu diễn SKU có khoảng trắng dưới dạng path segment được mã hóa.
~~~

Cần dùng cách dựng URI nhất quán với HTTP client và Spring version của dự án. Nếu identifier được phép chứa ký tự đặc biệt, phải thử thực tế quy trình encode/decode tại gateway và provider, đặc biệt với dấu `/` được mã hóa thành `%2F`: một số proxy hoặc web server có thể giải mã, từ chối hoặc định tuyến khác nhau. Với ID nội bộ, sử dụng tập ký tự an toàn cho segment và định nghĩa quy tắc ID rõ ràng thường giảm rủi ro.

Các trường hợp nên xem xét khi thiết kế test:

| Dữ liệu | Rủi ro | Điều cần thống nhất |
|---|---|---|
| `SKU-42` | Trường hợp thông thường | Consumer tạo đúng segment, provider ánh xạ đúng `sku` |
| `sku-42` | Khác biệt chữ hoa/chữ thường | ID có phân biệt hoa/thường không? |
| `SKU 42` | Khoảng trắng trong path | Cách mã hóa, giải mã và giới hạn định danh |
| `SKU/42` | Dấu `/` có thể tạo thêm segment | Có cho phép trong ID không, và gateway/provider xử lý ra sao? |
| Chuỗi rỗng | Thiếu segment cuối | Consumer chặn trước khi gọi hay provider xử lý route/validation? |
| UUID sai định dạng | Biến không hợp lệ về cú pháp | API trả lỗi theo chính sách nào; interaction nào consumer thật sự xử lý? |

Trong contract testing, nên kiểm tra các trường hợp biên **có tác động đến hành vi consumer**. Các bài kiểm tra fuzzing và an toàn URL phức tạp có thể nằm trong component/integration/security testing. Không cần biến một hợp đồng thành bộ kiểm thử mọi chuỗi có thể xảy ra.

## 9. Phân biệt path parameter, query parameter, header và body

Ví dụ đặt hàng có thể sử dụng cả bốn loại dữ liệu:

~~~http
POST /v1/warehouses/WH-HN/reservations?dryRun=true HTTP/1.1
Content-Type: application/json
X-Request-Id: req-2026-001

{
  "sku": "SKU-42",
  "quantity": 2
}
~~~

| Vị trí dữ liệu | Ví dụ | Vai trò |
|---|---|---|
| HTTP method | `POST` | Thao tác được yêu cầu |
| Path cố định | `/v1/warehouses/`, `/reservations` | Cấu trúc route |
| Path parameter | `WH-HN` trong `{warehouseId}` | Xác định kho đích |
| Query parameter | `dryRun=true` | Tùy chọn thực thi |
| Header | `X-Request-Id` | Metadata cho request |
| Request body | `sku` và `quantity` | Dữ liệu nghiệp vụ để tạo reservation |

Điều quan trọng là không “sửa” sai khác ở một vị trí bằng cách khai báo ở vị trí khác. Nếu API yêu cầu `/v1/warehouses/{warehouseId}/reservations`, việc consumer gửi `/v1/reservations?warehouseId=WH-HN` là request **khác hợp đồng** ngay cả khi dữ liệu cùng biểu diễn một kho.

## 10. Xây ma trận kiểm thử method và path cho một ranh giới

Một bộ interaction cho `order-service` → `inventory-service` có thể được thiết kế như sau:

| Tình huống | Method + path được gửi | Provider state | Điều consumer cần nhận biết |
|---|---|---|---|
| SKU còn hàng | `GET /v1/inventory/SKU-42` | SKU tồn tại và có hàng | Response thành công, dữ liệu được giải mã |
| SKU không tồn tại | `GET /v1/inventory/UNKNOWN` | SKU không có trong dữ liệu test | Response không tìm thấy theo giao ước |
| Tra tồn kho theo kho | `GET /v1/warehouses/WH-HN/inventory/SKU-42` | Kho và SKU tồn tại | Hai path variable nằm đúng vị trí |
| Tạo yêu cầu giữ hàng | `POST /v1/reservations` | Có tồn kho đủ giữ | Consumer dùng `POST` đúng endpoint và body cần thiết |
| Hủy reservation | `DELETE /v1/reservations/RSV-101` | Reservation tồn tại | Consumer gửi đúng method, ID reservation |

Không phải tất cả dòng trong bảng phải thuộc một pilot. Chọn những interaction consumer thật sự dùng và có quyết định nghiệp vụ tương ứng. Bên cạnh đó, nên có bài test để phát hiện sai sót thường gặp:

- Client vô tình đổi `GET` sang `POST` khi refactor một HTTP wrapper.
- Đường dẫn bị thiếu prefix `/v1` sau khi thay base URL.
- Client thêm hoặc bỏ dấu `/` tại chỗ không được hợp đồng chấp nhận.
- Đảo vị trí `warehouseId` và `sku` khi dùng template có hai biến.
- Client gửi literal `{sku}` do quên expand biến.
- Giá trị có khoảng trắng hoặc ký tự đặc biệt bị ghép vào URL mà không encode.

Một số sai sót được kiểm tra qua consumer test với mock/stub; những thay đổi routing ở provider được phát hiện qua provider verification. **Không nên kỳ vọng provider verification tự kiểm tra mọi lỗi trong quá trình consumer dựng URL nếu consumer test không gọi client thật.**

### Ví dụ thay đổi phá vỡ tương thích

Phiên bản provider mới thay:

~~~text
Trước: GET /v1/inventory/{sku}
Sau:   GET /v1/inventory/by-sku/{sku}
~~~

Nếu provider xóa route cũ, các consumer chưa nâng cấp sẽ bị ảnh hưởng. Một cách chuyển đổi có thể là **hỗ trợ đồng thời hai route** trong giai đoạn chuyển phiên bản, xác minh cả các hợp đồng còn liên quan rồi mới ngừng hỗ trợ route cũ sau khi xác nhận không còn consumer cần dùng. Pact Broker có thể hỗ trợ theo dõi quan hệ phiên bản và kết quả verification; việc đánh giá khả năng triển khai đòi hỏi dữ liệu version và deployment được công bố đầy đủ.

Không nên chỉ sửa hợp đồng thành route mới để làm CI xanh mà chưa xác minh code consumer hiện hành đã chuyển sang route đó.

## 11. Provider state và tính độc lập của test

Đường dẫn có giá trị tham số cụ thể thường gắn với dữ liệu trong provider. Nếu hợp đồng đòi `GET /v1/inventory/SKU-42` trả dữ liệu tồn kho, provider phải có SKU tương ứng trước khi xác minh.

Với Pact:

~~~java
@State("inventory SKU-42 is available")
void inventoryAvailable() {
    // Chuẩn bị bản ghi SKU-42 trong database test với số lượng phù hợp.
}
~~~

Handler này là ví dụ về ý tưởng chuẩn bị trạng thái; project thực cần cấu hình verifier và cơ chế nạp dữ liệu phù hợp. Với Spring Cloud Contract, có thể dùng base class, fixture hoặc repository setup cho test sinh ra. Các bài test nên:

1. Tạo dữ liệu test trước mỗi interaction, không dựa vào thứ tự chạy.
2. Dùng ID riêng cho các tình huống khác nhau và cho lượt chạy song song.
3. Dọn dẹp hoặc reset dữ liệu sau test.
4. Phân biệt trường hợp **path hợp lệ nhưng tài nguyên không tồn tại** với **path không hợp lệ về cú pháp**.
5. Tránh gọi môi trường production hoặc dùng dữ liệu chia sẻ thay đổi không kiểm soát.

Thất bại của provider verification có thể bắt nguồn từ route bị đổi, method sai, response không phù hợp **hoặc** dữ liệu provider state chưa được chuẩn bị đúng. Khi điều tra, cần kiểm tra interaction và trạng thái kiểm thử thay vì lập tức sửa kỳ vọng hợp đồng.

## 12. Đưa tương tác method/path vào CI/CD

Một quy trình gợi ý với Pact:

~~~mermaid
flowchart TD
    A[Consumer sửa HTTP client] --> B[Consumer contract test chạy với mock]
    B --> C{Method và path khớp interaction?}
    C -->|Không| D[CI báo request không khớp]
    C -->|Có| E[Publish pact kèm version]
    E --> F[Provider lấy hợp đồng liên quan]
    F --> G[Khởi chạy Spring provider và chuẩn bị state]
    G --> H[Provider verification]
    H --> I{Provider hỗ trợ method/path và response?}
    I -->|Không| J[CI báo interaction bị phá vỡ]
    I -->|Có| K[Ghi nhận kết quả xác minh]
~~~

Phía consumer nên chạy test khi có thay đổi HTTP client, mapping endpoint, serializer hoặc cấu hình gọi API. Phía provider nên chạy verification khi thay controller, API gateway mapping, path prefix hoặc API version. Contract được gắn với phiên bản cụ thể; không tái sử dụng một version identifier cho hai bản dựng có nội dung khác nhau.

Với Spring Cloud Contract, hợp đồng được dùng để tạo provider test và stub. Consumer test với stub đúng phiên bản; provider chạy các bài test sinh ra trong build. Nếu hệ thống có gateway rewrite hoặc ingress route riêng, cần bổ sung kiểm thử ở ranh giới tương ứng; việc xác minh trực tiếp controller không bảo đảm mọi cấu hình mạng phía ngoài đúng.

## 13. Các sai lầm thường gặp

**Chỉ kiểm tra body response, bỏ qua request method và path.** Hai bên có thể trả cùng JSON nhưng consumer gọi endpoint không còn được hỗ trợ. Mỗi interaction phải có request rõ ràng.

**Dùng matcher path quá rộng.** Regex chấp nhận mọi path có thể che giấu đổi route hoặc nhầm resource. Hãy neo segment cố định và giới hạn đúng vị trí biến.

**Nhầm path parameter với query parameter.** `/v1/inventory/SKU-42` khác `/v1/inventory?sku=SKU-42`. Nếu consumer thay đổi cách gọi, hợp đồng phải phản ánh đúng giao diện mới.

**Khóa chi tiết nội bộ không quan sát được.** Tên biến Java hoặc tên method controller không nhất thiết thuộc hợp đồng. Test nên kiểm tra request/response công khai.

**Quên URL encoding.** Ghép ID từ input trực tiếp có thể tạo path khác mong muốn. Cần quy tắc ID rõ và bộ dựng URI phù hợp.

**Dùng chung dữ liệu không tái lập được.** Contract với SKU cụ thể có thể chập chờn nếu database thay đổi ngoài ý muốn.

**Chỉ kiểm tra provider và không chạy mã consumer.** Một provider có thể hỗ trợ `GET /v1/inventory/SKU-42`, nhưng client thực tế vẫn vô tình gửi `GET /inventory/SKU-42`. Cần kiểm tra cả hai phía.

**Đổi hợp đồng cùng lúc đổi provider mà bỏ qua consumer phiên bản cũ.** Hợp đồng mới xanh không chứng minh những consumer đang chạy còn tương thích. Quản lý phiên bản và kết quả verification là phần quan trọng của phát hành độc lập.

## 14. Thực hành: thiết kế hợp đồng cho định tuyến nhiều biến

Cho một API cung cấp tồn kho theo kho hàng:

~~~http
GET /v1/warehouses/WH-DN/inventory/SKU-42 HTTP/1.1
Accept: application/json
~~~

Provider Spring khai báo route `/v1/warehouses/{warehouseId}/inventory/{sku}`. Consumer sử dụng các cặp định danh kho và SKU khác nhau khi tạo đơn.

Hãy tự xác định:

1. Phần nào của request là method; segment nào là literal và segment nào là path parameter?
2. Nếu client đảo `WH-DN` và `SKU-42`, mock provider có nhận interaction đã định nghĩa không? Làm sao chọn ví dụ để dễ phát hiện lỗi này?
3. Nếu provider đổi path thành `/v2/warehouses/{warehouseId}/inventory/{sku}`, điều gì xảy ra với consumer đang gửi `/v1/...`?
4. Nếu SKU không tồn tại nhưng định dạng vẫn hợp lệ, provider state và response khác thế nào so với một SKU chứa ký tự `/` không được hỗ trợ?
5. Nếu một gateway thêm prefix `/api` bên ngoài, ranh giới nào cần được kiểm tra để bảo vệ URI mà consumer thực sự gọi?
6. Trong Pact hoặc Spring Cloud Contract, hãy chỉ ra nơi khai báo method/path, nơi tạo provider state và bước nào xác minh provider thật.

Một lời giải mẫu cho mục tiêu đầu tiên:

| Thành phần | Giá trị |
|---|---|
| Method | `GET` |
| Các segment cố định | `v1`, `warehouses`, `inventory` |
| `warehouseId` | `WH-DN` |
| `sku` | `SKU-42` |
| Mẫu route | `/v1/warehouses/{warehouseId}/inventory/{sku}` |

Hãy sử dụng ít nhất hai giá trị tham số **khác dạng** khi thiết kế interaction để tránh test vô tình vẫn khớp nếu client hoán đổi vị trí. Khi provider triển khai thay đổi route, thử một thay đổi có chủ đích trên nhánh test và quan sát provider verification thất bại trước khi cân nhắc phát hành.

## 15. Ghi nhớ

- **Method, path và path parameter là phần giao diện HTTP mà consumer quan sát được.** Một thay đổi nhỏ ở bất kỳ phần nào có thể phá vỡ tích hợp.
- **Path template không phải request literal.** `{sku}` được thay bằng giá trị như `SKU-42`; hợp đồng cần mô tả tương tác có request cụ thể hoặc matcher có giá trị ví dụ phù hợp.
- **Query parameter khác path parameter.** Không tự chuyển cách biểu diễn từ path sang query khi chưa phối hợp với consumer.
- **Matcher phải đủ chặt để bảo vệ route.** Tránh wildcard cho phép request sai endpoint vẫn được chấp nhận.
- **Encoding và định dạng ID có thể ảnh hưởng route.** Dùng API dựng URI phù hợp và thống nhất quy tắc định danh.
- **Consumer test và provider verification bổ sung cho nhau.** Mock/stub giúp kiểm tra request client gửi; provider verification kiểm tra ứng dụng thật có đáp ứng interaction đó hay không.
- **Version và CI/CD giữ hợp đồng hữu ích qua nhiều lần triển khai.** Pact Broker hoặc các artifact Spring Cloud Contract giúp chia sẻ kỳ vọng và kết quả, nhưng cần gắn với đúng phiên bản.

Thiết kế tốt phần phương thức HTTP, đường dẫn và tham số đường dẫn giúp contract test phát hiện chính xác thay đổi định tuyến, đồng thời giữ hợp đồng tập trung vào những gì consumer thực sự gọi. Đây là nền tảng để tiếp tục mô tả query, header, body, trạng thái và quy tắc so khớp trong các tương tác HTTP đầy đủ.
