# Chạy Nginx trong container và vai trò của chế độ `daemon off`

## 1. Bối cảnh và mục tiêu

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành như web server và reverse proxy, với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Khi chuyển Nginx từ một máy chủ Linux truyền thống sang container, ngoài cấu hình HTTP còn phải hiểu **vòng đời tiến trình chính**, **PID 1**, **tín hiệu dừng**, **cổng mạng**, **log** và **filesystem**.

Trọng tâm của bài: vì sao image Nginx thường khởi động bằng lệnh:

```bash
nginx -g 'daemon off;'
```

Kết thúc bài học, người học có thể giải thích chính xác `daemon off`, chạy Nginx bằng Docker, nối Nginx tới một backend container qua Compose, kiểm tra tiến trình và xử lý những lỗi triển khai cơ bản.

Các ví dụ dùng Docker Engine/Desktop và image `nginx:stable-alpine`. Đây là tag dùng cho học tập; khi triển khai sản xuất cần chọn và kiểm soát phiên bản/digest phù hợp với chính sách của tổ chức.

## 2. Nginx chạy nền trên máy truyền thống như thế nào?

Với cách cài đặt Nginx trực tiếp trên Linux, daemon mode mặc định của Nginx là `on`. Khi chạy lệnh `nginx`, Nginx thường tách khỏi terminal để chạy nền. Hệ thống dịch vụ như `systemd` có thể chịu trách nhiệm quản lý và giám sát vòng đời dịch vụ.

```text
Terminal / service manager
          |
          +--- chạy lệnh nginx
                        |
                        +--- Nginx master chạy nền
                                  |
                                  +--- worker 1
                                  +--- worker 2
                                  +--- ...
          |
          +--- lệnh khởi động có thể kết thúc
               trong khi master vẫn chạy
```

Container runtime lại thường xác định trạng thái của container dựa trên **tiến trình chính** mà nó khởi chạy. Nếu lệnh chạy Nginx tự tách thành daemon và tiến trình lệnh ban đầu kết thúc, container có thể chuyển sang trạng thái `exited`, kéo theo việc các tiến trình trong container bị kết thúc.

Vì vậy, cách khởi động phù hợp với container là giữ Nginx ở **foreground**, tức tiến trình Nginx chính không tự daemonize.

## 3. `daemon off` làm gì và không làm gì?

Lệnh:

```bash
nginx -g 'daemon off;'
```

gồm ba phần:

| Thành phần | Tác dụng |
| --- | --- |
| `nginx` | Khởi chạy chương trình Nginx |
| `-g` | Truyền directive cấu hình ở phạm vi toàn cục qua dòng lệnh |
| `daemon off;` | Ngăn Nginx tự tách vào chế độ daemon chạy nền |

Dấu chấm phẩy cuối directive là một phần cú pháp cấu hình Nginx. `daemon` là directive thuộc ngữ cảnh **main**, không đặt trong từng `server` hoặc `location`.

Khi `daemon off`, master vẫn tồn tại và có thể khởi tạo các worker theo `worker_processes`. Nó không tắt cơ chế master–worker, không vô hiệu hóa reverse proxy, cache, WebSocket hoặc TLS và không làm Nginx chỉ còn một luồng.

```mermaid
flowchart TB
  D["Container runtime<br/>theo dõi tiến trình chính"]
  M["Nginx master<br/>foreground"]
  W1["Worker 1<br/>nhận request"]
  W2["Worker 2<br/>nhận request"]
  H["Helper processes nếu có<br/>cache manager / loader"]
  D --> M
  M --> W1
  M --> W2
  M --> H
```

**Ba lựa chọn rất dễ nhầm:**

| Cơ chế | Ai điều khiển? | Ý nghĩa |
| --- | --- | --- |
| `daemon off` | Nginx | Nginx không tự chạy nền |
| `docker run -d` | Docker CLI | Container chạy detached, terminal của người dùng được trả lại |
| `master_process off` | Nginx | Thay đổi kiến trúc master–worker, chủ yếu phục vụ gỡ lỗi/phát triển |

