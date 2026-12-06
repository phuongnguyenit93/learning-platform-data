# Cấu hình proxy_buffer_size, proxy_buffers và proxy_busy_buffers_size

## 1. Mục tiêu và bối cảnh

Trong chương **Truyền dữ liệu** của module **NETWORK_PROXY_NGINX**, Nginx có thể đóng vai trò reverse proxy đứng giữa client và một ứng dụng HTTP:

```text
Backend HTTP -- response --> Nginx -- response --> Client
                  nhanh?              nhận chậm?
```

Backend có thể trả dữ liệu nhanh nhưng client lại có kết nối chậm. Nginx dùng **response buffering** để đọc dữ liệu từ upstream vào bộ đệm rồi chuyển xuống client theo tốc độ thích hợp. Điều này có thể giúp giảm thời gian backend phải chờ client, đổi lại là bộ nhớ và đôi khi I/O file tạm tại Nginx.

Ba chỉ thị trọng tâm của bài là:

- **`proxy_buffer_size`**: kích thước bộ đệm dùng để đọc phần đầu response từ upstream, thường chứa status và HTTP response headers.
- **`proxy_buffers`**: số lượng và kích thước bộ đệm đọc response từ upstream.
- **`proxy_busy_buffers_size`**: giới hạn phần dung lượng buffer đang bận gửi response tới client khi Nginx vẫn đọc dữ liệu từ upstream.

Các chỉ thị này thuộc **`ngx_http_proxy_module`**, liên quan trực tiếp đến `proxy_pass`. Chúng **không** phải giới hạn kích thước response, không phải tốc độ gửi dữ liệu và không đồng nghĩa với `proxy_cache`. Các module FastCGI, uWSGI, SCGI hoặc gRPC có bộ chỉ thị đệm riêng.

Sau bài học, người học có thể:

1. Giải thích chính xác vai trò và quan hệ giữa ba chỉ thị.
2. Tính được ngân sách bộ đệm theo cấu hình và nhận biết giới hạn của phép ước lượng.
3. Chọn cấu hình hợp lệ, phát hiện lỗi với `nginx -t`.
4. Kiểm thử response header lớn, body lớn và dữ liệu streaming bằng `curl`.
5. Đọc log, phân biệt buffering response với file tạm, caching và buffering request.
6. Điều chỉnh cho từng `location` thay vì tăng bộ nhớ trên toàn hệ thống theo cảm tính.

Bài này tạo nền tảng để vận hành Nginx làm web server và reverse proxy với virtual host, `location`, upstream/cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging.

## 2. Nginx đệm response hoạt động như thế nào?

Response HTTP gồm status, header và phần body:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 17

{"status":"okay"}
```

Nginx cần đọc phần đầu response từ backend để biết status và headers, sau đó tiếp tục đọc body. Khi **`proxy_buffering on`**, nó có thể đọc từ backend nhanh hơn tốc độ client đang nhận, lưu dữ liệu vào RAM và trong một số trường hợp ghi tiếp vào file tạm.

```text
             Backend HTTP
                  |
          proxy_buffer_size
          +---------------+
          | Header / data | 16 KiB
          +---------------+
                  |
          proxy_buffers: 8 x 16 KiB
          +------+------+------+------+
          | 16k  | 16k  | 16k  | ...  |
          +------+------+------+------+
                  |
             Nginx output
                  |
        "busy" <= 32 KiB (ví dụ)
                  |
               Client

       Nếu cần: file tạm trên đĩa
