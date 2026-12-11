# Base URL, URI variable, header mặc định và cấu hình theo hệ thống đích

## 1. Từ lời gọi HTTP đơn lẻ đến một client có cấu hình nhất quán

Trong chương **Spring RestClient** thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, thiết kế một HTTP client tin cậy không chỉ là gọi đúng `GET` hay `POST`. Khi ứng dụng tích hợp nhiều hệ thống bên ngoài, mỗi hệ thống thường có host, phiên bản API, cơ chế xác thực, header bắt buộc, timeout, giới hạn kết nối và hợp đồng lỗi khác nhau.

Giả sử ứng dụng quản lý đơn hàng cần gọi ba hệ thống:

| Hệ thống đích | Base URL minh họa | Quy ước | Yêu cầu khác biệt |
| --- | --- | --- | --- |
| Catalog | `https://catalog.partner.example` | `/v1/items/{sku}` | Trả JSON; có header định danh ứng dụng |
| Billing | `https://billing.partner.example` | `/api/invoices/{id}` | Bearer token riêng; timeout nghiêm ngặt |
| Shipping | `https://ship.partner.example` | `/v2/labels` | Cần idempotency key, xử lý `202 Accepted` |

Nếu rải host và header ở hàng chục method:

~~~java
// Không nên phân tán cấu hình endpoint trong từng method:
restClient.get()
        .uri("https://catalog.partner.example/v1/items/" + sku)
        .header("X-Client", "integration-app")
        .retrieve()
        .body(String.class);
~~~

sẽ xuất hiện nhiều vấn đề: nối URI sai với dữ liệu chứa `/` hoặc `?`; quên header; copy nhầm token của Billing sang Catalog; đổi môi trường staging/production khó khăn; không biết instance HTTP nào đang dùng proxy, TLS hay timeout nào.

Giải pháp là coi **mỗi hệ thống đích là một đơn vị cấu hình**, dùng `RestClient.Builder` để tập trung các giá trị ổn định, sau đó truyền dữ liệu thay đổi theo từng lời gọi thông qua URI variables, query parameters và request-specific headers.

### Phạm vi API

Ví dụ dùng Java 17+ và **Spring Framework 6.1+** (`RestClient` được giới thiệu trong Spring 6.1); mã cấu hình transport bằng Java 21 sẽ được ghi rõ riêng. Các ứng dụng Spring Boot thường nhận một `RestClient.Builder` đã được auto-configure, nhưng vẫn cần kiểm tra phiên bản Spring/Boot và request factory thực tế. Nội dung dưới đây dùng API phổ biến trong Spring 6.1/6.2; không giả định mọi tính năng mới ở Spring 7 đều tồn tại trên phiên bản cũ.

## 2. Tổng quan RestClient và luồng tạo request

`RestClient` là HTTP client đồng bộ, có API fluent. Nó cho phép khai báo method, URI, headers, body và cách lấy response, đồng thời chọn `ClientHttpRequestFactory` ở dưới để thực hiện network I/O.

~~~mermaid
flowchart TD
    A["Cấu hình theo hệ thống đích"] --> B["RestClient.Builder"]
    B --> C["baseUrl / uriBuilderFactory"]
    B --> D["defaultHeader / interceptor"]
    B --> E["ClientHttpRequestFactory, timeout, proxy, TLS"]
    C --> F["RestClient đã build"]
    D --> F
    E --> F
    F --> G["Request: method, URI variables, query, per-call headers"]
    G --> H["URI expansion và encoding"]
    H --> I["HTTP transport: DNS, TCP, TLS, connection"]
    I --> J["Response: status, headers, body"]
    J --> K["Ánh xạ lỗi và kết quả nghiệp vụ"]
~~~

Cách tạo đơn giản:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient catalogClient = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

String json = catalogClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .body(String.class);
~~~

Ở đây:

1. `baseUrl(...)` xác định origin mặc định của các URI tương đối.
2. `defaultHeader(...)` đặt metadata ổn định cho request khi header tương ứng chưa được caller đặt.
3. `uri("/v1/items/{sku}", "SKU-17")` mở rộng URI template thay vì nối chuỗi tự do.
4. `retrieve()` kích hoạt cơ chế xử lý status/body của RestClient.
5. `body(String.class)` lấy response body thành chuỗi; production cần giới hạn dữ liệu và giải mã theo hợp đồng.

`RestClient` sau khi build có thể được dùng bởi nhiều thread. **Builder là đối tượng dùng để cấu hình**, không nên chia sẻ và sửa đồng thời trong những request đang chạy. Tạo client lúc khởi động, dùng lại cho nhiều lời gọi và để component sở hữu transport quản lý vòng đời kết nối.

## 3. Base URL: origin mặc định, không phải hàng rào bảo mật

### 3.1. Cách hoạt động cơ bản

`baseUrl("https://catalog.partner.example")` cho phép request dùng URI tương đối:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .build();

client.get()
        .uri("/v1/items/{sku}", "ABC-12")
        .retrieve()
        .toBodilessEntity();
~~~

Endpoint mà RestClient xây từ template trong ví dụ là `https://catalog.partner.example/v1/items/ABC-12`. Base URL giúp tránh copy host vào từng lời gọi và thay đổi môi trường tập trung.

Nhưng một request có thể cung cấp **URI tuyệt đối**:

~~~java
client.get()
        .uri("https://other.example.com/v1/health")
        .retrieve()
        .toBodilessEntity();
~~~

Trong trường hợp trên, `other.example.com` **không bị thay bằng base URL**. Theo API Spring, base URL được bỏ qua khi URI của request đã tuyệt đối. Do đó **baseUrl không phải allowlist đích gọi và không tự ngăn SSRF**. Nếu URL có thể đến từ người dùng, phải kiểm tra scheme, host, port, redirect và địa chỉ mạng đích theo chính sách egress.

### 3.2. Base URL chứa path và dấu slash

Một cách cấu hình dễ kiểm chứng là đặt **origin** ở base URL, còn toàn bộ path API trong method:

~~~java
RestClient orders = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .build();

