# Trình tự học từ một lời gọi đến tích hợp có khả năng vận hành

Một lời gọi HTTP chạy thành công trên máy lập trình chỉ chứng minh rằng **một yêu cầu đã nhận được một phản hồi trong điều kiện cụ thể**. Một tích hợp có khả năng vận hành phải tiến thêm nhiều bước: gửi đúng dữ liệu, phân biệt lỗi nghiệp vụ và lỗi hạ tầng, giới hạn thời gian chờ, xử lý sự cố tạm thời mà không tạo tác dụng phụ, dùng kết nối hiệu quả, bảo vệ thông tin nhạy cảm và cung cấp đủ bằng chứng để chẩn đoán khi gặp sự cố.

Trong phạm vi **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, lộ trình này kết nối các khái niệm URI, phương thức, header, request/response, xác thực, timeout, retry và quản lý kết nối với các lựa chọn triển khai bằng JDK `HttpClient`, Spring `RestClient` và `WebClient`. Mục tiêu không phải học thuộc từng API riêng lẻ mà là biết **khi nào cần thêm một cơ chế, nó giải quyết rủi ro gì và cách chứng minh nó hoạt động**.

## 1. Tình huống xuyên suốt và đích đến

Giả sử ứng dụng bán hàng cần hỏi dịch vụ kho về số lượng còn lại của một mã hàng (SKU), sau đó có thể gửi yêu cầu giữ hàng khi khách đặt mua:

- `GET /api/stocks?sku=ABC-001`: tra cứu tồn kho, không làm thay đổi trạng thái phía kho.
- `POST /api/reservations`: tạo yêu cầu giữ hàng, có thể làm thay đổi trạng thái và vì vậy cần xử lý khác với GET.
- Dịch vụ kho yêu cầu `Authorization: Bearer <token>`, trao đổi JSON qua HTTPS và có thể trả lỗi, phản hồi chậm hoặc ngắt kết nối bất ngờ.

Ở cuối lộ trình, người học cần giải thích được **một yêu cầu đã được gửi đi hay chưa, điều gì có thể đã xảy ra khi timeout, liệu có thể gửi lại, và phải tìm bằng chứng ở đâu**. Đây là những câu hỏi quyết định độ tin cậy của một HTTP client trong môi trường thực.

| Chặng | Câu hỏi phải trả lời | Kết quả kiểm chứng được |
| --- | --- | --- |
| 0. Hợp đồng | Gọi endpoint nào, gửi gì, nhận gì? | Bảng contract, mẫu request/response và danh sách mã lỗi |
| 1. Lời gọi đầu tiên | Tạo và gửi request hợp lệ thế nào? | Một GET chạy thành công, đọc được status, header, body |
| 2. Diễn giải phản hồi | 2xx, 4xx, 5xx và lỗi mạng khác nhau ra sao? | Các nhánh kết quả và ngoại lệ được phân loại rõ |
| 3. Thời gian chờ | Bao lâu phải dừng chờ và còn ngân sách bao nhiêu? | Timeout kết nối, timeout yêu cầu và hạn chót tổng thể |
| 4. Phục hồi có kiểm soát | Điều kiện nào cho phép retry? | Số lần thử hữu hạn, backoff, jitter, idempotency |
| 5. Tài nguyên và an toàn | Nhiều lời gọi đồng thời có gây quá tải, rò rỉ dữ liệu không? | Tái sử dụng client, giới hạn tải, HTTPS và bí mật an toàn |
| 6. Vận hành | Khi lỗi ở production, tìm nguyên nhân bằng gì? | Log, metric, trace và ngưỡng cảnh báo |
| 7. Kiểm chứng | Điều kiện mạng xấu có làm hệ thống xử lý sai không? | Bộ ca kiểm thử với mock server và lỗi được mô phỏng |

Lộ trình có tính tích lũy. Chỉ chuyển sang chặng tiếp theo khi đã chứng minh được tiêu chí của chặng trước, thay vì thêm retry hay logging trước khi hiểu hợp đồng và ý nghĩa lỗi.

