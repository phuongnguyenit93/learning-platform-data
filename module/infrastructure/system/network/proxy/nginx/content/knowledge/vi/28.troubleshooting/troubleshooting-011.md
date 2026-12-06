# Mã 499 trong log khi client đóng kết nối

## 1. Hiểu đúng mã 499 của Nginx

Mã trạng thái **499 Client Closed Request** là mã riêng của Nginx dùng trong log để ghi nhận tình huống client đóng kết nối trước khi Nginx hoàn tất việc trả response. Đây không phải status code chuẩn mà Nginx gửi cho client như một response HTTP thông thường: khi client đã đóng socket hoặc hủy stream, Nginx không còn đường truyền để gửi response hoàn chỉnh.

Ví dụ thường gặp:
- Người dùng bấm Stop, chuyển trang hoặc đóng tab khi request đang chạy.
- Browser/app hết thời gian chờ rồi hủy request.
- Mobile client chuyển mạng hoặc mất kết nối.
- Load balancer, CDN hoặc API gateway phía trước đóng kết nối vì deadline của nó đã hết.
- Client hủy một request cũ sau khi đã gửi request mới.
- Một ứng dụng gọi API bị cancel khi người dùng rời khỏi màn hình.

499 không tự chứng minh Nginx hoặc backend bị lỗi. Nó chỉ cho biết kết nối phía client đã đóng trước khi Nginx hoàn tất response. Muốn biết vì sao, cần ghép access log, error log, upstream timing, log ứng dụng và thời điểm client/LB hủy request.

Bài học thuộc chương **Khắc phục sự cố** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:**

- Giải thích chính xác ý nghĩa của 499 trong Nginx access log.
- Phân biệt client cancellation với lỗi timeout từ upstream.
- Tìm nguyên nhân từ client, browser, load balancer, mạng và backend.
- Đọc `$request_time`, `$upstream_response_time`, `$upstream_status` và error log.
- Hiểu `proxy_ignore_client_abort` và hành vi khi client ngắt kết nối.
- Thiết kế timeout, retry và API idempotency phù hợp.
- Dựng lab tái hiện 499 và phân biệt với 504.
- Xây dựng runbook để giảm 499 có nguyên nhân vận hành và giữ lại 499 do người dùng chủ động hủy.

## 2. 499 xuất hiện ở đâu trong vòng đời request?

### 2.1. Đường đi của một request reverse proxy

Một request có thể đi qua nhiều tầng:

~~~text
Browser / Mobile app
        |
        v
CDN / Load balancer / API gateway
        |
        v
Nginx reverse proxy
        |
        v
Application upstream
        |
        v
Database / cache / service khác
~~~

Ở mỗi kết nối, thành phần phía trước là client của thành phần phía sau. Vì vậy, khi Nginx ghi 499, “client” mà Nginx nhìn thấy có thể là:
- Browser/mobile app nếu kết nối trực tiếp tới Nginx.
- CDN hoặc load balancer nếu nó đứng trước Nginx.
- Một reverse proxy khác trong chuỗi proxy.

499 tại Nginx không nhất thiết có nghĩa người dùng cuối trực tiếp đóng tab. Có thể LB đã hết deadline, đóng kết nối tới Nginx, trong khi browser vẫn đang chờ LB.

### 2.2. Diễn tiến thường dẫn tới 499

Một tình huống phổ biến:

1. Client gửi request tới Nginx.
2. Nginx chọn location và gửi request tới upstream.
3. Backend xử lý lâu hoặc response lớn.
4. Client/LB hết thời gian chờ hoặc hủy request.
5. Kết nối client-Nginx bị đóng trước khi Nginx gửi xong response.
6. Nginx ghi status 499 trong access log.

Nếu upstream đã trả header hoặc một phần body trước khi client đóng, `$upstream_status` có thể chứa status như 200; Nginx vẫn có thể ghi 499 vì response không hoàn tất tới client. Nếu client đóng trước khi upstream phản hồi, upstream status/timing có thể trống hoặc hiển thị dấu gạch ngang tùy thời điểm và biến được ghi.

### 2.3. 499 không phải response mà client nhìn thấy

499 chủ yếu là trạng thái nội bộ để ghi log và thống kê tại Nginx. Client đóng kết nối nên thường không nhận được một HTTP response 499 hoàn chỉnh từ Nginx. Client có thể thấy:
- Request bị canceled trong browser developer tools.
- Lỗi timeout ở HTTP client.
- Connection reset/EOF.
- Request bị abort bởi ứng dụng gọi.
- Một status do CDN/LB trả nếu tầng đó tự tạo response cho client.

Khi điều tra, không yêu cầu người dùng tìm một response body 499 từ Nginx. Hãy đối chiếu thời điểm hủy ở client/LB với log tại Nginx.

## 3. Các nhóm nguyên nhân thường gặp

### 3.1. Client chủ động hủy request

Đây có thể là hành vi bình thường:
- Người dùng chuyển route trong SPA, ứng dụng hủy request dữ liệu của màn hình cũ.
- Autocomplete gửi nhiều request; request cũ bị hủy khi người dùng gõ tiếp.
- Người dùng bấm Cancel hoặc đóng trang.
- Client dùng AbortController/cancellation token để ngừng tác vụ không còn cần.
- Một ứng dụng đóng kết nối khi kết quả đã không còn được sử dụng.

Nếu 499 tập trung ở endpoint tìm kiếm, autocomplete hoặc request có vòng đời gắn với giao diện, có thể đây là hành vi mong đợi. Cần đánh giá tỷ lệ, endpoint, thời lượng và trải nghiệm thực tế trước khi coi đó là sự cố.

### 3.2. Client timeout ngắn hơn thời gian xử lý

Ví dụ:
- Client đặt deadline 3 giây.
- Backend thường xử lý trong 5 giây.
- Client hủy request sau 3 giây.
- Nginx ghi 499 khi phát hiện client đã đóng kết nối.

Trong trường hợp này, backend có thể hoàn tất ở giây thứ 5 nhưng client đã rời đi. Tăng `proxy_read_timeout` không tự giải quyết vấn đề nếu client vẫn có deadline 3 giây.

