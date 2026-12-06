# Vai trò của proxy_connect_timeout, proxy_send_timeout và proxy_read_timeout

Khi Nginx làm reverse proxy, một request thường đi qua ba giai đoạn giao tiếp với backend: **thiết lập kết nối**, **gửi request**, rồi **đọc response**. Ba directive `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout` đặt giới hạn chờ cho ba giai đoạn khác nhau. Nếu cấu hình nhầm, hệ thống có thể trả 502/504 dù backend vẫn khỏe, ngắt upload hợp lệ, cắt stream đang hoạt động hoặc giữ worker và kết nối lâu hơn mức cần thiết.

Bài học thuộc chương **Kết nối và timeout** của module **NETWORK_PROXY_NGINX**. Nội dung áp dụng khi Nginx phục vụ virtual host và location, chuyển tiếp tới upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket và gRPC. Trọng tâm là hiểu chính xác **đồng hồ nào đang chạy, sự kiện nào đặt lại đồng hồ và timeout nào thuộc kết nối nào**.

Sau bài học, bạn có thể:

- Mô tả thời điểm Nginx áp dụng timeout kết nối, gửi request và đọc response từ upstream.
- Phân biệt timeout giữa các thao tác I/O với thời hạn tối đa của toàn bộ request.
- Chọn giá trị phù hợp với API thông thường, upload lớn, response chậm và stream dài.
- Phân biệt timeout upstream với timeout từ client, DNS resolver, load balancer và ứng dụng.
- Đọc `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time` và `$request_time` để xác định giai đoạn bị chậm.
- Thiết kế ngân sách thời gian nhất quán, retry có giới hạn và bài kiểm thử tái lập.

## 1. Ba giai đoạn giao tiếp giữa Nginx và upstream

### 1.1. Đường đi của một request proxy

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant U as Upstream
    C->>N: HTTP request
    N->>U: 1. Thiết lập TCP/TLS
    Note over N,U: proxy_connect_timeout
    U-->>N: Kết nối sẵn sàng
    N->>U: 2. Gửi request headers/body
    Note over N,U: proxy_send_timeout
    U-->>N: Đã nhận request
    U->>U: Xử lý nghiệp vụ
    U-->>N: 3. Response headers/body
    Note over N,U: proxy_read_timeout
    N-->>C: Chuyển response
~~~

Ba directive tác động lên **kết nối Nginx → upstream**:

1. `proxy_connect_timeout`: thời gian tối đa cho việc thiết lập kết nối với server được proxy.
2. `proxy_send_timeout`: khoảng chờ tối đa giữa hai thao tác ghi liên tiếp khi Nginx gửi request tới upstream.
3. `proxy_read_timeout`: khoảng chờ tối đa giữa hai thao tác đọc liên tiếp khi Nginx đọc response từ upstream.

Đây là ba timer độc lập theo giai đoạn. Chúng không phải một chiếc đồng hồ chung bắt đầu lúc client gửi request rồi kết thúc sau một số giây cố định.

### 1.2. Giá trị mặc định và phạm vi cấu hình

Với HTTP proxy module, các giá trị mặc định thường là:

| Directive | Mặc định | Đo điều gì? |
|---|---:|---|
| `proxy_connect_timeout` | 60s | Thiết lập kết nối tới upstream |
| `proxy_send_timeout` | 60s | Khoảng chờ giữa các lần ghi request tới upstream |
| `proxy_read_timeout` | 60s | Khoảng chờ giữa các lần đọc response từ upstream |

Các directive này có thể được đặt trong ngữ cảnh `http`, `server` hoặc `location` theo quy tắc kế thừa của Nginx. Nếu location con khai báo một giá trị, giá trị đó áp dụng cho request đi qua location; nếu không, cấu hình ở cấp cao hơn có thể được kế thừa.

Ví dụ:

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;

    proxy_pass http://app_backend;
}
~~~

Giá trị trong ví dụ chỉ là điểm bắt đầu cho một API thông thường, không phải cấu hình đúng cho mọi backend. Cần đo thời gian thực tế, xác định yêu cầu nghiệp vụ và đặt ngân sách cho từng tầng trước khi chọn.

### 1.3. Đơn vị thời gian

Nginx hỗ trợ các đơn vị như `ms`, `s`, `m`, `h` và `d` trong các directive timeout. Ví dụ:

~~~nginx
proxy_connect_timeout 2500ms;
proxy_send_timeout 20s;
proxy_read_timeout 1m;
~~~

Nên viết rõ đơn vị để người review đọc được ngay. `proxy_read_timeout 60` là một cách viết dễ gây nhầm khi sửa cấu hình; dùng `60s` rõ ràng hơn.

## 2. proxy_connect_timeout: thời gian thiết lập kết nối upstream

### 2.1. Timer bắt đầu và kết thúc ở đâu?

Khi Nginx cần gửi request đến một upstream, nó phải thiết lập kết nối đến địa chỉ và port đã chọn. `proxy_connect_timeout` giới hạn thời gian cho bước này.

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_pass http://10.30.0.25:8080;
}
~~~

Các tình huống có thể làm kết nối chậm hoặc thất bại:

- Máy backend không hoạt động hoặc không có route tới IP đó.
- Firewall âm thầm drop gói SYN, khiến TCP connect phải chờ retransmission.
- Port backend không mở hoặc process chưa listen.
- Hạ tầng mạng đang quá tải.
- Với HTTPS upstream, việc thiết lập kết nối còn có bước TLS handshake; lỗi TLS/certificate có thể làm request thất bại trong giai đoạn này.

Khi kết nối được thiết lập thành công, giai đoạn connect kết thúc và Nginx chuyển sang gửi request. Nếu hết timeout trước khi kết nối sẵn sàng, Nginx dừng lần thử đó.

Tài liệu Nginx lưu ý timeout kết nối **thường không thể vượt quá 75 giây** do giới hạn/thực tế của hệ điều hành và cơ chế kết nối. Không dùng một giá trị rất dài để bù cho backend hoặc mạng không khỏe.

