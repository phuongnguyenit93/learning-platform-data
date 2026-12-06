# Phân biệt thời gian thiết lập kết nối, thời gian chờ đọc và thời gian chờ ghi

## 1. Vì sao cần phân biệt các loại timeout?

Trong chương **Kết nối và timeout** của module **NETWORK_PROXY_NGINX**, Nginx được dùng làm web server và reverse proxy trước một hoặc nhiều backend. Người vận hành cấu hình virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Các ứng dụng phía sau proxy có thể trả lời rất nhanh, tải file lớn trong nhiều phút, nhận upload chậm hoặc giữ kết nối streaming mở trong thời gian dài. Một giá trị timeout phù hợp với API ngắn có thể làm hỏng những luồng dữ liệu dài.

Hãy xem một request HTTP proxy đi qua các giai đoạn:

```text
Client
  |
  | 1. Thiết lập TCP/TLS tới Nginx
  v
Nginx
  |
  | 2. Đọc request header/body từ client
  |
  | 3. Thiết lập kết nối tới upstream
  v
Backend
  |
  | 4. Nginx gửi request tới upstream
  |
  | 5. Nginx đọc response từ upstream
  v
Nginx
  |
  | 6. Nginx gửi response tới client
  v
Client
```

Mỗi giai đoạn có thể bị chậm vì một nguyên nhân khác:

- Kết nối TCP tới backend không hoàn tất: liên quan `proxy_connect_timeout`.
- Nginx gửi request body tới backend nhưng backend đọc quá chậm: liên quan `proxy_send_timeout`.
- Backend không gửi response hoặc ngừng gửi dữ liệu quá lâu: liên quan `proxy_read_timeout`.
- Client đọc response quá chậm: liên quan `send_timeout`.
- Client gửi request header/body quá chậm: liên quan `client_header_timeout` và `client_body_timeout`.

Các directive trên **không phải một đồng hồ tổng** cho toàn bộ request. Nhiều directive đo khoảng thời gian chờ giữa hai thao tác I/O liên tiếp; do đó một response có thể kéo dài nhiều phút nếu dữ liệu vẫn tiếp tục được truyền trong giới hạn cho phép.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ và giải thích các giai đoạn kết nối, gửi, đọc giữa client, Nginx và upstream.
2. Phân biệt `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout` và `send_timeout`.
3. Phân biệt timeout của proxy với timeout khi client gửi header/body và với thời gian giữ kết nối keepalive.
4. Hiểu rõ timeout đo **khoảng không hoạt động** hay **thời gian tổng**, từ đó chọn giá trị phù hợp.
5. Cấu hình timeout riêng cho API, upload, download, SSE, WebSocket và gRPC.
6. Phối hợp timeout với buffering, retry, giới hạn kích thước, kết nối keepalive và timeout ở các tầng CDN/load balancer/backend.
7. Dùng log và công cụ như `curl` để xác định chính xác giai đoạn gây chậm.

> **Phạm vi:** Các ví dụ chính sử dụng HTTP reverse proxy với `proxy_pass`. gRPC có các directive timeout riêng của module `grpc_pass`. Giá trị mặc định được nêu theo cấu hình Nginx phổ biến; hãy kiểm tra tài liệu và phiên bản đang chạy trước khi áp dụng.

## 2. Timeout nằm ở đâu trong vòng đời request?

### 2.1. Tách kết nối client và kết nối upstream

Một request qua Nginx thường có **hai kết nối mạng độc lập**:

1. Kết nối **client → Nginx**: client thiết lập TCP (và TLS nếu HTTPS), gửi request, sau đó nhận response.
2. Kết nối **Nginx → upstream**: Nginx chọn backend, thiết lập kết nối riêng, gửi request và đọc response.

Nginx có thể giữ kết nối client lâu hơn hoặc ngắn hơn kết nối upstream. Nó cũng có thể tái sử dụng kết nối tới upstream cho request khác nếu đã cấu hình keepalive phù hợp.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant U as Upstream

    C->>N: TCP/TLS và HTTP request
    Note over C,N: client_header_timeout / client_body_timeout
    N->>U: Thiết lập kết nối
    Note over N,U: proxy_connect_timeout
    N->>U: Gửi request/header/body
    Note over N,U: proxy_send_timeout
    U-->>N: Gửi response/header/body
    Note over N,U: proxy_read_timeout
    N-->>C: Gửi response
    Note over N,C: send_timeout
```

Không nên nhìn một dòng “request timeout” rồi tăng tất cả timeout cùng lúc. Trước tiên hãy xác định **chặng nào đang chờ ai**.

### 2.2. Bốn timeout proxy cốt lõi

| Directive | Chặng được đo | Ý nghĩa |
| --- | --- | --- |
| `proxy_connect_timeout` | Nginx → upstream | Thời gian tối đa để thiết lập kết nối tới server được proxy |
| `proxy_send_timeout` | Nginx → upstream | Thời gian giữa hai lần ghi liên tiếp khi gửi request tới upstream |
| `proxy_read_timeout` | Upstream → Nginx | Thời gian giữa hai lần đọc liên tiếp khi nhận response từ upstream |
| `send_timeout` | Nginx → client | Thời gian giữa hai lần ghi liên tiếp khi gửi response tới client |

Ba directive `proxy_*_timeout` áp dụng cho hoạt động giữa Nginx và backend; `send_timeout` áp dụng cho việc Nginx gửi dữ liệu về client.

### 2.3. Timeout phía client gửi request

Nginx còn có các directive liên quan đến dữ liệu **client gửi vào**:

| Directive | Đo điều gì? | Ví dụ tình huống |
| --- | --- | --- |
| `client_header_timeout` | Thời gian chờ để nhận request header hoàn chỉnh | Client gửi header quá chậm |
| `client_body_timeout` | Khoảng chờ giữa hai lần đọc liên tiếp của request body | Client upload nhưng ngừng gửi dữ liệu |
| `client_max_body_size` | Giới hạn kích thước request body, **không phải timeout** | Từ chối upload vượt dung lượng |
| `keepalive_timeout` | Thời gian giữ kết nối client idle để chờ request tiếp theo | Trình duyệt tái sử dụng TCP connection |

Phân biệt kích thước và thời gian: tăng `client_max_body_size` không làm upload chậm hơn được phép, và tăng `client_body_timeout` không cho phép upload vượt giới hạn dung lượng.

## 3. proxy_connect_timeout: thời gian thiết lập kết nối tới upstream

### 3.1. Nó đo gì?

`proxy_connect_timeout` giới hạn thời gian Nginx chờ thiết lập kết nối tới server upstream khi cần mở kết nối mới. Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_connect_timeout 3s;
}
```

Nếu backend không thể kết nối hoặc bắt tay TCP không hoàn tất trong thời gian cho phép, Nginx có thể kết thúc lần thử và xử lý theo chính sách upstream/retry.

