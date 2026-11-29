# Giới hạn kích thước request, upload và tài nguyên tiêu thụ

Ứng dụng Java chạy trên Apache Tomcat thường nhận dữ liệu từ client qua URL, header, form, JSON body và multipart upload. Nếu không đặt các giới hạn thích hợp, một client có thể gửi request quá lớn, quá nhiều tham số, quá nhiều part, tải file liên tục hoặc mở nhiều kết nối rất chậm. Hậu quả không chỉ là lỗi HTTP mà còn có thể là **cạn heap, đầy ổ đĩa tạm, chiếm worker thread, tăng latency hoặc gián đoạn các ứng dụng khác** dùng chung Tomcat.

Ngược lại, siết giới hạn không đúng cũng gây lỗi nghiệp vụ: file hợp lệ nhận 413, form nhiều trường bị bỏ tham số, request JSON bị proxy chặn trước khi vào Servlet, hoặc trình duyệt không nhìn thấy thông báo lỗi khi Tomcat đóng kết nối lúc chưa đọc hết upload.

Bài học thuộc chương **Bảo vệ máy chủ** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Mục tiêu là thiết kế chính sách giới hạn từ **edge/proxy → Tomcat Connector → Servlet/multipart parser → ứng dụng → bộ nhớ/đĩa và downstream**, rồi kiểm chứng nó bằng request thực, logs và metrics. Tên thuộc tính cùng giới hạn mặc định có thể thay đổi giữa các nhánh và bản vá Tomcat; các cấu hình dưới đây là ví dụ có chủ đích, cần đối chiếu tài liệu đúng phiên bản.

## 1. Mô hình đe dọa và ranh giới xử lý

Một request lớn tiêu thụ tài nguyên ở nhiều tầng, đôi khi **trước khi code ứng dụng có cơ hội kiểm tra dữ liệu**:

~~~mermaid
flowchart TD
    C["Client / script / browser"] --> E["CDN, WAF, rate limit"]
    E --> P["Reverse proxy / ingress"]
    P --> T["Tomcat Connector và Coyote"]
    T --> M["Catalina Host, Context, Filter"]
    M --> S["Servlet parser / MultipartConfig"]
    S --> A["Application validation"]
    A --> D["Storage / database / service"]
    T -.-> N["Socket, buffers, worker threads"]
    S -.-> R["RAM / temp files / file descriptors"]
    A -.-> W["CPU, scan, quotas, downstream"]
~~~

Mỗi lớp nên có trách nhiệm rõ ràng:

1. **Edge/WAF** giới hạn request thô, tần suất và nguồn truy cập không đáng tin.
2. **Reverse proxy** chặn body quá lớn và slow clients càng sớm càng tốt, theo loại route.
3. **Connector** giới hạn request line/headers, số tham số, một số hành vi parse/swallow body và tài nguyên kết nối.
4. **Servlet multipart parser** giới hạn file, tổng multipart request và ngưỡng ghi file tạm.
5. **Application** kiểm tra loại file, nghiệp vụ, owner, tổng quota, số lần upload và quyền truy cập.
6. **Storage/OS** hạn chế dung lượng, inodes, quyền file, số tiến trình/file descriptor và tài nguyên container.

Đây là chiến lược **defense in depth**. Một thiết lập maxPostSize trên Connector không thay thế được giới hạn JSON body, quota lưu trữ hay thời gian xử lý. Tương tự, một giới hạn proxy không đủ nếu kẻ tấn công có đường kết nối trực tiếp tới backend.

## 2. Những đại lượng phải giới hạn riêng

| Đại lượng | Ví dụ | Vì sao cần tách biệt? |
|---|---|---|
| Request line/URL | URL có query dài | Không đồng nhất với kích thước body |
| Tổng request headers | Cookie hoặc Authorization rất dài | Có thể làm đầy buffer/tràn giới hạn parse trước Servlet |
| Số lượng header | Hàng nghìn header nhỏ | Tổng byte nhỏ không đồng nghĩa chi phí parse thấp |
| Số lượng parameter | Nhiều key/value trong query/form | Mỗi parameter có chi phí bộ nhớ/CPU |
| Kích thước form được parse thành parameter | application/x-www-form-urlencoded | Chịu cơ chế maxPostSize; không phải mọi body |
| Tổng request body | JSON, binary, multipart | Cần limit từ proxy hoặc code streaming theo kiểu body |
| Kích thước một file upload | File 10 MiB | Không đồng nghĩa tổng multipart request |
| Số part và header của part | Nhiều file/field nhỏ | Có thể làm tăng metadata và bộ nhớ dù mỗi file nhỏ |
| Số request/kết nối đồng thời | 500 upload cùng lúc | Quyết định tổng RAM, disk I/O và thread/connection |
| Tốc độ/độ dài upload | Client gửi chậm, kéo dài nhiều phút | Chiếm socket, buffer và tài nguyên trung gian |
| Dung lượng lưu trữ lâu dài | Một user upload 1.000 file | Giới hạn theo request không ngăn disk đầy tích lũy |
| Kích thước sau xử lý | File nén giải ra lớn | Byte mạng nhỏ có thể gây khuếch đại CPU/RAM/disk |

**MiB và MB không giống nhau:** 1 MiB bằng 1.048.576 byte, còn 1 MB thập phân bằng 1.000.000 byte. Các thuộc tính Tomcat thường nhận giá trị **byte**, trong khi reverse proxy có thể dùng hậu tố kích thước như m. Khi kiểm thử sát ngưỡng, hãy tính rõ đơn vị và phần overhead của multipart boundary/header.

### Xác định chính sách từ nhu cầu thực

Giả sử endpoint /orders/upload cho phép **một file tối đa 10 MiB**, metadata nhỏ và tổng request khoảng 12 MiB. Không vì yêu cầu này mà cho phép mọi route nhận body 100 MiB. Các route JSON thông thường có thể cần mức nhỏ hơn nhiều, còn route import dữ liệu có thể yêu cầu giới hạn riêng.

Một chính sách tốt nêu đồng thời: mức tối đa, phương thức/URL áp dụng, ai thực thi, status/body khi từ chối, timeout, quota người dùng và phép thử nghiệm thu. Thường **không có một con số duy nhất áp dụng cho mọi tầng**.

## 3. Các giới hạn quan trọng ở Tomcat HTTP Connector

Trong server.xml, Connector HTTP/1.1 hoặc Connector phục vụ HTTP/2 có nhiều cấu hình liên quan đến kích thước và tài nguyên. Chú ý phạm vi:

| Thuộc tính tiêu biểu | Chức năng | Không nên hiểu nhầm là |
|---|---|---|
| maxHttpRequestHeaderSize | Giới hạn số byte của request line và headers theo implementation | Giới hạn JSON body hoặc multipart file |
| maxParameterCount | Giới hạn số parameter mà Tomcat parse, từ query và một số loại request body | Tổng số key trong mọi JSON object |
| maxPostSize | Giới hạn byte POST body được xử lý **khi Tomcat chuyển dữ liệu thành request parameters** | Giới hạn byte chung cho mọi POST/PUT/JSON/binary upload |
| maxSwallowSize | Giới hạn lượng body Tomcat có thể đọc bỏ sau khi xử lý upload bị hủy hoặc từ chối | Giới hạn được phép upload hoặc toàn bộ request body |
| maxConnections | Giới hạn số connection đồng thời được Connector chấp nhận theo protocol/implementation | Số request đang chạy đồng thời trong mọi trường hợp |
| acceptCount | Kích thước hàng đợi chờ khi đã đạt khả năng nhận connection theo cấu hình | Hàng đợi nghiệp vụ không giới hạn |
| maxThreads | Giới hạn thread xử lý trong cấu hình Connector sử dụng thread pool nội bộ | Giới hạn bộ nhớ hoặc request body |
| connectionTimeout | Thời gian timeout liên quan đến việc nhận dữ liệu ở connection | Deadline tuyệt đối cho toàn bộ upload |
| keepAliveTimeout / maxKeepAliveRequests | Giới hạn thời gian hoặc số request tái sử dụng connection | Chống được mọi kiểu slowloris hoặc overload |

Ví dụ **minh họa** cho một Connector HTTP nội bộ sau proxy:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           address="127.0.0.1"
           maxHttpRequestHeaderSize="16384"
           maxParameterCount="1000"
           maxPostSize="2097152"
           maxSwallowSize="2097152"
           maxConnections="2000"
           acceptCount="100"
           maxThreads="150"
           connectionTimeout="20000"
           keepAliveTimeout="15000" />
~~~

Trong ví dụ, maxPostSize là 2 MiB cho phạm vi parser tham số; nó **không** đồng nghĩa request upload multipart file 10 MiB luôn bị Tomcat từ chối. maxHttpRequestHeaderSize là 16 KiB cho request header/request line, không phải body. Địa chỉ 127.0.0.1 chỉ hợp lý khi proxy và Tomcat cùng host; trong mô hình container hoặc proxy khác máy, phải bind interface nội bộ phù hợp và dùng firewall/network policy để chặn truy cập trực tiếp từ Internet.

Nếu Tomcat dùng **Executor** riêng, các thuộc tính thread pool trên Connector có thể không còn quyết định số worker thread theo cách thông thường; phải kiểm tra Executor và protocol handler đang sử dụng. Các giới hạn concurrency cũng có ý nghĩa khác giữa HTTP/1.1 và HTTP/2 multiplexing.

### Lưu ý về giá trị mặc định

Không nên đưa các giá trị mặc định đọc từ một bài viết cũ vào vận hành mà không kiểm tra bản vá Tomcat. Một số giới hạn parser, multipart và HTTP/2 đã thay đổi ở các bản cập nhật bảo mật. Khi đặt giá trị, xác nhận **thuộc tính có được hỗ trợ** trên nhánh Tomcat đang chạy, đơn vị của nó, và xem startup log có cảnh báo property không được nhận diện hay không.

## 4. maxPostSize: phạm vi thật và cạm bẫy phổ biến

maxPostSize là thuộc tính thường gây hiểu nhầm nhất. Nó liên quan lượng dữ liệu Tomcat xử lý khi **parse request body thành parameters** (điển hình form URL-encoded, và một số phần form của multipart trong các điều kiện hỗ trợ), chứ không phải một body-size gate phổ quát.

Ba tình huống cần phân biệt:

**Form URL-encoded**

~~~http
POST /orders/form HTTP/1.1
Content-Type: application/x-www-form-urlencoded

name=A&quantity=10&comment=...
~~~

Khi code gọi request.getParameter(...), Tomcat có thể parse form body và áp dụng maxPostSize. Ngoài tổng byte được parse còn phải xem maxParameterCount.

**JSON body**

~~~http
POST /orders/api/import HTTP/1.1
Content-Type: application/json

{"items":[...]}
~~~

Nếu Servlet/framework đọc request.getInputStream() và tự parse JSON, maxPostSize **không phải** cam kết JSON chỉ có thể nhỏ đến số byte đó. Cần giới hạn tổng body tại proxy/gateway và tại parser/streaming application.

**Multipart upload**

~~~http
POST /orders/upload HTTP/1.1
Content-Type: multipart/form-data; boundary=...

[multipart headers, form fields, file bytes]
~~~

Giới hạn **maxFileSize/maxRequestSize** của MultipartConfig hoặc multipart parser mà framework dùng mới là các giới hạn thiết kế cho file và tổng multipart body. maxPostSize có thể còn ảnh hưởng dữ liệu form field được chuyển thành parameter, nhưng không được dùng riêng nó để tuyên bố đã bảo vệ file upload.

### HTTP 413 không phải luôn do maxPostSize

Request bị proxy từ chối theo Content-Length hoặc body bytes có thể nhận 413 trước khi tới Tomcat. Ngược lại, lỗi khi Servlet parse parameters có thể xuất hiện dưới dạng exception, 400 hoặc status do application/framework map tùy phiên bản. Vì vậy hãy xác minh **tầng từ chối** qua proxy log, Tomcat log và exception, không kết luận từ một status đơn lẻ.

## 5. Giới hạn multipart upload bằng Servlet API

Với Servlet API, ứng dụng có thể khai báo cấu hình multipart theo từng Servlet bằng **@MultipartConfig** hoặc phần tử multipart-config trong web.xml:

| Cấu hình | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| maxFileSize | Số byte tối đa của **một part** được coi là file trong luồng multipart theo parser của Servlet | Nhiều file nhỏ vẫn có thể vượt tổng request |
| maxRequestSize | Số byte tối đa cho **toàn bộ** multipart request | Bao gồm phần multipart overhead, không chỉ file payload |
| fileSizeThreshold | Ngưỡng chuyển dữ liệu part từ bộ nhớ sang file tạm theo implementation | Không phải giới hạn độ lớn upload được phép |
| location | Vị trí mà container sử dụng để lưu part tạm | Cần quyền tối thiểu, đủ dung lượng và không đặt trong webroot |

Giá trị -1 ở một số thuộc tính MultipartConfig biểu thị **không giới hạn** theo hợp đồng Servlet; không dùng nó để tháo bỏ bảo vệ trong production nếu không có một cơ chế kiểm soát tương đương. Việc parser khi nào đưa dữ liệu xuống đĩa, số part được giữ và cách dọn file tạm có thể khác theo phiên bản và implementation.

### Ví dụ bằng annotation

Giả sử ứng dụng cho phép một tài liệu tối đa **10 MiB** và tổng multipart request tối đa **12 MiB**:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/upload")
@MultipartConfig(
    fileSizeThreshold = 256 * 1024,
    maxFileSize = 10L * 1024 * 1024,
    maxRequestSize = 12L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Handler ở phần tiếp theo.
}
~~~

Ví dụ dành cho **Tomcat 10.1/11** dùng namespace jakarta.servlet. Với Tomcat 9, ứng dụng dùng javax.servlet. Giới hạn 12 MiB dành chỗ cho multipart framing/form fields và giúp tránh một file 10 MiB cộng thêm metadata rất lớn. Con số này chỉ là ví dụ: hãy thiết kế dựa trên file thật, số field, boundary overhead và yêu cầu kinh doanh.

