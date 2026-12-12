# Request không khớp do method, path, query hoặc header

Trong contract testing, một interaction HTTP mô tả request mà consumer dự kiến gửi và response mà provider cần trả. Khi request thực tế khác contract ở chi tiết nhỏ như dùng PATCH thay PUT, thêm slash cuối path, gửi query parameter dưới dạng lặp hoặc đổi giá trị header, test có thể thất bại dù endpoint vẫn hoạt động khi gọi thủ công.

Lỗi request mismatch thường bắt đầu từ **khác biệt giữa request được mô tả trong contract và request được gửi qua HTTP client, framework hoặc gateway**. Để xử lý đúng, cần xác định test đang chạy ở phía consumer hay provider, lấy request thực tế, so sánh từng thành phần và sửa đúng nơi tạo request hoặc định nghĩa contract.

Bài thuộc chương **Chẩn đoán sự cố** trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Nội dung tập trung vào method, path, query, header, encoding và mismatch report; cách dùng Pact JVM và Spring Cloud Contract để tạo request có thể tái lập; cách phân biệt lỗi consumer gửi sai với provider route/configuration sai; và cách bổ sung test để lỗi không quay lại.

## 1. Hiểu đúng request mismatch ở từng phía

Trước khi xem log, cần xác định test đang kiểm tra chiều nào.

### 1.1. Consumer test với Pact mock server

Trong consumer test, Pact tạo mock server dựa trên interaction do consumer định nghĩa. Consumer client gửi request tới mock server. Nếu request không khớp, mock server không tìm được interaction tương ứng và thường trả lỗi hoặc ghi nhận request unexpected.

Ví dụ contract mong đợi:

```http
GET /api/products/sku-42?locale=vi
Accept: application/json
```

Nhưng client gửi:

```http
GET /api/products/sku-42?locale=vi-VN
Accept: application/json
```

Hai request gần giống nhau nhưng query value khác. Consumer test phải thất bại vì contract mô tả locale=vi.

### 1.2. Provider verification

Trong provider verification, Pact verifier lấy interaction từ Pact và phát request tới provider thật hoặc test target của provider. Provider không tự gửi request tới mock server; verifier gửi request đã được contract mô tả. Sau đó verifier so sánh response provider trả về với response expectation.

Nếu provider route không nhận path/method được replay, kết quả có thể là 404/405 hoặc response khác kỳ vọng. Report thường thể hiện **response mismatch sau khi request contract đã được gửi**. Đừng nhầm lỗi này với consumer client gửi request sai trong consumer test.

### 1.3. Spring Cloud Contract

Spring Cloud Contract sinh provider tests từ contract DSL. Generated test gửi request theo method/path/query/header đã khai báo và kiểm tra response. Nếu test nhận 404/405 hoặc response sai, cần đối chiếu request được sinh với mapping của Spring controller, context path, servlet filters và cấu hình test.

| Loại test | Ai gửi request? | Request mismatch thường có nghĩa |
|---|---|---|
| Pact consumer test | Consumer client gửi tới Pact mock server | Consumer request khác interaction đã định nghĩa |
| Pact provider verification | Pact verifier gửi request từ Pact tới provider | Provider không xử lý request contract như kỳ vọng hoặc target/configuration sai |
| Spring Cloud Contract generated test | Generated test gửi request tới provider test context | Provider route/handler hoặc contract test setup không khớp |
| Manual curl/Postman | Người kiểm tra gửi request | Chưa chứng minh client trong test gửi giống vậy |

Hãy ghi rõ test layer trước khi sửa. Nếu nhầm chiều, nhóm có thể thay contract để hợp thức hóa consumer bug hoặc sửa client dù provider mapping mới là nguyên nhân.

## 2. Quy trình chẩn đoán theo thứ tự

Khi nhận lỗi mismatch, dùng quy trình có thể tái lập:

1. Xác định consumer/provider, interaction description và test framework.
2. Lấy request contract mong đợi từ Pact/SCC report.
3. Lấy request thực tế từ mock server, HTTP client log hoặc provider access log.
4. So sánh **method** trước.
5. So sánh **path**, context path, trailing slash và encoding.
6. So sánh **query parameters**, kể cả duplicate, missing và empty values.
7. So sánh **headers**, đặc biệt Content-Type, Accept, Authorization và custom headers.
8. Kiểm tra redirect, proxy, gateway hoặc base URL có biến đổi request không.
9. Tái hiện bằng request tối thiểu, rồi sửa nguồn tạo request hoặc contract.
10. Chạy lại đúng interaction và suite liên quan.

| Thành phần | Contract | Request thực tế | Kết quả |
|---|---|---|---|
| Method | GET | GET | Match |
| Path | /api/products/sku-42 | /api/products/sku-42/ | Có thể mismatch |
| Query | locale=vi | locale=vi-VN | Mismatch |
| Accept | application/json | application/json | Match |
| Authorization | Bearer token | Header bị thiếu | Mismatch nếu contract yêu cầu |

