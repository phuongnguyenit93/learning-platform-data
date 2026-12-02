# Multipart upload, tệp tạm và giới hạn kích thước

HTTP multipart upload cho phép client gửi nhiều phần dữ liệu trong một request, thường gồm các trường form và một hoặc nhiều file. Trong ứng dụng Java chạy trên Tomcat, Servlet container phân tích `multipart/form-data`, áp dụng giới hạn của servlet và có thể ghi nội dung file vào vùng lưu trữ tạm trước khi ứng dụng xử lý.

Để upload an toàn trong production, cần cấu hình giới hạn ở nhiều tầng: reverse proxy hoặc API gateway, Tomcat Connector, Servlet multipart configuration và framework ứng dụng. Cũng cần quản lý thư mục tạm, quyền truy cập, dung lượng đĩa, thời gian lưu, tên file, nội dung file và cách xử lý khi upload bị hủy hoặc vượt giới hạn.

## 1. Multipart upload hoạt động như thế nào?

Trình duyệt hoặc HTTP client thường gửi file bằng phương thức `POST` với content type `multipart/form-data`. Body được chia thành nhiều part; mỗi part có boundary phân cách và header riêng. Một part có thể là trường văn bản, một part khác có thể chứa nội dung file.

Ví dụ request khái quát:

```http
POST /documents HTTP/1.1
Host: app.example.com
Content-Type: multipart/form-data; boundary=----UploadBoundary7MA4YWxk

------UploadBoundary7MA4YWxk
Content-Disposition: form-data; name="category"

invoice
------UploadBoundary7MA4YWxk
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<binary file content>
------UploadBoundary7MA4YWxk--
```

Boundary giúp parser nhận diện điểm bắt đầu và kết thúc từng part. Mỗi part có thể mang `Content-Disposition`, tên trường, tên file và content type. Các giá trị do client gửi đều là dữ liệu không đáng tin cậy: filename có thể giả mạo, content type có thể sai và nội dung thực tế có thể không phải định dạng được khai báo.

Luồng xử lý điển hình:

```mermaid
flowchart TD
    A[Client gửi multipart/form-data] --> B[Proxy / Gateway kiểm tra request]
    B --> C[Tomcat Connector nhận HTTP body]
    C --> D[Servlet multipart parser]
    D --> E{Part vượt giới hạn?}
    E -->|Có| F[Từ chối request / báo lỗi]
    E -->|Không| G[Part được giữ trong memory hoặc file tạm]
    G --> H[Ứng dụng đọc và xác thực nội dung]
    H --> I[Chuyển file tới storage chính thức]
    I --> J[Cleanup file tạm và kết thúc request]
```

Multipart parsing có thể diễn ra khi ứng dụng gọi `getParts()`/`getPart()` hoặc khi framework truy cập dữ liệu multipart. Tùy cấu hình, một phần dữ liệu được giữ trong bộ nhớ và phần khác được ghi vào file tạm. Vì vậy, việc nhận request không có nghĩa file đã được lưu an toàn vào nơi lưu trữ chính thức.

## 2. Cấu hình multipart ở Servlet API

Servlet API cung cấp `@MultipartConfig` hoặc phần tử `<multipart-config>` trong `web.xml` để cấu hình multipart cho servlet. Bốn thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| `location` | Thư mục dùng để lưu file tạm khi container cần ghi part ra đĩa |
| `maxFileSize` | Kích thước tối đa của một file part, tính bằng byte |
| `maxRequestSize` | Kích thước tối đa của toàn bộ multipart request, tính bằng byte |
| `fileSizeThreshold` | Ngưỡng kích thước part trước khi container chuyển từ bộ nhớ sang vùng lưu tạm, tính bằng byte |

