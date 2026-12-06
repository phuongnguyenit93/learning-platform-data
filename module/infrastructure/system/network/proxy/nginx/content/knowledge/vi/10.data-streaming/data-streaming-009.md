# Server-Sent Events: bộ đệm, thời gian chờ và phát hiện ngắt kết nối

## 1. Tình huống: backend phát sự kiện nhưng trình duyệt không nhận ngay

Một ứng dụng theo dõi tiến độ xử lý đơn hàng dùng **Server-Sent Events (SSE)** để gửi trạng thái từ server đến trình duyệt theo thời gian thực. Kết nối trực tiếp vào backend `http://127.0.0.1:3000/events` hiển thị sự kiện liên tục, nhưng sau khi đặt Nginx ở phía trước, người dùng phải đợi lâu rồi mới thấy nhiều sự kiện dồn một lượt. Ở một môi trường khác, kết nối bị ngắt sau khoảng một phút dù Nginx đang hoạt động bình thường.

Đó có thể là hai vấn đề khác nhau:

1. **Bộ đệm (buffering):** Nginx, backend, middleware hoặc một proxy phía trước giữ dữ liệu thay vì chuyển từng đợt tới client khi có dữ liệu.
2. **Thời gian chờ (timeout):** một thành phần cho rằng kết nối đã nhàn rỗi quá lâu khi không có byte nào truyền qua.
3. **Phát hiện ngắt kết nối:** trình duyệt đã rời trang hoặc mạng ngắt, nhưng ứng dụng vẫn giữ subscription/timer, hoặc không biết cách cho client kết nối lại và tiếp tục từ sự kiện đã nhận.

Bài thuộc chương **Truyền dữ liệu** trong mô-đun **NETWORK_PROXY_NGINX**, tập trung vào Nginx làm web server và reverse proxy. Các cơ chế này liên quan trực tiếp tới `location`, `upstream`, TLS/HTTPS, cân bằng tải, logging, kiểm soát truy cập, cache và vận hành cùng những giao thức có kết nối dài như WebSocket hay gRPC.

**Sau bài học, người học có thể:**

1. Giải thích SSE là gì, phân biệt với polling, WebSocket và gRPC streaming.
2. Mô tả cú pháp dòng `data:`, `event:`, `id:`, `retry:` và heartbeat dạng comment.
3. Giải thích tại sao `proxy_buffering off` và `X-Accel-Buffering: no` có thể giảm độ trễ phát sự kiện.
4. Chọn và kiểm chứng `proxy_read_timeout` theo khoảng thời gian giữa hai lần backend gửi dữ liệu, thay vì hiểu là thời gian sống tối đa của stream.
5. Phân biệt timeout ở Nginx, backend, load balancer, CDN, trình duyệt và mạng.
6. Phát hiện ngắt kết nối bằng tín hiệu phù hợp, xử lý reconnect/`Last-Event-ID` và tránh leak tài nguyên.
7. Cấu hình, kiểm thử và chẩn đoán một đường SSE Nginx → backend dựa trên log và thời điểm nhận từng sự kiện.

## 2. SSE hoạt động như thế nào?

SSE là cơ chế **server → client một chiều** qua HTTP. Client gửi một HTTP request, server trả response với nội dung `text/event-stream` rồi **giữ response mở** để gửi những sự kiện mới theo thời gian.

~~~mermaid
sequenceDiagram
    participant B as Browser EventSource
    participant N as Nginx reverse proxy
    participant A as Backend /events
    B->>N: GET /events
    N->>A: GET /events
    A-->>N: 200 Content-Type: text/event-stream
    N-->>B: HTTP response headers
    loop Khi có thay đổi hoặc heartbeat
        A-->>N: data: ... + dòng trống
        N-->>B: Chuyển các byte sự kiện sớm
    end
    Note over B,A: Response có thể mở lâu; không phải một HTTP request mới mỗi sự kiện
~~~

Với trình duyệt, API tích hợp thường là `EventSource`:

~~~javascript
const events = new EventSource("/events");

events.onmessage = (message) => {
  console.log("Event:", message.data);
};

events.onerror = () => {
  console.log("SSE error; EventSource may reconnect automatically");
};
~~~

`EventSource` thường tự mở lại kết nối khi bị mất, theo quy tắc của trình duyệt và nội dung SSE. Không đồng nghĩa mọi lỗi đều được phục hồi; server có thể yêu cầu dừng retry (ví dụ trả HTTP 204), việc xác thực có thể thất bại hoặc mạng có thể không khả dụng.

### SSE không phải WebSocket

| Tiêu chí | SSE | WebSocket |
| --- | --- | --- |
| Hướng dữ liệu chính | Server → client. | Hai chiều qua một phiên WebSocket. |
| Giao diện trình duyệt phổ biến | `EventSource`. | `WebSocket`. |
| Cấu trúc | HTTP response `text/event-stream`, dữ liệu văn bản UTF-8. | Giao thức WebSocket với frame riêng sau handshake. |
| HTTP `Upgrade` | Không cần WebSocket Upgrade. | Với WebSocket qua HTTP/1.1, dùng cơ chế Upgrade. |
| Tự động reconnect ở client API | `EventSource` có cơ chế reconnect. | Ứng dụng thường tự tổ chức reconnect. |
| Kiểu ứng dụng | Thông báo, tiến độ job, dashboard, log/ticker. | Chat hai chiều, trò chơi, tương tác thời gian thực. |

gRPC server streaming cũng chuyển nhiều thông điệp từ backend đến client, nhưng dùng giao thức, framing và thường HTTP/2 khác SSE. Không đổi `grpc_pass` thành `proxy_pass` hoặc thêm WebSocket Upgrade chỉ vì các hệ thống đều “stream dữ liệu”.

### Vì sao một HTTP response có thể tồn tại lâu?

Server gửi HTTP status + headers một lần, rồi viết nhiều phần body theo thời gian. Với HTTP/1.1, response có thể được truyền bằng cơ chế chunked khi phù hợp; với HTTP/2, byte body nằm trong DATA frames. **Ranh giới chunk HTTP hoặc frame HTTP/2 không phải ranh giới sự kiện SSE**: trình duyệt phân tích các dòng và dòng trống trong body để tách sự kiện.

Không bắt buộc tắt HTTP chunked encoding để SSE hoạt động. Điều quan trọng là **các byte sự kiện được đẩy qua đủ các tầng và có cấu trúc SSE hợp lệ**.

## 3. Định dạng text/event-stream và các trường quan trọng

Một HTTP response SSE thường có các header:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform
~~~

Response body là một luồng văn bản UTF-8 có cú pháp dòng. Ví dụ minh họa (mỗi sự kiện kết thúc bằng **một dòng trống**):

~~~text
retry: 3000

id: 101
event: progress
data: {"jobId":"J-42","percent":10}

id: 102
event: progress
data: {"jobId":"J-42","percent":35}

: keepalive

id: 103
event: done
data: {"jobId":"J-42","result":"ok"}

~~~