## 2. Chặng 0 — Chốt hợp đồng trước khi viết client

Một HTTP client gồm nhiều quyết định hơn địa chỉ URL. Trước tiên, cần xác nhận:

1. **Địa chỉ và cách mã hóa:** scheme `https`, host, port, đường dẫn, query parameter; mã hóa riêng giá trị tham số, không nối thẳng dữ liệu người dùng vào URI.
2. **Phương thức và ngữ nghĩa:** GET chỉ truy vấn; POST thường tạo tác dụng phụ; PUT/DELETE có ngữ nghĩa idempotent theo chuẩn HTTP nhưng vẫn phải đối chiếu hợp đồng API thực tế.
3. **Header:** `Accept` mô tả định dạng mong muốn; `Content-Type` mô tả body đang gửi; `Authorization` chuyển thông tin xác thực; correlation/request ID dùng để truy vết nếu dịch vụ hỗ trợ.
4. **Dữ liệu:** cấu trúc JSON, charset, trường bắt buộc, giới hạn kích thước, cách biểu diễn số và ngày giờ, cách phân trang nếu có.
5. **Phản hồi:** mã thành công, mã lỗi, error body, khả năng trả body rỗng, rate limit, `Retry-After`, độ trễ kỳ vọng và cam kết độ ổn định.
6. **An toàn nghiệp vụ:** liệu request thay đổi dữ liệu có hỗ trợ `Idempotency-Key` hoặc mã giao dịch duy nhất; làm sao tra cứu kết quả khi client không biết server đã xử lý hay chưa.

Ví dụ hợp đồng tối thiểu cho truy vấn kho:

~~~http
GET /api/stocks?sku=ABC-001 HTTP/1.1
Host: warehouse.example
Accept: application/json
Authorization: Bearer <token>
X-Correlation-Id: order-7c82
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"ABC-001","available":12}
~~~

Khi gọi URL qua HTTPS, TLS bảo vệ kênh truyền; phần biểu diễn trên minh họa dữ liệu HTTP sau khi đã giải mã TLS. Domain `warehouse.example` chỉ là địa chỉ ví dụ, không phải endpoint đang hoạt động.

**Mốc kiểm tra:** có thể viết bảng gồm method, URI, header, schema, các status và tác dụng phụ cho từng endpoint. Nếu chưa rõ ý nghĩa một lỗi hoặc quy tắc gửi lại POST, hãy ghi thành câu hỏi hợp đồng cần xác minh.

## 3. Chặng 1 — Thực hiện một lời gọi và quan sát đủ ba phần phản hồi

JDK 11 trở lên cung cấp `java.net.http.HttpClient`. Ví dụ dưới đây dùng một đối tượng client tái sử dụng, một request GET với timeout và xử lý phản hồi ở mức cơ bản:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class StockLookup {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static String getStock(String sku, String accessToken)
            throws IOException, InterruptedException {
        String queryValue = URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://warehouse.example/api/stocks?sku=" + queryValue);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .build();

        HttpResponse<String> response = CLIENT.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() == 200) {
            return response.body();
        }
        throw new IOException(
                "Warehouse returned HTTP " + response.statusCode());
    }
}
~~~

`URLEncoder` phù hợp với **giá trị query parameter theo quy tắc form encoding** trong ví dụ này; không áp dụng máy móc cho toàn bộ URL hoặc path segment. Khi làm việc với URI phức tạp, ưu tiên URI builder được framework cung cấp. `CLIENT` được dùng lại giữa nhiều request để tận dụng cơ chế quản lý kết nối; không tạo client mới cho mỗi SKU.

Đoạn code chủ ý trả chuỗi JSON để tập trung vào giao thức. Khi tích hợp thật, cần parse về DTO, kiểm tra schema/giá trị dữ liệu và phân biệt dữ liệu không hợp lệ với lỗi HTTP. `BodyHandlers.ofString` cũng giữ toàn bộ response body trong bộ nhớ: không phù hợp nếu dữ liệu có thể rất lớn hoặc tải file theo luồng.