Ví dụ dùng annotation:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/documents")
@MultipartConfig(
    location = "/var/lib/myapp/upload-tmp",
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024
)
public class DocumentUploadServlet extends HttpServlet {
    // Xử lý multipart request
}
```

Trong ví dụ:

- Một file tối đa 20 MiB.
- Tổng request multipart tối đa 25 MiB, bao gồm các part và overhead của multipart.
- Part nhỏ hơn ngưỡng 1 MiB có thể được giữ trong bộ nhớ; part lớn hơn ngưỡng được ghi vào vùng tạm theo cơ chế container.
- File tạm được đặt trong thư mục chỉ định nếu container cần lưu ra đĩa.

Các giá trị trên chỉ minh họa. Cần tính đến nhiều file trong cùng request, trường metadata, boundary và header. Nếu cho phép 3 file mỗi file 20 MiB, `maxRequestSize` phải đủ lớn cho tổng kích thước hợp lệ cộng overhead; không thể đặt tổng request 25 MiB rồi mong nhận đủ 3 file 20 MiB.

### 2.1. Cấu hình trong `web.xml`

Nếu không dùng annotation, có thể khai báo multipart config trong deployment descriptor:

```xml
<servlet>
    <servlet-name>documentUpload</servlet-name>
    <servlet-class>com.example.DocumentUploadServlet</servlet-class>
    <multipart-config>
        <location>/var/lib/myapp/upload-tmp</location>
        <max-file-size>20971520</max-file-size>
        <max-request-size>26214400</max-request-size>
        <file-size-threshold>1048576</file-size-threshold>
    </multipart-config>
</servlet>

<servlet-mapping>
    <servlet-name>documentUpload</servlet-name>
    <url-pattern>/documents</url-pattern>
</servlet-mapping>
```

Chỉ định multipart config cho servlet có trách nhiệm xử lý multipart. Việc cấu hình ở servlet khác không tự động áp dụng cho mọi endpoint trong ứng dụng. Nếu dùng annotation và `web.xml`, hãy xác định nguồn cấu hình đang có hiệu lực và tránh tạo hai cấu hình mâu thuẫn.

## 3. Đọc part bằng Servlet API

Sau khi servlet được cấu hình multipart, ứng dụng có thể đọc các part bằng `getPart()` hoặc `getParts()`.

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;

public class DocumentUploadServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws ServletException, IOException {

        Part filePart = request.getPart("file");
        if (filePart == null || filePart.getSize() == 0) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                    "File is required");
            return;
        }

        try (InputStream input = filePart.getInputStream()) {
            // Validate and transfer the stream to controlled storage.
            // Do not trust getSubmittedFileName() as a storage path.
        }

        response.setStatus(HttpServletResponse.SC_CREATED);
    }
}
```

`Part.getSubmittedFileName()` trả về tên file client khai báo. Không dùng trực tiếp tên đó để tạo đường dẫn lưu trữ vì có thể chứa path traversal, ký tự điều khiển, tên trùng hoặc ký tự đặc biệt. Hãy tạo storage key do server kiểm soát và lưu tên gốc như metadata đã được làm sạch nếu nghiệp vụ cần hiển thị.

`Part.write()` có thể ghi nội dung part ra file, nhưng cần hiểu đường dẫn đích và hành vi của container khi part đang nằm trong vùng tạm. Khi cần kiểm soát rõ ràng, có thể đọc stream và chuyển tới storage đã được thiết kế, đồng thời xử lý lỗi và cleanup.

## 4. Vùng lưu trữ tạm và `fileSizeThreshold`

Multipart parser cần một nơi giữ nội dung part trong quá trình request được xử lý. Tùy `fileSizeThreshold`, part có thể ở trong memory hoặc được ghi ra file tạm.

- `fileSizeThreshold = 0`: container có thể ghi part ra disk ngay thay vì giữ nội dung part trong memory.
- Ngưỡng lớn hơn 0: part nhỏ có thể được giữ trong memory cho tới ngưỡng; part lớn hơn được lưu tạm trên disk.
- `location`: xác định thư mục tạm khi container ghi part ra file. Nếu không chỉ định, container dùng vị trí tạm do Servlet container cung cấp.