Ý nghĩa:

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `data: ...` | Dữ liệu của sự kiện. | Một sự kiện có thể có nhiều dòng `data:`; client ghép các dòng bằng newline. |
| `event: progress` | Loại sự kiện tùy chọn. | Client đăng ký bằng `addEventListener("progress", handler)`. |
| `id: 102` | ID của sự kiện dùng để hỗ trợ nối lại. | Phải có chiến lược ID ổn định nếu cần replay chính xác. |
| `retry: 3000` | Gợi ý thời gian reconnect tính bằng mili giây. | Chỉ có giá trị nguyên hợp lệ được xử lý theo giao thức. |
| `: keepalive` | Dòng comment; thường dùng heartbeat. | Không tạo sự kiện dữ liệu ứng dụng khi chỉ có comment. |
| Dòng trống | Kết thúc block sự kiện. | Thiếu dòng trống có thể khiến client chờ thêm và chưa dispatch event. |

Trong ví dụ `event: progress`, listener dùng `events.addEventListener("progress", ...)` thay vì chỉ `onmessage`. `onmessage` dành cho các event mặc định không đặt tên loại khác.

**Lỗi định dạng phổ biến:** server ghi `data: {...}\n` nhưng không ghi thêm `\n` để kết thúc sự kiện. Nginx có thể đã gửi byte đến browser, nhưng `EventSource` chưa dispatch vì block SSE chưa hoàn chỉnh. Vì vậy cần phân biệt **đã tới socket** với **đã được browser phát thành event**.

### Heartbeat phải thật sự được gửi ra mạng

Một comment heartbeat phổ biến:

~~~text
: heartbeat

~~~

Trên wire, biểu diễn bằng chuỗi `": heartbeat\n\n"`. Nó không thay đổi dữ liệu ứng dụng nhưng khiến kết nối có byte mới. Nếu backend chưa flush, Nginx đang buffer hoặc proxy ngoài Nginx tiếp tục giữ dữ liệu, heartbeat **không đến được chặng tiếp theo** và không giải quyết được timeout.

## 4. Vì sao proxy buffering làm SSE đến chậm?

Nginx HTTP proxy module có cơ chế **đọc và đệm response từ upstream** để tăng hiệu quả của nhiều loại request thông thường. Với tải HTML/JSON ngắn, buffering có thể giúp backend kết thúc nhanh và Nginx tự chuyển response cho client.

Với SSE, mục tiêu lại khác: **client phải nhận từng sự kiện sớm, không đợi tích lũy response**. Nếu Nginx buffer response trước khi chuyển tiếp, độ trễ hiển thị có thể tăng dù backend đã gọi hàm ghi sự kiện.

~~~mermaid
flowchart LR
    A["Backend\nwrite event 1, 2, 3"] --> N["Nginx"]
    N --> D{"Response buffering"}
    D -->|"Bật"| Q["Có thể tích lũy byte\ntrong buffer"]
    D -->|"Tắt"| F["Chuyển tiếp dữ liệu sớm\nkhi Nginx nhận được"]
    Q --> C["Browser nhận trễ"]
    F --> B["Browser nhận gần thời điểm phát"]
~~~

Sơ đồ nói về **độ trễ của các byte response**. Ngay cả khi Nginx không buffer, vẫn có thể có buffer ở thư viện ứng dụng, middleware nén, TLS, kernel, CDN hoặc trình duyệt.

### `proxy_buffering off`

Trong location chỉ dành cho SSE:

~~~nginx
location = /events {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
}
~~~

Khi `proxy_buffering off`, Nginx cố chuyển response từ upstream tới client **ngay khi nhận được**, thay vì đọc trước toàn bộ hoặc tích trữ vào các proxy response buffers như chế độ bật. Điều này giảm buffering tại **chính Nginx**, nhưng không có nghĩa từng lệnh `write()` ở backend sẽ trở thành một packet mạng riêng hoặc xuất hiện tức thì trên màn hình.

**Không nhầm với `proxy_request_buffering`.** Directive đó điều khiển **body của request client gửi tới upstream**, không phải response SSE server gửi về client. Đổi `proxy_request_buffering off` không thay thế được `proxy_buffering off`.

### `X-Accel-Buffering: no` từ backend

Một số ứng dụng muốn yêu cầu Nginx bỏ buffering cho **riêng response SSE**, thay vì cấu hình tắt cho cả location:

~~~http
Content-Type: text/event-stream
X-Accel-Buffering: no
Cache-Control: no-cache, no-transform
~~~

Nginx có thể dùng response header `X-Accel-Buffering: no` do upstream gửi để điều khiển response buffering của proxy. **Nhưng phải kiểm tra cấu hình `proxy_ignore_headers`**, vì nó có thể khiến Nginx bỏ qua header điều khiển này.

Điểm cần phân biệt:

- `proxy_buffering off;` là cấu hình quyết định tại Nginx cho những response nằm trong context tương ứng.
- `X-Accel-Buffering: no` là tín hiệu **backend → Nginx** cho response.
- Header `X-Accel-Buffering` thường được Nginx xử lý nội bộ và không tự động là một header cuối cùng mà browser phải nhìn thấy.
- Không phải CDN hoặc reverse proxy bất kỳ đều hiểu `X-Accel-Buffering` của Nginx.

Dùng cả cấu hình Nginx `proxy_buffering off;` và backend header `X-Accel-Buffering: no` trong lab giúp thể hiện ý định rõ ràng; khi đánh giá production cần xác định nơi nào thực sự quản lý buffering.

### Compression và cache cũng có thể làm trễ

Nén gzip có thể thay đổi cách dữ liệu được gom và flush; một số middleware/framework cũng nén body theo buffer. Tại route SSE, cần xem xét tắt nén để giảm độ phức tạp:

~~~nginx
location = /events {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
    gzip off;
}
~~~

`gzip off` tắt gzip do module gzip của Nginx thực hiện ở ngữ cảnh tương ứng; nếu **backend tự gửi Content-Encoding gzip** thì cần xử lý ở backend hoặc điều khiển header yêu cầu nén, không nghĩ Nginx `gzip off` luôn có thể giải nén/loại bỏ luồng upstream.

SSE là response dài và có thể mang dữ liệu riêng theo người dùng. Trừ khi có thiết kế cache rất cụ thể, **đừng cache response SSE**:

~~~nginx
proxy_cache off;
~~~

Bên backend có thể gửi `Cache-Control: no-cache, no-transform`. `no-transform` là một tín hiệu hữu ích để trung gian tránh biến đổi nội dung; không nên dựa vào header đó để chắc chắn mọi proxy/CDN đã ngừng buffering.

## 5. Một cấu hình Nginx SSE cơ bản và vai trò từng directive

Ví dụ dành cho một Nginx HTTP reverse proxy chuyển tiếp route SSE `/events` tới backend HTTP ở loopback:

~~~nginx
upstream notification_service {
    server 127.0.0.1:3000;
}

server {
    listen 127.0.0.1:8080;
    server_name sse.example.test;

    location = /events {
        proxy_pass http://notification_service;

        # Giữ đúng Host và thông tin client trong phạm vi trust phù hợp.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Có thể chỉ định rõ HTTP/1.1 ở chặng tới backend.
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Các lựa chọn liên quan trực tiếp tới streaming.
        proxy_buffering off;
        proxy_cache off;
        gzip off;

        # Timeout khi upstream im lặng quá lâu giữa các lần đọc.
        proxy_read_timeout 75s;

        # Không giữ upstream sau khi client đóng, trừ khi có lý do đặc biệt.
        proxy_ignore_client_abort off;
    }
}
~~~