`docker run -d` **không yêu cầu** `daemon on`. Docker có thể detached khỏi terminal của người dùng trong khi Nginx vẫn chạy foreground **bên trong container**.

Không dùng `master_process off` để thay thế `daemon off`: đó là thay đổi mô hình xử lý tiến trình, không phải cơ chế cần thiết để giữ container hoạt động.

## 4. PID 1 và lý do `exec` quan trọng

Trong Linux container, tiến trình đầu tiên bên trong PID namespace thường mang **PID 1**. Container runtime dùng tiến trình chính để xác định khi nào container kết thúc và nơi nhận các tín hiệu vòng đời. Tiến trình PID 1 còn có trách nhiệm đặc thù về xử lý tín hiệu và thu hồi các tiến trình con (reaping).

Image Nginx chính thức hiện đại thường dùng một entrypoint script để thực hiện bước chuẩn bị, sau đó chuyển quyền thực thi cho Nginx. Command điển hình là:

```dockerfile
CMD ["nginx", "-g", "daemon off;"]
```

Sơ đồ khởi động:

```text
docker run nginx:stable-alpine
        |
        v
ENTRYPOINT /docker-entrypoint.sh
        |
        | chuẩn bị môi trường nếu được cấu hình
        v
exec nginx -g 'daemon off;'
        |
        v
Nginx master (tiến trình chính / PID 1)
        |
        +--- worker processes
```

`exec` làm shell **được thay thế** bởi tiến trình Nginx. Khi đó tín hiệu từ runtime có thể tới Nginx master trực tiếp và mã thoát mà runtime quan sát phản ánh tiến trình Nginx.

So sánh hai wrapper script:

```sh
#!/bin/sh
# Không bảo đảm Nginx thay thế shell:
nginx -g 'daemon off;'
```

```sh
#!/bin/sh
# Chuyển quyền thực thi, không giữ shell làm tầng phía trước:
exec nginx -g 'daemon off;'
```

Trong ví dụ đầu, tùy shell và cách khởi chạy, shell có thể đứng trước Nginx, làm việc nhận/chuyển tiếp tín hiệu phức tạp hơn. **`daemon off` không tự bảo đảm Nginx là PID 1** nếu còn wrapper hoặc supervisor khác.

Có thể kiểm tra metadata của image đã tải:

```bash
docker image inspect nginx:stable-alpine \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'
```

Lệnh này hiển thị `ENTRYPOINT`/`CMD` của image cụ thể mà Docker đang dùng; không nên suy diễn rằng mọi image mang tên Nginx trên thị trường đều khai báo giống nhau.

## 5. Thực hành 1: chạy web server Nginx trong container

### Bước 1 — Kiểm tra Docker

```bash
docker version
docker info
```

Máy thực hành cần có Docker CLI giao tiếp được với Docker Engine/Desktop. Nếu `docker info` báo lỗi kết nối hoặc quyền truy cập daemon, cần xử lý môi trường trước khi chạy container.

### Bước 2 — Tải image và chạy

```bash
docker pull nginx:stable-alpine

docker run -d \
  --name nginx-demo \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine
```

Giải thích:

- `-d`: Docker detached, lệnh trả quyền điều khiển về terminal.
- `--name nginx-demo`: tên container để dễ kiểm tra.
- `-p 127.0.0.1:8080:80`: publish cổng TCP 8080 trên **loopback của host** đến cổng TCP 80 trong container; mục đích là thử nghiệm local, hạn chế truy cập từ máy khác.
- `nginx:stable-alpine`: image chứa Nginx và command mặc định phù hợp với container.

Khi dùng image đã có command `nginx -g 'daemon off;'`, không cần lặp lại lệnh này trong `docker run`. Có thể kiểm tra bằng `docker image inspect` ở phần trước.

### Bước 3 — Quan sát HTTP, tiến trình và log

```bash
docker ps --filter name=nginx-demo
curl -i http://127.0.0.1:8080/
docker top nginx-demo
docker logs --tail 50 nginx-demo
```