Không nên giả định file tạm luôn nằm ở một đường dẫn cố định như `CATALINA_BASE/temp`. Vị trí thực tế phụ thuộc `location`, cấu hình Context và cách container cung cấp temporary directory. Hãy cấu hình rõ thư mục cho ứng dụng cần kiểm soát dung lượng và quyền truy cập, rồi xác minh trên đúng phiên bản Tomcat.

### 4.1. Chọn thư mục tạm

Thư mục tạm nên:

- Nằm trên filesystem có quota hoặc giới hạn dung lượng phù hợp.
- Chỉ cho tài khoản chạy Tomcat đọc/ghi, hạn chế quyền của user khác.
- Không được expose trực tiếp qua static web resource hoặc reverse proxy.
- Có đủ dung lượng cho nhiều upload đồng thời và file tạm chưa cleanup.
- Có chính sách giám sát disk usage và dọn dẹp file mồ côi sau crash.
- Được đặt ngoài thư mục deploy artifact để tránh bị đóng gói hoặc phục vụ nhầm.

Ví dụ chuẩn bị thư mục trên Linux:

```bash
sudo install -d -o tomcat -g tomcat -m 0700 /var/lib/myapp/upload-tmp
```

Lệnh minh họa giả định service chạy dưới user/group `tomcat`. Hãy dùng đúng tài khoản và quyền filesystem của môi trường thực tế. Trên Windows, ACL của thư mục cần giới hạn quyền cho tài khoản Windows Service đang chạy Tomcat.

### 4.2. Ước lượng dung lượng tạm

Dung lượng cần thiết phụ thuộc số upload đồng thời, kích thước request, thời gian xử lý và việc ứng dụng có sao chép file tạm sang vùng khác hay không.

Một ước lượng đơn giản:

\[
Disk_{temp} \approx ConcurrentUploads \times AvgTempBytes
\]

Ví dụ 20 upload đồng thời, mỗi upload tạo trung bình 15 MiB file tạm:

\[
20 \times 15\ MiB = 300\ MiB
\]

Đây mới là dung lượng cho phần dữ liệu tạm trung bình. Cần thêm headroom cho burst, file lớn, upload bị treo, request bị hủy và file mồ côi sau sự cố. Nếu ứng dụng đồng thời giữ bản copy trong vùng quarantine hoặc staging, tính cả các bản sao đó.

## 5. Giới hạn kích thước ở nhiều tầng

Một upload đi qua nhiều thành phần, mỗi thành phần có giới hạn riêng. Request chỉ thành công khi không vi phạm bất kỳ giới hạn bắt buộc nào.

```mermaid
flowchart LR
    CLIENT[Client] --> PROXY[Proxy / Gateway limit]
    PROXY --> CONNECTOR[Tomcat Connector]
    CONNECTOR --> SERVLET[Servlet multipart limits]
    SERVLET --> FRAMEWORK[Framework limits]
    FRAMEWORK --> APP[Application validation]
    APP --> STORAGE[Storage quota]
```

| Tầng | Ví dụ giới hạn | Vai trò |
|---|---|---|
| Client | Giới hạn form hoặc SDK | Hạn chế dữ liệu trước khi gửi, nhưng không phải ranh giới bảo mật |
| Reverse proxy / ingress | Nginx `client_max_body_size`, gateway body limit | Chặn request lớn trước khi tới Tomcat |
| Tomcat Connector | `maxPostSize`, `maxSwallowSize`, giới hạn số parameter/part tùy phiên bản | Kiểm soát việc parse parameter và xử lý body khi request bị từ chối |
| Servlet multipart | `maxFileSize`, `maxRequestSize`, `fileSizeThreshold` | Giới hạn file part, tổng multipart request và ngưỡng lưu tạm |
| Framework | Ví dụ Spring Boot `spring.servlet.multipart.*` | Cấu hình multipart resolver/Servlet registration cho ứng dụng |
| Application | Loại file, quota người dùng, tenant và nghiệp vụ | Kiểm tra nội dung và quyền upload |
| Storage | Quota bucket, filesystem hoặc object store | Giới hạn dung lượng lưu trữ chính thức |

