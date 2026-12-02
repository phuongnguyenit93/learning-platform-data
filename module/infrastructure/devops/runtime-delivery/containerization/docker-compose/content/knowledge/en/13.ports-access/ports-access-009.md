# Đặt reverse proxy phía trước nhiều service khi cần một điểm truy cập

Khi một ứng dụng Docker Compose có nhiều service, ví dụ `web` phục vụ giao diện, `api` cung cấp dữ liệu và `db` lưu trữ, cách đơn giản nhất trong giai đoạn đầu thường là publish mỗi service ra một cổng host: `web` ở `8080`, `api` ở `8081`, database ở `5432`. Cách này dễ thử nghiệm nhưng bộc lộ nhiều cổng, buộc client nhớ các địa chỉ khác nhau và có thể vô tình làm service nội bộ truy cập được từ bên ngoài.

Một **reverse proxy** đứng trước các service giúp gom các request từ client vào **một điểm truy cập**, sau đó chuyển tiếp request tới đúng backend theo đường dẫn hoặc hostname. Trong Compose, proxy và backend thường liên lạc bằng **tên service và cổng container** trên network nội bộ; chỉ proxy cần khai báo `ports` cho truy cập từ host. Bài thuộc chương **Cổng và truy cập** của module **DEVOPS_DOCKER_COMPOSE**, hướng tới việc dựng stack phát triển/kiểm thử tích hợp nhiều container có thể tái tạo, kiểm soát cổng, mạng, biến môi trường, healthcheck, secrets và dữ liệu bền vững.

## 1. Khi nào cần reverse proxy?

Xét một ứng dụng gồm:

- `web`: giao diện người dùng, lắng nghe cổng `8000` trong container.
- `api`: dịch vụ xử lý nghiệp vụ, cũng lắng nghe cổng `8000` trong container riêng.
- `db`: database chỉ phục vụ các service backend, không cần client ngoài truy cập trực tiếp.

Không dùng proxy, một client trên máy host có thể phải gọi hai địa chỉ:

```text
http://127.0.0.1:8080  →  web:8000
http://127.0.0.1:8081  →  api:8000
```

Với reverse proxy, client chỉ cần một origin:

```text
                     Truy cập từ browser/host
                              │
                    127.0.0.1:8088
                              │
                              ▼
                     proxy (Nginx :80)
                       │          │
             /web/* ───┘          └─── /api/*
               │                         │
               ▼                         ▼
          web:8000                   api:8000
               └───────── network nội bộ ─┘

            db:5432 (không publish ra host)
```

Lợi ích cụ thể:

1. **Một địa chỉ cho client:** `http://127.0.0.1:8088/web/` và `http://127.0.0.1:8088/api/` dùng cùng host/port, giảm sự phân tán cổng ở môi trường dev/test.
2. **Giảm cổng được publish:** chỉ `proxy` khai báo `ports`; `web`, `api` và `db` vẫn có thể giao tiếp trong mạng Compose mà không cần mở cổng ra host.
3. **Tập trung điểm vào:** proxy có thể là nơi kết thúc TLS, điều phối hostname/path, áp dụng giới hạn request hoặc bổ sung observability nếu được cấu hình đúng.
4. **Tách cấu hình nội bộ khỏi địa chỉ public:** backend có thể được recreate và đổi IP; proxy kết nối bằng tên service trên network. Tuy vậy, **không phải mọi proxy tự theo dõi thay đổi DNS và cân bằng tải thông minh**, cần xét cách triển khai thực tế.

Reverse proxy không phải điều kiện bắt buộc cho mọi ứng dụng. Nếu chỉ có một service HTTP và không có nhu cầu route, TLS tập trung hoặc nhiều backend, publish trực tiếp một cổng host có thể đơn giản hơn. Proxy cũng tạo thêm một service và một lớp cần theo dõi healthcheck, log, bảo mật và cấu hình.

## 2. Phân biệt client, proxy, backend và cổng

Trước khi viết YAML, xác định rõ bốn loại địa chỉ:

| Nguồn gọi | Đích | Ví dụ hợp lệ | Điểm cần nhớ |
| --- | --- | --- | --- |
| Browser trên máy host | Reverse proxy | `http://127.0.0.1:8088/web/` | Dùng **host port** do `ports` của proxy publish. |
| Container proxy | Backend `web` | `http://web:8000/` | Dùng **tên service và container port** trên network chung. |
| Container proxy | Backend `api` | `http://api:8000/` | Không dùng cổng host `8088` để gọi ngược backend. |
| Container `api` | Database `db` | `db:5432` | Database không cần publish cổng để được service cùng network gọi. |
| Browser ở một máy khác | Proxy trên host | `https://ten-mien.example/...` khi được triển khai | Cần DNS, listener, firewall và TLS phù hợp; `127.0.0.1` trên máy khách không trỏ đến máy server. |

