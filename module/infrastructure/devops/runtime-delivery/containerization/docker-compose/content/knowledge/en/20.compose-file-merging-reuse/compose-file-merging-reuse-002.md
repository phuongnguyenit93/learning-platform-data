# Ghép và tái sử dụng cấu hình

## Hiểu tệp mặc định và tệp override được nạp khi không chỉ định -f

Khi bắt đầu dùng Docker Compose, chúng ta thường đặt một tệp **compose.yaml** trong thư mục project rồi chạy **docker compose up -d**. Một thời gian sau, nhóm tạo thêm **compose.override.yaml** để bổ sung cổng truy cập local, bind mount hoặc biến debug. Điểm quan trọng: **Docker Compose có thể tự nạp và ghép cả hai tệp khi bạn không chỉ định danh sách Compose file**. Vì thế, cùng một lệnh **docker compose up -d** có thể tạo cấu hình hiệu lực khác hẳn với nội dung bạn đang nhìn thấy trong riêng **compose.yaml**.

Ngược lại, khi bạn dùng:

~~~bash
docker compose -f compose.yaml up -d
~~~

bạn đã **chỉ định tệp Compose tường minh**. Tệp **compose.override.yaml** sẽ **không còn được tự ghép chỉ vì nó tồn tại**. Muốn lấy cả hai, hãy liệt kê cả hai theo thứ tự:

~~~bash
docker compose -f compose.yaml -f compose.override.yaml up -d
~~~

Đây là khác biệt rất thực tế giữa **tự phát hiện tệp mặc định** và **chỉ định danh sách tệp bằng -f**. Nó giải thích nhiều lỗi như: “Máy tôi tự mở cổng 8088 nhưng CI không có cổng đó”, “Tại sao API đang chạy ở chế độ debug dù compose.yaml ghi production?” hay “Vì sao thêm một file compose.dev.yaml mà Compose không tự đọc?”.

Bài thuộc chương **Ghép và tái sử dụng cấu hình** của module **DEVOPS_DOCKER_COMPOSE**. Toàn module hướng đến việc khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và dữ liệu bền vững, phục vụ môi trường phát triển/kiểm thử tích hợp có thể tái tạo. Bài này tập trung vào **tệp nào được Compose chọn**, **tệp override nào được tự nạp**, **quy tắc ghép cơ bản** và **cách kiểm chứng cấu hình thực tế trước khi tạo container**.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Compose tự tìm tệp cấu hình nào khi lệnh **không có -f**.
2. Nhận biết tên ưu tiên **compose.yaml**, biến thể **compose.yml** và các tên legacy **docker-compose.yaml/docker-compose.yml**.
3. Hiểu vai trò **compose.override.yaml** hoặc biến thể được hỗ trợ như một **tệp ghép mặc định** cho project.
4. Phân biệt tệp được **tự nạp** với tệp có tên tùy ý **compose.dev.yaml**, **compose.ci.yaml**, **compose.prod.yaml** phải được chỉ định.
5. Giải thích vì sao **-f** và biến môi trường **COMPOSE_FILE** thay đổi tập tệp đầu vào.
6. Quan sát việc ghép mapping **services**, **environment**, **ports** và hiểu một số ngoại lệ với danh sách.
7. Dùng **docker compose config**, **config --services** và kiểm tra tệp/biến môi trường để chứng minh cấu hình hiệu lực.
8. Chạy lab hai tệp với **API + Redis**, thấy tệp override thêm **APP_MODE=local** và publish cổng 8088.
9. Thiết kế cách chạy local, CI và production mà không vô ý nạp cấu hình override dành riêng cho máy phát triển.
10. Xử lý các lỗi thường gặp khi thư mục chạy, tên tệp, thứ tự **-f**, đường dẫn tương đối và nội suy biến không như dự kiến.

### 2. Tệp Compose mặc định là gì?

Trong quy ước hiện đại, tên tệp Compose nên dùng là **compose.yaml**. Compose cũng hỗ trợ **compose.yml**; các tên **docker-compose.yaml** và **docker-compose.yml** được giữ để tương thích với những project cũ.

| Tên tệp | Vai trò thường dùng | Có thuộc nhóm tên Compose mặc định? |
|---|---|---|
| **compose.yaml** | Tệp cấu hình chính, được khuyến nghị | **Có**, tên ưu tiên |
| **compose.yml** | Biến thể phần mở rộng YAML | **Có** |
| **docker-compose.yaml** | Tên lịch sử để tương thích | **Có** |
| **docker-compose.yml** | Tên lịch sử phổ biến | **Có** |
| **compose.override.yaml** | Tệp override mặc định bên cạnh cấu hình chính | **Có thể được tự ghép** khi dùng cơ chế mặc định |
| **compose.override.yml** | Biến thể của override | **Được hỗ trợ theo quy ước override** |
| **docker-compose.override.yml** | Cách đặt tên override lịch sử | Có thể dùng với quy ước legacy tương ứng; xác minh trong CLI |
| **compose.dev.yaml** | Tệp dành cho phát triển do nhóm tự đặt | **Không tự tìm chỉ vì tên có chữ dev** |
| **compose.ci.yaml** | Tệp dành cho kiểm thử CI do nhóm tự đặt | **Không tự tìm** |
| **compose.prod.yaml** | Tệp dành cho môi trường vận hành | **Không tự tìm** |

Khi **compose.yaml** và một số tên cũ cùng tồn tại ở cùng vị trí, Compose ưu tiên tên chuẩn **compose.yaml**. Tránh đặt nhiều tệp cơ sở có tên mặc định song song rồi dựa vào trực giác về cái nào được chọn; hãy thống nhất một tên cơ sở trong repository.

Trong cách dùng thông thường, nếu không có **-f**, CLI tìm Compose file từ **thư mục làm việc hiện tại** và có thể tìm lên các **thư mục cha** để nhận diện project. Vì vậy, chạy lệnh ở một thư mục con của repository vẫn có thể dùng **compose.yaml** ở thư mục cha. Điều đó rất tiện, nhưng cũng có thể gây nhầm nếu bạn đang đứng ở nhánh thư mục khác hoặc có nhiều project lồng nhau.