Không sửa đồng thời cả contract và client trước khi biết khác biệt cụ thể. Nếu thay nhiều thứ cùng lúc, test xanh trở lại nhưng nguyên nhân gốc có thể vẫn còn.

## 3. Method: GET, POST, PUT, PATCH, DELETE

HTTP method là một phần của request identity. Các method không thể thay thế nhau chỉ vì cùng path.

| Method | Ý nghĩa thường dùng | Lỗi thường gặp |
|---|---|---|
| GET | Đọc resource | Client gửi POST do wrapper mặc định |
| POST | Tạo resource hoặc thực thi command | Client gửi PUT trong khi provider chỉ map POST |
| PUT | Thay thế resource theo semantics API | Client dùng PATCH cho update một phần |
| PATCH | Cập nhật một phần | Gateway hoặc mock chỉ hỗ trợ PUT |
| DELETE | Xóa hoặc đánh dấu xóa | Client gửi POST với action path |
| HEAD | Lấy headers tương tự GET, không có response body | Test kỳ vọng GET nhưng client dùng HEAD |
| OPTIONS | Khám phá capabilities/CORS preflight | Browser gửi OPTIONS trước request thật |

### 3.1. Đọc method trong mismatch report

Nếu report nói expected GET nhưng received POST, hãy kiểm tra:

- Annotation trên Spring client: @GetExchange, @PostExchange, @GetMapping hoặc @PostMapping.
- Feign method annotation.
- WebClient method builder.
- RestTemplate/RestClient call.
- Wrapper hoặc interceptor có override method.
- Redirect từ proxy/gateway có thay đổi method hay không.
- Test fixture đang gọi đúng client method hay nhầm endpoint.

Ví dụ Spring HTTP Interface:

```java
@HttpExchange("/api/products")
interface ProductClient {

    @GetExchange("/{sku}")
    Product getProduct(
        @PathVariable String sku,
        @RequestParam String locale
    );
}
```

Nếu client thực tế dùng @PostExchange do copy nhầm method, Pact mock server sẽ nhận POST và không match interaction GET.

### 3.2. PUT và PATCH không nên đổi chỉ để test xanh

PUT thường mô tả thay thế representation; PATCH thường mô tả thay đổi một phần. Việc đổi method có thể thay đổi idempotency, validation, audit và side effects. Hãy sửa theo API semantics đã thống nhất, không chọn method chỉ vì provider route hiện tại tình cờ nhận được.

### 3.3. Kiểm tra method qua proxy/redirect

Một số redirect status có thể khiến client thay đổi method hoặc xử lý body khác nhau tùy status và HTTP client. Nếu request ban đầu đúng nhưng provider access log thấy method khác, kiểm tra URL redirect từ HTTP sang HTTPS, redirect từ base path cũ, reverse proxy rewrite, client redirect policy và HTTP client configuration.

## 4. Path: base path, path variable và trailing slash

Path mismatch là nhóm lỗi phổ biến trong Spring applications.

Contract:

```http
GET /api/v1/orders/ord-100
```

Request thực tế:

```http
GET /v1/orders/ord-100
```

Nguyên nhân có thể là thiếu context path /api hoặc base URL đã bao gồm prefix nhưng client lại thêm lần nữa.

### 4.1. Phân biệt base URL, context path và mapping

Một endpoint có thể được tạo từ nhiều lớp:

```text
HTTP request path
  = reverse-proxy prefix
  + servlet context path
  + controller class mapping
  + method mapping
  + path variable
```

