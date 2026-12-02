# Hiểu giới hạn scale khi khai báo `container_name` cố định

## Mục tiêu và tình huống thực tế

Trong chương **Quy mô và tài nguyên** của module **DEVOPS_DOCKER_COMPOSE**, Docker Compose cho phép khai báo một service dùng cùng image, biến môi trường, network, volume và healthcheck, rồi chạy nhiều **replica** của service đó. Đây là cách tiện lợi để kiểm thử ứng dụng stateless, nhiều worker hoặc hành vi phục vụ request đồng thời.

Một cấu hình xuất hiện khá thường xuyên trong ví dụ nhỏ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    container_name: my-api
~~~

Khi chạy một container, tên `my-api` giúp người mới dễ nhận diện. Nhưng nếu thử:

~~~bash
docker compose up -d --scale api=3
~~~

thì Compose **không thể tạo ba container cùng tên `my-api`**. Theo Compose Specification và tài liệu Docker, một service có `container_name` không được scale vượt **một container**; cố gắng scale sẽ dẫn đến **lỗi**, không phải chạy ba replica với cùng tên.

Bài học này giúp bạn hiểu giới hạn từ cấu trúc đặt tên container, biết sửa đúng lỗi và phân biệt nó với những vấn đề khác thường xuất hiện sau khi bỏ `container_name`: trùng host port, chia sẻ dữ liệu sai cách, client kết nối nhầm container, và giới hạn tài nguyên khi nhiều replica cùng chạy.

Sau bài học, bạn có thể:

1. Phân biệt **service name**, **project name**, **container name** và **replica index**.
2. Giải thích vì sao `container_name` cố định chặn `--scale SERVICE=N` với `N > 1`.
3. Dùng `docker compose config` để tìm một `container_name` ẩn trong cấu hình đã merge.
4. Bỏ `container_name` đúng cách, để Compose tự quản lý tên từng replica.
5. Không gắn cổng host cố định lên mọi replica; biết dùng host port động hoặc một gateway/load balancer riêng.
6. Kiểm tra từng replica bằng `docker compose ps`, `port --index`, `exec --index` và `logs --index`.
7. Dùng **service-name DNS** cho kết nối nội bộ thay vì hard-code tên container/IP.
8. Phân biệt scale ứng dụng stateless với scale database/cache hoặc service ghi chung một volume.
9. Thực hành stack **Python API + Redis**, gây lỗi `container_name` rồi chạy ba API replica thành công.
10. Đánh giá tác động của scaling lên CPU, RAM, kết nối database, readiness và vòng đời dữ liệu.

**Thông điệp chính:** Muốn Compose quản lý một nhóm container cùng service, **đừng cố đặt cùng một tên container cho cả nhóm**. Để Compose sinh tên theo project/service/replica, rồi truy cập bằng tên **service** hoặc CLI có hỗ trợ **replica index**.

## 1. Bốn loại tên không được đánh đồng

Giả sử:

~~~yaml
name: scaling-demo

services:
  api:
    image: python:3.12-alpine
~~~

Các khái niệm:

| Khái niệm | Ví dụ | Chức năng |
| --- | --- | --- |
| **Project name** | `scaling-demo` | Phạm vi Compose quản lý các service, network, volumes và container |
| **Service name** | `api` | Định danh **nhóm container** cùng một cấu hình; dùng trong `docker compose ... api` |
| **Container name** | Tên Compose tự sinh, thường gắn project/service/index | Định danh **một container cụ thể** trên Docker Engine |
| **Replica index** | `1`, `2`, `3` | Chỉ định một instance trong nhóm phục vụ các lệnh như `exec --index` |

Khi không có `container_name`, Compose thường sinh tên dễ đọc có dạng gần với:

~~~text
scaling-demo-api-1
scaling-demo-api-2
scaling-demo-api-3
~~~

**Không xây automation phụ thuộc cứng vào đúng định dạng tên này.** Phiên bản Compose, compatibility mode và cách tạo tên có thể khác. Dùng `docker compose ps` để biết tên hiện tại; dùng **service name `api`** trong lệnh Compose và giao tiếp liên service.

Khi thêm:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    container_name: fixed-api
~~~

bạn đang yêu cầu Docker Engine đặt **một tên cụ thể `fixed-api`** cho container. Không có chỗ cho replica thứ hai cùng dùng tên đó.

### Vì sao đặt hai project khác nhau vẫn có thể trùng tên?

Hai Compose project có thể có network và named volumes riêng nhờ project name, nhưng **Docker container name phải duy nhất trên cùng Docker Engine**.

~~~text
Project alpha → api → container_name: fixed-api
Project beta  → api → container_name: fixed-api
                                  ↑
                    Trùng tên trên một Docker Engine
~~~

Vì thế `docker compose -p alpha ...` và `docker compose -p beta ...` **không tự giải quyết** sự trùng lặp khi cùng hard-code `container_name: fixed-api`. Trái lại, nếu để Compose tự đặt tên, project name giúp namespace container thông thường.

**Phân biệt với trùng host port:** Dù container name khác nhau, hai container vẫn không thể bind cùng một host IP/port/protocol trên cùng Docker host khi cổng đã bị chiếm. Đây là **hai ràng buộc độc lập**.

## 2. Quy tắc chính thức: có `container_name` thì tối đa một replica

Theo mục `container_name` trong Compose Services Specification, Compose không cho scale một service vượt một container khi service đó khai báo `container_name`. Cố thử sẽ có lỗi.

~~~yaml
services:
  worker:
    image: python:3.12-alpine
    container_name: fixed-worker
    command: ["python", "-c", "import time; time.sleep(3600)"]
~~~

Lệnh một replica:

~~~bash
docker compose up -d --scale worker=1
~~~

vẫn hợp lý theo giới hạn số lượng. Lệnh:

~~~bash
docker compose up -d --scale worker=2
~~~

**không hợp lệ** vì container name đã cố định.

~~~mermaid
flowchart TD
    A["docker compose up --scale worker=3"] --> B{"service có container_name?"}
    B -->|"Có"| C["Không thể scale >1<br/>Báo lỗi"]
    B -->|"Không"| D["Compose tự sinh tên<br/>worker replica 1, 2, 3"]
    D --> E{"Có xung đột host port,<br/>volume hoặc tài nguyên?"}
    E -->|"Có"| F["Vẫn có thể fail khi tạo/chạy"]
    E -->|"Không"| G["Các replica có thể chạy<br/>Kiểm tra ps/health"]