orders.get()
        .uri("/api/v2/orders/{id}", "ORD-8")
        .retrieve()
        .toBodilessEntity();
~~~

Bạn cũng có thể đặt prefix `/api/v2` ngay trong base URL. Tuy nhiên, cách kết hợp path và slash giữa base URL và request template cần được kiểm thử, đặc biệt khi thay đổi `UriBuilderFactory`. Không suy luận quy tắc ghép URI bằng quy tắc của `java.net.URI.resolve(...)` hoặc bằng nối chuỗi tùy ý; RestClient dùng cơ chế của Spring `UriBuilderFactory`.

| Cách thiết kế | Ưu điểm | Lưu ý |
| --- | --- | --- |
| Base URL chỉ có scheme + authority | Rõ ràng, dễ tránh lỗi dấu `/`; version nằm trong path từng API | Phải cập nhật path khi version API đổi |
| Base URL có prefix `/api/v2` | Tập trung API prefix của một upstream | Kiểm thử path merge và dấu slash trong mọi method |
| Cung cấp URI tuyệt đối mỗi lần gọi | Phù hợp trường hợp URL là một phần của hợp đồng | Bỏ qua base URL, cần giới hạn đích và bảo vệ token |
| Tự ghép chuỗi host/path | Nhanh ở demo nhỏ | Dễ lỗi encoding, path traversal và thay đổi môi trường |

Đối với mã tích hợp có nhiều endpoint, hãy viết **unit test cho URI cuối** và tránh phụ thuộc vào những khác biệt khó thấy khi base path có hoặc không có slash cuối.

### 3.3. Phân biệt baseUrl và uriBuilderFactory

Builder cung cấp hai hướng cấu hình:

- `baseUrl(String)` là cách viết thuận tiện để tạo `DefaultUriBuilderFactory` sử dụng base URL.
- `uriBuilderFactory(UriBuilderFactory)` cung cấp factory tùy biến riêng, ví dụ khi muốn kiểm soát encoding mode hoặc quy tắc xây URI.

**Hai tùy chọn này không cộng dồn theo nghĩa thông thường.** Nếu khai báo `uriBuilderFactory(...)`, factory tùy biến sẽ được sử dụng và cấu hình `baseUrl(...)`/`defaultUriVariables(...)` thông qua shortcut có thể bị bỏ qua. Khi cấu hình factory riêng, phải đưa base URI và default variables vào chính factory nếu muốn giữ các chức năng đó.

Ví dụ:

~~~java
import org.springframework.web.util.DefaultUriBuilderFactory;
import org.springframework.web.client.RestClient;

DefaultUriBuilderFactory uriFactory =
        new DefaultUriBuilderFactory(
                "https://catalog.partner.example");

uriFactory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient client = RestClient.builder()
        .uriBuilderFactory(uriFactory)
        .build();
~~~

Cấu hình encoding ở đây thể hiện ý định **mã hóa giá trị URI template như dữ liệu**; chọn encoding mode phải theo version/hợp đồng và có test cho các ký tự đặc biệt. Không đặt thêm `baseUrl(...)` rồi nghĩ nó sẽ ghi đè địa chỉ trong factory.

## 4. URI variables: dữ liệu trong path không phải cú pháp của URI

### 4.1. Vì sao phải dùng template?

Một SKU thực tế có thể chứa khoảng trắng, `+`, dấu `/` hoặc Unicode. Mẫu dễ sai:

~~~java
// Sai khi sku là dữ liệu chưa encode và có ký tự reserved.
String url = "/v1/items/" + sku;
restClient.get().uri(url).retrieve().body(String.class);
~~~

Ví dụ `sku = "A/B"` có thể bị diễn giải thành hai path segments. `sku = "A?B"` có thể làm thay đổi cách parser hiểu query. Nếu `sku` là một identifier logic, phần dữ liệu của biến phải được mã hóa theo ngữ cảnh của endpoint.

Mẫu đúng hơn là URI template:

~~~java
String sku = "A/B";

String result = catalogClient.get()
        .uri("/v1/items/{sku}", sku)
        .retrieve()
        .body(String.class);
~~~

Spring sẽ mở rộng `{sku}` theo cấu hình URI builder. Với `DefaultUriBuilderFactory` ở chế độ mã hóa phù hợp, slash nằm trong biến dữ liệu được mã hóa thay vì vô tình tạo phân cấp path. **Không percent-encode giá trị trước rồi đưa vào API có thể encode lần nữa**; điều đó gây lỗi double encoding như `%2F` thành `%252F`.

### 4.2. Dùng biến theo thứ tự hoặc theo tên

Các overload phổ biến:

~~~java
// Biến theo vị trí:
restClient.get()
        .uri("/v1/stores/{storeId}/items/{itemId}",
                "HCM-01", "SKU-17")
        .retrieve()
        .body(String.class);
~~~

Với nhiều biến, dùng map theo tên giúp tránh đổi nhầm vị trí:

~~~java
import java.util.Map;

Map<String, Object> vars = Map.of(
        "storeId", "HCM-01",
        "itemId", "SKU-17");

String json = restClient.get()
        .uri("/v1/stores/{storeId}/items/{itemId}", vars)
        .retrieve()
        .body(String.class);
~~~

Cần chú ý tên trong template phải khớp key của map. Nếu API nhận giá trị null hoặc thiếu, đừng dựa vào `Map.of(...)` (không hỗ trợ null) để tự quyết định semantics; adapter nên validate đầu vào và quy định rõ trường hợp không có ID.

### 4.3. defaultUriVariables cho biến ổn định

Nếu hầu hết endpoint sử dụng biến có giá trị cố định, ví dụ một mã vùng của instance client, có thể đặt default variables:

~~~java
import java.util.Map;

RestClient regionalClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultUriVariables(Map.of("region", "vn-south"))
        .build();

String body = regionalClient.get()
        .uri("/v1/regions/{region}/stores/{storeId}",
                Map.of("storeId", "S-01"))
        .retrieve()
        .body(String.class);
~~~

