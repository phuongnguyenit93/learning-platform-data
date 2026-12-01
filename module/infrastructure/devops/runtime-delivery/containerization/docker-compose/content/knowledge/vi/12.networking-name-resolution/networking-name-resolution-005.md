# Mạng và phân giải tên

## Đặt network alias và hiểu phạm vi phân giải tên

Trong Docker Compose, các container không cần biết địa chỉ IP cố định của nhau để giao tiếp. Khi cùng tham gia một mạng Docker do Compose quản lý, một service có thể được truy cập bằng **tên service**, chẳng hạn **cache:6379**. Nếu cần cho service có thêm một hoặc nhiều tên DNS mang ý nghĩa của ứng dụng, bạn có thể khai báo **network alias** dưới phần cấu hình mạng của service.

Điểm quan trọng là **network alias có phạm vi theo từng network**. Một alias được gán trên mạng **backend** không tự động trở thành tên có thể phân giải đối với container chỉ tham gia mạng **ops**. Đây là quy tắc giúp thiết kế topology nhiều service rõ ràng, không phụ thuộc IP container, và chẩn đoán chính xác sự cố khi ứng dụng báo lỗi **Name or service not known**, **Temporary failure in name resolution** hoặc **Connection refused**.

Bài thuộc chương **Mạng và phân giải tên** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến việc khai báo và vận hành stack phát triển/kiểm thử tích hợp nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets, có khả năng dựng lại và xử lý sự cố. Ở bài này, chúng ta tập trung vào **đặt alias, phạm vi DNS và kiểm chứng kết nối**, đồng thời sử dụng volume và healthcheck trong một ví dụ thực tế.

### 1. Mục tiêu sau bài học

Bạn cần có khả năng:

1. Phân biệt **tên service**, **network alias**, **container name**, **hostname** và **địa chỉ IP**.
2. Viết đúng cú pháp **services.<service>.networks.<network>.aliases** trong Compose.
3. Giải thích tại sao alias chỉ được phân giải từ container có mạng chung phù hợp.
4. Đặt các alias **khác nhau cho cùng một service trên hai network** mà không làm đổi tên service.
5. Kiểm chứng DNS và kết nối TCP từ **bên trong container**, không suy luận từ máy host.
6. Xử lý lỗi alias sai, hai service khác mạng, container chưa sẵn sàng hoặc tên bị trùng.
7. Giải thích tại sao network alias **không phải** cơ chế xác thực, phân quyền hay đảm bảo ứng dụng luôn sẵn sàng.

### 2. Mô hình phân giải tên trong Compose

Với cấu hình thông thường, Compose tạo một network mặc định cho project. Các service cùng nằm trên network đó có thể gọi nhau bằng tên service. Ví dụ:

~~~yaml
services:
  api:
    image: example/api:dev
  cache:
    image: redis:7-alpine
~~~

Nếu cả hai được tạo trong cùng project và cùng tham gia mạng mặc định, ứng dụng trong container **api** có thể gọi Redis qua **cache:6379**. Tên **cache** được cung cấp bởi cơ chế DNS của Docker trên mạng đó.

Từ một container:

- **cache** là tên service mà container cùng network có thể phân giải.
- **6379** là cổng Redis đang lắng nghe **bên trong** container.
- **localhost** trỏ về **chính container đang gọi**, không trỏ tới Redis ở container khác.
- **IP của container** có thể đổi sau khi container được tạo lại; tên service là giao diện ổn định hơn để cấu hình kết nối.

Để cung cấp thêm một tên dễ nhớ, chẳng hạn **redis-main**, ta có thể khai báo:

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - redis-main

networks:
  backend:
~~~

Khi ấy, từ **api** trên mạng **backend**, cả **cache:6379** và **redis-main:6379** có thể dẫn tới service **cache**. Alias **không đổi khóa service từ cache thành redis-main**; lệnh Compose vẫn dùng tên service **cache**:

~~~bash
docker compose ps cache
docker compose logs cache
~~~

### 3. Network alias khác gì những tên khác?

| Khái niệm | Nơi cấu hình | Công dụng | Phạm vi |
|---|---|---|---|
| **Tên service** | Khóa **services.cache** | Định danh service trong Compose; tên DNS thông dụng trong mạng chung | Những network có container service và client cùng tham gia |
| **Network alias** | **services.cache.networks.backend.aliases** | Thêm tên DNS cho service trên một network cụ thể | **Chỉ network được khai báo alias** |
| **hostname** | **services.cache.hostname** | Đặt hostname nhìn thấy từ bên trong container | Không nên dùng thay cơ chế khai báo tên discovery cho các service khác |
| **container_name** | **services.cache.container_name** | Ép tên container ở mức Docker Engine | Không cần thiết để service discovery; có thể gây xung đột/giới hạn scale |
| **IP container** | Docker tự cấp trên network | Địa chỉ thực của endpoint network | Có thể thay đổi khi recreate, không nên hardcode |
| **Tên network** | **networks.backend** | Định nghĩa network và ranh giới kết nối giữa container | Tài nguyên Docker của project hoặc network external |
| **Cổng publish** | **services.api.ports** | Cho máy host hoặc bên ngoài truy cập cổng container qua host | Không tạo tên DNS service trên máy host |

