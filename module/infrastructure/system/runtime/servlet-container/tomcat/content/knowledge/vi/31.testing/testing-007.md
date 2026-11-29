# Kiểm thử upload lớn, client chậm và client ngắt kết nối trên Apache Tomcat

## 1. Mục tiêu và phạm vi

Một ứng dụng chạy trên **Apache Tomcat** có thể hoạt động tốt với request nhỏ nhưng gặp sự cố khi người dùng tải lên tệp hàng trăm MB, gửi dữ liệu qua đường truyền chậm hoặc đóng kết nối giữa chừng. Các tình huống này thường bộc lộ lỗi về giới hạn request, timeout, quản lý luồng xử lý, bộ nhớ, ổ đĩa tạm, ghi log và giải phóng tài nguyên. Kiểm thử cần xem xét cả hành vi mà client nhìn thấy và trạng thái của Tomcat sau sự cố.

Sau bài học, người học có thể:

- Phân biệt giới hạn kích thước tệp, tổng request multipart, thời gian chờ socket và thời gian xử lý ứng dụng.
- Thiết kế phép thử cho upload hợp lệ, upload vượt giới hạn, gửi chậm liên tục, tạm ngừng gửi dữ liệu và ngắt kết nối đột ngột.
- Dùng Servlet mẫu, `curl` và một client TCP nhỏ để tái hiện tình huống trong môi trường kiểm thử.
- Đối chiếu HTTP response, log, JMX, số thread bận và dung lượng lưu trữ tạm để xác định kết quả.
- Xác nhận hệ thống hồi phục và không giữ lại tệp dở dang hoặc tài nguyên sau khi client rời đi.

Phạm vi chính là **Tomcat làm servlet container cho ứng dụng web Java** (ví dụ Tomcat 10.1 sử dụng `jakarta.servlet`). Các phiên bản và cách triển khai khác nhau có thể thay đổi mã lỗi, thông điệp log và chính sách đóng kết nối; cần kiểm tra cấu hình thực tế trước khi chốt tiêu chí.

## 2. Điều gì xảy ra khi một request upload đi vào Tomcat?

```mermaid
flowchart LR
    C[Client gửi HTTP body] --> P[Proxy / Load Balancer nếu có]
    P --> T[Tomcat HTTP Connector]
    T --> R[Đọc request body / phân tích multipart]
    R --> S[Servlet xử lý]
    R --> TMP[(Vùng lưu tạm)]
    S --> OUT[(Nơi lưu tệp)]
    S --> RESP[HTTP response]
```

Một request có thể đi qua reverse proxy trước khi tới Tomcat. Proxy có thể đệm toàn bộ body rồi mới gửi tới backend. Khi đó, việc ngắt kết nối giữa trình duyệt và proxy **không nhất thiết** tạo ra một request bị ngắt tại Tomcat; proxy có thể đã nhận hết dữ liệu. Vì vậy, nên chạy hai nhóm: gửi **trực tiếp** tới Tomcat để kiểm thử container và gửi **qua proxy** để xác minh hành vi toàn hệ thống.

Với Servlet nhận `multipart/form-data`, lời gọi `request.getPart("file")` hoặc `request.getParts()` có thể kích hoạt phân tích multipart. Dữ liệu có thể được ghi vào vùng tạm theo cấu hình `@MultipartConfig` trước khi mã xử lý tệp của ứng dụng chạy. Với Servlet đọc `request.getInputStream()`, mã ứng dụng trực tiếp tiêu thụ luồng body. Hai kiểu này có điểm tiêu thụ tài nguyên khác nhau và cần được xác định rõ trong mỗi phép thử.

Phân biệt bốn hiện tượng thường bị nhầm:

| Hiện tượng | Điều cần kiểm thử | Tín hiệu thường thấy |
|---|---|---|
| **Upload lớn** | Kích thước tệp và tổng request có nằm trong giới hạn? Có làm đầy disk/heap? | Thành công, bị từ chối vì quá lớn, hoặc socket bị đóng khi body chưa gửi hết |
| **Client gửi chậm nhưng đều** | Tomcat có chịu được thời gian upload kéo dài và số kết nối đồng thời? | Thời gian xử lý dài; thread, kết nối hoặc tài nguyên tạm tăng |
| **Client ngừng gửi giữa body** | Cơ chế timeout khi không còn byte mới có tác dụng không? | Timeout, đóng socket, đôi khi có HTTP 408 tùy đường đi |
| **Client tự ngắt kết nối** | Request dở dang có được dọn và hệ thống còn phục vụ request khác? | EOF, connection reset, broken pipe, `ClientAbortException` hoặc không có response đầy đủ |

**Lưu ý về timeout:** client gửi một lượng byte nhỏ nhưng *đều đặn* có thể vượt qua các timeout dựa trên khoảng thời gian không có dữ liệu. `connectionUploadTimeout` không phải là giới hạn tổng số giây được phép cho một lượt upload.

## 3. Chọn giới hạn và chuẩn bị môi trường kiểm thử

Nên sử dụng một môi trường riêng có cùng cấu hình quan trọng với production: phiên bản Tomcat, Java, connector HTTP/1.1 hay HTTP/2, reverse proxy, bộ nhớ, vùng tạm và chính sách lưu file. Trước khi test, xác nhận quyền truy cập log, công cụ theo dõi JVM/OS và cách xóa dữ liệu thử nghiệm.

Ví dụ chọn ngân sách cho endpoint `POST /demo/upload`:

| Thành phần | Ngưỡng minh họa | Ý nghĩa |
|---|---:|---|
| Mỗi tệp multipart | 200 MiB | `@MultipartConfig(maxFileSize)` |
| Toàn bộ multipart request | 210 MiB | `@MultipartConfig(maxRequestSize)`, bao gồm phần phụ của multipart |
| Ngưỡng ghi tệp multipart ra disk | 1 MiB | `@MultipartConfig(fileSizeThreshold)` |
| Timeout đọc trong lúc upload bị đứng | 10 giây | Thí nghiệm với `disableUploadTimeout=false` và `connectionUploadTimeout=10000` |
| Giới hạn nuốt phần body còn lại sau khi hủy đọc | 2 MiB | Ví dụ `maxSwallowSize=2097152` |

**Các ngưỡng trên chỉ là cấu hình thử nghiệm**, không phải giá trị mặc định hay khuyến nghị cố định cho production. Khi xây dựng tiêu chí, cần thống nhất cả giới hạn tại proxy, Servlet, container, ứng dụng và nơi lưu trữ.

### 3.1. Cấu hình Connector cần hiểu

Ví dụ sau minh họa một Connector HTTP/1.1 trong `conf/server.xml`. Chỉ dùng cho môi trường test phù hợp và xác nhận thuộc tính được hỗ trợ trên phiên bản Tomcat đang chạy:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="10000"
    maxSwallowSize="2097152" />
