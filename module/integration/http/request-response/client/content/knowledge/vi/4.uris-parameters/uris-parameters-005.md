# Phân biệt query string và application/x-www-form-urlencoded

> **Chương:** URI và tham số  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho tích hợp dịch vụ bằng JDK HttpClient, Spring RestClient/WebClient; chú trọng URI, header, request/response, xác thực, timeout, retry, kết nối, quan sát và kiểm thử lỗi mạng.

## 1. Hai khái niệm thường bị nhầm là một

Khi gọi API, ta thường bắt gặp hai dạng dữ liệu:

```http
GET /products?keyword=red%20shoes&sort=price HTTP/1.1
Host: api.example.test
Accept: application/json
```

và:

```http
POST /products/search HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
Accept: application/json

keyword=red+shoes&sort=price
```

Cả hai đều truyền cặp tên–giá trị, nhưng **query string** và **`application/x-www-form-urlencoded`** không cùng một loại khái niệm:

- **Query string (thành phần query của URI)** nói về **vị trí** dữ liệu: phần đứng sau dấu `?` và trước `#` nếu có trong URI. Nó có thể xuất hiện trong URI của GET, POST, PUT, DELETE và các method khác.
- **`application/x-www-form-urlencoded`** là **định dạng tuần tự hóa** tên–giá trị. Khi nằm trong **HTTP request body**, định dạng này được khai báo bằng header `Content-Type: application/x-www-form-urlencoded`. Cùng thuật toán mã hóa biểu mẫu cũng thường được dùng để tạo query của một HTML form dùng phương thức GET.

Vì vậy, **query không mặc nhiên là form-urlencoded**, và **form-urlencoded không bắt buộc nằm trong query**. Hai khái niệm có thể giao nhau: một query string được tạo bởi thuật toán mã hóa form, nhưng chúng vẫn không đồng nghĩa.

Sau bài này, bạn sẽ biết cách đọc đúng dữ liệu trên đường truyền, tránh nhầm dấu `+` với khoảng trắng, xây URI và form body an toàn bằng Java/Spring, và kiểm thử các trường hợp dễ lỗi khi tích hợp API.

## 2. Query string thuộc cấu trúc URI

Xem URI minh họa:

```text
https://api.example.test:443/items/42?category=book&tag=java&tag=http#reviews
|___|   |__________________|  |_______| |_______________________________| |_____|
scheme       authority        path                 query              fragment
```

Theo cú pháp URI, dấu `?` đánh dấu bắt đầu *query component* (nếu có) và dấu `#` đánh dấu bắt đầu fragment. Trong một yêu cầu HTTP thông thường, **fragment không được gửi trong request-target**: nó là thông tin dùng ở phía client. Nếu muốn ký tự `#` xuất hiện trong giá trị query, phải mã hóa thành `%23` khi xây URI.

Ví dụ:

```text
URI:       https://api.example.test/items?tag=java&tag=http#reviews
Raw query: tag=java&tag=http
Fragment:  reviews
```

**RFC 3986 xác định vị trí và tập ký tự hợp lệ của query**, nhưng không quy định rằng mọi query đều là một danh sách cặp `key=value` phân tách bằng `&`. Cách biểu diễn:

```text
?keyword=java&tag=http&tag=backend&page=2
```

là **quy ước phổ biến của ứng dụng web và API**. Một server cụ thể có thể áp dụng quy ước khác, dùng các tham số lặp, dữ liệu có cấu trúc hoặc một query không theo dạng key–value. Khi tích hợp API, **hợp đồng của server là nguồn quyết định cách phân tích query**.

### 2.1. Những điều query string có thể biểu diễn

| Mẫu query | Cách diễn giải thường gặp | Điểm cần xác minh với API |
| --- | --- | --- |
| `?page=2&size=20` | Phân trang | Giới hạn, giá trị mặc định, lỗi khi vượt ngưỡng |
| `?tag=java&tag=http` | Nhiều giá trị của cùng tên | Server giữ cả hai, chỉ lấy đầu/cuối, hay từ chối? |
| `?active=true` | Cờ lọc | Kiểu dữ liệu và quy tắc chuẩn hóa |
| `?name=` | Có tham số `name` với giá trị rỗng | Có giống không truyền `name` không? |
| `?debug` | Tham số không có dấu `=` | Server coi là rỗng, boolean true, hay invalid? |
| `?sort=-createdAt` | Chỉ thị sắp xếp | Dấu `-` có ý nghĩa theo hợp đồng riêng của API |
| `?filter=a%26b%3Dc` | Một giá trị chứa `&` và `=` | Phải tách cặp ở dạng thô trước khi percent-decode |