~~~

**Không có mẹo quoting để đặt ba container cùng tên.** Tên container là một định danh riêng biệt, không phải nhãn nhóm. Khi cần nhóm có ba instance, **service** là đơn vị hợp lý để truy cập và quản lý, chứ không phải một container name cố định.

### `container_name` khác `hostname`

Compose còn có `hostname:`, nhưng trường này mô tả hostname **bên trong container**, không phải cơ chế đặt định danh Docker Engine như `container_name`.

Không dùng cùng một `hostname` trên mọi replica rồi mặc định cho rằng các process sẽ không bị nhầm định danh. Nhiều ứng dụng tạo job ID, metric labels hoặc lock dựa trên hostname; nếu mọi replica được gán một hostname giống nhau, có thể gây lỗi logic dù Compose vẫn cho scale.

Để quan sát các replica, có thể dùng `socket.gethostname()` hoặc container metadata và gắn định danh khi log. Nếu cần ID nghiệp vụ bền vững, hãy thiết kế ID riêng ở ứng dụng.

### `container_name` có thể hợp lý ở đâu?

Một số môi trường chỉ có **một container**, có tích hợp legacy dựa trên tên cố định, hoặc chạy job quản trị cần tên rõ có thể vẫn dùng `container_name`. Nhưng hãy chấp nhận đánh đổi:

- Service bị khóa tối đa một replica.
- Dễ trùng tên giữa các project trên cùng Engine.
- Khó tái sử dụng file Compose ở CI chạy song song.
- Script phụ thuộc tên container khó di chuyển hoặc đổi project.

**Mặc định khuyến nghị:** với những service có thể scale, **bỏ `container_name`**; dùng service names, labels và CLI Compose thay thế.

## 3. Scale một service bằng cách nào?

Với một service không có `container_name`:

~~~bash
docker compose up -d --scale api=3
docker compose ps api
~~~

`--scale api=3` yêu cầu Compose quản lý ba container cho service `api`; mỗi replica nhận cấu hình cơ sở của service đó: image, command, environment, network attachments, healthcheck và mounts đã khai báo.

Các cách biểu diễn số lượng có thể gặp:

~~~yaml
services:
  api:
    image: example/api:1.0
    scale: 3
~~~

Hoặc trong một số ngữ cảnh triển khai:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
~~~

`scale:` tại cấp service mô tả số container mặc định, còn `deploy.replicas` thuộc Compose Deploy Specification. Theo Compose Specification, khi khai báo **cả hai** thì giá trị phải **nhất quán**. Không suy rằng mọi triển khai chạy Compose-compatible tool hoặc nền tảng khác sẽ hỗ trợ toàn bộ phần `deploy` giống nhau.

Theo CLI Docker Compose, `docker compose up --scale SERVICE=NUM` **ghi đè `scale` trong file** cho lần thao tác tương ứng. Đối với lab, dùng CLI `--scale` để thấy rõ số lượng mong muốn và tránh trộn nhiều nguồn khai báo.

**Scale không đồng nghĩa autoscale:** `docker compose up --scale api=3` là thao tác đặt số lượng **tường minh**, không tự theo dõi CPU và tăng/giảm số replica liên tục. Compose local cũng không tự phân phối các replica sang nhiều Docker hosts như một hệ thống orchestration đa node.

## 4. Ba giới hạn cần kiểm tra trước khi scale

### 4.1. Giới hạn A — `container_name` cố định

~~~yaml
services:
  api:
    image: example/api:1.0
    container_name: my-app-api
~~~

Yêu cầu ba replica → **lỗi model/Compose scaling**. Cần **loại bỏ** thuộc tính cố định khỏi service cuối.

### 4.2. Giới hạn B — published host port cố định

Ngay cả sau khi xóa `container_name`:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18252:8000"
~~~

cả ba replica vẫn muốn chiếm cùng địa chỉ `127.0.0.1:18252/tcp` trên Docker host. Thông thường chỉ một container bind được; các replica khác có thể lỗi khi tạo/start.

**Không nhầm port container với host port:**

| Khái niệm | Ví dụ | Có được lặp giữa replica? |
| --- | --- | --- |
| Container port | `8000/tcp` | **Có.** Mỗi container có network namespace riêng |
| Host port cố định | `127.0.0.1:18252/tcp` | **Không** cùng lúc trên một host/interface/protocol |
| Host port động | Docker chọn các cổng host khác nhau | **Có**, vì mỗi replica nhận một cổng host riêng |
| Kết nối nội bộ qua service DNS | `http://api:8000` | Có thể truy cập một instance của service, tùy DNS/client |
| Một cổng ngoài qua gateway | Gateway publish `127.0.0.1:18253:80` | Một entrypoint; cơ chế phân phối backend cần cấu hình đúng |

Một thiết kế phổ biến:

~~~yaml
services:
  api:
    ports:
      - target: 8000
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Không đặt `published` cố định nên Docker có thể cấp **host port động** cho từng replica. Dùng `docker compose port --index` để biết port thật.

Với nền tảng không hỗ trợ mapping một `host_ip` cụ thể, Engine/Compose có thể từ chối cấu hình. Hãy kiểm tra trên Docker host bạn dùng. Tránh bỏ `host_ip` rồi vô tình publish trên mọi interface (`0.0.0.0`) ở máy có dữ liệu nhạy cảm.

Nếu API **chỉ có client nội bộ** trên Docker network, bạn có thể **không khai báo `ports`**, vì các container cùng network có thể kết nối thẳng tới `api:8000`. Tùy trường hợp, có thể dùng `expose: ["8000"]` làm khai báo tài liệu cho container port; `expose` **không publish host port** và bản thân nó không khởi động HTTP listener.

### 4.3. Giới hạn C — state và volume không phù hợp cho nhiều writer

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - shared_uploads:/srv/uploads

volumes:
  shared_uploads:
~~~

Nếu scale API lên ba replica, cả ba có thể mount **cùng một named volume** theo khai báo. Điều này không nhất thiết bị Compose từ chối, nhưng ứng dụng **phải xử lý đồng thời**, file locking, owner, quota, backup và tương thích filesystem.

Đối với PostgreSQL:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data
~~~