### Cấu hình tương đương trong web.xml

Nếu Servlet được đăng ký bằng deployment descriptor:

~~~xml
<servlet>
    <servlet-name>UploadServlet</servlet-name>
    <servlet-class>com.example.upload.UploadServlet</servlet-class>
    <multipart-config>
        <file-size-threshold>262144</file-size-threshold>
        <max-file-size>10485760</max-file-size>
        <max-request-size>12582912</max-request-size>
    </multipart-config>
</servlet>

<servlet-mapping>
    <servlet-name>UploadServlet</servlet-name>
    <url-pattern>/upload</url-pattern>
</servlet-mapping>
~~~

Không bắt buộc cấu hình cả annotation và web.xml. Nếu làm vậy, cần hiểu quy tắc hợp nhất/ghi đè metadata Servlet theo phiên bản và deployment, tránh đặt ngưỡng khác nhau ở hai chỗ. Các phần tử trong ví dụ là một đoạn của web.xml, không phải file XML hoàn chỉnh.

### Multipart parser khác

Nếu ứng dụng dùng thư viện upload hoặc cơ chế multipart riêng của framework, hãy xác định chính xác **parser nào đang đọc request** và limit nào thực sự được áp dụng. @MultipartConfig không nên được coi là hàng rào chắc chắn cho một framework đọc raw body và tự parse một định dạng khác. Một upload endpoint qua reverse proxy, qua filter, rồi vào framework có thể chịu nhiều giới hạn khác nhau; cần kiểm thử end-to-end.

## 6. Không chỉ giới hạn file bytes: số part và header của từng part

Multipart cho phép nhiều part, mỗi part có header riêng và có thể chứa file hoặc field. Một attacker có thể gửi **rất nhiều part nhỏ**, tạo nhiều object, file tạm và chi phí parse dù tổng byte không quá lớn.

Ở các bản Tomcat có hỗ trợ, Connector hoặc parser có các giới hạn như **maxPartCount** và **maxPartHeaderSize**. Tuy nhiên tên, phạm vi áp dụng và việc hỗ trợ những thuộc tính này có thể khác giữa Tomcat 9, 10.1, 11 và các bản vá; hãy xem **HTTP Connector documentation của đúng phiên bản** và xác nhận không có cảnh báo property không hợp lệ khi khởi động.

Những hàng rào nên xem xét:

1. Giới hạn tổng byte multipart ở MultipartConfig.
2. Giới hạn byte của từng file và từng part theo cơ chế parser.
3. Giới hạn số part/file/field ở container hoặc framework nếu có.
4. Giới hạn maxParameterCount đối với parameter do Tomcat nhận dạng.
5. Giới hạn kích thước các giá trị field nghiệp vụ, không chỉ file bytes.
6. Rate limit và quota số lượng upload theo user/tenant.

Một body 12 MiB gồm hàng chục nghìn part rỗng có thể nguy hiểm khác với một file 12 MiB. Nếu hệ thống đang dùng Tomcat chưa có thuộc tính maxPartCount, cần triển khai giới hạn thông qua parser/framework phù hợp và áp dụng edge limit; không thêm thuộc tính không được hỗ trợ rồi coi như đã được bảo vệ.

### Header lớn và số lượng header

maxHttpRequestHeaderSize kiểm soát kích thước tổng của request line và headers theo cấu hình HTTP Connector; nó không đảm bảo hạn chế header **của từng multipart part** nằm bên trong request body. Đó là hai lớp parser khác nhau.

Một request có cookie hoặc JWT rất dài có thể bị từ chối **trước khi vào ứng dụng**, trong khi một request multipart có hàng trăm part headers lại cần kiểm soát ở multipart parser. Cần phân biệt nguồn phát sinh khi điều tra 400/431/413.

## 7. Ví dụ xử lý upload mà không tin tên file từ client

Một endpoint chỉ kiểm tra file size rồi ghi file bằng tên do browser gửi vẫn có thể gặp path traversal, file type giả mạo, file độc hại hoặc quota vượt mức. Trong ví dụ sau, nơi lưu trữ là thư mục **ngoài webroot**, đã được provision với quyền phù hợp; tên file lưu trên server được tạo mới thay vì sử dụng tên do client nhập.

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

@WebServlet("/upload")
@MultipartConfig(
    fileSizeThreshold = 256 * 1024,
    maxFileSize = 10L * 1024 * 1024,
    maxRequestSize = 12L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    private static final Path PRIVATE_DIR =
            Path.of("/srv/orders-private/uploads");

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws IOException, ServletException {
        // Việc kiểm tra authentication, authorization và rate limit
        // cần được thực hiện trước bước lưu file.

        final Part part;
        try {
            part = request.getPart("file");
        } catch (IllegalStateException sizeLimitViolation) {
            response.sendError(413, "Upload exceeds configured limit");
            return;
        }

        if (part == null || part.getSize() == 0) {
            response.sendError(400, "Missing file");
            return;
        }

        Path target = PRIVATE_DIR.resolve(
                UUID.randomUUID().toString() + ".pending");

        try (InputStream input = part.getInputStream()) {
            Files.copy(input, target);
        } finally {
            part.delete();
        }

        // Tiếp tục validate type, scan/quarantine, checksum,
        // ghi metadata chủ sở hữu và chuyển file sang kho lưu an toàn.
        response.setStatus(HttpServletResponse.SC_CREATED);
    }
}
~~~

**Giới hạn của ví dụ:** Đây là code để học cách phối hợp MultipartConfig với lưu trữ private, **chưa đủ để đưa vào production**. Còn thiếu bảo đảm quota, kiểm tra loại nội dung bằng signature, virus/malware scanning, ghi transaction/audit, dọn file nếu ghi lỗi, kiểm tra tenant/ownership, chống symlink/race và quản lý retention. Handler chỉ nên báo thành công sau khi các bước kiểm tra/chốt lưu trữ thực sự hoàn tất. Các lỗi parsing cũng có thể được container/framework báo bằng ServletException hoặc IOException thay vì chỉ IllegalStateException, nên ứng dụng cần có exception mapping phù hợp.

Không dùng part.getSubmittedFileName() làm đường dẫn lưu, kể cả khi đã tách basename; tên client chỉ nên là metadata được sanitize nếu nghiệp vụ cần giữ. Không cho người dùng tải trực tiếp file từ webroot nếu chưa qua quy trình phân quyền và kiểm soát nội dung. Các file có thể mang HTML, SVG, script hoặc nội dung nguy hiểm; cần kiểm soát Content-Type và Content-Disposition khi phục vụ.

### Không dùng request.getBytes() cho upload lớn

API ứng dụng hoặc framework có thể có phương thức lấy toàn bộ body vào byte array. Nếu upload 50 MiB được giữ trong RAM cho mỗi request, chỉ vài chục request đồng thời đã tạo áp lực heap và GC. Với dữ liệu lớn, ưu tiên **streaming có giới hạn**, temporary storage được kiểm soát và bộ đếm số byte khi đọc.

Tuy nhiên, streaming không miễn phí: nó vẫn giữ socket, thread, I/O và có thể làm đầy disk nếu không đặt quota, timeout hoặc rate limit. Không lấy “đã streaming” làm bằng chứng đủ rằng tài nguyên được bảo vệ.

