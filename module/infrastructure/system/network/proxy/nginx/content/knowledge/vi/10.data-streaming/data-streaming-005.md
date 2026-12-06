# Bật hoặc tắt `proxy_buffering` khi nhận phản hồi từ upstream

## 1. Bài toán: phản hồi nhanh nhưng dữ liệu đến chậm

Một ứng dụng web có nhiều kiểu phản hồi:

- `GET /api/orders` trả JSON vài kilobyte; client chỉ cần kết quả hoàn chỉnh.
- `GET /download/report` trả tệp hàng chục megabyte; client có thể sử dụng mạng chậm.
- `GET /events` mở **Server-Sent Events (SSE)** và gửi sự kiện từng giây.
- `GET /stream/chat` gửi từng phần dữ liệu ngay khi backend tạo được, ví dụ đầu ra tiến dần của một tác vụ.
- Kết nối WebSocket hoặc gRPC có đặc thù truyền hai chiều/streaming riêng.

Khi Nginx đứng giữa client và ứng dụng, một câu hỏi quan trọng là: **Nginx nên đọc thật nhanh phản hồi từ upstream và tạm giữ dữ liệu, hay chuyển từng phần đến client khi nhận được?**

Directive `proxy_buffering` điều khiển lựa chọn đó đối với **response từ HTTP upstream** qua `proxy_pass`.

```nginx
proxy_buffering on;   # Bật đệm phản hồi từ upstream.
proxy_buffering off;  # Tắt cơ chế đệm phản hồi thông thường.
```

Đây là chủ đề của chương **Truyền dữ liệu** trong module **NETWORK_PROXY_NGINX**, nơi Nginx được thực hành làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Bài liên hệ buffering với cache, WebSocket, gRPC, access control, giới hạn lưu lượng, logging và cách chẩn đoán lỗi trước backend, nhưng trọng tâm là **cơ chế đọc và gửi HTTP response**.

Sau bài này, người học có thể:

1. Phân biệt phản hồi được buffering và phản hồi được chuyển tiếp theo luồng.
2. Hiểu tác động tới **độ trễ xuất hiện dữ liệu**, **RAM**, **đĩa tạm**, **kết nối backend** và **client chậm**.
3. Biết khi nào ưu tiên `proxy_buffering on` hay `off`.
4. Cấu hình `proxy_buffer_size`, `proxy_buffers` và file tạm đúng phạm vi.
5. Sử dụng `X-Accel-Buffering` để cho backend điều khiển hành vi theo từng response khi thích hợp.
6. Phân biệt `proxy_buffering` với `proxy_request_buffering`, caching, HTTP/2 và ứng dụng streaming.
7. Tự dựng một backend SSE nhỏ và kiểm tra kết quả bằng `curl -N` cùng log Nginx.

## 2. Hai hướng dữ liệu: request và response

Trong reverse proxy, dữ liệu chạy theo hai hướng khác nhau:

```mermaid
flowchart LR
    C["Client<br/>trình duyệt / curl"]
    N["Nginx reverse proxy"]
    U["Upstream<br/>ứng dụng HTTP"]
    C -->|"Request body<br/>upload, POST"| N
    N -->|"Request tới backend"| U
    U -->|"Response headers + body"| N
    N -->|"Response tới client"| C
```

Hai directive có tên giống nhau nhưng không đồng nghĩa:

| Directive | Điều khiển hướng nào? | Câu hỏi |
| --- | --- | --- |
| `proxy_request_buffering` | Client → Nginx → upstream | Nginx có cần đọc/đệm request body từ client trước khi gửi backend? |
| `proxy_buffering` | Upstream → Nginx → client | Nginx có chủ động đọc/đệm response từ backend trước khi gửi client? |

Ví dụ:

```nginx
location /upload/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_request_buffering off;
    proxy_buffering on;
}
```

Cấu hình này có thể **stream request body lên backend** nhưng vẫn **buffer response từ backend**. Không có mâu thuẫn: hai directive xử lý hai hướng riêng.

Trong phần lớn bài, từ “buffering” không thêm tiền tố sẽ chỉ **`proxy_buffering` cho response**.

## 3. Khi `proxy_buffering on`: Nginx đọc từ upstream sớm

Khi bật `proxy_buffering on`, Nginx cố gắng **nhận dữ liệu từ upstream sớm nhất có thể** rồi giữ nó trong các buffer. Nếu response không chứa hết trong bộ nhớ và điều kiện cho phép, Nginx có thể ghi một phần ra **temporary file**.

```mermaid
flowchart LR
    U["Upstream<br/>trả response"]
    R["Nginx<br/>proxy_buffer_size<br/>proxy_buffers"]
    D["Temporary file<br/>khi cần và được phép"]
    C["Client"]
    U -->|"Đọc nhanh"| R
    R -->|"Gửi theo khả năng client"| C
    R -->|"Spill khi buffer không đủ"| D
    D -->|"Đọc lại để gửi"| C
```

Cơ chế tổng quát:

1. Nginx nhận header response từ upstream, dùng vùng đệm dành cho phần đầu response.
2. Với body, Nginx đọc các chunk từ upstream vào các buffer được cấu hình.
3. Đồng thời Nginx gửi dữ liệu đã có đến client theo khả năng ghi trên kết nối phía client.
4. Nếu client chậm và dữ liệu tích lũy vượt lượng buffer đang sẵn có, Nginx có thể ghi phần dư vào file tạm (nếu chính sách cho phép).
5. Khi client tiếp tục nhận, Nginx lấy dữ liệu từ bộ nhớ/file tạm để gửi tiếp.

**Bật buffering không có nghĩa Nginx nhất thiết phải nhận xong toàn bộ response rồi mới gửi byte đầu tiên.** Nginx vẫn có thể chuyển dữ liệu từ buffer sang client trong lúc tiếp tục đọc upstream. Mức độ trì hoãn của các chunk nhỏ phụ thuộc cách buffer được sử dụng, độ lớn response, tốc độ client, các lớp proxy và cách backend flush dữ liệu.

### Vì sao buffering hữu ích?

- **Giảm thời gian upstream bị giữ vì client chậm:** Nginx có thể đọc response nhanh khỏi backend để backend kết thúc việc phục vụ request sớm hơn.
- **Tận dụng xử lý I/O và buffer của Nginx:** Nginx điều tiết việc gửi cho nhiều client có tốc độ khác nhau.
- **Phù hợp với phần lớn API JSON/HTML thông thường** không yêu cầu hiển thị từng phần ngay khi backend tạo ra.
- **Hữu ích với download** khi backend tạo dữ liệu nhanh nhưng client nhận chậm, miễn là tài nguyên buffer/file tạm được quản lý.
- **Tách nhịp giữa backend và client** ở mức nhất định, nhưng không loại bỏ tất cả áp lực ngược lên upstream.