**Cú pháp publish cổng của Compose:**

```yaml
ports:
  - "127.0.0.1:8088:80"
```

Đây là `host_ip:published_port:target_port`: Docker nhận kết nối tới loopback `127.0.0.1`, cổng host `8088`, rồi chuyển vào cổng `80` của container proxy. Cấu hình này phù hợp cho một lab trên **chính máy đang chạy Docker**, không chủ đích cho người dùng trên Internet truy cập.

Ngược lại:

```yaml
ports:
  - "8088:80"
```

Khi không chỉ rõ host IP, Docker thường publish trên **mọi interface** của host cho giao thức tương ứng, tùy cấu hình daemon và nền tảng. Điều này có thể mở truy cập từ máy khác. Nếu mục tiêu chỉ là local, nên chỉ rõ `127.0.0.1`; nếu triển khai công khai, phải chủ động quyết định firewall, HTTPS, auth và phạm vi mạng. Một số mô hình Docker Engine/network có sắc thái bảo mật riêng, vì vậy cần kiểm tra thực tế thay vì coi một dòng `ports` là firewall tuyệt đối.

### Vì sao backend không cần `ports`?

Docker trên user-defined network cho phép container liên lạc theo IP và cổng mà tiến trình đang lắng nghe. Khai báo `expose: ["8000"]` mang tính mô tả cổng nội bộ, **không publish cổng ra host** và không phải một quy tắc firewall. Thậm chí không khai báo `expose`, proxy vẫn có thể kết nối `web:8000` nếu service và network được cấu hình phù hợp.

Một backend phải lắng nghe trên interface có thể truy cập từ network container, thường là `0.0.0.0:8000`. Nếu backend chỉ bind `127.0.0.1:8000` **bên trong container của nó**, request từ proxy ở container khác thường bị từ chối dù DNS phân giải thành công.

## 3. Các kiểu định tuyến qua một điểm truy cập

| Phương thức | Ví dụ | Thích hợp khi | Điều cần lưu ý |
| --- | --- | --- | --- |
| Theo đường dẫn (path-based) | `/web/` → `web`; `/api/` → `api` | Muốn cùng một origin/port, nhất là lab và ứng dụng monorepo | Backend cần chấp nhận path được giữ nguyên hoặc được proxy loại bỏ tiền tố. |
| Theo hostname (host-based) | `app.example.com` → `web`; `api.example.com` → `api` | Tách domain/subdomain nhưng dùng cùng ingress 80/443 | DNS, TLS certificate, `Host` header và cookie/CORS cần cấu hình đúng. |
| Theo protocol/port hoặc lớp khác | TCP/TLS routing cho dịch vụ không phải HTTP | Có nhu cầu gateway nâng cao | Không phải mọi cấu hình Nginx HTTP proxy tự xử lý được TCP/UDP/gRPC/WebSocket; chọn cơ chế proxy tương ứng. |

Bài lab bên dưới dùng **path-based HTTP**. Một reverse proxy khác như Traefik hoặc Caddy cũng có thể phục vụ cùng mục tiêu, nhưng cú pháp và cơ chế tự khám phá backend của chúng khác Nginx. Không suy rằng mọi proxy tự động đọc Docker labels hoặc tự gia hạn HTTPS nếu chưa cấu hình chức năng đó.

### Dấu `/` ở cuối `proxy_pass` có thể thay đổi đường dẫn

Trong Nginx, hai cấu hình này không đồng nghĩa:

```nginx
location /api/ {
    proxy_pass http://api:8000/;
}
```

`proxy_pass` có URI `/` sau địa chỉ upstream. Trong dạng location tiền tố thông thường này, Nginx thay phần `/api/` khớp với location bằng `/`: request `/api/orders` đến backend như `/orders`.

```nginx
location /api/ {
    proxy_pass http://api:8000;
}
```

Không có URI ở cuối `proxy_pass`, Nginx thường giữ nguyên request URI dạng ban đầu trong trường hợp đơn giản: `/api/orders` vẫn được gửi như `/api/orders`. Đây là một trong các nguyên nhân phổ biến của HTTP `404` dù DNS và TCP hoàn toàn bình thường. Quy tắc còn chịu ảnh hưởng của `rewrite`, regex locations hoặc biến trong `proxy_pass`; hãy kiểm tra cấu hình thực và đường dẫn backend nhận được.

## 4. Phòng lab: Nginx đứng trước hai backend Compose

Lab hoàn toàn thực hiện được trên Docker Engine/Docker Desktop với Docker Compose V2. Không cần tài khoản registry riêng, secrets thật hoặc database; lần đầu chạy có thể phải pull image `nginx:stable-alpine` và `python:3.12-alpine`. Ta dùng Python HTTP server đơn giản cho hai backend để kết quả dễ nhìn, **không xem đó là ứng dụng production hoặc API có nghiệp vụ thật**.

