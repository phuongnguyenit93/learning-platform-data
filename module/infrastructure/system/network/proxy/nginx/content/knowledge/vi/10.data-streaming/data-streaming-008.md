# Truyền nội dung theo luồng và ảnh hưởng đến thời điểm client nhận dữ liệu

Một backend gửi tiến độ xử lý theo từng giây, nhưng người dùng nhìn thấy cả năm thông báo xuất hiện cùng lúc sau khi công việc kết thúc. Backend vẫn ghi log “đã gửi từng phần”; kết nối không bị lỗi; Nginx trả HTTP 200. Vậy dữ liệu bị giữ ở đâu?

Để trả lời, cần phân biệt **ứng dụng tạo dữ liệu**, **mỗi proxy nhận và chuyển tiếp byte**, **giao thức truyền trên từng chặng**, và **cách client đọc/hiển thị**. Trong Nginx, `proxy_buffering` là một yếu tố rất quan trọng, nhưng tắt buffering cũng **không bảo đảm** mỗi lệnh `write()` của ứng dụng sẽ lập tức trở thành một thông báo hiển thị trên trình duyệt.

Bài thuộc chương **Truyền dữ liệu** của module `NETWORK_PROXY_NGINX`. Module hướng tới thực hành Nginx làm web server và reverse proxy qua virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, đồng thời mở rộng đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Trọng tâm của bài là **truyền nội dung theo luồng (response streaming)** và **thời điểm client thực sự nhận được dữ liệu**.

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **streaming**, **buffering**, **chunking** và **flush**.
- Phân biệt thời điểm nhận **byte đầu tiên**, **thông báo đầu tiên**, các phần tiếp theo và lúc **hoàn tất response**.
- Hiểu `proxy_buffering on/off`, `X-Accel-Buffering`, các buffer/tệp tạm, và vì sao tác dụng không giống nhau ở mọi endpoint.
- Phân biệt `proxy_buffering` của **response** với `proxy_request_buffering` của **request upload**.
- Cấu hình và kiểm thử SSE, luồng dữ liệu văn bản và API cập nhật tiến độ qua Nginx.
- Nhận diện tác động của HTTP/1.1 chunked, HTTP/2, nén, cache, nhiều proxy, backpressure và timeout.
- Đo, quan sát và chọn cấu hình phù hợp mà không tắt buffering bừa bãi cho toàn bộ hệ thống.

## 1. Streaming thực chất là gì?

Với phản hồi thông thường, backend có thể tạo đủ JSON rồi mới gửi:

```text
t=0s   Nhận request
t=1s   Tính toán một phần
t=2s   Tính toán tiếp
t=3s   Tạo xong JSON
t=3s   Gửi toàn bộ body
t=3s+  Client đọc kết quả
```

Với **response streaming**, backend chủ động phát dữ liệu từng phần trong khi vẫn đang xử lý:

```text
t=0s   Nhận request
t=0s   Gửi response headers
t=1s   Gửi "đã xử lý 20%"
t=2s   Gửi "đã xử lý 40%"
t=3s   Gửi "đã xử lý 60%"
t=4s   Gửi "đã xử lý 80%"
t=5s   Gửi "hoàn tất", kết thúc response
```

Đích của streaming là client có thể **sử dụng dữ liệu sớm**, không phải chờ body kết thúc. Các ví dụ thường gặp:

| Trường hợp | Dữ liệu được phát từng phần | Lợi ích khi client nhận kịp |
| --- | --- | --- |
| Server-Sent Events (SSE) | Các event `data: ...` | Hiển thị tiến độ, trạng thái, thông báo gần thời gian thực |
| NDJSON / JSON Lines | Mỗi dòng là một JSON object hoàn chỉnh | Xử lý bản ghi từng phần, không chờ toàn bộ tập |
| Sinh văn bản dài | Các đoạn text hoặc token đã sẵn sàng | Người dùng thấy câu trả lời dần xuất hiện |
| Export dữ liệu lớn | Những khối byte của tệp | Bắt đầu tải xuống sớm, giảm nhu cầu giữ toàn bộ dữ liệu trong RAM |
| Long polling / event stream | Thông tin khi có sự kiện mới | Tránh phải gọi lại API liên tục theo khoảng rất ngắn |
| gRPC streaming | Các message trong HTTP/2 stream | Trao đổi nhiều message trên cùng RPC, có flow control |

**Streaming không đồng nghĩa với việc cứ có kết nối HTTP giữ mở lâu là client có dữ liệu mới.** Server có thể giữ kết nối 60 giây nhưng không gửi byte nào. Ngược lại, một response có thời gian tổng ngắn vẫn có thể được phát thành nhiều phần.

## 2. Thời điểm quan trọng: byte đầu, event đầu và response cuối

Trong một request streaming, nên đo ít nhất bốn mốc:

1. **Request bắt đầu** — client kết nối và gửi yêu cầu.
2. **Response headers/byte đầu đến client** — thường phản ánh **TTFB (Time to First Byte)** ở công cụ quan sát.
3. **Thông điệp ứng dụng đầu tiên đến client** — ví dụ event SSE đầu tiên hoặc bản ghi JSON đầu tiên.
4. **Response kết thúc** — server gửi hết body hoặc đóng luồng.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: GET /events
    N->>B: GET /events
    B-->>N: HTTP 200 + headers
    N-->>C: HTTP 200 + headers
    B-->>N: event #1
    N-->>C: event #1
    B-->>N: event #2
    N-->>C: event #2
    B-->>N: event #3
    N-->>C: event #3
    B-->>N: Kết thúc
    N-->>C: Kết thúc
