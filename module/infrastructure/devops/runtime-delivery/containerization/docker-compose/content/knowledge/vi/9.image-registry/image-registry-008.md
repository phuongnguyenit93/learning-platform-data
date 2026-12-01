# Image và registry

## Quản lý image cache cục bộ và dọn image có chủ đích

Khi làm việc với Docker Compose, máy phát triển hoặc runner kiểm thử thường tích lũy nhiều image: image kéo từ registry, image được build từ mã nguồn, các phiên bản cũ của cùng một tag và các lớp build được lưu để tăng tốc lần build kế tiếp. Dung lượng tăng dần theo thời gian, nhưng **xóa nhầm một image còn cần thiết** có thể làm chậm lần khởi động sau, gây lỗi khi không có mạng hoặc làm mất khả năng chạy lại artifact cũ để điều tra sự cố.

Trong module **DEVOPS_DOCKER_COMPOSE**, người học khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck và phụ thuộc, phục vụ môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo. Bài này tập trung vào một phần vận hành quan trọng: **quan sát image cache trên Docker Engine, xác định image nào còn được sử dụng và dọn đúng phạm vi**. Tư duy này đặc biệt cần thiết khi stack có thêm database, secrets và dữ liệu bền vững: dọn image là một hoạt động khác với xóa container hoặc volume.

Mục tiêu không phải xóa càng nhiều càng tốt. Mục tiêu là **biết rõ mình định xóa gì, vì sao image đó có thể tái tạo hoặc tải lại, tác động đến container nào và cách kiểm tra kết quả**.

### 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **image local**, **tag**, **image ID**, **shared layer**, **build cache**, **container** và **volume**.
2. Xem danh sách image, image của một project Compose và dung lượng Docker đang chiếm.
3. Xác định image nào đang được container tham chiếu, kể cả container ở trạng thái **stopped**.
4. Hiểu đúng **dangling image**, **unused image**, và giới hạn của chỉ số **RECLAIMABLE**.
5. Chọn giữa **docker image rm**, **docker image prune**, **docker image prune -a** và **docker builder prune** theo mức tác động.
6. Tránh dùng **docker system prune**, **docker compose down -v** hoặc cờ **--force** chỉ để giải quyết sự cố dung lượng nhỏ.
7. Thực hành một chu trình pull–build–rebuild–inspect–cleanup có thể giải thích và kiểm chứng.

### 2. Image cache cục bộ thực sự là gì?

Khi chạy:

~~~bash
docker compose pull
docker compose build
docker compose up -d
~~~

Docker Engine và builder có thể lưu những loại dữ liệu khác nhau trên máy:

| Thành phần | Ví dụ | Vai trò | Có phải dữ liệu ứng dụng bền vững? |
|---|---|---|---|
| **Image trong local image store** | **redis:7-alpine**, **local-cache-lab-api:dev** | Tập lớp filesystem và metadata để tạo container | Không |
| **Image tag/reference** | **local-cache-lab-api:dev** | Tên có thể trỏ đến một image cụ thể | Không |
| **Image ID** | **sha256:...** | Nhận diện nội dung image trong Docker Engine | Không |
| **Shared image layers** | Các lớp base image dùng chung | Nhiều image có thể chia sẻ dữ liệu lớp, giúp tiết kiệm dung lượng | Không |
| **Build cache** | Kết quả bước **RUN**, **COPY** được builder lưu | Tăng tốc lần build sau khi đầu vào tương ứng không đổi | Không |
| **Container writable layer** | Tệp tạm được ghi bên trong container | Trạng thái ghi của một container cụ thể | Thường không; có thể mất khi recreate |
| **Named volume** | **redis_data** | Giữ dữ liệu qua vòng đời container theo cấu hình volume | Có thể có; cần backup/restore riêng |
| **Registry từ xa** | Docker Hub hoặc registry nội bộ | Nơi phân phối/lưu image đã publish | Không nằm trong local cache của máy |

Một container được tạo **từ image**, nhưng sau khi container tồn tại, việc tag đó được cập nhật không tự thay nội dung image mà container đang dùng. Tương tự, khi xóa một tag, Docker có thể chỉ gỡ reference; các layer được chia sẻ hoặc đang cần cho tài nguyên khác vẫn có thể ở lại.

**Image cache** trong cách nói đời thường thường bao hàm cả image đã pull/build và bộ nhớ đệm builder. Về mặt thao tác, cần tách hai khái niệm:

- **Image store** là nơi các image có thể được tham chiếu để tạo container. Kiểm tra bằng **docker image ls** và **docker image inspect**.
- **Build cache** là dữ liệu builder tái sử dụng giữa các lần build. Kiểm tra dung lượng tổng quan bằng **docker system df -v**; dọn bộ nhớ đệm không còn sử dụng bằng **docker builder prune** (hoặc công cụ dành cho builder đang dùng).

Xóa build cache có thể khiến lần build sau chậm hơn mà **không nhất thiết xóa image đã được tag**. Ngược lại, xóa một image không có nghĩa toàn bộ build cache hoặc các lớp được image khác chia sẻ sẽ biến mất.

### 3. Các lệnh quan sát trước khi dọn dẹp

Bắt đầu bằng lệnh **chỉ đọc**, không làm thay đổi image/container:

~~~bash
docker image ls
docker image ls -a
docker image ls --filter dangling=true
docker ps -a
docker system df
docker system df -v
~~~

| Lệnh | Cần quan sát |
|---|---|
| **docker image ls** | Repository, tag, image ID, thời điểm tạo và kích thước hiển thị |
| **docker image ls -a** | Danh sách image rộng hơn trong local image store; hữu ích khi phân tích image không có tag |
| **docker image ls --filter dangling=true** | Các image dạng dangling: không còn tag thích hợp để tham chiếu thông thường |
| **docker ps -a** | Container đang chạy **và** đã dừng; image mà container đó được tạo từ |
| **docker system df** | Tổng dung lượng các nhóm Images, Containers, Local Volumes, Build Cache |
| **docker system df -v** | Chi tiết dung lượng, shared/unique size, container count hoặc thông tin bộ nhớ đệm tùy loại |

**Đừng cộng đơn giản tất cả số SIZE của docker image ls** rồi kết luận đó là dung lượng riêng trên đĩa của từng image. Nhiều image dùng chung layer; cùng một layer có thể xuất hiện trong kích thước logic của nhiều image. Chỉ số dung lượng được Docker trình bày cũng phụ thuộc storage driver và backend.

Đối với một project Compose, thêm:

~~~bash
docker compose config --services
docker compose ps -a
docker compose images
~~~

- **config --services** xác minh tên service trong cấu hình hiệu lực.
- **compose ps -a** cho biết container của project, kể cả những container đã dừng.
- **compose images** hiển thị các image gắn với **container của project** khi container đã tồn tại. Nếu chỉ build image mà chưa tạo container, đừng mặc định nó xuất hiện trong bảng này.

Nếu có nhiều project trên cùng Docker Engine, **docker image ls** và **docker image prune** là các thao tác ở phạm vi **toàn Engine**, không tự giới hạn vào project Compose đang đứng. Đây là lý do cần kiểm tra **docker ps -a** trước khi xóa.

### 4. Phân biệt dangling và unused

Giả sử bạn build hai lần cùng một tag **local-cache-lab-api:dev**:

~~~text
Trước: local-cache-lab-api:dev --> Image A
Sau:   local-cache-lab-api:dev --> Image B
                                     |
                                     +--> Container mới
        Image A --> có thể không còn tag (dangling)
~~~

Nếu Image A không còn tag nào tham chiếu, nó có thể hiển thị là **<none>:<none>** và thuộc nhóm **dangling**. Tuy nhiên:

- Một image **dangling** có thể vẫn được một container cũ tham chiếu; lúc đó không nên suy luận rằng nó có thể xóa ngay.
- Một image **unused** là image không còn được bất cứ container nào sử dụng theo điều kiện kiểm tra của lệnh; nó có thể **vẫn có repository/tag** rõ ràng.
- **docker image prune** mặc định nhằm dọn **dangling image không được container sử dụng**.
- **docker image prune -a** mở rộng sang **mọi image không được container nào tham chiếu**, kể cả image có tag, với các bộ lọc áp dụng.

**Container đã stop vẫn tính là container tham chiếu image.** Vì thế image gắn với một container dừng có thể chưa đủ điều kiện để prune, trong khi image đã pull sẵn để chuẩn bị cho ngày mai nhưng chưa tạo container lại có thể bị **prune -a** dọn mất.

Chỉ số **RECLAIMABLE** là ước tính dung lượng có thể thu hồi dưới điều kiện của Docker, không phải cam kết rằng một lệnh prune cụ thể sẽ giải phóng đúng con số đó. Bộ lọc, container reference và shared layers ảnh hưởng đến kết quả thực tế.

### 5. Mô hình quyết định cleanup

