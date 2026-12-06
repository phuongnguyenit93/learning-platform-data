# Phân biệt thời gian chờ giữa các lần I/O với giới hạn tổng thời gian yêu cầu

## 1. Vì sao một request có thể chạy lâu hơn timeout đã cấu hình?

Một API chạy sau Nginx có thể nhận request, xử lý trong backend rồi gửi response về client:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Upstream API
    C->>N: HTTP request
    N->>A: Kết nối và chuyển request
    A-->>N: Response headers
    loop Khi còn dữ liệu
        A-->>N: Response body bytes
        N-->>C: Chuyển dữ liệu
    end
    Note over C,A: Request chỉ hoàn tất khi response kết thúc
~~~

Người vận hành đặt:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_read_timeout 30s;
}
~~~

Sau đó thấy một response mất 2 phút nhưng vẫn thành công và cho rằng Nginx đã bỏ qua cấu hình. Thực tế, nếu upstream liên tục gửi dữ liệu với khoảng nghỉ giữa hai lần đọc nhỏ hơn 30 giây, response có thể kéo dài hơn 30 giây rất nhiều.

Điều ngược lại cũng thường gặp: một request mới chạy được 10 giây thì Nginx timeout dù giới hạn tổng thời gian mà nhóm vận hành mong muốn là 60 giây. Nguyên nhân có thể là backend im lặng hơn 30 giây giữa hai lần truyền dữ liệu.

**Nhiều timeout của Nginx là timeout theo khoảng cách giữa các thao tác I/O liên tiếp (idle/gap timeout), không phải giới hạn tổng thời lượng request (absolute/total deadline).** Muốn kiểm soát tổng thời gian phải hiểu rõ vai trò của ứng dụng, client, load balancer và các tầng proxy khác.

Bài thuộc chương **Kết nối và timeout** của mô-đun **NETWORK_PROXY_NGINX**. Người học áp dụng kiến thức này khi cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời xử lý cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán backend.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt timeout kết nối, gửi request, đọc response và gửi response tới client.
2. Giải thích vì sao `proxy_read_timeout 30s` không có nghĩa mọi request phải kết thúc trong 30 giây.
3. Phân biệt timeout giữa các lần I/O với hard deadline/total deadline do ứng dụng, client hoặc gateway đặt.
4. Cấu hình `client_header_timeout`, `client_body_timeout`, `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout` và `send_timeout` đúng mục đích.
5. Hiểu ảnh hưởng của request/response buffering, upload chậm, client nhận dữ liệu chậm và kết nối streaming.
6. Thiết kế heartbeat cho SSE/WebSocket và hiểu giới hạn của TCP keepalive.
7. Đọc `$request_time` và các biến `$upstream_*` mà không nhầm chúng với timeout enforcement.
8. Tái hiện bằng lab Nginx + Node.js trường hợp tổng thời gian vượt timeout I/O nhưng request vẫn thành công, và trường hợp timeout giữa luồng.

## 2. Hai khái niệm thời gian khác nhau

### 2.1. Timeout giữa hai lần I/O

Một thao tác I/O có thể là:

- Nginx đọc byte request header/body từ client.
- Nginx ghi request header/body tới upstream.
- Nginx đọc response header/body từ upstream.
- Nginx ghi response tới client.

Một số directive giới hạn **khoảng chờ giữa các thao tác liên tiếp**. Nếu dữ liệu tiếp tục tới hoặc tiếp tục được ghi đủ thường xuyên, tổng thời gian có thể dài hơn giá trị timeout.

~~~text
Timeout = 5 giây

I/O thành công:   t=0s       t=4s       t=8s       t=12s
Khoảng im lặng:       4 giây     4 giây      4 giây
Kết quả:             không vượt timeout

Tổng thời gian: 12 giây > 5 giây
Nhưng không có khoảng im lặng nào > 5 giây.
~~~

### 2.2. Giới hạn tổng thời gian

Một total deadline đặt ra thời điểm cuối cùng mà toàn bộ công việc phải hoàn thành, bất kể trong thời gian đó có bao nhiêu byte được truyền.

~~~text
Total deadline = 10 giây

t=0s        Request bắt đầu
t=2s        Backend gửi dữ liệu
t=4s        Backend gửi dữ liệu
t=6s        Backend gửi dữ liệu
t=8s        Backend gửi dữ liệu
t=10s       Hết deadline nếu response chưa hoàn tất
~~~

Một hệ thống có thể cần cả hai loại:

- **Idle timeout** để phát hiện kết nối bị treo, không có dữ liệu hoặc peer không tiến triển.
- **Total deadline** để giới hạn tài nguyên và bảo đảm request không kéo dài vô hạn.
- **Hard lifetime** để giới hạn tuổi thọ một phiên/kết nối dài, ví dụ một WebSocket phải tái xác thực sau một khoảng thời gian.
- **Application deadline** để backend dừng truy vấn database hoặc gọi dependency khi đã hết thời gian nghiệp vụ cho phép.

Không phải một directive Nginx duy nhất có thể đại diện cho cả bốn yêu cầu.

## 3. Vòng đời request qua Nginx và các điểm có timeout

~~~mermaid
flowchart TD
    A["Client mở kết nối"] --> B["Nginx đọc request headers\nclient_header_timeout"]
    B --> C["Nginx đọc request body\nclient_body_timeout"]
    C --> D["Nginx kết nối upstream\nproxy_connect_timeout"]
    D --> E["Nginx gửi request tới upstream\nproxy_send_timeout"]
    E --> F["Nginx đọc response upstream\nproxy_read_timeout"]
    F --> G["Nginx gửi response tới client\nsend_timeout"]
    G --> H["Request hoàn tất / access log"]
~~~

Sơ đồ là mô hình khái niệm. Request buffering có thể làm Nginx đọc body client trước khi chuyển tiếp toàn bộ tới upstream; khi tắt buffering, việc đọc client và ghi upstream có thể diễn ra đan xen. Response buffering cũng có thể thay đổi thời điểm byte được chuyển tới client.

| Giai đoạn | Directive thường liên quan | Chiều truyền |
| --- | --- | --- |
| Đọc request header | `client_header_timeout` | Client → Nginx |
| Đọc request body | `client_body_timeout` | Client → Nginx |
| Thiết lập kết nối upstream | `proxy_connect_timeout` | Nginx → upstream |
| Ghi request tới upstream | `proxy_send_timeout` | Nginx → upstream |
| Đọc response từ upstream | `proxy_read_timeout` | Upstream → Nginx |
| Gửi response cho client | `send_timeout` | Nginx → client |
| Kết nối client chờ request tiếp theo | `keepalive_timeout` | Client ↔ Nginx, trạng thái idle |

Các directive này không thay thế nhau. Tăng `proxy_read_timeout` không sửa được client upload chậm bị `client_body_timeout`; tăng `send_timeout` không sửa được backend không trả response headers.

## 4. proxy_connect_timeout: thời gian thiết lập kết nối tới upstream

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_connect_timeout 3s;
}
~~~

`proxy_connect_timeout` giới hạn thời gian Nginx thiết lập kết nối tới server được chọn trong upstream group. Nó liên quan tới **giai đoạn kết nối**, không phải thời gian backend xử lý request sau khi đã kết nối.

### Các tình huống thường gặp

| Tình huống | Biểu hiện có thể thấy | Hướng điều tra |
| --- | --- | --- |
| Backend không lắng nghe cổng | Kết nối bị từ chối nhanh | IP, port, listener và network namespace. |
| Firewall drop gói | Kết nối chờ đến timeout | Route, firewall, security group, packet path. |
| DNS không phân giải được | Nginx không xác định được địa chỉ upstream | Cấu hình tĩnh/runtime resolver, DNS server, cache. |
| Backend quá tải, backlog đầy | Connect chậm hoặc thất bại tùy hệ điều hành | Listen backlog, CPU, connection limits. |
| Upstream connection được tái sử dụng | Không cần thiết lập TCP mới cho request đó | Kiểm tra keepalive pool và trạng thái kết nối; connect timeout không đo thời gian xử lý response. |