### 2.2. Connection refused khác connection timeout

Hai trường hợp này thường bị nhầm:

| Tình huống | Điều xảy ra ở mạng | Kết quả thường gặp |
|---|---|---|
| Port đóng, host trả RST | TCP từ chối nhanh | Nginx thường trả 502 Bad Gateway |
| Firewall drop SYN hoặc route bị blackhole | Không có phản hồi kết nối | Có thể chờ đến `proxy_connect_timeout` rồi trả 504 |
| Host không phân giải được ở bước DNS | Chưa có IP để kết nối | Lỗi phân giải, không phải timeout TCP connect |
| TCP kết nối được nhưng TLS upstream thất bại | TCP đã mở nhưng TLS handshake/certificate không hợp lệ | Thường là lỗi gateway; xem error log TLS |
| Backend chấp nhận kết nối nhưng không xử lý request | Kết nối đã thiết lập | Có thể gặp `proxy_send_timeout` hoặc `proxy_read_timeout` ở giai đoạn sau |

Status cuối còn phụ thuộc loại lỗi, thời điểm và việc upstream có trả HTTP response hợp lệ hay không. **Không kết luận nguyên nhân chỉ từ 502 hoặc 504**; đọc error log cùng `$upstream_addr`.

### 2.3. DNS không nằm chung một cách đơn giản với proxy_connect_timeout

Khi hostname upstream được phân giải lúc Nginx nạp cấu hình, lỗi có thể xuất hiện khi chạy `nginx -t` hoặc reload, trước khi request đi vào location.

Khi dùng runtime resolver (ví dụ `proxy_pass` có hostname trong biến hoặc upstream động được cấu hình phù hợp), việc hỏi DNS có timer riêng như `resolver_timeout`:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;
    resolver_timeout 5s;
}
~~~

`resolver_timeout` điều khiển thời gian chờ xử lý phân giải DNS theo cơ chế resolver của Nginx. `proxy_connect_timeout` áp dụng cho bước thiết lập kết nối tới địa chỉ upstream sau khi có địa chỉ để kết nối. Vì vậy, tăng connect timeout không phải cách sửa lỗi DNS timeout.

### 2.4. Giá trị quá ngắn và quá dài

**Quá ngắn:**

- Backend ở xa hoặc có TLS handshake chậm có thể bị đánh rớt dù cuối cùng vẫn sẵn sàng.
- Một đợt tải cao ngắn ở mạng có thể tạo nhiều 504.
- Retry sang backend khác làm tăng tải cho cả cụm nếu nhiều request cùng thất bại.

**Quá dài:**

- Request giữ tài nguyên và chờ một backend không phản hồi.
- Client/LB phía trước có thể hết hạn trước Nginx, khiến Nginx tiếp tục chờ cho một client đã rời đi.
- Kết nối pending tích lũy, tăng latency và làm cạn giới hạn kết nối.

Chọn connect timeout theo độ trễ kết nối bình thường, độ biến thiên chấp nhận được và ngân sách thời gian của toàn chuỗi; không chỉ dựa vào giá trị mặc định.

## 3. proxy_send_timeout: thời gian gửi request đến upstream

### 3.1. Nó đo khoảng chờ giữa các lần ghi

`proxy_send_timeout` không đặt giới hạn tổng thời gian để gửi toàn bộ request body. Nó đặt giới hạn **giữa hai thao tác ghi liên tiếp** khi Nginx gửi request tới upstream.

~~~nginx
location /upload/ {
    proxy_send_timeout 20s;
    proxy_pass http://upload_backend;
}
~~~

Nếu backend đọc request chậm, socket send buffer đầy và Nginx không thể tiếp tục ghi, timer có thể hết hạn khi khoảng chờ giữa các lần ghi vượt 20 giây.

Ngược lại, nếu Nginx vẫn ghi được từng phần dữ liệu đều đặn, request có thể mất tổng cộng lâu hơn 20 giây mà không vi phạm `proxy_send_timeout`. Đây là khác biệt quan trọng giữa **inactivity timeout** và **total deadline**.

### 3.2. Những yếu tố ảnh hưởng gửi request

- Request headers và body lớn.
- Upload từ client chậm.
- Backend đọc body chậm hoặc bị block khi ghi vào storage.
- Network congestion hoặc TCP flow control.
- Buffering và kích thước dữ liệu Nginx đã nhận từ client.
- HTTP/1.1, chunked request và cấu hình phiên bản upstream.

`proxy_send_timeout` đo đường Nginx → upstream. Nó không đo thời gian client gửi body lên Nginx. Nếu client upload quá chậm, cần xem timeout phía client của Nginx như `client_body_timeout`, không dùng `proxy_send_timeout` để thay thế.

### 3.3. Tác động của proxy_request_buffering

Khi `proxy_request_buffering on` (mặc định thông thường), Nginx thường đọc toàn bộ request body từ client trước khi gửi body đến upstream; body lớn có thể được ghi vào tệp tạm.

~~~nginx
location /upload/ {
    client_max_body_size 100m;
    client_body_timeout 30s;

    proxy_request_buffering on;
    proxy_send_timeout 20s;

    proxy_pass http://upload_backend;
}
~~~

Trong chế độ này:

1. Client upload body tới Nginx.
2. Nginx đọc/đệm body.
3. Sau khi có đủ body, Nginx gửi request tới upstream.
4. `proxy_send_timeout` tác động đến quá trình ghi request tới upstream.

Nếu client mất 90 giây để upload đều đặn, `proxy_send_timeout 20s` không tự cắt upload ở giây thứ 20. `client_body_timeout` mới là một trong những timer cần xem xét cho khoảng chờ giữa các lần đọc body từ client.

Khi `proxy_request_buffering off`, Nginx có thể chuyển body lên upstream ngay khi nhận được:

~~~nginx
location /upload-stream/ {
    client_max_body_size 100m;
    client_body_timeout 30s;

    proxy_request_buffering off;
    proxy_send_timeout 20s;

    proxy_pass http://upload_backend;
}
~~~

Nếu backend đọc chậm, việc ghi upstream có thể bị backpressure trong khi client vẫn đang upload. Hai chặng Client → Nginx và Nginx → upstream tương tác với nhau, vì vậy cần thử với body lớn và backend đọc chậm trong lab. Khi request body đã bắt đầu được gửi đến upstream, khả năng Nginx thử lại một backend khác có thể bị hạn chế.

### 3.4. Timeout gửi request không có nghĩa backend đã hủy

Nếu Nginx gặp `proxy_send_timeout`, kết nối upstream có thể bị đóng. Backend có thể đã nhận một phần body, đã tạo tệp tạm hoặc đã bắt đầu một tác vụ. Việc socket đóng không tự xóa dữ liệu dở dang hoặc rollback giao dịch.

Đối với upload:

- Ghi vào tệp tạm, xác minh kích thước/checksum rồi mới finalize.
- Xóa hoặc đánh dấu upload dở dang khi phát hiện lỗi.
- Nếu dùng multipart/object storage, quản lý vòng đời upload session.
- Với API có tác dụng phụ, dùng idempotency key và trạng thái truy vấn được.

## 4. proxy_read_timeout: thời gian chờ response từ upstream

### 4.1. Timer đọc response từ backend

Sau khi Nginx gửi request, upstream có thể cần thời gian xử lý rồi mới trả response. `proxy_read_timeout` giới hạn khoảng chờ **giữa các lần đọc liên tiếp từ upstream**.

~~~nginx
location /reports/ {
    proxy_read_timeout 45s;
    proxy_pass http://report_backend;
}
~~~

Nó bao gồm tình huống Nginx đang đợi byte đầu tiên của response (thường là response header), và các khoảng chờ tiếp theo giữa các phần response được đọc. Nếu upstream không truyền dữ liệu trong khoảng thời gian cấu hình, Nginx có thể đóng kết nối và trả gateway timeout.

### 4.2. Đây không phải thời gian tối đa của toàn bộ response

Ví dụ cấu hình:

~~~nginx
proxy_read_timeout 30s;
~~~

Backend xử lý 90 giây, sau đó mới gửi response header và body. Nếu không có dữ liệu nào được gửi trong 30 giây đầu, Nginx có thể timeout trước khi nhận kết quả.

Nhưng nếu backend gửi dữ liệu đều đặn, mỗi lần cách nhau dưới 30 giây, response có thể kéo dài tổng cộng 90 giây hoặc lâu hơn mà không vi phạm timer này.

~~~mermaid
gantt
    title proxy_read_timeout 30s đo khoảng im lặng, không đo tổng thời gian
    dateFormat  ss
    axisFormat %S s
    section Backend
    Xử lý và im lặng 20s :a1, 00, 20s
    Gửi chunk 1          :milestone, m1, 20, 0s
    Xử lý 20s            :a2, 20, 20s
    Gửi chunk 2          :milestone, m2, 40, 0s
    Xử lý 20s            :a3, 40, 20s
    Gửi chunk 3          :milestone, m3, 60, 0s
~~~

Sơ đồ cho thấy các khoảng im lặng 20 giây nhỏ hơn timeout 30 giây. Tổng luồng vẫn kéo dài 60 giây.

### 4.3. Chậm trước header và chậm giữa các chunk

Hai kiểu response chậm có thể trông giống nhau với người dùng nhưng khác trong log:

**Chậm trước response header:**

~~~text
Nginx gửi request
       |
       |---- backend xử lý 40 giây, chưa gửi byte nào ----|
                                                        HTTP 200 + headers
~~~

Nếu `proxy_read_timeout 30s`, Nginx có thể timeout trước khi nhận header.

**Chậm giữa các chunk:**

~~~text
Nginx nhận header + chunk 1
       |
       |---- backend im lặng 40 giây ----|
                                      chunk 2
~~~

Trường hợp này cũng có thể timeout, dù header đã được nhận. Nếu backend gửi heartbeat/chunk định kỳ trong mỗi khoảng ngắn hơn timeout, Nginx có thể tiếp tục giữ response.

### 4.4. Dùng cho API thông thường và endpoint stream

API JSON ngắn có thể dùng một khoảng read timeout vừa đủ cho thời gian xử lý dự kiến:

~~~nginx
location /api/ {
    proxy_read_timeout 30s;
    proxy_pass http://api_backend;
}
~~~

Endpoint SSE/stream dài cần chính sách khác:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 75s;
    proxy_pass http://event_backend;
}
~~~

Nếu backend gửi heartbeat mỗi 20 giây, khoảng im lặng vẫn nằm dưới 75 giây. Tuy nhiên:

- Heartbeat phải thực sự đi qua backend → Nginx; client gửi dữ liệu ngược chiều không đặt lại timer đọc upstream.
- Nếu framework, CDN hoặc proxy khác buffer heartbeat, Nginx có thể không nhận được dữ liệu đúng lúc.
- Nếu backend chết nhưng socket chưa đóng, heartbeat/timeout cần phát hiện kết nối không còn tiến triển.
- Tắt buffering không thay thế timeout và không tự đảm bảo backend dừng khi client ngắt.

### 4.5. WebSocket và gRPC

Với WebSocket qua HTTP proxy, `proxy_read_timeout` có thể giới hạn khoảng im lặng khi Nginx đọc dữ liệu từ upstream sau khi nâng cấp. Nếu server WebSocket không gửi dữ liệu/ping trong khoảng dài hơn timeout, tunnel có thể bị đóng. Cấu hình ping/heartbeat từ server cần phù hợp với timeout và các tầng proxy khác.

Với `grpc_pass`, Nginx có các directive tương ứng của gRPC module:

- `grpc_connect_timeout`
- `grpc_send_timeout`
- `grpc_read_timeout`

Không mặc định cho rằng `proxy_read_timeout` áp dụng cho location dùng `grpc_pass`. Cần cấu hình và kiểm tra directive đúng module, deadline ở gRPC client và cancellation context ở ứng dụng. Một RPC dài nhưng có tiến triển/trailers vẫn cần được kiểm thử theo giao thức thực.

## 5. So sánh ba timeout bằng một bảng

| Tiêu chí | `proxy_connect_timeout` | `proxy_send_timeout` | `proxy_read_timeout` |
|---|---|---|---|
| Hướng dữ liệu | Nginx mở kết nối tới upstream | Nginx → upstream | Upstream → Nginx |
| Giai đoạn | Trước khi gửi request | Gửi request headers/body | Nhận response headers/body |
| Điều kiện timeout | Kết nối chưa được thiết lập trong thời gian cho phép | Quá lâu không ghi tiếp được request | Quá lâu không đọc được dữ liệu tiếp theo |
| Có phải tổng thời gian? | Không phải tổng thời gian request | Không | Không |
| Ví dụ lỗi | Firewall drop SYN | Backend không đọc upload | Backend xử lý quá lâu/stream ngừng |
| Lệnh log hữu ích | `$upstream_connect_time` | Có thể cần log/error log và quan sát request body | `$upstream_header_time`, `$upstream_response_time` |
| Endpoint nhạy cảm | Mọi proxy request | Upload/body lớn | API chậm, report, SSE, WebSocket |
| Timeout phía client tương ứng? | Client connect timeout là chặng khác | Client upload timeout là chặng khác | Client tổng thời gian/đọc response là chặng khác |

Không chọn ba giá trị bằng nhau chỉ vì chúng cùng có mặc định 60 giây. Mỗi giai đoạn có phân bố độ trễ và rủi ro riêng.

## 6. Phân biệt timeout upstream với timeout của client và Nginx

### 6.1. Các timer không thay thế nhau

| Directive/cấu hình | Kết nối hoặc giai đoạn | Câu hỏi nó trả lời |
|---|---|---|
| `proxy_connect_timeout` | Nginx → upstream | Nginx chờ thiết lập kết nối backend tối đa bao lâu? |
| `proxy_send_timeout` | Nginx → upstream | Nginx có thể chờ bao lâu giữa các lần ghi request? |
| `proxy_read_timeout` | Upstream → Nginx | Nginx có thể chờ bao lâu giữa các lần đọc response? |
| `client_header_timeout` | Client → Nginx | Nginx chờ request headers từ client trong khoảng cho phép thế nào? |
| `client_body_timeout` | Client → Nginx | Nginx chờ dữ liệu request body giữa các lần đọc bao lâu? |
| `send_timeout` | Nginx → client | Nginx chờ giữa các lần ghi response cho client bao lâu? |
| `keepalive_timeout` | Kết nối client idle | Giữ kết nối keepalive rảnh trong bao lâu? |
| `resolver_timeout` | Nginx → DNS resolver | Chờ phân giải tên runtime bao lâu? |
| Curl `--connect-timeout` | Curl → server/proxy | Giai đoạn kết nối của curl có thể kéo dài bao lâu? |
| Curl `--max-time` | Toàn transfer của curl | Tổng thời gian request/response từ client tối đa bao lâu? |
| Load balancer/CDN timeout | Proxy phía trước ↔ Nginx | Lớp phía trước chờ origin bao lâu? |
| Application deadline | Backend handler/DB/worker | Công việc nghiệp vụ được phép chạy tối đa bao lâu? |

Ví dụ client đóng kết nối sau 20 giây không chứng minh `proxy_read_timeout` đã hết. Có thể curl `--max-time 20`, CDN timeout 20 giây, hoặc ứng dụng tự hủy. Phải biết lớp nào phát sinh sự kiện.

### 6.2. Ví dụ nhiều lớp timeout

Giả sử hệ thống có ngân sách:

~~~text
Application deadline:          25s
Nginx proxy_read_timeout:      30s
Load balancer origin timeout:  35s
Client total timeout:          40s
~~~

Mục đích là để ứng dụng có cơ hội kết thúc hoặc trả lỗi có kiểm soát trước khi Nginx bỏ chờ; Nginx có thời gian trả response trước khi LB đóng kết nối; client chờ lâu hơn LB một khoảng nhỏ.

Đây chỉ là ví dụ về thứ tự, không phải quy tắc tuyệt đối. Một endpoint streaming cần timeout theo khoảng im lặng; một API trả kết quả dài có thể dùng job bất đồng bộ thay vì tăng mọi timer lên nhiều phút. Nếu LB timeout nhỏ hơn Nginx, LB có thể đóng kết nối trước và Nginx ghi 499 dù backend vẫn tiếp tục xử lý.

### 6.3. Đặt deadline ứng dụng để tránh công việc vô hạn

Nginx timeout là giới hạn giao tiếp. Backend nên có deadline/cancellation riêng cho:

- Query database.
- Gọi dịch vụ downstream.
- Chờ queue hoặc lock.
- Tính toán CPU.
- Đọc/ghi object storage.

Nếu chỉ đặt `proxy_read_timeout 10m` nhưng DB query không có timeout, một sự cố có thể giữ connection pool và worker quá lâu. Ngược lại, nếu application deadline ngắn hơn nhiều so với yêu cầu nghiệp vụ, backend có thể trả lỗi dù Nginx vẫn sẵn sàng chờ.

Timeout nên có thứ tự và có lý do ở từng tầng, đồng thời được truyền dưới dạng deadline/context nếu kiến trúc ứng dụng hỗ trợ.

## 7. Ảnh hưởng của retry và upstream load balancing

### 7.1. Một request có thể có nhiều lần connect/read

~~~nginx
upstream api_pool {
    server 10.30.0.25:8080;
    server 10.30.0.26:8080;
}

