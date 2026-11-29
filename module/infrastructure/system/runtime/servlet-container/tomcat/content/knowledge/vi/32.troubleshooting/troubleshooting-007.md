# 413 và các giới hạn upload không thống nhất

HTTP `413 Content Too Large` (trước đây thường được gọi là `Payload Too Large`) cho biết một thành phần trên đường đi của request từ chối xử lý nội dung vì kích thước vượt giới hạn mà thành phần đó cho phép. Với ứng dụng Java chạy trên Apache Tomcat, giới hạn có thể nằm ở CDN, WAF, API gateway, load balancer, reverse proxy, Tomcat hoặc bộ xử lý multipart của ứng dụng.

Vì vậy, tăng một tham số trong `server.xml` không đảm bảo lỗi biến mất. Một request chỉ được chấp nhận khi nó đi qua tất cả các tầng có giới hạn liên quan. Nếu mỗi tầng dùng một giá trị hoặc một cách tính khác nhau, người dùng có thể upload được file nhỏ nhưng thất bại với file lớn hơn, chỉ một số endpoint lỗi, hoặc lỗi xuất hiện không ổn định giữa các instance.

Sau bài học này, bạn có thể xác định tầng phát sinh lỗi 413, phân biệt giới hạn kích thước file với giới hạn toàn request, cấu hình Tomcat và ứng dụng đúng vai trò, đồng bộ giới hạn ở proxy và xây dựng phép thử để xác nhận cấu hình.

## 1. Xác định đường đi của request

Trong môi trường production, request upload thường đi qua nhiều thành phần trước khi tới servlet:

```mermaid
flowchart LR
    C[Client / Browser] --> E[CDN / WAF / API Gateway]
    E --> L[Load Balancer]
    L --> P[Ingress / Nginx / Apache]
    P --> T[Tomcat Connector]
    T --> S[Servlet / Spring Multipart]
    S --> A[Application Storage]
```

Mỗi tầng có thể áp dụng một chính sách riêng. Ví dụ, Nginx có thể từ chối body trước khi chuyển tiếp request; Tomcat có thể giới hạn dữ liệu được phân tích thành tham số; Servlet có thể từ chối một part quá lớn; Spring có thể áp dụng giới hạn cho từng file và toàn bộ multipart request.

Mã trạng thái 413 tự nó không xác định được tầng gây lỗi. Reverse proxy thường tạo phản hồi 413 trực tiếp. Ở tầng ứng dụng, ngoại lệ do multipart parser hoặc container phát sinh có thể được ánh xạ thành một mã HTTP khác nếu ứng dụng không xử lý ngoại lệ đó. Hãy dùng log, response header và dấu vết request để xác định nơi từ chối.

## 2. Phân biệt các loại giới hạn

Trước khi chỉnh cấu hình, cần xác định con số mà hệ thống đang giới hạn là gì.

| Loại giới hạn | Nội dung được tính | Ví dụ |
|---|---|---|
| Kích thước file | Số byte của từng file được upload | Một file PDF tối đa 100 MiB |
| Kích thước request | Toàn bộ HTTP request body | Các file, boundary multipart và field biểu mẫu trong cùng request |
| Kích thước form được phân tích | Dữ liệu POST mà container chuyển thành request parameters | Các trường `application/x-www-form-urlencoded` hoặc multipart được truy cập qua API tham số |
| Số lượng part hoặc tham số | Số trường, part hoặc parameter | Một request chứa quá nhiều trường nhỏ |
| Dữ liệu Tomcat đọc bỏ | Phần body Tomcat tiếp tục tiêu thụ sau khi xử lý request đã bị dừng | Phần còn lại của một upload bị ứng dụng từ chối |

Một file có kích thước 100 MiB không đồng nghĩa request body có đúng 100 MiB. Với `multipart/form-data`, body còn chứa boundary, header của từng part, tên trường và các field bổ sung. Nếu gửi nhiều file trong cùng request, tổng kích thước còn lớn hơn. Do đó, giới hạn toàn request thường phải cao hơn giới hạn của một file.