**Phân biệt các thành phần của lời gọi:**

| Thành phần | Kiểm tra tối thiểu | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| URI | Host, scheme, path, query và mã hóa | Gọi sai tài nguyên, query sai, chèn tham số ngoài ý muốn |
| Method | GET, POST, PUT, PATCH, DELETE đúng hợp đồng | Tác dụng phụ bất ngờ hoặc bị server từ chối |
| Request headers/body | Bearer token, `Accept`, `Content-Type`, JSON | Không xác thực, không giải mã được payload |
| Status | `statusCode()` trước khi xử lý body | Coi trang lỗi HTML/JSON là dữ liệu thành công |
| Response headers | `Content-Type`, `Retry-After`, request ID | Parse sai kiểu, bỏ qua chỉ dẫn của server |
| Response body | DTO, schema, body rỗng và kích thước | Lỗi runtime hoặc dữ liệu nghiệp vụ sai |

**Mốc kiểm tra:** chạy được đường đi 200, cố ý dùng token sai để thấy 401, dùng SKU không tồn tại để quan sát 404 (nếu hợp đồng quy định), rồi ghi lại chính xác status, header và body mà server thực sự trả.

## 4. Chặng 2 — Chuyển phản hồi thô thành kết quả có ý nghĩa

Một tích hợp đáng tin cậy phải tách ít nhất ba nhóm:

- **Thành công ở mức giao thức:** nhận HTTP 2xx; tiếp tục kiểm tra dữ liệu và quy tắc nghiệp vụ. `204 No Content` không có body để giải mã như JSON thông thường.
- **Phản hồi từ server báo lỗi:** vẫn nhận được một HTTP response, chẳng hạn 400, 401, 404, 409, 429 hoặc 503; status và error body là dữ liệu quan trọng để phân loại.
- **Không nhận được phản hồi hoàn chỉnh:** lỗi DNS, kết nối, TLS, timeout, ngắt giữa chừng hoặc body bị cắt; một số trường hợp không thể kết luận server đã xử lý request hay chưa.

| Trường hợp | Cách hiểu ban đầu | Hướng xử lý |
| --- | --- | --- |
| `200`/`201`/`204` | Thành công theo contract | Giải mã/kiểm tra body phù hợp từng status |
| `400`/`422` | Yêu cầu hoặc dữ liệu không hợp lệ | Sửa input, không retry nguyên xi |
| `401`/`403` | Xác thực hoặc phân quyền có vấn đề | Kiểm tra cơ chế cấp quyền; không retry mù quáng |
| `404` | Tài nguyên không tìm thấy | Đối chiếu nghiệp vụ: có thể là kết quả hợp lệ |
| `409` | Xung đột trạng thái | Giải quyết theo contract; tránh lặp lại hành động cũ |
| `429` | Quá giới hạn tần suất | Chờ theo `Retry-After` nếu có, trong ngân sách thời gian |
| `502`/`503`/`504` | Lỗi phía gateway/dịch vụ phụ thuộc | Có thể retry hữu hạn nếu thao tác an toàn |
| Timeout/ngắt kết nối | Kết quả xử lý phía server có thể chưa biết | Xem idempotency, tra cứu trạng thái trước khi gửi lại |

Một điểm dễ nhầm: **HTTP 500 không giống ngoại lệ do không kết nối được**. Với 500, server đã gửi phản hồi HTTP; với lỗi mạng, client có thể không nhận được thông tin nào về trạng thái xử lý. Và một HTTP 200 vẫn có thể chứa dữ liệu sai schema hay lỗi nghiệp vụ được mã hóa trong body.

Trong code ứng dụng, nên đưa những trường hợp này về nhóm lỗi có cấu trúc, chẳng hạn `InvalidRequest`, `Unauthorized`, `NotFound`, `RateLimited`, `UpstreamUnavailable` và `UnknownOutcome`. Đừng bắt mọi ngoại lệ rồi trả chuỗi rỗng hoặc coi tất cả là 500 của ứng dụng mình: cách đó làm mất nguyên nhân và có thể gây quyết định nghiệp vụ sai.