```

Sơ đồ mô tả luồng mong muốn, không cam kết độ trễ bằng 0 ở bất kỳ chặng nào.

### 2.1. TTFB thấp chưa chắc streaming hiệu quả

Nếu backend phát response headers ngay lập tức rồi giữ **body** năm giây, công cụ `curl` có thể báo `time_starttransfer` thấp, nhưng người dùng vẫn chưa nhận thông điệp có ích. Ngược lại, client có thể nhận byte của một event nhưng chưa đủ dấu phân tách `\n\n` để parser SSE phát ra sự kiện.

Vì vậy cần phân biệt:

- **TTFB:** thời gian đến byte đầu của response.
- **Time to first useful event:** thời gian đến thông điệp ứng dụng đầu tiên **đủ để parser sử dụng**.
- **Inter-event latency:** khoảng cách thực tế giữa các event đến client.
- **Total time:** toàn bộ thời gian tồn tại của response.

Khi đo độ trễ trải nghiệm người dùng, nên quan sát **thời điểm event được ứng dụng hiển thị**, không chỉ số liệu từ proxy.

## 3. Buffering phản hồi trong Nginx: vì sao dữ liệu đến muộn?

Nginx reverse proxy nhận response từ backend qua `proxy_pass`. Với proxy buffering **bật**, Nginx cố đọc response upstream nhanh nhất có thể vào các buffer đã cấu hình. Nếu response lớn hơn vùng buffer có thể sử dụng, Nginx có thể ghi một phần vào tệp tạm trên đĩa theo điều kiện cấu hình.

Với proxy buffering **tắt**, Nginx chuyển dữ liệu response tới client theo hướng đồng bộ hơn khi nhận từ upstream, không cố đọc trước toàn bộ nội dung vào hệ thống proxy buffer của response.

```mermaid
flowchart LR
    B["Backend<br/>write / flush"] --> N{"Nginx"}
    N -->|"proxy_buffering on"| M["Buffer Nginx<br/>có thể đọc trước, gom dữ liệu"]
    M --> C["Client"]
    N -->|"proxy_buffering off"| D["Chuyển tiếp theo tiến độ nhận<br/>vẫn chịu TCP/TLS/client"]
    D --> C
```

Điểm chính xác cần nhớ: **`proxy_buffering on` không có nghĩa Nginx luôn đợi đủ toàn bộ response mới gửi.** Nginx vẫn có thể gửi dữ liệu trước khi body kết thúc. Nhưng với các mẩu dữ liệu nhỏ, thưa, đòi hỏi độ trễ thấp, hoạt động đọc trước/buffering có thể khiến thời điểm client nhận mỗi phần khác với nhịp backend phát ra.

Ngược lại, **`proxy_buffering off` không bảo đảm mỗi lần backend gọi `write()` tạo một gói mạng hoặc callback client riêng**. Dữ liệu có thể bị gom/chậm ở ứng dụng, thư viện HTTP, TLS, hệ điều hành, proxy khác, CDN hoặc chương trình client.

### 3.1. Directive quan trọng

| Directive/header | Tác động chính | Lưu ý |
| --- | --- | --- |
| `proxy_buffering on;` | Nginx dùng cơ chế buffer response upstream; mặc định thường bật | Có thể tăng hiệu quả với client chậm, không đồng nghĩa đợi toàn bộ body |
| `proxy_buffering off;` | Truyền response tới client khi nhận từ backend với ít đọc trước hơn | Phù hợp luồng SSE/tiến độ; không phải bảo đảm thời gian thực tuyệt đối |
| `proxy_buffer_size` | Kích thước buffer dùng khi đọc phần đầu response upstream, thường có header | Vẫn liên quan khi buffering tắt; không phải công tắc flush từng event |
| `proxy_buffers` | Số lượng và kích thước buffer khi buffering bật | Ảnh hưởng footprint/bộ nhớ, không nên tăng bừa để “chữa” event bị gom |
| `proxy_busy_buffers_size` | Giới hạn các buffer đang gửi khi buffering bật | Không quyết định app có tạo event hay không |
| `proxy_max_temp_file_size` | Giới hạn tệp tạm khi buffering response; giá trị `0` có thể tắt việc ghi tệp tạm cho cơ chế này | Không đồng nghĩa tắt buffering trong RAM |
| `proxy_temp_path` | Thư mục cho tệp tạm của proxy response khi cần | Chú ý dung lượng đĩa, inode, quyền và I/O |
| `X-Accel-Buffering: no` | Header response upstream có thể yêu cầu Nginx tắt buffering cho response đó | Chỉ hiệu lực nếu Nginx không được cấu hình bỏ qua header này |
| `proxy_ignore_headers X-Accel-Buffering;` | Bỏ qua điều khiển buffering từ header upstream | Hữu ích trong lab đối chứng, nhưng có thể vô hiệu chủ ý streaming của ứng dụng |
| `proxy_cache` | Lớp cache response khi được cấu hình | Có thể làm thay đổi đường đi và thời điểm trả dữ liệu; đánh giá riêng |
| `gzip` | Nén body theo điều kiện module | Luồng nén có thể gom dữ liệu; cần kiểm thử thực tế |
| `proxy_read_timeout` | Timeout giữa các lần đọc dữ liệu liên tiếp từ upstream | **Không** phải giới hạn tổng thời gian request |
| `send_timeout` | Timeout giữa các lần ghi dữ liệu về phía client | Không phải giới hạn tổng thời gian stream |

**Chọn cấu hình theo endpoint.** Dịch vụ phát sự kiện cần ưu tiên nhịp dữ liệu, nhưng download file tĩnh và API JSON bình thường có thể hưởng lợi từ buffering để Nginx giải phóng upstream sớm và bảo vệ backend khỏi client chậm.

### 3.2. Bật và tắt có thể đặt ở context khác nhau

```nginx
http {
    # Phần lớn API thông thường có thể dùng buffering mặc định.
    proxy_buffering on;

    server {
        listen 8080;
        server_name stream.example.test;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }

        location /events/ {
            # Chỉ tuyến streaming cần ưu tiên truyền sớm.
            proxy_buffering off;
            proxy_pass http://127.0.0.1:9001;
        }
    }
}
```

Không nên bật `proxy_buffering off` ở `http` cho tất cả backend chỉ vì một endpoint SSE cần cập nhật sớm. Với hàng nghìn client chậm, tắt buffering khiến upstream có thể bị giữ kết nối và nhận backpressure lâu hơn.

### 3.3. Buffer trong RAM và tệp tạm không phải cùng một vấn đề

Khi buffering bật:

- Một số dữ liệu được giữ trong các buffer thuộc Nginx.
- Dữ liệu vượt lượng buffer phù hợp có thể được lưu vào tệp tạm, tùy giới hạn và điều kiện hoạt động.
- Nginx có thể vẫn tiếp tục **đưa dữ liệu xuống client trước khi toàn bộ response kết thúc**.

Không nên suy luận “thấy tệp proxy_temp tức là client chưa nhận byte nào”. Tương tự, `proxy_max_temp_file_size 0;` **không tương đương** `proxy_buffering off;` — nó liên quan tới việc ghi một loại tệp tạm, không loại bỏ việc sử dụng bộ nhớ buffer.

## 4. Ứng dụng phải thật sự phát và flush dữ liệu

Tắt buffering ở Nginx không giúp ích khi upstream chỉ gửi response **sau khi đã tính toán xong**. Cần xác định các bước ở backend:

1. Chương trình **tạo dữ liệu đầu tiên** lúc nào?
2. Framework có **giữ body trong buffer** trước khi gửi ra socket không?
3. Backend đã **gửi response headers** và **flush body** chưa?
4. Thư viện có **nén** hoặc gom dữ liệu trước khi chuyển đi không?
5. Đường truyền giữa backend và Nginx có thật sự xuất hiện các byte theo từng mốc không?

Ví dụ ứng dụng tạo 100 thông điệp trong RAM rồi gọi một `res.end(allMessages)` chỉ là **một response trả cuối**, không thành streaming vì Nginx có `proxy_buffering off`.

### 4.1. Flush không phải một gói TCP cho mỗi write

Một số framework cung cấp `flush()`, `flushHeaders()` hoặc `write()`; tên API phụ thuộc runtime. Chúng thường mang nghĩa **đẩy dữ liệu khỏi buffer của thư viện hoặc yêu cầu hệ thống gửi**, không phải cam kết dữ liệu đã đến UI.

- Một thông điệp ứng dụng có thể bị chia thành **nhiều** gói TCP hoặc frame HTTP/2.
- Nhiều thông điệp ứng dụng có thể bị gom vào **một** lần đọc của client.
- TLS record và congestion control cũng có thể đổi nhịp truyền.
- Client có thể buffer output khi ghi ra terminal, file, hoặc khi parser chưa nhận đủ delimiters.

Vì vậy, dùng **ranh giới message của giao thức ứng dụng** — chẳng hạn dòng NDJSON hoặc một event SSE kết thúc bằng dòng trống — thay vì dựa vào giả định một `write()` tương ứng một lần `read()`.

## 5. SSE: trường hợp dễ quan sát tác dụng của response buffering

**Server-Sent Events (SSE)** dùng HTTP response với loại nội dung thường là `text/event-stream`. Server liên tục gửi các khối text event, client dùng `EventSource` hoặc parser tương ứng để nhận thông báo.

Ví dụ body:

```text
: connected