**Không phải mọi tệp có đuôi .yaml đều tự được đọc.** Compose tìm theo những tên và quy tắc mặc định xác định; tệp **compose.ci.yaml** chỉ được ghép khi được tham chiếu rõ qua **-f**, **COMPOSE_FILE** hoặc một cơ chế cấu hình tường minh khác.

### 3. Vai trò của tệp compose.override.yaml

Khi sử dụng tệp chính **compose.yaml** theo cơ chế mặc định và có tệp **compose.override.yaml** cùng project, Compose sẽ **ghép thêm override** khi bạn gọi lệnh mà **không đưa ra danh sách -f**.

Ví dụ thư mục:

~~~text
shop-stack/
├── compose.yaml
├── compose.override.yaml
└── api/
    ├── Dockerfile
    └── app.py
~~~

Lệnh:

~~~bash
docker compose config
~~~

sẽ cho bạn thấy **cấu hình đã được ghép**, không chỉ nội dung tệp **compose.yaml**. Tệp override thường chỉ cần định nghĩa các phần muốn bổ sung hoặc thay đổi, chẳng hạn:

~~~yaml
# compose.override.yaml
services:
  api:
    environment:
      APP_MODE: "development"
    ports:
      - "127.0.0.1:8088:8000"
~~~

Nếu tệp chính cũng định nghĩa service **api**, Compose sẽ **ghép cấu hình của cùng service**, không tạo ra service tên khác. Tệp override **không bắt buộc lặp lại toàn bộ image/build/network/volumes** của service gốc.

**Mục đích quen thuộc của override:** phát triển trên máy cá nhân, publish một cổng local, tăng log level, bật một service debug hoặc gắn bind mount để thay mã nhanh. Nhưng điều đó chỉ là **quy ước sử dụng**, không phải cơ chế bảo vệ môi trường: nếu file override mặc định tồn tại trong checkout của CI và CLI chạy không có **-f**, CI cũng có thể tự nạp các thay đổi đó.

### 4. Quy tắc chọn tệp: không có -f, có -f và COMPOSE_FILE

Sơ đồ quyết định đơn giản:

~~~mermaid
flowchart TD
    Start["docker compose ..."] --> Explicit{"Có -f / --file?"}
    Explicit -->|"Có"| F["Dùng các file liệt kê theo thứ tự"]
    Explicit -->|"Không"| CF{"COMPOSE_FILE có được đặt?"}
    CF -->|"Có"| Env["Dùng danh sách file do COMPOSE_FILE chỉ định"]
    CF -->|"Không"| Auto["Tìm base file theo quy ước mặc định"]
    Auto --> Override["Ghép thêm override mặc định nếu có"]
    F --> Effective["Compose config hiệu lực"]
    Env --> Effective
    Override --> Effective
    Effective --> Apply["config / up / ps / down theo project"]
~~~

Các trường hợp cần thuộc:

| Cách gọi | Tệp được dùng cho lần gọi đó | Tệp override mặc định có tự thêm không? |
|---|---|---|
| **docker compose config** | Base mặc định và override mặc định hợp lệ nếu tồn tại | **Có**, trong ngữ cảnh auto-discovery |
| **docker compose up -d** | Cùng tập tệp tự phát hiện | **Có** |
| **docker compose -f compose.yaml config** | Chỉ **compose.yaml** (trừ các cơ chế include/extends khai báo tường minh bên trong) | **Không** |
| **docker compose -f compose.yaml -f compose.override.yaml config** | Hai tệp theo đúng thứ tự | Được ghép vì **đã liệt kê rõ** |
| **docker compose -f compose.yaml -f compose.ci.yaml config** | Base + CI, theo thứ tự | **Không tự thêm** compose.override.yaml |
| **COMPOSE_FILE=compose.yaml:compose.ci.yaml** trên hệ hỗ trợ dấu phân cách đó | Tập file theo giá trị COMPOSE_FILE | **Không tự thêm** file override còn lại |
| **docker compose --env-file ./stage.env config** | Thay nguồn biến nội suy; danh sách Compose file vẫn theo cơ chế chọn file, trừ trường hợp nguồn này định nghĩa **COMPOSE_FILE** | Không được đánh đồng **--env-file** với **-f** |

**Độ ưu tiên:** tham số CLI **-f** tường minh được dùng để chỉ định Compose files thay cho cơ chế phát hiện tự động. Biến môi trường **COMPOSE_FILE** (từ shell hoặc nguồn biến Compose đọc được) cũng có vai trò lựa chọn file khi không ghi **-f**. Vì vậy, **không có -f chưa chắc nghĩa là Compose đang tìm file mặc định**, nếu **COMPOSE_FILE** đã được đặt.

**Đường phân cách COMPOSE_FILE:** cách biểu diễn danh sách đường dẫn trong biến này phụ thuộc hệ điều hành và có thể tùy chỉnh bằng **COMPOSE_PATH_SEPARATOR**. Trên môi trường giống Unix, dấu hai chấm thường được dùng; trên Windows, dấu chấm phẩy thường phù hợp hơn. Để tài liệu/CI dễ kiểm chứng chéo nền tảng, ưu tiên **-f file1 -f file2** khi muốn chọn nhiều file.

**-f và --env-file làm những việc khác nhau:**

- **-f/--file** chọn **tệp YAML Compose để ghép**.
- **--env-file** chỉ định nguồn biến môi trường dùng cho **nội suy cấu hình Compose**.
- **services.api.env_file** cung cấp biến môi trường **runtime cho container API**.
- Một tệp **.env** có chứa **COMPOSE_FILE=...** có thể ảnh hưởng việc lựa chọn file; đó là vì **giá trị COMPOSE_FILE**, không phải vì mọi **.env** đều là YAML Compose.

### 5. Tên tệp có thể đúng nhưng đang đứng sai thư mục

Giả sử repository:

~~~text
projects/
├── platform/
│   ├── compose.yaml
│   ├── compose.override.yaml
│   └── api/
└── other-app/
    └── compose.yaml
~~~

Khi đứng ở **projects/platform**, lệnh **docker compose config** thường nhận diện project platform. Khi đứng ở **projects/other-app**, nó nhận diện một stack khác. Khi đứng ở **projects/platform/api** và không có Compose file ngay tại đó, Compose có thể tìm lên thư mục cha và chọn platform.

