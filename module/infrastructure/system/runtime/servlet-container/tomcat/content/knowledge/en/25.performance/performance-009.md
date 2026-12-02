# Kích thước buffer, body lớn và áp lực bộ nhớ

Một ứng dụng web Java chạy trên **Apache Tomcat** có thể xử lý hàng nghìn request nhỏ mỗi giây nhưng đột ngột thiếu bộ nhớ khi vài trăm người cùng upload ảnh, tệp CSV, bản sao lưu hoặc gửi JSON rất lớn. Nguyên nhân không nhất thiết là heap quá nhỏ: body có thể đang nằm trong buffer của reverse proxy, trong buffer mạng của Tomcat, trong parser multipart, trong một `byte[]` do ứng dụng tự tạo, trên đĩa tạm hoặc trong **direct/native memory** ngoài Java heap. Đến lượt response, việc tạo một JSON khổng lồ trong RAM hoặc buffer toàn bộ file trước khi gửi cũng gây áp lực tương tự.

Chủ đề này giải thích **buffer ở từng tầng**, giới hạn body và tham số của Tomcat, cách Servlet nhận/gửi dữ liệu lớn, sự khác nhau giữa **giới hạn kích thước** và **giới hạn concurrency**, cũng như những chỉ số cần đo để tránh hết heap, đầy đĩa tạm, tắc worker và các tình huống từ chối dịch vụ (DoS). Mục tiêu là thiết kế đường dữ liệu có **giới hạn rõ, streaming khi phù hợp và backpressure**, chứ không đơn thuần tăng `-Xmx` cho đến khi sự cố tạm biến mất.

Các thuộc tính Connector, multipart, NIO và hành vi proxy thay đổi theo phiên bản Tomcat, Servlet/Jakarta API, implementation và cấu hình. Mọi ví dụ phải được đối chiếu với **nhánh Tomcat, JDK, Connector và reverse proxy thực tế** trước khi dùng cho production.

## 1. Body request đi qua những đâu?

Giả sử browser gửi `POST https://upload.example.test/files` với một tệp 40 MiB, Nginx kết thúc TLS và chuyển tiếp tới Tomcat trên cổng nội bộ.

~~~mermaid
flowchart LR
    C[Browser<br/>Upload 40 MiB] -->|TLS/HTTP| N[Nginx<br/>buffer RAM hoặc temp disk]
    N -->|HTTP nội bộ| T[Tomcat Connector<br/>socket/protocol buffers]
    T --> S[Servlet request<br/>InputStream hoặc multipart parser]
    S --> A[Ứng dụng<br/>buffer/streaming/validation]
    A --> F[(Temp file / object storage)]
    A --> DB[(Database metadata)]
~~~

Có nhiều khả năng khác nhau:

1. **Proxy buffering:** Nginx nhận toàn bộ body rồi ghi ra temporary file, sau đó mới chuyển tới Tomcat. Tomcat có thể chưa nhận body khi proxy đang đọc từ client.
2. **Proxy streaming:** Nginx chuyển body tới Tomcat dần trong lúc client upload. Backend phải chịu những kết nối chậm, timeout và concurrency tương ứng.
3. **Tomcat parsing:** khi ứng dụng gọi `getParameter()`, `getParts()` hoặc API multipart, container có thể parse dữ liệu và giữ một phần trong bộ nhớ/đĩa tạm.
4. **Application buffering:** code gọi `readAllBytes()`, `ByteArrayOutputStream`, `StringBuilder`, `getBytes()` hoặc một thư viện JSON/CSV tải toàn bộ body vào RAM.
5. **Storage:** dữ liệu đã ghi ra tệp chưa chắc đã hết áp lực: đĩa tạm, inode, I/O, antivirus scan, checksum và upload lên object storage đều có thể trở thành nút thắt.

**Không tồn tại một “buffer của Tomcat” duy nhất** mà tăng/giảm một tham số có thể kiểm soát toàn bộ pipeline. Khi điều tra, phải xác định tầng nào đang sở hữu body tại thời điểm đó.

## 2. Phân biệt các loại bộ nhớ và chỗ chứa dữ liệu

| Vị trí | Ví dụ | Tài nguyên bị dùng | Tín hiệu cần xem |
|---|---|---|---|
| Proxy input buffers | Nginx `client_body_buffer_size` và vùng đĩa tạm | RAM/đĩa của proxy, không nhất thiết là JVM | Proxy memory, temp files, client upload duration |
| OS socket/kernel buffers | TCP receive/send queues | Kernel memory | Network queue, TCP resets, socket pressure |
| Tomcat Connector/NIO | HTTP parsing buffers, TLS/network I/O buffers | Heap và/hoặc native/direct tùy implementation | Connector connections, JVM/native memory, GC |
| Servlet request | Input stream, parameter/multipart processing | Heap, temp disk, object metadata | Heap, GC, multipart temp dir |
| Application code | `byte[]`, chuỗi, JSON tree, in-memory cache | Java heap | Allocation rate, live heap, OOM, thread dump |
| Response buffers | `HttpServletResponse` buffer, framework serializers | Heap và proxy buffers | Latency, memory, flush/commit timing |
| Upload staging | Container multipart temp location, app temp file | Filesystem, quotas, inode/I/O | `df`/disk usage, cleanup failures |
| Client/library buffers | JDBC, outbound HTTP, compression, TLS | Heap/direct/native | Dependency pool, direct memory, CPU |

**Heap used thấp không bảo đảm process còn memory headroom.** Một JVM còn tiêu thụ metaspace, thread stacks, code cache, direct buffers và các phần native khác. Trong container có memory limit, tổng resident memory có thể chạm giới hạn và bị OOM-kill dù heap còn dưới `-Xmx`.

Ngược lại, **heap cao không chứng minh tất cả body đang được giữ trong heap**: multipart handler có thể ghi file tạm xuống đĩa, còn bộ nhớ đĩa cache của OS có vòng đời khác Java heap. Phải xem các nguồn đo cùng lúc.

### 2.1. Ba cách “giữ body” khác nhau

- **Buffered in memory:** nội dung được giữ trong một hoặc nhiều vùng heap/direct; nhanh khi nhỏ, nguy hiểm khi đồng thời nhiều request lớn.
- **Spooling to disk:** nội dung được ghi dần vào file tạm; giảm peak heap nhưng tăng nhu cầu đĩa/I/O và yêu cầu cleanup/quota.
- **Streaming:** đọc một chunk rồi ghi/chuyển tiếp chunk; giảm memory giữ lâu, nhưng tăng thời gian chiếm kết nối và cần backpressure, timeout và kiểm soát lỗi giữa chừng.

Streaming **không đồng nghĩa zero-copy hoặc không tốn RAM**; vẫn có buffer, metadata và những tầng có thể chưa stream thực sự. Một thư viện phía sau có thể đọc toàn bộ dữ liệu vào bộ nhớ dù Servlet chỉ cấp `InputStream`.

## 3. Các tham số giới hạn thường bị nhầm lẫn

Những giới hạn sau không có cùng ý nghĩa, không được dùng thay thế tùy tiện.