Không nên giả định **thứ tự tham số** luôn vô nghĩa. Với API bình thường, thứ tự thường không được xem là quan trọng về nghiệp vụ. Nhưng trong chữ ký request, canonical URI, cache key hoặc một số bộ phân tích cũ, thứ tự, tham số lặp và cách mã hóa có thể làm thay đổi kết quả. Tuân theo quy tắc cụ thể của giao thức/nhà cung cấp.

## 3. application/x-www-form-urlencoded là định dạng gì?

Khi dùng `application/x-www-form-urlencoded`, dữ liệu được tuần tự hóa thành chuỗi tên–giá trị. Thuật toán phổ biến:

1. Lấy từng **tên** và **giá trị** ở mức ký tự, chuyển sang byte theo bộ mã ký tự đã chọn (thường là UTF-8 trong API hiện đại).
2. Mã hóa từng tên và giá trị **riêng biệt**: ký tự cần thoát được biểu diễn theo byte `%HH`; **khoảng trắng được thay bằng `+`**; một ký tự `+` thực sự trong dữ liệu phải được mã hóa thành `%2B`.
3. Nối tên và giá trị bằng `=`, rồi nối các cặp bằng `&`.

Ví dụ tập trường:

| Tên trường | Giá trị gốc |
| --- | --- |
| `keyword` | `red shoes` |
| `tag` | `a+b` |
| `tag` | `sale&new` |

Sau mã hóa form UTF-8:

```text
keyword=red+shoes&tag=a%2Bb&tag=sale%26new
```

Chuỗi này có thể là **body** của một POST có media type `application/x-www-form-urlencoded`, hoặc là **query** của form GET. **Vị trí sử dụng** quyết định nó là một phần của URI hay body; **thuật toán form** quyết định cách biểu diễn khoảng trắng, dấu cộng và các byte.

### 3.1. Form POST và form GET

Form gửi theo POST (ví dụ minh họa):

```http
POST /account/preferences HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

theme=dark&displayName=Minh+Anh
```

Form gửi theo GET thường đưa chính các trường đã mã hóa vào query:

```http
GET /account/preferences?theme=dark&displayName=Minh+Anh HTTP/1.1
Host: api.example.test
```

GET thứ hai **không có request body** trong ví dụ và **không cần** header `Content-Type` chỉ vì query được tạo bằng thuật toán form. `Content-Type` mô tả định dạng **nội dung được gửi trong message body**, không phải mặc nhiên mô tả cú pháp của query.

Trong trình duyệt, thuật toán của HTML form, thuộc tính `method`/`enctype`, bộ mã ký tự và hành vi của trình duyệt tạo ra cách gửi cụ thể. Còn khi gọi API bằng code, hãy tuân thủ **media type và hợp đồng endpoint** thay vì đoán theo giao diện của một trang web.

### 3.2. So sánh nhanh

| Tiêu chí | Query string của URI | `application/x-www-form-urlencoded` |
| --- | --- | --- |
| Bản chất | Vị trí/cấu phần trong URI | Định dạng mã hóa tên–giá trị |
| Xuất hiện ở đâu? | Sau `?` của URI | Chủ yếu trong body có `Content-Type` tương ứng; cũng dùng để tạo query của form GET |
| Bắt buộc có `key=value`? | **Không** theo cú pháp URI | Dữ liệu form thường được mã hóa thành các cặp tên–giá trị |
| Dấu `+` | Là ký tự hợp lệ trong query; ngữ nghĩa do bộ phân tích quy định | Biểu diễn **khoảng trắng** khi giải mã dạng form |
| Khoảng trắng | Phải được mã hóa khi tạo URI hợp lệ, thường là `%20` | Mã hóa thành `+` |
| Ký tự `+` thực | Có thể tồn tại thô trong query nhưng dễ bị parser form hiểu nhầm | Phải mã hóa thành `%2B` |
| Ký tự `&`, `=` | Có thể tồn tại trong query, nhưng thường là dấu tách theo quy ước API | Dùng để nối các cặp; bên trong tên/giá trị phải percent-encode |
| Dùng với method nào? | Không ràng buộc vào HTTP method cụ thể | Body thường đi với POST (hoặc method có body khi API cho phép); GET form thường đưa dữ liệu vào query |
| Header `Content-Type` | Không phát sinh từ chính sự tồn tại của query | Quan trọng khi **body** được gửi theo định dạng này |