**Không scale `db=3` chỉ vì muốn ba database instance mạnh hơn.** Ba PostgreSQL process mở **cùng PGDATA** không tạo ra một cụm replication hợp lệ; có thể bị chặn bởi lock hoặc gây mất dữ liệu. Stateful scaling cần topology, replication, storage per node, failover, backup và khởi tạo cluster chuyên biệt.

Trong lab của bài, chỉ **API stateless** được scale; Redis đóng vai trò dependency một replica với named volume riêng.

## 5. Bỏ `container_name` nhưng vẫn quản trị thuận tiện

Nhiều người giữ `container_name` để dùng lệnh:

~~~bash
docker exec fixed-api sh
docker logs fixed-api
~~~

Với một service có nhiều replica, cách tốt hơn là sử dụng **service name và replica index**:

~~~bash
# Xem container thực tế của service api
docker compose ps api

# Chạy lệnh trong replica số 2
docker compose exec --index 2 api hostname

# Xem log của mọi replica api
docker compose logs --tail=50 api

# Chỉ log replica số 3
docker compose logs --index 3 --tail=50 api

# Xem public port của replica số 1
docker compose port --index 1 api 8000
~~~

Theo Docker Docs, `exec`, `logs` và `port` đều hỗ trợ `--index` cho service có nhiều replica.

**Không coi index là định danh vĩnh viễn của một instance.** Khi scale down, recreate hoặc thay image, container có thể bị xóa và tạo lại với ID/IP khác. Nếu nghiệp vụ cần job ownership lâu dài, phải lưu trạng thái/ID trong DB hoặc queue thay vì dựa vào tên container.

### Dùng service name thay container name để kết nối

Trong cùng network Compose, ứng dụng khác nên gọi:

~~~text
http://api:8000
redis://cache:6379
~~~

thay vì:

~~~text
http://my-api-container:8000
http://172.18.0.5:8000
~~~

Compose DNS giúp phân giải service name; khi container bị thay và nhận IP mới, service name vẫn là điểm tham chiếu ổn định ở mức cấu hình. Với service nhiều replica, DNS có thể trả nhiều endpoint, nhưng **không bảo đảm mỗi request được chia đều**. Client, DNS cache, connection pooling và HTTP keep-alive ảnh hưởng rất lớn.

Nếu cần một public URL và phân phối tải rõ ràng, thiết kế **reverse proxy hoặc load balancer** với chính sách backend, health, retry, connection draining và khả năng cập nhật endpoint phù hợp. Compose tự tạo nhiều container **không** thay thế kiến trúc cân bằng tải production.

## 6. Lab: lỗi do `container_name`, sau đó chạy ba replica

Bài lab có hai phiên bản Compose mô tả **cùng một project**:

- `compose.fixed.yaml`: API có `container_name: fixed-api-scale-lab`, host port cố định. Dùng để quan sát lỗi `--scale api=2`.
- `compose.scalable.yaml`: API **không có `container_name`**, không dùng host port cố định và hỗ trợ ba replica; thêm service client tùy chọn chỉ để thử DNS.
- `app.py`: HTTP server Python trả hostname của replica đang xử lý request và trạng thái Redis `PING`.
- Redis ở cả hai cấu hình có healthcheck và named volume `cache_data`; chỉ chạy **một replica**.

**Phạm vi:** đây là lab Docker Compose local phục vụ học tập; không phải cơ chế autoscaling, không xử lý session affinity hay HA production.

### Bước 1: Điều kiện, thư mục và lưu ý an toàn

Cần Docker Engine/Desktop và Docker Compose V2 đang chạy, có thể pull `python:3.12-alpine`, `redis:7-alpine`. Host port TCP `18252` trong lab cố định phải còn trống. Đừng dùng project/container name này trên Docker Engine có môi trường khác đang sở hữu.

Tạo thư mục riêng:

~~~text
container-name-scale-lab/
├── app.py
├── compose.fixed.yaml
└── compose.scalable.yaml
~~~

**Không đặt secret thật trong lab.** API chỉ gọi `PING` Redis, không lưu dữ liệu nghiệp vụ vào writable layer của API. Named volume Redis là dữ liệu lab và không được xóa ngẫu nhiên khi thử scale API.

### Bước 2: Viết ứng dụng HTTP tại `app.py`

~~~python
import os
import socket
from http.server import BaseHTTPRequestHandler, HTTPServer

CACHE_HOST = os.environ.get("CACHE_HOST", "cache")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Tránh in request header/cookie; chỉ in sự kiện có chủ đích.
        pass

    def reply(self, status, payload):
        data = payload.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            self.reply(200, "alive\n")
            return
        if self.path != "/":
            self.reply(404, "not-found\n")
            return

        ok = False
        try:
            with socket.create_connection(
                (CACHE_HOST, 6379), timeout=2
            ) as conn:
                conn.settimeout(2)
                conn.sendall(b"PING\r\n")
                ok = conn.recv(64).startswith(b"+PONG")
        except OSError:
            pass

        hostname = socket.gethostname()
        state = "ok" if ok else "unavailable"
        print(
            "request handled by", hostname, "redis", state,
            flush=True
        )
        self.reply(
            200 if ok else 503,
            f"replica={hostname}\ncache={state}\n"
        )


print("api listening on port 8000", flush=True)
HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Ý nghĩa:

- Mỗi container có tiến trình Python HTTP server riêng; `socket.gethostname()` giúp phân biệt replica.
- `GET /healthz` rất nhẹ và không cần Redis; đây là kiểm tra liveness đơn giản.
- `GET /` thử Redis `PING`, trả `cache=ok` khi kết nối được; khi Redis mất kết nối, API trả HTTP 503 nhưng process vẫn có thể running.
- Không có state cá nhân của replica trong ứng dụng. Vì vậy việc xóa một replica không làm mất bản ghi nghiệp vụ.
- Không có authentication, rate limit hay TLS. Chỉ dùng ở mạng lab/host loopback.

### Bước 3: Tạo `compose.fixed.yaml`

~~~yaml
name: container-name-scale-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6

  api:
    image: python:3.12-alpine
    container_name: fixed-api-scale-lab
    command: ["python", "-u", "/opt/demo/app.py"]
    volumes:
      - ./app.py:/opt/demo/app.py:ro
    environment:
      CACHE_HOST: cache
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
    ports:
      - "127.0.0.1:18252:8000"

volumes:
  cache_data:
~~~