Ngoài ra, không phải mọi giới hạn đều đo cùng một dữ liệu. `maxPostSize` của Tomcat liên quan đến việc phân tích POST body thành request parameters; nó không phải giới hạn tổng quát cho mọi loại request body. `maxSwallowSize` kiểm soát lượng dữ liệu Tomcat đọc bỏ sau khi request bị hủy xử lý; nó không quyết định file upload được chấp nhận lớn đến đâu.

## 3. Các tầng thường tạo ra giới hạn

### 3.1. CDN, WAF, gateway và load balancer

Các dịch vụ đứng trước cụm ứng dụng có thể có giới hạn body riêng, giới hạn theo gói dịch vụ hoặc chính sách WAF. Một số giới hạn không nằm trong repository của ứng dụng và không thể thay đổi bằng cấu hình Tomcat. Cần kiểm tra cấu hình của từng dịch vụ, kể cả giới hạn theo route, phương thức HTTP hoặc loại nội dung.

Nếu hệ thống chỉ lỗi khi truy cập qua hostname production nhưng hoạt động khi gọi một endpoint nội bộ trong môi trường thử nghiệm, hãy kiểm tra các tầng trung gian trước. Chỉ thực hiện phép so sánh bỏ qua proxy trong mạng kiểm thử hoặc theo quy trình vận hành được phép; không mở connector Tomcat trực tiếp ra Internet để chẩn đoán.

### 3.2. Nginx và ingress controller

Nginx sử dụng `client_max_body_size` để giới hạn kích thước request body. Khi vượt giới hạn, Nginx trả về 413 và thường ghi thông báo tương tự `client intended to send too large body` trong error log.

Ví dụ cấu hình cho một route upload:

```nginx
server {
    listen 443 ssl;
    server_name app.example.internal;

    location /api/files/ {
        client_max_body_size 115m;
        proxy_pass http://tomcat_backend;
    }
}
```

`client_max_body_size` có thể được đặt ở cấp `http`, `server` hoặc `location`. Giá trị ở phạm vi cụ thể hơn có thể ghi đè giá trị ở phạm vi rộng hơn, vì vậy hãy kiểm tra cấu hình thực tế sau khi ghép các file include. Giá trị `0` tắt kiểm tra kích thước của Nginx; không nên dùng nó như cách sửa lỗi mặc định vì request lớn không còn được chặn ở tầng này.

Nếu dùng NGINX Ingress Controller, annotation thường được dùng cho từng Ingress là:

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "115m"
```

Tên annotation và cách áp dụng phụ thuộc ingress controller đang cài đặt. Hãy xác nhận controller thực tế là NGINX Ingress, sau đó kiểm tra event, log và cấu hình đã render; annotation dành cho một controller sẽ không có tác dụng với controller khác.

### 3.3. Apache HTTP Server

Nếu Apache HTTP Server đứng trước Tomcat, kiểm tra `LimitRequestBody` trong virtual host, directory hoặc location tương ứng. Chỉ chỉnh đúng phạm vi đang xử lý route upload. Khi Apache proxy request tới Tomcat, giới hạn của Apache vẫn có thể từ chối body trước khi Tomcat nhận request.

### 3.4. Tomcat Connector

Tomcat có một số thuộc tính thường bị nhầm với nhau:

| Thuộc tính | Vai trò | Cách hiểu khi xử lý upload |
|---|---|---|
| `maxPostSize` | Giới hạn POST body được container xử lý thành request parameters | Có liên quan khi container phân tích form parameters; không phải giới hạn tổng quát cho mọi body được đọc bằng `getInputStream()` |
| `maxSwallowSize` | Lượng body tối đa Tomcat đọc bỏ khi request đã bị hủy xử lý | Có thể ảnh hưởng việc kết nối được giữ hay bị đóng sau khi upload bị từ chối; không làm tăng giới hạn file được chấp nhận |
| `maxParameterCount` | Số lượng request parameters tối đa | Giới hạn số tham số, không phải số byte của file |

Trong các phiên bản Tomcat phổ biến, `maxPostSize` và `maxSwallowSize` có giá trị mặc định 2 MiB; hãy xác nhận tài liệu đúng với phiên bản đang chạy. Ví dụ cấu hình Connector trong `conf/server.xml`:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxPostSize="115343360"
    maxSwallowSize="120586240"
    connectionTimeout="20000"
    redirectPort="8443" />
```

