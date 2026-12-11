# Tạo base URL, path và path variable an toàn cho HTTP client

Trong ứng dụng tích hợp dịch vụ, phần lớn HTTP request bắt đầu bằng một địa chỉ quen thuộc: **base URL** của hệ thống đối tác, một **path** xác định tài nguyên và một hoặc nhiều **path variable** lấy từ dữ liệu nghiệp vụ. Chẳng hạn, để lấy đơn hàng **ORD-42** của khách hàng **CUS-7**, client có thể gọi:

~~~text
GET https://api.example.com/v1/customers/CUS-7/orders/ORD-42
~~~

Vấn đề xuất hiện khi các thành phần URI được nối như chuỗi thông thường. Một ID chứa dấu **/**, **?**, **#**, **%**, dấu cách hoặc chuỗi **..** có thể làm thay đổi đường dẫn; việc ghép thiếu hoặc thừa **/** có thể làm mất tiền tố **/v1**; còn việc mã hóa sai có thể khiến server nhận một ID khác. Ở mức nghiêm trọng hơn, chấp nhận toàn bộ URL từ đầu vào không tin cậy có thể khiến HTTP client truy cập đến máy chủ ngoài ý muốn.

Bài học thuộc chương **URI và tham số** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, tập trung vào tạo URL ổn định, chính xác và an toàn khi gọi dịch vụ ngoài bằng **JDK HttpClient**, **Spring RestClient** và **Spring WebClient**. Đây là nền tảng để cấu hình xác thực, timeout, retry, quản lý kết nối, ghi nhận sự cố và kiểm thử các tình huống mạng bất thường ở những phần tiếp theo.

Sau bài học, người đọc có thể:

- Tách đúng **scheme**, **authority/host**, **base path**, **resource path**, **path segment**, **path variable**, **query** và **fragment**.
- Hiểu vì sao **URI.resolve**, phép nối chuỗi và path builder có thể cho kết quả khác nhau khi gặp dấu **/**.
- Mã hóa **một giá trị path variable như một segment**, tránh chèn thêm separator hoặc query/fragment ngoài ý muốn.
- Dùng API xây URI phù hợp với JDK HttpClient, Spring RestClient và Spring WebClient, đồng thời xác định ranh giới kiểm tra dữ liệu.
- Kiểm thử các giá trị có dấu cách, Unicode, ký tự đặc biệt, dấu phần trăm, dấu gạch chéo và dấu chấm đặc biệt.

## 1. URI có cấu trúc, không chỉ là một chuỗi ký tự

Xét URI sau:

~~~text
https://api.example.com:8443/v1/customers/CUS-7/orders/ORD-42?expand=items#summary
└┬─┘   └────────┬────────┘└───────────────────┬────────────────────┘└─────┬────┘└──┬──┘
scheme      authority                       path                       query   fragment
~~~

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Scheme** | **https** | Giao thức truy cập; HTTP client tích hợp thường cần HTTPS. |
| **Authority** | **api.example.com:8443** | Host và cổng; authority còn có thể chứa userinfo theo cú pháp URI, nhưng không nên nhúng thông tin xác thực vào đây. |
| **Base URL** | **https://api.example.com:8443/v1/** | Gốc cố định được cấu hình cho một dịch vụ; có thể bao gồm tiền tố API. |
| **Resource path** | **customers/CUS-7/orders/ORD-42** | Đường dẫn đến tài nguyên dưới base URL. |
| **Path segment** | **customers**, **CUS-7**, **orders**, **ORD-42** | Các đơn vị của đường dẫn, ngăn cách bằng dấu **/**. |
| **Path variable** | **CUS-7**, **ORD-42** | Giá trị điền vào vị trí định sẵn trong path template. |
| **Query** | **expand=items** | Tham số sau dấu **?**, cần xây dựng bằng API query riêng. |
| **Fragment** | **summary** | Thành phần sau dấu **#**, thường dành cho client-side reference; không được gửi như một phần của HTTP request target. |

Trong tài liệu này, **base URL** là **giá trị cấu hình đáng tin cậy** cho một upstream cụ thể. Ví dụ **https://api.example.com/v1/** là một base URL hợp lệ về mặt cấu trúc; địa chỉ này chỉ dùng để minh họa.

Cần phân biệt ba kiểu dữ liệu:

1. **Path template** là cấu trúc do lập trình viên quyết định, ví dụ **/customers/{customerId}/orders/{orderId}**.
2. **Path variable** là giá trị dữ liệu thay thế vào một vị trí, ví dụ **customerId = "CUS-7"**. Dữ liệu này không được phép tự thêm segment, host hoặc query.
3. **Query parameter** là cặp tên–giá trị riêng, ví dụ **expand = "items"**. Không xây query bằng cách gắn dữ liệu người dùng vào chuỗi path.

Sơ đồ xử lý an toàn:

~~~mermaid
flowchart LR
    A["Base URL đã cấu hình"] --> D["URI builder"]
    B["Path template cố định"] --> D
    C["Path variable thô"] --> E["Kiểm tra định dạng nghiệp vụ"]
    E --> F["Mã hóa như một path segment"]
    F --> D
    D --> G["URI hoàn chỉnh"]
    G --> H["HTTP request"]