**Hai thuộc tính quan sát:** `container_name: fixed-api-scale-lab` chặn scaling; `127.0.0.1:18252:8000` cũng sẽ là xung đột host port nếu nhiều replica được phép dùng nó. Lab sửa **cả hai** khi chuyển sang bản scalable.

### Bước 4: Kiểm tra model, chạy một replica

~~~bash
docker compose -f compose.fixed.yaml config --quiet
docker compose -f compose.fixed.yaml config
docker compose -f compose.fixed.yaml up -d
docker compose -f compose.fixed.yaml ps
~~~

Kết quả mong đợi: Redis healthy, một API healthy, tên container của API là `fixed-api-scale-lab`.

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18252/
~~~

Phản hồi ví dụ:

~~~text
replica=9c47aa1234f0
cache=ok
~~~

Tên hostname thực tế khác trên mỗi máy. Giá trị này **không nhất thiết trùng với `container_name`**; đừng dùng hostname của container như contract định danh production.

### Bước 5: Cố ý scale bản cố định lên hai replica

~~~bash
docker compose -f compose.fixed.yaml up -d --scale api=2
~~~

**Kết quả mong đợi là lệnh thất bại**, vì Compose không cho scale service có `container_name` vượt một container. Thông báo lỗi chính xác có thể khác theo phiên bản.

Dừng ở bước điều tra:

~~~bash
docker compose -f compose.fixed.yaml ps -a
docker compose -f compose.fixed.yaml config
~~~

Đừng chạy `docker rm -f fixed-api-scale-lab` hoặc xóa volume một cách mù quáng để “nhường tên”. Kể cả có xóa container hiện có, **file Compose vẫn buộc mọi replica mang cùng tên**, nên scale vẫn không hợp lệ.

**Điều cần kết luận:** lỗi này xảy ra do **mô hình đặt tên**, không phải do Redis, healthcheck, DNS hay thiếu CPU.

### Bước 6: Dọn container bản cố định mà giữ volume

Nếu muốn kiểm tra Redis data persistence ở bước sau, **trước khi dọn** hãy ghi một key khi cache vẫn đang chạy:

~~~bash
docker compose -f compose.fixed.yaml exec cache redis-cli SET lesson:seed "kept"
docker compose -f compose.fixed.yaml exec cache redis-cli GET lesson:seed
~~~

Sau đó mới gỡ container bản cố định:

~~~bash
docker compose -f compose.fixed.yaml down
~~~

Lệnh `down` gỡ container/network của project, nhưng mặc định **giữ named volume `cache_data`**. Không dùng `--volumes` chỉ để chuyển từ fixed sang scalable.

### Bước 7: Tạo `compose.scalable.yaml` không có `container_name`

~~~yaml
name: container-name-scale-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    volumes:
      - ./app.py:/opt/demo/app.py:ro
    environment:
      CACHE_HOST: cache
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
    ports:
      - target: 8000
        host_ip: 127.0.0.1
        protocol: tcp

  client:
    image: python:3.12-alpine
    profiles: [tools]
    command:
      - python
      - -c
      - |
        import urllib.request
        with urllib.request.urlopen(
            "http://api:8000/", timeout=3
        ) as response:
            print(response.read().decode(), end="")

volumes:
  cache_data:
~~~

Sự khác biệt với bản fixed:

1. **Không có `container_name` trên service `api`.**
2. Port `8000` bên trong mỗi container không thay đổi, nhưng **host port do Docker cấp động**.
3. Redis vẫn có **một replica** với volume riêng; tăng số API không biến Redis thành ba bản sao.
4. `client` chỉ có profile `tools` và không publish port. Nó được dùng để kiểm tra cách container khác truy cập tên service `api`.

Khi muốn chỉ truy cập API nội bộ, bạn có thể bỏ hoàn toàn `ports` ở service `api` và vẫn dùng `http://api:8000` từ `client`. Bản này giữ published ports động để người học có thể thử từng replica riêng từ host.

**Điểm an toàn:** `host_ip: 127.0.0.1` giới hạn mapping về loopback trên Docker host nếu nền tảng hỗ trợ. Không phát triển từ ví dụ bằng cách bỏ `host_ip` và vô tình mở API ra mọi interface trong một môi trường có thông tin thật.

### Bước 8: Xem cấu hình cuối và scale ba replica

~~~bash
docker compose -f compose.scalable.yaml config --quiet
docker compose -f compose.scalable.yaml config
docker compose -f compose.scalable.yaml up -d --scale api=3
docker compose -f compose.scalable.yaml ps
~~~

Kết quả kỳ vọng:

- Có **ba container thuộc service `api`**.
- Có **một container `cache`**, healthy.
- Các API dùng cùng image/config nhưng mỗi container có ID, hostname và network address riêng.
- Không có lỗi duplicate `container_name` hoặc duplicate fixed host port.
- `client` chưa được tạo vì profile `tools` chưa được bật/target.

`docker compose config` ở đây kiểm tra **mô hình**, chưa chứng minh Docker Engine có đủ RAM/CPU hoặc đang có cổng host phù hợp. Chỉ kết quả `ps`/health và lệnh thử runtime mới chứng minh ba replica thực sự hoạt động.

### Bước 9: Xem host port động của từng replica

~~~bash
docker compose -f compose.scalable.yaml port --index 1 api 8000
docker compose -f compose.scalable.yaml port --index 2 api 8000
docker compose -f compose.scalable.yaml port --index 3 api 8000
~~~

Ví dụ **minh họa, không phải cổng cố định**:

~~~text
127.0.0.1:49161
127.0.0.1:49162
127.0.0.1:49163
~~~

Dùng **giá trị thực tế** vừa nhận để gọi từ Docker host:

~~~bash
curl http://127.0.0.1:49161/
curl http://127.0.0.1:49162/
curl http://127.0.0.1:49163/
~~~

Mỗi kết quả có thể có `replica=<hostname>` khác nhau và `cache=ok`.

**Cực kỳ quan trọng:** Các host port 49161/49162/49163 ở ví dụ chỉ mang tính giải thích. Docker có thể cấp số khác ở lần tạo lại hoặc trên host khác; không hard-code vào CI hay tài liệu vận hành. Khi dùng port động, phải **truy vấn mapping** (hoặc đặt gateway cố định ở phía trước) thay vì dự đoán.