~~~mermaid
flowchart TD
    A["Cần giải phóng dung lượng?"] --> B["docker system df -v + image ls + ps -a"]
    B --> C{"Đối tượng muốn dọn?"}
    C -->|"Image/tag xác định"| D["Kiểm tra image ID, container và khả năng pull/build lại"]
    D --> E["docker image rm <image:tag>"]
    C -->|"Dangling image"| F["Xem danh sách dangling và container references"]
    F --> G["docker image prune (có xác nhận)"]
    C -->|"Image unused rộng hơn"| H["Đánh giá toàn Engine và image cần giữ"]
    H --> I["docker image prune -a (chỉ khi đã xác nhận phạm vi)"]
    C -->|"Build cache"| J["Đánh giá cache, tốc độ build lại"]
    J --> K["docker builder prune"]
    E --> L["docker system df -v + kiểm tra stack"]
    G --> L
    I --> L
    K --> L
~~~

Để quyết định có dọn hay không, hãy trả lời đủ bốn câu: **image thuộc project nào**, **có container nào đang sử dụng không**, **lúc cần có thể pull/build lại không**, và **mục tiêu là dọn tag/image hay build cache**. Nếu một câu trả lời chưa rõ, tiếp tục quan sát thay vì dùng lệnh xóa diện rộng.

### 6. Bài lab: API tự build và Redis kéo từ registry

Bài lab sử dụng hai service trên cùng default network:

- **api:** build image từ Dockerfile và gắn tag **local-cache-lab-api:dev**. API dùng thư viện chuẩn Python để gửi lệnh **PING** tới Redis.
- **redis:** dùng image có sẵn **redis:7-alpine**, có healthcheck và named volume **redis_data**.

Chúng ta sẽ quan sát image sau **pull**, **build**, **up** và **rebuild**; cuối cùng dọn **một image tag local đã xác định**, không xóa volume.

#### 6.1. Điều kiện thực hành

Cần Docker Engine hoạt động, Docker Compose v2, terminal, trình soạn thảo UTF-8, kết nối mạng để tải image lúc đầu và cổng **8080** trên host chưa được sử dụng.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
local-image-cache-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Chạy mọi lệnh Compose trong thư mục **local-image-cache-lab**.

#### 6.2. Viết API kiểm tra Redis

Nội dung **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REVISION = "v1"


def redis_ping():
    host = os.environ.get("REDIS_HOST", "redis")
    with socket.create_connection((host, 6379), timeout=2) as conn:
        conn.settimeout(2)
        # Lệnh PING theo giao thức RESP của Redis.
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        reply = conn.recv(64)
        return reply.startswith(b"+PONG\r\n")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        try:
            ok = redis_ping()
        except OSError as exc:
            self.log_error("Redis unavailable: %s", exc)
            ok = False

        status = 200 if ok else 503
        if self.path == "/health":
            payload = {"status": "ok" if ok else "unhealthy"}
        else:
            payload = {"revision": REVISION, "redis_ping": ok}

        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API **không cần cài thư viện bên ngoài**; đoạn gửi **PING** chỉ phục vụ lab, không phải một Redis client đầy đủ để triển khai thực tế.

Nội dung **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Nội dung **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

#### 6.3. Khai báo Compose

Nội dung **compose.yaml**:

~~~yaml
name: local-image-cache-lab

services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    image: local-cache-lab-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    pull_policy: build
    environment:
      REDIS_HOST: redis
    depends_on:
      redis:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8000"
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

volumes:
  redis_data:
~~~

Những điểm liên quan trực tiếp đến việc quản lý image:

1. **redis** có **image** mà không có **build**: lấy image qua registry/local store theo chính sách pull.
2. **api** có **build** cùng **image**: builder tạo image từ source và gắn tag local **local-cache-lab-api:dev**.
3. **pull_policy: build** giúp thể hiện rõ ý định build API bằng Compose v2 có hỗ trợ giá trị này. Nếu Compose hiện tại không hiểu trường đó, hãy kiểm tra phiên bản plugin; không tùy ý bỏ tùy chọn mà không xem lại hành vi pull/build.
4. **redis_data** là **named volume** dùng lưu dữ liệu Redis khi container thay đổi. Dọn image không đồng nghĩa dọn volume.
5. API gọi Redis qua tên service **redis** trong mạng do Compose tạo. API publish cổng **8080** của host để kiểm tra HTTP; Redis không publish cổng 6379 ra host.

#### 6.4. Pull, build, chạy và ghi nhận dung lượng

Chạy theo thứ tự:

~~~bash
docker compose config --quiet
docker compose pull redis
docker compose build api
docker image ls redis
docker image ls local-cache-lab-api
docker system df -v
docker compose up -d
docker compose ps
docker compose images
~~~

**Kỳ vọng:** Docker đã có image cho Redis và API; **docker compose images** sau khi **up** hiển thị image gắn với container của hai service. API sẽ đạt healthcheck khi Redis trả lời **PING**.