location /api/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 12s;

    proxy_pass http://api_pool;
}
~~~

Nginx có thể thử server khác trong các trường hợp cho phép, ví dụ kết nối lỗi hoặc timeout. Thời gian tổng của request có thể bao gồm nhiều lần thử và các giai đoạn chờ, nên không thể suy ra tổng deadline chỉ bằng cách nhìn một giá trị `proxy_read_timeout`.

`proxy_next_upstream_timeout` giới hạn khoảng thời gian cho phép chuyển request tới server tiếp theo theo cơ chế retry; nó không phải tổng timeout end-to-end của mọi thao tác ở mọi lớp. `proxy_next_upstream_tries` giới hạn số lần thử.

### 7.2. Retry không luôn an toàn

- Nginx chỉ có thể thử server khác trước khi response đã được gửi tới client.
- Request không idempotent đã gửi tới upstream có giới hạn retry mặc định; không bật `non_idempotent` khi chưa có idempotency ở ứng dụng.
- Nếu request body đã stream một phần, không phải lúc nào cũng có thể phát lại an toàn.
- Retry nhiều lần có thể làm backend quá tải hơn khi hệ thống đang chậm.
- Client, CDN, Nginx và SDK có thể cùng retry, tạo retry storm.

Với thao tác tạo đơn hàng, thanh toán, gửi email hoặc ghi dữ liệu, dùng idempotency key, transaction và trạng thái truy vấn được. Timeout chỉ cho biết một tầng không nhận được kết quả đúng hạn; nó không chứng minh backend chưa thực hiện side effect.

### 7.3. Đừng đặt timeout quá ngắn rồi dựa vào retry

Nếu mỗi backend cần 4 giây ở tải bình thường nhưng `proxy_read_timeout` chỉ là 2 giây, Nginx có thể bỏ một backend khỏe và chuyển request sang server khác. Điều đó tạo tải lặp và làm latency tăng. Trước khi bật retry, hãy đo latency distribution, xác định timeout hợp lý và kiểm tra lý do backend chậm.

## 8. Cấu hình ví dụ theo loại workload

### 8.1. API JSON thông thường

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;

    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://api_backend;
}
~~~

Giả định API thường xử lý dưới vài giây và không stream lâu. Các giá trị ở đây tạo giới hạn chờ tương đối rõ ràng, nhưng cần đo p95/p99, load spike và timeout của database.

### 8.2. Upload lớn

~~~nginx
location /upload/ {
    client_max_body_size 200m;
    client_body_timeout 60s;

    proxy_request_buffering on;
    proxy_connect_timeout 3s;
    proxy_send_timeout 60s;
    proxy_read_timeout 60s;

    proxy_pass http://upload_backend;
}
~~~

Trong ví dụ này, `client_body_timeout` quản lý khoảng chờ khi Nginx đọc body từ client; `proxy_send_timeout` quản lý việc ghi body/request tới backend. Nếu backend đọc chậm, cần đo tốc độ ghi và buffer. Với streaming upload, cân nhắc `proxy_request_buffering off` nhưng phải kiểm tra việc xử lý body dở dang và retry.

### 8.3. API tạo báo cáo lâu

Nếu endpoint cần tính toán 2 phút rồi mới trả kết quả, tăng `proxy_read_timeout` lên 2 phút có thể giúp kết nối không bị Nginx cắt, nhưng client/LB phía trước vẫn có thể timeout. Một mô hình bền vững hơn:

~~~text
POST /reports
    → lưu job và trả 202 Accepted + report_id

GET /reports/{report_id}
    → queued / running / succeeded / failed

GET /reports/{report_id}/download
    → tải kết quả khi đã sẵn sàng
~~~

Nếu vẫn dùng request đồng bộ, cấu hình cần thống nhất với deadline của ứng dụng, LB và client; không chỉ tăng một timer tại Nginx.

### 8.4. SSE/streaming response

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 75s;

    proxy_pass http://event_backend;
}
~~~

Backend cần gửi heartbeat thường xuyên hơn 75 giây. `proxy_send_timeout` ở đây vẫn liên quan request gửi tới backend, không phải thời gian Nginx gửi sự kiện về client; nếu client đọc chậm, cần xem `send_timeout` và flow control ở đường Nginx → client.

### 8.5. HTTPS upstream

~~~nginx
location /secure-api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;

    proxy_pass https://api.internal.example.test:8443;
}
~~~

Khi upstream HTTPS, bước thiết lập kết nối bao gồm việc cần hoàn thành handshake TLS để bắt đầu trao đổi HTTP. Nếu CA/SAN/SNI sai, request có thể thất bại dù TCP port mở. Đừng tăng connect timeout để “sửa” certificate verify error; hãy xem error log TLS và CA/hostname.

## 9. Đọc log để xác định timeout ở giai đoạn nào

### 9.1. Các biến thời gian upstream

Một `log_format` hữu ích:

~~~nginx
log_format proxy_timing
    'rid=$request_id request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time="$request_time" '
    'bytes_sent=$body_bytes_sent';

server {
    access_log /var/log/nginx/proxy-timing.log proxy_timing;
}
~~~

Các biến có ý nghĩa:

| Biến | Cách đọc |
|---|---|
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream; với HTTPS có thể bao gồm thời gian handshake TLS |
| `$upstream_header_time` | Thời gian đến lúc Nginx nhận response header từ upstream |
| `$upstream_response_time` | Thời gian xử lý response upstream theo phép đo Nginx; có thể có nhiều giá trị khi retry |
| `$request_time` | Tổng thời gian Nginx xử lý request đến khi ghi log |
| `$upstream_addr` | Địa chỉ upstream được thử |
| `$upstream_status` | Status các lần upstream được ghi nhận |
| `$status` | Status cuối trong access log Nginx |