**Ngữ cảnh:** `upstream` và `server` phải nằm trong `http`. Nếu tệp `*.conf` đã được include ở `http`, không lồng thêm `http { ... }`. Ví dụ giả định backend phát SSE đúng, cổng 8080 chưa bị chiếm và bạn đang thử trên môi trường lab; không mở public listener không có TLS/xác thực ngoài kế hoạch.

| Directive | Lý do dùng trong ví dụ | Không nên hiểu nhầm |
| --- | --- | --- |
| `location = /events` | Giới hạn thay đổi buffer/timeout vào đúng endpoint. | Không bao phủ `/events/` hay các route khác. |
| `proxy_pass http://notification_service;` | Chuyển request sang backend. | Không tự tạo SSE nếu backend trả JSON xong đóng kết nối. |
| `proxy_http_version 1.1` | Chỉ định HTTP/1.1 ở chặng Nginx → backend khi phù hợp. | Không đồng nghĩa client bắt buộc dùng HTTP/1.1; client có thể dùng HTTP/2 đến Nginx. |
| `proxy_set_header Connection "";` | Không gửi header hop-by-hop `Connection` đã được Nginx đặt mặc định ở chặng proxy. | Không phải WebSocket Upgrade; SSE không cần `Upgrade`. |
| `proxy_buffering off` | Tránh tích lũy response SSE trong proxy buffering của Nginx. | Không tắt buffer trong backend hoặc CDN khác. |
| `proxy_cache off` | Không dùng proxy cache tại route SSE. | Không thay thế toàn bộ chính sách cache của CDN/browser. |
| `gzip off` | Tránh nén gzip do Nginx thực hiện tại route. | Không tự sửa response đã gzip từ upstream. |
| `proxy_read_timeout 75s` | Cho phép tối đa một khoảng không đọc được dữ liệu từ upstream trước khi timeout. | Không giới hạn tổng tuổi thọ SSE ở 75 giây. |
| `proxy_ignore_client_abort off` | Khi client bỏ kết nối, Nginx không cố tiếp tục giữ proxy request chỉ vì client đã rời. | Không bảo đảm backend phát hiện disconnect ngay lập tức. |

Về thông tin IP, `$remote_addr` chỉ là IP peer mà Nginx coi là client theo cấu hình Real IP hiện có; khi nằm sau LB/CDN, phải xác định **trusted proxies** trước khi dùng XFF cho authentication, rate limit hoặc audit.

## 6. Hiểu đúng proxy_read_timeout và các timeout khác

### `proxy_read_timeout` đo khoảng im lặng, không đo tuổi thọ tổng của SSE

`proxy_read_timeout` xác định timeout **giữa hai thao tác đọc liên tiếp từ upstream**. Nếu backend không truyền byte nào trong khoảng đó, Nginx có thể đóng kết nối upstream; nếu response đã bắt đầu, client thường thấy stream bị ngắt thay vì một HTTP 504 mới có thể gửi hợp lệ.

Ví dụ:

~~~nginx
location = /events {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
    proxy_read_timeout 75s;
}
~~~

Nếu backend phát một heartbeat mỗi **15 giây**, khoảng im lặng từ upstream thường ngắn hơn 75 giây và stream có thể kéo dài hàng giờ nếu các chặng khác cho phép. Nhưng nếu backend không ghi gì trong **hơn 75 giây**, Nginx có thể đóng kết nối vì idle read timeout.

**75 giây không phải giới hạn tổng thời gian request.** Một SSE stream có thể kéo dài hơn nhiều nếu liên tục có dữ liệu.

### Đọc các timeout liên quan theo từng chặng

| Timeout / giới hạn | Bảo vệ thao tác nào? | Có phải thời lượng tối đa của SSE không? |
| --- | --- | --- |
| `proxy_connect_timeout` | Thời gian thiết lập kết nối Nginx → backend. | Không. |
| `proxy_send_timeout` | Khoảng chờ giữa các thao tác ghi request từ Nginx tới backend. | Không; SSE chủ yếu là response từ backend. |
| `proxy_read_timeout` | Khoảng chờ giữa các lần đọc response từ backend. | Không; là idle read timeout. |
| `send_timeout` | Khoảng chờ giữa các thao tác ghi response từ Nginx tới client khi client không nhận dữ liệu. | Không; có thể ảnh hưởng client chậm/ngắt. |
| `keepalive_timeout` | Thời gian chờ giữa các HTTP request trên kết nối keepalive nhàn rỗi. | Không phải giới hạn của một response SSE đang hoạt động. |
| Timeout của backend/framework | Có thể là giới hạn thời gian xử lý response, worker hoặc middleware. | Tùy ứng dụng, có thể là hard timeout. |
| Idle timeout LB/CDN/ingress | Thời gian trung gian không thấy đủ lưu lượng và đóng kết nối. | Có thể cắt SSE dù Nginx chưa timeout. |

Một số proxy/cloud load balancer có **giới hạn thời lượng tuyệt đối** hoặc chính sách reset kết nối dù vẫn có heartbeat. Không có một con số mặc định dùng chung cho mọi LB, CDN hay nền tảng; cần kiểm tra chính xác tầng đang vận hành.

### Vì sao bật TCP keepalive không đủ?

TCP keepalive có thể giúp phát hiện một số kết nối chết ở tầng TCP hoặc giữ trạng thái NAT trong môi trường phù hợp. Nhưng nó **không thay thế** heartbeat ở tầng ứng dụng SSE. Tùy thiết bị trung gian, các gói keepalive có thể không được tính là traffic HTTP response hoặc không ngăn được timeout của một tầng khác. Một comment SSE thực sự đi qua HTTP/TLS response giúp các tầng nhìn thấy byte ứng dụng mới.

## 7. Heartbeat: chọn chu kỳ theo timeout ngắn nhất trên đường truyền

Ví dụ hạ tầng thử nghiệm:

~~~text
Backend --(HTTP)--> Nginx --(TLS)--> LB/CDN --(HTTPS)--> Browser
     heartbeat 15s   proxy_read_timeout 75s   idle_timeout giả định 60s
~~~

Trong tình huống **giả định** này, gửi heartbeat mỗi 15 giây giúp giảm xác suất cả Nginx và LB/CDN coi response đã im lặng quá lâu, miễn heartbeat **không bị buffer** và trung gian cho phép giữ kết nối dài. Các số 15s/60s/75s là giá trị thiết kế minh họa, không phải mặc định của Nginx/CDN cụ thể.

### Tiêu chí chọn chu kỳ

1. Liệt kê những timeout idle ở **backend → Nginx → ingress/LB/CDN → client**.
2. Chọn heartbeat **ngắn hơn rõ rệt** timeout idle ngắn nhất mà bạn kiểm soát; có khoảng dự phòng cho jitter, queueing và độ trễ runtime.
3. Đảm bảo backend thực sự **flush** heartbeat ra socket, không chỉ đẩy vào buffer ứng dụng.
4. Đảm bảo `proxy_buffering off`/chính sách response ở các proxy trung gian cho phép byte đi tiếp.
5. Kiểm thử cả trạng thái hệ thống nhàn rỗi không có event thật trong thời gian dài.
6. Kiểm thử khả năng reconnect nếu một tầng có hard lifetime hoặc kết nối di động thay đổi mạng.

Dạng heartbeat tối thiểu:

~~~text
: ping

~~~

Các dòng comment không làm `onmessage` chạy, nhưng nếu stream được gửi đúng, chúng là byte thực tế đi qua đường HTTP.