Kỳ vọng `curl` trả về HTTP `200` với trang mặc định của Nginx. `docker top` cho thấy các tiến trình trong container, thường gồm Nginx master và worker. Với image chuẩn chuyển quyền thực thi bằng `exec`, Nginx master trở thành tiến trình chính.

Có thể xem runtime đánh giá trạng thái gì:

```bash
docker inspect nginx-demo \
  --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}'
```

Trạng thái `running` nói rằng tiến trình chính còn sống. Điều đó **chưa chứng minh ứng dụng HTTP hoặc backend khỏe mạnh**; phải kiểm tra endpoint riêng.

### Bước 4 — Dừng và dọn lab

```bash
docker stop nginx-demo
docker rm nginx-demo
```

`docker stop` gửi tín hiệu theo cấu hình dừng và chờ một khoảng grace; sau đó runtime có thể buộc kết thúc tiến trình nếu chưa thoát. `docker rm` xóa container đã dừng, không xóa image đã tải.

## 6. Nếu quên `daemon off`, chuyện gì có thể xảy ra?

Giả sử một Dockerfile tự xây dựng ghi đè command của image:

```dockerfile
FROM nginx:stable-alpine
CMD ["nginx"]
```

Khi command không bật `daemon off`, Nginx có thể dùng chế độ daemon mặc định. Tiến trình command ban đầu thoát sau khi sinh tiến trình nền, khiến container runtime thấy tiến trình chính kết thúc và đưa container về `exited`.

Đây là lỗi thường được mô tả là **“Nginx container chạy rồi tắt ngay”**. Hướng khắc phục cho image tùy biến là:

```dockerfile
CMD ["nginx", "-g", "daemon off;"]
```

Đồng thời phải bảo đảm `ENTRYPOINT` hoặc wrapper cuối cùng dùng `exec` đúng cách.

**Không phải mọi trường hợp thoát ngay đều do chế độ daemon.** Lỗi cú pháp cấu hình, cổng bị chiếm, file TLS không tồn tại, lỗi quyền đọc/ghi, entrypoint thất bại và các lỗi runtime đều có thể khiến Nginx dừng. Cần xem:

```bash
docker ps -a
docker inspect nginx-demo \
  --format '{{.State.Status}} {{.State.ExitCode}}'
docker logs nginx-demo
```

Lệnh kiểm tra giả định container có tên tương ứng và vẫn còn tồn tại; nếu đã bị xóa hoặc được đặt tên khác, phải thay tên cho phù hợp.

## 7. Cấu hình Nginx bằng bind mount

Cài đặt Nginx trong container không bắt buộc chỉnh `nginx.conf` bên trong container đang chạy. Cách thực hành phổ biến là quản lý cấu hình ở host và gắn vào image như một file chỉ đọc.

Ở nhiều image Nginx chính thức, cấu hình chính tại `/etc/nginx/nginx.conf` có include `/etc/nginx/conf.d/*.conf`. Nên kiểm tra đường dẫn thực tế bằng `nginx -T` với image đang dùng.

Tạo file `default.conf` trên máy host:

```nginx
server {
    listen 80;
    server_name _;

    location / {
        default_type text/plain;
        return 200 "Nginx dang chay trong container\n";
    }
}
```

Sau đó chạy trong thư mục có `default.conf`, với shell Bash trên Linux/macOS:

```bash
docker run -d \
  --name nginx-configured \
  -p 127.0.0.1:8080:80 \
  --mount type=bind,source="$(pwd)/default.conf",target=/etc/nginx/conf.d/default.conf,readonly \
  nginx:stable-alpine
```

Với PowerShell trên Windows, cung cấp đường dẫn file nguồn tuyệt đối theo cú pháp Windows/PowerShell thay cho biểu thức `$(pwd)` của Bash. File nguồn phải tồn tại và được Docker Desktop chia sẻ/truy cập được. Không sử dụng đồng thời hai container cùng publish host `127.0.0.1:8080`; hãy dừng container lab cũ trước khi chạy ví dụ mới.

