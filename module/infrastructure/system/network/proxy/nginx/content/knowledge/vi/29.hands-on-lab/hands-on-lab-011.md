# Áp dụng xác thực, CORS và giới hạn lưu lượng rồi kiểm thử

## 1. Mục tiêu của bài thực hành

Trong chương **Bài thực hành** của module **NETWORK_PROXY_NGINX**, người học cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; đồng thời thực hành cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Bài lab dựng một API nhỏ có Nginx đứng trước Python backend. Nginx chịu trách nhiệm ba lớp kiểm soát:

- **Xác thực Basic Auth:** yêu cầu username/password hợp lệ trước khi request được proxy tới backend.
- **CORS:** chỉ cho phép một số origin frontend đã khai báo; xử lý preflight OPTIONS trước khi yêu cầu xác thực.
- **Rate limiting:** giới hạn tốc độ request theo địa chỉ IP, trả 429 khi vượt chính sách.

Bạn sẽ kiểm thử các trường hợp thành công và thất bại bằng curl, quan sát response header, access log, error log và xác nhận request nào thực sự tới backend.

Sau bài này, bạn có thể:

1. Tạo file mật khẩu cho Nginx Basic Auth và bảo vệ một API location.
2. Hiểu vì sao CORS preflight thường không mang credentials và phải được xử lý trước Basic Auth.
3. Khai báo allowlist origin bằng map và trả CORS response header phù hợp.
4. Phân biệt CORS với xác thực, phân quyền và CSRF protection.
5. Dùng limit_req_zone và limit_req để giới hạn tốc độ theo client IP.
6. Bỏ qua OPTIONS khỏi quota request thông thường.
7. Trả 401, 204, 200 và 429 đúng với từng tình huống kiểm thử.
8. Phân biệt lỗi do Basic Auth, CORS, Nginx limiter và upstream.
9. Đọc log để xác định request bị từ chối trước proxy hay backend trả lỗi.
10. Kiểm tra cấu hình, reload và dọn lab an toàn.

## 2. Luồng xử lý của lab

### 2.1. Sơ đồ thành phần

```mermaid
flowchart LR
    B["Browser / curl"] --> N["Nginx :18094"]
    N -->|Basic Auth| A["Kiểm tra htpasswd"]
    N -->|CORS allowlist| C["map Origin"]
    N -->|limit_req| R["Rate limiter"]
    N -->|Request hợp lệ| P["Proxy pass"]
    P --> U["Python API :19094"]
    N --> L["Access log / Error log"]
```

Nginx nhận request trên loopback port 18094. API backend chỉ lắng nghe loopback port 19094, nên client bên ngoài không truy cập backend trực tiếp trong lab.

Một request bình thường đi qua các bước:

1. Nginx nhận request và chọn location /api/.
2. Rewrite phase xử lý riêng request OPTIONS để trả preflight 204.
3. Request thông thường đi qua rate limiter.
4. Basic Auth kiểm tra thông tin đăng nhập.
5. Nếu xác thực thành công, Nginx chuyển request tới Python backend.
6. Nginx thêm CORS response headers theo allowlist origin và ghi log.

Rate limiter nằm ở preaccess phase, trước Basic Auth ở access phase. Vì vậy các request thiếu hoặc sai mật khẩu vẫn tiêu thụ quota. Đây là hành vi hữu ích để hạn chế cả các đợt thử đăng nhập dồn dập.

### 2.2. Phân biệt ba cơ chế

| Cơ chế | Câu hỏi nó trả lời | Ví dụ kết quả |
| --- | --- | --- |
| Basic Auth | Người gọi có cung cấp credentials hợp lệ không? | 401 nếu thiếu/sai mật khẩu |
| CORS | JavaScript từ origin này có được browser đọc response không? | Có hoặc không có Access-Control-Allow-Origin |
| Rate limiting | Key này có gửi request nhanh hơn quota không? | 429 khi vượt giới hạn |

Ba cơ chế không thay thế lẫn nhau:

- CORS không xác thực người dùng và không chặn mọi client gửi request.
- Basic Auth không quyết định browser có cho JavaScript đọc response cross-origin hay không.
- Rate limiting không chứng minh người dùng đã đăng nhập và không thay thế phân quyền nghiệp vụ.

Browser thực thi CORS. Công cụ như curl vẫn gửi request tới server và đọc response dù origin không nằm trong allowlist. Vì vậy CORS không phải firewall hoặc cơ chế chống truy cập trực tiếp.

## 3. Hiểu Basic Auth, CORS và preflight

### 3.1. Basic Auth

HTTP Basic Authentication truyền username/password trong header `Authorization` theo dạng Base64. Base64 chỉ là encoding, không phải mã hóa bảo mật.

Nginx dùng hai directive:

- `auth_basic` bật xác thực và đặt realm hiển thị trong challenge.
- `auth_basic_user_file` chỉ định file chứa username và password hash.