### Chi phí phải trả

- Dùng RAM cho buffer của các request đang hoạt động.
- Có thể phát sinh ghi/đọc đĩa tạm, tăng I/O và chiếm filesystem.
- Những chunk nhỏ của ứng dụng streaming có thể **không được client thấy kịp thời**, dù backend đã `write`/flush.
- Khi buffering hoặc file tạm đạt giới hạn, một upstream tạo dữ liệu nhanh vẫn có thể phải chờ; buffering không tạo bộ nhớ vô hạn.

## 4. Khi `proxy_buffering off`: chuyển dữ liệu theo nhịp nhận

Khi tắt `proxy_buffering`, Nginx không cố đọc toàn bộ response để tích lũy trong hệ thống buffer như chế độ `on`. Thay vào đó, nó **chuyển response đến client đồng bộ với việc nhận dữ liệu từ upstream**, chịu ảnh hưởng của tốc độ gửi tới client.

```mermaid
flowchart LR
    U["Upstream<br/>SSE / stream / chunk"]
    N["Nginx<br/>proxy_buffering off"]
    C["Client<br/>đọc từng phần"]
    U -->|"chunk 1"| N -->|"chunk 1"| C
    U -->|"chunk 2 sau đó"| N -->|"chunk 2"| C
    U -->|"chunk 3 sau đó"| N -->|"chunk 3"| C
```

Những điểm quan trọng:

- Nginx vẫn dùng **một vùng đệm để đọc dữ liệu**, với kích thước liên quan đến `proxy_buffer_size`. `off` **không có nghĩa bộ nhớ đệm bằng 0**.
- Nginx không cố ý lưu toàn response vào bộ nhớ hoặc file tạm chỉ để phục vụ cơ chế proxy response buffering thông thường.
- **Client chậm có thể làm Nginx giảm tốc độ đọc upstream**, khiến backend phải giữ response/connection lâu hơn.
- `off` giúp giảm một nguồn gây trễ cho SSE và HTTP streaming, nhưng **không bảo đảm mỗi lần backend gọi `write` sẽ lập tức trở thành một TCP packet hoặc một dòng hiển thị ở client**.
- Kernel/TCP, TLS, HTTP/2 framing, compression, buffering ở backend, load balancer/CDN và client library đều có thể ảnh hưởng thời điểm dữ liệu hiển thị.

### Tại sao streaming không chỉ là tắt một dòng?

Để một SSE event xuất hiện ngay, phải có một chuỗi điều kiện:

```text
Backend tạo event
  -> backend flush dữ liệu thật
  -> Nginx nhận được
  -> proxy_buffering không giữ chunk quá lâu
  -> gzip/compression không gom chunk ngoài ý muốn
  -> LB/CDN ở các hop khác không tự đệm
  -> client thực sự đọc và hiển thị theo luồng
```

Nếu chỉ tắt `proxy_buffering` mà backend đợi 30 giây mới flush, client vẫn chờ 30 giây. Nếu backend flush tốt nhưng một CDN ở trước Nginx đệm phản hồi, kết quả cuối cũng có thể bị trễ.

## 5. Bảng quyết định `on` và `off`

| Khía cạnh | `proxy_buffering on` | `proxy_buffering off` |
| --- | --- | --- |
| Mục tiêu | Đọc từ upstream sớm, tạm giữ dữ liệu, điều tiết gửi client | Giữ nhịp chuyển tiếp gần hơn với lúc upstream gửi |
| RAM cho response | Có thể dùng nhiều buffer khi cần | Chủ yếu dùng buffer đọc phù hợp; không có nghĩa 0 RAM |
| Temporary file | Có thể dùng nếu response vượt buffer và cho phép | Không dùng cơ chế spool-to-temp thông thường của proxy response buffering |
| Client chậm | Có thể giải phóng backend sớm hơn nhờ đọc trước; có thể cần disk | Backpressure tới upstream rõ hơn, backend/connection có thể bị giữ lâu |
| SSE / event streaming | Có thể tăng trễ xuất hiện event nhỏ | Thường phù hợp hơn |
| JSON / HTML ngắn | Thường phù hợp | Có thể dùng, nhưng không nhất thiết mang lại lợi ích |
| Download lớn | Có ích để tách backend khỏi client chậm, đánh đổi I/O | Giảm buffer/spool, nhưng upstream có thể phải truyền lâu hơn |
| `proxy_limit_rate` | Directive giới hạn tốc độ nhận từ upstream có hiệu lực khi buffering bật | Cơ chế giới hạn này không hoạt động như mong đợi khi buffering tắt |
| Header backend `X-Accel-Buffering` | Có thể thay đổi hành vi theo từng response | Có thể bị backend bật lại, nếu không dùng `proxy_ignore_headers` |

**Không có giá trị `on` hoặc `off` tối ưu cho mọi ứng dụng.** Cần chọn theo đặc điểm response, tốc độ client, số request đồng thời, tài nguyên RAM/disk và yêu cầu hiển thị dữ liệu.

## 6. Cú pháp, ngữ cảnh và mặc định

`proxy_buffering` là directive thuộc HTTP proxy module:

```nginx
proxy_buffering on;
proxy_buffering off;
```

Các ngữ cảnh thường dùng: `http`, `server` và `location`. Mặc định của directive là **`on`**.

Ví dụ kế thừa/ghi đè:

```nginx
http {
    proxy_buffering on;

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;
            # Kế thừa on.
        }

        location /events/ {
            proxy_pass http://127.0.0.1:3000;
            proxy_buffering off;
            # Chỉ nhánh này tắt.
        }
    }
}
```

Thực tế, nếu file site nằm dưới `conf.d` và đã được `nginx.conf` include **trong `http`**, chỉ đặt `server` (và các directive được phép ở `http` như `upstream`/`log_format`) vào file include; không chèn một khối `http { ... }` bên trong `http`.

**Để đọc cấu hình thật**, dùng:

```bash
nginx -t
nginx -T
```

`nginx -t` kiểm tra cú pháp và một số tài nguyên cần truy cập; `nginx -T` in cấu hình đã include. Kết quả `-T` không tự giải thích mọi hành vi của backend hay CDN; phải kết hợp với thử nghiệm thực tế. Không chia sẻ công khai đầu ra `-T` nếu chứa dữ liệu cấu hình nhạy cảm.