```

- `connectionTimeout` là timeout của connector khi chờ dữ liệu ở các pha kết nối/request theo giao thức, **không nên suy diễn** thành tổng thời gian được phép để tải lên một tệp.
- Khi `disableUploadTimeout="false"`, `connectionUploadTimeout` có thể được dùng trong giai đoạn nhận request body. Nó kiểm soát **thời gian chờ hoạt động đọc**, khác với giới hạn tổng thời lượng.
- `maxSwallowSize` chi phối lượng request body mà Tomcat cố đọc rồi bỏ qua sau khi quá trình xử lý đã từ chối/hủy đọc. Nếu body còn quá nhiều, Tomcat có thể đóng socket trước khi client nhận đầy đủ HTTP response. Đặt `-1` cho phép nuốt không giới hạn nên có hệ quả về tài nguyên và cần cân nhắc kỹ.
- `maxPostSize` chủ yếu giới hạn dữ liệu POST mà Tomcat phân tích thành **request parameters** trong các tình huống được hỗ trợ. Đây **không** phải giới hạn phổ quát cho mọi upload, mọi `Content-Type` hay luồng `ServletInputStream`.
- `maxThreads`, `maxConnections` và cơ chế executor quyết định năng lực chịu tải; số connection đang mở không đồng nghĩa với số thread đang bận. Với Servlet đồng bộ, một lần đọc body bị chặn có thể giữ thread xử lý.

Nếu có proxy, cũng kiểm tra giới hạn body và các timeout tương ứng (ví dụ `client_max_body_size`, timeout đọc body hoặc chế độ request buffering của Nginx). Một lỗi `413` có thể xuất phát từ proxy trước khi request tới Tomcat.

### 3.2. Dữ liệu đầu vào và quan sát

Chuẩn bị các tệp 1 MiB, 199 MiB và 205 MiB. Có thể tạo tệp có kích thước logic bằng Python 3 trên máy kiểm thử:

```python
from pathlib import Path

for size_mib in (1, 199, 205):
    target = Path(f"upload-{size_mib}MiB.bin")
    with target.open("wb") as f:
        f.truncate(size_mib * 1024 * 1024)
    print(target, target.stat().st_size)
```

`truncate` có thể tạo tệp thưa (sparse file); khi `curl` đọc tệp, lượng byte logic của nó vẫn được gửi. Để kiểm tra nội dung thực và checksum sau khi lưu, nên dùng thêm một tệp có dữ liệu không đồng nhất và so sánh SHA-256.

Ghi lại **đường đi của request** (trực tiếp hay qua proxy), phiên bản HTTP, giới hạn đã áp dụng, dung lượng trống của thư mục tạm, số thread/kết nối trước test và thời điểm bắt đầu. Không sử dụng tệp nhạy cảm làm dữ liệu thử.

## 4. Servlet mẫu để tái hiện và đo lường upload

Ví dụ sử dụng Jakarta Servlet API tương thích Tomcat 10.1+. Đóng gói vào một ứng dụng WAR có context path `/demo` và đặt tên phần multipart là `file`. Servlet lưu file vào vùng tạm của webapp, đếm số byte thực đọc rồi xóa bản thử nghiệm. Đây là endpoint kiểm thử, không phải thiết kế lưu file production.

```java
package example;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

@WebServlet("/upload")
@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 200L * 1024 * 1024,
    maxRequestSize = 210L * 1024 * 1024
)
public class UploadProbeServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {
        long start = System.nanoTime();
        Part part = null;
        Path temporary = null;