## 5. Chặng 3 — Xác định thời gian chờ và ngân sách lời gọi

Một client không được chờ vô hạn chỉ vì server chưa trả kết quả. Cần hiểu các loại giới hạn thời gian:

- **Connect timeout:** thời gian tối đa để thiết lập kết nối TCP (và tùy thư viện, một số pha kết nối khác có cấu hình riêng); không thay thế giới hạn cho toàn bộ request.
- **Request/response timeout:** giới hạn cho quá trình gửi và nhận phản hồi, với phạm vi chính xác phụ thuộc thư viện và cách xử lý body. `HttpRequest.Builder.timeout(...)` đặt timeout của một request JDK.
- **Read/response timeout ở tầng transport:** hữu ích khi server kết nối được nhưng gửi dữ liệu rất chậm; cần cấu hình theo HTTP engine đang sử dụng.
- **Deadline tổng thể:** giới hạn thời gian mà nghiệp vụ sẵn sàng dành cho **tất cả lần thử**, bao gồm chờ kết nối, truyền dữ liệu và khoảng nghỉ giữa retry.

Ví dụ ứng dụng bán hàng có tối đa 5 giây để quyết định có lấy được thông tin kho hay không. Nếu mỗi lần thử có request timeout 3 giây và client thử ba lần với thời gian nghỉ, tổng thời gian có thể vượt xa 5 giây. Vì vậy, **deadline tổng thể** phải bao trùm cả retry, và timeout của lần thử tiếp theo không được lớn hơn thời gian còn lại.

~~~text
Ngân sách nghiệp vụ: 5,0 giây
  Lần 1: tối đa 2,0 giây -> timeout
  Nghỉ:  0,2 giây
  Lần 2: tối đa 2,0 giây -> HTTP 503
  Nghỉ:  0,3 giây
  Còn lại: 0,5 giây -> cân nhắc dừng hoặc thử với hạn còn lại
~~~

Các con số chỉ để minh họa phép tính ngân sách, không phải cấu hình chung cho mọi dịch vụ. Cần xét thêm latency đo thực tế, SLA của bên cung cấp, thời gian xử lý phía ứng dụng và chi phí của fallback. Với `InterruptedException` khi sử dụng API đồng bộ, nếu bắt để chuyển thành lỗi khác thì nên khôi phục cờ ngắt bằng `Thread.currentThread().interrupt()`.

**Mốc kiểm tra:** mô phỏng server trả sau 10 giây; chứng minh client dừng theo timeout đã đặt, và toàn bộ chuỗi retry không vượt ngân sách nghiệp vụ dự kiến.

## 6. Chặng 4 — Retry: phục hồi lỗi tạm thời mà không làm sai dữ liệu

Retry có ích khi lỗi tạm thời có thể tự hết, nhưng retry sai sẽ làm hệ thống đang quá tải càng quá tải và có thể tạo **đơn hàng/giữ hàng trùng**.

Trước khi retry, trả lời bốn câu hỏi:

1. **Lỗi có khả năng tạm thời không?** Ví dụ 429, 503, kết nối bị ngắt, timeout ngắn. Lỗi parse schema, token bị từ chối, sai dữ liệu thường không tự hết khi gửi lại nguyên request.
2. **Thao tác có an toàn để lặp không?** GET thuần đọc thường có; POST tạo mới có thể không, trừ khi API hỗ trợ idempotency key hoặc cơ chế tương đương đã được xác nhận.
3. **Còn bao nhiêu thời gian?** Dừng nếu deadline gần hết hoặc đã đạt số lần thử tối đa.
4. **Có chỉ dẫn chờ từ server không?** Với 429 hoặc 503, tham khảo `Retry-After`; kiểm tra giá trị và giới hạn nó theo ngân sách hiện có.