## 7. Các buffer liên quan khi `proxy_buffering on`

Trong nhiều tình huống, `proxy_buffering on` phối hợp với các directive sau:

```nginx
proxy_buffering on;

proxy_buffer_size 8k;
proxy_buffers 8 16k;
proxy_busy_buffers_size 32k;

proxy_temp_file_write_size 32k;
proxy_max_temp_file_size 64m;
```

| Directive | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `proxy_buffer_size` | `8k` | Kích thước buffer nhận phần đầu response (thường gồm header) từ upstream; khi `off`, cũng ảnh hưởng lượng dữ liệu đọc mỗi lần |
| `proxy_buffers` | `8 16k` | Nhóm 8 buffer, mỗi buffer 16 KiB, phục vụ đọc response khi bật buffering |
| `proxy_busy_buffers_size` | `32k` | Giới hạn lượng buffer đang bận gửi response tới client trong điều kiện buffering; không phải giới hạn kích thước toàn response |
| `proxy_temp_file_write_size` | `32k` | Quy mô dữ liệu Nginx ghi mỗi lượt vào file tạm trong cơ chế buffering |
| `proxy_max_temp_file_size` | `64m` | Giới hạn kích thước temporary file của response proxy theo chính sách module; không phải giới hạn dung lượng response HTTP |
| `proxy_temp_path` | đường dẫn filesystem | Nơi lưu file tạm khi spill-to-disk |

### Tính thử dung lượng bộ đệm

`proxy_buffers 8 16k;` nghĩa là **8 × 16 KiB = 128 KiB** cho nhóm buffer đó. Cộng với `proxy_buffer_size 8k;` tạo ra khoảng 136 KiB dung lượng cấu hình liên quan ở request có dùng đủ các buffer.

Đây là **ước lượng phục vụ sizing**, không phải cam kết mỗi request luôn chiếm đúng 136 KiB: Nginx có thể cấp phát động, dùng các buffer cho mục đích khác nhau và còn có header, cấu trúc request, socket, SSL, kết nối backend/client, cache và tài nguyên của module khác.

Giả sử có 2.000 response đang hoạt động và tất cả đều cần dùng gần đủ nhóm buffer được cấu hình, phần RAM dành cho response có thể lên tới mức hàng trăm MiB, trước khi tính các tài nguyên khác. Không nên tăng `proxy_buffers` đồng loạt chỉ để giảm số lần ghi file tạm mà chưa đo concurrency, RSS của worker và áp lực đĩa.

### `proxy_buffer_size` và lỗi upstream header quá lớn

Nginx có thể báo lỗi như `upstream sent too big header while reading response header from upstream` nếu header upstream vượt khả năng chứa của buffer thích hợp.

Tăng `proxy_buffer_size` trong phạm vi hợp lý có thể giúp một trường hợp cụ thể, nhưng trước hết kiểm tra backend có phát header/cookie quá lớn hay không. Tắt `proxy_buffering` không phải một cách thay thế đáng tin cậy cho việc xử lý giới hạn header: Nginx vẫn phải đọc và phân tích HTTP header trước khi gửi response.

## 8. File tạm: `proxy_temp_path` và `proxy_max_temp_file_size`

Khi response lớn hơn buffer RAM hoặc client chậm, Nginx có thể ghi dữ liệu vào disk:

```nginx
proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
proxy_max_temp_file_size 64m;
proxy_temp_file_write_size 32k;
```

Điều cần kiểm tra:

1. **Filesystem tồn tại và Nginx worker có quyền ghi** vào thư mục temporary file.
2. Dung lượng disk và inode còn đủ cho các request đồng thời.
3. Ổ đĩa có khả năng đáp ứng IOPS và throughput cho workload.
4. Các giới hạn được áp dụng theo loại dữ liệu: response buffering không đồng nghĩa hệ thống cache lâu dài.
5. Nếu chạy trong container, thư mục ghi file tạm có thể nằm trên writable layer; cần xét dung lượng và chính sách storage của container.

### Tắt file tạm có đồng nghĩa tắt buffering?

Không. Ví dụ:

```nginx
proxy_buffering on;
proxy_max_temp_file_size 0;
```

`proxy_max_temp_file_size 0` tắt cơ chế lưu response proxy vào **temporary file** trong những trường hợp directive này áp dụng. Nginx **vẫn buffer trong RAM**. Nếu bộ đệm đã đầy mà client quá chậm, Nginx có thể phải giảm nhịp đọc upstream để tránh lưu vượt khả năng.

**Giới hạn quan trọng:** ngưỡng `proxy_max_temp_file_size` không được diễn giải như một quota chung cho mọi dữ liệu mà Nginx có thể lưu. Những response thuộc cơ chế cache hoặc lưu trữ ra file theo directive khác có thể không chịu cùng giới hạn. Phải phân biệt `proxy_temp_path` với `proxy_cache_path` và các cơ chế ghi ra disk khác.

### Response lớn hơn giới hạn file tạm có bị HTTP 413 không?

Không nên suy diễn như vậy. `413 Content Too Large` thường liên quan đến **request body từ client** (chẳng hạn `client_max_body_size`), không phải “response upstream vượt `proxy_max_temp_file_size`”. Khi bộ đệm hoặc file tạm không thể nhận thêm dữ liệu, Nginx có thể điều tiết việc đọc upstream, gặp lỗi I/O hoặc chịu hành vi timeout trong các điều kiện cụ thể; kết quả không đơn giản là trả `413` theo ngưỡng response.

## 9. SSE và `proxy_buffering off`

**Server-Sent Events (SSE)** dùng một HTTP response lâu dài, thường có:

```http
Content-Type: text/event-stream
Cache-Control: no-cache
```

Backend gửi dữ liệu theo các dòng định dạng SSE, mỗi event kết thúc bằng một dòng trống:

```text
event: status
data: processing

event: status
data: completed

```

Khác JSON response hoàn chỉnh, **ý nghĩa của SSE phụ thuộc vào việc client nhận event sớm**. Vì thế nếu Nginx đệm quá nhiều, UI có thể trông như bị treo rồi bất ngờ nhận nhiều event cùng lúc.