event: progress
data: {"percent":20}

event: progress
data: {"percent":40}

event: complete
data: {"percent":100}

```

Trong SSE:

- `data:` mang payload; có thể có nhiều dòng data.
- `event:` chỉ tên loại event tùy chọn.
- `id:` có thể dùng cho cơ chế nối lại qua `Last-Event-ID`.
- **Dòng trống** kết thúc một sự kiện và cho phép parser dispatch.
- Dòng bắt đầu bằng `:` là comment, thường dùng làm heartbeat.
- Kết nối SSE một chiều: server → client qua HTTP response; muốn client → server cần request khác hoặc giao thức khác.

Nếu backend gửi `data: hello` nhưng chưa kết thúc event bằng dòng trống, browser có thể vẫn chưa gọi listener, dù proxy đã chuyển byte đến client. Đây là **độ trễ ở lớp parsing**, không nhất thiết là proxy buffering.

### 5.1. Cấu hình Nginx cho SSE

Giả sử ứng dụng SSE HTTP chạy ở `127.0.0.1:9001` và Nginx lab nghe cổng `8080`:

```nginx
upstream sse_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;
    server_name stream-lab.example;

    location = /events {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_set_header X-Request-ID $request_id;

        # Truyền nội dung tới client theo tiến độ upstream gửi.
        proxy_buffering off;

        # Endpoint SSE không nên dùng cache proxy cho luồng này.
        proxy_cache off;

        # Timeout đọc giữa hai lần upstream gửi dữ liệu liên tiếp.
        proxy_read_timeout 90s;

        # Thực hành: loại yếu tố nén khỏi phép so sánh timing.
        gzip off;
    }
}
```

Lưu ý:

- `proxy_pass http://sse_backend;` **không có thành phần URI**, nên request `/events` được gửi đến upstream với cùng path trong tình huống này.
- `proxy_http_version 1.1` và `Connection ""` giúp tránh gửi header hop-by-hop `Connection` không phù hợp tới upstream HTTP/1.1.
- `proxy_read_timeout 90s` đo thời gian giữa hai lần upstream gửi dữ liệu mà Nginx có thể đọc, **không phải** kết nối SSE phải kết thúc trong 90 giây.
- Không đặt `proxy_cache` cho endpoint SSE cần cập nhật ngay; kể cả response có header không cache, vẫn cần kiểm tra lớp cache khác ở edge/CDN.
- `gzip off` trong lab loại bỏ một nguồn gây gom dữ liệu; trong production việc nén hay không cần đo mức tiết kiệm băng thông và độ trễ thực tế.
- Với nhiều server Nginx, định nghĩa `upstream` ở context `http` và `server` ở context thích hợp; tránh trùng cổng với site đã có.

### 5.2. Upstream có thể dùng X-Accel-Buffering

Một backend muốn nhiều endpoint vẫn dùng buffering mặc định, còn riêng SSE tắt buffering, có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no
```

Nginx proxy hiểu `X-Accel-Buffering` trong các cấu hình hỗ trợ và có thể tắt buffering **cho response đó**. Điều này thuận tiện khi upstream biết rõ endpoint nào là stream, nhưng nó chỉ tác động nếu proxy không đặt `proxy_ignore_headers X-Accel-Buffering;`.

Trong hệ thống có nhiều proxy/CDN, header này **không phải tiêu chuẩn buộc mọi hop** dừng buffering. Nó cũng không thay thế việc cấu hình response streaming thực sự ở backend.

### 5.3. Content-Type không tự tắt buffering

`Content-Type: text/event-stream` giúp client hiểu dữ liệu theo SSE, nhưng **không tự thay thế** `proxy_buffering off` trong mọi Nginx instance. Ngược lại, `proxy_buffering off` cũng không tự thêm `Content-Type` hoặc format SSE hợp lệ.

Thiết kế đúng phải có cả **format ứng dụng**, **cơ chế gửi**, **cấu hình proxy**, và **client parser**.

## 6. Lab thực hành: backend phát năm event cách nhau một giây

Bài lab sử dụng Node.js với module `node:http` có sẵn, không cần cài package ngoài. Ví dụ dùng một backend cục bộ trên cổng 9001 và Nginx cục bộ trên cổng 8080. Chỉ thực hiện trên máy lab do bạn quản lý; không mở endpoint test hoặc lộ nội dung debug cho Internet.

### 6.1. Backend Node.js giả lập luồng SSE

Nội dung một file demo tùy chọn, chẳng hạn `sse-demo.js` trong **thư mục lab riêng của người học**:

```javascript
const http = require('node:http');