Kiểm tra:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Trên Windows PowerShell, có thể dùng **curl.exe** nếu **curl** được ánh xạ thành lệnh khác. Phản hồi **/** dự kiến:

~~~json
{"revision": "v1", "redis_ping": true}
~~~

Khi gọi **/health**, kết quả dự kiến là **{"status":"ok"}**. Nếu gặp HTTP 503, kiểm tra **docker compose ps** và **docker compose logs --tail=60 redis api**; lỗi kết nối Redis là lỗi runtime, không phải dấu hiệu thiếu image.

#### 6.5. Quan sát image và container đang sử dụng

~~~bash
docker compose ps -a
docker compose images
docker image ls --filter reference=local-cache-lab-api
docker image inspect local-cache-lab-api:dev
docker system df -v
~~~

Đọc các thông tin:

- **docker image inspect** cung cấp metadata của image, trong đó có **Id** và cấu hình.
- **docker compose images** liên hệ container của project với image thực tế được dùng.
- **docker compose ps -a** cho biết service có container nào đang chạy hoặc đã dừng.
- **docker system df -v** giúp đánh giá tổng dung lượng và phần dữ liệu chia sẻ, tránh nhầm tổng SIZE với mức thu hồi thực tế.

**Không xóa image API đang dùng chỉ vì image đó có tag dev.** Đối với một stack đang chạy, cần xác định kế hoạch dừng/thay container trước. Dù có thể giải quyết một số thao tác bằng cờ ép, không dùng **docker image rm -f** để vượt xung đột tham chiếu mà chưa hiểu hậu quả.

### 7. Rebuild cùng một tag và quan sát image cũ

Mở **api/app.py**, sửa:

~~~python
REVISION = "v1"
~~~

thành:

~~~python
REVISION = "v2"
~~~

Sau đó:

~~~bash
docker compose up -d --build api
curl http://127.0.0.1:8080/
docker compose images
docker image ls local-cache-lab-api
docker image ls --filter dangling=true
docker system df -v
~~~

**Kỳ vọng:** API trả **"revision": "v2"**, trong khi tag trong Compose vẫn là **local-cache-lab-api:dev**. Image mới có thể mang image ID khác vì source code được **COPY** đã thay đổi. Image cũ có thể không còn tag và xuất hiện dưới dạng **<none>**, nếu không có reference nào khác và tùy cách engine/builder quản lý image.

**Không bắt buộc phải thấy image dangling trong mọi môi trường.** Engine có thể có hình thức lưu cache, reference hoặc hoạt động dọn khác nhau. Nếu danh sách dangling rỗng, đó không phải bằng chứng build thất bại; dùng HTTP output, **compose images** và log build để xác nhận.

Nếu bạn chỉ chạy **docker compose build api**, image được tạo/cập nhật nhưng **container cũ chưa tự thay đổi**. Lệnh **docker compose up -d api** hoặc **up -d --build api** giúp cập nhật container theo image/cấu hình mới. **docker compose restart api** không phải cách áp dụng image vừa build cho một container đã tạo trước đó.

### 8. Dọn chính xác một image/tag đã biết

Đây là cách có phạm vi dễ kiểm soát nhất khi đã chắc chắn image thuộc lab và có thể build lại.

Trước tiên, kết thúc container của **chỉ project lab**:

~~~bash
docker compose down
docker compose ps -a
docker image ls local-cache-lab-api
~~~

**docker compose down** xóa container và network do project tạo, nhưng **mặc định không xóa named volume redis_data** và không có mục tiêu xóa image đã pull/build.

Sau khi xác minh tag đang trỏ tới image API của lab, có thể xóa reference đó:

~~~bash
docker image rm local-cache-lab-api:dev
docker image ls local-cache-lab-api
docker system df -v
~~~

Nếu image không còn được container nào tham chiếu, Docker có thể gỡ tag và dữ liệu image không còn cần thiết. Trường hợp image còn các tag khác hoặc layer được dùng chung, xóa một tag **không nhất thiết giải phóng toàn bộ dung lượng SIZE hiển thị**.

**Nếu nhận thông báo conflict:** dừng lại và xem **docker ps -a**, **docker image inspect** cùng các container đang dùng image. Không thêm **-f** theo phản xạ. Nếu bạn còn cần offline rebuild/rollback, giữ image cũng là quyết định hợp lý.

Để dựng lại lab sau khi xóa image API:

~~~bash
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/
~~~

API được build lại từ source hiện tại; Redis có thể dùng image đang lưu local. Kết thúc một lần nữa bằng **docker compose down** nếu không cần giữ container chạy.