### 3.3. Load balancer hoặc CDN hết timeout

Trong chuỗi proxy, mỗi tầng có timeout riêng. Nếu LB chờ Nginx tối đa 30 giây nhưng backend cần 45 giây, LB có thể đóng kết nối tới Nginx ở giây 30. Nginx ghi 499 dù browser vẫn đang chờ LB.

Cần kiểm tra:
- Idle timeout của LB/CDN.
- Tổng request deadline của gateway.
- Timeout giữa LB và Nginx.
- Timeout giữa Nginx và upstream.
- Retry/cancel policy ở gateway.
- Log tại từng hop theo cùng timestamp/request ID.

Không tăng timeout ở Nginx một cách đơn lẻ nếu tầng phía trước vẫn đóng kết nối sớm hơn.

### 3.4. Backend chậm hoặc bị nghẽn

Backend chậm thường là yếu tố làm client mất kiên nhẫn:
- Database query chậm hoặc lock.
- Connection pool cạn.
- Queue/job worker quá tải.
- CPU, memory hoặc garbage collection gây pause.
- API phụ thuộc phản hồi chậm.
- Thread/event loop bị block.
- Response stream bị ngừng giữa chừng.

Backend chậm không trực tiếp đồng nghĩa 499. Nếu Nginx còn kết nối client và hết `proxy_read_timeout`, kết quả thường là 504. Nếu client đóng trước, Nginx có thể ghi 499. Thứ tự sự kiện quyết định trạng thái được ghi.

### 3.5. Mạng không ổn định và thiết bị di động

Mạng Wi-Fi/mobile có thể chuyển vùng, mất sóng, NAT state hết hạn hoặc TCP connection bị reset. Nginx có thể phát hiện client disconnect khi đang đọc request hoặc ghi response. Những sự kiện này có thể tạo 499 hoặc thông báo liên quan trong error log.

Nếu 499 tập trung theo ASN, quốc gia, mạng di động, loại client hoặc một vùng CDN, so sánh theo network path trước khi quy lỗi cho backend.

### 3.6. Response lớn hoặc stream kéo dài

Một response nhiều MB, download chậm, server-sent events, long polling hoặc streaming có thể kéo dài thời gian client giữ kết nối. Người dùng có thể hủy giữa chừng; proxy phía trước có thể áp idle timeout; ứng dụng có thể ngừng tiêu thụ stream.

Kiểm tra `body_bytes_sent`, `bytes_sent`, request duration, response size và endpoint. Với WebSocket/stream, một disconnect có thể là vòng đời bình thường của session, không phải lỗi xử lý request truyền thống.

### 3.7. Request upload bị client ngắt giữa chừng

Client có thể đóng kết nối khi đang upload file hoặc request body lớn. Nginx chưa nhận đủ body hoặc chưa gửi đầy đủ body tới upstream. Hãy kiểm tra:
- `$request_length` và thời lượng request.
- Client upload timeout và retry behavior.
- `client_body_timeout`.
- Network quality và kích thước upload.
- Error log liên quan đến đọc request body hoặc gửi body tới upstream.

Phân biệt upload bị hủy trước khi backend xử lý với request đã được backend nhận và bắt đầu tạo side effect.

## 4. Phân biệt 499 với các mã lỗi gần giống

| Trạng thái | Ý nghĩa điển hình tại Nginx | Hướng điều tra |
|---|---|---|
| 499 | Client phía trước Nginx đóng kết nối trước khi response hoàn tất | Client cancellation, LB timeout, mạng, request chậm |
| 408 | Nginx timeout khi chờ client gửi request/header/body theo cấu hình | Client gửi request chậm, `client_header_timeout`, `client_body_timeout` |
| 502 | Nginx nhận response upstream không hợp lệ hoặc không kết nối được theo tình huống | Backend process, reset, protocol, socket |
| 503 | Dịch vụ tạm thời không khả dụng hoặc được cấu hình trả 503 | Không có upstream khả dụng, app maintenance, policy |
| 504 | Nginx không nhận được dữ liệu upstream trong timeout tương ứng | `proxy_connect_timeout`, `proxy_read_timeout`, backend/dependency chậm |
| 444 | Nginx đóng kết nối mà không gửi response HTTP theo cấu hình `return 444` | ACL, scanner, policy hoặc cấu hình chủ động |

Các trạng thái này mô tả những sự kiện khác nhau. Một request có thể kết thúc bằng 499 ở Nginx ngay cả khi backend đã xử lý thành công, bởi client đóng trước khi nhận hết response.

### 4.1. So sánh 499 và 504

**499:** client đóng kết nối trước khi Nginx hoàn tất response.

**504:** Nginx vẫn đang xử lý request nhưng upstream không đáp ứng trong timeout, nên Nginx tạo response Gateway Timeout nếu client còn kết nối để nhận nó.

Ví dụ:
- Backend mất 10 giây mới trả response.
- Client timeout ở giây 3: Nginx có thể ghi 499.
- Client chờ 20 giây, nhưng `proxy_read_timeout` là 5 giây: Nginx có thể trả 504 ở khoảng thời gian timeout.
- Client timeout ở giây 3 và Nginx cũng có `proxy_read_timeout` 5 giây: sự kiện client đóng xảy ra trước, Nginx có thể ghi 499.

Đây là ví dụ minh họa thứ tự sự kiện; thời điểm thực tế còn phụ thuộc network, buffering và các tầng proxy.

### 4.2. Một số trường hợp 499 không phản ánh lỗi backend

- Người dùng hủy tìm kiếm cũ khi request mới được gửi.
- Browser hủy request khi đóng tab.
- Mobile app chuyển màn hình và cancel tác vụ không còn cần.
- Client đã nhận đủ dữ liệu cần thiết và chủ động đóng stream theo protocol.
- LB chủ động cắt kết nối do policy hoặc client ở phía trước đã hủy.

Cần gắn 499 với endpoint, client type, thời lượng và business impact. Không đặt mục tiêu tuyệt đối bằng 0 nếu hệ thống có cancellation hợp lệ.

## 5. Đọc access log để khoanh vùng 499

### 5.1. Log thêm thời gian và upstream status

