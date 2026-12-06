# Khai báo limit_conn_zone và áp dụng limit_conn

Một reverse proxy có thể nhận rất nhiều request cùng lúc từ một client hoặc một nhóm client. Nếu một địa chỉ IP mở quá nhiều request đang hoạt động, backend có thể cạn worker, socket, file descriptor hoặc bộ nhớ. Nginx cung cấp `limit_conn_zone` và `limit_conn` để theo dõi số kết nối đồng thời theo một khóa và đặt giới hạn cho từng khóa đó.

`limit_conn` kiểm soát **số request/kết nối đang được xử lý đồng thời**, không kiểm soát số request mỗi giây. Ví dụ, giới hạn 10 cho một IP có nghĩa Nginx chỉ cho tối đa 10 request đang được xử lý đồng thời theo khóa đó. Khi một request hoàn tất và được giải phóng khỏi trạng thái đang xử lý, lượt tiếp theo có thể được chấp nhận. Đây là cách bảo vệ endpoint tải tệp, API tốn tài nguyên hoặc upstream có năng lực xử lý hữu hạn.

Bài học thuộc chương **Giới hạn lưu lượng** của module **NETWORK_PROXY_NGINX**. Bạn sẽ khai báo shared memory zone, chọn key phù hợp, áp dụng giới hạn theo client IP và virtual host, hiểu hành vi với HTTP/2/HTTP/3, xử lý Nginx đứng sau load balancer/CDN, kiểm soát kế thừa cấu hình, triển khai dry-run và kiểm thử bằng request đồng thời.

Sau bài học, bạn có thể:

- Giải thích vai trò của `limit_conn_zone` và `limit_conn`.
- Phân biệt giới hạn kết nối đồng thời với giới hạn tốc độ request và băng thông.
- Chọn key theo IP, virtual host hoặc kết hợp nhiều chiều.
- Giải thích vì sao dùng `$binary_remote_addr` thường phù hợp hơn `$remote_addr`.
- Cấu hình đúng client IP khi Nginx đứng sau load balancer hoặc CDN.
- Hiểu giới hạn được đếm như thế nào với HTTP/1.1, HTTP/2 và HTTP/3.
- Tránh lỗi kế thừa `limit_conn` ở các location con.
- Dùng status, log và dry-run để triển khai có kiểm soát.
- Kiểm thử và chẩn đoán tình trạng bị giới hạn trong môi trường lab.

## 1. Giới hạn kết nối đồng thời là gì?

### 1.1. Concurrency khác với request rate

Hãy phân biệt ba loại giới hạn thường dùng trong Nginx:

| Cơ chế | Đại lượng kiểm soát | Ví dụ |
|---|---|---|
| `limit_conn` | Số request/kết nối đang được xử lý đồng thời theo key | Một IP tối đa 8 request đang chạy |
| `limit_req` | Tốc độ request theo thời gian | Một IP trung bình 5 request/giây |
| `limit_rate` | Tốc độ truyền response tới client | Một download tối đa 500 KB/s |

Một client gửi 100 request rất nhanh nhưng mỗi request kết thúc ngay có thể không vượt giới hạn concurrency. Ngược lại, một client chỉ gửi 2 request nhưng mỗi request giữ kết nối xử lý lâu có thể chiếm 2 slot trong thời gian dài.

`limit_conn` phù hợp để bảo vệ tài nguyên bị chiếm trong suốt thời gian request được xử lý, chẳng hạn:

- Download hoặc upload lớn.
- Endpoint tạo báo cáo, export hoặc truy vấn tốn CPU.
- Web endpoint giữ request mở trong thời gian dài.
- Backend có số worker xử lý đồng thời hữu hạn.
- Một tenant hoặc một client không được chiếm toàn bộ năng lực của service.

### 1.2. Nginx đếm gì?

Module HTTP limit connection không đếm mọi TCP socket đang mở. Một connection chỉ được tính khi:
1. Có request đang được server xử lý.
2. Nginx đã đọc đầy đủ request header.

Một kết nối keep-alive đang rảnh, chờ client gửi request tiếp theo, không tiếp tục chiếm slot limit_conn. Một client giữ kết nối nhưng gửi request header rất chậm cũng chưa được tính cho đến khi header hoàn tất; vì vậy cần cấu hình timeout đọc header phù hợp để kiểm soát slow client.

Khi request đang được xử lý kết thúc, trạng thái được cập nhật và slot có thể được giải phóng. Với HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một connection riêng cho mục đích của module, dù ở tầng vận chuyển chúng có thể dùng chung một kết nối TCP hoặc QUIC.

### 1.3. Ví dụ trực quan

Giả sử cấu hình giới hạn 2 request đồng thời cho mỗi IP:

~~~text
Client 203.0.113.10
  Request A ───────────── đang xử lý ───────────── hoàn tất
  Request B ─────── đang xử lý ─────── hoàn tất
  Request C ── đến khi A và B còn chạy ── bị từ chối

Khi A hoàn tất:
  Request D ───────────── được phép nếu còn slot
~~~

Nếu A hoàn tất trước khi C được đánh giá, C có thể được chấp nhận. Kết quả phụ thuộc thời điểm request được xử lý, không chỉ số request đã gửi trong cả phiên.

### 1.4. Những gì limit_conn không giải quyết