## 4. Dấu cộng, khoảng trắng và percent-encoding

Đây là nguồn lỗi nổi bật nhất khi client và server không thống nhất cách giải mã.

### 4.1. Cùng một giá trị, hai cách biểu diễn

Giả sử cần gửi giá trị gốc:

```text
a+b c
```

Khi đưa nó vào **query parameter dưới dạng dữ liệu cần escape chặt chẽ**, có thể biểu diễn:

```text
?q=a%2Bb%20c
```

Trong body **`application/x-www-form-urlencoded`**, biểu diễn thông thường là:

```text
q=a%2Bb+c
```

Hai chuỗi đều có thể cho ra cùng giá trị `a+b c` **nếu được giải mã theo đúng quy ước của từng định dạng**. Với query, việc giải mã `+` thành khoảng trắng **không phải quy tắc chung của URI**; nhiều framework server chọn dùng cách giải mã form cho query vì tính tương thích với HTML forms. Sự khác biệt này là lý do cần biết cách server xử lý.

### 4.2. Bảng mã hóa UTF-8 thường gặp

Bảng sau dùng **mã hóa biến đầu vào cho query thật chặt** ở cột giữa, và **thuật toán form** ở cột cuối. Đây là hai chiến lược minh họa, không phải khẳng định mọi API chỉ chấp nhận đúng một cách viết query.

| Giá trị gốc | Giá trị khi escape chặt trong query | Giá trị khi encode form |
| --- | --- | --- |
| `red shoes` | `red%20shoes` | `red+shoes` |
| `a+b` | `a%2Bb` | `a%2Bb` |
| `sale&new` | `sale%26new` | `sale%26new` |
| `key=value` | `key%3Dvalue` | `key%3Dvalue` |
| `100%` | `100%25` | `100%25` |
| `#section` | `%23section` | `%23section` |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | `c%C3%A0+ph%C3%AA` |

Percent-encoding biểu diễn **byte**, không đơn thuần thay một ký tự Unicode bằng một mã bốn chữ số. Ví dụ `à` được mã hóa UTF-8 thành byte `C3 A0`, vì thế xuất hiện `%C3%A0`. Hai byte `C3 AA` của `ê` được biểu diễn `%C3%AA`. Bên nhận phải dùng bộ mã ký tự tương thích để khôi phục văn bản.

### 4.3. Đọc đúng các chuỗi dễ đánh lừa

| Chuỗi thô sau `?q=` | Nếu giải mã theo kiểu form | Nếu chỉ percent-decode và giữ nguyên `+` |
| --- | --- | --- |
| `a+b` | `a b` | `a+b` |
| `a%20b` | `a b` | `a b` |
| `a%2Bb` | `a+b` | `a+b` |
| `a%252Bb` | `a%2Bb` | `a%2Bb` |

`%252B` trở thành `%2B` sau **một lần** percent-decode; nếu decode lần thứ hai mới thành `+`. Giải mã lặp không kiểm soát có thể gây sai lệch chữ ký, định tuyến hoặc kiểm tra dữ liệu đầu vào. Nguyên tắc là **mã hóa đúng một lần tại ranh giới xây request, giải mã theo hợp đồng ở ranh giới nhận request**.

### 4.4. Vì sao không giải mã toàn bộ query rồi mới tách trường?

Ví dụ query thô:

```text
filter=a%26b%3Dc&sort=asc
```

Nếu **percent-decode toàn chuỗi trước**, nó sẽ thành:

```text
filter=a&b=c&sort=asc
```

lúc này bộ tách bằng `&` có thể hiểu nhầm thành **ba trường**. Với một query theo quy ước form, cần xác định ranh giới cặp dựa trên biểu diễn thô (`&`, và dấu `=` đầu tiên của từng cặp), sau đó mới giải mã **tên và giá trị** riêng. Hoặc tốt nhất, dùng parser đáng tin cậy theo hợp đồng API thay vì viết parser tùy tiện.

## 5. Kịch bản thực tế: một API tìm kiếm và một endpoint đăng nhập

### 5.1. Tìm kiếm bằng query string

Client cần tìm `cà phê` theo tag `a+b`, trang 2:

```http
GET /v1/products?keyword=c%C3%A0%20ph%C3%AA&tag=a%2Bb&page=2 HTTP/1.1
Host: catalog.example.test
Accept: application/json
```

Yêu cầu có **query**. Nó không có body nên cũng không cần `Content-Type`. Một server nhận query có thể dùng bộ phân tích tham số quy ước form; nếu thế cách dùng `%20` và `%2B` trong ví dụ vẫn giữ đúng ý nghĩa.

Đối với đầu vào `tag=a+b`, viết thẳng `?tag=a+b` là nguy hiểm nếu framework ở server coi `+` là khoảng trắng: tag sẽ trở thành `a b`. Encode `+` thành `%2B` giải quyết xung đột.

### 5.2. Gửi body form-urlencoded

Giả sử endpoint nhận **body form** cho thao tác giả định tạo một bộ lọc được lưu trên server:

```http
POST /v1/saved-filters HTTP/1.1
Host: catalog.example.test
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
Accept: application/json

keyword=c%C3%A0+ph%C3%AA&tag=a%2Bb&page=2
```

Ở đây `+` giữa hai từ mang nghĩa khoảng trắng theo form decoding. Nếu server yêu cầu JSON thay vì body form, phải thay `Content-Type` và cấu trúc body cho đúng; việc endpoint sử dụng POST **không có nghĩa** body đương nhiên là form-urlencoded.

### 5.3. Query và form body có thể cùng tồn tại

```http
POST /v1/search?mode=advanced HTTP/1.1
Host: catalog.example.test
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

keyword=java+http&size=20
```

Trong ví dụ, `mode=advanced` ở **query**, còn `keyword` và `size` nằm trong **body**. Không nên tự gộp hai nguồn thành một map duy nhất. Một số server/framework hợp nhất parameter map từ query và form body; khi tên khóa trùng nhau, quy tắc ưu tiên không đồng nhất. API nên công bố rõ nguồn của mỗi trường và quy tắc trùng tên.

## 6. Java JDK: hiểu đúng URLEncoder và URLDecoder

Tên `java.net.URLEncoder` dễ khiến người dùng tưởng đây là “bộ mã hóa URI hoàn chỉnh”. Thực tế, nó mã hóa dữ liệu theo quy tắc **HTML form / `application/x-www-form-urlencoded`**. Nó **không** nên được áp dụng cho cả URL hoặc path:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String value = "a+b c";
String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);

System.out.println(encoded); // a%2Bb+c
```

Nếu dùng kết quả trên làm query value, điều đó đúng khi server chấp nhận **quy ước form-style query**. Nếu API cần percent-encoding theo URI với khoảng trắng `%20` hoặc một cách canonicalization cụ thể (ví dụ để ký request), phải sử dụng builder/encoder đúng quy tắc đó. Không dùng một phương thức encode duy nhất cho **path segment, query, host và body**.

### 6.1. Tạo body form đúng bằng JDK HttpClient

Đoạn mã Java 11+ dưới đây tạo **form body** mà không nối thủ công các giá trị chưa mã hóa. Danh sách cặp cho phép lặp tên trường và giữ thứ tự khi cần.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class FormPostExample {
    private static String formEncode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private static String encodeFields(
            List<Map.Entry<String, String>> fields) {
        return fields.stream()
                .map(field ->
                        formEncode(field.getKey())
                        + "="
                        + formEncode(field.getValue()))
                .collect(Collectors.joining("&"));
    }

    public static void main(String[] args) throws Exception {
        List<Map.Entry<String, String>> fields = List.of(
                Map.entry("keyword", "cà phê"),
                Map.entry("tag", "a+b"),
                Map.entry("tag", "sale&new"));

        String body = encodeFields(fields);
        // keyword=c%C3%A0+ph%C3%AA&tag=a%2Bb&tag=sale%26new

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://catalog.example.test/v1/saved-filters"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Content-Type",
                        "application/x-www-form-urlencoded; charset=UTF-8")
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        // Ví dụ minh họa, chỉ gửi nếu endpoint thực sự tồn tại
        // và đã có thông tin xác thực/chính sách lỗi phù hợp:
        // HttpResponse<String> response = client.send(
        //         request, HttpResponse.BodyHandlers.ofString());
    }
}
```

Trong ứng dụng thực, tái sử dụng `HttpClient` qua nhiều request, quản lý xác thực, quan sát, status, timeout và retry theo hợp đồng. Không log body có chứa mật khẩu hoặc token. Ví dụ trên dùng endpoint giả, không thực hiện kết nối thật.

