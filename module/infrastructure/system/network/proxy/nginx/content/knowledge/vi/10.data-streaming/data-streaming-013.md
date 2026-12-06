# Điều gì xảy ra khi client hủy yêu cầu trong lúc upstream đang xử lý

Một người dùng bấm **Hủy**, đóng tab, chuyển trang hoặc mất mạng khi API đang xử lý. Tại thời điểm đó, Nginx có thể đang chờ backend trả header, đã bắt đầu truyền response, đang nhận body upload, hoặc đang chuyển một luồng dữ liệu kéo dài như Server-Sent Events (SSE). Client đã ngừng chờ **không đồng nghĩa** công việc ở backend đã dừng hoặc dữ liệu nghiệp vụ được hoàn tác.

Trong phần **Truyền dữ liệu** của module **NETWORK_PROXY_NGINX**, bài này giải thích vòng đời request qua Nginx khi client ngắt kết nối, tác động lên upstream, mã `499` trong log, cấu hình `proxy_ignore_client_abort`, request/response buffering và các giới hạn của cơ chế hủy trong hệ thống phân tán. Ví dụ áp dụng với Nginx làm web server/reverse proxy trước backend, bao gồm môi trường TLS/HTTPS, upstream cân bằng tải, cache, WebSocket và gRPC.

Sau bài học, bạn có thể:

- Phân biệt **client không còn chờ**, **Nginx kết thúc xử lý** và **backend thực sự ngừng tác vụ**.
- Giải thích khi nào Nginx thường đóng kết nối upstream, và vì sao điều đó **không bảo đảm** logic backend bị hủy.
- Hiểu `499` là mã ghi log đặc thù Nginx, không phải HTTP response client đã nhận.
- Dự đoán tác động của `proxy_ignore_client_abort on|off`, `proxy_request_buffering` và `proxy_buffering`.
- Thiết kế endpoint lâu hoặc gây tác dụng phụ theo hướng an toàn khi client hủy hay gửi lại request.
- Phân tích request bị hủy qua access log, error log và log ứng dụng thay vì chỉ nhìn HTTP status.

## 1. “Client hủy request” là sự kiện ở ranh giới nào?

### 1.1. Ba thành phần, ba trạng thái độc lập

Một reverse proxy có hai kết nối hoặc luồng giao tiếp chính:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: POST /api/jobs
    N->>B: Forward request
    B->>B: Xử lý, truy cập DB
    C-xN: Người dùng hủy / đóng kết nối
    Note over N,B: Nginx quyết định giữ hay đóng upstream
    N--xB: Có thể đóng kết nối upstream (mặc định)
    Note over B: Logic đang chạy có thể vẫn tiếp tục
    B->>B: Có thể commit, dừng, hoặc rollback tùy ứng dụng
~~~

Phải tách biệt:

| Trạng thái | Câu hỏi tương ứng | Ai quyết định? |
|---|---|---|
| Client không còn nhận response | Trình duyệt/SDK đã ngừng đợi dữ liệu? | Client, kết nối mạng và proxy phía trước |
| Nginx dừng chuyển request/response | Reverse proxy có tiếp tục liên hệ upstream? | Nginx theo giai đoạn xử lý và cấu hình |
| Backend dừng tác vụ | Worker/DB có thực sự hủy phép tính hoặc giao dịch? | Ứng dụng, runtime, driver, DB, hệ thống job |

Ví dụ backend đã thực hiện lệnh trừ tiền và commit transaction, nhưng client mất kết nối **ngay trước khi** nhận phản hồi `200`. Client không thấy thành công, còn thay đổi nghiệp vụ vẫn tồn tại. Một request gửi lại có thể gây trừ tiền hai lần nếu API không được thiết kế idempotent.

**Quy tắc nền tảng:** ngắt kết nối là **tín hiệu vận chuyển**, không phải một giao dịch rollback phân tán.

### 1.2. Client hủy bằng cách nào?

Các tình huống thường gặp:

- Người dùng đóng tab, điều hướng trang hoặc bấm nút hủy; JavaScript gọi `AbortController.abort()`.
- Ứng dụng di động chuyển sang nền, tiến trình bị hệ điều hành dừng hoặc kết nối mạng mất.
- Công cụ dòng lệnh `curl` kết thúc vì `--max-time` hoặc người dùng nhấn Ctrl+C.
- Load balancer/CDN đóng kết nối origin vì timeout hoặc reset.
- Trên HTTP/2, một stream được reset trong khi kết nối TCP/TLS có thể còn phục vụ các stream khác.
- Với HTTP/3, việc hủy một stream QUIC không nhất thiết đóng cả kết nối QUIC.

Từ góc nhìn Nginx, **peer phía client** có thể chính là CDN/load balancer, không phải trình duyệt cuối cùng. Khi log thấy client đóng kết nối, cần kiểm tra cả timeout của tầng đứng trước Nginx.

### 1.3. Phía client “ngừng quan tâm” không có nghĩa máy chủ biết ngay

Một lệnh hủy trong SDK có thể đóng socket, reset stream hoặc ngừng đọc. Nếu kết nối mạng bị đứt mà không có tín hiệu đóng rõ ràng, Nginx có thể chỉ biết khi một thao tác đọc/ghi, keepalive hay timeout phát hiện sự cố. Mọi phép đo “người dùng đã hủy lúc 2 giây” và “Nginx ghi log lúc 8 giây” có thể khác nhau vì việc phát hiện không tức thời.

Phía backend cũng vậy: nếu ứng dụng đang chạy một phép tính CPU dài và không kiểm tra ngắt kết nối hoặc cancellation token, nó có thể hoàn tất dù kết nối upstream đã đóng từ trước.

## 2. Kết quả thay đổi tùy thời điểm client rời đi

### 2.1. Hủy trước khi Nginx chuyển request đến backend

Nginx có thể đang đọc toàn bộ request body khi `proxy_request_buffering on`. Nếu client đóng kết nối trước khi upload xong, Nginx có thể chưa bắt đầu gửi request tới upstream. Khi đó:

- Backend **có thể chưa nhận request** và chưa xử lý gì.
- Nginx có thể ghi nhận request không hoàn tất, thường thấy dấu hiệu client disconnect.
- Nếu đã có xử lý khác trước proxy (auth subrequest, module bên ngoài, ghi log), không thể kết luận toàn hệ thống chưa làm gì chỉ từ việc backend chính chưa nhận request.