const server = http.createServer((req, res) => {
  if (req.url.split('?')[0] !== '/events') {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('not found\n');
    return;
  }

  res.writeHead(200, {
    'Content-Type': 'text/event-stream; charset=utf-8',
    'Cache-Control': 'no-cache, no-transform',
    'X-Accel-Buffering': 'no',
  });

  // Gửi headers và một comment ban đầu cho phép quan sát TTFB.
  res.flushHeaders();
  res.write(': connected\n\n');

  let count = 0;
  const timer = setInterval(() => {
    count += 1;

    const payload = JSON.stringify({
      step: count,
      at: new Date().toISOString()
    });

    res.write('event: tick\ndata: ' + payload + '\n\n');

    if (count >= 5) {
      clearInterval(timer);
      res.end();
    }
  }, 1000);

  res.on('close', () => clearInterval(timer));
});

server.listen(9001, '127.0.0.1', () => {
  console.log('SSE lab running at http://127.0.0.1:9001/events');
});
```

Chạy trong terminal của lab:

```bash
node sse-demo.js
```

Ứng dụng phát comment lúc bắt đầu, rồi năm event cách nhau khoảng một giây. Đây là lịch phát **của ứng dụng**, không bảo đảm client nhìn thấy chính xác ở các mốc 1, 2, 3, 4, 5 giây trong mọi môi trường.

Có thể kiểm tra trực tiếp upstream:

```bash
curl -i -N http://127.0.0.1:9001/events
```

`-N` (hoặc `--no-buffer`) yêu cầu `curl` không buffer output theo cơ chế hiển thị của chính nó. Nếu bỏ `-N`, output ở terminal có thể bị gom, dẫn tới kết luận sai rằng backend hoặc Nginx đang giữ dữ liệu.

### 6.2. Proxy lab với hai đường để so sánh

Thêm `location` so sánh vào một `server` Nginx lab duy nhất; cần một backend `sse_backend` đã định nghĩa như mục 5:

```nginx
upstream sse_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;
    server_name stream-lab.example;

    # Không response buffering: trường hợp ưu tiên độ trễ event.
    location = /events {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";

        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 90s;
        gzip off;
    }

    # Đối chứng: buffering bật.
    location = /buffered-events {
        # Dùng URI /events của backend cho URL đối chứng.
        proxy_pass http://sse_backend/events;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";

        proxy_buffering on;

        # Upstream demo có X-Accel-Buffering: no;
        # bỏ qua header này mới thử được chế độ buffering on.
        proxy_ignore_headers X-Accel-Buffering;

        proxy_cache off;
        proxy_read_timeout 90s;
        gzip off;
    }
}
```

Nếu **không** có `proxy_ignore_headers X-Accel-Buffering;` trong tuyến đối chứng, header `X-Accel-Buffering: no` do Node gửi có thể làm **cả hai tuyến đều không buffering**, khiến phép so sánh không có ý nghĩa.

Cũng cần hiểu rằng với tuyến buffered, Nginx **không nhất thiết giữ đủ cả năm event rồi mới gửi**. Kết quả cụ thể phụ thuộc kích thước các phần, buffer, tốc độ client và nhiều lớp khác; mục tiêu là đo sự khác biệt **trên môi trường thực**, không áp đặt một kết quả duy nhất.

### 6.3. Kiểm thử hai tuyến với curl

Sau khi backend demo đã chạy, cấu hình Nginx hợp lệ và đúng instance:

```bash
sudo nginx -t
sudo nginx -s reload
```

Thử:

```bash
# Tuyến ưu tiên streaming
curl -i -N \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/events

# Tuyến đối chứng có response buffering
curl -i -N \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/buffered-events
```

Ghi lại **thời điểm các event xuất hiện**, không chỉ nội dung in ra sau khi curl đã kết thúc. Có thể thêm trace timestamp:

```bash
curl --no-buffer --trace-time --trace-ascii - \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/events
```

`--trace-ascii -` in trace ra standard output, bao gồm thông tin gửi/nhận và thời gian theo `--trace-time`; kết quả nhiều dòng hơn output SSE thông thường. Các mốc thời gian phản ánh client quan sát, **không phải** timestamp byte rời khỏi backend.

Để đo TTFB và tổng thời gian request:

```bash
curl -sS -o /dev/null \
  -w 'TTFB=%{time_starttransfer}s TOTAL=%{time_total}s\n' \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/events
```

Với app demo gửi headers/comment ngay từ đầu, TTFB có thể thấp trong khi tổng thời gian vào khoảng vài giây. **Không dùng riêng hai con số này để khẳng định từng event đã tới sớm**; cần trace hoặc quan sát callback tại client.

### 6.4. Kiểm tra header upstream và cấu hình nạp thật

```bash
nginx -v
sudo nginx -t
sudo nginx -T
```

Đối chiếu tại Nginx instance nhận request:

- `location = /events` có `proxy_buffering off;` không?
- `location = /buffered-events` có `proxy_buffering on;` không?
- Backend có phát `X-Accel-Buffering: no` không?
- Tuyến đối chứng có `proxy_ignore_headers X-Accel-Buffering;` không?
- Có `proxy_cache`, `gzip`, `try_files`, `error_page` hoặc internal redirect làm thay đổi handler cuối không?
- Có CDN/proxy đứng trước Nginx mà curl thực sự đang đi qua không?

## 7. HTTP/1.1 chunked khác với streaming ứng dụng

Khi response HTTP/1.1 không có `Content-Length` cố định và cần truyền body thành từng phần trước khi kết thúc, có thể dùng `Transfer-Encoding: chunked`.

Ví dụ minh họa **cú pháp wire-level** của một body chunked:

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
6
 world
0

```

Các con số `5` và `6` là kích thước chunk ở dạng thập lục phân (trong thực tế có CRLF phân tách theo giao thức). `0` đánh dấu kết thúc phần thân chunked.

Tuy nhiên:

- **Chunked transfer encoding là cơ chế đóng khung body của HTTP/1.1**, không phải một định dạng message ứng dụng.
- Một chunk HTTP có thể chứa **nhiều SSE event**, hoặc một SSE event có thể bị chia thành các phần truyền khác nhau.
- Client HTTP thường **giải mã chunked** trước khi cung cấp body cho ứng dụng, nên ứng dụng không nhất thiết nhìn thấy các marker `5`/`6`.
- Có `Transfer-Encoding: chunked` **không bảo đảm** proxy không gom dữ liệu.
- Nginx có thể **thay cách framing** giữa upstream và client: chunking ở một chặng không nhất thiết tồn tại y nguyên ở chặng tiếp theo.

### 7.1. HTTP/2 và HTTP/3 không dùng HTTP/1.1 chunked

HTTP/2 truyền dữ liệu bằng **DATA frames** trong stream HTTP/2; HTTP/3 dùng cơ chế framing tương ứng trên QUIC. Header `Transfer-Encoding: chunked` của HTTP/1.1 **không phải** cách thể hiện body streaming trong HTTP/2/HTTP/3.

