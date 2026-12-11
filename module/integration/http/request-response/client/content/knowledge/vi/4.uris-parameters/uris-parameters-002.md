# Phân biệt URI đã mã hóa với giá trị cần được mã hóa

Trong ứng dụng tích hợp dịch vụ, HTTP client thường đưa mã sản phẩm, từ khóa tìm kiếm, mã giao dịch hoặc bộ lọc vào đường dẫn và query của URI. Một lỗi rất dễ mắc là **truyền giá trị đã percent-encode vào API đang chờ giá trị gốc**, hoặc **đưa giá trị gốc vào vị trí cần một URI hoàn chỉnh, đã được mã hóa đúng cú pháp**. Request có thể vẫn đi qua mạng nhưng API đích nhận tham số khác mong muốn, trả `404`, kiểm tra chữ ký thất bại hoặc định tuyến sai.

Bài học thuộc chương **URI và tham số** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Ta sẽ xác định rõ ranh giới giữa dữ liệu nghiệp vụ và cấu trúc URI; thực hành Java 21 `URI`, `URLEncoder`, JDK `HttpClient`; dùng URI builder với Spring Framework 6.1 `RestClient`/`WebClient` trên Spring Boot 3.3; và kiểm thử các trường hợp mạng, gateway hoặc parser diễn giải URI khác nhau.

## 1. Cấu trúc URI khác với giá trị cần truyền

Xét yêu cầu HTTP:

```http
GET /v1/items/ABC-123?region=hn&include=warehouse HTTP/1.1
Host: inventory.example.com
Accept: application/json
```

Một URI có cấu trúc tổng quát:

```text
scheme://authority/path?query#fragment

https://inventory.example.com/v1/items/ABC-123?region=hn&include=warehouse
^^^^^   ^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^^^^^^^^^^^^
scheme          authority              path                  query
```

Các dấu `:`, `/`, `?` và `#` có vai trò cấu trúc. Nhiều API dùng dấu `&` để ngăn các query parameter và dấu `=` để ngăn tên với giá trị. Tuy nhiên, đó là **quy ước phân tích query parameter** thường dùng, không phải yêu cầu rằng mọi query trong URI đều phải biểu diễn theo các cặp `key=value`.

Hãy giả sử SKU của đối tác là `AB/12`, trong đó dấu `/` **thuộc nội dung SKU**:

```text
Giá trị gốc:       AB/12
Ghép trực tiếp:    /v1/items/AB/12    ← thường bị hiểu thành hai path segment
Mã hóa đúng một
path segment:      /v1/items/AB%2F12  ← dấu / thuộc giá trị của {sku}
```

Ngược lại, nếu API quy định `/v1/category/{category}/items/{item}` thì dấu `/` giữa hai biến thuộc **cấu trúc path**, không được biến thành `%2F`. Vì vậy không tồn tại một thao tác “encode toàn URL” luôn đúng. Cần biết từng ký tự đang giữ vai trò **dấu phân tách** hay **dữ liệu**.

## 2. Ba dạng cần phân biệt: raw value, encoded component và URI hoàn chỉnh

| Dạng | Ví dụ | Ý nghĩa | Cách xử lý |
|---|---|---|---|
| **Giá trị thô (raw value)** | `a/b` | Dữ liệu nghiệp vụ có dấu `/` thật | Truyền vào biến URI template/URI builder để mã hóa |
| **Thành phần đã mã hóa (encoded component)** | `a%2Fb` | Một biểu diễn percent-encoded của giá trị `a/b` trong một component | Chỉ dùng ở API có contract nhận encoded component |
| **URI hoàn chỉnh đã dựng** | `https://api.example.com/items/a%2Fb` | URI đã có scheme, host, path và escape cần thiết | Truyền cho API nhận `URI`, không encode lại toàn chuỗi |

Không thể chỉ nhìn vào dấu `%` để suy ra trạng thái của dữ liệu. Chuỗi `a%2Fb` có thể là:

- Một thành phần URI đã mã hóa, đại diện cho dữ liệu gốc `a/b`.
- **Chính giá trị gốc** của một mã sản phẩm gồm năm ký tự `a`, `%`, `2`, `F`, `b`.

Hai ý nghĩa tạo hai URI khác nhau:

```text
Raw SKU "a/b"   → encode component → "a%2Fb"
Raw SKU "a%2Fb" → encode component → "a%252Fb"
                                         ^^^
                                ký tự % đã thành %25
```

Đây là **double encoding** khi trường hợp đầu bị mã hóa lần thứ hai, nhưng lại là kết quả chính xác khi giá trị đầu vào thật sự chứa các ký tự `%2F`. Vì thế, không nên tự động `decode` một chuỗi trước khi đưa vào URI builder để “sửa” dữ liệu: có thể làm sai mã sản phẩm thật.

### Percent-encoding mã hóa byte, không phải ghép ký tự tùy ý

Percent-encoding biểu diễn byte dưới dạng `%HH`, trong đó `HH` là hai chữ số hệ 16. Với dữ liệu Unicode, URI thường mã hóa **byte UTF-8**:

```text
Raw value:   cà phê
UTF-8:       63 C3 A0 20 70 68 C3 AA
Encoded:     c%C3%A0%20ph%C3%AA
```

Bộ ký tự **unreserved** theo RFC 3986 gồm chữ cái ASCII, chữ số, dấu `-`, `.`, `_`, `~`. Các ký tự như `/`, `?`, `#`, `&`, `=` và `+` có thể có ý nghĩa đặc biệt theo vị trí hoặc convention của API. Khi chúng là dữ liệu, cần encode phù hợp với component.

**Encode không phải mã hóa bảo mật.** Người nhận có thể decode `%2F` thành `/`; URI còn có thể bị lưu trong proxy, log, trace và hệ thống quan sát. Không đặt token, mật khẩu hoặc dữ liệu nhạy cảm vào query/path chỉ vì đã percent-encode.

## 3. Cùng một giá trị, cách encode khác theo vị trí

| Raw value | Vị trí / cách hiểu | Biểu diễn phù hợp | Hệ quả nếu xử lý sai |
|---|---|---|---|
| `a/b` | **Một** path segment | `a%2Fb` | Thêm path segment ngoài ý muốn |
| `a/b` | Cấu trúc gồm **hai** path segment | `a/b` | Đổi route nếu encode dấu `/` thành dữ liệu |
| `C++ & Java` | Một query value theo percent-encoding component | `C%2B%2B%20%26%20Java` | Dấu `&` tách parameter; `+` có thể thành khoảng trắng |
| `C++ & Java` | Một query value theo form encoding | `C%2B%2B+%26+Java` | Nhầm `+` với ký tự cộng |
| `a%2Fb` | Một raw value có dấu phần trăm thật | `a%252Fb` | Vô tình decode giá trị gốc |
| `a=b&x=y` | Một query value | `a%3Db%26x%3Dy` | Nhầm dữ liệu với dấu `=` và `&` |
| `red#blue?` | Một path segment được encode nghiêm ngặt | `red%23blue%3F` | Dấu `#` mở fragment; `?` mở query |
| `cà phê` | Văn bản Unicode UTF-8 | `c%C3%A0%20ph%C3%AA` | Lỗi charset hoặc mất dữ liệu |

### Dấu `+` và dấu cách trong query

Theo cú pháp URI tổng quát, dấu `+` không mặc nhiên có nghĩa là khoảng trắng. Nhưng quy ước `application/x-www-form-urlencoded` dùng `+` để biểu diễn khoảng trắng; nhiều query parser của web framework tuân theo cách đó:

```text
Raw:               C++ & Java
RFC 3986 component C%2B%2B%20%26%20Java
Form-url-encoded:  C%2B%2B+%26+Java
```

Trong hai cách, dấu cộng **thật** đều phải thành `%2B`. Với parser dùng quy tắc form, chuỗi `?q=C++` có nguy cơ bị hiểu thành giá trị có hai khoảng trắng. Hãy xác minh đặc tả của API đích, nhất là khi ký HMAC, định nghĩa canonical URI hoặc dùng query làm khóa cache.

## 4. Java 21: `URI.create` khác constructor nhận thành phần

`java.net.URI` giữ cấu trúc URI và cung cấp các phương thức truy xuất dạng **raw** và **decoded**.

### 4.1. Khi đầu vào là URI string đã hoàn chỉnh

```java
import java.net.URI;

URI uri = URI.create(
        "https://api.example.com/v1/items/a%2Fb?q=C%2B%2B");

System.out.println(uri.getRawPath());   // /v1/items/a%2Fb
System.out.println(uri.getPath());      // /v1/items/a/b
System.out.println(uri.getRawQuery());  // q=C%2B%2B
System.out.println(uri.getQuery());     // q=C++
```

