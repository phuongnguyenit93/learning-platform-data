# Quy mô và tài nguyên

## Xử lý cổng host cố định khi có nhiều replica

Docker Compose có thể tạo nhiều container từ một service bằng lệnh **docker compose up --scale api=3**. Mỗi API replica có network namespace và địa chỉ IP riêng, vì vậy cả ba có thể cùng mở **cổng 8000 bên trong container**. Vấn đề xuất hiện khi mỗi replica đồng thời yêu cầu publish **cùng một host port cố định**, chẳng hạn:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

Khi scale thành ba, mỗi replica đều cố nhận binding **127.0.0.1:8080/TCP trên cùng máy host**. Một binding thông thường ở cùng IP host, cùng protocol và cùng số port không thể được Docker cấp cho nhiều container độc lập. Kết quả hay gặp là **port is already allocated**, **address already in use** hoặc một thông báo tương đương. Có thể một replica đã chạy trước khi container kế tiếp gặp lỗi.

**Giải pháp chính:** Để các API replica chỉ sử dụng **port nội bộ 8000** trên Docker network và tạo **một gateway/reverse proxy** duy nhất publish cổng host ổn định, chẳng hạn **127.0.0.1:8080**. Gateway kết nối tới service name **api** và lựa chọn các backend replica. Khi tăng từ một lên ba hoặc năm API replicas, cổng host vẫn do đúng **một gateway** quản lý.

Bài học thuộc chương **Quy mô và tài nguyên** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, dependencies, secrets, dữ liệu bền vững và xử lý sự cố; các ví dụ hướng đến môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo. Chủ đề này giải quyết chính xác **xung đột cổng host khi scale**, đồng thời liên hệ đến DNS, load balancing, resource usage và trạng thái ứng dụng.

### 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **container port**, **published host port**, **host IP**, **TCP/UDP** và tên service DNS.
2. Giải thích tại sao nhiều API replicas có thể dùng cổng container giống nhau nhưng không thể cùng giữ một cổng host cố định.
3. Dùng **docker compose config** phát hiện mapping host gây xung đột trước khi chạy.
4. Tái hiện có kiểm soát lỗi khi **--scale api=3** với service có **ports: 8090:8000** cố định.
5. Thiết kế **Nginx gateway** duy nhất publish **8080**, còn API replicas không có ports.
6. Scale API từ 1 lên 3 và 5 replica rồi quan sát số container và response hostname.
7. Sử dụng Docker service DNS, hiểu vì sao các container IP không nên được hardcode.
8. Phân biệt DNS/service discovery với phân phối request và cơ chế loại backend lỗi.
9. Dùng published **host port động** khi cần debug từng replica và truy vấn bằng **docker compose port --index**.
10. Tránh lỗi **container_name cố định**, **network_mode: host** và nhầm **expose** với **ports**.
11. Nhận diện hệ quả tăng CPU/RAM, database connections, session state và volume khi scale.
12. Dọn project lab an toàn mà không xóa dữ liệu bền vững.

### 2. Hai miền địa chỉ mạng: container và host

Giả sử ứng dụng HTTP trong API container lắng nghe:

~~~python
server = ThreadingHTTPServer(("0.0.0.0", 8000), handler)
~~~

Vì mỗi container thường có network namespace riêng, ta có thể hình dung:

~~~text
Container api-1: 172.x.x.2:8000/TCP
Container api-2: 172.x.x.3:8000/TCP
Container api-3: 172.x.x.4:8000/TCP
~~~

Các IP này chỉ mang tính minh họa, không phải địa chỉ cố định hay cấu hình nên dùng. Trong cùng Docker network, một container khác có thể gọi **api:8000** để tìm API qua service DNS.

Khi Compose khai báo:

~~~yaml
ports:
  - "127.0.0.1:8080:8000"
~~~

nó yêu cầu tạo đường truy cập từ **host**:

~~~text
Client host
    → 127.0.0.1:8080/TCP
    → một container API:8000/TCP
~~~

Mỗi replica có thể sở hữu port 8000 trong namespace riêng; nhưng tất cả cùng muốn chiếm **127.0.0.1:8080/TCP** trên host thì xung đột.

| Khái niệm | Ví dụ | Phạm vi |
|---|---|---|
| **Container port** | 8000/TCP | Network namespace của từng API container |
| **Container IP** | 172.x.x.y | Docker network, có thể đổi khi recreate |
| **Service DNS name** | api | Tên phân giải trên network Compose |
| **Published host port** | 8080/TCP | Cổng được cấp trên máy host |
| **Host bind address** | 127.0.0.1 | Interface host được phép nhận traffic |
| **Gateway container port** | 80/TCP | Port Nginx lắng nghe trong gateway |
| **Gateway host mapping** | 127.0.0.1:8080:80 | Đường vào cố định cho client host |
| **Upstream** | api:8000 | Dịch vụ đích trên network nội bộ |

**Quy tắc host binding:** Sự trùng lặp cần xét theo host IP, protocol và port. Một mapping **0.0.0.0:8080** thường chiếm cổng trên nhiều interface IPv4, nên nó có thể xung đột với mapping **127.0.0.1:8080**. Đừng cho rằng thay 127.0.0.1 bằng 0.0.0.0 sẽ sửa lỗi scale; việc đó còn có thể mở rộng bề mặt truy cập.

### 3. Ba loại cấu hình cổng cần phân biệt

**Không khai báo ports:**

~~~yaml
services:
  api:
    image: example/api:dev
~~~

API vẫn có thể lắng nghe trên container port 8000 và được các service chung network gọi qua **api:8000**. Không có cổng host cố định nào cần giữ cho mỗi replica.