Kiểm tra và reload:

```bash
docker exec nginx-configured nginx -t
docker exec nginx-configured nginx -T
docker exec nginx-configured nginx -s reload
curl -i http://127.0.0.1:8080/
```

- `nginx -t`: xác nhận cú pháp và những tài nguyên thiết yếu có thể truy cập.
- `nginx -T`: in toàn bộ cấu hình hiệu lực; lưu ý nội dung in ra có thể chứa dữ liệu nội bộ.
- `nginx -s reload`: yêu cầu master đọc lại cấu hình hợp lệ và điều phối worker cũ/mới.
- Reload Nginx không đồng nghĩa container bị tạo lại.

Nếu sửa file đã bind mount trên host mà reload không có tác dụng, kiểm tra file đang được container nhìn thấy bằng `nginx -T`. Một số editor lưu file bằng thao tác thay inode, khiến bind mount của **một file** vẫn trỏ tới inode cũ; khi đó có thể cần recreate container hoặc mount cả thư mục.

Khi xong:

```bash
docker stop nginx-configured
docker rm nginx-configured
```

## 8. Thực hành 2: Nginx reverse proxy tới backend container khác

Trong kiến trúc Nginx làm reverse proxy, một điểm quan trọng là **`127.0.0.1` trong container Nginx chỉ trỏ tới chính container ấy**, không phải backend container hoặc host. Mỗi container thông thường có network namespace riêng.

Với Docker Compose, các service chung một network mặc định có thể gọi nhau bằng **tên service** do DNS của Docker cung cấp. Ta dùng hai container Nginx: một làm `proxy`, một đóng vai `backend` phục vụ trang mặc định.

Tạo cấu trúc:

```text
nginx-compose-lab/
├── compose.yaml
└── default.conf
```

Nội dung `compose.yaml`:

```yaml
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - backend
    stop_signal: SIGQUIT
    stop_grace_period: 30s

  backend:
    image: nginx:stable-alpine
    expose:
      - "80"
```

Nội dung `default.conf` của service `proxy`:

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://backend:80;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Backend sử dụng trang mặc định của image Nginx. Service `proxy` nhận request tại cổng container 80 rồi gửi sang `backend:80` trên mạng Compose. `expose` thể hiện cổng phục vụ nội bộ; backend không cần có `ports` để proxy gọi được.

Thử trong thư mục lab:

```bash
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:8080/
docker compose logs --tail 50 proxy
docker compose logs --tail 50 backend
```

```mermaid
flowchart LR
    C["Client: localhost:8080"]
    P["Host 8080 -> proxy container :80"]
    N["Nginx reverse proxy"]
    D["Docker DNS: backend"]
    B["Backend container :80"]
    C --> P --> N
    N -. "Resolve tên service" .-> D
    N -->|"HTTP"| B
    B -->|"HTTP response"| N
    N --> C
```

Kết thúc:

```bash
docker compose down
```

`depends_on` mặc định chủ yếu sắp xếp thứ tự bắt đầu container; nó **không tự bảo đảm backend đã sẵn sàng trả HTTP**. Trong ứng dụng thật cần xác định healthcheck và chính sách chờ/retry theo đặc thù backend.

Ngoài ra, với `proxy_pass http://backend:80;` chứa hostname tĩnh, Nginx thường phân giải tên vào giai đoạn nạp cấu hình. Nếu backend được recreate và đổi IP, Nginx có thể cần reload hoặc cơ chế DNS re-resolution thích hợp với phiên bản và cách khai báo upstream. Không mặc định Nginx tự tra Docker DNS lại mỗi request.

## 9. Tín hiệu dừng và reload của Nginx trong container

Khi runtime dừng container, nó gửi tín hiệu đến tiến trình chính. Đó là lý do cách tổ chức PID 1 ảnh hưởng trực tiếp đến việc Nginx shutdown và reload.

