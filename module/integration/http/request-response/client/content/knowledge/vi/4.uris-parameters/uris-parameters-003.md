# Query parameter, giá trị lặp, danh sách và giá trị vắng mặt

Một truy vấn tưởng như đơn giản như “tìm đơn hàng có nhiều trạng thái, có thể có nhãn và có thể lọc theo từ khóa” đặt ra hàng loạt câu hỏi: gửi nhiều trạng thái bằng một tham số hay lặp lại tên tham số? Danh sách trống có giống tham số vắng mặt không? Khoảng trắng, dấu cộng và dấu phẩy phải được mã hóa thế nào? Nếu client và server hiểu khác nhau, request vẫn có thể nhận mã HTTP `200` nhưng trả dữ liệu sai.

Đây là bài thuộc chương **URI và tham số** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, tập trung vào cách thiết kế HTTP client tin cậy khi gửi query parameter. Các quy tắc được áp dụng trong thực hành với **JDK `HttpClient`, Spring `RestClient` và `WebClient`**, cũng như khi xử lý lỗi, xác thực, timeout, retry, kết nối, quan sát và kiểm thử tích hợp dịch vụ.

## 1. Query parameter nằm ở đâu trong URI?

URI HTTP thường có cấu trúc:

```text
https://api.partner.example/v1/orders?status=PAID&status=SHIPPED&page=1#details
|___scheme___| |____authority_____| |__path__| |________query_________| |_fragment_|
```

- Phần **query** bắt đầu sau `?` và kết thúc trước `#` (nếu có). Trong ví dụ, chuỗi query là `status=PAID&status=SHIPPED&page=1`.
- **Fragment** (ví dụ `#details`) là thành phần URI dành cho client; nó **không được gửi trong HTTP request target** tới server.
- Trên thực tế nhiều API dùng cặp `name=value`, phân cách bằng `&`. Đây là **quy ước ứng dụng rất phổ biến** để biểu diễn tham số; cú pháp URI tổng quát không tự định nghĩa ý nghĩa nghiệp vụ của từng cặp.
- Query thường dùng cho tìm kiếm, lọc, phân trang và sắp xếp. Việc đặt một tham số trong query hay body phải theo hợp đồng API; không phải mọi thao tác tìm kiếm đều bắt buộc dùng `GET`.

Ví dụ:

```http
GET /v1/orders?status=PAID&status=SHIPPED&page=1 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

Đọc theo quy ước của API này, request truy vấn trang 1 và chọn hai trạng thái. Tuy nhiên, **HTTP không quy định** rằng lặp `status` phải được hiểu như toán tử OR, giá trị đầu tiên, giá trị cuối cùng hay là lỗi. Điều đó phải do hợp đồng giữa client và server thống nhất.

## 2. Một tên tham số có thể xuất hiện nhiều lần

Một query không nhất thiết là `Map<String, String>`. Hãy xem:

```text
?tag=java&tag=spring&tag=cloud
```

Cấu trúc này chứa **ba cặp tên–giá trị**, cùng tên `tag` theo đúng thứ tự xuất hiện. Nếu lưu bằng `Map<String, String>`, một hoặc hai giá trị có thể bị ghi đè. Khi cần giữ nhiều giá trị và thứ tự, hãy dùng danh sách các cặp hoặc cấu trúc đa giá trị như `MultiValueMap<String, String>`.

```mermaid
flowchart LR
    A["Query thô<br/>tag=java&tag=spring&tag=cloud"] --> B["Danh sách cặp<br/>(tag, java)<br/>(tag, spring)<br/>(tag, cloud)"]
    B --> C["Lược đồ đa giá trị<br/>tag → [java, spring, cloud]"]
    B -. "Ép sang Map một giá trị" .-> D["Có thể mất giá trị<br/>hoặc mất thứ tự"]