**Tên service là lựa chọn mặc định tốt nhất** khi các service trong cùng project chỉ cần liên lạc bình thường. Alias có ích khi nhiều client gọi bằng một tên logic thống nhất, một service cần tương thích với cấu hình đã có, hoặc cùng service có các tên riêng trên từng network.

Không cần đặt **container_name** để sử dụng alias. Trên Compose v2, Docker thường tự đặt tên container dựa trên project, service và replica. Đổi tên container không phải cách chuẩn để kiểm soát DNS mà các service khác sử dụng.

### 4. Cú pháp network alias đúng

Alias được khai báo **theo từng network bên dưới service**, vì vậy cần dùng dạng mapping của thuộc tính **networks**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - kv-backend
          - cache-primary
      ops:
        aliases:
          - kv-ops

networks:
  backend:
  ops:
~~~

Đoạn trên cho service **cache** tham gia hai mạng:

- Trên **backend**, service có thêm tên **kv-backend** và **cache-primary**.
- Trên **ops**, service có thêm tên **kv-ops**.
- Tên service **cache** vẫn dùng được từ các container chung mạng phù hợp với cache trên **backend** hoặc **ops**.
- Alias **kv-backend** không được tự động quảng bá sang **ops**; **kv-ops** không được tự động quảng bá sang **backend**.

**Không có một alias toàn cục cho tất cả network chỉ bằng khai báo ở một vị trí.** Nếu muốn cùng một alias trên nhiều network, bạn phải đặt alias tại từng network tương ứng. Điều này cũng có nghĩa quản lý alias là một phần của quản lý topology, không phải chỉ thay chuỗi hostname.

Khi một service tham gia nhiều network, cấu hình có thể có dạng:

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - backend
      - public
~~~

Service **api** có quyền giao tiếp qua **backend** và **public**, nhưng không vì thế mà alias của các service chỉ có trên **ops** xuất hiện trong DNS của api. Một container chỉ thấy các endpoint mạng mà nó thực sự có mạng chung.

**Lưu ý về tên:** nên dùng alias dễ hiểu, chữ thường, dấu gạch ngang khi cần, không trùng với một service khác trên cùng mạng. Không dựa vào các alias chứa ký tự hoặc mẫu tên lạ mà ứng dụng/DNS client có thể diễn giải khác nhau.

### 5. Lab tự chứa: một Redis, hai alias trên hai mạng

Ta dựng stack gồm bốn service và ba mạng:

- **cache**: Redis, tham gia cả **backend** và **ops**; có alias **kv-backend** trên backend và **kv-ops** trên ops.
- **api**: Python HTTP API, chỉ tham gia **backend**; dùng **CACHE_HOST=kv-backend** để kiểm tra Redis.
- **monitor**: container Python dùng để chẩn đoán, chỉ tham gia **ops**.
- **outsider**: container Python dùng để kiểm thử giới hạn DNS, chỉ tham gia **isolated**.

~~~mermaid
flowchart LR
    Host["Máy host: curl 127.0.0.1:8080"] --> API
    subgraph Backend["Network backend"]
        API["Service api"] -->|"kv-backend:6379"| Redis1["Service cache (Redis)"]
    end
    subgraph Ops["Network ops"]
        Monitor["Service monitor"] -->|"kv-ops:6379"| Redis2["Endpoint cache trên ops"]
    end
    subgraph Isolated["Network isolated"]
        Outsider["Service outsider"]
    end
    Redis1 -.- Redis2
~~~

**Redis1 và Redis2 trong sơ đồ là hai endpoint mạng của cùng một service cache, không phải hai Redis độc lập.** Service **outsider** không chung network với cache nên không có bản ghi DNS service/alias từ các network backend và ops.

#### 5.1. Chuẩn bị

Bạn cần Docker Engine đang chạy, Docker Compose v2, trình soạn thảo, terminal, kết nối Internet để tải image lần đầu và cổng TCP **8080** trên host đang trống.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo cấu trúc thư mục:

~~~text
network-alias-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    └── app.py
~~~

Tất cả lệnh Compose sau đây chạy **từ thư mục network-alias-lab**, nơi chứa tệp **compose.yaml**.

#### 5.2. Viết API kiểm tra DNS và TCP tới Redis