        try {
            part = request.getPart("file");
            if (part == null) {
                response.sendError(400, "Missing multipart field: file");
                return;
            }

            ServletContext context = getServletContext();
            File tempDirectory =
                (File) context.getAttribute(ServletContext.TEMPDIR);
            temporary = Files.createTempFile(
                tempDirectory.toPath(), "upload-probe-", ".bin");

            long bytes = 0;
            try (InputStream in = part.getInputStream();
                 OutputStream out = Files.newOutputStream(temporary)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = in.read(buffer)) != -1) {
                    out.write(buffer, 0, count);
                    bytes += count;
                }
            }

            response.setStatus(HttpServletResponse.SC_CREATED);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println("received=" + bytes);
        } catch (IllegalStateException limitProblem) {
            // Minh họa cách phản hồi lỗi giới hạn trong endpoint thử nghiệm.
            getServletContext().log("Multipart limit/state failure", limitProblem);
            if (!response.isCommitted()) {
                response.sendError(413, "Upload rejected");
            }
        } catch (IOException ioProblem) {
            // Có thể do client đóng socket, đĩa lỗi hoặc nguyên nhân I/O khác.
            getServletContext().log("Upload I/O failure", ioProblem);
            throw ioProblem;
        } finally {
            if (part != null) {
                try {
                    part.delete();
                } catch (IOException cleanupError) {
                    getServletContext().log("Failed to delete multipart temp", cleanupError);
                }
            }
            if (temporary != null) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupError) {
                    getServletContext().log("Failed to delete probe file", cleanupError);
                }
            }
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
            getServletContext().log("Upload probe durationMs=" + elapsedMs);
        }
    }
}
```

Lời gọi `getPart` có thể đọc gần như toàn bộ request trước khi vòng lặp sao chép bắt đầu. Vì thế, thời gian `durationMs` bao gồm cả giai đoạn phân tích multipart. Trong thực tế, có trường hợp Tomcat từ chối request ngay tại connector/parser và Servlet không được gọi. Không được chỉ dựa vào log trong Servlet để kết luận request đã đến Tomcat hay chưa.

Đoạn `catch (IllegalStateException)` là cách phản hồi đơn giản cho demo; lỗi này còn có thể do trạng thái không hợp lệ khác. Hệ thống thật cần phân loại rõ nguồn lỗi và thống nhất mapping lỗi qua tầng xử lý exception. Nếu client đã ngắt, `sendError` cũng có thể thất bại hoặc không đến được client.

## 5. Thiết kế ma trận kiểm thử

| Mã | Kịch bản | Kết quả cần xác minh |
|---|---|---|
| U01 | Tệp 1 MiB, đường truyền bình thường | `201`, số byte nhận đúng, tài nguyên được dọn |
| U02 | Tệp 199 MiB dưới giới hạn | Hoàn tất không tràn heap/disk; `201` và byte count đúng |
| U03 | Tệp 205 MiB vượt `maxFileSize` | Bị từ chối; có thể nhận `413` hoặc connection close/reset tùy tầng xử lý |
| U04 | Client gửi chậm nhưng liên tục | Không bị đánh đồng với kết nối đứng; đo tổng thời gian, thread và disk tạm |
| U05 | Client gửi một phần rồi đứng quá timeout đọc | Socket được xử lý theo timeout; không giữ request dở mãi |
| U06 | Client tự đóng kết nối khi đang POST | Không có bản upload hoàn chỉnh giả; file tạm và tài nguyên được dọn |
| U07 | Client đọc response rất chậm hoặc ngắt khi download | Ghi nhận lỗi ghi response; thread và output stream hồi phục |
| U08 | Một nhóm client chậm/abort song song rồi gửi request bình thường | Sức khỏe hệ thống phục hồi; request bình thường vẫn đáp ứng |

Mã HTTP chính xác không phải lúc nào cũng dự đoán được. Ví dụ, `curl` có thể hiển thị `HTTP=000` khi socket đóng trước lúc nhận status line. HTTP `499` là quy ước của một số reverse proxy (chẳng hạn Nginx), **không phải mã HTTP do Tomcat bắt buộc trả về**. Hãy đánh giá kết quả bằng nhiều tín hiệu thay vì ép mọi client abort phải có cùng một mã.

## 6. Thực hiện upload bình thường và upload vượt ngưỡng

Đổi URL dưới đây cho khớp host, port và context path thực tế. Nên thử trực tiếp vào connector trước:

```bash
curl --http1.1 -v \
  -F "file=@upload-1MiB.bin" \
  -o response-small.txt \
  -w "\nHTTP=%{http_code} uploaded=%{size_upload} time=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload

curl --http1.1 -v \
  -F "file=@upload-199MiB.bin" \
  -o response-large.txt \
  -w "\nHTTP=%{http_code} uploaded=%{size_upload} time=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload

curl --http1.1 -v \
  -F "file=@upload-205MiB.bin" \
  -o response-rejected.txt \
  -w "\nHTTP=%{http_code} uploaded=%{size_upload} time=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload
```

Với U01 và U02, kiểm tra status `201` và nội dung `received=...`. `size_upload` của `curl` thường lớn hơn kích thước tệp vì còn boundary và header multipart. Không so sánh giá trị `size_upload` trực tiếp với `maxFileSize`; trường này đếm payload HTTP đã gửi, còn `maxFileSize` áp cho từng `Part`.

Với U03, ghi lại đồng thời response, stderr của `curl`, log Servlet/Tomcat và truy cập mạng. Khi Tomcat ngừng đọc do giới hạn kích thước, `maxSwallowSize` có thể khiến kết nối bị đóng trước khi `curl` nhận mã `413`. Xem đây là kết quả có thể giải thích được, nhưng ứng dụng nên hướng tới phản hồi lỗi rõ ràng trong đường đi triển khai của mình. Nếu proxy có giới hạn thấp hơn 205 MiB, request có thể bị chặn trước khi vào Tomcat.

Sau mỗi lượt, kiểm tra thư mục tạm không tăng liên tục và các request nhỏ tiếp theo vẫn thành công. Thất bại cần được ghi nhận nếu file thử nghiệm tồn tại lâu dài hoặc không còn dung lượng cho lượt tiếp theo.

## 7. Kiểm thử client gửi dữ liệu chậm

### 7.1. Gửi đều với băng thông giới hạn

Lệnh sau giới hạn tốc độ upload khoảng 64 KiB/giây. Tệp 1 MiB có thời gian truyền lý thuyết khoảng 16 giây, chưa tính overhead:

```bash
curl --http1.1 -v \
  --limit-rate 64k \
  -F "file=@upload-1MiB.bin" \
  -w "\nHTTP=%{http_code} total=%{time_total}s\n" \
  http://127.0.0.1:8080/demo/upload
```

Quan sát `currentThreadsBusy`, số kết nối, request đang chạy và tổng thời gian. Với Servlet đồng bộ, nếu nhiều request cùng chờ đọc body, thread có thể bị chiếm trong thời gian đáng kể. Một request chạy quá 10 giây **không đủ** để kết luận `connectionUploadTimeout=10000` không hoạt động: timeout đọc thường được làm mới khi có dữ liệu tiếp tục đến.

### 7.2. Client gửi một phần body rồi dừng hẳn

Để xác minh timeout do **không có byte mới**, dùng một client TCP kiểm soát thời điểm gửi. Mẫu Python 3 tạo request multipart hợp lệ, gửi đoạn đầu, chờ 15 giây rồi thử gửi phần còn lại:

```python
import socket
import time

host, port = "127.0.0.1", 8080
path = "/demo/upload"
boundary = "TestBoundary123"
body = (
    b"--TestBoundary123\r\n"
    b'Content-Disposition: form-data; name="file"; filename="slow.bin"\r\n'
    b"Content-Type: application/octet-stream\r\n\r\n"
    + b"x" * 4096
    + b"\r\n--TestBoundary123--\r\n"
)
headers = (
    f"POST {path} HTTP/1.1\r\n"
    f"Host: {host}:{port}\r\n"
    f"Content-Type: multipart/form-data; boundary={boundary}\r\n"
    f"Content-Length: {len(body)}\r\n"
    "Connection: close\r\n\r\n"
).encode("ascii")

with socket.create_connection((host, port), timeout=5) as sock:
    sock.settimeout(20)
    sock.sendall(headers + body[:256])
    time.sleep(15)  # Lớn hơn timeout đọc 10 giây của ví dụ.
    try:
        sock.sendall(body[256:])
        print(sock.recv(4096))
    except (BrokenPipeError, ConnectionResetError, socket.timeout) as exc:
        print("Socket closed or timed out:", type(exc).__name__)
