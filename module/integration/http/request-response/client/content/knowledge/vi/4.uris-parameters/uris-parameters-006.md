# Xử lý dấu gạch chéo, relative URI và ghép đường dẫn

Khi gọi dịch vụ HTTP, một lỗi rất nhỏ trong cách ghép URI có thể đưa request đến **sai tài nguyên**, làm mất tiền tố API, phát sinh dấu `/` dư, hoặc biến dữ liệu đầu vào thành một địa chỉ hoàn toàn khác. Ví dụ, cùng chuỗi `orders` nhưng khi ghép vào base URI có hay không có dấu `/` cuối, kết quả có thể là `/v1/orders` hoặc `/orders`.

Bài này thuộc chương **URI và tham số** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế HTTP client Java/Spring tin cậy: hiểu cấu trúc URI, phân biệt **giải quyết relative URI** với **nối path segment**, tạo URI bằng JDK `HttpClient` và Spring `RestClient`/`WebClient`, kiểm soát encoding, tránh lỗi bảo mật, đồng thời kiểm thử chính xác URI được gửi đi.

> Nguyên tắc xuyên suốt: **URI là dữ liệu có cấu trúc, không chỉ là một chuỗi**. Hãy xác định rõ mình đang *resolve một URI reference*, *thêm một path segment*, hay *đặt query parameter* trước khi viết mã.

## 1. Hiểu các thành phần của URI và vai trò của dấu `/`

Xét URI ví dụ:

```text
https://api.example:8443/v1/orders/42/items?locale=vi&expand=price#details
└─┬─┘  └──────┬──────┘└───────┬──────┘└───────┬───────┘└───┬──┘
scheme     authority         path             query         fragment
```

- **Scheme:** `https` cho biết cách truy cập tài nguyên.
- **Authority:** `api.example:8443` gồm host và port; có thể có các thành phần khác theo cú pháp URI nhưng không nên đưa thông tin bí mật vào userinfo.
- **Path:** `/v1/orders/42/items` gồm nhiều **segment**, phân tách bằng ký tự `/`.
- **Query:** `locale=vi&expand=price` truyền tham số tìm kiếm/lọc hoặc lựa chọn biểu diễn, theo giao ước của API.
- **Fragment:** `details` chỉ phần nhận diện phía client; không nằm trong request target mà HTTP client gửi đến server.

Khi nhìn vào path, cần phân biệt:

| Biểu thức | Ý nghĩa cú pháp |
| --- | --- |
| `/v1/orders` | Path bắt đầu tại gốc của authority (absolute path) |
| `v1/orders` | Path tương đối (relative path), cần base URI để xác định đích |
| `/v1/orders/` | Khác chuỗi path `/v1/orders`; server có thể xử lý hoặc redirect khác nhau |
| `/v1//orders` | Có một **empty segment** giữa hai dấu `/`; không tự coi bằng `/v1/orders` |
| `./orders` | Tham chiếu thư mục hiện tại khi resolve |
| `../orders` | Tham chiếu lên một cấp path khi resolve |
| `//other.example/orders` | **Network-path reference:** đặt authority mới, kế thừa scheme từ base; không phải “hai dấu / trong path” |
| `?page=2` | Relative reference chỉ thay query trên base URI |
| `#part` | Relative reference thay fragment; fragment không được gửi qua HTTP |

**Dấu `/` cuối có thể là một phần của hợp đồng tài nguyên.** RFC về URI không buộc server xem `/orders` và `/orders/` là một tài nguyên. Framework có thể redirect hoặc ánh xạ giống nhau, nhưng client không nên dựa vào giả định đó. Tương tự, dấu `/` kép có thể mang ý nghĩa hoặc được proxy/server chuẩn hóa khác nhau; không nên thay mọi `//` bằng `/` bằng phép replace tùy tiện.

## 2. Resolve relative URI khác với nối chuỗi đường dẫn

RFC 3986 định nghĩa cách **resolve một URI reference dựa trên base URI**. Việc này bao gồm chọn scheme, authority, path, query và fragment, chứ không chỉ nối hai chuỗi path.

Giả sử base là:

```text
https://api.example/v1/orders/
```