Khi thiếu hoặc sai credentials, Nginx trả 401 và thường gửi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="API Lab"
```

Nginx kiểm tra password hash trong file. Không lưu password dạng plaintext. Với lab, dùng `htpasswd -m` để tạo hash theo Apache MD5 (apr1), định dạng được Nginx hỗ trợ.

Basic Auth chỉ phù hợp khi request đi qua TLS trong môi trường thực tế. Nếu dùng HTTP không mã hóa qua mạng, người có thể quan sát traffic sẽ khôi phục được credentials. Lab chỉ bind loopback để thực hành cục bộ.

### 3.2. CORS là chính sách do browser thực thi

CORS (Cross-Origin Resource Sharing) cho phép server chỉ định origin nào được browser chia sẻ response với JavaScript.

Một origin gồm scheme, hostname và port:

- `http://app.lab.test:3000`
- `https://admin.lab.test`

Hai URL có hostname giống nhau nhưng khác scheme hoặc port vẫn là hai origin khác nhau.

Các response header thường dùng:

| Header | Mục đích |
| --- | --- |
| `Access-Control-Allow-Origin` | Origin được phép đọc response |
| `Access-Control-Allow-Credentials` | Cho phép browser gửi credentials cross-origin |
| `Access-Control-Allow-Methods` | Các HTTP method được phép |
| `Access-Control-Allow-Headers` | Các request header được phép |
| `Access-Control-Expose-Headers` | Header response JavaScript được phép đọc |
| `Access-Control-Max-Age` | Thời gian browser có thể lưu kết quả preflight |
| `Vary` | Thông báo cache rằng response phụ thuộc request header |

Nếu response thay đổi theo `Origin`, cần gửi `Vary: Origin` để cache không dùng response của origin này cho origin khác.

Khi bật credentials, không được dùng `Access-Control-Allow-Origin: *`. Server phải trả về origin cụ thể đã được allowlist và `Access-Control-Allow-Credentials: true`. Với request có credentials, allow methods và allow headers cũng nên là danh sách cụ thể thay vì wildcard.

### 3.3. Preflight OPTIONS

Browser gửi CORS preflight khi request cần kiểm tra trước, chẳng hạn khi dùng method POST với Content-Type application/json hoặc gửi header Authorization.

Ví dụ:

```http
OPTIONS /api/items HTTP/1.1
Origin: http://app.lab.test:3000
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflight thường không mang credentials. Browser muốn biết server có cho phép origin, method và header dự định dùng hay không. Nếu response hợp lệ, browser mới gửi request thực tế kèm credentials khi chính sách cho phép.

Response preflight mẫu:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: http://app.lab.test:3000
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Nếu áp dụng Basic Auth trực tiếp cho mọi request, preflight có thể bị trả 401 vì nó không mang thông tin đăng nhập. Lab sẽ trả OPTIONS 204 tại Nginx trước khi đến bước xác thực.

### 3.4. Vì sao OPTIONS không cần xác thực trong lab?

Trong location, một điều kiện chỉ chứa `return 204` được xử lý ở rewrite phase. Rewrite phase chạy trước preaccess và access phase. Vì vậy request OPTIONS được trả về trước khi limit_req và Basic Auth kiểm tra.

Cấu hình còn dùng một map để đặt rate-limit key rỗng cho OPTIONS. Theo quy tắc của `limit_req_zone`, request có key rỗng không được tính vào shared zone. Cách này thể hiện rõ preflight không tiêu thụ quota API thông thường.

Không đặt các directive `add_header` bên trong khối `if` của lab. Các header được khai báo ở location và được kế thừa vào cấu hình điều kiện; nếu khai báo add_header riêng trong if, các header ở location có thể không còn được kế thừa theo quy tắc mặc định.

### 3.5. CORS không phải CSRF protection

CORS chủ yếu kiểm soát việc browser cho JavaScript đọc response. Một số request cross-origin đơn giản vẫn có thể được gửi dù browser không cho script đọc response.

Nếu API dùng cookie phiên đăng nhập, vẫn phải thiết kế CSRF protection, cookie SameSite, kiểm tra origin/referer theo threat model và xác thực/ủy quyền phía server. Basic Auth và CORS không tự giải quyết mọi rủi ro CSRF.

Header `Origin` do client không phải browser gửi có thể bị giả mạo. Không dùng CORS allowlist để quyết định danh tính người dùng.

## 4. Chuẩn bị môi trường lab

Lab dùng Linux, Nginx, Python 3, curl và tiện ích htpasswd.

### 4.1. Cài công cụ

Debian/Ubuntu:

```bash
sudo apt update
sudo apt install nginx apache2-utils python3 curl
```

RHEL/Fedora:

```bash
sudo dnf install nginx httpd-tools python3 curl
```

Kiểm tra:

```bash
nginx -v
python3 --version
curl --version
htpasswd -h
```

Các module HTTP Basic Auth và limit_req thường có trong bản Nginx package tiêu chuẩn. Nếu gặp lỗi unknown directive, kiểm tra build options bằng `nginx -V` và package đang cài.

### 4.2. Tạo thư mục lab

```bash
mkdir -p /tmp/nginx-cors-lab/logs
cd /tmp/nginx-cors-lab
```

Tất cả file cấu hình, password file và log của lab nằm trong thư mục tạm này.

### 4.3. Tạo file password

Chạy:

```bash
htpasswd -c -m /tmp/nginx-cors-lab/htpasswd labuser
```

Nhập password khi công cụ yêu cầu. Dùng một password riêng cho lab, không tái sử dụng password tài khoản thật.

Tham số:

- `-c` tạo file mới. Không dùng lại `-c` khi thêm user vì có thể ghi đè file hiện tại.
- `-m` tạo hash Apache MD5 (apr1), được Nginx hỗ trợ.
- `labuser` là username dùng trong các bài test.

Giới hạn quyền đọc:

```bash
chmod 600 /tmp/nginx-cors-lab/htpasswd
cat /tmp/nginx-cors-lab/htpasswd
```

File phải có một dòng dạng username và hash, không chứa password plaintext.

Chạy Nginx lab bằng chính tài khoản đã tạo file password để worker process đọc được file có quyền 600. Các listener và PID/log đều nằm trên port cao và trong `/tmp`, nên lab độc lập này không cần chạy Nginx bằng `sudo`. Nếu chủ động chạy master bằng root, phải cấp quyền đọc file cho user/group của worker thay vì giữ quyền 600 cho owner không phù hợp.

Nếu muốn thêm user thứ hai, chạy `htpasswd -m /tmp/nginx-cors-lab/htpasswd anotheruser` và không thêm `-c`.

## 5. Tạo Python backend để quan sát request

Backend chỉ bind vào 127.0.0.1:19094. Nó trả JSON gồm method, path, Origin, request ID và số byte body. Nó không ghi hoặc phản hồi lại Authorization header.

Tạo file `/tmp/nginx-cors-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json