`limit_conn` không phải:
- Giới hạn tổng số socket toàn máy chủ.
- Giới hạn tốc độ request mỗi giây.
- Giới hạn băng thông download.
- Giới hạn số kết nối Nginx tới upstream.
- Cơ chế xác thực hoặc phân quyền user.
- Bộ giới hạn phân tán tự động giữa nhiều máy Nginx độc lập.

Cần kết hợp với timeout, giới hạn request rate, giới hạn body, kiểm soát upstream và giám sát hệ thống theo mục tiêu bảo vệ thực tế.

## 2. Cấu trúc của limit_conn_zone và limit_conn

### 2.1. Khai báo shared memory zone

`limit_conn_zone` khai báo một vùng nhớ dùng chung để lưu trạng thái đếm theo key:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
}
~~~

Các thành phần:
- `$binary_remote_addr`: key nhận diện client IP.
- `zone=perip:10m`: tên vùng nhớ là `perip`, dung lượng 10 MB.
- Context `http`: nơi khai báo `limit_conn_zone`.

Vùng nhớ dùng chung giữa các worker process của cùng một Nginx instance. Nhờ vậy, các worker cùng nhìn thấy bộ đếm của một key thay vì mỗi worker tự đếm riêng.

Bài này dùng module HTTP `ngx_http_limit_conn_module` cho web server/reverse proxy. Nginx có module riêng `ngx_stream_limit_conn_module` cho TCP/UDP proxy trong context `stream`; không đặt directive của hai module lẫn nhau.

Tên zone phải nhất quán khi tham chiếu trong `limit_conn`. Không khai báo hai zone khác nhau cùng tên với kích thước hoặc mục đích không tương thích.

### 2.2. Áp dụng giới hạn trong server hoặc location

Sau khi khai báo zone, áp dụng giới hạn:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        listen 80;
        server_name app.example.test;

        location /download/ {
            limit_conn perip 2;
            proxy_pass http://download_backend;
        }
    }
}
~~~

`limit_conn perip 2` giới hạn tối đa 2 request đang được tính cho mỗi key trong zone `perip` tại location này. Request vượt ngưỡng bị từ chối với status mặc định 503, trừ khi cấu hình `limit_conn_status` khác.

Có thể đặt `limit_conn` ở context `http`, `server` hoặc `location`. Chọn cấp cấu hình sao cho policy áp dụng đúng phạm vi route cần bảo vệ.

### 2.3. Có thể áp dụng nhiều giới hạn cùng lúc

Một request có thể chịu nhiều giới hạn, ví dụ giới hạn theo IP và giới hạn tổng theo virtual host:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server {
        server_name app.example.test;

        limit_conn perip 10;
        limit_conn perserver 100;

        location /download/ {
            proxy_pass http://download_backend;
        }
    }
}
~~~

Request phải thỏa tất cả giới hạn đang áp dụng. Ở ví dụ:
- Một IP không được có quá 10 request đang xử lý.
- Toàn bộ client trong virtual host không được vượt 100 request đang xử lý theo key server name.

Giới hạn toàn server hữu ích để bảo vệ backend có tổng năng lực xử lý hữu hạn, ngay cả khi mỗi IP riêng lẻ chưa vượt quota.

### 2.4. Key rỗng không được tính

Nếu giá trị key rỗng, Nginx không ghi nhận request đó trong zone. Điều này hữu ích khi muốn bỏ qua một nhóm request, nhưng cũng có thể vô tình làm mất tác dụng giới hạn nếu biến key có thể rỗng.

Hãy kiểm tra key luôn có giá trị đối với các request cần bảo vệ. Nếu dùng map để tạo key, phải xác định rõ trường hợp mặc định và không để mọi client không khớp map cùng rơi vào key rỗng mà không có chủ đích.

## 3. Chọn key cho zone

### 3.1. Giới hạn theo client IP

Cấu hình phổ biến nhất:

~~~nginx
limit_conn_zone $binary_remote_addr zone=perip:10m;
~~~

`$binary_remote_addr` có kích thước cố định: 4 byte cho IPv4 và 16 byte cho IPv6. Nó tiết kiệm bộ nhớ hơn biểu diễn text `$remote_addr` và thường là lựa chọn phù hợp cho key IP.

Không dùng `$remote_addr` hoặc `$binary_remote_addr` như danh tính người dùng. Nhiều người có thể dùng chung một IP công cộng qua NAT, mạng doanh nghiệp, trường học hoặc carrier-grade NAT. Khi đó, quota theo IP là quota cho cả nhóm người dùng cùng địa chỉ nhìn thấy ở Nginx.

### 3.2. Giới hạn theo virtual host

Để giới hạn tổng request đang xử lý trong một virtual host:

~~~nginx
limit_conn_zone $server_name zone=per_vhost:10m;

server {
    server_name app.example.test;
    limit_conn per_vhost 120;
}
~~~

`$server_name` là tên server được cấu hình mà request đã chọn. Nó phù hợp khi muốn nhóm request theo virtual host cấu hình. Nếu nhiều alias nằm trong cùng server block, chúng thường dùng cùng server name canonical; điều này phù hợp nếu quota được chia sẻ giữa các alias.

### 3.3. Kết hợp server và IP thành một key

Có thể tạo key ghép:

~~~nginx
limit_conn_zone "$server_name:$binary_remote_addr" zone=per_vhost_ip:20m;
~~~

Khi đó, cùng một IP có quota riêng ở mỗi virtual host. Ví dụ client truy cập `app.example.test` và `files.example.test` sẽ có hai key khác nhau nếu server name khác nhau.

Dùng key ghép khi policy thật sự cần tách quota theo cặp chiều dữ liệu. Mỗi chiều bổ sung làm tăng số trạng thái được lưu, vì vậy cần tính dung lượng zone và số lượng key dự kiến.

Key ghép có nhiều biến phù hợp với các phiên bản Nginx hiện đại. Trước Nginx 1.7.6, key của `limit_conn_zone` chỉ có thể chứa đúng một biến; cần kiểm tra phiên bản nếu vận hành hệ thống cũ.

### 3.4. Tránh key dựa trên header do client tự khai

Không dùng trực tiếp các header như `X-User-ID`, `X-Tenant-ID` hoặc `X-Forwarded-For` làm key nếu client có thể tự đặt chúng. Client có thể thay đổi header liên tục để tạo nhiều key, né quota hoặc làm zone tăng số trạng thái.

Nếu muốn giới hạn theo user hoặc tenant đã xác thực:
- Xác định nguồn danh tính đáng tin cậy.
- Đảm bảo giá trị được xác thực trước khi module limit_conn cần đánh giá key.
- Không tin header do client tự gửi.
- Kiểm tra thứ tự xử lý của auth module và limit_conn; biến được thiết lập ở giai đoạn sau có thể chưa có giá trị khi limit_conn chạy.
- Nếu không thể cung cấp identity đáng tin ở đúng giai đoạn, dùng IP hoặc áp dụng quota tại backend/API gateway có khả năng xác thực user.

`auth_request_set` tạo biến từ subrequest auth ở access phase; không nên giả định biến đó đã sẵn sàng cho limit_conn chạy ở preaccess phase. Đây là lý do phải kiểm tra execution phase trước khi thiết kế quota theo user.

## 4. Nginx đứng sau load balancer hoặc CDN

### 4.1. $remote_addr có thể là địa chỉ proxy

Nếu client kết nối trực tiếp tới Nginx, `$remote_addr` thường là IP client mà Nginx quan sát được. Nhưng nếu request đi qua load balancer, ingress hoặc CDN, peer kết nối tới Nginx có thể là IP của proxy trung gian.

Khi đó, nếu dùng:

~~~nginx
limit_conn_zone $binary_remote_addr zone=perip:10m;
~~~

tất cả client đi qua cùng một proxy có thể bị gom vào một key. Một người dùng tải file có thể làm người khác bị từ chối vì Nginx tưởng họ cùng một IP.

### 4.2. Chỉ tin proxy trong allowlist

Nếu hạ tầng có proxy đáng tin cậy, cấu hình Real IP module với đúng dải mạng của các proxy đó:

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    set_real_ip_from 2001:db8:100::/48;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_conn_zone $binary_remote_addr zone=perip:10m;
}
~~~

Các CIDR ở ví dụ chỉ là địa chỉ tài liệu minh họa; thay bằng dải IP thực tế của load balancer/CDN do hệ thống quản lý. Với cấu hình này, Nginx chỉ dùng header Real IP từ peer nằm trong các dải đã khai báo tin cậy.

Lưu ý khi tự build Nginx từ source: `ngx_http_realip_module` không được build mặc định; cần bật `--with-http_realip_module`. Với binary đóng gói sẵn, kiểm tra tùy chọn build bằng `nginx -V` và xác nhận các directive Real IP được hỗ trợ trước khi áp dụng.

Khi `real_ip_recursive on`, Nginx tìm địa chỉ không đáng tin cậy cuối cùng trong chuỗi địa chỉ được chuyển tiếp qua các proxy tin cậy. Cần hiểu đúng topology và cách load balancer ghi header để kết quả là client IP mong muốn.

### 4.3. Không tin X-Forwarded-For từ mọi client

Không cấu hình mọi địa chỉ là trusted proxy và không dùng header do Internet gửi trực tiếp làm danh tính client. Nếu client có thể tự đặt X-Forwarded-For, họ có thể đổi key ở mỗi request để né giới hạn hoặc tạo nhiều state trong shared zone.

Kiểm tra các trường hợp:
- Request tới trực tiếp Nginx từ Internet.
- Request đi qua load balancer/CDN đã được allowlist.
- Request đi qua nhiều proxy liên tiếp.
- Request có X-Forwarded-For giả mạo do client gửi.
- Request đi vòng qua CDN nhưng vẫn tới origin.

Chỉ tin proxy có thể xác thực bằng network boundary, security group hoặc firewall. Header đúng tên không tự chứng minh nguồn gửi đáng tin.

### 4.4. Xác minh địa chỉ Nginx thực sự dùng

Trong access log, có thể ghi cả địa chỉ peer và địa chỉ đã được xử lý nếu cần điều tra. Sau khi bật Real IP module, `$remote_addr` được cập nhật theo cấu hình; `$realip_remote_addr` giữ địa chỉ peer ban đầu trước khi thay đổi.

~~~nginx
log_format conn_ip_audit
    'client=$remote_addr peer=$realip_remote_addr '
    'conn_status=$limit_conn_status '
    'request="$request" status=$status';