Không nên chỉ cấu hình một tầng. Nếu proxy cho phép 100 MiB nhưng Servlet chỉ nhận 20 MiB, proxy có thể đã buffer một request lớn trước khi Tomcat từ chối. Ngược lại, nếu proxy giới hạn 10 MiB nhưng ứng dụng cho phép 20 MiB, client vẫn bị proxy chặn trước.

## 6. Hiểu đúng `maxPostSize` của Tomcat

`maxPostSize` là thuộc tính Connector liên quan đến lượng dữ liệu POST được Tomcat parse thành request parameters trong các trường hợp như `application/x-www-form-urlencoded` và `multipart/form-data`. Nó không phải giới hạn tổng quát cho mọi byte của mọi HTTP request body.

Điểm này thường gây nhầm lẫn: đặt `maxPostSize="52428800"` không thay thế cho `maxFileSize` và `maxRequestSize` của Servlet multipart config. Các giới hạn Servlet vẫn cần được cấu hình theo yêu cầu upload.

Ví dụ Connector:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxPostSize="52428800"
           maxSwallowSize="2097152" />
```

Các con số chỉ minh họa và cần kiểm tra theo phiên bản. Không đặt `maxPostSize` thành giá trị rất lớn hoặc không giới hạn mà không đánh giá nguy cơ request chứa quá nhiều parameter/part và chi phí parse.

`maxSwallowSize` là giới hạn lượng body Tomcat sẽ đọc bỏ (swallow) sau khi Tomcat quyết định từ chối request hoặc không tiếp tục xử lý body. Tham số này không phải giới hạn kích thước upload được chấp nhận. Nếu body còn lại lớn hơn mức Tomcat sẵn sàng swallow, kết nối có thể bị đóng hoặc client có thể không nhận được response lỗi theo cách mong muốn. Cần cân nhắc trải nghiệm client, keep-alive và bảo vệ tài nguyên khi chọn giá trị.

Một số phiên bản Tomcat có thêm giới hạn số part và kích thước header của part, ví dụ `maxPartCount` và `maxPartHeaderSize`. Các giới hạn này giúp giảm nguy cơ request multipart có số lượng part quá lớn hoặc header bất thường. Tên thuộc tính, mặc định và phiên bản hỗ trợ thay đổi theo release; kiểm tra tài liệu Connector đúng phiên bản trước khi cấu hình.

## 7. Giới hạn multipart trong Spring Boot

Với Spring Boot dùng embedded Tomcat và `spring-boot-starter-web`, có thể cấu hình multipart qua `application.yml`:

```yaml
spring:
  servlet:
    multipart:
      enabled: true
      location: /var/lib/myapp/upload-tmp
      max-file-size: 20MB
      max-request-size: 25MB
      file-size-threshold: 1MB
```

Các thuộc tính thường dùng:

- `enabled`: bật hoặc tắt hỗ trợ multipart tự động.
- `location`: thư mục tạm cho multipart.
- `max-file-size`: giới hạn kích thước một file.
- `max-request-size`: giới hạn tổng multipart request.
- `file-size-threshold`: ngưỡng trước khi part được ghi ra disk.

Spring Boot ánh xạ cấu hình này vào Servlet multipart configuration và cơ chế xử lý multipart của Spring. Tên property và giá trị mặc định có thể khác theo phiên bản; hãy kiểm tra metadata/documentation của đúng Spring Boot release. Nếu ứng dụng tự đăng ký `MultipartConfigElement`, `MultipartResolver` hoặc cấu hình servlet tùy biến, cần xác định cấu hình nào thực sự được áp dụng.

Ví dụ controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
public class DocumentController {

    @PostMapping("/documents")
    public ResponseEntity<String> upload(
            @RequestParam("file") MultipartFile file) {

        if (file.isEmpty()) {
            return ResponseEntity.badRequest().body("File is empty");
        }

        // Validate content and transfer to controlled storage.
        return ResponseEntity.status(HttpStatus.CREATED)
                .body("Upload accepted");
    }
}
```