Mẫu điều phối dễ kiểm chứng:

~~~text
deadline = thời điểm hiện tại + ngân sách nghiệp vụ
for attempt in 1..maxAttempts:
    nếu đã quá deadline: trả lỗi hết thời gian
    thực hiện request với timeout <= thời gian còn lại
    nếu thành công và body hợp lệ: trả kết quả
    nếu lỗi không được retry hoặc thao tác không an toàn để lặp: dừng
    nếu đã hết số lần thử: dừng
    tính thời gian nghỉ có backoff + jitter
    áp dụng Retry-After hợp lệ nếu chính sách yêu cầu
    nếu chờ sẽ vượt deadline: dừng
    nghỉ rồi thử lại
~~~

**Exponential backoff** làm thời gian nghỉ tăng dần (ví dụ 200 ms, 400 ms, 800 ms), nhưng phải có trần. **Jitter** thêm phần ngẫu nhiên để nhiều client không đồng loạt thử lại đúng cùng thời điểm. Giới hạn retry theo số lần và deadline, đồng thời theo dõi số lần thử để phát hiện tình trạng khuếch đại tải.

### Ví dụ quan trọng: POST bị timeout

Ứng dụng gửi `POST /api/reservations` và timeout sau khi truyền request. Có hai khả năng: kho chưa nhận/lưu yêu cầu, **hoặc** kho đã giữ hàng nhưng phản hồi không quay lại. Client không thể suy ra từ timeout rằng hành động chưa xảy ra.

Nếu API hỗ trợ idempotency, ứng dụng tạo **một idempotency key ổn định cho cùng một thao tác nghiệp vụ** và dùng lại key đó qua các lần thử:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: order-9245-reservation-1

{"orderId":"9245","sku":"ABC-001","quantity":1}
~~~

Server phải thực sự cam kết cách xử lý key và thời hạn lưu key thì cơ chế này mới có ý nghĩa. Nếu API không hỗ trợ, ưu tiên **tra cứu trạng thái theo mã đơn hàng** hoặc quy trình đối soát trước khi gửi yêu cầu tạo mới lần nữa. Cách xử lý kết quả chưa xác định này thường là khác biệt lớn nhất giữa một demo thành công và tích hợp thực tế.

## 7. Chặng 5 — Quản lý kết nối, bảo mật và giới hạn tải

Khi số lượng request tăng, một client tạo mới cho mỗi lời gọi có thể tốn thêm chi phí kết nối, TLS và tài nguyên. Nên quản lý `HttpClient`/`RestClient`/`WebClient` như đối tượng được dùng lại theo vòng đời ứng dụng; cấu hình connection pool và số kết nối phù hợp với HTTP engine đứng dưới. Với HTTP/2, nhiều request có thể cùng chia sẻ một kết nối khi server và client hỗ trợ, nhưng vẫn cần đo giới hạn đồng thời và độ trễ.

Các ràng buộc vận hành cần quan sát:

- **Kết nối và đồng thời:** đặt giới hạn phù hợp với tài nguyên của ứng dụng và năng lực server; thêm bulkhead hoặc semaphore khi số lời gọi đồng thời có thể tăng đột biến.
- **Body và streaming:** tránh tải response vô hạn vào RAM; đặt giới hạn kích thước hợp lý, đóng/tất toán luồng đúng cách nếu sử dụng streaming body.
- **Bảo mật truyền tải:** dùng HTTPS, kiểm tra chứng chỉ và hostname; không tắt xác thực TLS để xử lý lỗi chứng chỉ.
- **Thông tin xác thực:** lấy token từ cấu hình bí mật hoặc cơ chế cấp token phù hợp; luân chuyển và làm mới token theo hợp đồng; không hard-code hoặc ghi token vào log.
- **Điểm đích:** nếu URI có thể bị ảnh hưởng bởi dữ liệu bên ngoài, giới hạn host/scheme/đích kết nối để giảm nguy cơ SSRF; kiểm soát redirect, nhất là khi request có header xác thực.
- **Tài nguyên khi dịch vụ phụ thuộc chậm:** kết hợp timeout, giới hạn số kết nối, hàng chờ và chính sách từ chối sớm để tránh nghẽn toàn ứng dụng.

