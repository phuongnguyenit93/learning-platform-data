# Biến môi trường container

## Truyền biến qua env_file và phân biệt với .env dùng cho nội suy

Một ứng dụng nhiều container thường cần cấu hình khác nhau theo môi trường: cổng truy cập trên máy host, địa chỉ database/cache, tên ứng dụng, chế độ log và các feature flag. Docker Compose hỗ trợ nhiều cách cung cấp giá trị cấu hình, trong đó hai tên rất dễ gây nhầm là **.env** và **env_file**.

**Điểm cốt lõi:** Tệp **.env** mà Docker Compose CLI tự nạp trong ngữ cảnh dự án chủ yếu cung cấp giá trị để **nội suy biểu thức ${VAR} trong cấu hình Compose**. Ngược lại, trường **env_file** bên dưới một service đọc các cặp **KEY=VALUE** từ một tệp và **truyền chúng thành biến môi trường cho container của service đó**. Chúng có thể cùng sử dụng một tệp vật lý nếu được khai báo, nhưng thực hiện hai nhiệm vụ khác nhau.

Bài này thuộc chương **Biến môi trường container** của module **DEVOPS_DOCKER_COMPOSE**. Trong module, người học xây dựng stack có service, network, volume, healthcheck và quan hệ phụ thuộc, rồi nâng dần tới cấu hình secrets, dữ liệu bền vững, khả năng tái tạo môi trường phát triển/kiểm thử tích hợp và xử lý lỗi vận hành.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nội suy biến trong Compose** và **biến môi trường thực có trong container**.
2. Khai báo **services.<tên-service>.env_file** để nạp cấu hình runtime từ một hoặc nhiều tệp.
3. Hiểu vai trò mặc định của **.env** và cách tùy chọn CLI **--env-file** thay đổi nguồn dùng để nội suy.
4. Nêu quy tắc ưu tiên giữa **environment** và **env_file** trong cùng service, cũng như thứ tự nhiều tệp **env_file**.
5. Xác nhận giá trị bằng **docker compose config**, **docker compose exec** và kết quả ứng dụng.
6. Xử lý những lỗi thường gặp: thiếu tệp, sai đường dẫn, tên biến không khớp, giá trị bị override, nội suy ra rỗng, thay tệp nhưng container chưa cập nhật.
7. Biết vì sao **env_file không phải kho secrets** và khi nào cần cơ chế secrets riêng.

### 2. Hai giai đoạn khác nhau: Compose tạo cấu hình, container nhận môi trường

Có thể chia quá trình thành hai giai đoạn:

~~~mermaid
flowchart TB
    Shell["Biến của shell chạy docker compose"] --> Interpolation
    DotEnv[".env / --env-file của CLI"] --> Interpolation["Compose nội suy ${VAR}"]
    Compose["compose.yaml"] --> Interpolation
    Interpolation --> Effective["Cấu hình Compose hiệu lực"]
    ServiceFile["services.api.env_file: config/app.env"] --> Runtime["Môi trường của container api"]
    Effective --> Runtime
    Runtime --> App["Tiến trình ứng dụng đọc os.environ"]
~~~

Ở giai đoạn **nội suy**, Compose thay biểu thức như **${HOST_PORT:-8080}** bằng giá trị tìm được từ môi trường dùng để chạy Compose (với thứ tự ưu tiên tương ứng). Giá trị sau nội suy có thể nằm trong **ports**, **image**, **environment** hoặc một thuộc tính khác. Điều này diễn ra trước khi Docker tạo container.

Ở giai đoạn **tạo container**, Compose gom các biến được khai báo cho từng service, như **environment** và **env_file**, để truyền vào tiến trình trong container. Một biến chỉ tồn tại trong tệp **.env** không tự động xuất hiện trong container nếu không được khai báo để truyền vào.

Ví dụ rất ngắn:

~~~dotenv
# .env
HOST_PORT=8088
PROJECT_LABEL=from-project-env
~~~

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    environment:
      APP_LABEL: "${PROJECT_LABEL:-unknown}"
~~~

Trong ví dụ giả định này, Compose dùng **HOST_PORT** để tạo cấu hình publish cổng **8088:8000**, và **APP_LABEL** được truyền vào container với giá trị **from-project-env**. Bản thân biến **HOST_PORT** không được truyền cho container nếu bạn không khai báo **HOST_PORT** trong **environment** hoặc **env_file**.

### 3. So sánh bốn cơ chế hay gặp