`URI.create(String)` **phân tích cú pháp chuỗi đã có**, không tự encode raw value. Nếu chuỗi chứa dấu cách chưa escape, API có thể ném `IllegalArgumentException`. Nó cũng không biết dấu `/` trong một SKU đáng lẽ phải được giữ như dữ liệu.

`getRawPath()` và `getRawQuery()` giữ percent escape; `getPath()` và `getQuery()` cung cấp dạng đã decode. **Không dùng `getQuery()` rồi tách theo `&`** để parse query parameters. Ví dụ:

```text
Raw query:        q=a%26b&page=2
Ý nghĩa đúng:     q="a&b", page="2"
Decode trước:     q=a&b&page=2
Split lúc này:    q="a", b="", page="2"  ← sai
```

Khi parse query theo cú pháp key–value, tách từng cặp trên dạng raw trước rồi mới decode riêng tên/giá trị theo đúng convention, hoặc dùng thư viện query parameter thích hợp.

### 4.2. Khi constructor nhận các thành phần chưa encode

```java
import java.net.URI;

URI uri = new URI(
        "https",
        "api.example.com",
        "/v1/items/a%2Fb",
        "q=C%2B%2B",
        null);

System.out.println(uri.getRawPath());   // /v1/items/a%252Fb
System.out.println(uri.getRawQuery());  // q=C%252B%252B
```

Constructor nhiều tham số `URI(scheme, authority, path, query, fragment)` xử lý các component như **đầu vào chưa percent-encode**; vì thế `%` bị quote thành `%25`. Kết quả này đúng nếu `%2F` thật sự thuộc raw SKU, nhưng sai nếu bạn vô tình truyền vào một encoded component.

Quy tắc:

- Có **URI string hoàn chỉnh đã encode** → parse với `URI.create(...)`, kiểm tra nguồn gốc và đích gọi trước khi gửi.
- Có **các giá trị thô** → mã hóa mỗi thành phần ở bước dựng URI, hoặc dùng URI template/builder.
- Có **một encoded component** → chỉ sử dụng tại API có contract nhận encoded component; tránh trộn với raw input.

### 4.3. Không dùng `URLDecoder` cho toàn URI hoặc mọi path

`java.net.URLEncoder`/`URLDecoder` phục vụ quy ước **HTML form encoding**, vốn xử lý dấu `+` như khoảng trắng. Trong khi đó `URI.getPath()` giải mã percent-escape mà không tự xem dấu `+` là khoảng trắng. Dùng `URLDecoder.decode(...)` cho cả URI hoặc path có dấu cộng thật có thể làm biến đổi dữ liệu.

Một chuỗi `a%252Fb` sau một lần decode percent escape thành `a%2Fb`. Sau lần decode tiếp theo nó thành `a/b`. Đừng viết vòng lặp “decode cho đến khi không còn dấu `%`”: dễ biến dữ liệu hợp lệ thành path separator hoặc tạo lỗ hổng khi các tầng proxy và backend giải mã khác nhau.

## 5. Java 21: dựng URI từ giá trị thô

### 5.1. Dùng `URLEncoder` chỉ khi contract mong form/query encoding

Nếu API đích dùng quy ước form/query, hãy encode **giá trị** rồi giữ nguyên dấu phân tách của cấu trúc query:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String rawKeyword = "C++ & Java";
String encodedKeyword =
        URLEncoder.encode(rawKeyword, StandardCharsets.UTF_8);
// C%2B%2B+%26+Java

URI requestUri = URI.create(
        "https://inventory.example.com/v1/search?q=" + encodedKeyword);
```

Đừng dùng `URLEncoder` như một bộ mã hóa path tổng quát:

```java
String encoded = URLEncoder.encode(
        "red blue", StandardCharsets.UTF_8);
// red+blue

// Thích hợp với query/form parser hiểu + là space.
// Trong path, + có thể là dấu cộng thật, không phải khoảng trắng.
```

Cũng không đưa toàn URI như `https://api.example.com/v1/items?q=a` vào `URLEncoder.encode(...)`: dấu `:`, `/`, `?` và `=` sẽ bị encode như dữ liệu của **một** form field.