**Mốc kiểm tra:** chạy nhiều truy vấn song song với số lượng tăng dần, quan sát latency, kết nối, thread và bộ nhớ. Đảm bảo không có token trong log và request không thể bị chuyển sang host ngoài phạm vi cho phép.

## 8. Chặng 6 — Chọn công cụ theo mô hình ứng dụng

Ba lựa chọn thường gặp giải cùng một bài toán HTTP nhưng có mô hình thực thi khác nhau:

| Công cụ | Phù hợp khi | Điều cần đặc biệt chú ý |
| --- | --- | --- |
| JDK `HttpClient` (Java 11+) | Ứng dụng Java muốn ít phụ thuộc, có lời gọi đồng bộ hoặc `sendAsync` | Tự tổ chức mapping lỗi, serialization, retry và quan sát |
| Spring `RestClient` (Spring Framework 6.1+) | Ứng dụng Spring MVC/blocking muốn API fluent, tích hợp converter và cấu hình Spring | Cấu hình timeout/pool trên request factory thích hợp; xử lý exception/status |
| Spring `WebClient` | Luồng reactive hoặc cần xử lý streaming và nhiều I/O bất đồng bộ | Không chặn event loop; xác định timeout, giới hạn đồng thời và xử lý lỗi theo reactive pipeline |

Với Spring `RestClient`, một GET cơ bản có thể viết:

~~~java
RestClient restClient = RestClient.builder()
        .baseUrl("https://warehouse.example")
        .build();

String json = restClient.get()
        .uri(builder -> builder.path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + accessToken)
        .retrieve()
        .body(String.class);
~~~

Đây là phần lõi của lời gọi, giả sử biến `sku` và `accessToken` đã có, và các import tương ứng đã được khai báo. `retrieve()` mặc định báo lỗi với nhiều trạng thái HTTP 4xx/5xx; ứng dụng cần map exception/status thành các nhóm lỗi của riêng mình. Cấu hình timeout và pooling thực tế phụ thuộc `ClientHttpRequestFactory` được chọn.

Với `WebClient`, có thể giữ kết quả ở dạng reactive:

~~~java
WebClient webClient = WebClient.builder()
        .baseUrl("https://warehouse.example")
        .build();

Mono<String> result = webClient.get()
        .uri(builder -> builder.path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .header("Authorization", "Bearer " + accessToken)
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(3));
~~~

`Mono.timeout` là giới hạn thời gian ở tầng reactive cho pipeline được subscribe; nó không thay thế việc cấu hình timeout kết nối và đọc phản hồi tại HTTP transport. Việc gọi `block()` trên luồng xử lý sự kiện reactive có thể làm nghẽn event loop. Chọn blocking hay reactive theo kiến trúc và khối lượng I/O, không dựa trên giả định reactive luôn nhanh hơn.

Điều quan trọng là **chính sách tích hợp phải nhất quán qua công cụ**: contract, deadline, phân loại lỗi, bảo mật, retry, metric và kiểm thử vẫn cần được thiết kế rõ ràng, dù API lập trình thay đổi.

## 9. Chặng 7 — Quan sát đủ để vận hành và tái hiện lỗi

Thêm log `"call failed"` chưa đủ để biết tình hình. Mỗi lần gọi nên có dữ liệu để trả lời: endpoint logic nào đang lỗi, tỷ lệ lỗi bao nhiêu, mất bao lâu, bao nhiêu lần thử lại, có đang nghẽn kết nối, và request thuộc giao dịch nào.

### Bộ tín hiệu vận hành tối thiểu