Một cấu hình Nginx thích hợp cho nhánh SSE:

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:3000/;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_read_timeout 75s;

    # Tránh Nginx tự nén/gom các event nhỏ ở nhánh này.
    gzip off;

    # Nếu backend tuân thủ Accept-Encoding, yêu cầu trả không nén.
    proxy_set_header Accept-Encoding "";

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Trong ví dụ, request `/events/live` được đổi thành `/live` tại backend vì `proxy_pass` có URI `/` ở cuối. Nếu backend vốn nhận đường dẫn `/events/live` thì phải dùng `proxy_pass http://127.0.0.1:3000;` không có phần URI.

`proxy_read_timeout 75s` chủ yếu giới hạn **khoảng chờ giữa các thao tác đọc upstream**, không phải tổng thời lượng kết nối SSE. Đối với stream ít event, backend có thể gửi dòng heartbeat dạng comment (bắt đầu bằng `:`) theo chu kỳ phù hợp để duy trì kết nối, đồng thời tính đến timeout của load balancer/CDN.

**Tắt `gzip` ở location chỉ ngăn cơ chế gzip của Nginx ở nhánh ấy**, không tự buộc các proxy khác hoặc backend ngừng nén. Nếu backend không tuân thủ `Accept-Encoding` hoặc CDN vẫn nén/buffer, cần điều chỉnh từng tầng.

## 10. `X-Accel-Buffering`: backend quyết định theo từng response

Trong nhiều ứng dụng, cùng một `location /api/` có endpoint JSON thông thường và endpoint streaming. Việc tắt buffering cho **toàn bộ `/api/`** có thể không cần thiết.

Nginx cho phép backend gửi response header:

```http
X-Accel-Buffering: no
```

Khi header này được Nginx xử lý, nó có thể **tắt buffering cho response cụ thể đó** mặc dù location đang khai báo `proxy_buffering on;`. Backend cũng có thể gửi:

```http
X-Accel-Buffering: yes
```

để bật lại cơ chế buffering trong tình huống thích hợp.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
}
```

Backend ở endpoint `/api/stream` trả:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
X-Accel-Buffering: no
Cache-Control: no-cache
```

Nginx có thể xử lý request này theo chế độ không buffer, trong khi endpoint `/api/orders` vẫn dùng buffering mặc định.

### Quy tắc quan trọng

- `X-Accel-Buffering` phải xuất hiện trong **response header từ upstream gửi tới Nginx**, không phải request header do trình duyệt tự gắn.
- Gửi `X-Accel-Buffering: no` từ **client đến Nginx** không có nghĩa client được tự quyết định buffering.
- Header này thường được Nginx dùng nội bộ và **không được tự động chuyển nguyên xi tới client**. Vì thế `curl -i` không thấy `X-Accel-Buffering` **không đủ để kết luận backend chưa gửi**.
- Nếu cấu hình có `proxy_ignore_headers X-Accel-Buffering;`, Nginx bỏ qua khả năng điều khiển qua header đó; khi đó cấu hình buffering cục bộ vẫn là lựa chọn cần xem xét.
- Header phải được gửi **trước khi body bắt đầu**, theo quy tắc HTTP. Gửi sau khi response đã flush headers sẽ quá muộn để điều khiển xử lý ban đầu.

### Khi nào muốn dùng `proxy_ignore_headers`?

Nếu policy hạ tầng yêu cầu cố định hành vi buffering và không cho ứng dụng tự thay đổi, có thể khai báo:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
    proxy_ignore_headers X-Accel-Buffering;
}
```

Cách này **không tương đương với việc xóa header khỏi response gửi client**. Nó yêu cầu Nginx không sử dụng `X-Accel-Buffering` từ upstream để thay đổi hành vi xử lý. Nếu muốn cả policy nhất quán lẫn SSE theo thời gian thực, hãy tách route và khai báo `proxy_buffering off` tại location streaming có chủ đích.

## 11. Cấu hình đầy đủ để so sánh hai đường dẫn

Giả định backend HTTP ở `127.0.0.1:3000`. Trong lab, tạo hai URL công khai:

- `/buffered/events` → backend `/events`, dùng `proxy_buffering on`.
- `/stream/events` → backend `/events`, dùng `proxy_buffering off`.

Cả hai cùng gọi **một endpoint backend**, nhờ đó khác biệt nếu xuất hiện có thể được quy cho cách xử lý proxy và những lớp trung gian, không phải vì backend triển khai hai logic khác nhau.

Cấu hình đặt ở ngữ cảnh `http`:

```nginx
upstream demo_backend {
    server 127.0.0.1:3000;
    keepalive 16;
}

log_format stream_diag
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'upstream_accel="$upstream_http_x_accel_buffering"';

server {
    listen 127.0.0.1:8080;
    server_name streaming.example.test;

    access_log /var/log/nginx/stream-access.log stream_diag;
    error_log  /var/log/nginx/stream-error.log warn;

    # Bài kiểm thử: bật buffering.
    location /buffered/ {
        proxy_pass http://demo_backend/;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_buffering on;
        proxy_buffer_size 8k;
        proxy_buffers 8 16k;
        proxy_busy_buffers_size 32k;
        proxy_temp_file_write_size 32k;
        proxy_max_temp_file_size 64m;

        proxy_read_timeout 75s;
    }

    # Bài kiểm thử: tắt buffering, phù hợp SSE.
    location /stream/ {
        proxy_pass http://demo_backend/;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_buffering off;
        proxy_read_timeout 75s;

        gzip off;
        proxy_set_header Accept-Encoding "";
    }
}
```

Đây là **cấu hình minh họa trong lab**, không phải mẫu production hoàn chỉnh. Để chạy được, backend Node ở bước tiếp theo phải có mặt và cổng 8080 trên loopback của host phải còn trống. Nginx worker phải có quyền ghi log/temp theo cấu hình đang sử dụng; nếu thư mục log khác, cần điều chỉnh đường dẫn.

Nếu Nginx nằm trong container riêng, `127.0.0.1:3000` trỏ về **container Nginx**, không trỏ tới backend container khác. Khi dùng Docker Compose, đổi upstream thành **tên service trên cùng network**, ví dụ `server app:3000;` và bảo đảm backend lắng nghe interface phù hợp.

**Lưu ý khi thử riêng hai giá trị:** nếu backend gửi `X-Accel-Buffering`, header này có thể ghi đè lựa chọn on/off ở location. Bài lab Node bên dưới **không gửi header này theo mặc định**, nên so sánh cơ bản vẫn có ý nghĩa.

## 12. Dựng backend SSE nhỏ để quan sát từng chunk

Nếu máy có Node.js, người học có thể tự tạo một backend thử nghiệm. Ví dụ này chỉ phục vụ lab, không sử dụng để cung cấp dữ liệu người dùng ngoài production.

Tạo file `sse-demo.js` trong một thư mục thực hành riêng:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname === "/events") {
    res.statusCode = 200;
    res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
    res.setHeader("Cache-Control", "no-cache, no-transform");

    // Cho phép thử việc upstream chủ động đổi buffering.
    // Chỉ dùng giá trị yes/no rõ ràng trong lab.
    const accel = url.searchParams.get("accel");
    if (accel === "yes" || accel === "no") {
      res.setHeader("X-Accel-Buffering", accel);
    }

    // Gửi response headers sớm.
    res.flushHeaders();
    res.write(": stream started\n\n");

    let count = 0;
    const timer = setInterval(() => {
      count += 1;
      const event = "event: tick\n" +
                    "data: " + count + "\n\n";
      res.write(event);

      if (count === 6) {
        clearInterval(timer);
        res.end("event: done\ndata: complete\n\n");
      }
    }, 1000);

    // Client đóng sớm: dọn timer.
    res.on("close", () => clearInterval(timer));
    return;
  }

  if (url.pathname === "/bulk") {
    const body = Buffer.alloc(2 * 1024 * 1024, 0x41);
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Length": body.length
    });
    res.end(body);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("Not Found\n");
});

server.listen(3000, "127.0.0.1", () => {
  console.log("SSE demo listening on http://127.0.0.1:3000");
});
```