Biến truyền theo request có thể ghi đè giá trị mặc định theo tên. Tuy nhiên, **không đặt tenant/user ID vào default variables của client dùng chung** nếu những giá trị này thay đổi giữa các request; cấu hình cố định của một instance có thể khiến request dùng nhầm tenant.

`defaultUriVariables(...)` cũng là shortcut liên quan đến `DefaultUriBuilderFactory`. Khi dùng `uriBuilderFactory(...)` tùy biến, phải cấu hình default variables ở factory tương ứng nếu cần.

## 5. Query parameters: tách dữ liệu khỏi dấu ?, & và =

Một API tìm kiếm cần gọi:

~~~text
GET /v1/items?keyword=java%2Bhttp&state=ACTIVE&page=2
~~~

Trong đó `keyword` có dữ liệu `java+http`. Nếu ghép query thủ công, dấu cộng hoặc `&` có thể bị server diễn giải khác mong muốn. Thay vì:

~~~java
String uri = "/v1/items?keyword=" + userKeyword
        + "&state=" + state;
~~~

hãy dùng URI builder:

~~~java
import java.util.Map;

String keyword = "java+http";

String body = catalogClient.get()
        .uri(builder -> builder
                .path("/v1/items")
                .queryParam("keyword", "{keyword}")
                .queryParam("state", "{state}")
                .queryParam("page", "{page}")
                .build(Map.of(
                        "keyword", keyword,
                        "state", "ACTIVE",
                        "page", 2)))
        .retrieve()
        .body(String.class);
~~~

Biến query được mở rộng theo quy tắc của URI builder; giá trị dữ liệu không được xem là dấu phân cách do người viết code tự chèn vào. Với các ký tự reserved (`+`, `&`, `=`, `/`, `%`), hãy test URI thực tế trên phiên bản Spring đang dùng và bảo đảm phía đối tác giải mã thống nhất.

### 5.1. Nhiều giá trị và các trường hợp rỗng

Một endpoint có thể mong `tag=java&tag=spring`:

~~~java
restClient.get()
        .uri(builder -> builder
                .path("/v1/items")
                .queryParam("tag", "java", "spring")
                .build())
        .retrieve()
        .toBodilessEntity();
~~~

Hợp đồng API quyết định cách biểu diễn array. Không giả định `tag=java,spring`, `tag[]=java&tag[]=spring` và nhiều `tag` là tương đương.

Khi một filter có thể null, phải quyết định có **bỏ hẳn query parameter**, **gửi giá trị rỗng** hay **gửi từ khóa đặc biệt**. Ba lựa chọn có thể mang ý nghĩa khác nhau. Đừng tự gắn `"null"` vào URL.

### 5.2. URI đã tạo sẵn có được encode lại không?

Các overload `uri(String, ...)` cho Spring cơ hội parse và encode qua URI builder; overload `uri(URI)` nhận một đối tượng URI đã được xây sẵn và không áp cùng chuỗi bước encode template. Khi sử dụng `uri(URI.create(...))` từ đầu vào thô, caller phải bảo đảm giá trị đó đã hợp lệ, encode đúng và không dẫn đến host ngoài allowlist.

Tương tự, khi callback `uri(builder -> ...)` trả một `URI`, hãy dùng phương thức builder để xây dựng và mở rộng biến; đừng trộn builder với nối chuỗi đã percent-encode để tránh double encoding.

## 6. Header mặc định và header theo request: phân ranh giới rõ

### 6.1. defaultHeader chỉ có tác dụng khi request chưa đặt header đó

Ví dụ:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .defaultHeader("X-Client-Name", "integration-app")
        .build();
~~~

Nếu request không đặt `Accept`, RestClient sẽ dùng giá trị mặc định ở trên. Nếu request cần XML và chủ động đặt `Accept: application/xml`, header ở request có thể thay thế giá trị mặc định cho tên header đó.

~~~java
String xml = client.get()
        .uri("/v1/export")
        .accept(MediaType.APPLICATION_XML)
        .retrieve()
        .body(String.class);
~~~

Điểm cần nhớ: `defaultHeader(...)` là **fallback**, không phải lệnh áp đặt giá trị không thể ghi đè. Nó giúp các request thông thường nhất quán mà vẫn cho phép trường hợp đặc biệt.

### 6.2. defaultHeaders cho tập header ở mức builder

Nếu cần thêm, thay thế hoặc loại bỏ các default headers khi xây client:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .defaultHeaders(headers -> {
            headers.set("X-Deployment-Region", "vn-south");
            headers.remove("X-Legacy-Client");
        })
        .build();
~~~

Đây là cấu hình thực hiện khi **build client**. Nó không phải nơi lý tưởng để đọc access token thay đổi theo thời gian, request ID mới hoặc tenant ID của từng lời gọi.

**Không đặt mặc định các header phụ thuộc body** như `Content-Type: application/json` cho mọi request: `GET` thường không có body; một số `POST` có thể cần `application/x-www-form-urlencoded` hoặc `multipart/form-data`. Để tầng request/converter chọn `Content-Type` đúng với body và hợp đồng.

### 6.3. Header phải gắn theo từng call

Những giá trị sau thường thay đổi ở từng request:

- `X-Correlation-ID`, trace ID hoặc mã yêu cầu.
- Idempotency key của một thao tác logic.
- Bearer token có thời hạn, scope/audience hoặc identity khác nhau.
- Tenant ID, user ID hoặc ngữ cảnh phân quyền.
- Header ngôn ngữ nếu ngôn ngữ là lựa chọn của người dùng.

Ví dụ:

~~~java
String result = client.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers -> {
            headers.set("X-Correlation-ID", correlationId);
            headers.set("Idempotency-Key", idempotencyKey);
        })
        .body(orderRequest)
        .retrieve()
        .body(String.class);
~~~

`correlationId`, `idempotencyKey` và `orderRequest` là dữ liệu của một thao tác đã được ứng dụng chuẩn bị. Nếu header có thể xuất phát từ input ngoài, validate độ dài, tập ký tự và semantics; không chép raw chuỗi chứa CR/LF vào header. Khi retry cùng thao tác tạo đơn, sử dụng cùng idempotency key nếu server hỗ trợ và quy định như vậy.

