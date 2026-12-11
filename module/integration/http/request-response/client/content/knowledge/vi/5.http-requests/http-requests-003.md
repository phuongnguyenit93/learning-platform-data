# Header mặc định, header theo request và giá trị nhiều phần tử

## 1. Bối cảnh và mục tiêu học tập

Khi một ứng dụng gọi HTTP API, URI và phương thức cho biết **đang yêu cầu tài nguyên và thao tác nào**, còn **HTTP header** cung cấp thông tin bổ sung để hai phía hiểu và xử lý lời gọi: định dạng dữ liệu, ngôn ngữ mong muốn, thông tin xác thực, mã tương quan, điều kiện cập nhật hoặc chính sách cache.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, HTTP client được thiết kế để tích hợp dịch vụ một cách tin cậy, từ URI, phương thức, header và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường. Bài học thuộc chương **Yêu cầu HTTP**, tập trung vào ba quyết định thường gây lỗi khi triển khai:

1. Header nào nên được cấu hình **mặc định trên client**?
2. Header nào phải được thiết lập **riêng cho từng request**, và khi nào một giá trị cần ghi đè giá trị trước đó?
3. Nếu một header có **nhiều giá trị**, nên gửi nhiều field line hay một chuỗi ngăn cách bằng dấu phẩy, và trường hợp nào tuyệt đối không được gộp?

Sau bài này, bạn có thể phân biệt header mặc định và header theo request; hiểu chính xác thao tác **append** so với **replace**; tạo header với JDK `HttpClient`, Spring `RestClient` và `WebClient`; xử lý response có nhiều giá trị; tránh rò rỉ token giữa các lời gọi và thiết kế bài kiểm thử tại ranh giới HTTP.

## 2. HTTP header được biểu diễn như thế nào?

Ví dụ một request HTTP/1.1 truy vấn tồn kho:

```http
GET /v1/stocks/SKU-42 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Accept-Language: vi-VN, en-US;q=0.7
Authorization: Bearer <access-token>
X-Client-Name: order-service
X-Request-ID: req-8fa3

```

Mỗi **field line** ở HTTP/1.1 có tên header, dấu hai chấm và giá trị. Nhiều thư viện cung cấp mô hình dữ liệu gần giống `Map<String, List<String>>` vì một tên có thể xuất hiện nhiều lần. Tuy nhiên, **có nhiều phần tử trong map không đồng nghĩa mọi header đều có ngữ nghĩa là một danh sách**.

Các đặc điểm quan trọng:

- **Tên header không phân biệt chữ hoa/chữ thường:** `Accept`, `accept` và `ACCEPT` cùng chỉ một field. Không tạo hai cơ chế xử lý khác nhau chỉ vì khác cách viết.
- **Giá trị có cú pháp riêng theo từng field:** `Accept-Language` là một danh sách lựa chọn; `Authorization` diễn đạt thông tin xác thực, thường là một giá trị đơn; `Set-Cookie` ở response có quy tắc đặc biệt.
- **Thứ tự nhiều giá trị có thể mang ý nghĩa:** chẳng hạn trong một số header kiểu danh sách, thứ tự và trọng số có thể ảnh hưởng thương lượng nội dung.
- **Header không thay thế body:** `Content-Type: application/json` chỉ mô tả định dạng nội dung được gửi; JSON vẫn nằm trong body, không nằm trong header.
- **Header tồn tại ở cả request và response:** cùng là cơ chế field nhưng mục đích và ràng buộc khác nhau; ví dụ `Authorization` là request field còn `Set-Cookie` phổ biến ở response.

Trong HTTP/2 và HTTP/3, cách mã hóa trên đường truyền khác HTTP/1.1, nhưng ứng dụng vẫn thao tác với các field có tên và giá trị. HTTP/2 yêu cầu tên field thông thường ở dạng chữ thường trên wire; thư viện đảm nhiệm chuyển đổi. Các pseudo-header như `:method`, `:scheme`, `:authority`, `:path` là một phần cú pháp giao thức và **không phải những header tùy ý để ứng dụng thêm qua API thông thường**.

## 3. Phân biệt ba phạm vi cấu hình header

