# Gửi yêu cầu bằng Java và kiểm tra việc đọc, đóng nội dung phản hồi

> **Thực hành tổng hợp — HTTP request–response.** Bài lab này dùng `java.net.http.HttpClient` để gửi các yêu cầu HTTP, kiểm tra status/header/body, sau đó chứng minh vì sao **đọc đủ, đóng đúng và xử lý lỗi trong lúc đọc body** là một phần thiết yếu của giao tiếp client–server. Bạn sẽ dựng HTTP server cục bộ với các phản hồi có độ dài xác định, truyền theo chunk, không có body, chuyển hướng và bị cắt đột ngột.

## 1. Mục tiêu và sản phẩm cuối

Sau khi hoàn thành, bạn có thể:

1. Tạo `HttpClient` và `HttpRequest`, gửi `GET`, đọc URL, method, status code, protocol version và response headers trong Java.
2. Phân biệt `BodyHandlers.ofString()`, `ofInputStream()`, `discarding()` và `ofFile()` để chọn cách xử lý phù hợp.
3. Đọc body theo vòng lặp `InputStream.read(...)` đến `-1`, đếm số byte thực nhận và kiểm tra với `Content-Length` khi header này có mặt.
4. Đóng `InputStream` bằng `try-with-resources` trong mọi nhánh, kể cả khi xử lý lỗi hoặc chỉ đọc một phần.
5. Giải thích vì sao đóng stream trước khi đọc hết có thể khiến kết nối không tái sử dụng được; ngược lại, đọc hết/loại bỏ body có thể giúp HTTP client tái sử dụng kết nối.
6. Phân biệt `200 OK`, `204 No Content`, `302 Found`, `404 Not Found` và lỗi truyền tải xảy ra **sau khi đã nhận được status 200**.
7. Không nhầm `Transfer-Encoding: chunked` với nội dung người dùng, hoặc coi `available()` và `Content-Length` là số byte đã đọc.
8. Mở rộng cách làm sang cache, redirect, content negotiation, nén nội dung, timeout và HTTP/2 mà không đánh đồng khác biệt về kết nối với ngữ nghĩa phản hồi.

**Sản phẩm nộp:** mã chạy được trong thư mục lab của bạn, bảng nhật ký các lượt request, kết quả so sánh byte nhận được, và lời giải các tình huống cuối bài.

## 2. Vì sao vòng đời response body quan trọng?

Một request không kết thúc đối với ứng dụng chỉ vì đã nhận status line và header. Ví dụ:

```http
GET /large HTTP/1.1
Host: 127.0.0.1:8767
Accept: application/octet-stream

HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 65536

<65536 byte dữ liệu>
```

Đoạn phía trên minh họa **hai thông điệp liên tiếp**: request trước và response sau; dòng `<65536 byte dữ liệu>` là chú thích, không phải ký tự của body thật.

Khi dùng `BodyHandlers.ofInputStream()`, Java cung cấp một `InputStream` để ứng dụng **tiếp tục đọc body**. Sau khi `HttpClient.send(...)` trả về, việc đọc body có thể vẫn chưa hoàn tất. Nếu không đọc tiếp hoặc không đóng stream, bạn có thể giữ tài nguyên mạng và gây khó cho việc tái sử dụng kết nối.

Ngược lại, `BodyHandlers.ofString()` và `ofFile()` chỉ hoàn tất response sau khi subscriber tương ứng xử lý xong body; bạn không cần tự đóng một `InputStream` từ hai handler đó. `discarding()` nhận rồi bỏ qua body khi không cần nội dung.

| Cách nhận body | `HttpResponse.body()` | Phù hợp | Điều cần kiểm soát |
| --- | --- | --- | --- |
| `BodyHandlers.ofString(UTF_8)` | `String` | JSON/text nhỏ, dữ liệu đã giới hạn | Không dùng cho body rất lớn hoặc không tin cậy nếu chưa có giới hạn |
| `BodyHandlers.ofByteArray()` | `byte[]` | Dữ liệu nhị phân nhỏ cần xử lý trong RAM | Toàn bộ body được giữ trong bộ nhớ |
| `BodyHandlers.ofInputStream()` | `InputStream` | Tệp lớn, xử lý streaming, đọc theo từng khối | **Phải đọc hết hoặc đóng**; nên dùng `try-with-resources` |
| `BodyHandlers.discarding()` | `Void` (thường là `null`) | Cần biết status/header nhưng không cần body | Client vẫn cần tiếp nhận và bỏ qua dữ liệu; không phải không tải gì |
| `BodyHandlers.ofFile(path)` | `Path` | Lưu body xuống ổ đĩa | Kiểm tra status, dung lượng, nội dung và việc lưu tệp trước khi dùng |

**Lưu ý về HTTP status:** `HttpClient` không tự coi mọi phản hồi `4xx`/`5xx` là ngoại lệ. Bạn vẫn có thể đọc body lỗi như thường; ứng dụng phải tự kiểm tra `response.statusCode()`. Nếu thông điệp bị ngắt trong lúc truyền, lỗi `IOException` có thể xảy ra **sau khi** code đã in `200`.