| Cơ chế | Vị trí khai báo | Mục đích chính | Tự truyền mọi biến vào container? |
|---|---|---|---|
| **.env** mặc định của Compose CLI | Tệp thường nằm cạnh project/được CLI tìm theo ngữ cảnh thực thi | Cung cấp biến cho **${VAR}** khi Compose nội suy | **Không** |
| **docker compose --env-file file.env ...** | Tùy chọn của **lệnh Compose CLI** | Chỉ định nguồn biến dùng khi nội suy Compose thay cho cách tìm tệp mặc định | **Không** |
| **services.api.env_file** | Thuộc tính của một service trong **compose.yaml** | Đọc các cặp **KEY=VALUE** và nạp vào **môi trường của service** | **Có, với service đã khai báo** |
| **services.api.environment** | Thuộc tính của một service trong **compose.yaml** | Chỉ định trực tiếp hoặc nội suy biến runtime của service | **Có, với các khóa được khai báo** |

Khi nói **.env**, cần phân biệt **tên tệp** và **vai trò**. Bạn hoàn toàn có thể khai báo:

~~~yaml
services:
  api:
    image: nginx:alpine
    env_file:
      - ./.env
~~~

Lúc đó tệp có tên **.env** vừa có thể được Compose CLI dùng để nội suy, vừa được trường **env_file** của service đọc để truyền biến vào container. Đây là kết quả của **hai cơ chế độc lập**, không phải hành vi tự động “mọi .env đều được đưa vào container”.

### 4. Định dạng và đường dẫn của env_file

Cấu hình một tệp:

~~~yaml
services:
  api:
    image: example/api:dev
    env_file: ./config/api.env
~~~

Hoặc nhiều tệp:

~~~yaml
services:
  api:
    image: example/api:dev
    env_file:
      - ./config/common.env
      - ./config/local.env
~~~

Trong dạng danh sách, các tệp được đọc theo thứ tự từ trên xuống; **giá trị được định nghĩa trong tệp sau ghi đè giá trị cùng tên từ tệp trước**. Nếu service còn khai báo **environment** với cùng tên biến thì **environment** có độ ưu tiên cao hơn **env_file**, kể cả khi giá trị được đặt là chuỗi rỗng.

Ví dụ nội dung tệp **config/api.env**:

~~~dotenv
APP_NAME=demo-api
APP_MODE=development
CACHE_HOST=cache
CACHE_PORT=6379
FEATURE_ENABLED=false
EMPTY_VALUE=
~~~

Các biến môi trường mà tiến trình container nhận được có **giá trị dạng chuỗi**. Ví dụ **FEATURE_ENABLED=false** là chuỗi **"false"**; ứng dụng phải tự phân tích thành boolean nếu cần. Dấu **=** trong **EMPTY_VALUE=** thể hiện một biến có giá trị chuỗi rỗng.

Với đường dẫn tương đối như **./config/api.env**, Compose giải quyết đường dẫn service-level **env_file** theo vị trí tệp Compose liên quan (trong thực hành một tệp, là thư mục chứa **compose.yaml**). Đừng nhầm với **--env-file** được truyền trên dòng lệnh: đường dẫn của tùy chọn CLI thường được giải quyết từ **thư mục làm việc nơi chạy lệnh**. Trong bài lab, mọi lệnh đều chạy từ thư mục gốc nên hai cách đều xác định được rõ ràng.

Tệp env thường sử dụng các dòng **KEY=VALUE**, có thể có comment và dòng trống. Các quy tắc về dấu nháy, khoảng trắng, dấu **#** và nội suy trong nội dung env file chịu cách phân tích của Compose; không nên giả định hoàn toàn giống shell **source**. Nếu giá trị có ký tự đặc biệt hoặc muốn giữ ký tự **$** theo nghĩa đen, cần kiểm tra cách Compose phiên bản đang dùng xử lý các giá trị được quote hoặc cơ chế **format: raw** khi được hỗ trợ. Với cấu hình thường, ưu tiên các giá trị rõ ràng, đơn giản và kiểm tra kết quả runtime.

### 5. Quy tắc ưu tiên thực tế

Có **hai loại ưu tiên** cần phân biệt.

**Ưu tiên cho nội suy Compose**: biến từ môi trường shell chạy lệnh thường có độ ưu tiên cao hơn giá trị cùng tên trong tệp **.env**. Tùy cách gọi **--env-file**, vị trí thư mục và các tệp được nạp, nguồn giá trị bên dưới có thể khác. Vì vậy, khi một **${HOST_PORT}** nhận giá trị bất ngờ, cần kiểm tra cả biến shell và các tệp đầu vào mà CLI thực sự dùng.