| Phạm vi | Nội dung phù hợp | Ví dụ | Rủi ro nếu đặt sai chỗ |
| --- | --- | --- | --- |
| **Mặc định cho client** | Giá trị ổn định, dùng chung cho các request đến một API | `Accept: application/json`, `X-Client-Name: order-service` | Mặc định quá rộng khiến API khác nhận nhầm header hoặc che mất yêu cầu của endpoint |
| **Theo request** | Giá trị phụ thuộc người dùng, giao dịch, endpoint hoặc thời điểm gọi | `Authorization`, `X-Request-ID`, `If-Match`, `Idempotency-Key` | Tái sử dụng nhầm token, correlation ID hoặc điều kiện của request trước |
| **Do transport quản lý** | Field phản ánh kết nối, nội dung thực tế hoặc phiên bản HTTP | `Host`/`:authority`, `Content-Length`, một số field liên quan connection | Tự gán sai khiến request không hợp lệ hoặc bị proxy/server từ chối |

**Header mặc định** giúp tránh lặp lại cấu hình trên hàng chục lời gọi đến cùng API. **Header theo request** giúp từng yêu cầu mang đúng danh tính, ngữ cảnh và chính sách của nó. Mức ưu tiên cụ thể khi hai nguồn cùng đặt một tên header phải theo **API và cấu hình của thư viện đang dùng**.

Ví dụ dịch vụ Đặt hàng gọi API Tồn kho:

- Mọi lời gọi cùng yêu cầu JSON → đặt `Accept: application/json` mặc định.
- Mỗi lời gọi có request ID riêng để truy vết → đặt `X-Request-ID` theo request.
- Mỗi người dùng hoặc mỗi lần cấp token có giá trị Bearer khác nhau → gắn `Authorization` tại thời điểm gửi theo cơ chế cấp quyền.
- Endpoint cập nhật có ETag → gắn `If-Match` chỉ với request cập nhật tương ứng.

Không nên gọi cấu hình mặc định là “toàn cục cho mọi server”. Một client chuyên gọi API Tồn kho có thể có cấu hình hợp lý khác một client chuyên gọi API Thanh toán.

## 4. Thêm giá trị hay thay thế giá trị?

Hãy hình dung một request builder đã có:

```http
Accept-Language: vi-VN
```

Ứng dụng thực hiện hai loại thao tác:

| Thao tác | Ý nghĩa | Kết quả logic |
| --- | --- | --- |
| **Add / append** | Thêm giá trị vào tên header đã tồn tại | `Accept-Language` có hai giá trị `vi-VN` và `en-US;q=0.7` |
| **Set / replace** | Đặt lại tên header với một giá trị hoặc một danh sách mới | Chỉ còn giá trị mới cho `Accept-Language` |

Một số thư viện phân biệt bằng tên API rất rõ: trong JDK `HttpRequest.Builder`, `header(name, value)` **thêm** giá trị còn `setHeader(name, value)` **thay thế** các giá trị của tên đó trên builder. Trong Spring `HttpHeaders`, `add(name, value)` thêm một giá trị, còn `set(name, value)` đặt lại giá trị.

**Không suy luận “gọi `header()` lần thứ hai là ghi đè”**. Hành vi phải được đọc từ tài liệu API tương ứng. Khi cần đúng một giá trị cho `Authorization` hoặc `X-Request-ID`, thao tác **set/replace** thường rõ ý hơn thao tác add.

### 4.1. Header mặc định có bị request ghi đè không?

Trong Spring `RestClient.Builder.defaultHeader(...)` và `WebClient.Builder.defaultHeader(...)`, mặc định được áp dụng **khi request chưa chứa header cùng tên**. Nếu request đã đặt header đó thì giá trị ở request được ưu tiên theo cơ chế mặc định của builder.

Ví dụ:

```text
Client default: Accept = application/json
Request A:      không đặt Accept
  => A sử dụng mặc định application/json

Request B:      Accept = application/problem+json
  => B sử dụng Accept riêng theo request
```

Nếu tự viết interceptor/filter để thêm “header mặc định”, thứ tự và cách ghi đè có thể khác. Vì vậy nên chọn **một nơi sở hữu chính sách**, tránh vừa đặt trong builder vừa đặt lặp qua interceptor hoặc filter gây xung đột.

## 5. Header nhiều giá trị không đồng nghĩa cứ nối bằng dấu phẩy

Theo ngữ nghĩa HTTP, một số field được định nghĩa có **cú pháp danh sách**. Khi cần, nhiều field line cùng tên có thể được gộp theo cú pháp của field đó, thường bằng dấu phẩy **theo đúng thứ tự các giá trị**.

Ví dụ `Accept-Language` cho phép nhiều lựa chọn:

```http
Accept-Language: vi-VN
Accept-Language: en-US;q=0.7
```

Về nội dung danh sách, biểu diễn tương đương thường là:

```http
Accept-Language: vi-VN, en-US;q=0.7
```

