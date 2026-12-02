# Sử dụng internal network và kiểm tra phạm vi kết nối thực tế

## Mục tiêu bài học

Trong chương **Mạng và phân giải tên** thuộc module **DEVOPS_DOCKER_COMPOSE**, một stack phát triển hoặc kiểm thử tích hợp có thể gồm API, frontend, Redis, database và các worker. Các service không nhất thiết cần giao tiếp trực tiếp với nhau hoặc truy cập Internet. Khi để tất cả service trên cùng một mạng mặc định, việc phân giải DNS và kết nối nội bộ thường quá rộng so với nhu cầu thực tế.

Docker Compose cho phép khai báo nhiều mạng và gắn từng service vào đúng mạng cần dùng. Với thuộc tính **`internal: true`**, Compose yêu cầu Docker tạo một mạng **cô lập kết nối bên ngoài**. Tuy nhiên, thuộc tính này không tự biến stack thành một hệ thống bảo mật hoàn chỉnh, và cũng không bảo đảm một service tham gia thêm mạng khác sẽ không có đường ra ngoài.

Sau bài này, bạn có thể:

- Phân biệt mạng mặc định, mạng tự đặt và **internal network** trong Compose.
- Giải thích phạm vi phân giải **DNS theo tên service** và kết nối TCP theo **mạng dùng chung**.
- Thiết kế mô hình `frontend` / `backend`, trong đó Redis chỉ ở backend, API nối cả hai mạng.
- Quan sát chính xác ai có thể phân giải `api` và `cache`, ai có thể kết nối Redis, cũng như điều kiện để container có đường ra ngoài.
- Phân biệt `ports`, `expose`, `networks`, `internal`, `aliases` và `depends_on`.
- Kiểm tra mô hình, network membership, DNS và TCP bằng lệnh `docker compose` cùng công cụ Python có sẵn trong image.
- Nhận diện các giới hạn bảo mật, lỗi cấu hình thường gặp và cách dọn tài nguyên mà không xóa dữ liệu.

**Ý chính:** `internal: true` là thuộc tính của **một network**, không phải thuộc tính “cấm mọi truy cập” của service. Phạm vi kết nối thực tế phụ thuộc **toàn bộ các mạng service đã tham gia**, port publishing, cấu hình ứng dụng và môi trường Docker Engine.

## 1. Từ mạng mặc định đến mạng có phân vùng

Nếu không khai báo `networks`, Compose thường tạo một mạng dạng bridge cho project, ví dụ `shop_default`:

~~~yaml
services:
  api:
    image: nginx:alpine

  cache:
    image: redis:7-alpine
~~~

Hai service `api` và `cache` cùng gắn vào network mặc định. Từ container `api`, hostname `cache` có thể được Docker DNS phân giải thành địa chỉ container Redis. Không cần tự tính IP hoặc tạo `links`.

Nhưng nếu chúng cùng một mạng, **cả hai đều là thành viên của miền giao tiếp đó**. Khi thiết kế ứng dụng có phần công khai và phần lưu trữ nội bộ, ta thường muốn phân vùng:

~~~mermaid
flowchart LR
    U["Host / người dùng"] -->|"127.0.0.1:18097"| A["api<br/>frontend + backend"]
    F["frontend_probe<br/>chỉ frontend"] --- FN["frontend<br/>bridge thông thường"]
    A --- FN
    A --- BN["backend<br/>internal: true"]
    B["backend_probe<br/>chỉ backend"] --- BN
    R["cache / Redis<br/>chỉ backend"] --- BN
~~~

Trong mô hình trên:

- `api` là **service hai mạng** (*multi-homed*): nhận HTTP qua frontend và kết nối Redis qua backend.
- `cache` chỉ tham gia mạng backend có `internal: true`; không publish Redis port ra host.
- `frontend_probe` chỉ ở frontend, vì vậy không phải thành viên của mạng backend.
- `backend_probe` chỉ ở backend, có thể kiểm tra Redis nhưng không có kết nối bên ngoài theo mạng bridge thông thường.
- Hai probe chỉ phục vụ kiểm thử; không đại diện cho người dùng cuối và không có quyền Docker trên host.

## 2. `internal: true` thực sự có nghĩa gì?

Cú pháp:

~~~yaml
networks:
  backend:
    internal: true
~~~