~~~

Một nguyên tắc quan trọng: **chỉ vị trí được tin cậy mới quyết định cấu trúc URI; dữ liệu không tin cậy chỉ được điền vào những vị trí dữ liệu đã định nghĩa**.

## 2. Base URL và dấu gạch chéo cuối đường dẫn

URI có các quy tắc **resolve** riêng. Nó không đơn giản tương đương phép nối chuỗi, đặc biệt khi base URL có path. Xét **java.net.URI.resolve** trong Java:

| Base URI | Tham chiếu dùng với **resolve** | URI kết quả |
| --- | --- | --- |
| **https://api.example.com/v1/** | **customers/42** | **https://api.example.com/v1/customers/42** |
| **https://api.example.com/v1/** | **/customers/42** | **https://api.example.com/customers/42** |
| **https://api.example.com/v1** | **customers/42** | **https://api.example.com/customers/42** |
| **https://api.example.com/v1/** | **../admin** | **https://api.example.com/admin** |
| **https://api.example.com/v1/** | **//other.example.net/x** | **https://other.example.net/x** |
| **https://api.example.com/v1/** | **https://other.example.net/x** | **https://other.example.net/x** |

Giải thích:

- Với URI resolution, base path **/v1** không có dấu **/** cuối được hiểu như một segment cuối cần thay thế. Vì thế tham chiếu **customers/42** thay **v1**.
- Tham chiếu bắt đầu bằng **/** là absolute-path reference: nó bắt đầu từ root của host, không giữ **/v1**.
- Tham chiếu **..** có ý nghĩa di chuyển lên cấp cha theo cơ chế dot-segment.
- Tham chiếu **//host/path** có thể thay đổi authority; một URL đầy đủ có thể thay cả scheme, authority và path.

Ví dụ:

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");

System.out.println(base.resolve("customers/42"));
// https://api.example.com/v1/customers/42

System.out.println(base.resolve("/customers/42"));
// https://api.example.com/customers/42

System.out.println(URI.create("https://api.example.com/v1")
        .resolve("customers/42"));
// https://api.example.com/customers/42
~~~

**URI.resolve** thích hợp khi chủ đích là giải quyết một **URI reference** theo chuẩn, chẳng hạn liên kết tương đối đáng tin cậy. Nó **không phải** thao tác an toàn để điền trực tiếp ID không tin cậy vào một path segment. Với dữ liệu ngoài, **../**, **//**, **?** và **#** có thể mang ý nghĩa cấu trúc.

Khi dùng base URL qua Spring **RestClient/WebClient**, nên thống nhất quy ước tiền tố **/v1** hoặc **/v1/** và xây phần còn lại bằng **UriBuilder.pathSegment**. Không trộn nhiều chiến lược ghép trong cùng một client: chỗ dùng **URI.resolve**, chỗ dùng phép cộng chuỗi, chỗ dùng builder; những cách này có thể xử lý dấu slash khác nhau.

## 3. Đường dẫn có segment và biến trong segment

Path **/customers/CUS-7/orders/ORD-42** có bốn segment:

~~~text
/ customers / CUS-7 / orders / ORD-42
  cố định     biến     cố định    biến
~~~

Giả sử biến khách hàng nhận giá trị thô **a/b**. Nếu chèn nguyên văn:

~~~text
/customers/a/b
~~~

thì server thường hiểu đây là **hai segment**, **a** và **b**, thay vì một ID có dấu gạch chéo. Một path variable được biểu diễn như **một segment** phải mã hóa dấu slash thành **%2F**, tức:

~~~text
/customers/a%2Fb
~~~

Tương tự, biến **"alice?admin=true"** không được tạo query **admin=true**, và biến **"a#b"** không được tạo fragment. Để hiểu lý do, cần biết cách mã hóa ký tự.

### 3.1. Percent-encoding và UTF-8

URI dùng biểu diễn **%HH** cho các byte cần mã hóa (hexadecimal). Với văn bản Unicode, cách phổ biến trong HTTP là chuyển ký tự thành byte **UTF-8**, sau đó percent-encode các byte đó theo đúng thành phần URI.

Ví dụ khi mã hóa **giá trị như một path segment** theo chiến lược chặt chẽ chỉ để nguyên các ký tự unreserved:

| Giá trị thô | Biểu diễn trong segment | Vì sao |
| --- | --- | --- |
| **CUS-7** | **CUS-7** | Chữ, số, dấu gạch nối không cần mã hóa. |
| **Mai Lan** | **Mai%20Lan** | Dấu cách thành **%20**. |
| **a/b** | **a%2Fb** | Slash bên trong dữ liệu không được thành separator. |
| **a?b** | **a%3Fb** | Dấu **?** không được mở query. |
| **a#b** | **a%23b** | Dấu **#** không được mở fragment. |
| **a%b** | **a%25b** | Dấu **%** thô phải mã hóa thành **%25**. |
| **a&b** | **a%26b** | Không diễn giải ký tự đặc biệt của dữ liệu như cú pháp. |
| **München** | **M%C3%BCnchen** | **ü** tạo hai byte UTF-8 **C3 BC**. |
| **a+b** | **a%2Bb** | Dấu **+** được giữ như dữ liệu nhờ mã hóa. |