## 8. File tạm, disk quota và tài nguyên của mỗi upload

Khi multipart parser cần ghi part ra đĩa, nó sử dụng vị trí tạm được cấu hình hoặc thư mục tạm của ServletContext/Container theo implementation. Một ổ đĩa tạm dùng chung có thể đầy dù thư mục lưu file thành công vẫn còn chỗ.

Nên tách các vùng trách nhiệm:

- **Staging/temporary directory:** nơi parser và application đặt dữ liệu chưa được xác minh; quyền tối thiểu, quota và chính sách dọn dẹp rõ ràng.
- **Quarantine directory:** nơi giữ file chờ scan/validation nếu hệ thống cần kiểm tra an toàn.
- **Durable storage:** lưu file đã được kiểm tra, cùng metadata owner/tenant và chính sách retention.
- **Logs:** truy vết request, trạng thái lưu file, số byte và kết quả kiểm tra; không ghi raw file hoặc nội dung bí mật.

Trên máy chủ hoặc container, cần quan sát cả **dung lượng (bytes)** và **số inode/file**. Hàng triệu file rất nhỏ có thể làm cạn inode trước khi dung lượng byte dùng hết. Nếu temp directory và log cùng nằm trên partition hệ thống, một đợt upload có thể ảnh hưởng việc ghi log và các service khác.

### Ước lượng dung lượng tạm theo concurrency

Giả sử có 30 upload đang chạy cùng lúc, mỗi request được phép lưu tạm tối đa 20 MiB. Phần dữ liệu tạm lý thuyết có thể đạt:

~~~text
30 request x 20 MiB/request = 600 MiB
~~~

Đây **không phải giới hạn bộ nhớ hoặc đĩa được bảo đảm**. Multipart parser có thể giữ thêm buffer, metadata, nhiều part tạm và byte trong quá trình copy. Upload sau parse còn có thể tồn tại thêm một bản trong quarantine và một bản ở storage, tạo chi phí nhân đôi. Hãy cộng headroom, số lần retry, xử lý bất đồng bộ và retention khi sizing.

Một cách nhìn công suất:

~~~text
peak_temp_bytes
  ~= active_uploads x temporary_bytes_per_upload
     + parser_overhead + in_flight_copies + retry_headroom

durable_storage
  ~= sum(size of accepted files until retention/delete)
~~~

Với hệ thống có giới hạn RAM hoặc ephemeral disk nhỏ, nên thiết kế **giới hạn upload đồng thời** riêng, thay vì chỉ giảm maxThreads toàn Tomcat. Upload là workload I/O và có thể ảnh hưởng request API ngắn nếu dùng chung toàn bộ thread pool, CPU, filesystem hoặc connection budget.

### Quota theo người dùng và tenant

Limit 10 MiB mỗi file không ngăn một tài khoản upload 10.000 file. Cần có:

1. Số upload tối đa mỗi user/IP trong một khoảng thời gian, có cân nhắc NAT/shared IP.
2. Tổng số file và tổng byte còn được lưu của user/tenant.
3. Số job scan/convert bất đồng bộ được chờ xử lý.
4. Quy tắc dọn file chưa hoàn tất, lỗi hoặc bị hủy.
5. Hạn mức tài nguyên của volume và policy khi gần đầy.

Quota nên được kiểm tra và **đặt giữ chỗ (reservation) nguyên tử** trong môi trường nhiều node để tránh các upload song song vượt giới hạn khi cùng đọc một số dư quota cũ. Nếu hệ thống dùng object storage, vẫn cần policy multipart incomplete upload và lifecycle cleanup.

## 9. Worker thread, connection và request đồng thời

Giới hạn body giúp kiểm soát kích thước một request nhưng **không đủ** để kiểm soát tổng tải. Một client có thể mở nhiều connection hoặc gửi nhiều upload có kích thước dưới ngưỡng.

Các lớp tài nguyên:

| Tài nguyên | Cơ chế tiêu thụ | Hàng rào nên có |
|---|---|---|
| TCP connections | Keep-alive, client chậm, proxy pooling | maxConnections, timeout, reverse proxy |
| Worker threads | Blocking I/O, parse, ghi file, scan đồng bộ | maxThreads/Executor, concurrency limit, async job |
| Heap | Buffers, form fields, in-memory parts, JSON trees | Ngưỡng part/form, streaming, heap metrics |
| Native/direct memory | Socket buffers, TLS, NIO/direct buffers | Giới hạn connection và memory cgroup/JVM |
| Disk I/O | Temp file, rename/copy, scan, storage | Quota, semaphore, throughput monitoring |
| CPU | TLS, compression, checksum, decode, antivirus | Rate limit, CPU quota, queue/workers riêng |
| Downstream | Database insert, object storage, callback | Timeout, backpressure, retry budget |

Không đồng nhất **maxConnections** với **maxThreads**. Một connection HTTP/1.1 keep-alive có thể tồn tại giữa các request mà không chiếm một worker thread liên tục; một connection HTTP/2 có thể mang nhiều stream đồng thời. Các cơ chế giới hạn concurrency có thể nằm ở HTTP/2 protocol, Executor hoặc ingress chứ không chỉ ở HTTP/1.1 Connector.

### maxThreads và Executor

Nếu Tomcat dùng Executor chung cho nhiều Connector, thread pool được Executor quản lý; maxThreads trên từng Connector có thể không phát huy vai trò như kỳ vọng. Việc tăng thread pool không làm tăng RAM, CPU hoặc disk throughput vô hạn; trong workload upload/scan blocking, tăng thread có thể làm tình hình tệ hơn.

Nên:

- Đo thời gian request, queueing, current threads busy và số connections.
- Tách tác vụ scan/thumbnail/transcoding dài ra queue/background workers có giới hạn.
- Cấp quota concurrency riêng cho endpoint upload ở proxy/app.
- Trả 429 hoặc 503 theo policy overload phù hợp khi không còn capacity; đừng để hệ thống treo vô hạn.

**Rate limit** kiểm soát số request theo thời gian; **concurrency limit** kiểm soát số request đang chạy; **size limit** kiểm soát số byte một request. Ba loại này bổ sung nhau, không thay thế nhau.

## 10. Client upload chậm và timeout

Kẻ tấn công hoặc mạng không ổn định có thể gửi header/body rất chậm. Điều này duy trì connection, buffer hoặc thread trong thời gian dài. Cần xem timeout theo từng giai đoạn:

- **Header/read timeout:** ngăn client kéo dài bước gửi header vô hạn.
- **Upload body timeout:** hạn chế client gửi body quá chậm.
- **Application processing timeout:** hạn chế xử lý/scan/storage sau khi nhận body.
- **Downstream timeout:** giới hạn thời gian gọi storage/database/service.
- **Idle keep-alive timeout:** giải phóng connections không có request mới.