Các nguyên nhân thường gặp:

- Backend đã dừng hoặc không lắng nghe port.
- Firewall hoặc network policy âm thầm drop gói tin.
- Route, NAT, security group hoặc DNS dẫn tới IP không thể truy cập.
- Backend quá tải, không nhận kịp kết nối mới.
- Kết nối TLS tới upstream không hoàn tất hoặc có lỗi handshake/certificate (cần đọc đúng error log để phân biệt lỗi timeout với lỗi TLS xác thực).

### 3.2. Connection refused khác connection timeout

Hai tình huống này không giống nhau:

| Tình huống | Diễn biến | Kết quả quan sát thường gặp |
| --- | --- | --- |
| **Connection refused** | IP tới được nhưng port không có listener hoặc bị thiết bị chủ động từ chối | Lỗi trả về nhanh, không cần đợi hết timeout |
| **Connection timeout** | Gói tin bị drop, route không phản hồi hoặc handshake không hoàn tất | Nginx chờ đến giới hạn thời gian rồi mới kết luận timeout |
| **Network unreachable** | Hệ điều hành không có route phù hợp | Có thể thất bại gần như ngay lập tức |
| **DNS resolution failure** | Tên backend không phân giải được theo cơ chế đang dùng | Lỗi phân giải DNS, không đơn thuần là TCP connect timeout |

Nếu tắt backend trong lab và thấy lỗi ngay, điều đó chứng minh kết nối bị từ chối; **chưa chứng minh** `proxy_connect_timeout` đã hết hạn. Muốn thử timeout thực sự, cần một môi trường cô lập có thể mô phỏng packet drop hoặc đường mạng không phản hồi.

### 3.3. Chọn giá trị connect timeout

API nội bộ trong cùng mạng thường cần thời gian thiết lập kết nối ngắn. Nếu đặt quá dài, mỗi lần backend chết có thể khiến request phải chờ lâu trước khi retry hoặc trả lỗi. Nếu đặt quá ngắn, một đợt nghẽn mạng thoáng qua có thể bị coi là lỗi.

Ví dụ cho một API nội bộ có mạng ổn định:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_connect_timeout 2s;
}
```

Giá trị `2s` chỉ là ví dụ để minh họa quyết định; hãy đo phân phối thời gian kết nối thực tế và xét DNS, TLS, network path, số lần retry, SLA. Đừng chọn timeout chỉ bằng cách thử tăng cho đến khi hết lỗi.

### 3.4. Connect timeout không phải thời gian xử lý backend

Backend có thể nhận kết nối trong 5 ms nhưng mất 30 giây mới tạo báo cáo. Khi đó `proxy_connect_timeout` không phải directive cần tăng; cần xem **thời gian chờ response** (`proxy_read_timeout`) hoặc thiết kế tác vụ bất đồng bộ/streaming phù hợp.

## 4. proxy_send_timeout: thời gian gửi request từ Nginx tới upstream

### 4.1. Hướng dữ liệu là Nginx → backend

`proxy_send_timeout` giới hạn khoảng thời gian giữa **hai lần ghi liên tiếp** khi Nginx gửi request tới upstream. Nó có thể liên quan đến:

- Request header và body mà Nginx chuyển tiếp.
- Upload lớn từ client đi qua Nginx tới backend.
- Backend đọc request body quá chậm, khiến socket ghi của Nginx bị nghẽn.
- Network path Nginx → upstream có vấn đề.

Ví dụ:

```nginx
location /upload/ {
    proxy_pass http://upload_backend;

    proxy_send_timeout 120s;
}
```

Đây không phải “toàn bộ file upload phải gửi xong trong 120 giây”. Nếu mỗi lần ghi tiến triển trước khi khoảng chờ vượt 120 giây, một upload có thể kéo dài lâu hơn.

### 4.2. Buffering request body ảnh hưởng ra sao?

Mặc định, Nginx thường **đọc và buffer request body** trước khi gửi tới upstream. Khi `proxy_request_buffering on;`, client có thể upload body vào Nginx trước, sau đó Nginx gửi body tới backend. Khi `proxy_request_buffering off;`, Nginx chuyển body tới upstream khi nhận từ client.

```nginx
location /upload/ {
    proxy_pass http://upload_backend;

    client_body_timeout 60s;
    proxy_send_timeout 120s;

    # Chuyển body tới upstream ngay khi nhận, phù hợp khi
    # backend hỗ trợ streaming upload và đã được kiểm thử.
    proxy_request_buffering off;
}
```

Hai cách có đánh đổi:

| Cấu hình | Đặc điểm | Điều cần cân nhắc |
| --- | --- | --- |
| `proxy_request_buffering on` | Nginx có thể đọc body client trước rồi mới gửi upstream | Dùng buffer/temp file; backend có thể chỉ bắt đầu nhận sau khi client gửi xong |
| `proxy_request_buffering off` | Body được chuyển tới upstream trong khi client đang upload | Backend giữ kết nối lâu hơn; retry sau khi đã gửi body thường không còn an toàn/khả thi |

Khi body đã bắt đầu được gửi tới upstream, Nginx không thể tùy tiện phát lại toàn bộ request sang backend khác như thể chưa có dữ liệu nào được gửi. Đặc biệt với POST tạo đơn hàng hoặc ghi dữ liệu, cần có idempotency key và cơ chế chống xử lý trùng ở ứng dụng.

### 4.3. Phân biệt client upload chậm và upstream đọc chậm

- Nếu **client** không gửi thêm byte, xem `client_body_timeout`.
- Nếu Nginx đã có dữ liệu nhưng **backend** không đọc/nhận được đủ nhanh, xem `proxy_send_timeout`.
- Nếu backend đã nhận xong nhưng mất nhiều thời gian xử lý trước response đầu tiên, xem `proxy_read_timeout`.

Một upload chậm có thể chịu tác động của nhiều timeout liên tiếp. Không tăng `proxy_send_timeout` nếu log cho thấy Nginx đang chờ byte tiếp theo từ client.

## 5. proxy_read_timeout: thời gian chờ đọc response từ upstream

### 5.1. Đây là khoảng chờ giữa hai lần đọc

`proxy_read_timeout` quy định khoảng thời gian tối đa giữa **hai lần đọc liên tiếp** từ upstream. Nếu upstream không truyền dữ liệu trong suốt khoảng này, Nginx coi kết nối đã timeout.

Ví dụ:

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_read_timeout 90s;
}
```

Giá trị mặc định phổ biến là `60s`. Nhưng `90s` không có nghĩa toàn bộ response phải hoàn tất trong 90 giây.

Ví dụ một response kéo dài 5 phút nhưng cứ mỗi 10 giây backend gửi thêm dữ liệu thì khoảng chờ giữa các lần đọc chỉ là 10 giây. Nó có thể hoàn tất dù tổng thời gian vượt 90 giây.

