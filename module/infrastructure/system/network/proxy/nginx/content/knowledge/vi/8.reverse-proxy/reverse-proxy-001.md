# Cấu hình proxy_pass để chuyển yêu cầu đến một ứng dụng HTTP

## 1. Vì sao Nginx đứng trước ứng dụng HTTP?

Trong chương **Reverse proxy** của module **NETWORK_PROXY_NGINX**, Nginx tiếp nhận kết nối của client rồi gửi một yêu cầu HTTP đến ứng dụng chạy phía sau (**backend**). Backend có thể là ứng dụng Node.js, Java, Go, Python, PHP qua một HTTP server, hoặc một dịch vụ web khác. Client chỉ cần biết địa chỉ công khai của Nginx; backend có thể lắng nghe cổng nội bộ và không phải mở trực tiếp ra Internet.

Chỉ thị trọng tâm là **`proxy_pass`**. Nó được đặt trong một ngữ cảnh thích hợp như `location` để chỉ định địa chỉ upstream nhận request.

```text
Trình duyệt / curl
      |
      | HTTP / HTTPS tới Nginx
      v
Nginx (web entry point)
  - listen / server_name / location
  - proxy_pass tới backend
  - chuyển tiếp các header cần thiết
      |
      | HTTP tới 127.0.0.1:3000
      v
Ứng dụng HTTP
  - nhận method, URI, body và header
  - tạo HTTP response
      |
      v
Nginx chuyển response về client
```

**Mục tiêu bài học:** Cấu hình một `server` Nginx chuyển request đến một backend HTTP; kiểm chứng method, đường dẫn, query string, body và các header; hiểu cú pháp `proxy_pass` có/không có URI; đọc log và phân biệt lỗi ở Nginx với lỗi do backend trả về.

Lộ trình của module sau bài này sẽ mở rộng sang virtual host, upstream và cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước nhiều backend. Bài hiện tại tập trung vào **một ứng dụng HTTP**, tạo nền tảng để hiểu các chủ đề đó.

## 2. Phân biệt web server, reverse proxy và upstream

Nginx có thể tự tạo phản hồi bằng `return` hoặc phục vụ file với `root` và `try_files`. Trong vai trò **reverse proxy**, Nginx tạo một request HTTP mới trên kết nối phía server, gửi đến backend, đọc response rồi chuyển kết quả về cho client.

| Khái niệm | Chức năng trong ví dụ |
| --- | --- |
| **Client** | `curl` hoặc trình duyệt gửi yêu cầu |
| **Nginx** | Lắng nghe `127.0.0.1:18080` và chuyển tiếp |
| **Backend** | Ứng dụng HTTP lắng nghe `127.0.0.1:3000` |
| **`proxy_pass`** | Xác định đích HTTP mà Nginx gửi request |
| **`location`** | Chọn nhóm request cần proxy theo URI |
| **Upstream** | Một máy chủ đích hoặc nhóm máy chủ backend được Nginx tham chiếu |
| **Forwarded headers** | Cung cấp cho backend thông tin host, IP, scheme của yêu cầu phía client |

Dù client gửi POST, PUT hay GET, Nginx có thể chuyển method và body tới backend. `proxy_pass` không tự biến mọi request thành GET, cũng không có nghĩa Nginx sẽ sửa mọi URL. Hành vi thực tế phụ thuộc `location`, cú pháp `proxy_pass`, các quy tắc rewrite và những chỉ thị bổ sung.

Để lab dễ tái lập, hãy dùng hai cổng trên cùng một máy: **18080** cho Nginx và **3000** cho backend. Địa chỉ loopback `127.0.0.1` chỉ truy cập được từ máy đó; đây là lựa chọn phù hợp khi thực hành mà chưa cần công khai dịch vụ.

## 3. Chuẩn bị ứng dụng HTTP làm backend

Bạn có thể dùng bất kỳ ứng dụng nào có endpoint HTTP. Để quan sát request mà không cần framework, ví dụ sau dùng Node.js và module `http` có sẵn. Nếu không dùng Node.js, có thể thay bằng backend đang chạy trên cổng 3000 và hỗ trợ endpoint tương đương.

Tại thư mục lab riêng của người học, tạo file `app.js`:

```javascript
const http = require("http");

http.createServer((req, res) => {
  const chunks = [];

  req.on("data", (part) => chunks.push(part));
  req.on("end", () => {
    const reply = () => {
      const status = req.url.startsWith("/missing") ? 404 : 200;
      const result = {
        method: req.method,
        path: req.url,
        host: req.headers.host || null,
        xRealIp: req.headers["x-real-ip"] || null,
        xForwardedFor: req.headers["x-forwarded-for"] || null,
        xForwardedProto: req.headers["x-forwarded-proto"] || null,
        remoteAddress: req.socket.remoteAddress,
        body: Buffer.concat(chunks).toString("utf8")
      };

      res.writeHead(status, {
        "Content-Type": "application/json; charset=utf-8",
        "X-Backend-Instance": "app-3000"
      });
      res.end(JSON.stringify(result, null, 2));
    };

    // Đường dẫn /slow chờ 5 giây để thực hành timeout.
    if (req.url.startsWith("/slow")) {
      setTimeout(reply, 5000);
    } else {
      reply();
    }
  });
}).listen(3000, "127.0.0.1", () => {
  console.log("HTTP backend listening on 127.0.0.1:3000");
});
```

Đây là ứng dụng **chỉ dùng cho học tập**: nó phản chiếu dữ liệu của request và gom toàn bộ body vào bộ nhớ. Không đưa nguyên mẫu này lên môi trường công khai hoặc dùng làm backend production.

Chạy từ cửa sổ terminal riêng:

```bash
node app.js
```