Chạy:

```bash
node sse-demo.js
```

Với endpoint `/events`, backend phát response header ngay và gửi **6 sự kiện cách nhau khoảng một giây**. Vì thời gian không chính xác tuyệt đối theo scheduler, không dùng sáu giây làm kết luận đo hiệu năng chính xác đến mili giây.

Endpoint `/bulk` trả 2 MiB dữ liệu một lần, dùng để quan sát response thường; nó **không phải SSE** và không chứng minh streaming latency.

### Kiểm tra backend trực tiếp

Trước khi thêm Nginx, xác minh endpoint gửi event theo thời gian:

```bash
curl -N -i http://127.0.0.1:3000/events
```

- `-N`/`--no-buffer` yêu cầu `curl` không tự giữ các chunk trong buffer đầu ra của nó.
- `-i` in cả response header.
- Các dòng `event: tick` và `data: ...` sẽ lần lượt xuất hiện trong terminal nếu backend flush như ví dụ.

Nếu backend trực tiếp đã gửi dữ liệu thành một cụm, **chưa nên quy lỗi cho Nginx**. Kiểm tra server đang flush, nén dữ liệu, dùng framework SSE thế nào và client có đang tự buffer không.

## 13. So sánh qua Nginx bằng `curl -N`

Sau khi lưu cấu hình Nginx lab vào đúng vị trí include của môi trường, kiểm tra:

```bash
sudo nginx -t
sudo nginx -T
```

Nếu hợp lệ, reload theo môi trường:

```bash
sudo systemctl reload nginx
```

Hai lệnh sau gọi cùng backend `/events` nhưng đi qua hai location:

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/buffered/events
```

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/events
```

Cần quan sát:

1. Client nhận **response headers** vào lúc nào?
2. Các dòng `event: tick` xuất hiện gần mỗi giây hay có xu hướng dồn thành cụm?
3. Tổng thời gian hoàn tất response là bao nhiêu?
4. Backend đã thực sự gửi event ở nhịp nào?
5. Có CDN, proxy khác, compressor hoặc terminal/filter nào đang buffer nữa không?

**Không kỳ vọng `proxy_buffering on` luôn dồn đủ 6 event rồi trả một lần.** Nginx có thể gửi dữ liệu đang có trong buffer trước khi upstream hoàn tất, tùy điều kiện. Kết quả lab cho thấy **khả năng và xu hướng**, còn kết luận cụ thể cần dựa trên bằng chứng thời điểm chunk xuất hiện.

### In timestamp cho từng dòng trên Bash

Một phép đo đơn giản với `curl -N` và Bash:

```bash
curl -N -sS \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/events |
while IFS= read -r line; do
  printf '%s %s\n' "$(date +%H:%M:%S)" "$line"
done
```

Lệnh in giờ trên máy chạy `curl` trước mỗi dòng nhận được. Nó phù hợp quan sát ở độ phân giải một giây, nhưng **không đo chính xác latency mạng** và không thay thế distributed tracing hoặc client đo timestamp theo từng event.

Đối với PowerShell, cách đọc pipeline, buffering và lệnh thời gian khác; hãy thực hiện phương án tương đương hoặc dùng chương trình client SSE riêng.

### Vì sao `time_starttransfer` chưa đủ?

`curl -w '%{time_starttransfer}'` đo thời điểm nhận byte đầu tiên (thường liên quan response headers). Với SSE, backend có thể gửi headers sớm nhưng event body bị trễ. Vì vậy **TTFB thấp không chứng minh sự kiện đến đúng nhịp**.

Để phân tích SSE, cần nhìn **thời điểm từng event đến client**, không chỉ tổng thời gian response.

## 14. Thử `X-Accel-Buffering` theo từng response

Backend lab hỗ trợ query `accel=yes` hoặc `accel=no` và sẽ trả header `X-Accel-Buffering` từ upstream.

Thử trong nhánh vốn bật buffering:

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  'http://127.0.0.1:8080/buffered/events?accel=no'
```

Nếu Nginx cho phép upstream điều khiển, response này có thể được xử lý theo chế độ **off** bất kể `proxy_buffering on` trong location. Thử ngược ở nhánh `/stream/`:

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  'http://127.0.0.1:8080/stream/events?accel=yes'
```

Nếu upstream header được xử lý, backend có thể **bật** buffering cho response đó dù location khai báo `off`.

Để loại bỏ ảnh hưởng header upstream trong phép thử, có thể thêm vào **cả hai location lab**:

```nginx
proxy_ignore_headers X-Accel-Buffering;
```

Sau đó kiểm tra và reload. Bằng cách đó, trạng thái `on`/`off` trong từng location không bị response header này ghi đè.

**Quan sát gì khi `curl -i` không thấy `X-Accel-Buffering`?** Nginx thường dùng header này nội bộ và không chuyển nó tới client. Vì vậy hãy đọc log biến `$upstream_http_x_accel_buffering` hoặc log của backend để xác nhận backend có gửi. Trong ví dụ log `stream_diag`, trường `upstream_accel` giúp thấy giá trị upstream response header nếu đã được Nginx nhận.