**Lưu ý hiệu năng:** 15 giây/heartbeat có thể hợp lý với một số hệ thống, nhưng ở hàng trăm nghìn kết nối nó tạo lượng write và traffic đáng kể. Chọn nhịp dựa trên yêu cầu latency, timeout hạ tầng và số lượng kết nối thay vì sao chép một giá trị cố định.

### Không dùng sự kiện dữ liệu giả chỉ để ping nếu không cần

Backend có thể gửi event tên `heartbeat`, nhưng mỗi event có thể kích hoạt handler ứng dụng, log, parse và cập nhật trạng thái UI. Comment bắt đầu bằng `:` phù hợp khi chỉ muốn giữ luồng hoạt động mà không tạo sự kiện có ý nghĩa nghiệp vụ.

## 8. Ba nơi có thể giữ dữ liệu: backend, Nginx và trung gian

Để chẩn đoán “sự kiện dồn một lượt”, hãy phân biệt:

~~~mermaid
flowchart LR
    W["Ứng dụng write/flush"] --> A["Buffer thư viện,\nframework, gzip"]
    A --> B["Nginx proxy_buffering,\ncompression"]
    B --> C["LB/CDN/ingress,\nHTTP framing"]
    C --> D["Client network +\nEventSource parser"]
~~~

| Tầng | Triệu chứng | Cách kiểm tra |
| --- | --- | --- |
| Backend | Kết nối trực tiếp vào backend cũng nhận event trễ. | `curl -N` trực tiếp backend; kiểm tra log flush, server middleware và compression. |
| Nginx | Backend trực tiếp nhanh, qua Nginx nhận theo cụm. | `proxy_buffering off`, `X-Accel-Buffering`, `gzip off`, `nginx -T`. |
| LB/ingress/CDN | Qua Nginx nội bộ nhanh, qua public endpoint trễ. | So sánh đường đi bypass CDN (được phép), policy streaming/buffering và timeout trung gian. |
| Client | `curl -N` thấy từng event nhưng UI không cập nhật. | Dòng trống SSE, event name, xử lý `onmessage`/`addEventListener` và render/browser console. |

Thay đổi `proxy_buffer_size` hoặc `proxy_buffers` không tương đương tắt response buffering. Nếu mục tiêu là stream ít trễ qua Nginx, `proxy_buffering off` thường là điểm bắt đầu rõ nghĩa hơn.

### Compression có thể tạo khác biệt ngoài Nginx

Một response bị backend nén có thể được giữ trong buffer gzip trước khi gửi chunk phù hợp. `gzip off` tại Nginx chỉ áp dụng module gzip của Nginx, không đảm bảo upstream bỏ nén. Khi thử nghiệm, có thể yêu cầu backend không nén SSE hoặc thiết lập chính sách `Accept-Encoding` phù hợp nếu ứng dụng hỗ trợ. Không phá các header negotiation toàn hệ thống chỉ để sửa một route `/events`.

## 9. Phát hiện client ngắt kết nối: không thể chỉ dựa vào timeout

Có nhiều tình huống:

- Người dùng đóng tab: trình duyệt thường đóng kết nối, Nginx nhận tín hiệu ở tầng mạng, backend có thể nhận signal đóng response.
- Mạng di động mất sóng: không phải mọi hop đều phát hiện ngay; kết nối có thể treo cho tới một lần ghi thất bại hoặc timeout.
- Một CDN/LB cắt connection giữa chừng: Nginx và backend có thể thấy các thời điểm đóng khác nhau.
- Browser chuyển trang nhưng ứng dụng vẫn giữ một `EventSource` không được đóng đúng: kết nối có thể tiếp tục cho tới khi runtime dọn dẹp.

### `proxy_ignore_client_abort` và lifecycle upstream

Nginx HTTP proxy có directive:

~~~nginx
proxy_ignore_client_abort off;
~~~

Giá trị `off` cho phép Nginx xử lý việc client đóng connection theo cơ chế thông thường, thay vì cố giữ upstream proxy request chỉ vì downstream đã ngắt. Trong hệ thống SSE, điều này thường phù hợp vì việc giữ subscription vô ích sẽ tiêu tốn tài nguyên.

Nhưng ngay cả khi Nginx đã đóng kết nối với backend, **backend không phải lúc nào cũng nhận sự kiện close tức thì**. Một ứng dụng có thể phát hiện nhờ event đóng response/socket, lỗi ghi dữ liệu hoặc heartbeat tiếp theo. Việc phát hiện còn phụ thuộc thư viện, hệ điều hành và trạng thái mạng.

### Trong Node.js nên theo dõi response close

Đối với một HTTP SSE response được giữ mở, backend Node.js có thể dùng:

~~~javascript
res.on("close", () => {
  clearInterval(heartbeatTimer);
  clearInterval(eventTimer);
  // Hủy subscription vào message broker và tài nguyên của client.
});
~~~

`res.on("close")` phù hợp để cleanup khi response hoàn tất hoặc connection bị đóng. Không đơn giản thay bằng `req.on("close")` rồi suy ra người dùng đã ngắt SSE: ở các phiên bản Node.js thông dụng, sự kiện trên request có thể liên quan tới việc request đã được đọc xong, trong khi response SSE vẫn mở.

Nếu server có cả logic đóng có chủ đích, nên làm cleanup **idempotent** để không xóa subscription hoặc timer nhiều lần.

### Browser cần đóng EventSource khi không còn sử dụng

~~~javascript
const source = new EventSource("/events");

source.addEventListener("progress", (event) => {
  console.log(JSON.parse(event.data));
});

// Ví dụ khi component bị hủy hoặc ứng dụng không cần stream nữa.
function dispose() {
  source.close();
}
~~~

Không tạo một `EventSource` mới ở mỗi lần render và bỏ quên kết nối cũ. Việc tích lũy hàng chục SSE connections trên một tab có thể khiến browser, upstream và Nginx tiêu tốn file descriptors, memory và worker connection slots.

### HTTP 499 trong Nginx logs

Nginx có thể ghi status **499** (mã nội bộ không thuộc chuẩn HTTP) khi client đóng request trước khi Nginx hoàn tất response. Với SSE, request có thể sống rất lâu rồi bị user đóng tab, nên một tỷ lệ 499 **không tự động chứng minh lỗi**.

Tuy nhiên:

- 499 tăng đột ngột sau deployment có thể gợi ý stream bị cắt hoặc client chủ động reconnect nhiều lần.
- 499 cũng có thể đến từ client timeout khác, bảo mật mạng, LB, ứng dụng, không chỉ SSE.
- Access log của request dài thường được ghi **khi request kết thúc**, không phải ở mỗi event SSE.

Vì thế cần thêm metric **kết nối SSE đang mở**, số reconnect, số event, khoảng thời gian giữa heartbeat, upstream errors và thời gian sống session; không chỉ nhìn `$status`.

## 10. Reconnect và Last-Event-ID: khôi phục luồng thay vì chỉ giữ socket mở

SSE được thiết kế để client có thể kết nối lại sau khi bị ngắt. Nếu backend gửi:

~~~text
id: 204
event: progress
data: {"percent":40}

id: 205
event: progress
data: {"percent":50}

~~~

Client `EventSource` có thể ghi nhớ **last event ID** và ở lần reconnect gửi header:

~~~http
GET /events HTTP/1.1
Last-Event-ID: 205
Accept: text/event-stream
~~~

Backend cần quyết định cách dùng ID: phát lại những event có ID sau 205, hoặc khởi tạo snapshot/trạng thái mới. **Nginx không tự tạo replay log, không tự phát lại các event đã mất** chỉ vì request mang `Last-Event-ID`.

### Ba điều kiện để reconnect đúng

1. **ID có ý nghĩa và ổn định:** ví dụ offset từ message broker/log bền vững. ID chỉ tăng trong RAM rồi reset khi backend restart không đủ cho replay an toàn.
2. **Có dữ liệu lưu để replay:** backend hoặc hệ thống pub/sub phải giữ các event cần khôi phục trong khoảng thời gian phù hợp. Nếu không giữ, cần cơ chế snapshot hoặc chấp nhận bỏ lỡ.
3. **Tránh trùng hoặc mất:** frontend xử lý duplicate theo ID, server trả sự kiện có thứ tự và không giả định kết nối mới luôn đến cùng replica.

### Load balancing và nhiều replica

Một client có thể reconnect sang backend khác do round robin, restart worker, thay đổi IP hoặc scale-out. Nếu mỗi replica chỉ giữ event ID/session trong bộ nhớ riêng, `Last-Event-ID` có thể không được hiểu nhất quán.

Các cách thiết kế thường gặp:

- Dùng **shared event log hoặc message broker** để nhiều replica đọc/khôi phục cùng offset.
- Dùng topic/partition key, tenant và stream ID rõ ràng; xác thực quyền khi replay.
- Cung cấp snapshot hoặc resynchronization nếu ID quá cũ hoặc lịch sử đã bị dọn.
- Dùng sticky routing chỉ khi có chủ đích, hiểu rằng sticky session không thay thế lưu trữ bền vững.

**Không dùng Last-Event-ID như bằng chứng xác thực.** Đây là giá trị do client gửi; backend phải kiểm tra user/tenant và phạm vi stream được phép. Tránh cho client tùy ý chọn ID/stream của người khác và đọc lại dữ liệu nhạy cảm.

### Khi browser reconnect nhưng không có sự kiện cũ

Một backend demo có thể đơn giản bắt đầu phát sự kiện mới từ thời điểm kết nối lại; đó là **live streaming** chứ không phải **lossless replay**. Hãy ghi rõ hợp đồng của ứng dụng để người dùng không hiểu nhầm SSE tự đảm bảo không mất event.

## 11. Lab tự chứa: Node.js SSE backend và Nginx

Bài lab giúp quan sát **sự kiện phát theo nhịp**, **heartbeat**, **request qua Nginx** và **cleanup khi client đóng kết nối**. Node.js chỉ đóng vai backend mẫu; phần cấu hình Nginx có thể áp dụng cho backend bằng ngôn ngữ khác.

**Điều kiện:** có Nginx và Node.js cài trên máy lab, cổng `3000` và `8080` chưa bị chiếm; có quyền tạo tệp backend trong môi trường thực hành và sửa tệp cấu hình Nginx phù hợp. Đoạn mã Node dưới đây là **nội dung ví dụ để người học tự tạo khi thực hành**; quy trình viết bài học này không tạo thêm tệp trong workspace.

### 11.1. Backend Node.js mẫu

Lưu nội dung sau thành `sse-demo.js` ở thư mục lab riêng, rồi chạy `node sse-demo.js`:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url !== "/events") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("Not found\n");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/event-stream; charset=utf-8",
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no"
  });
  res.flushHeaders();

  let id = 0;

  // Một sự kiện ngay khi mới kết nối, để kiểm tra độ trễ ban đầu.
  function sendProgress() {
    id += 1;
    res.write("id: " + id + "\n");
    res.write("event: progress\n");
    res.write("data: " + JSON.stringify({
      id,
      at: new Date().toISOString()
    }) + "\n\n");
  }

  res.write("retry: 3000\n\n");
  sendProgress();

  const eventTimer = setInterval(sendProgress, 5000);
  const heartbeatTimer = setInterval(() => {
    res.write(": heartbeat\n\n");
  }, 15000);

  res.on("close", () => {
    clearInterval(eventTimer);
    clearInterval(heartbeatTimer);
    console.log("SSE response closed; timers cleaned up");
  });
});

server.listen(3000, "127.0.0.1", () => {
  console.log("SSE backend on http://127.0.0.1:3000/events");
});
~~~

Đặc điểm của lab:

- Backend phát event `progress` mỗi **5 giây** và heartbeat comment mỗi **15 giây**.
- `res.flushHeaders()` làm response headers được gửi ra sớm.
- Mỗi event kết thúc bằng `\n\n`, giúp `EventSource` dispatch ngay khi nhận đủ dữ liệu.
- `res.on("close")` dọn timer khi response đóng.
- ID đếm từ 1 **trên từng kết nối**, chỉ dùng để minh họa cú pháp `id:`. **Không có replay bền vững** và không nên dùng như cơ chế khôi phục sự kiện production.

Một `EventSource` thực trong trình duyệt phải đăng ký event tên `progress` bằng `addEventListener("progress", ...)`. Chỉ `onmessage` sẽ không nhận những event được đặt tên khác `message`.

### 11.2. Cấu hình Nginx lab

Đặt HTTP server block sau trong ngữ cảnh `http` hợp lệ:

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name sse.example.test;

    access_log /var/log/nginx/sse-lab-access.log;
    error_log  /var/log/nginx/sse-lab-error.log warn;

    location = /events {
        proxy_pass http://127.0.0.1:3000;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_buffering off;
        proxy_cache off;
        gzip off;

        proxy_read_timeout 75s;
        proxy_ignore_client_abort off;
    }

    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }
}
~~~

Ví dụ được dùng trên loopback, không phơi ra Internet. Đừng thêm `proxy_set_header Upgrade` hoặc `Connection "upgrade"` vào location SSE; SSE **không phải WebSocket**.

Trong môi trường systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ reload khi `nginx -t` thành công.** Nếu Nginx chưa chạy thì cần khởi động service; với container không dùng systemd, dùng cách quản lý phù hợp. Không cài chồng cấu hình lab lên cổng đang phục vụ production.

### 11.3. Thử kết nối trực tiếp backend

~~~bash
curl --http1.1 -i -N http://127.0.0.1:3000/events
~~~

Ý nghĩa:

- `-i` hiển thị response headers.
- `-N` hoặc `--no-buffer` giảm buffering ở **đầu ra của curl**, để bạn thấy dữ liệu mới khi tới client.
- `--http1.1` cố định HTTP/1.1 cho phép thử; SSE không bắt buộc client luôn dùng HTTP/1.1.

Nếu backend hoạt động, bạn sẽ thấy sự kiện đầu tiên sớm, tiếp theo là `progress` mỗi 5 giây và comment heartbeat sau 15 giây. Dùng **Ctrl+C** để ngắt; đó là một thao tác đóng kết nối có chủ đích.

`curl -N` chỉ ảnh hưởng buffer hiển thị của curl, **không tự tắt proxy buffering của Nginx**.

### 11.4. Thử qua Nginx với đúng Host

~~~bash
curl --http1.1 -i -N \
  --resolve sse.example.test:8080:127.0.0.1 \
  http://sse.example.test:8080/events
~~~