Trong thư mục thực hành riêng, tạo cấu trúc:

```text
reverse-proxy-lab/
├── compose.yaml
└── nginx/
    └── default.conf
```

### Bước 1 — Tạo `compose.yaml`

```yaml
name: reverse-proxy-lab

services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
      - app_net
    depends_on:
      web:
        condition: service_healthy
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/health || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  web:
    image: python:3.12-alpine
    command:
      - sh
      - -c
      - "mkdir -p /srv && echo WEB_BACKEND > /srv/index.html && exec python -m http.server 8000 --bind 0.0.0.0 --directory /srv"
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: python:3.12-alpine
    command:
      - sh
      - -c
      - "mkdir -p /srv && echo API_BACKEND > /srv/index.html && exec python -m http.server 8000 --bind 0.0.0.0 --directory /srv"
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  edge: {}
  app_net:
    internal: true
```

Phân tích từng phần:

- `proxy` là **service duy nhất publish host port** `127.0.0.1:8088`. Không có `ports` ở `web` và `api`, nên các backend không bị xuất bản trực tiếp qua Docker port mapping của lab.
- `proxy` thuộc cả `edge` lẫn `app_net`. Backend chỉ thuộc `app_net`; đây là network chung mà proxy dùng để truy cập tên `web` và `api`.
- `app_net.internal: true` hạn chế kết nối ra ngoài từ network nội bộ theo cơ chế Docker, phù hợp với lab có backend không cần egress. Trong dự án thật, cần cân nhắc nếu service phải gọi API ngoài, download dependency hoặc kết nối registry qua ứng dụng.
- `healthcheck` của từng backend dùng thư viện Python chuẩn, không cần cài `curl`. `depends_on.condition: service_healthy` khiến Compose đợi backend healthy trước khi bắt đầu proxy ở lần dựng stack.
- `nginx/default.conf` được mount read-only; `create_host_path: false` giúp phát hiện sớm việc chưa tạo file thay vì âm thầm tạo một **thư mục** ở vị trí đáng lẽ là tệp cấu hình. Hỗ trợ tùy chọn này phụ thuộc phiên bản Compose CLI.
- Dòng `name: reverse-proxy-lab` đặt project name mặc định cho lab; `-p` trên CLI, nếu được truyền, có ưu tiên cao hơn. Tránh dùng cùng project name trên daemon đang có stack khác.

### Bước 2 — Tạo tệp `nginx/default.conf`

```nginx
server {
    listen 80;
    server_name _;

    location = /health {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = / {
        return 302 /web/;
    }

    location /web/ {
        proxy_pass http://web:8000/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/ {
        proxy_pass http://api:8000/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Đây là **cú pháp Nginx**, không phải YAML; các biến `$host`, `$remote_addr`, `$proxy_add_x_forwarded_for` và `$scheme` là biến Nginx. Không áp dụng cú pháp escape `$$` của Docker Compose cho chúng, vì tệp `default.conf` được **bind mount trực tiếp** và không bị Compose nội suy nội dung.

Hai dòng `proxy_pass` có `/` cuối cùng. Do đó `GET /web/` được chuyển tới `GET /` của `web:8000`, còn `GET /api/` tới `GET /` của `api:8000`. Hai Python HTTP server trả nội dung khác nhau, giúp nhận diện backend. Health endpoint `/health` do proxy tự trả `200`, chứng minh Nginx lắng nghe; nó **không tự chứng minh cả web và api khỏe ở mọi thời điểm**. Readiness của backend được kiểm tra độc lập.

### Bước 3 — Kiểm tra cấu hình và tạo stack

Đứng tại thư mục `reverse-proxy-lab`:

```bash
docker context show
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
```

Kỳ vọng `proxy`, `web` và `api` hoạt động; healthcheck của chúng sẽ báo healthy sau khi khởi động xong. Nếu có lỗi, xem:

```bash
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail=50 proxy
docker compose -f compose.yaml logs --tail=50 web
docker compose -f compose.yaml logs --tail=50 api
```

Lệnh `config --quiet` chỉ kiểm tra mô hình Compose; nó **không** kiểm tra cú pháp Nginx nằm trong file bind mount. Sau khi proxy chạy, có thể kiểm tra cấu hình Nginx đang dùng:

```bash
docker compose -f compose.yaml exec -T proxy nginx -t
```

Nếu `nginx -t` không thành công, kiểm tra mount tệp cấu hình, tên upstream và dấu ngoặc trong file Nginx. Khi proxy không chạy được, cần đọc `logs proxy` thay vì trông chờ `exec` vào container đã dừng.

### Bước 4 — Kiểm tra cùng một điểm truy cập từ host

Trên máy có `curl`:

```bash
curl -i http://127.0.0.1:8088/health
curl -i http://127.0.0.1:8088/web/
curl -i http://127.0.0.1:8088/api/
```

Kỳ vọng:

| URL trên host | HTTP status điển hình | Nội dung dễ nhận biết |
| --- | --- | --- |
| `/health` | `200` | `ok` — do proxy tạo |
| `/web/` | `200` | `WEB_BACKEND` — do service `web` trả về |
| `/api/` | `200` | `API_BACKEND` — do service `api` trả về |
| `/` | `302` | Redirect đến `/web/` |

Bạn cũng có thể mở `http://127.0.0.1:8088/web/` và `http://127.0.0.1:8088/api/` trong browser trên máy chạy Docker. Trên Windows PowerShell, `curl` có thể là alias tùy phiên bản; khi cần hành vi giống dòng lệnh Unix, dùng `curl.exe` nếu đã có hoặc kiểm tra bằng browser.