### 6.2. URLDecoder không phải bộ giải mã query tổng quát

```java
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

System.out.println(URLDecoder.decode(
        "a+b", StandardCharsets.UTF_8));    // "a b"

System.out.println(URLDecoder.decode(
        "a%2Bb", StandardCharsets.UTF_8));  // "a+b"
```

`URLDecoder` phù hợp khi bạn **biết chắc** dữ liệu đang theo quy tắc form-urlencoded. Nó chuyển `+` thành khoảng trắng. Trái lại, `java.net.URI` giữ nghĩa cú pháp URI:

```java
import java.net.URI;

URI uri = URI.create("https://api.example.test/search?q=a+b");

System.out.println(uri.getRawQuery()); // q=a+b
System.out.println(uri.getQuery());    // q=a+b (không đổi + thành space)
```

`getQuery()` giải mã percent escapes theo xử lý của `URI` nhưng **không** tự giải mã `+` như HTML form. `getRawQuery()` giữ nguyên biểu diễn percent-encoded — hữu ích khi cần so sánh ký tự thô hoặc chuẩn hóa chữ ký. Dùng sai decoder cho query do bên khác tạo có thể làm thay đổi giá trị dữ liệu.

### 6.3. Lỗi tạo URL thường gặp

Đoạn sau sai khi `keyword` là đầu vào chưa mã hóa:

```java
String keyword = "tea&coffee#sale";
String unsafe = "https://api.example.test/search?q=" + keyword;
// & có thể bị hiểu thành ranh giới tham số.
// # có thể bị hiểu thành fragment thay vì dữ liệu query.
```

Tương tự, cách sau cũng sai về mục đích:

```java
String wrong = URLEncoder.encode(
        "https://api.example.test/search?q=red shoes",
        StandardCharsets.UTF_8);
// Mã hóa cả dấu : / ? = và làm hỏng cấu trúc URI.
```

Giải pháp là để URI builder **mã hóa riêng** thành phần/path/query value theo ngữ nghĩa của nó. Đừng để dữ liệu do người dùng cung cấp được nối trực tiếp vào query, path, host hoặc scheme.

## 7. Cách tạo query và form body bằng Spring RestClient/WebClient

Ở dự án Spring, dùng URI builder cho query và HTTP message converter/codec cho form body để giảm lỗi escaping và bảo trì.

### 7.1. Tạo URI query bằng UriComponentsBuilder

Ví dụ Spring Web dùng template variables và **mã hóa giá trị biến chặt chẽ**:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

String keyword = "a+b c";

URI uri = UriComponentsBuilder
        .fromUriString("https://catalog.example.test")
        .path("/v1/products")
        .queryParam("keyword", "{keyword}")
        .queryParam("page", 2)
        .encode()
        .buildAndExpand(Map.of("keyword", keyword))
        .toUri();

System.out.println(uri);
// https://catalog.example.test/v1/products?keyword=a%2Bb%20c&page=2
```

Thứ tự `encode()` **trước** `buildAndExpand()` quan trọng trong trường hợp này: cách mã hóa biến từ template có thể khác cách mã hóa một query đã được ghép sẵn. Đừng truyền sẵn chuỗi `a%2Bb%20c` như một **giá trị thô** vào builder rồi lại encode; điều đó có thể khiến `%` thành `%25` và tạo double-encoding.

Khi API yêu cầu thứ tự query cố định hay chữ ký đặc biệt, bạn phải áp dụng đúng quy trình canonicalization của API; builder mặc định không tự chứng minh chuỗi ký là đúng.

### 7.2. RestClient gửi body form

```java
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

RestClient rest = RestClient.create("https://catalog.example.test");

MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("keyword", "cà phê");
form.add("tag", "a+b");
form.add("tag", "sale&new");