Ví dụ:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    @GetMapping("/{orderId}")
    OrderDto get(@PathVariable String orderId) {
        // ...
    }
}
```

Nếu Spring Boot còn cấu hình server.servlet.context-path=/platform, đường dẫn bên ngoài có thể là /platform/api/v1/orders/ord-100. Nếu proxy loại bỏ /platform trước khi forward, request nội bộ lại có path khác. Contract phải mô tả đúng boundary mà consumer nhìn thấy; provider test target phải tái hiện đúng boundary đó.

### 4.2. Trailing slash

/orders/ord-100 và /orders/ord-100/ có thể được framework xử lý giống hoặc khác nhau tùy cấu hình/version. Không dựa vào giả định Spring luôn bỏ slash cuối. Pact path matching cần được xem là path contract cụ thể; nếu muốn chấp nhận nhiều dạng, phải dùng matcher phù hợp và xác định API có thực sự hỗ trợ cả hai.

Nếu client tự thêm slash cuối, hãy quyết định canonical path là gì và sửa client hoặc provider mapping có chủ đích. Đừng dùng regex rộng như /orders/.+ nếu nó có thể chấp nhận path không hợp lệ.

### 4.3. Path variable và encoding

Giả sử SKU chứa dấu gạch chéo, khoảng trắng hoặc ký tự Unicode. Path variable cần được encode đúng. sku/A không thể luôn được coi như một segment đơn; slash có thể phân tách path segments.

Các câu hỏi cần kiểm tra:

- Client encode path variable trước khi ghép URL hay framework encode tự động?
- Có encode hai lần không, ví dụ %2F thành %252F?
- Provider/proxy có decode %2F thành slash trước routing không?
- Ký tự Unicode được encode UTF-8 thống nhất không?
- Dấu %, +, # có bị xử lý như URL syntax không?

Với identifier có thể chứa ký tự đặc biệt, ưu tiên quy ước encoding rõ và test các giá trị đại diện. Nếu identifier có slash, cân nhắc thiết kế endpoint dùng query parameter hoặc body thay vì nhét vào một path segment.

## 5. Query parameters: tên, giá trị, duplicate và empty

Query string dễ gây mismatch vì nhiều client tự encode, bỏ giá trị rỗng hoặc serialize collection theo quy ước riêng.

Contract:

```http
GET /api/products?category=books&locale=vi&page=0
```

Request thực tế:

```http
GET /api/products?locale=vi&category=books&page=0
```

Thứ tự query parameter thường không có ý nghĩa với server HTTP, và Pact xử lý query theo cấu trúc parameter thay vì yêu cầu toàn bộ chuỗi query luôn có cùng thứ tự. Tuy nhiên, **tên, số lần xuất hiện và giá trị** vẫn cần khớp theo contract/matching rules.

### 5.1. Missing khác empty

Các dạng sau không nhất thiết tương đương:

```text
?search
?search=
(no search parameter)
?search=null
```

- Parameter có mặt nhưng không có dấu bằng.
- Parameter có mặt với empty string.
- Parameter hoàn toàn không có.
- Parameter có literal string null.

Spring binding có thể map chúng khác nhau tùy kiểu tham số, default value và converter. Contract nên định nghĩa đúng trường hợp consumer sử dụng.

### 5.2. Duplicate query parameters

Ví dụ:

```http
GET /api/products?tag=java&tag=spring
```

Một client có thể serialize thành:

```http
GET /api/products?tag=java,spring
```

Hai dạng có semantics khác nhau. Spring có thể bind query lặp vào List tùy khai báo; chuỗi comma-separated cần converter/configuration khác. Nếu API hỗ trợ nhiều giá trị, hãy thống nhất cách biểu diễn và viết Pact/SCC example đúng dạng.

### 5.3. Query parameter order và matching

Đừng tự viết assertion so sánh raw query string theo thứ tự nếu API không yêu cầu thứ tự. Nhưng cũng không nên xóa query matcher chỉ để bỏ qua lỗi. Dùng matching rules có chủ đích:

- Exact value cho filter có semantics quan trọng.
- Type/regex matcher cho giá trị động có định dạng rõ.
- Explicit array/list expectation cho parameter lặp.
- Optional parameter chỉ khi API thật sự cho phép vắng mặt.

### 5.4. Default values và serialization

Spring controller có thể khai báo:

```java
@GetMapping("/products")
List<ProductDto> search(
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(defaultValue = "20") int size,
    @RequestParam(required = false) String category
) {
    // ...
}
```

Nếu consumer không gửi page, provider vẫn dùng 0. Nhưng contract interaction có thể yêu cầu page=0 cụ thể. Hai request có cùng kết quả ở implementation hiện tại nhưng không cùng request contract. Cần quyết định contract bảo vệ behavior nào: client phải gửi explicit parameter hay provider phải hỗ trợ omission/default.

## 6. URL encoding và dấu phân cách

Query parameter values cần được encode theo quy tắc URL. Ví dụ search term C++ & Java nếu ghép thủ công có thể bị phân tách tại dấu & hoặc dấu + được diễn giải thành space trong form-style decoding.

Dùng URI builder thay vì nối chuỗi:

```java
URI uri = UriComponentsBuilder
    .fromUriString(baseUrl)
    .path("/api/products")
    .queryParam("search", "C++ & Java")
    .queryParam("locale", "vi")
    .build()
    .encode()
    .toUri();