### Bước 5 — Chứng minh backend chỉ dùng mạng nội bộ

Từ trong container proxy, thử kết nối trực tiếp tới hai service:

```bash
docker compose -f compose.yaml exec -T proxy wget -q -O - http://web:8000/
docker compose -f compose.yaml exec -T proxy wget -q -O - http://api:8000/
```

Kỳ vọng nhận `WEB_BACKEND` và `API_BACKEND`. Tên `web` và `api` được Docker DNS phân giải trên network `app_net`; **không phải** tên DNS public và không mặc định phân giải được từ host.

Kiểm tra port mapping:

```bash
docker compose -f compose.yaml ps
docker compose -f compose.yaml port proxy 80
docker network ls --filter label=com.docker.compose.project=reverse-proxy-lab
```

Kỳ vọng `proxy` có binding tương ứng `127.0.0.1:8088->80/tcp`. `web` và `api` có thể hiển thị cổng nội bộ (ví dụ `8000/tcp`) trong một số công cụ, nhưng **không có host-published mapping** cho chúng. Đừng nhầm việc thấy số cổng trong `docker compose ps` với bằng chứng cổng đã được publish ra host.

### Bước 6 — Thay đổi cấu hình và dọn lab

Nếu sửa `nginx/default.conf` sau khi Nginx đã chạy, file bind mount thay đổi trên host nhưng worker Nginx **không tự áp dụng mọi thay đổi cấu hình**. Kiểm tra cú pháp rồi reload:

```bash
docker compose -f compose.yaml exec -T proxy nginx -t
docker compose -f compose.yaml exec -T proxy nginx -s reload
```

Đây là reload **Nginx config**, không phải `docker compose restart`. Nếu sửa `ports`, `networks` hoặc mount definitions trong `compose.yaml`, cần `docker compose up -d` để Compose cập nhật/tạo lại container theo cấu hình mới. Thay đổi biến môi trường của service cũng thường đòi recreate, không chỉ restart.

Dọn đúng project thực hành:

```bash
docker compose -f compose.yaml down
```

Lab không khai báo named volume. Trong dự án thật có database, đừng thêm `--volumes` khi dọn proxy vì có thể xóa dữ liệu managed volume của project. File `nginx/default.conf` trên host vẫn còn sau `down` và do người học quản lý.

## 5. Khi proxy lỗi: kiểm tra theo từng chặng

Một reverse proxy làm tăng khả năng quan sát lỗi nhưng cũng tạo ra hai đường kết nối khác nhau:

```text
Client → published host port → Nginx listener
                                 │
                                 ▼
                           Docker DNS
                                 │
                                 ▼
                     Backend IP:container port
                                 │
                                 ▼
                      Ứng dụng và dependency
```

### Chặng A — Client có vào được proxy không?

Kiểm tra `docker compose ps` và `logs proxy`, sau đó thử `curl -i http://127.0.0.1:8088/health` trên **host**. Nếu connection refused, xác định proxy có chạy, có listen cổng `80` và `ports` có được bind thành công không. Nếu host port đã bị ứng dụng khác sử dụng, `docker compose up` thường báo lỗi bind/publish; đổi một **host port** khác còn trống, không tự ý sửa `target_port` bên trong container.

Truy cập từ máy khác bằng `127.0.0.1` sẽ gọi loopback **của chính máy đó**, không phải server Docker. Muốn publish cho mạng nội bộ hoặc Internet, phải điều chỉnh host binding có chủ đích, DNS/firewall và TLS; không sử dụng ví dụ lab như một cấu hình public sẵn sàng production.

### Chặng B — Proxy có tìm thấy tên service không?

Nếu Nginx báo lỗi kiểu `host not found in upstream "api"`, thường là proxy không tìm được tên `api` khi khởi động/reload. Hãy xác nhận `api` tồn tại, đang tham gia network chung với proxy, đúng service name trong cấu hình và không bị các lựa chọn network như `network_mode` làm thay đổi cơ chế DNS.

Trong lab:

```bash
docker compose -f compose.yaml exec -T proxy cat /etc/resolv.conf
docker compose -f compose.yaml exec -T proxy nslookup api
docker network inspect reverse-proxy-lab_app_net
```

`nslookup` thường có sẵn qua BusyBox trong image Alpine, nhưng nếu image tối giản không có công cụ này, có thể dùng một container chẩn đoán trên cùng network. Nhiều môi trường Docker user-defined network cung cấp embedded DNS ở `127.0.0.11`. Đây là địa chỉ DNS bên trong container, **không phải backend**.

### Chặng C — Proxy tìm thấy backend nhưng không kết nối được?

Proxy có thể trả `502 Bad Gateway` khi không kết nối được tới upstream hoặc nhận phản hồi không hợp lệ, `504 Gateway Timeout` khi upstream không phản hồi đúng hạn. Chẩn đoán:

1. Đọc `docker compose logs proxy` để biết Nginx đang gọi IP/port nào.
2. Từ proxy, thử `wget -q -O - http://api:8000/` hoặc công cụ HTTP/TCP tương đương.
3. Xem `docker compose ps api` và `logs api`; backend có đang listen `0.0.0.0:8000` không?
4. Kiểm tra healthcheck/readiness, resource limits và dịch vụ phụ thuộc.
5. Nếu backend được recreate và đổi IP, xem cơ chế DNS cache/re-resolution của proxy.

**Quan trọng:** Nginx trong lab dùng `proxy_pass http://api:8000/;` với tên upstream được phân giải khi nạp cấu hình trong trường hợp phổ biến. Sau khi container `api` hoặc `web` bị recreate và đổi IP, Nginx có thể tiếp tục giữ địa chỉ cũ. Trong lab, sau khi backend đã sẵn sàng, kiểm tra lại và chạy `nginx -t`/`nginx -s reload` để Nginx phân giải lại tên; không coi cách làm này là giải pháp tự động cho production. Khi cần tự động phục hồi qua nhiều lần recreate/scale, hãy cấu hình cơ chế DNS động theo khả năng phiên bản proxy hoặc dùng giải pháp gateway/service discovery được hỗ trợ, có kiểm thử failover.

### Chặng D — Proxy kết nối được nhưng trang trả `404`, `401`, `500`?

Đây thường là **lớp ứng dụng**, không phải DNS. Với `404`, kiểm tra `location` và việc giữ/bỏ prefix `/api/`. Với `401` hoặc `403`, xem auth, cookie, secret và policy. Với `500`, xem log backend, database, biến môi trường và quyền file/volume. Khi cần websocket hoặc streaming, phải xem thêm HTTP headers, timeout và buffer; không suy rằng mọi ứng dụng chạy đúng chỉ với hai dòng `location`/`proxy_pass`.

## 6. Header, URL gốc, cookie và WebSocket

Reverse proxy có thể thay đổi cách ứng dụng nhìn thấy URL request. Ví dụ browser dùng HTTPS ở proxy, nhưng proxy kết nối HTTP tới backend. Nếu backend tự xây absolute URL hoặc redirect mà không hiểu proxy, nó có thể tạo redirect tới `http://api:8000` — địa chỉ không dùng được từ browser.

Những header thường quan trọng:

| Header | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `Host` | Hostname client yêu cầu | Backend có thể dựa vào để định tuyến hoặc sinh URL; phải có validation phù hợp. |
| `X-Real-IP` | Thông tin địa chỉ client theo proxy | Không coi là thông tin đáng tin nếu ứng dụng nhận request trực tiếp từ client không tin cậy. |
| `X-Forwarded-For` | Chuỗi địa chỉ qua các proxy | Client có thể gửi giá trị giả từ trước; cần thiết lập trusted proxies và cách đọc chuỗi an toàn. |
| `X-Forwarded-Proto` | Scheme gốc (HTTP/HTTPS) theo proxy | Hữu ích cho redirect/cookie secure; cấu hình cần phản ánh TLS termination thực tế. |
| `X-Forwarded-Host` | Host gốc khi cần chuyển tiếp qua nhiều lớp | Chỉ sử dụng nếu ứng dụng có chính sách tin cậy proxy đúng. |

Trong lab, Nginx chuyển một số header trên nhằm minh họa. **Proxy không tự làm header trở nên đáng tin**: nếu client có thể gọi backend trực tiếp hoặc chuỗi proxy không được kiểm soát, phải cấu hình danh sách trusted proxy trong framework. Đừng dùng `X-Forwarded-For` không được xác thực làm căn cứ duy nhất cho quyết định phân quyền.

Đối với ứng dụng web dùng WebSocket, Nginx thường cần chuyển tiếp HTTP upgrade:

```nginx
location /socket/ {
    proxy_pass http://web:8000/;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 60s;
}
```