// Minh họa cấu trúc API; cần endpoint/auth đúng mới gửi thực tế:
// String response = rest.post()
//         .uri("/v1/saved-filters")
//         .contentType(MediaType.APPLICATION_FORM_URLENCODED)
//         .body(form)
//         .retrieve()
//         .body(String.class);
```

`MultiValueMap` cho phép tên trường lặp. Spring sử dụng HTTP message converter phù hợp với media type để tạo body form; **đừng tự percent-encode trước** rồi lại đưa vào `MultiValueMap`, vì converter sẽ mã hóa lại.

### 7.3. WebClient gửi body form

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.create("https://catalog.example.test");

Mono<String> result = webClient.post()
        .uri("/v1/saved-filters")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData("keyword", "cà phê")
                .with("tag", "a+b")
                .with("tag", "sale&new"))
        .retrieve()
        .bodyToMono(String.class);

// Chỉ thực thi khi có subscription.
// Cần cấu hình auth, timeout và xử lý lỗi nếu triển khai thực tế.
```

Lưu ý `BodyInserters.fromFormData` và form converter xử lý cặp tên–giá trị **chưa mã hóa**. Không gửi chuỗi JSON rồi gắn nhãn `application/x-www-form-urlencoded`, và không gửi form body khi hợp đồng API yêu cầu JSON. `Mono` là kết quả bất đồng bộ cần được subscribe trong luồng xử lý thích hợp.

### 7.4. Cần kiểm tra những gì khi chuyển thư viện?

| Hành vi | Câu hỏi đối chiếu |
| --- | --- |
| URI builder | Có escape đúng `+`, `&`, `=`, `#`, Unicode và dữ liệu đã percent-encoded không? |
| Duplicate params | Có giữ được `tag=a&tag=b` hay vô tình mất một giá trị khi dùng map một giá trị? |
| Form body | Converter có tạo `+` cho space và `%2B` cho dấu cộng thực không? |
| Charset | Client gửi UTF-8 hay charset khác; server giải mã cùng quy tắc không? |
| Content-Type | Form body có media type đúng; query-only request có bị gắn Content-Type vô nghĩa không? |
| Error mapping | `400` do parse query khác với `415 Unsupported Media Type` hoặc `422` do body không khớp schema thế nào? |
| Redirect | Có làm lộ query hoặc body nhạy cảm khi chuyển hướng; policy của HTTP client là gì? |
| Trace/log | Có ghi query và body an toàn, che token/password/PII không? |

## 8. Trường hợp biên và nguyên tắc tương tác với server

### 8.1. Nhiều giá trị, rỗng, vắng mặt

Các chuỗi sau không nhất thiết có cùng ý nghĩa:

```text
/search
/search?q
/search?q=
/search?q=&q=java
/search?q=java&q=http
```

Cần biết server xử lý **vắng mặt**, **không có dấu bằng**, **giá trị rỗng**, **nhiều giá trị** và **thứ tự** ra sao. Với form-urlencoded, một số parser quy ước `q` tương đương `q=`, nhưng điều đó không thể áp đặt lên mọi API. Chọn cấu trúc dữ liệu giữ được duplicate key khi hợp đồng cho phép chúng.

### 8.2. Unicode, charset và normalization

Hai chuỗi trông giống nhau có thể có cách biểu diễn Unicode khác nhau (ví dụ ký tự có dấu dạng ghép so với ký tự dựng sẵn). Percent-encoding dựa trên byte nên hai cách biểu diễn có thể tạo URI khác. Khi API ký request hoặc so sánh chuỗi chính xác, hãy thống nhất **charset** và **normalization** giữa hai bên. Không tự ý chuẩn hóa lại sau khi đã tính chữ ký.

Đối với `application/x-www-form-urlencoded`, nên nêu rõ UTF-8 trong hợp đồng API và kiểm thử bằng dữ liệu không phải ASCII, thay vì chỉ thử tiếng Anh. Trong môi trường browser/form cũ, charset có thể khác và phải tuân thủ đặc tả của endpoint.

### 8.3. URI query không phải nơi lưu bí mật

Dù dùng HTTPS, **query string thường xuất hiện trong access log, tracing, browser history, analytics, proxy logs, URL được chia sẻ và đôi khi header Referer**. Bởi vậy:

- Không đặt mật khẩu, bearer token, khóa API hoặc mã xác thực nhạy cảm vào query trừ khi giao thức bắt buộc, có biện pháp giảm rủi ro phù hợp và chấp nhận được.
- Chỉ dùng body form chứa bí mật **khi API yêu cầu**, luôn qua HTTPS và che dữ liệu trong log, traces, exception, telemetry; body cũng không tự nhiên “an toàn tuyệt đối”.
- Cấu hình log redaction cho tên trường nhạy cảm ở **cả query và form body**. Không dựa vào việc dùng POST để tự cho rằng dữ liệu đã kín.
- Không lấy host/base URL tùy ý từ dữ liệu người dùng mà không có chính sách allowlist, vì có thể gây **SSRF** khi HTTP client gọi địa chỉ ngoài ý muốn.