| Reference truyền vào | URI thu được sau resolve | Lý do |
| --- | --- | --- |
| `42` | `https://api.example/v1/orders/42` | Segment tương đối nối vào thư mục hiện tại |
| `../users/7` | `https://api.example/v1/users/7` | `..` đi lên một cấp |
| `/health` | `https://api.example/health` | Dấu `/` đầu **thay path từ gốc host** |
| `//other.example/path` | `https://other.example/path` | Authority bị thay bằng `other.example` |
| `?page=2` | `https://api.example/v1/orders/?page=2` | Path giữ nguyên, query được thay |
| `#section` | `https://api.example/v1/orders/#section` | Fragment thay đổi, không được gửi tới server |
| `https://other.example/v2` | `https://other.example/v2` | URI tuyệt đối thay thế base |

Bẫy nổi tiếng nhất nằm ở **dấu gạch chéo cuối base URI**:

```text
Base: https://api.example/v1
Reference: orders
Result: https://api.example/orders

Base: https://api.example/v1/
Reference: orders
Result: https://api.example/v1/orders
```

Với thuật toán resolve, `/v1` không có dấu `/` cuối được xem là **segment cuối giống tên tệp** cần thay thế bằng `orders`; còn `/v1/` được hiểu là thư mục chứa `orders`. Đây là hành vi đúng theo URI resolution, không phải lỗi của JDK.

### Ví dụ JDK `URI.resolve`

```java
import java.net.URI;

URI withoutSlash = URI.create("https://api.example/v1");
URI withSlash = URI.create("https://api.example/v1/");

System.out.println(withoutSlash.resolve("orders"));
// https://api.example/orders

System.out.println(withSlash.resolve("orders"));
// https://api.example/v1/orders

System.out.println(withSlash.resolve("/orders"));
// https://api.example/orders

System.out.println(withSlash.resolve("../health"));
// https://api.example/health

System.out.println(withSlash.resolve("//other.example/path"));
// https://other.example/path
```

Khi dùng `URI.resolve(...)`, hãy đảm bảo base biểu diễn **đúng thư mục mà reference phải nối vào**, đồng thời phân biệt reference do lập trình viên kiểm soát và dữ liệu không tin cậy từ người dùng. Một relative reference chứa `/` đầu, `..`, hoặc `//host` có thể làm thay đổi đích ngoài ý muốn.

### Resolve không phải join path segment

Hai ý định có thể trông giống nhau nhưng cho kết quả khác:

1. **Resolve:** “Từ URI hiện tại, đi đến tài nguyên được tham chiếu theo quy tắc RFC 3986”, ví dụ theo liên kết `../next?page=2` từ tài nguyên hiện tại.
2. **Join path segment:** “Thêm chính xác một định danh tài nguyên sau `/users/`”, ví dụ ID `sales/2026` là **một segment duy nhất**, nên dấu `/` trong ID phải được encode thành `%2F` nếu server hỗ trợ ID dạng này.

Dùng string concatenation hoặc `resolve` để chèn ID người dùng thường vô tình coi dữ liệu là cú pháp URI. Với path segment, nên dùng builder có thao tác `pathSegment(...)` và encoding thích hợp.

## 3. Vì sao tự nối bằng `+` dễ sai?

Giả sử base là `https://api.example/v1/` và endpoint được lưu thành `/users`:

```java
String baseUrl = "https://api.example/v1/";
String endpoint = "/users";
String wrong = baseUrl + endpoint;

// https://api.example/v1//users
```

Nối chuỗi không phân biệt dấu `/` có nhiệm vụ phân tách path hay chỉ là ký tự bên trong dữ liệu. Những lỗi thường gặp:

- **Dấu `/` kép:** `"/v1/" + "/users"` thành `/v1//users`.
- **Thiếu dấu `/`:** `"/v1" + "users"` thành `/v1users`.
- **Mất prefix với `resolve`:** `URI.create("https://api.example/v1/").resolve("/users")` trở thành `/users`.
- **Mất thư mục cuối:** `URI.create("https://api.example/v1").resolve("users")` cũng trở thành `/users`.
- **Dữ liệu thay đổi cấu trúc:** ID `a/b` bị hiểu thành hai segment; dữ liệu chứa `?` hoặc `#` có thể chuyển sang query/fragment.
- **Không encode đúng:** tên `Cà phê sáng` chứa khoảng trắng không hợp lệ trong URI dạng ASCII thuần nếu không encode.
- **Double encoding:** giá trị đã chứa `%2F` lại được encode khiến `%` thành `%25` và kết quả là `%252F`.