Đây là ví dụ cấu hình **dành cho backend có WebSocket**, không áp dụng cho Python HTTP server trong lab. Trong hệ thống thực, nên xử lý `Connection` có điều kiện theo `Upgrade` và rà soát timeout, giới hạn kết nối và auth của websocket; ví dụ trên chỉ nêu những header cốt lõi. Với gRPC hoặc HTTP/2, cần cơ chế proxy tương thích riêng, không thay thế bằng một cấu hình HTTP/1.1 chung.

### Khi đi theo đường dẫn con cần xem cookie và asset path

Một ứng dụng mặc định chạy ở `/` có thể sinh HTML tham chiếu asset `/static/main.js`. Nếu reverse proxy đặt nó dưới `/web/`, browser sẽ gọi `/static/main.js` trên cùng host, **không** tự đổi thành `/web/static/main.js`. Ngoài ra, cookie `Path` và redirect `Location` có thể cần sửa để hoạt động dưới tiền tố mới. Với production, nên cấu hình ứng dụng hiểu base path/public URL hoặc dùng hostname riêng để tránh rewrite phức tạp.

## 7. HTTPS/TLS và giới hạn của điểm truy cập công khai

Một cấu hình dùng cho người dùng thật thường cần HTTPS thay vì HTTP. Reverse proxy có thể **kết thúc TLS** tại cổng `443` rồi kết nối tới backend qua network riêng. Luồng điển hình:

```text
Internet/client
     │ HTTPS :443
     ▼
Nginx/Caddy/Traefik (TLS termination)
     │ HTTP hoặc HTTPS nội bộ theo policy
     ├──► web
     └──► api
```

Để dùng HTTPS an toàn cần phối hợp:

1. Domain DNS trỏ tới server phù hợp và firewall cho phép cổng cần thiết.
2. Chứng chỉ TLS hợp lệ cho tên miền, quản lý private key an toàn, chính sách gia hạn và reload không làm rò rỉ key.
3. Listener proxy `443`/HTTPS và redirect HTTP→HTTPS khi phù hợp; kiểm tra TLS versions/ciphers theo chính sách bảo mật.
4. Cấu hình backend nhận diện scheme/host đúng qua trusted proxy; bật secure cookie và các biện pháp phòng vệ ứng dụng tương ứng.
5. Bảo vệ các route quản trị, giới hạn request, logging/monitoring và quyền truy cập mạng.

Ví dụ **một phần** của Nginx server block khi đã chuẩn bị certificate đúng:

```nginx
listen 443 ssl;
ssl_certificate     /etc/nginx/certs/fullchain.pem;
ssl_certificate_key /etc/nginx/certs/privkey.pem;
```

Các dòng này **không thể thêm nguyên xi vào lab HTTP rồi kỳ vọng chạy** nếu chưa mount/cấp certificate vào container, chưa publish cổng `443`, chưa có hostname phù hợp và chưa xử lý HTTP→HTTPS. Không commit private key hoặc mật khẩu vào Compose file; dùng cơ chế cấp phát secret phù hợp, áp dụng quyền đọc tối thiểu và tránh in secrets trong log/debug.

Reverse proxy là một **điểm truy cập tập trung**, không phải một thiết bị tự bảo đảm an toàn. Việc dùng proxy không thay cho authentication/authorization của API, chính sách network/firewall, quản lý secrets hay backup dữ liệu bền vững. Nếu proxy trở thành single point of failure, hệ thống production cần phương án high availability/health-aware load balancing tương ứng.

## 8. Tác động đến cô lập mạng, dữ liệu và vòng đời service

Một thiết kế Compose có proxy nên giữ nguyên nguyên tắc tối thiểu hóa phơi lộ:

| Tài nguyên/cơ chế | Đề xuất | Tại sao |
| --- | --- | --- |
| `ports` của reverse proxy | Publish đúng cổng/host IP cần thiết | Hạn chế số entry point từ bên ngoài. |
| `ports` của backend HTTP | Không publish nếu chỉ dùng qua proxy | Giảm rủi ro truy cập trực tiếp bỏ qua TLS/auth/routing ở gateway. |
| Database/cache | Chỉ gắn network phù hợp, không publish trừ nhu cầu phát triển có kiểm soát | Tránh vô tình để lộ dịch vụ dữ liệu. |
| Network riêng | Proxy gắn edge và backend; các service nội bộ chỉ gắn mạng cần thiết | Tách luồng từ client với luồng giữa container. |
| `depends_on` và healthcheck | Dùng để cải thiện thứ tự dựng và quan sát readiness | Không thay thế retry, circuit breaker hoặc giám sát production. |
| Biến môi trường | Backend biết hostname/cổng nội bộ, base path và trusted proxy theo môi trường | Tránh hard-code IP hay dùng sai host-published port. |
| Secrets/certificates | Cấp phát qua secret store hoặc mount có bảo vệ, tránh commit | Proxy có thể sở hữu TLS private key; backend vẫn có secrets ứng dụng riêng. |
| Named volume | Tách dữ liệu dài hạn khỏi lớp ghi container | Recreate proxy/backend không được làm mất database, uploads hoặc certificate state. |