**Ưu tiên cho biến môi trường trong container**: trong cùng một service, **environment** ghi đè giá trị của **env_file** cùng tên. Với nhiều tệp **env_file**, giá trị từ tệp được liệt kê sau ghi đè tệp trước. Trong một số thao tác **docker compose run -e**, giá trị từ **-e** có độ ưu tiên hơn cấu hình service cho container chạy một lần.

Ví dụ:

~~~dotenv
# config/common.env
APP_MODE=common
APP_NAME=demo
~~~

~~~dotenv
# config/local.env
APP_MODE=local-file
~~~

~~~yaml
services:
  api:
    image: example/api:dev
    env_file:
      - ./config/common.env
      - ./config/local.env
    environment:
      APP_MODE: "compose-environment"
~~~

Kết quả cuối cùng trong container: **APP_NAME=demo** và **APP_MODE=compose-environment**. Nếu xóa khóa **APP_MODE** khỏi **environment**, giá trị từ tệp cuối sẽ là **local-file**.

Không dùng thứ tự này để suy ra rằng biến trong **env_file** tự động cấp giá trị cho biểu thức **${APP_MODE}** xuất hiện ở chỗ khác trong **compose.yaml**. Nội suy Compose sử dụng nguồn của CLI; **env_file cấp biến runtime cho service**. Muốn dùng chung một giá trị cho cả hai mục đích, cần cấp nó rõ ràng ở nguồn nội suy và nguồn runtime phù hợp, hoặc nội suy thành một khóa **environment**.

### 6. Bài lab: API nhận env_file, Compose đọc .env và Redis làm phụ thuộc

Ta xây dựng một stack gồm hai service:

- **api:** Python HTTP API tự build từ Dockerfile. Service này đọc **config/api.env** qua **env_file**, và nhận thêm những biến được khai báo bằng **environment**.
- **cache:** Redis dùng image có sẵn, cùng network mặc định với API, có healthcheck và named volume.
- **.env:** cung cấp **HOST_PORT** và **PROJECT_LABEL** cho các biểu thức nội suy của Compose.

Bài lab được thiết kế để quan sát **đường đi của từng biến**, không để một biến đi qua nhiều cơ chế một cách mơ hồ.

#### 6.1. Yêu cầu và cấu trúc

Cần Docker Engine hoạt động, Docker Compose v2, trình soạn thảo, terminal, kết nối mạng để tải image/base image lần đầu và cổng TCP **8088** trên máy host còn trống.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục **compose-env-lab**:

~~~text
compose-env-lab/
├── compose.yaml
├── .env
├── .gitignore
├── config/
│   └── api.env
└── api/
    ├── Dockerfile
    └── app.py
~~~

Chạy tất cả lệnh Compose ở dưới **trong thư mục compose-env-lab**, nơi chứa **compose.yaml** và **.env**.

#### 6.2. Tạo .env cho nội suy của Compose

Nội dung **.env**:

~~~dotenv
HOST_PORT=8088
PROJECT_LABEL=from-dotenv
PROJECT_ONLY=not-sent-to-container
~~~

Mục đích:

- **HOST_PORT** sẽ thay thế biểu thức trong **ports**.
- **PROJECT_LABEL** sẽ được nội suy thành một biến runtime vì ta **chủ động** tham chiếu nó trong **environment**.
- **PROJECT_ONLY** được đặt trong **.env** nhưng không có chỗ nào truyền nó vào service. Trong lab, ứng dụng sẽ chứng minh biến đó **không tồn tại trong container API**.

#### 6.3. Tạo env_file riêng cho API

Nội dung **config/api.env**:

~~~dotenv
APP_NAME=from-service-env-file
APP_MODE=from-env-file
FILE_ONLY=visible-in-api
APP_FLAG=false
EMPTY_VALUE=
CACHE_HOST=cache
CACHE_PORT=6379
~~~

Đây là các giá trị dành cho **tiến trình trong container API**. Redis được truy cập bằng tên service **cache** trong network Compose; ứng dụng không dùng **localhost:6379** vì **localhost** bên trong API trỏ về chính container API.

Để tránh vô tình đưa cấu hình local hoặc bí mật vào Git, có thể dùng **.gitignore** sau:

~~~gitignore
.env
config/*.env
~~~

Trong dự án nhóm, có thể commit tệp mẫu như **.env.example** và **config/api.env.example** chỉ chứa tên biến và giá trị minh họa; mỗi môi trường tạo tệp cấu hình thực của mình. **env_file không phải kho secret**: nếu tệp có credential thật, cần phân quyền và bảo vệ vòng đời tệp theo chính sách dự án.

#### 6.4. Viết API quan sát môi trường và kiểm tra kết nối Redis

Nội dung **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


DISPLAY_KEYS = (
    "APP_NAME",
    "APP_MODE",
    "FILE_ONLY",
    "APP_FLAG",
    "EMPTY_VALUE",
    "CACHE_HOST",
    "CACHE_PORT",
    "PROJECT_LABEL",
)


def ping_cache():
    host = os.environ["CACHE_HOST"]
    port = int(os.environ["CACHE_PORT"])
    with socket.create_connection((host, port), timeout=2) as connection:
        connection.settimeout(2)
        connection.sendall(b"*1\r\n$4\r\nPING\r\n")
        return connection.recv(64).startswith(b"+PONG\r\n")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.respond(404, {"error": "not found"})

        try:
            cache_ok = ping_cache()
        except (OSError, ValueError, KeyError) as error:
            self.log_error("Cache unavailable: %s", error)
            cache_ok = False

        if self.path == "/health":
            return self.respond(
                200 if cache_ok else 503,
                {"status": "ok" if cache_ok else "unhealthy"},
            )

        configuration = {
            key: os.environ.get(key) for key in DISPLAY_KEYS
        }
        return self.respond(
            200 if cache_ok else 503,
            {
                "configuration": configuration,
                "project_only_in_container": "PROJECT_ONLY" in os.environ,
                "cache_ok": cache_ok,
            },
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API chỉ hiển thị một danh sách khóa được kiểm soát, **không xuất toàn bộ os.environ**. Đó là nguyên tắc cần giữ trong mã sản xuất để tránh làm lộ credential. Endpoint **/** ở đây chỉ phục vụ lab. Hàm **ping_cache** gửi lệnh **PING** theo giao thức Redis cơ bản nhằm kiểm tra network mà không cần cài thư viện Python ngoài.

Nội dung **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Dockerfile đóng gói code vào image. Giá trị từ **config/api.env** không được dùng khi build; nó được cung cấp khi **container chạy**. Vì vậy sửa tệp này không đòi hỏi build lại image nếu không thay mã nguồn/Dockerfile.

#### 6.5. Khai báo compose.yaml

~~~yaml
name: compose-env-lab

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
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
    env_file:
      - ./config/api.env
    environment:
      APP_MODE: "from-compose-environment"
      PROJECT_LABEL: "${PROJECT_LABEL:-unknown}"
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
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
      retries: 6
      start_period: 5s

volumes:
  cache_data:
~~~

Phân tích từng đường đi:

| Biến | Nguồn | Có trong container API? | Giá trị dự kiến |
|---|---|---|---|
| **HOST_PORT** | **.env** dùng để nội suy trường **ports** | Không được tự truyền | Cổng host được publish là **8088** |
| **PROJECT_LABEL** | **.env**, được tham chiếu qua **environment** | Có | **from-dotenv** |
| **PROJECT_ONLY** | **.env**, không tham chiếu trong service | Không | API trả **project_only_in_container: false** |
| **APP_NAME** | **config/api.env** qua **env_file** | Có | **from-service-env-file** |
| **APP_MODE** | Có ở cả **env_file** và **environment** | Có | **from-compose-environment** vì **environment** ưu tiên |
| **FILE_ONLY** | **env_file** của API | Có | **visible-in-api** |
| **APP_FLAG** | **env_file** của API | Có | Chuỗi **"false"** |
| **EMPTY_VALUE** | **env_file** của API | Có | Chuỗi rỗng **""** |
| **CACHE_HOST**, **CACHE_PORT** | **env_file** của API | Có | **cache**, **"6379"** |

Service **cache** không khai báo **env_file** nên không tự nhận các biến **APP_NAME**, **APP_MODE** hay **PROJECT_LABEL** từ cấu hình API. Điều này thể hiện **phạm vi theo từng service**.

**Dữ liệu Redis:** named volume **cache_data** gắn vào **/data** và Redis bật AOF. Volume được dùng để minh họa dữ liệu bền vững tách khỏi cấu hình môi trường; thay tệp env hoặc tạo lại API không cần xóa dữ liệu Redis.

### 7. Kiểm tra trước khi chạy và quan sát runtime

Trước tiên:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

Lệnh **config --quiet** kiểm tra cách Compose đọc và kiểm tra cấu hình. Lệnh **config** cho thấy cấu hình hiệu lực sau nội suy và xử lý **env_file**. Trong lab, bạn nên thấy mapping cổng host **8088** và các giá trị runtime của API.

**Cẩn trọng:** **docker compose config** có thể hiển thị giá trị biến môi trường, trong đó có thể có thông tin nhạy cảm. Không đính kèm nguyên văn đầu ra thực tế vào log CI hay issue công khai nếu trong đó có credential.