Một thao tác chạy sai cwd có thể khiến bạn:

- Nhìn thấy service không liên quan trong **config --services**.
- Dùng nhầm một override ở project khác.
- Ghi nhầm vào volume của project khác nếu tên project và đường dẫn cấu hình bị thay đổi.
- Tưởng rằng thay file mới không hiệu lực, thực tế CLI đang đọc một tệp khác.

**Cách tránh:** ghi rõ thư mục thực thi trong README/CI, dùng **-f** với đường dẫn rõ ràng nếu cần, và kiểm tra kết quả **docker compose config** trước khi chạy **up/down** trên hệ thống có dữ liệu.

### 6. Merge là ghép cấu hình, không đơn giản là thay toàn bộ tệp

Giả sử base:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_MODE: "base"
      CACHE_HOST: "cache"
    depends_on:
      - cache
~~~

Override:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "local"
      FEATURE_PREVIEW: "true"
~~~

Cấu hình hiệu lực về mặt ý nghĩa:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_MODE: "local"
      CACHE_HOST: "cache"
      FEATURE_PREVIEW: "true"
    depends_on:
      - cache
~~~

Các giá trị trong mapping **environment** được ghép theo **tên biến**: **APP_MODE** ở file sau ghi đè file trước; **CACHE_HOST** của base vẫn còn; **FEATURE_PREVIEW** được thêm.

Nhưng **không phải mọi danh sách trong Compose đều được xử lý giống nhau**:

| Dạng cấu hình | Quy tắc thực tế cần nhớ | Rủi ro nếu đoán sai |
|---|---|---|
| **services** mapping | Cùng tên service sẽ được ghép | Tưởng file sau định nghĩa service độc lập |
| **environment** mapping | Khóa trùng được file sau ghi đè; khóa khác giữ lại | Tưởng toàn bộ environment cũ bị xóa |
| **labels** mapping | Ghép theo tên label | Nhãn cũ có thể vẫn tồn tại |
| **command**, **entrypoint** | Các giá trị mới thường **thay thế** giá trị trước, không cộng chuỗi | Tưởng các command được nối lại |
| **healthcheck.test** | Test mới được thay theo quy tắc đặc biệt, không nối từng phần command | Healthcheck trở nên vô nghĩa nếu ghép sai |
| **ports** | Danh sách có quy tắc hợp nhất/định danh riêng; các mapping khác nhau có thể cùng tồn tại | Sửa host port trong override có thể thêm cổng thay vì xóa cổng cũ |
| **volumes** dưới service | Hợp nhất dựa theo **target** mount trong các trường hợp tương ứng | Hai mount trùng điểm đích có thể xung đột hoặc cái sau thay cái trước |
| **networks**, **secrets**, **configs** | Có quy tắc riêng về tập hợp và identity | Đoán “override thay toàn bộ list” có thể sai |

Tuyệt đối **không dùng câu “tệp sau luôn thay mọi thứ”**. Quy tắc ghép Compose phân biệt mapping, scalar, các loại sequence và các trường có xử lý đặc biệt. Với phiên bản hỗ trợ, các tag **!reset** hoặc **!override** có thể giúp thay hoặc xóa giá trị cố ý; chúng có điều kiện hỗ trợ riêng, nên nếu áp dụng cần kiểm tra phiên bản plugin và **docker compose config**. Bài lab chính chủ động chọn các trường có kết quả dễ dự đoán, không yêu cầu tag mở rộng.

### 7. Tại sao ports đặc biệt dễ gây nhầm?

Giả sử base đã publish:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

Bạn thêm một override muốn đổi 8080 thành 8088:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8088:8000"
~~~

**Không mặc định kết luận** kết quả sẽ chỉ còn cổng 8088. Trong cơ chế hợp nhất Compose, hai entry ports có danh tính khác nhau theo tổ hợp thông tin publish/target/protocol/IP và có thể **cùng hiện diện** ở cấu hình cuối. Điều này vừa gây xung đột cổng host vừa vô tình mở thêm bề mặt truy cập.

Các cách thiết kế an toàn hơn:

1. **Base không publish cổng API** khi mục tiêu là giao tiếp nội bộ; file local override bổ sung port mapping cần thiết.
2. Nếu thực sự phải thay cả danh sách **ports**, dùng cơ chế override/reset được phiên bản Compose hỗ trợ và kiểm tra **docker compose config**.
3. Tách file cho từng môi trường để chỉ có danh sách ports có chủ đích; không để override tự nạp bất ngờ ở production.
4. Kiểm tra host bind: **127.0.0.1:8088:8000** giới hạn publish trên loopback host cho lab, khác với **0.0.0.0:8088:8000** có thể xuất hiện trên các interface host.

**Không cần ports để API gọi Redis trong network Compose.** Nếu service cùng network, API có thể kết nối **cache:6379** mà Redis không có cổng publish trên host. Đây là cách giảm rủi ro khi ghép cấu hình nhiều môi trường.

### 8. Bài lab: cấu hình gốc + override tự nạp

Ta xây dựng stack có hai service:

- **cache:** Redis, có healthcheck **redis-cli ping**, named volume **redis_data**, không publish Redis ra host.
- **api:** Python HTTP API tự build; gọi Redis qua tên service **cache** và trả JSON mô tả **APP_MODE**, **GREETING**, **OVERRIDE_MARKER**.
- **compose.yaml:** định nghĩa cơ sở đủ chạy nội bộ, **không publish API port**.
- **compose.override.yaml:** ghi đè **APP_MODE**, thêm **OVERRIDE_MARKER** và publish API tại **127.0.0.1:8088**.
- **.env:** tùy chọn để giải thích nội suy của **HOST_PORT**; không tự trở thành biến runtime của API.

Khi chạy **docker compose up -d --build** không có **-f**, API sẽ vừa nhận biến mới vừa được publish cổng host. Khi chạy **docker compose -f compose.yaml config**, ta sẽ thấy **không có mapping 8088 và không có OVERRIDE_MARKER**.

#### 8.1. Điều kiện và cấu trúc