```

Cách encode cụ thể còn phụ thuộc client/framework và nơi URI được build. Tránh encode hai lần: nếu input đã là %2F mà builder lại encode %, kết quả có thể thành %252F.

Khi debug, log cả URI logic trước serialization và raw request target thực sự được gửi trên wire. Không log query chứa token, email hoặc dữ liệu nhạy cảm ở dạng rõ.

## 7. Headers: tên, giá trị và sự khác nhau giữa request layers

HTTP header names không phân biệt chữ hoa/chữ thường theo HTTP semantics. Vì vậy Accept và accept thường là cùng một header name. Nhưng header **values** có thể có quy tắc matching riêng và không nên giả định chúng cũng không phân biệt chữ hoa/chữ thường.

| Header | Vai trò | Mismatch phổ biến |
|---|---|---|
| Accept | Định dạng response consumer chấp nhận | application/json khác application/xml |
| Content-Type | Định dạng request body | Thiếu header hoặc media type khác |
| Authorization | Credentials | Token không được thêm trong test |
| X-Tenant-Id | Tenant context | Header bị interceptor bỏ qua |
| Accept-Language | Locale | vi khác vi-VN |
| API-Version | Version routing | Header version không đúng |
| Idempotency-Key | Chống xử lý lặp | Test không tạo key hoặc key thay đổi |

### 7.1. Content-Type và charset

application/json và application/json; charset=UTF-8 có thể được framework xử lý tương thích trong nhiều trường hợp, nhưng matcher có thể được cấu hình cụ thể. Hãy xác định contract cần kiểm tra media type hay toàn bộ header value.

Không khóa charset nếu consumer không phụ thuộc nó; ngược lại, nếu provider yêu cầu media type version hoặc content encoding cụ thể, contract cần thể hiện.

### 7.2. Accept và content negotiation

Client có thể gửi:

```http
Accept: application/json
```

hoặc:

```http
Accept: application/json, application/problem+json
```

Provider dùng content negotiation có thể trả JSON thường hoặc Problem Details tùy request. Nếu contract chỉ mô tả application/json, test cần gửi đúng header tương ứng. Nếu client chấp nhận nhiều media types, hãy định nghĩa expectation đủ chính xác để không tạo false positive.

### 7.3. Header động: Authorization, trace ID, date

Một số header thay đổi theo từng request: bearer token, trace/correlation ID, request timestamp, nonce/signature và session cookie.

Không nên khóa token thật hoặc timestamp cụ thể trong Pact. Có thể dùng regex/type matcher cho format hoặc cấu hình mock auth phù hợp. Tuy nhiên, nếu provider behavior phụ thuộc tenant/role/scope, test phải đảm bảo header auth thể hiện đúng quyền cần xác minh.

### 7.4. Header bị thêm/bỏ bởi interceptor

Trong Spring, request interceptor có thể thêm header sau khi client method được gọi:

```java
@Bean
ClientHttpRequestInterceptor tenantHeader(String tenantId) {
    return (request, body, execution) -> {
        request.getHeaders().set("X-Tenant-Id", tenantId);
        return execution.execute(request, body);
    };
}
```

Nếu Pact test tạo client khác với bean production, interceptor có thể không được cài. Ngược lại, test context có thể thêm header mặc định mà production không có. Hãy test đúng cấu hình client bean mà ứng dụng sử dụng.

## 8. Authorization và cookie

Request mismatch có thể do header Authorization thiếu hoặc khác format:

```http
Authorization: Bearer test-token
```

Trong Pact consumer test, không ghi token thật vào Pact file. Dùng token test giả hoặc matcher cho prefix/format phù hợp, đồng thời kiểm tra auth behavior bằng tests riêng. Provider verification có thể dùng token fixture hoặc auth test profile, nhưng không được vô tình tắt toàn bộ security filter nếu authorization là một phần của contract.

Cookie cũng cần kiểm tra đúng dạng:

```http
Cookie: session=abc123
```

Header Cookie có thể chứa nhiều cookie được serialize theo quy tắc riêng. Đừng nhầm cookie với query parameter hoặc Set-Cookie response header. Nếu consumer dùng session-based flow, có thể cần interaction setup riêng để tạo cookie state.

## 9. Pact JVM: khai báo request rõ ràng

Ví dụ consumer Pact dùng Pact JVM DSL:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact getProduct(PactDslWithProvider builder) {
    return builder
        .given("product sku-42 exists")
        .uponReceiving("a request for product sku-42 in Vietnamese")
            .method("GET")
            .path("/api/products/sku-42")
            .query("locale=vi")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("sku", "sku-42")
                .stringValue("name", "Keyboard"))
        .toPact();
}
```

Đây là ví dụ rút gọn; imports, annotation và test extension phụ thuộc Pact JVM version. Contract ghi rõ method, path, query và header. Consumer test phải gọi client thật của ứng dụng trỏ vào mock server, không tự tạo request tương đương trong một đoạn code khác rồi coi như đã kiểm tra client.

### 9.1. Query parameter có nhiều giá trị

Nếu API mong đợi nhiều tag lặp, khai báo expectation phù hợp với phiên bản Pact DSL đang dùng, ví dụ cấu trúc query dạng list/value collection. Tránh ép thành một chuỗi comma-separated nếu server thực tế nhận hai parameter riêng.