Tomcat HTTP Connector có những cấu hình như connectionTimeout, keepAliveTimeout, disableUploadTimeout và connectionUploadTimeout, nhưng ý nghĩa/điểm áp dụng cần đối chiếu đúng protocol handler và phiên bản. Đặc biệt, **connectionTimeout không nên được xem là deadline tuyệt đối cho toàn bộ request body**. Một socket liên tục gửi dữ liệu nhỏ có thể vẫn qua được nhiều kiểu idle timeout trong thời gian dài.

Ví dụ minh họa cho một mô hình có proxy và HTTP/1.1:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           disableUploadTimeout="false"
           connectionUploadTimeout="60000"
           keepAliveTimeout="15000" />
~~~

Giá trị ở đây tính bằng milliseconds theo cấu hình tương ứng, không phải lời khuyên chung để áp đặt 60 giây cho mọi file. Trong mạng di động, upload file hợp lệ có thể dài hơn nhiều. Nếu cần **total upload deadline** hoặc **minimum data rate**, đặt policy phù hợp ở edge/proxy và kiểm tra khả năng thực thi thực tế; timeout đọc ở Tomcat không thay thế các cơ chế đó.

Khi người dùng thấy 408, 499 trong log của một số proxy, reset connection hoặc timeout không có HTTP response, hãy xác định component nào đóng connection. Không kết luận mọi lần upload timeout là lỗi trong Servlet code.

## 11. Reverse proxy là hàng rào đầu tiên cho body thô