Khởi động:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 api cache
~~~

Sau khi healthcheck sẵn sàng, gọi từ máy host:

~~~bash
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/health
~~~

Trên Windows PowerShell, có thể dùng **curl.exe** thay cho **curl** nếu có alias. Phản hồi **/** dự kiến chứa nội dung tương tự:

~~~json
{
  "configuration": {
    "APP_NAME": "from-service-env-file",
    "APP_MODE": "from-compose-environment",
    "FILE_ONLY": "visible-in-api",
    "APP_FLAG": "false",
    "EMPTY_VALUE": "",
    "CACHE_HOST": "cache",
    "CACHE_PORT": "6379",
    "PROJECT_LABEL": "from-dotenv"
  },
  "project_only_in_container": false,
  "cache_ok": true
}
~~~

Endpoint **/health** trả **{"status": "ok"}** khi API kết nối được Redis. Nếu API tạm thời trả 503, kiểm tra **docker compose ps** và log của hai service trước khi thay cấu hình biến môi trường.

Có thể xác minh trực tiếp bên trong container:

~~~bash
docker compose exec api python -c "import os; print(os.environ['APP_NAME']); print(os.environ['APP_MODE']); print(os.environ.get('PROJECT_LABEL')); print('PROJECT_ONLY' in os.environ)"
~~~

Kết quả mong đợi theo từng dòng: **from-service-env-file**, **from-compose-environment**, **from-dotenv**, rồi **False**. Lệnh này kiểm tra chính **môi trường của tiến trình chạy trong container**, không chỉ cấu hình ở máy host.

### 8. Thí nghiệm A: sửa env_file, giữ nguyên image

Trong **config/api.env**, đổi:

~~~dotenv
APP_NAME=from-service-env-file
~~~

thành:

~~~dotenv
APP_NAME=from-env-file-v2
~~~

Vì thay đổi nằm ở **env_file**, không cần build lại image. Để chủ động bảo đảm container mới nhận file env hiện tại mà không tác động tới Redis đang healthy:

~~~bash
docker compose up -d --no-deps --force-recreate api
curl http://127.0.0.1:8088/
~~~

Kỳ vọng **APP_NAME** thành **from-env-file-v2**, còn **APP_MODE** vẫn là **from-compose-environment**. Trong trường hợp Compose nhận diện thay đổi cấu hình hiệu lực, **docker compose up -d api** cũng có thể tạo lại container khi cần. Ở thí nghiệm này, **--force-recreate** được dùng để chắc chắn đọc lại giá trị **env_file** khi tạo container.

**Tại sao không dùng docker compose restart api?** Restart chạy lại **container hiện có** với tập biến môi trường được gắn tại thời điểm container đó được tạo. Nó **không tự nạp lại các biến** từ tệp **env_file** mới sửa vào cấu hình container.

Trước khi dùng **--no-deps** trên project khác, kiểm tra dependency có sẵn sàng hay không; ở đây Redis đã được chạy trong bước trước. Nếu Redis đang dừng, đừng dùng **--no-deps** cho tình huống cần Compose khởi động dependency.

### 9. Thí nghiệm B: sửa .env, tác động đến nội suy Compose

Trong tệp **.env**, đổi:

~~~dotenv
HOST_PORT=8088
PROJECT_LABEL=from-dotenv
PROJECT_ONLY=not-sent-to-container
~~~

thành:

~~~dotenv
HOST_PORT=8089
PROJECT_LABEL=from-dotenv-v2
PROJECT_ONLY=still-not-sent
~~~

**Bảo đảm** môi trường shell đang chạy Compose không định nghĩa các biến **HOST_PORT** hoặc **PROJECT_LABEL** khác; giá trị biến shell có thể được ưu tiên hơn tệp .env. Cũng cần bảo đảm cổng **8089** còn trống.

Kiểm tra cấu hình rồi áp dụng:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
curl http://127.0.0.1:8089/
~~~

Kết quả mong đợi:

- Host publish cổng **8089** thay cho **8088**.
- **PROJECT_LABEL** bên trong API thành **from-dotenv-v2** vì nó được đưa vào **environment** bằng biểu thức nội suy.
- **PROJECT_ONLY** vẫn không tồn tại trong container API.
- **APP_NAME** vẫn từ **config/api.env** của thí nghiệm trước.
- **APP_MODE** vẫn từ **environment** trong Compose.

**Phân biệt rõ:** thay **.env** có thể làm cấu hình hiệu lực thay đổi và dẫn tới việc Compose tạo lại container để áp dụng cổng/biến mới. Điều đó không có nghĩa toàn bộ biến trong .env tự được copy vào container.