| Tín hiệu | Ý nghĩa khi Nginx master nhận | Tình huống |
| --- | --- | --- |
| `SIGTERM` hoặc `SIGINT` | Dừng nhanh | Yêu cầu kết thúc tiến trình |
| `SIGQUIT` | Dừng graceful | Cho worker cơ hội hoàn thành request đang phục vụ |
| `SIGHUP` | Nạp lại cấu hình | Đổi cấu hình với graceful reload worker |
| `SIGUSR1` | Mở lại file log | Thao tác log rotation |

Ví dụ đối với container `nginx-demo` còn chạy:

```bash
# Một lựa chọn reload:
docker exec nginx-demo nginx -s reload

# Hoặc, khi Nginx master là tiến trình chính:
docker kill --signal=HUP nginx-demo

# Một lựa chọn dừng có thời gian chờ graceful:
docker stop --signal=SIGQUIT --timeout=30 nginx-demo
```

Các lệnh là **những thao tác độc lập**; không chạy tuần tự nếu container đã dừng. Đặc biệt, `docker kill` không truyền tải hàm ý “graceful”: không chỉ định tín hiệu thì hành vi mặc định khác với `HUP` hay `QUIT`.

Trong Compose, có thể khai báo:

```yaml
stop_signal: SIGQUIT
stop_grace_period: 30s
```

trong service `proxy` như ví dụ ở phần trước. Khi dừng, Nginx có cơ hội hoàn tất các request; song sau khi hết thời gian grace, runtime vẫn có thể ép dừng. Với WebSocket, tải lên file lớn hoặc các kết nối kéo dài, phải lựa chọn thời gian chờ theo workload thực tế.

Nếu một wrapper giữ PID 1 mà không dùng `exec` hoặc không chuyển tiếp tín hiệu, việc nhận `SIGHUP`/`SIGQUIT` có thể không tới Nginx như dự kiến. Cần kiểm tra tiến trình chính, thay vì chỉ thêm `daemon off` vào command.

## 10. Log và chẩn đoán

Trong cài đặt truyền thống, Nginx thường ghi `access_log` và `error_log` ra file. Container runtime thu thập stdout/stderr để người vận hành dùng `docker logs` hoặc hệ thống log tập trung.

Image Nginx chính thức thường chuẩn bị đường dẫn log dưới dạng liên kết tới stdout/stderr. Trong cấu hình tùy biến có thể chỉ rõ:

```nginx
access_log /dev/stdout;
error_log  /dev/stderr warn;
```

**`daemon off` không tự động chuyển log ra stdout/stderr**: nó chỉ thay đổi trạng thái chạy foreground. Nếu image hoặc cấu hình ghi log vào file khác, `docker logs` có thể không hiện access log dù Nginx đang xử lý request.

Công cụ kiểm tra:

```bash
docker compose ps
docker compose logs --tail 100 proxy
docker compose exec proxy nginx -t
docker compose exec proxy nginx -T
docker compose exec proxy sh -c 'cat /proc/1/comm'
```

Trên Linux, `/proc/1/comm` cho biết tên tiến trình có PID 1 trong PID namespace của container. Nếu đó là `nginx`, thông thường master đang giữ vai trò tiến trình chính; nếu là `sh` hoặc supervisor, cần xem cách chuyển tiếp tín hiệu.

| Triệu chứng | Kiểm tra trước | Nguyên nhân thường gặp |
| --- | --- | --- |
| Container thoát ngay | `docker ps -a`, exit code, `docker logs` | Daemonize, cấu hình lỗi, cổng/quyền/file TLS |
| Running nhưng `curl` không được | Port mapping, `listen`, firewall host | Bind sai host/port, Nginx không nghe ở cổng dự kiến |
| `502 Bad Gateway` khi proxy | Log proxy và trạng thái backend | Sai tên service, IP, port, giao thức hoặc backend chưa sẵn sàng |
| `504 Gateway Timeout` | Upstream latency và timeout | Backend chậm hoặc mạng không hoàn tất trao đổi |
| `nginx -t` lỗi | Thông báo file và dòng cấu hình | Directive sai context, file/volume thiếu, quyền không đủ |
| `docker logs` không có request | `access_log`, stdout/stderr, log driver | Log bị tắt hoặc đang ghi vào file riêng |
| Reload không đổi kết quả | `nginx -T`, file mount, container đang truy cập | File đã được thay inode, reload lỗi hoặc request đi tới container khác |
| Không gọi được backend bằng `127.0.0.1` | Network namespace của proxy | Địa chỉ loopback trỏ vào proxy, không trỏ tới backend |

