# Client chậm, upstream chậm và cách kết nối bị giữ lâu

## 1. Vì sao một request có thể giữ kết nối rất lâu?

Khi Nginx làm reverse proxy, một request thường đi qua ít nhất hai kết nối mạng độc lập:

```text
Client
  │
  │ Kết nối A: client ──> Nginx
  ▼
Nginx reverse proxy
  │
  │ Kết nối B: Nginx ──> upstream/backend
  ▼
Ứng dụng
```

Một request có thể chậm ở nhiều giai đoạn khác nhau:

- Client gửi request line hoặc header quá chậm.
- Client upload body chậm, ngắt quãng hoặc không gửi hết.
- Nginx chờ kết nối TCP/TLS tới backend.
- Backend nhận request nhưng xử lý lâu mới trả response.
- Backend gửi response theo từng phần, có khoảng im lặng dài.
- Client tải response chậm, khiến Nginx khó ghi dữ liệu xuống socket.
- Kết nối keep-alive hoặc WebSocket được giữ mở trong thời gian dài.

Nếu dùng một timeout chung cho tất cả tình huống, hệ thống có thể đóng nhầm kết nối hợp lệ hoặc giữ tài nguyên quá lâu trước một client/backend không phản hồi.

Bài thuộc chương **Kết nối và timeout** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Trọng tâm bài này là phân biệt **client chậm**, **upstream chậm** và **kết nối dài hạn**, sau đó chọn directive đúng cho từng chặng. Timeout là một phần của thiết kế tài nguyên, độ trễ và trải nghiệm người dùng, không đơn thuần là tăng số giây để hết lỗi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt timeout đọc request từ client, gửi response về client và giao tiếp với upstream.
2. Giải thích đúng ý nghĩa của `client_header_timeout`, `client_body_timeout`, `send_timeout`, `keepalive_timeout`.
3. Phân biệt `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout`.
4. Hiểu vì sao nhiều timeout đo khoảng thời gian **giữa các thao tác I/O**, không phải deadline tổng cho toàn request.
5. Phân biệt buffering request, buffering response, keep-alive và kết nối streaming.
6. Thiết kế timeout cho API thông thường, upload, SSE, WebSocket và gRPC.
7. Ước lượng tác động của kết nối dài đến worker connections, file descriptor và backend.
8. Kiểm thử tình huống backend phản hồi chậm bằng Nginx, `curl` và log.

## 2. Một request có nhiều giai đoạn và nhiều đồng hồ

Request HTTP qua reverse proxy không phải một thao tác duy nhất. Nginx nhận kết nối client, đọc request line/header, đọc body nếu có, chọn location, thiết lập kết nối upstream, gửi request, đọc response rồi ghi response về client.

```text
Client                    Nginx                         Upstream
  │                         │                               │
  ├── TCP/TLS connect ─────>│                               │
  ├── Request line/header ─>│                               │
  ├── Request body ────────>│                               │
  │                         ├── TCP/TLS connect ───────────>│
  │                         ├── Send request/body ─────────>│
  │                         │                               ├─ xử lý
  │                         │<── Response headers/body ─────┤
  │<── Response headers/body┤                               │
  │                         │                               │
```

Timeout ở mỗi giai đoạn có nhiệm vụ riêng:

| Giai đoạn | Timeout tiêu biểu | Đồng hồ theo dõi |
|---|---|---|
| Đọc request header từ client | `client_header_timeout` | Thời gian chờ client gửi header hoàn chỉnh |
| Đọc body từ client | `client_body_timeout` | Khoảng im lặng giữa các lần đọc body |
| Kết nối upstream | `proxy_connect_timeout` | Thời gian thiết lập kết nối tới backend |
| Gửi request tới upstream | `proxy_send_timeout` | Khoảng im lặng giữa các lần ghi lên upstream |
| Đọc response từ upstream | `proxy_read_timeout` | Khoảng im lặng giữa các lần đọc từ upstream |
| Gửi response về client | `send_timeout` | Khoảng im lặng giữa các lần ghi tới client |
| Giữ kết nối client idle | `keepalive_timeout` | Thời gian chờ request tiếp theo trên kết nối nhàn rỗi |

**Không có một timeout duy nhất đại diện cho toàn bộ request.** Một request có thể vượt quá 60 giây tổng thời gian mà vẫn hợp lệ nếu các hoạt động I/O tiếp tục diễn ra trong giới hạn từng directive. Ngược lại, một kết nối có thể bị đóng sau vài giây nếu một giai đoạn cụ thể không có tiến triển.

## 3. Timeout phía client: đọc header, body và gửi response

### 3.1. client_header_timeout: client gửi header quá chậm

`client_header_timeout` giới hạn thời gian Nginx chờ client gửi **toàn bộ request header**. Nếu client không gửi hết header trong thời gian cho phép, Nginx trả lỗi `408 Request Time-out`.

```nginx
http {
    client_header_timeout 15s;
}
```

Giá trị mặc định được tài liệu Nginx nêu là `60s`. Có thể đặt ở `http`, `server` hoặc `location`.

Directive này hữu ích để hạn chế kết nối giữ mở quá lâu trong lúc client chưa hoàn tất header, một dạng hành vi có thể liên quan đến **Slowloris**. Tuy nhiên, đặt quá thấp có thể làm ảnh hưởng người dùng có mạng di động yếu, proxy xa hoặc TLS handshake/thiết lập kết nối chậm.

### 3.2. client_body_timeout: client upload ngắt quãng

`client_body_timeout` điều khiển thời gian chờ giữa **hai lần đọc liên tiếp của body request**. Nếu client không truyền thêm dữ liệu trong khoảng timeout, Nginx đóng request với lỗi timeout.

```nginx
server {
    client_body_timeout 20s;
}
```