```

### Các cách biểu diễn danh sách phổ biến

| Cách truyền | Ví dụ | Điều kiện để dùng đúng |
| --- | --- | --- |
| **Lặp tên** | `?tag=java&tag=spring` | API quy định mỗi lần xuất hiện là một phần tử; thường tương ứng kiểu OpenAPI `style: form, explode: true` |
| **Phân cách bằng dấu phẩy** | `?tag=java,spring` | API quy định cách tách phần tử và cách xử lý giá trị thực chứa dấu phẩy; thường tương ứng OpenAPI `style: form, explode: false` |
| **Tên có ngoặc vuông** | `?tag%5B%5D=java&tag%5B%5D=spring` | Backend chấp nhận tên tham số `tag[]`; đây là quy ước của một số framework, **không phải biểu diễn bắt buộc của HTTP** |
| **JSON trong một giá trị** | `?tag=%5B%22java%22%2C%22spring%22%5D` | API yêu cầu chuỗi JSON; phải encode toàn bộ giá trị theo quy tắc query |
| **Nhiều tham số mang vị trí** | `?tag%5B0%5D=java&tag%5B1%5D=spring` | API định nghĩa cú pháp ngoặc, chỉ số và quy tắc giới hạn phần tử; ví dụ đã percent-encode dấu ngoặc trong tên |

OpenAPI còn có các kiểu serialization như `spaceDelimited` và `pipeDelimited` cho một số trường hợp. Không nên suy ra kiểu serialization chỉ từ DTO kiểu `List<String>`. **Chọn cách gửi theo schema/hợp đồng của endpoint**, bao gồm cả `style`, `explode` và cách xử lý phần tử rỗng.

**Ví dụ thực tế:** Một API tìm hàng hóa quy định `color` được truyền lặp:

```text
GET /products?color=red&color=blue
```

API có thể hiểu “màu đỏ **hoặc** xanh”. Một API khác lại có thể hiểu giao của hai điều kiện, chỉ chọn giá trị đầu tiên hoặc từ chối duplicate. Client không có quyền tự mặc định OR hay AND. Với tham số sắp xếp như `sort=price,asc&sort=createdAt,desc`, **thứ tự xuất hiện** thậm chí có thể quyết định thứ tự ưu tiên sắp xếp.

### Giá trị lặp có trùng nhau thì sao?

```text
?tag=java&tag=java
```

Đây là **hai lần xuất hiện cùng giá trị**, không tự động trở thành một phần tử duy nhất. Chỉ được deduplicate nếu hợp đồng cho phép. Với một số API, thứ tự và số lần xuất hiện có ý nghĩa, ví dụ điều kiện sắp xếp, các bước xử lý hoặc chữ ký request.

## 3. Vắng mặt, rỗng, `null` và danh sách rỗng là các trường hợp khác nhau

Đây là nguồn lỗi thường gặp nhất khi code chuyển đổi từ `Optional`, `null`, list hoặc form sang query.

| Cách biểu diễn | Trạng thái ở mức chuỗi query | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| `/orders` | Không xuất hiện `tag` | Có thể là “không áp dụng bộ lọc tag”, “dùng mặc định” hoặc lỗi thiếu tham số |
| `/orders?tag` | Có tên `tag` nhưng **không có dấu `=`** | Có thể được coi là cờ hiện diện hoặc chuỗi rỗng, tùy parser/API |
| `/orders?tag=` | Có `tag` với **giá trị rỗng** | Có thể là tìm tag rỗng, xóa bộ lọc hoặc validation error |
| `/orders?tag=null` | Có `tag` với chuỗi **bốn ký tự `null`** | Không phải `null` của Java/JSON; chỉ có ý nghĩa đặc biệt nếu API quy định |
| `/orders?tag=%20` | Có `tag` với một dấu cách được encode | Khác chuỗi rỗng trừ khi server trim hoặc chuẩn hóa |
| `/orders?tag=&tag=java` | Có hai phần tử: rỗng và `java` | Không đương nhiên giống chỉ gửi `tag=java` |

**Vắng mặt** là thuộc tính của toàn bộ query: không có cặp nào mang tên đó. **Rỗng** là có cặp với giá trị là chuỗi dài 0 ký tự. `null` trong ngôn ngữ lập trình cần được chuyển thành một trong các hình thức biểu diễn theo **hợp đồng**. HTTP không có token query mang ý nghĩa `null` phổ quát.

### Bộ lọc không bắt buộc

Giả sử endpoint cho phép lọc theo `keyword`:

- Nếu người dùng **không chọn bộ lọc**, ứng dụng **bỏ hẳn** `keyword` khỏi query.
- Nếu người dùng **nhập chuỗi rỗng**, ứng dụng cần quy định: có gửi `keyword=` hay coi như không chọn? Không tự gộp hai trường hợp khi nghiệp vụ phân biệt chúng.
- Nếu người dùng nhập văn bản `null`, phải gửi chuỗi này như dữ liệu thông thường, trừ khi API định nghĩa quy tắc riêng.

Với danh sách cũng tương tự:

| Đầu vào trong ứng dụng | Ví dụ hợp đồng hợp lý | Ghi chú |
| --- | --- | --- |
| `Optional.empty()` | Bỏ tham số | Không chỉ định lọc |
| `Optional.of("")` | `?keyword=` | Có giá trị rỗng một cách chủ ý |
| `List.of("PAID", "SHIPPED")` | `?status=PAID&status=SHIPPED` | Hợp đồng dùng tên lặp |
| `List.of()` | Bỏ `status` **nếu hợp đồng quy định** | Không thể suy ra từ kiểu Java rằng danh sách rỗng phải encode thế nào |
| `List.of("", "PAID")` | `?status=&status=PAID` | Có một phần tử rỗng và một phần tử khác |

**Điểm quan trọng:** với một bộ lọc, “không gửi filter” thường nghĩa là **không giới hạn kết quả**; trong khi “filter = tập rỗng” về mặt toán học có thể nghĩa là **không phần tử nào khớp**. Nếu hai ý nghĩa này quan trọng, API cần thiết kế biểu diễn riêng hoặc client xử lý đầu vào trước khi tạo request. Đừng dùng quy tắc “list rỗng → bỏ tham số” một cách máy móc.

### Flag không có giá trị

`?debug` và `?debug=` có thể được một số framework map thành cùng giá trị chuỗi rỗng; framework khác phân biệt sự hiện diện với giá trị. Hãy ghi rõ điều kiện “chỉ cần có tên” hay “`debug=true`” trong API contract, đặc biệt với cờ có ảnh hưởng bảo mật hoặc hành vi tốn tài nguyên.

## 4. Mã hóa query đúng trước khi gửi

Giá trị đầu vào có thể chứa khoảng trắng, Unicode, `&`, `=`, `+`, `#`, `?`, dấu phẩy và ký tự `%`. Nếu nối thẳng chuỗi, client rất dễ **vô tình tạo thêm tham số** hoặc thay đổi dữ liệu.