Khi service `api` được recreate, network IP có thể thay đổi nhưng DNS service name vẫn là điểm định danh đúng. Tuy nhiên, proxy cụ thể có thể cần re-resolve upstream như đã nêu. Khi `proxy` được recreate, các backend trong network vẫn giữ được dữ liệu nếu volume được quản lý đúng; việc không khai báo volume ở proxy lab không có nghĩa mọi reverse proxy thực tế đều stateless (chứng chỉ, cache hoặc cấu hình có thể cần lưu bền vững).

**Không dùng `docker compose down --volumes` chỉ để sửa lỗi routing hoặc Nginx.** Lệnh này có thể xóa các volume managed của project nếu chúng được khai báo; database hoặc upload sẽ bị ảnh hưởng. Hãy sao lưu và xác nhận phạm vi trước khi xóa tài nguyên lưu trữ.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm tra |
| --- | --- | --- |
| `bind: address already in use` khi `up` | Cổng host `8088` đã được tiến trình khác sử dụng | Xem log `up`, tiến trình đang nghe trên host; chọn cổng host khác thay vì thêm cổng cho backend. |
| Host truy cập `127.0.0.1:8088` không được | Proxy chưa chạy/không publish đúng, hoặc đang dùng Docker context khác | `docker compose ps`, `port proxy 80`, `logs proxy`, `docker context show`. |
| Nginx không start, báo `host not found in upstream` | Sai tên service, backend chưa có endpoint hoặc network không chung | Xem `networks`, `depends_on`, `docker network inspect` và DNS từ proxy. |
| Proxy healthcheck healthy nhưng `/api/` trả `502` | `/health` chỉ kiểm tra proxy, không kiểm tra upstream | Xem `logs proxy`, thử `wget http://api:8000/` từ proxy, kiểm tra API. |
| Sau recreate backend proxy trả `502` | Proxy giữ IP upstream cũ, chưa re-resolve DNS | Kiểm tra Nginx logs; reload khi backend sẵn sàng hoặc cấu hình service discovery động. |
| `/api/` trả `404` còn gọi backend trực tiếp được | Sai quy tắc bỏ/giữ prefix của `proxy_pass` hoặc ứng dụng dùng base path khác | Đối chiếu request URI tại backend và cấu hình Nginx location. |
| CSS/JS hoặc redirect lỗi khi đi qua `/web/` | App tạo URL tuyệt đối bắt đầu bằng `/`, hoặc cookie path không đúng | Cấu hình base URL/base path, redirect, cookie; cân nhắc host-based routing. |
| CORS lỗi dù đã dùng proxy | Browser vẫn gọi origin khác (hostname/port/protocol khác) hoặc backend tạo URL ngoài ý muốn | Xem Network tab của browser, URL thật, `Host`/forwarded headers. |
| Truy cập được từ host nhưng không từ máy khác | Proxy chỉ bind `127.0.0.1` | Đây là đúng thiết kế lab; muốn public phải chủ động chọn địa chỉ, DNS, firewall và TLS. |
| Backend nhận IP của proxy thay vì client | Reverse proxy mở một kết nối mới tới backend | Xem `X-Forwarded-For`/`X-Real-IP` và trusted proxy, không bỏ kiểm tra bảo mật. |
| WebSocket bị ngắt/không upgrade | Thiếu header `Upgrade`/`Connection` hoặc timeout không phù hợp | Kiểm tra cấu hình websocket và backend hỗ trợ protocol. |
| Sửa `default.conf` nhưng route không đổi | Nginx chưa reload hoặc sửa nhầm file mount | `nginx -t`, `nginx -s reload`, kiểm tra file đang mount. |
| Backend được publish trực tiếp ra host ngoài dự kiến | Có `ports` trong service hoặc file Compose override | Xem `docker compose config` hiệu lực, `docker compose ps` và firewall. |

Nên sửa theo hướng **đúng lớp, ít thay đổi**: client→host binding→proxy DNS→upstream TCP→route path→ứng dụng. Đừng phản xạ mở `0.0.0.0:5432` hoặc tắt firewall để chữa HTTP `404`.

## 10. Quy trình review reverse proxy trước khi đưa vào CI hoặc môi trường chung