Cần Docker Engine đang chạy, Docker Compose plugin v2, terminal, editor và kết nối mạng để pull base image lần đầu. Chọn một cổng host còn trống (mặc định **8088**). Các ví dụ sử dụng Linux containers; lệnh Docker Compose giống nhau trên nhiều hệ điều hành nhưng thao tác tạo file/rename có thể khác shell.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
compose-default-override-lab/
├── compose.yaml
├── compose.override.yaml
├── .env
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

**Chạy mọi lệnh Compose dưới đây từ thư mục compose-default-override-lab.** Điều này tránh lẫn với khả năng Compose tìm file từ thư mục cha hoặc đọc project khác.

#### 8.2. Viết API đọc biến môi trường và gọi Redis

Nội dung **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def ping_redis():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        redis_ok = ping_redis()
        if self.path == "/health":
            code = 200 if redis_ok else 503
            payload = {"status": "ok" if redis_ok else "unhealthy"}
        else:
            code = 200 if redis_ok else 503
            payload = {
                "app_mode": os.environ.get("APP_MODE", "unset"),
                "greeting": os.environ.get("GREETING", "unset"),
                "override_marker": os.environ.get("OVERRIDE_MARKER"),
                "redis_ok": redis_ok,
            }

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Chương trình trả thông tin cấu hình không nhạy cảm để ta kiểm tra kết quả merge. **Không áp dụng kiểu endpoint in biến môi trường này cho ứng dụng có credentials thật**. Với dữ liệu nhạy cảm, không log secrets hoặc toàn bộ **os.environ**.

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

**EXPOSE 8000** chỉ là metadata của image; nó không tự tạo host port mapping. Bên trong container API phải bind **0.0.0.0** để Redis/network clients có thể kết nối qua địa chỉ network container.

#### 8.3. Tạo compose.yaml — cấu hình cơ sở

~~~yaml
name: compose-default-override-lab

services:
  cache:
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
    build:
      context: ./api
    environment:
      APP_MODE: "base"
      GREETING: "Xin chào từ compose.yaml"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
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

volumes:
  redis_data:
~~~

Ở đây:

- API và cache cùng tham gia **network mặc định của Compose project**, nên API gọi **cache:6379**.
- **APP_MODE=base** là giá trị gốc.
- **GREETING** và **CACHE_HOST/CACHE_PORT** là khóa base; override sẽ **không xóa** chúng chỉ vì định nghĩa thêm một mapping environment.
- **depends_on: service_healthy** yêu cầu Compose chờ Redis healthy trước khi tạo API.
- **redis_data** lưu dữ liệu Redis tách khỏi vòng đời container.
- **api chưa có ports**, nên máy host **không có published port 8088** nếu chỉ dùng tệp này.

Không có password trong lab Redis để dễ thực hành, nhưng không dùng cấu hình Redis không xác thực trên network không tin cậy. Với hệ thống thật cần secrets, authentication, kiểm soát network và backup phù hợp.

#### 8.4. Tạo compose.override.yaml — cấu hình local

~~~yaml
services:
  api:
    environment:
      APP_MODE: "local-override"
      OVERRIDE_MARKER: "auto-loaded"
    ports:
      - "127.0.0.1:${HOST_PORT:-8088}:8000"
~~~

Tệp override không khai báo lại **build**, **cache**, **healthcheck**, **depends_on** hay **volumes**, vì các thành phần đó vẫn được giữ từ base thông qua merge.

Tạo **.env** cạnh hai tệp Compose:

~~~dotenv
HOST_PORT=8088
~~~

Khi Compose nội suy biểu thức **${HOST_PORT:-8088}** trong override, cổng host sẽ là **8088** nếu biến không bị một giá trị khác từ môi trường shell ghi đè. Dùng **.env** ở đây để minh họa nguồn cho **nội suy**, **không** để truyền HOST_PORT vào container. Trong app.py, ta không đọc **HOST_PORT**.

**Tương tác quan trọng:** Compose xử lý nội suy của các file theo nguồn biến đầu vào. Nếu shell đang đặt **HOST_PORT=8099**, giá trị đó thường có độ ưu tiên cao hơn **HOST_PORT=8088** trong .env; cần kiểm tra **docker compose config** để biết giá trị cuối. Không đặt **COMPOSE_FILE** trong .env của lab vì mục tiêu là thử cơ chế auto-discovery.

### 9. Kiểm chứng trước khi tạo container

Từ thư mục chứa hai tệp, chạy lần lượt:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

**config --quiet** xác nhận Compose đọc và kiểm tra cấu hình hiệu lực; **config --services** liệt kê **cache** và **api**; **config** in cấu hình sau merge và nội suy.

Trong đầu ra, hãy tìm nội dung tương đương:

~~~yaml
services:
  api:
    environment:
      APP_MODE: local-override
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      GREETING: Xin chào từ compose.yaml
      OVERRIDE_MARKER: auto-loaded
    ports:
      - target: 8000
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đây là **trích đoạn minh họa**, không phải bản sao nguyên văn đầu ra đầy đủ: Compose có thể đổi thứ tự khóa, hiển thị ports dạng mapping chuẩn hóa, thêm trường mặc định và nội suy giá trị khác theo phiên bản.

**Câu hỏi cần giải thích:** Vì sao **APP_MODE** là **local-override** mà **CACHE_HOST**, **GREETING**, **build**, **depends_on**, **redis_data** vẫn tồn tại? Vì mapping của cùng service được ghép, khóa trùng bị override, khóa khác được giữ.

### 10. Đối chiếu với -f chỉ định tệp gốc

Không tạo container vội. Hãy nhìn cấu hình khi **chỉ định đúng một file**:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config
~~~

Kết quả dự kiến:

- **APP_MODE=base**.
- **GREETING** và **CACHE_HOST** vẫn có.
- **OVERRIDE_MARKER** **không có** trong environment của API.
- **Không có published port 8088** dưới service API.
- Named volume và healthcheck của base vẫn có.
- Service list vẫn gồm API và Redis, vì override của lab không thêm service mới.

**Vì sao?** Bạn đã chỉ định **-f compose.yaml**. CLI không tự ghép **compose.override.yaml** ở bên cạnh nữa. Đây là phép thử trọng tâm của bài.

Nếu muốn kết quả tương đương auto-discovery nhưng vẫn dùng **-f** tường minh:

~~~bash
docker compose -f compose.yaml -f compose.override.yaml config
~~~