| Tham số / cơ chế | Phạm vi tác động | Không nên hiểu là |
|---|---|---|
| Tomcat Connector `maxPostSize` | Số byte của POST mà **container parameter/form parsing** sẵn sàng xử lý theo quy tắc phiên bản | Giới hạn tổng quát cho mọi raw JSON, binary hoặc streaming upload |
| Connector `maxSwallowSize` | Giới hạn lượng request body Tomcat cố đọc/bỏ sau khi upload bị abort, liên quan xử lý kết nối và response | Giới hạn file upload được chấp nhận |
| Connector `maxSavePostSize` | Dữ liệu POST có thể được lưu trong một số luồng authentication/replay tương ứng | Kích thước tối đa của mọi POST request |
| `maxParameterCount` và các giới hạn form/part theo phiên bản | Số lượng parameters/parts/header trong quá trình parse | Hạn chế byte-level thay cho max body size |
| `maxHttpRequestHeaderSize` / header limit tương ứng | Kích thước phần **HTTP request headers** | Giới hạn body upload |
| Servlet `@MultipartConfig(maxFileSize)` | Kích thước **mỗi file part** trong multipart | Tổng kích thước multipart request |
| Servlet `@MultipartConfig(maxRequestSize)` | Kích thước **toàn multipart request** | Giới hạn đối với request JSON/raw stream không được parse multipart |
| Servlet `fileSizeThreshold` | Ngưỡng nội dung multipart có thể được giữ trong memory trước khi spool theo implementation | Giới hạn tối đa file được phép upload |
| Proxy `client_max_body_size` | Body mà Nginx công khai chấp nhận theo route/context của nó | Giá trị tự động áp dụng cho Tomcat khi có đường bypass |
| Application streaming counter | Số byte ứng dụng tự đếm khi đọc raw stream | Giới hạn toàn diện nếu còn đường khác không đi qua handler đó |

**Quy tắc quan trọng:** một tham số chỉ có tác dụng trong **đường xử lý thực sự sử dụng nó**. Nếu Servlet đọc `request.getInputStream()` để xử lý raw binary mà không gọi parameter parsing, không thể coi `maxPostSize` là tường chắn kích thước của raw body. Nếu reverse proxy có giới hạn 20 MiB nhưng cổng 8080 của Tomcat bị Internet truy cập trực tiếp, giới hạn của proxy có thể bị bypass.

### 3.1. `maxPostSize` không phải global body-size firewall

Ví dụ Connector:

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxPostSize="2097152"
           maxParameterCount="1000" />
~~~

Trong ví dụ này, `maxPostSize` là 2 MiB cho phạm vi **FORM URL parameter parsing** mà Connector xử lý; tác động đối với các dạng request/parse khác phụ thuộc nhánh Tomcat và cách container triển khai. Nó không phải lệnh “mọi POST trên 2 MiB đều nhận 413”.

Ví dụ những đường xử lý cần đánh giá riêng:

- `application/x-www-form-urlencoded` được ứng dụng đọc bằng `getParameter()`.
- `multipart/form-data` do container parse khi gọi `getParts()`/`getPart()`, với `MultipartConfig` và các giới hạn part.
- `application/json` đọc qua `getReader()` hoặc framework JSON parser.
- `application/octet-stream` được đọc qua `getInputStream()`.
- Upload HTTP chunked không có `Content-Length`.

Để hạn chế body lớn thật sự, cần nhiều lớp: **giới hạn ở edge**, **giới hạn tại API/parser hoặc Servlet**, **rate/concurrency limits**, timeout và bảo vệ storage. Không tắt hoặc đặt `-1` để bỏ giới hạn chỉ nhằm sửa upload lớn hơn mà chưa đánh giá rủi ro.

### 3.2. `maxSwallowSize` và kết nối bị từ chối giữa chừng

Khi server xác định upload không hợp lệ trước khi đọc hết body, vẫn có thể còn nhiều byte đang tới trên socket. Tomcat có cơ chế “swallow” một phần dữ liệu chưa đọc để xử lý sạch giao thức/kết nối. `maxSwallowSize` giới hạn lượng dữ liệu có thể được nuốt bỏ trong tình huống tương ứng; cách thức chính xác phụ thuộc Connector.

Nếu giới hạn swallow quá nhỏ so với lượng body đang còn, client **có thể không nhận được HTTP response lỗi mà server đã cố gửi**, vì kết nối bị cắt khi body chưa xong. Nhưng đặt `maxSwallowSize="-1"` để nuốt không giới hạn cũng có chi phí mạng và tài nguyên, đặc biệt khi gặp client gửi dữ liệu liên tục hoặc request độc hại.

Khi cần trả 413 ổn định, thử bằng HTTP client thật với body lớn, chunked upload và đường qua proxy. Không dùng `maxSwallowSize` thay cho chính sách upload max-size và connection timeout.

### 3.3. Headers, parameters và số lượng parts cũng gây DoS

Một request có body không quá lớn vẫn có thể tạo rất nhiều parameter names, multipart parts hoặc headers để tiêu tốn CPU, allocation và bộ nhớ. Vì vậy:

- Giới hạn kích thước HTTP headers tại proxy/Connector, phù hợp cookie và tracing headers thực tế.
- Giới hạn số parameter/form fields qua thuộc tính được hỗ trợ bởi **đúng phiên bản Tomcat**.
- Nếu nhánh Tomcat hỗ trợ `maxPartCount`, `maxPartHeaderSize` hoặc hạn chế multipart tương ứng, cấu hình và kiểm thử theo tài liệu nhánh đó.
- Không tự tạo parser multipart “không giới hạn” ở app chỉ vì container đã có các giới hạn mặc định.
- Dùng allowlist field names, giới hạn kích thước mỗi field và số file theo API contract.

Những thuộc tính bảo vệ parser đã thay đổi qua các nhánh/patch release. **Đọc tài liệu của phiên bản đã triển khai**, không copy một `server.xml` từ blog cũ và khẳng định đủ an toàn.

## 4. Multipart form upload: kích thước file, tổng request và ngưỡng đĩa

Multipart là trường hợp thường gặp khi người dùng gửi file cùng các form fields. Mỗi part có headers và body riêng; **tổng request có thể lớn hơn file lớn nhất** vì còn metadata, boundaries và các part khác.

Ví dụ một upload API chỉ cho phép tệp 20 MiB và toàn bộ request 22 MiB:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import jakarta.servlet.ServletException;
import java.io.IOException;

@WebServlet("/files/upload")
@MultipartConfig(
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 22L * 1024 * 1024,
    fileSizeThreshold = 1024 * 1024,
    location = "/var/lib/tomcat/upload-tmp"
)
public class MultipartUploadServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp)
            throws ServletException, IOException {
        Part file = req.getPart("file");
        if (file == null) {
            resp.sendError(HttpServletResponse.SC_BAD_REQUEST, "Missing file");
            return;
        }

        try {
            // Chỉ minh họa metadata: production phải lưu/scan theo policy.
            long bytes = file.getSize();
            resp.setContentType("text/plain;charset=UTF-8");
            resp.getWriter().println("Received bytes=" + bytes);
        } finally {
            file.delete(); // Dọn tài nguyên/temporary part khi implementation hỗ trợ.
        }
    }
}
~~~

**Đây chỉ là Servlet minh họa**, không phải hệ thống lưu file production. Nó chưa kiểm tra MIME thực, chữ ký file, filename, virus, quyền người dùng hoặc quota. Với Tomcat 9, các Servlet imports thuộc `javax.servlet.*` thay vì `jakarta.servlet.*`; `javax.sql.DataSource` của JDBC vẫn là API Java SE riêng.

Các điều kiện cần nhớ:

1. `maxFileSize` khống chế từng file part; `maxRequestSize` khống chế tổng multipart request trong phạm vi của Servlet parser.
2. `fileSizeThreshold` là ngưỡng memory-vs-disk cho multipart buffering tùy container/implementation; không phải số “file lớn nhất cho phép”.
3. `location` phải là vị trí được cấu hình và có quyền/không gian đĩa phù hợp cho Tomcat process. Thư mục nên **nằm ngoài web root** và không cho tải trực tiếp qua HTTP.
4. Những lỗi vượt giới hạn có thể xuất hiện ngay khi gọi `getPart()` hoặc `getParts()`; có thể được thể hiện thành exception của container, không chắc đi tới đoạn trả `400` ở ví dụ.
5. Việc cleanup có thể phụ thuộc lifecycle request và implementation. Không để ứng dụng giữ reference `Part` trong session hoặc background task lâu hơn vòng đời được hỗ trợ.

### 4.1. Xử lý lỗi upload quá lớn