Mặc định là `60s`. Cần hiểu chính xác: đây không phải giới hạn tổng thời gian upload. Một upload kéo dài nhiều phút vẫn có thể hợp lệ nếu client tiếp tục gửi dữ liệu và không có khoảng dừng giữa hai lần đọc vượt quá 20 giây.

Ví dụ client gửi file 100 MiB với tốc độ chậm nhưng đều đặn; tổng thời gian có thể dài hơn timeout. Nếu client ngừng gửi giữa chừng lâu hơn khoảng cho phép, Nginx mới timeout.

**Phân biệt với `client_max_body_size`:**

- `client_body_timeout` giới hạn khoảng thời gian chờ dữ liệu.
- `client_max_body_size` giới hạn tổng kích thước request body.
- `client_body_buffer_size` điều khiển buffer khi đọc body.

Tăng timeout không cho phép body lớn hơn giới hạn; tăng body limit cũng không giải quyết client ngừng gửi dữ liệu quá lâu.

### 3.3. send_timeout: client tải response quá chậm

`send_timeout` điều khiển khoảng thời gian giữa hai lần ghi dữ liệu liên tiếp xuống client. Nếu Nginx không thể ghi thêm dữ liệu trong thời gian này, kết nối bị đóng.

```nginx
http {
    send_timeout 30s;
}
```

Mặc định là `60s`. Đây không phải deadline để gửi xong toàn bộ response. Một client có thể tải một file lớn trong nhiều phút nếu việc ghi dữ liệu vẫn tiếp tục tiến triển; nếu socket không nhận thêm dữ liệu trong khoảng timeout, Nginx sẽ đóng kết nối.

Directive này cần được cân nhắc với client tải chậm, response lớn và mạng không ổn định. Đặt quá cao có thể giữ nhiều kết nối không tiến triển; đặt quá thấp có thể ngắt người dùng hợp lệ.

### 3.4. keepalive_timeout: chờ request tiếp theo của client

`keepalive_timeout` điều khiển thời gian Nginx giữ một kết nối client nhàn rỗi sau khi đã hoàn tất request, chờ request HTTP tiếp theo trên cùng kết nối.

```nginx
server {
    keepalive_timeout 30s;
}
```

Mặc định phổ biến của directive này là `75s`. Nó không phải timeout xử lý một request đang chạy, không phải `proxy_read_timeout` và không phải thời gian sống tối đa của WebSocket.

Một keep-alive connection nhàn rỗi có thể được đóng sau timeout mà không có lỗi nghiệp vụ; client có thể mở kết nối mới cho request sau.

## 4. Timeout phía upstream: connect, send và read

Khi Nginx proxy request đến backend, ba directive thường gặp là:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_connect_timeout 3s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;
}
```

| Directive | Theo dõi | Ví dụ lỗi |
|---|---|---|
| `proxy_connect_timeout` | Thiết lập kết nối tới upstream | Backend không mở cổng, mạng lỗi hoặc bắt tay không hoàn tất |
| `proxy_send_timeout` | Khoảng giữa các lần ghi request lên upstream | Backend không nhận dữ liệu đủ nhanh hoặc đường gửi bị nghẽn |
| `proxy_read_timeout` | Khoảng giữa các lần đọc response từ upstream | Backend im lặng quá lâu giữa header/body hoặc giữa các chunk |

Các giá trị mặc định được tài liệu Nginx nêu cho ba directive trên là `60s`. Giá trị thực tế nên dựa trên SLA, đặc tính ứng dụng và topology. Tài liệu Nginx cũng lưu ý `proxy_connect_timeout` thường không thể vượt quá khoảng 75 giây do giới hạn hệ thống.

### 4.1. proxy_connect_timeout: backend không kết nối được

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_connect_timeout 2s;
}
```

Nếu backend không lắng nghe cổng 9000, kết nối thường bị từ chối ngay; nếu mạng có vấn đề hoặc SYN không được phản hồi, Nginx có thể phải chờ tới timeout. Kết quả client thường thấy là `502 Bad Gateway` hoặc lỗi gateway tương ứng.

Timeout kết nối không đo thời gian ứng dụng xử lý request sau khi đã kết nối thành công. Tăng `proxy_connect_timeout` không sửa được backend xử lý truy vấn SQL quá lâu.

### 4.2. proxy_send_timeout: Nginx gửi request body tới backend

Directive này hữu ích với request có body lớn, upload hoặc backend đọc dữ liệu chậm. Nó giới hạn khoảng thời gian giữa các lần ghi dữ liệu từ Nginx lên upstream.

```nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_send_timeout 30s;
}
```

Nếu Nginx đang stream body và backend ngừng đọc, buffer/socket gửi có thể đầy; khi không thể tiếp tục ghi trong khoảng timeout, giao tiếp upstream bị timeout.

Nó không giới hạn tổng thời gian upload từ client. Nếu `proxy_request_buffering on` (mặc định), Nginx thường đọc body từ client trước rồi mới gửi lên upstream; khi đó vấn đề client upload chậm và vấn đề gửi body lên backend nằm ở các giai đoạn khác nhau.

### 4.3. proxy_read_timeout: backend im lặng khi xử lý hoặc stream

`proxy_read_timeout` là thời gian chờ giữa hai lần đọc liên tiếp từ upstream. Nếu backend không gửi thêm dữ liệu trong khoảng này, Nginx đóng kết nối upstream và thường trả `504 Gateway Time-out` cho client.

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_read_timeout 90s;
}
```

Điều này **không có nghĩa** Nginx chỉ cho backend tối đa 90 giây để hoàn tất response. Backend có thể trả dữ liệu từng phần, mỗi phần đến trước khi hết khoảng timeout, và kết nối kéo dài lâu hơn nhiều.

Ngược lại, một API dự kiến trả response trong 2 giây nhưng im lặng 30 giây có thể timeout nếu `proxy_read_timeout 10s`.

### 4.4. Timeout giữa các lần I/O không phải deadline tổng

Ví dụ `proxy_read_timeout 15s`:

```text
Thời gian:  0s       10s       20s       30s       40s
Backend:    data ─── data ─── data ─── data ─── data
Khoảng im lặng:       10s       10s       10s       10s