Ngược lại, backend mất 95 giây mới gửi byte đầu tiên có thể vượt `proxy_read_timeout 90s` dù tổng kích thước response cuối cùng chỉ 1 KiB.

### 5.2. Thời gian chờ byte đầu tiên và khoảng im lặng giữa các chunk

Hãy phân biệt:

```text
Trường hợp A: backend chậm khởi tạo
  Request --------------------- 95s không có dữ liệu ----> first byte
                                      ^ proxy_read_timeout 90s có thể hết

Trường hợp B: backend streaming
  Request --> chunk --> 10s --> chunk --> 10s --> chunk --> ...
               <10s           <10s

  Tổng thời gian 5 phút nhưng không có khoảng im lặng nào quá 90s.
```

`proxy_read_timeout` có ý nghĩa như **idle timeout của việc đọc upstream**, không phải deadline tổng của nghiệp vụ. Nếu cần giới hạn thời gian tổng, cần deadline ở ứng dụng/client/API gateway hoặc cơ chế quản lý tác vụ riêng.

### 5.3. Timeout đọc thường dẫn đến 504

Nếu Nginx đang đợi upstream và không nhận được dữ liệu trong khoảng timeout, client thường nhận `504 Gateway Timeout` khi Nginx chưa bắt đầu gửi response không thể thay đổi. Error log có thể có thông báo tương tự:

```text
upstream timed out (110: Connection timed out) while reading response header from upstream
```

hoặc:

```text
upstream timed out ... while reading upstream
```

Câu chữ cụ thể tùy tình huống/phiên bản. Cần phân biệt chờ **response header** với chờ body/chunk. Nếu Nginx đã gửi một phần response tới client, nó không thể quay lại thay status line bằng 504 hoặc thử backend khác để viết lại phần body đã gửi.

### 5.4. API xử lý lâu không nhất thiết cần timeout cực lớn

Nếu một API đồng bộ phải xử lý 10 phút, tăng `proxy_read_timeout` lên 15 phút có thể làm request giữ kết nối và worker/resource lâu. Hãy xem liệu nghiệp vụ có thể chuyển sang:

1. Client gửi yêu cầu tạo tác vụ.
2. Backend trả `202 Accepted` cùng job ID.
3. Client poll trạng thái hoặc nhận sự kiện qua SSE/WebSocket.
4. Khi hoàn tất, client tải kết quả qua endpoint riêng.

Nếu nghiệp vụ thực sự cần response đồng bộ dài, đo thời gian xử lý p95/p99, đặt ngân sách timeout hợp lý và bảo đảm client, CDN, load balancer, Nginx và backend thống nhất.

## 6. send_timeout: thời gian gửi response từ Nginx tới client

`send_timeout` liên quan chiều **Nginx → client**. Nó quy định khoảng thời gian giữa hai lần ghi liên tiếp tới client; nếu client không nhận dữ liệu đủ lâu và việc gửi bị đình trệ, Nginx đóng kết nối.

```nginx
location /downloads/ {
    root /srv/www;
    send_timeout 60s;
}
```

Đây không phải giới hạn tổng thời gian client được phép tải file. Một download 10 GiB có thể kéo dài hơn một giờ nếu client liên tục nhận dữ liệu và không có khoảng đình trệ vượt ngưỡng.

### 6.1. Client đọc chậm

Ví dụ:

- Client kết nối từ mạng di động yếu.
- Client tạm dừng đọc socket hoặc máy bị sleep.
- Một proxy phía sau client không tiêu thụ response.
- Nginx có buffer nhưng cuối cùng không thể ghi thêm vì socket gửi bị đầy.

`send_timeout` giúp Nginx không giữ kết nối bị đình trệ vô thời hạn. Nếu đặt quá ngắn, người dùng mạng chậm có thể bị ngắt; nếu đặt quá dài, kết nối treo có thể giữ tài nguyên lâu.

### 6.2. Không nhầm với proxy_read_timeout

| Triệu chứng | Directive cần xem trước |
| --- | --- |
| Backend không gửi byte mới cho Nginx | `proxy_read_timeout` |
| Nginx có response nhưng client không nhận/đọc được | `send_timeout` |
| Client upload body nhưng ngừng gửi | `client_body_timeout` |
| Nginx gửi upload tới backend nhưng ghi bị đình trệ | `proxy_send_timeout` |

Một API có thể có `proxy_read_timeout` rất lớn nhưng vẫn bị ngắt vì `send_timeout` nếu client quá chậm để nhận response.

## 7. Timeout khi client gửi request: header và body

### 7.1. client_header_timeout

`client_header_timeout` giới hạn thời gian nhận **toàn bộ request header** từ client. Nếu client gửi từng phần header rất chậm, Nginx có thể đóng kết nối khi quá thời gian.

```nginx
server {
    listen 8080;
    server_name api.example.test;

    client_header_timeout 15s;
}
```

Directive này hữu ích khi giảm rủi ro client giữ connection lâu bằng cách gửi header nhỏ giọt. Nó không giới hạn thời gian xử lý của backend hoặc thời gian gửi response.

### 7.2. client_body_timeout

`client_body_timeout` giới hạn khoảng chờ giữa **hai lần đọc liên tiếp** của request body từ client:

```nginx
location /upload/ {
    client_body_timeout 60s;
    client_max_body_size 2g;
}
```

Ở đây:

- `client_body_timeout 60s` xử lý tình huống client ngừng gửi byte quá lâu giữa các lần đọc.
- `client_max_body_size 2g` giới hạn kích thước body tối đa (nếu vượt, Nginx thường trả `413 Request Entity Too Large`).

Đặt `client_body_timeout` quá thấp có thể làm upload từ đường truyền chậm bị ngắt dù client vẫn có tiến triển. Đặt quá cao có thể giữ tài nguyên lâu cho client không hoạt động.

### 7.3. Một upload có thể gặp ba loại chờ

```text
Client --gửi body chậm--> Nginx --gửi body chậm--> Backend
          |                         |
          |                         +-- proxy_send_timeout
          +-- client_body_timeout

Backend --xử lý/chuẩn bị response--> Nginx
                                      |
                                      +-- proxy_read_timeout
```

Không nên chỉ tăng `client_body_timeout` khi backend là nơi đọc chậm. Hãy dùng log và metric để xác định dữ liệu đang mắc ở đoạn nào.

## 8. keepalive timeout không phải timeout của request đang xử lý

### 8.1. Kết nối HTTP persistent với client

`keepalive_timeout` quy định khoảng thời gian server giữ kết nối HTTP keepalive phía client ở trạng thái idle để chờ request tiếp theo. Mặc định phổ biến là `75s`.

```nginx
server {
    listen 8080;
    server_name app.example.test;

    keepalive_timeout 30s;
}
```