Việc sửa bằng `replace("//", "/")` trên toàn URL càng nguy hiểm vì có thể phá `https://` thành `https:/`, đồng thời xóa **empty segment** có ý nghĩa trong path. Nếu API có quy tắc rõ ràng về trailing slash, định nghĩa quy tắc đó tại một nơi trong client, rồi kiểm chứng bằng test.

### Khi nào tự nối chuỗi có thể chấp nhận?

Với **các literal cố định** đã biết trước và không có variable/query, việc tạo một constant URI hoàn chỉnh có thể đơn giản:

```java
URI healthUri = URI.create("https://api.example/v1/health");
```

Nhưng `URI.create(...)` **không tự percent-encode** dữ liệu nhập vào: nó phân tích một chuỗi URI đã được biểu diễn hợp lệ và có thể ném `IllegalArgumentException` khi cú pháp sai. Khi xuất hiện path variable, query parameter, fragment hoặc URI reference động, hãy dùng API biết cấu trúc.

## 4. Percent-encoding và ranh giới giữa các thành phần

Dấu `/` là **ký tự phân tách path segment**. Muốn giữ ký tự `/` như dữ liệu trong một segment, giá trị phải được encode thành `%2F` (chữ hoa/thường của hex tương đương về cú pháp). Nhưng server/proxy có thể giải mã, từ chối hoặc chuẩn hóa encoded slash khác nhau; phải xác nhận hợp đồng endpoint.

| Dữ liệu muốn truyền | Chèn sai vào URI | Dạng phù hợp về mặt cấu trúc |
| --- | --- | --- |
| ID một segment là `team/a` | `/users/team/a` (hai segment) | `/users/team%2Fa` |
| ID một segment là `A?B` | `/users/A?B` (query bắt đầu từ `?`) | `/users/A%3FB` |
| ID một segment là `A#B` | `/users/A#B` (fragment) | `/users/A%23B` |
| Query value `café & tea` | `?q=café & tea` | `?q=caf%C3%A9%20%26%20tea` |
| Path segment `a b` | `/items/a b` | `/items/a%20b` |

**Không dùng `java.net.URLEncoder` để encode cả URI hoặc cả path.** `URLEncoder` tạo dữ liệu cho biểu diễn biểu mẫu `application/x-www-form-urlencoded`; ví dụ khoảng trắng thường thành `+`, còn `/` trong giá trị thành `%2F`. Nó phù hợp khi chính giao ước cần form-encoding, nhưng không thay thế URI path-segment encoding. Trong path, dấu `+` có thể là ký tự cộng thật, không nhất thiết là dấu cách.

JDK `URI` phân biệt:

- `getRawPath()` trả path còn percent-escape, ví dụ `/users/team%2Fa`.
- `getPath()` trả path đã decode, ví dụ `/users/team/a`.

Nếu lấy `getPath()` rồi dùng trực tiếp để ghép URI mới, ta có thể biến một segment thành hai segment. Khi cần round-trip URI, không tùy tiện chuyển qua lại giữa dạng raw và decoded. Tương tự, `getRawQuery()` và `getQuery()` không có cùng nội dung khi có percent-encoding.

**Phân biệt giá trị chưa encode và giá trị đã encode.** Builder có thể encode thêm dấu `%` khi dữ liệu được truyền dưới dạng plain value. Trong một API client nên quy định “tham số đầu vào luôn ở dạng chưa encode; builder chịu trách nhiệm encode đúng một lần”. Dùng URI đã encoded khi API yêu cầu và kiểm thử rõ ràng trường hợp `%`, `/`, `?`, `#` và Unicode.


## 5. Thực hành JDK `URI` và `HttpClient`

JDK `URI.resolve(...)` phù hợp khi client có **relative reference đáng tin cậy** và muốn áp dụng quy tắc RFC 3986. Nó không phải công cụ chuyên chèn từng path segment không qua xử lý.

### Dùng JDK khi định dạng ID có giới hạn rõ ràng