Một connection refused thường xảy ra nhanh hơn timeout. Vì vậy **không phải mọi 502/504 đều chờ hết `proxy_connect_timeout`**.

### Giới hạn thực tế

Tài liệu Nginx lưu ý `proxy_connect_timeout` thường không thể vượt quá khoảng 75 giây do các giới hạn/hành vi của hệ điều hành. Không nên dùng một giá trị rất lớn để che lỗi route hoặc backend không lắng nghe; cần kiểm tra timeout thực tế của OS, LB và môi trường triển khai.

## 5. proxy_send_timeout: khoảng chờ giữa các lần ghi request tới upstream

Ví dụ:

~~~nginx
location /upload/ {
    proxy_pass http://upload_api;
    proxy_send_timeout 20s;
}
~~~

`proxy_send_timeout` xác định timeout **giữa hai thao tác ghi liên tiếp** khi Nginx truyền request tới upstream. Nó không phải tổng thời gian tối đa để gửi toàn bộ request body.

Giả sử upload 200 MB mất 3 phút, nhưng Nginx luôn ghi được dữ liệu tiếp theo trong vòng 5 giây. `proxy_send_timeout 20s` không tự cắt request chỉ vì tổng thời gian đã vượt 20 giây.

Ngược lại, nếu upstream ngừng đọc, socket buffer đầy và Nginx không thể tiếp tục ghi trong hơn 20 giây, thao tác ghi có thể timeout.

### Request buffering ảnh hưởng thế nào?

Mặc định, Nginx thường bật `proxy_request_buffering`:

~~~nginx
proxy_request_buffering on;
~~~

Nginx đọc request body từ client trước, có thể lưu vào memory buffer hoặc temporary file, rồi gửi body tới upstream. Khi tắt:

~~~nginx
proxy_request_buffering off;
~~~

Nginx chuyển request body tới upstream khi đang đọc từ client. Điều này có thể giảm độ trễ và tránh lưu body lớn ở Nginx, nhưng cũng làm các thao tác đọc client và ghi upstream đan xen.

| Cấu hình | Điều có thể xảy ra | Điểm cần kiểm soát |
| --- | --- | --- |
| Buffering bật | Client upload xong vào Nginx trước khi Nginx gửi body đầy đủ tới upstream. | `client_body_timeout`, dung lượng temporary files, disk I/O. |
| Buffering tắt | Body được stream sang upstream trong khi client upload. | `client_body_timeout`, `proxy_send_timeout`, khả năng upstream đọc liên tục. |

Nếu Nginx đã bắt đầu gửi request body tới một upstream, request thường không thể được chuyển sang server khác như thể body chưa từng được gửi. Một số byte hoặc toàn bộ request có thể đã tới backend; retry có thể gây tác dụng phụ lặp.

**Đừng nhầm `proxy_send_timeout` với timeout xử lý ứng dụng.** Backend có thể đã nhận hết body và đang xử lý trong khi Nginx chờ response; lúc đó `proxy_read_timeout` mới là directive liên quan.

## 6. proxy_read_timeout: khoảng chờ giữa các lần đọc response từ upstream

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_read_timeout 30s;
}
~~~

`proxy_read_timeout` giới hạn khoảng thời gian giữa **hai thao tác đọc liên tiếp từ upstream**. Nếu upstream không truyền dữ liệu trong khoảng thời gian đó, Nginx có thể đóng kết nối.

Đây là một trong những directive thường bị hiểu nhầm nhất:

- Không phải deadline tổng cho toàn bộ request.
- Có hiệu lực khi chờ response headers từ upstream.
- Tiếp tục liên quan trong lúc nhận response body.
- Một response dài có thể tiếp tục nếu upstream gửi dữ liệu thường xuyên hơn khoảng timeout.
- Nếu upstream ngừng gửi dữ liệu quá lâu giữa hai lần đọc, request có thể timeout dù tổng thời gian chưa lớn.

### Ví dụ: tổng 2 phút nhưng không timeout

Với `proxy_read_timeout 30s`, backend gửi một chunk mỗi 10 giây trong 12 lần:

~~~text
0s    Response bắt đầu
10s   Chunk 1
20s   Chunk 2
30s   Chunk 3
...
110s  Chunk 11
120s  Chunk 12 và response kết thúc
~~~

Tổng thời gian 120 giây lớn hơn 30 giây, nhưng khoảng cách giữa các lần đọc chỉ 10 giây. Request có thể hoàn tất bình thường.

### Ví dụ: tổng 8 giây nhưng timeout

~~~text
0s    Backend gửi response headers + chunk đầu
1s    Không có dữ liệu
2s    Không có dữ liệu
3s    Không có dữ liệu
4s    Không có dữ liệu
5s    proxy_read_timeout hết hạn
8s    Backend dự định gửi chunk tiếp theo
~~~

Nginx có thể đóng upstream ở giây thứ 5, dù backend định kết thúc response ở giây thứ 8. Nếu headers/body đầu đã được gửi tới client, client có thể đã nhận status 200 rồi thấy body bị cắt; Nginx không thể đổi một response đã bắt đầu thành response 504 mới một cách liền mạch.

### Timeout trước headers và sau headers

| Thời điểm | Client có thể nhìn thấy | Ý nghĩa |
| --- | --- | --- |
| Upstream chưa gửi response headers, hết `proxy_read_timeout` | Thường có thể nhận 504 do Nginx tạo nếu không retry được | Chưa có response HTTP từ upstream để chuyển tiếp. |
| Upstream đã gửi 200 headers và một phần body, rồi im lặng quá lâu | Có thể thấy 200 với body dở dang hoặc lỗi truyền | Status đã gửi; không thể thay bằng 504 trong cùng response. |
| Upstream gửi heartbeat/chunk đều đặn, tổng thời gian dài | Response có thể tiếp tục | Không có khoảng im lặng nào vượt timeout. |

Đây là lý do khi chẩn đoán phải xem **thời điểm byte cuối cùng** và giai đoạn lỗi, không chỉ tổng số giây của request.

## 7. send_timeout: khoảng chờ giữa các lần gửi response tới client

Ví dụ:

~~~nginx
location /downloads/ {
    send_timeout 20s;
}
~~~

`send_timeout` áp dụng cho thao tác Nginx ghi response tới client. Nó giới hạn khoảng thời gian giữa các thao tác ghi liên tiếp, không phải tổng thời gian tải file hoặc tổng thời gian một response.

Một client tải file 1 GB trong 10 phút vẫn có thể hoàn tất nếu nó liên tục đọc đủ nhanh để Nginx tiếp tục ghi. Một client ngừng đọc hoặc mạng downstream bị nghẽn đến mức Nginx không ghi được dữ liệu mới trong khoảng timeout có thể bị đóng kết nối.

### Phân biệt send_timeout và proxy_read_timeout

- Backend đang gửi response đều, client không đọc được: xem `send_timeout`.
- Backend không gửi response bytes mới: xem `proxy_read_timeout`.
- Backend gửi đều, Nginx nhận được, client cũng đọc đều: cả hai khoảng idle có thể không vượt timeout dù tổng response rất dài.

Nếu response buffering bật, Nginx có thể tiếp tục đọc upstream vào buffer trong khi client chậm; khi buffer đầy, việc ghi xuống client và đọc upstream có thể bị điều tiết. Vì vậy khi điều tra tải chậm cần xem cả `proxy_buffering`, buffer/temp file, tốc độ client và log upstream.

