# Trình tự học từ chạy image có sẵn đến vận hành ứng dụng nhiều dịch vụ

Docker sẽ dễ học hơn khi đi theo một chuỗi nhiệm vụ tăng dần: **chạy một image có sẵn → hiểu vòng đời container → quản lý mạng và dữ liệu → tự đóng gói ứng dụng → phối hợp nhiều dịch vụ bằng Compose → quan sát, bảo vệ và xử lý sự cố**. Mỗi bước nên tạo ra một kết quả có thể kiểm chứng bằng lệnh, thay vì chỉ ghi nhớ cú pháp.

Bài học này thuộc phần **Tổng quan** của Docker trong mảng triển khai và vận hành ứng dụng. Mục đích là xây một lộ trình thực hành đủ cụ thể để người học dần làm chủ Docker Engine, image, container, network, volume, Dockerfile, BuildKit và Docker Compose, đồng thời hiểu những việc cần chuẩn bị trước khi đưa hệ thống vào vận hành.

## 1. Hình dung hệ thống trước khi bắt đầu

Docker Engine là thành phần tạo và quản lý container. Lệnh `docker` là công cụ phía người dùng để gửi yêu cầu tới Engine. Một **image** là gói nội dung và cấu hình dùng để tạo container; **container** là thực thể đang chạy hoặc đã dừng được tạo từ image đó. Registry là nơi phân phối image, ví dụ Docker Hub hoặc registry nội bộ.

~~~mermaid
flowchart LR
    R["Registry<br/>(image có sẵn)"] -->|docker pull| I["Image trên máy"]
    S["Mã nguồn + Dockerfile"] -->|docker build / BuildKit| I
    I -->|docker run| C["Container"]
    C --> N["Network<br/>giao tiếp giữa dịch vụ"]
    C --> V["Volume<br/>dữ liệu bền vững"]
    F["compose.yaml"] -->|docker compose up| C
~~~

Cần phân biệt một số thao tác ngay từ đầu:

| Thao tác | Ý nghĩa | Kết quả |
|---|---|---|
| `docker pull` | Tải image từ registry | Có image tại máy chạy Docker |
| `docker build` | Tạo image từ Dockerfile và build context | Có phiên bản image do mình xây dựng |
| `docker run` | Tạo và khởi động một container từ image | Có một container mới |
| `docker start` / `docker stop` | Khởi động lại hoặc dừng container đã tồn tại | Giữ danh tính và cấu hình container |
| `docker compose up` | Tạo/cập nhật và chạy các dịch vụ đã khai báo | Có nhóm container, network và volume theo dự án |
| `docker compose down` | Dừng và xóa container, network do Compose tạo | Volume có tên vẫn còn nếu không yêu cầu xóa |

**Điều kiện thực hành:** máy có Docker Engine đang hoạt động và Docker Compose phiên bản plugin (lệnh `docker compose`). Docker Desktop trên Windows/macOS cũng cung cấp các thành phần này. Các lệnh mẫu dùng cú pháp shell thông dụng; trong PowerShell có thể dùng `curl.exe` thay cho `curl` để gửi yêu cầu HTTP.

~~~bash
docker version
docker compose version
docker info
~~~

Nếu `docker version` chỉ hiển thị Client mà báo không kết nối được Server, cần khởi động hoặc kiểm tra Docker Engine trước khi tiếp tục.

## 2. Bản đồ học tập và điểm kiểm chứng

| Giai đoạn | Câu hỏi cần trả lời | Sản phẩm thực hành | Dấu hiệu đã nắm được |
|---|---|---|---|
| 1. Chạy image có sẵn | Image biến thành container bằng cách nào? | Web Nginx chạy trên cổng localhost | Xem được trang, log, trạng thái; dừng và chạy lại được |
| 2. Dữ liệu và kết nối | Container giao tiếp và lưu trạng thái ra sao? | Redis có network riêng và named volume | Gọi Redis qua tên container; xóa rồi tạo lại container vẫn còn dữ liệu |
| 3. Tự xây image | Biến mã nguồn thành gói triển khai như thế nào? | Ứng dụng web với Dockerfile và `.dockerignore` | Build được image, chạy được ứng dụng, lý giải thứ tự layer |
| 4. Nhiều dịch vụ | Làm thế nào quản lý app và Redis cùng lúc? | `compose.yaml` có app, Redis, healthcheck, volume | Một lệnh khởi động cả hệ thống; ứng dụng truy cập Redis qua tên dịch vụ |
| 5. Vận hành và bảo mật | Làm gì khi dịch vụ chậm, lỗi, mất kết nối hoặc cần cập nhật? | Bộ lệnh quan sát, kiểm tra, khôi phục | Xác định đúng nơi lỗi, bảo vệ dữ liệu, hạn chế quyền và tài nguyên |