### 9. Các mức dọn dẹp và phạm vi tác động

Các lệnh sau **khác nhau rõ rệt**. Chỉ chọn sau khi đã đọc kết quả **docker image ls**, **docker ps -a** và **docker system df -v**.

| Lệnh | Phạm vi dọn | Rủi ro/tác động cần hiểu |
|---|---|---|
| **docker image rm IMAGE:TAG** | Image reference cụ thể hoặc image ID được chỉ định | Có thể bị từ chối nếu còn container tham chiếu; gỡ tag không đồng nghĩa giải phóng toàn bộ layer |
| **docker image prune** | Dangling image **không được container sử dụng** trên Docker Engine | Có thể làm mất image cũ còn hữu ích cho đối chiếu; yêu cầu xác nhận mặc định |
| **docker image prune -a** | Mở rộng tới image **không được bất kỳ container nào tham chiếu**, kể cả có tag | Có thể xóa image chuẩn bị sẵn, image phục vụ build/rollback hoặc project chưa tạo container |
| **docker image prune --filter "until=168h"** | Dangling image khớp điều kiện thời gian tạo theo bộ lọc Docker | Thời gian tạo **khác thời điểm sử dụng lần cuối**; không phải bảo đảm an toàn |
| **docker builder prune** | Build cache không còn được builder dùng theo chính sách prune | Build sau có thể chậm và cần tải lại dependency; không nhằm xóa named volume |
| **docker system prune** | Dọn nhiều nhóm tài nguyên không được sử dụng, gồm stopped containers, network, dangling images và build cache theo tùy chọn | Phạm vi rộng; có thể mất container phục vụ điều tra, không phù hợp khi chỉ muốn dọn image |
| **docker system prune -a** | Mở rộng dọn image unused cùng các nhóm khác theo chính sách | Tác động lớn trên Docker Engine dùng chung |
| **docker compose down --rmi local** | Hạ stack và yêu cầu xóa image service thuộc loại local không có tag tùy chỉnh | Thuộc project khi hạ stack, không thay cho việc kiểm tra mọi image trên Engine |
| **docker compose down -v** | Hạ stack và xóa volume thuộc phạm vi lệnh | **Có thể mất dữ liệu bền vững**; không phải lệnh dọn image |

Lệnh **docker image prune** mặc định yêu cầu xác nhận. Không cần thêm **-f/--force** trong lab: xác nhận thủ công là một điểm kiểm soát hữu ích. **docker image prune -a** vẫn tôn trọng việc image được container tham chiếu theo điều kiện của Docker; container **stopped** thường vẫn là tham chiếu bảo vệ image khỏi prune. Tuy nhiên image được pull sẵn nhưng **không có container** có thể bị xóa.

Với **docker system prune --volumes**, phạm vi còn có thể bao gồm volume không được sử dụng theo điều kiện của phiên bản Docker. Không dùng cờ này trong bài thực hành vì mục tiêu chỉ là quản lý image/build cache.

### 10. Dọn dangling image có xác nhận

Nếu thực sự có image dangling, bắt đầu với quan sát:

~~~bash
docker image ls --filter dangling=true
docker ps -a
docker system df -v
~~~

Sau khi xác định không cần giữ những image dangling và đã kiểm tra container còn sử dụng image nào, chạy **có xác nhận tương tác**:

~~~bash
docker image prune
~~~

Docker sẽ thông báo phạm vi dự kiến của thao tác và yêu cầu xác nhận. Đọc kỹ trước khi trả lời. Khi kết thúc, kiểm tra lại:

~~~bash
docker image ls --filter dangling=true
docker system df -v
docker compose ps -a
~~~

**Lưu ý giới hạn:** **docker image prune** không có chế độ xem trước được hỗ trợ đồng nhất như một lệnh **--dry-run** trên mọi phiên bản. Danh sách từ **image ls** là bước xem ứng viên, nhưng không thay thế được việc đọc cảnh báo của lệnh prune. Trên Docker Engine nhiều người hoặc nhiều project cùng sử dụng, trạng thái có thể thay đổi giữa lúc liệt kê và lúc xóa; cần phối hợp lịch dọn hoặc quyền thao tác phù hợp.

Nếu muốn giới hạn theo thời gian **tạo image**, có thể dùng:

~~~bash
docker image prune --filter "until=168h"
~~~

Tùy chọn **until=168h** chọn dữ liệu theo điều kiện tuổi được Docker hỗ trợ; **không phải tiêu chí “không sử dụng trong 7 ngày”**. Một image cũ vẫn có thể cần cho rollback ngày mai; tuổi image không thay thế việc kiểm tra nhu cầu sử dụng.