### 5.2. Encode một component nghiêm ngặt theo byte UTF-8

Nếu làm việc bằng Java thuần và cần percent-encoding theo RFC 3986 ở cấp component, có thể định nghĩa hàm nhận **raw component**, giữ các ký tự unreserved, encode byte UTF-8 còn lại:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class InventoryUris {
    private static final String HEX = "0123456789ABCDEF";

    private InventoryUris() {}

    public static String encodeComponent(String raw) {
        Objects.requireNonNull(raw, "raw");
        StringBuilder out = new StringBuilder();

        for (byte value : raw.getBytes(StandardCharsets.UTF_8)) {
            int c = value & 0xff;
            boolean unreserved =
                    (c >= 'A' && c <= 'Z') ||
                    (c >= 'a' && c <= 'z') ||
                    (c >= '0' && c <= '9') ||
                    c == '-' || c == '.' || c == '_' || c == '~';

            if (unreserved) {
                out.append((char) c);
            } else {
                out.append('%')
                   .append(HEX.charAt(c >>> 4))
                   .append(HEX.charAt(c & 15));
            }
        }
        return out.toString();
    }

    public static URI stockUri(String rawSku, String rawRegion) {
        return URI.create(
                "https://inventory.example.com/v1/items/" +
                encodeComponent(rawSku) +
                "?region=" + encodeComponent(rawRegion));
    }
}
```

Ví dụ:

```java
URI uri = InventoryUris.stockUri("AB/12", "Hồ Chí Minh");

System.out.println(uri.getRawPath());
// /v1/items/AB%2F12

System.out.println(uri.getRawQuery());
// region=H%E1%BB%93%20Ch%C3%AD%20Minh
```

Hàm trên dành cho **một thành phần dữ liệu**, không nhận toàn URL, host hay đường dẫn tùy ý. Nếu API sử dụng một kiểu canonical encoding riêng, phải tuân theo đúng hợp đồng đó. Các thư viện URI builder đã có sẵn thường thuận tiện hơn khi request có nhiều tham số.

### 5.3. Đưa URI đã dựng vào JDK HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

URI uri = InventoryUris.stockUri("AB/12", "Hồ Chí Minh");

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

`HttpRequest.newBuilder(URI)` nhận URI đã hoàn chỉnh; không cần gọi encode thêm lần nữa. Timeout, header, phản hồi, xác thực và retry là những chính sách HTTP client độc lập với việc encode. Nếu phải retry, hãy dựng URI nhất quán từ **cùng dữ liệu gốc**, tránh chuyển đầu ra đã encode của lần trước trở lại URI builder.

## 6. Spring Framework 6.1: URI template bảo vệ ngữ nghĩa tham số

Spring Framework 6.1 cung cấp `UriComponentsBuilder` và `UriBuilderFactory` để tách **mẫu cấu trúc URI** khỏi **giá trị biến**. Các thành phần này dùng được với `RestClient` hoặc `WebClient`; ứng dụng Spring Boot 3.3 có thể cung cấp builder đã được customizer/tích hợp cấu hình.

### 6.1. Encode template **trước** khi expand biến

SKU `AB/12` là dữ liệu của **một** path segment:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/items/{sku}")
        .encode()
        .buildAndExpand("AB/12")
        .toUri();

System.out.println(uri.getRawPath());
// /v1/items/AB%2F12
```

Thứ tự quan trọng: `encode()` **trên builder trước khi expand** sẽ encode template và encode nghiêm ngặt các giá trị biến, kể cả ký tự reserved. Không mặc định hai cách sau tương đương:

```java
// Encode biến trước khi đưa vào cấu trúc URI hoàn chỉnh:
URI oneSegment = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/items/{sku}")
        .encode()
        .buildAndExpand("AB/12")
        .toUri();

// Expand trước rồi mới encode thành phần URI:
// dấu / vốn hợp lệ trong path có thể được giữ lại.
URI twoSegments = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/items/{sku}")
        .buildAndExpand("AB/12")
        .encode()
        .toUri();
```

`UriComponentsBuilder.encode()` và `UriComponents.encode()` có vai trò khác nhau. Nếu biến đại diện cho **một giá trị opaque**, cần kiểm soát cách encode biến để ký tự phân tách không thoát ra thành cú pháp URI.