Trong ví dụ này, `q=0.7` là trọng số ưu tiên thấp hơn mức mặc định của `vi-VN`. Tuy nhiên, **không áp dụng quy tắc dấu phẩy cho một field bất kỳ**. Phải đọc cú pháp mà HTTP specification hoặc hợp đồng API định nghĩa cho tên đó.

| Header | Có thể có nhiều giá trị? | Cách hiểu đúng |
| --- | --- | --- |
| `Accept` | Có, theo cú pháp danh sách | Nhiều media range; có thể diễn đạt trong một field line bằng dấu phẩy |
| `Accept-Language` | Có, theo cú pháp danh sách | Nhiều thẻ ngôn ngữ và trọng số |
| `Cache-Control` | Có nhiều directive | Có thể biểu diễn danh sách directive theo cú pháp của field |
| `Authorization` | Không nên tạo nhiều credential độc lập cho cùng request | Chọn đúng một scheme/giá trị theo contract; không gộp token bằng dấu phẩy |
| `Content-Type` | Thường là một media type mô tả body | Không biến hai kiểu dữ liệu khác nhau thành danh sách tùy tiện |
| `Set-Cookie` (response) | Có thể xuất hiện nhiều field line | **Giữ từng field line riêng; không gộp thành một chuỗi dấu phẩy** |
| `Cookie` (request) | Cú pháp riêng cho cặp cookie | Cookie-pair thường ngăn cách bằng dấu chấm phẩy; không tự dùng dấu phẩy |
| Header tùy chỉnh `X-...` | Tùy hợp đồng API | Phải định nghĩa việc gửi một, nhiều dòng hay danh sách có ý nghĩa gì |

**Vì sao `Set-Cookie` đặc biệt?** Mỗi field line mang một cookie cùng các thuộc tính; giá trị `Expires` có thể chứa dấu phẩy trong ngày tháng. Nếu gộp thô các field `Set-Cookie` với `,`, client có thể làm hỏng khả năng phân tách cookie.

Ví dụ response:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/; SameSite=Lax
```

Đây là **hai field line `Set-Cookie`**, không phải lời mời để nối thành `Set-Cookie: sid=abc; ..., theme=dark; ...`. Dùng cookie jar hoặc cơ chế quản lý cookie chuyên dụng nếu ứng dụng thực sự cần lưu/gửi lại cookie.

### 5.1. Một chuỗi chứa dấu phẩy cũng chưa chắc là danh sách đơn giản

Ngay với field kiểu danh sách, một giá trị có thể chứa chuỗi đặt trong dấu nháy hoặc các thành phần cú pháp khác. Vì vậy **không phân tích mọi header bằng `value.split(",")`**. Hãy dùng parser phù hợp với loại field nếu cần diễn giải ngữ nghĩa. Đồng thời, `getFirst(...)` hoặc `firstValue(...)` của thư viện thường trả về **giá trị field line đầu tiên**, không nhất thiết là phần tử đầu tiên sau khi parse danh sách.

## 6. JDK `HttpClient`: header nằm ở từng `HttpRequest`

Từ Java 11, `java.net.http.HttpClient` được tạo và tái sử dụng để quản lý kết nối, timeout kết nối và cách gửi. **JDK `HttpClient.Builder` không có API `defaultHeader(...)` tương đương Spring**. Header thường được cấu hình trên từng `HttpRequest.Builder`; nếu nhiều request dùng chung giá trị, ứng dụng tạo một lớp factory/helper để thêm header nhất quán.

Ví dụ Java 11+:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public final class InventoryHttpGateway {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private static HttpRequest.Builder newRequest(URI uri) {
        // Giả lập default headers của riêng adapter.
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("X-Client-Name", "order-service");
    }

    public static HttpRequest createRequest(String token, String requestId) {
        return newRequest(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
                .GET()
                .header("Accept-Language", "vi-VN")
                .header("Accept-Language", "en-US;q=0.7")
                .setHeader("Authorization", "Bearer " + token)
                .setHeader("X-Request-ID", requestId)
                .build();
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {
        // Token/request ID chỉ là giá trị minh họa.
        HttpRequest request = createRequest("demo-token", "req-8fa3");
        List<String> languages =
                request.headers().allValues("Accept-Language");
        System.out.println("Language field values: " + languages);

        // Chỉ gửi khi endpoint thực đã được cấu hình.
        // HttpResponse<String> response = CLIENT.send(
        //         request, HttpResponse.BodyHandlers.ofString());
    }
}
```

`inventory.example.com` là host minh họa. Điểm cần quan sát:

- `newRequest(...)` thể hiện **quy ước mặc định của adapter**, không phải cơ chế mặc định tích hợp trong JDK client.
- Gọi `header("Accept-Language", ...)` hai lần **thêm hai giá trị** vào cùng một tên trong builder.
- Gọi `setHeader("Authorization", ...)` và `setHeader("X-Request-ID", ...)` **thay các giá trị cùng tên** nếu trước đó đã được đặt.
- `HttpRequest.headers().allValues(...)` trả các giá trị gắn với tên header trên request; **không phải bộ parser ngữ nghĩa cho các phần tử danh sách**.
- Nếu muốn thay `Accept` mặc định trong factory cho một endpoint đặc biệt, có thể gọi `setHeader("Accept", "application/problem+json")` trên builder trước khi `build()`.

Khi gọi API thật, nên cấu hình URI/timeout, kiểm tra response status và lỗi mạng riêng. **Không in toàn bộ `request.headers()` trong log** vì có thể chứa token.

## 7. Spring `RestClient`: mặc định ở builder, chi tiết ở request

Trong ứng dụng Spring MVC đồng bộ, `RestClient` (Spring Framework 6.1+) hỗ trợ cấu hình header mặc định qua `RestClient.Builder.defaultHeader(...)`. Khi gọi một endpoint, bạn tiếp tục đặt giá trị riêng bằng `header(...)` hoặc tùy biến `HttpHeaders` qua `headers(...)`.