access_log /var/log/nginx/conn-ip-audit.log conn_ip_audit;
~~~

Nếu mọi người dùng vẫn hiện cùng IP proxy, hãy kiểm tra cấu hình trusted proxy, header thực tế, thứ tự proxy và việc request có đi từ peer đáng tin hay không trước khi hạ giới hạn.

## 5. HTTP/1.1, HTTP/2, HTTP/3 và keep-alive

### 5.1. HTTP/1.1

Với HTTP/1.1, một kết nối thường xử lý một request tại một thời điểm. Keep-alive cho phép tái sử dụng kết nối cho request tiếp theo, nhưng một kết nối keep-alive đang rảnh không bị tính liên tục vào limit_conn.

Khi request đang xử lý, nó chiếm một slot theo key. Nếu cùng IP mở nhiều kết nối và gửi nhiều request đồng thời, các request đang hoạt động được cộng dồn theo key.

### 5.2. HTTP/2 và HTTP/3

HTTP/2 multiplex nhiều stream trên một kết nối TCP; HTTP/3 multiplex stream trên QUIC. Đối với `limit_conn`, mỗi request đồng thời được tính như một connection riêng. Vì vậy, một trình duyệt chỉ mở một kết nối HTTP/2 tới Nginx vẫn có thể dùng nhiều slot khi gửi nhiều request đồng thời.

Ví dụ một IP có giới hạn 4:
- Một request đang xử lý: dùng 1 slot.
- Bốn request đồng thời: dùng hết 4 slot.
- Request đồng thời thứ năm: bị từ chối nếu cả bốn request trước vẫn đang được tính.

Không diễn giải giới hạn 4 thành “chỉ cho phép bốn TCP connections”. Đây là số request/concurrency được module tính theo key.

### 5.3. Long polling, streaming và WebSocket

Request giữ mở lâu có thể chiếm slot lâu hơn:
- Long polling giữ request chờ sự kiện.
- Server-Sent Events giữ response mở để gửi sự kiện.
- Upload/download lớn có thể giữ request trong thời gian truyền.
- WebSocket bắt đầu bằng HTTP upgrade; vòng đời sau upgrade có đặc điểm kết nối riêng và cần kiểm thử theo phiên bản/cấu hình thực tế.

Nếu áp dụng giới hạn nhỏ cho location có streaming hoặc WebSocket, một user có thể nhanh chóng dùng hết quota của chính mình. Hãy xác định giới hạn theo hành vi của endpoint và tách location nếu workload khác nhau.

Không dùng `limit_conn` để thay thế giới hạn số stream HTTP/2, số worker, timeout hoặc chính sách giới hạn session WebSocket. Mỗi cơ chế kiểm soát một lớp tài nguyên khác nhau.

### 5.4. Header chậm và timeout

Vì request chỉ được tính sau khi Nginx đọc xong toàn bộ header, client giữ kết nối và gửi header rất chậm có thể chưa tiêu thụ slot limit_conn trong giai đoạn đó. Cần đặt `client_header_timeout` hợp lý:

~~~nginx
http {
    client_header_timeout 10s;
}
~~~

Giá trị 10 giây chỉ là ví dụ; chọn theo mạng client và yêu cầu ứng dụng. Cần phối hợp timeout đọc body, timeout upstream và giới hạn tài nguyên tổng thể. Không tăng timeout vô hạn chỉ vì limit_conn đang bật.

## 6. Kế thừa cấu hình và nhiều policy

### 6.1. Quy tắc kế thừa quan trọng

Các directive `limit_conn` được kế thừa từ cấp cha **chỉ khi cấp hiện tại không khai báo bất kỳ directive `limit_conn` nào**.

Ví dụ:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server {
        limit_conn perip 10;
        limit_conn perserver 100;

        location /api/ {
            # Không khai báo limit_conn tại đây:
            # cả hai policy ở server được kế thừa.
            proxy_pass http://api_backend;
        }

        location /download/ {
            # Chỉ khai báo perip ở cấp này làm mất cả hai rule cha.
            limit_conn perip 2;
            proxy_pass http://download_backend;
        }
    }
}
~~~

Trong location `/download/`, chỉ khai báo `perip 2` khiến rule `perip 10` và `perserver 100` ở server đều không được kế thừa. Nếu muốn thay ngưỡng per-IP nhưng vẫn giữ giới hạn tổng server, khai báo lại cả hai:

~~~nginx
location /download/ {
    limit_conn perip 2;
    limit_conn perserver 100;

    proxy_pass http://download_backend;
}
~~~

Đây là lỗi cấu hình dễ bỏ sót khi bổ sung giới hạn riêng cho một route.

### 6.2. Nhiều zone cùng lúc