Tệp sau được ghép lên tệp trước, nên APP_MODE thành local-override và có cổng host 8088.

**Thứ tự -f quan trọng.** Với:

~~~bash
docker compose -f compose.override.yaml -f compose.yaml config
~~~

file **compose.yaml** được ghép sau, và một số giá trị trùng như **APP_MODE** có thể bị base ghi đè về **base**. Không đảo thứ tự tệp một cách tùy tiện. Ngoài ra, đường dẫn tương đối trong các file ghép thường được giải quyết theo **thư mục của tệp Compose cơ sở/đầu tiên**, nên đảo file đầu tiên có thể ảnh hưởng đường dẫn build, bind mount hoặc env_file trong những project có cấu trúc phức tạp.

**Quy tắc thực hành:** viết tệp **cơ sở trước**, tệp **môi trường/override sau**, dùng **config** xem kết quả trước **up**.

### 11. Chạy lab khi override được tự nạp

Khi đã kiểm chứng bằng **config**, khởi động toàn bộ stack mà **không ghi -f**:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 api cache
~~~

Sau khi Redis và API healthy, gọi API từ host:

~~~bash
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/health
~~~

Trên Windows PowerShell, có thể dùng **curl.exe** nếu **curl** là một alias khác. Nếu cổng host đang bận hoặc biến shell HOST_PORT khác 8088, hãy dùng cổng thực tế từ **docker compose config** và **docker compose ps**, hoặc điều chỉnh nguồn biến.

Phản hồi chính dự kiến:

~~~json
{
  "app_mode": "local-override",
  "greeting": "Xin chào từ compose.yaml",
  "override_marker": "auto-loaded",
  "redis_ok": true
}
~~~

Ở đây, **greeting** đến từ base, **APP_MODE** và **OVERRIDE_MARKER** đến từ override, và **redis_ok** chứng minh Redis vẫn được khai báo và kết nối sau khi merge.

Có thể kiểm chứng trực tiếp trong container:

~~~bash
docker compose exec api python -c "import os; print(os.environ['APP_MODE']); print(os.environ.get('OVERRIDE_MARKER')); print(os.environ['CACHE_HOST'])"
~~~

Kỳ vọng lần lượt là **local-override**, **auto-loaded**, **cache**.

**Chỉ riêng việc curl thành công ở 8088 không chứng minh app.py đã bind cổng host 8088.** API vẫn lắng nghe cổng **8000 trong container**; Docker publish **127.0.0.1:8088** từ host theo cấu hình override.

### 12. Nếu bỏ tệp override khỏi cơ chế mặc định thì điều gì xảy ra?

Bước này giúp thấy tệp override được **tự tìm theo tên**, không phải được import vĩnh viễn vào compose.yaml.

**Chỉ thực hiện trên thư mục lab.** Tạm đổi tên **compose.override.yaml** thành **compose.local.yaml**; đây là một tên custom không được tự nạp:

~~~bash
# Linux/macOS (shell thông thường):
mv compose.override.yaml compose.local.yaml
~~~

Hoặc trên PowerShell:

~~~powershell
Rename-Item -LiteralPath .\compose.override.yaml -NewName compose.local.yaml
~~~

Bây giờ:

~~~bash
docker compose config --quiet
docker compose config
~~~

Kết quả dự kiến **APP_MODE=base**, không có **OVERRIDE_MARKER**, không có published port 8088. Tệp **compose.local.yaml** vẫn tồn tại trên filesystem, nhưng **không được tự ghép chỉ vì nó nằm cạnh base**.

Nếu muốn ghép tệp custom đó:

~~~bash
docker compose -f compose.yaml -f compose.local.yaml config
~~~

Kết quả lại có **APP_MODE=local-override**, marker và mapping 8088, vì đã chỉ định tường minh.

Khi muốn tiếp tục sử dụng cơ chế mặc định, trả tên file:

~~~bash
# Linux/macOS:
mv compose.local.yaml compose.override.yaml
~~~

PowerShell:

~~~powershell
Rename-Item -LiteralPath .\compose.local.yaml -NewName compose.override.yaml
~~~

**Quan trọng:** Các lệnh **docker compose config** ở bước này chỉ tính cấu hình, **không tự thay đổi container đang chạy**. Nếu trước đó stack đã được tạo với cổng 8088, chỉ đổi tên file và gọi **config** không làm container mất port. Để áp dụng cấu hình mới thật sự, cần **docker compose up -d** tương ứng; Compose có thể recreate service khi mapping port/environment đổi. Khi kiểm thử hành vi file selection, hãy phân biệt **kết quả config** với **trạng thái container đã tạo từ lần trước**.

### 13. Tệp môi trường riêng: vì sao nên dùng -f tường minh cho CI?

Trong repository thực tế, bạn có thể đặt:

~~~text
project/
├── compose.yaml
├── compose.override.yaml
├── compose.ci.yaml
├── compose.prod.yaml
├── .env
└── api/
~~~

Một cách dùng nhất quán:

| Môi trường | Lệnh chọn tệp | Cấu hình override mặc định có tham gia? |
|---|---|---|
| Developer local | **docker compose up -d** | Có, nếu có **compose.override.yaml** và không bị COMPOSE_FILE thay nguồn |
| Kiểm tra base độc lập | **docker compose -f compose.yaml config** | Không |
| CI | **docker compose -f compose.yaml -f compose.ci.yaml up -d --build** | Không tự nạp compose.override.yaml |
| Staging | **docker compose -f compose.yaml -f compose.staging.yaml up -d** | Không tự nạp compose.override.yaml |
| Production | **docker compose -f compose.yaml -f compose.prod.yaml up -d** | Không tự nạp compose.override.yaml |

Ví dụ **compose.ci.yaml**:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "integration-test"
      OVERRIDE_MARKER: "ci-explicit"
~~~

Nếu CI không cần truy cập API từ host, **không nhất thiết thêm ports**: một service test cùng Docker network có thể gọi **http://api:8000**. Nếu CI runner cần gọi từ host, hãy công khai cổng ở **compose.ci.yaml** theo nhu cầu và giới hạn mạng.