Theo Compose Specification, `internal` chỉ định tạo một mạng **externally isolated**. Khi dùng network bridge do Docker Engine quản lý, các container **chỉ** nối vào mạng internal có thể giao tiếp với nhau trong mạng đó nhưng không có kết nối ra những mạng bên ngoài qua cơ chế định tuyến/NAT thông thường.

Điểm cần phân biệt:

| Tình huống | Kỳ vọng về mạng |
| --- | --- |
| `cache` và `worker` cùng nối `backend` internal | Có thể phân giải tên service và kết nối TCP tới cổng đang lắng nghe |
| `frontend_probe` chỉ nối `frontend`, còn `cache` chỉ nối `backend` | Không có mạng dùng chung trực tiếp; DNS tên `cache` không thuộc phạm vi của probe frontend |
| `backend_probe` chỉ nối `backend` internal | Không có đường kết nối ra bên ngoài theo cơ chế bridge thông thường |
| `api` nối đồng thời `frontend` và `backend` | Có đường liên lạc với cả hai mạng; **vẫn có thể có egress qua frontend** |
| Host có quyền điều khiển Docker Engine | Vẫn có thể `docker compose exec`, `inspect`, thay đổi network và cấu hình container | 
| Ứng dụng API chủ động gửi truy vấn Redis rồi trả dữ liệu cho HTTP client | Client vẫn có thể truy cập thông tin Redis **gián tiếp qua API** nếu mã nguồn cho phép |

Do vậy, mạng internal giúp **giảm đường kết nối không cần thiết**, không thay thế xác thực, phân quyền, chính sách firewall của tổ chức, bảo vệ secrets, giới hạn quyền Docker hoặc kiểm tra nghiệp vụ.

### Internal network không đồng nghĩa “không ai đọc được dữ liệu”

Nếu Redis có mật khẩu hoặc dữ liệu quan trọng, không nên chỉ dựa vào `internal: true` để bảo vệ. Bất kỳ container nào được nối vào chính mạng đó (và có công cụ, quyền phù hợp) vẫn có thể thử truy cập Redis. Người có quyền quản trị Docker cũng có thể tạo container chẩn đoán, thực thi lệnh hoặc thay đổi kết nối mạng.

**Nguyên tắc thực hành:** tách mạng theo mức cần kết nối, không publish cổng backend nếu không cần, đồng thời dùng xác thực và quản lý secrets cho các service có dữ liệu nhạy cảm.

## 3. Service discovery và DNS chỉ có hiệu lực trong phạm vi mạng

Trên mạng Docker do người dùng tạo (như các mạng Compose), Docker cung cấp DNS nội bộ. Container gắn cùng mạng có thể phân giải nhau bằng **tên service** hoặc **network alias**.

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      - frontend
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
~~~

Đối với cấu hình này:

- Từ `api`, hostname `cache` có thể phân giải được vì cả hai gắn `backend`.
- Từ service chỉ gắn `frontend`, hostname `cache` thường **không phân giải** được qua Docker DNS của mạng đó.
- Từ `cache`, hostname `api` phân giải được qua mạng backend.
- Cổng Redis để kết nối **giữa container** là `6379`; không cần `ports: "6379:6379"`.

**Tên service là định danh kết nối ổn định hơn IP**: khi Compose tạo lại container, địa chỉ IP có thể thay đổi, nhưng service vẫn được phát hiện theo tên nếu có mạng dùng chung. Mã nguồn cần xử lý reconnect hoặc tra cứu DNS lại khi kết nối cũ bị đóng.

### Phân giải DNS khác với kết nối thành công

Một phép kiểm tra như:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

chỉ cho thấy DNS trả về địa chỉ. Nó **không** chứng minh Redis đang lắng nghe, TCP đến được cổng, xác thực thành công hoặc ứng dụng biết sử dụng Redis.

Một phép kiểm tra TCP:

~~~bash
docker compose exec api python -c "import socket; s=socket.create_connection(('cache',6379),3); print('tcp-ok',s.getpeername()); s.close()"
~~~

cho thấy container `api` có thể mở kết nối tới service `cache` tại cổng đó. Việc Redis thực sự phản hồi lệnh cần được kiểm tra riêng, ví dụ `redis-cli PING`.

### Network alias có phạm vi theo mạng

~~~yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - redis-internal

networks:
  backend:
    internal: true
~~~

Các container thuộc `backend` có thể dùng `cache` hoặc `redis-internal`. Alias chỉ có hiệu lực trên mạng đã khai báo. Một alias có thể được dùng bởi nhiều container/service trong cùng mạng, khi đó **không được bảo đảm** nó luôn phân giải đến một container cụ thể. Tránh dùng alias trùng nhau cho những service có ý nghĩa khác nhau.