Với môi trường remote Docker context, loopback `127.0.0.1` ở mapping là **loopback của Docker host**, không nhất thiết là laptop đang chạy CLI. Kiểm tra vị trí Engine và chính sách kết nối trước khi kết luận dịch vụ không chạy.

### Bước 10: Xem và thao tác đúng replica qua index

~~~bash
docker compose -f compose.scalable.yaml exec --index 1 api hostname
docker compose -f compose.scalable.yaml exec --index 2 api hostname
docker compose -f compose.scalable.yaml exec --index 3 api hostname
~~~

Ba hostname có thể khác nhau, vì mỗi replica là container riêng.

Quan sát log:

~~~bash
docker compose -f compose.scalable.yaml logs --tail=40 api
docker compose -f compose.scalable.yaml logs --index 2 --tail=20 api
~~~

Với nhiều replica, log tổng hợp thường có tiền tố cho biết instance liên quan. Khi có lỗi, dùng `--index` để cô lập log/command theo replica, không cần đặt `container_name`.

**Không nhầm replica index với số thứ tự kinh doanh.** Nếu API giữ session/user/job chỉ ở một replica, mất instance đó có thể làm mất state. Lab không có session state, nên API có thể thay được.

### Bước 11: Gọi API bằng **service name** từ container client

Khi API đang chạy ba replica:

~~~bash
docker compose -f compose.scalable.yaml run --rm --no-deps client
~~~

`client` được **target trực tiếp** nên chạy được dù thuộc profile `tools`. Cờ `--no-deps` ở đây tránh yêu cầu lệnh one-off quản lý lại dependency không cần thiết; ta đã kiểm tra API và Redis đang hoạt động.

Client gọi:

~~~text
http://api:8000/
~~~

thay vì tên container kiểu `container-name-scale-lab-api-2` hoặc IP cụ thể.

Nếu gọi one-off client nhiều lần, bạn có thể nhìn thấy nhiều hostname khác nhau, **nhưng không phải cam kết round-robin**: DNS cache, socket reuse và quyết định kết nối của thư viện HTTP có thể làm tất cả lần thử vào một replica.

**Để có cân bằng tải có chủ đích**, hãy dùng gateway/load balancer được cấu hình phù hợp, kiểm thử phân phối request, health và connection draining, không chỉ dựa vào việc có nhiều A records từ DNS.

### Bước 12: Scale xuống rồi lên lại

~~~bash
docker compose -f compose.scalable.yaml up -d --scale api=1
docker compose -f compose.scalable.yaml ps
~~~

Compose điều chỉnh số replica còn một; các container API dư bị gỡ theo quy trình scale down. Redis vẫn là service riêng, named volume của nó không bị xóa chỉ vì API giảm số lượng.

Scale trở lại:

~~~bash
docker compose -f compose.scalable.yaml up -d --scale api=3
docker compose -f compose.scalable.yaml ps
~~~

Replica được tạo mới có thể có hostname, IP và dynamic host ports khác trước. Client nội bộ nên tiếp tục dùng `api:8000`; ứng dụng cần retry/reconnect khi một endpoint đang dùng biến mất.

**Không scale down tùy tiện những worker có job đang chạy** nếu ứng dụng chưa hỗ trợ shutdown, checkpoint và xác nhận job. Với API, cần xử lý request đang hoạt động và connection draining khi triển khai thật.

### Bước 13: Kiểm tra dữ liệu Redis vẫn ở volume riêng

Nếu ở bước 6 bạn đã lưu key `lesson:seed`, sau khi chuyển file và scale:

~~~bash
docker compose -f compose.scalable.yaml exec cache redis-cli GET lesson:seed
~~~

Kết quả kỳ vọng `"kept"`, vì hai file dùng **cùng project name** và cùng logical named volume `cache_data`, đồng thời `down` thường không xóa volume.

Lưu ý: lab không yêu cầu **scale Redis**. Đừng biến ví dụ này thành `--scale cache=3`, vì Redis với một data volume chung cần topology/stateful replication riêng.

### Bước 14: Dọn lab an toàn

Sau khi chắc chắn đang dùng đúng Docker context và thư mục lab:

~~~bash
docker compose -f compose.scalable.yaml down
~~~

Lệnh này gỡ container/network thuộc project, mặc định **giữ named volume `cache_data`**.

Chỉ nếu bạn đã xác nhận dữ liệu Redis này là **dữ liệu lab có thể xóa**, có thể dọn volume:

~~~bash
docker compose -f compose.scalable.yaml down --volumes
~~~

`--volumes` có thể xóa named volume `cache_data`. Không dùng nó để chữa lỗi `container_name` hoặc port publishing. File `app.py`, `compose.fixed.yaml` và `compose.scalable.yaml` trên host **không bị xóa** bởi lệnh này.

## 7. Sửa một file Compose hiện có thay vì tạo hai file như lab

Trong dự án thật, `container_name` có thể được khai báo ở base hoặc ở một override:

~~~yaml
# compose.yaml
services:
  api:
    image: example/api:1.0
~~~

~~~yaml
# compose.dev.yaml
services:
  api:
    container_name: my-dev-api
~~~

Với:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

service `api` cuối cùng **có `container_name`** dù file base không có. Nếu muốn scale đúng tổ hợp dev, cần sửa chính override hoặc loại giá trị đó bằng một cơ chế merge được hỗ trợ.

**Không chỉ xem file base rồi kết luận rằng service có thể scale.**

### Các cách xử lý

**Cách A — Xóa trường gốc/override:** dễ hiểu nhất, phù hợp khi bạn quản lý được cả hai file.

~~~yaml
services:
  api:
    image: example/api:1.0
    # Không khai báo container_name.
~~~

**Cách B — Có một override cần chủ động reset:** với bản Docker Compose hỗ trợ YAML tag `!reset`, có thể thử:

~~~yaml
services:
  api:
    container_name: !reset null
~~~

Sau đó bắt buộc:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.scale.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml -f compose.scale.yaml config
~~~

Trong mô hình cuối, phải xác nhận service `api` **không còn** giá trị `container_name`. Đừng dùng `container_name: ""` hoặc `null` theo suy đoán mà không kiểm tra hành vi phiên bản parser cụ thể.

**Cách C — Tách mô hình single-instance và scalable:** giữ một file chỉ cho môi trường legacy, file scalable không kế thừa `container_name`; phù hợp khi cả hai use case có lý do riêng. Lab đã minh họa điều này.