### 6.2. Cấu hình `DefaultUriBuilderFactory` nhận raw variables

`DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES` phù hợp với mô hình truyền raw variables vào URI template:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.DefaultUriBuilderFactory;

DefaultUriBuilderFactory factory =
        new DefaultUriBuilderFactory("https://inventory.example.com");
factory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

URI uri = factory.uriString("/v1/items/{sku}")
        .queryParam("q", "{keyword}")
        .build(Map.of(
                "sku", "AB/12",
                "keyword", "C++ & Java"));

System.out.println(uri.getRawPath());
// /v1/items/AB%2F12

System.out.println(uri.getRawQuery());
// q=C%2B%2B%20%26%20Java
```

Spring còn có các encoding mode khác như `URI_COMPONENT`, `VALUES_ONLY` và `NONE`; chúng khác ở cách xử lý template/variable và những ký tự reserved hợp lệ. Không thay chế độ theo cảm tính chỉ vì nhìn thấy dấu `%`: cần xác định code cung cấp **raw variable** hay **URI đã encode** và downstream mong nhận điều gì.

### 6.3. Dùng cùng factory cho RestClient trong Boot 3.3

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.util.DefaultUriBuilderFactory;

@Configuration
public class InventoryClientConfiguration {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder bootBuilder) {
        DefaultUriBuilderFactory factory =
                new DefaultUriBuilderFactory(
                        "https://inventory.example.com");
        factory.setEncodingMode(
                DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

        return bootBuilder.uriBuilderFactory(factory).build();
    }
}
```

Trong adapter:

```java
import java.util.Map;
import org.springframework.web.client.RestClient;

public final class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public String getStock(String rawSku, String rawKeyword) {
        return client.get()
                .uri(builder -> builder
                        .path("/v1/items/{sku}")
                        .queryParam("q", "{keyword}")
                        .build(Map.of(
                                "sku", rawSku,
                                "keyword", rawKeyword)))
                .retrieve()
                .body(String.class);
    }
}
```

Adapter **nhận giá trị thô** và để factory encode một lần. Nếu caller truyền sẵn `rawSku = "AB%2F12"` với ý định biểu diễn `AB/12`, builder sẽ mã hóa dấu `%` thành `%25`: kết quả `AB%252F12`, gây sai nghiệp vụ.

Ngược lại, khi đã có URI hoàn chỉnh được dựng đúng một lần, dùng overload nhận `URI`:

```java
import java.net.URI;

URI alreadyEncoded = URI.create(
        "https://inventory.example.com/v1/items/AB%2F12");

String body = client.get()
        .uri(alreadyEncoded)
        .retrieve()
        .body(String.class);
```

Ở đây `URI` được xem là URI đã hoàn chỉnh, không phải template chờ nhận raw SKU. Chỉ tin cậy cách này nếu đã kiểm tra host, scheme và nguồn gốc URI.

### 6.4. WebClient cũng dùng nguyên tắc raw variable tương tự

```java
import java.util.Map;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.util.DefaultUriBuilderFactory;
import reactor.core.publisher.Mono;

DefaultUriBuilderFactory factory =
        new DefaultUriBuilderFactory("https://inventory.example.com");
factory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

WebClient webClient = WebClient.builder()
        .uriBuilderFactory(factory)
        .build();

Mono<String> result = webClient.get()
        .uri(builder -> builder
                .path("/v1/items/{sku}")
                .queryParam("q", "{keyword}")
                .build(Map.of(
                        "sku", "AB/12",
                        "keyword", "C++ & Java")))
        .retrieve()
        .bodyToMono(String.class);
```

Khác nhau giữa `RestClient` và `WebClient` là mô hình gửi/nhận (đồng bộ hoặc phản ứng với `Mono`/`Flux`), **không phải quy tắc phân biệt raw value với encoded URI**. WebClient cũng có overload `uri(URI)` khi cần gửi một URI đã dựng.

Spring Boot 3.3 có thể cung cấp `RestClient.Builder` và `WebClient.Builder` khi các dependency tương ứng sẵn có; việc inject builder do Boot cấu hình giúp áp dụng customizer, converter/codec và quan sát theo hệ thống. Tuy nhiên, Boot **không tự phát hiện chuỗi đầu vào đã encode hay chưa**. Contract dữ liệu của từng adapter phải nêu rõ điều đó.

