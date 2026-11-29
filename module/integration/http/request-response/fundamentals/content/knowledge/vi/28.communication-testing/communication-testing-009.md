# Mô phỏng phản hồi chậm, ngắt kết nối và dữ liệu truyền thiếu

Một API có thể xử lý đúng nghiệp vụ nhưng client vẫn gặp lỗi khi nhận HTTP response. Ví dụ, server đã đọc một đơn hàng và dự định trả JSON:

```json
{"orderId":"ord-907","status":"PAID","items":[1,2,3]}
```

Tuy nhiên, client có thể **chờ mãi trước khi thấy header**, chỉ nhận được phần đầu body rồi kết nối đóng, hoặc nhận một response HTTP hoàn chỉnh nhưng JSON bị thiếu trường quan trọng. Cả ba đều dẫn đến lỗi sử dụng API, dù nguyên nhân và cách phát hiện khác nhau.

Bài thuộc chương **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là hiểu trọn hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành mô phỏng lỗi truyền tải để phân tích timeout, response không hoàn chỉnh, cache, redirect và cách client-server giữ đúng ngữ nghĩa.

Sau bài học, bạn có thể:

1. Phân biệt **độ trễ trước header**, **truyền body chậm**, **mất kết nối**, **body truyền thiếu** và **dữ liệu nghiệp vụ thiếu**.
2. Tạo lỗi có kiểm soát trong môi trường test mà không phụ thuộc vào một đường mạng bất ổn.
3. Dùng `curl` và Java quan sát thời gian, status, header, bytes nhận được và exception.
4. Viết assertion phát hiện dữ liệu chưa hoàn chỉnh, kể cả khi status là `200 OK`.
5. Kiểm tra cách client xử lý, hủy tác vụ, báo lỗi và thử lại một cách an toàn.

## 1. Xác định các giai đoạn của một lần gọi HTTP

Một request-response có thể trải qua nhiều giai đoạn. Không nên gọi mọi tình huống “chậm” bằng một từ `timeout` vì các timeout có ý nghĩa khác nhau.

```mermaid
flowchart LR
    A["DNS"] --> B["Kết nối TCP / QUIC"]
    B --> C["TLS / đàm phán giao thức"]
    C --> D["Gửi request headers + body"]
    D --> E["Chờ response headers / byte đầu"]
    E --> F["Đọc response body"]
    F --> G["Giải mã / kiểm tra dữ liệu"]
```

| Giai đoạn | Lỗi hoặc độ trễ điển hình | Điểm quan sát |
|---|---|---|
| DNS | Không phân giải tên miền, truy vấn lâu | Không có kết nối đến server |
| TCP/QUIC và TLS | Kết nối không được thiết lập, bắt tay TLS không xong | Connect timeout, TLS error; chưa có HTTP status |
| Gửi request | Upload bị nghẽn, client đóng kết nối giữa upload | Server nhận body thiếu hoặc không bắt đầu xử lý |
| Chờ response headers | Origin xử lý chậm, gateway buffer, upstream timeout | Time to first byte (TTFB) dài; có thể chưa thấy status |
| Đọc response body | Server gửi vài byte rồi dừng, mạng gián đoạn, proxy cắt stream | Có thể đã thấy `200` nhưng body chưa hoàn chỉnh |
| Giải mã/kiểm tra nội dung | Body ngắn, JSON sai cú pháp, thiếu trường hoặc checksum sai | Có thể HTTP đã hoàn tất, nhưng dữ liệu không hợp lệ |

**TTFB** là thời gian quan sát từ phía client đến khi nhận byte đầu của response, bao gồm nhiều thành phần như DNS, kết nối, TLS, gửi request và chờ server. Không được lấy TTFB làm thời gian xử lý riêng của handler.

### Ba loại giới hạn thời gian

- **Connect timeout:** giới hạn thời gian hoàn thành giai đoạn thiết lập kết nối. Cách thư viện tính thời gian DNS/TLS có thể khác nhau.
- **Read/idle timeout:** giới hạn thời gian chờ có dữ liệu tiếp theo khi đọc từ một kết nối/stream; thường được đặt lại khi có tiến triển.
- **Overall deadline:** giới hạn tổng thời gian của thao tác, bao gồm các lần thử và khoảng đợi giữa retry.

Ví dụ, server gửi 1 byte mỗi giây trong 60 giây: nó có thể không vi phạm *idle timeout* 3 giây nhưng chắc chắn có thể vượt *overall deadline* 10 giây. Kiểm thử cần thể hiện rõ timeout nào phải kích hoạt.

## 2. Phân biệt response HTTP và lỗi truyền tải

Đây là điểm then chốt khi viết test.

**Trường hợp A — Có HTTP response hợp lệ:**

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Content-Length: 42
Connection: close

{"title":"Temporary failure","status":503}
```

Client đã nhận status, header và đủ body theo framing. Đây là phản hồi HTTP hoàn chỉnh mô tả lỗi. Test có thể assert `503` và nội dung lỗi theo hợp đồng.

**Trường hợp B — Kết nối đóng trước khi có status:**

```text
Client ---- GET /orders/907 ----> Server
Client <--- [đóng socket, không có status line]
```

Client không nhận được response HTTP hoàn chỉnh. Nhiều thư viện sẽ phát lỗi I/O hoặc lỗi kết nối; không được tự gán rằng server đã trả `500` hay `503`.

**Trường hợp C — Status hợp lệ nhưng body truyền chưa đủ:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 52

{"orderId":"ord-907","status":
```

Nếu kết nối đóng ở đây, HTTP/1.1 client biết response chưa đủ vì số octet body nhỏ hơn `Content-Length`. Lỗi phải được phát hiện tại tầng truyền tải/framing, dù đã thấy status `200`.

**Trường hợp D — HTTP hoàn tất, nhưng dữ liệu nghiệp vụ không đạt hợp đồng:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 17

{"orderId":"907"}
```

Body ở đây dài đúng 17 byte ASCII, khớp với `Content-Length`. Response này **đúng framing** và JSON có thể parse được, nhưng nếu schema yêu cầu `status` và `items` thì nội dung vẫn **thiếu dữ liệu nghiệp vụ**. Bài test phải có assertion tại tầng schema/contract.

> Đừng quyết định “response thành công” chỉ bằng việc client nhìn thấy `200 OK`. Thành công đòi hỏi đủ framing, giải mã đúng và nội dung thỏa hợp đồng.

## 3. HTTP xác định body hoàn chỉnh như thế nào?

Cần hiểu framing của phiên bản HTTP đang sử dụng trước khi mô phỏng dữ liệu thiếu.

### 3.1. HTTP/1.1 với `Content-Length`

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 11

hello world
```

