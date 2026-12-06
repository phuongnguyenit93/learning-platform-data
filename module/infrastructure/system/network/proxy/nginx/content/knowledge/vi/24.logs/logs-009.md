# Chọn mức error_log và điều kiện dùng debug log

Khi một request gặp lỗi, access log cho biết Nginx đã trả status nào và mất bao lâu; error log thường giải thích điều gì đã xảy ra bên trong Nginx hoặc khi giao tiếp với backend. Ví dụ, access log có thể ghi status 502, còn error log cho biết Nginx không kết nối được tới upstream, upstream timeout hay backend đóng kết nối sớm.

Nginx cho phép chọn **mức độ nghiêm trọng** của thông báo qua directive **error_log**. Mức này quyết định thông báo nào được ghi. Khi cần điều tra sâu hơn, có thể bật **debug log**, nhưng chỉ khi binary Nginx có hỗ trợ debug và nên giới hạn vào kết nối đang được kiểm tra.

Mục tiêu là chọn mức log đủ để phát hiện và chẩn đoán sự cố, đồng thời kiểm soát dung lượng, chi phí I/O và dữ liệu nhạy cảm trong log.

## 1. Error log dùng để làm gì?

Error log ghi thông báo về hoạt động nội bộ của Nginx và những tình huống bất thường trong quá trình xử lý request. Những nội dung thường gặp gồm:

- Lỗi đọc file, quyền truy cập hoặc đường dẫn không tồn tại.
- Lỗi kết nối, timeout hoặc đóng kết nối bất thường từ upstream.
- Lỗi TLS handshake, chứng chỉ hoặc cấu hình giao thức.
- Lỗi khi phân tích request hoặc xử lý header.
- Cảnh báo về giới hạn tài nguyên, worker, socket hoặc buffer.
- Thông báo khi Nginx khởi động, reload hoặc dừng.

Access log và error log trả lời các câu hỏi bổ sung cho nhau:

| Nguồn | Câu hỏi chính | Ví dụ thông tin |
|---|---|---|
| Access log | Client nhận được kết quả gì? | Status 200, 404, 429, 502; request time; byte gửi |
| Error log | Nginx gặp vấn đề gì trong quá trình xử lý? | connect() failed, upstream timed out, permission denied |
| Log ứng dụng | Backend xử lý nghiệp vụ ra sao? | Lỗi truy vấn DB, exception, lỗi xác thực hoặc mã trạng thái nghiệp vụ |

Khi điều tra một lỗi 502, hãy tìm request tương ứng trong access log rồi đối chiếu thời điểm, client, request line và upstream với error log. Sau đó kiểm tra log backend. Một dòng 502 đơn lẻ không đủ để kết luận backend hỏng; nguyên nhân có thể nằm ở mạng, DNS, cấu hình proxy, TLS hoặc thời gian xử lý.

## 2. Cú pháp và ý nghĩa của mức log

Cú pháp cơ bản:

~~~nginx
error_log file [level];
~~~

- **file** là đường dẫn file log hoặc một đích được hỗ trợ như **stderr** hay **syslog**.
- **level** là ngưỡng mức độ nghiêm trọng. Nếu bỏ qua, Nginx dùng mức mặc định **error**.

Các mức log từ ít nghiêm trọng nhất đến nghiêm trọng nhất:

| Mức | Ý nghĩa khái quát | Tình huống thường gặp |
|---|---|---|
| **debug** | Thông tin chi tiết phục vụ phân tích luồng xử lý | Điều tra sâu một kết nối hoặc lỗi khó tái hiện |
| **info** | Thông tin vận hành có mức chi tiết cao | Quan sát tạm thời khi cần thêm ngữ cảnh |
| **notice** | Sự kiện đáng chú ý trong hoạt động | Khởi động, reload hoặc sự kiện vận hành |
| **warn** | Điều kiện bất thường cần chú ý nhưng chưa nhất thiết làm request thất bại | Một số tình huống client/upstream bất thường |
| **error** | Lỗi trong quá trình xử lý request hoặc hệ thống | Kết nối upstream thất bại, lỗi đọc file |
| **crit** | Lỗi nghiêm trọng cần xử lý sớm | Tình trạng ảnh hưởng lớn tới hoạt động |
| **alert** | Sự cố cần hành động ngay | Trạng thái nghiêm trọng đòi hỏi can thiệp |
| **emerg** | Tình trạng khẩn cấp, hệ thống có thể không hoạt động được | Lỗi ở mức nghiêm trọng nhất |