### 10. Thí nghiệm C: chỉ định tệp nội suy bằng --env-file của CLI

Tạo thêm tệp **stage.env** trong thư mục gốc lab:

~~~dotenv
HOST_PORT=8090
PROJECT_LABEL=from-stage-env
PROJECT_ONLY=only-in-stage-interpolation
~~~

Bạn không cần sửa **services.api.env_file** trong **compose.yaml**. Hãy kiểm tra cấu hình hiệu lực khi CLI đọc tệp này:

~~~bash
docker compose --env-file ./stage.env config --quiet
docker compose --env-file ./stage.env config
~~~

Kỳ vọng Compose nội suy cổng host thành **8090** và **PROJECT_LABEL** thành **from-stage-env**, trong khi **APP_NAME**, **CACHE_HOST** và **CACHE_PORT** vẫn được lấy từ **config/api.env** theo khai báo của service.

Nếu cổng 8090 trống và bạn muốn chạy cấu hình stage tại chính project lab, có thể dùng:

~~~bash
docker compose --env-file ./stage.env up -d
curl http://127.0.0.1:8090/
~~~

**Quan trọng:** Hãy dùng cùng tùy chọn **--env-file ./stage.env** cho những lệnh tiếp theo nếu muốn Compose tiếp tục quản lý project dựa trên cấu hình nội suy stage. Nếu lại gọi **docker compose up -d** không có tùy chọn này, Compose sẽ quay về nguồn nội suy mặc định của ngữ cảnh và có thể áp dụng lại cổng/biến từ **.env**.

Tùy chọn **--env-file** ở đây là tham số của **lệnh docker compose**, còn **env_file** dưới **services.api** là cấu hình runtime của container. Cùng một tên gọi gần giống nhau nhưng có **điểm tác động khác nhau**.

### 11. Một số lỗi thực tế và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **Couldn't find env file** hoặc lỗi không đọc được tệp env | Đường dẫn **services.api.env_file** sai hoặc tệp chưa có | Kiểm tra đường dẫn tương đối với tệp Compose, tên tệp và quyền đọc |
| **The HOST_PORT variable is not set** | CLI không thấy biến để nội suy khi cấu hình dùng **${HOST_PORT}** | Kiểm tra biến shell, **.env**, tùy chọn CLI **--env-file** và thư mục chạy |
| Biến có trong **.env** nhưng API không thấy | Không được khai báo trong **environment** hoặc service **env_file** | Truyền biến có chủ đích; không kỳ vọng .env tự được inject |
| **APP_MODE** trong **api.env** thay đổi nhưng container vẫn giữ giá trị cũ | **environment.APP_MODE** ghi đè **env_file.APP_MODE** | Sửa/xóa khóa override trong **environment** nếu muốn dùng giá trị từ file |
| Nội dung **api.env** đổi nhưng **restart** không cập nhật | Restart container cũ không thay đổi môi trường runtime | Dùng **docker compose up -d** hoặc recreate service khi cần |
| Lệnh **config** in cổng khác mong đợi | Biến shell được ưu tiên hoặc đang dùng tệp --env-file khác | Kiểm tra nguồn biến và dùng cấu hình đầu vào nhất quán |
| Biến của service A xuất hiện ở service B? | B được cấp qua **environment**, **env_file** hoặc Dockerfile ENV ở nơi khác | Kiểm tra khai báo của B; env_file không mặc định dùng chung mọi service |
| **port is already allocated** khi đổi HOST_PORT | Cổng host đã bị một process/container khác sử dụng | Chọn cổng trống hoặc xử lý tiến trình đang chiếm cổng |
| API trả HTTP 503 dù env đã đúng | Redis chưa healthy, sai **CACHE_HOST** hoặc network lỗi | **docker compose ps**, **logs**, kiểm tra DNS service **cache** |
| Lỗi khi dùng ký tự **$**, dấu **#** trong env file | Nội dung env file bị diễn giải/quote theo quy tắc Compose | Kiểm tra cú pháp quote, phiên bản Compose và giá trị thực trong container; với secrets dùng cơ chế riêng |

**Quy trình xử lý:** bắt đầu bằng **docker compose config --quiet**, tiếp theo xem cấu hình hiệu lực (cẩn thận với secrets), sau đó **docker compose exec** để xem biến đã tới container hay chưa; nếu ứng dụng vẫn lỗi, dùng **ps**, **logs** và kiểm tra network/healthcheck. Phân biệt “Compose chọn sai giá trị” với “container chưa được recreate” và “ứng dụng không dùng được giá trị đã nhận”.

### 12. Tình huống có nhiều tệp env_file và ghi đè có chủ đích