Đây là một lý do cần xác định **request đã được chuyển đến upstream chưa** bằng log, không chỉ bằng hành động hủy ở client.

### 2.2. Hủy khi backend đang xử lý, chưa trả response header

Nginx có thể đã chuyển request và đang đợi upstream. Với hành vi mặc định của HTTP proxy:

1. Nginx phát hiện phía client đóng kết nối.
2. Nginx **thường chấm dứt** xử lý request và đóng kết nối đến upstream, nếu không được cấu hình bỏ qua client abort.
3. Backend có thể thấy socket đóng hoặc gặp lỗi khi ghi response, nhưng **không chắc đã hủy** công việc đang chạy.
4. Client không còn kết nối để nhận HTTP status; Nginx có thể ghi `499`.

Trong trường hợp có `proxy_ignore_client_abort on`, Nginx có thể tiếp tục đọc response từ upstream sau khi client rời đi. Cách này giữ lại công việc ở upstream lâu hơn, nhưng client vẫn **không nhận được response đã bỏ lỡ**.

### 2.3. Hủy sau khi Nginx đã gửi response header hoặc một phần body

Trường hợp này đặc biệt quan trọng với file lớn, SSE và response streaming:

- Client có thể đã nhận `200 OK` và một phần body trước khi đóng kết nối.
- Nginx **không thể rút lại** status đã gửi rồi biến thành một HTTP `499` gửi đến client.
- Access log **không nhất thiết ghi 499**; status cuối có thể phản ánh status đã được gửi, trong khi số byte đã gửi hoặc error log cho thấy body bị cắt.
- Backend có thể đã hoàn tất response từ trước nếu Nginx buffering, hoặc vẫn đang gửi dữ liệu nếu streaming.

Vì vậy, **không dùng chỉ số 499 làm số lượng tuyệt đối của mọi request bị hủy**. Cần so sánh thời điểm, status, bytes và log ứng dụng.

### 2.4. Bảng thời điểm và hậu quả dự kiến

| Thời điểm hủy | Backend có thể đã nhận request? | Điều có thể xảy ra tại Nginx | Rủi ro nghiệp vụ |
|---|---|---|---|
| Trước khi gửi request body xong | Chưa, nếu body được buffer đầy đủ; có thể đã, nếu streaming request | Ngừng đọc client, không tiếp tục proxy hoặc đóng upstream | Upload dở dang hoặc xử lý một phần |
| Đang đợi backend trả header | Có | Đóng upstream theo mặc định hoặc tiếp tục nếu được cấu hình | Backend đã commit dù client không biết |
| Backend đang gửi body | Có | Ngắt đường truyền hoặc tiếp tục đọc upstream tùy cấu hình | Client có dữ liệu không đầy đủ |
| Response đã gửi xong | Có hoặc cache hit | Request Nginx có thể đã hoàn tất | Client/ứng dụng vẫn có thể không xử lý kết quả |
| WebSocket đã nâng cấp | Có kết nối tunnel | Đóng tunnel/stream theo giao thức | Các message đã nhận trước đó vẫn có thể được xử lý |

Không phải hàng nào cũng cho một status cố định: HTTP/1.1, HTTP/2, buffering, proxy nhiều tầng và thời điểm phát hiện đóng kết nối đều có thể làm kết quả khác nhau.

## 3. Mã 499 trong Nginx: ý nghĩa và giới hạn

### 3.1. 499 là mã log của Nginx, không phải HTTP status chuẩn

Nginx thường ghi `499` khi phía client đóng kết nối **trước khi Nginx hoàn thành việc trả response**. Mã này thường được gọi là **Client Closed Request**. Tuy nhiên:

- `499` là mã **riêng của Nginx**, dùng trong log và xử lý nội bộ.
- Vì client đã đóng kết nối, Nginx **không gửi một response HTTP 499 để client đọc**.
- Một CDN hoặc load balancer đóng kết nối tới Nginx cũng có thể dẫn tới log 499 tại origin.
- Không phải mọi cuộc hủy đều xuất hiện 499; request đã phát status 200/101 hoặc kết thúc ở giai đoạn khác có thể cho dấu hiệu khác.

Ví dụ một dòng log minh họa:

~~~text
"POST /api/jobs HTTP/1.1" status=499
upstream="127.0.0.1:9000" upstream_status="-"
request_time=2.002 upstream_response_time="2.001"
~~~

Diễn giải hợp lý: Nginx đã liên hệ backend, nhưng client rời đi trước khi có response thành công được ghi nhận. **Không thể kết luận backend đã dừng tác vụ**. Giá trị thực của các biến upstream có thể khác tùy lúc kết nối bị đóng.

### 3.2. Phân biệt 499 với 408, 502 và 504

| Mã/dấu hiệu | Tình huống thường gặp | Điểm phân biệt |
|---|---|---|
| `499` trong access log | Peer phía client đóng trước khi Nginx hoàn tất phản hồi | Không có response 499 chuẩn gửi tới client |
| `408 Request Timeout` | Nginx hết thời gian chờ đọc request từ client ở giai đoạn tương ứng | Hết hạn timeout phía client-request, không nhất thiết client chủ động hủy |
| `502 Bad Gateway` | Kết nối upstream lỗi hoặc response upstream không hợp lệ; cũng có thể backend tự trả 502 | Xem error log và `$upstream_status` |
| `504 Gateway Timeout` | Timeout liên quan upstream trước khi có thể hoàn tất response thích hợp; hoặc backend tự trả 504 | Xem `proxy_connect_timeout`, `proxy_read_timeout` và thời điểm lỗi |
| `200` nhưng client nhận body thiếu | Header đã được gửi trước lúc kết nối hỏng/ngắt | Status log không đủ chứng minh body đã chuyển trọn vẹn |
| `101` rồi tunnel bị ngắt | WebSocket đã nâng cấp, sau đó một đầu đóng | Cần log khung WebSocket và hai phía kết nối |

Nếu user báo “request bị timeout”, cần xác định **ai đặt timeout**: trình duyệt, SDK, CDN, LB, Nginx hay backend. Mỗi timeout có thể cắt một chặng khác nhau và để lại kết quả khác nhau.

### 3.3. Error log có thể nói rõ giai đoạn ngắt

Thông báo thường gặp, tùy phiên bản/ngữ cảnh:

~~~text
client prematurely closed connection while reading response header from upstream
~~~

hoặc dấu hiệu tương tự khi Nginx gửi body. Hãy đọc thông báo cùng timestamp, `$request_id`, URI và upstream để biết Nginx đang làm gì lúc kết nối đứt.