Do đó, không nên dùng “có chunked header hay không” làm phép thử duy nhất để xác định SSE hoặc response streaming qua HTTP/2. Điều cần kiểm tra là **dữ liệu ứng dụng có tới client tăng dần theo thời gian hay không**.

### 7.2. Content-Length không phải tín hiệu quyết định duy nhất

Một response có `Content-Length` vẫn có thể được truyền dần theo thời gian; độ dài body đã biết không có nghĩa server sẽ gửi toàn bộ body cùng lúc. Ngược lại, response không có Content-Length vẫn có thể bị server hoặc proxy giữ cho tới khi hoàn tất.

Quan sát **thời điểm byte/event tới client** quan trọng hơn suy luận từ riêng `Content-Length` hoặc `Transfer-Encoding`.

## 8. Request streaming: proxy_request_buffering là một cơ chế khác

Tới đây ta nói về **response từ backend về client**. Nhưng upload hoặc live ingestion có chiều ngược lại:

```text
Client --request body--> Nginx --request body--> Backend
```

`proxy_request_buffering` kiểm soát việc Nginx **đọc và buffer request body từ client** trước khi chuyển tới HTTP upstream:

- Với `proxy_request_buffering on` (thường là mặc định), Nginx đọc/buffer request body rồi mới gửi body tới backend. Điều này có thể sử dụng RAM hoặc tệp tạm, phụ thuộc kích thước và các directive liên quan.
- Với `proxy_request_buffering off`, Nginx có thể chuyển request body tới upstream **khi nhận từ client**, giảm thời gian backend phải đợi đến khi upload hoàn tất mới có byte đầu.
- Việc tắt buffering request **không tự làm response trả theo luồng**, và ngược lại `proxy_buffering off` **không làm upload truyền sớm**.

Ví dụ endpoint ingest có backend thực sự đọc stream:

```nginx
location /upload-stream/ {
    proxy_pass http://127.0.0.1:9002;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header Connection "";

    # Request body có thể được chuyển tiếp trong khi đang nhận.
    proxy_request_buffering off;

    # Không tự động buộc response cũng là stream.
    proxy_buffering on;

    client_max_body_size 100m;
}
```

### 8.1. Hạn chế cần biết với request chunked

Trong một số tổ hợp phiên bản/cấu hình, nếu request client dùng HTTP/1.1 **chunked transfer encoding**, Nginx có thể vẫn buffer request body mặc dù `proxy_request_buffering off`, trừ khi giao thức proxy upstream được cấu hình ở phiên bản hỗ trợ (ví dụ HTTP/1.1 hoặc HTTP/2 theo hỗ trợ của proxy module).

Vì vậy cần **kiểm tra tài liệu của phiên bản Nginx đang chạy** và kiểm thử với client/upload thực sự, không suy luận rằng mọi upload chunked đều lập tức được stream bởi một directive duy nhất.

### 8.2. Trade-off của request buffering

Khi request buffering bật, Nginx có thể đọc trọn request từ client, nhờ đó backend không phải bị giữ quá lâu bởi một uploader rất chậm. Khi tắt, backend có thể phải duy trì kết nối và tiếp nhận dữ liệu dần; nếu client dừng giữa chừng, một phần body có thể đã đến backend.

Vì thế:

- Backend phải xử lý **upload chưa hoàn tất**, kiểm tra tính toàn vẹn và dọn dữ liệu tạm.
- Thiết lập giới hạn kích thước, timeout, concurrency, authentication và quota phù hợp.
- Khả năng **chuyển sang upstream khác để retry** có thể bị hạn chế khi Nginx đã bắt đầu gửi request body tới một upstream; không thiết kế retry mù quáng cho các request có side effect.
- Phân biệt upload response từ app và tải file xuống từ app trong giám sát.

Tắt request buffering không phải mặc định tốt hơn; nó phù hợp khi backend cần xử lý **ngay trong lúc body đang tải lên** và chịu được backpressure, ngắt kết nối, retry khó hơn.

## 9. Backpressure: client chậm có thể giữ upstream lâu hơn

**Backpressure** xảy ra khi phía nhận đọc chậm hơn phía gửi. Ví dụ backend tạo 1 MB/s, nhưng client qua mạng di động chỉ nhận 100 KB/s. Dữ liệu phải được giữ lại ở đâu đó, hoặc quá trình gửi phải chậm xuống.

```mermaid
flowchart LR
    B["Backend nhanh"] --> N["Nginx"]
    N --> C["Client chậm"]
    C -. "nhận chậm" .-> N
    N -. "khi buffer đầy, áp lực ngược" .-> B
```

Với response buffering bật, Nginx có thể đọc upstream nhanh và giữ một phần response trong bộ nhớ/tệp tạm, giúp backend hoàn tất sớm hơn. Với buffering tắt, Nginx ít đọc trước hơn; khi client không nhận kịp, backend có thể bị giữ kết nối và chịu backpressure lâu hơn.

**Đây là trade-off vận hành, không phải lỗi của một trong hai lựa chọn.**

| Ưu tiên | Cách tiếp cận thường phù hợp | Chi phí/rủi ro |
| --- | --- | --- |
| Event có độ trễ thấp | `proxy_buffering off` cho route stream | Kết nối upstream giữ lâu, nhạy với client chậm |
| JSON/API thông thường | Buffering mặc định, chỉ điều chỉnh khi đo được vấn đề | Có thể không tối ưu cho phản hồi từng phần |
| Download lớn với client chậm | Có thể hưởng lợi từ buffering/cache/file serving | Tốn RAM, I/O/tệp tạm tùy cấu hình |
| Upload cần xử lý ngay | Xem `proxy_request_buffering off` | Backend nhận body chưa đầy đủ, retry khó, phải chống upload chậm |
| Fan-out SSE rất nhiều client | Cấu hình stream + quy hoạch connection/FD/worker/backend | Mỗi client có kết nối lâu; cần giám sát tài nguyên |

Nếu ứng dụng phát hàng nghìn thông điệp liên tục, cần kiểm tra API ghi dữ liệu có cung cấp tín hiệu backpressure hay không. Chẳng hạn trong Node.js, `res.write()` có thể trả `false` khi buffer ghi bị đầy; ứng dụng sản xuất cần quản lý nhịp tạo dữ liệu và sự kiện `drain` thay vì tiếp tục ghi vô hạn vào RAM.

Ví dụ Node.js ở lab chỉ gửi vài event nhỏ, **không phải mẫu tự động giải quyết backpressure cho một stream tốc độ cao**.

## 10. Timeout, heartbeat và khả năng ngắt giữa luồng

Streaming thường tạo kết nối kéo dài nhiều phút, thậm chí hàng giờ. Nếu proxy xem đó là kết nối “không hoạt động”, nó có thể đóng dù ứng dụng dự kiến còn gửi sự kiện.