Trong terminal khác, kiểm tra backend **trực tiếp**, chưa đi qua Nginx:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3000/products?id=7'
```

Bạn sẽ thấy HTTP 200, header `X-Backend-Instance: app-3000` và JSON gần giống:

```json
{
  "method": "GET",
  "path": "/products?id=7",
  "host": "127.0.0.1:3000",
  "xRealIp": null,
  "xForwardedFor": null,
  "xForwardedProto": null,
  "remoteAddress": "127.0.0.1",
  "body": ""
}
```

Kết quả này là **đường cơ sở**. Nếu backend trực tiếp chưa trả lời, hãy xử lý backend trước khi cấu hình reverse proxy. Lệnh `curl --noproxy '*'` buộc curl bỏ qua proxy trong các biến môi trường để kiểm thử đúng loopback.

## 4. Cấu hình Nginx cơ bản với `proxy_pass`

### 4.1. Xác định vị trí file cấu hình

Trước khi viết, xem Nginx đang nạp những file nào:

```bash
nginx -v
sudo nginx -T
```

Trên nhiều bản phân phối, `/etc/nginx/nginx.conf` chứa `http { include /etc/nginx/conf.d/*.conf; }`, nên file trong `conf.d` **đã nằm trong ngữ cảnh `http`**. Một số hệ dùng `sites-available` và `sites-enabled`. Hãy xác nhận đường dẫn thực tế trước khi tạo cấu hình, không bọc thêm khối `http` trong file đã được include bên trong `http`.

### 4.2. Server chuyển toàn bộ request đến backend

Giả sử file `/etc/nginx/conf.d/reverse-proxy-lab.conf` được include từ `http`, cấu hình:

```nginx
server {
    listen 127.0.0.1:18080 default_server;
    server_name proxy.lab.test;

    # Endpoint của Nginx, không đi đến backend.
    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ready\n";
    }

    # Tất cả URI còn lại được chuyển đến ứng dụng HTTP.
    location / {
        proxy_pass http://127.0.0.1:3000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

Giải thích từng thành phần:

- `listen 127.0.0.1:18080`: nhận kết nối IPv4 tại loopback, cổng 18080. Nếu server khác đã nghe trên cùng địa chỉ/cổng, dùng cổng lab khác và sửa các lệnh thử tương ứng.
- `default_server`: server này là mặc định của socket đó; cho phép test bằng địa chỉ IP ngay cả khi Host không khớp. Trong production có nhiều virtual host, nên chọn default server theo chính sách riêng.
- `server_name proxy.lab.test`: tên virtual host dùng khi client yêu cầu hostname này.
- `location = /nginx-health`: kiểm tra bản thân Nginx; dấu `=` là khớp chính xác.
- `location /`: tiền tố tổng quát, bắt hầu hết URI còn lại.
- `proxy_pass http://127.0.0.1:3000;`: gửi HTTP tới ứng dụng; URL upstream ở đây **không có phần URI** sau host và cổng.
- `proxy_http_version 1.1`: sử dụng HTTP/1.1 giữa Nginx và backend, giúp kiểm soát cách xử lý kết nối và tương thích các ứng dụng HTTP/1.1.
- `proxy_set_header`: chủ động tạo/ghi đè các header gửi đến backend; đây không phải những header Nginx luôn tự thêm theo cùng giá trị nếu chưa cấu hình.
- `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`: hạn chế thời gian chờ ở các giai đoạn khác nhau khi proxy.

Chỉ thị `proxy_pass` thường đặt ở `location`; ví dụ trên tạo một reverse proxy HTTP duy nhất. Không cần định nghĩa `upstream { ... }` để proxy một backend đơn giản, dù có thể bổ sung sau.

### 4.3. Kiểm tra rồi nạp cấu hình

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`nginx -t` phải báo cấu hình hợp lệ trước khi reload. Nếu máy không dùng systemd, có thể dùng `sudo nginx -s reload` khi Nginx đang chạy và pid/config phù hợp. Nếu Nginx chưa chạy, khởi động bằng công cụ quản lý dịch vụ của bản phân phối thay vì reload.

Kiểm tra Nginx đã nghe cổng lab:

```bash
sudo ss -lntp
```

Tìm tiến trình Nginx gắn với `127.0.0.1:18080`. Nếu không thấy, kiểm tra file cấu hình có thực sự được include và đọc log khởi động.

## 5. Kiểm chứng đường đi từ client đến backend

### 5.1. Endpoint do Nginx tự trả lời

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/nginx-health'
```

Kết quả mong đợi là HTTP 200 và `nginx ready`. Endpoint này **không chứng minh backend hoạt động** vì được Nginx trả về trực tiếp; nó chỉ xác nhận Nginx đang nhận request và chọn đúng `server`/`location`.

### 5.2. Endpoint được proxy

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/products?id=7'
```

Kết quả mong đợi là response từ backend: có header `X-Backend-Instance: app-3000` và JSON gồm các trường quan trọng:

```json
{
  "method": "GET",
  "path": "/products?id=7",
  "host": "proxy.lab.test",
  "xRealIp": "127.0.0.1",
  "xForwardedFor": "127.0.0.1",
  "xForwardedProto": "http",
  "remoteAddress": "127.0.0.1",
  "body": ""
}
```

Đây là kết quả điển hình của lab khi không có proxy trước Nginx; giá trị `xForwardedFor` hoặc `remoteAddress` có thể khác trong hạ tầng nhiều hop. Trường `host` do Nginx đặt từ `$host`, nên không nhất thiết giống chuỗi Host gốc của curl (với URL có cổng 18080, Host của request đến Nginx thường có `:18080`).

Ý nghĩa của `--resolve`: curl kết nối đến IP chỉ định nhưng giữ `proxy.lab.test` trong URL để tạo Host phù hợp. Nó không đổi DNS hệ thống. Cách kiểm thử này giúp xác minh virtual host khi DNS công khai chưa sẵn sàng.

### 5.3. Kiểm tra POST và request body

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  -H 'Content-Type: application/json' \
  --data '{"sku":"A-01","qty":2}' \
  'http://proxy.lab.test:18080/orders'
```

Trong JSON backend, kiểm tra:

- `method` là `POST` (curl mặc định dùng POST khi có `--data`).
- `path` là `/orders`.
- `body` giữ dữ liệu JSON client gửi.
- Các trường forwarded thể hiện hostname, IP và scheme phía Nginx.

Nginx không tự kiểm tra tính hợp lệ của dữ liệu nghiệp vụ chỉ vì đang làm reverse proxy. Việc xác thực token, kiểm tra JSON và phân quyền tài nguyên vẫn thuộc trách nhiệm của backend hoặc một lớp bảo vệ đã được cấu hình riêng.

### 5.4. So sánh hai đường gọi

| Đặc điểm | Gọi backend trực tiếp | Gọi qua Nginx |
| --- | --- | --- |
| URL | `http://127.0.0.1:3000/products?id=7` | `http://proxy.lab.test:18080/products?id=7` |
| Đích TCP đầu tiên | Backend cổng 3000 | Nginx cổng 18080 |
| Đường backend nhận | `/products?id=7` | `/products?id=7` |
| Host backend nhận | Thường `127.0.0.1:3000` | `proxy.lab.test` theo `proxy_set_header` |
| Forwarded headers | Không có, trừ khi client tự gửi | Có theo cấu hình Nginx |
| Nội dung ứng dụng | Ứng dụng tạo | Vẫn do ứng dụng tạo và Nginx chuyển lại |

Nếu response qua Nginx không có `X-Backend-Instance` hoặc JSON sai path, trước tiên xem Nginx đang chọn đúng server/location chưa và `proxy_pass` đang trỏ đến đâu. HTTP 200 đơn lẻ chưa đủ chứng minh đã đến đúng backend.

## 6. Cú pháp `proxy_pass` và dấu gạch chéo cuối URL

Đây là phần dễ sai nhất khi chuyển request đến ứng dụng HTTP. Xét một client gửi:

```http
GET /api/users?active=1 HTTP/1.1
Host: proxy.lab.test
```

So sánh ba cấu hình **thay thế nhau**, không đặt đồng thời cả ba vào cùng location:

**Trường hợp A — không có URI phía sau upstream:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

Với request này, backend nhận `/api/users?active=1`. Nginx thường chuyển URI yêu cầu nguyên gốc nếu URI chưa bị thay đổi bởi rewrite nội bộ.

**Trường hợp B — có URI là `/`:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Nginx thay phần URI khớp `/api/` bằng `/`, vì vậy backend nhận `/users?active=1`.

**Trường hợp C — thay `/api/` bằng `/v2/`:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/v2/;
}
```

Backend nhận `/v2/users?active=1`.

| `proxy_pass` trong `location /api/` | Path backend nhận (ví dụ) |
| --- | --- |
| `http://127.0.0.1:3000` | `/api/users?active=1` |
| `http://127.0.0.1:3000/` | `/users?active=1` |
| `http://127.0.0.1:3000/v2/` | `/v2/users?active=1` |

**Nguyên tắc:** Khi `proxy_pass` có phần URI, Nginx thay phần URI đã chuẩn hóa khớp với tiền tố `location` bằng URI được khai báo trong `proxy_pass`. Khi `proxy_pass` chỉ có địa chỉ upstream, Nginx xử lý URI theo quy tắc dành cho dạng không có URI; nếu không rewrite, đường dẫn client thường được giữ. Với URI có dấu `%XX`, các dấu `/` trùng nhau, internal rewrite hoặc biến trong `proxy_pass`, cần kiểm thử riêng vì URI chuẩn hóa và URI gốc có thể khác.

**Trường hợp cần lưu ý:** Với `location /api/` là prefix kết thúc bằng `/` và chứa `proxy_pass`, khi client yêu cầu chính xác `/api`, Nginx có thể trả 301 để chuẩn hóa thành `/api/` theo quy tắc đặc biệt của prefix proxy. Nếu ứng dụng cần xử lý `/api` riêng, định nghĩa `location = /api` với hành vi rõ ràng.

### 6.1. `rewrite` bên trong location proxy

Ví dụ muốn giữ public URL `/legacy/orders` nhưng backend nhận `/v2/orders`:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /v2/$1 break;
    proxy_pass http://127.0.0.1:3000;
}
```

Cờ `break` giữ location hiện tại và dùng URI đã rewrite để proxy. Không tùy tiện đổi thành `last`: `last` tìm lại `location` theo URI mới, khiến cấu hình proxy hiện tại có thể không còn là handler.

Trong location dùng regex hoặc named location, Nginx không thể xác định tiền tố URI để thay như với prefix location; theo hướng dẫn chính thức, nên dùng `proxy_pass` **không có phần URI**, trừ trường hợp đặc biệt được tài liệu chỉ rõ. Đối với bài học cơ bản, ưu tiên prefix location để hành vi dễ dự đoán.

## 7. Chuyển tiếp header: backend cần biết gì về client?

Proxy tạo **một kết nối HTTP khác** từ Nginx tới backend. Backend nhìn thấy IP kết nối là Nginx, không nhất thiết là IP của trình duyệt. Nếu backend cần dựng URL, ghi log nguồn, đánh giá scheme hoặc đối chiếu hostname, nó phải nhận được thông tin có chủ đích.

Các chỉ thị ví dụ:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header Connection "";
```

| Header | Nội dung ví dụ | Tác dụng |
| --- | --- | --- |
| `Host` | `proxy.lab.test` | Backend biết hostname public đang được sử dụng |
| `X-Real-IP` | IP peer mà Nginx nhìn thấy | Ghi log hoặc tham khảo IP kết nối phía trước |
| `X-Forwarded-For` | Chuỗi IP của các hop nếu có | Cho phép truy tìm chuỗi proxy theo chính sách tin cậy |
| `X-Forwarded-Proto` | `http` hay `https` ở Nginx | Giúp backend nhận biết scheme khi Nginx terminate TLS |
| `Connection` (giá trị rỗng) | Header không được chuyển đến upstream | Tránh truyền header hop-by-hop không cần thiết trong ví dụ thường |

**`Host` mặc định:** Nếu không đặt `proxy_set_header Host ...`, cấu hình proxy mặc định của Nginx dùng tên host/port upstream (theo `$proxy_host`), không bảo đảm giữ hostname public từ client. `$host` thường là hostname đã được Nginx xác định và không chứa cổng; `$http_host` phản ánh header Host gốc, có thể chứa cổng. Chọn theo yêu cầu backend. Nếu ứng dụng cần xác minh một hostname chuẩn, có thể đặt Host cố định theo virtual host và chỉ chấp nhận tên miền hợp lệ ở cửa ngõ.

**Tin cậy forwarded headers:** `X-Forwarded-For` có thể chứa giá trị do client tự gửi. `$proxy_add_x_forwarded_for` nối thêm `$remote_addr` vào chuỗi nhận được, nên backend chỉ được suy ra IP client thật bằng thuật toán phân biệt các proxy được tin cậy. Không lấy phần tử đầu tiên của header rồi dùng làm bằng chứng xác thực hay chính sách bảo mật. Khi Nginx đứng sau CDN/load balancer, cần cấu hình nhận diện IP thật dựa trên danh sách proxy tin cậy, chẳng hạn cơ chế real IP phù hợp với hạ tầng.

**Chuyển header hop-by-hop:** Các header như `Connection`, `Upgrade` có quy tắc đặc biệt. Cấu hình lab chỉ phục vụ HTTP thông thường; WebSocket cần thêm cách chuyển `Upgrade` và `Connection` riêng, còn gRPC dùng giao thức và chỉ thị khác như `grpc_pass`. Không suy rằng mẫu HTTP này tự hỗ trợ mọi cơ chế nâng cấp kết nối.

## 8. Timeout, body, buffering và response từ upstream

### 8.1. Các timeout không phải thời lượng request tối đa

Trong location proxy:

```nginx
proxy_connect_timeout 3s;
proxy_send_timeout 30s;
proxy_read_timeout 30s;
```

- **`proxy_connect_timeout`**: thời gian Nginx chờ thiết lập kết nối tới upstream.
- **`proxy_send_timeout`**: thời gian chờ giữa các lần ghi dữ liệu request đến upstream; không phải giới hạn tổng thời gian gửi request.
- **`proxy_read_timeout`**: thời gian chờ giữa các lần đọc dữ liệu response từ upstream; không phải tổng thời lượng của toàn bộ response.

Ví dụ backend chờ 5 giây trước khi bắt đầu trả `/slow`. Nếu đặt `proxy_read_timeout 2s` trong lab, request qua Nginx có thể kết thúc bằng **504 Gateway Timeout**. Với các API thực, chọn timeout theo đặc tính workload và giám sát backend chậm thay vì tăng timeout tùy ý.

### 8.2. Request body và kích thước upload

Theo mặc định, Nginx có thể đọc và buffer request body trước khi chuyển tới backend (`proxy_request_buffering on`). Nếu request body vượt `client_max_body_size` trong cấu hình liên quan, Nginx có thể trả **413 Content Too Large** mà backend chưa nhận request. Không nhầm 413 tại Nginx với lỗi validate body từ ứng dụng.

Đối với upload lớn hoặc stream request, có thể cân nhắc:

```nginx
client_max_body_size 20m;
proxy_request_buffering off;
```

Các giá trị này chỉ là ví dụ cho endpoint có nhu cầu rõ ràng. Tắt request buffering có thể giảm khả năng Nginx nhận toàn bộ body trước khi proxy, thay đổi hành vi gửi request và retry. Trước khi áp dụng cần kiểm thử ở môi trường có tải thực tế.

### 8.3. Response buffering và ứng dụng streaming

`proxy_buffering` thường bật theo mặc định để Nginx đọc dữ liệu response từ upstream vào buffer rồi truyền tới client. Với Server-Sent Events (SSE), streaming hoặc ứng dụng cần đẩy dữ liệu theo thời gian thực, có thể cấu hình:

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

Cần bảo đảm backend gửi dữ liệu/heartbeat trong khoảng timeout và kiểm tra các proxy khác trong chuỗi. Tránh tắt buffering toàn bộ site khi chỉ một endpoint cần streaming.

### 8.4. Backend trả lỗi thì Nginx làm gì?

Theo hành vi mặc định thường gặp, response HTTP của backend như `404` hoặc `500` được Nginx chuyển tiếp đến client. Mã **502 Bad Gateway** xuất hiện khi Nginx không nhận được phản hồi hợp lệ từ upstream hoặc không thể kết nối; **504 Gateway Timeout** thường liên quan đến việc chờ upstream quá thời gian. Mã lỗi cuối cùng còn phụ thuộc các chỉ thị như `proxy_intercept_errors`, `error_page` và hành vi của môi trường.

Với backend minh họa, request trực tiếp `/missing/item` trả `404`. Khi gọi qua Nginx và nhận `404` tương ứng, điều này chứng minh lỗi đó có thể do backend trả, không nhất thiết do Nginx không tìm được `location`.

Nginx không tự động theo mọi header `Location` do backend trả. Nếu backend redirect đến URL nội bộ như `http://127.0.0.1:3000/login`, kiểm tra `proxy_redirect` và cách backend tạo absolute URL để bảo đảm client nhận URL public phù hợp.

## 9. Từ một backend đến upstream và HTTPS

### 9.1. Thay IP trực tiếp bằng tên upstream

Khi cấu hình bắt đầu phức tạp, có thể định nghĩa nhóm upstream trong **ngữ cảnh `http`**, không đặt bên trong `server`:

```nginx
upstream app_http {
    server 127.0.0.1:3000;
}

server {
    listen 127.0.0.1:18081;
    server_name upstream.lab.test;

    location / {
        proxy_pass http://app_http;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Đây là ví dụ **thay thế** cho lab cổng 18080, sử dụng cổng 18081 để tránh trùng khai báo. Một server trong `upstream` chỉ là một backend được đặt tên; nó chưa tạo cân bằng tải. Khi có nhiều instance, nhóm upstream có thể phân phối request và áp dụng chính sách xử lý lỗi phù hợp.

### 9.2. Nginx terminate TLS và proxy HTTP đến backend

Khi công khai ứng dụng, client thường kết nối HTTPS tới Nginx, còn Nginx proxy HTTP tới backend trên mạng nội bộ được kiểm soát:

```text
Client -- HTTPS/TLS --> Nginx -- HTTP --> Backend
         :443                      127.0.0.1:3000
```

Mẫu cấu hình sau chỉ áp dụng **khi đã có chứng chỉ/khóa phù hợp** và cổng 443 sẵn sàng:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privatekey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Đổi đường dẫn chứng chỉ thành file thực tế và xác minh chain, hostname, thời hạn trước khi triển khai. Với kết nối HTTPS đến Nginx, `$scheme` thường là `https`, nên backend biết scheme client dùng tại điểm Nginx nhận kết nối. Nếu Nginx đứng sau một proxy đã terminate TLS, `$scheme` có thể là `http`; cần thiết kế chuỗi header tin cậy thay vì suy đoán.

Nếu Nginx và backend nằm trên **hai máy không cùng vùng tin cậy**, HTTP giữa chúng có thể lộ dữ liệu trên mạng. Cân nhắc TLS tới upstream và xác minh chứng chỉ backend; dùng `proxy_pass https://...` cần cấu hình xác thực TLS upstream phù hợp, không coi việc chỉ đổi `http` thành `https` là đủ.

## 10. Quan sát request, upstream và độ trễ

Trước khi thêm log riêng, xem access/error log đang được cấu hình bằng `sudo nginx -T` và kiểm tra log hiện có. Với nhu cầu theo dõi upstream, định nghĩa `log_format` ở ngữ cảnh `http`:

```nginx
log_format proxy_lab
    'remote=$remote_addr host=$host method=$request_method '
    'uri=$uri status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';
```

Sau đó trong server lab:

```nginx
access_log /var/log/nginx/proxy-lab-access.log proxy_lab;
```

Giải thích:

- `$status`: mã phản hồi cuối tới client.
- `$upstream_status`: mã response nhận từ upstream nếu có; có thể chứa nhiều giá trị khi nhiều upstream attempts.
- `$upstream_addr`: địa chỉ upstream Nginx đã cố truy cập.
- `$request_time`: thời gian xử lý request tại Nginx.
- `$upstream_response_time`: thời gian nhận response từ upstream theo cách Nginx đo.

Với endpoint `/nginx-health` do Nginx tự trả, các biến upstream có thể trống hoặc mang dấu `-`. Với request đi qua `proxy_pass`, chúng giúp biết backend nào được gọi và upstream có phản hồi không.

Không ghi toàn bộ `Authorization`, cookie hoặc request body vào log chỉ để debug; URL/query string đôi khi chứa thông tin nhạy cảm. Nếu cần request ID xuyên qua các tầng, thiết kế và kiểm chứng cách tạo/forward ID nhất quán giữa Nginx và ứng dụng.

Các lệnh thực tế:

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Đường dẫn log phụ thuộc bản phân phối, cấu hình hoặc container. `nginx -T` có thể in thông tin nhạy cảm từ cấu hình, nên kiểm duyệt trước khi chia sẻ.

## 11. Chẩn đoán lỗi theo đường đi request

Khi `curl` qua Nginx không đạt kỳ vọng, tách vấn đề thành **client → Nginx → backend → response**. So sánh request trực tiếp vào backend với request qua proxy để khoanh vùng.

| Hiện tượng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| `Connection refused` tại cổng Nginx | Nginx chưa chạy, không nghe socket hoặc cấu hình chưa được nạp | `systemctl status nginx`, `ss -lntp`, `nginx -t` |
| Trả trang mặc định thay JSON | Sai `Host`, `listen` hoặc `location`; file lab chưa được include | Dùng `curl --resolve ... -v` và `nginx -T` |
| HTTP 502 | Backend tắt, sai IP/port, kết nối upstream bị từ chối, upstream trả HTTP không hợp lệ | `curl` trực tiếp backend, error log Nginx, `ss -lntp` |
| HTTP 504 | Upstream không phản hồi kịp thời | Kiểm tra `proxy_read_timeout`, log timing và độ trễ backend |
| HTTP 404 | Backend trả 404 hoặc request không tới đúng handler Nginx | So sánh response trực tiếp và qua proxy, kiểm tra URI |
| HTTP 413 | Request body vượt giới hạn cấu hình tại Nginx | Kiểm tra `client_max_body_size` và log |
| 403 | Chính sách truy cập Nginx, quyền truy cập file hoặc ứng dụng từ chối | Phân biệt nguồn lỗi bằng log và header/backend |
| Backend thấy sai path | Dấu `/` cuối `proxy_pass`, prefix `location`, `rewrite` | So sánh JSON `path` của backend |
| Backend thấy sai Host/scheme | Chưa cấu hình forwarded headers hoặc có proxy phía trước | Xem echo headers, SNI/TLS và proxy chain |
| WebSocket/SSE ngắt sớm | Header Upgrade, buffering hoặc timeout không phù hợp | Kiểm tra cấu hình dành riêng cho streaming/upgrade |
| Lỗi khi tải lên file | Body lớn, buffering, timeout, backend không hỗ trợ | Xem status 413/4xx/5xx, log và size thực |

**Quy trình bốn bước:**

1. **Xác minh backend trước:** `curl -i http://127.0.0.1:3000/products?id=7`. Nếu lệnh này thất bại, sửa backend hoặc cổng.
2. **Xác minh Nginx nhận request:** gọi `/nginx-health` trên cổng 18080. Nếu thất bại, kiểm tra server và socket.
3. **Xác minh proxy:** gọi `/products?id=7` qua `--resolve`, xem header `X-Backend-Instance` và JSON `path`/`host`.
4. **Đọc log Nginx:** nếu gặp 502/504, đối chiếu thời gian, upstream address và thông báo trong error log.

### 11.1. Tạo lỗi 502 trong lab

Khi backend đang chạy và cấu hình proxy đã hợp lệ, dừng riêng tiến trình Node bằng Ctrl+C rồi gọi lại:

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/products'
```

Nginx thường trả **502 Bad Gateway** do không kết nối được tới `127.0.0.1:3000`. Trong error log có thể thấy thông báo tương đương `connect() failed (111: Connection refused) while connecting to upstream` trên Linux. Khởi chạy lại backend để khôi phục lab.

### 11.2. Tạo lỗi 504 trong lab

Backend minh họa chờ 5 giây khi path bắt đầu bằng `/slow`. Trong **location proxy của lab**, đổi `proxy_read_timeout 30s;` thành `proxy_read_timeout 2s;`, chạy `nginx -t` và reload, rồi gọi:

```bash
curl --noproxy '*' -i \
  --resolve 'proxy.lab.test:18080:127.0.0.1' \
  'http://proxy.lab.test:18080/slow'
```

Nginx có thể trả HTTP **504 Gateway Timeout**, trong log có thông báo timeout khi đọc response header từ upstream. Sau thử nghiệm, khôi phục timeout 30 giây và kiểm tra/reload lại. Không dùng cách tăng timeout vô hạn để che một backend đang chậm.

## 12. Bài thực hành tổng hợp

Trong môi trường lab, thực hiện các nhiệm vụ sau và lưu lại **lệnh đã chạy + response + giải thích**, thay vì chỉ chụp màn hình trang mặc định.

### Bài 1 — Proxy một backend HTTP

Khởi động ứng dụng ở `127.0.0.1:3000` và cấu hình Nginx ở `127.0.0.1:18080`. Gọi `/nginx-health` và `/products?id=7`. Giải thích tại sao endpoint đầu do Nginx trả còn endpoint sau được backend trả.

### Bài 2 — Header và method

Gọi GET, POST có body JSON và kiểm tra các trường `method`, `path`, `host`, `xForwardedFor`, `xForwardedProto` ở backend. Cho biết backend nhìn thấy IP TCP nào và IP client được truyền qua header nào. Mô tả vì sao header IP từ client không tự đáng tin.

### Bài 3 — Thay tiền tố URI

Trên **các lần thử riêng biệt**, lần lượt dùng ba dạng:

```nginx
proxy_pass http://127.0.0.1:3000;
proxy_pass http://127.0.0.1:3000/;
proxy_pass http://127.0.0.1:3000/v2/;
```

Đặt mỗi dạng trong `location /api/`, nạp lại và gọi `/api/users?active=1`. Ghi kết quả `path` backend thực nhận; giải thích tác động của URI trong `proxy_pass`. Không đặt cả ba chỉ thị `proxy_pass` trong cùng location cùng lúc.

### Bài 4 — Backend lỗi và backend chậm

Dùng `/missing/item` để quan sát mã 404 do backend chủ động trả. Tiếp theo dừng backend để quan sát 502; cuối cùng thử `/slow` với `proxy_read_timeout 2s` để quan sát 504. Kết hợp status HTTP, error log và trạng thái tiến trình để phân biệt nguyên nhân.

### Bài 5 — Nâng cấp lên HTTPS

Trong môi trường đã có chứng chỉ hợp lệ, cho Nginx nhận HTTPS và tiếp tục proxy HTTP tới backend nội bộ. Kiểm tra backend thấy `X-Forwarded-Proto: https`; giải thích khi nào cần mã hóa thêm kết nối Nginx → backend và tại sao chỉ đổi `proxy_pass` sang `https` chưa đảm bảo đã xác minh chứng chỉ upstream.

### Tiêu chí nghiệm thu

- Backend phản hồi thành công khi gọi trực tiếp và khi gọi thông qua Nginx.
- Cấu hình Nginx vượt qua `nginx -t` và sau reload thực sự lắng nghe socket đã khai báo.
- GET, POST, query và request body đến backend đúng giá trị.
- Giải thích được tác động của dấu `/` trong `proxy_pass`.
- Cấu hình Host và forwarded headers có chủ đích, nhận biết giới hạn tin cậy của X-Forwarded-For.
- Phân biệt 404 từ backend với 502/504 do đường proxy gặp sự cố.
- Có bằng chứng log, status, header và nội dung response để chẩn đoán.
- Có thể giải thích bước tiếp theo để dùng upstream, cân bằng tải và TLS/HTTPS.

## 13. Tài liệu tham khảo

- [NGINX: ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass`, `proxy_set_header`, timeout, buffering và xử lý URI.
- [NGINX: ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `listen`, `location`, `client_max_body_size` và log.
- [NGINX: ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — nhóm backend và các chính sách upstream.
- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html) — chọn virtual host và location.
- [curl manual](https://curl.se/docs/manpage.html) — `-i`, `-v`, `--data`, `--resolve` để kiểm tra request và response.