**Lưu ý về `!reset`:** đây là YAML tag riêng của Compose, không phải mọi parser YAML/Compose-compatible tool đều hiểu. Kiểm tra phiên bản Compose thực tế và kết quả `config` trên dev/CI.

## 8. `container_name` không phải ràng buộc scale duy nhất

Một service có thể đã bỏ tên cố định mà vẫn không phù hợp với `--scale 3`:

| Vấn đề | Vì sao scale có thể hỏng? | Hướng giải quyết |
| --- | --- | --- |
| `ports: ["18252:8000"]` | Mọi replica tranh một host port | Host port động, không publish API nội bộ, hoặc gateway riêng |
| `network_mode: host` | Nhiều process có thể tranh cùng listener trên host | Dùng bridge network và publish có kiểm soát, hoặc kiến trúc riêng |
| Ứng dụng bind `127.0.0.1` trong container | Container khác/port publish không truy cập được listener | App thường cần listen `0.0.0.0` trong container theo thiết kế bảo mật |
| File/SQLite ghi trên cùng named volume | Concurrency/file-locking, có thể corrupt hoặc race | Database server, object storage hoặc dữ liệu theo replica |
| Redis/PostgreSQL dùng chung data directory | Nhiều process stateful không tạo cluster hợp lệ | Replication/cluster chuyên biệt với storage mỗi node |
| Mỗi replica chạy migration khi startup | Race/lock/migration trùng | Chạy migration one-off trước khi scale app |
| Mỗi replica là một scheduler chạy job định kỳ | Một job có thể chạy N lần | Chọn leader, distributed lock hoặc một scheduler riêng |
| Session chỉ trong RAM của từng replica | Request tới instance khác không thấy session | Session store chia sẻ hoặc token/stateless session |
| Host CPU/RAM thiếu | N replica nhân tổng mức tiêu thụ | Đo `docker stats`, đặt giới hạn và khả năng chịu tải |
| Quá nhiều kết nối database | Mỗi replica tạo connection pool riêng | Giới hạn pool per replica, tính tổng pool, dùng proxy/pooler khi cần |
| Healthcheck quá dày | Số probe nhân theo replica tạo tải | Điều chỉnh interval/timeout/retries, tránh truy vấn nặng |
| Endpoint không được phân phối qua LB | Có nhiều replica nhưng traffic chỉ vào một | Cấu hình và kiểm thử reverse proxy/load balancer |

**Điểm quan trọng:** sửa đúng lỗi tên container chỉ **mở khóa khả năng tạo nhiều replica**, chưa chứng minh kiến trúc ứng dụng đã an toàn khi chạy nhiều instance.

## 9. Tài nguyên khi scale: chi phí tăng theo replica

Nếu một API replica dùng trung bình 150 MiB RAM và 0,2 CPU trong bài kiểm thử, thì ba replica có thể tiêu thụ khoảng 450 MiB và 0,6 CPU **chưa tính overhead, Redis và gateway**. Đây là cách ước tính đầu tiên, không phải cam kết mức sử dụng hoặc throughput.

Giả sử mỗi replica cấu hình giới hạn:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 256M
~~~

Nếu nền tảng/phiên bản Docker Compose áp dụng được các ràng buộc này, chúng thường được hiểu **theo từng container**, không phải ngân sách tài nguyên dùng chung của toàn service. Với ba replica, tổng giới hạn danh nghĩa có thể xấp xỉ **1,5 CPU và 768 MiB** (chưa tính overhead), nhưng giới hạn không đồng nghĩa ứng dụng luôn tiêu thụ bằng mức đó.

**Cần kiểm tra thực tế:** khả năng áp dụng `deploy.resources`, cách runtime thực thi CPU quota/memory limit và sự khác biệt giữa Compose local/Swarm/Compose-compatible tools có thể khác nhau. Dùng:

~~~bash
docker stats --no-stream
docker compose ps
~~~

và nếu cần `docker inspect` trên container thật để biết cấu hình đã được áp dụng. Không chỉ nhìn `deploy:` trong YAML rồi kết luận môi trường đã được enforce đầy đủ.

### Tính ngân sách kết nối database

Nếu một replica có connection pool tối đa **20** kết nối PostgreSQL:

| Số replica API | Tổng giới hạn pool lý thuyết |
| --- | ---: |
| 1 | 20 |
| 3 | 60 |
| 5 | 100 |
| 10 | 200 |

Ngoài API, database còn kết nối từ migration, worker, monitoring và admin. Khi scale cần kiểm tra `max_connections`, giới hạn pool, transaction duration và tài nguyên DB. Đừng tăng replica chỉ theo CPU web rồi khiến DB cạn kết nối.

### Tính tải healthcheck

Giả sử `interval: 10s`, mỗi API replica có healthcheck riêng:

\[
\text{Số probe/phút} \approx N \times \frac{60}{10}
\]

Với ba replica là **khoảng 18 lượt/phút**; với 30 replica là **khoảng 180 lượt/phút**. Lab dùng `/healthz` nhẹ, không query Redis cho mỗi healthcheck để tránh tạo tải không cần thiết.

Những giá trị chỉ là ước tính khi probe hoàn thành nhanh; độ trễ và scheduling làm nhịp thực tế thay đổi.

## 10. Khi nào cần gateway hoặc reverse proxy?

Nếu yêu cầu là **một URL duy nhất** cho khách hàng:

~~~text
http://localhost:18253/
~~~

trong khi phía sau có ba API replica, thiết kế hợp lý hơn là:

~~~mermaid
flowchart LR
    U["Client"] --> G["Gateway: host port duy nhất"]
    G --> A1["api replica 1 :8000"]
    G --> A2["api replica 2 :8000"]
    G --> A3["api replica 3 :8000"]
    A1 --> R["Redis / DB"]
    A2 --> R
    A3 --> R
~~~

Mô hình khái niệm:

~~~yaml
services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18253:80"
    # Cần cung cấp cấu hình LB và backend discovery phù hợp.

  api:
    image: example/api:1.0
    # Không có container_name và không publish host port cố định.
    expose:
      - "8000"
~~~

Đây là **sơ đồ cấu hình**, chưa phải Compose file chạy được hoàn chỉnh: Nginx còn cần cấu hình proxy, service discovery, điều kiện DNS refresh, health checks và network attachment.