Giả sử hợp đồng API quy định user ID chỉ gồm chữ ASCII, chữ số, dấu gạch dưới và gạch nối. Client có thể kiểm tra ID trước khi dùng `resolve`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class UserGateway {
    private static final URI USERS_BASE =
            URI.create("https://api.example/v1/users/");

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private static URI userUri(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid user ID");
        }
        return USERS_BASE.resolve(id);
    }

    public String findUser(String id) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(userUri(id))
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "User API returned " + response.statusCode());
        }
        return response.body();
    }
}
```

`USERS_BASE` kết thúc bằng `/`, trong khi regex loại bỏ `/`, `..`, `?`, `#` và scheme/authority tùy ý. Đây là **quy ước của ID**, không phải quy tắc cho mọi API. Một `HttpClient` được dùng chung cho nhiều request để tận dụng connection pooling.

Nếu ID có thể chứa dấu phân cách, Unicode hoặc ký tự đặc biệt, không nên nới regex rồi trực tiếp nối ID vào URI. Sử dụng builder biết path segment hoặc encoder chuyên dụng được kiểm thử với hợp đồng của server.

### Khi resolve thay đổi ý định

```java
URI base = URI.create("https://api.example/v1/users/");

System.out.println(base.resolve("sales/2026"));
// https://api.example/v1/users/sales/2026

System.out.println(base.resolve("//other.example/secret"));
// https://other.example/secret

System.out.println(base.resolve("/admin"));
// https://api.example/admin
```

Nếu `sales/2026` là **một ID**, URI `.../sales/2026` không đương nhiên tương đương `.../sales%2F2026`. Ngay cả khi client encode dấu slash, server hoặc proxy có thể từ chối hoặc decode encoded slash; cần thống nhất endpoint contract.

### `URI.normalize()` không phải hàm làm sạch mọi URI

```java
URI source = URI.create(
        "https://api.example/v1/orders/../users/7");

System.out.println(source.normalize());
// https://api.example/v1/users/7
```

`normalize()` xử lý một số dot-segment trong path. Nó **không** xác minh origin, không kiểm tra ID nghiệp vụ, không encode từng segment và không bảo vệ trước mọi hành vi decode khác nhau ở proxy/server. Không sử dụng `normalize()` làm lớp bảo vệ duy nhất cho dữ liệu URI không tin cậy.

## 6. Ghép path trong Spring `RestClient` và `WebClient`

Spring cung cấp `UriBuilder`/`UriComponentsBuilder` để dựng từng thành phần URI. Phân biệt:

- `path(String)` thêm một chuỗi path; ký tự `/` trong chuỗi vẫn có ý nghĩa ngăn cách segment.
- `pathSegment(String...)` thêm từng segment và quản lý dấu `/` giữa các segment.
- `replacePath(String)` thay toàn bộ path; sử dụng khi thật sự muốn thay path cũ.
- `queryParam(String, Object...)` thêm tham số query theo cơ chế build/encoding của URI builder.

### Spring `RestClient`

Ví dụ với Spring Framework 6.1+:

```java
import java.util.Map;
import org.springframework.web.client.RestClient;

record UserResponse(String id, String displayName) {}

RestClient usersClient = RestClient.builder()
        .baseUrl("https://api.example")
        .build();

String userId = "team/a";

UserResponse response = usersClient.get()
        .uri(builder -> builder
                .pathSegment("v1", "users", "{userId}")
                .queryParam("include", "roles")
                .build(Map.of("userId", userId)))
        .retrieve()
        .body(UserResponse.class);
```

Với encoding mode mặc định của `DefaultUriBuilderFactory` ở các phiên bản Spring hiện đại, giá trị biến `team/a` được encode để dấu `/` không bị hiểu thành dấu tách path. URI dự kiến:

```text
https://api.example/v1/users/team%2Fa?include=roles
```

Encoding chính xác còn phụ thuộc `UriBuilderFactory` và `EncodingMode` do ứng dụng cấu hình. Nếu thay factory hoặc encoding mode, hãy xác minh URI cuối trong unit/integration test.

Dùng `.uri(URI)` với URI đã dựng sẵn khác với `.uri(String, variables)` hoặc lambda `.uri(builder -> ...)`: URI tuyệt đối đã xác định đích, còn chuỗi/template được xử lý qua factory theo cấu hình. **Không suy diễn tất cả phương thức của Spring đều tuân theo thao tác `java.net.URI.resolve` thuần túy.**

### Spring `WebClient`

`WebClient` dùng mô hình reactive nhưng quy tắc biểu diễn path/query vẫn như trên:

```java
import java.util.Map;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record UserResponse(String id, String displayName) {}

WebClient usersClient = WebClient.builder()
        .baseUrl("https://api.example")
        .build();

Mono<UserResponse> userMono = usersClient.get()
        .uri(builder -> builder
                .pathSegment("v1", "users", "{userId}")
                .queryParam("include", "roles")
                .build(Map.of("userId", "team/a")))
        .retrieve()
        .bodyToMono(UserResponse.class);
```

`Mono` thường lazy: request được thực hiện khi có subscription. Client reactive vẫn cần timeout, quản lý kết nối, giới hạn tải, ánh xạ lỗi và kiểm thử URI tương tự HTTP client đồng bộ.

### Tạo URI trước bằng `UriComponentsBuilder`

Đối với logic dựng URI phức tạp, có thể tách riêng việc tạo URI khỏi thao tác gọi HTTP:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://api.example")
        .pathSegment("v1", "users", "{userId}")
        .queryParam("q", "{search}")
        .encode()
        .buildAndExpand(Map.of(
                "userId", "team/a",
                "search", "Cà phê & trà"))
        .toUri();

System.out.println(uri.toASCIIString());
// https://api.example/v1/users/team%2Fa?q=C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Ở đây `encode()` trước `buildAndExpand(...)` yêu cầu URI builder mã hóa giá trị biến như **dữ liệu**, kể cả ký tự có ý nghĩa cú pháp URI. Không tùy tiện hoán đổi `build(true)`, `encode()` và các giá trị đã percent-encoded; mỗi trường hợp có giả định khác nhau về trạng thái encoded của input. Khi URI đã dựng đúng, có thể đưa nó cho JDK `HttpRequest.Builder.uri(...)` hoặc Spring `uri(URI)`.

### Base URL đã có prefix: cần một quy ước

Nếu API nằm dưới `https://api.example/platform/v1/`, có hai cách dễ bảo trì:

1. **Base chỉ là origin:** đặt `https://api.example`, rồi thêm `pathSegment("platform", "v1", ...)` vào từng URI builder.
2. **Base chứa prefix:** lưu `https://api.example/platform/v1/` và chỉ dùng một quy ước relative URI được kiểm thử để không làm mất prefix.

Không trộn tùy ý `"/users"`, `"users"` và `pathSegment("users")` qua nhiều thư viện. Với mỗi kiểu URI builder, sự khác biệt dấu `/` có thể thay đổi URI cuối cùng.


## 7. Query parameter và fragment không phải path segment

Query không phải phần nối tiếp tự do của path. Ký tự `?` mở đầu query; theo giao ước API thường gặp, `&` phân tách cặp key-value và `=` phân tách tên với giá trị. Một phần của dữ liệu có thể chứa chính những ký tự đó, nên không an toàn khi viết:

```java
String unsafe = "https://api.example/search?q=" + userInput;
```

Nếu `userInput = "coffee & tea"`, server có thể đọc dấu `&` như separator query thay vì dữ liệu tìm kiếm. Dùng query builder:

```java
URI searchUri = UriComponentsBuilder
        .fromUriString("https://api.example")
        .pathSegment("v1", "search")
        .queryParam("q", "{term}")
        .queryParam("tag", "new", "sale")
        .encode()
        .buildAndExpand(Map.of("term", "coffee & tea"))
        .toUri();

System.out.println(searchUri.toASCIIString());
// https://api.example/v1/search?q=coffee%20%26%20tea&tag=new&tag=sale
```

Hai giá trị `tag` được biểu diễn dưới dạng `tag=new&tag=sale`; API phía server quyết định có hỗ trợ nhiều giá trị cùng tên hay không. Tương tự, query parameter **vắng mặt**, **rỗng** như `?q=` và **không có dấu bằng** như `?flag` có thể có ngữ nghĩa khác nhau.

Nếu URI đã có `?sort=name`, nối thêm `?page=2` bằng string concatenation không tạo hai query parameter độc lập. Cần thêm vào cấu trúc query bằng builder hoặc xử lý theo giao ước cụ thể. Đừng parse query chỉ bằng một phép `split("&")` nếu đầu vào có mã hóa percent hoặc dạng lặp/phức tạp.

**Fragment** sau `#` được diễn giải phía client, không nằm trong HTTP request target gửi tới backend. Nếu muốn gửi giá trị có dấu `#` trong path hoặc query, phải encode nó (`%23`) thay vì đặt sau `#` rồi chờ server nhận.

## 8. Bảo mật: không để dữ liệu thay đổi origin hoặc vượt prefix