Đối với parameter có thứ tự nghiệp vụ, cần xác định API xem thứ tự là có nghĩa hay không. Query parameter order trong URL và order của các values trong một parameter list là hai vấn đề khác nhau.

### 9.2. Matching rules cho path động

Với path variable, có thể dùng exact example hoặc matcher path theo khả năng Pact JVM version. Ví dụ interaction cụ thể dùng path /api/products/sku-42; nếu consumer gọi nhiều SKU, matcher cần mô tả định dạng SKU hợp lệ và provider state phải tạo resource tương ứng. Không thay path exact bằng regex rộng đến mức chấp nhận endpoint sai.

### 9.3. Đọc unexpected request từ Pact mock server

Khi consumer test fail, hãy tìm expected interaction description, expected method/path/query/header, actual request, những interactions chưa được matched và request nào không có interaction tương ứng.

Nếu client retry tự động, một interaction có thể bị gọi nhiều lần. Khi đó mismatch có thể xuất hiện ở request retry thứ hai chứ không phải request đầu. Log cần giữ request sequence hoặc correlation ID để xác định.

## 10. Spring Cloud Contract: khai báo request trong DSL

Một contract Groovy đơn giản:

```groovy
Contract.make {
    description "search products by category and locale"

    request {
        method GET()
        urlPath("/api/products") {
            queryParameters {
                parameter("category", "books")
                parameter("locale", "vi")
            }
        }
        headers {
            accept(applicationJson())
            header("X-Tenant-Id", "tenant-10")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            items: [
                [sku: "book-42", name: "Testing"]
            ]
        )
    }
}
```

Cú pháp DSL cụ thể cần đối chiếu Spring Cloud Contract version đang dùng. Contract nêu rõ query và headers cần có. Plugin sinh provider test để gửi request tương ứng tới Spring application.

### 10.1. Query parameter matcher

Với giá trị động, SCC hỗ trợ matcher theo DSL version. Chỉ dùng regex/type matcher khi consumer chấp nhận toàn bộ miền giá trị đó. Nếu locale chỉ hỗ trợ vi và en, matcher string bất kỳ là quá rộng; có thể dùng enum validation/test cases riêng.

### 10.2. Header matcher

Header X-Tenant-Id có thể là phần của tenant isolation. Nếu provider cần tenant header để chọn dữ liệu, bỏ header khỏi contract có thể làm generated test chạy trong default tenant và không kiểm tra behavior thực. Ngược lại, không khóa trace ID ngẫu nhiên bằng equality nếu giá trị đó không ảnh hưởng consumer behavior.

## 11. Spring client và server: những điểm cấu hình hay gây lệch

### 11.1. RestClient/WebClient base URL

Một client có thể cấu hình base URL chứa prefix:

```java
WebClient client = WebClient.builder()
    .baseUrl("https://catalog.example.test/api")
    .build();
```

Nếu method lại gọi uri("/api/products"), path có thể thành /api/api/products tùy cách URI được resolve. Dùng một quy ước thống nhất: base URL chứa host/context prefix hoặc request path chứa prefix, không vô tình lặp cả hai.

### 11.2. Feign path composition

Feign có thể ghép url, class-level path và method-level path. Kiểm tra cả ba lớp. Một slash đầu hoặc cuối ở annotation có thể được normalize khác nhau tùy client version. Log URL cuối cùng trước khi gửi request.

### 11.3. Spring MVC path mapping

Provider mapping có thể kết hợp class và method:

```java
@RestController
@RequestMapping("/api/v1")
class ProductController {

    @GetMapping("/products/{sku}")
    ProductDto get(@PathVariable String sku,
                   @RequestParam String locale) {
        // ...
    }
}
```

Request đúng là /api/v1/products/{sku}?locale=... trong boundary của application, trừ khi context path/proxy thêm hoặc loại bỏ prefix. Nếu Pact verifier target bỏ context path, test có thể nhận 404 dù production gateway route đúng; nếu target thêm prefix hai lần, kết quả cũng sai.

### 11.4. Security filters và CORS

Provider verification chạy qua MockMvc hoặc server thật có thể kích hoạt security filters khác nhau. Thiếu CSRF token có thể tạo 403 cho POST/PUT/PATCH; thiếu auth header có thể tạo 401; CORS preflight OPTIONS có thể xuất hiện trong browser nhưng không có trong server-to-server client.

Không tắt security filters để làm Pact test xanh nếu consumer thực sự phải gửi auth/CSRF header. Hãy cấu hình provider state và request contract theo behavior API công bố.

## 12. Tái hiện request mismatch bằng curl

Khi đã có request expected và actual, tái hiện từng request với cùng provider environment.

Ví dụ expected:

```bash
curl -i -X GET 'http://localhost:8080/api/products/sku-42?locale=vi' -H 'Accept: application/json' -H 'X-Tenant-Id: tenant-10'
```

Ví dụ actual đang được client gửi:

```bash
curl -i -X GET 'http://localhost:8080/api/products/sku-42?locale=vi-VN' -H 'Accept: application/json'
```

Hai lệnh giúp nhìn rõ khác biệt query và tenant header. Nhưng curl chỉ là công cụ tái hiện thủ công; consumer Pact test vẫn phải chạy qua client bean thật để xác minh interceptor, URI builder và serialization.

Không copy token production vào command history hoặc CI log. Dùng credentials giả/sandbox và redact sensitive headers.

## 13. Đọc log và mismatch report hiệu quả

Một report hữu ích thường có interaction description, expected request, actual request (consumer mock server) hoặc provider response (provider verification), matching rule áp dụng, path/query/header cụ thể bị mismatch, provider state và provider build version.

| Report | Diễn giải | Việc cần làm đầu tiên |
|---|---|---|
| Expected GET, received POST | Method mismatch | Kiểm tra client annotation/method builder |
| Expected /api/items, received /items | Path prefix mismatch | Kiểm tra base URL/context path/proxy |
| Expected query locale=vi, received locale=vi-VN | Query value mismatch | Kiểm tra default/locale mapping |
| Expected repeated tag, received comma-separated string | Collection serialization mismatch | Thống nhất query representation |
| Expected Accept, header missing | Client/interceptor setup | Kiểm tra bean/test context |
| Expected tenant header, received different tenant | Tenant routing/context mismatch | Kiểm tra tenant resolver |
| Provider returns 404 for replayed request | Provider route/state/target mismatch | Kiểm tra mapping, context path, provider state |
| Provider returns 401/403 | Authentication/authorization/CSRF | Kiểm tra security setup và contract headers |

### 13.1. Phân biệt unexpected request với missing interaction

- **Unexpected request:** consumer gửi request không khớp interaction nào.
- **Missing interaction:** contract có interaction nhưng consumer không gửi request đó trong test.
- **Unused interaction:** mock server có interaction chưa được gọi khi test kết thúc.
- **Provider response mismatch:** provider nhận request replay nhưng response không đáp ứng contract.

Bốn tình huống có thể cần cách sửa khác nhau. Nếu test không gọi client method vì business branch không chạy, việc nới path matcher không giải quyết được missing interaction.

## 14. Checklist so sánh request theo từng thành phần

| Thành phần | Câu hỏi kiểm tra | Bẫy thường gặp |
|---|---|---|
| Method | GET/POST/PUT/PATCH/DELETE có giống không? | Wrapper/client annotation sai |
| Scheme/host | Request đi đúng mock/provider target? | HTTP/HTTPS, port, redirect |
| Base path | Có prefix context/gateway đúng không? | Prefix lặp hoặc bị thiếu |
| Path | Segment, variable và trailing slash có giống? | Slash cuối, encode/decode |
| Query name | Tên có đúng theo API binding? | pageSize và page-size |
| Query value | Empty/default/locale có đúng? | vi và vi-VN |
| Query multiplicity | Duplicate values có đúng dạng? | tag=a&tag=b và tag=a,b |
| Encoding | Space, plus, ampersand, Unicode có encode đúng? | Encode hai lần |
| Header name | Header có mặt? | Interceptor không chạy |
| Header value | Value/format có đúng? | Accept list, bearer prefix, tenant |
| Content-Type | Body media type có đúng? | JSON vs form/multipart |
| Body | Serialization và field có đúng? | Jackson naming/date/number format |
| Redirect | Client có follow redirect và đổi method? | 301/302/307/308 |
| Retry | Có gửi nhiều request ngoài dự kiến? | Retry interceptor |
| Security | Auth/CSRF/filter có chặn request? | 401/403 thay vì response contract |
| Provider state | Dữ liệu/tenant/auth context đã chuẩn bị? | 404 hoặc empty response |

## 15. Tránh sửa contract để che lỗi client

Một phản xạ không tốt là thấy consumer gửi locale=vi-VN trong khi Pact mong locale=vi, rồi đổi Pact sang matcher string bất kỳ. Điều đó làm test xanh nhưng có thể bỏ qua một API constraint thật.

Trước khi sửa contract, hỏi:

- API có thực sự chấp nhận giá trị actual không?
- Consumer có đang gửi sai theo API convention?
- Provider có hỗ trợ cả hai dạng không?
- Giá trị khác nhau có làm đổi business behavior không?
- Đây là contract expectation quá chặt hay client bug?
- Có cần migration/versioning nếu consumer và provider đã phát hành?

Nếu provider hỗ trợ vi và vi-VN với semantics tương đương, có thể mở rộng contract bằng matcher/interaction bổ sung. Nếu provider chỉ hỗ trợ vi, sửa consumer locale mapping.