Khi response hoàn tất, client có thể tái sử dụng kết nối TCP cho request khác. Nếu không có request mới trong thời gian giữ idle, Nginx có thể đóng kết nối.

**Nó không phải** thời gian tối đa để một request đang tải file hoặc đang xử lý backend hoàn tất. Một request đang hoạt động chịu các timeout tương ứng của nó.

### 8.2. Keepalive tới upstream

Khi Nginx proxy tới nhiều request trên cùng backend, có thể tái sử dụng kết nối upstream idle:

```nginx
upstream api_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_backend;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

`keepalive 32;` đặt giới hạn **số kết nối upstream idle được cache cho mỗi worker** trong nhóm theo cấu hình; nó không giới hạn tổng số kết nối đang hoạt động tới backend. Tổng số kết nối thực tế còn phụ thuộc concurrency, worker, request và giới hạn hệ thống.

Đặt rõ `proxy_http_version 1.1` và bỏ `Connection` theo ví dụ giúp tránh gửi `Connection: close` làm cản trở việc tái sử dụng kết nối. Kiểm tra tài liệu phiên bản Nginx đang dùng vì mặc định giao thức proxy có thể thay đổi theo phiên bản.

### 8.3. HTTP keepalive và TCP keepalive khác nhau

| Cơ chế | Tầng | Mục đích |
| --- | --- | --- |
| HTTP keepalive | HTTP/application | Tái sử dụng một kết nối cho nhiều request; giữ kết nối idle trong một khoảng |
| `keepalive 32` trong upstream | Nginx upstream connection pool | Cache một số kết nối upstream idle để dùng lại |
| TCP keepalive | TCP/kernel | Gửi probe trên kết nối idle để phát hiện một số kết nối chết theo chính sách hệ điều hành |
| `proxy_socket_keepalive on;` | Socket Nginx → upstream | Yêu cầu bật tùy chọn TCP `SO_KEEPALIVE` trên socket upstream khi được hỗ trợ |

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_socket_keepalive on;
}
```

`proxy_socket_keepalive on;` không thay `proxy_read_timeout`, không phải HTTP ping, và không đảm bảo phát hiện lỗi ngay lập tức. Khoảng probe TCP thường chịu cấu hình của hệ điều hành; phải đánh giá riêng.

### 8.4. Upstream keepalive và số kết nối

Nếu có 4 worker và `keepalive 32`, đừng diễn giải thành “backend chỉ nhận tối đa 32 kết nối”. Đây là số **kết nối idle có thể cache trong mỗi worker**, không phải tổng số active + idle và cũng không phải giới hạn toàn cụm. Nếu muốn giới hạn concurrency tới upstream, cần cân nhắc cơ chế giới hạn kết nối phù hợp, giới hạn ở backend hoặc tầng điều phối.

## 9. Bảng so sánh các directive timeout thường dùng

| Directive | Hướng/chặng | Loại thời gian | Default phổ biến |
| --- | --- | --- | --- |
| `proxy_connect_timeout` | Nginx → upstream | Thiết lập kết nối | `60s` |
| `proxy_send_timeout` | Nginx → upstream | Giữa các lần ghi request | `60s` |
| `proxy_read_timeout` | Upstream → Nginx | Giữa các lần đọc response | `60s` |
| `send_timeout` | Nginx → client | Giữa các lần ghi response | `60s` |
| `client_header_timeout` | Client → Nginx | Nhận request header | `60s` |
| `client_body_timeout` | Client → Nginx | Giữa các lần đọc request body | `60s` |
| `keepalive_timeout` | Client ↔ Nginx | Thời gian kết nối idle chờ request tiếp theo | `75s` |
| `proxy_next_upstream_timeout` | Nginx retry upstream | Cửa sổ thời gian cho phép thử server kế tiếp | `0` (không giới hạn bằng directive này) |

Giá trị mặc định là thông tin tham khảo cho Nginx phổ biến; cấu hình tại `http`/`server`/`location`, bản build hoặc các lớp proxy khác có thể thay đổi hành vi cuối cùng. Hãy xem cấu hình đang chạy và tài liệu của phiên bản trước khi dựa vào con số mặc định.

### 9.1. Context cấu hình

Những directive trong bài có context khác nhau:

| Directive | Context thường dùng |
| --- | --- |
| `proxy_connect_timeout` | `http`, `server`, `location` |
| `proxy_send_timeout` | `http`, `server`, `location` |
| `proxy_read_timeout` | `http`, `server`, `location` |
| `send_timeout` | `http`, `server`, `location` |
| `client_header_timeout` | `http`, `server` |
| `client_body_timeout` | `http`, `server`, `location` |
| `keepalive_timeout` | `http`, `server`, `location` |
| `proxy_next_upstream_timeout` | `http`, `server`, `location` |
| `keepalive` trong upstream | `upstream` |

Đặt directive đúng context. Nếu một `location` có khai báo riêng, hãy kiểm tra giá trị thực sự có hiệu lực ở location đó thay vì chỉ nhìn cấu hình cấp `http`.

## 10. Timeout tổng và ngân sách thời gian xuyên nhiều tầng

### 10.1. Timeout giữa hai thao tác không phải deadline tổng

Giả sử:

```nginx
proxy_read_timeout 30s;
```

Backend gửi một chunk mỗi 20 giây và tổng response kéo dài 10 phút. Vì khoảng chờ giữa hai lần đọc vẫn nhỏ hơn 30 giây, response có thể tiếp tục. Đây là hành vi đúng theo ngữ nghĩa timeout đọc.

Nếu muốn request phải hoàn thành trong 2 phút, cần một **deadline tổng** ở ứng dụng hoặc gateway hỗ trợ deadline phù hợp. Không thể biến `proxy_read_timeout 30s` thành deadline tổng bằng cách diễn giải lại directive.

### 10.2. Nhiều tầng có timeout riêng

Một hệ thống thực tế có thể là:

```text
Browser / SDK
   |
   v
CDN / WAF
   |
   v
External Load Balancer
   |
   v
Nginx edge
   |
   v
Service mesh / Internal proxy
   |
   v
Application backend
   |
   v
Database / Object storage
```

Một request có thể bị kết thúc bởi tầng có deadline/idle timeout ngắn hơn. Ví dụ:

| Tầng | Timeout ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Client SDK | 45s tổng | Client chờ tối đa bao lâu? |
| CDN | 60s idle origin | CDN có đóng kết nối nếu origin im lặng? |
| Nginx | `proxy_read_timeout 90s` | Nginx chờ bao lâu giữa hai lần đọc? |
| Backend | 120s deadline nghiệp vụ | Backend có tiếp tục xử lý sau khi client đã rời? |
| Database | 30s statement timeout | Truy vấn DB có bị hủy trước khi backend trả? |