### Ba trạng thái dễ nhầm

```mermaid
flowchart TD
    A[Nhận status và headers] --> B{Chọn BodyHandler}
    B --> C[ofString / ofFile / discarding]
    B --> D[ofInputStream]
    C --> E[Handler hoàn tất xử lý body]
    D --> F{Ứng dụng xử lý stream}
    F -->|Đọc đến EOF| G[Body được tiêu thụ hết]
    F -->|Chỉ đọc một phần| H[Đóng stream trong finally / try-with-resources]
    F -->|Đọc gặp IOException| H
    E --> I[Kiểm tra status, byte và nội dung]
    G --> I
    H --> J[Không coi body là hoàn tất]
```

Đọc hết body và đóng body là **hai thao tác khác nhau**: đóng trước EOF giải phóng tài nguyên nhưng không chứng minh nội dung đã tải đủ; đọc tới EOF là điều kiện về dòng byte nhưng vẫn phải kiểm tra kết quả theo yêu cầu nghiệp vụ.

## 3. Chuẩn bị môi trường

**Yêu cầu:** JDK 17 trở lên (không chỉ JRE), terminal, trình soạn thảo văn bản. Các lệnh mẫu dùng PowerShell trên Windows; trên Linux/macOS có thể thay `curl.exe` bằng `curl` và dùng cú pháp shell tương đương. Không cần thư viện bên thứ ba, Maven, Gradle hoặc Internet.

Kiểm tra:

```powershell
java -version
javac -version
```

Tạo một thư mục riêng, ví dụ `java-http-body-lab`, và đặt **hai file** `LabServer.java`, `LabClient.java` ở đó. Các lệnh `java ... .java` phía dưới dùng tính năng *source-file mode* có từ Java 11; bài cố định JDK 17 để mã có thể dùng `HexFormat` và các API hiện đại.

Sơ đồ:

```text
Java LabClient                  Java LabServer
(HttpClient)                    (HttpServer)
   | GET /text --------------------> |
   | <---- 200 + Content-Length ---- |
   | GET /large -------------------> |
   | <---- 200 + 65536 bytes ------- |
   | GET /chunked -----------------> |
   | <---- 200 + chunked body ------ |
   | GET /broken ------------------> |
   | <---- 200 headers + body dở --- X (đứt luồng)
```

Cả server và client chạy trên `127.0.0.1`, cổng `8767`. Dữ liệu do lab sinh ra không chứa bí mật.

## 4. Viết HTTP server mô phỏng

Tạo `LabServer.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class LabServer {
    private static final byte[] LARGE = makeLarge();

    private static byte[] makeLarge() {
        byte[] data = new byte[65_536];
        for (int i = 0; i < data.length; i++) {
            data[i] = (byte) ('A' + i % 26);
        }
        return data;
    }

    private static void writeText(HttpExchange ex, int status, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=utf-8");
        ex.sendResponseHeaders(status, data.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(data);
        }
    }

    private static void serve(HttpExchange ex) throws IOException {
        String method = ex.getRequestMethod();
        String path = ex.getRequestURI().getPath();
        System.out.println(method + " " + path);

        ex.getResponseHeaders().set("Cache-Control", "no-store");
        ex.getResponseHeaders().set("X-Lab", "java-response-body");

        if (!method.equals("GET")) {
            ex.getResponseHeaders().set("Allow", "GET");
            writeText(ex, 405, "Only GET is supported\n");
            return;
        }

        switch (path) {
            case "/text":
                writeText(ex, 200, "Chào từ Java HTTP!\n");
                return;

            case "/missing":
                writeText(ex, 404, "Resource not found\n");
                return;

            case "/empty":
                ex.sendResponseHeaders(204, -1); // No Content
                return;

            case "/redirect":
                ex.getResponseHeaders().set("Location", "/text");
                ex.sendResponseHeaders(302, -1);
                return;

            case "/large":
                ex.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
                ex.sendResponseHeaders(200, LARGE.length);
                try (OutputStream out = ex.getResponseBody()) {
                    for (int pos = 0; pos < LARGE.length; pos += 4096) {
                        out.write(LARGE, pos,
                            Math.min(4096, LARGE.length - pos));
                    }
                }
                return;

            case "/chunked":
                ex.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                // Trong HttpServer, 0 kích hoạt chunked transfer
                // cho HTTP/1.1; không đặt Content-Length cố định.
                ex.sendResponseHeaders(200, 0);
                try (OutputStream out = ex.getResponseBody()) {
                    out.write("chunk-A\n".getBytes(StandardCharsets.UTF_8));
                    out.write("chunk-B\n".getBytes(StandardCharsets.UTF_8));
                }
                return;

            case "/broken":
                ex.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
                ex.sendResponseHeaders(200, LARGE.length);
                // Cố ý kết thúc body sau 100/65536 byte.
                // Có thể xuất hiện IOException trong log server.
                try (OutputStream out = ex.getResponseBody()) {
                    out.write(LARGE, 0, 100);
                    out.flush();
                } catch (IOException e) {
                    System.out.println("Intentional incomplete response: "
                        + e.getClass().getSimpleName());
                }
                return;

            default:
                writeText(ex, 404, "Unknown path\n");
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8767), 0);
        server.createContext("/", ex -> {
            try {
                serve(ex);
            } catch (IOException e) {
                System.err.println("Request error: " + e.getMessage());
            } finally {
                ex.close();
            }
        });
        server.start();
        System.out.println("Ready: http://127.0.0.1:8767");
    }
}
```