`hostname:` điều chỉnh hostname của container, `container_name:` đặt tên container ở cấp Docker Engine, còn `aliases:` đặt tên bổ sung **theo network**; không xem chúng là ba cách hoàn toàn tương đương để tạo tên service. Đặc biệt, `container_name` tĩnh gây khó khăn khi scale service.

## 4. Tách biệt ba câu hỏi: network, port và ứng dụng

Xét ba cấu hình:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks: [frontend, backend]
    ports:
      - "127.0.0.1:18097:8000"

  cache:
    image: redis:7-alpine
    networks: [backend]
    expose:
      - "6379"

networks:
  frontend: {}
  backend:
    internal: true
~~~

| Thành phần | Compose/Docker làm gì? | Điều **không tự xảy ra** |
| --- | --- | --- |
| `networks: [backend]` | Gắn container vào backend | Ứng dụng không tự kết nối service khác |
| `internal: true` | Yêu cầu network cô lập bên ngoài | Không tự hạn chế truy cập từ container **cùng backend** |
| `expose: ["6379"]` | Mô tả cổng nội bộ được service sử dụng | Không publish ra host; không là firewall giữa các container cùng mạng |
| `ports: ["127.0.0.1:18097:8000"]` | Publish cổng host loopback 18097 tới cổng container 8000 | Không làm tiến trình Python tự lắng nghe cổng 8000 |
| `depends_on:` | Điều phối thứ tự vòng đời; có thể chờ healthcheck | Không bảo đảm kết nối bền vững hoặc tự bật retry trong ứng dụng |
| `healthcheck:` | Chạy phép kiểm tra đã khai báo | Không xác nhận toàn bộ nghiệp vụ hoặc quyền truy cập |

Với backend, thường **không cần khai báo `ports` và cũng không cần `expose`** để hai container cùng mạng giao tiếp. Service cần chủ động lắng nghe cổng; DNS và mạng là điều kiện cần, không phải điều kiện đủ.

Địa chỉ host `127.0.0.1` trong phần `ports` chỉ giới hạn vị trí bind của published port theo khả năng của Docker/host. Nó không có nghĩa ứng dụng được chạy ở `127.0.0.1` **bên trong container**. Trong lab, Python sẽ lắng nghe `0.0.0.0:8000` để nhận kết nối từ Docker network.

## 5. Bài thực hành: phân vùng frontend/backend và kiểm tra thật

Bài lab dùng bốn service:

1. `api`: Python HTTP server có mã gọi Redis `PING`, nối cả frontend lẫn backend.
2. `cache`: Redis với AOF và named volume, **chỉ** nối backend internal.
3. `frontend_probe`: Python chỉ nối frontend để kiểm tra DNS/HTTP; không thể gọi Redis qua tên service backend khi không có mạng dùng chung.
4. `backend_probe`: Python chỉ nối backend để kiểm tra DNS/TCP Redis và đường ra ngoài.

Đây là **môi trường lab**, không phải cấu hình production. Redis không đặt mật khẩu để thuận tiện minh họa phạm vi mạng; trong hệ thống thật cần cấu hình xác thực, quản lý secrets, chính sách truy cập và monitoring phù hợp.

**Điều kiện:** Docker Engine/Desktop đang chạy, `docker compose version` dùng được, có kết nối để tải image lần đầu; cổng TCP 18097 trên host chưa bị chiếm. Tạo thư mục lab riêng, không dùng dữ liệu có giá trị.

### Bước 1: Tạo file `compose.yaml`

~~~yaml
name: internal-net-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import socket
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                try:
                    with socket.create_connection(("cache", 6379), timeout=3) as conn:
                        conn.sendall(b"PING\r\n")
                        answer = conn.recv(64).decode("utf-8").strip()
                    body = ("api=ok\nredis=" + answer + "\n").encode("utf-8")
                    code = 200
                except OSError as exc:
                    body = ("cache-error: " + type(exc).__name__ + "\n").encode("utf-8")
                    code = 503
                self.send_response(code)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18097:8000"
    networks:
      - frontend
      - backend
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 4s
      retries: 3

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  frontend_probe:
    image: python:3.12-alpine
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - frontend

  backend_probe:
    image: python:3.12-alpine
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true

volumes:
  redis_data:
~~~