Kết nối vẫn tiếp tục vì mỗi lần đọc có tiến triển trước 15s.
```

Nhưng:

```text
Thời gian:  0s       10s       20s       30s
Backend:    data ─── [không có dữ liệu mới] ─── ...

proxy_read_timeout = 15s
                 └──> khoảng im lặng vượt ngưỡng, kết nối timeout
```

Nếu nghiệp vụ cần **deadline tổng** (ví dụ báo cáo phải hoàn thành trong 2 phút kể từ khi nhận request), hãy triển khai deadline ở ứng dụng/API gateway hoặc cơ chế orchestration phù hợp. Không dựa vào một timeout giữa các lần đọc để tạo deadline tổng.

## 5. Bảng directive và giá trị mặc định thường gặp

Bảng dưới tổng hợp các directive phổ biến trong Nginx HTTP core/proxy module. Giá trị mặc định cần đối chiếu theo phiên bản Nginx đang triển khai; cấu hình include hoặc một scope cụ thể có thể ghi đè.

| Directive | Mặc định thường được tài liệu Nginx nêu | Phạm vi ý nghĩa |
|---|---:|---|
| `client_header_timeout` | `60s` | Chờ toàn bộ request header từ client |
| `client_body_timeout` | `60s` | Khoảng giữa hai lần đọc request body |
| `send_timeout` | `60s` | Khoảng giữa hai lần ghi response tới client |
| `keepalive_timeout` | `75s` | Thời gian idle giữa các request trên client connection |
| `proxy_connect_timeout` | `60s` | Thiết lập kết nối upstream |
| `proxy_send_timeout` | `60s` | Khoảng giữa các lần ghi request tới upstream |
| `proxy_read_timeout` | `60s` | Khoảng giữa các lần đọc response từ upstream |
| `proxy_request_buffering` | `on` | Buffer request body trước khi gửi upstream |
| `proxy_buffering` | `on` | Buffer response từ upstream trước/đồng thời gửi client |
| `proxy_ignore_client_abort` | `off` | Mặc định ngừng xử lý upstream khi client đóng kết nối |

Không nên học thuộc số mặc định mà bỏ qua ngữ nghĩa. Trong thực tế, chạy `nginx -T` để xem cấu hình được nạp, và đọc tài liệu đúng phiên bản khi cần xác nhận giá trị.

## 6. Buffering và backpressure: vì sao client chậm ảnh hưởng upstream?

### 6.1. Request buffering

Mặc định, `proxy_request_buffering on` khiến Nginx đọc toàn bộ request body từ client trước khi gửi body đến upstream. Body có thể nằm trong memory buffer hoặc file tạm tùy kích thước/cấu hình.

```nginx
location /upload/ {
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
```

Ưu điểm thường gặp:

- Backend không phải giữ request body trong lúc client upload chậm.
- Nginx có thể hoàn tất việc đọc body trước khi chọn/gửi upstream theo quy trình proxy.
- Có thể hỗ trợ retry/failover tốt hơn trong một số tình huống vì request đã được buffer, tùy phương thức và trạng thái gửi.

Đánh đổi:

- Tăng I/O và dung lượng đĩa tạm khi body lớn.
- Backend bắt đầu nhận request muộn hơn, sau khi Nginx đọc xong body.
- Cần theo dõi temp path, dung lượng filesystem và tốc độ ghi.

Nếu tắt:

```nginx
location /upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://upload_backend;
}
```

Nginx có thể gửi body tới upstream ngay khi nhận từ client, giảm buffering và độ trễ bắt đầu xử lý. Nhưng backend có thể phải giữ tài nguyên trong suốt thời gian client upload; khả năng retry sang peer khác bị hạn chế sau khi body đã bắt đầu gửi. Với body truyền chunked, khả năng stream còn phụ thuộc phiên bản/giao thức upstream được cấu hình; đặt rõ HTTP version phù hợp khi cần.

### 6.2. Response buffering

Mặc định, `proxy_buffering on` cho phép Nginx đọc response từ upstream vào buffer; phần vượt buffer có thể được ghi ra file tạm theo cấu hình. Nginx có thể tiếp tục đọc backend nhanh hơn tốc độ client tải, nhờ đó giải phóng kết nối upstream sớm hơn khi response đã được buffer đủ.

```nginx
location /downloads/ {
    proxy_buffering on;
    proxy_pass http://file_backend;
}
```

Khi tắt:

```nginx
location /events/ {
    proxy_buffering off;
    proxy_pass http://event_backend;
}
```

Nginx chuyển dữ liệu đến client khi nhận được từ upstream, thay vì chủ động buffer response theo cơ chế mặc định. Cách này phù hợp với một số luồng streaming/SSE, nhưng **client tải chậm có thể tạo backpressure tới upstream**. Backend có thể phải giữ kết nối và tài nguyên lâu hơn.

### 6.3. Backpressure là gì?

Backpressure xảy ra khi một thành phần không thể tiêu thụ dữ liệu nhanh bằng thành phần gửi. Ví dụ:

```text
Backend tạo response nhanh
       │
       ▼
Nginx buffer có giới hạn
       │
       ▼
Client tải rất chậm

Buffer đầy -> Nginx phải giảm tốc độ đọc upstream
            -> Backend có thể bị giữ kết nối lâu hơn