Theo RFC 3986, nhóm **unreserved** gồm chữ Latin A–Z/a–z, chữ số 0–9, dấu **-**, **.**, **_**, **~**. Trong một path segment, một số ký tự reserved về mặt cú pháp có thể được phép xuất hiện, nhưng **mã hóa biến động một cách chặt chẽ** thường dễ kiểm soát hơn khi biến là dữ liệu. Việc có thể mã hóa một ký tự không bảo đảm mọi server/proxy đều chấp nhận cách biểu diễn ấy.

### 3.2. Không dùng URLEncoder như bộ mã hóa path segment

Trong Java, **java.net.URLEncoder** phục vụ quy ước **application/x-www-form-urlencoded** (thường dùng cho dữ liệu form/query), không phải bộ mã hóa path segment tổng quát. Đặc biệt, nó biểu diễn dấu cách bằng **+**:

~~~java
URLEncoder.encode("Mai Lan", StandardCharsets.UTF_8)
// "Mai+Lan"  -- phù hợp form encoding, không phải cách biểu diễn
// dấu cách thường mong muốn trong URI path segment.
~~~

Trong path, dấu cộng **+** là ký tự có ý nghĩa riêng như dữ liệu, không mặc nhiên tương đương dấu cách. Dùng nhầm encoder có thể khiến backend hiểu sai ID. Với Spring, ưu tiên API **UriBuilder** và cách mã hóa URI template variable; với Java thuần, dùng bộ mã hóa dành riêng cho **path segment** (minh họa ở phần 5).

### 3.3. Giá trị thô và giá trị đã percent-encode phải được phân biệt

Hai chuỗi này không đồng nghĩa:

- **a/b** là ID gồm ba ký tự **a**, **/**, **b**; nếu ID cho phép slash thì biểu diễn thành **a%2Fb**.
- **a%2Fb** là ID thô có **năm** ký tự (**a**, **%**, **2**, **F**, **b**). Nếu muốn giữ đúng dữ liệu thô này, biểu diễn là **a%252Fb**.

Nếu đầu vào được coi là **giá trị thô**, dấu phần trăm luôn là dữ liệu và phải mã hóa. Nếu một đoạn hệ thống đưa vào URI đã mã hóa sẵn rồi lại đưa qua template encoder, nó có thể bị **double encoding**: **%2F** thành **%252F**. Ngược lại, tự giải mã rồi chèn nguyên văn có nguy cơ biến dữ liệu thành cú pháp path.

Hợp đồng API nên thống nhất rõ: **tầng nghiệp vụ truyền giá trị thô; tầng tạo URI chịu trách nhiệm mã hóa đúng một lần**. Đối với dữ liệu lấy từ một URI có sẵn, cần xác định rõ giá trị đang ở dạng **raw/encoded** hay **decoded** trước khi chuyển tiếp.

## 4. Kiểm tra giá trị trước khi tạo URI

Mã hóa đúng là điều kiện cần, nhưng một số giá trị vẫn không phù hợp với hợp đồng endpoint. Ví dụ, nếu **customerId** là mã hệ thống chỉ bao gồm chữ, số, dấu **-** và **_**, cách an toàn nhất là **kiểm tra định dạng nghiệp vụ** trước khi mã hóa:

~~~java
private static String validateCustomerId(String value) {
    if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid customerId");
    }
    return value;
}
~~~

Quy tắc trên chỉ là ví dụ cho **một loại ID cụ thể**; không nên áp dụng nguyên xi cho họ tên, mã Unicode hoặc các identifier có quy tắc khác. Chỉ giới hạn những ký tự và độ dài mà upstream thực sự hỗ trợ.

Đặc biệt chú ý **"."** và **".."**: đây là **dot-segment** có ngữ nghĩa đặc biệt khi chuẩn hóa path. Nếu ID nghiệp vụ không được phép có chúng, hãy từ chối. Ngay cả khi dấu chấm thuộc nhóm unreserved, một segment là đúng **"."** hoặc **".."** không nên được chấp nhận như ID thông thường chỉ nhờ bộ mã hóa. Một số proxy, router và server còn có thể giải mã hoặc chuẩn hóa path nhiều lần, nên **%2E%2E**, **%2F** hay biểu diễn mã hóa kép không nên được coi là cơ chế bảo vệ duy nhất chống path traversal.

Với ID có thể chứa slash, dấu cách hoặc ký tự Unicode, cần kiểm tra **API contract** của server. Percent-encoding có thể biểu diễn slash như dữ liệu, nhưng một số router/proxy **từ chối encoded slash** hoặc giải mã nó trước khi định tuyến. Khi upstream không hỗ trợ ID chứa slash trong một path segment, hãy sử dụng định danh opaque phù hợp hoặc một vị trí tham số do API quy định; không cố vượt qua bằng nhiều lần mã hóa.

Ví dụ các giá trị cần phân loại theo nghiệp vụ:

| Giá trị | Quyết định mẫu | Lý do |
| --- | --- | --- |
| **CUS-7** | Chấp nhận | Đúng định dạng ID minh họa. |
| **CUS/7** | Từ chối nếu ID chỉ được dùng chữ, số, **-**, **_** | Không thuộc hợp đồng ID; việc mã hóa slash không làm hợp lệ hóa dữ liệu. |
| **..** hoặc **.** | Từ chối | Segment đặc biệt; tránh phụ thuộc hành vi chuẩn hóa của nhiều tầng. |
| Chuỗi rỗng | Từ chối | Dễ tạo thiếu segment hoặc route khác ngoài ý muốn. |
| ID dài bất thường | Từ chối theo giới hạn nghiệp vụ | Tránh URL quá dài, log rác và request không cần thiết. |
| **https://evil.example/x** | Từ chối nếu trường chỉ dành cho ID | URL không phải định dạng ID; dữ liệu này không được đổi host. |

**Encoding** trả lời câu hỏi “biểu diễn dữ liệu như thế nào trong URI?”. **Validation** trả lời “dữ liệu này có được phép làm identifier hay không?”. Hai bước phục vụ mục đích khác nhau và thường cần cả hai.

## 5. JDK HttpClient: tạo URI từ base cố định và từng segment đã mã hóa

**JDK HttpClient** gửi request bằng một **java.net.URI** đã hoàn chỉnh; nó không có cùng API URI template như Spring **UriBuilder**. Vì vậy, khi cần điền path variable, có thể dùng một tiện ích chỉ mã hóa **segment dữ liệu** rồi ghép vào **cấu trúc cố định do lập trình viên kiểm soát**.

Ví dụ dưới đây nhận ID thô, từ chối segment rỗng và dot-segment đặc biệt, mã hóa UTF-8 theo các ký tự unreserved, rồi tạo URI:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class CustomerGateway {
    // Được cấu hình/kiểm soát bởi ứng dụng, không lấy từ tham số người dùng.
    private static final URI BASE =
            URI.create("https://api.example.com/v1/");
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public URI customerUri(String customerId) {
        // Chỉ nối một path segment đã được mã hóa vào phần path cố định.
        return URI.create(BASE.toASCIIString()
                + "customers/" + encodePathSegment(customerId));
    }

    private static String encodePathSegment(String raw) {
        Objects.requireNonNull(raw, "path variable must not be null");
        if (raw.isEmpty() || raw.equals(".") || raw.equals("..")) {
            throw new IllegalArgumentException("Invalid path segment");
        }

        byte[] bytes = raw.getBytes(StandardCharsets.UTF_8);
        StringBuilder out = new StringBuilder(bytes.length * 3);
        for (byte value : bytes) {
            int b = value & 0xFF;
            if (isUnreserved(b)) {
                out.append((char) b);
            } else {
                out.append('%');
                out.append(HEX[b >>> 4]);
                out.append(HEX[b & 0x0F]);
            }
        }
        return out.toString();
    }

    private static boolean isUnreserved(int b) {
        return (b >= 'A' && b <= 'Z')
                || (b >= 'a' && b <= 'z')
                || (b >= '0' && b <= '9')
                || b == '-' || b == '.' || b == '_' || b == '~';
    }

    public HttpRequest buildGetRequest(String customerId) {
        return HttpRequest.newBuilder(customerUri(customerId))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    // Phần xử lý response thực tế có thể chọn send hoặc sendAsync.
    public String fetchCustomer(String customerId) throws Exception {
        HttpResponse<String> response = client.send(
                buildGetRequest(customerId),
                HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                    "Upstream returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Điểm chính của ví dụ:

- **BASE** kết thúc bằng **/** và không có query/fragment; path **customers/** là cấu trúc cố định. Hàm mã hóa chỉ áp dụng cho **customerId**, không áp dụng lại cho toàn URL.
- **%** trong chuỗi URI đã hoàn chỉnh được dùng để biểu diễn các escape hợp lệ. **URI.create** ở đây đọc chuỗi percent-encoded đã xây dựng; không tiếp tục áp một encoder khác.
- Dấu **/**, **?**, **#**, **%**, dấu cách và byte UTF-8 không thuộc nhóm unreserved đều được mã hóa, giữ biến ở một vị trí segment.
- **"."** và **".."** bị từ chối trước khi nối. Nếu ID của endpoint có format chặt hơn, thêm bước **validateCustomerId** ở phần 4.
- **HttpClient** được tái sử dụng; redirect bị tắt để minh họa việc giữ request đến upstream đã cấu hình. Redirect policy chỉ là một phần của kiểm soát đích kết nối, không thay thế các biện pháp phòng SSRF.

Chạy riêng **customerUri("a/b ?#%")** sẽ tạo URI có raw path:

~~~text
/v1/customers/a%2Fb%20%3F%23%25
~~~

Tương tự, **customerUri("München")** có raw path:

~~~text
/v1/customers/M%C3%BCnchen
~~~

Giới hạn của ví dụ: **BASE** là hằng số tin cậy theo đúng định dạng; tiện ích này chủ động mã hóa rất chặt và chỉ phù hợp khi nối một segment vào một đường dẫn cố định. Nếu URL có nhiều path segment, query hay optional segment phức tạp, hãy tạo từng segment có chủ đích hoặc dùng thư viện URI builder đủ khả năng. Nếu ID là dữ liệu do client gửi và có thể chứa Unicode UTF-16 không hợp lệ, ứng dụng cần xác định chính sách validation cho dữ liệu ấy; không dựa duy nhất vào việc chuyển chuỗi sang UTF-8.