```

Sơ đồ mang tính khái niệm: Nginx quản lý nhiều buffer, một phần đang bận gửi xuống client trong khi phần khác tiếp tục nhận dữ liệu từ backend. File tạm chỉ xuất hiện khi điều kiện thực tế cần và cho phép, không phải mọi response đều tạo file.

**Khi `proxy_buffering off`**, Nginx chuyển dữ liệu tương đối đồng bộ khi nhận được thay vì cố đọc trước toàn bộ response. `proxy_buffer_size` vẫn quy định lượng dữ liệu tối đa có thể nhận từ upstream trong một lần đọc, nhưng hai chỉ thị `proxy_buffers` và `proxy_busy_buffers_size` không còn được dùng để điều phối đường đệm response theo cách buffering bật.

| Tình huống | Hướng xử lý thường phù hợp |
| --- | --- |
| API JSON, HTML, file thông thường | Giữ response buffering bật nếu không có yêu cầu đặc biệt |
| Client tải chậm, backend phản hồi nhanh | Buffering có thể giảm thời gian giữ kết nối backend; phải theo dõi RAM/đĩa |
| SSE cần sự kiện đến ngay | Thường tắt buffering trên endpoint streaming |
| WebSocket | Cần cấu hình Upgrade/tunnel riêng; không chỉ thay ba buffer |
| Cache tái sử dụng giữa request | Dùng chính sách cache riêng như `proxy_cache` |

## 3. proxy_buffer_size: kích thước buffer đầu tiên

Cú pháp:

```nginx
proxy_buffer_size 16k;
```

Nó thiết lập dung lượng bộ đệm đọc **phần đầu response** từ upstream. Phần đầu thường chứa status line và các header, nhưng buffer còn có thể chứa byte body nếu còn chỗ.

Giá trị mặc định được tài liệu Nginx mô tả là **`4k` hoặc `8k`**, phụ thuộc kích thước trang bộ nhớ nền tảng.

### 3.1. Vì sao header backend lớn có thể gây 502?

Giả sử backend gửi:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Lab-Large: [12 KiB ký tự giả]

ok
```

Nếu Nginx chỉ có `proxy_buffer_size 4k;`, phần header không vừa buffer ban đầu. Error log có thể xuất hiện:

```text
upstream sent too big header while reading response header from upstream
```

Client thường nhận **502 Bad Gateway**, dù body thực tế chỉ rất nhỏ.

Khi đó:

- Kiểm tra backend có gửi nhiều `Set-Cookie` hoặc header chứa dữ liệu quá lớn không.
- Nếu header lớn có lý do hợp lệ, cân nhắc tăng `proxy_buffer_size` riêng cho location.
- **Không chỉ tăng `proxy_buffers`** rồi giả định lỗi header đã được chữa.
- Không in token, cookie hoặc header có bí mật vào log công khai.

**Phân biệt:** `large_client_header_buffers` điều chỉnh **request header từ client đến Nginx**, không giải quyết trực tiếp lỗi header **response từ backend**.

## 4. proxy_buffers: số lượng và kích thước bộ đệm

Cú pháp:

```nginx
proxy_buffers 8 16k;
```

Có nghĩa Nginx có thể dùng **8 buffer, mỗi buffer 16 KiB**, trong việc đọc response của một request proxied:

```text
8 x 16 KiB = 128 KiB
```

Giá trị mặc định là **`8 4k` hoặc `8 8k`** tùy nền tảng. Số lượng và kích thước này là ngân sách cấu hình, không có nghĩa tất cả các buffer được cấp phát đầy đủ cho mọi request dù response chỉ có vài byte.

Ví dụ đồng thời khai báo:

```nginx
proxy_buffer_size 16k;
proxy_buffers 8 16k;
```

Có thể dùng phép tính khái niệm:

```text
Buffer đầu tiên:     16 KiB
8 buffer bổ sung:   128 KiB
---------------------------
Tổng mô hình:       144 KiB / response
```

Đây **không** phải lượng RSS chính xác và **không** phải giới hạn tổng RAM Nginx: còn overhead của connection, TLS, socket, module, cấu trúc dữ liệu và các buffer khác. Ngược lại, request nhỏ có thể không dùng hết 144 KiB.

Lưu ý: `k` trong `16k` biểu diễn dung lượng theo đơn vị KiB (1024 byte), **không phải KiB/s**.

## 5. proxy_busy_buffers_size: giới hạn phần buffer đang gửi client

Cú pháp:

```nginx
proxy_busy_buffers_size 32k;
```

Khi buffering bật và Nginx vẫn đang đọc upstream, chỉ thị này giới hạn **tổng dung lượng các buffer đang bận gửi xuống client**. Các buffer khác còn dùng để đọc response hoặc lưu dữ liệu chờ gửi.

Giá trị mặc định thường tương ứng khoảng dung lượng **hai buffer** dựa trên `proxy_buffer_size` và `proxy_buffers` (thông thường 8k hoặc 16k tùy nền tảng). Cần kiểm tra phiên bản/cấu hình thực tế.

Điều quan trọng:

- `proxy_busy_buffers_size 32k` **không cấp phát thêm 32 KiB** ngoài các buffer đã nói.
- Không giới hạn tổng body HTTP ở 32 KiB.
- Không phải tốc độ truyền 32 KiB/giây.
- Không quyết định số lượng client mà Nginx được phép xử lý.