class Handler(BaseHTTPRequestHandler):
    def respond(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b""

        payload = {
            "backend": "python-lab",
            "method": self.command,
            "path": self.path,
            "origin": self.headers.get("Origin"),
            "request_id": self.headers.get("X-Request-ID"),
            "body_bytes": len(body),
        }

        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))

        request_id = self.headers.get("X-Request-ID")
        if request_id:
            self.send_header("X-Request-ID", request_id)

        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19094), Handler)
    print("API backend listening on 127.0.0.1:19094")
    server.serve_forever()
```

Khởi động backend trong terminal riêng:

```bash
cd /tmp/nginx-cors-lab
python3 backend.py
```

Khi có request hợp lệ, terminal này sẽ in method và path. Request bị Nginx chặn bởi Basic Auth hoặc rate limiter sẽ không xuất hiện ở backend.

## 6. Cấu hình Nginx

### 6.1. Tạo file nginx.conf độc lập

Tạo `/tmp/nginx-cors-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-cors-lab/nginx.pid;
error_log /tmp/nginx-cors-lab/logs/error.log warn;

events {
    worker_connections 128;
}

http {
    # Chỉ cho phép hai origin cụ thể của frontend lab.
    map $http_origin $cors_allow_origin {
        default "";
        "~^http://app\.lab\.test:3000$" $http_origin;
        "~^https://admin\.lab\.test$" $http_origin;
    }

    # Chỉ bật credentials khi origin đã nằm trong allowlist.
    map $cors_allow_origin $cors_allow_credentials {
        default "true";
        "" "";
    }

    # Preflight OPTIONS không tiêu thụ quota API thông thường.
    map $request_method $api_rate_key {
        default $binary_remote_addr;
        OPTIONS "";
    }

    limit_req_zone $api_rate_key zone=api_per_ip:10m rate=1r/s;
    limit_req_status 429;
    limit_req_log_level warn;

    # $limit_req_status cần Nginx 1.17.6 trở lên.
    log_format api_lab escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"origin":"$http_origin",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"upstream_status":"$upstream_status",'
        '"upstream_addr":"$upstream_addr",'
        '"request_time":"$request_time"}';

    upstream api_backend {
        server 127.0.0.1:19094;
    }

    server {
        listen 127.0.0.1:18094;
        server_name api.lab.test;

        access_log /tmp/nginx-cors-lab/logs/access.json api_lab;

        location /api/ {
            # Giới hạn một request/giây, cho phép burst hai request tức thời.
            limit_req zone=api_per_ip burst=2 nodelay;

            auth_basic "API Lab";
            auth_basic_user_file /tmp/nginx-cors-lab/htpasswd;

            # Header CORS áp dụng cả response 401, 429 và 5xx.
            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Credentials $cors_allow_credentials always;
            add_header Access-Control-Allow-Methods "GET, POST, OPTIONS" always;
            add_header Access-Control-Allow-Headers "Authorization, Content-Type, X-Request-ID" always;
            add_header Access-Control-Expose-Headers "X-Request-ID" always;
            add_header Access-Control-Max-Age 600 always;
            add_header Vary "Origin, Access-Control-Request-Method, Access-Control-Request-Headers" always;

            # Chỉ trả preflight; không đặt add_header bên trong if.
            if ($request_method = OPTIONS) {
                return 204;
            }

            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            # Nginx đã xác thực Basic Auth; backend lab không cần nhận password.
            proxy_set_header Authorization "";
        }

        location / {
            return 404;
        }
    }
}
```

### 6.2. Đọc các phần cấu hình quan trọng

**Allowlist CORS**

`map` chỉ cho phép:

- `http://app.lab.test:3000`
- `https://admin.lab.test`