Nội dung **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "kv-backend")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def probe_cache():
    addresses = sorted(
        {
            entry[4][0]
            for entry in socket.getaddrinfo(
                CACHE_HOST, CACHE_PORT, type=socket.SOCK_STREAM
            )
        }
    )

    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
        conn.settimeout(2)
        # Redis RESP: PING
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        pong = conn.recv(64).startswith(b"+PONG\r\n")

    return addresses, pong


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        try:
            addresses, pong = probe_cache()
            error = None
        except OSError as exc:
            self.log_error("Cache probe failed: %s", exc)
            addresses, pong, error = [], False, type(exc).__name__

        if self.path == "/health":
            payload = {"status": "ok" if pong else "unhealthy"}
        else:
            payload = {
                "cache_host": CACHE_HOST,
                "resolved_addresses": addresses,
                "redis_pong": pong,
                "error_type": error,
            }

        data = json.dumps(payload).encode("utf-8")
        self.send_response(200 if pong else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API thực hiện hai phép kiểm tra khác nhau:

1. **socket.getaddrinfo** phân giải **CACHE_HOST** thành một hoặc nhiều địa chỉ IP; đây là lớp **DNS**.
2. **socket.create_connection** và **PING** kiểm tra Redis thật sự lắng nghe trên TCP 6379 và phản hồi; đây là lớp **kết nối/dịch vụ**.

Phân giải tên thành công **không đảm bảo** Redis đang sẵn sàng. Khi Redis bị dừng, DNS có thể thay đổi hoặc mất endpoint; khi Redis đang khởi động nhưng chưa nhận lệnh, vẫn có thể có IP mà kết nối bị từ chối.

Trong lab, code tự gửi lệnh PING ở dạng RESP để không cần cài client Redis. Đây là minh họa giao thức, không phải thư viện Redis hoàn chỉnh để dùng trong hệ thống thực tế.

Nội dung **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Image Python tự build không cần package ngoài thư viện chuẩn. Cổng **8000** là cổng bên trong container; việc publish ra host sẽ nằm ở Compose.

#### 5.3. Khai báo network và aliases trong compose.yaml

~~~yaml
name: network-alias-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      backend:
        aliases:
          - kv-backend
      ops:
        aliases:
          - kv-ops
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
    environment:
      CACHE_HOST: kv-backend
      CACHE_PORT: "6379"
    networks:
      - backend
    ports:
      - "127.0.0.1:8080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  monitor:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - ops

  outsider:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - isolated

networks:
  backend:
  ops:
  isolated:

volumes:
  redis_data:
~~~

**Giải thích cấu trúc quan trọng:**

| Vị trí trong YAML | Ý nghĩa |
|---|---|
| **services.cache.networks.backend.aliases** | Gán alias **kv-backend** cho endpoint Redis trên mạng backend |
| **services.cache.networks.ops.aliases** | Gán alias **kv-ops** cho endpoint Redis trên mạng ops |
| **services.api.networks** | API chỉ tham gia backend, vì vậy thấy alias dành cho backend |
| **services.monitor.networks** | Monitor chỉ tham gia ops, vì vậy thấy alias dành cho ops |
| **services.outsider.networks** | Outsider nằm riêng ở isolated, không chung mạng với cache |
| **services.api.environment.CACHE_HOST** | API chọn hostname logic **kv-backend**, không dùng IP container |
| **services.api.ports** | Máy host gọi API qua **127.0.0.1:8080**, không làm Redis public |
| **depends_on + service_healthy** | Compose chờ Redis đạt healthcheck khi khởi tạo API |
| **redis_data:/data** | Dữ liệu Redis được tách khỏi lớp ghi container thông qua named volume |

**Vì sao không publish Redis?** Các container trên mạng backend hoặc ops có thể gọi cổng **6379** của Redis mà không có mục **ports**. Publish cổng Redis ra host chỉ mở thêm đường truy cập, không bắt buộc cho DNS hay kết nối giữa container. Redis lab không bật xác thực; không dùng cấu hình này cho lưu lượng không tin cậy.

**Vì sao có ba mạng?** Để tạo ranh giới kiểm chứng. Container chỉ trên **isolated** không đột nhiên thấy alias của **backend** hay **ops**. Nếu tất cả service được đặt chung trên một network, bài tập sẽ không chứng minh rõ phạm vi theo network.

**Vì sao monitor và outsider chạy sleep?** Chúng là container chẩn đoán tồn tại đủ lâu để sử dụng **docker compose exec**. Mẫu **time.sleep(3600)** giữ tiến trình sống khoảng một giờ; nếu kết thúc, chạy lại service để tiếp tục lab. Trong hệ thống thực tế không nên dùng các container chỉ sleep như một cơ chế giám sát.

### 6. Khởi động và kiểm tra trường hợp thành công

Kiểm tra cú pháp và tên service:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

Lệnh thứ hai liệt kê **cache**, **api**, **monitor** và **outsider**. **config --quiet** kiểm tra cú pháp/cấu hình hiệu lực nhưng chưa xác minh DNS hoặc TCP runtime.

Khởi động stack:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 api cache
~~~

Chờ trạng thái **cache** và **api** đạt **healthy**. Gọi API từ **máy host**:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Nếu Windows PowerShell ánh xạ **curl** sang lệnh khác, dùng **curl.exe**. Phản hồi **/** có cấu trúc tương tự:

~~~json
{
  "cache_host": "kv-backend",
  "resolved_addresses": ["<IP nội bộ do Docker cấp>"],
  "redis_pong": true,
  "error_type": null
}
~~~

Địa chỉ IP chỉ là giá trị động minh họa; đừng đặt cứng vào **compose.yaml**. Endpoint **/health** trả **{"status":"ok"}** khi API kết nối thành công tới Redis bằng alias.

**Điều gì đã được chứng minh?** API phân giải được tên **kv-backend** vì nó cùng network **backend** với endpoint Redis mang alias đó. Việc lệnh PING trả lời còn chứng minh Docker đã chuyển traffic đến đúng tiến trình Redis ở cổng 6379.

### 7. Xác minh phạm vi từ chính các container

Để tránh nhầm giữa DNS host và DNS Docker, hãy chạy các phép thử **bên trong container** bằng Python có sẵn.

#### 7.1. Từ API trên backend

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-backend'))"
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Cả hai lệnh đều được kỳ vọng trả một địa chỉ IP nội bộ. Tên service **cache** và alias **kv-backend** cùng trỏ về endpoint cache trên mạng backend. Với DNS trả nhiều địa chỉ, **gethostbyname** chỉ cung cấp một địa chỉ IPv4; dùng **getaddrinfo** nếu cần quan sát đầy đủ thông tin phân giải.

Bây giờ thử tên dành cho mạng ops:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-ops'))"
~~~

**Dự kiến thất bại** với lỗi phân giải tên vì API chỉ tham gia backend, không tham gia ops — nơi alias **kv-ops** được khai báo. Không phải vì Redis có hai alias thì API sẽ tự biết cả hai.

#### 7.2. Từ monitor trên ops

~~~bash
docker compose exec monitor python -c "import socket; print(socket.gethostbyname('kv-ops'))"
docker compose exec monitor python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Hai lệnh trên dự kiến thành công. Từ monitor, thử tên thuộc backend:

~~~bash
docker compose exec monitor python -c "import socket; print(socket.gethostbyname('kv-backend'))"
~~~

**Dự kiến thất bại** vì monitor không tham gia backend. Lưu ý: Redis vẫn có thể được monitor gọi qua **cache** hoặc **kv-ops**, bởi monitor **chung mạng ops với Redis**. Alias không phải cơ chế chặn kết nối tới chính endpoint đã có.

Để kiểm tra TCP từ monitor mà không cần cài **redis-cli**:

~~~bash
docker compose exec monitor python -c "import socket; c=socket.create_connection(('kv-ops',6379),timeout=2); c.sendall(b'*1\r\n$4\r\nPING\r\n'); print(c.recv(64)); c.close()"
~~~

Kết quả dự kiến có chứa **b'+PONG\r\n'**. Đây là bằng chứng cả tên DNS lẫn cổng TCP đều hoạt động từ mạng ops.

#### 7.3. Từ outsider trên isolated

~~~bash
docker compose exec outsider python -c "import socket; print(socket.gethostbyname('kv-backend'))"
docker compose exec outsider python -c "import socket; print(socket.gethostbyname('kv-ops'))"
docker compose exec outsider python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Các lệnh được kỳ vọng thất bại trong môi trường lab thông thường, vì **outsider** không chung bất kỳ network nào với Redis. Nếu một hostname trùng với tên có thể phân giải qua nguồn DNS khác trong môi trường đặc biệt, kết quả có thể là một địa chỉ **không thuộc endpoint Compose**; vì vậy không đánh giá network isolation chỉ bằng một câu trả lời DNS duy nhất. Hãy đối chiếu thông tin network và thử TCP đến endpoint cần kiểm tra.

**Đừng chạy những phép thử này từ máy host** rồi kết luận Docker alias không hoạt động. Hệ điều hành host thường không sử dụng DNS nội bộ của các user-defined Docker networks. Muốn truy cập ứng dụng từ host thì publish cổng phù hợp, như **127.0.0.1:8080** cho API trong lab.

### 8. Kiểm tra network Docker và quan hệ membership

Sau khi **up**, liệt kê các network:

~~~bash
docker network ls
~~~

Với project name **network-alias-lab**, tên tài nguyên thường có dạng:

~~~text
network-alias-lab_backend
network-alias-lab_ops
network-alias-lab_isolated
~~~

Quan sát chi tiết:

~~~bash
docker network inspect network-alias-lab_backend
docker network inspect network-alias-lab_ops
docker network inspect network-alias-lab_isolated
~~~

Kỳ vọng theo topology:

| Network | Service tham gia | Alias đáng chú ý |
|---|---|---|
| **backend** | **api**, **cache** | cache có **kv-backend** |
| **ops** | **monitor**, **cache** | cache có **kv-ops** |
| **isolated** | **outsider** | Không chứa endpoint cache |

Nếu bạn ghi đè project name bằng **docker compose -p other-name ...** hoặc biến môi trường liên quan, tên network được tạo có thể khác. Trong trường hợp đó lấy tên thực tế từ **docker network ls**. Nếu dùng network **external**, tên tài nguyên cũng có thể do quản trị viên quy định thay vì được Compose tạo mới.

Có thể kiểm tra thông tin resolver từ bên trong container:

~~~bash
docker compose exec api python -c "print(open('/etc/resolv.conf').read())"
~~~

Trên các user-defined bridge network thông dụng, Docker thường sử dụng DNS nhúng với địa chỉ như **127.0.0.11** trong namespace mạng của container. Đây là chi tiết triển khai để tham khảo, **không phải địa chỉ service cache** và không nên hardcode làm server của ứng dụng. Cách bền vững là sử dụng tên service hoặc alias.

### 9. Network alias không phải network kết nối: ba lớp cần phân biệt

Lỗi liên lạc giữa container có thể thuộc ba lớp:

| Lớp | Câu hỏi | Ví dụ lỗi | Bước kiểm tra |
|---|---|---|---|
| **Network membership** | Hai container có network chung không? | API trên backend, cache chỉ trên ops | **docker network inspect** và cấu hình **networks** |
| **DNS name resolution** | Tên đích có được đăng ký trên network mà client nhìn thấy không? | API gọi **kv-ops** dù alias chỉ nằm trên ops | **socket.getaddrinfo**, **gethostbyname** từ container |
| **TCP và readiness** | Có tiến trình lắng nghe đúng cổng, không bị lỗi hoặc chưa sẵn sàng không? | Tên **kv-backend** phân giải được nhưng Redis dừng/chưa healthy | **socket.create_connection**, Redis **PING**, **ps/logs/healthcheck** |

**Thêm alias không tự kết nối hai network với nhau.** Nếu API chỉ ở backend và database chỉ ở ops, đặt một alias cùng tên trên hai cấu hình không tạo đường đi mạng. Bạn phải thiết kế để hai endpoint có **ít nhất một network chung**, hoặc sử dụng một cơ chế gateway/proxy được phép qua ranh giới.

**Tên phân giải được không đồng nghĩa quyền truy cập đã được kiểm soát.** Container đã tham gia network mà cache hiện diện có thể thử gọi service qua **cache** hoặc IP endpoint, bất kể có biết alias riêng hay không. Để bảo vệ database, cần network segmentation đúng thiết kế, giới hạn publish, xác thực, phân quyền, TLS khi phù hợp và quản lý secrets; không dùng alias như mật khẩu hoặc ACL.

**Thêm ports không sửa DNS.** Publish **6379:6379** làm cổng Redis xuất hiện qua host, nhưng không khiến một container không cùng network tự phân giải được alias **kv-backend**. Nó còn có thể mở bề mặt tấn công. Trong lab, Redis cố ý không publish cổng.

### 10. Thay container: vì sao không nên lưu IP cũ?

Container có thể bị tạo lại khi bạn đổi image, environment, network hoặc chạy lệnh ép recreate. DNS tên service/alias giúp các client định vị endpoint mới mà không phải sửa cấu hình IP.

Hãy ghi lại IP từ API:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-backend'))"
~~~

Thử tạo lại Redis trong lab:

~~~bash
docker compose up -d --force-recreate cache
docker compose ps
docker compose exec api python -c "import socket; print(socket.gethostbyname('kv-backend'))"
curl http://127.0.0.1:8080/
~~~

Trong lúc thay container, API có thể tạm báo HTTP 503 vì cache chưa sẵn sàng; chờ Redis healthy rồi thử lại. **IP sau recreate có thể đổi, nhưng không được bảo đảm luôn đổi** vì Docker có thể cấp lại địa chỉ cũ. Giá trị đáng tin cậy là hostname **kv-backend**, không phải một IP đã ghi nhớ.

**Kết nối TCP cũ không tự sống sót sau khi Redis được thay.** Ứng dụng cần tạo kết nối mới và có chính sách timeout/retry/backoff hợp lý. Mã API trong lab tạo kết nối mới cho mỗi request nên quan sát được khả năng hồi phục sau khi Redis sẵn sàng.

Redis có named volume và bật AOF, nhưng **recreate không phải backup**. Với dữ liệu thật vẫn cần kiểm thử backup/restore và tương thích phiên bản image trước khi thay thế cơ sở dữ liệu.

### 11. Nếu đổi alias, phải sửa client nào?

Giả sử bạn đổi alias backend từ:

~~~yaml
services:
  cache:
    networks:
      backend:
        aliases:
          - kv-backend
~~~

sang **kv-primary**:

~~~yaml
services:
  cache:
    networks:
      backend:
        aliases:
          - kv-primary
~~~

Trong cấu hình API, giá trị:

~~~yaml
environment:
  CACHE_HOST: kv-backend
~~~

phải được cập nhật thành:

~~~yaml
environment:
  CACHE_HOST: kv-primary
~~~

Sau khi kiểm tra YAML và áp dụng Compose:

~~~bash
docker compose config --quiet
docker compose up -d
curl http://127.0.0.1:8080/
~~~

Nếu giữ **CACHE_HOST=kv-backend** trong khi đã xóa alias cũ, API có thể không phân giải được tên đó và trả 503. Nếu cần chuyển đổi mượt hơn, có thể **tạm khai báo cả alias cũ và mới** trên backend trong thời gian client chuyển đổi:

~~~yaml
networks:
  backend:
    aliases:
      - kv-backend
      - kv-primary
~~~

Sau khi xác nhận mọi client đã chuyển sang **kv-primary**, mới bỏ alias cũ. Cách này giúp thay tên logic theo giai đoạn, nhưng không giải quyết các lỗi runtime do Redis chưa sẵn sàng.

**Nhớ kiểm tra phạm vi:** đổi alias trên **backend** không yêu cầu đổi **kv-ops** ở network ops nếu monitor vẫn sử dụng tên đó.

### 12. Alias trùng tên và nguy cơ định tuyến không dự đoán được

Một network alias **không có nghĩa là tên độc quyền**. Docker cho phép alias có thể được chia sẻ bởi nhiều endpoint trên cùng một network; khi nhiều container/service cùng đăng ký một tên, container client có thể nhận một hoặc nhiều địa chỉ và **không có bảo đảm rõ ràng request sẽ đến endpoint nào**.

Ví dụ cấu hình có rủi ro:

~~~yaml
services:
  cache_a:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - shared-cache

  cache_b:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - shared-cache

networks:
  backend:
~~~

Nếu ứng dụng cần Redis A có dữ liệu riêng, gọi **shared-cache:6379** có thể đưa request sang Redis B. **Không dùng alias trùng nhau như một cơ chế chuyển tiếp an toàn hay một load balancer được bảo đảm thứ tự.** Nếu mục tiêu thật là cân bằng tải, cần công nghệ/kiến trúc phù hợp với giao thức, state và yêu cầu health.

Khi dùng network **external** chung giữa nhiều project, sự va chạm alias hoặc service name càng dễ xảy ra. Một project khác có thể đăng ký cùng tên trên cùng network đó. Cần quy ước namespace/tên, kiểm soát ai được tham gia network và rà soát các endpoints thực tế.

Đối với một service được scale nhiều replica, cơ chế phân giải service có thể trả nhiều endpoint tùy network/driver và phiên bản. Client không được giả định tên DNS luôn trả đúng một IP cố định. Cơ chế cân bằng tải, session affinity và chịu lỗi phải được thiết kế riêng theo ứng dụng.

### 13. Dùng external network khi kết nối các project

Mặc định, Compose thường tạo network riêng cho từng project; hai project khác nhau **không tự động** chia sẻ network chỉ vì cùng đặt tên service **cache**. Khi có nhu cầu thật, có thể cho service của hai project tham gia một network Docker tồn tại sẵn.

Ví dụ cấu trúc mạng external:

~~~yaml
services:
  api:
    image: example/api:dev
    networks:
      - shared_backend

networks:
  shared_backend:
    external: true
    name: team-shared-backend
~~~

Tệp này chỉ là ví dụ cú pháp, **không chạy được nếu image hoặc network không tồn tại**. Network có tên **team-shared-backend** phải được tạo và quản lý trước theo quy trình riêng; Compose **không tự tạo** network khai báo **external: true**.

Khi hai project tham gia cùng network external, chúng có thể nhìn thấy các tên endpoint đăng ký trên network đó. Đây là một quyết định **mở rộng miền DNS và kết nối**, không phải chỉ tái sử dụng một string. Cần đánh giá xung đột alias, phạm vi tin cậy, xác thực ứng dụng, quyền truy cập và vòng đời network.

Trong bài lab chính, hãy giữ các mạng do Compose tự tạo để tránh vô tình kết nối vào môi trường khác.

### 14. Phân biệt network alias với các cấu hình dễ nhầm

| Cấu hình | Điều nó thực sự làm | Có thay thế network alias? |
|---|---|---|
| **networks.<name>.aliases** dưới service | Đăng ký thêm tên cho endpoint trên network đó | Đây chính là cách dùng alias |
| **hostname** | Đặt hostname bên trong container | Không nên dùng thay alias cho service discovery |
| **container_name** | Đặt tên container cụ thể ở mức Engine | Không cần và không linh hoạt bằng service name/alias |
| **extra_hosts** | Thêm ánh xạ hostname → IP tĩnh trong container mục tiêu | Không tự cập nhật khi IP container đích thay đổi |
| **ports** | Publish một cổng container qua host | Không tạo DNS alias cho container khác |
| **expose** | Mô tả các cổng container dự kiến được sử dụng, không publish ra host | Không tạo alias; liên lạc cùng network không đòi hỏi expose |
| **links** | Cơ chế liên kết cũ, đôi khi cung cấp alias/tương thích | Thường không cần trong Compose hiện đại, ưu tiên network và service name |
| **depends_on** | Xác định thứ tự/phụ thuộc khởi động theo điều kiện áp dụng | Không tạo network alias và không bảo đảm kết nối luôn sẵn sàng |
| **healthcheck** | Đánh giá sức khỏe container theo lệnh probe | Không thay đổi tên DNS; giúp xác định runtime sẵn sàng |

Một lỗi thường gặp là đặt **hostname: kv-backend** trong cache rồi cho rằng mọi service tự phân giải được **kv-backend**. Cách đúng để cung cấp tên discovery bổ sung là khai báo **aliases** dưới đúng network. Tương tự, đưa **kv-backend** vào **extra_hosts** với một IP đang thấy có thể hoạt động tạm nhưng sẽ bị lỗi khi endpoint Redis được recreate và IP thay đổi.

### 15. Gỡ lỗi theo lớp: tình huống và nguyên nhân

| Dấu hiệu | Khả năng gây lỗi | Các bước kiểm tra |
|---|---|---|
| **Name or service not known: kv-backend** | Sai alias hoặc client không tham gia network backend | So **services.cache.networks.backend.aliases** và **services.api.networks**; kiểm tra **docker network inspect** |
| **kv-ops** dùng được từ monitor nhưng không dùng được từ api | Alias chỉ được đăng ký trên ops, api chỉ tham gia backend | Đây là hành vi đúng theo phạm vi; dùng **kv-backend** hoặc thêm membership có chủ đích |
| **cache** phân giải được nhưng **kv-backend** không | Cache và client có network chung, nhưng alias trên network khác/ghi sai | Xem cấu hình network-specific aliases và mạng thực tế |
| DNS phân giải được nhưng **Connection refused** | Redis chưa lắng nghe, sai port hoặc tiến trình không sẵn sàng | **docker compose ps**, **logs cache**, healthcheck, thử TCP/PING |
| API trả 503 ngay sau khi recreate Redis | Dependency tạm không sẵn sàng hoặc TCP cũ bị đứt | Chờ cache healthy, kiểm tra retry/timeout và endpoint API |
| **localhost:6379** từ api không truy cập cache | Localhost là chính container api | Dùng **cache:6379** hoặc **kv-backend:6379** |
| Host không phân giải được **kv-backend** | Docker DNS cho mạng container không phải DNS mặc định của máy host | Kiểm thử bằng **docker compose exec** trong client container |
| IP cache thay đổi sau **up --force-recreate** | Endpoint Docker được tạo lại với IP động | Không hardcode IP; dùng service name/alias và reconnect |
| Lúc được lúc không khi gọi một alias | Nhiều endpoint đăng ký chung alias, hoặc nhiều replica/trạng thái khác nhau | Inspect network, tránh trùng tên, kiểm tra load-balancing/health |
| Đổi tên alias nhưng API vẫn dùng tên cũ | Environment hoặc cấu hình container chưa được cập nhật | Kiểm tra **docker compose config**, tạo lại container API bằng **up** |
| **undefined network backend** | Service tham chiếu network không khai báo hoặc sai tên | Khai báo **networks.backend** top-level, kiểm tra YAML |
| Thêm alias rồi vẫn không truy cập Redis từ network tách biệt | Alias không tạo đường kết nối giữa network | Thiết kế membership/routing phù hợp và kiểm tra bảo mật |

**Quy trình chẩn đoán khuyến nghị**:

1. Xác nhận tệp bằng **docker compose config --quiet** và xem vị trí các trường **networks/aliases**.
2. Dùng **docker compose ps** để xác nhận các container đang chạy.
3. Dùng **docker network inspect** kiểm tra client và server có network chung không.
4. Từ **chính container client**, kiểm tra DNS với **socket.getaddrinfo**.
5. Sau khi DNS thành công, kiểm tra TCP/Redis **PING**.
6. Sau cùng, xem **healthcheck**, **docker compose logs**, biến môi trường, endpoint ứng dụng và chính sách reconnect.

Làm theo thứ tự này giúp tránh nhầm lỗi DNS với lỗi port, lỗi ứng dụng hoặc lỗi readiness.

### 16. Bảo mật và vận hành thực tế

Network alias là cơ chế **đặt tên và tìm endpoint**, không phải phân quyền. Một số nguyên tắc khi mở rộng stack:

- **Giới hạn network membership:** service chỉ nên tham gia các mạng cần thiết. Một container trên nhiều network có thể trở thành điểm kết nối giữa các vùng nếu ứng dụng/proxy trong đó cho phép chuyển tiếp.
- **Tránh publish không cần thiết:** Redis/database phục vụ nội bộ không nhất thiết cần **ports**. Nếu phải mở cổng, giới hạn địa chỉ bind, firewall và quyền truy cập.
- **Không dùng alias thay secrets:** các service cần xác thực, TLS hoặc cơ chế bí mật phù hợp; một tên dễ đoán không bảo vệ endpoint.
- **Quy ước đặt tên:** alias mô tả vai trò (**cache-primary**, **kv-backend**) thay vì tên cá nhân/địa chỉ IP; tránh trùng trên cùng network.
- **Sẵn sàng và phục hồi:** DNS có thể hoạt động trong khi ứng dụng chưa healthy; dùng healthcheck, timeout, backoff và retry phù hợp.
- **Tính tái tạo:** giữ topology và alias trong **compose.yaml**; kiểm soát các external network, phiên bản image và dữ liệu volume độc lập.
- **Quan sát:** khi xảy ra lỗi, ghi nhận tên service, alias, network, trạng thái container và log cần thiết. Không đưa secrets hoặc dữ liệu nhạy cảm vào log chẩn đoán.

### 17. Bài tập thực hành và đáp án định hướng

**Bài 1 — Dự đoán phạm vi DNS.** Với lab đang chạy, dự đoán kết quả:

| Nơi chạy lệnh | Hostname | Dự kiến | Lý do |
|---|---|---|---|
| **api** | **kv-backend** | Phân giải được | Cùng backend với cache |
| **api** | **cache** | Phân giải được | Tên service khả dụng trên backend chung |
| **api** | **kv-ops** | Không phân giải từ Docker DNS backend | Alias chỉ đặt trên ops |
| **monitor** | **kv-ops** | Phân giải được | Cùng ops với cache |
| **monitor** | **cache** | Phân giải được | Tên service khả dụng trên ops chung |
| **monitor** | **kv-backend** | Không phân giải từ Docker DNS ops | Alias chỉ đặt trên backend |
| **outsider** | **cache** | Không phân giải từ DNS của network cache | Isolated không chung network nào với cache |

Hãy chạy các lệnh **docker compose exec** ở mục 7 để kiểm chứng. Nếu máy có DNS đặc thù gây trả lời cho một tên ngoài ý muốn, hãy đối chiếu **docker network inspect** và địa chỉ trả về trước khi kết luận.

**Bài 2 — Sửa lỗi cấu hình.** Một đồng đội ghi:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    aliases:
      - kv-backend
    networks:
      - backend

networks:
  backend:
~~~

Hãy tìm lỗi và sửa. Đáp án: **aliases** không đặt trực tiếp dưới service. Cần dùng dạng mapping:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    networks:
      backend:
        aliases:
          - kv-backend

networks:
  backend:
~~~

**Bài 3 — Bổ sung alias với mục đích cụ thể.** Monitor cần truy cập cùng Redis bằng **cache-metrics** thay vì **kv-ops**. Thêm **cache-metrics** dưới **services.cache.networks.ops.aliases** mà không đổi **backend**. Dự đoán API có phân giải được **cache-metrics** không, và giải thích.

**Bài 4 — Quan sát khi recreate.** Ghi lại IP của **kv-backend**, chạy **docker compose up -d --force-recreate cache**, đợi healthcheck khỏe rồi kiểm tra lại. Tại sao kết quả IP có thể giống hoặc khác mà hostname kết nối của API vẫn không cần đổi?

**Bài 5 — Phân biệt DNS và readiness.** Khi API phân giải được **kv-backend** nhưng không PING được Redis, nguyên nhân không còn chỉ là thiếu bản ghi DNS. Hãy nêu các cách kiểm tra: **ps**, **logs cache**, healthcheck, TCP port và thời điểm Redis sẵn sàng.

**Bài 6 — Alias trùng tên.** Hai service Redis độc lập cùng đăng ký alias **shared-cache** trên một network. Có nên dựa vào tên đó để quyết định chính xác Redis nào sẽ nhận request? Giải thích vì sao và đề xuất hai alias riêng.

**Bài 7 — Thiết kế external network.** Hai project Compose phải trao đổi bằng một network có sẵn. Trình bày điều kiện để DNS name của service project A được project B sử dụng, đồng thời nêu hai rủi ro khi network được chia sẻ quá rộng.

### 18. Checklist tự đánh giá

- [ ] Tôi giải thích được tên service và network alias khác nhau thế nào.
- [ ] Tôi biết khai báo **aliases** dưới đúng **services.<service>.networks.<network>**.
- [ ] Tôi dự đoán được một alias có và không có hiệu lực trên network nào.
- [ ] Tôi hiểu container không chung network không tự phân giải được tên nội bộ của nhau.
- [ ] Tôi kiểm tra được DNS bằng Python từ container client, không chỉ từ host.
- [ ] Tôi phân biệt DNS thành công với kết nối TCP và readiness thành công.
- [ ] Tôi có thể chạy lab và giải thích vì sao API thấy **kv-backend**, monitor thấy **kv-ops**.
- [ ] Tôi biết dùng **docker compose ps**, **logs**, **docker network inspect** để chẩn đoán.
- [ ] Tôi biết IP container có thể đổi; tránh hardcode IP trong cấu hình kết nối.
- [ ] Tôi không dùng alias như một biện pháp xác thực hoặc bảo mật.
- [ ] Tôi hiểu rủi ro của alias trùng tên và external network dùng chung.
- [ ] Tôi biết dừng lab mà không tự ý xóa volume chứa dữ liệu.

Kết thúc lab, nếu không còn cần container:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container cùng network do Compose tạo cho project; **named volume redis_data** mặc định vẫn được giữ. Không dùng **docker compose down -v** chỉ để kết thúc kiểm thử DNS, vì tùy chọn đó có thể xóa dữ liệu volume. Nếu muốn tiếp tục lab từ trạng thái cũ, có thể khởi chạy lại bằng **docker compose up -d --build**.

**Kết quả mong đợi:** Người học cấu hình được các network alias rõ ràng, biết chính xác vì sao một tên có hiệu lực trên network này nhưng không hiện diện trên network khác, và chứng minh bằng DNS, network membership, kết nối TCP và healthcheck. Đây là nền tảng để xây dựng stack Compose nhiều container có thể tái tạo, xử lý phụ thuộc đúng cách và chẩn đoán lỗi kết nối mà không phụ thuộc IP container.