### 8.4. Không nhầm form-urlencoded với multipart/form-data

Một HTML form có thể gửi text fields dưới dạng `application/x-www-form-urlencoded`. Nhưng khi upload file, API thường yêu cầu `multipart/form-data` với boundary và từng part riêng; body và cách mã hóa khác. Không dùng `URLEncoder` cho toàn bộ bytes của file. Cũng không dùng `Content-Type: application/json` cho một body `key=value&...` trừ khi endpoint có hợp đồng kỳ lạ được xác minh rõ ràng.

### 8.5. Giới hạn độ dài và cache

HTTP không đặt một kích thước URI tối đa chung cho mọi triển khai, nhưng browser, gateway, reverse proxy và server có thể có giới hạn thực tế; query quá dài có thể gặp `414 URI Too Long` hoặc lỗi giới hạn khác. Với bộ lọc lớn, cân nhắc endpoint body theo hợp đồng, không ép dữ liệu khổng lồ vào query.

GET có query vẫn có thể được cache tùy header và chính sách cache. Sự khác biệt nhỏ giữa `+` và `%20` hoặc thứ tự tham số có thể dẫn đến cache key khác nhau ở một số hạ tầng; đừng giả định mọi cache chuẩn hóa URI giống nhau.

## 9. Thiết kế kiểm thử để bắt lỗi mã hóa trước production

Bài kiểm thử tốt phải quan sát được **request nhận tại server test**, không chỉ chuỗi mà client *dự định* gửi. Có thể dùng WireMock, OkHttp MockWebServer, Java `HttpServer` hoặc một HTTP test server cục bộ; với Spring có thể bổ sung test ở lớp converter/codec.

### 9.1. Ma trận test quan trọng

| Ca kiểm thử | Input | Điều cần xác minh tại server test |
| --- | --- | --- |
| Space trong query value | `red shoes` | Query gửi có mã hóa hợp lệ; server nhận đúng `red shoes` theo quy ước đã chọn |
| Dấu `+` thật | `a+b` | Server nhận `a+b`, không phải `a b` |
| Ký tự phân tách | `a&b=c` | Vẫn là **một** giá trị, không sinh thêm parameter |
| Dấu `#` | `sale#2026` | `#` ở dạng `%23` trong giá trị; không mất phần sau vì fragment |
| Unicode UTF-8 | `cà phê` | Byte UTF-8 và giá trị server giải mã đúng |
| Duplicate key | `tag=a` và `tag=b` | Hai giá trị được giữ theo hợp đồng |
| Missing vs empty | vắng `q`, `q` và `q=` | Kết quả phân biệt/chuẩn hóa theo hợp đồng |
| Form body space | `red shoes` | Body chứa `red+shoes` khi dùng form encoding UTF-8 |
| Form body plus | `a+b` | Body chứa `a%2Bb` |
| Body media type | Dữ liệu form | `Content-Type` là `application/x-www-form-urlencoded`, không phải JSON |
| Double-encoding | Giá trị gốc chứa `%2B` theo nghĩa ký tự | Server nhận đúng chuỗi cần gửi, không decode hai lần |
| Kết hợp query + body | `mode=advanced` + trường form | Server xử lý đúng **hai nguồn**; không mất tham số |
| Đầu vào sai percent escape | `%` hoặc `%GG` do bên ngoài gửi | Server từ chối/chuẩn hóa theo policy; không crash hoặc giải mã lặp không kiểm soát |
| Kiểm thử logging | Token/password trong payload test | Log/traces không làm lộ giá trị nhạy cảm |

Để kiểm thử form, hãy đối chiếu **raw body bytes** và kết quả parser. Chỉ kiểm tra object đã parse có thể bỏ qua lỗi kép giữa các tầng: ví dụ một client mã hóa sai nhưng mock server tự chuẩn hóa giống client khiến test vô tình pass.