### 5.1. Vì sao không dùng URI constructor để tự động phân tách segment?

Một cách trông hợp lý nhưng **không đủ** để đảm bảo ID là một path segment:

~~~java
new URI("https", "api.example.com",
        "/v1/customers/" + customerId, null, null);
~~~

Constructor nhận **raw path** cho **toàn bộ** đường dẫn. Nếu **customerId = "a/b"**, slash vẫn có ý nghĩa phân tách trong path; nó không được đánh dấu là dữ liệu của một segment. Constructor này có ích khi làm việc với thành phần URI, nhưng không tự biết phần nào trong tham số **path** là dấu slash cấu trúc và phần nào là slash trong ID.

Tương tự, **URI.normalize()** chỉ chuẩn hóa theo ngữ nghĩa URI; nó không xác thực quyền truy cập hay bảo đảm path vẫn nằm dưới base path dự kiến.

## 6. Spring RestClient: base URL và UriBuilder.pathSegment

Trong ứng dụng Spring có mô hình gọi đồng bộ, **RestClient** hỗ trợ base URL và hàm dựng URI theo template. Dùng **pathSegment** giúp diễn đạt rõ ràng rằng biến thuộc một segment, còn API builder quản lý cú pháp URL:

~~~java
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com/v1")
        .build();

String customerId = "CUS-7";

String body = restClient.get()
        .uri(uriBuilder -> uriBuilder
                .pathSegment("customers", "{customerId}")
                .build(customerId))
        .header("Accept", "application/json")
        .retrieve()
        .body(String.class);
~~~

Đây là một ví dụ ở dạng code trong ứng dụng: biến **restClient** thường được tạo một lần và inject qua dependency injection, còn endpoint minh họa chưa được triển khai thực. Hai đối số truyền vào **pathSegment** tương ứng với **customers** và **{customerId}**, nên lập trình viên không phải tự thêm dấu slash vào từng biến.

Với cấu hình URI builder mặc định của các phiên bản Spring hiện đại, giá trị **template variable** được mã hóa khi mở rộng template. Cách mã hóa còn có thể bị thay đổi qua cấu hình **UriBuilderFactory**. Vì vậy, khi làm việc với ID có ký tự reserved, nên kiểm tra URI thực tế trong integration test và không dựa trên giả định “Spring luôn encode mọi chuỗi đầu vào”.

Nếu muốn thể hiện rõ chính sách mã hóa template/variable tại nơi tạo client, có thể cấu hình factory:

~~~java
import org.springframework.web.util.DefaultUriBuilderFactory;
import org.springframework.web.client.RestClient;

DefaultUriBuilderFactory uriFactory =
        new DefaultUriBuilderFactory("https://api.example.com/v1");
uriFactory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient restClient = RestClient.builder()
        .uriBuilderFactory(uriFactory)
        .build();
~~~

Với chế độ **TEMPLATE_AND_VALUES**, template được xử lý như cấu trúc, còn các giá trị mở rộng được mã hóa chặt hơn như dữ liệu. Đưa **giá trị thô** vào **build(customerId)**; đừng gọi một bộ mã hóa khác trước rồi lại yêu cầu builder mã hóa thêm.

### 6.1. Xây nhiều segment và query đúng chỗ

~~~java
String customerId = "CUS-7";
String orderId = "ORD-42";

String orderJson = restClient.get()
        .uri(uriBuilder -> uriBuilder
                .pathSegment(
                        "customers", "{customerId}", "orders", "{orderId}")
                .queryParam("expand", "items")
                .build(customerId, orderId))
        .retrieve()
        .body(String.class);
~~~

Trong URI kết quả, **expand=items** thuộc query và không trộn vào path. Nếu tên/giá trị query được nhập từ ngoài, truyền qua **queryParam** (và chính sách encoding phù hợp) thay vì tự ghép **?expand=...** vào string path. Cần tách tiếp các concerns khác: query validation, dữ liệu nhạy cảm trong query và giới hạn URL dài là những yêu cầu độc lập.

### 6.2. Phân biệt URI template và URI đã hoàn chỉnh

Tùy overload mà Spring nhận đầu vào khác nhau:

| Cách dùng | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **.uri("/customers/{id}", id)** | Truyền URI template và biến thô | Dùng cơ chế expand/encode của URI builder factory; đảm bảo template có quan hệ đúng với base URL. |
| **.uri(builder -> builder.pathSegment("customers", "{id}").build(id))** | Xây path theo segment có chủ đích | Rõ ràng hơn khi có nhiều đoạn và biến có ký tự đặc biệt. |
| **.uri(URI.create("https://..."))** | Truyền URI hoàn chỉnh | Coi URI đã dựng là giá trị cuối; base URL/encoding template không được áp lại theo cách của overload trên. |