Ví dụ người dùng tìm văn bản:

```text
C++ & Java
```

Giá trị an toàn trong query dùng phần trăm mã hóa theo UTF-8 có thể là:

```text
?q=C%2B%2B%20%26%20Java
```

Nếu nối `?q=C++ & Java`, dấu `&` có thể bị hiểu là dấu phân cách, và `+` có thể bị giải mã thành khoảng trắng trong các hệ thống dùng quy tắc form.

| Dữ liệu gốc | Ví dụ dạng encode của một query **value** | Vì sao cần quan tâm |
| --- | --- | --- |
| `a b` | `a%20b` | Khoảng trắng |
| `a+b` | `a%2Bb` | Dấu cộng mang nghĩa dữ liệu |
| `a&b` | `a%26b` | `&` thường phân tách tham số |
| `x=y` | `x%3Dy` | `=` thường ngăn cách tên/giá trị |
| `a#b` | `a%23b` | `#` bắt đầu fragment trong URI |
| `a%b` | `a%25b` | `%` bắt đầu percent-encoded triplet |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | UTF-8 cho ký tự Unicode |

### RFC 3986 và `application/x-www-form-urlencoded` không hoàn toàn giống nhau

`java.net.URLEncoder` được thiết kế cho quy tắc **form encoding**: nó mã hóa khoảng trắng thành `+`. Trong nhiều parser form/query, `+` được giải mã thành khoảng trắng. Ở cấp URI theo RFC 3986, dấu `+` **không tự có nghĩa khoảng trắng**. Vì vậy:

- `q=a%20b` biểu diễn khoảng trắng theo percent encoding của URI.
- `q=a+b` thường được parser dạng form hiểu là `a b`, nhưng parser URI thuần có thể coi dấu `+` là ký tự cộng.
- `q=a%2Bb` biểu diễn **dấu cộng thật** theo cả hai cách hiểu thông dụng.

Đừng khẳng định hai kiểu encode có thể hoán đổi trong mọi API. Hãy xem hợp đồng server và dùng một phương pháp encode nhất quán trên toàn bộ đường truyền, nhất là khi request được ký HMAC hoặc qua gateway/caching proxy.

**Quy tắc thực hành:**

1. Lưu dữ liệu ở dạng **chưa encode** trong ứng dụng.
2. Dùng URI builder hoặc encoder dành cho **từng tên/giá trị** tại thời điểm dựng query; không encode cả URL thành một chuỗi giá trị.
3. Không encode lần hai một giá trị đã encode sẵn: chuỗi `%2B` nếu tiếp tục encode sẽ thành `%252B`, lúc giải mã một lần chỉ còn văn bản `%2B`.
4. Không xây query bằng phép nối giá trị đầu vào vào `?name=...` hoặc `&name=...`.
5. Kiểm thử **raw query** thực phát ra, không chỉ DTO hoặc URL đã được in ra ở dạng decoded.

## 5. Ví dụ JDK `HttpClient`: giữ giá trị lặp và encode đúng