**Không coi `proxy_pass http://api:8000` đơn giản là bằng chứng có load balancing ổn định.** Khi replica thay IP, proxy phải phát hiện/cập nhật backend phù hợp, có thể cần DNS resolver động hoặc tích hợp với orchestrator. Cách implement phụ thuộc phiên bản Nginx/reverse proxy.

Một gateway tốt còn cần:

- Timeout, retry phù hợp để không gửi lại request không idempotent một cách nguy hiểm.
- Health/readiness để tránh gửi traffic vào replica chưa sẵn sàng.
- Connection draining khi scale down/recreate.
- Giới hạn upload, rate limiting và bảo vệ secrets/TLS.
- Log/metrics có phân biệt backend để phát hiện lệch tải.

## 11. Điều tra lỗi theo từng lớp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `--scale api=2` lỗi ngay | `container_name` còn trong service cuối | `docker compose config`, xóa/reset trường và kiểm tra lại |
| Hai project khác nhau cùng lỗi container name | Cùng hard-code tên trên một Docker Engine | Bỏ `container_name` hoặc kiểm tra ownership/đặt tên riêng nếu single-instance |
| Đã bỏ container_name nhưng replica thứ hai không start | Published host port cố định | `ports` trong `config`, `docker compose ps`, host port mapping |
| API chạy nhưng host không kết nối | Bind IP sai, remote Docker context, published port động | `docker compose port --index`, kiểm tra Docker host thật |
| API nội bộ gọi `localhost` rồi lỗi | `localhost` trỏ vào chính container caller | Dùng service DNS `api:8000` trong network chung |
| Truy cập qua service DNS nhưng luôn vào một replica | Client cache DNS/kết nối hoặc không có LB thực sự | Kiểm tra DNS/client/pool và gateway; không mặc định round-robin |
| Scale lên 3 nhưng chỉ có 1 hoặc 2 running | Tạo container lỗi, thiếu tài nguyên, healthcheck, published port hoặc config khác | `ps -a`, `logs`, Docker Engine events |
| Một replica unhealthy | App hoặc probe bị lỗi ở instance đó | `logs --index`, `exec --index`, `docker inspect .State.Health` |
| `docker compose exec api` vào replica không mong đợi | Service có nhiều instance, mặc định index không được chọn theo ý người dùng | Chỉ rõ `--index` |
| Recreate/scale khiến IP thay | Container có IP mới nhưng service name giữ | Dùng DNS service và reconnect, không hard-code IP |
| Scale API làm DB quá tải | Tổng connection pool và số request tăng | Đo pool/max_connections, `docker stats`, traces/DB metrics |
| Scale app làm job bị xử lý hai lần | Từng replica cùng chạy scheduler | Tách scheduler, dùng lock/idempotency |
| File upload biến mất khi scale down | File ghi vào writable layer của một replica | Dùng storage bền vững chia sẻ an toàn hoặc object storage |
| Redis data lỗi khi cũng scale Redis | Multiple stateful processes không có cluster/volume riêng | Thiết kế Redis replication/cluster chuyên biệt |
| `deploy.replicas` khác `scale` | Hai cấu hình số lượng không nhất quán | Chọn một cơ chế rõ, kiểm tra Compose Spec và CLI |
| `down -v` khiến cache/database mất dữ liệu | Named volume của project bị xóa | Chỉ dùng cho lab được phép reset; restore backup nếu có |

### Các lệnh chẩn đoán cốt lõi

~~~bash
# 1. Phiên bản và model thực (nhớ dùng đúng file/project)
docker compose version
docker compose -f compose.scalable.yaml config --quiet
docker compose -f compose.scalable.yaml config

# 2. Những container API đang chạy
docker compose -f compose.scalable.yaml ps -a
docker compose -f compose.scalable.yaml logs --tail=60 api

# 3. Replica 2 có host port và hostname nào?
docker compose -f compose.scalable.yaml port --index 2 api 8000
docker compose -f compose.scalable.yaml exec --index 2 api hostname

# 4. Redis có healthy không?
docker compose -f compose.scalable.yaml exec cache redis-cli PING

# 5. Tài nguyên của các container trên Engine
docker stats --no-stream
~~~

Nếu tên của file Compose khác lab, thay đúng đường dẫn thực tế. Đặc biệt trong dự án có nhiều `-f`, một `container_name` từ file override có thể xuất hiện ở model cuối dù base không có.

## 12. Quy trình sửa lỗi scale an toàn trong dự án thật

Một quy trình ít rủi ro:

1. **Xác định Docker context và project name** đang phục vụ ứng dụng. Tránh thao tác nhầm stack production.
2. **Chụp trạng thái hiện tại**: `docker compose ps -a`, `logs`, kết quả healthcheck, published ports và volumes.
3. **Kiểm tra mô hình cuối** với đúng các file `-f`, profiles và env của lần triển khai: `docker compose config`.
4. **Tìm `container_name`** trên service cần scale; xác định file nào khai báo, kể cả override/anchor/extends.
5. **Xóa hoặc reset đúng thuộc tính**, không tạo thêm container name dạng `api-1` cho cùng một service.
6. **Kiểm tra `ports`**: bỏ published host port cố định cho service nhiều replica, hoặc đổi sang dynamic host ports/gateway.
7. **Đánh giá state**: session, uploaded files, queue, scheduled jobs và DB connections có chịu được nhiều replica không?
8. **Kiểm tra resource budget**: CPU, RAM, database pool, healthcheck và các giới hạn của Docker host.
9. **Chạy `docker compose config --quiet`** để kiểm tra model. Lệnh này không thay test runtime.
10. **Scale từng bước**, ví dụ từ 1 → 2 → 3, kiểm tra `ps`, log, health và phép thử HTTP theo từng replica.
11. **Quan sát ảnh hưởng tới client**: DNS, retry, LB, connection draining và lỗi 5xx khi scale down.
12. **Giữ dữ liệu bền vững**: không dùng `down --volumes` để sửa lỗi `container_name`.
13. **Ghi lại lệnh scale thật** và khả năng rollback về số replica cũ; thay đổi số lượng không phải migration dữ liệu.

**Lưu ý:** thay cấu hình `container_name` có thể làm Compose tạo lại container với tên mới. Nếu ứng dụng ngoài Compose đang hard-code tên cũ hoặc scripts dùng `docker exec fixed-api`, cần cập nhật chúng trước khi triển khai.