Header công bố **11 byte (octet)** của message body. Nếu server gửi `hello` rồi đóng socket, client chỉ nhận 5/11 byte: response **không hoàn chỉnh**. Không được coi một phần body là bản đầy đủ chỉ vì TCP đã báo đóng bình thường.

Nếu response dùng `Content-Encoding: gzip`, `Content-Length` mô tả **số byte của biểu diễn đã mã hóa/nén trên đường truyền**, không phải số ký tự của nội dung sau giải nén. Đối chiếu số byte bằng đúng lớp biểu diễn mà header mô tả.

### 3.2. HTTP/1.1 với `Transfer-Encoding: chunked`

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
6
 world
0

```

Trên dây, mỗi chunk được phân cách bằng `\r\n`. Đoạn trên chỉ là cách hiển thị dễ đọc. Chuỗi kết thúc phải có chunk kích thước 0 và phần kết thúc hợp lệ, thông thường:

```text
0\r\n
\r\n
```

Nếu socket đóng sau một chunk nhưng trước chunk kết thúc, body bị truyền thiếu. Không nên gửi đồng thời `Content-Length` và `Transfer-Encoding: chunked` trong test để tránh thông điệp mơ hồ.

### 3.3. HTTP/1.1 với body kết thúc bằng đóng kết nối

Một số response HTTP/1.1 có thể xác định kết thúc body bằng việc đóng kết nối nếu không có `Content-Length` và không dùng chunked. Trong dạng này, client có thể **không phân biệt được** server đóng đúng lúc hay đóng quá sớm chỉ từ framing. Cần kiểm tra kích thước đã biết, định dạng dữ liệu, checksum hoặc ranh giới ứng dụng. Đây là một lý do không nên chỉ dựa vào việc đọc tới EOF.

### 3.4. HTTP/2 và HTTP/3

HTTP/2 dùng frame dữ liệu cùng trạng thái kết thúc stream; HTTP/3 dùng cơ chế stream trên QUIC. Client phải nhận biết stream hoàn tất đúng cách. Stream reset hoặc kết thúc bất thường có thể báo lỗi độc lập với mã status `:status = 200` đã nhận trước đó.

Khi có `Content-Length` trên HTTP/2/3, tổng số byte DATA phải nhất quán với giá trị công bố. Nếu một stream kết thúc bình thường nhưng body là JSON bị thiếu trường, tầng HTTP không tự xác định được lỗi hợp đồng ứng dụng. Không áp dụng máy móc khái niệm chunked của HTTP/1.1 cho HTTP/2/3.

### 3.5. Body trống có thể hoàn toàn hợp lệ

Response của `HEAD` không chứa response body; `204 No Content` và `304 Not Modified` cũng không mang content trong response theo ngữ nghĩa tương ứng. `1xx` là response tạm thời. Không viết assertion “mọi status thành công đều phải có body”.

Với `206 Partial Content`, body cố ý chỉ chứa một phần tài nguyên; phải đối chiếu `Range`/`Content-Range` và kích thước phần được trả. Một download `206` hợp lệ **không phải** lỗi “truyền thiếu”. Ngược lại, body `200 OK` hứa trả toàn bộ tài nguyên mà bị cắt bất thường mới là lỗi.

## 4. Thiết kế fault injection có kiểm soát

**Fault injection** là cách chủ động tạo độ trễ, cắt kết nối hoặc làm hỏng dữ liệu trong môi trường kiểm thử để xem client/server có xử lý đúng không.

Nên định nghĩa lỗi theo ba trục:

| Trục | Lựa chọn | Ý nghĩa |
|---|---|---|
| **Vị trí** | Client ↔ gateway; gateway ↔ origin; origin ↔ DB | Biết lỗi ở hop nào và response do ai phát sinh |
| **Thời điểm** | Trước khi gửi request; sau headers; giữa body; sau khi server đã commit | Kiểm tra lỗi trước và sau tác dụng phụ nghiệp vụ |
| **Hành động** | Delay; throttle; drop dữ liệu; đóng FIN; reset RST; giữ kết nối nhưng không gửi tiếp | Phân biệt timeout, EOF, lỗi framing và lỗi mạng |

Một thiết kế test nên mô tả chính xác:

```text
Test case: BODY_TRUNCATED_CONTENT_LENGTH
Điểm lỗi: chiều server -> client, sau response headers
Điều kiện: response HTTP/1.1 200, Content-Length = 1000
Can thiệp: chỉ truyền 400 byte, sau đó đóng connection
Quan sát: client đã thấy status 200 nhưng trả lỗi body không hoàn chỉnh
Assertion: không parse/commit dữ liệu 400 byte như response thành công
```

Nếu chỉ nói “mạng không ổn định”, test sẽ khó lặp lại và khó biết kết quả nào đúng.

### Hai cách tạo lỗi

- **Stub/mock HTTP server dùng cho test:** kiểm soát status, headers, từng byte body và thời gian ghi. Phù hợp để kiểm thử HTTP client, parser, timeout và cách ứng dụng phân loại lỗi.
- **Proxy điều khiển mạng trong staging:** đặt giữa client với gateway/origin, tạo latency, mất kết nối hoặc giới hạn tốc độ. Phù hợp để kiểm tra đường đi thật gồm reverse proxy, CDN, retry và timeout từng hop.

Một test server thuần HTTP/1.1 không thể thay thế bài test HTTP/2/3 thực tế. Cần dùng endpoint/proxy hỗ trợ phiên bản tương ứng để kiểm tra reset stream, multiplexing và QUIC.

## 5. Dựng HTTP server mẫu để tái hiện lỗi

Ví dụ Java sau dùng **JDK 11+**, lắng nghe duy nhất `127.0.0.1:18080` trên máy phát triển. Nó tạo sáu tình huống; không cần cơ sở dữ liệu hay dịch vụ bên ngoài. Đây là server chỉ dành cho test HTTP/1.1, không dùng làm web server sản xuất.

Tạo file `HttpFaultServer.java` khi thực hành:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HttpFaultServer {
    private static final byte[] GOOD_BODY =
            "{\"ok\":true,\"items\":[1,2,3]}"
                    .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws IOException {
        ExecutorService workers = Executors.newCachedThreadPool();
        try (ServerSocket server = new ServerSocket(
                    18080, 50, java.net.InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening at http://127.0.0.1:18080");
            while (true) {
                Socket socket = server.accept();
                workers.execute(() -> handle(socket));
            }
        } finally {
            workers.shutdownNow();
        }
    }

    private static void handle(Socket socket) {
        try (Socket s = socket) {
            s.setSoTimeout(5000);
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(
                            s.getInputStream(), StandardCharsets.US_ASCII));

            String firstLine = reader.readLine();
            if (firstLine == null) return;
            String line;
            while ((line = reader.readLine()) != null && !line.isEmpty()) {
                // Bỏ qua header; chỉ dùng các request GET đơn giản trong test.
            }
            String path = firstLine.split(" ")[1];
            OutputStream out = s.getOutputStream();

            switch (path) {
                case "/disconnect":
                    // Đóng socket trước khi gửi status line.
                    return;

                case "/slow-headers":
                    Thread.sleep(2500);
                    sendFixedHeaders(out, GOOD_BODY.length);
                    out.write(GOOD_BODY);
                    out.flush();
                    return;

                case "/slow-body":
                    sendFixedHeaders(out, GOOD_BODY.length);
                    out.write(GOOD_BODY, 0, 8);
                    out.flush();
                    Thread.sleep(2500);
                    out.write(GOOD_BODY, 8, GOOD_BODY.length - 8);
                    out.flush();
                    return;

                case "/truncate-length":
                    // Công bố nhiều byte hơn thực tế rồi đóng kết nối.
                    sendFixedHeaders(out, GOOD_BODY.length + 10);
                    out.write(GOOD_BODY);
                    out.flush();
                    return;

                case "/truncate-chunked":
                    // Thiếu chunk kết thúc 0\r\n\r\n.
                    out.write(("HTTP/1.1 200 OK\r\n"
                            + "Content-Type: text/plain\r\n"
                            + "Transfer-Encoding: chunked\r\n"
                            + "Connection: close\r\n\r\n"
                            + "3\r\nabc\r\n")
                            .getBytes(StandardCharsets.US_ASCII));
                    out.flush();
                    return;

                case "/bad-json":
                    byte[] bad = "{\"ok\":true,\"items\":[1,2"
                            .getBytes(StandardCharsets.UTF_8);
                    sendFixedHeaders(out, bad.length);
                    out.write(bad);
                    out.flush();
                    return;

                default:
                    sendFixedHeaders(out, GOOD_BODY.length);
                    out.write(GOOD_BODY);
                    out.flush();
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } catch (IOException ex) {
            // Trong tình huống client đã timeout/đóng socket,
            // ghi nốt response có thể phát sinh IOException.
        }
    }

    private static void sendFixedHeaders(OutputStream out, int length)
            throws IOException {
        String headers = "HTTP/1.1 200 OK\r\n"
                + "Content-Type: application/json\r\n"
                + "Content-Length: " + length + "\r\n"
                + "Connection: close\r\n\r\n";
        out.write(headers.getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }
}
```