Các origin khác làm `$cors_allow_origin` rỗng. Nginx không gửi `Access-Control-Allow-Origin` cho response đó. Không phản chiếu mọi giá trị `Origin` do client gửi.

**Credentials**

`Access-Control-Allow-Credentials` chỉ có giá trị `true` khi origin đã được map vào allowlist. Không kết hợp credentials với wildcard origin.

**Rate limit**

`limit_req_zone` dùng `$binary_remote_addr` làm key. Lab bind trực tiếp loopback nên tất cả curl chạy từ máy này cùng dùng địa chỉ client loopback. Trong production sau load balancer, cần cấu hình Real IP module và trust list chính xác trước khi giới hạn theo IP.

**Bỏ qua OPTIONS**

Map tạo key rỗng cho OPTIONS. Ngoài ra, khối `if` chỉ có `return 204` được xử lý ở rewrite phase trước preaccess/access. Do đó preflight không tiêu thụ quota và không bị Basic Auth challenge.

**Basic Auth**

Request khác OPTIONS phải qua Basic Auth. Nginx xóa header Authorization trước khi proxy tới backend vì lab chỉ dùng Nginx để xác thực.

**CORS response headers**

Các directive `add_header` đặt cùng một location và có `always` để chúng vẫn được thêm vào response 401/429. Nếu thêm location con có `add_header` riêng, cần khai báo lại đầy đủ header CORS ở location con theo quy tắc kế thừa mặc định.

### 6.3. Kiểm tra và khởi động

Kiểm tra cấu hình:

```bash
nginx -t -c /tmp/nginx-cors-lab/nginx.conf
```

Nếu thành công, khởi động:

```bash
nginx -c /tmp/nginx-cors-lab/nginx.conf
```

Kiểm tra hai listener:

```bash
ss -ltnp | grep -E '18094|19094'
```

Kết quả mong đợi:

- Nginx nghe 127.0.0.1:18094.
- Python backend nghe 127.0.0.1:19094.

Nếu Nginx không khởi động, xem:

```bash
tail -n 50 /tmp/nginx-cors-lab/logs/error.log
```

Lab dùng PID file riêng để không điều khiển nhầm Nginx instance khác.

## 7. Kiểm thử xác thực

Đặt biến URL để các lệnh curl luôn gửi Host api.lab.test:

```bash
API_URL='http://api.lab.test:18094/api/items'
```

Các lệnh dưới đây dùng `--resolve` để ánh xạ api.lab.test về loopback chỉ trong lần gọi curl.

### 7.1. Request không có credentials

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -H 'Origin: http://app.lab.test:3000' \
  "$API_URL"
```

Kết quả mong đợi:

- HTTP 401 Unauthorized.
- Có header `WWW-Authenticate: Basic realm="API Lab"`.
- Có `Access-Control-Allow-Origin: http://app.lab.test:3000`.
- Không có response từ Python backend.

Header CORS được thêm cả trên 401 nhờ tham số `always`. Browser từ origin hợp lệ có thể đọc response lỗi để frontend xử lý trạng thái đăng nhập.

### 7.2. Request có username/password hợp lệ

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser \
  -H 'Origin: http://app.lab.test:3000' \
  "$API_URL"
```

Curl sẽ hỏi password tương tác. Kết quả mong đợi:

- HTTP 200 OK.
- JSON có `"backend": "python-lab"`.
- JSON có method GET và path /api/items.
- Response có `X-Request-ID`.
- Có `Access-Control-Allow-Origin` khớp origin được phép.
- Terminal Python ghi nhận GET /api/items.

Không đưa password trực tiếp vào command line hoặc lưu nó trong shell history.

### 7.3. Kiểm thử password sai

Thử một password sai trong môi trường lab:

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser:wrong-lab-password \
  -H 'Origin: http://app.lab.test:3000' \
  "$API_URL"
```

Kết quả phải là 401. Backend không nhận request. Trong môi trường thật, không dùng cách truyền password trong command line này vì nó có thể xuất hiện trong process list hoặc shell history; chỉ dùng để minh họa một lần trong lab cô lập.

## 8. Kiểm thử CORS preflight và allowlist

### 8.1. Preflight từ origin được phép

Gửi OPTIONS không kèm username/password:

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: http://app.lab.test:3000' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  "$API_URL"
```

Kết quả mong đợi:

- HTTP 204 No Content.
- `Access-Control-Allow-Origin` là `http://app.lab.test:3000`.
- `Access-Control-Allow-Credentials` là `true`.
- Allow Methods có GET, POST và OPTIONS.
- Allow Headers có Authorization, Content-Type và X-Request-ID.
- Có `Access-Control-Max-Age: 600`.
- Không có 401 và request không tới Python backend.