### 5.1. Các ràng buộc cấu hình

Đặt:

```text
H = proxy_buffer_size
N = số buffer trong proxy_buffers
B = kích thước mỗi proxy_buffers
U = proxy_busy_buffers_size
```

Các kiểm tra cấu hình phổ biến của Nginx có thể tóm tắt:

```text
U >= max(H, B)
U <= (N - 1) * B
```

Với:

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 32k;
```

Ta có `32 >= 16` và `32 <= 7 x 16 = 112`, nên thỏa điều kiện.

**Ví dụ sai vì busy quá nhỏ:**

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 8k;
```

`8k` nhỏ hơn kích thước buffer lớn nhất (16k).

**Ví dụ sai vì busy quá lớn:**

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 128k;
```

`128k` lớn hơn `(8 - 1) x 16k = 112k`.

Không áp dụng đồng thời hai nhóm cấu hình sai. Mỗi lần thử, chạy:

```bash
sudo nginx -t
```

Nginx sẽ báo lý do cấu hình không hợp lệ. Sau khi sửa, chỉ reload khi `nginx -t` thành công. Kiểm tra thực tế trên phiên bản Nginx đang dùng luôn là căn cứ cuối cùng.

## 6. Dựng HTTP backend để kiểm thử

Để phân biệt buffer header, body và streaming, dùng một backend HTTP mẫu bằng Node.js trong máy lab. Ứng dụng có bốn endpoint:

| Endpoint | Tính chất | Mục tiêu |
| --- | --- | --- |
| `/health` | 200, body ngắn | Xác minh kết nối |
| `/header` | Một header giả dài khoảng 12 KiB | Thử `proxy_buffer_size` |
| `/bulk` | Body 256 KiB | Thử buffering khi body lớn |
| `/stream` | Năm sự kiện SSE, cách nhau 1 giây | So sánh buffering bật/tắt |

Tạo file `app.js` **trong thư mục lab riêng**:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const path = new URL(req.url, "http://localhost").pathname;

  if (path === "/header") {
    res.writeHead(200, {
      "Content-Type": "text/plain",
      "X-Lab-Large": "x".repeat(12 * 1024)
    });
    res.end("large header from backend\n");
    return;
  }

  if (path === "/bulk") {
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "X-Lab-Route": "bulk"
    });
    for (let i = 0; i < 16; i++) {
      res.write(Buffer.alloc(16 * 1024, 0x41));
    }
    res.end();
    return;
  }

  if (path === "/stream") {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache"
    });

    let i = 0;
    const timer = setInterval(() => {
      res.write("data: event-" + i + "\n\n");
      i++;
      if (i === 5) {
        clearInterval(timer);
        res.end();
      }
    }, 1000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend alive\n");
});

server.listen(3000, "127.0.0.1", () => {
  console.log("HTTP backend on 127.0.0.1:3000");
});
```

Backend này chỉ dùng để học: nó cố ý tạo header dài, không có xác thực và không nên công khai. Header `X-Lab-Large` chỉ chứa chữ `x`, không phải bí mật thật.

Chạy:

```bash
node app.js
```

Từ terminal khác, thử backend trực tiếp trước:

```bash
curl --noproxy '*' -i http://127.0.0.1:3000/health

curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} header_bytes=%{size_header}\n' \
  http://127.0.0.1:3000/header
```

Kết quả thứ hai cho biết header lớn mà client nhận. Với Node.js phiên bản hỗ trợ chuẩn HTTP như ví dụ, tổng header lớn hơn 12 KiB một ít do còn status và các header khác.

## 7. Cấu hình ba location Nginx có thể so sánh

Giả sử Nginx include file `/etc/nginx/conf.d/buffering-lab.conf` bên trong ngữ cảnh `http`. Xác nhận bằng `sudo nginx -T` trước khi đặt cấu hình; cách include có thể khác giữa các bản phân phối. Không đặt thêm khối `http { ... }` vào một file đã được include bên trong `http`.

Sử dụng cổng loopback `18086` để không ảnh hưởng dịch vụ 80/443.