Chỉ chuyển sang bước tiếp theo khi có thể **giải thích kết quả quan sát được**. Ví dụ, nếu truy cập `localhost:8080` thành công nhưng chưa giải thích được `8080:80`, nên tiếp tục khám phá bước 1.

## 3. Giai đoạn 1 — Chạy image có sẵn và hiểu vòng đời container

Bắt đầu với Nginx để tập trung vào Docker thay vì mã ứng dụng. Image `nginx:alpine` dùng làm ví dụ học tập; khi phát hành thực tế cần chọn phiên bản và digest đã kiểm tra.

~~~bash
docker pull nginx:alpine
docker image ls
docker run -d --name web-demo -p 127.0.0.1:8080:80 nginx:alpine
docker ps
curl http://127.0.0.1:8080/
~~~

Trên trình duyệt, mở `http://127.0.0.1:8080/`. Trang mặc định của Nginx xác nhận rằng yêu cầu từ máy chủ đi tới tiến trình web trong container.

Giải thích lệnh `docker run`:

- `-d`: chạy container ở chế độ nền.
- `--name web-demo`: đặt tên để truy xuất container dễ hơn.
- `-p 127.0.0.1:8080:80`: ánh xạ cổng **8080 của máy chạy Docker** tới cổng **80 của container** và chỉ xuất bản trên địa chỉ loopback của máy.
- `nginx:alpine`: chỉ định image. Docker tự tải nếu image chưa có trong máy.

Tiếp tục quan sát và điều khiển chính container đó:

~~~bash
docker logs --tail 30 web-demo
docker exec web-demo nginx -v
docker inspect web-demo
docker stop web-demo
docker ps -a
docker start web-demo
docker rm -f web-demo
~~~

`docker logs` đọc đầu ra của tiến trình; `docker exec` chạy thêm một lệnh bên trong container đang hoạt động; `docker inspect` xem cấu hình và trạng thái dạng JSON. Sau `docker stop`, container vẫn xuất hiện trong `docker ps -a`. `docker start` khởi động lại đúng container đó, còn `docker rm` xóa container.

**Tự kiểm tra:** vì sao `docker start web-demo` hoạt động sau `docker stop` nhưng không hoạt động sau `docker rm -f web-demo`? Câu trả lời cần phân biệt việc *khởi động container cũ* và *tạo container mới từ image*. Hãy giải thích thêm vì sao truy cập cổng 80 trên máy chủ không giống truy cập cổng 8080 trong ví dụ.

## 4. Giai đoạn 2 — Network, volume và trạng thái của ứng dụng

Container có filesystem của riêng nó. Khi container bị xóa, dữ liệu chỉ lưu trong lớp ghi của container cũng mất. **Named volume** giúp lưu dữ liệu độc lập với vòng đời container. **User-defined network** giúp các container tìm nhau bằng tên qua DNS do Docker cung cấp.

Thực hành với Redis, một kho dữ liệu key-value. Tạo network và volume trước:

~~~bash
docker network create lab-net
docker volume create redis-lab-data
docker run -d --name redis-lab --network lab-net -v redis-lab-data:/data redis:7-alpine redis-server --appendonly yes
docker exec redis-lab redis-cli SET topic docker
docker run --rm --network lab-net redis:7-alpine redis-cli -h redis-lab GET topic
~~~

Lệnh Redis cuối cùng khởi tạo một container client tạm thời trên cùng `lab-net`, truy cập Redis ở hostname `redis-lab`. Không cần công bố cổng 6379 của Redis ra máy chủ. Giá trị nhận lại dự kiến là `docker`.