`MultipartFile` là abstraction của Spring. Không nên giả định `getBytes()` luôn phù hợp với file lớn vì nó có thể tạo thêm một mảng byte trong heap. Với file lớn, ưu tiên stream hoặc chuyển file tới storage theo cơ chế phù hợp để tránh nhân đôi bộ nhớ.

## 8. Giới hạn ở reverse proxy và gateway

Proxy thường là tầng đầu tiên có thể từ chối body lớn. Ví dụ Nginx:

```nginx
server {
    client_max_body_size 25m;

    location /documents {
        proxy_pass http://tomcat_backend;
    }
}
```

Nếu request vượt `client_max_body_size`, Nginx thường trả HTTP 413 trước khi request đến Tomcat. Một số proxy có thể buffer body vào thư mục tạm trước khi chuyển tiếp; do đó phải quản lý cả dung lượng temp của proxy và temp của Tomcat.

Khi dùng ingress hoặc API gateway, giới hạn body có thể được cấu hình qua policy, annotation hoặc route configuration. Không có một tên property chung cho mọi sản phẩm; cần kiểm tra đúng gateway đang chạy.

Nếu proxy buffer request, việc Tomcat từ chối multipart không có nghĩa proxy chưa tiêu tốn disk hoặc network. Nếu proxy stream request trực tiếp, backpressure và cách xử lý client disconnect có thể khác. Hãy kiểm thử với file lớn và upload bị hủy để xác nhận hành vi thực tế.

## 9. Xử lý lỗi vượt giới hạn

Khi file hoặc request vượt giới hạn, lỗi có thể xuất hiện ở proxy, Connector, Servlet container hoặc framework. Tùy tầng và thời điểm phát hiện, client có thể nhận HTTP 413, 400 hoặc response lỗi do ứng dụng ánh xạ; một số trường hợp kết nối bị đóng trước khi response hoàn chỉnh.

Trong ứng dụng Servlet, việc gọi `getPart()` hoặc `getParts()` có thể ném exception nếu multipart request vượt giới hạn. Trong Spring, có thể gặp `MaxUploadSizeExceededException` hoặc exception liên quan đến multipart parsing. Không nên phụ thuộc vào một exception duy nhất cho mọi phiên bản và mọi tầng.

Ứng dụng nên ánh xạ lỗi theo cách nhất quán:

- Trả thông báo rõ rằng file hoặc request vượt giới hạn cho phép.
- Không trả stack trace, đường dẫn tạm hoặc thông tin filesystem cho client.
- Ghi log kích thước, endpoint, correlation ID và tầng phát hiện lỗi; tránh log nội dung file hoặc dữ liệu nhạy cảm.
- Không ghi nhận upload thành công nếu file chưa được chuyển tới storage chính thức và xác minh hoàn tất.
- Dọn file tạm nếu ứng dụng đã tạo tài nguyên trước khi lỗi xảy ra.