Với nhiều lần retry, các biến upstream có thể chứa danh sách nhiều giá trị, thường phân tách theo lần thử/nhóm. Cần đọc toàn bộ chuỗi thay vì chỉ lấy giá trị đầu hoặc cuối.

### 9.2. Mẫu log và cách diễn giải

**Kết nối chậm:**

~~~text
status=504 upstream="10.30.0.25:8080"
connect="3.001" header="-" response="3.001" request_time="3.002"
~~~

Đây là mẫu minh họa một lần thử kết nối hết hạn sau khoảng 3 giây. Đọc error log để xác định TCP connect timeout, firewall drop hay nguyên nhân khác.

**Kết nối nhanh nhưng chờ response header lâu:**

~~~text
status=504 upstream="10.30.0.25:8080"
connect="0.002" header="-" response="30.001" request_time="30.002"
~~~

Có thể backend đã nhận request nhưng không gửi header trong khoảng cho phép; xác minh thông báo `upstream timed out while reading response header from upstream` và log ứng dụng.

**Response có header rồi body bị ngừng:**

~~~text
status=504 upstream="10.30.0.25:8080"
connect="0.002" header="0.010" response="30.011" request_time="30.012"
~~~

Ví dụ này gợi ý header đã về sớm, nhưng việc đọc response tiếp theo bị timeout. Nếu header/body đã bắt đầu gửi cho client, kết quả status thực tế còn phụ thuộc thời điểm Nginx đã gửi header ra ngoài hay chưa; log không thể được diễn giải tách khỏi giai đoạn response.

### 9.3. Error log bổ sung ngữ cảnh

Các thông báo thường gặp:

| Error log | Giai đoạn |
|---|---|
| `upstream timed out ... while connecting to upstream` | Thiết lập kết nối |
| `upstream timed out ... while sending request to upstream` | Gửi request |
| `upstream timed out ... while reading response header from upstream` | Chờ response header |
| `upstream timed out ... while reading upstream` | Đọc response body/tiếp tục response |
| `connect() failed (111: Connection refused) while connecting to upstream` | Kết nối bị từ chối nhanh |
| `SSL_do_handshake() failed` | TLS handshake, thường ở upstream hoặc listener tương ứng |

Chuỗi log, mã errno và cách ghi có thể khác theo OS/Nginx version. Hãy dùng error log cùng access log có request ID và log backend. Không tăng mức debug toàn cục trên production kéo dài chỉ để xem một request.

## 10. Kiểm thử ba timeout có kiểm soát

### 10.1. Kiểm tra cú pháp và cấu hình đã nạp