Trong ví dụ, `maxPostSize` là 110 MiB và `maxSwallowSize` là 115 MiB. Các con số chỉ minh họa cách biểu diễn bằng byte; hãy chọn giá trị theo chính sách upload của hệ thống. Chỉ tăng `maxPostSize` khi đường xử lý thực sự cần Tomcat phân tích form thành parameters. Với upload dạng raw stream, giới hạn này không thay thế giới hạn do ứng dụng hoặc proxy áp dụng.

`maxSwallowSize` cần được đặt có chủ đích. Khi ứng dụng từ chối request sớm, Tomcat có thể cần đọc bỏ phần body còn lại để hoàn tất request và tái sử dụng kết nối. Nếu phần dữ liệu còn lại vượt `maxSwallowSize`, kết nối có thể bị đóng hoặc reset khiến client không nhận được phản hồi lỗi như mong đợi. Đặt giới hạn đủ cho kích thước request tối đa đã cho phép, đồng thời cân nhắc băng thông và khả năng bị lạm dụng. Tránh đặt `-1` (không giới hạn) nếu chưa đánh giá tác động tài nguyên.

### 3.5. Servlet multipart và Spring Boot

Với Servlet API, `@MultipartConfig` khai báo giới hạn cho việc xử lý multipart:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/files")
@MultipartConfig(
    location = "/var/lib/myapp/upload-tmp",
    fileSizeThreshold = 0,
    maxFileSize = 100L * 1024 * 1024,
    maxRequestSize = 110L * 1024 * 1024
)
public class FileUploadServlet extends HttpServlet {
    // Xử lý request.getParts() và lưu file theo chính sách của ứng dụng.
}
```

Thư mục `location` phải tồn tại, có quyền ghi phù hợp và có đủ dung lượng. `maxFileSize` áp dụng cho từng file part; `maxRequestSize` áp dụng cho toàn multipart request. Khi dùng `request.getParts()`, cần cấu hình multipart đúng theo Servlet API và kiểm tra cách ứng dụng xử lý ngoại lệ `IllegalStateException` hoặc `ServletException` khi vượt giới hạn.

Đoạn mã dùng namespace `jakarta.servlet` dành cho các phiên bản Tomcat hỗ trợ Jakarta Servlet (Tomcat 10 trở lên). Với ứng dụng chạy trên Tomcat 9, dùng các package `javax.servlet` tương ứng và API Servlet mà phiên bản đó hỗ trợ.

Với Spring Boot, có thể khai báo giới hạn multipart một cách tường minh trong `application.properties`:

```properties
spring.servlet.multipart.max-file-size=100MB
spring.servlet.multipart.max-request-size=110MB
```

Hai thuộc tính này lần lượt giới hạn kích thước mỗi file và toàn bộ multipart request. Cú pháp `MB` được Spring Boot chuyển đổi thành đơn vị dữ liệu; hãy dùng cùng một quy ước đơn vị khi so sánh với cấu hình proxy vốn thường dùng MiB. Tên thuộc tính và khả năng cấu hình Tomcat có thể khác theo phiên bản Spring Boot, vì vậy kiểm tra metadata cấu hình của đúng phiên bản ứng dụng trước khi triển khai.

Nếu ứng dụng cần điều chỉnh thêm thuộc tính Tomcat trong Spring Boot, `server.tomcat.max-http-form-post-size` ánh xạ tới giới hạn POST form của connector ở các phiên bản hỗ trợ thuộc tính này. `server.tomcat.max-swallow-size` điều chỉnh lượng body Tomcat đọc bỏ. Chỉ thêm chúng khi đã xác định rõ hành vi cần thay đổi; hai thuộc tính này không thay thế `spring.servlet.multipart.max-file-size` và `spring.servlet.multipart.max-request-size`.

## 4. Quy trình tìm tầng gây lỗi 413

Thực hiện theo thứ tự để tránh thay đổi nhiều giới hạn cùng lúc.

1. **Ghi nhận request lỗi.** Thu thập endpoint, HTTP method, thời điểm, kích thước file, số file, tổng kích thước request dự kiến, `Content-Type`, response status, response body, response headers và request ID. Không ghi nội dung file hoặc thông tin xác thực vào log.
2. **Xác định tầng đã nhận request.** Tra access log và error log theo timestamp, request ID hoặc địa chỉ client tại CDN/WAF, load balancer, ingress/reverse proxy và Tomcat. Nếu proxy ghi nhận lỗi body quá lớn và Tomcat không có dấu vết tương ứng, nhiều khả năng request bị chặn trước Tomcat. Hãy xác nhận log Tomcat đang bật, đúng instance và đúng khoảng thời gian trước khi kết luận.
3. **Đọc thông điệp lỗi.** Nginx có thể ghi `client intended to send too large body`. Ở ứng dụng Java, tìm các lỗi multipart như `SizeLimitExceededException`, `MaxUploadSizeExceededException`, `IllegalStateException` hoặc ngoại lệ được bọc trong `MultipartException`. Thông điệp và stack trace giúp phân biệt parser của ứng dụng với giới hạn ở proxy.
4. **So sánh theo ngưỡng.** Dùng cùng một endpoint và cùng định dạng request, thử một file nhỏ hơn ngưỡng dự kiến, một file sát ngưỡng và một file lớn hơn ngưỡng. Thử thêm trường hợp nhiều file để phát hiện giới hạn tổng request. Không chỉ dựa vào kích thước file hiển thị trong giao diện.
5. **Khoanh vùng theo môi trường.** Trong staging, so sánh đường đi qua proxy với đường đi nội bộ được kiểm soát. Nếu chỉ đường đi qua proxy lỗi, kiểm tra giới hạn proxy/gateway. Nếu request tới Tomcat nhưng multipart parser từ chối, kiểm tra cấu hình Servlet hoặc Spring. Nếu lỗi chỉ xảy ra trên một số lần gọi, so sánh cấu hình giữa các instance và các route.
6. **Thay đổi một tầng, kiểm tra lại.** Sau mỗi thay đổi, xác nhận cấu hình đã được nạp, thử lại đúng request gây lỗi và đọc log của tầng vừa thay đổi. Tránh tăng đồng loạt mọi giới hạn vì sẽ làm mất dấu nguyên nhân và có thể mở rộng bề mặt tiêu thụ tài nguyên.

## 5. Đồng bộ giới hạn bằng một chính sách rõ ràng

Giả sử sản phẩm cho phép một file tối đa 100 MiB và một request multipart tối đa 110 MiB. Có thể thiết kế các ngưỡng như sau:

| Tầng | Ví dụ giới hạn | Lý do |
|---|---:|---|
| Ứng dụng: mỗi file | 100 MiB | Quy tắc nghiệp vụ đối với một file |
| Ứng dụng: toàn request | 110 MiB | Chừa chỗ cho multipart overhead và các field bổ sung |
| Nginx/Ingress | 115 MiB | Cao hơn giới hạn request của ứng dụng một khoảng nhỏ |
| Tomcat `maxPostSize` | 110 MiB nếu cần phân tích form parameters | Cho phép container phân tích lượng form body được ứng dụng hỗ trợ |
| Tomcat `maxSwallowSize` | Theo request tối đa được phép và chính sách đóng kết nối | Cho Tomcat đọc bỏ phần body còn lại trong trường hợp request bị từ chối |

Đây là ví dụ, không phải bộ giá trị áp dụng cho mọi hệ thống. Giới hạn hiệu lực thường là giới hạn thấp nhất trong các tầng thực sự kiểm tra loại body đó. Riêng `maxSwallowSize` không tham gia vào phép tính giới hạn chấp nhận upload; nó điều khiển hành vi đọc bỏ body sau khi xử lý bị dừng.

Khi thống nhất chính sách, hãy ghi rõ ba điều: kích thước tối đa của một file, kích thước tối đa của toàn request và số lượng file/part tối đa. Chọn đơn vị cụ thể và quy đổi về byte khi đối chiếu. Ví dụ, 100 MiB bằng `104857600` byte; 110 MiB bằng `115343360` byte. Tránh so sánh chuỗi `100MB`, `100m` và `100000000` như thể chúng luôn biểu diễn cùng một số byte.

Nếu upload đi qua nhiều instance Tomcat hoặc nhiều ingress replica, triển khai cấu hình đồng nhất cho tất cả instance. Một số request thành công và một số request thất bại dù dùng cùng file thường là dấu hiệu cần kiểm tra cấu hình lệch giữa các node, route hoặc phiên bản deployment.

## 6. Kiểm thử sau khi thay đổi

Có thể dùng `curl` để kiểm tra endpoint multipart từ một môi trường được phép:

```bash
curl -v \
  -F "file=@./sample-99m.bin" \
  https://app.example.internal/api/files