Với Spring, **path(...)** thêm nội dung path theo chuỗi, còn **pathSegment(...)** biểu diễn ranh giới segment. Không đặt thẳng dữ liệu người dùng chứa slash vào **path(...)** với giả định framework sẽ biết đâu là separator hợp lệ.

## 7. Spring WebClient: cùng nguyên tắc URI, khác mô hình nhận response

**WebClient** trả kết quả reactive (**Mono/Flux**) nhưng chiến lược tạo URI tương tự RestClient. Dù API gửi HTTP là blocking, asynchronous hay reactive, **quy tắc phân biệt path và path variable vẫn giữ nguyên**:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com/v1")
        .build();

String customerId = "CUS-7";

Mono<String> customer = webClient.get()
        .uri(uriBuilder -> uriBuilder
                .pathSegment("customers", "{customerId}")
                .build(customerId))
        .retrieve()
        .bodyToMono(String.class);
~~~

Đoạn mã khai báo pipeline; request HTTP trong trường hợp thông thường của WebClient được thực hiện khi Publisher có subscriber. Các chú ý về **baseUrl**, **pathSegment**, giá trị thô và encoding áp dụng như với RestClient. WebClient cũng hỗ trợ cấu hình **uriBuilderFactory(...)** nếu ứng dụng muốn quản lý nhất quán việc expand URI template.

Với cả hai client Spring, có thể tạo factory chung từ cấu hình dịch vụ và sử dụng xuyên suốt để giảm lệch quy tắc encode giữa các call site. Tuy nhiên, **không dùng một factory chung** để vô tình hợp nhất authority của các upstream khác nhau; mỗi upstream nên có base URL, xác thực, timeout, pool và chính sách redirect phù hợp.

## 8. Những cách ghép URI dễ tạo lỗi

### 8.1. Nối ID thẳng vào chuỗi URL

~~~java
String unsafeUrl =
        "https://api.example.com/v1/customers/" + customerId;
~~~

Khi **customerId** chứa **/**, **?**, **#**, **%** hoặc Unicode, kết quả có thể sai cú pháp, mất thông tin hoặc đổi route. Với ID chỉ gồm chữ, số, gạch nối và gạch dưới, đoạn này có thể tình cờ hoạt động nhưng không biểu đạt rõ ranh giới dữ liệu. Ưu tiên builder hoặc bộ mã hóa path segment và validation.

### 8.2. Đặt URI tùy ý của người dùng làm request destination

~~~java
// Không phù hợp nếu targetUrl đến từ dữ liệu người dùng chưa tin cậy.
HttpRequest.newBuilder(URI.create(targetUrl)).GET().build();
~~~

Nếu **targetUrl** có thể là **http://127.0.0.1:...**, một hostname nội bộ, một host do kẻ tấn công quản lý hoặc bị đổi đích qua redirect, client có thể truy cập vị trí không chủ đích. Đây là một dạng rủi ro **server-side request forgery (SSRF)**.

Giải pháp thiết kế cơ bản là **định trước upstream hợp lệ**, để người dùng chỉ quyết định các tham số dữ liệu được kiểm tra. Nếu nghiệp vụ thật sự yêu cầu fetch URL động, cần chính sách bảo vệ riêng: allowlist scheme/host/port, xử lý DNS và địa chỉ IP sau phân giải, chặn destination mạng nội bộ/link-local khi cần, bảo vệ trước redirect đổi host và áp dụng hạn chế egress ở mạng. Chỉ kiểm tra chuỗi host trước khi connect là chưa đủ trước DNS rebinding hoặc thay đổi IP.

### 8.3. Chèn vào toàn bộ path rồi mới mã hóa

~~~text
Giá trị thô: customers/CUS-7/orders/ORD-42
~~~

Nếu mã hóa cả chuỗi trên như **một path segment**, các dấu **/** cố định cũng thành **%2F** và server không còn thấy đúng cấu trúc route. Ngược lại, nếu giữ tất cả dấu slash mà không phân biệt chúng đến từ template hay biến, slash trong ID có thể trở thành segment mới.

**Cấu trúc path** phải được tạo trước bằng các segment cố định. **Mỗi biến** được mã hóa theo vị trí của nó.

### 8.4. Tự giải mã chuỗi nhiều lần hoặc tin vào path sau chuẩn hóa

Giả sử một tầng thấy **%252E%252E** và giải mã thành **%2E%2E**; tầng sau giải mã tiếp thành **..**. Với những hệ thống có nhiều proxy/router/framework và quy tắc chuẩn hóa khác nhau, đây có thể là nguyên nhân lỗi bảo mật hoặc định tuyến. Tránh các hợp đồng giao tiếp mơ hồ như “truyền ID đã URL-encoded, phía nhận sẽ decode tùy tình huống”.

Nếu ứng dụng buộc phải xử lý path từ request ngoài, định nghĩa rõ:

- Tầng nào giải mã URI, số lần giải mã và việc validation chạy trước hay sau giải mã.
- Endpoint cho phép những ký tự nào trong ID.
- Có chấp nhận encoded slash hay không.
- Cần đối chiếu **giá trị logic đã chuẩn hóa** với allowlist và quyền truy cập như thế nào.