```

Buffering giúp tách tốc độ giữa producer và consumer trong giới hạn bộ đệm. Nó không thể tạo ra dung lượng vô hạn. Nếu response lớn, client chậm và file tạm đầy, hệ thống vẫn có thể gặp vấn đề tài nguyên.

**Không dùng `proxy_buffering off` như một mẹo chung để “giảm độ trễ”.** Với API response nhỏ, buffering mặc định thường phù hợp. Chỉ tắt khi có yêu cầu streaming và hiểu tác động tới backend/client.

## 7. Keep-alive, idle connection và kết nối dài hạn là ba khái niệm khác nhau

### 7.1. Client keep-alive

`keepalive_timeout` áp dụng cho kết nối client đã hoàn thành một request và đang chờ request tiếp theo. Đây là kết nối **idle**.

```nginx
server {
    keepalive_timeout 30s;
}
```

Nó không giới hạn một request đang chạy 30 giây. Nếu client gửi request tiếp theo trước khi kết nối bị đóng, Nginx có thể tiếp tục dùng kết nối đó.

### 7.2. Upstream keepalive

Trong HTTP upstream, directive `keepalive` giữ một cache các kết nối upstream **nhàn rỗi** để worker có thể tái sử dụng:

```nginx
upstream app_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    keepalive 32;
}