Với dự án có cấu hình chung cho nhóm và cấu hình riêng cho môi trường local:

~~~yaml
services:
  api:
    build: ./api
    env_file:
      - ./config/common.env
      - ./config/development.env
    environment:
      LOG_FORMAT: "json"
~~~

Giả sử:

~~~dotenv
# config/common.env
APP_MODE=default
LOG_FORMAT=text
CACHE_HOST=cache
~~~

~~~dotenv
# config/development.env
APP_MODE=development
~~~

Tập giá trị cuối cùng của container gồm:

| Biến | Giá trị cuối | Lý do |
|---|---|---|
| **APP_MODE** | **development** | Tệp sau ghi đè tệp trước |
| **LOG_FORMAT** | **json** | **environment** ghi đè **env_file** |
| **CACHE_HOST** | **cache** | Có ở common.env, không bị ghi đè |

Đây là một cách phân lớp cấu hình runtime. Tuy nhiên, nếu cần giữ bí mật, không đưa secret thật vào các tệp được commit hoặc trả về qua endpoint gỡ lỗi. Nếu cần bắt buộc mọi môi trường có tệp riêng, hãy kiểm tra lỗi khi tệp không tồn tại; mặc định một **env_file** cần có và Compose sẽ báo lỗi nếu không tìm thấy, trừ khi phiên bản và cấu hình sử dụng tính năng **required: false** trong cú pháp long form.

### 13. Nội suy trước khi ghép nhiều Compose file

Trong dự án thực tế, có thể có **compose.yaml** chung và một tệp bổ sung như **compose.test.yaml** để thay cổng hoặc tham số test. Khi dùng nhiều tệp với **-f**, Compose xử lý nội suy và hợp nhất theo quy tắc của CLI; giá trị từ tệp bổ sung có thể thay đổi cấu hình cuối cùng.

Ví dụ lệnh kiểm tra khi hai tệp này **thực sự tồn tại**:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config --quiet
docker compose -f compose.yaml -f compose.test.yaml config
~~~

Không nên giả định mỗi tệp có một **.env** riêng được tự động nạp và tách biệt. Hãy kiểm tra ngữ cảnh làm việc, biến shell, tùy chọn **--env-file**, vị trí tệp Compose cơ sở và cấu hình hiệu lực khi ghép tệp. Việc đặt đường dẫn **env_file** của service cũng cần nhất quán với quy tắc phân giải đường dẫn của Compose trong cấu hình nhiều tệp.

### 14. Ranh giới bảo mật: env_file không phải secret manager

**env_file** thuận tiện cho cấu hình runtime, nhưng biến môi trường có thể xuất hiện trong metadata container, đầu ra **docker inspect**, cấu hình đã render, crash dump hoặc log do ứng dụng in ra. Không vì thấy **.gitignore** mà coi một tệp chứa mật khẩu là đã được quản lý an toàn.

Đối với dữ liệu nhạy cảm, cân nhắc **Compose secrets** để cấp dữ liệu dạng tệp cho đúng service cần sử dụng. Ví dụ cấu trúc:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - api_token
    environment:
      API_TOKEN_FILE: /run/secrets/api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Ví dụ chỉ minh họa cú pháp; muốn chạy cần có image phù hợp và tệp secret nguồn hợp lệ. Ứng dụng phải chủ động đọc tệp **/run/secrets/api_token**; trường **API_TOKEN_FILE** chỉ truyền **đường dẫn**, không tự chuyển nội dung secret thành biến môi trường. Secret dạng tệp trong Compose local vẫn phải được bảo vệ ở nguồn và có quy trình phân phối/xoay vòng phù hợp; nó không mặc nhiên tạo một hệ thống quản lý secret tập trung.

Trong môi trường production, cần áp dụng phân quyền, backup và kiểm soát truy cập registry/hệ thống lưu trữ secret theo chính sách tổ chức. **Không triển khai endpoint hiển thị cấu hình** giống bài lab lên hệ thống công khai.

### 15. Tổng kết khác biệt bằng ba tình huống ngắn

**Tình huống 1: Muốn đổi cổng host**. Đặt **HOST_PORT=8090** trong tệp dành cho nội suy của Compose và tham chiếu **${HOST_PORT}** ở **ports**. Biến đó không cần được truyền vào API nếu ứng dụng luôn nghe cổng **8000** bên trong container.

**Tình huống 2: Muốn API biết địa chỉ Redis**. Đặt **CACHE_HOST=cache** và **CACHE_PORT=6379** trong tệp được khai báo qua **services.api.env_file**, hoặc khai báo trực tiếp ở **services.api.environment**. Không cần publish cổng Redis cho host vì hai service dùng network Compose.