### 11. Dọn build cache khi image không phải nguyên nhân chính

Trong một project phát triển lâu ngày, **docker system df -v** có thể cho thấy **Build Cache** chiếm dung lượng đáng kể. Đây là dữ liệu builder giữ lại để không phải chạy lại mọi bước **RUN**, **COPY** hoặc tải dependency của Dockerfile.

Quan sát:

~~~bash
docker system df
docker system df -v
~~~

Nếu xác định cần giảm build cache và chấp nhận lần build sau có thể chậm hơn:

~~~bash
docker builder prune
docker system df -v
~~~

Lệnh **docker builder prune** tập trung vào **build cache không còn được sử dụng** theo đánh giá của builder. Với hệ thống dùng Buildx và nhiều builder, mỗi builder có store/cache và chính sách riêng; có thể cần kiểm tra builder đang hoạt động trước khi dọn và dùng công cụ tương ứng theo tài liệu phiên bản được triển khai. Không giả định dọn một builder sẽ dọn toàn bộ cache của mọi builder.

**Không nhầm hai thao tác:**

- **docker compose build --no-cache api**: yêu cầu **lần build này** không dùng cache build cho các bước được kiểm soát; nó không phải lệnh dọn tổng thể toàn bộ cache cũ.
- **docker builder prune**: xóa cache có thể thu hồi; **lần build sau** có thể cần tính toán/tải lại các lớp.

Nếu mục tiêu chỉ là đưa source mới vào image, thông thường dùng **docker compose up -d --build** và để builder sử dụng cache hợp lệ. Không cần xóa cache chỉ vì app đang chạy code cũ; trước hết phải kiểm tra Dockerfile **COPY**, build context và việc recreate container.

### 12. Image cache và pull từ registry

Trong Compose, service có thể dùng image từ registry:

~~~yaml
services:
  redis:
    image: redis:7-alpine
~~~

Sau lần pull đầu, image/layer đã có trong local store. Các lần chạy kế tiếp có thể tận dụng dữ liệu local tùy **pull_policy**, lệnh được gọi và trạng thái tag. Nhưng **tag có thể được registry cập nhật**, nên việc đã có tag local không chứng minh nội dung đó giống hệt image mới nhất ở registry.

Khi muốn cập nhật một image từ registry và sau đó áp dụng cho container:

~~~bash
docker compose pull redis
docker compose up -d redis
~~~

Nếu image mới khác image mà container đang dùng, **up** có thể recreate container theo nhu cầu. **docker compose pull** không tự thay container đang chạy. Với stack có database/volume, cần chuẩn bị phiên bản tương thích, backup và phương án rollback; không nâng image database theo tag tùy ý trên dữ liệu quan trọng.

**Để bảo đảm tái tạo chính xác hơn:** trong CI có thể kiểm soát tag phát hành và pin image theo digest thực tế, ví dụ dạng **repository@sha256:...** sau khi truy xuất digest hợp lệ. Không thay một digest thật bằng chuỗi **...** rồi mong chạy được. Việc pin digest giúp xác định artifact được triển khai nhưng vẫn cần quy trình cập nhật và kiểm thử bảo mật.

Dọn image cục bộ có thể làm môi trường **offline** mất khả năng chạy lại image vừa xóa cho đến khi có thể pull/build lại. Đây là lý do danh sách image phục vụ rollback, kiểm thử hoặc dự án đang tạm dừng phải được đánh giá trước khi prune toàn Engine.

### 13. Vì sao dọn image không giúp xóa dữ liệu Redis?

Trong lab, Redis mount:

~~~yaml
volumes:
  - redis_data:/data
~~~

và được chạy với:

~~~yaml
command: ["redis-server", "--appendonly", "yes"]
~~~

Điều này cho phép Redis ghi dữ liệu AOF vào vùng dữ liệu được mount. **Image redis:7-alpine** chỉ chứa các tệp/chương trình cần để chạy Redis; bản ghi ứng dụng được lưu trong volume, không phải lưu trong image Redis. Dọn image không phải xóa volume; ngược lại, xóa volume không phải cách dọn image cache.

Bảng phân biệt:

| Hành động | Container | Image | Named volume |
|---|---|---|---|
| **docker compose stop** | Dừng nhưng vẫn tồn tại | Giữ | Giữ |
| **docker compose down** | Xóa container/network project | Thông thường giữ | Mặc định giữ |
| **docker compose down --rmi local** | Xóa container/network và một số image local thuộc project theo lựa chọn | Có thể gỡ image phù hợp | Mặc định giữ |
| **docker image rm IMAGE:TAG** | Không tự thay vòng đời container | Gỡ image/tag mục tiêu nếu điều kiện cho phép | Giữ |
| **docker image prune** | Không chủ đích xóa container | Dọn image dangling đủ điều kiện | Giữ |
| **docker builder prune** | Giữ | Không phải lệnh gỡ các image được tag | Giữ |
| **docker compose down -v** | Xóa container/network | Thông thường giữ | **Xóa volume theo phạm vi lệnh** |