Preflight không cần credentials. Response 204 xác nhận Nginx đã xử lý OPTIONS ở lớp edge.

### 8.2. Preflight từ origin không được phép

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  "$API_URL"
```

Nginx vẫn có thể trả 204 vì lab xử lý mọi OPTIONS tại location. Tuy nhiên response không có `Access-Control-Allow-Origin` và không có `Access-Control-Allow-Credentials`. Browser không cho JavaScript ở origin đó đọc response.

Đây là điểm cần phân biệt: curl vẫn thấy 204 vì curl không thực thi CORS. CORS không phải cơ chế từ chối kết nối ở tầng HTTP.

### 8.3. Request thực tế từ origin không được phép

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser \
  -H 'Origin: https://evil.example' \
  "$API_URL"
```

Sau khi nhập password đúng, curl có thể nhận 200 từ backend nhưng response không có `Access-Control-Allow-Origin`. Browser không cho JavaScript ở origin lạ đọc nội dung.

Nếu cần từ chối request theo Origin ở server, phải thêm một chính sách kiểm tra riêng. Không nhầm việc browser không chia sẻ response với việc server không xử lý request.

### 8.4. Kiểm tra origin thứ hai

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: https://admin.lab.test' \
  -H 'Access-Control-Request-Method: GET' \
  "$API_URL"
```

Origin admin được allowlist nên response có `Access-Control-Allow-Origin: https://admin.lab.test`.

### 8.5. Kiểm tra Origin khác scheme hoặc port

Các origin sau không giống nhau:

- `http://app.lab.test:3000` — được phép.
- `https://app.lab.test:3000` — không được phép trong cấu hình hiện tại.
- `http://app.lab.test:4000` — không được phép.
- `https://admin.lab.test` — được phép.

Origin phải khớp đầy đủ scheme, host và port trong allowlist.

## 9. Kiểm thử POST và header Authorization

### 9.1. Gửi POST JSON với Basic Auth

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -u labuser \
  -H 'Origin: http://app.lab.test:3000' \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: lab-client-001' \
  -d '{"action":"create","item":"demo"}' \
  "$API_URL"
```

Curl hỏi password tương tác. Kết quả mong đợi là 200 và backend nhận POST. Nginx tạo request ID riêng bằng `$request_id`, đặt lại header `X-Request-ID` trước khi proxy; backend phản hồi lại ID đó để client kiểm tra.

### 9.2. Vì sao POST JSON cần preflight trong browser?

Content-Type application/json không thuộc nhóm CORS-safelisted content type. Header Authorization cũng không phải safelisted request header. Browser thường gửi OPTIONS preflight trước request POST thật.

Trong lab, OPTIONS được trả 204 không cần auth. Sau đó browser mới gửi POST có Basic Auth nếu preflight thành công và credentials policy cho phép.

### 9.3. Xác minh credentials không bị chuyển tới backend

Trong location, Nginx có:

```nginx
proxy_set_header Authorization "";
```

Directive này ngăn Nginx gửi header Authorization lên Python backend. Backend lab không cần password vì Nginx đã xác thực ở edge.

Nếu backend cần tự xác thực token, không xóa header đó; hãy thiết kế rõ thành phần chịu trách nhiệm xác thực và bảo vệ đường truyền giữa Nginx với backend. Không để hai lớp cùng xác thực theo hai bộ thông tin khác nhau mà không có hợp đồng rõ ràng.

## 10. Kiểm thử giới hạn lưu lượng

### 10.1. Cấu hình quota của lab

Lab dùng:

```nginx
limit_req_zone $api_rate_key zone=api_per_ip:10m rate=1r/s;

location /api/ {
    limit_req zone=api_per_ip burst=2 nodelay;
}
```

Ý nghĩa:

- Key là `$binary_remote_addr` với request thông thường.
- Tốc độ trung bình là 1 request/giây cho mỗi IP.
- `burst=2` cho phép hai request vượt nhịp trong một đợt.
- `nodelay` chuyển các request trong burst ngay lập tức.
- Request vượt burst bị từ chối.
- `limit_req_status 429` khiến request bị từ chối nhận 429.

Trong lab mọi request curl đi từ cùng một máy và cùng loopback source nên dùng chung một key.

### 10.2. Gửi một đợt request nhanh

Chờ bucket hồi phục:

```bash
sleep 3
```

Tạo file netrc tạm để curl có thể lặp request mà không đặt password trong command line:

```bash
read -r -s -p 'Nhap password labuser: ' LAB_PASS
printf '\n'
printf 'machine api.lab.test login labuser password %s\n' "$LAB_PASS" \
  > /tmp/nginx-cors-lab/netrc
chmod 600 /tmp/nginx-cors-lab/netrc
unset LAB_PASS
```

Gửi mười request liên tiếp:

```bash
for i in $(seq 1 10); do
    curl -sS --netrc-file /tmp/nginx-cors-lab/netrc \
      --resolve api.lab.test:18094:127.0.0.1 \
      -H 'Origin: http://app.lab.test:3000' \
      -o /dev/null -w '%{http_code}\n' \
      "$API_URL"