Thử vòng đời dữ liệu:

~~~bash
docker stop redis-lab
docker rm redis-lab
docker run -d --name redis-lab --network lab-net -v redis-lab-data:/data redis:7-alpine redis-server --appendonly yes
docker exec redis-lab redis-cli GET topic
~~~

Dữ liệu còn vì Redis bật AOF với `--appendonly yes`, ghi dữ liệu vào thư mục `/data` đã gắn named volume. Trong ví dụ này, dừng Redis bình thường trước khi xóa container để tiến trình có cơ hội ghi dữ liệu đầy đủ. Volume bảo vệ dữ liệu khỏi thao tác xóa container, nhưng vẫn cần chiến lược sao lưu nếu dữ liệu quan trọng.

Dọn các tài nguyên chạy thử:

~~~bash
docker stop redis-lab
docker rm redis-lab
docker network rm lab-net
docker volume ls
~~~

Volume `redis-lab-data` được **giữ lại có chủ đích** để quan sát tính bền vững. Chỉ dùng `docker volume rm redis-lab-data` khi chắc chắn không còn cần dữ liệu thực hành này.

Ba điều cần hiểu trước khi đi tiếp:

1. `localhost` trong một container là chính container đó. Để gọi dịch vụ khác cùng Docker network, dùng tên DNS như `redis-lab`.
2. Network trả lời câu hỏi **ai có thể kết nối đến ai**; volume trả lời câu hỏi **dữ liệu còn tồn tại sau khi container thay đổi hay không**.
3. Bind mount (ví dụ gắn thư mục mã nguồn từ máy chủ) hữu ích khi phát triển; named volume phù hợp để Docker quản lý vùng dữ liệu ứng dụng. Cần kiểm soát quyền ghi đối với cả hai.

## 5. Giai đoạn 3 — Đóng gói ứng dụng của mình bằng Dockerfile

Sau khi đã chạy và quan sát image có sẵn, hãy đóng gói một ứng dụng nhỏ để thấy rõ Dockerfile giải quyết điều gì. Ví dụ xuyên suốt là **visit-counter**: một API Flask nhận yêu cầu, dùng Redis để tăng bộ đếm, trả về JSON. Lựa chọn này giúp bước tiếp theo cần phối hợp đúng hai dịch vụ.

Tạo thư mục `visit-counter` với cấu trúc:

~~~text
visit-counter/
├── app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
└── compose.yaml       # tạo ở giai đoạn 4
~~~

**File `app.py`:**

~~~python
import os

from flask import Flask, jsonify
from redis import Redis
from redis.exceptions import RedisError