Các con số trên chỉ minh họa; nếu client có deadline tổng 45s, tăng Nginx lên 90s không khiến client chờ 90s. Ngược lại, nếu backend tiếp tục chạy sau khi proxy đã đóng, tài nguyên có thể bị tiêu hao cho công việc không còn người nhận kết quả.

### 10.3. Chọn timeout theo deadline budget

Một cách thiết kế:

1. Xác định thời gian tối đa người dùng chấp nhận cho nghiệp vụ.
2. Trừ thời gian dự phòng cho client, CDN/LB, kết nối và truyền response.
3. Đặt deadline ứng dụng/backend phù hợp, tránh backend tiếp tục chạy vô hạn.
4. Đặt các idle timeout của proxy đủ để cho phép khoảng im lặng hợp lệ.
5. Đặt timeout retry nhỏ hơn ngân sách còn lại, tránh retry sau khi deadline đã gần hết.
6. Đo p95/p99 và lỗi timeout để điều chỉnh bằng số liệu thực.

Đối với API đồng bộ, timeout tổng của client và deadline backend nên có quan hệ rõ ràng. Với stream, idle timeout và heartbeat quan trọng hơn một deadline tổng ngắn; cần thiết kế riêng.

### 10.4. proxy_next_upstream_timeout không phải proxy_read_timeout

`proxy_next_upstream_timeout` quy định khoảng thời gian mà request có thể được chuyển sang upstream server kế tiếp. Nó không thay thế thời gian chờ response từ peer hiện tại. `proxy_next_upstream_tries` giới hạn số lần thử; `proxy_connect_timeout` và `proxy_read_timeout` vẫn điều khiển các giai đoạn kết nối/đọc tương ứng.

Nếu retry nhiều lần, tổng thời gian client phải chờ có thể bao gồm nhiều lần kết nối/đọc và overhead khác. Không cộng đơn giản các giá trị timeout rồi coi đó là deadline chính xác; đo hành vi thực tế và đặt ngân sách rõ.

## 11. Chọn timeout theo loại workload

### 11.1. API ngắn, request/response nhỏ

Đặc điểm: backend phản hồi nhanh, không có stream dài.

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 15s;
    send_timeout 15s;
}
```

Mục tiêu là phát hiện nhanh backend không kết nối được hoặc ngừng phản hồi, trong khi cho phép một biên độ hợp lý cho xử lý API. Cần đối chiếu SLA và p99 thực tế; không copy số này vào mọi hệ thống.

### 11.2. Upload tệp lớn

```nginx
location /upload/ {
    proxy_pass http://upload_backend;

    client_max_body_size 2g;
    client_body_timeout 120s;

    proxy_connect_timeout 5s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;

    # Chỉ bật khi backend thực sự hỗ trợ nhận body streaming.
    proxy_request_buffering off;
}
```

Phân tích:

- `client_body_timeout` cho phép khoảng chờ giữa các lần client gửi body.
- `proxy_send_timeout` cho phép khoảng chờ giữa các lần Nginx ghi request tới backend.
- `proxy_read_timeout` dành cho response backend sau khi upload hoặc trong quá trình xử lý.
- `client_max_body_size` giới hạn dung lượng upload.
- `proxy_request_buffering off` chuyển body tới upstream khi nhận; phải kiểm thử retry, xác thực và khả năng xử lý stream của backend.

Nếu backend chỉ xử lý sau khi nhận hết file, cân nhắc buffer mặc định và nơi lưu tạm; nếu cần tiến độ upload, ứng dụng nên trả trạng thái hoặc sự kiện rõ ràng.

### 11.3. Download lớn

```nginx
location /downloads/ {
    proxy_pass http://file_backend;

    proxy_read_timeout 5m;
    send_timeout 60s;

    # Cấu hình này phù hợp một số luồng truyền trực tiếp,
    # cần đo tác động đến kết nối upstream và client chậm.
    proxy_buffering on;
}
```

`proxy_read_timeout` phải đủ để upstream không im lặng quá lâu giữa các chunk. `send_timeout` bảo vệ Nginx khỏi client ngừng nhận dữ liệu quá lâu. Không đặt cả hai thành “thời gian tổng tải file”; file nhiều GiB có thể mất lâu hơn nhiều nếu vẫn tiến triển.

Nếu backend có thể trả Range và Nginx phục vụ file tĩnh, cân nhắc kiến trúc để giảm việc giữ backend connection cho mỗi download. Cần đảm bảo validator, Range và phiên bản file nhất quán.

### 11.4. Server-Sent Events (SSE)

SSE giữ một response HTTP mở và gửi event định kỳ. Cấu hình minh họa:

```nginx
location /events/ {
    proxy_pass http://event_backend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_read_timeout 1h;
    send_timeout 1m;
}
```

Backend nên phát heartbeat/comment hoặc event định kỳ **ngắn hơn** `proxy_read_timeout`. Nếu upstream im lặng quá một giờ, Nginx có thể đóng kết nối; tăng timeout không thay cho heartbeat nếu mạng trung gian có idle timeout ngắn hơn.

### 11.5. WebSocket

WebSocket sau handshake có thể duy trì kết nối lâu. Cấu hình cơ bản:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://ws_backend;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }
}
```

`proxy_read_timeout` có thể hết nếu backend không gửi dữ liệu qua kết nối trong thời gian quy định; heartbeat/ping-pong giúp duy trì luồng khi ứng dụng yêu cầu. `proxy_send_timeout` cũng quan trọng nếu Nginx không thể gửi dữ liệu tới upstream. Không mặc định một timeout 1h là đủ nếu CDN/LB phía trước chỉ cho kết nối idle 60 giây.

### 11.6. gRPC

gRPC dùng module và directive riêng, ví dụ:

```nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 30s;
    grpc_read_timeout 30s;
}
```

Các directive `grpc_connect_timeout`, `grpc_send_timeout`, `grpc_read_timeout` có ý nghĩa tương tự theo hướng kết nối/gửi/đọc của gRPC upstream. Không dùng `proxy_read_timeout` để thay cho directive gRPC trong location `grpc_pass`. Với streaming RPC, heartbeat/keepalive ở giao thức và timeout ở client/server cũng cần được phối hợp.

## 12. Buffering và timeout: hiểu mối quan hệ

### 12.1. Response buffering

`proxy_buffering` điều khiển cách Nginx đọc response từ upstream và đệm trước khi gửi tới client:

```nginx
location /stream/ {
    proxy_pass http://stream_backend;
    proxy_buffering off;
    proxy_read_timeout 5m;
}
```

- Khi bật buffering, Nginx có thể đọc upstream nhanh hơn nhịp client và dùng bộ nhớ/file tạm.
- Khi tắt buffering, việc chuyển dữ liệu gắn chặt hơn với nhịp gửi tới client; backend có thể bị giữ kết nối lâu hơn nếu client chậm.
- `proxy_read_timeout` vẫn liên quan đến khoảng im lặng khi đọc từ upstream; buffering off không biến nó thành deadline tổng.
- Buffering on không có nghĩa toàn bộ response lớn phải nằm trong RAM.