Trên hệ thống có dữ liệu thật, phải có **backup/restore** đã được kiểm thử trước khi thay image database hoặc thao tác với volume. Không dùng **down -v** để giải phóng dung lượng dành cho image; đó là hai nhóm tài nguyên khác nhau.

### 14. Các sự cố thường gặp khi quản lý image

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **No space left on device** khi build/pull | Docker data-root hoặc storage của môi trường gần đầy | Xem **docker system df -v**, dung lượng đĩa; chọn phạm vi cleanup chính xác |
| **docker image ls** có nhiều tag của cùng repository | Nhiều lần build/pull hoặc giữ nhiều bản release | Xác định tag nào cần cho project, rollback, CI trước khi dùng **image rm** |
| Xóa tag nhưng dung lượng giảm rất ít | Layer vẫn được image khác dùng chung hoặc cache vẫn giữ dữ liệu | Xem **system df -v** và build cache; không suy từ SIZE hiển thị |
| **image is being used by ... container** | Có container đang chạy hoặc đã dừng tham chiếu image | Kiểm tra **docker ps -a**, đánh giá quyền xóa container; tránh ép xóa |
| **docker image prune** không dọn được mọi image | Mặc định chỉ xử lý dangling image đủ điều kiện | Phân biệt dangling với unused; không tự nâng lên **-a** khi chưa rà soát |
| **prune -a** khiến lần chạy sau phải pull lại | Image có tag nhưng không có container tham chiếu đã bị xóa | Pull/build lại khi có quyền, mạng và đủ nguồn lực; điều chỉnh chính sách dọn |
| Build lại image nhưng API vẫn trả phiên bản cũ | Container chưa được recreate từ image mới | **docker compose up -d --build api**, kiểm tra image/container đang dùng |
| Sau cleanup không thể chạy offline | Image đã xóa không thể tải lại trong môi trường offline | Giữ hoặc sao lưu artifact cần thiết trước khi dọn; chuẩn bị registry/mirror khả dụng |
| **docker compose images** không hiển thị image đã build | Chưa tạo container cho service hoặc đang dùng project name khác | Xem **docker image ls** và **docker compose ps -a**; kiểm tra project hiện hành |
| **builder prune** không giải phóng hết dung lượng | Cache nằm ở builder khác, layer dùng chung hoặc tài nguyên còn được tham chiếu | Xem thông tin builder, **system df -v**, storage thực tế; không dùng system prune bừa bãi |
| **down -v** làm dữ liệu ứng dụng biến mất | Đã xóa named/anonymous volume liên quan | Khôi phục từ backup nếu có; tránh dùng cờ xóa volume cho nhiệm vụ dọn image |

Khi gặp lỗi dung lượng, đừng vội đặt **docker system prune -a --volumes** vào script vận hành. Lệnh đó có phạm vi rộng hơn chủ đề image cache, có thể xóa container đã dừng, image chuẩn bị sẵn và dữ liệu volume đủ điều kiện. Mọi chính sách cleanup tự động phải xác định rõ danh sách tài nguyên cần giữ, quyền thao tác, tần suất, thời gian lưu và cách khôi phục artifact.

### 15. Quy trình vận hành áp dụng cho máy nhiều project

Một quy trình dọn image có thể giải thích và review được thường gồm:

1. **Định lượng vấn đề.** Ghi nhận dung lượng ổ đĩa và chạy **docker system df -v**.
2. **Liệt kê ứng viên.** Chạy **docker image ls -a**, **docker image ls --filter dangling=true** và xem các image lớn/ít dùng.
3. **Kiểm tra tham chiếu.** Xem **docker ps -a**; với project cần giữ, dùng **docker compose ps -a** và **docker compose images**.
4. **Phân loại.** Image có tag cần cho rollback/kiểm thử khác với dangling image; build cache khác với image store; volume chứa dữ liệu khác cả hai.
5. **Chọn phạm vi hẹp.** Nếu biết tag cụ thể thì ưu tiên **docker image rm TAG** sau khi kết thúc container liên quan. Nếu mục tiêu là dangling trên toàn Engine thì cân nhắc **docker image prune** có xác nhận.
6. **Chuẩn bị khôi phục.** Bảo đảm image cần thiết có thể pull/build lại bằng nguồn tin cậy, hoặc giữ artifact khi môi trường offline.
7. **Thực thi có chủ đích.** Đọc xác nhận của lệnh; tránh dùng cờ force trong tình huống chưa rõ.
8. **Kiểm tra sau thao tác.** Chạy **docker system df -v**, kiểm tra các stack quan trọng và xác nhận volume/healthcheck vẫn như mong đợi.