done
```

Kết quả mong đợi có cả 200 và 429. Với bucket đã hồi phục và burst bằng 2, một đợt request đủ nhanh thường có tối đa một request theo nhịp và hai request burst được chuyển tiếp ngay; các request vượt phần này bị từ chối. Kết quả cụ thể phụ thuộc thời điểm request đến và thời gian xử lý.

Xóa file credentials tạm sau khi thử:

```bash
rm -f /tmp/nginx-cors-lab/netrc
```

### 10.3. Xác minh OPTIONS không tiêu thụ quota

Gửi nhiều preflight liên tiếp:

```bash
for i in $(seq 1 10); do
    curl -sS --resolve api.lab.test:18094:127.0.0.1 \
      -X OPTIONS \
      -H 'Origin: http://app.lab.test:3000' \
      -H 'Access-Control-Request-Method: POST' \
      -o /dev/null -w '%{http_code}\n' \
      "$API_URL"
done
```

Các request OPTIONS phải nhận 204. Map đã đặt key rỗng cho OPTIONS nên chúng không tiêu thụ quota của API.

### 10.4. Thử bỏ qua Basic Auth bằng OPTIONS

Gửi OPTIONS không credentials:

```bash
curl -i --resolve api.lab.test:18094:127.0.0.1 \
  -X OPTIONS \
  -H 'Origin: http://app.lab.test:3000' \
  -H 'Access-Control-Request-Method: POST' \
  "$API_URL"