### 10.1. proxy_read_timeout đo khoảng trống giữa các lần đọc

Ví dụ:

```nginx
location = /events {
    proxy_pass http://127.0.0.1:9001;
    proxy_buffering off;
    proxy_read_timeout 90s;
}
```

Nginx thường áp `proxy_read_timeout` cho **khoảng thời gian chờ giữa các lần đọc liên tiếp từ upstream**. Nếu upstream không gửi byte nào trong thời gian dài vượt ngưỡng, proxy có thể ngắt. Một SSE stream sống một giờ nhưng có dữ liệu đều đặn vẫn có thể hoạt động với timeout 90 giây.

Cách quản lý:

- Nếu sự kiện rất thưa, gửi heartbeat SSE dạng comment theo chu kỳ phù hợp:
  `: ping\n\n`.
- Chọn `proxy_read_timeout` đủ lớn cho nhịp gửi và độ trễ mạng thực tế.
- Xem cả idle timeout ở CDN, load balancer và client.
- Không tăng timeout vô hạn để che ứng dụng/backend treo.
- Phân biệt `proxy_connect_timeout` (kết nối upstream), `proxy_send_timeout` (gửi request upstream) và `proxy_read_timeout` (đọc response).

### 10.2. Khi đã gửi headers, không thể đổi status tùy ý

Giả sử backend đã gửi:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
```

và hai event thành công, rồi gặp lỗi ở giây thứ ba. Backend **không còn đơn giản đổi HTTP status thành 500** sau khi headers đã tới client. Thay vào đó, cần dùng cơ chế báo lỗi **trong giao thức ứng dụng** (ví dụ SSE `event: error`) và/hoặc đóng kết nối.

Vì vậy một stream có thể trả HTTP 200 nhưng **kết thúc bất thường**. Monitoring chỉ dựa trên status 2xx/5xx sẽ bỏ sót lỗi giữa luồng.

Trong một số trường hợp Nginx có thể trả 502/504 nếu upstream lỗi **trước khi response headers được chuyển tới client**. Nếu lỗi xảy ra **sau** khi một phần response đã được gửi, proxy không thể “quay lại” thay response đã truyền thành một trang lỗi hoàn chỉnh theo cách thông thường. Hãy theo dõi reset connection, thời gian sống của stream, số event và lỗi ở ứng dụng.

### 10.3. SSE reconnect không tự bảo đảm không mất sự kiện

`EventSource` có cơ chế reconnect, còn SSE có thể dùng `id:` và header `Last-Event-ID` để hỗ trợ nối lại. Nhưng muốn **không bỏ lỡ sự kiện**, backend phải có lưu trữ/sắp xếp event và cơ chế replay hoặc checkpoint phù hợp.

Không được kết luận “đã bật SSE + proxy_buffering off là mọi sự kiện sẽ được giao đúng một lần”. Ngắt kết nối và retry có thể dẫn tới mất hoặc lặp event, tùy thiết kế ứng dụng.

## 11. Cache, compression và nhiều tầng proxy

Một request có thể đi qua nhiều tầng:

```text
Browser → CDN → Edge load balancer → Nginx → Service mesh → Backend
```

Dù Nginx cuối có `proxy_buffering off`, CDN hoặc sidecar đứng trước client vẫn có thể gom response hoặc cache content. Khi dữ liệu đến muộn, cần kiểm tra từng đoạn của chuỗi.

### 11.1. Cache

Với response streaming có nội dung cá nhân hóa hoặc liên tục thay đổi:

- Thường tránh cache proxy cho endpoint stream, ví dụ `proxy_cache off;` ở location phù hợp.
- Backend nên đưa các header cache phù hợp, chẳng hạn `Cache-Control: no-cache, no-transform` cho SSE (tùy yêu cầu).
- Xem thêm cache ở CDN, browser, service worker, reverse proxy khác; mỗi tầng có thể có luật riêng.
- Response phụ thuộc cookie, token hoặc tenant cần chính sách cache rõ ràng để không rò rỉ dữ liệu qua cache dùng chung.

Không nên mặc định một `Cache-Control` duy nhất sẽ bắt buộc mọi proxy thực thi đúng hành vi trong mọi hệ thống. Cần thử với topology và cấu hình thực tế.

### 11.2. Compression

Nén có thể giảm băng thông, nhưng một số pipeline nén có bộ nhớ đệm và có thể không xuất dữ liệu ngay sau mỗi event nhỏ. Trong lab timing, tắt nén cho endpoint stream giúp cô lập yếu tố:

```nginx
location = /events {
    proxy_pass http://127.0.0.1:9001;
    proxy_buffering off;
    gzip off;
}
```

Đây không phải khuyến cáo tắt gzip trên toàn bộ website. Các file tĩnh và JSON thông thường có thể hưởng lợi đáng kể từ nén. Cần đo **độ trễ event thực** và mức sử dụng băng thông trước khi chọn chính sách production.

### 11.3. HTTP version và các proxy trung gian

Client có thể dùng HTTP/2/HTTP/3 tới edge, trong khi edge nói HTTP/1.1 với Nginx và Nginx dùng HTTP/1.1 tới backend. Mỗi chặng có thể framing khác nhau. Streaming đúng nghĩa vẫn có thể hoạt động, nhưng không nên tin một header wire-level ở một hop sẽ giữ nguyên trên mọi hop.

Nếu một luồng hoạt động trực tiếp với backend nhưng bị trễ qua CDN, kiểm tra chính sách response transformation/buffering của CDN thay vì chỉ sửa Nginx. Nếu nó đã trễ ngay từ backend, ưu tiên kiểm tra khả năng flush của ứng dụng.

## 12. WebSocket và gRPC streaming không dùng y hệt cấu hình SSE

### 12.1. WebSocket

Với WebSocket truyền thống sử dụng HTTP/1.1 Upgrade, sau `101 Switching Protocols`, Nginx chuyển sang chế độ tunnel giữa client và upstream. Điều này khác với **response SSE** dùng `text/event-stream` qua HTTP response bình thường.

Ví dụ định hướng cấu hình WebSocket:

```nginx
# Trong http {}:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://127.0.0.1:9003;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
```

Ở đây, cần quan tâm handshake, Upgrade/Connection, idle timeout, và nhịp ping/pong. **Không áp dụng máy móc việc “tắt proxy_buffering là streaming” cho WebSocket** mà bỏ qua cơ chế nâng cấp protocol.

### 12.2. gRPC server-streaming và bidirectional streaming

gRPC thường chạy qua HTTP/2 và có framing message, flow control và trạng thái RPC riêng. Nginx cấu hình gRPC bằng các directive như `grpc_pass`, `grpc_read_timeout`, `grpc_send_timeout` và các tùy chọn của gRPC module.

```nginx
server {
    listen 8443 ssl http2;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/grpc-privkey.pem;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
        grpc_read_timeout 90s;
    }
}
```

Ví dụ này chỉ mô tả nơi cấu hình, chưa đủ để triển khai gRPC production. **`proxy_buffering` thuộc HTTP proxy module cho `proxy_pass`, không phải công tắc điều khiển mọi `grpc_pass` stream**. Kiểm tra module, backend HTTP/2, TLS, gRPC status, timeout và flow control theo riêng giao thức.

## 13. Đo log Nginx: nhìn upstream và client ở các mốc khác nhau

Trong context `http`, có thể cấu hình log cho lab streaming:

```nginx
log_format stream_trace
    'request="$request" status=$status '
    'rt=$request_time '
    'uct="$upstream_connect_time" '
    'uht="$upstream_header_time" '
    'urt="$upstream_response_time" '
    'bytes=$body_bytes_sent '
    'upstream="$upstream_addr"';