Không nên dùng `add_header X-Accel-Buffering no;` ở **response gửi client** rồi kỳ vọng nó thay cho `proxy_buffering off` của chính Nginx. Directive `add_header` tạo header đi **xuống client**, trong khi `X-Accel-Buffering` được Nginx hiểu ở **response đến từ upstream**.

## 15. So sánh download lớn, client chậm và áp lực tài nguyên

Bài lab SSE tập trung vào **latency từng chunk**. Bài lab download giúp quan sát tác động đến bộ nhớ, file tạm và thời gian backend bị giữ.

Cùng backend `/bulk`:

```bash
curl -sS -o /dev/null \
  -w 'TOTAL=%{time_total}s SIZE=%{size_download} bytes\n' \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/buffered/bulk

curl -sS -o /dev/null \
  -w 'TOTAL=%{time_total}s SIZE=%{size_download} bytes\n' \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/bulk
```

Trong mạng loopback nhanh, hai kết quả có thể gần như giống nhau. Đó không phải bằng chứng hai chế độ buffering vô nghĩa: cần một môi trường có **client chậm hoặc nhiều request đồng thời** mới thấy khác biệt rõ.

Có thể làm client giả lập đọc chậm bằng `curl --limit-rate`:

```bash
curl --limit-rate 64k -o /dev/null \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/buffered/bulk
```

```bash
curl --limit-rate 64k -o /dev/null \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/bulk
```

`--limit-rate 64k` là tùy chọn của **curl ở client**, không phải directive Nginx. Khi client đọc chậm, `on` có thể cho phép Nginx nhận nhiều dữ liệu upstream vào RAM/temp file trước khi client hoàn tất, trong khi `off` dễ đẩy backpressure về backend.

**Không nên stress test có hàng nghìn kết nối đối với hệ thống chung** hoặc ghi file tạm ồ ạt chỉ để chứng minh buffering. Thực hành trong môi trường được cấp phép, có quota phù hợp và quan sát tài nguyên.

### Dấu hiệu tài nguyên cần giám sát

- RAM/RSS của Nginx worker trong thời gian có nhiều response đồng thời.
- Dung lượng và inode của đường `proxy_temp_path`.
- Thời gian response và throughput tại upstream/client.
- Số kết nối đang giữ với backend.
- Thông báo error/warning log liên quan file tạm, bộ đệm, kết nối bị đóng, timeout hoặc disk.
- Nếu dùng container: dung lượng writable layer, volume và giới hạn memory/cgroup.

Một thông báo như `an upstream response is buffered to a temporary file` cho thấy Nginx đang dùng file tạm cho response trong tình huống thực tế. Đây không nhất thiết là lỗi nghiêm trọng, nhưng có thể là tín hiệu cần xem lại buffer sizing, client speed hoặc chiến lược phục vụ file lớn.

## 16. Caching, rate limiting và timeout không đồng nghĩa buffering

### `proxy_cache` không phải `proxy_buffering`

| Cơ chế | Mục tiêu chính | Có thay thế cho `proxy_buffering` không? |
| --- | --- | --- |
| `proxy_buffering` | Điều tiết việc nhận response từ upstream và chuyển đến client trong **một request** | Không |
| `proxy_cache` | Lưu response phù hợp để **các request sau** có thể dùng lại | Không |
| `proxy_temp_path` | File tạm trong xử lý proxy response | Không phải thư mục cache chính sách |
| `proxy_cache_path` | Cấu trúc lưu response cache trên đĩa, metadata RAM | Không chỉ là buffer tạm |

Một response có thể vừa được xem xét caching vừa chịu các cơ chế đệm/lưu trữ khác của Nginx. Đừng suy luận rằng `proxy_buffering off` sẽ vô hiệu hóa mọi ghi disk của `proxy_cache` hoặc các directive lưu file khác.

**Không cache nhầm SSE hoặc dữ liệu người dùng.** Với `text/event-stream`, ứng dụng thường gửi `Cache-Control: no-cache, no-transform`; hạ tầng cần kiểm tra policy cache thực tế. Với API có Authorization/cookie, phải thiết kế cache key, bypass và tính riêng tư cẩn thận.

### `proxy_limit_rate` khác `limit_rate`

- `proxy_limit_rate` giới hạn **tốc độ Nginx đọc dữ liệu từ upstream**, và cơ chế giới hạn này gắn với việc bật response buffering.
- `limit_rate` giới hạn tốc độ **Nginx gửi response tới client** theo request; đó là chặng khác.

Ví dụ:

```nginx
location /download/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_buffering on;
    proxy_limit_rate 1m;  # Tốc độ đọc upstream.
    limit_rate 512k;      # Tốc độ gửi tới client.
}
```

Hai con số có thể cùng dùng ký hiệu `m`, `k` nhưng là **byte mỗi giây** cho hai hướng khác nhau. Không dùng `proxy_limit_rate` để kết luận sẽ điều khiển được rate như mong muốn khi `proxy_buffering off`.

### Timeout và SSE heartbeat

```nginx
proxy_read_timeout 75s;
send_timeout 30s;
```

- `proxy_read_timeout` là khoảng chờ giữa các thao tác đọc từ upstream, không phải trần thời lượng toàn response.
- `send_timeout` liên quan khoảng chờ giữa các thao tác gửi response tới client, không phải tổng thời gian tải.
- Đối với stream dài, những timeout này cần được xem cùng heartbeat SSE, idle timeout của proxy/CDN, client disconnect và chính sách giữ kết nối.

Chỉ tăng timeout không giải quyết dữ liệu bị dồn thành cụm do buffering; ngược lại, tắt buffering không sửa được backend ngừng gửi event quá lâu.

## 17. WebSocket, gRPC và HTTP version: tránh áp dụng sai directive

### WebSocket truyền thống

WebSocket kiểu HTTP/1.1 sử dụng `Upgrade` và `Connection` để chuyển kết nối thành một đường tunnel sau response `101 Switching Protocols`. Cấu hình điển hình:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Ở đây vấn đề chính là **proxy WebSocket và tunnel**, không chỉ lựa chọn `proxy_buffering off`. Sau khi upgrade, đường truyền có cơ chế xử lý riêng; không nên coi nó như một SSE response thông thường rồi áp mẫu tắt buffering mà bỏ các header bắt tay.

### gRPC và HTTP/2

gRPC thông thường dùng HTTP/2; Nginx hỗ trợ thông qua `grpc_pass` và các directive thuộc `ngx_http_grpc_module`:

```nginx
location /acme.EchoService/ {
    grpc_pass grpc://127.0.0.1:50051;
    grpc_read_timeout 1h;
}
```