app = Flask(__name__)
store = Redis(
    host=os.environ.get("REDIS_HOST", "redis"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


@app.get("/")
def index():
    try:
        visits = store.incr("visits")
    except RedisError:
        return jsonify(error="Redis unavailable"), 503
    return jsonify(service="visit-counter", visits=visits)


@app.get("/health")
def health():
    try:
        store.ping()
    except RedisError:
        return jsonify(status="unhealthy"), 503
    return jsonify(status="ok")
~~~

Endpoint `/` hiển thị tổng số lượt gọi và phụ thuộc Redis. Endpoint `/health` báo trạng thái kết nối dữ liệu bằng HTTP 200 hoặc 503, thuận tiện khi giám sát khả năng phục vụ.

**File `requirements.txt`** dùng các phiên bản xác định cho ví dụ:

~~~text
Flask==3.1.1
redis==6.2.0
gunicorn==23.0.0
~~~

**File `Dockerfile`:**

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 10001 appuser
COPY --chown=appuser:appuser app.py .

USER appuser
EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "app:app"]
~~~

Giải thích các quyết định quan trọng:

- `FROM` chọn image nền chứa Python; `WORKDIR` xác định thư mục làm việc.
- Chép `requirements.txt` trước mã nguồn giúp tận dụng **build cache**: sửa `app.py` thường không bắt buộc cài lại thư viện nếu dependency không đổi.
- `RUN` cài thư viện tại thời điểm build. `CMD` là lệnh mặc định chạy khi container khởi động; ứng dụng sử dụng Gunicorn làm HTTP server.
- `USER appuser` giảm quyền của tiến trình trong container; `COPY --chown` đặt quyền sở hữu file ứng dụng phù hợp.
- `EXPOSE 8000` ghi nhận cổng ứng dụng sử dụng. Nó **không tự công bố cổng ra máy chủ**; vẫn cần `-p` hoặc cấu hình `ports`.

**File `.dockerignore`:**

~~~text
.git
.venv
__pycache__/
*.pyc
.env
.env.*
*.log
backups/
~~~

Docker gửi **build context** từ thư mục hiện hành cho builder. Loại bỏ file không cần thiết giúp giảm dữ liệu gửi tới builder và hạn chế vô tình đưa cấu hình nhạy cảm vào quy trình build.

Build image khi đang đứng trong thư mục `visit-counter`:

~~~bash
docker build -t visit-counter:dev .
docker image ls visit-counter
docker image history visit-counter:dev
~~~

Builder hiện đại của Docker sử dụng BuildKit để hỗ trợ cache, xử lý các bước build và các tính năng Dockerfile. Có thể dùng `docker build --progress=plain -t visit-counter:dev .` để xem log build chi tiết, hoặc `docker buildx build` nếu môi trường có Buildx. Với ứng dụng có bước biên dịch, hãy học **multi-stage build** để chỉ đưa artifact cần chạy vào image cuối; ở ví dụ Python nhỏ này, ưu tiên Dockerfile đơn giản và giải thích được từng layer.

Thử chạy image vừa build cùng một Redis có sẵn trên network riêng:

~~~bash
docker network create visit-net
docker run -d --name redis-one --network visit-net redis:7-alpine
docker run -d --name app-one --network visit-net -e REDIS_HOST=redis-one -p 127.0.0.1:8000:8000 visit-counter:dev
curl http://127.0.0.1:8000/
docker logs --tail 30 app-one
~~~

Kết quả mong đợi là JSON chứa `service` và `visits` tăng theo mỗi lần gọi. Nếu lần đầu trả HTTP 503, kiểm tra `docker exec redis-one redis-cli ping` để xác nhận Redis đã sẵn sàng rồi thử lại. Điều này minh họa vì sao **thứ tự chạy container không bảo đảm dịch vụ bên trong đã sẵn sàng**.

Dọn container và network thủ công trước khi chuyển sang Compose:

~~~bash
docker rm -f app-one redis-one
docker network rm visit-net
~~~

**Tự kiểm tra:** hãy sửa chuỗi `"visit-counter"` trong mã nguồn, build lại với cùng tag rồi chạy lại. Giải thích vì sao cần build image mới khi mã thay đổi và vì sao lớp cài dependency có thể được tái sử dụng.

## 6. Giai đoạn 4 — Dùng Docker Compose để vận hành nhiều dịch vụ

Các lệnh `docker run` phía trên đã giúp hiểu từng thành phần, nhưng sẽ khó quản lý khi ứng dụng có nhiều dịch vụ và cần khởi động lại cùng nhau. Compose cho phép khai báo **trạng thái mong muốn của một dự án** trong YAML, gồm image/build, biến môi trường, cổng, volume, healthcheck và quan hệ giữa dịch vụ.

Tạo **`compose.yaml`** trong thư mục `visit-counter`:

~~~yaml
services:
  app:
    build:
      context: .
    image: visit-counter:dev
    environment:
      REDIS_HOST: redis
    ports:
      - "127.0.0.1:8000:8000"
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    restart: unless-stopped

volumes:
  redis_data:
~~~

Ở cấu hình này:

- Compose tạo một **default network** để `app` tìm Redis qua hostname `redis`, chính là tên dịch vụ. Không cần tự tạo network.
- Redis không khai báo `ports` nên không được công bố ra máy chủ; chỉ ứng dụng web có cổng host để truy cập.
- `redis_data` là named volume được Compose quản lý và gắn vào `/data` của Redis.
- `depends_on` với `service_healthy` khiến Compose chờ Redis đạt healthcheck trước khi tạo/khởi động `app` theo quan hệ phụ thuộc.
- Healthcheck của `app` kiểm tra endpoint `/health`. `restart: unless-stopped` hỗ trợ tự khởi động lại tiến trình/container trong một số trường hợp dừng ngoài ý muốn; **healthcheck báo trạng thái không đồng nghĩa Docker Engine sẽ tự sửa mọi lỗi ứng dụng**.

Chạy và kiểm chứng toàn bộ dự án:

~~~bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
docker compose logs --tail 50 app
docker compose exec redis redis-cli GET visits
~~~

`docker compose config --quiet` kiểm tra cấu trúc cấu hình trước khi tạo tài nguyên. `up --build -d` build image của `app`, tạo network và volume, khởi động các dịch vụ ở chế độ nền. `ps` cho biết trạng thái và health; `logs` giúp xem lỗi và yêu cầu HTTP.

Thử thay đổi vòng đời mà vẫn giữ dữ liệu:

~~~bash
docker compose restart app
curl http://127.0.0.1:8000/
docker compose down
docker compose up -d
docker compose exec redis redis-cli GET visits
docker compose down
~~~

Giá trị `visits` tiếp tục tăng sau khi khởi động lại ứng dụng hoặc tái tạo các container vì dữ liệu Redis nằm trong volume. Lệnh `docker compose down` thông thường không xóa named volume. **`docker compose down --volumes` có thể xóa volume và dữ liệu của dự án**; chỉ sử dụng khi chủ động muốn xóa dữ liệu.

> **Giới hạn cần hiểu:** Compose chủ yếu quản lý nhóm dịch vụ trên Docker host hoặc Docker context đang chọn. Việc khai báo `depends_on` giúp xử lý thứ tự khởi động ban đầu, nhưng ứng dụng vẫn phải chịu được lỗi Redis xảy ra sau đó, kết nối lại và trả lỗi phù hợp. Khi cần cập nhật nhiều máy với tính sẵn sàng cao và triển khai cuốn chiếu, cần thêm kiến trúc và công cụ điều phối tương ứng.

## 7. Giai đoạn 5 — Từ “chạy được” đến “vận hành được”

Một cấu hình chạy thành công trên máy học chỉ là mốc đầu. Vận hành cần biết **dịch vụ còn hoạt động không, tài nguyên tiêu thụ bao nhiêu, dữ liệu có an toàn không và khôi phục thế nào khi có lỗi**.

### 7.1. Quan sát trạng thái và chẩn đoán

Trong thư mục có `compose.yaml`, sử dụng các lệnh sau khi dự án đang chạy:

~~~bash
docker compose ps
docker compose logs --tail 100 app
docker compose logs --tail 100 redis
docker compose exec redis redis-cli ping
docker stats --no-stream
docker compose top
~~~

`docker compose ps` cho biết container đang chạy hoặc thoát và tình trạng healthcheck. `logs` cung cấp lỗi ứng dụng, lỗi kết nối và hoạt động của dịch vụ; `docker stats` cho thấy mức CPU, bộ nhớ, network I/O tại thời điểm đo. Log ứng dụng nên được ghi ra stdout/stderr để Docker và hệ thống thu thập log có thể quản lý tập trung.

Khi cần kiểm tra chi tiết một container bất kỳ:

~~~bash
docker ps -a
docker inspect <container-name-or-id>
docker logs <container-name-or-id>
~~~

Thay `<container-name-or-id>` bằng tên hoặc ID thật từ `docker ps -a`. Lệnh `inspect` giúp xem mã thoát, trạng thái, network, mount và cấu hình hiệu lực; cần đọc trường liên quan thay vì chỉ quan sát dòng “Up”.

### 7.2. Quản lý tài nguyên và log

Container dùng chung kernel của host (trên Linux); tài nguyên vật lý vẫn hữu hạn. Sau khi đo tải và nhu cầu thực tế, có thể bổ sung giới hạn cho service `app`:

~~~yaml
services:
  app:
    cpus: 0.5
    mem_limit: 256m
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Đây là **đoạn cấu hình minh họa cần ghép vào service `app` đang có**, không phải một file Compose thứ hai. Mức `0.5 CPU` và `256 MiB` chỉ là giá trị mẫu; giới hạn quá thấp có thể làm tiến trình bị thiếu bộ nhớ hoặc giảm hiệu năng. Driver log `local` với giới hạn kích thước và số file giúp tránh tăng dung lượng log không kiểm soát, nhưng chính sách lưu trữ thực tế cần phù hợp yêu cầu quan sát và điều tra sự cố.

### 7.3. Cập nhật và khôi phục có kiểm soát

Khi thay mã ứng dụng, thực hiện build lại, quan sát healthcheck và xác nhận API hoạt động:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app
curl http://127.0.0.1:8000/health
~~~

Để khôi phục phiên bản cũ, phải có **image phiên bản cũ đã lưu với tag/digest xác định** và cấu hình tương thích, sau đó triển khai lại phiên bản đó. Việc sử dụng liên tục tag `latest` khiến khó biết chính xác bản nào đang chạy hoặc quay về bản nào. Nếu có thay đổi định dạng dữ liệu hoặc migration, cần kế hoạch tương thích và phục hồi dữ liệu riêng.

Với Redis, hãy phân biệt **volume**, **persistence** và **backup**:

- Volume tồn tại qua việc xóa/tạo lại container.
- AOF/RDB của Redis là cách Redis ghi dữ liệu xuống đĩa.
- Backup là bản sao có thể khôi phục được, lưu ở vị trí độc lập và được thử phục hồi định kỳ. Volume trên cùng ổ đĩa không thay thế backup.

### 7.4. Bảo mật từ build tới vận hành

Áp dụng theo thứ tự ưu tiên thực tế:

1. **Kiểm soát image đầu vào:** dùng registry đáng tin, phiên bản cụ thể; kiểm tra CVE và cập nhật có kế hoạch. Khi cần tái lập chính xác, pin image bằng digest và quản lý thay đổi digest có chủ đích.
2. **Giảm nội dung image:** dùng image nền phù hợp, `.dockerignore`, build cache đúng chỗ và multi-stage build cho ứng dụng biên dịch. Quét image và rà soát SBOM/dependency trước khi phát hành.
3. **Giảm quyền khi chạy:** chạy tiến trình bằng user không phải root khi có thể; không dùng `--privileged` hay mount Docker socket nếu không có yêu cầu chính đáng.
4. **Giữ bí mật ngoài image:** không viết mật khẩu/API key vào Dockerfile hoặc commit vào source. Biến môi trường thuận tiện cho cấu hình phát triển nhưng không tự tạo ra cơ chế bảo mật secrets; môi trường triển khai cần secret store/Compose secrets phù hợp.
5. **Thu hẹp đường truy cập:** chỉ công bố cổng cần thiết, ưu tiên binding loopback khi thử nghiệm, đặt dịch vụ dữ liệu trong mạng nội bộ, dùng HTTPS/TLS và cơ chế xác thực khi có lưu lượng bên ngoài.
6. **Giới hạn và theo dõi:** quan sát log, CPU, RAM, dung lượng volume, tình trạng healthcheck; đặt quyền truy cập và kế hoạch sao lưu.

Dockerfile mẫu đã chạy ứng dụng bằng `appuser` và Compose mẫu chỉ công bố cổng web tại `127.0.0.1`. Đây là những biện pháp thực hành cơ bản; khi triển khai thật vẫn cần xem xét bản vá, secrets, quyền filesystem, network policy và hạ tầng bên ngoài Docker.

## 8. Bảng tra cứu khi thực hành gặp lỗi

| Hiện tượng | Kiểm tra ưu tiên | Hướng xử lý |
|---|---|---|
| `docker version` không kết nối được Server | Docker Engine/Docker Desktop có chạy không; Docker context hiện tại | Khởi động Engine hoặc sửa kết nối/context đúng máy |
| Lỗi “port is already allocated” | `docker ps` và dịch vụ khác đang giữ cổng host | Đổi cổng host như `127.0.0.1:8081:8000` hoặc giải phóng cổng |
| Container vừa chạy đã thoát | `docker ps -a`, `docker logs ...`, trạng thái từ `docker inspect` | Đọc lỗi ứng dụng, lệnh `CMD`, biến môi trường và exit code |
| App trả HTTP 503 | `docker compose ps`, log app/Redis, `docker compose exec redis redis-cli ping` | Kiểm tra Redis đã sẵn sàng, hostname `redis`, network và cơ chế kết nối lại |
| App không gọi được Redis dù Redis chạy | `REDIS_HOST` có đúng tên service; hai container có cùng network | Dùng tên service/container trên cùng network; không dùng `localhost` để chỉ dịch vụ ở container khác |
| Mất dữ liệu sau khi tạo lại container | Kiểm tra `volumes`, cấu hình persistence, lịch sử `down --volumes` | Gắn đúng volume, khôi phục từ backup nếu dữ liệu thực sự đã mất |
| Sửa source nhưng container vẫn chạy mã cũ | `docker compose up -d --build` đã chạy chưa; image nào đang dùng | Build lại rồi tái tạo container; kiểm tra tag/digest và cache |
| Build chậm hoặc image quá lớn | Build context, `.dockerignore`, thứ tự các lệnh `COPY`/`RUN`, `docker image history` | Giữ cache dependency, loại file thừa, cân nhắc multi-stage |
| Container bị chậm hoặc bị dừng vì thiếu bộ nhớ | `docker stats`, `docker inspect` và log ứng dụng | Đo lại workload, điều chỉnh giới hạn phù hợp, tìm nguyên nhân tăng bộ nhớ |

Khi điều tra, đi từ **triệu chứng → container liên quan → log/health → cấu hình network, volume, tài nguyên → nguyên nhân cụ thể**. Không nên xóa volume hoặc xóa toàn bộ dự án chỉ để thử sửa một lỗi kết nối.

## 9. Bài thực hành tổng hợp và tiêu chí hoàn thành

Hãy tự hoàn thành tình huống sau mà không xem lệnh mẫu trong lúc thực hiện:

**Đề bài:** một dịch vụ web đếm số lượt truy cập bằng Redis. Khi khởi động lại ứng dụng, số lượt truy cập không mất. Redis không mở cổng trên host. Có thể xem log, kiểm tra trạng thái hoạt động và dựng lại hệ thống trên một máy Docker khác bằng mã nguồn cùng cấu hình.

| Minh chứng phải nộp | Điều người học cần giải thích |
|---|---|
| Lệnh chạy thành công Nginx từ registry | Image khác container ở đâu; ánh xạ cổng hoạt động thế nào |
| Redis chạy trên network riêng, dữ liệu nằm trong volume | DNS container, persistence và vòng đời dữ liệu |
| `Dockerfile`, `.dockerignore` và image `visit-counter:dev` | Build context, layer/cache, `RUN` so với `CMD`, user khi chạy |
| `compose.yaml` và kết quả `docker compose ps` | Tại sao app truy cập `redis` bằng tên service, vai trò `depends_on` và healthcheck |
| Hai lần truy cập trước/sau `docker compose down` và `up` | Vì sao bộ đếm vẫn tăng; vì sao không dùng `down --volumes` tùy tiện |
| Log ứng dụng, trạng thái health, quan sát CPU/RAM | Xử lý trường hợp app trả 503 hoặc container bị thoát bất ngờ |
| Danh sách quyết định bảo mật, cập nhật và backup | Cổng công bố, quyền tiến trình, phiên bản image, secrets, khôi phục dữ liệu |

Một cách tự đánh giá hiệu quả là thực hiện thêm ba biến thể:

- **Đổi cổng host** từ 8000 sang 8081 mà không đổi cổng bên trong ứng dụng; giải thích cấu hình nào cần sửa.
- **Tạm dừng Redis** để quan sát app trả 503 và healthcheck thay đổi, sau đó khởi động lại Redis và xác nhận app phục hồi.
- **Sửa mã nguồn**, build lại image và triển khai lại bằng Compose; ghi lại phiên bản image để có điểm quay về rõ ràng.

Khi có thể giải thích từng minh chứng, người học đã đi được trọn chuỗi từ **sử dụng image có sẵn** đến **đóng gói và vận hành một ứng dụng nhiều dịch vụ**. Từ nền tảng này có thể học sâu hơn về tối ưu BuildKit cache, multi-stage build, quét lỗ hổng và SBOM, phân phối image qua registry riêng, quan sát tập trung, CI/CD và các mô hình điều phối có tính sẵn sàng cao.