```nginx
server {
    listen 127.0.0.1:18086 default_server;
    server_name buffer.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ready\n";
    }

    # A: Buffer header nhỏ.
    location /tiny/ {
        proxy_pass http://127.0.0.1:3000/;
        proxy_set_header Host $host;

        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
        proxy_busy_buffers_size 8k;
    }

    # B: Buffer header và body lớn hơn.
    location /buffered/ {
        proxy_pass http://127.0.0.1:3000/;
        proxy_set_header Host $host;

        proxy_buffering on;
        proxy_buffer_size 16k;
        proxy_buffers 8 16k;
        proxy_busy_buffers_size 32k;
        proxy_read_timeout 30s;
    }

    # C: Ưu tiên truyền sự kiện sớm cho client.
    location /streaming/ {
        proxy_pass http://127.0.0.1:3000/;
        proxy_set_header Host $host;
        proxy_http_version 1.1;

        proxy_buffering off;
        proxy_buffer_size 16k;
        proxy_read_timeout 30s;
    }
}
```

**Ý nghĩa của dấu `/` trong `proxy_pass`:** trong prefix location, đường dẫn `/tiny/header` trở thành `/header` khi gửi backend; `/buffered/bulk` trở thành `/bulk`; `/streaming/stream` trở thành `/stream`. Nếu bỏ dấu `/` sau `:3000`, backend có thể nhận nguyên prefix và trả kết quả khác. Lỗi sai URI không phải lỗi buffer.

Kiểm tra rồi reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -lntp
```

Nếu hệ không dùng systemd, dùng công cụ quản lý dịch vụ thích hợp. Nếu cổng 18086 bị chiếm, chọn cổng lab khác và chỉnh đồng bộ cấu hình cùng các lệnh curl. Ví dụ chỉ lắng nghe `127.0.0.1`, vì vậy curl chạy trên cùng máy.

## 8. Thực nghiệm A: header từ backend quá lớn

### 8.1. Location có buffer 4k

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} header_bytes=%{size_header}\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/tiny/header
```

Response header backend có khoảng 12 KiB ký tự `x`, không vừa `proxy_buffer_size 4k`. Dự kiến nhận **502 Bad Gateway** trong lab.

Xem error log:

```bash
sudo tail -n 100 /var/log/nginx/error.log
```

Có thể thấy:

```text
upstream sent too big header while reading response header from upstream
```

Điều này **không** có nghĩa backend gửi body quá lớn. Nội dung body chỉ là một dòng ngắn; lỗi xảy ra ở phần đầu response.

### 8.2. Location có buffer 16k

Giữ nguyên backend và gọi:

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} header_bytes=%{size_header}\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/header
```

Dự kiến HTTP **200**, vì header khoảng 12 KiB vừa với buffer đầu tiên 16 KiB, bao gồm các header phụ nhỏ.

Nếu upstream thực tế gửi thêm nhiều header và tổng vẫn vượt 16 KiB, Nginx có thể tiếp tục gặp lỗi. Tăng buffer dựa trên kích thước đo được và loại bỏ header bất thường; không tăng vô hạn để che lỗi ứng dụng.

**Bài học:** thay `proxy_buffer_size` giải quyết đúng đối tượng. Tăng `proxy_buffers` lên 100 buffer không làm phần đọc header ban đầu 4k tự lớn hơn.

## 9. Thực nghiệm B: body 256 KiB và client chậm

Backend trả 16 khối × 16 KiB = **262.144 byte**. Gọi thông thường:

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} downloaded=%{size_download} bytes\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/bulk
```

Dự kiến status 200 và số byte tải xuống là `262144`.

Giới hạn tốc độ nhận tại curl để mô phỏng client chậm:

```bash
curl --noproxy '*' --limit-rate 64k \
  -sS -o /dev/null \
  -w 'status=%{http_code} bytes=%{size_download} total=%{time_total}s\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/bulk
```

`--limit-rate` tác động tại client curl, **không** thay tốc độ của Nginx hoặc giới hạn số byte trong buffer. Với `proxy_buffering on`, Nginx có thể tiếp tục nhận dữ liệu từ backend trước khi curl tải xong. Nếu dữ liệu đệm vượt các buffer hiện có và cấu hình cho phép, Nginx có thể ghi một phần response vào file tạm.

**Không suy ra chắc chắn file tạm đã được ghi** chỉ từ status 200 hoặc thời gian curl. Cần đối chiếu hoạt động I/O, log và đường dẫn file tạm trong Nginx.

### 9.1. Ước lượng tác động khi có nhiều request