Một image nhỏ có thể không cài `curl`, `ss`, `ps` hay `ping`; thiếu công cụ không có nghĩa dịch vụ hỏng. Có thể dùng container chẩn đoán trên cùng mạng khi được phép hoặc các lệnh kiểm tra từ host.

## 11. Cấu hình volume, quyền, TLS và các tính năng nâng cao

### Filesystem và dữ liệu bền vững

Khi container bị xóa và tạo lại, dữ liệu ghi vào lớp writable của container có thể mất. Do đó:

- Đóng gói tài nguyên tĩnh vào image hoặc gắn volume/bind mount đến thư mục `root` phù hợp.
- Dùng volume cho `proxy_cache_path` nếu muốn bảo toàn cache trên đĩa qua việc recreate container.
- Gắn cấu hình và chứng chỉ có kiểm soát; không đưa private key vào image công khai.
- Cấp quyền phù hợp cho thư mục cache, temp, log và chứng chỉ đối với user Nginx thực sự chạy.

Chế độ `daemon off` **không quản lý độ bền cache**. Cache manager và cache loader thuộc cơ chế cache trên đĩa của Nginx, còn dữ liệu sống qua container recreate hay không phụ thuộc filesystem/volume.

### Cổng và quyền thực thi

Port mapping `-p 8080:80` nghĩa là host nhận ở 8080, **Nginx vẫn phải `listen 80` trong container**. Nếu đổi `listen 8080;` thì cần publish tương ứng.

Image hoặc cấu hình non-root có thể yêu cầu Nginx nghe ở cổng không đặc quyền, chẳng hạn 8080, và sửa đường dẫn PID/cache/temp để user đó được ghi. Việc chạy bằng user không phải root nhưng vẫn giữ cấu hình đòi quyền root có thể khiến startup thất bại. Trên Linux, quy tắc dùng cổng dưới 1024 còn tùy capability và cấu hình kernel/runtime, nên phải kiểm tra môi trường cụ thể.

Không gắn Docker socket vào container Nginx thông thường. Nếu cần template động hoặc quản lý secrets, ưu tiên cơ chế do nền tảng triển khai cung cấp và giới hạn quyền truy cập.

### TLS, upstream và nhiều container

Nếu Nginx thực hiện TLS termination, nó cần `listen 443 ssl;`, chứng chỉ và private key đọc được trong container, cùng port mapping/firewall 443 phù hợp. Nếu TLS kết thúc ở load balancer/CDN, Nginx có thể nhận HTTP hoặc HTTPS theo kiến trúc. Chỉ tin các header như `X-Forwarded-Proto`/`X-Forwarded-For` từ các proxy đã xác định đáng tin cậy.

Khi cân bằng tải đến nhiều container backend, Nginx sử dụng cấu hình `upstream`/`proxy_pass`, nhưng cần thiết kế việc backend đổi IP, retry và kiểm tra sức khỏe. Với WebSocket, proxy cần xử lý header Upgrade và timeout dài; với gRPC, cần HTTP/2 và `grpc_pass` theo thiết kế giao thức. Các vùng nhớ chia sẻ dành cho `limit_req` được quản lý theo instance Nginx: nhiều replica không mặc nhiên chia sẻ bộ đếm.

Những chức năng này hoạt động độc lập với việc Nginx daemonize hay không; `daemon off` là lựa chọn vòng đời tiến trình, không phải cơ chế cân bằng tải, phân quyền hay cache.

## 12. Bài tập tình huống

**Tình huống 1 — Detached vs foreground.** Bạn chạy `docker run -d nginx:stable-alpine`. Có cần bật `daemon on` để Nginx “chạy nền” không?