## 8. client_body_timeout và client_header_timeout: timeout ở phía client

### 8.1. client_body_timeout

~~~nginx
server {
    client_body_timeout 15s;
}
~~~

`client_body_timeout` giới hạn khoảng chờ giữa các lần đọc request body từ client. Nếu client upload một body lớn liên tục, tổng thời gian có thể vượt 15 giây mà không timeout. Nếu client dừng gửi body giữa chừng quá lâu, Nginx có thể đóng request.

Nó có ý nghĩa với:

- Upload tệp lớn.
- Client mạng di động không ổn định.
- Request body được stream.
- Client cố giữ kết nối mở nhưng không gửi dữ liệu tiếp.

Đừng dùng `client_body_timeout` làm giới hạn tổng thời gian upload. Nếu cần giới hạn kích thước body, đó là directive khác:

~~~nginx
client_max_body_size 20m;
~~~

`client_max_body_size` giới hạn **kích thước request body**, không giới hạn tốc độ hoặc thời lượng upload.

### 8.2. client_header_timeout

~~~nginx
server {
    client_header_timeout 10s;
}
~~~

`client_header_timeout` quy định thời gian Nginx chờ client truyền đầy đủ request header. Nếu client không gửi xong header trong khoảng cho phép, Nginx có thể trả 408 Request Time-out.

Đây là bảo vệ ở giai đoạn **nhận request headers**, khác timeout xử lý API ở backend. Nó giúp giảm nguy cơ client giữ connection quá lâu trong lúc gửi header nhỏ giọt (slow-header/slowloris style).

Không nên đặt quá thấp nếu có client qua mạng chậm hoặc proxy hợp lệ; cần đo thực tế và áp dụng ở đúng listener/virtual host.

### 8.3. Tách client timeout khỏi upstream timeout

| Tình huống | Directive cần xem trước |
| --- | --- |
| Client kết nối nhưng gửi header rất chậm | `client_header_timeout` |
| Client gửi body upload, rồi im lặng | `client_body_timeout` |
| Nginx không mở được kết nối tới backend | `proxy_connect_timeout` |
| Nginx không ghi được request tới backend | `proxy_send_timeout` |
| Backend không trả byte response mới | `proxy_read_timeout` |
| Nginx không ghi được response tới client | `send_timeout` |

Một request có thể bị timeout ở nhiều tầng; error log và access log phải được đối chiếu để xác định **ai đóng kết nối trước**.

## 9. keepalive_timeout: kết nối nhàn rỗi giữa các request

Ví dụ:

~~~nginx
http {
    keepalive_timeout 30s;
}
~~~

`keepalive_timeout` trong HTTP core điều khiển thời gian một kết nối client keep-alive được giữ mở **sau khi request/response trước đã hoàn tất**, trong lúc chờ request tiếp theo.

Nó không phải:

- Timeout tổng của một response đang truyền.
- Timeout chờ backend trả headers.
- Giới hạn tuổi thọ bắt buộc của một request SSE đang hoạt động.
- Timeout TCP connect tới upstream.

### So sánh các trạng thái

~~~text
Client TCP connection
    |
    +-- Request 1 đang xử lý ---------> không phải keepalive idle
    |
    +-- Response 1 đang truyền -------> không phải keepalive idle
    |
    +-- Response 1 hoàn tất
    |
    +-- Chờ Request 2 ----------------> keepalive_timeout có ý nghĩa
    |
    +-- Request 2 bắt đầu ------------> idle timer kết thúc
~~~

HTTP keep-alive cho phép nhiều request tuần tự trên một kết nối (HTTP/1.1) hoặc nhiều stream multiplex trên một kết nối HTTP/2. Chi tiết lifecycle HTTP/2 phức tạp hơn mô hình HTTP/1.1 đơn giản; không dùng một timeout idle của connection để suy ra deadline từng stream.

### Đừng nhầm với upstream keepalive cache

Trong Nginx, `keepalive` trong context `upstream` có thể cấu hình cache các kết nối upstream nhàn rỗi để tái sử dụng. Đó là một cơ chế khác với `keepalive_timeout` ở HTTP core điều khiển client-side idle connection. Nếu cấu hình upstream keepalive, phải tuân theo tài liệu đúng phiên bản và các directive liên quan của upstream module; không xem một kết nối upstream đang xử lý response là “idle” chỉ vì backend chưa gửi body.

## 10. Timeout cho retry upstream không phải deadline tổng

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 4s;
}
~~~

Ba directive liên quan retry:

- `proxy_next_upstream` xác định những tình huống Nginx có thể chuyển request sang peer tiếp theo.
- `proxy_next_upstream_tries` giới hạn số lần thử upstream.
- `proxy_next_upstream_timeout` giới hạn khoảng thời gian trong đó request có thể được chuyển sang server tiếp theo.

`proxy_next_upstream_timeout` **không phải** total deadline bao trùm mọi giai đoạn từ lúc client bắt đầu kết nối đến lúc tải xong response. Nó kiểm soát cửa sổ chuyển peer/retry; connect/read/send timeout và việc response đã gửi tới client hay chưa vẫn có ý nghĩa riêng.

Nginx không thể thử backend khác tùy ý sau khi response đã gửi tới client. Retry request có body hoặc thao tác ghi cũng có rủi ro lặp side effect; không bật `non_idempotent` nếu chưa thiết kế idempotency/deduplication.

### Ví dụ tính thời gian đơn giản

Giả sử client gửi GET:

1. Nginx thử backend A, kết nối thất bại.
2. Điều kiện `error` cho phép thử backend B.
3. B trả headers và body trong giới hạn.
4. Response được gửi tới client.

Thời gian thực tế bao gồm những lần thử và thời gian nhận response. `proxy_next_upstream_timeout` chỉ liên quan giai đoạn thử/chuyển peer theo quy tắc module; nó không thay thế deadline toàn bộ API.

## 11. Total deadline nên được thực thi ở đâu?

Nginx HTTP proxy cung cấp nhiều timeout theo giai đoạn, nhưng không có một directive tổng quát duy nhất tương đương “mọi request phải hoàn tất trong đúng 30 giây, tính từ byte đầu tiên của client đến byte cuối cùng tới client” cho mọi kiểu request/streaming.

Nếu hệ thống cần giới hạn tổng thời gian, hãy xác định tầng chịu trách nhiệm:

### 11.1. Client deadline

Client có thể tự đặt thời hạn toàn bộ thao tác. Ví dụ:

~~~bash
curl --max-time 20 https://api.example.com/report
~~~

`--max-time 20` đặt giới hạn tổng thời gian cho transfer của curl. Nó khác `--connect-timeout` vốn tập trung vào giai đoạn thiết lập kết nối. Khi curl hết thời gian, client đóng kết nối; Nginx/backend có thể ghi nhận client abort.

Client timeout không tự bảo đảm backend dừng công việc đã bắt đầu. Backend cần xử lý cancellation/disconnect phù hợp nếu muốn giải phóng truy vấn hoặc tác vụ.

### 11.2. Application deadline

Ứng dụng biết rõ request đang chờ database, gọi dịch vụ thanh toán hay tạo báo cáo. Nó có thể đặt deadline nội bộ cho từng công đoạn và tổng nghiệp vụ.

Ví dụ về logic (không phải API chuẩn chung):

~~~javascript
const deadlineAt = Date.now() + 20000;

function remainingBudgetMs() {
  return Math.max(0, deadlineAt - Date.now());
}

// Trước mỗi thao tác dependency, kiểm tra ngân sách còn lại.
// Truyền timeout/cancellation tới database hoặc HTTP client phù hợp.
~~~