Với Nginx proxy đúng và buffering tắt, các mốc sự kiện qua Nginx sẽ gần với lúc backend tạo dữ liệu, trong giới hạn scheduler, network và client. Nếu response bị đợi đến khi curl bị ngắt hoặc được gửi theo cụm, hãy đối chiếu đường trực tiếp và đường Nginx trước khi kết luận.

Kiểm tra một endpoint Nginx không phụ thuộc backend:

~~~bash
curl -i --resolve sse.example.test:8080:127.0.0.1 \
  http://sse.example.test:8080/health-nginx
~~~

Nếu `/health-nginx` không trả 200, cần sửa listener, server_name, include/reload hoặc đường kết nối trước khi nghiên cứu SSE.

### 11.5. Thử tín hiệu client ngắt kết nối

Giữ terminal chạy Node backend để quan sát `console.log`, trong terminal khác chạy `curl -N` qua Nginx. Sau vài sự kiện, nhấn **Ctrl+C**. Backend có thể ghi:

~~~text
SSE response closed; timers cleaned up
~~~

Tín hiệu cleanup có thể xuất hiện sau một độ trễ ngắn, tùy hệ điều hành và chuỗi kết nối. Nếu không thấy ngay, thử chờ một lần write tiếp theo hoặc xem phía Nginx; không mặc định rằng đóng tab luôn được mọi thành phần phát hiện tức thì.

Đối với request dài, access log Nginx thường có dòng **sau khi request kết thúc**, và một status 499 có thể xuất hiện khi client hủy trước khi server kết thúc response. Không dùng status này làm kết luận duy nhất.

### 11.6. Thử giả lập upstream im lặng

Trong một môi trường lab riêng, thay chu kỳ heartbeat và event hoặc tạm tắt các timer phát dữ liệu, giữ `proxy_read_timeout 10s;` tại Nginx để quan sát idle timeout. Lưu ý với backend mẫu đang phát sự kiện mỗi 5 giây, **tắt heartbeat 15 giây không đủ** để tạo im lặng hơn 10 giây; phải tắt cả event periodic.

Khi Nginx không đọc được byte nào từ backend lâu hơn thời gian `proxy_read_timeout`, luồng có thể bị cắt. Với trình duyệt, `EventSource` thường thử kết nối lại; với `curl`, bạn sẽ thấy response kết thúc thay vì một sự kiện SSE đặc biệt do Nginx tự tạo.

**Sau lab, khôi phục timeout và các timer phù hợp**, không dùng 10 giây làm mặc định production.

## 12. Kiểm tra browser EventSource và reconnect

Mẫu client sau xử lý event có tên và cleanup:

~~~javascript
const source = new EventSource("/events");

source.addEventListener("progress", (event) => {
  try {
    const payload = JSON.parse(event.data);
    console.log("progress", event.lastEventId, payload);
  } catch (error) {
    console.error("Invalid SSE data", error);
  }
});

source.onerror = () => {
  console.log("EventSource state:", source.readyState);
  // EventSource thường tự reconnect; không mở thêm source mới ở đây.
};

// Khi route/component đóng hoặc người dùng không còn cần stream:
function stopStreaming() {
  source.close();
}
~~~

`readyState` giúp phân biệt CONNECTING, OPEN và CLOSED ở mức API, nhưng nó không cung cấp nguyên nhân mạng chi tiết như HTTP status, TLS error hay proxy timeout. Dùng browser Network/console cùng Nginx/backend logs để xác định nguồn lỗi.

### Khi frontend và API ở hai origin

Ví dụ trang ở `https://app.example.com` dùng SSE tại `https://api.example.com/events`. Đây là request **cross-origin**. Cần cấu hình CORS trên route SSE và chính sách cookie/xác thực thích hợp:

~~~javascript
const source = new EventSource("https://api.example.com/events", {
  withCredentials: true
});
~~~

Nếu cho phép credentials, server không được dùng wildcard `Access-Control-Allow-Origin: *` cho response credentialed; phải cho phép origin cụ thể theo chính sách và cung cấp `Access-Control-Allow-Credentials` khi phù hợp. Cookie còn chịu ràng buộc `SameSite`, `Secure`, domain và chính sách browser.

`EventSource` tiêu chuẩn **không cho ứng dụng JavaScript tùy ý gắn header Authorization như khi gọi fetch**. Nếu ứng dụng cần bearer token trong header, cần kiến trúc xác thực phù hợp hoặc một client streaming khác; **không khuyến khích nhét access token nhạy cảm vào query string**, vì URL dễ xuất hiện trong history/log/telemetry.

### Giới hạn số kết nối

Trên HTTP/1.1, trình duyệt có giới hạn số kết nối đồng thời theo origin, nên mở nhiều `EventSource` giữa nhiều tab có thể ảnh hưởng những request khác. HTTP/2 cho phép nhiều stream trên một kết nối TCP với cơ chế multiplex và giới hạn đồng thời riêng, nhưng không xóa mọi giới hạn ở Nginx, LB, backend hoặc browser.

Nếu nhiều widget cần cùng một tập event, cân nhắc **chia sẻ một EventSource** trong một tab và phân phối event nội bộ thay vì mỗi widget mở một kết nối mới.

## 13. Hiệu năng và vận hành khi có nhiều kết nối dài

SSE không tiêu tốn một worker thread cho mỗi client theo mô hình event-driven của Nginx, nhưng **mỗi kết nối dài vẫn sử dụng tài nguyên**:

- Socket/file descriptor và connection state ở Nginx.
- Kết nối hoặc stream tới backend, tùy kiến trúc.
- Memory buffer nhỏ, trạng thái TLS, timers và subscription phía backend.
- Băng thông heartbeat và các event dữ liệu.
- Slot/giới hạn kết nối ở LB, ingress/CDN và trình duyệt.

### Những chỉ số nên theo dõi

| Chỉ số | Giá trị để vận hành |
| --- | --- |
| Số SSE connections đang mở | Phát hiện tăng không kiểm soát hoặc không cleanup. |
| Tần suất reconnect theo endpoint/client | Phát hiện bị idle timeout hoặc crash loop. |
| Độ trễ từ event được tạo đến client nhận | Đo tác động buffering và trung gian. |
| Khoảng cách giữa heartbeat | Xác nhận nhịp gửi thật dưới tải. |
| 499, 502, 504 và lỗi upstream | Phân loại client abort, backend failure và timeout. |
| Thời lượng SSE connection | Phân biệt churn cao với các session dài bình thường. |
| File descriptors/worker_connections | Đánh giá giới hạn tài nguyên cho nhiều kết nối dài. |
| Số subscriber/timer/backend connection | Tìm leak sau browser close/reconnect. |

Nếu Nginx dùng `limit_conn`, cần nhớ kết nối dài SSE ảnh hưởng cách tính concurrent connections theo ngữ nghĩa module; limit quá thấp có thể chặn người dùng hợp lệ. Nếu dùng `limit_req`, hãy phân biệt **tốc độ mở SSE request mới** với tốc độ event trên stream: mỗi event SSE không phải một HTTP request mới từ client.

### Cân bằng tải và rolling deployments

Khi Nginx proxy tới `upstream` có nhiều replica, một SSE stream thường giữ kết nối với một replica trong vòng đời response; không “round robin” lại backend sau mỗi sự kiện. Khi replica restart, request có thể đứt và client reconnect tới replica khác.