Chạy tại **terminal 1**:

```powershell
java --add-modules jdk.httpserver LabServer.java
```

Giữ terminal này chạy. Kỳ vọng dòng `Ready: http://127.0.0.1:8767`. Nếu lệnh báo port đã sử dụng, sửa số `8767` ở cả hai file, không tùy ý đổi một bên rồi thử lại.

Thử server độc lập bằng **terminal 2**:

```powershell
curl.exe -i http://127.0.0.1:8767/text
curl.exe -i http://127.0.0.1:8767/missing
curl.exe -i http://127.0.0.1:8767/redirect
```

Kiểm tra sự khác nhau giữa `200`, `404` và `302`, và đọc header `Location` của redirect. Không thêm `-L` vào các lệnh này: `-L` khiến curl tự đi theo redirect, làm mất cơ hội quan sát status `302` đầu tiên.

## 5. Viết Java HTTP client: request, status, header, body

Tạo `LabClient.java`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;

public class LabClient {
    private static final URI BASE = URI.create("http://127.0.0.1:8767");

    // Tái sử dụng một HttpClient qua nhiều request.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_1_1)
        .build();

    private static HttpRequest get(String path) {
        return HttpRequest.newBuilder(BASE.resolve(path))
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "*/*")
            .GET()
            .build();
    }

    private static void showHeaders(HttpResponse<?> response) {
        HttpRequest request = response.request();
        HttpHeaders headers = response.headers();
        System.out.println(request.method() + " " + request.uri());
        System.out.println("version=" + response.version());
        System.out.println("status=" + response.statusCode());
        System.out.println("content-type="
            + headers.firstValue("Content-Type").orElse("<absent>"));
        System.out.println("content-length="
            + headers.firstValue("Content-Length").orElse("<absent>"));
        System.out.println("location="
            + headers.firstValue("Location").orElse("<absent>"));
    }

    private static void text(String path) throws Exception {
        HttpResponse<String> response = CLIENT.send(
            get(path),
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        showHeaders(response);
        System.out.println("body=[" + response.body() + "]");
        System.out.println("chars=" + response.body().length());
    }

    private static void stream(String path) throws Exception {
        HttpResponse<InputStream> response = CLIENT.send(
            get(path), HttpResponse.BodyHandlers.ofInputStream());
        showHeaders(response);

        long expected = response.headers()
            .firstValueAsLong("Content-Length").orElse(-1L);
        long total = 0;
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        boolean reachedEof = false;

        // Body của response được mở cho tới khi đọc hết hoặc đóng.
        try (InputStream body = response.body()) {
            byte[] buffer = new byte[8192];
            int size;
            while ((size = body.read(buffer)) != -1) {
                digest.update(buffer, 0, size);
                total += size;
            }
            reachedEof = true;
        } catch (IOException e) {
            System.out.println("READ ERROR: "
                + e.getClass().getSimpleName() + ": " + e.getMessage());
        }

        System.out.println("bytes-received=" + total);
        System.out.println("reached-eof=" + reachedEof);
        System.out.println("expected-length="
            + (expected < 0 ? "<unknown>" : expected));
        System.out.println("length-match="
            + (reachedEof && expected >= 0 && expected == total));
        if (reachedEof) {
            System.out.println("sha256="
                + HexFormat.of().formatHex(digest.digest()));
        }
    }

    private static void closeEarly() throws Exception {
        HttpResponse<InputStream> response = CLIENT.send(
            get("/large"), HttpResponse.BodyHandlers.ofInputStream());
        showHeaders(response);

        try (InputStream body = response.body()) {
            byte[] first = body.readNBytes(32);
            System.out.println("read-first=" + first.length);
            // Không đọc tới EOF; ra khỏi try sẽ gọi close().
        }
        System.out.println("stream closed before EOF; download incomplete");
    }

    private static void discard() throws Exception {
        HttpResponse<Void> response = CLIENT.send(
            get("/large"), HttpResponse.BodyHandlers.discarding());
        showHeaders(response);
        System.out.println("body=" + response.body());
        System.out.println("received and discarded by handler");
    }

    private static void saveFile() throws Exception {
        Path path = Path.of("lab-copy.bin");
        HttpResponse<Path> response = CLIENT.send(
            get("/large"), HttpResponse.BodyHandlers.ofFile(path));
        showHeaders(response);
        if (response.statusCode() != 200) {
            System.out.println("Unexpected status; do not trust saved file");
            return;
        }
        System.out.println("saved=" + response.body().toAbsolutePath());
        System.out.println("file-bytes=" + Files.size(response.body()));
    }

    public static void main(String[] args) throws Exception {
        String task = args.length == 0 ? "help" : args[0];
        switch (task) {
            case "text": text("/text"); break;
            case "missing": text("/missing"); break;
            case "empty": text("/empty"); break;
            case "redirect": text("/redirect"); break;
            case "stream": stream("/large"); break;
            case "chunked": stream("/chunked"); break;
            case "early": closeEarly(); break;
            case "discard": discard(); break;
            case "file": saveFile(); break;
            case "broken": stream("/broken"); break;
            default:
                System.out.println(
                    "Usage: java LabClient.java "
                    + "[text|missing|empty|redirect|stream|chunked"
                    + "|early|discard|file|broken]");
        }
    }
}
```

**Chạy một kịch bản** từ terminal 2 bằng:

```powershell
java LabClient.java text
```

Bạn có thể biên dịch hai file riêng bằng `javac` rồi chạy `java LabClient text` nếu muốn, nhưng hãy dùng cùng JDK. `LabServer` sử dụng module `jdk.httpserver` đi kèm JDK (không phải thư viện tải từ Internet).

Ở đây, `HttpClient` được tạo một lần rồi tái sử dụng trong mỗi tiến trình. `HttpResponse` **không phải là `InputStream`**: chỉ khi chọn `ofInputStream()`, `response.body()` mới cần được đóng như một stream. Mã cố ý dùng `HttpClient.Redirect.NEVER` để quan sát riêng phản hồi `302`.

## 6. Thực hành A — Đọc text, status lỗi và phản hồi rỗng

Chạy lần lượt:

```powershell
java LabClient.java text
java LabClient.java missing
java LabClient.java empty
java LabClient.java redirect
```

Nhật ký mong đợi:

| Chế độ | URL path | Status | Body | Ghi chú |
| --- | --- | ---: | --- | --- |
| `text` | `/text` | `200` | `Chào từ Java HTTP!` và newline | `Content-Type: text/plain; charset=utf-8` |
| `missing` | `/missing` | `404` | `Resource not found` và newline | Java vẫn đọc body `404`; ứng dụng cần quyết định đây là lỗi |
| `empty` | `/empty` | `204` | Chuỗi rỗng | Không có response body; `Content-Length` có thể vắng mặt |
| `redirect` | `/redirect` | `302` | Rỗng | Có `Location: /text`; không đi theo redirect |

**A1 — Phân tích yêu cầu:** mã `get(path)` tạo method `GET` và request header `Accept: */*`; `request.uri()` thể hiện URL đầy đủ. `showHeaders` in HTTP version, status, `Content-Type`, `Content-Length` và `Location` thực nhận. Một số response header như `Date` hoặc header framing do HTTP server tự thêm; cách hiển thị có thể phụ thuộc JDK.

**A2 — Kiểm tra độ dài:** `response.body().length()` khi `body` là `String` đếm *UTF-16 code units* của Java, **không** phải số byte HTTP. Với tiếng Việt có dấu hoặc emoji, số đơn vị UTF-16 và byte UTF-8 có thể khác. Khi cần kiểm tra `Content-Length`, so **số byte** đã nhận, không so số ký tự.

**A3 — Câu hỏi:** Có nên gọi `response.body()` rồi giả định status luôn `200` không? **Không.** `HttpClient` vẫn trả `HttpResponse<String>` cho `404`. Kiểm tra status trước khi coi body là dữ liệu thành công; body của `4xx`/`5xx` thường là thông báo lỗi.

## 7. Thực hành B — Đọc tệp lớn bằng InputStream và đóng sau EOF

Chạy:

```powershell
java LabClient.java stream
```

Kỳ vọng những dòng chính:

```text
GET http://127.0.0.1:8767/large
version=HTTP_1_1
status=200
content-type=application/octet-stream
content-length=65536
bytes-received=65536
reached-eof=true
expected-length=65536
length-match=true
sha256=<64 ký tự hexadecimal>
```

Mã không đưa 65.536 byte vào một `String` hoặc một mảng có độ dài bằng toàn bộ response. Thay vào đó, nó liên tục dùng buffer **8 KiB** và cập nhật SHA-256 theo từng khối. Chú ý:

- Một lần gọi `read(buffer)` có thể trả **ít hơn** kích thước buffer ngay cả khi còn dữ liệu. Đừng cho rằng mỗi lượt luôn đủ 8192 byte.
- `read(...)` trả `-1` khi stream đạt EOF; chỉ sử dụng kết quả `-1` để kết luận đã đọc hết **theo stream**, sau đó mới đối chiếu metadata/checksum cần thiết.
- `try (InputStream body = response.body())` sẽ gọi `close()` dù quá trình đọc bình thường hay ném ngoại lệ.
- `Content-Length` là độ dài body của phản hồi trong ngữ cảnh framing hiện tại, **không** phải biến đếm số byte bạn đã xử lý. Nó có thể không xuất hiện, ví dụ khi server dùng chunked encoding trong HTTP/1.1.
- Có thể bổ sung mã băm chuẩn do nguồn tin cậy cung cấp để xác minh nội dung. Việc in SHA-256 vừa tính không tự chứng minh tệp là bản đúng nếu không có giá trị kỳ vọng độc lập.

**Thử thay đổi:** trong mã `stream`, đổi `new byte[8192]` thành `new byte[13]`, chạy lại và kiểm tra tổng byte/SHA-256. Kết quả phải không đổi vì thuật toán không phụ thuộc kích thước từng lần đọc.

### Sơ đồ vòng đời body stream

```mermaid
sequenceDiagram
    participant App as Java App
    participant Client as HttpClient
    participant Server as LabServer
    App->>Client: send(GET /large, ofInputStream)
    Client->>Server: GET /large
    Server-->>Client: HTTP/1.1 200 + headers
    Client-->>App: HttpResponse<InputStream>
    loop Đến khi read trả -1
        Server-->>Client: Các byte body tiếp theo
        App->>Client: body.read(buffer)
        Client-->>App: n byte
    end
    App->>Client: body.close() từ try-with-resources
    Note over App: So byte và checksum
```

Khi `send` trả về với `ofInputStream`, không có cam kết rằng toàn bộ body đã về tới ứng dụng. Vì thế **không được** đánh dấu tệp là hoàn tất ngay sau khi nhận `HttpResponse`.

## 8. Thực hành C — Đóng sớm và chủ động bỏ body

### C1. Đọc 32 byte rồi đóng

```powershell
java LabClient.java early
```

Kỳ vọng có:

```text
status=200
content-length=65536
read-first=32
stream closed before EOF; download incomplete
```

Body đã bị đóng trước EOF nên **không được** kết luận tải thành công chỉ dựa vào `status=200`. `close()` giúp giải phóng tài nguyên; tùy implementation, thời điểm và số byte còn chưa được đọc, kết nối phía dưới có thể bị hủy thay vì tái sử dụng. Không suy luận số kết nối TCP từ một lần chạy: client có thể đọc đệm trước và tái sử dụng kết nối khi đủ điều kiện.

**Không bao giờ** để một stream dở dang tồn tại vô hạn chỉ vì code đã đọc được prefix cần thiết. Các nhánh `return` sớm, `throw`, timeout và lỗi parse cũng phải đi qua `close()`.

### C2. Không cần body: để handler tiêu thụ và bỏ qua

```powershell
java LabClient.java discard
```

Kỳ vọng:

```text
status=200
content-length=65536
body=null
received and discarded by handler
```

`BodyHandlers.discarding()` tiêu thụ body rồi loại bỏ, cho phép ứng dụng đọc status/header mà không tự quản lý stream. Đây là một lựa chọn khi body không cần cho nghiệp vụ **nhưng phải cho phép tải đủ response**. Nó **không** đồng nghĩa chỉ tải header hoặc tiết kiệm toàn bộ băng thông. Nếu muốn dừng tải sớm để tiết kiệm dữ liệu, phải có cơ chế hủy/đóng đúng và chấp nhận khả năng mất lợi ích connection reuse.

### C3. Khi nào chọn giải pháp nào?

| Tình huống | Lựa chọn hợp lý |
| --- | --- |
| JSON nhỏ, biết giới hạn | `ofString` và kiểm tra status/Content-Type trước khi parse |
| Tệp lớn cần đọc từng khối và tính digest | `ofInputStream` + `try-with-resources` |
| Chỉ muốn status/header, body nhỏ | `discarding` |
| Muốn lưu trực tiếp body vào tệp | `ofFile`, kiểm tra kết quả và xử lý tệp một phần khi có lỗi |
| Chỉ đọc prefix rồi không cần phần còn lại | Đóng stream đúng cách; đừng coi lượt tải là hoàn chỉnh |
| Muốn tiếp tục tải tệp đang dở | Cần xử lý `Range`, `Content-Range`, `ETag`/`If-Range`; không ghép chỉ vì đã đọc được số byte |

## 9. Thực hành D — Lưu body xuống tệp bằng handler

Chạy:

```powershell
java LabClient.java file
```

Kỳ vọng `status=200` và `file-bytes=65536`; tệp `lab-copy.bin` xuất hiện trong thư mục lab. `BodyHandlers.ofFile(path)` quản lý việc ghi body xuống đường dẫn đã chọn rồi trả lại `Path`; với cách này, ứng dụng **không** tự lấy một stream response để đóng.

Kiểm tra byte đã ghi:

```powershell
Get-Item .\lab-copy.bin | Select-Object Name, Length
Get-FileHash .\lab-copy.bin -Algorithm SHA256
```

Đối chiếu digest trong `Get-FileHash` với dòng `sha256=...` ở bài B; hai phép băm cùng SHA-256 trên cùng dãy byte phải khớp, bỏ qua khác biệt chữ hoa/chữ thường trong ký tự hex.

**Điểm cần thận trọng khi mở rộng ứng dụng:** `ofFile` có thể tạo hoặc ghi tệp trước khi application kiểm tra status; nếu server trả `404` hoặc luồng bị lỗi, không được mặc nhiên coi tệp đích là tệp hợp lệ. Với file quan trọng, ghi vào **tệp tạm**, kiểm tra status/byte/checksum, rồi mới chuyển sang tên chính thức. Nếu ghi lỗi, dọn tệp tạm theo chính sách ứng dụng. Thời điểm body handler trả kết quả không thay thế kiểm chứng tính toàn vẹn nghiệp vụ.

## 10. Thực hành E — Body có Transfer-Encoding: chunked

Chạy:

```powershell
curl.exe -i http://127.0.0.1:8767/chunked
java LabClient.java chunked
```

Bạn sẽ thấy server trả `200`, `Content-Type: text/plain; charset=utf-8` và thường có `Transfer-Encoding: chunked` theo HTTP/1.1. Trong kết quả Java:

```text
status=200
content-length=<absent>
bytes-received=16
reached-eof=true
expected-length=<unknown>
length-match=false
sha256=<64 ký tự hexadecimal>
```

Body được giải mã khỏi **chunked transfer coding** trước khi ứng dụng đọc: nội dung logic là `chunk-A\nchunk-B\n`, tổng **16 byte ASCII**. Các marker kích thước chunk, CRLF dùng cho framing và chunk cuối không phải là dữ liệu mà `InputStream` trả cho ứng dụng.

`length-match=false` ở đây chỉ có nghĩa **không có `Content-Length` để so**, không chứng minh response sai. Giá trị `reached-eof=true` cho biết body đã được đọc đến EOF. Khi cần kiểm chứng, so byte thực nhận với kỳ vọng theo định dạng ứng dụng hoặc checksum đáng tin cậy, không mặc định HTTP nào cũng cung cấp `Content-Length`.

**Phân biệt thêm:** HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked` để định khung thông điệp theo cách HTTP/1.1. Tuy nhiên, ứng dụng Java vẫn đọc `InputStream` đến EOF và phải quản lý vòng đời body đúng như trên. `Content-Encoding: gzip` lại là *content coding*, khác hoàn toàn `Transfer-Encoding`; khi nội dung được nén, kiểm tra số byte cần xét theo đúng biểu diễn và khả năng giải mã của HTTP client.

## 11. Thực hành F — Status 200 nhưng body bị cắt

Chạy:

```powershell
java LabClient.java broken
```

Endpoint `/broken` tuyên bố `Content-Length: 65536` nhưng chỉ cố ý ghi **100 byte** rồi kết thúc luồng. Bạn có thể quan sát:

```text
GET http://127.0.0.1:8767/broken
status=200
content-length=65536
READ ERROR: IOException: ...
bytes-received=<số byte đã xử lý>
reached-eof=false
expected-length=65536
length-match=false
```

Thông điệp ngoại lệ và số byte kịp chuyển tới ứng dụng có thể khác theo JDK/hệ điều hành/buffering. Điều quan trọng là **client phải coi response này không hoàn chỉnh**. Một số môi trường có thể ném `IOException` ngay từ `CLIENT.send(...)` trước khi `stream(...)` kịp in status; trường hợp đó cũng là lỗi truyền tải, không phải một lượt tải thành công.

Với `ofInputStream`, việc nhận `HttpResponse<InputStream>` và `statusCode() == 200` chỉ có nghĩa đã nhận phản hồi ở mức header. Lỗi có thể phát sinh khi `read(...)`. Với `ofString` hoặc `ofFile`, handler xử lý body trong quá trình hoàn tất `send`, nên lỗi body có thể xuất hiện như `IOException` từ chính `send(...)`.

**Yêu cầu tự làm:** nếu đổi `/broken` thành một phần mềm client tải tệp, bạn phải làm gì để không xuất bản tệp lỗi? Giữ tệp trong đường dẫn tạm, không ghi dấu hoàn thành, ghi lại trạng thái không đủ byte, kiểm tra validator/offset nếu retry và chỉ thay tệp đích khi đã xác minh toàn vẹn.

### IOException và InterruptedException là hai loại gián đoạn khác nhau

Mẫu lab để `main throws Exception` cho ngắn gọn. Trong code ứng dụng thật, cần phân biệt:

```java
try {
    HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
    // Kiểm tra response.statusCode() và xử lý body.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt(); // Giữ lại cờ interrupt
    // Hủy hoặc dừng luồng công việc theo thiết kế.
} catch (IOException e) {
    // Timeout, mất kết nối, body không đầy đủ hoặc lỗi I/O khác.
    // Không coi đây là response thành công.
}
```

Đây là **mẫu xử lý ngoại lệ**, không phải đoạn mã cần chèn trực tiếp vào file đang viết: biến `client`, `request` tượng trưng cho `HttpClient` và `HttpRequest` đã được tạo. Thêm timeout và retry cần cân nhắc method, idempotency, giới hạn số lần, backoff và yêu cầu nghiệp vụ; không lặp vô hạn chỉ vì có `IOException`.

## 12. Bảng nhật ký thực hành

Điền các giá trị thực nhận vào một bản sao của bảng. Giá trị dưới đây là **kỳ vọng từ fixture**, không phải cam kết cố định của mọi HTTP server/JDK.

| Lệnh `java LabClient.java ...` | Status | Content-Length | Cách xử lý | Kết luận |
| --- | ---: | --- | --- | --- |
| `text` | `200` | Có | `ofString` | Có text; đọc body đầy đủ |
| `missing` | `404` | Có | `ofString` | Có body lỗi; status không thành công |
| `empty` | `204` | Thường vắng | `ofString` | Body rỗng đúng ngữ nghĩa |
| `redirect` | `302` | Thường vắng | `ofString` | Cần xét `Location`, đang tắt tự redirect |
| `stream` | `200` | `65536` | `ofInputStream`, đọc EOF, đóng | Đủ 65.536 byte |
| `early` | `200` | `65536` | Đọc 32 byte, đóng sớm | Body chưa hoàn tất |
| `discard` | `200` | `65536` | `discarding` | Đã tiêu thụ và bỏ body |
| `file` | `200` | `65536` | `ofFile` | Tệp 65.536 byte, cần xác minh |
| `chunked` | `200` | Vắng | `ofInputStream`, đọc EOF, đóng | 16 byte nội dung logic |
| `broken` | Header `200` có thể nhận được | `65536` khai báo | Stream lỗi giữa chừng | Không đủ body; không xuất bản kết quả |

Để quan sát raw HTTP, có thể dùng:

```powershell
curl.exe -v http://127.0.0.1:8767/large -o NUL
curl.exe -v http://127.0.0.1:8767/chunked -o NUL
```

Hai lệnh trên là ví dụ **PowerShell/Windows**; `NUL` bỏ dữ liệu ra thiết bị null. Trên Linux/macOS dùng `-o /dev/null`. `curl.exe -v` in thông tin kết nối, request và response headers; chi tiết framing/connection có thể khác Java client, vì mỗi chương trình tự quản lý kết nối.

## 13. Quy tắc quyết định khi viết HTTP client trong Java

### 13.1. Bắt đầu từ ngữ nghĩa của response

Không chọn handler chỉ dựa vào method. Cùng `GET` có thể trả `200` với ảnh lớn, `204` rỗng, `302` redirect hoặc `404` với JSON. Nếu body nhỏ có giới hạn, `ofString` hoặc `ofByteArray` dễ sử dụng. Khi tải nhiều dữ liệu, streaming hoặc ghi file tránh giữ toàn bộ body trong RAM.

### 13.2. Tránh những giả định phổ biến

| Giả định sai | Cách hiểu đúng |
| --- | --- |
| `send()` trả về là đã đọc hết body | Chỉ đúng theo contract của handler tương ứng; với `ofInputStream`, body còn cần được ứng dụng đọc hoặc đóng |
| `statusCode() == 200` tức tải thành công | Body có thể bị cắt hoặc checksum sai |
| `InputStream.available() == số byte còn lại` | `available()` chỉ ước lượng số byte có thể đọc ngay mà không chặn, không phải độ dài body |
| `read(buffer)` luôn lấp đầy buffer | Có thể trả ít byte hơn; lặp đến EOF |
| `Content-Length` luôn có | Có thể vắng khi truyền chunked, hoặc không áp dụng |
| `close()` là xác nhận tải đủ | Đóng giải phóng tài nguyên; có thể hủy phần body còn lại |
| `discarding()` không dùng băng thông | Handler vẫn tiêu thụ dữ liệu rồi bỏ |
| `404` của `HttpClient` ném exception tự động | `send` bình thường trả response với status `404` nếu body được xử lý thành công |
| Lần request sau chắc chắn tái sử dụng TCP | Pooling/reuse tùy client, server, body, connection state và version |
| HTTP/2 luôn dùng cùng cách framing như HTTP/1.1 | HTTP/2/3 có cơ chế framing khác, nhưng status/header/body vẫn có ngữ nghĩa HTTP tương ứng |

### 13.3. Kết nối với các chủ đề HTTP khác trong module

- **Redirect:** `HttpClient.Redirect.NEVER` giữ `302` để ứng dụng đọc `Location`. Khi bật `NORMAL` hoặc `ALWAYS`, kiểm tra URL cuối cùng, quyền, cách đổi method theo loại redirect và nguy cơ gửi dữ liệu nhạy cảm sai origin. Không lấy `Location` từ nguồn không tin cậy rồi gửi token tùy tiện.
- **Cache:** header `Cache-Control: no-store` của lab hướng dẫn cache không lưu response; `ETag`, `Last-Modified`, `If-None-Match` có thể dẫn đến `304 Not Modified` không có body. `304` không phải “tải lại một body rỗng” để ghi đè nội dung cache.
- **Content negotiation:** `Accept` và `Accept-Language` có thể thay đổi biểu diễn được chọn. So digest/length của hai request chỉ có nghĩa khi cùng biểu diễn và cách mã hóa. `Vary` giúp cache phân biệt các biến thể liên quan.
- **Content coding:** header `Content-Encoding` mô tả cách mã hóa của biểu diễn (ví dụ gzip). Khi xử lý byte hoặc kiểm tra `Content-Length`, phải xác định dữ liệu đang là dạng mã hóa hay đã giải mã; đừng giả định mọi `BodyHandler` tự giải nén mọi content coding.
- **Trạng thái và lỗi:** `401/403`, `404`, `429`, `5xx` là status HTTP có thể có body; DNS/TLS/timeout/đứt kết nối là lỗi ở đường truyền hoặc client. Phải ghi nhận đúng loại trước khi retry.
- **Phiên bản và kết nối:** lab ép `HTTP_1_1` để thấy `Content-Length` và chunked; HTTP/2 dùng streams trên connection và HTTP/3 dùng QUIC. Một lần xử lý body dở có thể ảnh hưởng việc tái sử dụng/cancel stream, nhưng application vẫn chịu trách nhiệm đóng và không dùng body chưa đủ.
- **Bảo mật:** đặt giới hạn kích thước khi đọc phản hồi không tin cậy, xác minh URL và scheme, không log token/cookie, quản lý redirect có kiểm soát, dùng HTTPS cho ứng dụng thực tế.

## 14. Bài tập mở rộng và đáp án tự kiểm tra

**Bài 1.** Một API trả `404`, `Content-Type: application/json` và body `{"error":"not_found"}`. `HttpClient.send` có tự ném `IOException` do status `404`?

**Đáp án:** Không. Khi HTTP response hợp lệ, `send` trả `HttpResponse` mang status `404` và body theo handler; ứng dụng kiểm tra `statusCode()` rồi xử lý lỗi nghiệp vụ.

**Bài 2.** Bạn nhận `HttpResponse<InputStream>` có `200` và `Content-Length: 1000000`. Chỉ gọi `body.readNBytes(200)` rồi `return`, không đóng. Vấn đề?

**Đáp án:** Body chưa được tiêu thụ; nếu không đóng sẽ giữ tài nguyên và có thể ảnh hưởng connection reuse. Dùng `try-with-resources` hoặc bảo đảm đóng trong `finally`.

**Bài 3.** Sau khi đổi buffer từ 8192 xuống 13, số lượt `read` tăng nhiều nhưng digest và tổng byte không đổi. Điều gì được chứng minh?

**Đáp án:** Cách xử lý streaming không dựa vào giả định một lần đọc tương ứng một HTTP chunk hoặc một số byte cố định; nội dung logic được tích lũy đúng qua các lần đọc.

**Bài 4.** `/chunked` không có `Content-Length` và chương trình in `length-match=false`. Có phải server đã gửi body thiếu?

**Đáp án:** Không. Không có giá trị độ dài nào để so; `reached-eof=true` và kiểm chứng nội dung mong đợi mới là dữ kiện liên quan.

**Bài 5.** `/broken` trả status `200` trước, rồi xảy ra `IOException` trong `body.read(...)`. Tệp đã tải thành công chưa?

**Đáp án:** Chưa. Header thành công không xác nhận toàn bộ body thành công. Tệp phải được xem là chưa hoàn chỉnh; ứng dụng có thể retry an toàn hoặc báo lỗi.

**Bài 6.** `BodyHandlers.discarding()` có nghĩa server không cần gửi body?

**Đáp án:** Không. Client tiếp nhận rồi loại bỏ body; do đó có thể tốn băng thông, nhưng thường giúp kết thúc response đúng vòng đời.

**Bài 7.** Vì sao `HttpResponse.body()` không nên tự động được bọc trong `try-with-resources` ở mọi nơi?

**Đáp án:** Kiểu body phụ thuộc handler: `String`, `byte[]`, `Path`, `Void` không phải stream cần đóng. Với `ofInputStream`, kiểu body là `InputStream` và nên được đóng khi dùng xong.

**Bài 8.** Nếu không có `Content-Length`, khi nào dừng vòng đọc `InputStream`?

**Đáp án:** Đọc đến khi `read(...)` trả `-1` (EOF), hoặc xử lý lỗi/hủy theo thiết kế; đồng thời xác minh kết quả theo độ dài/checksum của định dạng ứng dụng nếu có.

## 15. Tiêu chí hoàn thành và dọn môi trường

Tự xác nhận tất cả điều sau:

- Bạn chạy được server và quan sát ít nhất một yêu cầu `GET` trong log terminal.
- Bạn đọc được status, header và body text trong ba tình huống `200`/`404`/`302`, đồng thời xác định `204` không có body.
- Bạn đọc `/large` bằng vòng lặp đến EOF, thu đúng **65.536 byte** và so được SHA-256 với tệp tải bằng `ofFile`.
- Bạn chỉ đọc 32 byte rồi đóng sớm, giải thích được vì sao không thể coi body là hoàn tất.
- Bạn nhận biết `/chunked` không có `Content-Length` nhưng vẫn đọc được 16 byte nội dung logic.
- Bạn quan sát hoặc giải thích được `IOException` khi body `/broken` bị cắt và không coi status `200` là thành công toàn phần.

Để kết thúc lab, tại terminal chạy `LabServer` nhấn `Ctrl+C`. Nếu không cần giữ lại tệp kết quả, xóa `lab-copy.bin` trong thư mục lab. Không cần chỉnh sửa bất kỳ dịch vụ hoặc cấu hình máy bên ngoài lab.