`proxy_buffering` thuộc **HTTP proxy module** dùng với `proxy_pass`, không phải công tắc chung cho mọi loại upstream. Khi xử lý gRPC, phải đọc directive buffering/timeout của **gRPC module** và yêu cầu HTTP/2 của ứng dụng, không mong `proxy_buffering off` tự thay đổi cách `grpc_pass` hoạt động.

### HTTP/2 phía client không xóa buffering ở chặng upstream

Một browser có thể dùng HTTP/2 hoặc HTTP/3 đến Nginx trong khi Nginx dùng HTTP/1.1 tới backend qua `proxy_pass`. Nginx vẫn có thể buffer response trên chặng proxy. Multiplexing của HTTP/2 phía client không đảm bảo SSE event xuất hiện tức thì nếu backend, Nginx hoặc proxy khác vẫn giữ dữ liệu.

## 18. Chẩn đoán: chọn đúng nguồn gây trễ

Khi nhận phản ánh “backend đã gửi nhưng frontend lâu mới thấy”, hãy kiểm tra theo thứ tự:

1. **Backend có flush không?** Thử gọi backend trực tiếp trong lab với `curl -N`; ghi timestamp trước/sau mỗi `write`.
2. **Nginx có đi qua đúng location không?** Kiểm tra `server_name`, `location`, `proxy_pass` và đường rewrite.
3. **Nginx đang bật/tắt buffering thực tế?** Xem cấu hình ở các cấp `http`, `server`, `location`, cùng header `X-Accel-Buffering` của upstream và `proxy_ignore_headers`.
4. **Có compression không?** Xem `Content-Encoding`, `gzip` của Nginx, backend và CDN.
5. **Có lớp trung gian nào khác?** Gọi trực tiếp Nginx để so sánh với đi qua LB/CDN.
6. **Client có tự buffer không?** Thử `curl -N` hoặc SSE client chuẩn; một số middleware/framework vẫn giữ body.
7. **Có lỗi mạng hoặc timeout?** Đọc error log, số socket còn hoạt động, idle timeout và dấu hiệu disconnect.
8. **Có bottleneck RAM/disk không?** Kiểm tra temp file, disk space, memory pressure và lưu lượng đồng thời.

### Bảng lỗi và phản ứng phù hợp

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/giải pháp |
| --- | --- | --- |
| SSE đến một lúc rồi dồn nhiều event | Nginx buffering, backend/compression/CDN buffering | `curl -N` trực tiếp backend/Nginx; xem `proxy_buffering` và `X-Accel-Buffering` |
| Đã đặt `proxy_buffering off` nhưng vẫn thấy độ trễ | Backend chưa flush, gzip, CDN, client buffer | Thử từng chặng, kiểm tra thời điểm event |
| Bật `on` nhưng client nhận event ngay | Nginx có thể gửi buffer trước khi đầy; response nhỏ, client nhanh | Không coi đây là lỗi; đo hành vi thực theo workload |
| Bật `off` nhưng RAM vẫn dùng | Vẫn có `proxy_buffer_size` và bộ đệm hệ thống | Không kỳ vọng buffering = 0 byte |
| Nginx báo temporary file | Body không vừa buffer, client chậm hoặc response lớn | Kiểm tra buffer sizing, temp directory, disk, response |
| Đã đặt `proxy_max_temp_file_size 0` mà response vẫn được buffer | Chỉ tắt spool-to-temp theo phạm vi directive, không tắt RAM buffering | Cần `proxy_buffering off` nếu mục tiêu là streaming |
| Nhánh `/api/` có lúc streaming, có lúc đệm | Backend thay đổi `X-Accel-Buffering` theo endpoint | Log `$upstream_http_x_accel_buffering`, policy của app |
| `proxy_read_timeout` xảy ra giữa stream | Khoảng thời gian upstream không gửi dữ liệu quá dài | Heartbeat/ping, điều chỉnh timeout phù hợp |
| Backend connection bị giữ lâu khi client tải chậm | `proxy_buffering off` đẩy backpressure | Cân nhắc `on` cho download và tài nguyên temp |
| Upload bị giữ trước khi backend nhận | Nhầm với `proxy_request_buffering` | Kiểm tra request buffering, HTTP version và body transfer |
| API trả `502` hoặc `504` | Upstream lỗi/giao thức sai/timeout; không nhất thiết do buffering | `error_log`, backend log, kết nối và timeout |
| Bộ đệm quá lớn trong giờ cao điểm | `proxy_buffers` quá lớn so với concurrency, nhiều client chậm | Đo memory, active requests, temp I/O; giảm sizing khi thích hợp |

### Log gợi ý

Có thể dùng format:

```nginx
log_format response_trace
    '$remote_addr "$request" '
    'status=$status bytes=$body_bytes_sent '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'upstream=$upstream_addr '
    'accel="$upstream_http_x_accel_buffering"';
```

Log sẽ giúp thấy upstream endpoint và tổng thời gian, nhưng **một dòng access log sau khi request kết thúc không cho biết timestamp từng chunk SSE**. Để đo độ trễ theo event, phải có logging/tracing ở backend và client, hoặc quan sát luồng ở các chặng.

## 19. Bài tập tình huống

**Bài 1 — API JSON.** Một API trả JSON 20 KiB, client thường nhận nhanh và không cần từng chunk. Nên bắt đầu với `proxy_buffering on` hay `off`?

*Gợi ý:* `on` thường hợp lý; đừng tắt trên toàn server nếu không có yêu cầu streaming cụ thể.

**Bài 2 — SSE từng giây.** Backend gửi `text/event-stream` mỗi giây nhưng browser chỉ thấy một cụm sau vài giây. Cần kiểm tra tối thiểu ba điểm nào?

*Gợi ý:* Backend thực sự flush, `proxy_buffering`/`X-Accel-Buffering`, gzip/CDN/client buffering; thử `curl -N` tại các chặng.

**Bài 3 — Phân biệt request và response.** Một endpoint upload cần chuyển body lớn tới backend ngay, nhưng response là JSON hoàn chỉnh. `proxy_buffering off` có xử lý trực tiếp yêu cầu streaming upload không?

*Gợi ý:* Không; cần xem `proxy_request_buffering` cho hướng client → upstream, còn `proxy_buffering` điều khiển response.

**Bài 4 — Buffer và file tạm.** `proxy_buffers 8 16k` tạo nhóm buffer tổng bao nhiêu KiB? `proxy_max_temp_file_size 0` có tắt buffer RAM không?