Ứng dụng nên dừng công việc khi hết ngân sách và trả lỗi có ý nghĩa nếu vẫn có thể gửi response. Một header như `X-Request-Deadline` chỉ có tác dụng khi các thành phần đã thống nhất định dạng, trust boundary và cách diễn giải; Nginx không tự hiểu một header tùy ý thành deadline.

### 11.3. Load balancer, CDN và gateway bên ngoài

Một hệ thống có thể có:

~~~text
Browser → CDN → Load Balancer → Nginx → Application → Database
~~~

Mỗi tầng có thể có:

- Idle timeout.
- Hard connection lifetime.
- Timeout chờ response headers.
- Tổng thời gian xử lý hoặc deadline riêng.
- Giới hạn dung lượng request/response.

Một request bị cắt ở CDN sau 60 giây không nhất thiết do Nginx `proxy_read_timeout`. Ngược lại, Nginx có thể trả 504 trước khi LB bên ngoài hết hạn.

**Quy tắc thiết kế:** xác định rõ tầng nào trả lỗi cuối cùng, tầng nào chịu trách nhiệm hủy công việc backend và tầng nào quản lý hard deadline. Tránh cấu hình các deadline mâu thuẫn khiến client đợi lâu hơn thời gian mà backend được phép xử lý.

### 11.4. Total deadline và idle timeout phải phối hợp

| Loại công việc | Idle timeout | Total/hard deadline |
| --- | --- | --- |
| API đọc ngắn | Ngăn backend im lặng vô hạn. | Giới hạn tổng xử lý theo SLO. |
| Upload lớn | Cho phép khoảng nghỉ mạng hợp lý. | Giới hạn tổng upload nếu nghiệp vụ yêu cầu. |
| Download lớn | Cho phép truyền liên tục, xử lý client chậm. | Có thể dùng deadline hoặc giới hạn phiên riêng. |
| SSE | Heartbeat ngắn hơn timeout idle các hop. | Có thể đặt tuổi thọ stream và reconnect policy. |
| WebSocket | Ping/pong/data để tránh idle disconnect. | Có thể yêu cầu reconnect/re-auth sau hard lifetime. |
| gRPC streaming | Giữ dữ liệu/heartbeat theo giao thức và cấu hình gRPC. | Deadline của RPC/client/app, không suy từ HTTP proxy timeout. |

## 12. Kết nối dài: SSE, WebSocket và gRPC

### 12.1. SSE: heartbeat phải truyền được qua mọi hop

SSE giữ HTTP response mở để backend gửi event. Với:

~~~nginx
location = /events {
    proxy_pass http://event_service;
    proxy_buffering off;
    proxy_read_timeout 75s;
}
~~~

Nếu backend gửi event hoặc comment heartbeat mỗi 15 giây, khoảng im lặng đọc upstream thường ngắn hơn 75 giây. Nhưng cần bảo đảm byte heartbeat thật sự được flush và đi qua mọi proxy.

Heartbeat SSE ví dụ:

~~~text
: keepalive

~~~

Đây là comment SSE kết thúc bằng dòng trống. Nó tạo byte response nhưng không tạo event nghiệp vụ. Nếu middleware/backend buffer output hoặc Nginx/CDN khác giữ dữ liệu, heartbeat có thể không đến được hop cần nó.

**`proxy_read_timeout` là idle read timeout, không phải tuổi thọ tổng của stream.** Một stream SSE chạy nhiều giờ vẫn có thể hợp lệ nếu byte đi qua đều và mọi tầng khác cho phép. Nếu muốn giới hạn phiên 1 giờ, phải có hard lifetime/reconnect policy riêng.

### 12.2. WebSocket: ping frame và timeout upstream

Ví dụ location WebSocket:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";

    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
}
~~~

Đây là ví dụ tối giản; trong hệ thống hỗ trợ cả HTTP thường và WebSocket, thường dùng `map` để gán `Connection` phù hợp thay vì luôn gửi `upgrade`.

Sau khi upgrade, kết nối được tunnel. `proxy_read_timeout` có thể đóng tunnel nếu backend không truyền dữ liệu trong khoảng thời gian cấu hình. Backend có thể gửi WebSocket ping frames định kỳ; Nginx không tự tạo ping ứng dụng thay cho backend.

TCP keepalive là cơ chế ở tầng TCP và không thay thế hoàn toàn ping/pong của WebSocket. Ping frame cần được xử lý đúng ở các tầng proxy và client/server; mọi hard lifetime bên ngoài vẫn có thể cắt kết nối.

### 12.3. gRPC có directive riêng

Với Nginx gRPC module và `grpc_pass`, các directive như:

~~~nginx
grpc_connect_timeout 5s;
grpc_send_timeout 30s;
grpc_read_timeout 60s;
~~~

điều khiển các giai đoạn tương ứng theo semantics của gRPC proxy module. Không mặc định các directive `proxy_*` trong HTTP proxy áp dụng cho location `grpc_pass`. Cần đọc tài liệu đúng phiên bản/module, đặc biệt khi xử lý streaming RPC và deadline của client.

HTTP/2 PING, TCP keepalive, gRPC message và application heartbeat là những cơ chế khác nhau. Đừng giả định một gói PING ở connection layer luôn reset mọi idle timeout của HTTP body/proxy.

## 13. Timeout, buffering và dữ liệu truyền dở

### 13.1. Request buffering

~~~nginx
proxy_request_buffering on;
~~~

Khi bật, Nginx thường đọc request body trước khi gửi body tới upstream. Điều này có thể hỗ trợ retry trong một số tình huống vì body đã được lưu lại, nhưng **không bảo đảm retry an toàn nghiệp vụ** nếu backend đã thực hiện side effect.

Khi tắt:

~~~nginx
proxy_request_buffering off;
~~~

request body được chuyển tiếp trong khi đọc. Sau khi Nginx đã gửi một phần body tới upstream, không thể giả định nó có thể phát lại toàn bộ body cho peer khác. Upload stream có thể kéo dài nhưng vẫn chịu các idle timeout tương ứng.

### 13.2. Response buffering

~~~nginx
proxy_buffering off;
~~~

Với streaming, tắt response buffering có thể giúp client nhận dữ liệu sớm hơn. Nó cũng làm lộ rõ hành vi response body bị cắt khi upstream ngừng gửi quá lâu.

Nếu response headers 200 đã được gửi, rồi upstream read timeout trong lúc body đang truyền, client có thể thấy **200 nhưng body không đầy đủ**. Không thể biến status thành 504 sau khi status 200 đã được phát.

Khi buffering bật, Nginx có thể giữ response trong buffer hoặc temporary file trước khi gửi tới client. Điều này thay đổi timing và lượng dữ liệu đã tới client khi lỗi xảy ra, nhưng không biến một idle timeout thành total deadline.

### 13.3. Upload chậm và backend xử lý lâu là hai khoảng chờ khác nhau

~~~text
Client --(upload body)--> Nginx --(send request)--> Backend
                                                   |
                                                   +-- xử lý nghiệp vụ
                                                   |
Backend --(response)--> Nginx --(response)-------> Client
~~~

- Client ngừng gửi body: xem `client_body_timeout`.
- Nginx không ghi được body tới backend: xem `proxy_send_timeout`.
- Backend đã nhận request nhưng im lặng trước headers: xem `proxy_read_timeout`.
- Client không nhận response đủ nhanh: xem `send_timeout` và timeout của các hop ngoài.

Không tăng cả bốn timeout lên cùng một giá trị lớn để “chắc chắn không lỗi”; hãy xác định **đúng chiều và đúng giai đoạn**.

## 14. Cấu hình mẫu cho API ngắn và stream dài

### 14.1. API thông thường có thời gian xử lý hữu hạn

~~~nginx
upstream api_pool {
    server 10.0.2.21:3000;
    server 10.0.2.22:3000;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 20s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 3s;
    }
}
~~~