```

Kết quả vẫn là 204. Gửi GET không credentials sẽ nhận 401. Hai kết quả khác nhau chứng minh preflight được xử lý trước xác thực, còn request thực tế vẫn cần Basic Auth.

### 10.5. Đổi status limiter để so sánh

Trong lab, `limit_req_status 429` đã được khai báo trong context http. Nếu bỏ directive này, status mặc định của limit_req là 503.

Không nên đổi status chỉ để che nguyên nhân. Chọn 429 khi muốn biểu đạt client đã vượt quota; giữ 503 nếu chính sách đang bảo vệ năng lực dịch vụ và API contract quy định như vậy.

## 11. Quan sát access log và error log

### 11.1. Access log

Lab ghi các trường:

| Biến | Ý nghĩa |
| --- | --- |
| `$request_id` | ID request do Nginx tạo |
| `$remote_addr` | Địa chỉ client mà Nginx sử dụng |
| `$request_method` | GET, POST hoặc OPTIONS |
| `$uri` | URI không kèm query string |
| `$http_origin` | Origin request gửi tới |
| `$status` | HTTP status cuối cùng |
| `$limit_req_status` | PASSED hoặc REJECTED và các trạng thái liên quan |
| `$upstream_status` | Status backend nếu request đã tới upstream |
| `$upstream_addr` | Địa chỉ upstream |
| `$request_time` | Thời gian xử lý request |

Xem log:

```bash
tail -n 50 /tmp/nginx-cors-lab/logs/access.json
```

Các tình huống thường gặp:

| Tình huống | $status | $limit_req_status | $upstream_status |
| --- | --- | --- | --- |
| GET thiếu password | 401 | Thường PASSED | - |
| OPTIONS preflight | 204 | Không tiêu thụ key; trạng thái phụ thuộc phiên bản/module | - |
| GET hợp lệ | 200 | PASSED | 200 |
| Vượt rate limit | 429 | REJECTED | - |
| Backend trả lỗi | 4xx/5xx từ backend | PASSED | Status backend |

`$limit_req_status` có từ Nginx 1.17.6. Nếu phiên bản cũ hơn, bỏ trường này khỏi log_format và dựa vào error log để nhận diện limiter.

### 11.2. Error log của limit_req

Khi từ chối request, error log thường có thông điệp dạng:

```text
limiting requests, excess: 1.000 by zone "api_per_ip", client: 127.0.0.1, server: api.lab.test, request: "GET /api/items HTTP/1.1"
```

Thông điệp này xác nhận Nginx limiter đã từ chối request. Kiểm tra zone name, client IP và rate/burst.

### 11.3. Phân biệt Nginx từ chối với backend trả lỗi

- 401 không có upstream status thường là Basic Auth của Nginx từ chối trước proxy.
- 429 cùng `$limit_req_status=REJECTED` và upstream status rỗng là Nginx rate limiter từ chối.
- 429 với limiter PASSED và upstream status 429 thường là backend trả 429.
- 5xx với upstream status tương ứng thường đến từ backend hoặc tầng upstream.
- Nếu upstream status rỗng nhưng status là 5xx, kiểm tra error log và các module Nginx trước khi kết luận.

Không chỉ nhìn status. Đối chiếu access log, error log và terminal backend.

## 12. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| GET luôn trả 401 | Thiếu credentials, password sai hoặc file hash không đọc được | Kiểm tra htpasswd và error log |
| htpasswd tạo user nhưng Nginx báo lỗi password file | Quyền file hoặc định dạng hash không được hỗ trợ | Dùng htpasswd -m, chmod và kiểm tra đường dẫn |
| OPTIONS trả 401 | Preflight chưa được return trước access phase hoặc auth đặt ở context khác | Kiểm tra location và điều kiện OPTIONS |
| OPTIONS trả 429 | OPTIONS vẫn có key limiter hoặc request đi vào location khác | Kiểm tra map và location được chọn |
| Browser báo thiếu Access-Control-Allow-Origin | Origin không nằm trong allowlist hoặc header không được thêm vào status lỗi | Kiểm tra map và add_header always |
| Origin lạ vẫn curl nhận 200 | CORS do browser thực thi, curl không chặn response | Kiểm tra response không có ACAO; không coi CORS là auth |
| Browser báo wildcard không hỗ trợ credentials | Dùng ACAO * cùng credentials | Trả explicit origin từ allowlist |
| Browser không gửi request POST sau OPTIONS | Allow-Methods/Allow-Headers không bao gồm method/header cần dùng | Đối chiếu Access-Control-Request-Method/Headers |
| Browser không đọc được X-Request-ID | Thiếu Access-Control-Expose-Headers | Thêm header vào allowlist expose |
| Có hai Access-Control-Allow-Origin | Nginx và backend cùng thêm CORS header | Chỉ để một tầng chịu trách nhiệm CORS |
| Request bình thường nhận 429 liên tục | Rate quá thấp, burst nhỏ hoặc mọi user bị gom chung IP | Kiểm tra key, Real IP, rate và burst |
| 429 không xuất hiện dù traffic dồn | Rate zone chưa được gắn vào location hoặc key rỗng | Kiểm tra nginx -T và map key |
| Nginx báo unknown directive limit_req | Module limit_req không có trong build | Kiểm tra nginx -V/package |
| Backend vẫn thấy Authorization | Chưa xóa header trong proxy_set_header | Dùng proxy_set_header Authorization "" nếu backend không cần |
| Nginx không kết nối được backend | Python backend chưa chạy hoặc sai port | Kiểm tra 127.0.0.1:19094 và error log |
| Access log không có limiter status | Nginx cũ hơn 1.17.6 | Dựa vào error log hoặc nâng cấp có kiểm thử |

## 13. Đưa cấu hình vào production

Lab chỉ dùng HTTP trên loopback. Khi triển khai thật:

1. Dùng HTTPS cho client tới Nginx; Basic Auth không an toàn trên HTTP không mã hóa.
2. Cân nhắc dùng OIDC/JWT hoặc authentication gateway nếu API cần quản lý danh tính và phân quyền chi tiết.
3. Lưu password file ngoài web root, giới hạn quyền đọc và có quy trình rotate credentials.
4. Không dùng một password dùng chung cho nhiều người hoặc dịch vụ.
5. Chỉ cho phép origin frontend cụ thể; không phản chiếu Origin tùy ý.
6. Nếu cho phép credentials, không dùng wildcard cho allow-origin, allow-methods hoặc allow-headers.
7. Giữ `Vary: Origin` khi response phụ thuộc Origin.
8. Thiết kế CSRF protection riêng nếu dùng cookie/session.
9. Đặt rate limit key theo client IP đã xác minh; nếu đứng sau load balancer, cấu hình Real IP module với CIDR tin cậy.
10. Nhớ rằng shared memory zone của limit_req chia sẻ giữa worker trong một Nginx instance, không tự đồng bộ giữa nhiều máy/replica.
11. Hiệu chỉnh rate và burst theo traffic thực, latency budget và năng lực backend.
12. Theo dõi 401, 429, upstream 4xx/5xx và error log để phát hiện lỗi hoặc credential stuffing.
13. Không log password, Authorization header hoặc token.
14. Kiểm tra add_header inheritance khi thêm location con hoặc include cấu hình khác.
15. Chạy nginx -t trước reload và giữ phương án rollback.

## 14. Bài tập tự đánh giá

### Bài tập A — GET không password

Client gọi GET /api/items không có Authorization và nhận 401. Request có tới Python backend không?

**Đáp án:** Không. Basic Auth của Nginx từ chối ở access phase trước khi proxy_pass được thực hiện.

### Bài tập B — Preflight không password

Browser gửi OPTIONS có Origin và Access-Control-Request-Method nhưng không có credentials. Vì sao lab trả 204 thay vì 401?

**Đáp án:** Khối if chỉ chứa return 204 được xử lý ở rewrite phase trước access phase. Preflight được trả tại Nginx trước Basic Auth.

### Bài tập C — Origin không được phép

Curl gửi Origin https://evil.example và nhận 204. Điều đó có nghĩa browser được phép đọc response không?

**Đáp án:** Không. Response không có Access-Control-Allow-Origin nên browser không chia sẻ response với JavaScript ở origin đó. Curl không thực thi CORS nên vẫn hiển thị 204.

### Bài tập D — Credentials và wildcard

Vì sao không thể dùng Access-Control-Allow-Origin: * khi Access-Control-Allow-Credentials là true?

**Đáp án:** CORS protocol không cho phép wildcard origin với credentialed request. Server phải trả về một origin cụ thể được allowlist.

### Bài tập E — POST JSON

Browser gửi POST với Content-Type application/json và Authorization. Vì sao có OPTIONS trước POST?

**Đáp án:** Content-Type này và Authorization khiến request cần preflight. Browser kiểm tra server có cho phép method và header trước khi gửi POST thực tế.

### Bài tập F — 429 do limiter hay backend?

Access log có status 429, limit_req_status REJECTED và upstream_status là dấu gạch ngang. Nguồn từ chối ở đâu?

**Đáp án:** Nginx rate limiter từ chối request trước khi proxy tới backend.

### Bài tập G — Quota sai sau load balancer

Nhiều người dùng bị giới hạn chung theo một IP. Nguyên nhân có thể là gì?

**Đáp án:** Nginx đang dùng địa chỉ load balancer làm key. Cần cấu hình Real IP module với trust list chính xác trước khi dùng $binary_remote_addr.

### Bài tập H — Backend thấy password

Nginx đã xác thực Basic Auth nhưng Python backend vẫn nhận header Authorization. Cần làm gì nếu backend không cần credentials?

**Đáp án:** Xóa header khi proxy bằng proxy_set_header Authorization ""; và bảo đảm backend không phụ thuộc vào header đó.

## 15. Checklist hoàn thành lab

- [ ] Đã tạo password file bằng htpasswd và không lưu plaintext.
- [ ] Nginx đọc được file password.
- [ ] Python backend chỉ bind loopback.
- [ ] Nginx nghe trên port lab và proxy tới đúng backend.
- [ ] GET không credentials nhận 401.
- [ ] GET có credentials hợp lệ nhận 200.
- [ ] Backend không nhận request bị Basic Auth từ chối.
- [ ] OPTIONS preflight không cần credentials và nhận 204.
- [ ] Origin được allowlist nhận Access-Control-Allow-Origin tương ứng.
- [ ] Origin không được phép không nhận Access-Control-Allow-Origin.
- [ ] Không dùng wildcard origin cùng credentials.
- [ ] Access-Control-Allow-Methods và Allow-Headers phù hợp request.
- [ ] Vary có Origin khi response phụ thuộc Origin.
- [ ] POST JSON được kiểm tra qua preflight và Basic Auth.
- [ ] Authorization bị xóa trước backend nếu backend không cần.
- [ ] Rate limiter dùng key ổn định và rate/burst đã kiểm thử.
- [ ] OPTIONS không tiêu thụ quota API thông thường.
- [ ] Request vượt quota nhận 429.
- [ ] Log phân biệt limiter rejection với upstream response.
- [ ] Đã kiểm tra add_header always trên 401 và 429.
- [ ] Đã kiểm tra nginx -t trước reload.
- [ ] Đã dừng Nginx và Python backend sau lab.
- [ ] Đã xóa password/netrc tạm và thư mục lab sau khi xác nhận process dừng.

## 16. Dừng và dọn lab

Dừng Nginx bằng graceful quit:

```bash
nginx -c /tmp/nginx-cors-lab/nginx.conf -s quit
```

Dừng Python backend bằng Ctrl+C tại terminal đang chạy backend.

Xác nhận listener không còn:

```bash
ss -ltnp | grep -E '18094|19094'
test ! -f /tmp/nginx-cors-lab/nginx.pid
```

Sau khi chắc chắn cả hai process đã dừng và không còn cần log/password file, xóa đúng thư mục lab:

```bash
rm -rf /tmp/nginx-cors-lab
```

Kiểm tra đường dẫn trước khi chạy lệnh xóa. Không dùng lệnh này cho thư mục khác.

## 17. Tài liệu tham khảo

- [NGINX ngx_http_auth_basic_module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html) — cấu hình Basic Auth, password file và các định dạng hash được hỗ trợ.
- [NGINX ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — add_header, always và quy tắc kế thừa response headers.
- [NGINX ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) — leaky bucket, key, burst, nodelay, status và embedded variables.
- [NGINX ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html) — thứ tự xử lý rewrite, if và return.
- [MDN: Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — preflight, credentials và các CORS response headers.
- [MDN: Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin) — allowlist origin, wildcard và Vary.
- [MDN: Preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request) — cấu trúc OPTIONS preflight.

---

### Ghi nhớ

Basic Auth kiểm tra danh tính bằng password hash; CORS quyết định browser có chia sẻ response cho JavaScript ở origin khác hay không; limit_req kiểm soát tốc độ request theo key. Ba cơ chế giải quyết ba vấn đề khác nhau.

Preflight OPTIONS thường không mang credentials. Nginx cần trả lời OPTIONS trước Basic Auth và chỉ cho phép origin, method, header đã khai báo. Với credentialed CORS, trả origin cụ thể thay vì wildcard. Rate limit nên dùng client IP đã xác minh, có burst phù hợp và được kiểm chứng bằng access/error log để phân biệt 429 do Nginx với response từ backend.