Tương tự, không nới path regex từ /orders/[0-9]+ thành /.* chỉ để chấp nhận một path sai. Matcher phải mô tả miền request được API cho phép.

## 16. Thiết kế interactions rõ để giảm mismatch giả

Một interaction nên tập trung vào một request scenario có ý nghĩa: một method/path, query parameters cần thiết, headers ảnh hưởng behavior, body nếu có, provider state rõ ràng và response expectation.

| Scenario | Request khác biệt | Kỳ vọng |
|---|---|---|
| Lấy product mặc định | Không có locale | Dùng default locale được công bố |
| Lấy product tiếng Việt | locale=vi | Response localized |
| Lấy product tiếng Anh | locale=en | Response localized |
| Tenant A | X-Tenant-Id: tenant-a | Dữ liệu tenant A |
| Tenant B | X-Tenant-Id: tenant-b | Dữ liệu tenant B |

Không cần tạo interaction cho mọi tổ hợp query/header. Chọn các giá trị consumer thực sự dùng và boundary quan trọng.

## 17. Debug theo từng tầng Java/Spring

Khi request không khớp, lần theo request từ caller đến wire:

```text
Business service
  -> API client interface
  -> URI builder / request factory
  -> client interceptor / filter
  -> HTTP client serialization
  -> mock server or provider target
  -> reverse proxy / gateway
  -> Spring filter chain
  -> controller mapping
```

Kiểm tra từng điểm:

1. Business service gọi đúng client method không?
2. Client annotation/builders có method/path đúng không?
3. Base URL và path prefix có bị lặp?
4. Query builder có encode và serialize list đúng?
5. Interceptor có thêm/đổi headers?
6. HTTP client có redirect/retry không?
7. Mock server có nhận đúng request target?
8. Nếu provider test, proxy/context path/security có thay đổi routing?
9. Provider state có tạo đúng tenant/resource?
10. Response mismatch là do request route hay business response?

### 17.1. Dùng logging có chọn lọc

Trong Spring WebClient, có thể thêm filter/logging ở test profile để ghi method, URI và các header không nhạy cảm. Với RestClient/RestTemplate, dùng interceptor. Không log toàn bộ Authorization, Cookie, API key hoặc body có PII.

Nếu cần log raw wire request, sử dụng HTTP client logging ở môi trường test và redact trước khi lưu artifact. Log URI đã encode giúp phát hiện khác biệt mà object-level logging không thể hiện.

## 18. Ví dụ hoàn chỉnh: tìm và sửa query/header mismatch

Tình huống: Pact interaction mong đợi:

```http
GET /api/products?category=books&locale=vi
Accept: application/json
X-Tenant-Id: tenant-10
```

Consumer client:

```java
interface ProductClient {

    @GetExchange("/api/products")
    List<ProductDto> search(
        @RequestParam String category,
        @RequestParam(defaultValue = "vi-VN") String locale
    );
}
```

Client đang dùng default locale vi-VN và chưa có tenant interceptor trong test context. Mock server ghi nhận:

```http
GET /api/products?category=books&locale=vi-VN
Accept: application/json
```

Có hai mismatch độc lập: locale expected vi nhưng actual vi-VN; header X-Tenant-Id bị thiếu.

Sửa client/configuration theo API contract, ví dụ:

```java
interface ProductClient {

    @GetExchange("/api/products")
    List<ProductDto> search(
        @RequestParam String category,
        @RequestParam String locale
    );
}
```

Test context cần inject tenant interceptor/tenant context đúng cách. Không hardcode tenant header trong test nếu production client lấy tenant từ request context; thay vào đó tạo context fixture để xác minh cùng cơ chế được dùng.

Sau sửa, test phải gọi ProductClient thực, gửi request tới Pact mock server và xác nhận interaction được matched. Nếu chỉ dùng curl với request đã sửa, chưa chứng minh consumer code đã được sửa.

## 19. Khi provider verification báo 404 hoặc 405

| Status | Ý nghĩa thường gặp | Điều tra |
|---|---|---|
| 404 | Không tìm thấy route/resource hoặc provider state không tạo dữ liệu | Context path, controller mapping, path variable, state handler |
| 405 | Path tồn tại nhưng method không được hỗ trợ | GET/POST/PUT/PATCH mapping |
| 400 | Request thiếu/không hợp lệ theo binding/validation | Query/header/body format |
| 401 | Chưa xác thực | Authorization/token setup |
| 403 | Đã nhận diện nhưng không được phép hoặc CSRF | Role/tenant/CSRF filter |
| 415 | Content-Type không được hỗ trợ | Request Content-Type |
| 406 | Không có response representation phù hợp Accept | Content negotiation |
| 301/302/307/308 | Redirect | Base URL, scheme, proxy, redirect policy |