Khi parsing multipart thất bại do vượt giới hạn, không nên trả HTTP `500` chung nếu hệ thống có thể phân loại an toàn thành **413 Content Too Large / Payload Too Large**. Tuy nhiên, không bắt mọi `IllegalStateException`/`IOException` rồi mặc định tất cả đều là “file quá lớn”; có thể là lỗi I/O, temp disk full, parse sai hoặc bug. Dùng exception mapping phù hợp phiên bản container/framework và ghi nguyên nhân ở internal logs.

Client phải được chuẩn bị cho `413` từ **Nginx**, **Tomcat** hoặc **ứng dụng**, có thể khác nội dung response và thời điểm. Nếu body đang tiếp tục gửi lúc server từ chối, một số client có thể báo network reset thay vì đọc được error body; kiểm thử end-to-end là bắt buộc.

### 4.2. Tên file người dùng cung cấp không được dùng làm đường dẫn

`part.getSubmittedFileName()` là metadata không tin cậy. Nó có thể chứa dấu phân cách đường dẫn, ký tự đặc biệt, tên trùng hoặc tên quá dài. Không làm:

~~~java
// KHÔNG AN TOÀN: dùng filename client làm đường dẫn ghi tùy ý.
// part.write("/srv/uploads/" + part.getSubmittedFileName());
~~~

Thay vào đó, tạo tên lưu trữ ngẫu nhiên do server quản lý, giới hạn kích thước và loại file theo policy, ghi vào khu vực staging với quyền tối thiểu, kiểm tra/scan trước khi công bố. Chỉ lưu tên gốc như metadata đã được chuẩn hóa và theo privacy policy.

## 5. Raw JSON, binary body và giới hạn do ứng dụng kiểm soát

Không phải request lớn nào cũng là multipart. Một API có thể gửi `application/json` hàng chục MiB hoặc `application/octet-stream` từ thiết bị IoT. Nếu ứng dụng tự đọc raw `ServletInputStream`, cần **tự đếm byte** và dừng khi vượt giới hạn; đừng phụ thuộc duy nhất vào `Content-Length` vì request có thể dùng chunked transfer, header thiếu hoặc qua proxy đã thay đổi framing.

Ví dụ Servlet Jakarta đọc raw body theo chunks và luôn giữ bộ đệm nhỏ:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@WebServlet("/files/raw")
public final class RawUploadServlet extends HttpServlet {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private static final Path TMP_DIR =
        Path.of("/var/lib/tomcat/upload-tmp");

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp)
            throws IOException {
        long declared = req.getContentLengthLong();
        if (declared > MAX_BYTES) {
            resp.sendError(413, "Request body exceeds limit");
            return;
        }

        Path tmp = Files.createTempFile(TMP_DIR, "raw-", ".part");
        long bytes = 0;
        boolean rejected = false;
        try {
            try (InputStream in = req.getInputStream();
                 OutputStream out = Files.newOutputStream(tmp)) {
                byte[] chunk = new byte[64 * 1024];
                int n;
                while ((n = in.read(chunk)) != -1) {
                    if (bytes > MAX_BYTES - n) {
                        rejected = true;
                        break;
                    }
                    out.write(chunk, 0, n);
                    bytes += n;
                }
            }

            if (rejected) {
                resp.sendError(413, "Request body exceeds limit");
                return;
            }

            // Production: verify type, scan, authorize, then promote.
            resp.setStatus(HttpServletResponse.SC_OK);
            resp.setContentType("text/plain;charset=UTF-8");
            resp.getWriter().println("Received bytes=" + bytes);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }
}
~~~

Mã minh họa **cách giới hạn byte theo luồng** và cleanup. Nó cố ý xóa file sau request, không phải dịch vụ lưu file hoàn chỉnh. Directory phải tồn tại trước, có quota/quyền phù hợp; `Files.createTempFile` và ghi file có thể lỗi khi disk full. `resp.sendError(413)` còn phụ thuộc thời điểm kết nối và request body còn chưa đọc; cùng với `maxSwallowSize` và proxy settings, hãy kiểm thử khi gửi body rất lớn/chậm.

**Không giữ mọi upload trong một `byte[]`** chỉ để chuyển tiếp cho storage service. Nếu downstream API chỉ nhận `byte[]`, cần xem lại API client hoặc thiết kế pipeline thay vì giả định bản thân `InputStream` ở Servlet bảo đảm hệ thống đã streaming end-to-end.

### 5.1. `Content-Length` và chunked transfer

- `Content-Length` là số byte client/proxy khai báo; kiểm tra nó giúp **reject sớm** khi giá trị đáng tin trong ngữ cảnh giao thức, nhưng không thay cho đếm khi đọc.
- `Transfer-Encoding: chunked` trong HTTP/1.1 có thể không có một body length biết trước.
- HTTP/2 dùng cơ chế framing khác HTTP/1.1; application vẫn cần áp dụng giới hạn byte lên body thực tế.
- Proxy có thể buffer và chuyển lại request với Content-Length khác cách browser đã gửi; giới hạn ở edge và backend vẫn phải nhất quán.

### 5.2. Streaming và backpressure

Luồng `in.read(chunk)` → `out.write(chunk)` là một bước theo hướng streaming, nhưng khi đĩa hoặc downstream chậm, `write` có thể chặn thread, tạo **backpressure tự nhiên** ở tầng I/O. Nếu mỗi client upload chậm giữ một Tomcat worker lâu, throughput có thể giảm mạnh. Với nhu cầu concurrency lớn, cân nhắc Servlet async/nonblocking I/O theo API và implementation phù hợp, hoặc kiến trúc tải file trực tiếp tới object storage có token/quyền hạn ngắn và kiểm tra phía server.

**Servlet async không tự làm code blocking trở thành nonblocking.** Di chuyển một blocking read/write vào Executor không giới hạn chỉ chuyển áp lực sang thread pool khác. Phải giới hạn số tác vụ, queue, timeout và cleanup khi client disconnect.

## 6. Reverse proxy: giới hạn sớm hay streaming tới backend?

Khi Tomcat chạy sau Nginx, hai quyết định cần tách rõ:

- **Giới hạn public body:** Nginx `client_max_body_size` có thể chặn một request quá lớn trước khi backend phải xử lý.
- **Buffering chiến lược:** `proxy_request_buffering` quyết định Nginx có cố đọc/buffer toàn body trước khi chuyển tới upstream hay có thể chuyển nội dung dần theo cấu hình.

Ví dụ API upload tối đa 20 MiB, route khác vẫn có giới hạn riêng:

~~~nginx
server {
    listen 443 ssl;
    server_name upload.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/private.key;

    location /files/ {
        client_max_body_size 22m;
        client_body_buffer_size 128k;

        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $remote_addr;

        # Ví dụ chọn buffering, không phải bắt buộc cho mọi workload.
        proxy_request_buffering on;
        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
~~~

**Đây chỉ là cấu hình minh họa**; cần bổ sung trust boundary, giới hạn route, lưu lượng, TLS, log, auth và các timeout phù hợp topology. Nginx và Tomcat có thể trên các máy khác nhau; không tự coi một proxy là đáng tin chỉ vì nó đặt header.

Trong ví dụ, Nginx có thể từ chối body vượt 22 MiB với `413`. Nhưng `client_body_buffer_size 128k` **không** giới hạn upload ở 128 KiB; đây là tham số vùng đệm memory cho đọc body. Khi body lớn, Nginx có thể dùng temporary files theo cơ chế cấu hình. Không đặt temp dir lên một filesystem quá nhỏ mà không theo dõi.

### 6.1. Buffering bật: ưu điểm và chi phí

Khi `proxy_request_buffering on` và cơ chế proxy tương ứng cho phép:

- Nginx có thể tiếp nhận/kiểm tra toàn bộ body rồi mới giao request cho Tomcat.
- Backend được bảo vệ một phần khỏi client upload rất chậm.
- Có thể giảm thời gian giữ connection backend trong giai đoạn client gửi body.
- Proxy phải có RAM/temp disk, I/O, quota và cleanup đủ cho tổng lưu lượng.
- Latency trước khi application bắt đầu xử lý có thể tăng, đặc biệt với upload lớn.
- Một request quá lớn có thể bị chặn ở edge mà Tomcat không có access log.

### 6.2. Buffering tắt: ưu điểm và chi phí

Khi cần streaming request qua proxy:

~~~nginx
location /files/raw {
    client_max_body_size 22m;
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_request_buffering off;
    proxy_read_timeout 60s;
}
~~~

Nginx có thể truyền body tới Tomcat trong khi client đang upload. Khi đó:

- Tomcat có thể bắt đầu đọc body trước khi client gửi xong.
- Mỗi request upload chậm có thể giữ backend connection và tài nguyên trong thời gian dài.
- Khả năng retry/chuyển sang upstream khác **sau khi đã bắt đầu gửi body** bị hạn chế vì body không còn được buffer đầy đủ.
- Cần kiểm tra HTTP/1.1 chunked, cơ chế Nginx version/proxying và framing; không suy “off” luôn tạo streaming đúng như mong muốn.
- Phải đo đồng thời client upload duration, backend worker occupancy và lỗi timeout.

**Chọn on/off theo bài toán**: upload rất lớn tới Tomcat với streaming logic có thể hưởng lợi từ tắt buffering nếu backend kiểm soát concurrency tốt. Ngược lại, ứng dụng chỉ nhận file nhỏ và client mạng yếu có thể thích proxy nhận xong trước. Không áp dụng một thiết lập cho toàn bộ API mà bỏ qua tính chất từng route.

## 7. Buffer phía response: `setBufferSize`, commit và flush

Áp lực bộ nhớ không chỉ nằm ở request. Một controller tạo báo cáo JSON 200 MiB, một Servlet đọc file lớn rồi gọi `toByteArray()` hoặc một template engine build toàn bộ HTML vào `String` cũng có thể làm tăng heap.

Servlet có response buffer. Có thể đặt kích thước trước khi ghi body/commit:

~~~java
@Override
protected void doGet(HttpServletRequest req, HttpServletResponse resp)
        throws IOException {
    resp.setContentType("text/plain;charset=UTF-8");
    resp.setBufferSize(16 * 1024); // Trước khi lấy writer/ghi content.

    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(
                 java.nio.file.Path.of("/srv/reports/export.txt"))) {
        java.io.OutputStream out = resp.getOutputStream();
        byte[] buf = new byte[64 * 1024];
        int n;
        while ((n = in.read(buf)) != -1) {
            out.write(buf, 0, n);
        }
    }
}
~~~

Ví dụ chỉ để giải thích luồng response; **không** dùng đường dẫn từ request chưa xác minh để đọc file, không lộ report không có authorization. Code dùng `OutputStream` streaming và một buffer ứng dụng 64 KiB, tránh `Files.readAllBytes()`. Servlet container/proxy vẫn có buffer riêng và việc ghi tới client chậm có thể giữ request/worker lâu.

### 7.1. Response committed nghĩa là gì?

Khi response buffer đầy hoặc ứng dụng gọi `flushBuffer()`/flush phù hợp, status và headers có thể đã được **committed** ra đường truyền. Sau đó không thể tùy ý đổi `200` thành `500` hoặc sửa headers như trước khi commit. Nếu lỗi đọc file xảy ra giữa chừng, client có thể nhận **partial response** rồi kết nối bị đóng; application cần log lỗi và quy trình retry/range/download integrity phù hợp.

Đặt response buffer quá lớn có thể trì hoãn commit/streaming và nhân bộ nhớ theo concurrent responses. Đặt quá nhỏ có thể làm tăng số lần flush/write và giảm hiệu quả gom I/O. Cần thử tải để chọn mức hợp lý, thường không phải “lớn nhất có thể”.

### 7.2. Proxy có thể buffer response dù Servlet đã flush

Với Nginx, `proxy_buffering` điều khiển việc buffer response HTTP của upstream. Một endpoint SSE cần cập nhật ngay có thể dùng `proxy_buffering off` ở route riêng; nếu bật, proxy có thể giữ dữ liệu thay vì gửi từng event như ứng dụng mong đợi.

Ngược lại, response buffering có thể bảo vệ backend khỏi slow client và cải thiện hiệu quả truyền response tĩnh/batch. Không tắt buffering trên toàn bộ site chỉ để sửa một SSE route mà chưa đo tác động.

### 7.3. Streaming không chỉ dành cho file download

Các ví dụ nên cân nhắc streaming khi dữ liệu lớn:

- CSV export: đọc từng batch từ DB, ghi từng dòng qua `Writer` được kiểm soát.
- JSON sequence/NDJSON: xuất từng object hoặc record thay vì build một JSON array khổng lồ.
- SSE: gửi event và heartbeat, không buffer tất cả events đến cuối phiên.
- Large static file: tận dụng DefaultServlet/static file serving và khả năng sendfile của Connector/OS **nếu hỗ trợ**, thay vì copy cả file vào heap ứng dụng.
- Server-to-server transfers: dùng HTTP client hỗ trợ streaming body/response theo backpressure.

Một parser có thể vẫn materialize toàn bộ object graph trước khi trả; hãy kiểm tra **từng layer** (serialization library, framework adapter, compression, proxy) để chứng minh pipeline không buffer ngầm.

## 8. Tính ngân sách bộ nhớ theo concurrency

Không có công thức chính xác áp dụng cho mọi JVM, nhưng một mô hình lập kế hoạch hữu ích là:

\[
M_{\mathrm{pressure}}
\approx N_{\mathrm{active}}\times
\left(B_{\mathrm{app}}+B_{\mathrm{parser}}+B_{\mathrm{response}}\right)
+M_{\mathrm{shared}}+M_{\mathrm{overhead}}
\]

Trong đó:

- `N_active`: số request xử lý đồng thời ở **đường code có cấp phát tương ứng**, không phải tổng HTTP requests/s.
- `B_app`: byte arrays, object graph, parser buffers mà ứng dụng giữ tại cùng thời điểm.
- `B_parser`: phần dữ liệu mà multipart/JSON/form parser giữ trong heap.
- `B_response`: response buffers và output objects đang sống.
- `M_shared`: cache, session, framework metadata và state chung.
- `M_overhead`: JVM thread stacks, allocation overhead, GC metadata và các chi phí phụ.

Công thức này **không** tính đầy đủ native/direct memory, kernel buffers và đĩa tạm; phải lập ngân sách riêng cho từng loại. Không cộng một “max buffer” của mọi tầng cho mọi connection nếu hệ thống chỉ cấp phát buffer theo nhu cầu; mục đích là nhận ra nơi allocation bị nhân theo concurrency.

### 8.1. Ví dụ nguy hiểm: `readAllBytes()` trên upload

Giả sử một handler giữ tệp 8 MiB trong `byte[]` trước khi parse. Khi **200 uploads** đồng thời tới đoạn code đó:

\[
200 \times 8\ \mathrm{MiB}=1600\ \mathrm{MiB}\approx1{,}56\ \mathrm{GiB}
\]

Đây mới là phần dữ liệu thô. Khi code tạo thêm `String`, JSON tree, bản sao array hoặc kiểm tra base64, peak heap có thể cao hơn đáng kể. Nếu container giới hạn JVM heap 2 GiB, riêng workload này đã cạnh tranh nặng với application objects, cache, sessions và GC headroom.

Nếu thay bằng đọc theo chunk **64 KiB** mà mỗi request giữ đúng một `byte[]` trong đoạn xử lý:

\[
200 \times 64\ \mathrm{KiB}=12{,}5\ \mathrm{MiB}
\]

Chênh lệch bộ nhớ của **buffer ứng dụng** là rất lớn. Nhưng không được khẳng định tổng footprint của process là 12,5 MiB: multipart parser, proxy, socket/TLS, metadata, native memory, worker stacks và downstream storage vẫn tiêu thụ tài nguyên. Đây chỉ là cách minh họa lợi ích của streaming thực sự.

### 8.2. Áp lực không chỉ theo body size

Một request body nhỏ cũng có thể tạo object graph khổng lồ nếu JSON parser sinh hàng trăm nghìn objects hoặc đầu vào nén được giải nén thành dữ liệu rất lớn. Cần cân nhắc:

- Giới hạn **kích thước trước và sau giải nén**, tỷ lệ nén bất thường và số phần tử cấu trúc.
- Giới hạn độ sâu JSON/XML, kích thước string/field, số mảng/part và tham số.
- Cấu trúc file archive: tổng kích thước giải nén, số entry, nested archive và path traversal.
- Chi phí CPU/GC của parser, không chỉ byte body nhận vào.
- Các thuật toán xử lý có complexity bất lợi trên input không tin cậy.

Không coi body <20 MiB là an toàn về bộ nhớ khi parser có thể mở rộng thành nhiều gigabyte hoặc tạo quá nhiều object.

## 9. Heap, direct memory, native memory và container limit

Một số người vận hành thấy `OutOfMemoryError: Java heap space` rồi tăng `-Xmx`; trường hợp khác lại gặp `OutOfMemoryError: Direct buffer memory` hoặc container `OOMKilled`. Các nguyên nhân khác nhau:

| Triệu chứng | Gợi ý | Bằng chứng nên xem |
|---|---|---|
| `Java heap space` | Body/object graph/cache lớn, memory leak, allocation burst | Heap usage, GC logs, heap dump được bảo vệ |
| `GC overhead limit exceeded` hoặc GC pause tăng | Allocation rate quá lớn, heap pressure | GC logs, live set, allocation profile |
| `Direct buffer memory` | Giới hạn direct buffers/native I/O, TLS/network libraries | NIO/direct buffer metrics, native memory, JDK flags |
| Container `OOMKilled` | Tổng RSS/native+heap vượt cgroup limit | Container memory/limits, OOM events, process RSS |
| `unable to create native thread` | Quá nhiều threads hoặc thiếu native memory/OS resources | Thread count, stack size, PID limits, native memory |
| Temp disk full | Upload spooling, lỗi cleanup, quá nhiều file | Disk usage/inodes, temp directory, proxy/container logs |
| 503/504 nhưng heap bình thường | Connector/worker/DB/disk/network bão hòa | Busy threads, upstream timeouts, pool waiters |

`-Xmx` giới hạn phần **Java heap**, không giới hạn tổng memory của JVM process. Với container, cần chừa budget cho:

- Direct/native buffers, code cache và metaspace.
- Thread stacks và GC internal structures.
- HTTP/TLS libraries và native components.
- Process overhead và memory của hệ điều hành/container.
- Temp disk nếu filesystem được mount trên **memory-backed volume**: file tạm có thể được tính vào memory limit theo cơ chế runtime.

Một `emptyDir`/tmpfs, Docker `tmpfs` hoặc `/dev/shm` là storage được hỗ trợ bằng memory; đưa upload tạm vào đó có thể làm **memory pressure tăng** thay vì chuyển hoàn toàn sang đĩa bền vững. Cần biết loại filesystem thực sự.

### 9.1. GC là chỉ báo, không phải phương án tự khắc phục

Khi allocation rate cao do mượn/trả các `byte[]` lớn, GC có thể chạy thường xuyên hoặc có pause dài. Tăng heap đôi khi giúp tạm giảm GC nhưng không sửa pipeline đang giữ body vô hạn hoặc copy nhiều lần. Ưu tiên:

1. Xác định lớp/method cấp phát lớn (profile trên staging hoặc production có kiểm soát).
2. Đo số request body lớn và concurrency theo endpoint.
3. Thay buffering không cần thiết bằng streaming/batching có giới hạn.
4. Đảm bảo multipart temp cleanup và bounded queues.
5. Sau đó mới điều chỉnh heap/GC/direct memory cùng load test.

## 10. Concurrency, worker threads và tải chậm

Một Tomcat NIO Connector không nhất thiết giữ một thread cho **mỗi kết nối idle**, nhưng request đang chạy code blocking có thể giữ một worker trong thời gian đọc/ghi dữ liệu, chờ DB hay xử lý file. Nếu client gửi chậm 1 MiB trong 5 phút và ứng dụng đọc blocking, số worker bị chiếm có thể tăng dù CPU thấp.

Các tham số cần hiểu theo đúng Connector:

- `maxThreads` hoặc Executor shared: số worker có thể chạy tác vụ ở một thời điểm.
- `maxConnections`: số connection Connector cho phép quản lý đồng thời theo phiên bản/implementation.
- `acceptCount`: backlog/accept behavior khi không thể nhận thêm connection, **không phải current queue depth**.
- `connectionTimeout` và upload-related timeouts: hạn chế các giai đoạn chờ ở mức Connector.
- Servlet async/nonblocking: cơ chế cho phép không giữ worker liên tục trong lúc chờ dữ liệu, nhưng đòi hỏi code và backpressure đúng.

### 10.1. Vì sao tăng `maxThreads` không giải quyết upload lớn?

Giả sử 300 request upload cùng giữ 1 MiB buffer và một worker trong thời gian dài. Tăng `maxThreads` từ 200 lên 500 có thể cho thêm request vào xử lý, đồng thời tăng số `byte[]` sống, file descriptors, tải đĩa tạm và áp lực DB. Với workload bị giới hạn bởi network/disk, throughput không nhất thiết tăng.

Hướng xử lý nên là **định nghĩa concurrency budget riêng cho endpoint upload**, tránh giữ JDBC connection trong suốt upload, áp dụng user/account quotas, và cân nhắc object storage upload trực tiếp khi phù hợp.

### 10.2. Bounded concurrency và backpressure

Một pipeline upload có thể dùng semaphore hoặc giới hạn queue để không cho 500 tác vụ xử lý nặng chạy cùng lúc. Khi hết năng lực:

- Từ chối request sớm bằng response chính sách (ví dụ `429` hoặc `503` với retry guidance phù hợp).
- Dùng bounded queue và deadline tổng thay vì chờ vô hạn.
- Phân biệt người dùng hợp lệ với lạm dụng bằng authentication, quota và rate limiting.
- Nếu tạm trả `202 Accepted` để xử lý file async, phải có **durable staging/queue** và trạng thái xử lý rõ; không trả 202 rồi xóa mất file.
- Khi DB/storage/downstream chậm, giới hạn số tác vụ đẩy tiếp và thời gian retry.

Không sử dụng một `Executor` vô hạn để “né” áp lực worker của Tomcat; điều đó chỉ chuyển bottleneck sang heap, queue hoặc storage khác.

## 11. Chọn kích thước chunk/buffer như thế nào?

Các buffer **8 KiB, 16 KiB, 64 KiB, 128 KiB** chỉ là các điểm thử nghiệm, không có một kích thước tối ưu cho mọi pipeline. Kết quả phụ thuộc API, filesystem, TLS, network RTT, CPU, concurrency và kiểu parser.

| Buffer quá nhỏ | Buffer quá lớn |
|---|---|
| Nhiều lần `read/write` hoặc syscall hơn, overhead có thể cao | Peak memory cao khi nhiều requests giữ buffer |
| Khả năng giảm throughput nếu implementation không gom I/O | Có thể làm GC/heap pressure tăng |
| Header/response flush nhỏ quá thường xuyên | Dữ liệu bị giữ lâu, streaming latency tăng |
| Chi phí context/callback có thể tăng | Tốn bộ nhớ ngay cả khi dữ liệu thực tế nhỏ hơn buffer |

**Cách chọn đúng** là đo throughput, latency, GC allocation, RSS, disk I/O và request concurrency với các mức buffer khác nhau. Một buffer ứng dụng 64 KiB là lựa chọn minh họa dễ hiểu, không phải khuyến nghị bắt buộc trong mọi Servlet.

### 11.1. Connection/TLS buffers có thể được cấp phát theo nhu cầu

`maxConnections=10000` không tự suy ra 10.000 buffer request body 1 MiB đã cấp phát ngay. NIO, TCP, TLS và Servlet parser có cách cấp phát/giải phóng khác nhau. Muốn ước lượng memory cần xem **allocation profile** hoặc mô tả implementation cụ thể, không lấy tích `maxConnections × maxPostSize` như thể hai con số này cùng là buffer kích thước cố định.

Ngược lại, một code path tự cấp phát `new byte[10 * 1024 * 1024]` cho mọi upload đang xử lý *thực sự* có thể nhân memory tuyến tính theo số request đồng thời đi tới đoạn đó.

## 12. Tạm lưu file: filesystem nào, quota nào, cleanup nào?

Khi multipart parser hoặc ứng dụng spool request body, tệp tạm cần được quản lý như một **tài nguyên production**.

### 12.1. Phân biệt chỗ lưu

- Thư mục tạm của Servlet/Context/`@MultipartConfig(location=...)`.
- Temp directory của Java process, có thể được cấu hình riêng.
- Nginx client body temp directory trên proxy host.
- Staging directory riêng trước khi scan và đưa file vào nơi lưu chính.
- Container ephemeral storage, PVC, tmpfs hoặc object store.

Chúng **không phải luôn là cùng một nơi**. Khi Nginx và Tomcat chạy trên hai host/pod, Nginx temp disk đầy có thể trả 500/502 cho client mà Tomcat hoàn toàn khỏe. Ngược lại, Tomcat temp directory đầy có thể làm `getPart()` lỗi dù proxy nhận upload bình thường.

### 12.2. Tính budget đĩa cho upload tạm

Giả sử một instance cho phép 50 uploads đồng thời, mỗi body tối đa 20 MiB và proxy/application có thể spool đầy đủ:

\[
50 \times 20\ \mathrm{MiB}=1000\ \mathrm{MiB}
\]

Đây là ngân sách **tối thiểu theo mô hình lưu một bản tạm đầy đủ**. Nếu có hai bản (proxy temp và app staging trên cùng volume), cần tính đến gấp đôi, cộng thêm phần metadata, scan, retries, các file chưa cleanup và headroom hệ thống.

Không cấp quota đúng bằng tích trên vì spike/concurrent retry, file system overhead và thời gian giữ file sau HTTP response có thể làm tăng peak usage. Cần giới hạn **số concurrent uploads** và **thời gian file tạm tồn tại**.

### 12.3. Cleanup phải chịu được exception, timeout, crash

Một quy trình có thể có:

1. Tạo temp file với tên server-generated và quyền tối thiểu.
2. Stream body vào temp, đếm byte và kiểm tra quota.
3. Kiểm tra checksum/type/security trước khi promote.
4. Khi thành công, move hoặc upload tới durable storage theo contract.
5. Khi lỗi, close stream và delete temp trong `finally`.
6. Có janitor job có kiểm soát tuổi file để dọn rác còn lại sau crash/kill.
7. Không dọn file đang được một request/job hợp lệ sử dụng; cần có ownership, lock/lease hoặc marker rõ.

Nếu muốn xử lý async, phải lưu metadata và trạng thái durable của file; không dựa vào Servlet request/`Part` object đã hết vòng đời để background worker đọc sau vài phút.

## 13. Bảo mật upload và chống resource-exhaustion DoS

Một endpoint cho phép body lớn là bề mặt tấn công tài nguyên dù đã xác thực. Rủi ro không chỉ là “file quá lớn” mà còn là:

- **Slow upload/slow request:** giữ connection và worker lâu mà không tiêu tốn nhiều băng thông.
- **Multipart field/part explosion:** rất nhiều part/headers, allocation và parser CPU.
- **Zip bomb/decompression expansion:** body nhỏ nhưng nội dung giải nén cực lớn.
- **Oversized JSON/XML:** parser tạo object graph, recursion hoặc nhiều phần tử.
- **Request amplification:** upload khiến hệ thống scan, chuyển tiếp, thumbnail hoặc ghi DB nhiều lần.
- **Disk exhaustion:** temp files không được cleanup, volume nhỏ hoặc inode cạn.
- **Unbounded retries:** client/LB gửi lại cùng tệp khi backend chậm, nhân tải.
- **Stored content hazards:** file type giả, malware, path traversal, polyglot file, nội dung nhạy cảm.

Các biện pháp:

1. Giới hạn size ở **public edge**, application parser/handler và storage pipeline.
2. Giới hạn tổng request, từng file, số part, độ sâu cấu trúc, tệp sau giải nén và concurrency.
3. Dùng authentication, per-user quota, rate limits và abuse detection, kể cả dịch vụ “nội bộ”.
4. Không lưu upload trực tiếp dưới `webapps/` hoặc đường static public mà chưa kiểm tra quyền.
5. Kiểm tra file type bằng nội dung/signature theo chính sách; `Content-Type` và filename đều không đáng tin.
6. Tách upload khỏi các thao tác cần transaction DB dài; tránh giữ connection trong lúc client gửi tệp.
7. Quản lý read/upload timeouts, network trust, TLS và quota đĩa tại tất cả hop.
8. Dùng scan/quarantine khi phù hợp với nghiệp vụ; kiểm soát việc đưa file ra phục vụ.
9. Bảo vệ log, không ghi raw body, access token, session cookie hay dữ liệu cá nhân.

**Giới hạn ở proxy không bảo vệ được cổng Tomcat backend nếu cổng đó bị truy cập trực tiếp.** Cần firewall, bind address/security group/network policy và trusted proxy handling như một phần thiết kế.

## 14. Monitoring: chỉ số để nhìn thấy buffer pressure

Muốn chẩn đoán chính xác, nên kết hợp **trải nghiệm client** với trạng thái proxy, Tomcat, JVM, temp storage và dependency.

| Tầng | Metric/log cần có | Điều giúp phát hiện |
|---|---|---|
| Public edge | Request body size distribution, `413`/`4xx`, `5xx`, upload duration | Kích thước/body abuse, client chậm và từ chối tại edge |
| Proxy | Temp storage bytes/files, disk full, client body buffering, upstream latency | Proxy spool quá nhiều, disk I/O/space pressure |
| Tomcat Connector | Open connections, busy threads, request time, resets/errors | Nhiều upload giữ backend và worker |
| JVM heap | Used after GC, allocation rate, pause p95/p99, `OutOfMemoryError` | Buffer/object graph/JSON parsing gây GC pressure |
| JVM native | RSS, direct buffer memory, metaspace, thread count | Process bị OOM dù heap chưa chạm max |
| Multipart/app | Size histogram, active uploads, time-to-first-byte, temp bytes, failures | Phân biệt file lớn với concurrency/cleanup |
| Temp filesystem | Free bytes, free inodes, write latency, file age | Disk exhaustion và rác sau crash |
| Database/downstream | Connection pool active/wait, storage upload latency/retries | Pipeline nghẽn sau khi đọc body |
| Client SLIs | Successful upload %, p95/p99 latency, timeout, 413/429/503 | Mức ảnh hưởng người dùng thực tế |

Tên metric JMX và các thuộc tính buffer của Connector thay đổi theo phiên bản/exporter. **Không coi ví dụ metric tên gần giống nhau là đã có sẵn**: cần đọc metrics hiện tại và xây mapping. Đối với upload, một application histogram đo số byte upload thành công và thời gian xử lý end-to-end thường hữu ích hơn chỉ nhìn `requestCount`.

### 14.1. Phân biệt memory leak với peak hợp lệ

Một đợt upload lớn có thể làm heap tăng nhanh rồi giảm sau GC; đó là allocation burst. Một leak thường có **live-set sau GC tăng dần** qua thời gian khi lưu lượng đã trở về bình thường. Tuy nhiên, GC heap giảm không có nghĩa temp files đã cleanup hoặc native direct buffers đã được trả.

Phải đối chiếu:

- Upload concurrency và kích thước body theo thời gian.
- Heap used **sau GC**, allocation/GC pause và RSS.
- Thời gian giữ reference `byte[]`/`Part`/`InputStream`.
- Temp file count/age và disk usage.
- Thread/connection counts khi clients đã disconnect.

Không chụp heap dump vào nơi lưu trữ công khai: heap dump có thể chứa secret, session và dữ liệu người dùng. Chỉ dùng trong môi trường/quy trình được phép, với kiểm soát truy cập và retention.

## 15. Những biểu hiện lỗi thường gặp và đường điều tra

| Triệu chứng | Giả thuyết ưu tiên | Bước kiểm tra đầu tiên |
|---|---|---|
| `413` xuất hiện ngay tại proxy | `client_max_body_size` hoặc policy edge | Xem proxy access/error log và route config |
| Multipart lớn bị lỗi trong `getParts()` | `maxFileSize`/`maxRequestSize`, parser limits hoặc temp disk | Xem exception cause, MultipartConfig và storage |
| JSON 100 MiB vẫn tới ứng dụng dù `maxPostSize` là 2 MiB | `maxPostSize` không giới hạn raw JSON body | Kiểm tra `getInputStream()`/parser và application cap |
| Client nhận reset thay vì 413 | Body chưa đọc hết, `maxSwallowSize`/proxy abort behavior | Kiểm tra từng hop, raw HTTP client và Connector log |
| `Java heap space` khi upload đồng thời | `readAllBytes()`, base64/JSON materialization, bản sao arrays | Allocation profile, heap, active upload count |
| `OOMKilled` nhưng heap còn trống | Direct/native memory, tmpfs, process RSS/container limit | Cgroup memory, RSS, native memory/direct buffers |
| Disk đầy dù request đã trả lỗi | Multipart/temporary files không được cleanup | Kiểm tra temp path, file age, janitor/Part lifecycle |
| Upload chậm, CPU thấp, threads busy cao | Blocking read/write, slow client/storage | Thread state, throughput và timeout từng hop |
| Upload nhanh ở Nginx nhưng chậm tới Tomcat | Proxy buffering, upstream read/write/disk | Proxy request time, temp disk, upstream timing |
| Response CSV bị cắt giữa chừng | Client disconnect, proxy timeout, file/storage lỗi sau commit | Response log, bytes sent, `isCommitted()`, app exception |
| SSE events tới một lúc thành cụm | Response buffering ở proxy/framework | Kiểm tra flush thực tế và `proxy_buffering` ở route |
| Một node OOM, node khác khỏe | Config/version drift, khác traffic hoặc temp volume | So build, heap, upload rate và resource limits |
| Upload làm DB pool cạn | Giữ JDBC connection xuyên toàn bộ upload/scan | Trace thời gian borrow→return và DB locks |
| Nhiều HTTP `500`, temp storage còn đầy | Filesystem write failure hoặc permission | Free bytes/inodes, volume type, app/container logs |

### 15.1. Thứ tự điều tra khuyến nghị

1. Xác định request path, `Content-Type`, kích thước body, client, route và hop TLS/proxy.
2. Xác định lỗi xảy ra **trước Tomcat** hay ứng dụng đã nhận request (dùng request ID/access logs).
3. Kiểm tra các hạn mức: proxy size, Connector parameter limits, multipart limits, app streaming cap.
4. Kiểm tra số active uploads, threads busy, open connections và request latency.
5. Quan sát heap sau GC, RSS/direct memory, GC pause và temp filesystem.
6. Kiểm tra application code có read-all/copy toàn bộ body, parser tạo object graph hoặc background task giữ reference.
7. Xác định bottleneck disk, DB, storage service, network hay slow client.
8. Sửa đúng tầng, thử tải có giới hạn, canary và kiểm tra **user-facing SLI** sau thay đổi.

Không bắt đầu bằng cách tăng `maxThreads`, `maxPostSize`, heap và proxy buffer cùng lúc: thay nhiều biến làm mất bằng chứng nguyên nhân và có thể mở rộng bề mặt DoS.

## 16. Thực hành: đo tác động của buffering và concurrency

Một bài thử tải nên dùng dữ liệu **không nhạy cảm** trên staging, với giới hạn an toàn cho CPU/disk/bandwidth. Thiết kế ít nhất bốn kịch bản:

| Kịch bản | Thay đổi thử nghiệm | Điều cần đo |
|---|---|---|
| A — Baseline | 1–5 uploads cỡ 1 MiB | Latency, CPU/heap, temp disk, tỷ lệ thành công |
| B — File lớn | 1–5 uploads cỡ 20 MiB | 413 behavior, peak memory, proxy/temp usage |
| C — Đồng thời | 50–100 uploads dưới quota | Concurrency, GC p99, busy threads, disk I/O, queue |
| D — Client chậm | Upload được throttled băng thông | Worker occupancy, timeouts, proxy buffering, cleanup |
| E — Multipart nhiều parts | Nhiều part nhỏ trong giới hạn cho phép | Parser CPU/heap, parameter/part limit |
| F — Gián đoạn | Client abort giữa chừng hoặc node drain | Temp cleanup, error logs, response/reset behavior |

Những con số chỉ minh họa. Không thử 100 uploads trên production khi chưa có budget; giảm tải thử nếu staging yếu hơn. Cần ghi **revision cấu hình**, JDK/Tomcat version, size distribution, concurrency, file system type và proxy buffering mode để so sánh được kết quả.

### 16.1. Gửi file test bằng curl

Giả sử đã có file kiểm thử `sample.bin` và endpoint được phép:

~~~bash
# Multipart upload theo contract ứng dụng.
curl --fail-with-body --show-error --silent \
  -F "file=@sample.bin" \
  https://upload.example.test/files/upload

# Raw body upload, không đi qua multipart parser.
curl --fail-with-body --show-error --silent \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @sample.bin \
  https://upload.example.test/files/raw
~~~

Các lệnh chỉ minh họa. `--fail-with-body` có mặt trong các phiên bản curl phù hợp; trên môi trường cũ, dùng cách kiểm tra HTTP status tương thích. Không in response/body chứa secret vào terminal/log công khai. Thử cả đường qua proxy và backend nội bộ chỉ khi được phép, không mở cổng backend ra Internet chỉ để kiểm chứng.

### 16.2. Thử vượt giới hạn theo policy

Để xác nhận hành vi `413`, tạo file thử **chỉ nhỉnh hơn** giới hạn đã duyệt (ví dụ 21 MiB khi API max 20 MiB), không cần gửi file nhiều GiB. Kiểm tra:

- Proxy trả response với status dự kiến.
- Backend có nhận request hay không (mục đích là phân biệt hạn mức edge/app).
- Client có đọc được response hay gặp reset, và tại sao.
- Temp files được cleanup sau failure.
- Application logs/metrics không lộ body hay credential.
- Dịch vụ không bị tăng heap/FD/GC bất thường chỉ vì request bị từ chối.

### 16.3. So sánh buffering on/off có kiểm soát

Nếu thay `proxy_request_buffering`, chỉ thay một route/canary và đo:

- Thời gian từ lúc client bắt đầu upload tới lúc backend bắt đầu đọc.
- Peak RAM và temp disk của Nginx.
- Backend connections/worker occupancy trong giai đoạn upload.
- Upload success/timeout rate dưới mạng chậm.
- Retry/failover behavior khi upstream bị lỗi.
- SLO latency và chi phí hạ tầng, không chỉ throughput.

Nếu không có lợi ích đo được, giữ thiết lập đơn giản, an toàn và phù hợp mô hình production.

## 17. Tình huống vận hành: OOM sau khi cho phép upload 50 MiB

Giả sử dịch vụ trước đây giới hạn 5 MiB, sau release mới nới lên 50 MiB. Một endpoint tiếp nhận multipart rồi gọi `part.getInputStream().readAllBytes()` để chạy parser và sau đó encode dữ liệu thành base64 trước khi gửi storage API.

Một đợt 60 users gửi file 30 MiB đồng thời gây:

~~~text
60 uploads × 30 MiB raw bytes = 1.800 MiB
+ base64 representation ≈ thêm ~33% dữ liệu trước các overhead khác
+ byte array copies, parser objects, heap của ứng dụng
+ TLS/network/Servlet buffers, GC và các dependency
~~~

Đây là **ước lượng một số phần dữ liệu**, không phải phép đo footprint chính xác. Nhưng nó chỉ ra vì sao một JVM heap nhỏ có thể OOM sau thay đổi upload limit: chính **code giữ/copy body** tạo áp lực tuyến tính theo concurrency, không phải do `maxPostSize` “làm đầy heap” theo cách trực tiếp.

Hướng xử lý:

1. **Mitigation:** giảm quota/concurrency upload, canary rollback code path mới hoặc chuyển traffic để bảo vệ các chức năng khác.
2. **Root cause:** xác nhận heap allocation/retained objects và đường gọi `readAllBytes()`/base64.
3. **Refactor:** stream body tới staging/storage với byte limit, scan/validate, tránh toàn bộ file trong memory.
4. **Dependency:** nếu storage SDK bắt buộc full byte array, lựa chọn API multipart/streaming upload khác có hỗ trợ retry và checksum phù hợp.
5. **Infrastructure:** bảo đảm proxy temp disk, Tomcat temp disk và memory/cgroup quotas đủ cho concurrency đã định.
6. **Validation:** chạy lại kiểm thử 1/20/50 MiB, đồng thời và slow-client; theo dõi peak heap/RSS/GC/temp/5xx và trải nghiệm upload.
7. **Long-term:** đặt alert theo active upload/concurrency, heap/GC và disk headroom, đi kèm user-facing upload success SLI.

Tăng `-Xmx` có thể dùng tạm trong một số trường hợp đã đánh giá nhưng không giải quyết bền vững nếu mỗi request mới vẫn được nhân thành nhiều bản sao không giới hạn.

## 18. Mẫu kiến trúc cho upload/download lớn

### 18.1. Đi qua Tomcat khi xử lý nghiệp vụ cần thiết

~~~mermaid
flowchart TD
    C[Client] --> E[Edge: auth, size, rate limits]
    E --> P[Tomcat: bounded request admission]
    P --> S[Stream + byte counter]
    S --> T[(Quarantined staging storage)]
    T --> V[Validate MIME, checksum, malware policy]
    V -->|PASS| D[(Durable object storage)]
    V -->|FAIL| R[Delete / reject + audit]
    D --> M[DB metadata commit theo business contract]
~~~

Giải pháp này cho phép ứng dụng thực thi validation/auth/workflow tập trung, nhưng Tomcat và proxy vẫn phải nhận bytes. Tránh giữ transaction JDBC trong toàn bộ thời gian client upload hoặc scan file. Nếu scan là tác vụ async, cần giữ trạng thái `PENDING_SCAN`, quyền truy cập và durability rõ ràng.

### 18.2. Tải trực tiếp tới object storage

Với tệp rất lớn, một kiến trúc khác là ứng dụng Tomcat xác thực user, tạo quyền upload có thời hạn/hạn mức, rồi để client gửi data trực tiếp tới object storage phù hợp:

~~~mermaid
flowchart LR
    U[Browser] -->|1. Xin upload permission| T[Tomcat API]
    T -->|2. Temporary authorized upload token/URL| U
    U -->|3. Upload bytes trực tiếp| O[(Object storage)]
    O -->|4. Event / status callback| W[Validation worker]
    W -->|5. Persist approved metadata| D[(Database)]
    U -->|6. Poll/confirm status| T
~~~

Ưu điểm là giảm luồng byte qua Tomcat và giảm nguy cơ saturate Connector/worker khi upload tệp lớn. Nhưng phải kiểm tra security của signed URL, giới hạn byte/type, multipart completion, checksum, ACL, expiry, orphan uploads, lifecycle policy và nguồn event đáng tin. Việc client upload xong **không** tự chứng minh file đã an toàn hoặc đã được ứng dụng chấp nhận.

Lựa chọn giữa hai mô hình dựa trên chi phí, quyền kiểm soát dữ liệu, bảo mật và SLO; không bắt buộc mọi hệ thống phải chuyển sang direct upload.

## 19. Checklist trước khi nâng body limit trong production

### A. API và lớp giới hạn

- [ ] Đã phân loại `application/json`, raw binary và multipart, xác định parser/handler tương ứng.
- [ ] Giới hạn body công khai ở proxy/ingress và vẫn có app-level size enforcement.
- [ ] Hiểu `maxPostSize`, `maxSwallowSize`, `maxSavePostSize` và header/parameter/part limits **theo đúng Tomcat version**.
- [ ] `@MultipartConfig` có `maxFileSize`, `maxRequestSize`, `fileSizeThreshold`, `location` hợp contract.
- [ ] Raw streaming có byte counter, kể cả khi thiếu `Content-Length`.
- [ ] Có hạn mức số parts, kích thước field, JSON depth, extracted archive size và file types phù hợp.

### B. Bộ nhớ, storage và concurrency

- [ ] Đã đo peak concurrent uploads, kích thước trung bình/tail và p95/p99 latency.
- [ ] Không có `readAllBytes()`/`ByteArrayOutputStream`/base64 copies không cần thiết trên đường body lớn.
- [ ] Đã lập budget heap, native/direct RSS, file descriptors và thread stacks; `-Xmx` không ăn hết cgroup memory.
- [ ] Đã phân biệt disk storage và tmpfs; temp disk có quota, inode và janitor cleanup.
- [ ] Upload concurrency, rate limits, per-user quotas, queue và retries có giới hạn.
- [ ] Không giữ JDBC connection hoặc transaction xuyên thời gian client upload.
- [ ] Có cách trả 413/429/503 phù hợp khi từ chối và thử client disconnect/retry.

### C. Proxy, response và lifecycle

- [ ] Đã kiểm chứng `client_max_body_size` và `proxy_request_buffering` ở từng route.
- [ ] Đã tính temp disk phía proxy, không chỉ Tomcat.
- [ ] Response streaming không tạo full body in-memory và hiểu thời điểm commit.
- [ ] SSE/streaming routes được cấu hình response buffering phù hợp.
- [ ] Timeouts upload/read/send và TLS/backend trust được kiểm chứng.
- [ ] File staging không phục vụ public trước validation, filename không được tin trực tiếp.
- [ ] Temp files cleanup khi thành công, lỗi, timeout, client abort và process crash.

### D. Monitoring và kiểm chứng

- [ ] Có upload success ratio, HTTP 413/5xx, request-size distribution, latency và concurrency.
- [ ] Có heap/GC, process RSS/native/direct, Tomcat busy threads/open connections.
- [ ] Có proxy + Tomcat temp disk bytes, inodes, file age và disk write latency.
- [ ] Đã thử file vượt size, rất nhiều parts nhỏ, slow client và lỗi storage.
- [ ] Đã kiểm tra từng backend/canary trước khi tăng body cap toàn cụm.
- [ ] Có rollback plan khi OOM, đầy đĩa hoặc request latency xấu đi.

## Kết luận

Với Apache Tomcat, **kích thước buffer** là chi tiết của từng tầng đọc/ghi; **giới hạn body** là chính sách cho một đường request; còn **áp lực bộ nhớ** phụ thuộc chủ yếu vào dữ liệu được giữ cùng lúc, số request đồng thời, parser/object graph và vùng memory/đĩa tạm thực sự sử dụng. `maxPostSize` không tự chặn mọi raw request body, `maxSwallowSize` không phải giới hạn upload, và `fileSizeThreshold` không phải kích thước file tối đa.

Một thiết kế hiệu quả đặt giới hạn ở edge **và** application, dùng multipart configuration đúng khi phù hợp, stream dữ liệu lớn theo chunks, giới hạn concurrency, vệ sinh temporary storage và đo cả Java heap, native memory, GC, disk, Connector và SLI của người dùng. Khi một thay đổi upload làm Tomcat OOM hoặc trả lỗi, hãy tìm **buffer nào đang giữ body, trong bao lâu, và nhân với bao nhiêu request**, thay vì chỉ tăng heap, số worker hoặc mọi giới hạn một cách đồng loạt.