Để tránh mất sự kiện, hãy thiết kế event IDs và shared replay log thay vì dựa vào một connection luôn sống. Khi reload Nginx, các worker cũ có thể tiếp tục giữ connections trong giai đoạn shutdown nhưng có thể bị cắt theo chính sách/thời gian graceful shutdown; hãy thử nghiệm trong điều kiện thực, đặc biệt với `worker_shutdown_timeout` nếu có cấu hình.

`proxy_next_upstream` không thể được trông chờ sẽ chuyển một response SSE sang replica khác **sau khi headers/body đã gửi tới client**: tại thời điểm đó Nginx không thể bắt đầu một HTTP response mới trong cùng request mà không làm hỏng stream. Phục hồi ở cấp ứng dụng bằng reconnect/replay là kiến trúc phù hợp hơn.

## 14. Bảo mật khi SSE chứa dữ liệu theo người dùng

Dữ liệu SSE có thể là tiến độ đơn hàng, trạng thái giao dịch, thông báo bảo mật hoặc dashboard theo tenant. Vì vậy:

1. **Xác thực trước khi mở stream:** backend phải kiểm tra session/token và quyền đọc event channel. Không coi tên route hoặc `Last-Event-ID` là bằng chứng ủy quyền.
2. **Kiểm soát quyền trong suốt vòng đời nếu cần:** một subscription dài có thể tồn tại sau khi quyền người dùng thay đổi; hệ thống phải có chiến lược thu hồi hoặc reconnect/reauthorize phù hợp.
3. **Không cache response cá nhân hóa:** tránh để proxy/CDN dùng chung dữ liệu giữa người dùng.
4. **Bảo vệ CORS/cookie:** chỉ cho phép web origins cần thiết và cấu hình credentials đúng.
5. **Tránh lộ token qua URL/log:** EventSource có hạn chế về custom headers, nhưng không nên giải quyết bằng token dài hạn trong query string.
6. **Giới hạn connections/subscriptions:** mỗi user/tenant nên có quota hợp lý để tránh lạm dụng tài nguyên.
7. **Không tin X-Forwarded-For tùy ý:** khi dùng IP cho rate limit/ACL, phải xác định các proxy thực sự đáng tin cậy.

Khi backend tái sử dụng connection hoặc message broker subscription, cần phân tách dữ liệu theo tenant và làm sạch hoàn toàn khi client ngắt, tránh gửi event của người dùng trước sang session mới.

## 15. Chẩn đoán theo triệu chứng: từ client về backend

| Triệu chứng | Khả năng thường gặp | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| Backend trực tiếp phát đều, qua Nginx sự kiện đến theo cụm | `proxy_buffering`, nén response hoặc xử lý X-Accel-Buffering. | So sánh `curl -N` trực tiếp và qua Nginx; xem `proxy_buffering off`. |
| Qua Nginx nội bộ đều, qua CDN/LB công khai đến chậm | Trung gian khác buffer hoặc có transformation. | Kiểm tra policy streaming, HTTP framing và thử đường bypass được phép. |
| `curl -N` thấy dữ liệu nhưng EventSource không phát event | Thiếu dòng trống, Content-Type sai, event name khác `message` hoặc JS parser lỗi. | Xem response raw và browser console. |
| SSE bị ngắt sau một khoảng không có event | `proxy_read_timeout`, timeout backend/LB/CDN hoặc không có heartbeat. | Kiểm tra thời điểm byte cuối và timeout ngắn nhất. |
| Thỉnh thoảng ngắt dù heartbeat đều | Hard lifetime, restart/deployment, lỗi mạng, load balancer policy hoặc heartbeat không đi qua mọi tầng. | So thời điểm ngắt với log của từng hop và các thay đổi hạ tầng. |
| Nginx báo 504 trước khi gửi response | Backend không gửi headers kịp hoặc timeout ở chặng upstream. | Error log, `proxy_read_timeout` và backend startup/flush headers. |
| Stream đã bắt đầu rồi đột ngột kết thúc, không có 504 body | Timeout/connection reset sau khi headers đã gửi. | Kiểm tra error log, close events, browser reconnect và upstream. |
| Nginx ghi nhiều 499 | Client/LB đóng connection trước khi response hoàn tất; có thể là hành vi SSE bình thường hoặc churn. | Kết hợp thời lượng, reconnect rate, 499 và backend cleanup. |
| Backend còn nhiều timer/subscriber sau khi client đóng | Thiếu cleanup hoặc phát hiện disconnect chậm. | `res.on("close")`/socket close, số subscription và thời gian giải phóng. |
| EventSource tự reconnect nhưng bị mất event | Backend không lưu replay hoặc ID không nhất quán giữa replica. | `Last-Event-ID`, event log, ID ordering và endpoint replay. |
| Frontend nhận HTTP 200 nhưng response không phải SSE | Virtual host/location sai, backend trả HTML/JSON hoặc proxy login redirect. | Kiểm tra `Content-Type`, HTTP status, Host/URL và response body. |
| SSE hoạt động qua HTTP nhưng lỗi qua HTTPS | TLS/SNI, CDN, idle timeout hoặc protocol negotiation khác. | Thử đúng hostname với TLS và đối chiếu cấu hình các hop. |
| SSE mất ổn định khi tải tăng | Giới hạn socket/FD, worker_connections, proxy/LB limits hoặc backend subscriber leak. | Metrics active connections, CPU/memory/FD, reconnect và error log. |

### Phân biệt timeout và buffering bằng thời điểm

Giả sử backend log “đã phát event A” lúc 10:00:00, 10:00:05 và 10:00:10.

- Browser nhận cả ba lúc 10:00:11 → khả năng có **buffering/flush trễ** ở một tầng.
- Browser nhận A ngay, rồi stream đóng lúc 10:01:15 khi backend im lặng → xem **idle timeout**.
- Browser nhận đều, nhưng khi đóng tab backend vẫn đếm subscriber → xem **cleanup/disconnect detection**.
- Browser tự reconnect và thấy mất event sau restart → xem **replay ID/shared state**.

Các mốc trên chỉ minh họa phương pháp suy luận; cần log thời điểm từng hop hoặc tạo event mang timestamp để khoanh vùng chính xác.

## 16. Logging khi response giữ mở lâu

Access log Nginx thường được ghi sau khi request kết thúc, vì vậy với SSE liên tục, bạn có thể không thấy dòng log ngay lúc browser bắt đầu nhận event. Có thể dùng định dạng tại `http`:

~~~nginx
log_format sse_debug
    'host=$host remote=$remote_addr '
    'request="$request" status=$status '
    'duration=$request_time sent=$body_bytes_sent '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time';

server {
    listen 127.0.0.1:8080;
    server_name sse.example.test;

    location = /events {
        access_log /var/log/nginx/sse-debug.log sse_debug;
        proxy_pass http://127.0.0.1:3000;
        proxy_buffering off;
        proxy_read_timeout 75s;
    }
}
~~~

Lưu ý:

- `$request_time` tính thời gian từ khi Nginx bắt đầu xử lý request cho tới lúc ghi log, nên với SSE nó có thể lớn mà **không đồng nghĩa response chậm**.
- `$body_bytes_sent` là lượng byte body Nginx gửi tới client, không phải số event đã xử lý.
- `$upstream_response_time` đối với streaming cũng có thể rất lớn, vì phản ánh vòng đời upstream response; không dùng đơn độc làm latency của từng event.
- `$status=499` có thể phản ánh người dùng đóng SSE, nhưng không đảm bảo luôn có 499 cho mọi dạng ngắt kết nối.
- Các biến log theo request không cho biết **độ trễ từng event**; để đo end-to-end latency cần timestamp event và telemetry ở backend/client.