*Đáp án gợi ý:* Không. Docker `-d` chỉ tách CLI khỏi terminal. Nginx tiếp tục ở foreground bên trong container nhờ `daemon off`.

**Tình huống 2 — Container thoát ngay.** Một image tùy biến có `CMD ["nginx"]`; container `exited` vài giây sau. Hãy đưa ra hai hướng kiểm tra và một cách sửa.

*Đáp án gợi ý:* Kiểm tra log/exit code và `nginx -t` để loại trừ lỗi cấu hình. Nếu Nginx đang daemonize, đổi sang exec-form `CMD ["nginx", "-g", "daemon off;"]`; xác nhận entrypoint dùng `exec`.

**Tình huống 3 — `daemon off` nhưng tín hiệu vẫn không tới Nginx.** Entry point chạy shell wrapper rồi khởi động Nginx. Giải thích vấn đề.

*Đáp án gợi ý:* Nginx foreground không nhất thiết là PID 1. Nếu wrapper không `exec` hoặc không chuyển tiếp tín hiệu, runtime có thể chỉ gửi tín hiệu cho shell. Sửa wrapper bằng `exec nginx -g 'daemon off;'` hoặc dùng init/supervisor phù hợp.

**Tình huống 4 — Upstream sai địa chỉ.** `proxy_pass http://127.0.0.1:3000;` trong service `proxy` trả `502`, còn backend chạy trên service `api` trong Compose.

*Đáp án gợi ý:* Loopback của proxy khác backend. Thử `proxy_pass http://api:3000;` khi hai service ở cùng network và backend thực sự lắng nghe port 3000. Kiểm tra DNS, port và log.

**Tình huống 5 — Website chỉ truy cập được ở host.** Với mapping `127.0.0.1:8080:80`, máy khác không truy cập được `http://host-ip:8080`.

*Đáp án gợi ý:* Host chỉ publish trên giao diện loopback, phù hợp lab local. Nếu muốn public, phải thiết kế lại địa chỉ bind, firewall, TLS và kiểm soát truy cập theo yêu cầu triển khai.

**Tình huống 6 — Reload không thấy cấu hình mới.** Bạn sửa `default.conf` trên host, gọi `nginx -s reload` thành công nhưng response không đổi.

*Đáp án gợi ý:* Dùng `nginx -T` xem cấu hình Nginx thực nạp; kiểm tra bind mount có trỏ tới file cũ do editor thay inode, đúng container đang nhận traffic chưa, và liệu cache có làm response không đổi.

**Tình huống 7 — Log trống.** Container `running`, HTTP trả `200` nhưng `docker logs` không ghi access log.

*Đáp án gợi ý:* Kiểm tra `access_log` có bị tắt không và log có ghi ra stdout/stderr không. `daemon off` không tự cấu hình log.

## 13. Những điểm cần ghi nhớ

1. **`daemon off` giữ Nginx master ở foreground** để runtime không hiểu nhầm ứng dụng đã kết thúc do daemonize.
2. **`docker run -d` chỉ tách terminal**, không mâu thuẫn với foreground bên trong container.
3. **`exec` và PID 1** giúp Nginx nhận tín hiệu và trả mã thoát đúng; `daemon off` tự nó không xử lý một wrapper sai.
4. **Cổng host, cổng container và DNS nội bộ** quyết định Nginx kết nối tới backend nào. `127.0.0.1` trong proxy container là chính proxy container.
5. **Logging, volumes, TLS, cache, WebSocket, gRPC và bảo mật** phải cấu hình theo nhu cầu thực tế; những tính năng này không được tự bật chỉ nhờ `daemon off`.

### Tài liệu tham khảo chính thức

- [NGINX — Core module: `daemon`](https://nginx.org/en/docs/ngx_core_module.html#daemon).
- [NGINX — Controlling nginx (signals)](https://nginx.org/en/docs/control.html).
- [Docker — Dockerfile reference: CMD và ENTRYPOINT](https://docs.docker.com/reference/dockerfile/).
- [Docker — Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/).
- [Docker — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/).