### 9.2. Ví dụ test giá trị mã hóa bằng JDK

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class FormEncodingTest {
    @Test
    void encodeSpacePlusAndUtf8() {
        assertEquals("red+shoes",
                URLEncoder.encode("red shoes", StandardCharsets.UTF_8));
        assertEquals("a%2Bb",
                URLEncoder.encode("a+b", StandardCharsets.UTF_8));
        assertEquals("c%C3%A0+ph%C3%AA",
                URLEncoder.encode("cà phê", StandardCharsets.UTF_8));
        assertEquals("a%26b%3Dc",
                URLEncoder.encode("a&b=c", StandardCharsets.UTF_8));
    }
}
```

Test này xác nhận **hành vi của form encoder**, chưa chứng minh request của HTTP client thực sự được gửi đúng: cần thêm kiểm thử tích hợp có server test nhận request. Khi test với Spring, tránh chỉ mock phương thức gọi mà bỏ qua URI builder hoặc message converter thực tế.

### 9.3. Bài tập thực hành: tìm lỗi trong request

Đầu vào người dùng:

```text
search = "c++ cơ bản"
category = "A&B"
```

Lập trình viên xây request:

```java
String url = "https://catalog.example.test/search"
        + "?q=" + search
        + "&category=" + category;
```

**Câu hỏi:**

1. Chuỗi trên có thể hỏng ở những ký tự nào và vì sao?
2. Nếu API áp dụng form-style query decoding, giá trị `q` nào được nhận khi gửi `q=c+++cơ+bản` mà không escape dấu cộng gốc?
3. Hãy viết URI bằng builder với template variables để giữ nguyên `c++ cơ bản` và `A&B`.
4. Nếu chuyển endpoint sang `POST /search` với body `application/x-www-form-urlencoded`, body UTF-8 đúng là gì?
5. Thêm kiểm thử xác nhận hai giá trị được giải mã chính xác và không sinh thêm tham số ngoài ý muốn.

**Đáp án tham khảo:** Ký tự `+`, khoảng trắng, Unicode và `&` đều cần xử lý đúng. Trong query theo form-style, dấu `+` không escape bị giải mã thành khoảng trắng, nên giá trị nhận sai. Với body form UTF-8, kết quả:

```text
q=c%2B%2B+c%C6%A1+b%E1%BA%A3n&category=A%26B
```

Trong đó `ơ` → `%C6%A1` và `ả` → `%E1%BA%A3` theo UTF-8. Với query có thể dùng `%20` thay `+` cho khoảng trắng nếu builder áp dụng URI-template encoding chặt; **`+` có nghĩa dữ liệu** thì phải đưa thành `%2B` để tránh nhầm với form decoder.

## 10. Checklist khi xây URI và gửi form

- [ ] Phân biệt **vị trí query trong URI** và **định dạng form của body**.
- [ ] Xem hợp đồng endpoint để biết query dùng quy ước phân tích nào, có hỗ trợ tên trùng nhau, giá trị rỗng và thứ tự không.
- [ ] Dùng URI builder cho path/query; mã hóa **từng giá trị**, không encode toàn URL và không nối dữ liệu chưa escape.
- [ ] Giữ nguyên dấu `+` của dữ liệu bằng `%2B` khi bên nhận có thể dùng form-style decoding; mã hóa khoảng trắng phù hợp quy ước.
- [ ] Dùng `application/x-www-form-urlencoded` cùng `Content-Type` đúng khi **body** thực sự là form; dùng form converter/codec thay vì tự pre-encode rồi lại mã hóa lần nữa.
- [ ] Thống nhất UTF-8 và thử ký tự có dấu, dấu `&`, `=`, `#`, `%` và Unicode ngoài ASCII.
- [ ] Không giải mã lặp hoặc decode toàn query trước khi tách các cặp.
- [ ] Không để bí mật trong query, URL log, form body log hay traces; kiểm tra quy tắc redirect và giới hạn kích thước URI.
- [ ] Kiểm thử request HTTP thật ở server test, đặc biệt form bytes, query raw và kết quả parser.
- [ ] Nếu dùng chữ ký request, tuân thủ đúng canonicalization mà API quy định thay vì tin mặc định của một encoder bất kỳ.

**Ghi nhớ:** Query string trả lời **“dữ liệu nằm ở đâu trong URI?”**; `application/x-www-form-urlencoded` trả lời **“các trường được chuyển thành chuỗi byte bằng cách nào?”**. HTML form GET có thể dùng cùng thuật toán form để tạo query, còn POST có thể gửi body form. Một HTTP client tin cậy phải kiểm soát cả **thành phần URI**, **định dạng body** và **quy ước giải mã của server**, nhất là với khoảng trắng, dấu cộng, Unicode và dữ liệu nhạy cảm.