**Không phụ thuộc vào việc “CI chắc không có tệp override”.** Khi code được checkout, override có thể đi cùng repository. Dùng danh sách **-f tường minh** giúp chứng minh chính xác cấu hình CI dự kiến được ghép. Cũng nên cô lập tên project và volumes của từng run để tránh dữ liệu test đụng nhau; ví dụ dùng **docker compose -p ci-run-123 -f compose.yaml -f compose.ci.yaml up -d** khi muốn một project test riêng.

**Lưu ý dữ liệu:** **docker compose down** mặc định giữ named volume của project. Trong CI dùng môi trường test cô lập, nhóm có thể thiết kế cleanup riêng, nhưng không dùng **down -v** trên project có dữ liệu cần giữ hoặc khi không chắc tên project đang chọn.

### 14. COMPOSE_FILE ảnh hưởng thế nào khi không có -f?

Một trường hợp dễ bỏ sót: terminal của bạn có biến môi trường **COMPOSE_FILE**, ví dụ:

~~~text
COMPOSE_FILE=compose.yaml:compose.ci.yaml
~~~

Trên môi trường giống Unix với dấu phân cách mặc định, giá trị trên là danh sách hai Compose files. Khi bạn chạy **docker compose config** mà không có **-f**, CLI có thể dùng danh sách từ **COMPOSE_FILE**, **không thực hiện việc auto-nạp compose.override.yaml** như bạn dự đoán.

**Đừng đặt cả COMPOSE_FILE trong shell lẫn trong .env rồi quên độ ưu tiên.** Muốn biết cấu hình hiệu lực, xem **docker compose config**; muốn điều tra nguồn lựa chọn, kiểm tra biến **COMPOSE_FILE** trong môi trường chạy Compose và tệp **.env** nếu có.

Lệnh đọc biến môi trường trên shell giống Unix:

~~~bash
printenv COMPOSE_FILE
~~~

Trên Windows PowerShell:

~~~powershell
Get-Item Env:COMPOSE_FILE
~~~

Nếu biến không tồn tại, những lệnh trên có thể không in giá trị hoặc báo không có item. **Không phải lỗi Docker Compose**.

Một tệp **.env** có thể chứa:

~~~dotenv
COMPOSE_FILE=compose.yaml:compose.ci.yaml
~~~

trên nền tảng dùng dấu phân cách như ví dụ. Lúc đó, **mặc dù người dùng không gõ -f**, danh sách Compose file **đã được chỉ định tường minh qua môi trường**. Không lẫn với trường **env_file** nằm trong service. Để tránh khác biệt shell/OS trong bài lab chính, ta chỉ dùng **HOST_PORT** trong .env và không đặt COMPOSE_FILE.

### 15. Nội suy biến và merge: hai bước cần phân biệt

Compose dùng biến môi trường từ shell, .env hoặc **--env-file** để nội suy các biểu thức như **${HOST_PORT:-8088}**. Khi ghép nhiều Compose files, các biểu thức nội suy được xử lý theo quy tắc của từng file trước khi hợp nhất cấu hình cuối.

Ví dụ base:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-base}"
~~~

Override:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "local-override"
~~~

Ngay cả khi **.env** có **APP_MODE=from-dotenv**, kết quả merge cuối có thể vẫn là **local-override**, vì mapping **environment.APP_MODE** từ override được chọn sau. Giá trị nội suy của base không có nghĩa “khóa này không thể bị override”.

Ngược lại, nếu override chỉ khai báo:

~~~yaml
services:
  api:
    environment:
      OVERRIDE_MARKER: "yes"
~~~

thì **APP_MODE** từ base được giữ sau khi nội suy.

**Nguồn biến nội suy không phải tệp YAML để merge.** Chạy:

~~~bash
docker compose --env-file ./stage.env config
~~~

có thể làm biểu thức nội suy nhận giá trị khác; nếu **stage.env** không định nghĩa COMPOSE_FILE và bạn không đặt **-f**, cơ chế chọn file Compose vẫn theo mặc định. Nếu biến file này có **COMPOSE_FILE**, kết quả lựa chọn file có thể đổi theo biến đó. Khi debug phải xác định rõ đang gặp lỗi **chọn tệp**, **nội suy biến**, hay **merge các trường**.

### 16. Đường dẫn tương đối khi ghép nhiều tệp

Với nhiều Compose files trong cùng một lệnh **-f**, đường dẫn tương đối thường được giải quyết **theo thư mục của file Compose cơ sở/đầu tiên**, không nhất thiết theo thư mục chứa từng tệp override. Quy tắc này giúp các file override ở những nơi khác vẫn tham chiếu tài nguyên theo một gốc thống nhất.

Ví dụ:

~~~text
project/
├── compose.yaml
├── api/
│   └── Dockerfile
└── deploy/
    └── compose.ci.yaml
~~~

Lệnh:

~~~bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
~~~

Nếu trong **deploy/compose.ci.yaml** viết:

~~~yaml
services:
  api:
    build:
      context: ./api
~~~