Trường hợp đáng lưu ý là nhận một relative reference từ nguồn không tin cậy rồi gọi `base.resolve(reference)`:

```java
URI base = URI.create("https://api.example/v1/");

System.out.println(base.resolve("//attacker.example/collect"));
// https://attacker.example/collect

System.out.println(base.resolve("/admin"));
// https://api.example/admin

System.out.println(base.resolve("../internal"));
// https://api.example/internal
```

Đầu vào có thể biến thành URL trỏ đến host khác hoặc đường dẫn ngoài prefix nghiệp vụ. Khi client gọi các endpoint theo dữ liệu bên ngoài (webhook, Location header, cấu hình động, đường dẫn do người dùng nhập), lỗi này có thể gây **SSRF**, bỏ qua giới hạn đường dẫn hoặc gửi thông tin nhạy cảm đến đích ngoài dự kiến.

Các quy tắc nên áp dụng theo yêu cầu thực tế:

- **Nếu chỉ cần ID:** cố định scheme, host, port và prefix trong client; xác thực ID rồi dùng `pathSegment` hoặc query builder. Không coi ID là relative URI.
- **Nếu bắt buộc nhận relative reference:** giới hạn cụ thể dạng nào được phép. Ví dụ chỉ nhận một segment theo allowlist; từ chối dấu `/` đầu, `..`, `//`, scheme tùy ý và các ký tự không hợp lệ với hợp đồng.
- **Nếu nhận URL hoàn chỉnh:** parse URI, kiểm tra scheme/host/port bằng allowlist, hạn chế redirect, kiểm tra endpoint sau redirect. Với tác vụ có rủi ro SSRF cao, còn phải xét DNS, IP thực tế và DNS rebinding; so sánh hostname đơn thuần chưa đủ.
- **Nếu đường dẫn đi qua nhiều tầng:** chú ý proxy/backend có thể decode và normalize khác nhau. Một `startsWith("/v1/")` hoặc `URI.normalize()` không đủ phòng mọi dạng traversal/encoded traversal.
- **Nếu contract không cho phép:** loại bỏ biểu diễn `.`, `..`, dấu `\`, ký tự điều khiển và các dạng escape mơ hồ trước khi dựng URI.

Redirect `Location` cũng có thể là relative reference (ví dụ `../login` hoặc `//other.example/x`). Khi client cho phép follow redirect, cần kiểm tra không tự gửi credentials sang host không được phép hoặc làm giảm chính sách bảo mật kết nối. Chọn redirect policy và giới hạn số bước theo mức độ tin cậy của dịch vụ.

Các kiểm tra cần được thực hiện **trước khi request được gửi đi**. Có thể kiểm chứng scheme/authority của URI đã dựng lần cuối, đồng thời vẫn phải xác thực dữ liệu đầu vào theo hợp đồng nghiệp vụ.

## 9. Kiểm thử URI thực sự được tạo và gửi đi

Đừng chỉ xem giá trị `baseUrl` trong cấu hình. Cần kiểm tra **URI cuối sau resolve, expand template và percent-encoding**; khi cần, ghi lại request-target phía test server để phát hiện khác biệt do transport hoặc redirect.

### Unit test cho JDK `URI.resolve`

Ví dụ với JUnit Jupiter (JUnit 5):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import org.junit.jupiter.api.Test;

class UriResolutionTest {
    @Test
    void trailingSlashChangesRelativeResolution() {
        URI fileLike = URI.create("https://api.example/v1");
        URI directory = URI.create("https://api.example/v1/");

        assertEquals("https://api.example/orders",
                fileLike.resolve("orders").toString());
        assertEquals("https://api.example/v1/orders",
                directory.resolve("orders").toString());
        assertEquals("https://api.example/orders",
                directory.resolve("/orders").toString());
    }