Các số chỉ minh họa cho một API có response tương đối ngắn; phải thay bằng SLO và latency thực. `proxy_read_timeout 20s` có nghĩa Nginx không muốn chờ upstream im lặng quá lâu giữa các lần đọc, **không phải** API có deadline chính xác 20 giây.

Total deadline nghiệp vụ cần được thực thi ở ứng dụng/gateway/client theo hợp đồng hệ thống. Nếu API có POST tạo giao dịch, retry cần idempotency và deduplication.

### 14.2. Endpoint SSE có heartbeat

~~~nginx
location = /events {
    proxy_pass http://event_service;

    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_cache off;
    gzip off;

    proxy_read_timeout 75s;
    send_timeout 75s;
}
~~~

Backend nên gửi heartbeat thực tế với chu kỳ ngắn hơn timeout idle ngắn nhất của các tầng. `send_timeout` bảo vệ chặng gửi tới client; nếu browser không đọc response đủ lâu, Nginx vẫn có thể đóng kết nối.

### 14.3. Download lớn tới client chậm

~~~nginx
location /downloads/ {
    proxy_pass http://file_service;

    proxy_connect_timeout 5s;
    proxy_read_timeout 60s;
    send_timeout 30s;

    proxy_buffering on;
}
~~~

`proxy_read_timeout` kiểm soát khoảng im lặng upstream; `send_timeout` kiểm soát khoảng Nginx không ghi được tới client. Một client đọc chậm có thể làm buffer đầy, gây backpressure và ảnh hưởng việc đọc upstream. Nếu cần total download deadline, đặt ở tầng có khả năng quản lý phiên/transfer hoặc ứng dụng.

### 14.4. Upload với giới hạn kích thước và timeout idle

~~~nginx
location /upload/ {
    client_max_body_size 100m;
    client_body_timeout 30s;

    proxy_request_buffering on;
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 60s;

    proxy_pass http://upload_service;
}
~~~

`client_max_body_size` giới hạn kích thước, `client_body_timeout` bảo vệ khỏi client ngừng gửi body quá lâu, `proxy_send_timeout` bảo vệ việc ghi request tới upstream và `proxy_read_timeout` kiểm soát thời gian chờ response. Không directive nào trong ví dụ tự tạo tổng deadline upload 2 phút.

## 15. Quan sát thời gian request và upstream trong log

Nginx có thể ghi thời gian bằng log format:

~~~nginx
log_format timeout_trace
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';

server {
    listen 8080;
    server_name timeout.lab.test;

    access_log /var/log/nginx/timeout-trace.log timeout_trace;
    error_log /var/log/nginx/timeout-error.log warn;

    location / {
        proxy_pass http://127.0.0.1:19081;
    }
}
~~~

Ý nghĩa:

| Biến | Dùng để hiểu | Không nên diễn giải thành |
| --- | --- | --- |
| `$request_time` | Thời gian xử lý request từ lúc Nginx đọc byte đầu tiên từ client tới khi ghi log sau khi xử lý/gửi response. | Timeout hoặc deadline tổng mà Nginx tự áp dụng. |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream. | Thời gian backend xử lý nghiệp vụ. |
| `$upstream_header_time` | Thời gian đến khi nhận response headers upstream. | Thời gian tải xong toàn bộ body. |
| `$upstream_response_time` | Thời gian phản hồi upstream theo cách đo của module. | Chỉ riêng thời gian CPU xử lý ở backend. |
| `$upstream_addr` | Địa chỉ peer upstream được liên hệ. | Một giá trị luôn duy nhất nếu có retry. |
| `$upstream_status` | Status từ các lần thử upstream nếu có. | Nguồn lỗi đã được xác định chỉ từ status. |

Với SSE/WebSocket hoặc response dài, access log thường chỉ xuất hiện **khi request kết thúc**. `$request_time` có thể lớn vì connection sống lâu, không có nghĩa người dùng phải đợi từng ấy thời gian mới nhận byte đầu tiên.

Để đo latency thực, cần timestamp ở backend/client, trace ID và metrics cho thời gian đến byte đầu (TTFB), thời gian giữa các event/chunk và thời gian hoàn tất. Access log request-level không thay thế telemetry theo từng event.

### Ví dụ đọc log

~~~text
request="GET /api/report HTTP/1.1" status=200 request_time=42.010
upstream_addr="10.0.2.21:3000" upstream_status="200"
connect_time="0.001" header_time="1.205" response_time="42.008"
~~~

Có thể hiểu Nginx thiết lập kết nối nhanh, nhận headers sau khoảng 1,2 giây và toàn bộ response upstream kéo dài khoảng 42 giây. Điều đó **không chứng minh timeout 20 giây đã bị bỏ qua** nếu `proxy_read_timeout` là 20 giây, vì upstream có thể gửi dữ liệu thường xuyên hơn mỗi khoảng 20 giây.

Ngược lại:

~~~text
status=504 request_time=20.003
upstream_addr="10.0.2.21:3000"
upstream_status="504"
~~~

Cần xem error log để biết Nginx timeout trước headers hay một gateway/backend phía sau thực sự trả 504. Không suy luận nguồn lỗi chỉ từ hai số 504.

## 16. Lab: một response dài hơn proxy_read_timeout nhưng vẫn thành công

Lab dùng một backend Node.js tạo ba kiểu response:

- `/lab/slow-headers`: chờ lâu trước khi gửi response headers.
- `/lab/slow-body`: gửi nhiều chunk đều đặn, tổng thời gian lớn hơn `proxy_read_timeout`.
- `/lab/idle-body`: gửi headers và một chunk, rồi im lặng quá lâu trước chunk kế tiếp.

Một Nginx trên loopback proxy tới backend. Mục tiêu là so sánh **khoảng nghỉ giữa các lần đọc** với **tổng thời gian**.

**Điều kiện:** Node.js và Nginx có trên máy lab; cổng 19081 và 18080 chưa bị chiếm; có quyền tạo file lab riêng và sửa/reload cấu hình Nginx trên máy thử. Các lệnh dưới đây là hướng dẫn cho người học; bài học này không tạo file thực hành ngoài hai tệp Markdown/YAML được giao.

### 16.1. Backend Node.js

Tạo `timeout-demo.js` trong thư mục thực hành:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/lab/quick") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("quick-response\n");
    return;
  }

  if (url.pathname === "/lab/slow-headers") {
    // Chờ 8 giây mới gửi response headers.
    const timer = setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "Content-Type": "text/plain" });
        res.end("headers-arrived-after-8-seconds\n");
      }
    }, 8000);

    res.on("close", () => clearTimeout(timer));
    return;
  }

  if (url.pathname === "/lab/slow-body") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("stream-start\n");

    let count = 0;
    const timer = setInterval(() => {
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }

      count += 1;
      res.write("chunk-" + count + " at " + new Date().toISOString() + "\n");

      if (count === 6) {
        clearInterval(timer);
        res.end("stream-complete\n");
      }
    }, 2000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  if (url.pathname === "/lab/idle-body") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("first-chunk\n");

    // Khoảng nghỉ 8 giây lớn hơn proxy_read_timeout 5 giây.
    const timer = setTimeout(() => {
      if (!res.destroyed) res.end("second-chunk\n");
    }, 8000);

    res.on("close", () => clearTimeout(timer));
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not-found\n");
});

server.listen(19081, "127.0.0.1", () => {
  console.log("Timeout lab backend on 127.0.0.1:19081");
});
~~~

Chạy:

~~~bash
node timeout-demo.js
~~~

Backend chỉ dùng cho lab loopback, không có authentication, quota, hardening hay cơ chế production. Khi Nginx đóng kết nối do timeout, Node sẽ nhận lifecycle close phù hợp với trạng thái socket và cleanup timer.