```

Nếu Connector thật đang áp dụng timeout đọc 10 giây ở pha này, kết nối có thể bị đóng trong lúc client đứng. Phản hồi có thể là HTTP lỗi, EOF hoặc reset tùy triển khai. Đo bằng timestamp ở client và log server. Không khẳng định mọi trường hợp luôn trả `408`; một số trường hợp không có response HTTP hoàn chỉnh.

Lặp lại với thời gian đứng **ngắn hơn** ngưỡng cấu hình, sau đó với ngưỡng dài hơn. Điều này giúp phân biệt timeout hoạt động với lỗi mạng ngẫu nhiên. Đối chiếu cách proxy buffer body nếu thử lại qua proxy.

## 8. Kiểm thử client ngắt kết nối đột ngột

### 8.1. Ngắt giữa chừng khi POST

Khởi động upload lớn với tốc độ giới hạn, chờ vài giây để request đang gửi, sau đó nhấn **Ctrl+C**:

```bash
curl --http1.1 -v \
  --limit-rate 256k \
  -F "file=@upload-199MiB.bin" \
  http://127.0.0.1:8080/demo/upload
```

Ghi lại thời điểm ngắt, số byte `curl` đã gửi và kết quả ở phía server. Client chủ động dừng thường **không nhận được response cuối**; vì thế không đặt tiêu chí rằng phải nhìn thấy `4xx` tại client. Ở phía Tomcat có thể xuất hiện `EOFException`, `ClientAbortException`, `Broken pipe` hoặc `Connection reset by peer`; thông điệp chính xác tùy thời điểm, giao thức và hệ điều hành. Cũng có trường hợp Tomcat không log một exception rõ ràng.

Kiểm tra tệp tạm do multipart parser tạo, bản sao ứng dụng đang viết, file descriptor, request đang xử lý và tốc độ phục hồi. Nếu ứng dụng lưu dữ liệu vào hệ thống khác, cần xác nhận cơ chế đánh dấu hoàn tất, hủy transaction hoặc dọn upload chưa hoàn chỉnh.

**Không dùng số byte client báo đã gửi để khẳng định server đã ghi đủ số byte đó.** Dữ liệu có thể đang nằm trong buffer TCP, proxy hoặc bộ đệm parser. Cần đo từ phía server và đối chiếu checksum khi upload thành công.

### 8.2. Client nhận dữ liệu chậm hoặc ngắt khi đang download

Chiều ngược lại cũng đáng kiểm thử nếu ứng dụng có endpoint tải file:

```bash
curl --http1.1 -v \
  --limit-rate 32k \
  -o download-test.bin \
  http://127.0.0.1:8080/demo/large-download
```

Trong lúc response đang truyền, nhấn **Ctrl+C** và kiểm tra Servlet có đóng `OutputStream`, handle file và giải phóng thread không. Một lỗi khi **ghi response** khác với lỗi khi **đọc upload**, dù cả hai đều có thể hiện ra là connection reset. Nếu server đã commit status `200` rồi mới bị ngắt, access log có thể vẫn hiển thị `200`; không đồng nghĩa client đã nhận tệp nguyên vẹn.

### 8.3. Một số tình huống biên nên thử thêm

- Ngắt ngay sau khi gửi header nhưng trước body, ngắt giữa body và ngắt sau byte cuối nhưng trước response.
- Body có `Content-Length`, body dạng chunked (nếu được hỗ trợ) và multipart có nhiều `Part`.
- Request có `Expect: 100-continue` để quan sát việc client có gửi body sau phản hồi sơ bộ hay không.
- HTTP/1.1 keep-alive và HTTP/2, nếu hệ thống thực sự sử dụng; kiểm tra đóng stream so với đóng cả kết nối.
- Client timeout rồi tự retry: xác minh việc ghi file không bị nhân đôi. Ứng dụng cần cơ chế idempotency hoặc định danh upload khi nghiệp vụ yêu cầu.

## 9. Quan sát và xác định nguyên nhân

Không kết luận chỉ từ một log line. Với từng kịch bản, thu thập:

| Nguồn | Dữ liệu cần ghi | Câu hỏi cần trả lời |
|---|---|---|
| Client | Status, lỗi socket, byte đã gửi/nhận, thời gian, thời điểm ngắt | Client thấy phản hồi hay bị đóng kết nối? |
| Reverse proxy | Request ID, upstream status, bytes, timeout, buffering | Request có thật sự tới Tomcat? |
| Tomcat access log | Thời gian, method/path, status, số byte response, thời lượng | Request được Tomcat xử lý đến giai đoạn nào? |
| Log ứng dụng/Tomcat | Bắt đầu/hoàn tất, exception chain, byte thực đọc, lỗi cleanup | Lỗi xảy ra khi parse, đọc, lưu hay ghi response? |
| JMX/metrics | `currentThreadsBusy`, số connection, request count, error count, thời gian xử lý | Tài nguyên có bị giữ sau khi request kết thúc? |
| JVM và hệ điều hành | Heap, GC, CPU, số file descriptor/handle, disk và inode trống | Có rò rỉ bộ nhớ, file tạm hoặc cạn disk không? |

Có thể bật `AccessLogValve` với các trường đủ để đối chiếu; ví dụ pattern dùng `%D` để ghi thời lượng request tính theo mili giây:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%h %t &quot;%r&quot; %s %b %D" />
```