Với cấu hình:

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 32k;
```

Tổng ngân sách buffer mô hình là **16 + 8 × 16 = 144 KiB/response**. Nếu 1.000 response đồng thời đều sử dụng gần hết mức đó, riêng con số mô hình là:

```text
144 KiB x 1000 = 144000 KiB ≈ 140,6 MiB
```

Đây **không phải RSS đo được**, vì còn các cấu trúc cấp phát khác, socket, TLS, cache, temp file và phần lớn request có thể không dùng hết buffer. `proxy_busy_buffers_size` là giới hạn một **phần buffer hiện hữu**, không được cộng thêm 32 KiB vào phép tính.

Từ đây rút ra quy tắc vận hành: đừng tăng quá lớn trên toàn bộ `http` khi chỉ một endpoint có header bất thường. Cần xem concurrency, kích thước response, RAM worker, tốc độ client và I/O thực trước khi tuning.

## 10. Thực nghiệm C: Server-Sent Events và buffering

Endpoint `/stream` gửi năm sự kiện, cách nhau một giây. Thử ở location đã **tắt** buffering:

```bash
curl --noproxy '*' -N \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/streaming/stream
```

Các dòng `data: event-0`, `data: event-1`,... thường xuất hiện cách nhau gần một giây.

Trong lệnh này:

- `proxy_buffering off` điều chỉnh Nginx.
- `curl -N` / `--no-buffer` tắt buffer output của chính curl.

Hai cơ chế khác nhau. Nếu chỉ tắt buffer của curl nhưng Nginx còn tích lũy dữ liệu, client vẫn có thể nhận sự kiện trễ.

Thử cùng backend qua location bật buffering:

```bash
curl --noproxy '*' -N \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/stream
```

Các event nhỏ **có thể** đến trễ hoặc theo nhóm, do Nginx được phép đệm response. Không khẳng định Nginx luôn dồn đủ năm event: việc flush của backend, TCP, ngưỡng buffer và các proxy khác đều ảnh hưởng.

### 10.1. Backend yêu cầu điều chỉnh cho từng response

Nginx hỗ trợ header điều khiển nội bộ như:

```http
X-Accel-Buffering: no
```

Backend có thể gửi header này để yêu cầu tắt buffering cho response cụ thể, trừ khi cấu hình Nginx được thiết lập để bỏ qua nó bằng `proxy_ignore_headers`. Đây là lựa chọn khi cùng một location có cả response streaming và response thông thường.

Header điều khiển này không nhất thiết được gửi tiếp về client; để biết nó có tác dụng, kiểm tra cấu hình và **thời điểm sự kiện thực tế**.

### 10.2. Tại sao không tắt buffering toàn bộ?

Khi buffering tắt, backend có thể phải giữ kết nối lâu hơn theo tốc độ nhận của client. Đối với nhiều client chậm, điều đó có thể chiếm tài nguyên backend. Ngược lại, với SSE, độ trễ của từng event là yêu cầu chức năng. Chọn cấu hình theo **loại endpoint**, ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
}

location /events/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

Các endpoint phải thật sự tồn tại ở backend. Backend SSE cần phát heartbeat đủ đều để không vượt `proxy_read_timeout`. Timeout này là khoảng chờ **giữa các lần đọc dữ liệu upstream**, không phải tổng thời gian sống của stream.

## 11. Bộ đệm RAM, file tạm và cache là ba điều khác nhau

Các chỉ thị gần chủ đề:

| Chỉ thị | Chức năng |
| --- | --- |
| `proxy_buffering` | Bật hoặc tắt response buffering |
| `proxy_max_temp_file_size` | Giới hạn file tạm cho response được buffering |
| `proxy_temp_file_write_size` | Giới hạn lượng dữ liệu ghi file tạm trong một lần |
| `proxy_temp_path` | Vị trí file tạm của proxy |
| `proxy_cache` | Cơ chế cache response có thể tái sử dụng cho nhiều request |
| `proxy_request_buffering` | Buffer request body chiều client → upstream |

Ví dụ, với một endpoint tải file lớn:

```nginx
location /downloads/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;
    proxy_max_temp_file_size 64m;
}
```

`proxy_max_temp_file_size 64m` **không giới hạn response tối đa là 64 MiB**. Nó giới hạn file tạm dành cho buffering trong cơ chế này; Nginx vẫn có thể tiếp tục truyền response lớn hơn bằng cách điều tiết việc đọc upstream.

Thiết lập `proxy_max_temp_file_size 0;` có thể vô hiệu hóa ghi response vào file tạm nhưng **không tương đương `proxy_buffering off`**. Cấu hình temp path phải trỏ tới thư mục có quyền phù hợp cho tiến trình Nginx; tránh đổi path rồi xóa file đang được worker sử dụng mà không có kế hoạch.

**Khác biệt cốt lõi:**

- **Buffering:** phục vụ một response đang xử lý, không mặc nhiên lưu lại cho request sau.
- **Cache:** lưu response theo chính sách và khóa để có thể phục vụ các request sau.
- **Request buffering:** đệm dữ liệu client gửi lên backend, không xử lý header response quá lớn.

Đừng dùng `client_body_buffer_size`, `client_max_body_size` hoặc `large_client_header_buffers` để chữa lỗi header response từ upstream, vì chúng giải quyết chiều dữ liệu và giới hạn khác.

## 12. Quan sát bằng curl và log

### 12.1. Lệnh curl trả lời điều gì?

| Phép thử | Có thể quan sát |
| --- | --- |
| `curl -i .../buffered/health` | Status, header, body |
| `curl -w '%{size_header}' .../buffered/header` | Header mà **client nhận sau Nginx xử lý** |
| `curl -w '%{size_download}' .../buffered/bulk` | Số byte body client tải |
| `curl --limit-rate 64k .../buffered/bulk` | Thời gian tải khi client chậm |
| `curl -N .../streaming/stream` | Độ trễ hiển thị các SSE event |
| `curl -v ...` | IP/port kết nối, Host, giao thức và lỗi mạng |

Header client nhận có thể không bằng chính xác header upstream vì Nginx thêm/bỏ/sửa header khi proxy. Nếu cần kết luận về giới hạn upstream header, hãy xem log lỗi và dữ liệu backend thực gửi.

### 12.2. Log thời gian và upstream

Đặt định nghĩa ở ngữ cảnh `http`:

```nginx
log_format buffer_lab
    'request="$request" status=$status '
    'body_bytes=$body_bytes_sent '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'upstream_length=$upstream_response_length '
    'upstream_addr=$upstream_addr';