**Tình huống 3: Muốn mọi service có biến chung nhưng vẫn khác từng môi trường**. Cân nhắc các tệp service-level **env_file** dùng chung và tệp override cho từng môi trường, kết hợp **environment** cho các giá trị cần ghi đè rõ ràng. Theo dõi thứ tự tệp và kiểm tra tập biến thật trong container.

### 16. Bài tập và tiêu chí tự đánh giá

**Bài 1 — Dự đoán giá trị runtime.** Cho:

~~~dotenv
# .env
APP_MODE=project-default
HOST_PORT=8088
~~~

~~~dotenv
# config/api.env
APP_MODE=service-file
APP_NAME=orders-api
~~~

~~~yaml
services:
  api:
    image: example/api:dev
    env_file:
      - ./config/api.env
    environment:
      APP_MODE: "explicit-compose"
    ports:
      - "127.0.0.1:${HOST_PORT}:8000"
~~~

Hỏi: APP_MODE và APP_NAME bên trong container là gì? Cổng host là bao nhiêu? Đáp án: **APP_MODE=explicit-compose**, **APP_NAME=orders-api**, cổng host **8088**. Giá trị **APP_MODE=project-default** trong .env không tự được truyền vào container hoặc ghi đè **environment**.

**Bài 2 — Phân biệt CLI và service.** Nếu chuyển **HOST_PORT** sang tệp **stage.env**, hãy chọn câu lệnh giúp Compose dùng tệp đó để nội suy. Đáp án: **docker compose --env-file ./stage.env config**. Câu lệnh này không làm **stage.env** tự trở thành **env_file** của service.

**Bài 3 — Gỡ lỗi biến không xuất hiện.** Trong **.env** có **FEATURE_X=true** nhưng **docker compose exec api** không thấy **FEATURE_X**. Hãy nêu hai cách truyền có chủ đích: khai báo **environment: FEATURE_X: "${FEATURE_X}"** hoặc đưa giá trị vào một tệp được service khai báo bằng **env_file**.

**Bài 4 — Kiểm chứng thứ tự ưu tiên.** Đặt **APP_MODE** trong **config/api.env** thành **from-file-v2**, nhưng giữ nguyên **environment.APP_MODE**. Dự đoán giá trị cuối cùng và xác minh bằng **docker compose exec api** sau khi recreate. Giải thích tại sao sửa env_file không ghi đè được environment.

**Bài 5 — Chọn thao tác sau khi đổi tệp.** Khi chỉ sửa **config/api.env** mà source và Dockerfile không đổi, cần chạy build lại hay recreate container? Đáp án: cần cập nhật/recreate container để nhận môi trường mới; **docker compose up -d** thường đủ khi cấu hình hiệu lực đổi, còn **--force-recreate** giúp bắt buộc tạo container mới. Không cần build image chỉ vì thay tệp runtime.

**Bài 6 — Đánh giá an toàn.** Tại sao không nên lưu password thật trong một **env_file** rồi in tất cả **os.environ** ra HTTP response? Hãy đề xuất cách cấp dữ liệu nhạy cảm theo file secrets, bảo vệ tệp nguồn và không để secret xuất hiện trong log.

**Checklist hoàn thành:**

- [ ] Tôi giải thích được sự khác nhau giữa tệp **.env** dùng nội suy và **env_file** dưới một service.
- [ ] Tôi biết **--env-file** của CLI dùng làm gì và khác **services.api.env_file** thế nào.
- [ ] Tôi hiểu biến trong **.env** không tự động xuất hiện trong container.
- [ ] Tôi dự đoán đúng thứ tự ưu tiên của nhiều tệp **env_file** và **environment**.
- [ ] Tôi kiểm tra được **ports**, biến runtime và kết nối Redis trong lab.
- [ ] Tôi biết thay env file có thể cần recreate container và **restart** không nạp lại environment.
- [ ] Tôi biết biến môi trường là chuỗi và có cách xử lý giá trị rỗng/boolean.
- [ ] Tôi biết không dùng tệp env thông thường thay thế cho cơ chế quản lý secrets.

**Kết quả mong đợi:** Bạn có thể chọn đúng nguồn cấu hình cho từng mục đích: **.env/--env-file CLI** để nội suy Compose và **env_file/environment** để truyền biến vào container. Khi stack được mở rộng thêm service, network, volume, healthcheck và secrets, bạn vẫn theo dõi được biến bắt nguồn từ đâu, được ghi đè tại bước nào và cần kiểm tra gì để môi trường phát triển hoặc kiểm thử tích hợp tái tạo đúng.