Không dựa vào việc thiếu một thông báo error log để khẳng định không có client abort: mức `error_log`, phase xử lý và giao thức có thể làm thông tin được ghi khác nhau.

## 4. Hành vi mặc định và proxy_ignore_client_abort

### 4.1. Directive có ý nghĩa gì?

`proxy_ignore_client_abort` thuộc module HTTP proxy và điều khiển việc Nginx **có đóng kết nối tới upstream khi client đóng kết nối trước khi đợi response hay không**.

Giá trị thông thường mặc định là `off`:

~~~nginx
location /api/ {
    proxy_ignore_client_abort off;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Khi client đóng kết nối, Nginx thường đóng upstream thay vì tiếp tục tải response chỉ để bỏ đi. Đây là một lựa chọn giúp tiết kiệm tài nguyên trong những request không còn người nhận, nhưng **không phải API hủy giao dịch ứng dụng**.

Nếu bật:

~~~nginx
location /api/jobs/ {
    proxy_ignore_client_abort on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx có thể duy trì liên hệ với upstream cho đến khi backend trả xong hoặc có một lỗi/giới hạn khác, dù client không còn đợi. Directive này không tự tạo hàng đợi bền vững, không đảm bảo commit, không tự phát lại response tới client và không chống mất tiến trình.

### 4.2. So sánh off và on

| Khía cạnh | `proxy_ignore_client_abort off;` | `proxy_ignore_client_abort on;` |
|---|---|---|
| Sau khi client ngắt | Nginx thường chấm dứt kết nối upstream | Nginx có thể tiếp tục giao tiếp upstream |
| Tài nguyên upstream | Có cơ hội giải phóng sớm hơn | Có thể tiếp tục tiêu tốn CPU, DB, bộ nhớ, kết nối |
| Backend có chắc hủy? | **Không** | **Không**; thường còn có cơ hội chạy đến hết |
| Client có nhận được response sau hủy? | Không | Không |
| Dùng cho request ngắn/read-only | Thường nên giữ mặc định nếu không có yêu cầu khác | Ít có lý do nếu kết quả không còn người nhận |
| Dùng cho side effect quan trọng | Không thể lấy đóng socket làm rollback | Có thể hữu ích trong một số kiến trúc nhưng **không thay thế idempotency/queue** |
| Dùng cho SSE dài hoặc stream | Giúp ngắt luồng không còn người nghe | Dễ giữ luồng vô ích, cần cân nhắc kỹ |

Với upload chưa được nhận đầy đủ, việc bật `on` không có phép màu tạo lại các byte client chưa gửi. Nếu request không đủ dữ liệu, backend vẫn phải có kiểm tra tính toàn vẹn riêng.

### 4.3. Không nên bật toàn cục chỉ để loại bỏ log 499

Bật `proxy_ignore_client_abort on` ở cấp `http` có thể khiến **mọi** endpoint proxy tiếp tục chạy sau khi client hủy. Một người dùng hoặc bot có thể tạo nhiều request xử lý nặng rồi hủy chúng, để lại số lượng lớn tác vụ tiếp tục tiêu thụ tài nguyên.

Cách an toàn hơn:

1. Xác định endpoint nào cần hoàn tất công việc dù client rời đi.
2. Thiết kế **queue và idempotency** cho tác vụ nghiệp vụ dài/quan trọng.
3. Nếu thực sự cần thay đổi kết nối upstream, bật `proxy_ignore_client_abort on` **chỉ trong location cần thiết**, kèm giới hạn tài nguyên.
4. Ghi log đủ để biết backend hoàn tất hay hủy, thay vì lấy số lượng 499 làm mục tiêu tối ưu độc lập.

## 5. Request buffering: Nginx đã chuyển bao nhiêu dữ liệu lên upstream?

### 5.1. `proxy_request_buffering on` đọc body trước khi proxy

Trong cấu hình HTTP proxy thông thường, `proxy_request_buffering` mặc định là `on`. Nginx thường đọc toàn bộ request body từ client trước khi bắt đầu gửi body đến upstream; khi lớn, body có thể được lưu trong tệp tạm.

~~~nginx
location /upload/ {
    client_max_body_size 50m;
    proxy_request_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nếu client hủy giữa một upload lớn, backend **có thể chưa nhận request upload đó**. Đây là khác biệt lớn so với upload streaming.

Tuy nhiên, buffering không biến upload thành giao dịch nguyên tử ở backend. Khi Nginx đã đọc đủ body và bắt đầu gửi upstream, client vẫn có thể ngắt **sau thời điểm chuyển tiếp**, trong khi backend đang kiểm tra, ghi tệp hoặc commit.

### 5.2. `proxy_request_buffering off` stream body lên backend

~~~nginx
location /upload-stream/ {
    proxy_http_version 1.1;
    proxy_request_buffering off;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx có thể gửi từng phần request body đến upstream ngay khi nhận được. Nếu client rời đi giữa upload:

- Backend **có thể đã nhận một phần** dữ liệu.
- Handler phải phân biệt body hoàn chỉnh với body bị cắt.
- Nếu ghi trực tiếp vào file hay object storage, cần cơ chế tệp tạm, checksum, commit cuối và xóa dữ liệu dang dở.
- Khi đã bắt đầu chuyển body sang một upstream, Nginx có thể không thể thử lại request sang upstream khác theo cách bình thường.

Với request HTTP/1.1 chunked, hành vi buffering còn phụ thuộc phiên bản HTTP upstream và cấu hình; không giả định `off` luôn stream mọi request trong mọi trường hợp. Kiểm thử bằng backend đọc body từng chunk để xác nhận.

### 5.3. Request buffering và response buffering là hai vấn đề khác nhau

| Directive | Dòng dữ liệu chính | Ý nghĩa |
|---|---|---|
| `proxy_request_buffering` | Client → Nginx → upstream | Nginx có đọc/đệm request body trước khi chuyển upstream không? |
| `proxy_buffering` | Upstream → Nginx → client | Nginx có đệm response từ backend trước/trong khi gửi client không? |
| `proxy_ignore_client_abort` | Khi client → Nginx bị ngắt | Nginx có tiếp tục duy trì kết nối tới upstream hay không? |

Ba directive không thể thay thế nhau. Ví dụ `proxy_buffering off` nhằm phục vụ SSE mượt hơn nhưng không có nghĩa backend sẽ tự động hủy việc xử lý khi client rời đi.

## 6. Response buffering: backend hoàn tất không đồng nghĩa client nhận hết

### 6.1. Response buffering bật

~~~nginx
location /download/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx có thể đọc nhanh response upstream vào bộ nhớ và tệp tạm, rồi gửi dần cho client. Backend có thể **đã trả hết body** và giải phóng kết nối, trong khi client vẫn đang tải một file lớn.

Nếu client hủy ở giai đoạn này:

- Nginx không cần backend làm thêm công việc gì nữa vì backend có thể đã hoàn tất.
- Client có thể nhận chưa đủ nội dung, dù backend đã gửi đủ về Nginx.
- Status mà Nginx đã gửi có thể vẫn là 200/206.
- Log của Nginx và log backend có thể phản ánh **hai mốc hoàn thành khác nhau**.

`proxy_buffering on` không có nghĩa Nginx nhất thiết đợi **toàn bộ response** mới gửi byte đầu; nó có thể gửi dữ liệu trong lúc vẫn đọc backend.

### 6.2. Response buffering tắt cho luồng phản hồi

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Với SSE, backend gửi sự kiện theo thời gian; Nginx có xu hướng chuyển dữ liệu sớm hơn thay vì tích lũy trong buffer. Khi client đóng stream, việc backpressure và phát hiện mất kết nối có thể đi tới backend sớm hơn, **nhưng không có bảo đảm tuyệt đối** về thời điểm hoặc cancellation của code ứng dụng.

Nếu backend/framework/CDN vẫn buffer, chỉ tắt `proxy_buffering` tại origin chưa đủ để đạt streaming đúng. Cần kiểm tra từng tầng.

### 6.3. Timeout khi đọc và ghi

| Directive | Điều kiện điển hình | Khác gì client abort? |
|---|---|---|
| `client_body_timeout` | Không nhận thêm dữ liệu request body từ client trong khoảng chờ | Nginx chủ động kết thúc vì client gửi quá chậm |
| `proxy_connect_timeout` | Không kết nối upstream trong thời gian cho phép | Vấn đề kết nối backend, không phải client rời đi |
| `proxy_send_timeout` | Khoảng chờ giữa các lần ghi lên upstream vượt ngưỡng | Upstream nhận request quá chậm |
| `proxy_read_timeout` | Khoảng chờ giữa các lần đọc từ upstream vượt ngưỡng | Backend im lặng quá lâu; không phải thời gian tổng của request |
| `send_timeout` | Khoảng chờ giữa các thao tác gửi dữ liệu đến client vượt ngưỡng | Client đọc chậm/không nhận; Nginx có thể đóng kết nối |

Một API chạy 90 giây nhưng phát dữ liệu mỗi 10 giây có thể không chạm `proxy_read_timeout 30s` vì đây thường là khoảng **không có tiến triển giữa các lần đọc**, không phải tổng thời gian. Ngược lại, backend chờ DB 35 giây chưa trả byte nào có thể dẫn tới lỗi timeout.

Timeout có thể gây đóng kết nối upstream tương tự một số tình huống client abort, nhưng nguyên nhân và cách sửa khác nhau.

## 7. Hủy kết nối không đồng nghĩa hủy tác vụ ở backend

### 7.1. Backend có thể đã vượt qua điểm không thể hoàn tác

Giả sử flow thanh toán:

~~~mermaid
sequenceDiagram
    participant C as Mobile client
    participant N as Nginx
    participant A as Payment API
    participant DB as Database
    C->>N: POST /payments, idempotency key
    N->>A: Forward request
    A->>DB: BEGIN + ghi giao dịch
    DB-->>A: COMMIT thành công
    C-xN: Client hết thời gian chờ
    N--xA: Upstream có thể bị đóng
    Note over A: Commit đã xảy ra; đóng socket không tự rollback
    C->>N: Retry cùng idempotency key
    N->>A: Forward retry
    A-->>C: Trả kết quả giao dịch đã có
~~~

Trình duyệt có thể báo lỗi mạng, còn giao dịch vẫn thành công. Client gửi lại request là hành động hợp lý, và backend phải xử lý việc gửi lại an toàn.

### 7.2. Khi backend có thể phản ứng với cancellation

Nếu runtime/framework/driver cung cấp **cancellation token** hoặc request context, backend có thể nhận biết kết nối đã đóng và yêu cầu các thao tác còn đang chờ dừng lại:

- Ngừng tính toán hoặc chờ I/O không còn cần thiết.
- Gửi tín hiệu hủy một truy vấn database nếu driver hỗ trợ.
- Dừng tạo dữ liệu stream hoặc ngắt polling.
- Giải phóng connection, lock hoặc bộ nhớ tạm.

Tuy nhiên, tín hiệu không luôn tới ngay, và thành công của lệnh “cancel” không chứng minh giao dịch chưa commit. Có những bước đã được thực hiện, hàng đợi đã nhận job, hoặc tác vụ chạy trong worker độc lập với request. Backend phải xác định rõ **điểm commit** và trạng thái nghiệp vụ.

### 7.3. Thiết kế idempotency cho request có tác dụng phụ

Các biện pháp hữu ích:

1. **Idempotency key:** client gửi một khóa duy nhất cho thao tác (ví dụ trong header `Idempotency-Key`); backend gắn khóa với kết quả và ràng buộc unique ở kho lưu trữ.
2. **Giao dịch rõ ràng:** xác định điểm commit; kiểm tra trùng lặp cùng transaction khi thích hợp.
3. **Trạng thái truy vấn được:** nếu client không nhận response, nó có thể kiểm tra `GET /jobs/{id}` hoặc `GET /payments/{id}`.
4. **Retry có điều kiện:** chỉ retry tự động khi biết phương thức/endpoint an toàn; không cho phép Nginx/client nhân đôi POST gây tác dụng phụ.
5. **Ghi nhận kết quả bền vững:** nếu việc bắt buộc phải chạy đến cùng, đưa vào queue/job store phù hợp thay vì phụ thuộc socket còn mở.

Một `POST` có cùng idempotency key cần có quy ước về trường hợp body khác nội dung request ban đầu. Thông thường nên phát hiện xung đột hoặc trả trạng thái rõ ràng, không âm thầm dùng lại khóa cho hai tác vụ khác nhau.

### 7.4. Mô hình tác vụ bất đồng bộ phù hợp hơn một HTTP request rất dài

Với công việc kéo dài:

~~~text
POST /jobs (idempotency key)
    → Backend lưu job vào kho bền vững
    → Trả 202 Accepted + job_id

GET /jobs/{job_id}
    → Trả trạng thái queued/running/succeeded/failed

GET /jobs/{job_id}/result
    → Trả kết quả khi thành công
~~~

Mã `202 Accepted` không tự bảo đảm job đã được lưu bền vững; chính implementation phải ghi job thành công trước khi xác nhận. Nếu client đóng kết nối sau khi job đã được ghi nhưng trước khi nhận `202`, idempotency key cho phép truy vấn/nhận lại cùng job mà không tạo bản thứ hai.

`proxy_ignore_client_abort on` có thể giúp một trường hợp hẹp, nhưng **không cung cấp tính bền vững, retry công việc hay trạng thái job** như kiến trúc bất đồng bộ.

## 8. Đặc thù SSE, WebSocket, gRPC và nhiều stream trên một kết nối

### 8.1. Server-Sent Events (SSE)

SSE là một response HTTP kéo dài, thường có `Content-Type: text/event-stream`. Client đóng `EventSource` hoặc rời trang thì server không còn người nhận. Backend nên giải phóng bộ đăng ký sự kiện, timer và nguồn dữ liệu khi nhận tín hiệu connection close; nếu giữ `proxy_ignore_client_abort on`, upstream có thể tiếp tục phát sự kiện vô ích.

Cấu hình thường cần:

~~~nginx
location = /events {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Đừng coi `proxy_read_timeout 1h` là giới hạn toàn bộ SSE stream; heartbeat định kỳ từ backend có thể giúp kết nối còn sống và phát hiện lỗi. Với stream đã gửi HTTP 200 và vài sự kiện trước khi client rời đi, log **có thể vẫn ghi 200**, không nhất thiết 499.

### 8.2. WebSocket

WebSocket thường bắt đầu bằng HTTP/1.1 Upgrade và response `101 Switching Protocols`. Sau handshake, kết nối trở thành luồng hai chiều, không còn chuỗi request → một body HTTP ngắn thông thường.

~~~nginx
# Trong http { ... }:
map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}
~~~

~~~nginx
# Trong server { ... }:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_read_timeout 1h;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Khi client đóng WebSocket đúng giao thức, có thể có **Close frame**; khi mạng đứt, một đầu có thể chỉ thấy socket đóng đột ngột. Ở phía backend, việc hủy đăng ký, session và dữ liệu tạm cần được thực hiện khi kết nối kết thúc. Sau handshake thành công, Nginx có thể ghi status 101 dù tunnel bị ngắt về sau. Không diễn giải số request 499 như số WebSocket disconnect.

### 8.3. gRPC

gRPC thường dùng HTTP/2, mỗi RPC chạy trên một stream. Client có thể cancel RPC bằng cơ chế của HTTP/2, ví dụ **RST_STREAM**; việc đó không nhất thiết đóng kết nối TCP/TLS chứa những RPC khác.

Khi Nginx làm gRPC proxy bằng `grpc_pass`, đường truyền/hủy cần được kiểm tra theo module và phiên bản. Một RPC bị hủy thường phải được backend xử lý qua cancellation context phù hợp; không thể mặc định dùng `proxy_ignore_client_abort` của **HTTP proxy module** để điều khiển mọi gRPC stream.

Ngoài ra, gRPC trả kết quả nghiệp vụ qua `grpc-status` (thường ở trailers), nên một HTTP `:status=200` không nhất thiết nghĩa RPC hoàn thành thành công. Khi chẩn đoán phải xem client gRPC, status trailers và log ứng dụng, không chỉ một dòng access log HTTP.

### 8.4. HTTP/2 và HTTP/3: hủy một stream khác đóng toàn kết nối

Trong HTTP/2, nhiều request có thể đồng thời chia sẻ một kết nối TLS. Client reset một stream mà các stream khác vẫn chạy. HTTP/3 có cơ chế stream tương ứng trên QUIC. Vì vậy cần phân biệt:

- **Stream cancellation:** request cụ thể đã bị hủy.
- **Connection close:** kết nối mang một hoặc nhiều request không còn hoạt động.
- **Origin upstream connection close:** Nginx có thể dùng một giao thức/connection khác để nói chuyện với backend.

Không suy rằng “client đóng request” chắc chắn khiến một TCP socket tới backend bị đóng ngay cùng thời điểm trong mọi mô hình giao thức.

## 9. Bài lab: so sánh hai chính sách client abort

Ví dụ dùng HTTP 8080 và backend thử nghiệm ở `127.0.0.1:9000`. Hai endpoint `/slow` và `/slow-continue` cùng tạo response sau khoảng 8 giây, nhưng khác cấu hình bỏ qua client abort.

### 9.1. Cấu hình Nginx độc lập

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format cancel_trace
        'rid=$request_id request="$request" status=$status '
        'request_time=$request_time client="$remote_addr" '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time" '
        'body_bytes_sent=$body_bytes_sent '
        'request_completion="$request_completion"';

    upstream slow_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name stream.example.test;

        access_log /var/log/nginx/cancel-access.log cancel_trace;
        error_log /var/log/nginx/cancel-error.log info;

        location = /health {
            return 200 "nginx ready\n";
        }

        # Đường mặc định: ưu tiên ngừng phục vụ khi client bỏ.
        location = /slow {
            proxy_ignore_client_abort off;
            proxy_read_timeout 20s;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://slow_backend;
        }

        # Thử nghiệm: vẫn giữ upstream sau khi client bỏ.
        location = /slow-continue {
            proxy_ignore_client_abort on;
            proxy_read_timeout 20s;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://slow_backend;
        }

        # Luồng SSE: giảm buffering để gửi sự kiện kịp thời.
        location = /events {
            proxy_ignore_client_abort off;
            proxy_buffering off;
            proxy_read_timeout 1h;
            proxy_pass http://slow_backend;
        }
    }
}
~~~

Đây là ví dụ **nginx.conf cấp gốc**. Nếu Nginx đã có `events`/`http`, không lồng thêm các khối cấp cao trong chúng. Cần quyền ghi log và backend tương ứng. Các đường này là endpoint **lab**, không nên mở public với `/slow-continue` mà thiếu kiểm soát truy cập/tài nguyên.

### 9.2. Backend thử nghiệm bằng Node.js

Có thể chạy một backend nhỏ để quan sát **handler vẫn chạy** hay **socket upstream đã đóng**. Đoạn này là mã minh họa độc lập, không phải file cần tạo trong module bài học:

~~~javascript
const http = require('node:http');

http.createServer((req, res) => {
  const id = req.headers['x-request-id'] ?? 'no-id';
  console.log('start', req.url, id, Date.now());

  res.on('close', () => {
    // close có thể xảy ra cả khi response kết thúc bình thường.
    console.log('response close', req.url, 'finished=', res.writableFinished);
  });

  res.on('finish', () => {
    // finish chỉ phản ánh đã ghi hết response vào hệ thống stream,
    // KHÔNG chứng minh browser đã nhận và xử lý hết body.
    console.log('response finish', req.url);
  });

  if (req.url === '/events') {
    res.writeHead(200, {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache'
    });
    res.write(': connected\n\n');

    let n = 0;
    const interval = setInterval(() => {
      res.write('data: tick ' + (++n) + '\n\n');
    }, 1000);
    res.on('close', () => clearInterval(interval));
    return;
  }

  setTimeout(() => {
    // Công việc mô phỏng hoàn tất dù client đã rời đi;
    // socket có thể đóng nên không chắc gửi được response.
    console.log('work completed', req.url, id, Date.now());
    if (!res.destroyed) {
      res.writeHead(200, {'Content-Type': 'application/json'});
      res.end(JSON.stringify({ok: true, id}));
    }
  }, 8000);
}).listen(9000, '127.0.0.1');
~~~

Trong thực tế, hãy tách **hoàn thành xử lý công việc** khỏi **thành công khi ghi response**. Ví dụ Node ở đây cố tình cho timer tiếp tục đến hết để chứng minh đóng socket **không phải một lệnh hủy tác vụ tự động**. Một backend sản xuất cần quản lý tài nguyên và xử lý cancellation theo framework.

### 9.3. Test với curl

Kiểm tra cấu hình:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Nếu Nginx đang được systemd quản lý và kết quả hợp lệ:

~~~bash
sudo systemctl reload nginx
~~~

Đầu tiên kiểm tra endpoint bình thường:

~~~bash
curl -i -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/health
~~~

Dùng `--max-time 2` để client ngừng chờ trước khi backend trả response sau 8 giây:

~~~bash
curl -v --max-time 2 \
  -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/slow

curl -v --max-time 2 \
  -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/slow-continue
~~~

Kỳ vọng cần kiểm chứng, **không phải bảo đảm cứng**:

| Quan sát | `/slow` (off) | `/slow-continue` (on) |
|---|---|---|
| Curl sau 2 giây | Dừng do timeout do client đặt | Dừng do timeout do client đặt |
| Nginx biết client đã rời đi | Có thể log 499, tùy giai đoạn | Có thể log client abort; thời điểm finalize khác |
| Kết nối Nginx → backend | Thường bị đóng khi client abort | Có thể được giữ cho đến lúc backend hoàn tất |
| Timer mô phỏng ở backend | Có thể vẫn log `work completed` sau 8 giây | Có thể vẫn log `work completed` sau 8 giây |
| Client nhận JSON sau 8 giây | Không | Không |

Với SSE:

~~~bash
curl -N -v --max-time 3 \
  -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/events
~~~

Client có thể nhận các dòng `data: tick ...` trước khi hết hạn 3 giây. Vì HTTP header 200 đã có thể được gửi, access log có thể không ghi 499 ngay cả khi stream bị cắt.

### 9.4. Bài lab không chứng minh điều gì?

Dù demo thấy backend vẫn chạy sau client abort, nó **không chứng minh** tất cả framework và database đều bỏ qua cancellation. Một số runtime có thể phát tín hiệu hủy sớm; số khác chỉ nhận biết khi ghi response. Ngược lại, nếu backend dừng sớm ở demo, không có nghĩa một transaction đã commit cũng sẽ bị rollback.

Muốn kết luận an toàn nghiệp vụ, cần kiểm tra **trạng thái DB hoặc job** sau khi client đã rời đi và sau khi gửi lại request.

## 10. Logging và truy vết qua nhiều tầng

### 10.1. Ghi cùng request ID tại Nginx và backend

Một log format có thể gồm:

~~~nginx
log_format abort_audit
    'rid=$request_id host="$host" request="$request" '
    'status=$status request_time=$request_time '
    'client="$remote_addr" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time" '
    'body_bytes_sent=$body_bytes_sent '
    'request_completion="$request_completion"';
~~~

Và request header chuyển đến backend:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Backend nên ghi ID đó khi bắt đầu, khi phát hiện client disconnect, trước/sau commit và khi kết thúc handler. Khi khách hàng báo “giao dịch thất bại”, correlation ID có thể giúp kiểm tra request **đã thực hiện tác dụng phụ hay chưa**.

`$request_id` được tạo cho request ở Nginx; một **retry mới** thường có request ID mới. Vì thế request ID không thay thế **idempotency key**: muốn nối một thao tác nghiệp vụ qua nhiều lần retry, cần khóa nghiệp vụ riêng và log phù hợp.

### 10.2. Cách đọc các biến quan trọng

| Biến | Điều thể hiện | Giới hạn suy luận |
|---|---|---|
| `$status` | Status Nginx ghi cho request; có thể là 499 | Không đủ chứng minh backend đã ngừng |
| `$upstream_status` | Trạng thái các lần liên hệ upstream | `-` có thể là chưa có response header; có thể có nhiều giá trị khi retry |
| `$upstream_addr` | Backend nào đã được Nginx liên hệ | Không nói handler đã commit hay chưa |
| `$request_time` | Khoảng thời gian Nginx xử lý request theo cách ghi log | Không nhất thiết trùng thời gian client bấm hủy |
| `$upstream_connect_time` | Thời gian thiết lập upstream connection | Không đại diện thời gian backend xử lý |
| `$upstream_header_time` | Thời gian đến khi nhận response header | Thiếu giá trị nếu response header chưa đến |
| `$upstream_response_time` | Thời gian Nginx trao đổi response upstream; có thể nhiều giá trị | Không phải thời gian giao dịch nghiệp vụ ngoài request |
| `$body_bytes_sent` | Số byte body Nginx ghi là đã gửi cho client | Không chứng minh ứng dụng client đã đọc/xử lý hết |
| `$request_completion` | `OK` nếu request hoàn tất theo cơ chế biến, ngược lại có thể rỗng | Không thay thế kiểm tra ứng dụng và trạng thái kết nối |

Đừng áp một quy tắc như “499 luôn có `upstream_status=-`”. Nginx có thể đã nhận header, đã retry hoặc đã gửi một phần body trước khi client đóng kết nối; nội dung log tùy thứ tự sự kiện.

### 10.3. Một chuỗi log minh họa

~~~text
12:00:00 Nginx:  rid=req-a start POST /api/payments
12:00:00 Backend: req-a received, begin transaction
12:00:02 Nginx:  rid=req-a client disconnected (499 có thể xuất hiện)
12:00:03 Backend: req-a transaction COMMIT
12:00:03 Backend: req-a cannot deliver response to former client
12:00:06 Client:  retry same operation with idempotency key
12:00:06 Backend: existing result returned, no second commit
~~~

Điểm quan trọng không phải ép log Nginx và backend có cùng status, mà là xác định **lúc nào side effect đã xảy ra**. Nếu backend ghi commit thành công rồi client retry, phương án đúng là trả lại kết quả đã ghi, không tạo tác vụ mới.

### 10.4. Khi 499 đến từ load balancer thay vì người dùng

Nếu một CDN có timeout origin 5 giây trong khi Nginx/backend cần 10 giây, CDN có thể đóng kết nối đến Nginx ở giây thứ 5. Nginx thấy peer phía client đóng và có thể ghi 499. Trong log của CDN, request có thể là **504** hoặc một mã timeout khác; trình duyệt nhìn thấy mã đó, **không nhìn thấy 499**.

Do đó, trong hệ thống nhiều tầng hãy so sánh:

- Timeout phía trình duyệt/SDK.
- Timeout của CDN/LB giữa client và Nginx.
- Timeout của Nginx giữa proxy và upstream.
- Thời gian backend thực thi và giới hạn DB/worker.

Không sửa `proxy_read_timeout` ở Nginx chỉ vì thấy 499 nếu nguyên nhân thực tế là CDN ngắt kết nối sớm hơn.

## 11. Retry, cân bằng tải và nguy cơ xử lý trùng

Một upstream group có nhiều backend:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_pass http://api_backend;
}
~~~

`proxy_next_upstream` cho phép thử backend khác trong một số điều kiện. Nhưng:

1. Việc client đóng kết nối **không đồng nghĩa** Nginx phải thử backend tiếp theo.
2. Nginx không thể chuyển sang upstream khác sau khi đã gửi một phần response về client.
3. Với request không idempotent đã gửi lên upstream, mặc định có các giới hạn retry; bật retry `non_idempotent` mà không có biện pháp chống trùng có thể gây tác dụng phụ lặp.
4. Retry ở **client, CDN, Nginx và ứng dụng** có thể chồng lên nhau. Mỗi lớp có thể tưởng request trước đã thất bại vì không thấy response, dù backend đã xử lý.

Nếu API thực hiện thanh toán, tạo đơn hàng hoặc gửi email, ưu tiên idempotency key, transaction và trạng thái truy vấn được trước khi mở rộng chiến lược retry.

## 12. Tài nguyên, bảo mật và quyết định vận hành

### 12.1. Không giữ công việc vô hạn sau khi người dùng đã bỏ

Với endpoint CPU/DB nặng, bật `proxy_ignore_client_abort on` rộng rãi có thể làm tăng tải do các công việc không còn người chờ vẫn chạy. Có thể kết hợp:

- `limit_req`, `limit_conn` hoặc quota theo tài khoản để khống chế lượng request.
- Giới hạn request body như `client_max_body_size`.
- Timeout phù hợp với backend và client, nhưng không dùng timeout như giao thức xác nhận commit.
- Worker pool/queue với giới hạn số job đồng thời và cơ chế hủy job có kiểm soát.
- Mạng nội bộ và authentication thích hợp cho endpoint có tác dụng phụ.

Các biện pháp chỉ hạn chế mức tiêu thụ tài nguyên; chúng không tự sửa duplicate side effect.

### 12.2. Có nên hủy việc backend ngay khi client bỏ?

Đây là quyết định theo đặc tính tác vụ:

| Loại tác vụ | Chính sách thường phù hợp | Vì sao |
|---|---|---|
| Search/read-only và kết quả dùng ngay | Cố gắng dừng sớm khi client không còn chờ | Giảm CPU, I/O và chi phí |
| SSE/subscription | Ngừng phát, hủy subscription khi client đóng | Không còn người nhận; tránh leak |
| Báo cáo lớn, có thể tạo lại | Hủy khi rời đi hoặc chuyển sang job bất đồng bộ | Tránh giữ request HTTP quá lâu |
| Giao dịch thanh toán | Idempotent, transaction rõ, truy vấn trạng thái được | Đóng kết nối không cho biết có commit hay không |
| Upload lớn | Kiểm tra body đầy đủ, checksum, file tạm, atomic finalize | Tránh tệp/dữ liệu dang dở |
| Job đã nhận bền vững | Chạy theo queue/job state; không phụ thuộc socket | Người dùng có thể quay lại xem kết quả |

Không có lựa chọn `on/off` nào thay thế được thiết kế nghiệp vụ riêng cho từng trường hợp.

### 12.3. Không để một kết nối bị hủy trở thành phép đo “hệ thống thất bại” duy nhất

Một khách hàng bấm Cancel vì đổi ý, một trình duyệt bỏ request prefetch, hoặc CDN đóng kết nối do chính sách timeout là các tình huống khác nhau. Dashboard nên phân loại 499 theo endpoint, user agent, upstream latency, mạng và tầng proxy, thay vì tự động coi mọi 499 là sự cố backend.

Tuy vậy, tỷ lệ 499 tăng đột biến **cùng** thời gian backend tăng, DB chậm hoặc timeout ở load balancer có thể là dấu hiệu cần điều tra.

## 13. Quy trình chẩn đoán có thể áp dụng tại production

Khi thấy nhiều request 499 hoặc người dùng báo “hủy rồi mà tác vụ vẫn chạy”, làm theo thứ tự:

1. **Tìm nơi client rời đi:** client thật, CDN hay LB? Đối chiếu các lớp kết nối và timeout.
2. **Xác định thời điểm:** trước khi Nginx đọc đủ request body, đang chờ upstream header hay sau khi bắt đầu response?
3. **Đối chiếu `$status`, `$upstream_status`, `$upstream_addr` và thời gian:** có gọi backend không, có nhận header không, có gửi body không?
4. **Kiểm tra `proxy_ignore_client_abort` tại đúng location:** đang off/on, có bị kế thừa từ cấp khác không?
5. **Kiểm tra buffering:** `proxy_request_buffering` đối với upload, `proxy_buffering` đối với response/SSE.
6. **Theo trace ID vào backend:** kết nối bị đóng lúc nào, handler có thấy cancellation không, tác vụ đã commit hay chưa?
7. **Xác định yêu cầu nghiệp vụ:** tác vụ nên bị hủy, tiếp tục hay chuyển sang queue?
8. **Kiểm thử lại với thời điểm hủy có kiểm soát:** trước backend, trong xử lý và sau khi đã gửi một phần response.
9. **Kiểm tra lần gửi lại:** có side effect trùng không, idempotency key có hoạt động không?
10. **Chỉ đổi timeout/buffering/client abort policy sau khi xác định nguyên nhân**, và theo dõi cả hiệu năng/tài nguyên sau thay đổi.

### 13.1. Bảng triệu chứng thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| 499 tăng cùng latency backend | Người dùng hoặc LB hết kiên nhẫn trước khi backend trả | So sánh request_time, upstream times, timeout từng lớp |
| 499 nhưng DB vẫn có giao dịch | Backend đã commit hoặc không hỗ trợ cancellation | Đọc log transaction/idempotency, không suy từ socket |
| Hủy upload nhưng vẫn thấy file không đầy đủ | Request body đã stream và backend ghi từng phần | Checksum, temp file, atomic finalize, cleanup |
| SSE hiển thị dồn cục | Response bị buffer ở Nginx/framework/CDN | `proxy_buffering off` cho đúng endpoint, heartbeat |
| SSE bị cắt nhưng log status=200 | Headers đã gửi trước khi stream đứt | Kiểm tra bytes, stream close và log backend |
| WebSocket ngắt sau 101 | Tunnel mất kết nối, timeout hoặc client đóng | Close event, ping/pong, proxy timeout |
| Backend vẫn chạy khi `proxy_ignore_client_abort off` | Đóng upstream không tự hủy handler/DB | Backend cancellation token và transaction boundary |
| Backend tiếp tục quá lâu khi `on` | Nginx cố duy trì upstream sau khi client rời | Chỉ bật ở endpoint cần thiết, đo resource |
| Client thấy 504 nhưng origin log 499 | Proxy phía trước hết thời gian chờ và đóng origin | So sánh LB/CDN log với Nginx và backend |
| 502/504 xuất hiện thay vì 499 | Upstream lỗi/timeout trước hoặc độc lập với hủy phía client | Error log và `$upstream_status` |
| Thanh toán bị tạo trùng sau retry | Client không nhận response dù commit trước đó thành công | Idempotency, unique constraint, job status |
| Cache hit mà không thấy upstream | Nginx đã có response phù hợp từ cache | `$upstream_cache_status`, cache key/TTL |

## 14. Bài tập và câu hỏi tự kiểm tra

1. Nginx nhận `POST /payments`, backend commit xong nhưng client đóng kết nối trước khi nhận response. Vì sao Nginx có thể ghi 499 trong khi thanh toán vẫn thành công? Bạn thiết kế retry ra sao?
2. So sánh tác động của `proxy_ignore_client_abort off` và `on` lên **kết nối upstream**, **tài nguyên backend** và **khả năng client nhận lại kết quả**.
3. Một client hủy request khi Nginx mới nhận 20% body upload. Với `proxy_request_buffering on` và `off`, backend có thể đã thấy những gì?
4. Backend gửi xong file 200 MB tới Nginx nhưng client chỉ tải được 30 MB rồi hủy. Vì sao backend có thể báo thành công và access log không nhất thiết ghi 499?
5. Phân biệt `proxy_request_buffering`, `proxy_buffering` và `proxy_ignore_client_abort`. Tạo một bảng cho upload, JSON API và SSE.
6. `proxy_read_timeout 30s` có nghĩa toàn request phải xong dưới 30 giây không? Giải thích với SSE gửi một sự kiện mỗi 10 giây.
7. Tại sao một client abort trên HTTP/2 có thể chỉ reset một stream mà vẫn giữ TLS connection phục vụ request khác?
8. Với WebSocket đã nâng cấp 101, vì sao disconnect không thể luôn được thống kê bằng `$status=499`? Backend nên giải phóng tài nguyên nào?
9. Vì sao gRPC có thể có HTTP status 200 nhưng request đã bị cancel hoặc thất bại? Bạn cần kiểm tra những status/trailer và log nào?
10. Viết `log_format` chứa `$status`, `$upstream_status`, `$request_time`, `$upstream_response_time`, `$body_bytes_sent`, `$request_id`. Dùng các trường ấy để phân biệt hủy trước header và sau khi body bắt đầu.
11. Client đặt timeout 2 giây, LB origin timeout 5 giây, Nginx `proxy_read_timeout 30s` và backend xử lý 8 giây. Đâu là điểm đóng kết nối trước? Dòng log của từng tầng có thể khác nhau thế nào?
12. Một backend không kiểm tra cancellation token nhưng Nginx đã đóng upstream. Hãy giải thích vì sao lệnh SQL có thể tiếp tục chạy và những điểm nào có thể kiểm tra để dừng an toàn.
13. Thiết kế API tạo báo cáo dài theo `POST /jobs` + `GET /jobs/{id}`. Khi response `202` bị mất, client làm sao biết job đã tồn tại mà không tạo thêm job?
14. Khi bật `proxy_ignore_client_abort on` toàn cục, người dùng gửi 100 request tính toán nặng rồi hủy ngay. Những nguồn lực nào có thể tiếp tục bị chiếm? Hãy đề xuất chính sách hạn chế.
15. Một request có status 499 nhưng `$upstream_status=200` ở log. Hãy nêu một chuỗi sự kiện hợp lý dẫn tới kết quả này và vì sao không được cho rằng log sai.
16. Viết kế hoạch kiểm thử ba mốc hủy: trước khi request body hoàn tất, sau khi upstream bắt đầu xử lý và sau khi client đã nhận một phần response. Chọn phép đo tại Nginx và backend để xác nhận từng mốc.

Khi thực hành, ghi riêng **thời điểm client hủy**, **thời điểm Nginx phát hiện**, **tình trạng kết nối upstream**, **trạng thái tác vụ backend**, **điểm commit nghiệp vụ** và **kết quả retry**. Một hệ thống chỉ thực sự xử lý cancellation đúng khi các trạng thái này được thiết kế và quan sát độc lập, không phụ thuộc vào giả định rằng “socket đóng thì công việc chắc chắn đã dừng”.