## 7. Năm tình huống gây lỗi encode khi tích hợp HTTP

### 7.1. Controller encode, adapter lại encode lần nữa

```text
Controller nhận rawSku:    AB/12
Controller encode:        AB%2F12
Adapter xem là rawSku,
dùng URI template:        AB%252F12
Backend decode 1 lần:     AB%2F12   ← sai SKU
```

Sửa bằng cách thống nhất **một nơi có trách nhiệm encode** tại ranh giới HTTP client. Lớp nghiệp vụ chỉ gửi giá trị gốc. Không dùng quy tắc “chuỗi có dấu `%` thì decode trước” vì `AB%2F12` có thể là chính SKU hợp lệ.

### 7.2. Giải mã query trước khi tách tham số

```text
Raw:          q=a%26b&page=2
Decode sớm:   q=a&b&page=2
Split theo &: q=a, b, page=2   ← sai
```

Phải parse theo raw query và quy ước encoding rồi decode từng key/value, hoặc dùng query parser hiểu đúng form/URI. Nếu API cho phép nhiều giá trị cùng tên như `tag=java&tag=spring`, đừng vô tình chuyển thành một Map đơn trị và làm mất dữ liệu.

### 7.3. Không nhất quán dấu `+` trong query

```text
Raw keyword:     "C++"
Query sai:       ?q=C++
Query đúng form: ?q=C%2B%2B

Raw keyword:     "C C"
Query form:      ?q=C+C
URI component:   ?q=C%20C
```

Cả `%20` và `+` có thể được parser theo form hiểu là khoảng trắng; nhưng chúng là byte khác nhau trên đường truyền. Với API sử dụng chữ ký canonical request, cần tuân thủ chính xác đặc tả của đối tác.

### 7.4. Encoded slash bị gateway thay đổi

`/v1/items/AB%2F12` giữ dấu `/` dưới dạng dữ liệu ở thời điểm dựng URI. Tuy nhiên, reverse proxy hoặc web server có thể **từ chối encoded slash**, hoặc decode/normalize trước khi router tìm endpoint. Vì vậy URI đúng từ client chưa bảo đảm handler của API nhận được cùng path segment.

```mermaid
flowchart LR
    A["Raw SKU: AB/12"] --> B["URI builder: AB%2F12"]
    B --> C["HTTP client"]
    C --> D["Proxy / Gateway"]
    D --> E["Router API đích"]
    E --> F["SKU trong handler"]
```

Nếu identifier thường chứa dấu `/`, cần test qua toàn tuyến. Khi cần, thiết kế API nhận identifier qua query parameter hoặc dùng identifier opaque an toàn hơn (nếu hợp đồng cho phép), thay vì giả định mọi gateway giữ `%2F`.

### 7.5. URI ký HMAC không khớp request target

Một số API ký method, encoded path, canonical query và header. Nếu bộ ký request encode dấu cách thành `%20` nhưng HTTP client thực gửi dạng `+`, hoặc nếu thứ tự query parameter bị thay đổi, chữ ký có thể không hợp lệ dù server có thể decode ra cùng giá trị. Với signed request, phải thống nhất **cùng biểu diễn chính xác** được dùng để ký và gửi. Không encode lại, đổi thứ tự hoặc normalize URI sau khi đã tính chữ ký.

## 8. Encoding là cú pháp, không thay thế validation và bảo mật

Trong ứng dụng tích hợp dịch vụ, URI builder phải đi cùng quy tắc validation và quản lý kết nối:

- **SSRF:** nếu đầu vào chứa cả URL/host, chỉ percent-encode không ngăn request tới host không được phép. Cần allowlist scheme/host, kiểm tra địa chỉ đích, DNS, proxy và redirect theo chính sách; không nhận URL tùy ý chỉ vì parse được bằng `URI.create`.
- **Path traversal:** `..` là chuỗi ký tự unreserved nên có thể được giữ nguyên. Nếu identifier dùng trong path, validate định dạng và không cho dữ liệu người dùng tùy ý thay đổi cấu trúc route.
- **Double decode:** một số tầng decode percent-escape nhiều lần; biểu diễn như `%252e%252e%252f` có thể trở thành `../` sau các lần decode liên tiếp. Không tự động decode cho tới khi hết `%` và cần test hành vi thực tế qua proxy/backend.
- **Redirect và credentials:** khi nhận header `Location` đã encode, có thể parse và resolve URI tương đối; nhưng phải kiểm tra scheme/host trước khi theo redirect hoặc gửi header `Authorization`.
- **Dữ liệu nhạy cảm:** token, cookie, dữ liệu cá nhân và mã bí mật không nên đưa vào query/path rồi trông chờ percent-encoding che giấu.
- **Observability:** log và metric nên dùng route template như `/v1/items/{sku}`, tránh gắn raw identifier/query động lên metric label. Khi cần debug, ghi request target đã được giảm thiểu dữ liệu nhạy cảm.
- **Retry/timeout:** mọi lần thử phải dùng cùng raw input và một quy tắc encode, cùng chính sách deadline. Không lấy URI encoded từ lần trước rồi truyền lại làm giá trị gốc ở lần retry.