### 16.2. Nginx reverse proxy lab

Đặt cấu hình sau trong file được `http` include:

~~~nginx
log_format timeout_lab
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_header="$upstream_header_time" '
    'upstream_response="$upstream_response_time"';

server {
    listen 127.0.0.1:18080;
    server_name timeout.lab.test;

    access_log /var/log/nginx/timeout-lab-access.log timeout_lab;
    error_log  /var/log/nginx/timeout-lab-error.log info;

    location /lab/ {
        proxy_pass http://127.0.0.1:19081;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 5s;

        # Để nhìn thấy chunk đầu trước khi upstream im lặng.
        proxy_buffering off;
        gzip off;
    }
}
~~~

Tệp phải được include trong `http` context; không lồng thêm `http { ... }` nếu đã nằm trong một include của HTTP block. Các timeout 2/5 giây chỉ dùng để tái hiện lỗi, không phải khuyến nghị production.

### 16.3. Kiểm tra cấu hình và listener

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Chỉ reload nếu `nginx -t` thành công. Nếu Nginx chưa chạy, dùng quy trình start; nếu chạy trong container không có systemd, dùng cơ chế quản lý tương ứng. Xác nhận Nginx lắng nghe `127.0.0.1:18080` và Node lắng nghe `127.0.0.1:19081`.

### 16.4. Thử endpoint nhanh

~~~bash
curl -i --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/quick
~~~

Kỳ vọng 200 và `quick-response`. Đây là phép thử đối chứng để xác nhận virtual host, location, kết nối upstream và backend đều hoạt động.

### 16.5. Thử chờ headers quá lâu

~~~bash
curl -i --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/slow-headers
~~~

Node chờ 8 giây trước khi gửi headers, trong khi `proxy_read_timeout` là 5 giây. Nginx thường trả **504 Gateway Timeout** vì chưa nhận được response headers trong khoảng chờ cho phép. Error log có thể ghi `upstream timed out ... while reading response header from upstream`.

Tổng thời gian chưa đến 8 giây nhưng idle gap đã vượt 5 giây; đây là timeout theo khoảng im lặng.

### 16.6. Thử response tổng cộng 12 giây nhưng không timeout

~~~bash
curl -i -N --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/slow-body
~~~

Backend gửi chunk đầu, sau đó gửi 6 chunk cách nhau 2 giây. Tổng response kéo dài hơn 12 giây, trong khi `proxy_read_timeout` chỉ 5 giây.

Kỳ vọng:

- Client nhận HTTP 200.
- Các chunk đến cách nhau khoảng 2 giây.
- Response hoàn tất sau thời gian dài hơn 5 giây.
- Nginx không timeout vì các lần đọc upstream tiếp tục có dữ liệu trước khi khoảng idle 5 giây kết thúc.

**Đây là phép thử chứng minh trực tiếp** `proxy_read_timeout` không phải total deadline.

### 16.7. Thử client tự đặt total deadline ngắn hơn

~~~bash
curl -i -N --max-time 6 \
  --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/slow-body
~~~

Lần này client curl đặt **total transfer deadline 6 giây**. Mặc dù upstream gửi chunk đều đặn và Nginx chưa vượt `proxy_read_timeout 5s` giữa các lần đọc, curl vẫn chủ động dừng khi tổng transfer chạm giới hạn của nó.

Client có thể nhận response 200 và một phần body rồi báo lỗi timeout phía curl. Nginx/backend có thể quan sát client đóng kết nối; log access Nginx thường được ghi sau khi request kết thúc.

**Phân biệt:** timeout trong lệnh curl là deadline của client, không phải Nginx tự áp dụng total request deadline.

### 16.8. Thử idle giữa response body

~~~bash
curl -i -N --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/idle-body
~~~

Backend gửi headers + `first-chunk` rồi im lặng 8 giây. Vì `proxy_buffering off`, client có thể nhìn thấy status 200 và chunk đầu. Sau 5 giây không đọc được dữ liệu mới, Nginx có thể đóng kết nối trước khi backend gửi `second-chunk`.

Kết quả thường là **200 với body không đầy đủ**, hoặc curl báo lỗi truyền tùy framing/version. Không mong Nginx đổi response 200 thành 504 sau khi headers đã gửi.

### 16.9. Đối chiếu log sau khi các request kết thúc

~~~bash
sudo tail -n 80 /var/log/nginx/timeout-lab-access.log
sudo tail -n 80 /var/log/nginx/timeout-lab-error.log
~~~

Dùng `$request_time` để thấy thời lượng thực tế; dùng `$upstream_header_time` để biết thời gian đến headers; dùng `$upstream_response_time` và error log để xác định giai đoạn kết thúc.

Log của `slow-body` có thể có `request_time` trên 5 giây mà không lỗi; log của `slow-headers` có thể gần 5 giây rồi 504; log `idle-body` có thể cho biết request 200 kết thúc sau khi body bị cắt. Giá trị chính xác phụ thuộc scheduler, thời điểm đọc/ghi và phiên bản.

### 16.10. Khôi phục và dọn lab

Sau khi thực hành:

- Bỏ server block thử nghiệm khỏi cấu hình được include.
- Chạy `nginx -t` và reload đúng instance.
- Dừng Node lab.
- Xóa certificate/log/file lab nếu không còn cần, theo chính sách máy thử.
- Xác nhận không còn listener loopback thử nghiệm nếu đã dừng.

Không để timeout 5 giây trong một location production chỉ vì lab chạy được.

## 17. Kiểm tra upload và client chậm

Lab chính tập trung vào upstream response để chứng minh idle timeout, nhưng các chiều khác cũng cần được thử nghiệm.

### 17.1. Client upload chậm

Cấu hình:

~~~nginx
location /upload/ {
    client_body_timeout 5s;
    proxy_request_buffering on;

    proxy_connect_timeout 2s;
    proxy_send_timeout 5s;

    proxy_pass http://upload_api;
}
~~~

Nếu client gửi body thành nhiều đợt, mỗi đợt cách nhau dưới 5 giây, tổng upload có thể dài hơn 5 giây mà không vi phạm idle timeout. Nếu client ngừng gửi giữa chừng quá 5 giây, Nginx có thể đóng request.

Có thể tạo file thử và dùng công cụ giới hạn tốc độ upload, nhưng **giới hạn tốc độ trung bình không giống một khoảng im lặng**. Muốn tái hiện chính xác cần client test có thể gửi một phần body, tạm dừng quá ngưỡng rồi gửi tiếp; không dùng một lệnh `curl --limit-rate` làm bằng chứng rằng client_body_timeout đã được kích hoạt.

### 17.2. Upstream không đọc request body

Nếu backend ngừng đọc request body, Nginx có thể bị backpressure khi ghi body tới socket upstream. Khi khoảng giữa các lần ghi vượt `proxy_send_timeout`, request có thể thất bại. Cần kiểm thử với body đủ lớn để lấp buffer và backend test được thiết kế không đọc; một request nhỏ thường không tái hiện được vì dữ liệu nằm trong kernel socket buffer.

### 17.3. Client không đọc response

`send_timeout` có thể đóng connection nếu Nginx không ghi được response tới client trong khoảng quy định. Để tái hiện, cần client nhận chậm hoặc ngừng đọc response đủ lâu, đồng thời response đủ lớn để backpressure tới Nginx. Một response 20 byte trên loopback thường hoàn tất ngay, nên không chứng minh được hành vi này.

**Không dùng ping hoặc kiểm tra TCP connect đơn thuần để đánh giá tốc độ đọc response của client.** Đây là vấn đề luồng dữ liệu downstream.

## 18. Chẩn đoán theo triệu chứng