Trong file này, vì mọi service đã gắn network **tường minh**, chúng không được tự động gắn thêm mạng `default` của project. Hai network được Compose tạo và đặt tên có tiền tố project, ví dụ `internal-net-lab_frontend` và `internal-net-lab_backend`.

**Tại sao API nối hai mạng?** API là thành phần được phép nhận yêu cầu HTTP từ phía frontend và gọi Redis ở phía backend. Mô hình mạng không cản API làm cầu nối **ở tầng ứng dụng**; việc API có tiết lộ dữ liệu nhạy cảm hay không phụ thuộc mã nguồn, xác thực và phân quyền.

### Bước 2: Kiểm tra cấu hình trước khi chạy

~~~bash
docker compose config --quiet
docker compose config
docker compose config --services
~~~

Ở đầu ra `config`, xác nhận:

- `backend.internal: true`.
- `frontend.internal` không bật và có driver bridge.
- `api` nằm trên cả hai mạng, `cache` chỉ ở backend.
- `frontend_probe` chỉ ở frontend; `backend_probe` chỉ ở backend.
- Redis **không** có `ports:` publish lên host.
- API publish `127.0.0.1:18097` tới cổng 8000 của container.

`docker compose config` xác nhận **mô hình cấu hình**, nhưng chưa chứng minh Docker Engine tạo network thành công hoặc HTTP/TCP thực sự hoạt động.

### Bước 3: Khởi động và xác nhận dịch vụ chạy

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=25 api
docker compose exec cache redis-cli PING
~~~

Kết quả Redis thường là `PONG`. Healthcheck của Redis cần đạt healthy trước khi API được Compose khởi động theo `depends_on.condition: service_healthy`. API cũng có healthcheck riêng dựa vào HTTP endpoint mà mã Python thực hiện Redis `PING`.

Trên host đang chạy Docker, thử:

~~~bash
curl http://127.0.0.1:18097/
~~~

Kết quả kỳ vọng:

~~~text
api=ok
redis=+PONG
~~~

Dòng `redis=+PONG` là phản hồi Redis dạng inline protocol từ **mã Python API**, không phải Compose tự kết nối Redis.

Nếu `curl` không có trong shell, có thể mở `http://127.0.0.1:18097/` bằng trình duyệt. Với Docker Engine từ xa, `127.0.0.1` ở máy người dùng không nhất thiết là host Docker remote; khi đó phải kiểm tra địa chỉ và chính sách publish phù hợp.

### Bước 4: Xác minh DNS và HTTP từ frontend

~~~bash
docker compose exec frontend_probe python -c "import socket; print('api=', socket.gethostbyname('api'))"
docker compose exec frontend_probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/',timeout=5).read().decode())"
~~~

Hai lệnh kỳ vọng thành công: `frontend_probe` và `api` có **mạng frontend dùng chung**. HTTP `api:8000` sử dụng **cổng container**, không phải host port 18097.

Thử phân giải Redis từ frontend:

~~~bash
docker compose exec frontend_probe python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

**Lệnh này được chủ đích dự kiến thất bại**, thường bằng `socket.gaierror`, vì `cache` chỉ đăng ký trên backend và không có network chung với `frontend_probe`. Một phép thử thất bại như vậy là kết quả cần quan sát, **không phải lý do để thêm `cache` vào frontend cho tiện**.

Lưu ý: DNS có thể bị ảnh hưởng nếu bạn tự cấu hình `extra_hosts`, alias hoặc DNS ngoài. Trong lab này không có những ngoại lệ đó.

### Bước 5: Xác minh kết nối Redis từ backend

~~~bash
docker compose exec backend_probe python -c "import socket; print('cache=', socket.gethostbyname('cache'))"
docker compose exec backend_probe python -c "import socket; s=socket.create_connection(('cache',6379),3); print('tcp-ok',s.getpeername()); s.close()"
docker compose exec backend_probe python -c "import socket; print('api=', socket.gethostbyname('api'))"
~~~

Cả `backend_probe`, `cache` và `api` cùng tham gia backend nên việc phân giải service và kết nối Redis TCP 6379 thường thành công. Phép thử TCP không gửi lệnh Redis; hãy dùng `docker compose exec cache redis-cli PING` khi muốn xác minh ứng dụng Redis.

Đây là bằng chứng rằng `internal: true` **không cấm giao tiếp nội bộ trong chính network đó**.

### Bước 6: Quan sát trạng thái internal và thành viên từng mạng