Ví dụ:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class StockClient {
    private final RestClient client = RestClient.builder()
            .baseUrl("https://inventory.example.com")
            .defaultHeader(HttpHeaders.ACCEPT,
                    MediaType.APPLICATION_JSON_VALUE)
            .defaultHeader("X-Client-Name", "order-service")
            .build();

    public Stock fetch(String token, String requestId) {
        return client.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .headers(headers -> {
                    // Theo từng request: token và request ID riêng.
                    headers.setBearerAuth(token);
                    headers.set("X-Request-ID", requestId);

                    // Một field kiểu danh sách có nhiều giá trị.
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN");
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "en-US;q=0.7");
                })
                .retrieve()
                .body(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

Đối tượng `RestClient` được tái sử dụng, còn header theo request được đặt khi tạo lời gọi. Spring có thể chuyển JSON thành `Stock` qua message converter phù hợp. `retrieve()` mặc định xử lý status 4xx/5xx như lỗi theo cơ chế của Spring; đó là bài toán riêng với cách tạo header.

Trong `headers(headers -> ...)`, đối tượng Spring `HttpHeaders` có các thao tác:

| Thao tác | Tác dụng | Ví dụ |
| --- | --- | --- |
| `headers.add(name, value)` | Thêm một giá trị vào tên đang có | Hai tùy chọn `Accept-Language` |
| `headers.set(name, value)` | Đặt lại thành giá trị mới | `X-Request-ID` |
| `headers.setBearerAuth(token)` | Đặt `Authorization: Bearer ...` | Token hiện tại của lời gọi |
| `headers.get(name)` | Lấy danh sách chuỗi giá trị được lưu | Kiểm tra dữ liệu header |
| `headers.getFirst(name)` | Lấy chuỗi giá trị đầu tiên nếu có | Header đơn giá trị theo contract |

Nếu chỉ endpoint này cần một kiểu nội dung chấp nhận khác, có thể dùng `.accept(MediaType.APPLICATION_XML)` trên request để đặt `Accept` riêng. Vì request đã có `Accept`, giá trị mặc định từ builder không được bổ sung theo cơ chế `defaultHeader`. Mỗi endpoint cần quyết định đúng representation mà server hỗ trợ.

## 8. Spring `WebClient`: áp dụng cùng nguyên tắc trong pipeline reactive

`WebClient` phù hợp với codebase Spring WebFlux và cách phối hợp response bằng `Mono`/`Flux`. Nó cũng có `WebClient.Builder.defaultHeader(...)` và cho phép chỉnh header theo request.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveStockClient {
    private final WebClient client = WebClient.builder()
            .baseUrl("https://inventory.example.com")
            .defaultHeader(HttpHeaders.ACCEPT,
                    MediaType.APPLICATION_JSON_VALUE)
            .defaultHeader("X-Client-Name", "order-service")
            .build();

    public Mono<Stock> fetch(String token, String requestId) {
        return client.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set("X-Request-ID", requestId);
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN");
                    headers.add(HttpHeaders.ACCEPT_LANGUAGE, "en-US;q=0.7");
                })
                .retrieve()
                .bodyToMono(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

Đặt token trong method `fetch(...)` cho thấy token thuộc **ngữ cảnh request**, không được đóng băng khi build client. Nếu token được lấy bất đồng bộ, hãy thiết kế filter hoặc pipeline phù hợp; không chặn event loop chỉ để lấy token. Cũng không gọi `subscribe()` thủ công trong service để gửi request rồi làm mất sự liên kết với lifecycle của caller: thông thường trả `Mono<Stock>` để bên gọi/framework điều phối.

Giống `RestClient`, header mặc định chỉ được áp dụng khi request chưa đặt tên đó. Trong hệ thống có `ExchangeFilterFunction` để gắn authentication/tracing, cần thống nhất **nguồn chịu trách nhiệm** và thứ tự filter để tránh vô tình ghi đè header người gọi đã cung cấp.

## 9. Khi nào nên dùng `header(...)`, khi nào nên dùng `set(...)`?

Một nguyên tắc hữu ích là **xem ý nghĩa của tên header trước khi chọn API**:

- Với **giá trị đơn theo contract**, hãy dùng thao tác set/replace phù hợp để không tích lũy giá trị từ nhiều tầng. Các ví dụ thường gặp là `Authorization`, `X-Request-ID`, `Idempotency-Key`, `If-Match`.
- Với **field kiểu danh sách**, hãy thêm các phần tử khi hợp đồng cho phép; cân nhắc tạo một chuỗi danh sách đã định dạng rõ ràng hoặc nhiều giá trị qua API thư viện. Đừng phụ thuộc vào việc mạng có giữ nguyên từng dòng hay gộp lại, khi semantics của field cho phép cả hai.
- Với **header do thư viện/transport quản lý**, tránh tự đặt một cách thủ công. Ví dụ tự ép `Content-Length` sai với body thực tế gây lỗi truyền tải; thao tác `Host`/`:authority` cũng có quy tắc riêng.
- Với **header được sinh bởi middleware**, xác định một chính sách cụ thể: nếu caller đã truyền correlation ID hợp lệ, hệ thống sẽ giữ hay tạo mới? Tránh vừa thêm tại controller vừa thêm trong interceptor dẫn đến hai ID.

### 9.1. Ví dụ phân biệt `Accept` với `Content-Type`

`Accept` diễn đạt **định dạng response mà client mong đợi**. `Content-Type` diễn đạt **định dạng body đang gửi**.

```http
POST /v1/orders HTTP/1.1
Host: orders.example.com
Accept: application/json
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
```

Trong lời gọi `GET` không gửi body, đặt `Content-Type: application/json` thường không cần thiết; có thể khiến người đọc hoặc một số thành phần tích hợp hiểu nhầm ý định của request. `Accept` lại hữu ích để thương lượng response cho cả `GET` và `POST`.

Trong Spring, `contentType(MediaType.APPLICATION_JSON)` nên được đặt khi gửi body JSON phù hợp, còn `accept(MediaType.APPLICATION_JSON)` là lựa chọn định dạng response. JDK `HttpClient` yêu cầu xây body và đặt header phù hợp nếu server cần; thư viện có thể tự quản lý các header về framing và độ dài.

### 9.2. `Idempotency-Key` không phải giá trị mặc định

Nếu một API thanh toán hỗ trợ `Idempotency-Key`, key được gắn với **một thao tác nghiệp vụ cụ thể**. Lúc retry *cùng thao tác đó*, phải tái sử dụng key theo hợp đồng server; sang thao tác thanh toán mới cần key phù hợp khác. Đặt một key chung làm header mặc định cho mọi request là sai ngay cả khi HTTP client gửi thành công.

Tương tự, `If-Match` phải lấy ETag của tài nguyên đang cập nhật; không được dùng một ETag chung giữa các tài nguyên.

## 10. Header nào cần để transport quyết định?

Một số header phụ thuộc trực tiếp cách client gửi nội dung và phiên bản HTTP; ứng dụng nên ưu tiên API cấp cao, để transport tạo thông tin tương ứng.

| Field | Lý do cần thận trọng |
| --- | --- |
| `Host` / `:authority` | Biểu diễn đích của request; được suy ra từ URI, chịu ràng buộc theo phiên bản HTTP và proxy |
| `Content-Length` | Phải khớp chính xác số byte body trên đường truyền; thư viện thường quyết định framing |
| `Transfer-Encoding` | Gắn với quy tắc truyền HTTP/1.1; không sử dụng tùy tiện trong HTTP/2 |
| `Connection`, `Keep-Alive`, `Upgrade` | Liên quan kết nối/hop-by-hop; HTTP/2 và HTTP/3 không cho phép các field connection-specific theo cách HTTP/1.1 |
| `Accept-Encoding` | Liên quan nén phản hồi; cần kiểm tra client/connector có tự giải nén và quản lý header tương ứng hay không |
| `Cookie` / `Set-Cookie` | Có quy tắc cookie riêng; quản lý qua cookie store khi cần thay vì nối chuỗi thủ công |

Nhiều thư viện từ chối hoặc giới hạn một số **restricted header**. Chẳng hạn, JDK `HttpRequest.Builder` có thể ném `IllegalArgumentException` khi ứng dụng cố gán field không được phép. Đừng tìm cách vượt cơ chế kiểm tra này trừ khi đang thực sự giải quyết một yêu cầu tương thích đã được đánh giá rõ.

Với HTTP/2/3, header field name trên wire có quy định riêng và các pseudo-header không được đối xử như header thông thường. Nhiệm vụ của ứng dụng là cung cấp **ngữ nghĩa HTTP** đúng, còn thư viện và connector chịu trách nhiệm biểu diễn theo giao thức.

## 11. Bảo mật: token, dữ liệu đầu vào và rò rỉ giữa request

Header có thể chứa thông tin rất nhạy cảm:

- `Authorization: Bearer ...` hoặc thông tin Basic Authentication;
- `Cookie`, `Set-Cookie`, `Proxy-Authorization`;
- khóa API đặt trong header tùy chỉnh;
- một số header định danh, dữ liệu người dùng hoặc trace baggage có chứa thông tin cá nhân.

**Không ghi nguyên bộ header ra log.** Nếu cần chẩn đoán, chỉ log danh sách field được phép và che hoàn toàn hoặc một phần giá trị nhạy cảm theo chính sách. Metric nên ghi **tên tuyến API chuẩn hóa**, status và thời gian; không dùng token hay request ID làm metric label có số lượng giá trị không giới hạn.

### 11.1. Không giữ token của người dùng trong header mặc định dùng chung

Một client được tái sử dụng cho nhiều request là cách tốt để quản lý kết nối. Tuy nhiên, **không cập nhật một map header mutable dùng chung mỗi khi có người dùng mới**:

```text
Request A: set Authorization = token-A
Request B: set Authorization = token-B trên cùng map mutable
Request A: gửi muộn và vô tình mang token-B
```

Thay vào đó, hãy giữ client hoặc factory **cấu hình ổn định** và tạo request mới với token, request ID riêng. Nếu hệ thống dùng token máy chủ cấp cho ứng dụng và cần refresh, dùng cơ chế cung cấp token an toàn theo thời điểm gọi, không giả định token cố định vĩnh viễn.

### 11.2. Chống chèn ký tự điều khiển vào header

Nếu header chứa dữ liệu từ người dùng, không nối trực tiếp chuỗi có `\r` hoặc `\n` thành dòng HTTP. Lỗi **CRLF/header injection** có thể làm thay đổi ranh giới field trong những client hoặc proxy xử lý không an toàn. Các builder hiện đại thường kiểm tra ký tự không hợp lệ; ứng dụng vẫn phải giới hạn nội dung, độ dài và giá trị được phép cho các field như request ID hoặc tên tenant.

Ví dụ `X-Request-ID` do client sinh ra theo định dạng đã xác định sẽ an toàn và nhất quán hơn việc nhận chuỗi bất kỳ từ nguồn không tin cậy. Nếu truyền tiếp ID từ bên ngoài, hãy kiểm tra nó trước khi dùng.

### 11.3. Redirect và truyền credential

Nếu HTTP client đi theo redirect sang một host khác, chính sách truyền `Authorization` và cookie phải được xem xét kỹ. Không thiết kế interceptor tự động gắn token của API A vào **mọi** URL được redirect đến. Xác thực phải gắn với đích được phép; thư viện có thể có cơ chế lọc riêng, nhưng không nên coi đó là lý do bỏ qua kiểm tra luồng redirect.

## 12. Header phục vụ quan sát và truy vết

Trong hệ thống tích hợp nhiều dịch vụ, header có thể truyền ngữ cảnh của cùng một giao dịch:

```mermaid
sequenceDiagram
    participant Client as Ứng dụng đặt hàng
    participant API as API tồn kho
    participant Logger as Log / Trace
    Client->>API: GET /v1/stocks/SKU-42
    Note over Client,API: X-Request-ID: req-8fa3
    API-->>Client: 200 OK
    Client->>Logger: Ghi status, latency, request ID
```

Hệ thống có thể sử dụng `X-Request-ID` theo hợp đồng nội bộ, hoặc các header theo **W3C Trace Context** như `traceparent` và `tracestate` khi có công cụ tracing tương thích. Header `baggage` cũng có thể được truyền theo chuẩn liên quan, nhưng cần kiểm soát kích thước và dữ liệu nhạy cảm.

Nên để một thành phần instrumentation/tracing chịu trách nhiệm tạo và truyền ngữ cảnh, tránh code nghiệp vụ và filter đều thêm cùng một header. Khi request được retry, hệ thống cần quyết định correlation ID giữ nguyên cho thao tác logic hay ghi thêm ID cho từng attempt để quan sát đầy đủ; **không tái sử dụng request ID toàn cục cho mọi lần gọi**.

Header theo dõi không thay thế timeout/retry. Nó chỉ giúp trả lời: request đã đi đến đâu, trả status nào, mất bao lâu và có được gửi lại không.

## 13. Đọc nhiều giá trị ở response

Khi nhận HTTP response, ứng dụng có thể cần đọc các field lặp lại. Với JDK:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

List<String> cacheControls =
        response.headers().allValues("Cache-Control");
List<String> setCookies =
        response.headers().allValues("Set-Cookie");

// Không nối setCookies bằng dấu phẩy.
```

Đoạn này giả định các biến `client` và `request` đã được tạo trước đó. `allValues(...)` trả danh sách chuỗi giá trị theo các field line được lưu. Nếu một server gửi `Cache-Control: private, max-age=60` trong **một** dòng, danh sách có thể chứa **một chuỗi** có dấu phẩy; đó không phải hai chuỗi đã được parse. Với `Set-Cookie`, giữ các giá trị riêng hoặc dùng cookie handler chuyên dụng.

Trong Spring, `HttpHeaders.get(name)` có thể trả danh sách chuỗi, còn `getFirst(name)` chỉ lấy giá trị đầu tiên. Khi xử lý một header theo cú pháp riêng, **đừng coi `getFirst` là parser đầy đủ**. Các tầng proxy có thể gộp những field kiểu danh sách, nên bài kiểm thử nên kiểm tra ý nghĩa, không ràng buộc một cách biểu diễn wire duy nhất nếu specification cho phép nhiều cách.

## 14. Kiểm thử header tại ranh giới HTTP

Kiểm thử unit thuần của một method gọi `headers.add(...)` không đủ để chứng minh request thực tế đúng. Nên dùng **HTTP test server** có thể ghi nhận method, URI, header và body của request, sau đó trả response có cấu hình rõ ràng. Những tình huống quan trọng:

| Kịch bản | Cấu hình | Kỳ vọng |
| --- | --- | --- |
| Header mặc định được áp dụng | Client mặc định `Accept: application/json`, request không đặt `Accept` | Server nhận đúng `Accept` |
| Header request ghi đè mặc định | Request đặt `Accept: application/xml` | Server thấy giá trị riêng của request, không bị ghép sai với mặc định |
| Header đơn giá trị | Hai tầng cùng có ý định đặt `X-Request-ID` | Chỉ một ID cuối cùng theo chính sách |
| Header nhiều giá trị | `Accept-Language` gồm `vi-VN` và `en-US;q=0.7` | Server diễn giải được hai lựa chọn và trọng số đúng |
| Token không lẫn giữa request | Gửi liên tiếp hoặc đồng thời request A/B với token khác nhau | Mỗi request chỉ mang credential của chính nó |
| Response có nhiều `Set-Cookie` | Test server trả hai field line | Client không gộp thành một cookie sai |
| Xử lý body | POST JSON, GET không body | `Content-Type` phù hợp POST; GET không bị gán body/content type không cần thiết |
| Header không hợp lệ | Request ID có CR/LF hoặc vượt giới hạn | Bị từ chối/được kiểm soát theo chính sách, không tạo thêm field |
| Redirect | API trả redirect đến host khác | Token không bị phát tán ra đích không được phép |
| Truy vết và log | Bật logging/tracing | Có correlation ID, thời gian; token và dữ liệu nhạy cảm không xuất hiện trong log |

Một số chi tiết cần kiểm chứng:

1. **Tên header không phân biệt hoa/thường:** cố tình đọc `accept-language` khi phía gửi dùng `Accept-Language` để kiểm tra API thư viện hoạt động đúng.
2. **Không cố định số field line trên wire cho field kiểu danh sách:** proxy hoặc transport có thể gộp chúng hợp lệ; hãy xác minh semantics và các giá trị mà server nhận.
3. **Kiểm tra lỗi do cấu hình xung đột:** thử interceptor/filter tự thêm `Authorization` hoặc `X-Request-ID` để phát hiện header kép trước production.
4. **Kiểm thử mạng bất thường** kết hợp timeout/retry: mỗi attempt phải lấy đúng header hiện hành và không tạo idempotency key mới cho cùng một thao tác được retry.
5. **Không gọi API thật làm đơn vị kiểm thử cơ bản:** test server giúp xác minh tính đúng đắn và lặp lại được; kiểm thử tích hợp với đối tác dùng để kiểm tra contract trên môi trường thực.

## 15. Ví dụ thiết kế adapter có trách nhiệm rõ ràng

Một adapter HTTP có thể phân chia trách nhiệm như sau:

```mermaid
flowchart LR
    S["Service nghiệp vụ"] --> F["Request factory / adapter"]
    F --> C["HTTP client dùng lại"]
    C --> A["API đối tác"]
    P["Default headers: Accept, X-Client-Name"] --> F
    R["Per-request: Authorization, Request-ID, ETag"] --> F
    A --> X["Response: status, headers, body"]
    X --> S
```

Trong thiết kế này:

- **Request factory** giữ các quy tắc chung, nhưng nhận tham số riêng cho từng lời gọi.
- **HTTP client** được tái sử dụng để quản lý kết nối và cấu hình transport, tránh tái tạo liên tục.
- **Authentication/tracing** có nguồn chịu trách nhiệm duy nhất; dữ liệu thay đổi theo request không lưu trong một map chung có thể bị ghi đè giữa các thread.
- **Response mapper** diễn giải status, body và những header quan trọng theo contract; chẳng hạn đọc `Retry-After` khi nhận `429`/`503` hoặc đọc ETag để cập nhật có điều kiện.

Một tình huống thực tế: dịch vụ Đặt hàng gọi Tồn kho bằng `GET` và nhận `200` cùng ETag. Khi muốn cập nhật tài nguyên, ứng dụng tạo request `PUT` với `If-Match` bằng ETag của **chính tài nguyên đó**. `If-Match` là header theo request, không phải header mặc định. Nếu server trả `412 Precondition Failed`, ứng dụng xử lý xung đột phiên bản; việc thêm retry bừa bãi hoặc dùng ETag khác có thể phá vỡ tính đúng đắn dữ liệu.

## 16. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
| --- | --- |
| “Header viết khác chữ hoa/chữ thường là hai header khác nhau.” | Tên field HTTP không phân biệt hoa/thường. |
| “`header()` lần thứ hai luôn ghi đè lần đầu.” | Phụ thuộc API; trong JDK `HttpRequest.Builder`, `header` thêm còn `setHeader` thay thế. |
| “Mọi header có nhiều giá trị đều có thể nối bằng dấu phẩy.” | Chỉ gộp khi cú pháp field cho phép; `Set-Cookie` phải giữ riêng. |
| “`getFirst` đọc được mọi phần tử trong một header danh sách.” | Nó lấy giá trị đầu tiên được lưu; việc parse danh sách cần xử lý riêng. |
| “Token là header mặc định thích hợp cho shared client.” | Token thay đổi theo người dùng/ngữ cảnh phải được gắn an toàn theo từng request. |
| “GET nhận JSON thì phải có `Content-Type: application/json`.” | `Accept` mô tả response mong muốn; `Content-Type` mô tả request body đang gửi. |
| “Tự đặt `Content-Length` giúp client chính xác hơn.” | Transport cần tính framing theo body thực tế, đặc biệt khi streaming và HTTP/2. |
| “Log toàn bộ header rất hữu ích và vô hại.” | Có thể làm lộ Bearer token, cookie, khóa API và dữ liệu nhạy cảm. |
| “Retry chỉ cần gửi lại request với bất kỳ header nào.” | Credential, trace và idempotency key phải tuân theo chính sách của chính thao tác. |

## 17. Tổng kết

**Header mặc định** dành cho chính sách ổn định của một client/API; **header theo request** dành cho danh tính, giao dịch và điều kiện riêng của lời gọi; còn **header nhiều giá trị** cần được xây và đọc theo cú pháp của từng field. Tên header không phân biệt chữ hoa/thường, nhưng ý nghĩa giá trị không thể suy ra bằng cách đếm số dòng hay tách mọi chuỗi theo dấu phẩy.

Với **JDK `HttpClient`**, tạo `HttpRequest.Builder` và dùng `header` để thêm, `setHeader` để thay thế; muốn có header mặc định có thể xây request factory. Với **Spring `RestClient` và `WebClient`**, đặt cấu hình chung qua `defaultHeader`, đặt giá trị riêng qua request và dùng `HttpHeaders.add/set` phù hợp. Để client tích hợp tin cậy, còn phải kiểm soát credential, tracing, header do transport quản lý, retry, giới hạn tải và kiểm thử kết quả trên HTTP test server.