1. **Xác định nhu cầu:** thực sự cần nhiều service qua một địa chỉ hay chỉ cần publish một service? Chọn path-based hay host-based dựa trên cách ứng dụng xử lý URL/cookie.
2. **Chốt mô hình cổng:** proxy publish một hoặc vài cổng được duyệt; backend lắng nghe container port và không mở host port khi không cần.
3. **Thiết kế network:** gắn proxy và backend vào network chung cho upstream; không gắn database lên network client-facing nếu không có nhu cầu. Đánh giá external/internal network và khả năng egress.
4. **Kiểm tra định tuyến:** test `/web/`, `/api/`, endpoint không tồn tại, redirect, asset, cookie và header; xác nhận strip/preserve prefix.
5. **Kiểm tra vòng đời:** backend healthy trước khi proxy route, ứng dụng có retry; thử recreate backend để phát hiện stale upstream DNS. Không coi `depends_on` là một bộ load balancer liên tục.
6. **Kiểm tra bảo mật:** phạm vi `ports`, TLS certificate, trusted forwarded headers, auth, secret mounts, quyền network và logging; không để lộ admin/debug endpoints.
7. **Kiểm tra tài nguyên:** healthcheck phản ánh mục tiêu phù hợp; memory/CPU/timeout theo tải; logs của proxy và backend giúp phân lớp 502/504/404.
8. **Kiểm tra khả năng tái tạo:** khai báo Compose, file cấu hình proxy và version image cần thiết trong mã nguồn; pin image tag/digest theo yêu cầu; không yêu cầu chỉnh thủ công container sau `up`.
9. **Bảo toàn dữ liệu khi deploy:** recreate proxy/backend không xóa named volume chứa database, upload hoặc certificate state; có backup và kế hoạch rollback.
10. **Dọn đúng phạm vi:** hạ project thử nghiệm bằng `docker compose down`; không prune toàn cục hoặc xóa volume đang dùng.

Một chuỗi smoke test tối thiểu sau khi deploy lab:

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml ps
curl -fsS http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/web/
curl -fsS http://127.0.0.1:8088/api/
```

Trong CI, nếu runner không nằm trên host Docker hoặc không hỗ trợ bind loopback như lab, hãy chọn phương án test thích hợp với network thực tế thay vì luôn dùng `127.0.0.1`. Khi dùng image Python/Nginx ví dụ và Docker Desktop, kết quả phụ thuộc việc daemon chạy được và các image có thể pull; `config --quiet` không thay cho kiểm thử HTTP thực tế.

## 11. Câu hỏi tự kiểm tra

**Câu hỏi 1:** Hai service `web` và `api` đều lắng nghe cổng `8000` trong container. Chúng có xung đột không? **Không nếu ở hai network namespace/container khác nhau.** Xung đột thường phát sinh khi chúng cố publish cùng **host IP/protocol/port**; dùng một proxy để route tới hai service trên container port tương ứng là hợp lệ.

**Câu hỏi 2:** Proxy và API thuộc cùng network, API không khai báo `ports`, vậy Nginx có gọi được `http://api:8000` không? **Có, khi API đang listen đúng interface/port và network cho phép.** `ports` chỉ cần khi publish từ container ra host; nó không bắt buộc cho traffic nội bộ trên network chung.

**Câu hỏi 3:** Trong Nginx có `location /api/ { proxy_pass http://api:8000/; }`. Khi client gọi `/api/items`, backend nhận đường dẫn nào? **Thông thường `/items`** trong ngữ cảnh location tiền tố đơn giản này, do `/api/` bị thay bằng `/`. Nếu backend kỳ vọng `/api/items`, cần điều chỉnh quy tắc chuyển URI.

**Câu hỏi 4:** `/health` ở proxy trả `200` nhưng `/api/` trả `502`. Có thể kết luận toàn bộ stack khỏe không? **Không.** Proxy đang hoạt động ở listener nhưng upstream có thể chưa sẵn sàng, không phân giải được, không kết nối được hoặc trả phản hồi không hợp lệ; cần kiểm tra proxy logs và thử trực tiếp từ proxy tới API.

**Câu hỏi 5:** Sau khi backend bị recreate, proxy đôi khi trả `502` dù tên service `api` vẫn hợp lệ. Vì sao? **Có thể proxy đang giữ IP cũ** do cách Nginx resolve upstream khi nạp cấu hình. Cần kiểm tra logs, reload theo hướng dẫn lab hoặc cấu hình service discovery/DNS động phù hợp với môi trường triển khai.

**Câu hỏi 6:** Để người ngoài truy cập được, có nên đổi `127.0.0.1:8088:80` thành `8088:80` rồi coi đó là đủ bảo mật? **Không.** Việc mở host binding chỉ là một bước; còn cần DNS, firewall, HTTPS, quyền truy cập, quản lý secrets và chính sách vận hành.

**Kết luận:** Reverse proxy giúp nhiều service Compose chia sẻ **một điểm truy cập** mà không cần publish từng backend ra host. Thiết kế đúng là để client gọi proxy qua host port, để proxy gọi backend qua **tên service và cổng container**, giới hạn network/phạm vi publish, kiểm tra readiness và bảo vệ TLS/auth khi công khai. Cấu hình route phải được kiểm thử ở cả lớp proxy lẫn backend, nhất là khi thay đường dẫn, recreate container hoặc mở rộng số replica.