Status code chỉ là manh mối, không phải kết luận cuối cùng. Ví dụ 404 có thể do provider state không tạo row, dù path mapping đúng; 403 có thể do CSRF chứ không phải role authorization. Đọc response body/log server và request target thực tế trước khi sửa.

## 20. Bài tập: phân loại request mismatch

### Tình huống A — method khác

Contract mong GET, client gửi POST.

**Kết luận:** kiểm tra annotation/client method và wrapper. Chỉ đổi contract nếu API thực sự được thiết kế là POST.

### Tình huống B — path có slash cuối

Contract là /orders/ord-100, actual là /orders/ord-100/.

**Kết luận:** xác định canonical path và routing behavior của framework/proxy. Sửa client hoặc hỗ trợ cả hai có chủ đích; không nới matcher tùy tiện.

### Tình huống C — query parameter lặp

Contract yêu cầu tag=java&tag=spring, client gửi tag=java,spring.

**Kết luận:** hai cách serialize có semantics khác nhau. Thống nhất collection binding và sửa URI builder/client.

### Tình huống D — query bị bỏ khi empty

Contract yêu cầu search=, client không gửi parameter.

**Kết luận:** xác định API phân biệt empty với missing không. Điều chỉnh client hoặc contract theo behavior được công bố.

### Tình huống E — header tenant bị thiếu

Provider trả dữ liệu tenant mặc định, contract yêu cầu tenant cụ thể.

**Kết luận:** kiểm tra interceptor, tenant context và test configuration. Không bỏ header khỏi contract nếu tenant routing là behavior consumer cần.

### Tình huống F — header Accept khác

Contract yêu cầu application/json, client gửi application/json, application/problem+json.

**Kết luận:** kiểm tra content negotiation và matcher. Nếu provider hỗ trợ cả hai, contract có thể mô tả miền chấp nhận; nếu không, sửa Accept header.

### Tình huống G — provider trả 404 trong verification

Pact verifier replay request đúng method/path nhưng provider không tìm thấy resource.

**Kết luận:** kiểm tra provider state fixture, database isolation và target context path. Đây có thể là state mismatch chứ không phải consumer request mismatch.

## 21. Checklist trước khi kết luận request mismatch

- [ ] Xác định rõ đang chạy consumer Pact test, provider verification hay SCC generated test.
- [ ] Ghi lại interaction description và provider/consumer version.
- [ ] Lấy expected request và actual request từ cùng một lần chạy.
- [ ] Method khớp chính xác.
- [ ] Base URL, scheme, port và context path đúng.
- [ ] Path segments, path variables và trailing slash đúng.
- [ ] URL encoding không thiếu hoặc encode hai lần.
- [ ] Query names, values, missing/empty và duplicate values đúng.
- [ ] Query collection representation thống nhất giữa client và provider.
- [ ] Header names/values cần thiết có mặt và đúng semantics.
- [ ] Content-Type và Accept phù hợp content negotiation.
- [ ] Authorization/cookie dùng fixture an toàn, không chứa secret thật.
- [ ] Interceptors/filters trong test context giống cơ chế ứng dụng cần kiểm tra.
- [ ] Redirect/retry/proxy không biến đổi request ngoài dự kiến.
- [ ] Provider state tạo đúng resource/tenant trước verification.
- [ ] 404/405/401/403/415/406 được điều tra theo nguyên nhân, không suy đoán chỉ từ status.
- [ ] Matcher đủ chặt để bảo vệ API nhưng không khóa dữ liệu động không cần thiết.
- [ ] Không nới contract chỉ để che consumer bug.
- [ ] Tái hiện qua client bean thật, không chỉ bằng curl.
- [ ] Chạy lại interaction liên quan và suite để xác nhận không có request unexpected/missing.

## Kết luận

Request mismatch trong contract testing thường xuất phát từ khác biệt giữa request được mô tả và request được gửi: method, path, query hoặc headers. Cần phân biệt consumer test với Pact mock server (consumer gửi request) và provider verification (verifier replay request vào provider), vì cùng một lỗi bề ngoài có thể nằm ở hai phía khác nhau.

Với Java/Spring, hãy lần theo request từ client annotation và URI builder qua interceptor, HTTP client, proxy và controller mapping. So sánh từng thành phần, chú ý context path, trailing slash, URL encoding, query duplicate/empty values, Accept/Content-Type, tenant/auth headers và security filters. Sau khi xác định nguyên nhân, sửa đúng client, provider mapping hoặc contract theo API semantics đã thống nhất; giữ test chạy qua client thật và provider state có thể tái lập. Cách làm này biến mismatch report thành bằng chứng cụ thể để sửa lỗi thay vì nới matcher và vô tình che giấu integration bug.