Có thể mô tả ranh giới dữ liệu như sau:

```text
Raw business input: rawSku, rawQuery
      ↓
Validation theo contract nghiệp vụ
      ↓
URI builder: chọn path/query/segment, percent-encode đúng một lần
      ↓
URI hoàn chỉnh đã kiểm tra scheme/host
      ↓
HttpRequest / RestClient / WebClient
      ↓
Gateway / dịch vụ đích: kiểm thử cách decode thực tế
```

## 9. Kiểm thử các giá trị dễ gây lỗi

### 9.1. Bảng test vector

| Input được coi là **raw value** | Chính sách | Encoded component mong đợi |
|---|---|---|
| `ABC-123` | Path segment | `ABC-123` |
| `AB/12` | Path segment | `AB%2F12` |
| `a%2Fb` | Path segment, literal dấu `%` | `a%252Fb` |
| `a b` | Path segment | `a%20b` |
| `C++ & Java` | Query component RFC 3986 | `C%2B%2B%20%26%20Java` |
| `C++ & Java` | Query form encoding | `C%2B%2B+%26+Java` |
| `cà phê` | UTF-8 query component | `c%C3%A0%20ph%C3%AA` |
| `a=b&x=y` | Một query value | `a%3Db%26x%3Dy` |
| `x#y?z` | Path segment | `x%23y%3Fz` |

Không chỉ assert giá trị decode như `getPath()`: cả `AB/12`, `AB%2F12` và `AB%252F12` có thể tạo nhầm lẫn khi xem log sau các lớp decode. Hãy kiểm tra **`getRawPath()`, `getRawQuery()` và request target thực tế**.

### 9.2. Unit test Java với JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import org.junit.jupiter.api.Test;

class InventoryUrisTest {
    @Test
    void rawSlashInsideSkuMustBeEncoded() {
        URI uri = InventoryUris.stockUri("AB/12", "Hồ Chí Minh");

        assertEquals("/v1/items/AB%2F12", uri.getRawPath());
        assertEquals(
                "region=H%E1%BB%93%20Ch%C3%AD%20Minh",
                uri.getRawQuery());
    }

    @Test
    void literalPercentTextMustNotBeTreatedAsPreEncoded() {
        URI uri = InventoryUris.stockUri("a%2Fb", "vi");
        assertEquals("/v1/items/a%252Fb", uri.getRawPath());
    }

    @Test
    void queryDelimiterInsideValueIsData() {
        assertEquals(
                "C%2B%2B%20%26%20Java",
                InventoryUris.encodeComponent("C++ & Java"));
    }
}
```

Với Spring, dựng URI bằng `DefaultUriBuilderFactory` rồi kiểm tra `getRawPath()` và `getRawQuery()`. Sau đó dùng WireMock, MockWebServer hoặc HTTP test server tương đương để xem request target thực trên transport. Test chỉ tạo URI trong bộ nhớ không thể xác nhận gateway giữ encoded slash, TLS/proxy chuyển host hay request target bị interceptor sửa.

### 9.3. Những tình huống HTTP client cần kiểm chứng

| Tình huống | Điều kiện cần xác nhận |
|---|---|
| SKU có `/`, `%`, `?`, `#` hoặc Unicode | Backend nhận đúng một identifier |
| Query có `+`, dấu cách, `&`, `=` | Server nhận đúng chuỗi đã nhập |
| Query có nhiều giá trị cùng tên | Không mất giá trị hoặc thứ tự nếu contract yêu cầu |
| Upstream trả `Location` tương đối hoặc khác host | Resolve đúng URI, kiểm soát đích và header khi redirect |
| Gateway từ chối/giải mã encoded slash | Kết quả thực tế được phát hiện bằng integration test |
| API yêu cầu chữ ký canonical URI | Chuỗi ký và request target gửi đi khớp nhau |
| Request timeout rồi retry | Không encode lần hai và không thay đổi ý định nghiệp vụ |
| Log/trace/metric | Không lộ thông tin nhạy cảm và không tạo nhãn cardinality cao |