Access log mặc định thường chưa đủ để phân tích request 499. Trong môi trường staging hoặc production theo chính sách log đã duyệt, có thể tạo format ghi thêm timing và thông tin upstream:

~~~nginx
http {
    log_format request_timing
        'time=$time_iso8601 '
        'request_id=$request_id '
        'status=$status '
        'method=$request_method '
        'request_uri="$request_uri" '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect_time="$upstream_connect_time" '
        'header_time="$upstream_header_time" '
        'response_time="$upstream_response_time" '
        'request_length=$request_length '
        'body_bytes_sent=$body_bytes_sent '
        'bytes_sent=$bytes_sent '
        'request_completion="$request_completion"';

    access_log /var/log/nginx/access_timing.log request_timing;
}
~~~

Các biến quan trọng:

| Biến | Ý nghĩa khi điều tra 499 |
|---|---|
| `$status` | Status Nginx ghi cho request, có thể là 499 |
| `$request_time` | Tổng thời gian từ lúc Nginx đọc byte đầu tiên của client tới khi ghi log sau khi request kết thúc |
| `$upstream_addr` | Địa chỉ upstream được chọn; có thể có nhiều giá trị nếu retry |
| `$upstream_status` | Status từ upstream; có thể trống nếu chưa nhận response |
| `$upstream_connect_time` | Thời gian kết nối tới upstream |
| `$upstream_header_time` | Thời gian nhận response header từ upstream |
| `$upstream_response_time` | Thời gian nhận response từ upstream |
| `$request_length` | Tổng độ dài request line, header và body request đã đọc |
| `$body_bytes_sent` | Số byte response body đã gửi tới client |
| `$bytes_sent` | Tổng byte response gửi tới client |
| `$request_completion` | `OK` nếu request hoàn tất; rỗng nếu request chưa hoàn tất theo định nghĩa biến |

Các biến upstream có thể chứa nhiều giá trị khi Nginx thử nhiều server hoặc nhiều upstream group. Dấu phân cách và số lượng giá trị cần được đọc theo thứ tự; không mặc định mỗi request chỉ có một lần thử.

### 5.2. Diễn giải các mẫu log

| Log quan sát | Giả thuyết ban đầu | Bước xác minh |
|---|---|---|
| `status=499`, `request_time=0.05`, không có upstream | Client hủy rất sớm, request bị hủy trước proxy hoặc chưa chọn upstream | Kiểm tra client, request parsing, access policy và log LB |
| `status=499`, `request_time=3.0`, `upstream_response_time=3.0` | Client/LB có thể có deadline khoảng 3 giây trong khi upstream đang xử lý | Đối chiếu timeout client/LB và trace backend |
| `status=499`, `upstream_status=200`, `body_bytes_sent` nhỏ | Upstream có thể đã trả 200 nhưng client đóng trước khi nhận hết body | Kiểm tra response size, tốc độ tải và client cancellation |
| `status=499`, `upstream_status` trống | Client đóng trước khi upstream trả header hoặc request chưa tới upstream | Đọc error log và backend access log |
| 499 tăng cùng `upstream_response_time` | Backend chậm có thể khiến client/LB hủy | Kiểm tra database, queue, CPU và dependency latency |
| 499 tăng nhưng upstream timing ổn định, request rất ngắn | Có thể là hành vi hủy chủ động hoặc lỗi ở client/LB/network | Phân nhóm theo endpoint, user agent, source và hop |

Đây là giả thuyết điều tra, không phải quy tắc kết luận. Ví dụ upstream status 200 không chứng minh toàn bộ response đã tới client; upstream status trống cũng không tự chứng minh backend chưa nhận request.

### 5.3. Đọc error log cùng access log

Một số thông báo error log có thể cho biết Nginx phát hiện client đóng kết nối ở giai đoạn nào, ví dụ:
- Client đóng khi Nginx đang đọc response header từ upstream.
- Client đóng khi Nginx đang gửi request tới upstream.
- Client đóng khi Nginx đang ghi response về phía client.

Mức độ và nội dung log phụ thuộc phiên bản, module và thời điểm phát hiện. Không phải mọi 499 đều có một dòng error log tương ứng ở mức log đang bật. Access log là nơi thống kê status; error log bổ sung ngữ cảnh về thao tác I/O bị gián đoạn.

Không bật error log mức debug trên toàn production chỉ để đếm 499. Debug log có thể rất lớn và chứa thông tin request nhạy cảm. Nếu cần, tái hiện có kiểm soát trên staging hoặc một node giới hạn.

### 5.4. Request ID để nối các tầng

Có thể tạo request ID ở Nginx rồi chuyển tiếp cho upstream:

~~~nginx
http {
    log_format request_id_log
        'request_id=$request_id status=$status '
        'request="$request" request_time=$request_time '
        'upstream_status="$upstream_status"';

    server {
        location / {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Ứng dụng nên ghi `X-Request-ID` trong log cùng với route, thời gian xử lý, trạng thái transaction và dependency. Nếu CDN/LB có trace ID riêng, lưu cả ID của từng hop hoặc cấu hình mapping rõ ràng.

Không tin request ID do client tự gửi nếu hệ thống dùng nó để phân quyền hoặc xác thực. Có thể tạo ID mới tại edge và lưu ID bên ngoài trong một header riêng đã được kiểm soát.

### 5.5. Bảo vệ dữ liệu trong log

Không ghi raw query, Authorization, Cookie, token hoặc request body chỉ để điều tra 499. Query string có thể chứa mã reset, email hoặc dữ liệu cá nhân. Nên:
- Chỉ log URI/route đã redacted nếu endpoint có query nhạy cảm.
- Giới hạn quyền đọc log và thời gian retention.
- Không đưa access/error log nguyên bản vào ticket công khai.
- Ghi request ID để tra cứu an toàn ở hệ thống log tập trung.
- Chỉ bật log chi tiết tạm thời với phạm vi và thời hạn rõ.

## 6. Đọc timing và xác định timeout ở tầng nào

### 6.1. Phân tích các mốc thời gian

Một access log 499 có thể cho biết request sống bao lâu ở Nginx và upstream đã xử lý đến đâu. Hãy so sánh:
- Thời điểm client bắt đầu request.
- Thời điểm client/LB hủy hoặc hết deadline.
- `$request_time` tại Nginx.
- `$upstream_connect_time`.
- `$upstream_header_time`.
- `$upstream_response_time`.
- Thời gian xử lý và completion trong application log.

Ví dụ:
- Client deadline: 4 giây.
- Upstream connect: 0.01 giây.
- Upstream header: 6 giây.
- Nginx ghi request_time gần 4 giây và status 499.

Mẫu này gợi ý client đóng trước khi backend trả header. Kiểm tra backend latency và deadline của client. Nếu Nginx request_time gần đúng một ngưỡng LB cố định, kiểm tra idle timeout/deadline của LB.

### 6.2. Phân biệt timeout kết nối và timeout đọc

Các directive proxy có semantics khác nhau:

| Directive | Kiểm soát |
|---|---|
| `proxy_connect_timeout` | Thời gian thiết lập kết nối tới upstream |
| `proxy_send_timeout` | Khoảng thời gian tối đa giữa các lần ghi liên tiếp request tới upstream |
| `proxy_read_timeout` | Khoảng thời gian tối đa giữa các lần đọc liên tiếp response từ upstream |
| `send_timeout` | Khoảng thời gian tối đa giữa các lần ghi liên tiếp response tới client |
| `client_header_timeout` | Thời gian chờ client gửi request header |
| `client_body_timeout` | Khoảng thời gian tối đa giữa các lần đọc liên tiếp request body từ client |

Các timeout đọc/ghi trên chủ yếu là timeout giữa các thao tác I/O liên tiếp, không phải tổng deadline cho toàn bộ request hoặc toàn bộ response. Ví dụ backend gửi một chunk nhỏ đều đặn, request có thể kéo dài lâu hơn `proxy_read_timeout 60s` mà không timeout nếu không có khoảng im lặng vượt ngưỡng.

Vì vậy, không diễn giải `proxy_read_timeout 60s` thành “request chỉ được phép chạy tối đa 60 giây”. Nếu cần tổng deadline nghiệp vụ, thiết kế deadline ở client/gateway/application và truyền budget phù hợp.

### 6.3. Timeout ở nhiều tầng phải được thiết kế cùng nhau

Trong kiến trúc client → LB → Nginx → app, mỗi tầng có timeout riêng. Một nguyên tắc thực tế là để tầng phía sau có cơ hội kết thúc hoặc trả lỗi có kiểm soát trước khi tầng phía trước tự đóng kết nối.

Ví dụ thứ tự budget cho một API đồng bộ có thể là:
- Application deadline ngắn nhất để chủ động dừng dependency chậm.
- Nginx upstream timeout đủ dài để nhận response/lỗi từ app.
- LB timeout dài hơn budget Nginx một khoảng đệm.
- Client deadline dài hơn LB timeout để client có thể nhận response từ gateway.

Đây chỉ là thứ tự tham khảo; cần xét streaming, long polling, upload, retry và SLO. Với timeout dạng idle giữa các lần đọc/ghi, cần kiểm tra semantics của từng sản phẩm thay vì so sánh các con số như thể chúng đều là tổng deadline.

### 6.4. Khi nào không nên tăng timeout?

Không tăng timeout chỉ để giảm số 499 khi:
- Backend đang bị nghẽn và tăng thời gian chờ làm giữ thêm connection.
- Client có deadline cố định ngắn hơn.
- LB/CDN vẫn đóng kết nối sớm.
- Request có thể chuyển thành tác vụ nền.
- Người dùng không cần chờ kết quả đồng bộ lâu.
- Timeout hiện tại đã vượt SLO và chỉ che giấu dependency chậm.

Ưu tiên xác định request cần hoàn thành trong bao lâu, tầng nào có quyền hủy, và backend có thể dừng công việc khi caller rời đi hay không.

## 7. Client abort và proxy_ignore_client_abort

### 7.1. Mặc định Nginx xử lý thế nào?

Directive `proxy_ignore_client_abort` điều khiển việc Nginx có đóng kết nối tới proxied server khi client đóng kết nối mà chưa chờ response hay không.

~~~nginx
location / {
    proxy_ignore_client_abort off;
    proxy_pass http://app_backend;
}
~~~

Mặc định là `off`. Khi Nginx phát hiện client đã đóng kết nối, Nginx đóng kết nối tới upstream thay vì tiếp tục chờ response. Đây thường là hành vi phù hợp cho request đồng bộ mà kết quả không còn cần thiết.

Đặt `on` khiến Nginx không đóng kết nối upstream chỉ vì client đã đóng kết nối. Backend có thể tiếp tục xử lý và Nginx không còn gửi response cho client đã rời đi:

~~~nginx
location /reports/export {
    proxy_ignore_client_abort on;
    proxy_pass http://report_backend;
}
~~~

Chỉ dùng cách này khi có lý do nghiệp vụ rõ và đã đánh giá tài nguyên. Nếu client đã rời đi nhưng backend tiếp tục chạy truy vấn nặng, tạo file lớn hoặc gọi nhiều dependency, hệ thống có thể tiêu tốn tài nguyên cho kết quả không còn ai nhận.

### 7.2. Đóng kết nối upstream không đảm bảo ứng dụng dừng công việc ngay

Ngay cả khi `proxy_ignore_client_abort off`, việc Nginx đóng kết nối upstream không bảo đảm mọi công việc ứng dụng dừng tức thì:
- Backend có thể đã nhận toàn bộ request và đưa công việc vào queue.
- Transaction database có thể đã commit.
- Worker có thể tiếp tục chạy dù socket HTTP đã đóng.
- Một số framework chỉ phát hiện disconnect khi đọc/ghi socket hoặc kiểm tra cancellation token.
- Dependency bên ngoài có thể không hỗ trợ hủy thao tác đang chạy.

Ứng dụng cần xử lý cancellation có chủ đích nếu muốn dừng công việc khi caller rời đi. Kiểm tra hành vi thực tế của framework, driver database và queue; không giả định TCP close tự rollback mọi side effect.

### 7.3. Upload buffering ảnh hưởng tới thời điểm upstream nhận body

Với `proxy_request_buffering on` (mặc định), Nginx đọc và buffer request body trước khi gửi toàn bộ body tới upstream. Nếu client ngắt khi đang upload, upstream có thể chưa nhận request body.

Với `proxy_request_buffering off`, Nginx chuyển request body tới upstream ngay khi nhận được. Nếu client ngắt giữa chừng, upstream có thể đã nhận một phần body và cần xử lý request không hoàn chỉnh.

Ví dụ:

~~~nginx
location /upload/ {
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
~~~

Nếu tắt buffering để stream upload lớn, phải thiết kế backend xử lý upload dở dang, dọn file tạm và xác nhận tính toàn vẹn trước khi publish file. Không coi 499 trong upload là bằng chứng file không được ghi một phần.

### 7.4. Chọn hành vi theo loại request

| Loại request | Hướng xử lý |
|---|---|
| Search/autocomplete | Thường cho phép cancellation; backend nên dừng công việc không cần thiết nếu có thể |
| API đọc dữ liệu | Mặc định để Nginx đóng upstream khi client abort; tối ưu query và response size |
| Upload file | Xác định rõ buffering/streaming, cleanup file dở và resume policy |
| Export/report dài | Cân nhắc job nền, trả job ID và tải kết quả sau |
| Thanh toán/đặt hàng | Dùng idempotency key và trạng thái transaction; không phụ thuộc socket để xác định thao tác đã xảy ra hay chưa |
| WebSocket/stream | Disconnect có thể là vòng đời bình thường; ghi nhận duration và close reason ở ứng dụng |

Không bật `proxy_ignore_client_abort on` trên toàn bộ server để “sửa 499”. Phạm vi nên hẹp theo endpoint và dựa trên yêu cầu giữ công việc sau khi client rời đi.

## 8. Retry, idempotency và side effect

### 8.1. Client nhận 499 không biết backend đã làm tới đâu

Một client có thể đóng kết nối trong khi backend:
- Chưa nhận request.
- Đang xử lý.
- Đã commit dữ liệu.
- Đã gửi email/webhook.
- Đã tạo đơn hàng nhưng response chưa tới client.

Do đó, việc client không nhận được response không có nghĩa thao tác thất bại. Nếu client tự gửi lại POST, có thể tạo side effect hai lần.

### 8.2. Thiết kế idempotency cho thao tác ghi

Với thao tác như thanh toán, tạo đơn hàng hoặc tạo tài nguyên:
- Client gửi một idempotency key duy nhất cho một ý định nghiệp vụ.
- Backend lưu key cùng trạng thái/kết quả thao tác.
- Request lặp lại với cùng key trả lại kết quả đã lưu hoặc trạng thái đang xử lý.
- Key được ràng buộc với danh tính, loại thao tác và payload theo hợp đồng.
- Có retention policy và xử lý xung đột key.

Nginx không tự cung cấp idempotency semantics cho ứng dụng. Đây là trách nhiệm của API/backend và storage transaction.

### 8.3. proxy_next_upstream không khôi phục client đã ngắt

`proxy_next_upstream` điều khiển điều kiện Nginx thử upstream server khác khi gặp lỗi giao tiếp, timeout hoặc status được cấu hình. Nó không thể khôi phục kết nối client đã đóng và không làm client nhận được response sau khi hủy request.

Không dùng retry như cách che giấu 499. Nếu client đã rời đi, thử backend khác có thể chỉ tạo thêm tải.

### 8.4. Cẩn trọng với retry non-idempotent

Nginx hạn chế retry một số request method không idempotent sau khi request đã được gửi tới upstream. Tham số `non_idempotent` có thể cho phép retry các request như POST/LOCK/PATCH trong một số điều kiện.

Không bật `non_idempotent` chỉ để tăng tỷ lệ thành công. Backend đầu tiên có thể đã thực hiện thao tác trước khi kết nối lỗi; retry sang backend thứ hai có nguy cơ thực hiện side effect lặp. Chỉ retry khi API có idempotency contract và backend xử lý duplicate an toàn.

### 8.5. Chuyển công việc dài thành job bất đồng bộ

Nếu người dùng không cần giữ HTTP connection trong suốt quá trình:
1. Client gửi yêu cầu tạo job.
2. API xác thực và lưu job bền vững.
3. API trả `202 Accepted` cùng job ID.
4. Worker xử lý job độc lập với kết nối HTTP ban đầu.
5. Client polling hoặc nhận notification khi job hoàn tất.
6. Client tải kết quả qua endpoint riêng.

Cách này phù hợp với export lớn, report, import và tác vụ nhiều bước. Nó giảm phụ thuộc giữa thời gian xử lý nghiệp vụ và thời gian sống của kết nối HTTP.

## 9. Điều tra 499 theo từng tầng

### 9.1. Client/browser/mobile

Kiểm tra:
- Request bị user cancel hay tự timeout?
- Browser có route transition, autocomplete hoặc component cleanup hủy request không?
- Client deadline và cancellation token là bao nhiêu?
- Mobile app có đổi mạng, background hoặc sleep không?
- Có retry tự động ngay sau cancellation không?
- Client có nhận đủ response body trước khi đóng không?

Dùng browser Network panel hoặc HTTP client trace để lấy thời điểm start, cancel, duration và lý do hủy. Không yêu cầu người dùng gửi token, cookie hoặc nội dung cá nhân trong trace.

### 9.2. CDN/load balancer/API gateway

Kiểm tra:
- Timeout/deadline ở hop tới Nginx.
- LB có log upstream reset/client abort không?
- CDN có đóng kết nối khi client cuối đã hủy không?
- Gateway có retry request và hủy attempt trước không?
- Request ID ở từng hop có liên kết được không?
- 499 có tập trung ở một POP, region hoặc LB pool không?

Nếu browser chưa hủy nhưng Nginx ghi 499, LB/CDN là một nghi phạm quan trọng vì nó là client trực tiếp của Nginx trong topology này.

### 9.3. Nginx

Kiểm tra:
- Status, request_time và upstream timing.
- Error log quanh cùng timestamp.
- Virtual host/location và proxy timeout áp dụng.
- `proxy_ignore_client_abort`.
- `proxy_request_buffering` với upload.
- Response buffering, response size và slow client.
- Reload/restart hoặc node event trong cùng khoảng thời gian.

Dùng `nginx -T` để xác định effective config khi cần, nhưng bảo vệ output vì nó có thể chứa hostname, path và cấu hình nội bộ.

### 9.4. Backend và dependency

Tìm request ID trong application log:
- Request có tới backend không?
- Handler bắt đầu và kết thúc lúc nào?
- Backend có nhận cancellation/disconnect không?
- Transaction đã commit hay rollback?
- Database query, connection pool hoặc queue có chậm không?
- Dependency nào chiếm phần lớn thời gian?
- Worker có tiếp tục xử lý sau khi client rời đi không?

Nếu application log ghi thao tác đã commit nhưng client báo timeout, phải xử lý như kết quả chưa xác định ở phía client. Truy vấn trạng thái theo idempotency key hoặc resource ID trước khi gửi lại thao tác.

### 9.5. Phân tích theo endpoint và phân vị

Theo dõi:
- Số lượng và tỷ lệ 499 theo endpoint/route.
- 499 theo client type, user agent, region và LB pool.
- Histogram/p50/p95/p99 của request_time và upstream_response_time.
- Response size và request size.
- Tỷ lệ 499 trên request có upstream so với request chưa tới upstream.
- Tỷ lệ 499 theo thời điểm deploy hoặc thay đổi timeout.

Một số lượng 499 tăng cùng p95 backend latency là tín hiệu khác với 499 tăng ở autocomplete có request_time dưới 100 ms. Dùng tỷ lệ và xu hướng theo endpoint, không chỉ nhìn tổng số toàn cụm.

## 10. Runbook xử lý khi tỷ lệ 499 tăng

### Bước 1 — Xác nhận phạm vi và thời điểm

- Xác định thời điểm bắt đầu tăng 499.
- So sánh với deploy, thay đổi timeout, thay đổi LB/CDN, traffic spike hoặc sự cố mạng.
- Kiểm tra 499 theo node Nginx, virtual host, location và upstream.
- Tính tỷ lệ 499 trên tổng request thay vì chỉ nhìn số đếm tuyệt đối.

Nếu chỉ một node tăng 499, kiểm tra node/network path đó. Nếu toàn bộ node cùng tăng, kiểm tra client, gateway, backend chung và thay đổi toàn hệ thống.

### Bước 2 — Phân nhóm theo thời lượng và endpoint

Chia request 499 thành:
- Rất ngắn: client hủy sớm, request bị hủy ở frontend hoặc policy.
- Gần một ngưỡng cố định: nghi ngờ deadline/idle timeout của client hoặc LB.
- Dài và tăng cùng upstream latency: backend/dependency chậm.
- Có response bytes đáng kể: client ngừng tải response hoặc stream.
- Request body lớn: upload bị ngắt hoặc client timeout khi gửi body.

Đây là nhóm điều tra ban đầu; xác nhận bằng request ID và log từng tầng.

### Bước 3 — Đối chiếu timeout từng hop

Ghi lại timeout/deadline ở:
1. Client/SDK/browser.
2. CDN/WAF/API gateway.
3. Load balancer.
4. Nginx proxy connect/send/read.
5. Application server.
6. Database và dependency.

Đảm bảo các timeout được đặt theo SLO và loại request. Với API đồng bộ không streaming, cân nhắc để app trả lỗi có kiểm soát trước Nginx, Nginx trước LB và LB trước client. Kiểm tra semantics idle timeout riêng.

### Bước 4 — Tìm request trong application log

Dùng request ID hoặc trace ID:
- Nếu không có backend log, kiểm tra client hủy trước proxy, Nginx routing hoặc upstream connect.
- Nếu backend log có start nhưng không có completion, điều tra handler/dependency và cancellation.
- Nếu backend completion thành công sau thời điểm 499, client có thể đã hủy trong lúc backend vẫn chạy.
- Nếu transaction đã commit, không retry thao tác ghi một cách mù quáng.

### Bước 5 — Kiểm tra error log và effective config

Đọc error log quanh timestamp và kiểm tra config đang chạy bằng `nginx -T` nếu cần. Xác minh:
- `proxy_ignore_client_abort`.
- `proxy_request_buffering`.
- `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`.
- `send_timeout`, `client_body_timeout`.
- Upstream, location, buffering và response streaming.
- Timeout của service unit và LB.

Chỉ thay đổi một nhóm tham số có giả thuyết rõ, sau đó kiểm thử staging/canary.

### Bước 6 — Khắc phục nguyên nhân gốc

Tùy kết quả:
- Tối ưu query, index, connection pool hoặc dependency.
- Giảm response size bằng pagination/compression/range nếu phù hợp.
- Chuyển export/report dài sang job bất đồng bộ.
- Sửa client cancellation/deadline không phù hợp.
- Điều chỉnh LB/client timeout có chủ đích.
- Thêm cancellation propagation ở backend nếu an toàn.
- Dùng idempotency cho thao tác ghi có thể bị retry.
- Chỉnh upload buffering và cleanup file dở nếu lỗi nằm ở upload.

Không chỉ tăng timeout hoặc bật `proxy_ignore_client_abort on` để làm dashboard bớt 499.

### Bước 7 — Xác minh sau thay đổi

Theo dõi cùng các chỉ số trước thay đổi:
- Tỷ lệ 499 theo endpoint và client type.
- p50/p95/p99 request_time và upstream response time.
- 502/503/504.
- Backend CPU, memory, queue, database latency.
- Số công việc backend tiếp tục sau client abort.
- Duplicate operation/idempotency conflict.
- Trải nghiệm người dùng và tỷ lệ retry.

Một thay đổi tốt làm giảm 499 có nguyên nhân vận hành mà không tăng 504, tải backend hoặc side effect lặp.

## 11. Bài lab: tái hiện 499 và phân biệt với 504

### 11.1. Mục tiêu và điều kiện

Dùng một Nginx staging reverse proxy tới backend test có endpoint chờ một khoảng thời gian rồi mới trả response. Lab cần chứng minh:
- Client timeout trước backend có thể làm Nginx ghi 499.
- Client chờ lâu hơn backend có thể nhận response thành công.
- Nginx upstream read timeout xảy ra trước client timeout có thể tạo 504.
- Backend có thể tiếp tục hoặc dừng công việc tùy cách xử lý disconnect.

Không thực hiện bằng cách dừng backend production hoặc gửi tải lớn tới dịch vụ thật.

### 11.2. Cấu hình Nginx test

Giả sử backend test lắng nghe tại 127.0.0.1:9000 và có route GET /slow?seconds=8 chờ 8 giây rồi trả HTTP 200:

~~~nginx
http {
    upstream slow_backend {
        server 127.0.0.1:9000;
    }

    log_format abort_lab
        'time=$time_iso8601 status=$status '
        'request="$request" request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time" '
        'body_bytes_sent=$body_bytes_sent';

    server {
        listen 8080;
        server_name localhost;

        access_log /var/log/nginx/abort-lab.log abort_lab;

        location /slow {
            proxy_connect_timeout 2s;
            proxy_read_timeout 20s;
            proxy_ignore_client_abort off;
            proxy_pass http://slow_backend;
        }
    }
}
~~~

Backend phải chờ rồi mới gửi response header/body; nếu backend stream dữ liệu định kỳ thì semantics của read timeout khác. Dùng route test có thời gian chờ xác định và không tạo side effect.

### 11.3. Tình huống A — Client timeout trước backend

Gọi endpoint với client deadline 2 giây trong khi backend cần 8 giây:

~~~bash
curl --max-time 2 -sS -o /dev/null \
  -w 'http=%{http_code} total=%{time_total}\n' \
  'http://127.0.0.1:8080/slow?seconds=8'
~~~

curl có thể kết thúc với mã lỗi 28 do hết thời gian chờ; HTTP code hiển thị có thể là 000 vì client không nhận response hoàn chỉnh. Trong Nginx access log, có thể thấy status 499 với request_time gần 2 giây.

Đối chiếu backend log:
- Backend có nhận request không?
- Handler có tiếp tục chạy sau khi client timeout không?
- Backend có phát hiện disconnect/cancellation không?
- Có công việc hoặc side effect nào hoàn tất sau đó không?

Với `proxy_ignore_client_abort off`, Nginx đóng kết nối upstream khi phát hiện client abort. Việc backend dừng ngay hay không phụ thuộc framework và thời điểm nó nhận biết disconnect.

### 11.4. Tình huống B — Client chờ đủ lâu

Gọi lại cùng endpoint với deadline dài hơn thời gian backend:

~~~bash
curl --max-time 15 -sS -o /dev/null \
  -w 'http=%{http_code} total=%{time_total}\n' \
  'http://127.0.0.1:8080/slow?seconds=8'
~~~

Kết quả dự kiến là HTTP 200 sau khoảng thời gian backend xử lý. Access log ghi status 200. So sánh request_time và upstream_response_time với tình huống A.

### 11.5. Tình huống C — Nginx upstream timeout trước client

Trong staging, đổi `proxy_read_timeout` thành 3 giây, giữ client deadline 15 giây, trong khi backend vẫn chờ 8 giây:

~~~nginx
location /slow {
    proxy_connect_timeout 2s;
    proxy_read_timeout 3s;
    proxy_ignore_client_abort off;
    proxy_pass http://slow_backend;
}
~~~

Kiểm tra cú pháp rồi reload Nginx. Gọi lại:

~~~bash
curl --max-time 15 -sS -D - \
  'http://127.0.0.1:8080/slow?seconds=8'
~~~

Với backend không gửi dữ liệu trong khoảng chờ, Nginx có thể trả HTTP 504 khi `proxy_read_timeout` hết trước khi client hủy. Đây là khác biệt với tình huống A, nơi client deadline ngắn hơn và Nginx ghi 499.

### 11.6. Bảng kết quả lab

| Tình huống | Client deadline | Backend delay | Nginx read timeout | Kết quả điển hình |
|---|---:|---:|---:|---|
| A | 2s | 8s | 20s | Client curl timeout; Nginx có thể log 499 |
| B | 15s | 8s | 20s | Client nhận 200 |
| C | 15s | 8s | 3s | Nginx trả 504 nếu client vẫn kết nối |

Thời gian thực tế có thể lệch do scheduler, buffering và network. Xác nhận bằng access log, error log và backend trace; không chỉ dựa vào bảng dự kiến.

### 11.7. Thử nghiệm cancellation policy có kiểm soát

Nếu muốn đánh giá `proxy_ignore_client_abort on`, chỉ bật cho route lab và lặp lại tình huống A. Quan sát backend có tiếp tục xử lý sau khi client abort hay không, thời gian CPU/DB bị tiêu thụ và cách ứng dụng ghi completion.

Sau thử nghiệm, khôi phục `off`. Không bật `on` trên endpoint chung chỉ vì muốn backend hoàn tất mọi request đã bắt đầu.

## 12. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — 499 tăng ở autocomplete

499 tăng mạnh ở endpoint tìm kiếm, request_time thường dưới 100 ms, backend latency bình thường.

**Gợi ý:** Có thể frontend hủy request cũ khi người dùng gõ tiếp hoặc đổi route. Kiểm tra client cancellation và đánh giá đây có phải hành vi mong đợi không.

### Bài 2 — 499 luôn xuất hiện gần 30 giây

Nhiều endpoint khác nhau có 499 với request_time quanh 30 giây.

**Gợi ý:** Tìm deadline/idle timeout cố định ở CDN, LB hoặc gateway. Đối chiếu log các hop; đừng vội tăng `proxy_read_timeout`.

### Bài 3 — Upstream status 200 nhưng Nginx status 499

**Gợi ý:** Backend đã trả response status 200 nhưng client có thể đóng trước khi nhận hết body. Kiểm tra response size, bytes sent, client download và stream behavior.

### Bài 4 — Upstream status trống

Nginx ghi 499 nhưng không có upstream status.

**Gợi ý:** Client có thể đóng trước khi upstream trả response header hoặc request chưa tới upstream. Kiểm tra upstream address, error log, routing và backend access log.

### Bài 5 — Backend vẫn chạy sau khi client hủy

Client timeout sau 2 giây nhưng job backend hoàn tất sau 40 giây.

**Gợi ý:** Nginx có thể đã đóng upstream connection nhưng ứng dụng vẫn tiếp tục công việc. Kiểm tra cancellation propagation; với tác vụ dài, cân nhắc job nền và API trả job ID.

### Bài 6 — Nên bật proxy_ignore_client_abort on?

Một endpoint đọc dữ liệu bị 499 khi người dùng đóng tab.

**Gợi ý:** Thường không cần bật on. Client đã rời đi nên tiếp tục xử lý có thể lãng phí tài nguyên. Chỉ bật cho route có yêu cầu rõ về việc hoàn tất công việc sau disconnect.

### Bài 7 — Upload bị 499

Upload file lớn thường bị 499 sau vài giây.

**Gợi ý:** Kiểm tra client upload deadline, network, request body size, `client_body_timeout` và `proxy_request_buffering`. Xác định backend có nhận một phần body hay không và cleanup file dở.

### Bài 8 — 499 giảm sau khi tăng timeout nhưng backend quá tải

**Gợi ý:** Tăng timeout có thể giữ nhiều connection và request hơn, làm backend nghẽn nặng hơn. Khôi phục budget phù hợp, tối ưu dependency hoặc chuyển tác vụ dài sang async.

### Bài 9 — Client retry POST sau 499 và tạo hai đơn hàng

**Gợi ý:** Response bị mất không chứng minh transaction thất bại. Triển khai idempotency key ở API/backend và tra cứu trạng thái trước khi retry.

### Bài 10 — Browser không hủy nhưng Nginx vẫn ghi 499

**Gợi ý:** Kiểm tra LB/CDN/API gateway vì đó có thể là client trực tiếp của Nginx. So sánh timeout và request ID giữa các hop.

### Bài 11 — 499 tăng cùng p99 upstream response time

**Gợi ý:** Điều tra backend queue, database lock, connection pool, CPU và dependency latency. Xác định endpoint nào vượt deadline client/LB.

### Bài 12 — 499 trên WebSocket

Một WebSocket session kết thúc bằng log disconnect/cancellation.

**Gợi ý:** Xác định đây là close bình thường, mạng rớt hay timeout proxy. Dùng log session duration và close reason ở ứng dụng; không áp cùng tiêu chí với API request ngắn.

## 13. Checklist vận hành khi có 499

- **Tỷ lệ:** 499 tăng theo số lượng hay theo tỷ lệ? Endpoint nào bị ảnh hưởng?
- **Thời điểm:** Có trùng deploy, traffic spike, thay đổi LB/CDN hoặc network event?
- **Client:** Browser/app có chủ động cancel hoặc timeout không?
- **Proxy chain:** Client trực tiếp của Nginx là browser hay LB/CDN?
- **Timing:** `request_time` và upstream timing có trùng một deadline cố định?
- **Upstream:** `upstream_status` là 200, trống hay status khác?
- **Response:** `body_bytes_sent` và response size cho thấy client đã nhận bao nhiêu?
- **Upload:** `request_length`, buffering và client body timeout có liên quan?
- **Error log:** Có thông báo client prematurely closed connection không?
- **Correlation:** Request ID có nối được Nginx với LB và application log?
- **Timeout:** Đã so sánh deadline ở client, LB, Nginx và backend?
- **Cancellation:** Backend có nhận biết disconnect và dừng công việc an toàn?
- **Retry:** Thao tác ghi có idempotency key và duplicate protection?
- **Policy:** `proxy_ignore_client_abort` có được đặt đúng phạm vi?
- **Privacy:** Log có tránh token, cookie, authorization và dữ liệu cá nhân?
- **Validation:** Đã tái hiện trong staging và đo lại sau thay đổi?

## 14. Tổng kết

1. **499 là mã log riêng của Nginx cho client đóng kết nối sớm.** Đây không phải response HTTP mà client thường nhận được.
2. **Client của Nginx có thể là LB/CDN.** Không mặc định người dùng cuối trực tiếp hủy request.
3. **499 không đồng nghĩa backend lỗi.** Backend có thể đã trả 200 hoặc đã commit side effect trước khi client đóng.
4. **Phân biệt 499 với 504.** 499 xảy ra khi client đóng trước; 504 thường do Nginx hết upstream timeout khi client vẫn chờ.
5. **Đọc timing cùng upstream status.** `$request_time`, `$upstream_response_time`, `$upstream_status` và error log giúp xác định tầng gây chậm.
6. **Timeout proxy chủ yếu là timeout I/O giữa các lần đọc/ghi.** Không nhầm `proxy_read_timeout` với tổng deadline của request.
7. **Mặc định proxy_ignore_client_abort là off.** Chỉ bật on cho route có yêu cầu giữ upstream work sau client disconnect.
8. **Client abort không bảo đảm backend rollback.** Ứng dụng cần cancellation và idempotency phù hợp.
9. **Không retry thao tác ghi mù quáng.** Dùng idempotency key và kiểm tra trạng thái transaction.
10. **Không đặt mục tiêu 499 bằng 0.** Giảm 499 có nguyên nhân vận hành và giữ cancellation hợp lệ là mục tiêu thực tế.

499 là tín hiệu về vòng đời kết nối giữa Nginx và client trực tiếp của nó. Khi ghép request timing, upstream status, error log và trace từ các tầng, đội vận hành có thể phân biệt người dùng chủ động hủy với timeout do hệ thống, đồng thời tránh lặp side effect hoặc lãng phí tài nguyên sau khi kết nối đã đóng.

**Tài liệu tham khảo chính thức:**

- [Nginx — HTTP request processing](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Proxy module: proxy_ignore_client_abort](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_client_abort)
- [Nginx — Proxy module: proxy timeouts and request buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — Log module and log variables](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — Core module: request and connection variables](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Nginx — Upstream module and retry behavior](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [curl manual — max-time and write-out](https://curl.se/docs/manpage.html)