### 12.2. Request buffering

`proxy_request_buffering` điều khiển cách Nginx nhận body từ client trước khi chuyển tới backend. Nó không giống `proxy_buffering`, vốn điều khiển response từ backend.

| Directive | Hướng body | Câu hỏi |
| --- | --- | --- |
| `proxy_request_buffering` | Client → Nginx → upstream | Nginx buffer upload hay stream dần? |
| `proxy_buffering` | Upstream → Nginx → client | Nginx buffer response hay stream dần? |

Một endpoint upload streaming có thể tắt request buffering nhưng vẫn bật response buffering. Một endpoint SSE có thể bật request buffering (không có request body lớn) nhưng tắt response buffering. Chọn riêng theo workload.

## 13. Phối hợp timeout với retry và lỗi HTTP

### 13.1. Timeout có thể kích hoạt retry

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

Khi kết nối/đọc upstream gặp lỗi timeout phù hợp, Nginx có thể thử peer khác nếu còn điều kiện. Nhưng:

- `proxy_next_upstream_timeout` không phải thời gian đọc response.
- `proxy_next_upstream_tries` không đảm bảo peer khác luôn có sẵn.
- Nếu response đã được gửi tới client, Nginx không thể đổi upstream để viết lại response.
- Retry POST/LOCK/PATCH và request có side effect cần idempotency; không bật `non_idempotent` một cách tùy tiện.
- Một lần retry thành công có thể khiến client thấy 200 dù log vẫn có timeout từ peer đầu.

### 13.2. Một số status và dấu hiệu log

| Dấu hiệu | Nguyên nhân thường gặp | Nơi điều tra |
| --- | --- | --- |
| `408 Request Timeout` | Client gửi request header/body quá chậm hoặc không hoàn chỉnh | `client_header_timeout`, `client_body_timeout` |
| `502 Bad Gateway` | Lỗi kết nối/gửi/đọc upstream, response không hợp lệ hoặc lỗi gateway | Error log, connect/send, upstream status |
| `504 Gateway Timeout` | Nginx chờ upstream quá lâu theo timeout tương ứng | `proxy_connect_timeout`, `proxy_read_timeout` |
| `499` trong access log | Client đóng request trước khi Nginx hoàn tất | Client, CDN/LB timeout, người dùng hủy |
| Connection reset/closed | Một phía đóng socket hoặc mạng bị ngắt | Cả hai đầu, error log và network |
| Client nhận response bị cắt | Timeout/disconnect sau khi đã gửi một phần body | `send_timeout`, upstream logs, client logs |

`499` là mã log không chuẩn mà Nginx thường dùng để biểu thị client đóng request; không nên coi đó là HTTP response status mà client nhận được.

## 14. Lab: quan sát proxy_read_timeout với backend streaming chậm

Lab dùng một HTTP backend Python cục bộ và Nginx proxy riêng. Nó minh họa **khoảng im lặng giữa các lần đọc**, không mô phỏng toàn bộ tải production.

### 14.1. Backend phát từng chunk

Tạo file `/tmp/slow_backend.py` trong môi trường Linux lab:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/slow":
            self.send_error(404)
            return

        chunks = [b"chunk-1\n", b"chunk-2\n", b"chunk-3\n", b"chunk-4\n"]
        body_length = sum(len(chunk) for chunk in chunks)

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(body_length))
        self.end_headers()

        for chunk in chunks:
            time.sleep(1)
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except BrokenPipeError:
                break

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

ThreadingHTTPServer(("127.0.0.1", 19000), Handler).serve_forever()
```

Chạy backend:

```bash
python3 /tmp/slow_backend.py
```

Backend gửi một chunk mỗi giây. Nếu muốn thử timeout, thay `time.sleep(1)` thành `time.sleep(4)` rồi khởi động lại backend. Thực hiện thay đổi chỉ trong file lab.

### 14.2. Cấu hình Nginx proxy

Lưu cấu hình riêng thành `/tmp/nginx-timeout-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-timeout-lab.pid;
error_log /tmp/nginx-timeout-lab-error.log info;

events {
    worker_connections 256;
}

http {
    log_format timeout_lab
        '$time_iso8601 "$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /tmp/nginx-timeout-lab-access.log timeout_lab;

    upstream slow_backend {
        server 127.0.0.1:19000;
        keepalive 8;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://slow_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_connect_timeout 2s;
            proxy_send_timeout 5s;
            proxy_read_timeout 2s;
        }
    }
}
```

Kiểm tra và khởi động đúng instance lab:

```bash
sudo nginx -t -c /tmp/nginx-timeout-lab.conf
sudo nginx -c /tmp/nginx-timeout-lab.conf
```

Không dán nguyên khối `events`/`http` vào cấu hình Nginx production đang có các context đó; file này dùng PID/log/cổng riêng cho lab.

### 14.3. Thử khi chunk cách nhau một giây

```bash
curl -i http://127.0.0.1:18080/slow
tail -n 30 /tmp/nginx-timeout-lab-access.log
```

Với `proxy_read_timeout 2s` và backend phát dữ liệu mỗi 1s, response thường hoàn tất vì khoảng im lặng giữa các lần đọc nhỏ hơn timeout. Tổng thời gian response vẫn có thể dài hơn 2 giây.

### 14.4. Thử khi chunk cách nhau bốn giây

Sửa backend thành `time.sleep(4)` và khởi động lại. Gọi:

```bash
curl -i --max-time 15 http://127.0.0.1:18080/slow
tail -n 50 /tmp/nginx-timeout-lab-error.log
tail -n 50 /tmp/nginx-timeout-lab-access.log
```

Vì khoảng chờ giữa các lần đọc vượt `proxy_read_timeout 2s`, Nginx có thể kết thúc upstream request trước khi chunk tiếp theo đến. Client có thể thấy 504 hoặc response bị đóng tùy thời điểm header/body đã được gửi.

`--max-time 15` là giới hạn **tổng thời gian thao tác của curl**, một đồng hồ phía client khác với timeout đọc của Nginx.

### 14.5. Thử connect refused và connect timeout khác nhau

Dừng Python backend rồi gọi:

```bash
curl -i http://127.0.0.1:18080/slow
```

Port đóng thường dẫn tới connection refused nhanh. Đó là lỗi thiết lập kết nối nhưng không nhất thiết chờ đủ `proxy_connect_timeout 2s`.

Muốn mô phỏng connect timeout thật, cần một mạng lab có thể drop gói TCP tới một IP/port thử nghiệm; không thay firewall hoặc route trên máy production để tạo lỗi. Ghi lại thời gian kết nối và error log để phân biệt hai tình huống.

### 14.6. Dừng đúng tiến trình lab

```bash
sudo nginx -s quit -c /tmp/nginx-timeout-lab.conf
```

Dừng Python bằng Ctrl+C ở terminal đang chạy backend. Không dùng `systemctl restart nginx` để dọn một instance lab có PID riêng.

## 15. Công cụ kiểm thử và cách đọc số liệu

### 15.1. curl có các timeout riêng phía client

`curl` có những tùy chọn hữu ích:

```bash
# Thời gian tối đa để thiết lập kết nối phía curl.
curl --connect-timeout 2 -i https://api.example.test/health