### 6.4. Header là nhiều giá trị, không phải một map đơn giản

`HttpHeaders` hỗ trợ nhiều giá trị cùng tên. Phân biệt:

- `headers.add("X-Feature", "A")`: thêm giá trị vào danh sách.
- `headers.set("X-Feature", "B")`: thay danh sách bằng một giá trị.
- `defaultHeader(...)`: cấu hình giá trị fallback cho tên header.

Nếu vô tình `add` `Authorization` nhiều lần, server/proxy có thể từ chối hoặc xử lý khó đoán. Với token, dùng `setBearerAuth(...)` hoặc `set(HttpHeaders.AUTHORIZATION, ...)` tại vị trí đáng tin cậy.

Không tự đặt `Host`, `Content-Length` và các header framing của kết nối bằng chuỗi cố định; request factory/HTTP transport có trách nhiệm tạo giá trị phù hợp với URI và body.

## 7. Xác thực: không đóng băng token trong RestClient dùng chung

Mẫu rủi ro:

~~~java
// Token sẽ bị cố định khi build client và có thể hết hạn.
RestClient client = RestClient.builder()
        .baseUrl("https://billing.partner.example")
        .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + currentToken)
        .build();
~~~

Nếu token có thời hạn, client vẫn giữ giá trị cũ cho đến khi được build lại. Tệ hơn, nếu một instance client chia sẻ cho nhiều identity, header mặc định có thể làm lộ token của phiên A khi gọi thay phiên B.

### 7.1. Per-request auth khi identity thay đổi

~~~java
String json = billingClient.get()
        .uri("/api/invoices/{id}", invoiceId)
        .headers(h -> h.setBearerAuth(accessTokenForThisRequest))
        .retrieve()
        .body(String.class);
~~~

Đây là cách trực quan khi tầng gọi đã có đúng token cho đích và scope của request. Không in token vào log và không đặt nó trong URI/query.

### 7.2. Interceptor cho service token được làm mới

Với server-to-server integration, khi tất cả request qua một client sử dụng cùng **đích và audience**, có thể dùng `ClientHttpRequestInterceptor` lấy token mới từ provider ở mỗi request:

~~~java
import java.util.function.Supplier;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

Supplier<String> tokenSupplier = () -> tokenProvider.currentAccessToken();

ClientHttpRequestInterceptor authInterceptor =
        (request, body, execution) -> {
            String token = tokenSupplier.get();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        };

RestClient billingClient = RestClient.builder()
        .baseUrl("https://billing.partner.example")
        .requestInterceptor(authInterceptor)
        .defaultHeader(HttpHeaders.ACCEPT, "application/json")
        .build();
~~~

`tokenProvider` là thành phần ứng dụng tự triển khai; ví dụ chỉ mô tả nơi tích hợp. Token provider cần quản lý hết hạn, refresh có đồng bộ hóa, secret storage và lỗi lấy token. Không gọi refresh vô hạn khi đối tác trả `401`.

**Bảo mật redirect:** interceptor có thể chạy khi tạo request, nhưng transport có thể tự follow redirect tùy request factory. Nếu redirect tới host khác hoặc chuyển HTTPS xuống HTTP, chính sách credential forwarding phải được kiểm thử trên transport thực tế. Một client gắn token nên có **allowlist origin và redirect policy hạn chế**; không dùng chung với các URL không đáng tin cậy.

## 8. Cấu hình riêng cho từng hệ thống đích

Không nên có một singleton `RestClient` với base URL thay đổi liên tục theo tham số người dùng. Tốt hơn là một client theo **bộ chính sách tương thích**.

~~~mermaid
flowchart TD
    A["Ứng dụng tích hợp"] --> B["CatalogRestClient"]
    A --> C["BillingRestClient"]
    A --> D["ShippingRestClient"]
    B --> E["Base URL catalog / JSON / token catalog"]
    C --> F["Base URL billing / mTLS hoặc OAuth / timeout khác"]
    D --> G["Base URL shipping / idempotency / response 202"]
    E --> H["Transport/pool có owner rõ"]
    F --> H
    G --> H
~~~

Bộ cấu hình thường gồm:

| Thành phần | Ví dụ theo đích | Vì sao không dùng chung mù quáng |
| --- | --- | --- |
| Base URL | Catalog, Billing, Shipping | Khác hostname, path prefix và môi trường |
| URI variables ổn định | `region=vn-south` | Không trộn tenant thay đổi giữa các request |
| Default headers | Client name, `Accept` | API version và media type có thể khác |
| Auth provider | Token audience, API key, mTLS | Một token không nhất thiết được phép dùng ở hệ thống khác |
| Connect/response timeout | 2s/5s, 3s/15s | Phụ thuộc SLO và xử lý upstream |
| Proxy, DNS, TLS | Proxy doanh nghiệp, trust store, cert | Mỗi đối tác có yêu cầu mạng khác |
| Connection pool | Limit, idle policy, eviction | Hệ thống đích có quota/latency khác nhau |
| Retry/redirect | Tắt redirect, retry có idempotency | Không đánh đồng GET với POST tạo giao dịch |
| Error mapping | Mã lỗi riêng của đối tác | HTTP status chưa đủ để hiểu nghiệp vụ |
| Metrics | `dependency=catalog` | Phục vụ đo SLO và đối soát riêng |

Một cấu hình theo đích giúp tránh “header contamination” và dễ giới hạn sự cố: Billing gặp `429` không có nghĩa Catalog cần cùng chính sách retry.

### 8.1. Đọc base URL từ cấu hình triển khai

Ví dụ cấu trúc cấu hình:

~~~yaml
integration:
  catalog:
    base-url: https://catalog.partner.example
    client-name: integration-app
    connect-timeout: 3s
    request-timeout: 8s
  billing:
    base-url: https://billing.partner.example
    connect-timeout: 2s
    request-timeout: 5s
~~~