**Chỉ khai báo expose:**

~~~yaml
services:
  api:
    image: example/api:dev
    expose:
      - "8000"
~~~

Trường **expose** mô tả cổng nội bộ, **không tạo published host port**. Trên user-defined network Compose, các service vẫn giao tiếp được ngay cả khi không khai báo expose, miễn ứng dụng lắng nghe và network cho phép. Không xem expose là firewall.

**Khai báo ports:**

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

Đây là yêu cầu publish host port cố định, gây xung đột khi áp dụng giống hệt cho nhiều API replicas.

**Lưu ý EXPOSE trong Dockerfile:** Câu lệnh **EXPOSE 8000** chỉ là metadata mô tả port image dự định sử dụng. Nó không đồng nghĩa tự publish 8000 của host. Do đó nhiều container cùng dùng một Dockerfile có EXPOSE 8000 là chuyện bình thường.

### 4. Vì sao lệnh scale có thể thất bại giữa chừng?

Với:

~~~yaml
services:
  api:
    build: ./api
    ports:
      - "127.0.0.1:8090:8000"
~~~

và lệnh:

~~~bash
docker compose up -d --build --scale api=3
~~~

Compose cần tạo ba containers cùng định nghĩa cổng. Tùy thứ tự và phiên bản, container đầu có thể bind 8090 thành công; container tiếp theo không thể lấy binding tương tự. Lệnh trả exit code khác 0.

Ví dụ loại thông báo thường gặp:

~~~text
Error response from daemon:
Bind for 127.0.0.1:8090 failed: port is already allocated
~~~

Chuỗi lỗi cụ thể thay đổi theo Docker Engine, platform và trạng thái host. **Không khẳng định tất cả container đã được rollback chỉ vì up thất bại.** Phải kiểm tra bằng **docker compose ps -a** rồi dọn đúng project thử.

Xung đột này **không phải giới hạn rằng Linux chỉ cho một tiến trình mở port 8000 trên mọi network namespace**. Nó là giới hạn cấp phát **published port trên cùng host** trong mô hình Compose sử dụng Docker port publishing.

### 5. Những chiến lược giải quyết

| Phương án | Host port mỗi API replica | Có một URL ổn định? | Phù hợp |
|---|---|---|---|
| API không publish cổng, test runner dùng api:8000 | Không có | Nội bộ qua service name | Integration test, worker, service-to-service |
| Một gateway duy nhất publish host port | API không publish; gateway có một cổng | **Có**, tại gateway | Local/CI và kiến trúc ingress |
| API publish host port động | Docker tự cấp một host port khác nhau cho mỗi replica | **Không** trực tiếp | Debug từng replica |
| Nhiều service riêng với host ports cố định khác nhau | Mỗi service một mapping | Không tự có một URL chung | Demo với số lượng instance nhỏ, cố định |
| Ingress/load balancer ngoài Docker host | Tùy kiến trúc | Có thể | Production nhiều host, HA và routing chuyên sâu |

Phương án được dùng trong lab chính là **một Nginx gateway + các API replicas nội bộ**. Đây là điểm cân bằng tốt để học Compose scaling: chỉ gateway giữ cổng host, còn mọi API replica có thể đồng nhất cấu hình.

**Không nên chỉ đổi 8090 thành 8091 trong YAML rồi scale tiếp.** Mỗi replica vẫn dùng **cùng mapping 8091** nên lỗi vẫn có thể xảy ra. Cần thay kiến trúc publish, không chỉ thay một con số.

### 6. Sơ đồ một điểm vào, nhiều backend

~~~mermaid
flowchart LR
    C["Client host<br/>127.0.0.1:8080"] --> G["Gateway Nginx<br/>container :80"]
    G --> D["Docker DNS<br/>service api"]
    D --> A1["api replica 1<br/>:8000"]
    D --> A2["api replica 2<br/>:8000"]
    D --> A3["api replica 3<br/>:8000"]
    A1 --> H["Mỗi replica có health riêng"]
    A2 --> H
    A3 --> H
~~~

Gateway là **một container riêng**. Nó được publish **127.0.0.1:8080:80**. Ba API replicas lắng nghe container port 8000 mà **không khai báo ports**. Gateway nhận diện API thông qua DNS của Docker network.

DNS trả về các địa chỉ dịch vụ có thể thay đổi khi scale. Tuy nhiên, **service discovery không phải bảo đảm load balancing hoàn hảo**. Proxy cần biết cách chọn backend, xử lý timeout/đứt kết nối và làm mới DNS. Khi cần HA thực sự, còn phải tránh gateway đơn lẻ trở thành điểm hỏng duy nhất.

### 7. Cấu trúc bài lab

Ta tạo project độc lập:

~~~text
compose-scaling-ports-lab/
├── compose.yaml
├── compose.fixed.yaml
├── compose.ephemeral.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── nginx/
    └── default.conf
~~~

Ba kiểu chạy:

- **Thí nghiệm A:** Base + **compose.fixed.yaml**, cố ý publish host 8090 ở mọi API replica để tái hiện lỗi.
- **Thí nghiệm B/C:** Chỉ **compose.yaml**, gateway publish 8080 và API scale 3 → 5 → 2.
- **Thí nghiệm D:** Base + **compose.ephemeral.yaml**, Docker cấp published host port động cho từng replica để debug.