~~~bash
docker network ls --filter "label=com.docker.compose.project=internal-net-lab"
docker network inspect internal-net-lab_backend --format '{{.Internal}}'
docker network inspect internal-net-lab_backend --format '{{range .Containers}}{{println .Name}}{{end}}'
docker network inspect internal-net-lab_frontend --format '{{range .Containers}}{{println .Name}}{{end}}'
~~~

Dự kiến:

- `.Internal` của network `internal-net-lab_backend` trả `true`.
- Backend liệt kê `api`, `cache`, `backend_probe` (tên container thực tế có tiền tố project và hậu tố bản sao).
- Frontend liệt kê `api`, `frontend_probe`.
- `cache` không xuất hiện là thành viên của frontend.

Lệnh `docker network inspect` là bằng chứng **network membership/thuộc tính**. Kết quả truy vấn DNS/TCP ở hai bước trước là bằng chứng **hành vi kết nối thực tế**. Nên kết hợp cả hai thay vì suy đoán theo một dòng YAML.

### Bước 7: Kiểm tra egress khi chỉ có internal network

Để thử đường kết nối tới một địa chỉ IP công khai (không phụ thuộc DNS phân giải tên), chạy **cùng một phép thử** từ hai probe:

~~~bash
docker compose exec frontend_probe python -c "import socket; s=socket.create_connection(('1.1.1.1',443),4); print('frontend-egress-ok'); s.close()"
docker compose exec backend_probe python -c "import socket; s=socket.create_connection(('1.1.1.1',443),4); print('backend-egress-ok'); s.close()"
~~~

Trong môi trường bridge Docker thông thường, nếu host có kết nối ra ngoài:

- `frontend_probe` ở mạng bridge không internal **có thể** thiết lập TCP ra Internet.
- `backend_probe` chỉ ở mạng internal thường **không có đường egress ra ngoài**, nên lệnh thứ hai có thể báo network unreachable hoặc timeout.

**Diễn giải thận trọng:** nếu **cả hai** lệnh đều thất bại, có thể host, VPN, proxy, firewall, NAT hoặc môi trường CI đã chặn kết nối Internet. Đây **không** phải bằng chứng riêng rằng `internal: true` đang hoạt động. Ngược lại, kết quả trong Docker Desktop, Engine remote hoặc network driver khác có thể khác; cần đối chiếu `docker network inspect` và chính sách mạng thực tế.

Không dùng kiểm thử với một IP công khai đơn lẻ để khẳng định bảo mật. Khi cần chính sách egress nghiêm ngặt, kết hợp quy tắc mạng/firewall, quyền truy cập container, service authentication và kiểm thử ở đúng môi trường triển khai.

### Bước 8: Chứng minh giới hạn của service nối nhiều mạng

API đang ở cả frontend và backend. Từ API, kiểm tra hostname Redis:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Tên `cache` phải phân giải do API thuộc backend. Nếu `api` có đường egress qua frontend, việc backend là internal **không tự khóa toàn bộ egress của API**. Chính sách truy cập cần đánh giá tất cả network attachments của service, không chỉ một network.

Về mặt ứng dụng, client HTTP có thể gián tiếp nhận kết quả Redis thông qua API dù client không nối backend. Trong lab, API cố ý trả `redis=+PONG` để minh họa điều đó. Ở production, API phải giới hạn endpoint và dữ liệu trả về theo kiểm soát xác thực/phân quyền.

### Bước 9: Thử thay đổi sai để thấy hậu quả

**Đây là phép thử tùy chọn; lưu lại Compose file ban đầu trước khi sửa.**

Thử gỡ `backend` khỏi `api.networks`:

~~~yaml
# Chỉ phần api.networks sau khi sửa thử:
networks:
  - frontend
~~~

Chạy:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
~~~

Cấu hình YAML vẫn có thể **hợp lệ**, nhưng API không còn cùng network với Redis. Khi gọi `http://127.0.0.1:18097/`, mã Python bắt lỗi DNS/TCP và có thể trả `503 cache-error: gaierror`; healthcheck API cũng có thể chuyển `unhealthy`.

**Kết luận:** không có mạng dùng chung là một lỗi về topology; Compose không thể tự “sửa” logic API. Khôi phục mạng backend cho `api`, chạy `docker compose up -d` để áp dụng và kiểm tra endpoint trở lại.

### Bước 10: Kiểm tra dữ liệu bền vững và dọn lab

Ghi một giá trị Redis:

~~~bash
docker compose exec cache redis-cli SET network_lesson "stored-in-volume"
docker compose exec cache redis-cli GET network_lesson
~~~

Giữ dữ liệu, dọn container/network:

~~~bash
docker compose down
~~~

Sau `down`, named volume `redis_data` mặc định vẫn tồn tại. Khởi động lại bằng `docker compose up -d`, rồi `GET network_lesson` vẫn có thể trả `"stored-in-volume"` nhờ Redis AOF và volume được dùng lại.

Chỉ khi chắc chắn dữ liệu lab có thể xóa, dùng:

~~~bash
docker compose down -v
~~~

Tùy chọn `-v` có thể **xóa named volume cùng dữ liệu**, không phải điều kiện cần để dọn network. Không dùng `-v` cho database cần sao lưu.

## 6. Những hiểu nhầm thường gặp

### Hiểu nhầm 1: “Internal network chặn mọi service giao tiếp với nhau”

Không đúng. Internal network chủ yếu giới hạn đường kết nối **ra bên ngoài mạng**; các container **cùng internal network** vẫn có thể trao đổi qua cổng mà ứng dụng thực sự lắng nghe.

### Hiểu nhầm 2: “API nằm trên backend internal thì chắc chắn không ra Internet”

Không đúng nếu API đồng thời tham gia frontend không internal. Service nhiều network có thể có đường ra ngoài qua network khác. Kiểm tra **toàn bộ** `services.api.networks`.

### Hiểu nhầm 3: “Thêm `expose: [6379]` là cấu hình firewall”

Không đúng. `expose` không tạo giới hạn bảo mật giữa các container cùng network; Docker network attachment, firewall và ứng dụng mới là các yếu tố thực sự ảnh hưởng đến kết nối.

### Hiểu nhầm 4: “Không có `ports` thì container khác cũng không thể gọi Redis”

Không đúng. `ports` dùng cho **publish lên host**, không cần cho kết nối giữa container thuộc cùng Docker network. Client nên dùng `cache:6379` theo tên service và **container port**.

### Hiểu nhầm 5: “DNS phân giải `cache` tức là Redis có thể dùng được”

Không đủ. Cần kiểm tra TCP, Redis `PING`, xác thực và logic ứng dụng. Healthcheck chỉ đo điều đã khai báo, không chứng minh toàn bộ nghiệp vụ.

### Hiểu nhầm 6: “`localhost` trong API nghĩa là Redis”

Sai. `localhost` hoặc `127.0.0.1` trong container API trỏ về **chính container API**, không tự trỏ tới service Redis. Dùng `cache:6379` cho service Redis trên mạng dùng chung.

### Hiểu nhầm 7: “Hai Compose project có service tên `cache` sẽ luôn thấy nhau”

Không đúng. Service discovery phụ thuộc **network được dùng chung**, không chỉ trùng tên service. Với default network riêng theo project, hai project thường cô lập. Nếu kết nối cả hai project vào cùng external network, các service có thể thấy nhau; alias trùng tên trên mạng chung có thể làm kết quả phân giải không như mong muốn.

### Hiểu nhầm 8: “Container `cache` không thấy từ frontend DNS nghĩa là bí mật đã an toàn”

Không đủ. DNS chỉ là một phần của đường kết nối. Container có quyền Docker, ứng dụng API cho phép truy xuất gián tiếp, mount chung, cấu hình host/network khác hoặc lỗ hổng ứng dụng đều có thể làm thay đổi ranh giới truy cập. Bảo vệ secrets cần biện pháp riêng.