location /api/ {
    proxy_pass http://app_pool;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
```

`keepalive 32;` là số kết nối upstream idle được cache theo cơ chế module cho mỗi worker, không phải giới hạn tổng socket hoạt động của toàn Nginx, không phải 32 request đồng thời và không phải timeout xử lý response.

Các phiên bản Nginx hiện đại có thể có mặc định `proxy_http_version` khác các phiên bản cũ. Cấu hình rõ `1.1` và xóa header `Connection` hop-by-hop giúp ví dụ upstream keepalive dễ hiểu và tương thích với nhiều môi trường.

### 7.3. Kết nối dài hạn đang hoạt động

WebSocket, SSE, long polling, tải xuống lớn và gRPC streaming có thể giữ kết nối/stream mở trong thời gian dài. Chúng không phải kết nối idle chờ request tiếp theo.

```text
Keep-alive idle:
Request 1 -> Response 1 -> [chờ request 2] -> đóng sau idle timeout

Long-lived stream:
Request mở stream -> data -> data -> heartbeat -> data -> kết thúc
                  <------ cùng một request/stream -------->
```

Với stream, timeout đọc/ghi và heartbeat quyết định kết nối còn tiến triển hay không. `keepalive_timeout` không thay thế `proxy_read_timeout`.

## 8. SSE, WebSocket và gRPC: cấu hình timeout theo giao thức

### 8.1. Server-Sent Events (SSE)

SSE là luồng response HTTP một chiều từ server tới browser. Một kết nối có thể tồn tại lâu và nhận event/heartbeat định kỳ.

```nginx
location /events/ {
    proxy_pass http://event_backend;

    proxy_buffering off;
    proxy_read_timeout 5m;
    proxy_send_timeout 30s;
}
```

Backend cần gửi dữ liệu/heartbeat thường xuyên hơn khoảng `proxy_read_timeout` để tránh kết nối bị xem là im lặng. Nginx cũng có thể nhận chỉ thị `X-Accel-Buffering: no` từ upstream nếu cấu hình cho phép xử lý header này; tuy nhiên đặt `proxy_buffering off` rõ tại location làm chủ đích dễ thấy hơn.

SSE không yêu cầu gửi một event nghiệp vụ giả chỉ để giữ kết nối; có thể dùng comment heartbeat theo định dạng SSE. Nếu proxy/CDN/load balancer khác có idle timeout thấp hơn, phải tính cả lớp đó.

### 8.2. WebSocket

WebSocket thường bắt đầu bằng HTTP/1.1 Upgrade rồi chuyển sang giao thức hai chiều trên kết nối đã nâng cấp.

```nginx
# Trong http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Trong server:
location /ws/ {
    proxy_pass http://ws_backend;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
}
```

`proxy_read_timeout` có thể đóng kết nối nếu upstream không gửi dữ liệu trong khoảng timeout. Với WebSocket ít message, backend/client có thể cần ping/pong hoặc heartbeat định kỳ. `proxy_send_timeout` liên quan việc Nginx ghi dữ liệu tới upstream, không phải thời gian sống tổng của WebSocket.

Timeout 1 giờ là ví dụ, không phải giá trị mặc định hoặc khuyến nghị chung. Phải đối chiếu timeout ở browser, CDN, load balancer, firewall, NAT và backend.

### 8.3. gRPC

gRPC thường dùng HTTP/2; Nginx sử dụng `grpc_pass` và các directive riêng:

```nginx
location / {
    grpc_pass grpcs://grpc_backend;

    grpc_connect_timeout 5s;
    grpc_send_timeout 30s;
    grpc_read_timeout 5m;
}
```

Các timeout gRPC có ý nghĩa tương ứng ở kết nối, gửi request và đọc response từ upstream. `grpc_read_timeout` là khoảng giữa các lần đọc, không phải deadline tổng của RPC. Deadline tổng thường được client/gRPC application truyền và thực thi theo semantics của gRPC; proxy timeout không thay thế deadline nghiệp vụ.

Không dùng `proxy_read_timeout` để thay cho `grpc_read_timeout` trong cấu hình `grpc_pass`.

### 8.4. Stream module cho TCP/UDP

Nếu Nginx dùng `stream` để proxy TCP, các directive timeout thuộc stream module, ví dụ `proxy_timeout`, có ngữ nghĩa riêng cho hoạt động đọc/ghi giữa các lần I/O. Không sao chép máy móc cấu hình HTTP `proxy_read_timeout`/`proxy_send_timeout` sang `stream`.

## 9. Thiết kế timeout theo loại workload

Không nên đặt một bộ giá trị giống nhau cho mọi endpoint. Bảng sau là **ví dụ khởi điểm để thảo luận**, không phải chuẩn chung:

| Loại request | Đặc tính | Chính sách có thể cân nhắc |
|---|---|---|
| API đọc/ghi thông thường | Response ngắn, backend dự kiến nhanh | Connect ngắn, read timeout phù hợp SLA, request deadline ở app |
| Báo cáo nặng | Backend xử lý lâu, response có thể bắt đầu muộn | Timeout riêng theo location và deadline nghiệp vụ rõ |
| Upload lớn | Client có thể truyền lâu, body có thể được buffer | Body timeout theo tốc độ chấp nhận, dung lượng temp và request buffering |
| Download lớn | Client có thể nhận chậm | send timeout hợp lý, buffering/temp storage, theo dõi băng thông |
| SSE | Response stream dài, có heartbeat | Tắt response buffering, read timeout dài hơn chu kỳ heartbeat |
| WebSocket | Kết nối hai chiều lâu | Upgrade header, heartbeat/ping-pong, idle timeout ở mọi lớp |
| gRPC streaming | Stream HTTP/2 dài, message lặp lại | grpc read/send timeout, gRPC deadline và keepalive policy |
| TCP stream | Kết nối không phải HTTP | Stream module và timeout riêng |

### Timeout ngắn và timeout dài đều có chi phí

- Timeout **quá ngắn**: cắt người dùng mạng yếu, backend có tải cao tạm thời hoặc tác vụ hợp lệ.
- Timeout **quá dài**: giữ connection, file descriptor, memory buffer và backend worker lâu hơn; sự cố được phát hiện chậm.
- Timeout **không nhất quán giữa các lớp**: CDN có thể đóng kết nối trước Nginx; browser có thể hết thời gian trước backend; Nginx có thể tiếp tục chờ sau khi client đã bỏ cuộc.

Nên xác định deadline ở tầng ứng dụng, sau đó chia ngân sách thời gian cho các bước: kết nối, queue, xử lý, đọc/ghi và trả response. Tránh đặt mọi tầng cùng 5 phút mà không hiểu tổng thời gian người dùng phải chờ.

## 10. Kết nối lâu ảnh hưởng đến tài nguyên Nginx như thế nào?

Nginx dùng kiến trúc event-driven; một kết nối chờ I/O không nhất thiết chiếm một thread như mô hình thread-per-request, nhưng vẫn tiêu thụ tài nguyên.

Những tài nguyên cần quan tâm:

- **Worker connection slots:** `worker_connections` giới hạn số kết nối mà một worker có thể mở đồng thời; số này bao gồm cả kết nối client và upstream.
- **File descriptors:** mỗi socket/file cần descriptor; giới hạn hệ điều hành và `worker_rlimit_nofile` có thể trở thành nút thắt.
- **Memory:** mỗi connection/request có cấu trúc dữ liệu và buffer; HTTP/2 stream cũng tiêu thụ tài nguyên dù chia sẻ TCP connection.
- **Upstream capacity:** backend có thể giữ worker, thread, coroutine, DB connection hoặc session cho request/stream lâu.
- **Temporary storage:** request/response buffering có thể ghi ra disk.
- **Network state:** socket, TLS state, NAT/firewall state và connection tracking.

Với reverse proxy, một request đang hoạt động thường có ít nhất **một socket client và một socket upstream**. Vì vậy, không thể coi `worker_connections 4096` là 4096 request proxy đang hoạt động một cách đơn giản. Số request thực tế còn phụ thuộc số worker, tỷ lệ connection, HTTP/2 multiplexing, file descriptor, memory và giới hạn backend.

### Ví dụ cấu hình và phép ước lượng

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 4096;
}
```

Các giá trị chỉ minh họa. Cần kiểm tra giới hạn file descriptor thực tế của service/container và hệ điều hành. Tăng `worker_connections` mà không tăng/kiểm tra giới hạn descriptor hoặc capacity backend không tự tạo thêm khả năng phục vụ.

Một ước lượng thô: nếu nhiều request proxy cùng lúc đều cần hai socket riêng (client và upstream), số request đồng thời tối đa theo slot connection có thể thấp hơn đáng kể so với `worker_processes × worker_connections`. Đây chỉ là phép ước lượng lập kế hoạch, không thay cho benchmark và metric thực tế.

### max_conns và upstream keepalive

Nginx upstream có tham số `max_conns=N` để giới hạn số **kết nối đang hoạt động** tới một peer trong các điều kiện hỗ trợ. Cần hiểu giới hạn này phụ thuộc shared-memory zone và worker; nếu không chia sẻ trạng thái, tổng kết nối trên nhiều worker có thể vượt con số nhìn thấy ở từng worker. Kết nối idle trong keepalive cache cũng là một loại tài nguyên khác.

Không dùng `keepalive N` như cách giới hạn tổng kết nối. Hãy phân biệt `keepalive` (cache kết nối idle) với `max_conns` (giới hạn active connections theo cơ chế upstream).

## 11. Client hủy request và proxy_ignore_client_abort

Người dùng có thể đóng tab, hủy download hoặc mất mạng trong khi backend vẫn đang xử lý.

Mặc định `proxy_ignore_client_abort off`: khi client đóng kết nối trước khi nhận response, Nginx thường đóng kết nối upstream tương ứng theo hành vi proxy. Nếu bật:

```nginx
location /long-job/ {
    proxy_pass http://job_backend;
    proxy_ignore_client_abort on;
}
```

Nginx có thể tiếp tục xử lý request upstream dù client đã ngắt. Điều này có thể phù hợp nếu công việc phải hoàn tất dù người dùng rời trang, nhưng cũng có thể khiến backend tiếp tục tốn tài nguyên cho tác vụ không còn người nhận kết quả.

**Không bật toàn cục một cách tùy tiện.** Nếu tác vụ dài cần tiếp tục sau khi client rời đi, thiết kế thành job bất đồng bộ: API tạo job trả ID nhanh, worker xử lý độc lập, client polling/subscription kết quả. Cơ chế đó thường rõ ràng hơn việc giữ một HTTP request mở vô hạn.

## 12. Lab: backend phản hồi chậm và stream có heartbeat

Lab dùng Node.js backend ở `127.0.0.1:19000` và Nginx reverse proxy ở `127.0.0.1:18080`. Backend có hai endpoint:

- `/delay`: chờ 8 giây rồi mới trả response.
- `/stream`: gửi heartbeat định kỳ, mô phỏng SSE.

Mục tiêu là quan sát `proxy_read_timeout` khi backend im lặng và khi backend tiếp tục gửi dữ liệu. Đây là hướng dẫn thực hành; các lệnh chưa được chạy trên môi trường thật trong lúc soạn bài.

### 12.1. Chạy backend Node.js

Mở terminal có Node.js:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  if (req.url.startsWith("/delay")) {
    setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "Content-Type": "text/plain" });
        res.end("backend completed after 8 seconds\n");
      }
    }, 8000);
    return;
  }

  if (req.url.startsWith("/stream")) {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache"
    });

    let count = 0;
    const timer = setInterval(() => {
      count += 1;
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }
      res.write(": heartbeat " + count + "\n\n");
      if (count >= 5) {
        clearInterval(timer);
        res.write("data: finished\n\n");
        res.end();
      }
    }, 5000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend-ok\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("backend listening on 127.0.0.1:19000");
});
'
```

Backend chỉ phục vụ lab và bind loopback. Không dùng code này như ứng dụng production; nó không có authentication, giới hạn tải, quản lý job hoặc xử lý đầy đủ các lỗi vận hành.

### 12.2. Cấu hình Nginx

Đặt server block sau trong ngữ cảnh `http` của Nginx. Nếu file `/etc/nginx/conf.d/*.conf` đã được include từ `http`, không thêm một `http { ... }` lồng bên trong.

```nginx
server {
    listen 127.0.0.1:18080;
    server_name timeout.test;

    # Endpoint backend chờ 8s nhưng proxy chỉ đợi 3s
    # giữa các lần đọc từ upstream.
    location = /delay {
        proxy_pass http://127.0.0.1:19000;
        proxy_connect_timeout 2s;
        proxy_read_timeout 3s;
    }

    # Stream gửi heartbeat mỗi 5s; read timeout dài hơn heartbeat.
    location = /stream {
        proxy_pass http://127.0.0.1:19000;
        proxy_buffering off;
        proxy_read_timeout 15s;
        proxy_send_timeout 15s;
    }

    location / {
        proxy_pass http://127.0.0.1:19000;
    }
}
```

Kiểm tra cấu hình và cổng:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Chỉ reload khi `nginx -t` thành công. Nếu cổng đã được dùng, đổi đồng bộ cả Node.js và Nginx. Nếu Nginx chạy trong container, loopback bên trong container không mặc nhiên trỏ tới host.

### 12.3. Thử backend chờ lâu

```bash
curl -i --max-time 12 \
  -H 'Host: timeout.test' \
  'http://127.0.0.1:18080/delay'
```

Backend đợi 8 giây trước khi gửi byte đầu tiên, trong khi `proxy_read_timeout` là 3 giây. Kết quả kỳ vọng là Nginx trả **504 Gateway Time-out** trước khi backend có response. `--max-time 12` ở curl chỉ đặt giới hạn phía client để phép thử có thời gian kết thúc; nó không thay timeout của Nginx.

Thử tăng riêng `proxy_read_timeout` ở location lên `10s`, kiểm tra và reload. Gửi lại request: backend có thể trả HTTP 200 sau khoảng 8 giây. Thử nghiệm cho thấy timeout đọc upstream là khoảng im lặng giữa các lần đọc, không phải deadline tổng bất biến.

### 12.4. Thử stream có heartbeat

```bash
curl -N -i --max-time 35 \
  -H 'Host: timeout.test' \
  'http://127.0.0.1:18080/stream'
```

`-N` tắt buffering phía curl để quan sát dữ liệu tới theo từng đợt. Backend gửi heartbeat mỗi 5 giây, còn `proxy_read_timeout` là 15 giây, nên kết nối dự kiến sống qua năm heartbeat rồi kết thúc.

Nếu giảm `proxy_read_timeout` xuống 3 giây, backend im lặng 5 giây giữa hai heartbeat; Nginx có thể timeout trước khi event tiếp theo đến. Đây là minh họa vì sao stream cần heartbeat phù hợp với timeout của mọi intermediary.

### 12.5. Thử client tải chậm

Có thể dùng `curl --limit-rate` để giới hạn tốc độ tải response:

```bash
curl -N --limit-rate 1k --max-time 30 \
  -H 'Host: timeout.test' \
  'http://127.0.0.1:18080/stream'
```

Phép thử này quan sát tốc độ client nhận dữ liệu và tác động của backpressure; nó **không bảo đảm** kích hoạt `send_timeout` vì timeout được tính theo khoảng giữa các lần ghi của Nginx và kernel socket buffer có thể vẫn nhận dữ liệu trong lúc curl đọc chậm. Để tái hiện send timeout một cách ổn định, cần response lớn, client không đọc hoặc network shaping có kiểm soát.

Tương tự, upload giới hạn tốc độ bằng `curl --limit-rate` chỉ tạo upload chậm; nếu client vẫn gửi đều đặn trong mỗi khoảng `client_body_timeout` thì request có thể không timeout. Muốn kiểm tra timeout do client ngừng gửi, cần mô phỏng một khoảng dừng thực sự dài hơn ngưỡng.

### 12.6. Dọn lab

Dừng Node.js bằng `Ctrl+C` ở terminal chạy backend. Gỡ riêng server block lab, chạy `nginx -t` rồi reload cấu hình hợp lệ. Không xóa hoặc ghi đè file cấu hình production ngoài phạm vi bài thực hành.

## 13. Logging và cách đọc timeout

Một access log có thể ghi thời gian tổng và thời gian upstream:

```nginx
log_format timeout_diag
    '$remote_addr "$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time"';

access_log /var/log/nginx/timeout_diag.log timeout_diag;
```

Các biến:

| Biến | Ý nghĩa |
|---|---|
| `$request_time` | Thời gian từ lúc Nginx đọc byte đầu tiên từ client đến khi hoàn tất ghi log sau response |
| `$upstream_connect_time` | Thời gian kết nối upstream; có thể bao gồm các bước thiết lập cần thiết |
| `$upstream_header_time` | Thời gian nhận header response từ upstream |
| `$upstream_response_time` | Thời gian nhận response từ upstream |
| `$upstream_addr` | Backend đã được liên hệ; có thể có nhiều giá trị nếu retry |
| `$upstream_status` | Status từ các lần xử lý upstream |
| `$status` | Status cuối cùng Nginx trả client |

Ví dụ:

```text
status=504 request_time=3.002
upstream_addr="127.0.0.1:19000"
upstream_status="504"
connect="0.001" header="-" response="3.001"
```

Đây là log minh họa cho trường hợp connect nhanh nhưng không nhận được response header trong khoảng read timeout. Cách ghi các trường rỗng, dấu phân cách và nhiều lần upstream phụ thuộc cấu hình/thứ tự retry.

**Không kết luận chỉ từ `request_time`.** Request có thể chờ client upload lâu trước khi proxy tới upstream, hoặc response được buffer và gửi chậm tới client. Hãy kết hợp error log, upstream timing và đặc tính endpoint.

### Error log

Trong môi trường Linux, có thể xem log:

```bash
sudo tail -n 100 /var/log/nginx/error.log
```

Thông báo kiểu `upstream timed out ... while reading response header from upstream` thường gợi ý timeout trong lúc chờ header upstream; `while sending request to upstream` gợi ý giai đoạn gửi request; `while reading upstream` có thể liên quan response body. Câu chữ cụ thể phụ thuộc phiên bản và vị trí lỗi.

Không bật debug log toàn cục lâu dài trên production chỉ để xem một request; debug có thể tạo lượng log lớn và chứa thông tin nhạy cảm.

## 14. Những lỗi thiết kế timeout thường gặp

| Cấu hình/hiện tượng | Vấn đề | Cách điều chỉnh tư duy |
|---|---|---|
| Tăng `proxy_read_timeout` lên 10 phút cho toàn bộ API | Giữ request lỗi/treo lâu, phát hiện sự cố chậm | Tách location theo workload và đặt deadline ứng dụng |
| Dùng `keepalive_timeout` để sửa 504 | Đang chỉnh idle client connection, không phải upstream read | Xác định giai đoạn gây timeout |
| Tăng `proxy_connect_timeout` để sửa backend query chậm | Connect đã xong; query/response mới là vấn đề | Xem `proxy_read_timeout` và thời gian backend |
| Tắt `proxy_buffering` cho mọi endpoint | Slow client có thể gây backpressure tới upstream | Chỉ tắt cho streaming có yêu cầu |
| Dùng `proxy_request_buffering off` cho upload lớn mà không đo | Backend bị giữ trong suốt upload, retry khó hơn | Đánh giá body size, client speed và capacity backend |
| Đặt timeout 1s cho người dùng Internet | Client mạng chậm bị ngắt | Dùng SLA và phân phối độ trễ thực tế |
| Dùng timeout 1h để “không còn lỗi” | Giữ tài nguyên lâu và che backend treo | Deadline, heartbeat, cancellation và giới hạn đồng thời |
| Dùng `proxy_read_timeout` như thời gian chạy tối đa | Đây là khoảng giữa các lần đọc | Deadline tổng phải được thực thi ở tầng ứng dụng |
| Cho rằng WebSocket được bảo vệ bởi keepalive_timeout | WebSocket là kết nối đang hoạt động sau Upgrade | Dùng timeout/heartbeat cho tunnel |
| Chỉ nhìn status 504 | Không biết client, Nginx hay upstream đang chờ ở đâu | Log phase, upstream timings và error log |

## 15. Checklist thiết kế timeout theo thứ tự

Khi một endpoint bị chậm, hãy đi theo thứ tự sau:

1. **Vẽ các chặng:** client → CDN/LB → Nginx → upstream → dependency.
2. **Xác định giai đoạn:** client gửi header/body, connect upstream, gửi request, chờ response, stream hay gửi về client.
3. **Xác định đồng hồ đang chạy:** chọn directive đúng với giai đoạn; không tăng tất cả timeout cùng lúc.
4. **Đặt deadline nghiệp vụ:** API cần hoàn thành trong bao lâu? Tác vụ dài có nên chuyển thành job bất đồng bộ?
5. **Chọn buffering:** request body có cần buffer để tách client upload khỏi backend không? Response có cần streaming không?
6. **Kiểm tra kết nối dài:** heartbeat, idle timeout ở CDN/firewall/LB, số lượng connection và tài nguyên backend.
7. **Đo tải và backpressure:** worker connections, file descriptors, memory, temp disk, CPU, upstream connections.
8. **Kiểm tra retry/cancel:** request đã gửi body chưa, POST có tác dụng phụ không, client ngắt thì backend có nên tiếp tục?
9. **Quan sát log/metric:** thời gian upstream, status, timeout phase và số connection đang mở.
10. **Thử tải thực tế:** mạng chậm, backend chậm, stream im lặng, client hủy và backend restart trong môi trường test.

Một timeout hợp lý là kết quả của **ngân sách thời gian và tài nguyên**, không phải một con số càng lớn càng tốt.

## 16. Bài tập tự kiểm tra

### Bài 1 — Client upload chậm

Client gửi body liên tục trong 2 phút, nhưng giữa hai lần Nginx đọc body không có khoảng dừng nào vượt `client_body_timeout 30s`. Request có bắt buộc timeout sau 30 giây không?

**Đáp án:** không. `client_body_timeout` đo khoảng giữa các lần đọc body, không phải tổng thời gian upload.

### Bài 2 — Backend xử lý 40 giây

Backend im lặng 40 giây rồi mới gửi response header. Nginx đặt `proxy_read_timeout 30s`. Kết quả có thể là gì?

**Đáp án:** Nginx timeout vì khoảng im lặng giữa các lần đọc vượt 30 giây, thường trả 504. Tăng timeout chỉ phù hợp nếu 40 giây là thời gian xử lý hợp lệ theo SLA.

### Bài 3 — Stream 10 giây một lần

SSE backend gửi heartbeat mỗi 10 giây. Nginx đặt `proxy_read_timeout 8s`. Vì sao kết nối có thể bị đóng?

**Đáp án:** khoảng im lặng 10 giây lớn hơn read timeout 8 giây. Cần tăng timeout hợp lý hoặc giảm khoảng heartbeat, đồng thời xét các intermediary khác.

### Bài 4 — Chọn timeout kết nối

Backend không lắng nghe cổng 9000. Directive nào liên quan nhất tới thời gian thiết lập kết nối upstream?

**Đáp án:** `proxy_connect_timeout`. Nếu backend từ chối TCP ngay, lỗi có thể xuất hiện tức thì; timeout chủ yếu hữu ích khi kết nối bị trì hoãn/không hoàn tất.

### Bài 5 — Client tải response chậm

Backend tạo file 100 MiB nhanh, client tải rất chậm. Directive nào theo dõi khoảng giữa các lần ghi dữ liệu tới client?

**Đáp án:** `send_timeout`. `proxy_read_timeout` theo dõi việc Nginx đọc từ upstream, không phải tốc độ client tải.

### Bài 6 — Giữ kết nối nhàn rỗi

Client đã nhận xong response và giữ TCP connection chờ request tiếp theo. Directive nào điều khiển thời gian idle này?

**Đáp án:** `keepalive_timeout`. Nó không phải timeout xử lý request hoặc timeout đọc upstream.

### Bài 7 — Upstream keepalive

`keepalive 32;` trong khối upstream có nghĩa chỉ được phép 32 kết nối đang hoạt động?

**Đáp án:** không. Nó giới hạn cache kết nối upstream idle theo cơ chế Nginx; không phải tổng active connections.

### Bài 8 — Request buffering

Tắt `proxy_request_buffering` có bỏ `client_body_timeout` và `client_max_body_size` không?

**Đáp án:** không. Các directive này có mục đích khác nhau. Streaming body có thể làm backend nhận dữ liệu trong khi client còn upload, nhưng body limit và timeout đọc client vẫn có ý nghĩa.

### Bài 9 — Một request kéo dài hơn proxy_read_timeout

Backend gửi một chunk dữ liệu mỗi 20 giây và `proxy_read_timeout` là 30 giây. Request kéo dài 10 phút có thể vẫn tiếp tục không?

**Đáp án:** có, nếu mỗi lần đọc có tiến triển trong giới hạn và không có timeout khác ở các tầng. Read timeout không phải deadline tổng.

### Bài 10 — Client đóng tab

Client hủy request xử lý báo cáo. Có nên bật `proxy_ignore_client_abort on` cho mọi route?

**Đáp án:** không. Chỉ bật khi nghiệp vụ cần upstream tiếp tục xử lý sau khi client ngắt. Với tác vụ dài, thường nên dùng job bất đồng bộ có ID và trạng thái rõ ràng.

## 17. Tổng kết và tài liệu tham khảo

- **Client chậm** cần xem `client_header_timeout`, `client_body_timeout` và `send_timeout` theo đúng giai đoạn đọc/ghi.
- **Upstream chậm** cần phân biệt `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout`.
- Nhiều timeout của Nginx là khoảng giữa các lần I/O, **không phải tổng thời gian tối đa** của một request hoặc stream.
- `keepalive_timeout` giữ client connection idle; `keepalive` trong upstream cache socket upstream idle; WebSocket/SSE/gRPC stream là kết nối đang hoạt động có timeout và heartbeat riêng.
- `proxy_request_buffering` và `proxy_buffering` kiểm soát hai hướng body khác nhau; buffering giúp tách tốc độ nhưng có chi phí RAM/disk và backpressure.
- Kết nối dài tiêu thụ connection slot, file descriptor, memory và capacity backend; cần giám sát `worker_connections`, giới hạn OS và upstream.
- Thiết kế timeout nên gắn với SLA, deadline ứng dụng, loại workload, retry/cancellation và mọi proxy trung gian.

Tài liệu chính thức:

- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_header_timeout`, `client_body_timeout`, `send_timeout`, `keepalive_timeout`.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, buffering và client abort.
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream keepalive và connection limits.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): timeout khi proxy gRPC.
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): nâng cấp WebSocket và chuyển tiếp header.
- [Nginx — Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html): kiến trúc worker, event và cấu hình cơ bản.

Khi điều tra một kết nối bị ngắt, câu hỏi đầu tiên là **“Nginx đang chờ ai, chờ thao tác nào và khoảng im lặng đã kéo dài bao lâu?”**. Xác định đúng chặng rồi mới chọn timeout, buffering hoặc heartbeat. Cách đó giúp phân biệt client chậm, backend chậm và kết nối dài hợp lệ mà không giữ tài nguyên quá mức.