access_log /var/log/nginx/stream-trace.log stream_trace;
```

| Biến | Diễn giải | Điều không nên suy ra |
| --- | --- | --- |
| `$request_time` | Thời gian xử lý request tại Nginx đến thời điểm ghi log | Không tự cho biết event #1 đến client lúc nào |
| `$upstream_connect_time` | Thời gian Nginx thiết lập kết nối upstream | Không phải thời điểm backend bắt đầu phát event |
| `$upstream_header_time` | Thời gian đến khi Nginx nhận response headers từ upstream | Không phải thời điểm client parser dispatch event |
| `$upstream_response_time` | Thời gian tương tác với upstream cho response | Không phải lịch từng chunk/event |
| `$body_bytes_sent` | Lượng byte body Nginx gửi về client | Không phản ánh trực tiếp giá trị từng event |
| `$upstream_addr` | Đích upstream đã xử lý request | Không khẳng định response đã flush kịp |

Một SSE stream sống 30 phút có thể tạo access log **sau khi kết nối kết thúc**, không lập tức có một log cho từng event. Nếu cần theo dõi độ trễ tiến độ trong stream, hãy instrument **timestamp khi backend phát** và **timestamp client nhận/dispatch**, kết hợp request ID với log proxy.

### 13.1. Cách định vị tầng gây trễ

Làm lần lượt:

1. **Gọi trực tiếp backend** (trong mạng lab) bằng `curl -N` và quan sát nhịp event.
2. **Gọi qua Nginx nội bộ** với cùng request, xác minh location, `proxy_buffering`, `X-Accel-Buffering` và `proxy_cache`.
3. **Gọi qua edge/CDN** như client thật, kiểm tra khác biệt so với Nginx nội bộ.
4. **Kiểm tra chương trình client/browser** có buffer, parse đúng delimiter SSE hoặc đọc stream theo từng phần không.
5. **So sánh thời gian backend phát** và thời gian client nhận event; không đoán chỉ từ HTTP status.

Nếu trực tiếp backend đã gom dữ liệu, tập trung vào framework/flush. Nếu backend đều đặn nhưng qua Nginx bị gom, kiểm tra response buffering/nén. Nếu Nginx trực tiếp tốt mà qua CDN chậm, kiểm tra CDN/edge. Nếu curl hiển thị đều mà UI cập nhật cuối, xem parser/state rendering ở ứng dụng client.

## 14. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra và hướng xử lý |
| --- | --- | --- |
| SSE xuất hiện tất cả event sau khi backend kết thúc | App không flush, proxy buffering, compression hoặc client buffer | Thử trực tiếp backend với `curl -N`, rồi qua từng hop |
| `proxy_buffering off` nhưng vẫn không thấy event | App chưa phát body, còn proxy khác, thiếu delimiter SSE hoặc client buffer | So sánh trace byte và callback event |
| TTFB thấp nhưng UI không hiện tiến độ | Headers/comment gửi sớm; event chưa đầy đủ hoặc UI gom render | Đo time-to-first-useful-event, kiểm tra `\n\n` |
| `X-Accel-Buffering: no` không hiệu lực | `proxy_ignore_headers` hoặc hop khác không hiểu header | Đọc `nginx -T` và so sánh endpoint lab |
| Tắt buffering cho toàn site làm backend nhiều kết nối chờ | Client chậm gây backpressure lên upstream | Chỉ tắt theo route streaming, theo dõi tài nguyên |
| Stream rớt sau khoảng thời gian không có event | `proxy_read_timeout` hoặc idle timeout LB/CDN | Heartbeat SSE và cấu hình timeout theo từng hop |
| Stream trả HTTP 200 nhưng mất dữ liệu cuối | Backend chết/đóng giữa luồng, client disconnect | Log lỗi và số event, thiết kế reconnect/replay |
| Thấy chunked nhưng dữ liệu vẫn đến muộn | Chunked là framing, không bảo đảm flush | Đo nhận byte/event thật, kiểm tra buffering |
| Không thấy Transfer-Encoding: chunked khi dùng HTTP/2 | HTTP/2 không dùng HTTP/1.1 chunked | Quan sát DATA frames/stream, không dựa vào TE |
| Download lớn dùng quá nhiều disk | Response buffering ghi proxy temp file | Xem `proxy_temp_path` và các buffer/giới hạn |
| Upload lớn backend chỉ nhận khi client gửi xong | `proxy_request_buffering` bật hoặc upstream/app buffer | Kiểm tra request buffering và hỗ trợ giao thức |
| Tắt request buffering nhưng upload chunked vẫn bị giữ | Hạn chế giao thức upstream/version hoặc client/framework | Kiểm tra `proxy_http_version`, Nginx version, đo request body |
| SSE chạy nội bộ tốt nhưng qua CDN bị gom | CDN/edge buffering, nén hoặc cache | So sánh trực tiếp với CDN, xem chính sách streaming |
| JSON Lines bị parser lỗi | Parser giả định một network chunk bằng một JSON object | Tách theo newline, xử lý dữ liệu split/coalesced |
| Proxy đọc upstream sớm nhưng client rất chậm | Backpressure, bandwidth, socket hoặc proxy buffers | Đo thời gian client nhận, không chỉ upstream completion |
| Backend trả 502 sau khi đã gửi body một phần | Thường không thể thay status đã gửi; có thể là reset/stream lỗi | Quan sát status thực, disconnect, log và signaling in-band |

## 15. Tự kiểm tra và bài tập vận dụng

**Câu 1.** Backend phát một event mỗi giây nhưng UI chỉ cập nhật sau 5 giây. Có thể kết luận chắc `proxy_buffering` đang bật không?

**Đáp án:** Không. Cần kiểm tra backend có flush, Nginx buffering, proxy/CDN khác, gzip, client stdout buffering và parser/UI. Một triệu chứng có nhiều nguyên nhân.

**Câu 2.** Nếu `proxy_buffering on`, Nginx có bắt buộc chờ toàn bộ response kết thúc mới truyền byte đầu tiên không?

**Đáp án:** Không. Nginx có thể chuyển dữ liệu trước khi response hoàn tất. Buffering thay đổi cách đọc trước và giữ dữ liệu; kết quả với event nhỏ phải được đo trên môi trường thật.

**Câu 3.** `proxy_buffering off` có đồng nghĩa tắt `proxy_request_buffering` không?

**Đáp án:** Không. Chúng điều khiển hai chiều **response** và **request body** riêng biệt.

**Câu 4.** Tại sao `curl -N` hữu ích khi thử SSE?

**Đáp án:** Nó tắt buffering output của chính curl, giúp phân biệt trường hợp dữ liệu đã tới client nhưng công cụ hiển thị giữ lại.

**Câu 5.** `Content-Type: text/event-stream` có đủ làm Nginx tự tắt buffering không?

**Đáp án:** Không nên dựa vào điều đó. Cần kiểm tra `proxy_buffering off` hoặc cơ chế `X-Accel-Buffering: no` được Nginx chấp nhận, cùng hành vi toàn tuyến.

**Câu 6.** Backend gửi SSE `data: hello` chưa có dòng trống kết thúc. Client chưa báo event; đây có chắc là buffering proxy không?

**Đáp án:** Không. Parser SSE thường chờ đủ delimiters kết thúc event. Dữ liệu có thể đã truyền tới client nhưng chưa thành một event hoàn chỉnh.

**Câu 7.** Vì sao tuyến đối chứng `proxy_buffering on` không có ý nghĩa nếu upstream trả `X-Accel-Buffering: no`?

**Đáp án:** Nginx có thể dùng header upstream để tắt buffering cho response đó, làm mất khác biệt giữa hai tuyến. Lab dùng `proxy_ignore_headers X-Accel-Buffering;` ở tuyến đối chứng để cô lập chế độ.

**Câu 8.** SSE response kéo dài 20 phút, `proxy_read_timeout 90s`. Có phải Nginx sẽ ngắt đúng sau 90 giây?

**Đáp án:** Không. Timeout liên quan tới khoảng im lặng giữa các lần đọc upstream; gửi dữ liệu hoặc heartbeat đều đặn có thể giữ stream hoạt động lâu hơn. Cần xét timeout các hop khác.

**Câu 9.** Một stream đã gửi HTTP 200 và hai event rồi backend lỗi. Nginx có thể đổi response thành HTTP 500 như chưa gửi gì không?

**Đáp án:** Không theo cách thông thường vì response headers/body đã bắt đầu truyền. Ứng dụng cần phát lỗi trong luồng hoặc đóng kết nối, và client phải có cơ chế xử lý/retry.

**Câu 10.** Một request upload cần backend xử lý file ngay khi client đang gửi. Nên xem directive nào?

**Đáp án:** `proxy_request_buffering off`, kết hợp `proxy_http_version` phù hợp, backend đọc stream, giới hạn kích thước/timeout, xử lý upload ngắt dở và kiểm thử thực tế.

**Câu 11.** Nginx trả dữ liệu streaming qua HTTP/2 nhưng không có `Transfer-Encoding: chunked`. Điều đó chứng minh không streaming?

**Đáp án:** Không. HTTP/2 dùng DATA frames, không dùng chunked transfer encoding của HTTP/1.1; cần quan sát việc dữ liệu ứng dụng đến dần.

**Câu 12.** Vì sao tắt buffering có thể làm backend bận hơn dù event tới người dùng sớm hơn?

**Đáp án:** Client chậm có thể gây backpressure, Nginx ít đọc trước nên upstream phải giữ kết nối lâu hơn. Đây là trade-off giữa độ trễ event và sử dụng tài nguyên.

## 16. Checklist thiết kế và kiểm thử streaming

1. **Xác định loại dữ liệu:** SSE, NDJSON, download, WebSocket hay gRPC; không áp cùng directive cho mọi giao thức.
2. **Vẽ đường đi:** client → CDN/edge → Nginx → backend, đánh dấu proxy nào có thể buffer/cache/nén.
3. **Kiểm tra backend trước:** phát headers/body từng phần, flush và tạo message delimiter đúng.
4. **Chọn `proxy_buffering` theo route:** tắt cho response cần latency thấp; giữ/đánh giá buffering cho API thông thường và client chậm.
5. **Kiểm tra `X-Accel-Buffering`:** upstream có bật/tắt không, Nginx có bỏ qua header không.
6. **Không nhầm request/response:** nếu cần upload stream, xem `proxy_request_buffering` riêng.
7. **Kiểm tra cache/nén:** cho streaming cần phản hồi tức thời, kiểm thử với cache, gzip và CDN thực tế.
8. **Chọn timeout/heartbeat:** đánh giá nhịp event, idle timeout ở từng hop và số kết nối dài.
9. **Thiết kế backpressure:** kiểm soát tốc độ phát, bộ nhớ và xử lý client disconnect.
10. **Theo dõi cả lỗi giữa luồng:** status 200 không bảo đảm stream kết thúc thành công; dùng event ID, reconnect/replay khi cần.
11. **Đo mốc thực:** TTFB, event đầu tiên, nhịp event, thời gian hoàn tất; so backend trực tiếp với Nginx/CDN.
12. **Thử bằng công cụ không buffer:** `curl -N`, trace thời gian, client parser; dùng `nginx -t`/`nginx -T` để xác minh đúng instance.

**Kết luận:** streaming là đặc tính **đầu cuối**. Backend phải thực sự phát và flush từng phần; Nginx phải chuyển tiếp phù hợp; mọi CDN/proxy phía trước không được giữ dữ liệu ngoài dự tính; và client cần đọc/parse đúng cách. `proxy_buffering off` là công cụ quan trọng cho response có độ trễ thấp, nhưng quyết định cuối cùng phải dựa trên **thời điểm dữ liệu hữu ích tới client** cùng trade-off tài nguyên, chứ không chỉ một dòng directive hoặc header giao thức.

## Tài liệu tra cứu

- [Nginx — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [Nginx — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering)
- [Nginx — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Nginx — ngx_http_proxy_module: proxy_ignore_headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_headers)
- [Nginx — ngx_http_core_module: send_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#send_timeout)
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