Nếu đã có access log trong cấu hình, cập nhật nó một cách có kiểm soát thay vì khai báo trùng Valve. Để điều tra chính xác hơn, thêm request ID xuyên suốt proxy và ứng dụng, timestamp có độ phân giải phù hợp, số byte thực được server xử lý và lý do kết thúc. Hạn chế ghi tên file nhạy cảm, body hay thông tin xác thực vào log.

Trong JMX, các MBean thuộc nhóm `ThreadPool` và `GlobalRequestProcessor` của Connector thường cung cấp chỉ số hữu ích (ví dụ `currentThreadsBusy`, `requestCount`, `errorCount`, `bytesReceived`). Tên cụ thể còn phụ thuộc giao thức và cấu hình; xác nhận từ instance đang chạy. Việc socket được đóng không chứng minh mọi tệp tạm đã xóa: phải đo thư mục tạm và nơi ứng dụng tự ghi riêng biệt.

## 10. Kiểm thử đồng thời và khả năng phục hồi

Sau khi kiểm thử từng request, thực hiện một bài tải **có giới hạn** trong môi trường cô lập:

1. Đo baseline bằng 10–20 request nhỏ bình thường; lưu latency p50/p95, error rate, số thread bận và dung lượng disk trống.
2. Chạy một nhóm nhỏ client chậm, ví dụ 5 kết nối, rồi tăng từng mức 10 và 20 nếu tài nguyên cho phép. Giữ một nhóm request nhỏ làm đối chứng.
3. Chủ động ngắt một phần client đang upload và ghi thời điểm ngắt. Theo dõi số request còn chạy, `currentThreadsBusy` và tệp tạm trong vài chu kỳ quan sát.
4. Dừng tải, chạy lại nhóm request nhỏ; so sánh latency, lỗi và dung lượng trống với baseline.
5. Lặp lại qua reverse proxy; phân biệt kết quả do proxy giới hạn, timeout hoặc buffering.

Không nên khởi động hàng trăm upload 199 MiB cùng lúc nếu chưa tính ngân sách disk, băng thông và số kết nối. Một phép thử đúng phải tạo áp lực được đo lường, có điều kiện dừng, ghi lại cấu hình và có thể tái lập.

Một mẫu bảng ghi kết quả:

| Run ID | Đường đi / giao thức | Kịch bản | Client outcome | Tomcat outcome | Temp sau test | Threads hồi phục | Đánh giá |
|---|---|---|---|---|---|---|---|
| RUN-01 | Direct / HTTP/1.1 | U01 - 1 MiB | `201` | Nhận đủ byte | Sạch | Có | PASS nếu các điều kiện đều đạt |
| RUN-02 | Direct / HTTP/1.1 | U03 - 205 MiB | `413` hoặc reset có lý do | Từ chối vượt ngưỡng | Sạch | Có | Kiểm tra policy + log |
| RUN-03 | Proxy / HTTP/1.1 | U06 - abort | Client chủ động dừng | Xác định proxy đã forward bao nhiêu | Sạch | Có | So với kỳ vọng của đường đi |