```

Áp dụng trong `server` lab:

```nginx
access_log /var/log/nginx/buffer-lab-access.log buffer_lab;
```

Các biến:

- `$request_time`: thời gian Nginx xử lý request.
- `$upstream_response_time`: thời gian nhận response từ upstream.
- `$upstream_response_length`: số byte response Nginx nhận từ upstream.
- `$body_bytes_sent`: số byte body gửi về client, không tính headers.
- `$upstream_addr`: địa chỉ backend đã gọi.

Khi client nhận chậm, `request_time` có thể lớn hơn `upstream_response_time`. Nhưng chỉ từ hai giá trị này không thể khẳng định chắc chắn đã ghi file tạm.

Có thể xuất hiện thông báo:

```text
an upstream response is buffered to a temporary file
```

Đây không tự chứng minh lỗi: có thể xảy ra với body lớn và client chậm. Cần kết hợp số request, I/O đĩa, độ trễ và áp lực RAM.

### 12.3. Kiểm tra cấu hình và log

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Đường dẫn log có thể khác tùy bản phân phối hoặc container. `nginx -T` có thể in hostname, địa chỉ nội bộ và cấu hình chứa thông tin nhạy cảm, vì vậy không đăng công khai toàn bộ output.

## 13. Chẩn đoán các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| 502 kèm `upstream sent too big header` | Header response vượt `proxy_buffer_size` | Kiểm tra headers backend và kích thước buffer đầu |
| 502, `Connection refused` | Backend không chạy hoặc sai cổng | Gọi trực tiếp HTTP backend, `ss -lntp`, log |
| `nginx -t` thất bại | Quan hệ giữa busy buffers và các buffer khác sai | Tính điều kiện ở mục 5 |
| RAM tăng sau khi tuning | Ngân sách buffer cho nhiều request đồng thời tăng | Đo concurrency, RSS, body size và config scope |
| Ghi file tạm nhiều | Upstream trả nhanh, client tải chậm hoặc buffer hạn chế | Theo dõi temp I/O, log và tài nguyên |
| SSE hiển thị từng cụm | Buffer tại Nginx hoặc tầng khác, curl cũng buffer stdout | `proxy_buffering off`, `curl -N`, upstream flush |
| Backend trả 404 trong lab | Dấu `/` ở `proxy_pass` làm sai path | So sánh URI client và backend |
| Body bị ngắt, 504 | Timeout upstream hoặc backend chậm | `proxy_read_timeout` và error log |
| Upload lỗi 413 | Request body quá giới hạn | `client_max_body_size`, không phải `proxy_buffers` |
| Request header client lớn | Giới hạn chiều client → Nginx | `large_client_header_buffers` |
| Tuning proxy không ảnh hưởng FastCGI/gRPC | Module upstream khác | Kiểm tra các chỉ thị `fastcgi_*`, `grpc_*` tương ứng |

**Trình tự phân tích:** kiểm tra backend trực tiếp → xác nhận đúng `server`/`location` → đối chiếu URI upstream → xem HTTP status và error log → xác nhận buffer có liên quan → đo số request và tài nguyên thực tế.

## 14. Bài thực hành tổng hợp

### Bài 1 — Phân biệt ba chỉ thị

Giải thích vai trò từng dòng:

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 32k;
```