# Thời gian tối đa cho toàn bộ thao tác curl.
curl --max-time 20 -i https://api.example.test/report

# Giới hạn tốc độ nhận để mô phỏng client đọc chậm.
curl --limit-rate 10k -o /tmp/download.bin \
  https://download.example.test/large.bin
```

`--connect-timeout` và `--max-time` thuộc **curl**, không phải directive Nginx. Nếu curl timeout sau 20 giây, không thể chỉ từ đó kết luận Nginx có `proxy_read_timeout 20s`; client có thể đã hết deadline trước.

### 15.2. Ghi log các giai đoạn upstream

Ví dụ trong `http`:

```nginx
log_format upstream_timing
    '$time_iso8601 "$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/upstream-timing.log upstream_timing;

    location /api/ {
        proxy_pass http://api_backend;
    }
}
```

Cách đọc:

| Biến | Ý nghĩa |
| --- | --- |
| `$request_time` | Tổng thời gian xử lý request ở Nginx từ khi đọc byte đầu tiên của client |
| `$upstream_connect_time` | Thời gian thiết lập kết nối tới upstream |
| `$upstream_header_time` | Thời gian đến khi nhận header response upstream |
| `$upstream_response_time` | Thời gian tương tác với upstream tới khi hoàn tất response |
| `$upstream_addr` | Địa chỉ backend đã thử; có thể nhiều giá trị khi retry |
| `$upstream_status` | Status của các lần upstream nếu có |

Các biến `$upstream_*` có thể chứa nhiều giá trị khi retry; cần đọc cùng nhau. `$upstream_header_time` lớn thường gợi ý backend chậm trả header đầu tiên hoặc Nginx chờ upstream; `$upstream_response_time` lớn có thể bao gồm quá trình stream body dài. Không kết luận mọi chênh lệch đều là thời gian xử lý ứng dụng: còn có network, buffering và lần retry.

### 15.3. Đọc error log theo giai đoạn

Một số thông báo thường gặp:

```text
while connecting to upstream
while sending request to upstream
while reading response header from upstream
while reading upstream
while sending to client
client timed out while reading client request headers
client timed out while reading client request body
```

Các cụm từ này giúp định vị chặng:

- `while connecting to upstream`: kiểm tra DNS/IP/port, route, firewall và `proxy_connect_timeout`.
- `while sending request to upstream`: kiểm tra backend có đọc request, upload lớn, `proxy_send_timeout`.
- `while reading response header/body`: kiểm tra thời gian xử lý backend, response streaming và `proxy_read_timeout`.
- `while sending to client`: kiểm tra client chậm, đường mạng và `send_timeout`.
- `reading client request headers/body`: kiểm tra client gửi nhỏ giọt và các timeout phía client.

Thông báo cụ thể tùy phiên bản, trạng thái và hệ điều hành. Đừng chỉ grep chữ “timeout” mà bỏ qua phần mô tả giai đoạn.

## 16. Lỗi cấu hình và chẩn đoán thường gặp

| Triệu chứng | Nhầm lẫn thường gặp | Hướng điều tra |
| --- | --- | --- |
| Tăng `proxy_connect_timeout` nhưng API vẫn 504 sau khi backend xử lý lâu | Lỗi nằm ở thời gian đọc response | `proxy_read_timeout`, log header time, backend trace |
| Tăng `proxy_read_timeout` nhưng upload vẫn bị ngắt | Client ngừng gửi body hoặc Nginx không gửi được tới backend | `client_body_timeout`, `proxy_send_timeout` |
| Tăng `send_timeout` nhưng backend vẫn bị timeout | Nginx chờ backend, không phải client | `proxy_read_timeout` và upstream log |
| File lớn bị ngắt dù tổng thời gian ngắn | Client có khoảng không nhận dữ liệu vượt send timeout | Đo tốc độ client và khoảng im lặng |
| API stream chạy lâu hơn timeout nhưng vẫn thành công | Khoảng giữa các lần đọc không vượt ngưỡng | Hành vi đúng của `proxy_read_timeout` |
| WebSocket tự đóng khi không có event | Thiếu heartbeat hoặc timeout ở proxy/LB | Ping/pong, `proxy_read_timeout`, timeout CDN |
| Nginx trả 504 trong khi backend cuối cùng vẫn hoàn tất | Proxy đã hết timeout trước backend | Deadline/cancel propagation, backend log |
| Client log timeout nhưng Nginx access log 200 | Client có deadline ngắn hơn hoặc đóng sau khi nhận response | Curl/client timeout, timestamp các tầng |
| Kết nối upstream nhiều nhưng backend khỏe | Không có keepalive hoặc upstream đóng idle socket | `upstream keepalive`, HTTP version, Connection header |
| Upload retry bị lỗi/trùng dữ liệu | Request body đã gửi một phần tới upstream | Buffering, idempotency, transaction |
| Nginx giữ nhiều kết nối idle | `keepalive_timeout` hoặc pool idle quá dài | Phân biệt idle với active, kiểm tra worker và pool |
| `nginx -t` thành công nhưng request vẫn timeout | Cú pháp hợp lệ, runtime hoặc timeout ở tầng khác | Error log, metrics, network trace, backend trace |

### 16.1. Quy trình điều tra có thứ tự

1. Ghi nhận request ID, thời điểm bắt đầu và kết thúc.
2. Xác định client còn kết nối hay đã đóng trước.
3. Xem `$upstream_addr` và số lần thử.
4. Xác định timeout xảy ra ở **connect, send, read hay send-to-client**.
5. So sánh `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time` và `$request_time`.
6. Đối chiếu log ứng dụng/backend để biết request đã được nhận và xử lý đến đâu.
7. Kiểm tra timeout CDN/LB/client/database và deadline tổng.
8. Thay một giá trị có mục tiêu, chạy test, quan sát p95/p99 và tỷ lệ timeout trước/sau.

Không tăng đồng loạt mọi timeout vì có thể chỉ làm hệ thống giữ kết nối treo lâu hơn, tiêu hao worker/socket và che một backend đang bị nghẽn.

## 17. Bài tập thực hành

### Bài tập A — Chọn directive đúng

Một request gặp các hiện tượng:

1. Nginx không hoàn tất TCP connect tới backend trong 2 giây.
2. Backend đã nhận upload nhưng Nginx ghi body tới upstream bị nghẽn.
3. Backend không gửi byte response mới trong 45 giây.
4. Client không đọc response trong 90 giây.
5. Client upload body nhưng ngừng gửi byte trong 70 giây.

**Yêu cầu:** ghép mỗi tình huống với directive phù hợp.

**Đáp án:**

| Tình huống | Directive |
| --- | --- |
| 1 | `proxy_connect_timeout` |
| 2 | `proxy_send_timeout` |
| 3 | `proxy_read_timeout` |
| 4 | `send_timeout` |
| 5 | `client_body_timeout` |

### Bài tập B — Tổng thời gian hay khoảng im lặng?

Nginx cấu hình `proxy_read_timeout 30s`. Backend stream 1 chunk mỗi 20 giây trong 8 phút.

**Câu hỏi:** Request có nhất thiết timeout sau 30 giây không?

**Đáp án:** Không. Timeout đo khoảng giữa hai lần đọc liên tiếp; nếu mỗi chunk tiếp tục đến trong vòng 30 giây thì response có thể kéo dài 8 phút.

### Bài tập C — Backend xử lý lâu trước byte đầu

API tạo báo cáo mất 75 giây trước khi trả response header. Nginx dùng `proxy_connect_timeout 2s` và `proxy_read_timeout 30s`.

**Yêu cầu:** directive nào có khả năng gây timeout và vì sao?

**Đáp án:** `proxy_read_timeout` vì backend không gửi response trong khoảng chờ đọc. Connect đã thành công; tăng `proxy_connect_timeout` không giải quyết thời gian xử lý. Cần xem lại deadline nghiệp vụ, chuyển tác vụ sang async hoặc điều chỉnh read timeout có căn cứ.

### Bài tập D — Phân biệt HTTP keepalive

Nhóm đặt `keepalive_timeout 10s` và kết luận mọi request phải hoàn tất trong 10 giây.

**Yêu cầu:** giải thích lỗi hiểu.

**Đáp án:** `keepalive_timeout` giữ kết nối client idle để chờ request tiếp theo sau response; nó không phải thời hạn của request đang xử lý. Request đang hoạt động chịu timeout riêng.

### Bài tập E — Upload buffering

Một client upload file 4 GiB. Nhóm tắt `proxy_request_buffering` nhưng vẫn cấu hình `proxy_send_timeout 10s`.

**Câu hỏi:** tại sao upload có thể bị ngắt dù client vẫn gửi đều?

**Đáp án:** Nginx stream request body tới upstream; nếu backend không đọc đủ nhanh và khoảng giữa các lần ghi vượt 10s, `proxy_send_timeout` có thể hết. Cần đo tốc độ đọc backend và chọn timeout/buffering phù hợp, không chỉ nhìn tốc độ client.

### Bài tập F — Retry sau timeout

Một POST tạo giao dịch đã được backend xử lý, nhưng response bị mất. Nginx retry sang backend thứ hai.

**Yêu cầu:** rủi ro và biện pháp?

**Đáp án:** Có thể tạo giao dịch trùng nếu backend thứ nhất đã commit. Dùng idempotency key, transaction và thiết kế retry an toàn; không bật retry non-idempotent thiếu kiểm soát.

### Bài tập G — Tìm tầng timeout ngắn nhất

Client SDK có deadline 20s, CDN idle timeout 30s, Nginx `proxy_read_timeout 60s`, backend deadline 50s.

**Câu hỏi:** vì sao tăng Nginx lên 120s không giúp client đợi lâu hơn?

**Đáp án:** Client vẫn có deadline tổng 20s và có thể hủy request trước. Deadline của client là một giới hạn khác; cần thiết kế ngân sách xuyên tầng và truyền deadline/cancel phù hợp.

## 18. Checklist triển khai timeout

- [ ] Đã xác định rõ timeout thuộc kết nối client hay kết nối Nginx → upstream.
- [ ] `proxy_connect_timeout` phù hợp thời gian thiết lập kết nối thực tế.
- [ ] `proxy_send_timeout` phù hợp khoảng chờ khi Nginx ghi request tới backend.
- [ ] `proxy_read_timeout` được chọn theo khoảng im lặng tối đa hợp lệ của backend.
- [ ] `send_timeout` cho phép client chậm hợp lý nhưng không giữ socket treo vô hạn.
- [ ] `client_header_timeout` và `client_body_timeout` bảo vệ Nginx trước client gửi nhỏ giọt.
- [ ] `client_max_body_size` được cấu hình riêng theo kích thước upload, không nhầm với timeout.
- [ ] `keepalive_timeout` được hiểu là thời gian idle, không phải deadline request.
- [ ] Upstream HTTP keepalive được cấu hình đúng nếu cần tái sử dụng kết nối; không nhầm pool idle với giới hạn tổng connection.
- [ ] TCP keepalive (`proxy_socket_keepalive`) không bị nhầm với HTTP keepalive hoặc read timeout.
- [ ] Upload/stream/download/WebSocket/gRPC có chính sách riêng theo workload.
- [ ] `proxy_buffering` và `proxy_request_buffering` được chọn theo đúng chiều response/request.
- [ ] Retry có giới hạn và không gây thao tác trùng cho POST/ghi dữ liệu.
- [ ] Timeout của client, CDN, LB, Nginx, backend và database được đối chiếu theo deadline budget.
- [ ] Log có request ID, upstream address/status và timing; error log xác định được giai đoạn lỗi.
- [ ] Đã thử cả backend refused, backend chậm, client chậm và stream có heartbeat trong môi trường lab.
- [ ] Chạy `nginx -t` trước reload, kiểm tra log sau reload và theo dõi p95/p99.

---

### Ghi nhớ

**`proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout` và `send_timeout` đo các giai đoạn khác nhau.** Connect timeout chờ thiết lập kết nối tới upstream; send timeout của proxy chờ giữa các lần ghi request tới backend; read timeout chờ giữa các lần đọc response từ backend; `send_timeout` chờ giữa các lần ghi response tới client. `client_header_timeout` và `client_body_timeout` lại bảo vệ chiều client gửi request.

Nhiều timeout đọc/ghi của Nginx là **khoảng chờ giữa các thao tác I/O**, không phải thời gian tổng của request. Vì vậy, một response stream dài có thể hợp lệ nếu dữ liệu tiếp tục tiến triển, còn một backend chỉ im lặng lâu trước byte đầu tiên vẫn có thể timeout. Hãy xác định đúng chặng, workload, deadline ở các tầng và bằng chứng log trước khi thay đổi giá trị; tăng mọi timeout cùng lúc thường chỉ giữ kết nối lỗi lâu hơn mà không sửa nguyên nhân.