| Triệu chứng | Timeout/lớp nên xem | Phép kiểm tra |
| --- | --- | --- |
| Nginx trả 504 sau khi backend im lặng trước headers | `proxy_read_timeout` | Error log có `while reading response header`, backend trace. |
| Response 200 bắt đầu rồi bị cắt | `proxy_read_timeout` trong body hoặc upstream reset | Xem byte cuối, buffering, error log, client output. |
| Request upload bị đóng khi client tạm dừng | `client_body_timeout` | Thời điểm client gửi body, cấu hình body timeout. |
| Backend nhận request body không đầy đủ hoặc Nginx ghi upstream timeout | `proxy_send_timeout` | Backend read behavior, socket/backpressure, request buffering. |
| Nginx không kết nối được backend | `proxy_connect_timeout` | TCP route, port, refusal vs timeout, DNS. |
| Client tải file chậm rồi bị đóng | `send_timeout` hoặc timeout ở LB/client | Client receive rate, downstream socket, response size. |
| API chạy 90 giây nhưng `proxy_read_timeout` là 30s vẫn thành công | Có thể hoàn toàn đúng nếu dữ liệu được gửi đều | Đo khoảng giữa byte/chunk, không chỉ tổng thời gian. |
| Request chết đúng 60 giây dù backend vẫn gửi dữ liệu | Có thể là hard lifetime/idle timeout ở LB/CDN/client khác | So log theo từng hop và mốc kết nối. |
| SSE/WebSocket bị ngắt khi không có event | Idle timeout của một trong các hop | Heartbeat thật, buffering, timeout ngắn nhất. |
| Client curl dừng sau 6 giây, Nginx timeout là 30s | Client total deadline | Kiểm tra `curl --max-time` và client logs. |
| Request bị cắt sau reload Nginx | Worker shutdown/drain policy | Graceful reload, long-lived connections, worker shutdown timeout. |
| Log `$request_time` rất lớn | Chỉ biết request sống lâu | Tách TTFB, thời gian giữa chunks, upstream timings và client send. |

### 18.1. Phân biệt lỗi trước và sau response headers

| Error log/tình huống | Response client có thể thấy | Vì sao |
| --- | --- | --- |
| Timeout khi connect hoặc đọc headers, chưa có response gửi client | Thường 502/504 nếu không retry được | Nginx có thể tạo response lỗi mới. |
| Upstream trả HTTP 503 hợp lệ | 503 từ upstream, trừ khi có intercept/retry | Nginx đã nhận status line hợp lệ. |
| Timeout sau khi gửi response headers/body | Status đã gửi (ví dụ 200), body có thể thiếu | Không thể thay status giữa một HTTP response. |
| Client đóng connection trước khi response xong | Có thể access log 499 | Client abort, không nhất thiết upstream timeout. |

### 18.2. 499 không tự động là lỗi upstream

Nginx có thể ghi `499` khi client đóng request trước khi Nginx hoàn tất response. Với SSE hoặc WebSocket, người dùng đóng tab có thể là hành vi bình thường. Với API ngắn, 499 có thể cho thấy timeout ở browser, SDK hoặc LB trước Nginx.

Cần kết hợp:

- `$request_time`.
- `$upstream_addr` và `$upstream_status`.
- Log client/LB/CDN.
- Backend disconnect/cancellation logs.
- Tần suất reconnect và số kết nối đang mở.

Không đổi `proxy_read_timeout` chỉ vì thấy 499 nếu client là thành phần đóng kết nối trước.

## 19. Graceful reload và kết nối dài

Khi reload Nginx, master process có thể khởi tạo worker mới với cấu hình mới, còn worker cũ đi vào quá trình graceful shutdown. Những kết nối đang mở như SSE, WebSocket, long polling hoặc download lớn có thể khiến worker cũ tồn tại lâu hơn request thông thường.

`worker_shutdown_timeout` có thể giới hạn thời gian worker cũ được phép graceful shutdown trước khi Nginx cố đóng các kết nối còn lại (nếu directive/phiên bản và context phù hợp). Nó **không phải total timeout áp dụng cho mọi request trong hoạt động bình thường**.

Một kế hoạch deployment cần xét:

1. Client có tự reconnect hay không?
2. SSE có `Last-Event-ID` và replay/snapshot không?
3. WebSocket có reconnect/re-auth và phục hồi session không?
4. gRPC client có retry/resume theo semantics của RPC không?
5. Backend có thể drain connection mới và kết thúc connection cũ không?
6. Hard shutdown timeout có thể làm gián đoạn stream nào?
7. Nginx mới đã có route, certificate và upstream sẵn sàng chưa?

Đừng đặt `worker_shutdown_timeout` quá thấp nếu dịch vụ có kết nối dài và không có cơ chế phục hồi; cũng đừng để worker cũ sống vô hạn mà không theo dõi tài nguyên.

## 20. Nguyên tắc thiết kế timeout nhất quán

### 20.1. Bắt đầu từ mục tiêu nghiệp vụ

Hãy xác định:

- API phải phản hồi trong bao lâu để client còn hữu ích?
- Backend có được phép xử lý lâu hơn nếu vẫn có tiến triển?
- Upload/download có kích thước và tốc độ dự kiến nào?
- Stream có thể idle bao lâu khi không có event?
- Client và các LB bên ngoài có hard deadline/idle timeout nào?
- Khi timeout, công việc backend có thể được hủy an toàn không?

Sau đó mới chọn timeout từng giai đoạn.

### 20.2. Ví dụ một request API hữu hạn

Một thiết kế minh họa:

~~~text
Application processing deadline:       18s
Nginx proxy_read_timeout (idle):         22s
External load balancer total deadline:  25s
Client total deadline:                  28s
~~~

Các số này **chỉ là ví dụ**. Ý tưởng là ứng dụng có thể tự dừng và trả kết quả trước khi tầng ngoài hết thời gian; Nginx có idle timeout đủ để không cắt một response hợp lệ chỉ vì backend có một khoảng pause ngắn; client cho thời gian nhận lỗi/kết quả cuối.

Nếu backend phát byte định kỳ trong 2 phút, `proxy_read_timeout 22s` vẫn có thể cho phép stream tồn tại quá 22s. Nếu cần hard deadline 18s, ứng dụng/gateway phải thực thi nó; không suy từ chuỗi số trong bảng rằng Nginx tự giới hạn tổng 22s.

### 20.3. Ví dụ một stream dài

~~~text
Heartbeat interval:                    15s
Nginx proxy_read_timeout:               60s
External proxy idle timeout:            90s
Client idle policy:                     phù hợp stream
Stream hard lifetime:                   4h (do ứng dụng quản lý)
~~~

Heartbeat nên ngắn hơn rõ rệt idle timeout ngắn nhất của các hop và phải thực sự đi qua mạng. Hard lifetime 4 giờ là một policy riêng; khi hết hạn, ứng dụng có thể đóng stream có chủ đích và client reconnect.

### 20.4. Tránh retry storm

Khi upstream quá tải, đặt timeout quá lớn có thể giữ nhiều request cùng lúc; đặt retry quá rộng có thể nhân số request tới những backend còn sống. Một request thử A, B rồi C tiêu thụ thêm connection và công suất.

Các biện pháp:

- Giới hạn `proxy_next_upstream_tries`.
- Chọn `proxy_next_upstream_timeout` phù hợp cửa sổ retry.
- Không retry mọi status 5xx/429 một cách mù quáng.
- Dùng deadline/cancellation ở ứng dụng và client.
- Có rate limiting/backpressure và capacity planning.
- Theo dõi active connections, queue, response time và retry count.
- Giữ idempotency cho thao tác ghi.

### 20.5. Timeout nhỏ không đồng nghĩa hệ thống phản hồi nhanh