Ví dụ chỉ dùng các API có sẵn từ **Java 11**; socket được ràng buộc vào địa chỉ IPv4 loopback để tương ứng với URL kiểm thử. Trong thư mục chứa file, chạy:

```bash
javac HttpFaultServer.java
java HttpFaultServer
```

Tất cả endpoint là GET và không có authentication. **Không** mở server test này ra mạng công cộng; nó cố ý gửi HTTP không hoàn chỉnh. Các tên đường dẫn khác nhau nhưng đều đi qua cùng một socket server ở loopback, giúp tách khác biệt do phản hồi tạo ra.

| Đường dẫn | Cơ chế mô phỏng | Điều client nên quan sát |
|---|---|---|
| `/ok` | `200` + JSON đúng `Content-Length` | Response thành công, parse được |
| `/slow-headers` | Chờ 2,5 giây rồi mới gửi status/header | Timeout khi deadline dưới 2,5 giây |
| `/slow-body` | Gửi header + 8 byte, nghỉ 2,5 giây, gửi tiếp | Body chậm; timeout nếu hạn tổng không đủ |
| `/truncate-length` | Header khai báo thừa 10 byte, đóng sau body thật | Client phát hiện số byte không khớp |
| `/truncate-chunked` | Có chunk đầu nhưng thiếu chunk 0 cuối cùng | Parser HTTP phát hiện chunked response chưa kết thúc |
| `/disconnect` | Đóng socket trước status line | Lỗi EOF/empty reply, không có HTTP status |
| `/bad-json` | Body theo đúng `Content-Length` nhưng JSON thiếu ký tự đóng | HTTP transfer hoàn chỉnh; JSON parser báo lỗi |

Ví dụ dùng delay cố định 2,5 giây, tránh lệ thuộc jitter ngẫu nhiên khi học. Nếu chạy test tự động song song, đảm bảo cổng 18080 không bị test khác chiếm, hoặc thay bằng một cổng động do test fixture quản lý.

## 6. Dùng `curl` quan sát lỗi tại từng thời điểm

Các lệnh bên dưới giả định server mẫu đang chạy. Trên PowerShell 5, gọi `curl.exe` nếu `curl` đang là alias của `Invoke-WebRequest`. Các ví dụ dùng cú pháp shell Unix; thay `/dev/null` bằng đích bỏ dữ liệu phù hợp nền tảng khi cần.

### 6.1. Đường cơ sở: response bình thường

```bash
curl --http1.1 --verbose --include \
  'http://127.0.0.1:18080/ok'
```

Kỳ vọng có status `200 OK`, header `Content-Length` và toàn bộ JSON. Khi viết test cho endpoint lỗi, luôn chạy baseline trước để xác nhận client kết nối được.

### 6.2. Phản hồi chậm trước khi có header

```bash
curl --http1.1 --verbose \
  --connect-timeout 1 \
  --max-time 1 \
  --output /dev/null \
  'http://127.0.0.1:18080/slow-headers'
```