Không ghi token bí mật trong query string vào access log nếu không có chính sách bảo vệ; route SSE có thể sử dụng cookie/token và hoạt động suốt nhiều phút hoặc giờ.

## 17. Checklist cấu hình trước khi triển khai

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| Định dạng | Backend trả `Content-Type: text/event-stream` đúng và kết thúc event bằng dòng trống chưa? |
| Flush backend | Backend có ghi headers/bytes sớm và flush từng event/heartbeat không? |
| Nginx buffering | `proxy_buffering off` có hiệu lực đúng location/virtual host chưa? |
| X-Accel-Buffering | Backend có gửi `X-Accel-Buffering: no` nếu cần, Nginx có bỏ qua header này không? |
| Compression | Nginx/framework/CDN có gom sự kiện vì nén/buffer không? |
| Cache | Route SSE có được loại khỏi proxy/CDN cache cá nhân hóa không? |
| Idle timeout | `proxy_read_timeout` lớn hơn khoảng heartbeat với dự phòng chưa? |
| Timeout các hop | LB/CDN/ingress/backend có idle/hard lifetime riêng không? |
| Cleanup | Backend có dọn timer, subscription và connection khi response đóng không? |
| Reconnect | Client có dùng EventSource đúng, không mở chồng connections không? |
| Replay | ID có ổn định, `Last-Event-ID` có được xử lý/kiểm soát quyền không? |
| TLS/Host | HTTPS, SNI, virtual host, upstream HTTP và chứng chỉ đúng chưa? |
| Scaling | Giới hạn connections/FD, load balancing và restart có được kiểm thử không? |
| Logging | Có log lỗi upstream, số kết nối, reconnect, lifetime và độ trễ event không? |
| Security | Auth, CORS, cookie, IP trust, dữ liệu tenant và rate limit đã phù hợp chưa? |

Một quy trình áp dụng thay đổi Nginx an toàn:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Chỉ reload khi `nginx -t` thành công; không dùng `systemctl` trong môi trường không có systemd. Sau khi reload, cần thực sự thử route SSE với hostname đúng và quan sát đủ lâu để vượt qua một vài chu kỳ heartbeat. `nginx -t` không kiểm chứng backend có flush event, LB timeout hay client reconnect được hay không.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** SSE khác WebSocket ở hướng truyền và giao thức cơ bản thế nào?

**Câu 2.** Vì sao backend đã gọi `res.write()` nhưng EventSource vẫn chưa tạo một sự kiện?

**Câu 3.** `proxy_buffering off` thay đổi chặng nào? Nó có tự tắt buffer của CDN và backend không?

**Câu 4.** `X-Accel-Buffering: no` là tín hiệu giữa những thành phần nào? Trong trường hợp nào nó có thể bị bỏ qua?

**Câu 5.** `proxy_read_timeout 75s` có khiến mọi SSE connection buộc đóng sau đúng 75 giây không?

**Câu 6.** Tại sao comment `: heartbeat\n\n` có thể giúp kết nối, và tại sao nó vẫn có thể không hiệu quả?

**Câu 7.** `proxy_request_buffering off` có thay thế được `proxy_buffering off` cho SSE không?

**Câu 8.** Đóng tab nhưng backend vẫn đếm subscriber. Nên xem lifecycle nào và cơ chế cleanup nào?

**Câu 9.** Vì sao một số HTTP 499 trong access log không mặc nhiên là lỗi nghiêm trọng của SSE?

**Câu 10.** Trình duyệt reconnect với `Last-Event-ID: 205`. Nginx có tự replay event 206 trở đi không?

**Câu 11.** Nếu Nginx cân bằng tải SSE giữa ba backend, tại sao shared event log hoặc khả năng replay lại quan trọng?

**Câu 12.** Backend trực tiếp nhận sự kiện đúng nhịp, Nginx nội bộ cũng đúng nhịp, nhưng qua CDN client nhận theo cụm. Nên ưu tiên kiểm tra lớp nào?

**Câu 13.** Có nên đặt `proxy_set_header Upgrade $http_upgrade` và `Connection "upgrade"` chỉ để SSE hoạt động không?

**Câu 14.** Trong Node.js, vì sao `res.on("close")` thường phù hợp hơn việc dựa duy nhất vào `req.on("close")` để dọn SSE timer?

**Câu 15.** `$request_time` = 3600 giây ở một request SSE có đồng nghĩa người dùng đợi một giờ mới nhận event đầu tiên không?

### Đáp án tham khảo

1. SSE là HTTP response văn bản một chiều server → client; WebSocket có framing và kết nối hai chiều riêng.
2. Có thể thiếu dòng trống SSE, dữ liệu chưa flush, bị buffer ở backend/proxy/CDN, hoặc client chỉ đăng ký sai loại event.
3. Nó tắt response buffering tại Nginx trong context đó; không tự kiểm soát mọi thành phần khác.
4. Backend gửi để Nginx điều khiển response buffering; `proxy_ignore_headers` có thể khiến Nginx bỏ qua tín hiệu.
5. Không. Đây là khoảng thời gian chờ đọc byte upstream giữa hai lần đọc, không phải tổng tuổi thọ stream.
6. Comment tạo byte ứng dụng khi được gửi đi; nó vô ích nếu không flush hoặc proxy trung gian giữ lại.
7. Không. Request buffering là chiều client → backend, response buffering là chiều backend → client.
8. Kiểm tra response/socket close, lỗi ghi và cleanup timer/subscription; không kỳ vọng mọi ngắt mạng được phát hiện ngay.
9. Người dùng chủ động đóng tab có thể chấm dứt response dài và tạo 499; phải xét tỷ lệ reconnect, session duration và lỗi khác.
10. Không. Backend hoặc hệ thống sự kiện phải quản lý ID và replay, Nginx không tự có event log bền vững.
11. Reconnect có thể chuyển sang replica khác; cần cùng nguồn ID, ordering và khả năng phát lại hoặc snapshot.
12. CDN/ingress/LB trung gian giữa Nginx và client, cùng chính sách buffering/streaming của nó.
13. Không. SSE không phải WebSocket Upgrade, và header đó có thể làm sai giao thức upstream.
14. Sự kiện request close có thể liên quan tới việc request đã được đọc xong; response SSE vẫn có thể đang mở.
15. Không. Nó có thể đo vòng đời response streaming kéo dài một giờ; latency từng event phải đo riêng.

**Kết luận:** để SSE hoạt động ổn định qua Nginx, cần xử lý đồng thời **định dạng SSE đúng + flush từng sự kiện + không buffer response tại các proxy cần thiết + heartbeat ngắn hơn idle timeout + phát hiện/ngừng tài nguyên khi client rời + reconnect/replay đúng ngữ nghĩa**. Không có một directive duy nhất khắc phục mọi vấn đề; phương pháp đáng tin cậy là so sánh backend trực tiếp, Nginx nội bộ và đường public, rồi đo thời điểm nhận từng sự kiện thay vì chỉ kiểm tra HTTP 200.