## 7. Bảng chẩn đoán khi mạng thực tế khác kỳ vọng

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `socket.gaierror` với `cache` | Container thử không cùng network với `cache` | `docker compose config`, `docker network inspect`, kiểm tra `networks:` |
| DNS thành công nhưng TCP `cache:6379` thất bại | Redis chưa lắng nghe, unhealthy, sai port hoặc có hạn chế mạng | `docker compose ps`, `logs cache`, `redis-cli PING` |
| Từ host không gọi được `api` | Port mapping sai, bind sai địa chỉ, ứng dụng không lắng nghe hoặc cổng bị chiếm | Kiểm tra `ports`, `ps`, `logs api`, thử nội bộ rồi thử host |
| `api` báo 503 sau khi đổi network | API không còn thuộc backend nên không gọi được Redis | Khôi phục `api.networks: [frontend, backend]` |
| Backend-only vẫn phân giải hostname của một service “ngoài” | Cấu hình thực tế có network chung, alias, `extra_hosts` hoặc DNS khác | Kiểm tra `config`, `network inspect`, `/etc/hosts` và resolver |
| Backend-only không ra Internet nhưng frontend-only cũng không ra | Host/CI có thể chặn outbound hoặc route/DNS có sự cố | So sánh hai probe với cùng đích; kiểm tra hạ tầng host |
| API vẫn ra Internet dù backend internal | API còn nối frontend không internal | Kiểm tra tất cả network attachments và route |
| `cache` bị truy cập từ project khác | Có external network chung, port publish hoặc container nối thêm mạng | Kiểm tra `networks`, `external`, `ports`, `docker network inspect` |
| Đã sửa Compose nhưng kết quả cũ | Container chưa được tạo lại hoặc chạy sai project/file | Kiểm tra `docker compose config`, `up -d`, `-p`, `-f` |
| Sau `down` dữ liệu Redis vẫn còn | Named volume được giữ mặc định | Đây là hành vi dự kiến; chỉ xóa volume khi được phép |
| `docker network inspect` báo không có mạng | Tên project khác, network chưa tạo hoặc đang chạy sai Docker context | `docker context show`, `docker compose ls`, `docker network ls` |

### Quy trình kiểm tra ngắn

~~~bash
# Lớp 1: Compose đã hiểu topology nào?
docker compose config
docker compose config --services

# Lớp 2: Container và mạng đã được tạo ra sao?
docker compose ps -a
docker network ls --filter "label=com.docker.compose.project=internal-net-lab"
docker network inspect internal-net-lab_backend

# Lớp 3: DNS, TCP và ứng dụng thực sự đáp ứng ra sao?
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
docker compose exec api python -c "import socket; s=socket.create_connection(('cache',6379),3); print(s.getpeername()); s.close()"
docker compose exec cache redis-cli PING
~~~

Việc kiểm tra phải đi từ **mô hình** đến **trạng thái network** rồi đến **kết nối thực tế**. Không nên thay đổi security boundary chỉ để làm một phép thử DNS hết lỗi nếu thiết kế ban đầu chủ định hạn chế kết nối.

## 8. Hướng dẫn thiết kế cho môi trường phát triển và kiểm thử tích hợp

1. **Phân chia theo luồng giao tiếp cần thiết:** frontend/proxy có thể chỉ ở mạng client-facing, API ở cả frontend/backend, database hoặc cache chỉ ở backend.
2. **Đặt `internal: true` cho backend khi cần ngăn egress từ container chỉ thuộc backend**, rồi kiểm chứng thực tế trên đúng Docker Engine và network driver.
3. **Không publish port backend nếu không cần.** Dùng service name và container port để trao đổi nội bộ; khi phải truy cập database từ host để debug, cân nhắc giải pháp tạm thời có kiểm soát, tránh mở rộng mặc định.
4. **Tránh IP tĩnh** làm điểm kết nối ứng dụng. Dùng tên service, xử lý DNS thay đổi/reconnect và healthcheck.
5. **Chỉ gắn đúng network cần dùng:** một service hai mạng có thể trở thành cầu nối nghiệp vụ giữa hai vùng, nên cần xác thực, giới hạn endpoint và kiểm soát dữ liệu trả về.
6. **Không coi network là secret store hoặc access control hoàn chỉnh.** Redis/database cần thiết kế xác thực, least privilege, secrets, logging và backup riêng.
7. **Kiểm soát tên project và external network:** project name khác nhau thường tạo network riêng; network khai báo `external: true` có thể nối nhiều project lại. Không dùng tên external chung một cách vô ý.
8. **Kiểm chứng cả truy cập thành công và truy cập bị từ chối:** thử từ probe ở frontend, backend và host. Cần biết phép thử nào dự kiến thất bại để không biến lỗi dự kiến thành lý do mở mạng.
9. **Giới hạn độ tin cậy của phép thử egress đơn lẻ:** việc không nối được một IP công khai có thể do host hoặc môi trường CI; so sánh từ network không internal và kiểm tra chính sách host.
10. **Dọn dữ liệu đúng vòng đời:** `down` gỡ container và network của project, nhưng named volume được giữ; `down -v` có thể làm mất dữ liệu.

### Vấn đề đặc biệt: `network_mode`

Trong Compose, `network_mode: host` dùng network stack của host, không hoạt động theo quy tắc kết nối service-name trên các mạng bridge do Compose tạo. `network_mode: none` vô hiệu hóa mạng của container. Không trộn tùy tiện `network_mode` với `networks` trên cùng service: chúng diễn đạt những cơ chế khác nhau, và một số kết hợp bị Compose từ chối.