## 10. Tình huống tổng hợp

Inventory API có hai endpoint:

```text
GET /v1/items/{sku}
GET /v1/search?q={keyword}&lang={lang}
```

Người dùng nhập `sku = "AB/12"` và `keyword = "C++ & Java"`. Ứng dụng chạy Java 21 + Spring Boot 3.3, dùng Spring Framework 6.1.

**Yêu cầu lấy sản phẩm:** `{sku}` theo contract là một path segment. Truyền **raw SKU** vào URI template đã chọn encode nghiêm ngặt; request target dự kiến là `/v1/items/AB%2F12`. Kiểm tra gateway có chấp nhận encoded slash.

**Yêu cầu tìm kiếm:** truyền `rawKeyword` vào `queryParam("q", "{keyword}")` và `lang = "vi"` thành tham số riêng qua `DefaultUriBuilderFactory` với `TEMPLATE_AND_VALUES`. Giá trị `q` trên request có dạng `C%2B%2B%20%26%20Java`; dấu `&` tách với `lang` chỉ xuất hiện ngoài encoded keyword.

**Khi xảy ra timeout:** một retry policy hợp lý có thể cho phép thử lại `GET` trong deadline, nhưng mỗi lần gọi phải được dựng từ cùng dữ liệu raw và cùng URI contract. Không tái truyền `AB%2F12` dưới dạng raw SKU cho lần thử lại rồi tạo `AB%252F12`.

**Khi nhận URL từ hệ thống khác:** nếu hợp đồng trả một **URI hoàn chỉnh đã percent-encode**, parse thành `URI` và dùng overload `uri(URI)` sau khi kiểm tra host/scheme. Nếu hợp đồng trả **giá trị SKU nguyên văn** `AB%2F12`, encode dấu `%` như dữ liệu thành `AB%252F12`. Cách xử lý được quyết định bởi **contract**, không phải hình dạng chuỗi.

## 11. Câu hỏi tự kiểm tra

1. Đầu vào của adapter là raw value, encoded component hay URI hoàn chỉnh? Contract có nêu rõ không?
2. Dấu `/` thuộc SKU hay thuộc cấu trúc path? Dấu `&` thuộc từ khóa hay dùng để phân tách query?
3. Vì sao raw SKU `a/b` dẫn đến `a%2Fb` nhưng raw SKU `a%2Fb` dẫn đến `a%252Fb`?
4. `URLEncoder` và `URLDecoder` có phù hợp để xử lý mọi path segment và toàn URL không? Vì sao?
5. Trong Spring, `UriComponentsBuilder.encode().buildAndExpand(...)` khác `buildAndExpand(...).encode()` như thế nào?
6. Khi nào nên truyền raw variables qua `RestClient`/`WebClient` URI builder, và khi nào dùng overload `uri(URI)`?
7. Vì sao URI tạo đúng ở phía client vẫn có thể bị backend hiểu sai sau proxy/gateway?
8. Test nên kiểm tra `getRawPath()`, `getRawQuery()` và request target ở các bước nào?
9. Vì sao percent-encoding không thay thế validation, kiểm soát SSRF, chính sách redirect, xác thực hoặc quan sát?

**Ghi nhớ:** Để encode đúng, trước hết phải biết một chuỗi là **dữ liệu nghiệp vụ** hay **cú pháp URI đã tạo**, và dữ liệu đó nằm trong **path segment, query value hay thành phần khác**. Với JDK HttpClient, Spring RestClient và WebClient, cách ổn định nhất là giữ raw value tới ranh giới URI builder, encode đúng một lần theo contract và chuyển URI hoàn chỉnh cho HTTP transport. Điều này ngăn lỗi định tuyến, double encoding, sai dữ liệu, lỗi ký request và nhiều sự cố khó chẩn đoán khi gọi dịch vụ qua mạng.