## 13. Các câu hỏi tự kiểm tra

**Câu 1.** Vì sao `container_name: fixed-api` không phù hợp với `--scale api=3`?  
**Đáp án:** Ba container không thể cùng có tên `fixed-api`; Compose Specification cấm scale service có `container_name` vượt một replica.

**Câu 2.** `docker compose up -d --scale api=1` có bị chặn vì `container_name` không?  
**Đáp án:** Không do quy tắc “vượt một”. Nhưng các lỗi runtime khác như trùng tên với container của project khác vẫn có thể xảy ra.

**Câu 3.** Đổi `-p project_a` sang `-p project_b` có tránh trùng `container_name: fixed-api` không?  
**Đáp án:** Không khi hai project chạy trên cùng Docker Engine: tên container đã hard-code vẫn trùng.

**Câu 4.** Sau khi bỏ `container_name`, file có `ports: ["18252:8000"]` có chắc scale lên ba instance không?  
**Đáp án:** Không. Các replica có thể cùng tranh một host port cố định; dùng cổng động, kết nối nội bộ hoặc gateway riêng.

**Câu 5.** Ba API replica cùng nghe port `8000` **bên trong container** có xung đột không?  
**Đáp án:** Không, vì mỗi container có network namespace riêng. Xung đột phát sinh nếu cùng bind một host port.

**Câu 6.** Có thể dùng lệnh nào để xem port host động của API replica thứ hai?  
**Đáp án:** `docker compose port --index 2 api 8000` trong đúng project/file.

**Câu 7.** Làm sao exec vào replica thứ ba mà không biết container name tự sinh?  
**Đáp án:** `docker compose exec --index 3 api hostname` hoặc lệnh mong muốn sau `api`.

**Câu 8.** Client cùng Docker network nên gọi `api:8000` hay IP/container name cố định?  
**Đáp án:** `api:8000` theo service DNS, kết hợp retry/reconnect.

**Câu 9.** DNS trả nhiều địa chỉ IP của API có đảm bảo request được phân đều không?  
**Đáp án:** Không. Phân phối còn phụ thuộc DNS cache, client HTTP pooling và load balancer.

**Câu 10.** Nếu ứng dụng cần một host port ổn định nhưng backend có nhiều replica, nên làm gì?  
**Đáp án:** Dùng một gateway/load balancer publish cổng cố định và phân phối tới các backend qua network nội bộ, với health và discovery phù hợp.

**Câu 11.** Có nên scale PostgreSQL từ 1 lên 3 khi cả ba cùng mount `postgres_data` không?  
**Đáp án:** Không. Stateful replication/cluster cần kiến trúc riêng và storage/ownership phù hợp, không phải ba process dùng chung PGDATA.

**Câu 12.** Một service API scale lên năm replica, mỗi replica có DB pool tối đa 20. Tổng khả năng mở kết nối theo pool là bao nhiêu?  
**Đáp án:** Tối đa khoảng 100 kết nối từ API, chưa tính worker/monitoring/migration.

**Câu 13.** `docker compose config --quiet` thành công đã chứng minh ba replica chạy được không?  
**Đáp án:** Không. Nó kiểm tra mô hình; lỗi host port, thiếu RAM/CPU, image và health có thể chỉ xuất hiện ở runtime.

**Câu 14.** Có thể dùng `restart: always` thay cho `--scale api=3` không?  
**Đáp án:** Không. Restart policy quản lý vòng đời **một container** khi dừng/thoát, không tự tạo ba replica.

**Câu 15.** Nếu trong `compose.dev.yaml` vẫn có `container_name`, việc xóa trường khỏi base có đủ không?  
**Đáp án:** Không. Model đã merge vẫn có thể giữ giá trị từ override. Phải xem `docker compose -f A -f B config`.

**Câu 16.** Tại sao không lưu upload chỉ trong writable layer của một API replica?  
**Đáp án:** Khi replica bị recreate/scale down, file có thể mất. Dùng storage bền vững phù hợp và cơ chế đồng thời an toàn.

**Câu 17.** Dùng `docker compose down --volumes` có phải cách sửa `container_name` lỗi không?  
**Đáp án:** Không. Nó có thể xóa named volume dữ liệu nhưng không thay quy tắc tên cố định của service.

**Câu 18.** Scale lên nhiều container bằng Compose local có đồng nghĩa tự động autoscale theo CPU và failover đa node không?  
**Đáp án:** Không. `up --scale` đặt số replica tường minh trên nền tảng đang chạy; cần cơ chế điều phối riêng cho autoscaling/đa host.

**Ghi nhớ:** `container_name` cố định là **khóa một service vào một container**. Muốn scale, bỏ trường này và để Compose tạo tên từng replica. Sau đó tiếp tục giải quyết **published ports, service discovery, state, CPU/RAM và database connections**; scale chỉ thực sự thành công khi các replica chạy khỏe và ứng dụng chịu được nhiều instance.

## Tài liệu tham khảo

- Docker Docs — [Compose Services: `container_name`](https://docs.docker.com/reference/compose-file/services/#container_name): quy tắc chỉ một container khi khai báo tên cố định.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): `--scale SERVICE=NUM`, tạo/recreate và điều chỉnh số replica.
- Docker Docs — [Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `deploy.replicas` và resource constraints theo ngữ cảnh nền tảng.
- Docker Docs — [Compose Services: `scale`](https://docs.docker.com/reference/compose-file/services/#scale): số replica mặc định, quan hệ với `deploy.replicas`.
- Docker Docs — [`docker compose port`](https://docs.docker.com/reference/cli/docker/compose/port/): tìm host port, `--index` cho replica.
- Docker Docs — [`docker compose exec`](https://docs.docker.com/reference/cli/docker/compose/exec/): thao tác vào container của service theo `--index`.
- Docker Docs — [`docker compose logs`](https://docs.docker.com/reference/cli/docker/compose/logs/): log nhiều replica và `--index`.
- Docker Docs — [Compose networking](https://docs.docker.com/compose/how-tos/networking/): service names, container IP thay đổi và kết nối lại.
- Docker Docs — [Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): host port cố định/động, giới hạn host IP.
- Docker Docs — [Compose Volumes](https://docs.docker.com/compose/how-tos/volumes/): named volumes, vòng đời dữ liệu và chia sẻ tài nguyên.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): gỡ project và tác động của `--volumes`.