Ví dụ xử lý trong Spring:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
public class UploadExceptionHandler {

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<String> handleTooLarge(
            MaxUploadSizeExceededException exception) {
        return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
                .body("Uploaded content exceeds the allowed size");
    }
}
```

Exception cụ thể có thể khác khi lỗi phát sinh trước khi Spring nhận được request. Cần kiểm thử response qua toàn bộ đường đi client → proxy → Tomcat → application.

## 10. An toàn khi xử lý tên file và nội dung

Upload file là đầu vào không đáng tin cậy. Giới hạn kích thước chỉ bảo vệ một phần tài nguyên, không chứng minh file an toàn.

Các nguyên tắc cần áp dụng:

1. Không dùng tên file client gửi làm tên đường dẫn lưu trực tiếp.
2. Tạo storage key ngẫu nhiên hoặc định danh do server quản lý.
3. Chuẩn hóa và kiểm tra tên hiển thị; loại bỏ path separator, ký tự điều khiển và tên đặc biệt.
4. Không tin `Content-Type` do client gửi; kiểm tra chữ ký định dạng (magic bytes) hoặc parse bằng thư viện phù hợp.
5. Giới hạn extension và loại nội dung theo nghiệp vụ, nhưng không dựa riêng vào extension.
6. Lưu file ngoài web root, không cho phép thực thi trực tiếp.
7. Quét malware hoặc xử lý quarantine theo yêu cầu bảo mật.
8. Áp dụng quota theo user/tenant và giới hạn số upload đồng thời.
9. Bảo vệ endpoint bằng authentication, authorization, CSRF policy phù hợp và rate limit.
10. Không mở file vừa upload cho người dùng khác trước khi hoàn tất validation và scanning.

Nếu ứng dụng cho phép archive như ZIP, cần chống zip bomb, path traversal bên trong archive, số lượng entry quá lớn và tổng kích thước sau giải nén vượt giới hạn. Giới hạn upload ban đầu không ngăn được file nén nhỏ tạo ra lượng dữ liệu giải nén rất lớn.

## 11. Chuyển file từ vùng tạm sang storage chính thức

File tạm chỉ phục vụ giai đoạn nhận và parse request. Sau khi xác thực nội dung, ứng dụng nên chuyển file tới storage chính thức như filesystem riêng, object storage hoặc dịch vụ quản lý tài liệu.

Một quy trình có thể gồm:

1. Nhận multipart part và xác nhận kích thước thực tế.
2. Sinh storage key do server quản lý.
3. Ghi vào vùng quarantine hoặc staging không public.
4. Kiểm tra định dạng, checksum, malware và quyền nghiệp vụ.
5. Chuyển hoặc promote sang vùng chính thức.
6. Ghi metadata vào database theo transaction phù hợp.
7. Xóa file tạm và dọn bản staging khi thành công hoặc thất bại.

Không nên ghi metadata trạng thái “AVAILABLE” trước khi object đã được lưu hoàn chỉnh. Nếu storage và database không cùng một transaction, cần thiết kế trạng thái trung gian, retry hoặc reconciliation để xử lý trường hợp một bên thành công còn bên kia thất bại.

Đối với object storage, có thể cân nhắc upload trực tiếp bằng signed URL nếu kiến trúc cho phép. Cách này giảm tải băng thông và disk tạm trên Tomcat, nhưng cần giới hạn kích thước, content type, thời hạn URL, quyền ghi và xác minh object sau upload.

## 12. Cleanup và vòng đời file tạm

Servlet container quản lý các file tạm tạo ra trong quá trình multipart parsing và có trách nhiệm dọn dẹp theo vòng đời request/part. Ứng dụng không nên giả định file tạm sẽ tồn tại sau khi request hoàn tất hoặc sau khi gọi cleanup.

Các lưu ý:

- Nếu dùng `Part.getInputStream()`, đóng stream sau khi đọc.
- Nếu dùng `Part.write()`, kiểm tra đường dẫn và semantics của container; không coi file tạm là storage bền vững.
- Với Spring `MultipartFile`, không giữ tham chiếu hoặc đường dẫn tạm để xử lý sau request nếu framework/container có thể cleanup khi request kết thúc.
- Nếu cần xử lý nền, hãy chuyển file sang storage bền vững trước, sau đó gửi storage key cho worker.
- Có job dọn file mồ côi ở vùng staging/quarantine với tiêu chí tuổi, trạng thái và quyền rõ ràng.
- Không xóa đệ quy thư mục temp của Tomcat khi instance đang chạy.

Nếu tiến trình bị kill, máy mất điện hoặc filesystem lỗi, file tạm có thể không được dọn như đường đi bình thường. Cần giám sát dung lượng và có quy trình dọn orphan file an toàn, tránh xóa file đang được request khác sử dụng.

## 13. Upload lớn và xử lý streaming

Với file lớn, tránh đọc toàn bộ nội dung vào heap bằng `getBytes()` hoặc copy nhiều lần giữa các mảng byte. Dùng stream hoặc cơ chế upload trực tiếp tới storage để giảm áp lực heap.

Tuy nhiên, streaming ở controller không có nghĩa toàn bộ đường đi đều streaming. Multipart parser có thể đã buffer hoặc ghi part ra file tạm trước khi controller nhận được `MultipartFile`/`Part`. Proxy cũng có thể buffer request. Hãy kiểm tra behavior của từng tầng.

Với upload rất lớn hoặc kéo dài:

- Đặt request timeout và idle timeout phù hợp.
- Có thể dùng chunked/resumable upload với upload ID và checksum từng chunk.
- Lưu trạng thái upload ngoài JVM để có thể tiếp tục sau restart.
- Giới hạn tổng dung lượng, số chunk, thời gian sống upload session và số upload đồng thời.
- Chỉ ghép chunk sau khi xác minh thứ tự, checksum và quyền sở hữu upload ID.
- Thiết kế xử lý client disconnect và cleanup các chunk chưa hoàn tất.

## 14. Tính toán và lựa chọn giới hạn

Giới hạn cần được chọn từ yêu cầu nghiệp vụ và ngân sách tài nguyên. Một ví dụ thiết kế:

| Yêu cầu | Giá trị minh họa |
|---|---:|
| Kích thước tối đa một file | 20 MiB |
| Số file tối đa trong một request | 3 |
| Tổng request tối đa | 65 MiB |
| Threshold lưu tạm | 1 MiB |
| Số upload đồng thời mục tiêu | 10 |
| Dung lượng temp tối thiểu theo file tối đa | khoảng 650 MiB cộng headroom |

Tổng request 65 MiB cho phép khoảng 60 MiB dữ liệu file cộng phần metadata và multipart overhead. Dung lượng temp ước tính giả định mỗi request đồng thời có thể đạt giới hạn; cần thêm headroom cho file staging, upload chậm và cleanup trễ.

Các giới hạn phải tương thích:

\[
ProxyLimit \ge ServletMaxRequestSize
\]

Điều này thường giúp tầng ứng dụng nhận được request hợp lệ theo chính sách đã thiết kế, nhưng proxy vẫn nên có giới hạn riêng để bảo vệ hạ tầng. Connector `maxPostSize` phải đủ cho cách Tomcat parse form/multipart parameters theo phiên bản và nhu cầu, song không được dùng thay cho Servlet max request size. Storage quota phải đủ cho dữ liệu được giữ sau upload và thời gian lưu theo nghiệp vụ.

Không nên đặt mọi giới hạn thành “unlimited”. Một request multipart có thể chứa hàng nghìn part nhỏ, header lớn hoặc file lớn gây tiêu tốn CPU, memory, disk và thời gian xử lý ngay cả khi không vượt một giới hạn đơn lẻ.

## 15. Giám sát và xử lý sự cố upload

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Upload request count | Số request upload theo endpoint và tenant |
| Upload bytes | Lượng dữ liệu nhận theo thời gian |
| Rejected upload count | Số request bị từ chối do vượt giới hạn hoặc validation |
| Upload duration | Thời gian nhận, parse, scan và chuyển storage |
| Temp directory usage | Dung lượng và inode đang sử dụng |
| Temp file age/count | File tạm tồn tại lâu hoặc tăng bất thường |
| Storage failure rate | Lỗi ghi object/filesystem/database metadata |
| Concurrent uploads | Số upload đồng thời và áp lực lên thread/disk/network |

Không ghi filename, token, nội dung file hoặc thông tin cá nhân nhạy cảm vào metric label. Dùng correlation ID để liên kết log giữa proxy, Tomcat và ứng dụng.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Client nhận HTTP 413 trước khi vào ứng dụng | Proxy/gateway body limit | Kiểm tra access/error log của proxy và route policy |
| Upload bị từ chối khi gọi `getPart()` | `maxFileSize`, `maxRequestSize` hoặc giới hạn Tomcat multipart | Kiểm tra Servlet multipart config và Connector |
| Disk temp đầy | Upload đồng thời cao, file lớn, cleanup trễ hoặc orphan file | Kiểm tra `location`, quota, file age và process đang sử dụng |
| Heap tăng mạnh khi upload | Threshold cao, dùng `getBytes()`, copy file nhiều lần | Kiểm tra heap, multipart parser và cách đọc stream |
| File tạm mất sau khi request kết thúc | Ứng dụng giữ đường dẫn tạm để xử lý nền | Chuyển file sang storage bền vững trước khi kết thúc request |
| Request lỗi sau khi proxy buffer hoàn tất | Proxy đã nhận body nhưng Tomcat/Servlet từ chối | Đối chiếu giới hạn và log của từng tầng |
| Upload thành công nhưng file không có trong storage | Ghi metadata trước, lỗi khi chuyển object hoặc cleanup sai | Kiểm tra trạng thái giao dịch, storage key và retry/reconciliation |
| Upload bị treo lâu | Client gửi chậm, proxy timeout, disk I/O hoặc scan chậm | Kiểm tra request duration, network, temp disk và scanner |

## 16. Checklist production

- Xác định kích thước tối đa của một file, tổng request và số part.
- Cấu hình Servlet multipart (`maxFileSize`, `maxRequestSize`, `fileSizeThreshold`, `location`) phù hợp.
- Cấu hình proxy/gateway body limit và timeout tương thích.
- Hiểu đúng `maxPostSize` và `maxSwallowSize`; không dùng chúng thay Servlet multipart limit.
- Kiểm tra các giới hạn part/header được hỗ trợ trong phiên bản Tomcat đang chạy.
- Đặt temp directory trên filesystem có quota, quyền tối thiểu và monitoring.
- Không lưu file upload trực tiếp dưới web root.
- Không tin filename, content type hoặc extension từ client.
- Dùng storage key do server sinh, validate nội dung và quarantine/scanning khi cần.
- Không dùng `getBytes()` cho file lớn nếu có thể stream.
- Chuyển file sang storage bền vững trước khi xử lý nền hoặc kết thúc request.
- Dọn file tạm và orphan file bằng quy trình an toàn.
- Kiểm thử upload đúng giới hạn, vượt giới hạn, nhiều file, client disconnect và disk full.
- Theo dõi dung lượng temp, upload duration, reject rate và lỗi storage.

## 17. Tự kiểm tra kiến thức

1. Multipart request được chia thành các part như thế nào và mỗi part có thể chứa dữ liệu gì?
2. Phân biệt `maxFileSize`, `maxRequestSize` và `fileSizeThreshold`.
3. Vì sao `maxPostSize` không thay thế cho Servlet multipart limits?
4. `maxSwallowSize` điều khiển hành vi nào khi Tomcat từ chối request?
5. Vì sao không nên lưu `getSubmittedFileName()` trực tiếp thành đường dẫn trên filesystem?
6. Nếu upload được xử lý nền sau khi HTTP request kết thúc, cần làm gì với file tạm?
7. Một request có ba file, mỗi file 20 MiB. Vì sao `maxRequestSize` phải lớn hơn 20 MiB?
8. Những tầng nào cần kiểm tra khi client nhận HTTP 413?
9. Vì sao streaming trong controller chưa chắc có nghĩa proxy và multipart parser không buffer file?
10. Thiết kế cleanup cho file tạm còn sót sau khi Tomcat bị kill đột ngột.

## 18. Kết luận

Multipart upload đi qua proxy, Tomcat Connector, Servlet multipart parser và logic ứng dụng. `maxFileSize`, `maxRequestSize` và `fileSizeThreshold` điều khiển cách Servlet xử lý file và request; `location` xác định vùng lưu tạm. Các giới hạn của proxy, Connector và storage có vai trò riêng, vì vậy cần cấu hình nhất quán và hiểu đúng ý nghĩa của `maxPostSize` cùng `maxSwallowSize`. Trong production, hãy bảo vệ temp directory, kiểm tra nội dung và tên file, chuyển dữ liệu sang storage bền vững trước khi xử lý nền, cleanup mọi tài nguyên và giám sát dung lượng để upload lớn không làm cạn heap hoặc filesystem của Tomcat.