**URI.getRawPath()** trả path còn escape; **URI.getPath()** trả path được giải mã. Không dùng giá trị đã giải mã để suy ngược ranh giới segment mà không xem xét dữ liệu có thể chứa slash đã mã hóa.

## 9. Những quy tắc an toàn khi chọn base URL

Path variable chỉ là một phần của thiết kế. Base URL định nghĩa **máy chủ nào** ứng dụng được phép gửi request, vì thế nên được quản lý như cấu hình kết nối:

| Quy tắc | Lý do |
| --- | --- |
| Cấu hình base URL từ nguồn đáng tin cậy, có kiểm soát thay đổi | Tránh dữ liệu nghiệp vụ tự thay đổi nơi gửi request. |
| Kiểm tra scheme **https** và host hợp lệ theo môi trường | Tránh downgrade ngoài chủ đích và typo host. |
| Xác định rõ API prefix, ví dụ **/v1/** | Không làm mất path gốc trong lúc ghép; dễ kiểm thử. |
| Không để base URL chứa query hoặc fragment bất ngờ | Tránh tạo URL không nhất quán hoặc query trùng lặp. |
| Xác định rõ chính sách redirect | 3xx có thể dẫn tới host khác; cần xem chính sách bảo mật và quyền chuyển tiếp header nhạy cảm. |
| Tạo và tái sử dụng client theo upstream | Thống nhất base URL, kết nối, TLS, xác thực, timeout, proxy, retry và quan sát. |
| Không gắn token, mật khẩu hoặc API key vào URL nếu API hỗ trợ header xác thực | URI thường xuất hiện trong access log, proxy, tracing và metrics. |

Nếu cần cấu hình base URL cho nhiều môi trường (dev/test/staging/prod), mỗi môi trường có một base URL rõ ràng. Nên có kiểm tra khởi động để phát hiện scheme, host, port hoặc path prefix không phù hợp trước khi ứng dụng phục vụ lưu lượng.

Đối với các service tích hợp nhiều đối tác, một lớp gateway hoặc wrapper client nên nhận **ID nghiệp vụ** thay vì nhận **URL hoàn chỉnh**. Ví dụ tốt về chữ ký hàm:

~~~java
Customer getCustomer(String customerId);
Order getOrder(String customerId, String orderId);
~~~

Các chữ ký này cho phép tầng tích hợp kiểm soát path template, query, timeout, header và lỗi của từng endpoint. Chữ ký **get(String targetUrl)** làm ranh giới tin cậy khó xác định hơn nếu targetUrl đến từ nhiều nguồn.

## 10. Kiểm thử URI trước cả khi kết nối mạng

Một phần lớn lỗi path có thể phát hiện bằng unit test của hàm tạo URI, **không cần gọi network**. Với code ở phần 5, các ca tối thiểu là:

| Đầu vào customerId | Raw path mong đợi | Điều cần xác nhận |
| --- | --- | --- |
| **CUS-7** | **/v1/customers/CUS-7** | Biến cơ bản, giữ đúng base prefix. |
| **Mai Lan** | **/v1/customers/Mai%20Lan** | Dấu cách thành **%20**. |
| **München** | **/v1/customers/M%C3%BCnchen** | Dữ liệu Unicode theo UTF-8. |
| **a/b** | **/v1/customers/a%2Fb** | Slash là dữ liệu trong segment. |
| **a?b#c** | **/v1/customers/a%3Fb%23c** | Không tạo query/fragment. |
| **a%b** | **/v1/customers/a%25b** | Mã hóa dấu **%** thô đúng một lần. |
| **a%2Fb** | **/v1/customers/a%252Fb** | Không mặc định coi đầu vào là escape sẵn. |
| **"."**, **".."**, rỗng | Ném lỗi validation | Không nhận dot-segment đặc biệt hoặc thiếu ID. |

Ví dụ tự kiểm tra các trường quan trọng trên **URI**:

~~~java
CustomerGateway gateway = new CustomerGateway();
URI uri = gateway.customerUri("a/b ?#%");

assert uri.getScheme().equals("https");
assert uri.getHost().equals("api.example.com");
assert uri.getRawPath().equals("/v1/customers/a%2Fb%20%3F%23%25");
assert uri.getRawQuery() == null;
assert uri.getRawFragment() == null;
~~~

Trong chương trình Java thực tế, **assert** chỉ chạy khi bật assertions (ví dụ **-ea**); với bộ kiểm thử hãy dùng assertion của JUnit hoặc framework test tương ứng để kiểm tra luôn được thực thi.

Với Spring, có thể dựng URI bằng đúng **UriBuilderFactory** dùng trong production và xác nhận **getRawPath()**, **getRawQuery()**, **getHost()** trước khi gửi request. Những phép kiểm tra này đặc biệt hữu ích khi nâng cấp phiên bản Spring hoặc đổi chính sách URI encoding.

Tiếp đó, dùng server giả lập (như **MockWebServer** hoặc **WireMock**) để xác minh request thật sự đến đúng route và server nhận đúng ID. Điều cần phân biệt:

- **Kiểm thử build URI:** xác nhận escaped path, authority, query, fragment và xử lý giá trị không hợp lệ.
- **Kiểm thử tích hợp HTTP:** xác nhận client và server/proxy cùng hiểu encoded slash, Unicode và base prefix.
- **Kiểm thử cấu hình bảo mật:** xác nhận client không tự đổi host qua tham số, redirect hoặc cấu hình sai.
- **Kiểm thử vận hành:** xác nhận timeout, xác thực, retry và log/tracing tương ứng với endpoint đã chọn mà không làm lộ dữ liệu nhạy cảm.

Trong log/metrics, ưu tiên nhãn template như **/v1/customers/{customerId}** thay vì dùng mọi URI có ID cụ thể làm metric label. Điều này giúp tránh độ phân mảnh quá cao (high cardinality) và giảm nguy cơ ghi lộ dữ liệu nhạy cảm. Khi phải log URI cụ thể để chẩn đoán, cần loại bỏ token và thông tin riêng tư theo chính sách ứng dụng.

## 11. Tình huống thực hành: API đơn hàng của đối tác

Giả sử hệ thống quản lý bán hàng gọi một upstream:

~~~text
Base URL:       https://partner.example.com/api/v2
Path template:  /customers/{customerId}/orders/{orderId}
Query:          includeDetails=true
~~~

Yêu cầu: từ hai ID nghiệp vụ thô, xây request GET mà **customerId** và **orderId** mỗi giá trị chiếm đúng một segment; không cho dữ liệu thay host, không mất tiền tố **/api/v2**, có thể mở rộng query bằng builder.

Một hướng triển khai với **WebClient**:

~~~java
WebClient partnerClient = WebClient.builder()
        .baseUrl("https://partner.example.com/api/v2")
        .build();

Mono<OrderDto> order = partnerClient.get()
        .uri(builder -> builder
                .pathSegment(
                        "customers", "{customerId}", "orders", "{orderId}")
                .queryParam("includeDetails", true)
                .build(customerId, orderId))
        .retrieve()
        .bodyToMono(OrderDto.class);
~~~

Ở đây **OrderDto** là kiểu dữ liệu của ứng dụng; **customerId** và **orderId** được nhận từ nghiệp vụ sau validation. URI dự kiến khi **customerId = "CUS-7"**, **orderId = "ORD-42"**:

~~~text
https://partner.example.com/api/v2/customers/CUS-7/orders/ORD-42?includeDetails=true
~~~

Nếu đối tác quy định ID chỉ dùng **[A-Za-z0-9_-]**, code cần từ chối mọi ID ngoài định dạng đó ngay từ validation, ngay cả khi URI builder có thể percent-encode. Nếu đối tác chấp nhận ký tự Unicode hoặc slash trong ID, phải xác nhận rõ quy tắc định tuyến và giải mã của API phía server bằng integration test.

Trong một ứng dụng dùng **RestClient**, phần dựng URI có thể giữ nguyên còn lời gọi kết thúc bằng **retrieve().body(OrderDto.class)**. Với **JDK HttpClient**, có thể tái sử dụng ý tưởng **encodePathSegment** của phần 5 cho từng ID và dùng path/query cố định; không cần áp dụng reactive chỉ để làm URI đúng.

## 12. Checklist trước khi gửi request

Trước khi đưa một HTTP client vào môi trường có tích hợp dịch vụ bên ngoài, hãy xác nhận:

1. Base URL đến từ cấu hình đáng tin cậy, dùng đúng scheme/host/port và tiền tố API.
2. Cấu trúc path là template cố định; không chấp nhận toàn bộ path hay URL tùy ý từ tham số nghiệp vụ.
3. Mỗi path variable được kiểm tra theo hợp đồng ID, truyền ở dạng **thô** và mã hóa đúng **một lần** như dữ liệu của segment.
4. Các dấu **/**, **?**, **#**, **%**, dấu cách, Unicode và dot-segment có các ca kiểm thử cụ thể.
5. Query parameter được thêm bằng API query, không chèn vào path.
6. URI sau khi dựng có **scheme**, **host**, **raw path**, **query** đúng dự kiến; không chứa fragment ngoài ý muốn.
7. Cách xử lý encoded slash, redirect và normalized path đã được xác nhận với upstream và các proxy liên quan.
8. HTTP client sử dụng cấu hình timeout, TLS, connection pool, xác thực và quan sát phù hợp; log không để lộ dữ liệu nhạy cảm.

**Điểm cốt lõi:** URL có phần **cấu trúc** do ứng dụng quyết định và phần **dữ liệu** do nghiệp vụ cung cấp. Giữ hai phần này tách biệt, kiểm tra dữ liệu trước khi chèn và mã hóa theo **đúng thành phần URI** là cách tránh lỗi định tuyến, double encoding và nhiều rủi ro bảo mật trong HTTP client.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — cấu trúc URI, path segment, reserved/unreserved và reference resolution.
- [Java SE URI API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — constructor, resolve, normalize, raw/decoded path.
- [Java SE HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — gửi request bằng URI hoàn chỉnh, chính sách redirect và kết nối.
- [Spring Framework: URI Links](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html) — UriComponentsBuilder và encoding URI template.
- [Spring Framework: REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — cách xây URI với RestClient và WebClient.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — hướng dẫn phòng SSRF khi ứng dụng có khả năng gửi request ra ngoài.