*Gợi ý:* 128 KiB cho nhóm `proxy_buffers`; `0` ở temp file chỉ tắt việc lưu response vào file tạm theo phạm vi directive, không tắt memory buffering.

**Bài 5 — Upstream quyết định.** Location đặt `proxy_buffering on`, nhưng backend trả `X-Accel-Buffering: no`. Hành vi nào có thể xảy ra?

*Gợi ý:* Nginx có thể tắt buffering cho response đó nếu không có `proxy_ignore_headers X-Accel-Buffering;`.

**Bài 6 — Header từ client.** Client gửi request header `X-Accel-Buffering: no`. Có thể dùng cách này để buộc Nginx tắt buffering bất kỳ endpoint không?

*Gợi ý:* Không. Nginx xử lý chỉ thị liên quan buffering ở **response header từ upstream**, không coi request header đó là quyền điều khiển.

**Bài 7 — Client chậm.** Khi dùng `proxy_buffering off` với download file lớn, thời gian giữ kết nối upstream có thể thay đổi thế nào?

*Gợi ý:* Upstream có thể bị giữ lâu hơn do Nginx không đọc trước nhiều dữ liệu; backpressure từ client có thể truyền ngược đến backend.

**Bài 8 — Ngộ nhận TTFB.** `curl` báo TTFB 30 ms cho SSE nhưng event đầu xuất hiện sau 2 giây. Có chắc Nginx stream tốt không?

*Gợi ý:* Không. TTFB có thể phản ánh response headers; phải đo thời điểm **event body** xuất hiện.

**Bài 9 — Cache.** `proxy_buffering off` có đồng nghĩa response không thể được lưu bởi bất kỳ cơ chế cache/file nào không?

*Gợi ý:* Không. Cần xem `proxy_cache` và các cơ chế lưu trữ khác; không suy rộng response buffering thành toàn bộ disk/caching behavior.

**Bài 10 — WebSocket.** Một nhóm tắt `proxy_buffering` nhưng WebSocket handshake vẫn thất bại. Còn thiếu thành phần nào?

*Gợi ý:* Thường cần `proxy_http_version 1.1`, `Upgrade`, `Connection` và backend hỗ trợ `101 Switching Protocols`; phải xem đây là tunnel, không chỉ SSE buffering.

**Bài 11 — Giao thức.** `proxy_buffering off` có cấu hình streaming cho `grpc_pass` không?

*Gợi ý:* Đây là directive của HTTP proxy module; cần xem gRPC module và những directive phù hợp cho gRPC, không áp dụng máy móc.

**Bài 12 — Tài nguyên.** Nginx thường xuyên ghi temporary file khi client tải chậm. Có phải cứ chuyển toàn bộ site sang `off` là tối ưu?

*Gợi ý:* Chưa chắc. `off` có thể tăng thời gian upstream connection bị giữ, gây áp lực backend; nên phân nhóm route, đo tài nguyên và điều chỉnh buffer/temp theo workload.

## 20. Checklist triển khai

Trước khi chốt cấu hình ở môi trường thực tế, đối chiếu:

- [ ] Xác định endpoint nào cần **nhận từng event ngay** (SSE, chunked streaming) và endpoint nào chỉ cần response hoàn chỉnh.
- [ ] Đặt `proxy_buffering` trong đúng `location`; tránh tắt toàn `http` theo thói quen.
- [ ] Kiểm tra `proxy_pass`, dấu `/` và URI backend nhận để chắc request vào đúng endpoint.
- [ ] Xác định backend có gửi `X-Accel-Buffering` hay không; chọn cho phép hoặc bỏ qua header có chủ đích.
- [ ] Thử `curl -N` trực tiếp backend và qua Nginx, rồi qua LB/CDN nếu có.
- [ ] Đảm bảo backend **flush event**, không chỉ tạo dữ liệu trong memory buffer của framework.
- [ ] Kiểm tra `gzip`, `Content-Encoding`, cache và các lớp proxy trung gian.
- [ ] Xem `proxy_read_timeout`, `send_timeout` và SSE heartbeat theo thời gian nhàn rỗi thực.
- [ ] Với `on`, xem RAM, `proxy_buffer_size`, `proxy_buffers`, `proxy_temp_path`, dung lượng/temp I/O.
- [ ] Với `off`, xem số kết nối upstream lâu, backend resource usage và hành vi client chậm.
- [ ] Không nhầm với `proxy_request_buffering` hoặc các module dành cho gRPC/WebSocket.
- [ ] Đo ở **thời điểm từng chunk đến client**, không chỉ nhìn status HTTP 200 hoặc TTFB.

## 21. Kết luận

`proxy_buffering` là một lựa chọn về **nhịp đọc response từ upstream và nhịp gửi dữ liệu cho client**, chứ không phải nút bật/tắt streaming trên mọi lớp.

- **`on`:** Nginx có thể đọc upstream sớm, dùng RAM và nếu cần file tạm để điều tiết client chậm. Phù hợp phần lớn JSON/HTML và nhiều tình huống download, với chi phí tài nguyên và khả năng làm chậm hiển thị từng chunk nhỏ.
- **`off`:** Nginx chuyển dữ liệu gần nhịp nhận từ upstream hơn, thường hợp lý cho SSE và HTTP streaming cần latency thấp, nhưng client chậm có thể gây backpressure đến upstream.
- **`X-Accel-Buffering`:** backend có thể chọn hành vi cho từng response, trừ khi policy Nginx bỏ qua header đó.
- **Request buffering, caching, compression, TLS, HTTP/2, WebSocket, gRPC và timeout** là những cơ chế riêng. Muốn kết quả tốt phải xem toàn bộ đường đi của dữ liệu.

Với hệ thống Nginx làm reverse proxy thực tế, cách tiếp cận hiệu quả là **giữ buffering mặc định ở những route bình thường, tắt có chọn lọc cho streaming**, rồi kiểm thử bằng backend thật, client đọc theo luồng và số liệu vận hành trước khi quyết định quy mô áp dụng.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering).
- [NGINX — ngx_http_proxy_module: proxy_buffer_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffer_size).
- [NGINX — ngx_http_proxy_module: proxy_buffers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers).
- [NGINX — ngx_http_proxy_module: proxy_max_temp_file_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size).
- [NGINX — ngx_http_proxy_module: proxy_ignore_headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_headers).
- [NGINX — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering).
- [NGINX — ngx_http_proxy_module: proxy_limit_rate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_limit_rate).
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html).
- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html).