Với nhu cầu phân vùng frontend/backend thông thường, dùng `networks:` tường minh như lab sẽ trực quan và dễ kiểm tra hơn `network_mode: host`.

## 9. Bài tập tự kiểm tra

**Câu 1.** Một Redis service chỉ nối `backend` có `internal: true`. Một service khác cũng thuộc `backend` có phân giải và kết nối Redis được không?  
**Đáp án:** Có thể, nếu Redis đang lắng nghe đúng cổng và không có hạn chế bổ sung. Internal không chặn kết nối giữa các thành viên cùng mạng.

**Câu 2.** Service `frontend_probe` chỉ nối `frontend`, Redis chỉ nối `backend`. Vì sao `gethostbyname('cache')` thường thất bại?  
**Đáp án:** Vì hai container không có mạng Docker dùng chung, tên service Redis không nằm trong phạm vi DNS của frontend.

**Câu 3.** Nếu API nối cả frontend và backend, `internal: true` của backend có bảo đảm API không ra Internet không?  
**Đáp án:** Không. API có thể có đường egress qua frontend không internal.

**Câu 4.** Có cần `ports: ["6379:6379"]` để API gọi Redis không?  
**Đáp án:** Không. API chỉ cần cùng network với Redis và dùng `cache:6379`. Publish port là để tạo đường truy cập từ host/ngoài mạng.

**Câu 5.** `socket.gethostbyname('cache')` thành công nhưng `socket.create_connection(('cache',6379),3)` lỗi. Nên làm gì?  
**Đáp án:** DNS đã hoạt động; kiểm tra Redis running/healthy, cổng lắng nghe, logs và các hạn chế kết nối tiếp theo.

**Câu 6.** Vì sao phép thử TCP tới `1.1.1.1:443` thất bại từ backend không đủ khẳng định toàn bộ hệ thống được bảo mật?  
**Đáp án:** Nó có thể thất bại do host hoặc mạng ngoài chặn, và chỉ kiểm tra một đường kết nối. Cần kiểm tra network membership, route, các service đa mạng, quyền host và chính sách ứng dụng.

**Câu 7.** Hai project cùng có service tên `cache` có tự phân giải được nhau không?  
**Đáp án:** Không, nếu chúng ở các network project riêng. Chỉ khi dùng chung network hoặc có cấu hình kết nối khác mới có khả năng liên lạc.

**Câu 8.** Tại sao API vẫn có thể trả dữ liệu từ Redis cho người dùng dù người dùng không ở backend?  
**Đáp án:** API tham gia cả hai mạng và chủ động gọi Redis rồi gửi kết quả về HTTP. Network segmentation không thay thế phân quyền ở API.

**Câu 9.** Sau `docker compose down`, named volume Redis có mất không?  
**Đáp án:** Không theo mặc định. Cần chú ý `down -v` sẽ thêm thao tác xóa volume trong phạm vi Compose quản lý.

**Tóm lại:** `internal: true` giúp tạo mạng cô lập bên ngoài; **ai kết nối được ai** được quyết định bởi các mạng dùng chung, service discovery và cổng đang lắng nghe. Hãy kiểm chứng bằng cả `docker network inspect`, DNS, TCP và hành vi ứng dụng thay vì dựa vào một thuộc tính YAML.

## Tài liệu tham khảo

- Docker Docs — [Define and manage networks in Docker Compose](https://docs.docker.com/reference/compose-file/networks/): mạng mặc định, `internal: true`, `external`, network name và thuộc tính Compose.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): DNS theo tên service, phạm vi network, network internal, nhiều mạng, truy cập giữa các project và cách chẩn đoán.
- Docker Docs — [Service networks và aliases](https://docs.docker.com/reference/compose-file/services/#networks): các network service tham gia, alias theo network và giới hạn khi alias trùng.
- Docker Docs — [Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): phạm vi truy cập giữa containers, user-defined bridge và port publishing.
- Docker Docs — [Networking overview](https://docs.docker.com/engine/network/): DNS của Docker, tùy chọn network và cách quản lý kết nối.
- Docker Docs — [`docker network inspect`](https://docs.docker.com/reference/cli/docker/network/inspect/): kiểm tra thuộc tính và các container kết nối network.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/), [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): kiểm tra model và trạng thái runtime.