Đặt giới hạn request body gần client giúp chặn dữ liệu quá lớn **trước khi nó tiêu thụ disk/parser/worker của Tomcat**. Ví dụ Nginx minh họa một endpoint upload:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    # Chứng chỉ TLS và các security headers được cấu hình riêng.

    location /orders/upload {
        client_max_body_size 16m;
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /orders/ {
        client_max_body_size 2m;
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Đây là một **trích đoạn cấu hình**, không phải server block TLS production hoàn chỉnh. Nginx có thể trả 413 khi request body vượt client_max_body_size. Mức 16m phía proxy cao hơn maxRequestSize 12 MiB trong ví dụ Servlet, cho phép Servlet tự kiểm tra phạm vi 12–16 MiB; các request vượt 16 MiB có thể bị proxy chặn sớm. Nếu muốn mọi body trên route được chặn ngay ở proxy ở cùng ngưỡng nghiệp vụ, có thể chọn mức sát ngưỡng multipart đã đo, nhưng phải tính overhead và cách proxy diễn giải đơn vị.

**Cần hiểu chi tiết routing:** location prefix, proxy_pass và URI rewrite trong Nginx có thể làm thay đổi đường đi. Ví dụ không dùng dấu gạch chéo cuối tại proxy_pass để tránh tạo quy tắc rewrite không chủ đích. Cấu hình thực tế còn cần upstream, retry, header trust, request buffering, TLS và timeout phù hợp.

### Buffering và temp file tại proxy

Nginx có thể buffer toàn bộ hoặc một phần request body, ghi ra đĩa tạm trước khi chuyển tới Tomcat tùy cấu hình proxy_request_buffering và các thuộc tính khác. Khi đó ngay cả khi Tomcat chưa nhận request, proxy vẫn có thể dùng disk và I/O rất lớn. Cần giám sát **temp directory của proxy** riêng với temp directory của Tomcat.

Nếu tắt request buffering để stream upload qua proxy đến backend, Tomcat có thể giữ connection/resource lâu hơn theo tốc độ gửi của client. Không chọn bật/tắt buffering chỉ vì latency mà không kiểm tra threat model, memory, disk và khả năng retry.

### Bypass backend phải được chặn

Nếu Tomcat vẫn public ở port 8080, kẻ tấn công có thể gọi trực tiếp và bỏ qua client_max_body_size/WAF của proxy. Hãy sử dụng firewall, security group, network policy và cấu hình bind address thích hợp để chỉ các proxy hoặc mạng quản trị hợp lệ truy cập Connector.

Khi có nhiều instance/Node, kiểm tra cấu hình proxy và Tomcat **trên từng node**. Một node bị thiếu body limit hoặc dùng phiên bản config cũ có thể làm chính sách toàn cụm không đồng nhất.

## 12. Từ chối request: hiểu status và maxSwallowSize

Các giới hạn khác nhau không nhất thiết tạo cùng một mã HTTP:

| Status hoặc hiện tượng | Ý nghĩa/tình huống hay gặp | Thành phần cần kiểm tra |
|---|---|---|
| **413 Content Too Large** | Request body vượt giới hạn chính sách hoặc parser | Proxy body limit, multipart maxRequestSize/maxFileSize, application |
| **414 URI Too Long** | Request target/URL quá dài | Edge, reverse proxy, Connector |
| **431 Request Header Fields Too Large** | Request headers vượt giới hạn xử lý | Proxy hoặc Tomcat HTTP parser |
| **400 Bad Request** | Request không hợp lệ hoặc parser từ chối; có thể là form/parameter error | Connector, parameter/multipart parser, framework |
| **408 Request Timeout** | Server không nhận được request hoàn chỉnh trong giới hạn thời gian theo semantics | Proxy, Connector và client network |
| **429 Too Many Requests** | Rate/quota request bị vượt | WAF, gateway hoặc application |
| **503 Service Unavailable** | Overload, maintenance hoặc backend không sẵn sàng | Proxy, load balancer, Tomcat thread/connection pool |
| **Connection reset/closed** | Client/proxy/Connector đóng connection trước khi client nhận HTTP response hoàn chỉnh | Timeouts, body swallow, network, process |

Tên chuẩn hiện đại của 413 là **Content Too Large**; một số client/log cũ vẫn ghi **Payload Too Large** hoặc Request Entity Too Large. Không suy ra toàn bộ nguyên nhân từ tên status.

### maxSwallowSize giải quyết vấn đề gì?

Giả sử client đang gửi một body rất lớn, nhưng Tomcat hoặc Servlet đã quyết định từ chối khi mới đọc một phần. Nếu server gửi lỗi ngay rồi đóng socket trong lúc client vẫn gửi body, một số client có thể thấy lỗi **connection reset** thay vì nhận được response HTTP rõ ràng.

Tomcat có thể cố **swallow** (đọc bỏ) phần body còn lại để xử lý connection/response một cách sạch hơn, nhưng điều đó tiêu tốn thêm băng thông, thời gian và kết nối. maxSwallowSize giới hạn lượng body có thể bị đọc bỏ khi upload bị hủy hoặc từ chối theo cơ chế Connector.

**Không nhầm maxSwallowSize với max upload size.** Một request được chấp nhận không tự động bị giới hạn bởi maxSwallowSize; ngược lại, tăng maxSwallowSize không khiến MultipartConfig cho phép file lớn hơn.

### Có nên đặt maxSwallowSize=-1?

Giá trị -1 trong các phiên bản Tomcat hỗ trợ có thể có nghĩa không giới hạn lượng body được swallow. Nó có thể giúp client nhận response lỗi trong một số tình huống, nhưng với client gửi body cực lớn hoặc chậm, server phải tiếp tục tiêu thụ tài nguyên để đọc bỏ dữ liệu. Không nên dùng -1 như phương án mặc định khi chưa có **body cap và timeouts đáng tin cậy ở upstream**.

Nếu client vẫn thấy reset sau khi bị từ chối:

1. Xác định 413 phát ở proxy hay Tomcat.
2. Kiểm tra Content-Length/Transfer-Encoding và client có tiếp tục upload sau khi nhận response không.
3. Đọc log Connector, reverse proxy và network event.
4. Kiểm tra maxSwallowSize, thời gian chờ và mức buffer/body limit của proxy.
5. Chọn một chính sách **từ chối sớm có kiểm soát**; không tăng swallow vô hạn để che một lỗi cấu hình upload.

### Lỗi parse parameter không đồng nhất với 413

Tomcat có thể ghi nhận parse failure cho form, số parameter hoặc multipart, và framework có thể map exception thành 400/413/500 tùy cách cấu hình. Một endpoint upload có thể nhận 500 nếu code không xử lý exception vượt limit phù hợp. Vì vậy validation cần có **error mapping** để request không hợp lệ nhận response đúng hợp đồng mà không lộ stack trace.

Không gửi toàn bộ exception, cấu hình filesystem hoặc stack trace về client khi vượt ngưỡng. Ghi nguyên nhân kỹ thuật vào internal log đã được bảo vệ và trả một thông báo đủ rõ cho client.

## 13. HTTP/1.1, chunked và HTTP/2: không tin hoàn toàn Content-Length

Một số request có Content-Length, một số dùng Transfer-Encoding: chunked, còn HTTP/2 dùng DATA frames và stream-specific flow control. Chỉ kiểm tra **Content-Length header** ở ứng dụng là chưa đủ, vì có thể không có header đó hoặc nội dung được truyền theo cách khác.

Nguyên tắc an toàn:

- Dùng body-size limit ở proxy/Connector/parser có khả năng **đếm byte thực đã nhận**.
- Với stream tự đọc trong ứng dụng, duy trì bộ đếm byte và dừng khi vượt ngưỡng.
- Để HTTP parser tiêu chuẩn xử lý framing và từ chối request không hợp lệ; không tự ghép Content-Length và Transfer-Encoding theo logic tùy ý.
- Đối với HTTP/2, kiểm tra giới hạn stream/concurrency và header theo protocol handler của Tomcat đang dùng.
- Tránh để CDN, proxy và Tomcat diễn giải request framing khác nhau; lỗi không nhất quán có thể tạo rủi ro **HTTP request smuggling**.

### Content-Encoding và dữ liệu nén

Nếu ứng dụng hoặc một middleware chấp nhận request body nén, kích thước truyền trên mạng **không phải** kích thước dữ liệu sau giải nén. Một file nén rất nhỏ có thể giải thành lượng dữ liệu lớn, tiêu thụ CPU/heap/disk quá mức.

Nên áp dụng cả:

1. Giới hạn byte **encoded** được nhận từ mạng.
2. Giới hạn byte **decoded** sau giải nén.
3. Giới hạn tỷ lệ nở, nesting depth, số entry/file và thời gian giải nén.
4. Quota dung lượng staging và concurrent decompression.
5. Giới hạn schema/JSON depth, XML entity expansion hoặc file parser theo loại nội dung.

Nếu ứng dụng nhận ZIP để import, cần chống zip bomb, zip slip, symlink entries và số lượng file lớn. maxRequestSize của Servlet không giải quyết việc giải nén hàng gigabyte từ một ZIP 10 MiB đã được upload hợp lệ.

## 14. Xây bộ phép thử vượt ngưỡng

Chính sách giới hạn chỉ đáng tin khi được kiểm thử trên **đường request thật**, không chỉ nhìn vào server.xml hoặc annotation. Mỗi endpoint quan trọng nên có ít nhất các case:

| Case | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| Dưới ngưỡng | File nhỏ, form hợp lệ | Thành công theo nghiệp vụ và được lưu đúng |
| Đúng ngưỡng | File đúng maxFileSize, multipart framing hợp lệ | Theo chính sách, không lỗi parser bất ngờ |
| Vượt maxFileSize | File lớn hơn một vài byte | Bị từ chối, không có file được duyệt lưu lại |
| Vượt maxRequestSize | Nhiều file/field tổng lớn | Bị từ chối, temp file được dọn theo cơ chế |
| Vượt maxParameterCount | Nhiều parameter nhỏ | Bị từ chối hoặc xử lý parse error rõ ràng |
| Header/URL quá dài | Cookie/header hoặc query lớn | Bị chặn tại tầng phù hợp; không tốn app resources |
| Nhiều part nhỏ | Part count vượt policy | Bị chặn theo part count/field count phù hợp |
| Body JSON lớn | application/json lớn hơn policy | Bị proxy hoặc app giới hạn, **không dựa vào maxPostSize** |
| Thiếu Content-Length | Chunked upload hợp lệ hoặc kiểm thử HTTP/2 | Byte cap vẫn có hiệu lực |
| Upload chậm | Gửi body với tốc độ thấp trong môi trường test | Timeout/bandwidth policy hoạt động, không giữ resource vô hạn |
| Nhiều upload đồng thời | N concurrency vượt ngưỡng | Có backpressure/rate limit, không cạn disk/threads |
| Bypass reverse proxy | Request đến port backend từ mạng ngoài | Kết nối bị chặn bởi network policy |

Chạy các phép thử quá ngưỡng hoặc concurrency **chỉ trong môi trường có quyền kiểm thử và quota riêng**. Không stress production hoặc gửi payload lớn lên endpoint thật chỉ để kiểm chứng một giới hạn nếu chưa có kế hoạch tác động.

### Ví dụ curl kiểm tra multipart

Giả sử đã chuẩn bị file thử hợp lệ tên small-test.bin và oversized-test.bin trong môi trường test:

~~~bash
# Upload một file qua đường public, xem HTTP status.
curl --silent --show-error \
  --output response.txt --dump-header response.headers \
  --write-out 'status=%{http_code}\n' \
  -F 'file=@small-test.bin' \
  https://staging.example.com/orders/upload

# File vượt ngưỡng: không gửi dữ liệu nhạy cảm và không chạy trên production.
curl --silent --show-error \
  --output oversized-response.txt \
  --write-out 'status=%{http_code}\n' \
  -F 'file=@oversized-test.bin' \
  https://staging.example.com/orders/upload
~~~

Trong ví dụ, các file test đã tồn tại và không chứa dữ liệu người dùng. Kết quả có thể là 413 từ proxy/Servlet hoặc một status được ứng dụng map; test phải xác minh **status, response body hợp đồng, log nguồn từ chối và tài nguyên còn lại**, không chỉ grep số 413.

### Kiểm thử body không phải multipart

Một endpoint JSON cần có limit riêng. Dùng JSON hợp lệ đã được sinh trong fixture:

~~~bash
curl --silent --show-error \
  -H 'Content-Type: application/json' \
  --data-binary @large-request.json \
  --output json-response.txt \
  --write-out 'status=%{http_code}\n' \
  https://staging.example.com/orders/api/import
~~~

Không để code test tự sinh payload khổng lồ không giới hạn trên máy chia sẻ. Trong CI, dùng file fixture có kích thước được kiểm soát và hạn chế retry. Nếu API nhận dữ liệu nén, thêm case kiểm tra **kích thước sau giải nén**.

### Kiểm tra trực tiếp Tomcat để khoanh vùng

Trong mạng quản trị được phép, có thể gửi cùng file test đến backend và giữ đúng Host:

~~~bash
curl --silent --show-error \
  -H 'Host: staging.example.com' \
  -F 'file=@small-test.bin' \
  --output /dev/null \
  --write-out 'backend-status=%{http_code}\n' \
  http://10.0.1.11:8080/orders/upload
~~~

Nếu đường public trả 413 nhưng backend trực tiếp nhận request, nguyên nhân có thể là **proxy body limit**, nhưng phải chú ý phép thử khác ở source IP, TLS, request buffering và auth. Nếu backend cũng từ chối, cần xem Servlet/parser. Không bypass proxy đối với endpoint production mở ra Internet; phép thử backend chỉ dành cho người có quyền trong mạng nội bộ.

## 15. Quan sát giới hạn và tải tài nguyên trong production

Khi cấu hình có hiệu lực, cần xác nhận bằng **metrics và log** rằng hệ thống từ chối đúng request, dọn tài nguyên và tiếp tục phục vụ request hợp lệ.

### Metrics cần theo dõi

| Vùng quan sát | Chỉ số thực tế cần xem | Dùng để phát hiện |
|---|---|---|
| Edge/proxy | Số 413/400/408/429/499/503 theo route, body size, request time | Spike upload lớn, slow client, quá tải |
| Tomcat Connector | Current connections, busy threads, max threads, request count, error count | Cạn connection/worker, backlog |
| JVM | Heap used, allocation/GC pause, direct/native memory khi có thể | Multipart/JSON parser tạo áp lực bộ nhớ |
| Upload handler | Accepted/rejected bytes, files, reason, processing latency | Kích thước và nguyên nhân từ chối |
| Temporary storage | Used bytes, inodes, I/O latency, temp files tồn đọng | File tạm không được dọn, disk đầy |
| Durable storage | Số file, tổng byte theo tenant, quota còn lại | Abuse/quota exhaustion |
| Background workers | Queue depth, active scans, failure/retry count | Scan/convert tạo backlog |
| Cluster | Tỷ lệ status và phiên bản config trên từng node | Node có policy khác nhau |

Ở Tomcat có thể dùng JMX/MBeans của Connector, ThreadPool và GlobalRequestProcessor cùng JVM metrics. Tên object name/MBean và các metric cụ thể phụ thuộc protocol handler và phiên bản; nên kiểm tra qua hệ thống giám sát thực, không hardcode một object name duy nhất cho mọi Tomcat.

### Log phải đủ để truy vết nhưng không lộ dữ liệu

Ví dụ một sự kiện từ chối có cấu trúc:

~~~text
utc=2026-11-28T09:40:12Z
request_id=req-1842
component=upload-handler
route=/orders/upload
decision=REJECT
reason=multipart_request_too_large
limit_bytes=12582912
http_status=413
instance=tomcat-b
~~~

Thông tin này cho biết **lớp ra quyết định, lý do, ngưỡng và node**, không cần lưu file bytes, filename gốc, Cookie hay Authorization. Nếu proxy từ chối trước khi request đến application, application sẽ không có log; đó là lý do cần correlation ID giữa proxy và Tomcat.

Không bật full request body logging khi điều tra upload, vì nó có thể làm **nhân đôi lưu lượng ghi đĩa**, lộ dữ liệu và tạo thêm sự cố. Với tên file hoặc metadata có thể chứa thông tin cá nhân, dùng định danh đã được kiểm soát và mask phù hợp.

### SLI/SLO liên quan upload

Không nên chỉ theo dõi số request 413. Những chỉ số quan trọng gồm:

- Tỷ lệ upload hợp lệ thành công trong thời gian mục tiêu.
- Số request bị từ chối do lỗi client so với lỗi server/quota.
- Thời gian xử lý phân theo nhận body, parse, scan, storage và response.
- Số byte tạm còn tồn sau upload fail/cancel.
- Mức độ ảnh hưởng của upload tới độ trễ API ngắn trên cùng Tomcat.
- Thời gian khôi phục khi filesystem gần đầy hoặc backend mất kết nối.

Một hệ thống có tỷ lệ 413 cao có thể đang bị abuse, nhưng cũng có thể do product vừa nâng yêu cầu file size mà proxy chưa đổi policy. Không đánh giá hiệu quả bảo mật chỉ bằng số lỗi; cần phân tích theo route, loại client và nguyên nhân.

## 16. Các tình huống sự cố và hướng xử lý

### Tình huống A: file 8 MiB bị 413 dù limit của Servlet là 10 MiB

**Bối cảnh:** @MultipartConfig đặt maxFileSize=10 MiB, nhưng browser upload một file 8 MiB nhận 413. Application không ghi bất kỳ event upload nào.

**Giả thuyết:** Nginx/ingress đang áp dụng client_max_body_size=5m cho route. Lúc này request bị chặn **trước Tomcat**, và thay maxFileSize trong WAR không tác dụng.

**Xác minh:** kiểm tra edge/proxy log và upstream_status; nếu không có upstream request tương ứng, đọc body policy ở proxy. Lấy request thử cùng size qua backend nội bộ có quyền, chú ý khác biệt auth/Host/protocol.

**Cách xử lý:** đồng bộ proxy limit với chính sách nghiệp vụ và Servlet multipart limit, giữ ngưỡng phù hợp cho các route khác; triển khai có kiểm thử cả file vừa dưới và vừa trên ngưỡng.

### Tình huống B: API JSON 30 MiB qua được maxPostSize=2 MiB

**Bối cảnh:** vận hành tin rằng maxPostSize=2097152 sẽ bảo vệ mọi POST. Một client vẫn gửi JSON 30 MiB và application nạp toàn bộ body vào object trong heap.

**Nguyên nhân:** maxPostSize không phải limit phổ quát cho JSON body được đọc như stream. Nếu không có proxy body cap hoặc parser max-size, ứng dụng có thể tiếp nhận nội dung lớn hơn.

**Cách xử lý:** đặt body limit ở proxy/API gateway; thiết lập giới hạn byte khi đọc stream hoặc parser streaming; thêm schema/depth constraints và test cả Content-Length lẫn body chunked. Kiểm tra memory allocations và không dùng đọc toàn bộ body vào một byte array khi không cần thiết.

### Tình huống C: upload không lớn nhưng ổ đĩa tạm đầy

**Bối cảnh:** mọi file đều dưới 10 MiB, nhưng temp volume của Tomcat đầy sau vài giờ.

**Giả thuyết:** lượng upload đồng thời rất cao, parser ghi temporary parts ra disk, error paths bỏ sót cleanup, hoặc job scan/convert giữ bản tạm quá lâu. File count/inode và log cũng có thể chiếm cùng filesystem.

**Xác minh:** đối chiếu temp dir trên process đang chạy, kích thước/số file, tốc độ tạo/xóa, request concurrency và backlog processing. Không xóa bừa file tạm của ứng dụng đang hoạt động vì có thể làm hỏng request.

**Cách xử lý:** hạn chế upload concurrency, đặt quota và retention, đảm bảo cleanup khi request fail/cancel, tách temp storage và durable storage nếu phù hợp, thêm cảnh báo bytes/inodes.

### Tình huống D: người dùng chỉ nhận connection reset khi gửi file quá lớn

**Bối cảnh:** Servlet từ chối multipart vượt ngưỡng, nhưng client gửi phần body còn lại và thấy kết nối bị reset.

**Giả thuyết:** Tomcat không đọc bỏ hết phần body khi quá giới hạn maxSwallowSize, client vẫn còn đang gửi hoặc proxy không chuyển response kịp.

**Xác minh:** xem log Connector, status ở proxy, lượng body còn lại, thời gian kết nối và giới hạn swallow. Test ở một môi trường kiểm soát với các kích thước khác nhau.

**Cách xử lý:** ưu tiên chặn body quá lớn **ở proxy trước khi forward**, đồng thời điều chỉnh swallow/timeout có giới hạn khi cần để trả lỗi rõ ràng. Không đặt swallow vô hạn mà chưa có body limit upstream đáng tin cậy.

### Tình huống E: form nhỏ bị lỗi vì số tham số quá lớn

**Bối cảnh:** request URL-encoded chỉ vài trăm KiB nhưng chứa hàng nghìn key-value; controller nhận thiếu tham số hoặc request fail.

**Nguyên nhân có thể:** maxParameterCount bị vượt, parser từ chối hoặc bỏ parameter tùy cấu hình và phiên bản. Tổng bytes dưới maxPostSize không bảo đảm số parameter được phép.

**Cách xử lý:** giảm thiết kế form bất hợp lý, đặt maxParameterCount phù hợp với use case thật, bật hành vi từ chối rõ ràng nếu phiên bản hỗ trợ và test handler không xử lý dữ liệu thiếu như dữ liệu hợp lệ.

### Tình huống F: request bị chậm toàn hệ thống sau khi mở tính năng upload

**Bối cảnh:** CPU/heap chưa cao nhưng độ trễ API tăng; ThreadPool của Connector có nhiều worker busy, disk I/O cao.

**Giả thuyết:** upload/scan blocking đang dùng chung pool với API ngắn. Nhiều request nhỏ nhưng thời gian sống dài khiến throughput của pool giảm.

**Cách xử lý:** quan sát busy threads, I/O wait, request concurrency; chuyển scan/transcode sang workers có quota; tạo concurrency limit cho upload; cân nhắc kiến trúc direct-to-object-storage bằng URL có thời hạn và chính sách bảo mật/size riêng nếu phù hợp. Không tăng maxThreads vô hạn để xử lý thiếu công suất disk hoặc scan service.

## 17. Checklist trước khi đưa giới hạn vào production

1. Lập danh mục endpoint nhận form, JSON, multipart, binary và file import/download.
2. Với mỗi endpoint, ghi giới hạn URL, headers, số parameter, body bytes, file bytes, số part và số file.
3. Xác định lớp thực thi từng giới hạn: CDN/WAF, proxy, Connector, Servlet/framework, application, storage.
4. Kiểm tra version Tomcat và support của từng Connector attribute, đặc biệt maxPartCount/maxPartHeaderSize nếu có.
5. Không xem maxPostSize là tổng body limit cho mọi Content-Type.
6. Cấu hình MultipartConfig hoặc parser tương ứng cho upload; dùng maxFileSize và maxRequestSize riêng.
7. Kiểm tra temp location, RAM threshold, file count, inode/bytes quota và cleanup của các luồng lỗi.
8. Đặt rate limit, concurrency limit, timeout và backpressure phù hợp workload.
9. Giới hạn quyền ghi của Tomcat; cất uploaded files ngoài webroot và quét/validate trước khi dùng.
10. Hạn chế truy cập trực tiếp backend, tránh bypass các body limits ở proxy.
11. Thử file ở ngưỡng, vượt một byte, nhiều part nhỏ, JSON lớn, chunked và client chậm ở môi trường test.
12. Kiểm tra HTTP 413/400/431/408/429/503 cùng log nguồn phát sinh, không chỉ status cuối.
13. Kiểm tra maxSwallowSize và trải nghiệm response khi upload bị từ chối, tránh giải pháp swallow vô hạn.
14. Kiểm thử session, authentication, CSRF và ownership trước khi nhận upload.
15. Kiểm thử tài nguyên đồng thời: worker busy, connections, heap, temp disk, inode và downstream queue.
16. Xác minh policy nhất quán trên các node, protocol HTTP/1.1/HTTP/2 và các đường public/backend.
17. Dùng structured logs có request ID, reason, limit và node; không log body hoặc bí mật.
18. Có dashboard/alert cho temp disk, số file tồn, upload reject rate, error spikes và endpoint latency.
19. Chuẩn bị rollback khi ngưỡng mới làm hỏng chức năng hợp lệ; không rollback bằng cách bỏ toàn bộ bảo vệ.
20. Định kỳ rà lại giới hạn khi product, traffic, định dạng dữ liệu, framework hoặc phiên bản Tomcat thay đổi.

## 18. Nguồn tài liệu để đối chiếu khi vận hành

- Apache Tomcat 10.1, HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1, HTTP/2 Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http2.html
- Apache Tomcat 10.1, Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1, Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Jakarta Servlet Specification và API (MultipartConfig, Part): https://jakarta.ee/specifications/servlet/
- HTTP Semantics, RFC 9110 (413, 414, 431, 408 và phản hồi lỗi): https://www.rfc-editor.org/rfc/rfc9110
- Nginx ngx_http_core_module (client_max_body_size, body buffering): https://nginx.org/en/docs/http/ngx_http_core_module.html

Các URL là điểm bắt đầu để tra cứu. Khi thực sự chỉnh server.xml hoặc proxy, phải xem **tài liệu đúng nhánh và bản vá** của Tomcat, framework và proxy đang chạy. Các bản Tomcat khác nhau có thể thêm giới hạn hoặc thay mặc định do cập nhật bảo mật. Việc có một property trong file cấu hình không đủ để chứng minh nó đang được áp dụng; hãy kiểm tra startup log và kiểm thử request ở giới hạn.

## Kết luận

Giới hạn kích thước request và upload là một **bài toán phối hợp nhiều tầng**, không phải đặt duy nhất một con số ở Tomcat. maxPostSize chỉ kiểm soát những body mà Tomcat parse thành parameter theo phạm vi hỗ trợ; maxHttpRequestHeaderSize và maxParameterCount bảo vệ những chi phí khác; MultipartConfig giới hạn file và tổng multipart request; maxSwallowSize tác động cách Tomcat xử lý body chưa đọc sau khi từ chối, không phải upload cap. Reverse proxy cần chặn body thô sớm, còn ứng dụng phải kiểm tra nội dung, quyền truy cập và quota. Cuối cùng, **size limit + rate/concurrency limit + timeout + RAM/disk monitoring** mới giúp hệ thống vừa chấp nhận upload hợp lệ vừa chống cạn tài nguyên khi nhận nhiều request lớn, chậm hoặc độc hại.