Kỳ vọng `curl` báo timeout (thường là exit code **28**) vì chưa nhận response headers trong một giây. `--connect-timeout` không gây lỗi ở trường hợp này: kết nối loopback đã thiết lập gần như tức thì. Chính `--max-time` giới hạn tổng thao tác.

Đo riêng với giới hạn đủ lớn:

```bash
curl --http1.1 --silent --show-error \
  --max-time 5 --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'http://127.0.0.1:18080/slow-headers'
```

Kỳ vọng TTFB xấp xỉ 2,5 giây trên loopback, nhưng số đo thực phụ thuộc lịch chạy hệ điều hành. Nếu `http_code` là `000` khi timeout trước header, đây là cách `curl` hiển thị **không nhận được HTTP status**, không phải một status code thực của HTTP.

### 6.3. Header đến nhanh, body đến chậm

```bash
curl --http1.1 --verbose --no-buffer \
  --max-time 1 \
  'http://127.0.0.1:18080/slow-body'
```

Client có thể thấy `200 OK` và một phần JSON trước khi quá hạn. `--no-buffer` giảm việc `curl` giữ output trong bộ đệm hiển thị, nhưng không thay thế kiểm tra body đã đầy đủ. Một response có status `200` vẫn có thể kết thúc bằng lỗi timeout.

Chạy lại với `--max-time 5`: client phải đọc được toàn bộ body. Hai lần chạy giúp xác nhận lỗi đến từ **thời gian chờ** chứ không phải JSON hỏng.

### 6.4. Truyền ít byte hơn `Content-Length`

```bash
curl --http1.1 --verbose \
  --output /dev/null \
  --write-out 'status=%{http_code} bytes=%{size_download}\n' \
  'http://127.0.0.1:18080/truncate-length'
```

Kỳ vọng thấy `200` trong header, nhưng `curl` báo truyền thiếu (thường exit code **18**, “partial file”). Số byte thực nhỏ hơn số được công bố. Không dùng `--fail` để suy lỗi này: `--fail` chủ yếu liên quan HTTP status lỗi, còn response ở đây có status `200`.

Một số HTTP client có thể cho application đọc một phần body trước khi phát exception. Test phải kiểm tra ứng dụng **không lưu phần dữ liệu đó như kết quả hoàn chỉnh**.

### 6.5. Kết thúc `chunked` không hợp lệ

```bash
curl --http1.1 --verbose \
  'http://127.0.0.1:18080/truncate-chunked'
```

Server gửi một chunk hợp lệ chứa `abc` rồi đóng socket **trước** chunk kết thúc. Client có thể đã hiển thị `abc` nhưng vẫn phải phân loại transfer chưa hoàn tất. Mã lỗi cụ thể của `curl` phụ thuộc phiên bản và cách đóng socket; assert dựa trên **kết quả thất bại và framing**, không khóa toàn bộ test vào một chuỗi thông báo.

### 6.6. Đóng kết nối trước status line

```bash
curl --http1.1 --verbose \
  'http://127.0.0.1:18080/disconnect'
```

Nhiều phiên bản `curl` báo “Empty reply from server” (thường exit code **52**). Không có HTTP status để xử lý. Một tình huống reset TCP (RST) thật thay vì đóng bình thường có thể cho lỗi “Recv failure” hoặc mã lỗi khác; đây là hai kiểu lỗi mạng riêng.

### 6.7. HTTP hợp lệ nhưng JSON bị cắt về mặt nội dung

```bash
curl --http1.1 --silent --show-error \
  'http://127.0.0.1:18080/bad-json'
```

Ở đây `curl` có thể **exit 0**: server gửi đúng số byte công bố, kết nối kết thúc bình thường và `curl` không mặc định parse JSON. Để phát hiện lỗi, cần tầng ứng dụng phân tích dữ liệu. Nếu máy học có `jq`:

```bash
curl --http1.1 --silent --show-error \
  'http://127.0.0.1:18080/bad-json' | jq -e .
```

`jq` sẽ báo lỗi cú pháp JSON. Với hệ thống Java, dùng JSON parser/schema validation; đừng kết luận “body hợp lệ” chỉ từ `Content-Type: application/json`.

### 6.8. Phân biệt HTTP lỗi và transport lỗi qua exit code

| Quan sát từ `curl` | Diễn giải trong fixture | Điều cần ghi nhận |
|---|---|---|
| HTTP `200`, exit 0, JSON hợp lệ | `/ok` | Đủ transfer + đủ nội dung |
| Exit 28 | `/slow-headers` hoặc `/slow-body` quá hạn | Vị trí timeout và tổng thời gian |
| Exit 18 (thường gặp) | `/truncate-length` | Bytes nhận so với declared length |
| Exit 52 (thường gặp) | `/disconnect` | Không có response status |
| HTTP `200`, exit 0, JSON parser lỗi | `/bad-json` | HTTP hoàn tất nhưng application payload lỗi |
| HTTP `503`, exit 0 nếu không dùng `--fail` | Server cố ý trả lỗi HTTP hợp lệ | Status khác với lỗi transport |

Vì mã lỗi của `curl` có thể thay đổi theo cách socket bị đóng, phiên bản và giao thức, test ổn định nên kết hợp **exit code, có/không status, header, số byte, nội dung và thời gian**.

## 7. Ví dụ assertion trong Java và JUnit 5