thì **./api** thường được giải quyết theo **project/** (vị trí base file), **không** theo **project/deploy/**. Đây là trường hợp dễ khiến bạn nghĩ Compose “không tìm thấy Dockerfile” khi các tệp được ghép theo thứ tự ngược hoặc khi cố dùng đường dẫn tương đối từ thư mục override.

**Ngoại lệ cần phân biệt:** Một số cơ chế mới như **include** có ngữ cảnh đường dẫn riêng; không mặc nhiên áp dụng mọi quy tắc của **-f merge** cho mọi tính năng Compose. Nếu dự án dùng include/extends, đọc đúng tài liệu phiên bản đang sử dụng và kiểm tra kết quả bằng **config**.

### 17. Project name và vòng đời dữ liệu khi thay danh sách Compose file

Trong lab ta đặt:

~~~yaml
name: compose-default-override-lab
~~~

Tên project làm Compose xác định nhóm tài nguyên, chẳng hạn network và named volume có prefix theo project. Khi dùng **-p** hoặc **COMPOSE_PROJECT_NAME**, project name có thể bị ghi đè. Nếu đổi project name, bạn có thể thấy các container/volume khác hẳn dù YAML không thay đổi nhiều.

Nếu chạy:

~~~bash
docker compose up -d
docker compose -f compose.yaml config
~~~

lệnh thứ hai chỉ **xem một cấu hình khác**, không tự dọn những container của lần **up** đầu. Nếu tiếp tục:

~~~bash
docker compose -f compose.yaml up -d
~~~

Compose có thể áp dụng một cấu hình **không có published port** lên các service trong cùng project. Điều này gây gián đoạn dự kiến đối với client trên host, nhưng **không có nghĩa file override bị xóa**.

Trong CI hoặc production, nên thống nhất **cùng danh sách -f theo đúng thứ tự** cho các lệnh **config**, **up**, **ps**, **logs**, **down** trong từng workflow để tránh người vận hành hiểu nhầm ngữ cảnh. Khi dùng khác tập files, những service chỉ được khai báo ở override có thể không nằm trong mô hình hiện tại, trở thành orphan hoặc chịu ảnh hưởng của các thao tác cleanup khác. Không dựa vào suy đoán; xác nhận tên project và service list trước lệnh có tác động.

**Volume và secrets:** Đổi tập Compose files có thể làm thay đổi mount, đường dẫn nguồn, service membership hoặc port publishing. Điều đó không tự tạo backup hay bảo vệ dữ liệu. Với volume PostgreSQL/Redis, hãy kiểm tra tên thực và chính sách khôi phục trước khi chạy cleanup. Không dùng **docker compose down -v** hoặc **docker volume prune** chỉ để “trả lại cấu hình base”.

### 18. Phân biệt override mặc định với các cơ chế tái sử dụng khác

| Cơ chế | Ý nghĩa | Tự nạp khi không có -f? |
|---|---|---|
| **compose.override.yaml** | File override mặc định được tìm theo quy ước | **Có**, khi CLI dùng auto-discovery tương ứng |
| **-f base -f other** | Ghép các file được nêu tường minh theo thứ tự | Không phụ thuộc auto-discovery |
| **COMPOSE_FILE** | Chỉ định danh sách file qua môi trường | Dùng danh sách đã cấu hình |
| **profiles** | Bật/tắt nhóm service theo profile | Không tự tìm thêm tệp **compose.profile.yaml** |
| **YAML anchor / x- extension** | Tái dùng đoạn YAML trong một tài liệu | Không tự đọc file khác |
| **extends** | Kế thừa cấu hình service theo cơ chế hỗ trợ | Không thay tên/mặc định auto-override |
| **include** | Đưa các Compose model khác vào cấu hình qua khai báo tường minh | Không tự tìm mọi file yaml trong thư mục |
| **.env** | Nguồn biến dùng trong nội suy (và có thể chứa biến CLI như COMPOSE_FILE) | Không phải tệp Compose YAML |
| **services.api.env_file** | Cấp biến runtime cho container | Không phải danh sách YAML dùng để merge |

Tên file **compose.override.yaml** là một cơ chế *convention over configuration*. Các file **compose.dev.yaml**, **compose.prod.yaml** là tài liệu tùy đặt tên; muốn dùng phải nói rõ qua **-f**, **COMPOSE_FILE** hoặc tham chiếu tường minh phù hợp.

### 19. Chẩn đoán tình huống thực tế

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| **docker compose up** thấy cổng 8088 dù base không khai báo | **compose.override.yaml** được auto-nạp | **docker compose config**, xem **ports**, kiểm tra tệp override |
| **-f compose.yaml** không còn APP_MODE=local | **-f** đã vô hiệu cơ chế auto-override | Liệt kê tệp thứ hai bằng **-f compose.override.yaml** nếu muốn |
| Đổi tên override thành **compose.dev.yaml** thì không còn hiệu lực | Tên custom không tự được nhận diện | Dùng **-f compose.yaml -f compose.dev.yaml** |
| Người khác chạy cùng code nhưng khác kết quả | COMPOSE_FILE, .env/shell, cwd, phiên bản plugin hoặc tệp override khác nhau | Ghi nhận **config**, **version**, cwd, nguồn biến và danh sách file |
| CI vô tình bật debug | CI chạy không có **-f**, repo chứa default override | Dùng tập file CI tường minh và kiểm tra config trước deploy |
| Đổi host port bằng override nhưng cả 8080 và 8088 xuất hiện | Hai ports được merge theo identity khác nhau | Không thêm mapping vào base nếu không cần; dùng cơ chế replace/reset có hỗ trợ |
| Environment có cả khóa base và override | Mapping environment được ghép theo key | Đây là hành vi đúng; dùng config để kiểm tra các khóa |
| Service xuất hiện dù không có trong base | Tệp override thêm service mới | Kiểm tra **config --services** và các file đã được chọn |
| **Cannot locate Dockerfile** khi ghép nhiều file | Đường dẫn tương đối được giải quyết theo base file/đường dẫn không như dự kiến | Kiểm tra thứ tự -f và vị trí file đầu tiên |
| **docker compose config** khác container đang chạy | Bạn mới đổi file, chưa chạy up/recreate | Dùng **docker compose up -d** khi muốn áp dụng; phân biệt model với runtime |
| Chạy ở thư mục con nhưng đọc nhầm project | Compose tìm lên các thư mục cha | Dùng cwd chuẩn hoặc -f chỉ rõ file |
| Đặt **COMPOSE_FILE** nhưng override không auto-ghép | CLI đã có danh sách tệp từ môi trường | Đọc COMPOSE_FILE, chỉnh lệnh -f có chủ đích |
| Đổi project name thấy Redis data “biến mất” | Compose tạo/đọc named volume dưới project khác | Xác nhận project name và volume; đừng xóa volume cũ khi chưa kiểm tra |
| Healthcheck API healthy nhưng curl host fail | Base không publish port hoặc override không được nạp | Xem **config ports**, **ps** và bind address của ứng dụng |
| **docker compose down** không dọn mọi service như dự đoán | Dùng tập file/project khác, có orphan hoặc tài nguyên external | Kiểm tra chính xác file set/project trước cleanup |

Quy trình debug ngắn nên theo thứ tự:

1. **Xác định cwd** và repo/project dự định thao tác.
2. **Kiểm tra -f, COMPOSE_FILE** và tên các file mặc định có tồn tại không.
3. **Chạy docker compose config --quiet** để xem model có hợp lệ không.
4. **Chạy docker compose config --services** xem những service nào thật sự tham gia.
5. **Chạy docker compose config** xem giá trị đã merge: ports, environment, build, volumes, depends_on, healthcheck.
6. **So sánh với config được chỉ định tường minh bằng -f** để cô lập tác động của override.
7. **Chỉ sau đó mới up/down**, và kiểm tra runtime với **ps/logs/exec**.

### 20. Bài tập thực hành

**Bài 1 — Dự đoán tệp được nạp.** Trong thư mục có **compose.yaml**, **compose.override.yaml**, **compose.ci.yaml**, người dùng chạy **docker compose config** và không có COMPOSE_FILE. Có những tệp nào được dùng? **Đáp án:** base và default override; CI file không tự được nạp.

**Bài 2 — Chọn tệp duy nhất.** Cùng thư mục đó, chạy **docker compose -f compose.yaml config**. Cổng 8088 ở override có xuất hiện không? **Đáp án:** Không, nếu base không khai báo nó; -f đã chỉ định tập file chỉ gồm base.

**Bài 3 — Ghép có chủ đích.** Viết lệnh để dùng base + CI nhưng không dùng local override. **Đáp án:** **docker compose -f compose.yaml -f compose.ci.yaml config**, rồi dùng cùng tập file khi **up/down**.

**Bài 4 — Dự đoán environment.** Base có **APP_MODE=base**, **CACHE_HOST=cache**; override có **APP_MODE=debug**, **FEATURE_PREVIEW=true**. Sau merge, những biến nào còn? **Đáp án:** APP_MODE=debug, CACHE_HOST=cache, FEATURE_PREVIEW=true.

**Bài 5 — Cổng bị nhân đôi.** Base publish **8080:8000**, override publish **8088:8000**. Vì sao không thể đảm bảo entry 8080 bị xóa? Hãy dùng **docker compose config** chứng minh và đề xuất cách tổ chức base không publish API port.

**Bài 6 — Tự tạo bằng chứng lab.** Chạy ba lệnh **config**, **-f compose.yaml config**, **-f compose.yaml -f compose.override.yaml config**. Ghi lại APP_MODE, OVERRIDE_MARKER, ports, Redis volume và healthcheck trong từng kết quả.

**Bài 7 — Thử cơ chế đặt tên.** Đổi **compose.override.yaml** thành **compose.local.yaml**, chạy config không có -f, rồi gọi với **-f compose.yaml -f compose.local.yaml**. Giải thích sự khác nhau mà không nhầm với trạng thái container đã chạy từ trước.

**Bài 8 — Chẩn đoán COMPOSE_FILE.** Một người không gõ -f nhưng CI vẫn dùng **compose.ci.yaml**. Tại sao có thể xảy ra? Trình bày cách kiểm tra biến COMPOSE_FILE và nguồn .env, rồi dùng -f tường minh để kiểm soát.

**Bài 9 — Đường dẫn tương đối.** Base nằm ở **project/compose.yaml**, file override nằm ở **project/deploy/compose.ci.yaml**, lệnh là **-f compose.yaml -f deploy/compose.ci.yaml**. Khi file CI có **build.context: ./api**, cần hiểu đường dẫn tương đối theo thư mục nào? **Đáp án hướng dẫn:** thường theo thư mục base file/đầu tiên **project/** trong cơ chế merge -f.

**Bài 10 — An toàn môi trường.** Vì sao không nên để port Redis hoặc secret debug trong override mặc định mà CI/production có thể tự nạp? Đề xuất quy ước tệp base, local, ci, prod cùng lệnh áp dụng có chủ đích và kiểm tra config trước deploy.

### 21. Checklist hoàn thành

- [ ] Tôi biết **compose.yaml** là tên tệp mặc định được khuyến nghị.
- [ ] Tôi nhận biết **compose.yml** và tên legacy **docker-compose.yml/yaml**.
- [ ] Tôi hiểu **compose.override.yaml** có thể được tự ghép khi không chỉ định file.
- [ ] Tôi không kỳ vọng **compose.dev.yaml** hoặc **compose.prod.yaml** tự được đọc.
- [ ] Tôi biết **-f compose.yaml** không tự thêm default override.
- [ ] Tôi biết dùng **-f compose.yaml -f compose.override.yaml** để chỉ định merge có chủ đích.
- [ ] Tôi biết **COMPOSE_FILE** có thể thay cơ chế chọn file dù không gõ -f.
- [ ] Tôi phân biệt **-f**, **--env-file**, **.env**, **services.api.env_file**.
- [ ] Tôi biết mapping environment được ghép theo key, file sau ghi đè key trùng.
- [ ] Tôi không giả định mọi danh sách đều bị file sau thay hoàn toàn.
- [ ] Tôi biết **ports** có thể được thêm nhiều mapping qua merge và cần kiểm tra cấu hình cuối.
- [ ] Tôi dùng **docker compose config**, **config --services**, **config --quiet** trước khi up.
- [ ] Tôi chạy được lab API+Redis và quan sát APP_MODE/port từ override.
- [ ] Tôi phân biệt **config hiệu lực hiện tại** với **container đã tạo ở lần gọi trước**.
- [ ] Tôi kiểm soát file set/project name nhất quán trong CI và production.
- [ ] Tôi không dùng **down -v** để sửa lỗi chọn file và không vô ý xóa dữ liệu volume.

Kết thúc lab, khi đang ở thư mục **compose-default-override-lab** với tên tệp override đã được khôi phục:

~~~bash
docker compose down
~~~

Lệnh trên dừng và xóa các container/network do Compose quản lý cho project, **mặc định giữ named volume redis_data**. Nếu bạn đã dùng **-f** hoặc **-p** khác để tạo project test riêng, hãy dùng đúng tập tệp và project name tương ứng khi dọn. **Không thêm -v** chỉ để sửa lỗi ghép cấu hình vì có thể xóa dữ liệu cần giữ.

**Kết quả mong đợi:** Bạn giải thích được vì sao **docker compose** không có **-f** thường nạp cả **compose.yaml** và **compose.override.yaml**, trong khi **-f** hoặc **COMPOSE_FILE** tạo một tập file được chọn tường minh. Bạn cũng biết xác minh merge bằng **docker compose config**, thiết kế override local mà không rò sang CI/production, và tránh sự cố cổng, biến môi trường, network hoặc volume do hiểu sai tệp Compose hiệu lực.