    @Test
    void slashSlashChangesAuthority() {
        URI base = URI.create("https://api.example/v1/");

        assertEquals("https://other.example/private",
                base.resolve("//other.example/private").toString());
        assertEquals("https://api.example/users/7",
                base.resolve("../users/7").toString());
    }
}
```

Những assertion này kiểm tra **ngữ nghĩa URI resolution**, không cần gọi mạng. Đặc biệt nên giữ test trailing slash như hợp đồng của client: thay đổi base URL trong một file cấu hình có thể phá endpoint nếu không có test.

### Unit test cho Spring URI builder và encoding

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.web.util.UriComponentsBuilder;

class UriBuilderTest {
    @Test
    void pathVariableRemainsOneSegment() {
        URI result = UriComponentsBuilder
                .fromUriString("https://api.example")
                .pathSegment("v1", "users", "{id}")
                .queryParam("q", "{q}")
                .encode()
                .buildAndExpand(Map.of(
                        "id", "team/a",
                        "q", "black & white"))
                .toUri();

        assertEquals(
                "https://api.example/v1/users/team%2Fa"
                    + "?q=black%20%26%20white",
                result.toASCIIString());
    }
}
```

Bài kiểm thử này giúp phát hiện lỗi thay `pathSegment` bằng `path` hoặc vô tình encode hai lần. Với Spring `RestClient`/`WebClient` thực tế, kiểm tra thêm khi dùng `baseUrl` có prefix, các biến template đặc biệt và `UriBuilderFactory` được cấu hình riêng.

### Ma trận kiểm thử cần có

| Tình huống | Giá trị minh họa | Điều cần xác minh |
| --- | --- | --- |
| Base kết thúc và không kết thúc bằng slash | `/v1` so với `/v1/` | Path cuối không mất prefix |
| Endpoint bắt đầu bằng `/` | `/users` | Có chủ ý root-relative hay không |
| Segment có slash | `team/a` | Dấu slash là dữ liệu (`%2F`) hay separator theo contract |
| Segment có ký tự reserved | `a?b#c` | `?`/`#` không chuyển sang query/fragment |
| Unicode và dấu cách | `Cà phê sáng` | UTF-8 percent-encoding đúng một lần |
| Query gồm `&`, `=` | `black & white` | Không phát sinh query parameter giả |
| Input đã có `%2F` | `team%2Fa` | Không double encode ngoài dự kiến |
| Dot-segment và path traversal | `..`, `../admin` | Không thoát prefix hoặc bị từ chối theo chính sách |
| Network-path reference | `//other.example/a` | Không đổi authority ngoài allowlist |
| Trailing và double slash | `/orders/`, `/v1//orders` | Không tự thay đổi route ngoài contract |
| Query lặp/rỗng | `tag=a&tag=b`, `q=` | Server hiểu đúng số lượng và giá trị |

Ở test tích hợp, có thể dùng WireMock, MockWebServer hoặc HTTP test server để bắt URI mà client thật gửi. Test nên xác minh method, raw path, query, host/port và các redirect được phép. Tạo các test rõ ràng cho `4xx`, `3xx`, timeout, URL không hợp lệ và dữ liệu đặc biệt; chúng giúp phân biệt lỗi dựng URI với lỗi mạng hay lỗi nghiệp vụ.

Khi log lỗi, ghi URI template và mã lỗi thay vì in nguyên URL chứa token/query nhạy cảm. Trong metrics, dùng route mẫu `/users/{id}` thay vì mọi ID cụ thể để tránh cardinality cao.


## 10. Bài tập áp dụng: client lấy chi tiết đơn hàng

Một dịch vụ cần gọi API đối tác với hợp đồng:

- Base URL cấu hình: `https://partner.example/platform/v2`.
- Lấy một đơn hàng: `GET /platform/v2/orders/{orderId}`.
- Tham số tùy chọn: `locale=vi-VN` và `include=items`.
- `orderId` có thể chứa ký tự `/` vì là định danh nghiệp vụ bên ngoài.
- Phản hồi thành công là `200` và JSON; server không tự cam kết `/orders` tương đương `/orders/`.

### Cách viết dễ sai

```java
String baseUrl = "https://partner.example/platform/v2";
String orderId = "INV/2026-42";

URI wrongA = URI.create(baseUrl).resolve("orders/" + orderId);
// https://partner.example/platform/orders/INV/2026-42

URI wrongB = URI.create(baseUrl + "/" + "orders/" + orderId);
// https://partner.example/platform/v2/orders/INV/2026-42
// Đúng prefix, nhưng ID lại bị chia thành hai segment.
```

`wrongA` thay segment `v2` vì base thiếu dấu `/` cuối. `wrongB` giữ prefix nhưng khiến ID bị chia thành hai segment; nếu server dùng route `/orders/{orderId}` một segment, kết quả có thể `404` hoặc ánh xạ sai.

### Cách làm có cấu trúc

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