Một location có thể khai báo nhiều `limit_conn`. Mỗi giới hạn được đánh giá; request phải thỏa tất cả:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server {
        server_name app.example.test;

        location /api/ {
            limit_conn perip 12;
            limit_conn perserver 150;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Ví dụ giới hạn 12 request đang chạy trên mỗi IP và 150 request đồng thời trên toàn virtual host. Con số thực tế phải dựa trên capacity test của backend và traffic bình thường.

### 6.3. Zone dùng chung trong một Nginx instance, không phải cluster

Shared memory zone được chia sẻ giữa các worker process của cùng một Nginx instance. Nếu có bốn Nginx replica độc lập sau một load balancer, mỗi replica có bộ đếm riêng.

Vì vậy, giới hạn 10 trên mỗi IP ở từng replica có thể cho phép tổng số request cao hơn 10 khi traffic được phân phối tới nhiều replica. Đây không phải distributed quota.

Nếu cần giới hạn concurrency chính xác trên toàn cluster hoặc toàn tenant, cần một thành phần điều phối có trạng thái dùng chung ở cấp hệ thống, hoặc giới hạn tại backend/service có khả năng phối hợp giữa các replica.

## 7. Dung lượng shared zone và giới hạn vận hành

### 7.1. Ước lượng dung lượng

Zone lưu trạng thái cho từng key đang được theo dõi. Mỗi state còn có metadata nội bộ, vì vậy dung lượng cần thiết không chỉ bằng số byte của IP.

Theo tài liệu Nginx, trên nền tảng 64-bit, một MB zone có thể lưu xấp xỉ 16 nghìn state kích thước 64 byte. Con số thực tế phụ thuộc cấu trúc dữ liệu, số key và overhead; hãy coi đây là ước lượng ban đầu, không phải quota chính xác.

Ví dụ:

~~~nginx
limit_conn_zone $binary_remote_addr zone=perip:20m;
~~~

Zone 20 MB có thể chứa số lượng key lớn hơn zone 1 MB, nhưng không nên tăng tùy tiện. Ước lượng:
- Số lượng IP/tenant đồng thời có thể xuất hiện.
- Tần suất key mới được tạo.
- Số virtual host và zone riêng.
- Dung lượng RAM dành cho Nginx và các worker.
- Log và metric khi zone gần cạn.

### 7.2. Điều gì xảy ra khi zone cạn?

Nếu shared memory zone không còn chỗ để tạo state mới, Nginx không thể tiếp tục theo dõi key mới và request tiếp theo có thể nhận lỗi. Đây là một sự cố vận hành cần theo dõi, không phải cơ chế tự động mở rộng zone.

Nếu log xuất hiện thông báo zone đầy hoặc lỗi cấp phát state:
1. Xác định số key và lưu lượng thực tế.
2. Kiểm tra key có cardinality cao bất thường do client có thể tự thay đổi hay không.
3. Tăng kích thước zone theo tính toán bộ nhớ.
4. Rà soát các zone không còn cần thiết.
5. Kiểm tra lại sau reload và theo dõi log.

Không dùng header tùy ý hoặc URI đầy đủ làm key chỉ để chia quota; key có cardinality lớn có thể khiến zone cạn nhanh.

### 7.3. Tên zone và vòng đời cấu hình

Zone được khai báo ở context HTTP và được các worker cùng sử dụng. Khi chỉnh kích thước hoặc cấu trúc zone, cần kiểm tra cách Nginx xử lý shared memory zone khi reload. Không thay đổi tên zone hoặc kích thước trong production mà chưa kiểm thử quy trình reload và tương thích phiên bản.

## 8. Status, log và chế độ dry-run

### 8.1. Status khi vượt giới hạn

Mặc định, request vượt limit_conn nhận HTTP 503 Service Unavailable. Có thể đổi status:

~~~nginx
http {
    limit_conn_status 429;
}
~~~

429 Too Many Requests thường phù hợp khi muốn biểu đạt client đã vượt quota đồng thời. Chọn status nhất quán với API contract và cách client retry. Nginx không tự tạo một chính sách retry hoặc `Retry-After` hoàn chỉnh chỉ vì đã đặt status 429.

### 8.2. Điều chỉnh log level

Mặc định, các lần từ chối do limit_conn được ghi ở mức error. Có thể thay đổi:

~~~nginx
http {
    limit_conn_log_level warn;
}
~~~

Các mức có thể dùng gồm info, notice, warn và error. Chọn mức đủ để vận hành nhận biết tình trạng giới hạn mà không tạo quá nhiều log khi traffic bình thường thường xuyên chạm ngưỡng.

### 8.3. Dry-run trước khi chặn thật

Từ Nginx 1.17.6, có thể bật chế độ dry-run:

~~~nginx
http {
    limit_conn_dry_run on;
}
~~~

Trong chế độ này, Nginx vẫn ghi nhận các request vượt giới hạn trong shared zone nhưng không từ chối chúng. Đây là cách quan sát traffic thật để chọn ngưỡng trước khi bật enforcement.

Lộ trình triển khai:
1. Khai báo zone và ngưỡng dự kiến.
2. Bật `limit_conn_dry_run on`.
3. Ghi log và đo số lần vượt ngưỡng theo IP/route.
4. Điều chỉnh ngưỡng để tránh chặn nhầm user hợp lệ.
5. Chuyển `limit_conn_dry_run off` để bắt đầu từ chối request vượt ngưỡng.
6. Theo dõi status 429/503, log và ảnh hưởng tới backend.

Dry-run không thay thế load test. Nó quan sát traffic thực tế nhưng không chứng minh ứng dụng chịu được đợt tăng tải chưa từng xuất hiện.

### 8.4. Quan sát bằng biến $limit_conn_status

Từ Nginx 1.17.6, biến `$limit_conn_status` lưu kết quả đánh giá:
- `PASSED`: request không vượt giới hạn.
- `REJECTED`: request vượt giới hạn và bị từ chối.
- `REJECTED_DRY_RUN`: request vượt ngưỡng trong dry-run nhưng vẫn được xử lý.

Có thể ghi biến này trong access log:

~~~nginx
log_format conn_limit_audit
    'time=$time_iso8601 client=$remote_addr '
    'host=$host uri="$uri" status=$status '
    'limit_conn=$limit_conn_status '
    'request_time=$request_time '
    'upstream_status="$upstream_status"';

access_log /var/log/nginx/conn-limit.log conn_limit_audit;
~~~

Không ghi token, cookie hoặc dữ liệu nhạy cảm vào log. Khi xem log, phân biệt request bị Nginx từ chối trước khi proxy tới upstream với lỗi do backend trả về.

## 9. Cấu hình mẫu hoàn chỉnh

Ví dụ dưới đây giới hạn đồng thời theo IP và tổng virtual host, chỉ áp dụng chính sách cho các route tải tệp. Trong giai đoạn quan sát, dry-run được bật và status từ chối dự kiến là 429.

~~~nginx
http {
    # Mỗi client IP có state riêng.
    limit_conn_zone $binary_remote_addr zone=perip:20m;

    # Tất cả client trong virtual host chia sẻ một bộ đếm.
    limit_conn_zone $server_name zone=per_vhost:10m;

    # Quan sát trước khi bật enforcement.
    limit_conn_dry_run on;
    limit_conn_status 429;
    limit_conn_log_level warn;

    log_format conn_limit_audit
        'time=$time_iso8601 client=$remote_addr '
        'host=$host uri="$uri" status=$status '
        'limit_conn=$limit_conn_status '
        'request_time=$request_time '
        'upstream_status="$upstream_status"';

    access_log /var/log/nginx/conn-limit.log conn_limit_audit;

    upstream files_backend {
        server 10.90.0.21:8080;
        server 10.90.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name files.example.test;

        ssl_certificate     /etc/nginx/tls/files.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/files.key;

        location ^~ /download/ {
            # Tối đa 3 request đang xử lý trên mỗi IP.
            limit_conn perip 3;

            # Tối đa 80 request đang xử lý trong virtual host.
            limit_conn per_vhost 80;

            proxy_pass http://files_backend;
            proxy_read_timeout 120s;
        }

        location / {
            proxy_pass http://files_backend;
        }
    }
}
~~~

Các địa chỉ backend, hostname và đường dẫn certificate là giá trị minh họa. Với cấu hình này, chỉ request được xử lý tại `/download/` chịu hai giới hạn; location `/` không khai báo `limit_conn`, nên không bị áp dụng hai giới hạn này.

Khi kết thúc giai đoạn quan sát, đổi `limit_conn_dry_run on` thành `off` để enforcement bắt đầu. Nếu muốn áp dụng giới hạn cho toàn server, đặt các directive limit_conn ở server context và kiểm tra quy tắc kế thừa ở mọi location con.

### 9.1. Vì sao dùng hai zone?

Giới hạn theo IP bảo đảm một client không chiếm quá nhiều slot. Giới hạn theo server bảo vệ tổng năng lực của virtual host. Nếu chỉ có giới hạn theo IP, hàng trăm IP có thể đồng thời gửi request và vẫn làm backend quá tải.

### 9.2. Vì sao chỉ giới hạn location download?

Download thường giữ request lâu hơn endpoint đọc metadata. Có thể đặt quota khác nhau theo workload:
- `/download/`: quota concurrency thấp hơn vì truyền lâu.
- `/api/report/`: quota theo năng lực xử lý báo cáo.
- `/healthz`: thường không cần cùng giới hạn với download, nhưng vẫn cần bảo vệ khỏi abuse.
- `/ws/`: cần chính sách riêng theo vòng đời session.

Đừng đặt một ngưỡng chung cho mọi route nếu chi phí xử lý khác nhau rõ rệt.

## 10. Kiểm thử giới hạn kết nối đồng thời

### 10.1. Kiểm tra cấu hình trước khi thử

Trước khi reload, chạy:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Xác nhận:
- Zone được khai báo trong context HTTP.
- Tên zone trong `limit_conn` khớp tên zone đã khai báo.
- Location thử nghiệm thực sự được chọn.
- Ngưỡng và status đang dùng đúng với mục tiêu.
- Real IP chỉ tin dải proxy cần thiết.
- Dry-run đang bật hoặc tắt đúng giai đoạn thử nghiệm.

### 10.2. Tạo request giữ mở đủ lâu

Để quan sát concurrency, endpoint lab cần response đủ chậm để nhiều request cùng tồn tại. Có thể dùng file thử nghiệm lớn hoặc endpoint mô phỏng download chậm. Ví dụ một request bị giới hạn tốc độ ở phía client:

~~~bash
curl --limit-rate 10k -o /dev/null \
  https://files.example.test/download/test-large.bin
~~~

Mở nhiều terminal hoặc dùng load generator để gửi request đồng thời. Không dùng endpoint production hoặc file nhạy cảm để thử.

### 10.3. Gửi nhiều request đồng thời

Nếu đã cài ApacheBench:

~~~bash
ab -n 20 -c 5 https://files.example.test/download/test-large.bin
~~~

Trong ví dụ, 20 request được gửi với concurrency mục tiêu 5. Nếu ngưỡng là 3 và response đủ lâu, một số request có thể bị từ chối khi ba request khác đang chiếm slot.

Nếu dùng công cụ `hey`:

~~~bash
hey -n 20 -c 5 https://files.example.test/download/test-large.bin
~~~

Kết quả phụ thuộc thời gian xử lý endpoint. Với response quá nhanh, các request có thể lần lượt hoàn tất trước khi vượt ngưỡng; hãy dùng endpoint lab có độ trễ ổn định để quan sát rõ.

### 10.4. Kiểm tra HTTP/2

Nếu Nginx hỗ trợ HTTP/2 và client có công cụ phù hợp, có thể dùng `h2load` để tạo nhiều stream trên một kết nối:

~~~bash
h2load -n 30 -c 1 -m 10 https://files.example.test/download/test-large.bin
~~~

`-c 1` tạo một client connection và `-m 10` cho phép nhiều stream đồng thời. Điều này giúp quan sát rằng limit_conn tính từng request đồng thời, không chỉ đếm số TCP connection. Phiên bản công cụ và cách hỗ trợ TLS/ALPN có thể ảnh hưởng kết quả.

### 10.5. So sánh dry-run và enforcement

Thực hiện hai lượt thử với cùng endpoint và concurrency:
1. Bật `limit_conn_dry_run on`, quan sát response vẫn được xử lý dù vượt ngưỡng.
2. Tắt dry-run bằng `limit_conn_dry_run off`, lặp lại cùng tải.
3. So sánh status code, biến `$limit_conn_status` và access/error log.
4. Xác nhận request bị từ chối không tới upstream.
5. Giảm concurrency xuống dưới ngưỡng và xác nhận request được chấp nhận.

Không đánh giá thành công chỉ bằng một status code. Cần xác nhận request đồng thời thực sự được giữ mở, key được xác định đúng và các request vượt ngưỡng được phân loại như mong đợi.

### 10.6. Kiểm tra nhiều client và NAT

Thử từ:
- Hai IP public khác nhau.
- Hai máy trong cùng một mạng NAT.
- Hai client qua cùng load balancer.
- Client trực tiếp tới origin và client qua CDN nếu kiến trúc cho phép.

Nếu nhiều client cùng NAT bị giới hạn như một nhóm, đó là hệ quả của quota theo IP. Điều chỉnh ngưỡng hoặc chọn key khác chỉ sau khi đã xác định đúng ranh giới client và rủi ro né quota.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Một client bị 429/503 dù gửi ít request | Nhiều request đang chạy lâu hoặc nhiều user chung NAT | Xem concurrency, remote address và thời gian request |
| Tất cả client sau CDN bị gom vào một quota | Chưa cấu hình Real IP hoặc trusted proxy sai | Kiểm tra peer, client IP, set_real_ip_from và header |
| Client đổi X-Forwarded-For để né quota | Tin header từ peer không đáng tin | Chỉ trust proxy CIDR và kiểm soát đường tới origin |
| Nhiều location có ngưỡng khác nhau nhưng một rule biến mất | Có limit_conn ở location con làm ngừng kế thừa rule cha | Kiểm tra mọi limit_conn trong nginx -T |
| HTTP/2 một TCP connection vẫn bị giới hạn | Mỗi request đồng thời được tính riêng | Kiểm tra số stream đang chạy |
| Keep-alive idle không làm quota tăng | Request đã hoàn tất, connection đang rảnh | Đây là hành vi bình thường của module |
| Request header chậm không bị tính | Nginx chưa đọc đủ request header | Kiểm tra client_header_timeout và log |
| Dry-run có log vượt ngưỡng nhưng response vẫn thành công | Dry-run đang bật | Kiểm tra limit_conn_dry_run và limit_conn_status |
| Không thấy biến limit_conn_status | Nginx cũ hơn 1.17.6 hoặc log format chưa thêm biến | Kiểm tra phiên bản và cấu hình log |
| Zone đầy hoặc không tạo được state mới | Zone quá nhỏ hoặc key cardinality quá cao | Kiểm tra error log, sizing và nguồn key |
| Giới hạn tổng server không hoạt động | Key server name không như dự kiến hoặc location không kế thừa rule | Kiểm tra server_name, zone và location matching |
| Replica sau load balancer vượt tổng quota mong muốn | Mỗi Nginx instance có shared zone riêng | Dùng quota phân tán ở tầng phù hợp nếu cần giới hạn cluster-wide |
| `unknown directive "limit_conn_zone"` | Module HTTP limit_conn không được build/nạp hoặc directive đặt sai context | Kiểm tra `nginx -V`, module đang nạp và context `http` |
| Zone name không tìm thấy hoặc không khớp | `limit_conn` tham chiếu tên chưa khai báo hoặc sai chính tả | So sánh tên trong `limit_conn_zone` và `limit_conn` |
| Cấu hình zone trùng tên nhưng size khác nhau | Các include khai báo zone cùng tên không nhất quán | Tìm mọi khai báo zone trong `nginx -T` và giữ một định nghĩa thống nhất |

### 11.1. Phân biệt request bị Nginx chặn với upstream lỗi

Khi limit_conn từ chối request, Nginx tạo response theo cấu hình và request không được chuyển tới upstream. Khi backend trả 429/503, request đã tới upstream và status được phản hồi từ backend.

Ghi `$status` và `$upstream_status` cùng nhau trong access log. Đối chiếu thêm error log có thông báo giới hạn theo zone để xác định tầng phát sinh lỗi.

### 11.2. Không tăng quota chỉ để che lỗi

Nếu backend thường xuyên quá tải, tăng limit_conn có thể làm số request đồng thời cao hơn và khiến sự cố nặng thêm. Trước khi tăng, kiểm tra:
- CPU, memory, file descriptor và socket.
- Thời gian xử lý upstream.
- Số worker/connection pool của backend.
- Request nào giữ slot lâu bất thường.
- Tỷ lệ traffic hợp lệ và traffic tự động.
- Có cần cache, queue hoặc giới hạn request rate ở tầng khác không.

## 12. Checklist triển khai

Trước khi bật enforcement:

1. Đã xác định rõ mục tiêu là concurrency, không nhầm với request rate hay bandwidth?
2. Zone được khai báo trong context HTTP?
3. Key có đại diện đúng client hoặc virtual host?
4. Key có thể rỗng hoặc có cardinality không giới hạn không?
5. Dùng `$binary_remote_addr` cho key IP khi phù hợp?
6. Nếu sau CDN/load balancer, Real IP chỉ tin proxy CIDR đã xác minh?
7. HTTP/2/3 và streaming có được tính đến trong ngưỡng?
8. Endpoint download, upload, report, long polling và WebSocket có quota phù hợp riêng?
9. Quy tắc kế thừa limit_conn ở location con đã được rà soát?
10. Zone size đủ cho số key dự kiến và RAM sẵn có?
11. Status 429/503 và log level phù hợp với client/API contract?
12. Dry-run đã được dùng để quan sát trước khi chặn thật?
13. Access log có $limit_conn_status, status và upstream_status?
14. Backend có bị truy cập trực tiếp ngoài proxy không?
15. Nếu chạy nhiều Nginx replica, đã hiểu giới hạn là local per instance?
16. Đã thử nhiều client, nhiều request đồng thời và NAT?
17. Có dashboard/alert cho rejection, zone exhaustion và upstream saturation?
18. Có quy trình thay đổi ngưỡng, reload và rollback?

## 13. Bài tập thực hành và tự kiểm tra

1. Giải thích khác nhau giữa limit_conn, limit_req và limit_rate.
2. Viết cấu hình limit_conn_zone theo client IPv4/IPv6 bằng binary_remote_addr.
3. Giải thích vai trò của zone name và shared memory size.
4. Vì sao limit_conn_zone chỉ khai báo trong context http?
5. Viết location chỉ cho tối đa 2 request đồng thời trên mỗi IP.
6. Viết hai zone để giới hạn đồng thời theo IP và theo virtual host.
7. Vì sao key rỗng không được tính trong limit_conn_zone?
8. So sánh $remote_addr và $binary_remote_addr về định dạng và bộ nhớ.
9. Một Nginx đứng sau CDN. Cần cấu hình Real IP thế nào để quota theo client?
10. Vì sao không được tin X-Forwarded-For từ mọi request Internet?
11. Vì sao một TCP connection HTTP/2 có thể chiếm nhiều slot limit_conn?
12. Keep-alive connection đang rảnh có tiếp tục chiếm slot không?
13. Vì sao request header gửi chậm chưa được tính vào limit_conn?
14. Khi nào cần phối hợp client_header_timeout?
15. Giải thích quy tắc kế thừa limit_conn từ server xuống location.
16. Một location có limit_conn riêng. Làm thế nào giữ cả giới hạn per-IP của server?
17. Shared memory zone có được chia sẻ giữa nhiều Nginx replica độc lập không?
18. Một MB zone có thể lưu khoảng bao nhiêu state trên nền tảng 64-bit theo tài liệu Nginx, và vì sao đây chỉ là ước lượng?
19. Mặc định request vượt limit_conn nhận status nào? Khi nào chọn 429?
20. limit_conn_dry_run hoạt động thế nào và có từ phiên bản nào?
21. Giải thích ba giá trị PASSED, REJECTED và REJECTED_DRY_RUN.
22. Viết access log ghi client IP, limit_conn_status và upstream_status mà không ghi credential.
23. Thiết kế test concurrency 5 request với giới hạn 2 và endpoint xử lý chậm.
24. Một nhóm nhân viên cùng NAT bị giới hạn. Bạn sẽ điều tra và điều chỉnh policy thế nào?
25. Khi một Nginx replica bị giới hạn 10 request/IP nhưng hệ thống có 4 replica, vì sao tổng quota có thể lớn hơn 10?

Khi hoàn tất lab, lưu lại **zone/key**, **ngưỡng**, **client IP đã xác minh**, **số request đồng thời**, **HTTP status**, **limit_conn_status**, **upstream_status** và thời gian xử lý. Dùng dữ liệu tải thử không nhạy cảm. Mục tiêu là chứng minh giới hạn được tính đúng theo key, không chặn nhầm client hợp lệ và bảo vệ được năng lực xử lý của backend.

## 14. Tài liệu tham khảo

- [Nginx HTTP limit_conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [Nginx Stream limit_conn module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html)
- [Nginx Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [Nginx HTTP limit_req module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