| Tín hiệu | Nên ghi nhận | Không nên ghi nhận |
| --- | --- | --- |
| Log có cấu trúc | Tên dịch vụ đích, method, route mẫu, status/nhóm lỗi, thời gian, attempt, correlation ID | Bearer token, cookie, bí mật, body chứa thông tin nhạy cảm |
| Metric | Tổng request, tỷ lệ thành công/lỗi, latency p50/p95/p99, timeout, retry, pool saturation | SKU/order ID làm nhãn metric có cardinality cao |
| Distributed tracing | Span HTTP client, thời điểm gọi, liên kết trace qua header chuẩn khi hai bên hỗ trợ | Thông tin riêng tư hoặc raw authorization header |
| Cảnh báo | Tăng lỗi 5xx/timeout, p95 vượt ngưỡng, tỷ lệ retry cao, pool hết chỗ | Cảnh báo cho từng request đơn lẻ không có ngữ cảnh |

Ví dụ một dòng log đủ hữu ích mà không làm lộ bí mật:

~~~json
{
  "event": "upstream_http_call",
  "dependency": "warehouse",
  "method": "GET",
  "route": "/api/stocks",
  "status": 503,
  "attempt": 2,
  "duration_ms": 842,
  "trace_id": "4d1e...a91b",
  "outcome": "retry_exhausted"
}
~~~

Đo thời gian theo cả **từng attempt** và **toàn bộ thao tác nghiệp vụ**. Nếu chỉ đo attempt cuối, latency thật mà người dùng phải chờ sẽ bị che giấu. Số lượng retry tăng có thể là tín hiệu phụ thuộc đang gặp vấn đề, dù tỷ lệ thành công cuối cùng trông vẫn tốt.

### Kiểm thử theo ma trận lỗi

Không phụ thuộc vào việc Internet hoặc dịch vụ kho thật có lỗi đúng lúc. Dùng mock HTTP server hoặc môi trường kiểm thử kiểm soát được phản hồi; mô phỏng độ trễ và ngắt kết nối ở tầng phù hợp.

| Ca thử | Giả lập | Kỳ vọng |
| --- | --- | --- |
| Hợp đồng đúng | 200 + JSON hợp lệ | Parse dữ liệu đúng, không retry |
| Body không hợp lệ | 200 + JSON sai schema | Báo lỗi dữ liệu, không biến thành thành công |
| Lỗi input | 400 hoặc 422 | Không retry nguyên request |
| Hết quyền | 401 hoặc 403 | Không ghi token ra log, trả nhóm lỗi đúng |
| Không tồn tại | 404 | Xử lý theo nghiệp vụ, không mặc định retry |
| Quá tải | 429 + `Retry-After` | Chỉ retry khi còn ngân sách và không vượt giới hạn |
| Dịch vụ gián đoạn | 503 rồi 200 | GET retry hữu hạn, thành công sau lần thử phù hợp |
| Phản hồi quá chậm | Server trì hoãn vượt timeout | Client dừng chờ, tổng deadline được tôn trọng |
| Kết nối bị ngắt | Đóng kết nối giữa request/response | Phân loại lỗi mạng, không suy đoán server chưa xử lý |
| POST mất phản hồi | Server nhận POST nhưng response không về | Không tạo reservation trùng; dùng key/đối soát theo contract |
| Nhiều yêu cầu đồng thời | Tăng concurrency vượt giới hạn | Hành vi quá tải có kiểm soát, không cạn tài nguyên |
| Lỗi TLS | Chứng chỉ/hostname không hợp lệ | Từ chối kết nối, không tắt xác minh TLS |

Riêng kiểm thử idempotency cần chứng minh **hai lần gửi cùng key không tạo hai tác dụng nghiệp vụ** khi server tuyên bố hỗ trợ cơ chế này. Mock phía client thôi chưa chứng minh được cam kết của server; nên có kiểm thử tích hợp đối với API hoặc môi trường thử nghiệm của nhà cung cấp.

## 10. Ghép các chặng thành luồng vận hành