JDK `HttpClient` gửi request tới một `URI`; nó không tự cung cấp DSL chuyên biệt để xây bộ lọc nhiều giá trị như các REST client cấp cao. Dưới đây là ví dụ Java 11+ dùng **danh sách cặp** để bảo toàn giá trị lặp và thứ tự, sau đó tạo `HttpRequest`:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class OrdersQueryExample {
    private static String encodeComponent(String value) {
        // URLEncoder là form encoder; chuyển dấu cách '+' sang '%20'
        // và giữ '~' theo tập ký tự unreserved của RFC 3986.
        return URLEncoder.encode(value, StandardCharsets.UTF_8)
            .replace("+", "%20")
            .replace("%7E", "~");
    }

    static URI createOrdersUri() {
        // List các cặp giữ cả thứ tự lẫn tên tham số lặp.
        List<Map.Entry<String, String>> params = List.of(
            Map.entry("status", "PAID"),
            Map.entry("status", "SHIPPED"),
            Map.entry("q", "C++ & Java"),
            Map.entry("tag", ""), // Gửi tag= (giá trị rỗng chủ ý).
            Map.entry("page", "1")
        );

        String query = params.stream()
            .map(p -> encodeComponent(p.getKey())
                + "=" + encodeComponent(p.getValue()))
            .collect(Collectors.joining("&"));

        return URI.create(
            "https://api.partner.example/v1/orders?" + query);
    }

    public static void main(String[] args) {
        URI uri = createOrdersUri();
        String expected =
            "status=PAID&status=SHIPPED"
            + "&q=C%2B%2B%20%26%20Java&tag=&page=1";
        if (!expected.equals(uri.getRawQuery())) {
            throw new IllegalStateException("Unexpected query encoding");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();
        // Có thể gửi request bằng một HttpClient được tái sử dụng.
    }
}
```

**Giới hạn ví dụ:** đây là encoder cho tên/giá trị khi dựng các cặp query theo URI percent encoding, không phải giải pháp cho mọi kiểu serialization. Nếu đối tác yêu cầu `application/x-www-form-urlencoded` với khoảng trắng dạng `+`, hoặc yêu cầu canonicalization để ký request, phải dùng đúng quy tắc của đối tác. `Map.entry` không chấp nhận `null`; đó là lời nhắc tốt để quyết định “vắng mặt”, “rỗng” hoặc “giá trị thật” **trước khi dựng danh sách**, thay vì để `null` lọt vào bộ tạo URI.

`URI.getRawQuery()` trả chuỗi query còn percent encoding; `URI.getQuery()` trả chuỗi đã giải mã percent encoding. Khi test wire format hoặc tạo chữ ký, cần chọn đúng dạng theo hợp đồng; không tự giả định mọi server giải mã `+` giống `URI` của Java.

## 6. Ví dụ Spring `RestClient` và `WebClient`

Trong Spring, `UriBuilder` giúp thêm tham số và biến URI mà không phải tự nối `?`, `&` hay `=`. Khi có đầu vào người dùng, nên dùng **URI template variable** để dữ liệu được encode theo cấu hình `UriBuilderFactory`.

### Spring `RestClient`

```java
import java.util.Map;
import org.springframework.web.client.RestClient;

// OrderPage là DTO của ứng dụng; ví dụ dùng Spring Framework 6.1+.
RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

String userQuery = "C++ & Java";
OrderPage page = restClient.get()
    .uri(builder -> builder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("q", "{keyword}")
        .queryParam("tag", "")
        .queryParam("page", 1)
        .build(Map.of("keyword", userQuery)))
    .retrieve()
    .body(OrderPage.class);
```

`queryParam("status", "PAID", "SHIPPED")` tạo nhiều giá trị có cùng tên theo URI builder; `queryParam("tag", "")` chủ ý biểu diễn một giá trị chuỗi rỗng. Trong cách dùng `DefaultUriBuilderFactory` với **encoding mode mặc định hiện đại `TEMPLATE_AND_VALUES`**, biến `{keyword}` được encode như dữ liệu khi mở rộng template. Nếu ứng dụng tùy biến encoding mode hoặc dùng builder khác, cần **test URI thực tế**, đặc biệt với dấu `+`, dấu `&` và phần trăm. Đừng vừa gọi encoder thủ công cho `userQuery`, vừa đưa giá trị đó vào template để encode thêm lần nữa.

### Spring `WebClient`

Với client reactive, cách dựng query có cùng ý tưởng:

```java
import java.util.Map;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

Mono<OrderPage> result = webClient.get()
    .uri(builder -> builder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("q", "{keyword}")
        .build(Map.of("keyword", "C++ & Java")))
    .retrieve()
    .bodyToMono(OrderPage.class);
```

`Mono<OrderPage>` mô tả kết quả bất đồng bộ của lời gọi; bản thân việc encode query **không phụ thuộc** đồng bộ hay reactive. Thời điểm request thực chạy, xử lý lỗi và timeout phụ thuộc cách subscribe vào luồng reactive cùng cấu hình HTTP transport.

### Chỉ thêm tham số khi dữ liệu thật sự hiện diện

Khi có `Optional<String>` hoặc danh sách tùy chọn, quy tắc cần thể hiện rõ ngay trong adapter:

```java
// Mã minh họa trong hàm dựng query của ứng dụng:
// keyword: Optional<String>
// statuses: List<String>
//
// 1) keyword.isEmpty()  -> không gọi queryParam("keyword", ...).
// 2) keyword.isPresent() -> gọi queryParam("keyword", "{keyword}")
//    rồi expand bằng giá trị raw, kể cả khi giá trị đó là "".
// 3) statuses == null hoặc statuses.isEmpty():
//    xử lý theo hợp đồng; không mặc định đồng nghĩa "không lọc".
// 4) statuses có phần tử -> thêm từng giá trị dưới cùng tên "status"
//    nếu API quy định kiểu repeated query parameter.
```

Đừng dựa vào hành vi của `queryParam("x", null)` hoặc truyền `Optional` trực tiếp mà không kiểm chứng: nhiều builder có thể biến thành tham số không có `=`, chuỗi văn bản hoặc cách biểu diễn khác mong muốn. **Nhánh “không có tham số” nên được viết tường minh.**

## 7. Thiết kế hợp đồng query giữa các hệ thống

Để hai phía không phải suy đoán, mỗi tham số nên có mô tả rõ:

| Quy tắc cần ghi trong API contract | Ví dụ quyết định |
| --- | --- |
| Tên và phân biệt chữ hoa/thường | Chỉ chấp nhận `status`, không coi `Status` là tên tương đương |
| Kiểu dữ liệu và định dạng | `page` là số nguyên không âm, `createdAfter` là timestamp ISO 8601/RFC 3339 |
| Kiểu serialization của danh sách | `status=PAID&status=SHIPPED` (repeated; có giữ thứ tự hay không) |
| Lặp tên trong tham số đơn | Từ chối `page=1&page=2` thay vì ngầm chọn một giá trị |
| Ý nghĩa vắng mặt và rỗng | Vắng `keyword` dùng mặc định; `keyword=` là chuỗi rỗng hoặc bị từ chối |
| Chuỗi `null` | Giá trị dữ liệu thông thường; không coi là null nếu không có quy định |
| Ký tự đặc biệt và charset | UTF-8, percent encoding cho giá trị raw, quy tắc dấu cộng |
| Giới hạn | Số phần tử tối đa, độ dài mỗi giá trị, độ dài URI và phân trang |
| Cách xử lý sai dữ liệu | Trả lỗi client phù hợp (thường `400`) với thông báo đủ rõ |

Ví dụ schema OpenAPI theo kiểu form/explode cho `status`, kèm phân biệt danh sách lặp:

```yaml
parameters:
  - in: query
    name: status
    required: false
    description: >
      Lặp tên status để lọc nhiều trạng thái. Không truyền status
      nghĩa là không áp dụng bộ lọc trạng thái.
    schema:
      type: array
      items:
        type: string
        enum: [PAID, SHIPPED, CANCELLED]
    style: form
    explode: true
```

Ví dụ này chỉ mô tả một hợp đồng **có thể lựa chọn**; chưa định nghĩa hết trường hợp danh sách rỗng, giá trị rỗng hoặc duplicate trùng nhau. Những trường hợp đó cần được ghi rõ thêm trong tài liệu endpoint và test hợp đồng. Không nên kỳ vọng mọi generator SDK/REST framework sẽ serialize trường hợp rìa giống nhau nếu schema chưa chặt chẽ.

### Rủi ro HTTP Parameter Pollution (HPP)

Giả sử một gateway kiểm tra `role=user&role=admin` bằng cách lấy **giá trị đầu**, còn backend lại lấy **giá trị cuối**. Hai tầng có thể đưa ra quyết định khác nhau cho cùng request. Đây là dạng bất nhất phân tích tham số, có thể dẫn đến lỗi bảo mật hoặc bỏ qua validation.

Các biện pháp thiết kế:

- Chỉ cho phép **giá trị lặp** ở những tham số được khai báo đa giá trị; với tham số đơn như `accountId`, `page`, `limit`, token hoặc trường điều khiển quyền, hãy định nghĩa và thực thi chính sách duplicate nhất quán (thường là **từ chối**).
- Bảo đảm gateway, WAF, framework và backend áp dụng cùng cách giải mã phần trăm, dấu `+`, tên tham số và logic lựa chọn giá trị.
- Không dùng kết quả đã ép về `Map<String, String>` để kiểm tra duplicate vì thông tin có thể đã bị mất.
- Tạo ca test với cả duplicate tên khác chữ hoa/thường, tham số rỗng và giá trị có percent encoding.

## 8. Liên hệ đến độ tin cậy của HTTP client

### 8.1. Xác thực và dữ liệu nhạy cảm

Query string có thể xuất hiện trong access log, trace, lịch sử trình duyệt, metric label, cache key hoặc URL được người dùng chia sẻ. HTTPS bảo vệ path/query **khi truyền trên kết nối TLS**, nhưng không ngăn việc lộ dữ liệu qua các nơi ghi nhận hoặc chia sẻ URL. Tránh đặt **Bearer token, API key, mật khẩu và thông tin cá nhân nhạy cảm** trong query nếu giao thức cho phép dùng header/body an toàn hơn.

Khi cần log để chẩn đoán, ưu tiên:

```text
method=GET
route=/v1/orders
query_keys=[status, q, page]
status_count=2
http_status=200
elapsed_ms=143
trace_id=<redacted-or-generated-id>
```

Không log toàn bộ giá trị raw của query tìm kiếm nếu chúng có thể chứa dữ liệu nhạy cảm. Tránh đưa query có độ đa dạng cao thành metric label, gây tăng cardinality.

### 8.2. Cache, chữ ký và thứ tự tham số

Với API dùng cache, `?tag=java&tag=spring` và `?tag=spring&tag=java` có thể mang cùng nghĩa nghiệp vụ nhưng vẫn được xem là **hai cache key** khác nhau, tùy proxy/CDN và quy tắc chuẩn hóa. Một số API coi thứ tự là quan trọng, nhất là danh sách điều kiện sắp xếp. **Không tự sort/deduplicate tham số** trước khi gửi nếu hợp đồng không bảo đảm điều đó hợp lệ.

Với chữ ký HMAC hoặc các cơ chế ký request, server có thể yêu cầu canonical query string chính xác về thứ tự, encode, dấu cách, ký tự hex và cách xử lý tên lặp. Một thay đổi nhỏ ở URI builder cũng có thể dẫn đến chữ ký không hợp lệ. Tái sử dụng **một hàm canonicalization đúng theo đặc tả của nhà cung cấp** cho tạo chữ ký, kiểm thử và retry.

### 8.3. Timeout, retry và tính nhất quán của request

Nếu request `GET /orders?status=PAID&status=SHIPPED` timeout, retry chỉ hữu ích khi client xây lại **đúng URI và bộ lọc** mong muốn. Không đổi thứ tự hoặc đánh rơi một giá trị lặp do chuyển thành `Map<String, String>` giữa các lần thử. Timeout không chứng minh server chưa xử lý; với các HTTP method có side effect, chính sách retry phải theo idempotency và hợp đồng của endpoint.

Nếu gateway trả `414 URI Too Long` do danh sách query lớn, client không nên retry vô hạn cùng URI. Hãy giới hạn số phần tử/độ dài, phân trang hoặc dùng một endpoint tìm kiếm nhận body theo **hợp đồng API**. HTTP không đặt một giới hạn độ dài URL duy nhất áp dụng cho mọi hệ thống; giới hạn thực tế đến từ client, proxy, gateway và server.

## 9. Kiểm thử những trường hợp dễ sai

Kiểm thử query là kiểm thử **request thực gửi tới HTTP server**, không chỉ kiểm tra một hàm trả DTO. Có thể dùng WireMock, MockWebServer hoặc HTTP server cục bộ để ghi nhận method, raw path, raw query và headers. Nên có cả test đối với server hoặc gateway thật trong môi trường kiểm thử để phát hiện khác biệt parser.

| Ca kiểm thử | Dữ liệu đầu vào | Điều cần xác minh |
| --- | --- | --- |
| Một giá trị | `status=PAID` | Tên/giá trị chính xác |
| Tên lặp | `status=PAID&status=SHIPPED` | Giữ đủ hai cặp, đúng kiểu serialization |
| Lặp trùng | `tag=java&tag=java` | Không bị deduplicate ngoài ý muốn |
| Thứ tự có ý nghĩa | `sort=price,asc&sort=time,desc` | Thứ tự được giữ nếu hợp đồng yêu cầu |
| Không có giá trị | Không truyền `keyword` | Không xuất hiện key trong query |
| Giá trị rỗng | `keyword=` | Vẫn có dấu `=` nếu hợp đồng phân biệt |
| Flag | `flag` so với `flag=` | Server xử lý đúng theo quy ước của API |
| Chuỗi `null` | `keyword=null` | Không bị hiểu ngầm là thiếu/null |
| Ký tự phân cách | `q=a%26b%3Dc` | Server nhận dữ liệu `a&b=c`, không thêm cặp |
| Dấu cộng | `q=C%2B%2B` | Server nhận `C++`, không phải `C  ` |
| Unicode | `q=c%C3%A0%20ph%C3%AA` | Giải mã đúng UTF-8 |
| Percent encode sẵn | Đầu vào raw `%2B` | Không vô tình giải mã trước hoặc encode hai lần |
| Danh sách rỗng | `List.of()` | Hành vi “không lọc”/“không kết quả” đúng hợp đồng |
| Tên không hợp lệ | `page=1&page=2` | Server áp dụng chính sách duplicate của tham số đơn |
| Dữ liệu quá dài | Hàng nghìn `id` | Client/gateway có giới hạn rõ, lỗi không retry vô hạn |
| Retry hoặc gateway | Request có key lặp và lỗi tạm thời | Các lần thử giữ đủ tham số, không rò rỉ credential |

### Ví dụ assertion đơn giản cho JDK `URI`

Với hàm `createOrdersUri()` ở phần trên:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class OrdersQueryExampleTest {
    @Test
    void preservesRepeatedValuesAndEncodesRawData() {
        String raw = OrdersQueryExample.createOrdersUri()
            .getRawQuery();

        assertEquals(
            "status=PAID&status=SHIPPED"
            + "&q=C%2B%2B%20%26%20Java&tag=&page=1",
            raw
        );
    }
}
```

Test này kiểm tra kết quả dựng URI ở phía client; nó **không thay thế** test tích hợp để xác nhận thư viện HTTP thực gửi query đúng và backend hiểu đúng. Đối với `RestClient`/`WebClient`, dùng stub kiểm tra raw request URI của các endpoint có biến URI template để phát hiện đổi encoding mode hoặc default khi nâng phiên bản.

### Tình huống thực hành

Một ứng dụng gửi:

```text
GET /v1/products?category=book&category=electronics&q=C%2B%2B%20%26%20Java
```

Hợp đồng ghi rõ `category` là bộ lọc OR đa giá trị, `q` là chuỗi tìm kiếm, bỏ `q` nghĩa là không tìm theo từ khóa.

1. Khi không chọn từ khóa, request đúng là gì? **Bỏ hoàn toàn `q`**, giữ `category` theo danh sách đã chọn.
2. Nếu người dùng chủ ý tìm chuỗi rỗng, có thể gửi gì? **`q=`** nếu hợp đồng cho phép và phân biệt chuỗi rỗng với vắng mặt.
3. Nếu đổi thành `category=book,electronics` thì có tương đương không? **Không chắc**; chỉ tương đương nếu API có công bố kiểu danh sách phân cách dấu phẩy.
4. Nếu backend nhận `q=C++%20%26%20Java`, có thể xảy ra điều gì? Parser dạng form có thể biến `++` thành hai khoảng trắng; phải encode dấu cộng thật thành `%2B`.
5. Nếu code chỉ lấy `Map<String, String>` thì rủi ro là gì? **Mất một giá trị `category`**, dẫn đến kết quả lọc sai dù HTTP status vẫn là `200`.

## 10. Checklist khi xây query parameter trong ứng dụng tích hợp

- [ ] Đọc đúng hợp đồng API về tên key, kiểu dữ liệu, số lần lặp và serialization của danh sách.
- [ ] Phân biệt vắng mặt, giá trị rỗng, cờ không có dấu `=`, chuỗi `null` và danh sách rỗng.
- [ ] Dùng cấu trúc có thể lưu **nhiều giá trị cùng tên**, không ép sớm về `Map<String, String>`.
- [ ] Mã hóa **từng tham số một lần** bằng UTF-8 theo quy tắc API; kiểm thử `+`, khoảng trắng, `&`, `=`, `#` và Unicode.
- [ ] Dùng URI builder/template variable của Spring hoặc encoder phù hợp của JDK; không nối dữ liệu người dùng vào query bằng chuỗi thuần.
- [ ] Làm rõ thứ tự phần tử, cách duplicate, giới hạn số lượng/độ dài và chính sách validation phía server/gateway.
- [ ] Không đưa credential hoặc thông tin nhạy cảm vào URL; giới hạn dữ liệu ghi log/metric.
- [ ] Kiểm thử **raw request URI**, parser của server, cache/chữ ký (nếu có) và khả năng giữ nguyên tham số qua retry.

**Ghi nhớ:** Query parameter là một phần của hợp đồng API, không chỉ là chuỗi sau `?`. Một HTTP client tin cậy phải **giữ đầy đủ giá trị lặp**, **biểu diễn chính xác trường hợp vắng mặt/rỗng**, **encode dữ liệu đúng một lần** và **xác minh URI thực gửi** để tránh lỗi tích hợp khó phát hiện.