Giá trị thực tế có thể do Spring Boot configuration properties hoặc secret/configuration service cung cấp. Base URL nên được validate lúc khởi động: chỉ chấp nhận `https` với host được cho phép trong production, cổng hợp lệ, không chứa user-info và tránh query/fragment vô tình đặt trong base.

**Không ghi access token hoặc password vào YAML công khai**. Dùng secret provider/vault hoặc cơ chế quản lý bí mật phù hợp. Với endpoint thay đổi giữa môi trường, điều chỉnh property theo profile, không sửa URL literal ở mỗi service method.

### 8.2. Ví dụ Java 21: cấu hình transport JDK HttpClient cho một upstream

Đoạn cấu hình sau dùng `JdkClientHttpRequestFactory` (Spring 6.1+) và Java 21 `java.net.http.HttpClient`. Mục đích là làm rõ owner của kết nối, timeout và redirect. RestClient chỉ là API đồng bộ phía trên; transport thực hiện TCP/TLS bên dưới.

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class CatalogHttpConfig {
    @Bean(destroyMethod = "close")
    java.net.http.HttpClient catalogTransport() {
        return java.net.http.HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(
                        java.net.http.HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient catalogRestClient(
            java.net.http.HttpClient catalogTransport) {

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(catalogTransport);

        // JDK-based factory áp timeout xuống JDK HttpRequest.
        // Nó không phải giá trị cho toàn bộ chuỗi retry nghiệp vụ.
        factory.setReadTimeout(Duration.ofSeconds(8));

        return RestClient.builder()
                .baseUrl("https://catalog.partner.example")
                .requestFactory(factory)
                .defaultHeader(HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .defaultHeader("X-Client-Name", "integration-app")
                .build();
    }
}
~~~

Điểm đáng lưu ý:

1. `catalogTransport()` được tạo một lần và Spring container là owner; trên Java 21, `HttpClient` có `close()` khi context kết thúc.
2. `connectTimeout` áp cho việc thiết lập connection mới, không phải mọi thao tác đọc body.
3. `JdkClientHttpRequestFactory.setReadTimeout(Duration)` cấu hình timeout dựa trên cơ chế request của JDK; đừng suy ra nó giống hệt socket read-idle timeout của mọi transport.
4. `Redirect.NEVER` tránh transport tự follow Location ngoài sự kiểm soát. Nếu API cần redirect an toàn, thiết kế allowlist và test policy cụ thể.
5. `RestClient` sử dụng lại request factory/transport giữa các lời gọi; không tạo transport trong mỗi method.
6. Trong ứng dụng có nhiều bean kiểu `java.net.http.HttpClient`, dùng `@Qualifier` để tránh tiêm nhầm transport giữa hai hệ thống đích.

**Phiên bản Spring Boot:** nếu sử dụng `RestClient.Builder` do Boot auto-configure, nó có thể đã chứa request customizers, observations và transport mặc định. Việc tự gọi `RestClient.builder()` tạo builder độc lập, có thể bỏ qua tùy biến Boot; cần chọn mô hình rõ ràng để không mất telemetry hoặc SSL configuration của ứng dụng.

### 8.3. Giữ cấu hình builder độc lập giữa các upstream

Một `RestClient.Builder` là **mutable**. Nếu cùng builder được sửa cho Catalog rồi tiếp tục sửa cho Billing, các thiết lập có thể tích lũy và lẫn giữa client:

~~~java
// Dễ tạo cấu hình chồng chéo nếu quên thay header/interceptor.
RestClient.Builder shared = RestClient.builder();

RestClient catalog = shared
        .baseUrl("https://catalog.partner.example")
        .defaultHeader("X-System", "catalog")
        .build();

RestClient billing = shared
        .baseUrl("https://billing.partner.example")
        .defaultHeader("X-System", "billing")
        .build();
~~~

Tốt hơn, tạo builder riêng cho mỗi hệ thống hoặc clone builder chung đã được cấu hình an toàn khi phiên bản API hỗ trợ:

~~~java
RestClient.Builder common = RestClient.builder()
        .defaultHeader(HttpHeaders.ACCEPT, "application/json");

RestClient catalog = common.clone()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader("X-System", "catalog")
        .build();

RestClient billing = common.clone()
        .baseUrl("https://billing.partner.example")
        .defaultHeader("X-System", "billing")
        .build();
~~~

Ngay cả khi clone, **không chia sẻ token provider, cookie store, proxy auth hoặc interceptor có state** giữa hai upstream nếu không có chủ đích và kiểm chứng. Với Spring Boot, có thể inject prototype/preconfigured builder và dùng cấu hình/clone phù hợp vòng đời bean.

## 9. Một adapter API với URI template và header được phân tầng

Ví dụ một adapter Catalog rõ ràng về **cấu hình** và **dữ liệu từng lời gọi**:

~~~java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient catalogClient) {
        this.client = catalogClient;
    }

    public record Item(String sku, String name) {}

    public Item findItem(
            String sku, String correlationId, String locale) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }

        try {
            return client.get()
                    .uri(builder -> builder
                            .path("/v1/items/{sku}")
                            .queryParam("locale", "{locale}")
                            .build(Map.of(
                                    "sku", sku,
                                    "locale", locale)))
                    .accept(MediaType.APPLICATION_JSON)
                    .headers(headers -> headers.set(
                            "X-Correlation-ID", correlationId))
                    .retrieve()
                    .body(Item.class);

        } catch (RestClientResponseException ex) {
            // Có HTTP status: phân loại 404, 429, 5xx...
            // Không log ex.getResponseBodyAsString() vô điều kiện.
            throw mapHttpError(ex);
        } catch (ResourceAccessException ex) {
            // Thường là lỗi transport/timeout, có thể chưa có status.
            throw mapTransportError(ex);
        }
    }

    private RuntimeException mapHttpError(
            RestClientResponseException ex) {
        return new IllegalStateException(
                "Catalog HTTP status " + ex.getStatusCode().value(), ex);
    }

    private RuntimeException mapTransportError(
            ResourceAccessException ex) {
        return new IllegalStateException(
                "Catalog transport failure", ex);
    }
}
~~~