~~~mermaid
flowchart TD
    A["Nhận nhu cầu nghiệp vụ và deadline"] --> B["Tạo URI, header, body từ contract"]
    B --> C["Kiểm tra auth, đích HTTPS và ngân sách còn lại"]
    C --> D["Gửi request qua client tái sử dụng"]
    D --> E{"Có HTTP response?"}
    E -->|Có| F{"Status và body hợp lệ?"}
    F -->|Có| G["Trả dữ liệu nghiệp vụ"]
    F -->|Không| H["Phân loại lỗi HTTP hoặc dữ liệu"]
    E -->|Không| I["Phân loại timeout/kết nối/TLS"]
    H --> J{"Retry an toàn và còn ngân sách?"}
    I --> J
    J -->|Có| K["Backoff, jitter, tôn trọng Retry-After"]
    K --> C
    J -->|Không| L["Trả lỗi có cấu trúc hoặc trạng thái chưa xác định"]
    G --> M["Ghi metric, log, trace"]
    L --> M
~~~

Sơ đồ minh họa điều phối logic. Trong triển khai thật, metric và trace cần bao phủ **cả từng lần thử**, kể cả khi không có response hoặc thao tác bị hủy sớm.

## 11. Bài thực hành tổng hợp và tiêu chí hoàn thành

**Đề bài:** Xây dựng một thành phần `WarehouseGateway` cung cấp `getAvailableStock(sku)` và `reserve(orderId, sku, quantity)`. Ưu tiên hoàn thành GET trước; chỉ thêm POST khi đã phân loại được lỗi và ràng buộc retry.

Yêu cầu cho bản đầu tiên:

1. Ghi rõ hợp đồng request/response, quy tắc xác thực và bộ status; cấu hình host/token từ nguồn phù hợp với môi trường.
2. Dùng client tái sử dụng để GET, mã hóa query đúng và parse JSON sang DTO có kiểm tra dữ liệu.
3. Phân biệt ít nhất `NotFound`, `Unauthorized`, `RateLimited`, `UpstreamUnavailable`, `Timeout`, `InvalidResponse`.
4. Giới hạn timeout và deadline cho cả thao tác. Cài retry hữu hạn cho GET với backoff/jitter, có tính đến `Retry-After` và ngân sách thời gian.
5. Với POST, chứng minh chính sách idempotency hoặc đối soát; không retry vô điều kiện khi kết quả trước đó chưa xác định.
6. Ghi metric cho latency, lỗi, timeout và retry; log route/status/correlation ID đã ẩn thông tin nhạy cảm.
7. Chạy các ca mock server cho 200, 400, 401, 404, 429, 503, timeout và ngắt kết nối; bổ sung ca POST phản hồi bị mất.

**Tiêu chí đạt:** một bài test chứng minh lời gọi thành công là cần thiết nhưng chưa đủ. Tích hợp chỉ được coi là có khả năng vận hành khi nó **trả kết quả đúng khi bình thường, dừng đúng lúc khi bất thường, tránh tác dụng phụ trùng lặp, không làm cạn tài nguyên và giúp người trực vận hành tìm được nguyên nhân**.

### Câu hỏi tự kiểm tra

1. Vì sao GET trả 503 và POST bị timeout không nên dùng cùng một quy tắc retry?
2. Kết nối TCP thành công có đảm bảo server sẽ trả response trước request timeout không?
3. Khi server trả 200 nhưng body sai schema, đây có phải một lần gọi nghiệp vụ thành công?
4. Vì sao timeout 3 giây cho mỗi request chưa đủ bảo đảm deadline 5 giây cho một thao tác có retry?
5. Nếu tỷ lệ thành công sau retry cao nhưng p95 tăng mạnh, metric nào giúp phát hiện vấn đề sớm?
6. Vì sao tái sử dụng HTTP client và giới hạn concurrency đều cần thiết khi gọi dịch vụ phụ thuộc?

Trả lời được các câu hỏi này, cộng với việc chứng minh bằng ca kiểm thử, là dấu hiệu người học đã chuyển từ việc “biết gọi HTTP” sang khả năng thiết kế một tích hợp HTTP client có thể vận hành được.