Trong một nhóm DevOps, có thể ghi lại **trước/sau**, image tag/ID đã dọn và dung lượng thu hồi thực tế trong nhật ký bảo trì. Đây là cách phân biệt một lần cleanup có kiểm soát với việc chạy lệnh xóa mang tính thử vận may.

### 16. Bài tập và tự đánh giá

**Bài 1 – Phân loại tài nguyên.** Với stack API + Redis của bài lab, chỉ ra **api** sử dụng image build từ source, **redis** sử dụng image kéo từ registry, và **redis_data** là named volume. Lý giải vì sao xóa image Redis không tương đương với xóa dữ liệu trong volume.

**Bài 2 – Dự đoán tác động của prune.** Máy có ba image:

| Image | Trạng thái tham chiếu | **docker image prune** mặc định | **docker image prune -a** |
|---|---|---|---|
| Image A dangling, không container nào tham chiếu | Dangling + unused | Có thể bị dọn | Có thể bị dọn |
| Image B có tag, chưa có container nào dùng | Tagged + unused | Thông thường giữ | Có thể bị dọn |
| Image C được một container đã stop tham chiếu | Có container reference | Giữ | Giữ theo điều kiện sử dụng của Docker |

Hãy giải thích vì sao **image B** có thể rất quan trọng cho một lần triển khai offline dù Docker xem nó là unused.

**Bài 3 – Gỡ tag có chủ đích.** Kết thúc project lab bằng **docker compose down**, liệt kê image API và chạy **docker image rm local-cache-lab-api:dev**. Quan sát **docker system df -v**. Giải thích vì sao dung lượng thu hồi có thể thấp hơn số SIZE trước đó.

**Bài 4 – Rebuild cùng tag.** Đổi **REVISION** từ **v1** sang **v2**, chạy **docker compose up -d --build api**. Kiểm tra response và **docker compose images**. Vì sao tag có thể không đổi nhưng image ID thay đổi? Vì sao **docker compose restart api** không đủ để áp dụng source mới chưa được build?

**Bài 5 – Phân biệt cache.** Nếu một project có ít image nhưng **Build Cache** rất lớn, nên xem xét **docker builder prune** hay **docker image prune -a** trước? Giải thích dựa trên mục tiêu và phạm vi tác động.

**Bài 6 – Chọn lệnh theo tình huống.** Một máy phát triển có nhiều project, trong đó có image được pull sẵn cho một cuộc demo khi không có Internet. Bạn chỉ muốn dọn các image dangling đã rà soát. Hãy chọn lệnh với phạm vi phù hợp, và giải thích vì sao không dùng **docker image prune -a** hoặc **docker system prune -a --volumes**.

**Checklist hoàn thành:**

- [ ] Tôi phân biệt được image local, tag, image ID, shared layer, build cache và volume.
- [ ] Tôi biết dùng **docker image ls**, **docker compose images**, **docker ps -a** và **docker system df -v** để điều tra.
- [ ] Tôi hiểu image dangling không đồng nghĩa image chắc chắn xóa được.
- [ ] Tôi biết **docker image prune -a** có thể xóa image có tag nhưng chưa được container dùng.
- [ ] Tôi biết **docker image rm** chỉ tác động đến image/tag được chỉ định, tùy tham chiếu hiện có.
- [ ] Tôi biết **docker builder prune** có mục tiêu khác **docker image prune**.
- [ ] Tôi có thể pull, build, rebuild cùng tag và xác nhận API chạy image mới.
- [ ] Tôi không dùng **down -v** hoặc dọn volume để xử lý vấn đề image cache.
- [ ] Tôi đã cân nhắc môi trường offline, rollback, registry và project khác trước khi cleanup.

**Kết quả mong đợi:** Bạn có thể quản lý image cache cục bộ của một stack Docker Compose theo quy trình có bằng chứng: đo dung lượng, nhận diện image và tham chiếu container, lựa chọn lệnh dọn đúng phạm vi, rồi xác minh hệ thống còn hoạt động. Cách làm này giúp giải phóng tài nguyên khi cần, đồng thời bảo toàn khả năng tái tạo môi trường phát triển hoặc kiểm thử tích hợp và tránh ảnh hưởng ngoài ý muốn tới dữ liệu bền vững.