Đây là ví dụ tối giản về vị trí ánh xạ lỗi, không phải thiết kế exception production hoàn chỉnh. Trong hệ thống thật cần mã lỗi cấu trúc, giới hạn body lỗi ở điểm đọc, phân loại timeout/TLS/DNS, bảo vệ cause/message khi log và xác định kết quả nghiệp vụ. Nếu API trả `404` để biểu thị “không tìm thấy sản phẩm”, adapter có thể chuyển thành `Optional.empty()` theo hợp đồng thay vì xem mọi 404 là lỗi hạ tầng.

### 9.1. Tách ba nhóm cấu hình

| Nhóm | Ví dụ | Đặt ở đâu |
| --- | --- | --- |
| Ổn định theo đích | Base URL, `Accept` chung, client name, transport | `RestClient.Builder`, configuration bean |
| Thay đổi theo request | SKU, filter, correlation ID, idempotency key, ngôn ngữ | `uri(...)`, `headers(...)`, `body(...)` |
| Quyết định theo response | Mapping 404, xử lý 429/503, parse JSON, business status | Adapter/service error handling |

Tách ba nhóm giúp method nghiệp vụ ngắn nhưng vẫn minh bạch: thay đổi host hoặc timeout không làm thay đổi logic parse DTO; sửa cách xây URI không âm thầm thay đổi token; xử lý lỗi không phụ thuộc chuỗi URL đã ghép.

## 10. Các lỗi khi build URI và default header thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Gọi nhầm host dù đã đặt base URL | Request sử dụng URI tuyệt đối | Log scheme/host an toàn ở request factory; test redirect |
| Bị `404` do sai path | Base URL chứa prefix, template có slash bất ngờ | Assert URI cuối với test cụ thể |
| Giá trị `A/B` thành hai path segment | Nối chuỗi raw thay vì biến template hoặc encoding mode chưa phù hợp | Test reserved character trong path variable |
| Giá trị `A+B` thành `A B` ở server | Query encode/decoder không cùng quy ước | So request target và server-side parse |
| URI chứa `%252F` | Double encoding `%2F` | Truyền dữ liệu raw vào template; tránh encode hai lần |
| URL có nhiều `?`/`&` sai cấu trúc | Ghép query bằng chuỗi | Dùng `uriBuilder.queryParam(...)` |
| `Accept` mặc định không xuất hiện như nghĩ | Request đã đặt `Accept` riêng | Kiểm tra semantics fallback của `defaultHeader` |
| `Content-Type` sai trên POST upload | Đặt JSON mặc định cho mọi method | Đặt per-body; để message converter chọn multipart |
| Token đã hết hạn nhưng client tiếp tục dùng | Đóng băng Authorization lúc build | Dùng token supplier/interceptor hoặc per-request |
| Header của Catalog xuất hiện ở Billing | Dùng lại mutable builder hoặc interceptor state | Cô lập cấu hình theo upstream |
| `RestClient` bất ngờ dùng proxy/SSL khác | Request factory được chọn tự động hoặc Boot customizer | Cấu hình/quan sát transport rõ ràng |
| Request mãi không timeout tổng | Chỉ đặt connect timeout | Thiết kế request + caller deadline + retry budget |
| `401` sau redirect | Credential không chuyển theo chính sách hoặc audience khác | Kiểm tra Location, origin và auth flow |
| Request ID khác nhau giữa các attempt cùng thao tác | Sinh ID trong interceptor không có scope rõ | Tách logical operation ID và attempt ID |

Không sửa mọi lỗi URI bằng cách tự thêm `URLEncoder` vào cả URL. `URLEncoder` được thiết kế cho `application/x-www-form-urlencoded` và có thể làm sai dấu cách, dấu phân cách path/query. Dùng URI builder đúng ngữ cảnh và kiểm thử byte/URI thực tế.

## 11. URI, header và bảo mật khi hệ thống đích thay đổi

### 11.1. Base URL không đủ để chống SSRF

Nếu method cho phép người dùng nhập URL và gọi:

~~~java
restClient.get()
        .uri(userSuppliedAbsoluteUrl)
        .retrieve()
        .body(String.class);
~~~

thì base URL có thể bị bỏ qua. Rủi ro gồm truy cập dịch vụ nội bộ, địa chỉ metadata của hạ tầng, đường dẫn quản trị và URL chứa thông tin xác thực.

Các biện pháp cần kết hợp:

1. Hạn chế chỉ gọi endpoint/route đã biết; không nhận URL tuyệt đối không cần thiết.
2. Validate scheme, hostname, port, path và policy redirect theo allowlist.
3. Có chính sách egress/DNS/network để chặn địa chỉ nội bộ hoặc đích không được phép, kể cả khi DNS thay đổi.
4. Không chuyển bearer token hoặc cookie sang host khác ngoài audience đã cho phép.
5. Log route template thay vì raw URL/query chứa dữ liệu người dùng.

Kiểm tra chuỗi hostname trước khi DNS resolve là **chưa đủ** để ngăn các kỹ thuật đổi địa chỉ DNS sau kiểm tra. Với dữ liệu ngoài có thể điều khiển đích, việc hạn chế mạng ở tầng hạ tầng thường cần thiết bên cạnh validation của ứng dụng.

### 11.2. Header nhạy cảm và multi-tenant

`Authorization`, cookie, `X-API-Key` và các header do tenant cung cấp không nên được mặc định dùng cho mọi request trên một client chia sẻ nhiều identity. Nếu một `RestClient` chỉ phục vụ **một machine identity cố định** với cùng audience và scope, interceptor xác thực có thể phù hợp; ngược lại hãy đặt header ở request, phân tách client hoặc dùng auth context đã kiểm soát.

Không dùng `defaultHeader("X-Tenant", currentTenant)` khi `currentTenant` đến từ thread-local hay request đầu tiên mà client được tạo. Client có thể tồn tại lâu, chạy đồng thời và phục vụ tenant khác.

### 11.3. Proxy, TLS và certificate