Dùng project names khác nhau **ports-fixed**, **ports-scale**, **ports-ephemeral** nhằm tránh lẫn kết quả, nhưng lưu ý **project name khác nhau không tự giải quyết xung đột cổng host** nếu nhiều project vẫn publish cùng host port. Do đó các bước lab được chạy **tuần tự** và dọn project cũ trước khi bật project mới.

Điều kiện: Docker Engine hoạt động, Docker Compose plugin v2, editor và kết nối mạng để pull image lần đầu. Host TCP **8080** và **8090** cần rảnh. Chạy mọi lệnh bên dưới từ **compose-scaling-ports-lab**.

Kiểm tra:

~~~bash
docker version
docker compose version
docker info
~~~

### 8. Viết API trả hostname để phân biệt replica

Tạo **api/app.py**:

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


REPLICA = socket.gethostname()
STARTED = time.monotonic()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        if self.path == "/health":
            payload = {"status": "ok"}
        else:
            payload = {
                "service": "api",
                "replica": REPLICA,
                "pid": os.getpid(),
                "container_port": 8000,
                "uptime_seconds": round(time.monotonic() - STARTED, 1),
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(
        f"API listening 0.0.0.0:8000; replica={REPLICA}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Mỗi API container có một hostname do Docker cấp. **GET /** trả field **replica** nên bạn có thể quan sát các request đến những backend nào. **GET /health** trả 200 nếu HTTP server còn phục vụ.

Đây là server demo, **không phải ứng dụng production**. Nó không có authentication và chưa kiểm tra Redis/database; không publish nó trực tiếp ra Internet. Tên hostname chỉ là dấu vết runtime, không phải một định danh nghiệp vụ bền vững vì container có thể được tạo lại.

**Bind 0.0.0.0 là bắt buộc cho bài lab:** Gateway nằm trong container khác và phải gọi API qua IP mạng của API container. Nếu server chỉ bind **127.0.0.1:8000 bên trong api**, healthcheck localhost có thể đạt nhưng gateway lại kết nối thất bại.

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Nhắc lại: **EXPOSE 8000 không publish host port**, nên image này có thể dùng cho nhiều API replicas mà không tranh cổng host.

### 9. Viết Nginx gateway với Docker DNS

Tạo **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    # Resolver Docker trên user-defined network của Compose.
    resolver 127.0.0.11 valid=3s ipv6=off;

    location / {
        # Buộc lookup backend theo resolver thay vì pin IP lúc khởi tạo.
        set $backend api;
        proxy_pass http://$backend:8000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
~~~

Cách đọc:

1. **listen 80:** Nginx nghe cổng 80 trong gateway container.
2. **resolver 127.0.0.11:** sử dụng Docker embedded DNS khi chạy trên network do Compose tạo.
3. **set $backend api:** tên service đích ổn định trong Compose.
4. **proxy_pass http://$backend:8000:** proxy HTTP tới API container port 8000, không dùng host 8080.
5. **valid=3s:** yêu cầu thời gian cache DNS ngắn trong demo. Khi scale, gateway có thể cần một khoảng để nhìn thấy địa chỉ mới.
6. **proxy_connect_timeout/proxy_read_timeout:** tránh đợi upstream quá lâu khi kết nối không thành công.

Đây là một cách triển khai DNS-based reverse proxy cho lab. Khi Docker DNS trả nhiều địa chỉ, gateway có thể sử dụng nhiều backend được phân giải; tuy nhiên **không bảo đảm request phân phối đều theo số replica**. Caching, kết nối, thời điểm cập nhật DNS và lỗi upstream đều ảnh hưởng kết quả. Đối với production, cần đánh giá health-aware load balancing, retry chính xác, connection draining, TLS và telemetry.

**Không mount Docker socket vào Nginx trong lab.** Nếu dùng một reverse proxy có Docker provider tự khám phá container, quyền truy cập Docker socket cần được đánh giá như một quyền nhạy cảm, không phải thiết lập vô hại.

### 10. Tạo compose.yaml cơ sở

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      PYTHONUNBUFFERED: "1"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 5
      start_period: 5s

  gateway:
    image: nginx:1.27-alpine
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:80"
~~~

Giải thích các quyết định:

| Thành phần | Vai trò |
|---|---|
| **api.build** | Một image được dùng lại cho nhiều API replicas |
| **Không có api.ports** | Không có tranh chấp host port giữa các replicas |
| **api.healthcheck** | Mỗi container tự kiểm tra HTTP localhost của nó |
| **gateway.ports** | Chỉ gateway có mapping host cố định **8080** |
| **gateway.depends_on** | Compose chờ API healthy khi khởi tạo gateway theo dependency graph |
| **gateway.volumes** | Mount file cấu hình proxy read-only |
| **Không có container_name** | Cho phép Compose đặt tên nhiều API containers |
| **Không có shared writable volume trên API** | Tránh tạo thêm vấn đề đồng bộ dữ liệu trong lab |

Bài dùng **nginx:1.27-alpine** và **python:3.12-slim** làm ví dụ có thể pull. Với môi trường cần tái lập bit-by-bit, pin image digest và dùng quy trình cập nhật được quản lý. Một tag có thể trỏ đến bản image được cập nhật sau này.

**Phạm vi của depends_on:** Cơ chế **service_healthy** hỗ trợ thứ tự lúc khởi tạo, không phải một bộ controller liên tục restart gateway mỗi khi health của một API replica đổi. Nếu mất backend sau startup, phải có chiến lược phục hồi ở lớp proxy và ứng dụng.

### 11. Override cố ý gây lỗi host port

Tạo **compose.fixed.yaml**:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8090:8000"
~~~

File này không thay đổi gateway 8080. Nó chỉ thêm published host port 8090 vào **mỗi API replica** khi dùng chung file set với base. Dùng 8090 riêng giúp bạn thấy lỗi đến từ API scale, không phải gateway.

**Không dùng override này ngoài môi trường lab.** Cấu hình sai được giữ riêng trong file có tên rõ ràng, không đặt trong **compose.override.yaml** để tránh bị auto-nạp trong lần chạy Compose không có -f.

### 12. Override host port động

Tạo **compose.ephemeral.yaml**:

~~~yaml
services:
  api:
    ports:
      - "8000"
~~~

Mapping dạng **"8000"** cho phép Docker cấp **host port động** để publish container port 8000, khác với mapping cố định **"8090:8000"**.

Cần nhớ:

- Mỗi replica sẽ cần một host port khác nhau; Docker lựa chọn cổng trống theo cơ chế publish.
- Sau khi container bị recreate, host port có thể đổi.
- Mặc định host bind có thể trên wildcard interface như **0.0.0.0**, nghĩa là nhiều cổng được mở ra ngoài loopback. **Chỉ thử trong lab tin cậy** và kiểm tra bằng Docker CLI/firewall.
- Host port động không cung cấp một URL duy nhất cho khách hàng, nên không thay thế gateway.

### 13. Thí nghiệm A: chạy thử và quan sát lỗi

Từ thư mục lab, xác nhận cấu hình ghép:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml config --quiet
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml config
~~~

Trong đầu ra hiệu lực, service **api** có mapping host port **8090**. Lệnh **config** chỉ tính cấu hình, không tự cấp port và không chứng minh service chạy được.

Chạy thí nghiệm cố ý xung đột:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml up -d --build --scale api=3
~~~

**Kỳ vọng:** Lệnh lỗi vì nhiều API replicas cùng đòi **127.0.0.1:8090/TCP**. Thông báo thường nhắc **port already allocated** hoặc **address already in use**. Lệnh có thể tạo được một replica trước khi báo lỗi, nên tiếp tục quan sát:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml ps -a
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml logs --tail=60 api gateway
~~~

Có thể gateway chưa chạy vì dependency không thể khởi tạo hoàn chỉnh. Cũng có thể có container API đang running dù lệnh up không thành công. **Không giả định rollback tự động mọi thứ**.

Dọn project thử lỗi:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml down
~~~

Không cần xóa volume hay prune toàn Docker host để sửa lỗi cổng. Cách sửa là **không publish cổng cố định trên service cần scale**.

### 14. Thí nghiệm B: chạy ba API replicas sau gateway

Dùng **chỉ compose.yaml**, không kèm override fixed:

~~~bash
docker compose -p ports-scale -f compose.yaml config --quiet
docker compose -p ports-scale -f compose.yaml up -d --build --scale api=3
docker compose -p ports-scale -f compose.yaml ps -a
~~~

Kỳ vọng sau khi khởi động:

- Ba container thuộc service **api** tồn tại và có thể trở thành **healthy**.
- Một container **gateway** có published host port **127.0.0.1:8080**.
- Các API replicas **không có published host port cố định**.
- API containers đều dùng container port 8000.
- Gateway truy cập API bằng service DNS, không dùng host IP/port 8080 làm upstream.

Liệt kê IDs của API replicas:

~~~bash
docker compose -p ports-scale -f compose.yaml ps -q api
~~~

Kỳ vọng ba dòng ID. Nếu chỉ thấy một hoặc hai, xem **ps -a**, log và mã lỗi của lệnh **up**, không chỉ kết luận ngay rằng Docker không hỗ trợ scale.

Gọi gateway:

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Ví dụ response cho **GET /**:

~~~json
{
  "service": "api",
  "replica": "e8f3c9a1b2c3",
  "pid": 1,
  "container_port": 8000,
  "uptime_seconds": 20.5
}
~~~

Hostname và uptime chỉ là ví dụ, kết quả thực sẽ khác. **replica** cho thấy backend nào xử lý request, còn client chỉ cần một URL ổn định **http://127.0.0.1:8080/**.

Gọi nhiều lần với Bash hoặc shell tương thích POSIX:

~~~bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do
  curl -fsS http://127.0.0.1:8080/
  echo
done
~~~

Trên PowerShell:

~~~powershell
1..12 | ForEach-Object {
  (Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8080/).Content
}
~~~

**Kỳ vọng có thể quan sát nhiều hostname khác nhau.** Tuy nhiên, không bảo đảm đúng ba hostname sẽ xuất hiện trong 12 request: DNS cache, backend selection và kết nối có thể ảnh hưởng kết quả. **ps -q api** mới là cách trực tiếp chứng minh Compose đang quản lý số lượng replica, còn request qua gateway là phép thử routing.

### 15. Kiểm tra từng replica bằng exec --index

Khi service đã scale, có thể nhắm container theo index:

~~~bash
docker compose -p ports-scale -f compose.yaml exec --index 1 api python -c "import socket; print(socket.gethostname())"
docker compose -p ports-scale -f compose.yaml exec --index 2 api python -c "import socket; print(socket.gethostname())"
docker compose -p ports-scale -f compose.yaml exec --index 3 api python -c "import socket; print(socket.gethostname())"
~~~

Kỳ vọng ba hostname khác nhau. Kiểm tra HTTP trong replica thứ nhất:

~~~bash
docker compose -p ports-scale -f compose.yaml exec --index 1 api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/').read().decode())"
~~~

**127.0.0.1** trong lệnh này là loopback của **API container thứ nhất**, không phải của host hay gateway. Nếu mỗi replica nghe cổng 8000 đúng, không có tranh chấp port container.

Kiểm tra Docker DNS tên service từ container:

~~~bash
docker compose -p ports-scale -f compose.yaml exec --index 1 api python -c "import socket; print(sorted({entry[4][0] for entry in socket.getaddrinfo('api', 8000, type=socket.SOCK_STREAM)}))"
~~~

DNS có thể trả về nhiều container IP của những replica đang tham gia network. Các IP đó là địa chỉ runtime; không đưa vào YAML hay script test như định danh cố định vì sẽ thay đổi sau scale/recreate.

### 16. Thí nghiệm C: tăng lên năm, giảm về hai replica

Khi project **ports-scale** đang chạy ba API replicas, tăng lên năm:

~~~bash
docker compose -p ports-scale -f compose.yaml up -d --scale api=5
docker compose -p ports-scale -f compose.yaml ps -a
docker compose -p ports-scale -f compose.yaml ps -q api
~~~

Kỳ vọng năm API containers và một gateway. Cổng host **8080 vẫn do gateway quản lý**, không bị đổi vì scale API.

Gọi lại gateway:

~~~bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do
  curl -fsS http://127.0.0.1:8080/
  echo
done
~~~

Nếu Nginx vẫn cache DNS cũ, một số request ngay sau scale có thể chưa đến replica mới. **Đừng đoán scale thất bại chỉ từ vài request**; kiểm tra số container, health và log, rồi quan sát thêm sau khoảng cache đã cấu hình.

Giảm về hai API replicas:

~~~bash
docker compose -p ports-scale -f compose.yaml up -d --scale api=2
docker compose -p ports-scale -f compose.yaml ps -a
~~~

Compose sẽ thu bớt các replica theo lệnh. Trong khoảng chuyển tiếp, gateway có thể còn địa chỉ backend đã bị xóa hoặc kết nối đang mở có thể đứt. Một vài request có thể tạm lỗi **502/504**. Lab không có health-aware controller hoàn chỉnh hoặc connection draining; **zero-downtime không được bảo đảm chỉ bằng --scale**.

Trong sản phẩm thật, cần cấu hình graceful shutdown, timeout, retry có điều kiện, DNS/upstream refresh và readiness trước khi nhận traffic. Với request POST ghi dữ liệu, không retry vô điều kiện nếu thao tác không idempotent.

### 17. Thí nghiệm D: mỗi API replica nhận một host port động

Trước hết, dừng project **ports-scale** để giải phóng host 8080:

~~~bash
docker compose -p ports-scale -f compose.yaml down
~~~

Khởi chạy một project mới với file host port động:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml config --quiet
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml up -d --build --scale api=3
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml ps -a
~~~

Ở đây gateway vẫn có 8080, nhưng API replicas cũng được cấp host ports riêng **không cố định**. Tra port cho từng container:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml port --index 1 api 8000
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml port --index 2 api 8000
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml port --index 3 api 8000
~~~

Ví dụ output, chỉ để minh họa:

~~~text
0.0.0.0:49161
0.0.0.0:49162
0.0.0.0:49163
~~~

**Không copy nguyên số này vào cấu hình.** Host ports được cấp theo runtime và có thể thay đổi khi recreate. Trong trường hợp Docker hiển thị **0.0.0.0**, port có thể đang được công bố trên nhiều host interfaces, cần đánh giá firewall và chính sách mạng.

Để gọi trực tiếp API replica có port **49161** theo ví dụ:

~~~bash
curl http://127.0.0.1:49161/
~~~

**Thay 49161 bằng port thực được lệnh docker compose port trả về.** Phương án này hữu ích khi debug từng container, nhưng nếu người dùng muốn một địa chỉ cố định duy nhất thì gateway mới là giải pháp phù hợp hơn.

Dọn project thử cổng động:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml down
~~~

### 18. Vì sao container_name cố định cản trở scale?

Một cấu hình thường thấy trong project nhỏ:

~~~yaml
services:
  api:
    image: example/api:dev
    container_name: my-api
~~~

Khi scale thành ba, không thể tạo ba Docker containers cùng có tên **my-api**. Compose không cho scale một service vượt quá một container khi trường **container_name** cố định được đặt.

Hãy bỏ **container_name** ở service dự định scale. Compose tự quản lý tên container theo project/service/index, và các service khác nên gọi bằng **service DNS name api** thay vì tên container được đoán thủ công.

**Không hardcode replica index trong code ứng dụng.** Replica có thể bị recreate, scale down hoặc nhận địa chỉ IP mới. Các ID nghiệp vụ, session keys và locks cần được quản lý bởi hệ thống phù hợp, không dùng hostname container như định danh bền vững.

### 19. Vì sao network_mode: host không phải giải pháp?

Với cấu hình:

~~~yaml
services:
  api:
    image: example/api:dev
    network_mode: host
~~~

trên nền tảng có hỗ trợ host networking, ứng dụng sử dụng network namespace của host. Nếu ba tiến trình đều cố listen **0.0.0.0:8000/TCP trên cùng host**, xung đột cổng vẫn tồn tại khi không có một thiết kế chia sẻ socket đặc biệt. Đồng thời, host networking làm thay đổi network isolation và service DNS so với default Compose network.

**Không chuyển sang network_mode: host chỉ để né port publishing.** Trong bài lab, user-defined Docker network + gateway là cách rõ ràng để có nhiều API replicas cùng container port.

### 20. Docker DNS không tự biến thành load balancer production

Một service name **api** có thể được phân giải thành nhiều địa chỉ container khi có nhiều replicas. Tuy nhiên:

- Client có thể chỉ lấy địa chỉ đầu tiên và giữ kết nối lâu.
- Reverse proxy có cache DNS và phải giải lại khi replica thay đổi.
- Backend vừa chết có thể còn hiện trong cache.
- Docker health status **unhealthy** không tự bảo đảm proxy loại backend đó.
- Connection pool hoặc keep-alive có thể khiến request phân phối không đều.
- Backend trong quá trình restart có thể làm request tạm lỗi.
- Long-lived WebSocket hoặc streaming connection cần chiến lược khác request HTTP ngắn.
- Sticky sessions và server-side state cần thiết kế rõ, không dựa vào DNS round-robin.

Nginx lab dùng **resolver 127.0.0.11 valid=3s** để cập nhật DNS theo thời hạn cache ngắn. Đây là thực hành service discovery cơ bản, **không phải lời bảo đảm active health checking hay zero-downtime khi thay đổi replicas**. Với traffic thật, chọn giải pháp proxy/ingress có sức khỏe backend, retries, draining, metrics và SLA phù hợp.

Một số reverse proxies có thể tự khám phá Docker labels hoặc container lifecycle qua Docker API. Nếu chọn cách đó, **không mount Docker socket một cách mặc định**: quyền truy cập Docker Engine thường nhạy cảm và cần giới hạn theo chính sách bảo mật.

### 21. Healthcheck và scaling là hai cơ chế riêng

Mỗi replica có thể có health status riêng, ví dụ:

~~~text
api replica 1: running / healthy
api replica 2: running / unhealthy
api replica 3: running / healthy
gateway: running
~~~

Healthcheck được chạy bên trong từng container, nên cùng lệnh **127.0.0.1:8000/health** có thể có kết quả khác nhau ở mỗi replica. Một replica unhealthy không mặc nhiên làm Docker tự restart container; Docker restart policy chủ yếu xét vòng đời tiến trình chính. Đồng thời, gateway có thể vẫn nhận request dù một backend fail nếu proxy chưa có cơ chế loại upstream phù hợp.

Trong **compose.yaml**, **depends_on: api: condition: service_healthy** giúp chờ readiness khi gateway được tạo theo cơ chế Compose hỗ trợ. Nó **không liên tục điều phối lại gateway** mỗi khi replica thay đổi health sau startup.

Khi API có database/Redis, healthcheck nên phản ánh điều kiện readiness có ý nghĩa, nhưng tránh gửi lệnh có side effects như tăng counter hay ghi database mỗi vài giây. Application vẫn cần timeout, retry/backoff và reconnect.

### 22. Tài nguyên host khi tăng số replica

Scale không tạo thêm CPU/RAM vật lý. Giả sử một API replica tiêu thụ trung bình:

~~~text
CPU: 0,4 core
RAM: 180 MiB
Kết nối database tối đa: 20
~~~

Khi chạy năm replicas, nhu cầu giả định có thể là:

~~~text
CPU: khoảng 2 core
RAM: khoảng 900 MiB
DB connections tiềm năng: tối đa khoảng 100
~~~

Đây là **số minh họa**, không phải benchmark của lab. Nếu database chỉ cho 50 kết nối, tổng connection pools của năm replicas có thể vượt giới hạn. Nếu host hết RAM, một số replica có thể bị OOM kill hoặc chậm khiến healthcheck fail.

Có thể đặt giới hạn tài nguyên cho service trên phiên bản Compose/Engine hỗ trợ:

~~~yaml
services:
  api:
    image: example/api:dev
    cpus: "0.50"
    mem_limit: 256m
~~~

Các giá trị này áp dụng theo container trong môi trường hỗ trợ, không phải tổng tài nguyên toàn cluster. Với ba replicas, giới hạn RAM cấu hình cho API có thể tương ứng **3 × 256 MiB** mức trần container, chưa tính gateway/database, kernel và overhead.

**docker compose up --scale api=3** trong bài là cơ chế nhiều containers trong Docker environment đang dùng, không phải autoscaler hoặc high-availability scheduler đa host. Khi cần cân bằng tải qua nhiều máy, tự động điều phối/khôi phục và HA, phải chọn nền tảng thích hợp.

### 23. State, session và volumes khi scale

Một API thuần stateless thường scale dễ hơn API lưu state trong container. Những vấn đề cần tính:

| Dữ liệu/state | Rủi ro khi nhiều replica | Hướng thiết kế |
|---|---|---|
| **Session trong RAM** | Request đến replica khác có thể mất trạng thái login | Shared session store hoặc thiết kế token phù hợp |
| **File upload trong container** | Replica B không thấy file replica A vừa nhận | Object storage hoặc shared storage hỗ trợ nhất quán |
| **SQLite ở shared volume** | Đồng thời ghi/locking có thể gây lỗi | Database phù hợp cho concurrency |
| **Cron job chạy trong mọi API replica** | Job bị chạy nhiều lần | Tách one-shot worker/scheduler, locking hoặc leader election |
| **Local in-memory cache** | Replica trả dữ liệu khác nhau | Cache invalidation hoặc external cache |
| **Database pool** | Tổng kết nối nhân lên theo số replicas | Giới hạn pool, capacity plan và monitor |
| **Migration tại startup mỗi replica** | Nhiều process cùng chạy schema migration | Tách migration job có ordering/lock |
| **Named volume dùng chung** | Đồng thời ghi, permission và corruption risk | Đánh giá filesystem/app semantics, backups |

**Named volume không phải cơ chế đồng bộ ứng dụng**. Nếu mọi API replica cùng gắn một volume writable, dữ liệu có thể chia sẻ trên host nhưng vẫn có race condition; nếu mỗi replica có storage riêng, dữ liệu có thể phân mảnh. Không suy rằng thêm volumes vào Compose tự giải quyết session consistency.

**Không dùng docker compose down -v để sửa lỗi scale hoặc port allocated**. Lệnh đó có thể xóa named volumes chứa dữ liệu PostgreSQL/Redis. Sửa host binding và service topology trước; bảo toàn dữ liệu nguồn.

### 24. Một số lỗi hay gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| **port is already allocated** khi scale | api.ports giữ host port cố định cho mọi replica | Bỏ ports khỏi api, chỉ gateway publish hoặc dùng host port động |
| Chưa scale đã chiếm 8080 | Process/container khác giữ host port | Xem process và project Docker khác đang publish port |
| **Cannot scale... container_name** | Tên container cố định | Bỏ container_name, dùng DNS service |
| Nginx trả 502/504 | API không ready, IP backend cũ, bind sai hoặc timeout | Logs gateway/api, health và DNS resolver |
| API health localhost 200 nhưng gateway không vào được | API bind 127.0.0.1 trong container | Bind 0.0.0.0:8000 |
| Nginx báo **no resolver defined** | Config có biến proxy_pass nhưng không có resolver hợp lệ | Kiểm tra resolver 127.0.0.11 và network |
| Gateway luôn trả một replica | DNS cache, reuse connection, thuật toán chọn backend | Kiểm tra ps -q api, health và nhiều request |
| Tăng 5 replicas mà routing chưa thay ngay | Gateway cache DNS một khoảng | Đợi refresh ngắn, xem logs, kiểm tra cấu hình proxy |
| Scale down gây lỗi 502 ngắn | Proxy còn IP cũ hoặc active request bị cắt | Graceful shutdown, draining, retry đúng loại request |
| Không thấy host port ở api khi dùng base | API cố ý không publish | Gọi qua gateway hoặc Docker network |
| Host ports động thay đổi | Docker cấp lại khi container recreate | Tra docker compose port --index mới |
| Hai Compose projects đều dùng gateway 8080 | Project name không tách host binding | Không chạy đồng thời cùng host port; đổi port hoặc không publish |
| API replica OOM khi scale | Host resource hoặc mem_limit không đủ | Xem logs, inspect OOMKilled, giảm replica/tối ưu |
| DB hết connection pool | Mỗi replica mở nhiều kết nối | Tính tổng connections, giới hạn pool |
| Login/session bị mất ngẫu nhiên | State nằm trong RAM từng replica | Shared session storage |
| Upload chỉ xuất hiện một vài request | File chỉ tồn tại trong replica cụ thể | Storage nhất quán phù hợp |
| Health unhealthy nhưng container vẫn running | Healthcheck không tự kích hoạt restart | Chẩn đoán nguyên nhân và chiến lược recovery |
| Dùng down -v gây mất data | Cleanup nhầm project hoặc xóa volumes | Không xóa volume để sửa cổng; thực hiện backup trước thao tác phá hủy |

Quy trình gỡ lỗi:

1. **Kiểm tra đúng project và file set:** không vô tình ghép compose.fixed.yaml.
2. **Chạy config --quiet/config:** xem api có ports host cố định không.
3. **Kiểm tra container_name và network_mode:** có cản trở scale không.
4. **Chạy up --scale và xem exit code:** không chỉ nhìn một dòng log.
5. **Chạy ps -a và ps -q api:** số replica thật và health status.
6. **Gọi từng replica qua exec --index:** phân biệt ứng dụng lỗi với gateway lỗi.
7. **Gọi gateway bằng 127.0.0.1:8080:** quan sát response và backend hostname.
8. **Kiểm tra Nginx resolver/logs** khi số replica đúng nhưng gateway không route.
9. **Đánh giá CPU/RAM, DB pool, state và volumes** nếu chỉ lỗi ở tải lớn.
10. **Dọn đúng project** bằng down; không phá volumes không liên quan.

### 25. Câu hỏi và bài tập

**Bài 1 — Cổng host cố định.** Vì sao ba containers cùng lắng nghe cổng nội bộ 8000 được, nhưng ba containers cùng publish 127.0.0.1:8080:8000 không được? Hãy nêu phạm vi network namespace và host binding.

**Bài 2 — Sửa Compose.** Cho một service api có ports: ["8080:8000"], hãy viết thiết kế thay thế với api không publish và gateway publish một cổng 8080 duy nhất. Giải thích client host truy cập bằng URL nào.

**Bài 3 — EXPOSE và expose.** Phân biệt Dockerfile EXPOSE 8000, Compose expose: ["8000"] và ports: ["8080:8000"]. Cấu hình nào thực sự tạo host binding?

**Bài 4 — Kiểm chứng scale.** Chạy up -d --scale api=3 rồi dùng lệnh nào để liệt kê IDs của ba API replicas? Vì sao một response HTTP 200 qua gateway không đủ chứng minh cả ba containers healthy?

**Bài 5 — DNS nhiều IP.** Từ replica thứ nhất, gọi getaddrinfo cho tên service api. Vì sao không nên hardcode các IP thu được vào Nginx hoặc ứng dụng?

**Bài 6 — Load balancing.** Gọi gateway 12 lần và ghi lại replica hostname. Nếu một hostname xuất hiện nhiều hơn, có phải Compose scaling sai không? Nêu các yếu tố ảnh hưởng phân phối request.

**Bài 7 — Host port động.** Viết các lệnh dùng docker compose port --index để tra host port của replica 1, 2, 3. Tại sao cổng này không nên lưu cố định trong cấu hình client production?

**Bài 8 — Host IP và wildcard.** Vì sao đổi 127.0.0.1:8080 thành 0.0.0.0:8080 không giải quyết việc ba replicas cùng đòi một cổng? Nó còn thay đổi phạm vi truy cập như thế nào?

**Bài 9 — container_name.** Service api có container_name: my-api. Hãy dự đoán điều gì xảy ra khi scale=3 và sửa cấu hình cho phép Compose quản lý replica names.

**Bài 10 — network_mode host.** Nếu ba API processes đều listen 0.0.0.0:8000 trong host networking trên cùng host, có tránh được xung đột không? Vì sao cách này không nên là giải pháp mặc định?

**Bài 11 — Scale down.** Từ 5 giảm về 2 replicas, Nginx đôi lúc trả 502. Hãy giải thích vai trò của DNS cache, connection draining, healthcheck và retry.

**Bài 12 — Session state.** API lưu session trong RAM container. Khi gateway chọn backend khác, người dùng có thể gặp lỗi gì? Đề xuất giải pháp stateless hoặc external session store.

**Bài 13 — Tài nguyên.** Mỗi replica tốn khoảng 180 MiB RAM và mở tối đa 20 DB connections. Năm replicas tiêu thụ tối đa/ước lượng bao nhiêu? Những giới hạn nào cần đo thực tế?

**Bài 14 — CI isolation.** Hai jobs có project name khác nhau cùng publish gateway 8080 trên một host. Tại sao vẫn lỗi port allocated? Làm cách nào để test runner trong network không cần publish host port?

**Bài 15 — Dữ liệu.** Một đồng đội muốn chạy down -v để sửa lỗi port binding. Hãy nêu lý do đây là biện pháp sai và rủi ro khi stack có Redis/PostgreSQL volumes.

**Bài 16 — Đánh giá production.** Lab có một gateway Nginx và nhiều API replicas trên một Docker host. Vì sao chưa thể tuyên bố high availability? Nêu các điểm còn thiếu: nhiều host, ingress HA, TLS, backend health, monitoring, auto recovery và data consistency.

### 26. Checklist cuối bài

- [ ] Tôi phân biệt container port và host published port.
- [ ] Tôi hiểu ba replicas có thể cùng nghe 8000 trong ba network namespaces.
- [ ] Tôi hiểu cùng host IP + TCP port cố định không thể được publish cho nhiều replicas một cách thông thường.
- [ ] Tôi không nhầm Dockerfile EXPOSE/Compose expose với ports.
- [ ] Tôi biết dùng docker compose config để xem mapping hiệu lực.
- [ ] Tôi đã tái hiện lỗi port allocated có kiểm soát với compose.fixed.yaml.
- [ ] Tôi không cho rằng up thất bại sẽ luôn xóa hết container đã tạo.
- [ ] Tôi bỏ ports ở service api cần scale.
- [ ] Tôi cấu hình một gateway duy nhất publish 127.0.0.1:8080.
- [ ] Tôi hiểu Docker service name api và dynamic container IP.
- [ ] Tôi dùng docker compose up --scale api=3 và ps -q api.
- [ ] Tôi dùng exec --index để kiểm tra từng replica.
- [ ] Tôi thấy response replica hostname qua Nginx và biết kết quả phân phối không được bảo đảm đều.
- [ ] Tôi hiểu DNS re-resolution, health, timeout và graceful shutdown khi scale.
- [ ] Tôi biết dùng ports: ["8000"] và docker compose port --index khi cần published host port động.
- [ ] Tôi biết host port động có thể bị mở trên wildcard interface.
- [ ] Tôi tránh container_name cố định ở service cần scale.
- [ ] Tôi không sử dụng network_mode: host như biện pháp chữa host-port conflict.
- [ ] Tôi hiểu scaling tăng CPU/RAM và có thể tăng tổng DB connections.
- [ ] Tôi không coi session, files và cache trong từng replica là state chia sẻ tự động.
- [ ] Tôi hiểu gateway đơn lẻ trên một host chưa phải HA đa host.
- [ ] Tôi không dùng down -v để sửa port conflict.

### 27. Kết thúc và cleanup

Dọn project base nếu đang chạy:

~~~bash
docker compose -p ports-scale -f compose.yaml down
~~~

Dọn project host ports động:

~~~bash
docker compose -p ports-ephemeral -f compose.yaml -f compose.ephemeral.yaml down
~~~

Dọn project tái hiện lỗi cố định:

~~~bash
docker compose -p ports-fixed -f compose.yaml -f compose.fixed.yaml down
~~~

Chỉ chạy các lệnh cho những project lab tương ứng. **down mặc định không xóa named volumes**, nên khi lab được mở rộng bằng Redis hoặc PostgreSQL, dữ liệu không bị xóa chỉ vì bạn kết thúc bài thử cổng. Nếu port host vẫn bị chiếm, kiểm tra những process/container khác trên host; đừng dùng prune hoặc down -v khi chưa xác nhận tài nguyên cần xóa.

**Kết quả mong đợi:** Bạn tái hiện được xung đột **host port cố định khi scale nhiều replicas**, giải thích bản chất xung đột ở host IP/protocol/port và xử lý bằng **API không publish host port + một gateway duy nhất giữ URL ổn định**. Bạn biết khi nào dùng **host ports động** cho debug từng replica, cách kiểm chứng DNS/routing/health và những giới hạn về tài nguyên, state, tính sẵn sàng và dữ liệu bền vững khi số containers thay đổi.