Mức được chọn là **ngưỡng lọc**: Nginx ghi thông báo ở mức đó và các mức nghiêm trọng hơn. Ví dụ:

~~~text
debug  -> ghi mọi mức
info   -> info, notice, warn, error, crit, alert, emerg
notice -> notice, warn, error, crit, alert, emerg
warn   -> warn, error, crit, alert, emerg
error  -> error, crit, alert, emerg
crit   -> crit, alert, emerg
alert  -> alert, emerg
emerg  -> chỉ emerg
~~~

- **error** ghi error, crit, alert và emerg.
- **warn** ghi warn cùng tất cả mức nghiêm trọng hơn.
- **info** ghi từ info trở lên, do đó bao gồm notice, warn, error và các mức nghiêm trọng hơn.
- **debug** là mức chi tiết nhất, tạo ra lượng thông tin lớn hơn nhiều.

Giảm ngưỡng từ error xuống info làm xuất hiện nhiều thông báo hơn. Tăng ngưỡng từ warn lên error làm giảm số thông báo được ghi. Mức log không thay đổi hành vi xử lý request; nó chỉ quyết định thông báo nào được lưu.

## 3. Chọn mức error_log theo môi trường

Không có một mức duy nhất phù hợp với mọi hệ thống. Hãy chọn theo mục đích vận hành, lượng traffic và khả năng lưu trữ.

| Môi trường hoặc mục tiêu | Mức có thể bắt đầu | Cách sử dụng |
|---|---|---|
| Production thông thường | **error** hoặc **warn** | Giữ lại lỗi và các cảnh báo cần chú ý; chọn theo yêu cầu vận hành |
| Staging hoặc kiểm thử tích hợp | **notice** hoặc **info** khi cần | Thu thập thêm sự kiện trong giai đoạn kiểm thử, sau đó đánh giá lại |
| Điều tra một lỗi cụ thể | **debug** có giới hạn | Bật trong thời gian ngắn và khoanh vùng kết nối |
| Hệ thống có lượng request lớn | **warn** hoặc **error** | Tránh tạo log nhiễu; bổ sung metrics và tracing để quan sát |
| Sự cố nghiêm trọng | Tăng chi tiết có kiểm soát | Thu thập bằng chứng cần thiết, sau đó trả về mức vận hành bình thường |

Mức mặc định **error** là điểm khởi đầu phổ biến nếu chưa có chính sách riêng. Chọn **warn** khi đội vận hành muốn thấy cả cảnh báo. Chỉ hạ xuống **info** khi có câu hỏi cụ thể cần giải đáp; không nên giữ mức chi tiết cao chỉ vì muốn “có càng nhiều log càng tốt”.

Mức **debug** không phải mức production mặc định. Một hệ thống có nhiều request có thể tạo ra lượng debug log rất lớn, làm tăng I/O, sử dụng dung lượng đĩa, khiến việc tìm thông báo quan trọng khó hơn và có thể ghi ra thông tin nhạy cảm.

## 4. Đặt error_log ở đúng context

Directive **error_log** có thể được khai báo ở các context phù hợp như **main**, **http**, **server** và **location**; Nginx cũng hỗ trợ các context tương ứng cho những module như stream hoặc mail khi được build.

Ví dụ đặt mức mặc định ở cấp chính:

~~~nginx
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    server {
        listen 80;
        server_name app.example.com;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Có thể đặt đích và mức log riêng cho một virtual host:

~~~nginx
http {
    server {
        listen 80;
        server_name api.example.com;

        error_log /var/log/nginx/api-error.log error;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Hoặc ghi log riêng cho một location đang có vấn đề:

~~~nginx
http {
    server {
        listen 80;
        server_name app.example.com;

        error_log /var/log/nginx/app-error.log warn;

        location /reports/ {
            error_log /var/log/nginx/reports-error.log info;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Trong ví dụ cuối, request được xử lý tại /reports/ dùng cấu hình error log của location đó. Các phần khác của server tiếp tục dùng cấu hình ở cấp server.

### 4.1. Quy tắc kế thừa

Nếu context hiện tại không khai báo **error_log**, Nginx kế thừa cấu hình từ context cha. Khi khai báo một **error_log** tại context con, cấu hình đó thay thế cấu hình được kế thừa cho context tương ứng.

Điều này có nghĩa một location có thể ghi sang file riêng và dùng mức khác với server block. Tuy nhiên, nếu đặt cấu hình riêng ở quá nhiều location, log bị chia nhỏ và khó tổng hợp. Chỉ tách log khi có nhu cầu chẩn đoán hoặc phân quyền rõ ràng.

Trước khi kết luận một file không có log, hãy kiểm tra context đang xử lý request. Có thể request đã đi qua location khác do quy tắc matching, rewrite hoặc internal redirect.

### 4.2. Chọn đích ghi log

Nginx có thể ghi error log vào file, **stderr** hoặc syslog. Ví dụ:

**Ghi file:**

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

**Ghi ra standard error:**

~~~nginx
error_log stderr warn;
~~~

**Gửi tới syslog:**

~~~nginx
error_log syslog:server=192.0.2.20:514,facility=local7,tag=nginx,severity=warn;
~~~

Địa chỉ 192.0.2.20 chỉ là giá trị minh họa; thay bằng syslog collector đã được cấu hình và bảo vệ. Khi chạy Nginx trong container, ghi ra **stderr** thường thuận tiện vì runtime có thể thu thập output của container. Với systemd, log có thể xuất hiện trong journal tùy cấu hình service và cách gói Nginx chuyển hướng output.

Không giả định mọi cài đặt đều ghi vào cùng một file. Hãy kiểm tra cấu hình đang chạy, service unit, container runtime hoặc syslog agent để tìm đúng đích.

## 5. Đọc thông báo error log để khoanh vùng lỗi

Error log thường cung cấp loại thao tác thất bại, mã lỗi hệ điều hành, client, server, request và upstream liên quan. Một số thông báo tiêu biểu:

| Dạng thông báo | Ý nghĩa có thể có | Hướng kiểm tra |
|---|---|---|
| **connect() failed (111: Connection refused) while connecting to upstream** | Nginx không thiết lập được kết nối vì đích từ chối | Kiểm tra backend có đang listen, port, địa chỉ và firewall |
| **upstream timed out while connecting to upstream** | Không hoàn tất kết nối tới backend trong thời gian cho phép | Kiểm tra mạng, backlog, backend và proxy_connect_timeout |
| **upstream timed out while reading response header from upstream** | Backend chưa trả header trong thời gian cho phép | Kiểm tra thời gian xử lý ứng dụng, DB, hàng đợi và proxy_read_timeout |
| **upstream prematurely closed connection** | Upstream đóng kết nối trước khi response hoàn tất | Kiểm tra crash, restart, timeout hoặc lỗi ứng dụng |
| **no live upstreams** | Không còn peer upstream được xem là có thể dùng | Kiểm tra cấu hình upstream, trạng thái peer và lỗi kết nối trước đó |
| **open() failed (13: Permission denied)** | Nginx không có quyền đọc/ghi đường dẫn | Kiểm tra owner, mode, ACL, SELinux hoặc AppArmor |
| **SSL_do_handshake() failed** | TLS handshake thất bại | Kiểm tra certificate, SNI, protocol, cipher và cấu hình TLS hai đầu |
| **client prematurely closed connection** | Client đóng kết nối trước khi Nginx hoàn tất | Kiểm tra client cancel, timeout phía client hoặc mạng; không mặc định coi backend lỗi |

Các ví dụ trên mô tả nhóm nguyên nhân thường gặp; mã lỗi và câu chữ cụ thể có thể khác theo hệ điều hành, phiên bản Nginx và ngữ cảnh.

### 5.1. Phân biệt timeout ở các giai đoạn

Một thông báo timeout cần được đọc cùng cụm từ mô tả thao tác:

- **while connecting to upstream:** Nginx chưa thiết lập được kết nối tới backend.
- **while sending request to upstream:** Nginx gặp vấn đề khi gửi request tới backend, có thể liên quan đến mạng hoặc backend không đọc dữ liệu.
- **while reading response header from upstream:** Nginx đã gửi request nhưng chưa nhận được header response trong thời gian cho phép.
- **while reading upstream:** response body hoặc phần dữ liệu tiếp theo từ upstream không đến đúng thời gian.
- **while sending to client:** việc gửi response về client gặp vấn đề, có thể do client chậm hoặc ngắt kết nối.

Các timeout cấu hình khác nhau giải quyết các giai đoạn khác nhau. Ví dụ **proxy_connect_timeout** áp dụng cho việc kết nối upstream; **proxy_send_timeout** áp dụng giữa các lần ghi request tới upstream; **proxy_read_timeout** áp dụng giữa các lần đọc từ upstream. Không tăng tất cả timeout cùng lúc khi chưa biết giai đoạn nào đang bị chậm.

### 5.2. Đối chiếu với access log

Giả sử access log ghi:

~~~text
status=504 request_time=10.001 upstream_response_time=10.000
~~~

và error log ghi upstream timed out while reading response header. Hai nguồn cùng gợi ý Nginx chờ backend trả header quá thời gian cấu hình. Tiếp theo cần kiểm tra log backend, thời gian truy vấn DB và trạng thái hàng đợi.

Nếu access log ghi request time cao nhưng upstream response time thấp, hãy kiểm tra thời gian client gửi request hoặc nhận response, kích thước response, buffering và đường truyền. Error log có thể không có lỗi tương ứng vì request vẫn hoàn tất bình thường.

Error log mặc định không có một log_format tùy chỉnh như access log và không thể tự chèn mọi biến $request_id vào từng thông báo. Có thể đối chiếu bằng timestamp, địa chỉ client, request line, server, upstream và connection ID nếu thông báo có cung cấp. Để nối log ứng dụng chính xác hơn, ghi $request_id trong access log và chuyển nó tới backend bằng header đã thống nhất.

## 6. Khi nào cần debug log?

Mức **debug** cung cấp thông tin chi tiết về luồng xử lý nội bộ: trạng thái kết nối, đọc/ghi dữ liệu, xử lý request, header và giao tiếp với upstream. Nó phù hợp khi các mức **warn**, **error** hoặc **info** chưa giải thích được một lỗi khó tái hiện.

Các trường hợp có thể cần debug:

- Request bị rewrite hoặc chuyển location không như dự kiến.
- Lỗi chỉ xảy ra với một client hoặc một kiểu kết nối cụ thể.
- Kết nối keepalive hoặc HTTP/2 có hành vi khó tái hiện.
- Nginx và upstream không thống nhất trong quá trình gửi/nhận dữ liệu.
- Lỗi TLS handshake cần xem thêm luồng xử lý ở Nginx.
- Cần xác định thời điểm kết nối bị đóng hoặc request bị hủy.

Debug log không phải công cụ thay thế access log, error log thông thường, metrics hoặc tracing. Hãy dùng nó để trả lời một câu hỏi kỹ thuật cụ thể, trong một khoảng thời gian ngắn.

## 7. Điều kiện để bật debug log

### 7.1. Binary Nginx phải được build với --with-debug

Không phải mọi binary Nginx đều hỗ trợ debug logging. Kiểm tra các tham số build:

~~~bash
nginx -V 2>&1
~~~

Tìm **--with-debug** trong phần configure arguments. Nếu không có, mức **debug** sẽ không cung cấp đầy đủ debug output dù cấu hình có khai báo **error_log ... debug**.

Một số bản phân phối cung cấp binary hoặc package debug riêng. Tên package và cách cài phụ thuộc hệ điều hành; hãy kiểm tra tài liệu của bản phân phối và bảo đảm binary debug có cùng cấu hình module cần thiết trước khi thay thế hoặc chuyển đổi.

Không tự biên dịch và thay binary production trong lúc điều tra nếu chưa có quy trình triển khai, kiểm thử và rollback. Có thể tái hiện trên staging bằng bản build debug trước.

### 7.2. Bật debug log

Cấu hình cơ bản:

~~~nginx
error_log /var/log/nginx/debug.log debug;

events {
    worker_connections 2048;
}

http {
    server {
        listen 8080;
        server_name debug.example.test;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Cấu hình trên đặt mức debug ở cấp chính, nên có thể tạo lượng log rất lớn nếu không giới hạn kết nối được debug. Trước khi reload, kiểm tra quyền ghi file và dung lượng đĩa. Chỉ chạy trong môi trường thử nghiệm hoặc khi đã có kế hoạch thu thập, giới hạn và dừng debug.

### 7.3. Giới hạn debug theo địa chỉ client với debug_connection

Để chỉ thu thập debug cho kết nối đang kiểm tra, dùng directive **debug_connection** trong context **events**:

~~~nginx
error_log /var/log/nginx/debug.log debug;

events {
    worker_connections 2048;
    debug_connection 198.51.100.25;
}

http {
    server {
        listen 8080;
        server_name debug.example.test;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

198.51.100.25 là địa chỉ tài liệu minh họa; thay bằng địa chỉ nguồn mà Nginx nhìn thấy trên kết nối cần theo dõi. Directive hỗ trợ địa chỉ và CIDR; có thể dùng địa chỉ cụ thể để thu hẹp phạm vi.

Nếu Nginx đứng sau load balancer hoặc proxy, địa chỉ peer kết nối tới Nginx có thể là địa chỉ của proxy trung gian. Hãy xác minh địa chỉ nguồn mà Nginx nhận được và phạm vi tin cậy trước khi chọn **debug_connection**. Không mở debug cho một CIDR lớn nếu chỉ cần điều tra một client.

**debug_connection** chỉ chọn những kết nối cần debug; nó không thay thế yêu cầu binary có **--with-debug** và **error_log** phải đặt mức **debug**.

### 7.4. Kế hoạch bật và tắt debug

Một quy trình an toàn:

1. Ghi lại lỗi, thời điểm và điều kiện tái hiện.
2. Xác nhận binary có **--with-debug**.
3. Chọn một client hoặc địa chỉ thử nghiệm cụ thể.
4. Cấu hình **error_log** ở mức debug và **debug_connection** trong **events**.
5. Chạy **nginx -t**; chỉ reload nếu cấu hình hợp lệ.
6. Tạo đúng request gây lỗi và thu thập log trong thời gian ngắn.
7. Dừng tái hiện khi đã đủ dữ liệu; khôi phục mức log bình thường và bỏ **debug_connection**.
8. Chạy **nginx -t**, reload, xác nhận debug log không tiếp tục tăng ngoài dự kiến.
9. Lưu bằng chứng cần thiết ở nơi có kiểm soát truy cập, rồi xóa hoặc hết hạn dữ liệu debug theo chính sách.

Không để debug log chạy qua nhiều giờ hoặc nhiều ngày nếu không có lý do đã được phê duyệt. Nếu request mang token, cookie hoặc nội dung nhạy cảm, phải xử lý file debug như dữ liệu nhạy cảm.

## 8. Các vấn đề thường gặp khi cấu hình error_log

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy thông báo warn | Mức hiện tại là error hoặc cao hơn | Kiểm tra error_log ở context đang xử lý request |
| File log không được tạo | Sai đường dẫn, thư mục chưa tồn tại hoặc Nginx không có quyền ghi | Kiểm tra đường dẫn, owner, permission và error log khởi động |
| Log xuất hiện trong journal thay vì file | Service/container chuyển output tới stderr hoặc syslog | Kiểm tra service unit, runtime và đích error_log thực tế |
| Location không ghi vào file mong muốn | Có error_log riêng ở location hoặc request vào location khác | Kiểm tra location matching, rewrite và quy tắc kế thừa |
| Debug không có dữ liệu chi tiết | Binary không có --with-debug hoặc chưa bật đúng mức | Kiểm tra nginx -V, cấu hình error_log và debug_connection |
| Debug log tăng quá nhanh | Đang debug quá nhiều client hoặc traffic cao | Thu hẹp IP/CIDR, rút ngắn thời gian, dừng debug và kiểm tra dung lượng |
| Sau logrotate, file mới không có dữ liệu | Nginx vẫn giữ file descriptor của file cũ | Gửi tín hiệu reopen và kiểm tra file mới |
| Có nhiều log giống nhau | Nhiều lớp cùng ghi hoặc cùng thông báo được phát ở nhiều context/đích | Xác định nguồn, context và collector trước khi lọc |

### 8.1. Kiểm tra cấu hình hiệu lực

Các lệnh hữu ích:

~~~bash
sudo nginx -t
nginx -V 2>&1
sudo nginx -T
~~~

- **nginx -t** kiểm tra cú pháp và khả năng nạp cấu hình.
- **nginx -V** hiển thị phiên bản và tham số build, trong đó có thể xác định hỗ trợ debug.
- **nginx -T** kiểm tra và in cấu hình hiệu lực sau khi mở các file include.

Output của **nginx -T** có thể chứa hostname nội bộ, đường dẫn chứng chỉ, thông tin xác thực hoặc giá trị nhạy cảm trong cấu hình. Không chia sẻ output rộng rãi; chỉ trích phần cần thiết và che dữ liệu bí mật.

Theo dõi log file:

~~~bash
sudo tail -F /var/log/nginx/error.log
~~~

Nếu service ghi vào systemd journal:

~~~bash
sudo journalctl -u nginx -f
~~~

Sau khi xoay vòng log, yêu cầu Nginx mở lại file:

~~~bash
sudo nginx -s reopen
~~~

Trên hệ thống dùng service manager, cũng có thể có quy trình gửi USR1 tới master process do logrotate cấu hình. Xác nhận log mới thực sự được ghi trước khi kết thúc thao tác.

## 9. Bài thực hành: điều tra lỗi upstream có kiểm soát

**Tình huống:** Nginx reverse proxy tới một backend. Một số request thỉnh thoảng trả 502 hoặc 504. Access log cho biết status và thời gian; error log hiện tại ở mức **error** nhưng chưa đủ thông tin để xác định luồng lỗi.

**Thực hiện:**

1. Chọn một endpoint thử nghiệm và xác định request có thể tái hiện lỗi. Ghi lại thời điểm, client, hostname và status.
2. Đối chiếu access log với error log hiện có. Phân loại lỗi là connection refused, connect timeout, read timeout hay upstream đóng kết nối.
3. Kiểm tra backend, mạng, DNS, port và timeout tương ứng. Ghi nhận những giả thuyết đã loại trừ.
4. Nếu vẫn chưa đủ dữ liệu, kiểm tra binary bằng **nginx -V** để xác nhận có **--with-debug**.
5. Dùng một client thử nghiệm có địa chỉ xác định; thêm **debug_connection** cho đúng nguồn và đặt **error_log** ở mức **debug**.
6. Chạy **nginx -t**, reload và tạo đúng request gây lỗi trong một khoảng thời gian ngắn.
7. Đọc debug log theo connection, request và thời điểm; đối chiếu với access log và log backend.
8. Khi có đủ bằng chứng, khôi phục mức **warn** hoặc **error**, bỏ cấu hình debug và reload.
9. Ghi kết luận: nguyên nhân được chứng minh, bằng chứng liên quan, thay đổi cần thực hiện và cách xác nhận sau sửa.

Ví dụ cấu hình điều tra có giới hạn:

Nginx từ phiên bản 1.5.2 cho phép khai báo nhiều directive **error_log** ở cùng một cấp cấu hình. Ví dụ dưới đây dùng tính năng đó để giữ log warn trong file vận hành và ghi debug vào file riêng. Với phiên bản cũ hơn, hãy dùng một đích log hoặc kiểm tra hỗ trợ của binary trước khi áp dụng.

~~~nginx
error_log /var/log/nginx/error.log warn;
error_log /var/log/nginx/debug.log debug;

events {
    worker_connections 2048;
    debug_connection 198.51.100.25;
}

http {
    log_format incident
        '$time_iso8601 client=$remote_addr '
        'host=$host request="$request" status=$status '
        'request_time=$request_time upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect=$upstream_connect_time '
        'upstream_header=$upstream_header_time '
        'upstream_response=$upstream_response_time';

    access_log /var/log/nginx/incident-access.log incident;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Đây là cấu hình minh họa cho môi trường kiểm thử. Trước khi dùng, xác nhận binary debug, địa chỉ client, quyền ghi log và các upstream thực tế. Không giữ debug log ở production lâu hơn thời gian cần thiết; khôi phục cấu hình bình thường sau khi hoàn tất.

**Tiêu chí hoàn thành:**

- Giải thích được ngưỡng lọc của từng mức error log.
- Chọn được mức phù hợp cho production, staging và điều tra.
- Xác định được error_log hiệu lực theo context.
- Biết kiểm tra binary có --with-debug.
- Bật được debug log cho một client cụ thể bằng debug_connection.
- Đối chiếu được error log, access log và log backend.
- Tắt debug sau khi thu thập đủ bằng chứng và kiểm tra cấu hình trở lại.

## 10. Câu hỏi tự kiểm tra

1. Nếu đặt error_log ở mức warn, những thông báo ở mức nào sẽ được ghi?
2. Vì sao mức info có thể làm log tăng nhanh trên một Nginx có nhiều request?
3. Nếu server block đặt error log riêng, location con không khai báo error log sẽ dùng cấu hình nào?
4. Vì sao access log status 502 chưa đủ xác định nguyên nhân lỗi upstream?
5. connect() failed khác upstream timed out while reading response header ở giai đoạn nào?
6. Điều kiện build nào cần có để debug log hoạt động đầy đủ?
7. debug_connection được khai báo ở context nào và giúp thu hẹp phạm vi ra sao?
8. Vì sao Nginx đứng sau load balancer cần xác minh địa chỉ nguồn trước khi chọn IP cho debug?
9. Vì sao phải khôi phục mức log bình thường sau khi điều tra?
10. Những loại thông tin nào có thể bị lộ trong debug log?

Chọn mức error log là quyết định cân bằng giữa khả năng quan sát và chi phí vận hành. Dùng **error** hoặc **warn** làm mức hoạt động thường ngày theo nhu cầu hệ thống; tăng chi tiết khi có câu hỏi chẩn đoán cụ thể; chỉ bật **debug** khi binary hỗ trợ và phạm vi kết nối đã được giới hạn. Luôn đối chiếu error log với access log và backend để kết luận dựa trên bằng chứng, rồi khôi phục cấu hình bình thường sau khi điều tra.