Tính ngân sách buffer mô hình của một response. Vì sao không cộng thêm 32 KiB của `proxy_busy_buffers_size`? Nếu có 500 response đồng thời sử dụng hết ngân sách đó, ước lượng riêng dung lượng buffer, rồi nêu những yếu tố chưa tính.

### Bài 2 — Phát hiện hai cấu hình sai

Lần lượt phân tích hai bộ giá trị (không đặt cả hai vào cùng location):

```nginx
# Bộ A: busy nhỏ.
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 8k;

# Bộ B: busy lớn.
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 128k;
```

Dự đoán lỗi và xác minh bằng `nginx -t`. Sửa từng bộ thành hợp lệ, giải thích giới hạn dưới và giới hạn trên của busy buffers.

### Bài 3 — Header upstream dài

Gọi `/tiny/header` và `/buffered/header`. Ghi status, kích thước header và error log. Vì sao tăng `proxy_buffers` đơn thuần không chữa đúng lỗi `upstream sent too big header`? Trong production nên xem xét giảm header từ backend như thế nào?

### Bài 4 — Body lớn và client chậm

Gọi `/buffered/bulk` bình thường, sau đó với `--limit-rate 64k`. Ghi status, byte đã tải, thời gian và dấu hiệu file tạm nếu có. Giải thích vì sao response 256 KiB không bị chặn bởi tổng ngân sách buffer khoảng 144 KiB.

### Bài 5 — SSE

Dùng `curl -N` gọi `/streaming/stream` và `/buffered/stream`. Ghi thời điểm xuất hiện các event và giải thích khác biệt hoặc lý do kết quả có thể tương tự nhau khi các tầng khác cũng ảnh hưởng buffering.

### Bài 6 — Chọn chiến lược cho hệ thống thật

Đánh giá ba workload: API JSON nhỏ nhưng header cookie lớn; dịch vụ file tải xuống với client chậm; SSE gửi event mỗi giây. Chọn cấu hình bật/tắt buffering theo endpoint, xác định nên tăng `proxy_buffer_size` hay `proxy_buffers` và nêu các chỉ số cần đo trước/sau khi chỉnh.

**Tiêu chí hoàn thành:**

- Nắm chức năng riêng biệt của ba chỉ thị, không nhầm với cache/rate limit.
- Xác nhận ràng buộc giữa các kích thước bằng phép tính và `nginx -t`.
- Tái hiện và giải thích lỗi response header quá lớn.
- Kiểm chứng body lớn, client chậm và SSE bằng kết quả curl, không suy đoán.
- Phân biệt RAM buffer, proxy temp file, proxy cache và request buffering.
- Hiểu công thức dung lượng là ước lượng chứ không phải con số RSS chắc chắn.
- Đưa ra quyết định tuning dựa trên log, độ trễ, concurrent requests và tài nguyên.

## 15. Tài liệu chính thức

- [NGINX proxy_buffer_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffer_size): buffer đọc phần đầu response upstream.
- [NGINX proxy_buffers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers): số lượng và kích thước buffer.
- [NGINX proxy_busy_buffers_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_busy_buffers_size): phần buffer bận gửi client.
- [NGINX proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering): bật/tắt buffering và `X-Accel-Buffering`.
- [NGINX proxy_max_temp_file_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size): giới hạn file tạm khi buffering.
- [NGINX proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): đệm request theo chiều ngược lại.
- [NGINX access log](https://nginx.org/en/docs/http/ngx_http_log_module.html): quan sát response và upstream.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `-N`, `--limit-rate` và `-w`.