Đây là bảng **mẫu kỳ vọng**, không phải kết quả đã chạy. Không điền PASS trước khi có bằng chứng đo thực tế.

## 11. Những lỗi triển khai thường được phát hiện

**Đặt sai giới hạn kích thước.** Chỉ tăng `maxPostSize` rồi tưởng mọi upload 2 GiB đều bị kiểm soát. Với multipart, cần áp đúng `maxFileSize`, `maxRequestSize`, chính sách của ứng dụng và giới hạn proxy. Với upload streaming, ứng dụng phải tự đếm số byte và từ chối khi vượt ngân sách.

**Giữ toàn bộ body trong heap.** Đọc file bằng `readAllBytes()` hoặc gom vào `ByteArrayOutputStream` làm bộ nhớ tăng theo số lượt upload đồng thời. Nên streaming theo buffer cố định và có giới hạn kích thước/disk phù hợp.

**Không làm sạch file dở dang.** Client hủy, parser lỗi hoặc lưu file thất bại nhưng ứng dụng không có `finally`/cơ chế cleanup. Test phải kiểm tra cả đường dẫn tạm của Tomcat và thư mục lưu của ứng dụng. Hệ thống production còn cần dọn các file tồn tại sau JVM crash.

**Hiểu sai timeout.** Một client gửi đều 1 byte mỗi vài giây không nhất thiết vi phạm idle timeout. Nên đánh giá cả quota tốc độ, số kết nối đồng thời, thời gian nghiệp vụ tổng thể và bảo vệ ở proxy/network phù hợp.

**Nhầm lỗi phía client với lỗi máy chủ.** `Connection reset` không tự động chứng minh Tomcat bị crash; `200` ở access log cũng không chứng minh phía client đã nhận trọn response. Phải ghép client trace, proxy trace, application log và số byte thực.

**Retry tạo dữ liệu trùng lặp.** Client không nhận ACK cuối nên tự gửi lại dù server đã hoàn tất. Với upload gắn với nghiệp vụ, dùng upload ID, trạng thái hoàn tất rõ ràng và xử lý idempotent theo thiết kế.

## 12. Tiêu chí hoàn thành kiểm thử

Một lượt kiểm thử đạt yêu cầu khi có đủ bằng chứng cho những điểm sau:

- Upload hợp lệ được xử lý đầy đủ, đếm byte chính xác và có thể đối chiếu checksum khi nghiệp vụ lưu file thực.
- Upload vượt giới hạn bị từ chối đúng tầng; response hoặc cơ chế đóng kết nối được ghi nhận và giải thích, không có file hoàn tất giả.
- Client gửi chậm liên tục và client ngừng gửi được phân biệt bằng thử nghiệm cùng cấu hình timeout và quan sát thực tế.
- Khi client abort, ứng dụng không giữ lại dữ liệu dở dang ngoài chính sách đã định; file tạm, handle, thread và connection có xu hướng trở về baseline sau khi xử lý kết thúc.
- Trong bài tải đồng thời, request bình thường vẫn hoạt động trong ngưỡng SLO đã thống nhất; quá tải nếu có tạo ra phản hồi và log có thể chẩn đoán.
- Kết quả có timestamp, phiên bản Tomcat/Java, topology, cấu hình giới hạn, số lượng client, lệnh tái hiện và bằng chứng log/metric để người khác chạy lại.

Sau khi hoàn tất, xóa các fixture lớn, file response và dữ liệu thử trong môi trường test; lưu báo cáo riêng với những thay đổi cấu hình cần xem xét. **Giới hạn, timeout, log và cleanup phải được kiểm thử như một chuỗi xuyên suốt từ client qua Tomcat đến storage**, vì lỗi upload thường nằm ở tương tác giữa các tầng này.