Base URL HTTPS không tự bảo đảm mọi request đi theo cấu hình trust store/certificate của môi trường mong muốn. `ClientHttpRequestFactory` và transport tương ứng quyết định:

- DNS, proxy và cách định tuyến.
- TLS trust store, hostname verification, mTLS khi có.
- Connect timeout, request/response timeout và connection reuse.
- Chính sách redirect khi nhận `301/302/307/308`.

Không “chữa” lỗi chứng chỉ bằng trust-all SSL context hoặc tắt hostname verification. Phải cài đúng CA hoặc chứng chỉ mTLS được cấp cho đối tác, và test proxy đang tunnel hay terminate TLS.

## 12. Timeout, retry và vòng đời transport cho từng upstream

Một HTTP client tin cậy cần xác định giới hạn thời gian ở nhiều tầng:

| Timeout/deadline | Áp dụng | Liên quan tới cấu hình RestClient |
| --- | --- | --- |
| Connect timeout | Mở kết nối TCP mới | Thiết lập qua transport, ví dụ JDK `HttpClient.Builder.connectTimeout` |
| Request/response timeout | Thời gian thực hiện/nhận phản hồi theo transport | Ví dụ `JdkClientHttpRequestFactory.setReadTimeout`; semantics khác nhau giữa factory |
| Pool lease timeout | Chờ connection khả dụng trong pool | Có thể cấu hình ở Apache HttpClient 5 |
| Caller deadline | Tổng thời gian được phép cho thao tác | Phải bao gồm retries, backoff, parse/đối soát nếu thuộc budget |
| Retry policy | Số attempt và khoảng chờ | Không tự xuất hiện chỉ vì có `RestClient` |

Không suy luận rằng mọi `setReadTimeout(Duration)` ở các request factory đều có cùng semantics. Ví dụ JDK factory có liên hệ với `HttpRequest.timeout`, trong khi factory dựa trên Apache HttpClient có chính sách response/socket timeout riêng.

Một `POST /payments` timeout sau khi gửi body có thể đã được server commit. Base URL và header đúng không giải quyết được vấn đề này; client cần idempotency key hoặc API tra cứu trạng thái, và không retry vô điều kiện. Khi `429` có `Retry-After`, xét chính sách của upstream, deadline và việc body có thể phát lại.

**Ownership:** nếu ứng dụng tạo transport JDK/Apache riêng cho từng upstream, cần đóng tài nguyên do nó sở hữu lúc shutdown; không đóng underlying client sau mỗi method. Với Spring Boot, xác định bean nào sở hữu pool và ai có trách nhiệm gọi close/shutdown.

## 13. Kiểm thử RestClient configuration không cần mạng

Spring cung cấp `MockRestServiceServer` để kiểm tra chính xác URI, HTTP method, headers và response trong unit/integration-style tests.

Ví dụ với `spring-test` và JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class CatalogRestClientTest {
    @Test
    void usesBaseUrlTemplateAndDefaultHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.partner.example")
                .defaultHeader("X-Client-Name", "integration-app")
                .defaultHeader(HttpHeaders.ACCEPT, "application/json");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                "https://catalog.partner.example/v1/items/SKU-17"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Client-Name", "integration-app"))
                .andExpect(header(HttpHeaders.ACCEPT, "application/json"))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-17\"}",
                        MediaType.APPLICATION_JSON));

        RestClient client = builder.build();

        String json = client.get()
                .uri("/v1/items/{sku}", "SKU-17")
                .retrieve()
                .body(String.class);

        org.junit.jupiter.api.Assertions.assertTrue(
                json.contains("SKU-17"));
        server.verify();
    }
}
~~~

**Đúng thứ tự:** gắn `MockRestServiceServer.bindTo(builder)` trước khi gọi `builder.build()`, vì mock server thay request factory mà builder sẽ sử dụng. Test này xác minh URI/headers/behavior của RestClient ở mức client API nhưng **không chứng minh DNS, TLS, proxy hay socket timeout** hoạt động như production. Với các vấn đề đó cần test dùng HTTP test server thực và cùng transport configuration với production.

### 13.1. Những case cần test riêng

| Ca kiểm thử | Điều cần khẳng định |
| --- | --- |
| Base URL staging/production | Request tới host đúng theo cấu hình, không hardcode host |
| URI tương đối với path prefix | URI cuối có path đúng khi base URL có hoặc không có `/` cuối |
| URI tuyệt đối được truyền vào | Base URL bị bỏ qua; adapter có chính sách ngăn đích không hợp lệ |
| Path variable có `/`, `+`, khoảng trắng, Unicode | Giá trị được encode đúng theo contract |
| Query có `&`, `=`, `%` | Không bị tách thành parameter ngoài ý muốn |
| `defaultUriVariables` | Default được dùng khi không có override; không lẫn tenant |
| `uriBuilderFactory` tùy biến | Base URL/variable/encoding được cấu hình trên factory thật |
| Default `Accept` | Có trên request thông thường |
| Per-request `Accept` | Ghi đè default đúng dự kiến |
| Authorization token refresh | Hai request cách nhau qua thời điểm refresh gửi token mới |
| Header `Content-Type` | GET không bị buộc JSON; form/multipart đúng media type |
| Hai RestClient khác upstream | Header, token, request factory không rò giữa hệ thống |
| `404`, `429`, `503` | Ánh xạ lỗi đúng loại, không gom vào lỗi network |
| HTTP 200 kèm dữ liệu nghiệp vụ lỗi | Adapter không đánh đồng 2xx với thành công nghiệp vụ |
| Redirect sang host khác | Không phát tán Authorization/token và không bỏ qua allowlist |
| Proxy/TLS/timeout | Test với transport thật, giả lập kết nối từ chối và response chậm |
| Retry `POST` sau timeout | Giữ idempotency, không tạo side effect trùng |

Khi test header/URI, tránh ghi access token thật và dữ liệu nhạy cảm trong assertion output. Dùng fixture giả, token thử nghiệm và URL của test server.

## 14. Quan sát URI và header mà không làm lộ dữ liệu

Trong log/metrics, các field thường hữu ích là:

| Trường | Cách ghi phù hợp |
| --- | --- |
| Dependency | `catalog-partner`, `billing-partner`, `shipping-partner` |
| Operation | `getItem`, `createInvoice` |
| HTTP method | `GET`, `POST` |
| Route template | `/v1/items/{sku}`, không phải ID thật |
| HTTP status | `200`, `404`, `429`... nếu nhận được response |
| Failure kind | `DNS`, `CONNECT`, `TLS`, `TIMEOUT`, `HTTP_STATUS`, `CONTRACT` |
| Attempt/deadline | Số attempt và ngân sách thời gian |
| Correlation ID | ID đã validate, giới hạn độ dài |
| Elapsed | Tổng thời gian thao tác và thời gian từng attempt |

Không log `Authorization`, `Cookie`, API key, raw query chứa token, request/response body lớn hoặc hostname động có dữ liệu người dùng. Khi dùng interceptors để ghi log, tránh đọc body stream chỉ để log: thao tác đó có thể tiêu thụ body, làm tăng bộ nhớ và thay đổi hành vi.

Tách ba mức quan sát:

1. **Logical operation:** một nghiệp vụ có thể gọi API nhiều lần do retry.
2. **HTTP exchange:** mỗi request/response tới upstream, có thể có redirect hoặc authentication challenge.
3. **Business outcome:** hoàn thành, đang xử lý, bị từ chối hoặc chưa xác định.

Một response `202 Accepted` của Shipping có thể là thao tác đã được nhận nhưng chưa hoàn tất. Hãy lưu operation ID và theo dõi trạng thái theo contract thay vì đưa ngay `COMPLETED` chỉ vì request dùng base URL và headers đúng.

## 15. Tình huống thực hành: ba client cho ba đối tác

Bạn xây một ứng dụng tích hợp ba dịch vụ:

- **Catalog**: `GET /v1/items/{sku}` với query `locale`; `Accept: application/json`.
- **Billing**: `POST /api/invoices`; Bearer token riêng và timeout 5 giây; cần idempotency key.
- **Shipping**: `POST /v2/labels`; trả `202` cùng operation ID; dùng mTLS và có khả năng trả `429`.

Yêu cầu thiết kế:

1. Định nghĩa cấu hình riêng cho base URL, transport, timeout, auth và default headers của từng upstream.
2. Tạo RestClient bằng builder độc lập/clone an toàn, không ghép host/path từ input tùy ý.
3. Với Catalog, truyền `sku = "A/B"` qua path variable và `locale = "vi-VN"` qua query builder; xác minh URI được encode đúng.
4. Với Billing, không đóng băng access token khi build; sử dụng auth supplier hoặc per-request header.
5. Với Shipping, không cho automatic redirect ngoài domain được cấp phép; xác minh certificate mTLS.
6. Với các `POST`, giữ cùng idempotency key qua các attempt của một thao tác nếu API hỗ trợ; ghi nhận outcome unknown khi timeout sau gửi.
7. Viết MockRestServiceServer test cho URI/default header/request override, rồi integration test trên fake HTTP server cho lỗi socket, response chậm và redirect.
8. Đưa ra log/metric có dependency, operation, route template, status và latency, nhưng không lộ token, SKU nhạy cảm hoặc raw request body.

**Tiêu chí đạt:** client tạo đúng host/path/query/header; các upstream có chính sách riêng; biến URI và header động được xử lý an toàn; thời gian chờ và lỗi được phân loại; không nhầm HTTP status với kết quả nghiệp vụ.

## 16. Những điều cần ghi nhớ

1. **Base URL** giải quyết việc định danh origin mặc định cho URI tương đối; URL tuyệt đối có thể bỏ qua base URL, nên base URL **không phải allowlist bảo mật**.
2. **URI template variables** giúp mã hóa dữ liệu đúng ngữ cảnh. Không nối raw input vào path/query và không tự percent-encode trước khi builder sẽ encode.
3. **defaultUriVariables** phù hợp cho giá trị ổn định của một client, không phù hợp với tenant/user ID thay đổi giữa các request.
4. **defaultHeader** cung cấp fallback nếu request chưa có header đó; `defaultHeaders` cho phép tinh chỉnh tập default khi build client.
5. **Header động** như correlation ID, bearer token và idempotency key phải gắn theo request hoặc qua provider/interceptor có chính sách, không “đóng băng” giá trị nhạy cảm.
6. **Một upstream, một bộ policy tương thích**: base URL, auth, timeout, TLS/proxy, pool, retry và error mapping cần được tách rõ.
7. **uriBuilderFactory tùy biến** có thể ghi đè shortcut `baseUrl`/`defaultUriVariables`; cấu hình encoding và base trên factory thật rồi test URI cuối.
8. **RestClient là client đồng bộ**; request factory quyết định chi tiết I/O. Cấu hình timeout/redirect/SSL phải được xác minh với transport thật.
9. **MockRestServiceServer** rất phù hợp xác minh URI và headers, nhưng lỗi DNS/TCP/TLS cần test với server/transport thực.
10. **Tính tin cậy không dừng ở HTTP 2xx**: cần đọc hợp đồng nghiệp vụ, giữ idempotency khi retry và quan sát kết quả chưa xác định sau timeout.

Quản lý đúng base URL, URI variables, headers mặc định và cấu hình theo hệ thống đích giúp Spring RestClient trở thành lớp adapter dễ bảo trì, dễ kiểm thử và an toàn hơn khi tích hợp nhiều API qua các điều kiện mạng không ổn định.

## 17. Tài liệu tham khảo

- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): tạo RestClient, cấu hình builder, URI, response và request factory.
- [Spring Framework 6.2 — RestClient.Builder API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html): `baseUrl`, `defaultUriVariables`, `uriBuilderFactory`, `defaultHeader`.
- [Spring Framework 6.2 — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): factory dùng JDK HttpClient và cấu hình timeout.
- [Spring Framework — Testing client applications](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): `MockRestServiceServer` và test server thật.
- [Spring Framework — URI links and encoding](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html): URI template, encoding mode và URI builder.