~~~bash
nginx -V
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` cho biết phiên bản/build. `nginx -t` kiểm tra cú pháp và một số điều kiện nạp. `nginx -T` giúp xem timeout thực tế được khai báo ở cấp `http`/`server`/`location` và có bị location cụ thể ghi đè không.

Nếu chạy systemd và cấu hình hợp lệ, có thể reload bằng `sudo systemctl reload nginx`. Trong container hoặc instance tùy chỉnh, dùng cơ chế tương ứng. Không áp dụng các ví dụ gây timeout trên production.

### 10.2. Test connect timeout

Để kiểm tra `proxy_connect_timeout`, cần một IP/port mà gói kết nối bị **drop hoặc không có phản hồi** trong môi trường lab. Port đóng thường trả RST nhanh và tạo connection refused, không phải một phép thử timeout thực sự.

~~~nginx
location /connect-test/ {
    proxy_connect_timeout 2s;
    proxy_pass http://192.0.2.10:8080;
}
~~~

IP `192.0.2.10` chỉ là địa chỉ tài liệu. Trong lab, thay bằng một endpoint được phép thử có hành vi drop kết nối. Quan sát:

- Request có mất khoảng 2 giây ở giai đoạn connect không?
- Error log có ghi `while connecting to upstream` không?
- `$upstream_connect_time` có gần giới hạn không?
- Status cuối là 504 hay một lỗi khác theo tình huống?

Nếu dùng port chưa có listener trên localhost, nhiều khả năng kết quả là refused ngay; đó là bài test kết nối thất bại nhanh, không phải connect timeout.

### 10.3. Test send timeout

Cần backend chấp nhận TCP nhưng đọc request body chậm hoặc ngừng đọc, và request body đủ lớn để Nginx phải chờ khả năng ghi upstream.

~~~nginx
location /send-test/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_send_timeout 2s;
    proxy_pass http://slow_reader_backend;
}
~~~

Dùng client upload có giới hạn tốc độ hoặc body lớn trong môi trường lab:

~~~bash
curl -v --limit-rate 32k \
  --data-binary @large-test-file.bin \
  http://127.0.0.1:8080/send-test/
~~~

`--limit-rate` giới hạn tốc độ truyền của curl theo phiên bản; phép thử này chỉ tạo upload chậm từ client. Để thực sự kích hoạt `proxy_send_timeout`, backend phải đọc chậm đủ để Nginx bị backpressure khi ghi. Nếu Nginx buffer toàn bộ body và backend vẫn đọc nhanh, timeout có thể không xảy ra. Kiểm tra error log có `while sending request to upstream` hay không.

### 10.4. Test read timeout trước response header

Dùng endpoint backend cố tình chờ lâu hơn giá trị timeout rồi mới gửi byte đầu tiên. Ví dụ Nginx:

~~~nginx
location /wait-header/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 3s;
    proxy_pass http://delay_backend;
}
~~~

Gọi:

~~~bash
curl -v --max-time 10 \
  http://127.0.0.1:8080/wait-header/
~~~

Nếu backend im lặng 5 giây rồi mới trả response, Nginx có thể kết thúc sau khoảng 3 giây chờ đọc. Error log thường ghi `while reading response header from upstream`.

### 10.5. Test read timeout giữa các chunk

Endpoint stream có thể gửi chunk đầu rồi đợi lâu hơn timeout trước chunk kế:

~~~nginx
location /slow-chunks/ {
    proxy_buffering off;
    proxy_read_timeout 3s;
    proxy_pass http://delay_backend;
}
~~~

Backend gửi:

~~~text
t=0s: HTTP 200 + chunk "start"
t=5s: chunk "finish"
~~~

Client có thể đã nhận header 200 và chunk đầu; sau khoảng im lặng 3 giây, Nginx đóng stream trước khi chunk thứ hai đến. Không thể đổi response đã bắt đầu thành một trang 504 HTML sạch; client có thể thấy body thiếu hoặc kết nối bị đóng.

### 10.6. Ma trận test

| Test | Điều kiện mô phỏng | Directive | Dấu hiệu cần thấy |
|---|---|---|---|
| Connect nhanh thành công | Backend listen bình thường | `proxy_connect_timeout` | Connect time thấp |
| Connect refused | Port đóng trả RST | `proxy_connect_timeout` | Lỗi nhanh, không đợi hết timeout |
| Connect bị drop | Không có phản hồi TCP | `proxy_connect_timeout` | Timeout khi connecting |
| Send bị backpressure | Backend không đọc body đủ nhanh | `proxy_send_timeout` | Timeout while sending request |
| Upload client chậm | Client gửi body nhỏ giọt | `client_body_timeout` | Timeout phía client-body nếu khoảng đọc vượt giới hạn |
| Chờ response header | Backend chưa gửi byte đầu | `proxy_read_timeout` | Timeout while reading response header |
| Chunk gap dài | Backend gửi một chunk rồi im lặng | `proxy_read_timeout` | Stream đóng khi gap vượt giới hạn |
| Heartbeat đều | Backend gửi chunk trước mỗi timeout | `proxy_read_timeout` | Stream tiếp tục dù tổng thời gian dài |
| Client đọc chậm | Nginx khó ghi response cho client | `send_timeout` và buffering | Phân biệt với upstream read timeout |

## 11. Bài toán thực tế và cách chọn giá trị

### 11.1. API có thời gian xử lý ngắn

Giả sử p99 backend khoảng 4 giây, connect bình thường dưới 100 ms, request body nhỏ:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 12s;
    proxy_pass http://api_backend;
}
~~~

Đây chỉ là ví dụ. Nếu backend đôi lúc cần 15 giây do báo cáo hoặc downstream, cần tách endpoint thay vì nâng timeout của mọi API lên 2 phút. Timeout quá rộng có thể giữ tài nguyên khi backend đã suy giảm.

### 11.2. Upload lớn

Đối với upload, cần đo riêng:

- Client → Nginx: tốc độ upload, `client_body_timeout`, giới hạn body.
- Nginx → upstream: tốc độ backend đọc, `proxy_send_timeout`.
- Upstream → Nginx: thời gian backend xác nhận/response, `proxy_read_timeout`.
- Nginx → client: thời gian trả kết quả upload, `send_timeout`.

Một upload 500 MB có thể mất vài phút nếu truyền đều đặn. Timeout giữa các thao tác 30 giây vẫn có thể phù hợp nếu dữ liệu luôn tiến triển; tổng upload dài hơn 30 giây không tự vi phạm.

### 11.3. API xử lý lâu

Nếu backend cần nhiều phút không gửi response, tăng `proxy_read_timeout` chỉ giải quyết việc Nginx chờ lâu hơn. Cần xem:

- Client có giữ kết nối lâu được không?
- CDN/LB có timeout nhỏ hơn không?
- Backend worker/DB có giới hạn riêng không?
- Người dùng có thể rời trang rồi quay lại xem kết quả không?
- Có thể trả 202 và tạo job bền vững không?

Đối với công việc nặng, mô hình job/status/download thường dễ vận hành hơn một request HTTP đồng bộ kéo dài.

### 11.4. Streaming và heartbeat

Một stream cần định nghĩa chu kỳ heartbeat, ví dụ backend gửi comment SSE mỗi 15 giây:

~~~text
: keep-alive

~~~

Nếu `proxy_read_timeout` là 60 giây, heartbeat 15 giây tạo khoảng cách có dư địa. Nhưng phải tính cả CDN/LB khác và buffering của từng tầng. Heartbeat từ client tới server không thay thế heartbeat từ upstream tới Nginx đối với timer đọc response.

## 12. Những sai lầm cấu hình thường gặp

1. **Coi `proxy_read_timeout` là tổng thời gian API.** Nó đo khoảng im lặng giữa các lần đọc, không phải deadline toàn request.
2. **Dùng `proxy_send_timeout` để sửa upload client chậm.** Nó áp dụng khi Nginx ghi request tới upstream; client-body timeout thuộc một chặng khác.
3. **Tăng cả ba timeout lên rất lớn.** Điều này có thể giữ nhiều kết nối chờ, che giấu backend chậm và làm cạn tài nguyên.
4. **Đặt timeout Nginx dài hơn LB phía trước mà không có lý do.** LB có thể đóng trước; Nginx tiếp tục xử lý cho một client đã rời.
5. **Dùng `proxy_read_timeout` cho DNS.** Runtime DNS có `resolver_timeout` riêng; lỗi DNS cần kiểm tra resolver.
6. **Nhầm refused với timeout.** Port đóng có thể thất bại ngay; muốn thử timeout connect phải có tình huống drop/no response.
7. **Bật retry để che timeout quá ngắn.** Retry có thể nhân tải và tạo side effect trùng.
8. **Tắt buffering mà không hiểu body.** Streaming upload có thể làm backend nhận request chưa hoàn chỉnh và hạn chế retry.
9. **Dùng timeout rất dài cho WebSocket mà không heartbeat.** Kết nối chết có thể chiếm tài nguyên lâu; cần ping/pong và giới hạn session.
10. **Chỉ xem status cuối.** 504 không nói rõ connect, send hay read; cần error log và timing variables.
11. **Cho rằng backend bị hủy khi Nginx timeout.** Socket đóng không tự rollback DB hoặc dừng job.
12. **Sao chép timeout HTTP proxy sang gRPC.** `grpc_pass` có nhóm directive `grpc_*_timeout` riêng.

## 13. Checklist review trước khi triển khai

Với mỗi location proxy, trả lời:

- Upstream hostname/IP và port là gì? Có DNS runtime không?
- Connect timeout bao nhiêu? Giá trị có phù hợp độ trễ mạng/TLS và có nằm trong ngân sách toàn hệ thống không?
- Request body nhỏ hay lớn? Có buffering không? Backend đọc body với tốc độ nào?
- Send timeout có đủ cho giai đoạn ghi request nhưng không giữ kết nối vô hạn không?
- Backend thường mất bao lâu trước byte đầu tiên? p95/p99 là bao nhiêu?
- Endpoint trả một body ngắn hay stream? Khoảng heartbeat lớn nhất là bao nhiêu?
- Read timeout có lớn hơn khoảng im lặng hợp lệ nhưng vẫn phát hiện backend treo không?
- Client, CDN/LB và application deadline có thứ tự hợp lý không?
- Retry có thể gây xử lý trùng? Có idempotency key/transaction không?
- Log có connect/header/response time và request ID không?
- Đã test refused, dropped connect, slow upload, delayed header và slow chunk chưa?
- WebSocket/gRPC có dùng đúng nhóm directive/module riêng không?
- Khi client hủy, backend có nhận biết cancellation và giải phóng tài nguyên không?

## 14. Bài tập tự kiểm tra

1. Nêu giai đoạn mà `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout` áp dụng. Vẽ lại đường đi của một request và đánh dấu từng timer.
2. Vì sao `proxy_read_timeout 30s` không có nghĩa toàn bộ response phải hoàn tất trong 30 giây? Hãy đưa ví dụ stream kéo dài 5 phút nhưng vẫn hợp lệ.
3. Một backend port đóng trả RST ngay. Vì sao đây không phải phép thử đúng cho connect timeout? Cần mô phỏng loại mạng nào?
4. Nginx kết nối backend HTTPS, TCP mở nhưng certificate không khớp hostname. Đây là vấn đề nào? Vì sao tăng `proxy_connect_timeout` không sửa được?
5. Một client upload body 100 MB trong 90 giây, tốc độ đều. Với `proxy_request_buffering on` và `proxy_send_timeout 20s`, vì sao không thể kết luận request sẽ timeout sau 20 giây?
6. Khi `proxy_request_buffering off`, backend đọc body rất chậm. Mô tả cách backpressure có thể làm `proxy_send_timeout` hết hạn.
7. Phân biệt `client_body_timeout` với `proxy_send_timeout` bằng hai tình huống có cùng request upload.
8. Backend chờ 40 giây trước response header; `proxy_read_timeout` là 30 giây. Dự đoán kết quả và dấu hiệu error log.
9. Backend trả header/chunk đầu sau 1 giây, rồi im lặng 35 giây; read timeout 30 giây. Vì sao client có thể đã thấy HTTP 200 nhưng stream vẫn bị cắt?
10. SSE gửi heartbeat mỗi 20 giây, Nginx read timeout 60 giây. Tổng stream 30 phút. Có nhất thiết timeout không? Những tầng proxy nào khác cần kiểm tra?
11. Client timeout 20 giây, LB timeout 25 giây, Nginx read timeout 30 giây, backend deadline 40 giây. Nêu vấn đề trong thứ tự ngân sách này và một cách sắp xếp hợp lý hơn.
12. Nginx log `$upstream_connect_time=3.001` và không có header time. Bạn cần đọc error log nào để xác nhận connect timeout?
13. `$upstream_connect_time` thấp nhưng `$upstream_header_time` rất cao. Backend có thể đang làm gì? Phân biệt với trường hợp response body chậm.
14. Một request được retry từ backend A sang B; vì sao tổng thời gian có thể vượt một lần `proxy_read_timeout`? Biến log nào có thể chứa nhiều lần thử?
15. Khi nào không nên cấu hình `proxy_next_upstream non_idempotent`? Đưa ví dụ thanh toán hoặc tạo đơn.
16. Vì sao `resolver_timeout` và `proxy_connect_timeout` phải được kiểm tra riêng khi dùng hostname upstream động?
17. WebSocket chỉ có dữ liệu client → upstream nhưng server không gửi heartbeat. Timer nào có thể đóng tunnel và vì sao ping từ client có thể chưa đủ?
18. Một location dùng `grpc_pass`. Vì sao phải xem `grpc_read_timeout` thay vì mặc định copy `proxy_read_timeout`?
19. Hãy thiết kế ba bài test riêng: dropped TCP connect, backend đọc upload chậm, backend dừng gửi giữa hai chunk. Ghi lại status, error log và timing variables.
20. Một endpoint trả 504 sau 30 giây nhưng backend vẫn tiếp tục ghi dữ liệu vào DB. Giải thích vì sao timeout của proxy không tự rollback tác vụ và đề xuất cơ chế idempotency/cancellation.
21. Phân biệt `send_timeout` với `proxy_read_timeout` khi client đọc response rất chậm. `proxy_buffering on` có thể làm khác biệt thế nào?
22. Một hệ thống có nhiều location dùng chung upstream nhưng mỗi endpoint có latency khác nhau. Bạn tổ chức timeout ở cấp `http`, `server` hay `location` ra sao để dễ review và tránh ghi đè bất ngờ?

Khi thực hành, hãy ghi riêng **thời điểm kết nối bắt đầu/kết thúc**, **thời gian gửi request**, **thời điểm nhận response header**, **khoảng im lặng lớn nhất giữa các chunk**, **thời gian tổng**, **timeout từ từng tầng** và **kết quả backend**. Chỉ khi phân biệt các mốc này, bạn mới biết nên điều chỉnh timer nào thay vì tăng timeout một cách cảm tính.