Một timeout 1 giây có thể tạo nhiều lỗi 504 trong khi backend bình thường cần 1,5 giây. Một timeout 10 phút có thể che một dependency treo và giữ tài nguyên lâu. Chọn timeout từ phân phối latency, SLO, mạng và yêu cầu nghiệp vụ; kiểm tra p95/p99 và hành vi tải cao thay vì lấy một con số tùy ý.

## 21. Checklist trước khi thay timeout

1. Xác định request bị timeout ở **client → Nginx**, **Nginx → upstream** hay **Nginx → client**.
2. Xác định directive tương ứng: header/body/connect/send/read/send-to-client.
3. Phân biệt khoảng im lặng giữa I/O với tổng thời gian/hard lifetime.
4. Kiểm tra buffering của request và response; streaming có thể thay đổi thời điểm I/O.
5. Đối chiếu log error theo giai đoạn, `$request_time` và các biến `$upstream_*`.
6. Xác định timeout của client, CDN, LB, ingress, service mesh và ứng dụng.
7. Với SSE/WebSocket/gRPC, thiết kế heartbeat và reconnect/replay đúng giao thức.
8. Với upload/download lớn, kiểm tra kích thước, tốc độ, backpressure và temporary files.
9. Chọn deadline ở tầng hiểu được công việc; không dùng idle timeout thay total deadline.
10. Đánh giá tác động tới connection count, memory, worker, backend concurrency và retry storm.
11. Thử các trường hợp nhanh, chậm có tiến triển, im lặng trước headers, im lặng giữa body và client abort.
12. Chạy `nginx -t` trước reload, kiểm thử trên môi trường phù hợp và theo dõi sau triển khai.

~~~mermaid
flowchart TD
    A["Request bị kéo dài hoặc bị cắt"] --> B{"Ai đang chờ dữ liệu?"}
    B -->|"Nginx chờ client"| C["client_header_timeout /\nclient_body_timeout"]
    B -->|"Nginx chờ upstream"| D{"Đang ở giai đoạn nào?"}
    B -->|"Nginx gửi cho client"| E["send_timeout"]
    D -->|"Kết nối"| F["proxy_connect_timeout"]
    D -->|"Ghi request"| G["proxy_send_timeout"]
    D -->|"Đọc response"| H["proxy_read_timeout"]
    C --> I["Đo khoảng im lặng và buffering"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Cần giới hạn tổng thời gian?"}
    J -->|"Có"| K["Application / client / gateway deadline"]
    J -->|"Không"| L["Chọn idle timeout và heartbeat phù hợp"]
~~~

## 22. Câu hỏi tự kiểm tra

**Câu 1.** `proxy_read_timeout 30s` có bắt buộc response phải kết thúc trong 30 giây không?

**Câu 2.** Backend gửi một chunk mỗi 10 giây trong 2 phút, `proxy_read_timeout` là 30 giây. Vì sao request có thể hoàn tất?

**Câu 3.** Backend gửi headers + chunk đầu, rồi im lặng 40 giây với `proxy_read_timeout 30s`. Vì sao client có thể thấy 200 với body bị cắt thay vì 504?

**Câu 4.** `proxy_connect_timeout` đo giai đoạn nào? Nó có giới hạn thời gian backend chạy SQL sau khi kết nối thành công không?

**Câu 5.** `proxy_send_timeout` có nghĩa upload toàn bộ body phải hoàn tất trong đúng giá trị cấu hình không?

**Câu 6.** Client ngừng gửi request body giữa chừng. Nên xem directive nào?

**Câu 7.** Nginx nhận response đều từ backend nhưng client không đọc dữ liệu. Nên xem timeout nào?

**Câu 8.** `keepalive_timeout` có đóng một SSE response đang hoạt động sau đúng giá trị cấu hình không?

**Câu 9.** `proxy_next_upstream_timeout` có phải deadline tổng của request không?

**Câu 10.** `curl --max-time 6` khác `proxy_read_timeout 6s` thế nào?

**Câu 11.** Vì sao `client_max_body_size` không giải quyết client upload quá chậm?

**Câu 12.** Tắt `proxy_request_buffering` có thể ảnh hưởng retry upload ra sao?

**Câu 13.** Tại sao TCP keepalive không thay thế heartbeat SSE/WebSocket?

**Câu 14.** Một request log `$request_time=120s` và `proxy_read_timeout=30s`. Có thể kết luận Nginx cấu hình sai không?

**Câu 15.** Vì sao access log SSE thường chỉ xuất hiện khi stream kết thúc?

**Câu 16.** Khi client hết total deadline và đóng socket, backend có chắc chắn tự hủy truy vấn database không?

**Câu 17.** Vì sao một timeout rất lớn có thể làm sự cố quá tải nghiêm trọng hơn?

**Câu 18.** Với API cần deadline nghiệp vụ 20 giây, nên thực thi deadline ở tầng nào?

### Đáp án tham khảo

1. Không. Đây là khoảng thời gian chờ giữa các thao tác đọc liên tiếp từ upstream.
2. Khoảng nghỉ 10 giây nhỏ hơn 30 giây, nên không vi phạm idle read timeout dù tổng response dài 2 phút.
3. Nginx đã gửi status/headers 200 rồi; khi upstream im lặng quá lâu, body có thể bị cắt nhưng status không thể đổi giữa response.
4. Thiết lập kết nối tới upstream; không giới hạn thời gian xử lý nghiệp vụ sau khi đã kết nối.
5. Không. Nó đo khoảng chờ giữa các lần ghi request tới upstream, không phải tổng thời gian upload.
6. `client_body_timeout`, vì Nginx đang chờ body từ client.
7. `send_timeout`, cùng với backpressure, buffer và tốc độ đọc client.
8. Không. Nó chủ yếu áp dụng cho client keep-alive connection nhàn rỗi giữa các request.
9. Không. Nó giới hạn cửa sổ chuyển request sang peer khác, không bao trùm toàn bộ request.
10. `curl --max-time` giới hạn tổng transfer phía client; `proxy_read_timeout` giới hạn khoảng im lặng giữa các lần đọc upstream tại Nginx.
11. `client_max_body_size` giới hạn dung lượng, không giới hạn thời gian/tốc độ truyền.
12. Khi body đã stream một phần tới upstream, Nginx không thể giả định có thể phát lại đầy đủ body cho peer khác.
13. TCP keepalive ở tầng mạng không thay thế byte heartbeat/ping ở tầng ứng dụng mà proxy đang chờ.
14. Không. Upstream có thể gửi dữ liệu thường xuyên hơn mỗi 30 giây nên tổng thời gian 120 giây vẫn hợp lệ.
15. Request vẫn đang mở; Nginx thường ghi access log khi request kết thúc.
16. Không. Backend cần xử lý cancellation/disconnect và hủy dependency work phù hợp.
17. Nhiều request treo giữ connection, memory và worker/backend capacity, làm hàng đợi và quá tải tăng.
18. Ở ứng dụng hoặc gateway/client có khả năng hiểu deadline nghiệp vụ; Nginx vẫn dùng idle timeout để bảo vệ các chặng I/O.

**Kết luận:** trước khi tăng timeout, hãy xác định Nginx đang **chờ ai, ở chiều nào và tại giai đoạn I/O nào**. `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, `client_body_timeout` và `send_timeout` chủ yếu bảo vệ khoảng chờ I/O; `keepalive_timeout` xử lý kết nối client nhàn rỗi; `proxy_next_upstream_timeout` giới hạn cửa sổ retry. Nếu yêu cầu là “toàn bộ nghiệp vụ phải hoàn tất trong N giây”, hãy thực thi deadline ở ứng dụng/client/gateway phù hợp, rồi phối hợp idle timeout, heartbeat, buffering, retry và logging để hệ thống vừa phát hiện kết nối treo vừa phục vụ được các request dài hợp lệ.