String orderId = "INV/2026-42";

URI target = UriComponentsBuilder
        .fromUriString("https://partner.example")
        .pathSegment("platform", "v2", "orders", "{orderId}")
        .queryParam("locale", "vi-VN")
        .queryParam("include", "items")
        .encode()
        .buildAndExpand(Map.of("orderId", orderId))
        .toUri();

System.out.println(target.toASCIIString());
// https://partner.example/platform/v2/orders/INV%2F2026-42
//     ?locale=vi-VN&include=items
```

Hai dòng bình luận sau cùng là cách hiển thị chia dòng để dễ đọc; URI thực tế là **một chuỗi liên tục**. Việc dùng `%2F` chỉ đúng nếu đối tác đồng ý nhận encoded slash như một phần của ID; nếu backend giải mã slash thành separator, cần thỏa thuận thiết kế endpoint/định danh khác.

Khi đã có `target`, đưa trực tiếp vào `HttpRequest.newBuilder().uri(target)`, `RestClient.get().uri(target)` hoặc `WebClient.get().uri(target)`. Phần kiểm soát timeout, authentication, retry và xử lý lỗi cần cấu hình ở HTTP client; không nên làm logic URI phụ thuộc vào các bước đó.

### Câu hỏi tự kiểm tra

1. Vì sao `URI.create("https://api.example/v1").resolve("users")` không tạo `/v1/users`?
2. `/users/team/a` và `/users/team%2Fa` có luôn tương đương với backend không?
3. Vì sao `URI.resolve("//other.example/x")` nguy hiểm nếu reference đến từ người dùng?
4. Khi nào nên dùng `path(...)`, khi nào nên dùng `pathSegment(...)`?
5. Vì sao đưa `URLEncoder.encode("A B", UTF_8)` vào path có thể sai dù nó tạo chuỗi đã encode?
6. Nếu test chỉ kiểm tra status `200` mà không kiểm tra raw path/query, lỗi gì có thể lọt qua?

**Gợi ý trả lời:** (1) `v1` bị coi là segment cuối cần thay; thêm dấu `/` cuối base hoặc dùng path builder. (2) Không, encoded slash còn phụ thuộc server/proxy. (3) `//` ở đầu thay authority. (4) `path` khi chủ động định nghĩa path syntax; `pathSegment` khi thêm từng segment dữ liệu. (5) `URLEncoder` dùng form encoding với dấu `+` cho khoảng trắng, khác path encoding. (6) Có thể gọi nhầm endpoint hợp lệ, mất prefix, sai query hoặc bị redirect ngoài dự kiến.

## 11. Checklist trước khi đưa HTTP client vào production

- Phân biệt rõ **URI resolution**, **path joining** và **query construction** trong thiết kế client.
- Cố định quy ước về base URL và trailing slash; không thay đổi cấu hình mà bỏ qua test URI cuối.
- Dùng builder theo thành phần cho path variable, query parameter và giá trị Unicode/ký tự reserved.
- Định nghĩa đầu vào là **raw/unencoded** hay **đã encode**; tránh encode hai lần và tránh dùng `URLEncoder` cho path.
- Không tự collapse dấu `/` kép hoặc bỏ dấu `/` cuối nếu endpoint contract không xác nhận tương đương.
- Không coi dữ liệu từ người dùng là relative URI reference trừ khi được xác thực theo allowlist.
- Xác minh scheme/authority/prefix và giới hạn redirect để giảm SSRF và gửi sai host.
- Test dấu `/` đầu/cuối, `..`, `//host`, `?`, `#`, `%`, Unicode và query lặp.
- Bắt URI thực tế trong integration test và log URI template an toàn khi có lỗi.
- Tái sử dụng `HttpClient`, `RestClient` hoặc `WebClient` phù hợp để quản lý connection; việc dựng URI đúng và quản lý connection là hai trách nhiệm bổ trợ nhau.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — cấu trúc URI, relative reference, dot-segment và resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP target, request semantics và redirect.
- [JDK `java.net.URI`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — `resolve`, `normalize`, path/query raw và decoded.
- [JDK `java.net.http.HttpRequest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — truyền `URI` tới HTTP request.
- [Spring `UriComponentsBuilder`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/UriComponentsBuilder.html) — path segment, query, encoding và template expansion.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — URI template và `RestClient`.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — tạo request URI trong client reactive.