```

Lặp lại với file sát ngưỡng và file vượt ngưỡng. Chuẩn bị file thử nghiệm có kích thước đã biết; không dùng dữ liệu khách hàng hoặc file nhạy cảm. Ghi nhận status, response headers, request ID và log tương ứng ở từng tầng.

Một bộ kiểm thử tối thiểu nên bao gồm:

- File nhỏ hơn giới hạn một file: request được xử lý thành công.
- File đúng sát giới hạn: xác nhận cách tính byte và đơn vị.
- File lớn hơn giới hạn một file: ứng dụng từ chối theo quy tắc đã thiết kế và trả lỗi dễ hiểu.
- Nhiều file mà từng file hợp lệ nhưng tổng request vượt giới hạn: toàn request bị từ chối.
- Nhiều field nhỏ hoặc nhiều part: xác nhận giới hạn số lượng part/parameter độc lập với giới hạn byte.
- Upload bị từ chối sớm: xác nhận client nhận được phản hồi phù hợp, kết nối không bị reset ngoài dự kiến và Tomcat không tiêu thụ tài nguyên quá mức.

Nếu ứng dụng có hỗ trợ upload theo chunk hoặc resumable upload, kiểm thử riêng kích thước từng chunk, tổng kích thước file sau ghép, thứ tự chunk, timeout và khả năng tiếp tục sau khi mất kết nối. Giới hạn của một request chunk không đồng nghĩa với giới hạn tổng file cuối cùng.

## 7. Các lỗi cấu hình thường gặp

**Chỉ tăng giới hạn Nginx.** Request đã tới Tomcat nhưng Spring vẫn từ chối vì `max-file-size` hoặc `max-request-size` thấp hơn. Hãy đối chiếu tất cả tầng có liên quan.

**Tăng `maxSwallowSize` để cho phép file lớn hơn.** Thuộc tính này chỉ kiểm soát lượng body Tomcat đọc bỏ sau khi request bị hủy xử lý. Cần điều chỉnh giới hạn multipart hoặc giới hạn ở tầng thực sự từ chối file.

**Tăng `maxPostSize` cho mọi loại upload.** Thuộc tính này liên quan đến phân tích POST thành parameters. Với raw stream được đọc bằng `getInputStream()`, hãy kiểm tra giới hạn ở ứng dụng, proxy và các bộ đọc stream.

**Đặt giới hạn file bằng giới hạn request.** Multipart overhead và các file bổ sung có thể khiến toàn request vượt ngưỡng dù từng file vẫn hợp lệ. Hãy định nghĩa riêng hai giá trị.

**Dùng giá trị không giới hạn để hết lỗi.** Các giá trị như `-1` hoặc `0` có ý nghĩa khác nhau tùy thuộc thuộc tính và sản phẩm. Chúng có thể khiến một endpoint nhận body rất lớn, làm tăng nguy cơ cạn dung lượng tạm, bộ nhớ, băng thông hoặc worker thread. Chỉ dùng khi tài liệu của đúng thành phần xác nhận ý nghĩa và đã có biện pháp kiểm soát khác.

**Chỉ sửa một node.** Khi traffic được phân phối qua nhiều Tomcat hoặc ingress replica, cấu hình không đồng nhất gây lỗi ngẫu nhiên. Hãy kiểm tra cấu hình hiệu lực trên toàn bộ instance sau deployment.

**Không kiểm tra route cụ thể.** Một `location` Nginx, Ingress hoặc cấu hình ứng dụng có thể ghi đè giới hạn chung. Kiểm tra đúng hostname, path, HTTP method và phiên bản đang phục vụ request.

## 8. Bảo vệ tài nguyên khi cho phép upload lớn

Tăng giới hạn đồng nghĩa hệ thống phải tiếp nhận và xử lý nhiều dữ liệu hơn. Hãy giới hạn kích thước theo nhu cầu nghiệp vụ, xác thực và phân quyền trước khi lưu file, áp dụng quota theo người dùng hoặc tenant, giới hạn số upload đồng thời và đặt timeout phù hợp. Theo dõi dung lượng ổ đĩa tạm, bộ nhớ, băng thông, thời gian xử lý và tỷ lệ lỗi upload.

Tránh đọc toàn bộ file vào heap nếu không cần thiết. Ưu tiên streaming tới vùng lưu trữ tạm hoặc object storage, kiểm tra dung lượng trước khi ghi, xóa file tạm khi request thất bại và có tiến trình dọn dẹp file mồ côi. Xác thực loại file dựa trên nội dung thực tế, kiểm tra tên file, ngăn path traversal và thực hiện quét mã độc theo chính sách của hệ thống. Không tin hoàn toàn vào phần mở rộng hoặc `Content-Type` do client gửi.

Với file rất lớn, cân nhắc upload trực tiếp tới object storage bằng URL ký có thời hạn hoặc giao thức upload theo chunk/resume. Cách này giảm tải cho Tomcat, nhưng vẫn cần giới hạn kích thước tổng, quyền truy cập, thời hạn URL và bước xác minh file sau upload.

Khi trả lỗi cho client, cung cấp thông báo có thể hành động, ví dụ kích thước tối đa được phép và request ID để hỗ trợ tra cứu. Không trả stack trace, đường dẫn nội bộ hoặc thông tin cấu hình nhạy cảm trong response.

## 9. Checklist xử lý sự cố

- [ ] Xác định chính xác request lỗi: route, method, số file, kích thước từng file và tổng request.
- [ ] Tìm tầng phát sinh phản hồi hoặc ngoại lệ bằng request ID và log theo thời điểm.
- [ ] Kiểm tra giới hạn ở CDN/WAF/gateway, load balancer, ingress/reverse proxy, Tomcat và ứng dụng.
- [ ] Phân biệt `max-file-size`, `max-request-size`, `maxPostSize`, `maxSwallowSize` và giới hạn số part/parameter.
- [ ] Quy đổi các giá trị về byte, tính multipart overhead và xác định ngưỡng hiệu lực.
- [ ] Cập nhật cấu hình đúng route và đồng nhất trên tất cả instance.
- [ ] Kiểm thử dưới ngưỡng, sát ngưỡng, vượt ngưỡng và trường hợp nhiều file.
- [ ] Kiểm tra phản hồi của client, log, kết nối, dung lượng tạm và tài nguyên khi request bị từ chối.

Khi xử lý đúng, nhóm vận hành có thể chỉ ra thành phần nào từ chối request, giới hạn nào đã bị vượt và cấu hình nào cần thay đổi. Việc duy trì một chính sách kích thước rõ ràng giữa proxy, Tomcat và ứng dụng giúp lỗi 413 có thể dự đoán, kiểm thử và theo dõi được trong production.