Java `HttpClient` cung cấp các handler cho response body và exception tầng I/O. Ví dụ dưới đây giả định server `HttpFaultServer` đang chạy ở loopback. `HttpRequest.Builder.timeout` đặt giới hạn chờ request; khi vượt hạn có thể nhận `HttpTimeoutException`. Khi đọc body `Content-Length` chưa đủ, handler gom toàn bộ body không được coi dữ liệu như một response hoàn chỉnh.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpFaultClientTest {
    private final HttpClient client = HttpClient.newHttpClient();

    private HttpRequest get(String path, Duration timeout) {
        return HttpRequest.newBuilder(
                    URI.create("http://127.0.0.1:18080" + path))
                .timeout(timeout)
                .GET()
                .build();
    }

    @Test
    void normalResponseIsComplete() throws Exception {
        var response = client.send(
                get("/ok", Duration.ofSeconds(5)),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("{\"ok\":true,\"items\":[1,2,3]}",
                response.body());
    }

    @Test
    void delayedHeadersExceedDeadline() {
        assertThrows(HttpTimeoutException.class, () ->
                client.send(
                    get("/slow-headers", Duration.ofMillis(500)),
                    HttpResponse.BodyHandlers.ofByteArray()));
    }

    @Test
    void truncatedFixedLengthIsNotAccepted() {
        IOException error = assertThrows(IOException.class, () ->
                client.send(
                    get("/truncate-length", Duration.ofSeconds(5)),
                    HttpResponse.BodyHandlers.ofByteArray()));

        assertTrue(error.getMessage() != null
                && !error.getMessage().isBlank());
    }

    @Test
    void connectionClosedBeforeStatusIsFailure() {
        assertThrows(IOException.class, () ->
                client.send(
                    get("/disconnect", Duration.ofSeconds(5)),
                    HttpResponse.BodyHandlers.ofByteArray()));
    }
}
```

Với `/slow-body`, các thư viện có thể áp timeout ở các giai đoạn khác nhau; nếu muốn assertion thời gian tổng độc lập với hành vi cụ thể của thư viện, hãy đặt deadline ở tầng điều phối toàn thao tác và kiểm thử việc hủy đọc response body. Có thể dùng `CompletableFuture.orTimeout(...)` với `sendAsync`, nhưng timeout của future **không chứng minh server đã dừng xử lý** và không mặc nhiên bảo đảm socket được đóng đúng lúc. Kiểm tra rõ lifecycle của request/task theo thư viện và phiên bản đang dùng.

Với `/bad-json`, Java `BodyHandlers.ofString()` có thể nhận toàn bộ text mà không ném lỗi. Cần parse JSON rồi kiểm tra schema, ví dụ dùng thư viện JSON parser hiện có trong dự án để xác nhận trường bắt buộc `orderId`/`status` không thiếu. Tránh tạo assertion “body không rỗng” cho API có hợp đồng phức tạp.

## 8. Kiểm thử đường đi thực qua proxy, gateway và CDN

Fixture loopback phía trên kiểm tra HTTP client với response giả lập. Trong thực tế, timeout và connection close thường xảy ra tại một trung gian.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant G as API Gateway
    participant O as Origin
    C->>E: GET /reports/907
    E->>G: Forward
    G->>O: Forward
    Note over O: Xử lý 8 giây
    Note over G: Upstream timeout 5 giây
    G-->>E: 504 Gateway Timeout
    E-->>C: 504 (hoặc response đã biến đổi)
    Note over O: Có thể vẫn hoàn thành sau khi gateway timeout
```

Trong tình huống này, client thấy một **response HTTP 504 hoàn chỉnh** nếu gateway trả kịp. Nếu chính kết nối client ↔ edge bị ngắt mà không có response cuối, client sẽ thấy **transport error**, không có `504`. Cần phân biệt để không gán mọi timeout là lỗi của origin.

### Quy trình fault injection trong staging

1. **Đo baseline** qua URL công khai: method, status, body, `Content-Length`/framing, TTFB, total time, request ID.
2. **Chọn một hop** để mô phỏng: client ↔ edge hoặc gateway ↔ origin. Ghi rõ ai đang chờ ai, mỗi tầng có timeout bao nhiêu.
3. **Bật một lỗi duy nhất** với giá trị đo được: ví dụ trì hoãn response upstream 2,5 giây, giới hạn client 1 giây; hoặc đóng stream sau đúng 40% body.
4. **Gọi lại qua URL public** và kiểm tra kết quả client thực sự nhận, không chỉ log origin.
5. **Đối chiếu log/trace** edge, gateway, origin bằng request/correlation ID: chặng nào đã gửi header, bao nhiêu byte đã chuyển, ai đóng trước và có retry không.
6. **Tắt fault, chạy baseline trở lại** để xác nhận môi trường phục hồi và tránh ảnh hưởng phép thử sau.

Tùy hệ thống, có thể sử dụng network proxy chuyên fault injection (ví dụ Toxiproxy), mock server, service mesh hoặc tính năng mô phỏng lỗi của test framework. Thông số quan trọng hơn tên công cụ: **delay ở đâu, bao lâu, gửi bao nhiêu byte, đóng theo kiểu nào và client kỳ vọng thấy gì**.

### Chú ý header và biến đổi qua trung gian

Một reverse proxy có thể:

- Buffer toàn bộ upstream response trước khi trả cho client. Khi origin gửi body chậm, client có thể chỉ thấy TTFB dài, thay vì thấy body từng phần.
- Chuyển HTTP/1.1 `chunked` thành HTTP/2 DATA frames. Test không được đòi header `Transfer-Encoding: chunked` xuất hiện ở client HTTP/2.
- Nén response hoặc sửa `Content-Length` khi chuyển nội dung. Phải đo bytes trên đoạn kết nối đang kiểm thử.
- Phục vụ từ CDN cache. Origin chậm có thể không ảnh hưởng lần gọi cache hit; cần kiểm soát cache key/TTL theo quyền test.
- Tự tạo lỗi `502`/`503`/`504`. Response lỗi HTML từ proxy có thể không khớp schema JSON mà API công bố.

Vì vậy, một phép thử chỉ gọi thẳng origin có thể bỏ qua chính lỗi mà người dùng gặp phải.

## 9. Ma trận kiểm thử delay, disconnect và dữ liệu thiếu

Tạo test theo **vị trí lỗi**, **response kỳ vọng** và **hành vi ứng dụng**. Các trường hợp dưới đây là khung chọn lọc; hệ thống không hỗ trợ streaming hay HTTP/3 không cần giả lập những tính năng đó.

| ID | Kịch bản mô phỏng | Quan sát mong đợi | Assertion quan trọng |
|---|---|---|---|
| **FI-01** | Delay trước khi thiết lập kết nối | Connect timeout, chưa có HTTP status | Không tạo dữ liệu kết quả giả |
| **FI-02** | Kết nối xong, delay response headers | TTFB lớn; overall deadline hết hạn | Client báo timeout rõ ràng |
| **FI-03** | Header đến nhanh, body dừng giữa chừng | Đã thấy status nhưng body chưa đủ | Không chấp nhận phần body như thành công |
| **FI-04** | Body gửi rất chậm, đều đặn | Có tiến triển nhưng vượt deadline tổng | Overall deadline vẫn được thực thi |
| **FI-05** | Đóng kết nối trước status line | EOF/empty reply, không có status | Không map mặc định thành status giả `500` |
| **FI-06** | Cắt body trước `Content-Length` | Lỗi framing hoặc I/O | Đếm bytes nhận; không parse partial |
| **FI-07** | Thiếu chunk cuối của HTTP/1.1 | Chunked response không hoàn chỉnh | Không coi EOF là kết thúc hợp lệ |
| **FI-08** | HTTP hoàn chỉnh, JSON sai cú pháp | Có `200` và transport thành công | JSON parser phải báo lỗi |
| **FI-09** | JSON hợp lệ nhưng thiếu field bắt buộc | Có `200`, parse JSON được | Schema/business validation phải báo lỗi |
| **FI-10** | Response gzip bị cắt | Giải nén thất bại hoặc phát hiện không đủ | Không trả dữ liệu giải nén dở |
| **FI-11** | Client dừng upload giữa body | Origin có request chưa hoàn chỉnh | Không commit nghiệp vụ dựa trên body thiếu |
| **FI-12** | Server đóng khi client đang đọc từ kết nối tái sử dụng | I/O error hoặc client tự kết nối lại hợp lệ | Retry tuân ngữ nghĩa method |
| **FI-13** | HTTP/2 stream bị reset giữa DATA | Lỗi stream, không có complete body | Không coi `:status 200` là đủ |
| **FI-14** | Gateway upstream timeout | Có thể nhận `504` hoàn chỉnh | Phân biệt lỗi gateway với client read timeout |
| **FI-15** | Client ngắt sau khi origin đã commit | Client thiếu kết quả cuối | Retry có idempotency, không tạo hiệu ứng trùng |
| **FI-16** | `206 Partial Content` cho request `Range` hợp lệ | Chỉ nhận đúng vùng dữ liệu được yêu cầu | Không báo nhầm “truyền thiếu” |
| **FI-17** | Response streaming không có heartbeat | Idle timeout hoặc client tự ngắt | Ghi nhận event hoàn chỉnh, cơ chế reconnect |
| **FI-18** | Trên tuyến redirect, chặng đích trả chậm/ngắt | Có `3xx` trước đó, chặng cuối lỗi | Không nhầm `3xx` là kết quả cuối của API |

Đối với FI-11, có thể dùng client test kiểm soát body publisher để cố ý gửi ít byte hơn cam kết, hoặc đóng upload stream trong một proxy staging. Không dùng request HTTP sai framing đến hệ thống production; proxy hoặc máy chủ có thể xử lý khác và ảnh hưởng các connection tái sử dụng.

## 10. Kiểm thử request body bị truyền thiếu

Cho đến đây, ví dụ chủ yếu cắt **response**. Còn một chiều khác: client upload bị dừng trước khi gửi đủ body. Lúc này, máy chủ không được coi payload chưa hoàn chỉnh là dữ liệu hợp lệ.

Ví dụ request có framing cố định:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 1000

{"records":[ ...
```

Nếu client chỉ gửi 100 byte và đóng kết nối, server có thể ghi nhận lỗi đọc body, reject request hoặc đóng stream; nhưng không được commit import một phần nếu hợp đồng yêu cầu nguyên tử. Đặc biệt quan trọng với upload file, thanh toán và dữ liệu batch.

Nếu server trả `413 Content Too Large` trước khi client gửi xong body, đây có thể là **từ chối có chủ ý**, không phải lỗi truyền thiếu ngẫu nhiên. Với HTTP/1.1, `Expect: 100-continue` có thể cho server cơ hội từ chối sớm; cần kiểm tra cách client xử lý response tạm thời `100 Continue` và phản hồi lỗi cuối cùng.

### Tình huống multipart hoặc streaming upload

Upload multipart có boundary, metadata và phần nội dung file; client có thể ngắt giữa một part. Hãy kiểm tra:

- Có đủ boundary và các phần bắt buộc không?
- Kích thước thực và checksum có khớp metadata đã công bố không?
- File tạm có được dọn khi request thất bại không?
- Tác vụ xử lý nền chỉ được phát khi dữ liệu đã hoàn chỉnh chưa?
- Nếu cho phép resume, server có quản lý offset và kiểm tra từng chunk theo hợp đồng không?

Nếu API thiết kế upload từng phần và xác nhận từng chunk, một chunk hợp lệ được commit **không đồng nghĩa** toàn bộ tệp đã được hoàn thành; cần state machine và hành động finalize rõ ràng.

## 11. Kiểm thử dữ liệu thiếu ở tầng ứng dụng

Một response có thể đúng framing mà vẫn sai nghiệp vụ. Ba lớp kiểm chứng nên được tách ra:

1. **Transport/framing:** response có kết thúc đúng và đủ số byte được công bố không?
2. **Representation:** nội dung có giải nén/giải mã đúng `Content-Encoding` và `Content-Type` không?
3. **Application contract:** JSON/XML/Protobuf có schema đúng, đủ trường, đúng kiểu và nhất quán với dữ liệu hay không?

Ví dụ HTTP hợp lệ nhưng trả object không đủ:

```json
{
  "orderId": "ord-907",
  "items": [
    {"sku": "P1", "quantity": 2}
  ]
}
```

Nếu hợp đồng yêu cầu cả `status`, `totalAmount` và `currency`, hãy xác nhận thiếu field bằng schema validator. Một JSON array ngắn hơn số dòng được công bố trong `X-Total-Count` cũng có thể cần kiểm tra, nhưng phải xét **phân trang**: số phần tử trong một trang không nhất thiết bằng tổng toàn bộ dữ liệu.

### Đừng dùng Content-Length làm checksum nghiệp vụ

`Content-Length` chỉ giúp nhận biết byte đã truyền trong trường hợp nó mô tả độ dài body. Nếu một proxy/ứng dụng cắt JSON rồi cập nhật `Content-Length` thành độ dài body mới, tầng HTTP thấy message hợp lệ. Khi yêu cầu toàn vẹn dữ liệu end-to-end, có thể cần hash/checksum ở tầng ứng dụng, định dạng có length/signature riêng, versioning hoặc xác nhận số phần tử.

Với `Content-Encoding: gzip`, lỗi CRC hoặc truncated gzip stream có thể được phát hiện ở bước giải nén. Đừng giả định mọi thư viện sẽ tự ném exception như nhau; thử với codec và body handler đang dùng.

### Streaming không có khái niệm body “đủ” như JSON cố định

Với Server-Sent Events (SSE), response có thể giữ kết nối rất lâu và không có `Content-Length`. Đo một stream bằng “đã nhận đủ toàn bộ body hay chưa” là sai mục tiêu. Thay vào đó, xác minh event được phân cách đúng, client nhận được từng event, timeout khi idle vượt giới hạn, và reconnect/resume theo `Last-Event-ID` nếu hệ thống hỗ trợ.

Tương tự, download theo `Range` phải kiểm tra `Content-Range`, offset, tổng kích thước và checksum của tài nguyên sau khi ghép phần; không báo lỗi chỉ vì từng response chứa một phần file.

## 12. Retry sau timeout/ngắt kết nối: cẩn thận hiệu ứng nghiệp vụ

Từ góc nhìn client, timeout có thể xảy ra **sau khi server đã xử lý xong**:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order Service
    participant D as Database
    C->>G: POST /orders (attempt 1)
    G->>S: Forward request
    S->>D: COMMIT ord-907
    D-->>S: OK
    S-->>G: 201 Created
    Note over G,C: Response bị mất khi chuyển về client
    G--xC: Timeout / connection reset
    C->>G: POST /orders (attempt 2, cùng operation key)
    G->>S: Forward request
    S-->>G: Trả lại ord-907 đã tồn tại
    G-->>C: Kết quả cho cùng một ý định
```

Nếu `POST` được retry với một khóa mới hoặc không có cơ chế idempotency, đơn hàng có thể bị tạo hai lần. Vì vậy:

- `GET`/`HEAD` đúng ngữ nghĩa thường an toàn hơn khi retry; `PUT` và `DELETE` idempotent theo HTTP nhưng vẫn cần kiểm thử side effect thực tế.
- `POST` và một số `PATCH` có thể tạo hiệu ứng trùng; cần hợp đồng idempotency hoặc API truy vấn trạng thái thao tác.
- Giữ nguyên `Idempotency-Key` cho mọi attempt của cùng một ý định khi API có hỗ trợ.
- Dùng giới hạn attempts, overall deadline và backoff; không retry mọi lỗi vô hạn.
- Đo **số hiệu ứng đã commit**, không chỉ số lần HTTP request hay status cuối.

Bài test mô phỏng lỗi transport chỉ được coi là tốt khi client **không tự suy rằng origin chưa xử lý**. Trong thao tác thanh toán, có thể cần đối soát với payment provider sau khi mất response.

## 13. Thiết kế assertion để test chạy lặp lại được

Một bài test chỉ ghi “có lỗi” thường yếu. Hãy nêu rõ **đầu vào**, **điểm gây lỗi**, **quan sát** và **hệ quả ứng dụng**.

Ví dụ cho tình huống truyền thiếu:

```text
Scenario: FI-06 / truncated fixed-length response
Given:
  GET /v1/report/907 trên staging
  Backend dự định trả 1.000 byte, status 200
When:
  Fault proxy chuyển headers, chuyển 400 byte, rồi đóng socket
Then:
  HTTP client không báo thành công ở tầng đọc toàn bộ response
  Ứng dụng không lưu report 400 byte như file hoàn chỉnh
  Có log correlation ID và received_bytes=400, expected_bytes=1000
  Không có side effect cập nhật trạng thái "download completed"
  Tắt fault thì baseline nhận đủ file
```

Ví dụ cho phản hồi chậm:

```text
Scenario: FI-02 / slow response headers
Given:
  Connect nhanh hơn 100 ms trong môi trường test
  Client overall deadline = 1000 ms
When:
  Server trì hoãn gửi status line 2500 ms
Then:
  Client kết thúc bằng timeout trước khi có response cuối
  Tổng thời gian nằm trong khoảng dung sai có nêu trong test
  Log có thông tin "timeout before response headers"
  Không tự biến lỗi thành HTTP status 200
```

Thời gian trong test luôn có jitter; tránh assert chính xác `elapsed == 1000 ms`. Dùng biên đủ rộng để tránh false failure do lịch CPU, GC hoặc CI chậm. Với timer ảo của mock client, bạn có thể assert chính xác thứ tự sự kiện; với I/O thực, ưu tiên **quan sát hành vi** hơn một mili giây tuyệt đối.

### Nên lưu những gì trong báo cáo

| Dữ liệu | Lý do |
|---|---|
| Method, URL/route, HTTP version | Biết trường hợp đang kiểm tra |
| Fault ID, vị trí hop, cấu hình delay/bytes | Tái hiện được |
| Request ID hoặc trace ID | Nối log qua các tầng |
| Có/không HTTP status; status nếu có | Phân biệt response lỗi và network failure |
| Thời gian DNS/connect/TLS/TTFB/total | Khoanh vùng độ trễ |
| Bytes công bố, bytes nhận, encoding | Xác minh truyền thiếu |
| Lỗi decoder/parser/schema | Biết tầng nào phát hiện sai |
| Số attempts và hiệu ứng nghiệp vụ | Kiểm tra retry an toàn |
| Kết quả baseline sau khi tắt fault | Chứng minh lỗi do fault injection |

Không ghi token truy cập, mật khẩu, dữ liệu cá nhân hoặc toàn bộ body nhạy cảm vào log chỉ để phục vụ test. Có thể log kích thước, hash và định danh giả lập thay cho nội dung.

## 14. Các bẫy thường gặp

**Bẫy 1 — Thấy status 200 thì coi là thành công.** Với response stream, status đến trước khi body hoàn tất; client còn có thể gặp lỗi timeout, EOF hoặc giải nén. Chỉ đánh dấu hoàn thành sau khi handler đã đọc và xác minh dữ liệu cần thiết.

**Bẫy 2 — Coi mọi đóng kết nối là truncate.** Một HTTP/1.1 response được xác định kết thúc bằng EOF có thể đóng bình thường; `HEAD`/`204`/`304` thường không có body; SSE có vòng đời stream riêng. Đối chiếu framing và contract thay vì đòi body luôn tồn tại.

**Bẫy 3 — Ghi `Content-Length` theo số ký tự Unicode.** `Content-Length` là **số byte**, không phải số ký tự. Dùng `body.getBytes(StandardCharsets.UTF_8).length` trong Java trước khi phát header.

**Bẫy 4 — Mô phỏng chậm bằng `Thread.sleep` sau khi response đã được buffer hết.** Nếu framework giữ response trong buffer, bạn không thực sự kiểm thử slow streaming. Cần flush giữa các chunk hoặc dùng fault proxy tại hop cần đo.

**Bẫy 5 — Cắt body nhưng gửi lại `Content-Length` đã giảm.** Lúc đó message có thể hoàn chỉnh theo framing. Test sẽ thuộc nhóm **ứng dụng thiếu dữ liệu**, không còn là mô phỏng lỗi truyền thiếu có thể phát hiện bằng HTTP.

**Bẫy 6 — Nhầm client timeout với gateway timeout.** Client hết `--max-time` trước khi nhận status khác với gateway tự trả `504`. Cần kiểm tra response thực tế và log từng tầng.

**Bẫy 7 — Test qua origin và kết luận URL công khai đúng.** CDN/proxy có thể buffer, cache, chuyển HTTP version hoặc cắt response bằng timeout riêng. Kiểm thử đường đi thật khi cần bảo đảm trải nghiệm client.

**Bẫy 8 — Retry tạo trùng giao dịch sau mất response.** Timeout không chứng minh server chưa commit. Các thao tác ghi cần idempotency/đối soát thích hợp.

**Bẫy 9 — Chỉ test “happy path” của JSON parser.** `curl` exit 0 trên một body sai cú pháp nhưng framing đúng. Cần kiểm tra schema, type, field bắt buộc và invariant nghiệp vụ.

**Bẫy 10 — Chạy fault injection trên tài nguyên dùng chung ngoài phạm vi test.** Phép thử lỗi mạng nên cô lập ở loopback/staging/sandbox, có timeout, điều kiện tắt fault và cơ chế dọn dữ liệu thử nghiệm.

## 15. Bài tập vận dụng

### Bài A — `200` rồi lỗi sau 30% body

Một proxy chuyển response file 10 MB đến client. Client nhận headers `200 OK` và `Content-Length: 10485760`, sau đó proxy ngắt kết nối sau khoảng 3 MB.

**Câu hỏi:** Có phải download thành công? Kiểm tra thế nào?

**Gợi ý:** Không. Dù có `200`, body ít hơn declared length; cần kiểm tra số byte và lỗi I/O. Đừng phát sự kiện “download completed” hoặc dùng file chưa đầy đủ. Với download hỗ trợ resume, phải xác minh `ETag`/`If-Range`, `Range` và `Content-Range` trước khi ghép lại.

### Bài B — Server gửi 1 byte mỗi giây

Client có idle timeout 3 giây và deadline tổng 10 giây. Server luôn gửi thêm một byte trước khi đủ 3 giây, nhưng cần 60 giây mới hoàn tất response.

**Câu hỏi:** Timeout nào cần bảo vệ ứng dụng?

**Gợi ý:** Idle timeout có thể không kích hoạt vì liên tục có tiến triển; overall deadline 10 giây phải chặn thao tác quá lâu. Test hai timer độc lập.

### Bài C — JSON sai nhưng curl báo exit 0

Server trả `200 OK` và body `{"name":"Lan"` với `Content-Length` đúng bằng số byte đã gửi; socket đóng bình thường.

**Câu hỏi:** Đây là lỗi framing hay dữ liệu?

**Gợi ý:** Framing có thể hoàn chỉnh; JSON sai cú pháp. Thêm assertion ở parser. Nếu JSON hợp lệ nhưng thiếu field bắt buộc, thêm schema validation.

### Bài D — Gateway trả 504, origin tiếp tục chạy

Client gọi `POST /payments`. Gateway timeout ở giây thứ 4 và trả `504`, nhưng origin hoàn thành thanh toán ở giây thứ 6.

**Câu hỏi:** Có nên retry tự động ngay lập tức bằng request mới?

**Gợi ý:** Không thể kết luận request đầu thất bại. Dùng cùng operation/idempotency key nếu API có bảo đảm, hoặc truy vấn/đối soát trạng thái. Quan sát thanh toán đã commit để tránh trừ tiền hai lần.

### Bài E — Truyền `chunked` và đóng sau một chunk

Server trả `Transfer-Encoding: chunked`, gửi chunk `3\r\nabc\r\n` rồi đóng mà không gửi `0\r\n\r\n`.

**Câu hỏi:** Vì sao nhận được chữ `abc` vẫn chưa phải thành công?

**Gợi ý:** Chunked framing yêu cầu dấu kết thúc hợp lệ. Có byte ứng dụng đã đến không đồng nghĩa response đã kết thúc đúng.

## 16. Checklist hoàn thành kiểm thử

Trước khi kết luận client-server chịu lỗi truyền tải tốt, xác minh các tiêu chí:

- **Baseline rõ ràng:** URL, method, header, body, phiên bản HTTP, trạng thái bình thường và thời gian đã được ghi nhận.
- **Điểm fault được xác định:** trước status, sau headers, giữa body, khi upload, sau khi origin commit hoặc tại một hop trung gian.
- **Timeout được phân loại:** connect, idle/read và overall deadline không bị trộn lẫn.
- **Response được kiểm tra trọn vẹn:** status chỉ là một phần; đủ body/framing, giải mã đúng và tuân thủ schema/contract.
- **Có case truncation rõ ràng:** `Content-Length` mismatch, thiếu chunk kết thúc, ngắt stream và dữ liệu nghiệp vụ thiếu dù HTTP hoàn chỉnh.
- **Không nhầm partial hợp lệ với lỗi:** `206 Range`, `HEAD`, `204`/`304` và streaming được đánh giá theo ngữ nghĩa riêng.
- **Retry an toàn:** khi kết quả request cũ không chắc chắn, không tự tạo thêm hiệu ứng nghiệp vụ do gửi lại.
- **Quan sát đủ thông tin:** request ID, status nếu có, thời gian, byte count, lỗi parser và số attempt được lưu trong log test.
- **Chạy lại được:** fault có mức delay/byte xác định, có đường baseline và có bước tắt fault/dọn dữ liệu.

Bài kiểm thử tốt không dừng ở câu “client báo timeout”. Nó phải chỉ ra **request đang ở giai đoạn nào**, **phản hồi đã truyền được bao nhiêu**, **điều kiện HTTP có hoàn chỉnh không**, và **ứng dụng đã xử lý phần dữ liệu đó ra sao**.
