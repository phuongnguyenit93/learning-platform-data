# Khai báo service

## Chọn image hoặc build làm nguồn tạo container

Một service trong Docker Compose mô tả cách tạo và vận hành một hoặc nhiều container có cùng vai trò: ứng dụng web, API, cơ sở dữ liệu, cache hoặc worker. Để tạo container, Docker Engine cần **image**. Trong tệp Compose, bạn thường chọn **sử dụng image đã có** bằng trường **image** hoặc **tự xây dựng image từ mã nguồn** bằng trường **build**.

Lựa chọn này tác động trực tiếp đến tốc độ khởi chạy, khả năng tái tạo môi trường, cách cập nhật ứng dụng, bảo mật chuỗi cung ứng và quy trình triển khai. Đây là kỹ năng nền tảng của module **DEVOPS_DOCKER_COMPOSE**, nơi người học dùng Compose để vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, secrets và xử lý phụ thuộc nhằm phục vụ phát triển hoặc kiểm thử tích hợp có thể tái tạo.

Bài này tập trung trả lời câu hỏi: **Khi nào nên khai báo image, khi nào dùng build, và khi nào kết hợp cả hai?** Bạn sẽ thực hành cùng một stack gồm **gateway Nginx dùng image có sẵn** và **API Python được build từ Dockerfile**.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích quan hệ **source code → Dockerfile → image → container → service**.
2. Đọc và viết cấu hình **image**, **build.context** và **build.dockerfile** cho một service.
3. Chọn chiến lược phù hợp cho image chính thức, image được phát hành nội bộ và ứng dụng đang phát triển.
4. Hiểu cách Compose xử lý trường hợp **image** và **build** cùng xuất hiện, cùng vai trò của **pull_policy**.
5. Phân biệt lệnh **pull**, **build**, **up**, **up --build** và thời điểm phải build lại khi mã nguồn thay đổi.
6. Chẩn đoán các lỗi thường gặp: image/tag không tồn tại, registry yêu cầu đăng nhập, build context sai, không tìm thấy Dockerfile hoặc image đã build nhưng code vẫn cũ.

### 2. Hiểu chính xác hai nguồn image

~~~mermaid
flowchart TB
    A["services.<name>"] --> B{"Nguồn tạo image?"}
    B -->|"image"| C["Image local hoặc registry"]
    B -->|"build"| D["Build context + Dockerfile"]
    D --> E["Docker build tạo image"]
    C --> F["Docker Engine tạo container"]
    E --> F
    F --> G["Compose quản lý service"]
~~~

**image** và **build** đều dẫn đến kết quả cuối cùng là **một image được Docker Engine sử dụng để tạo container**, nhưng khác nhau ở chỗ image được chuẩn bị trước hay được tạo từ project.

| Tiêu chí | **image** | **build** |
|---|---|---|
| Khai báo ngắn nhất | **image: nginx:stable-alpine** | **build: ./api** |
| Nguồn | Image đã có trong local image store hoặc có thể pull từ registry | Build context và Dockerfile |
| Khi nào phù hợp | PostgreSQL, Redis, Nginx, image ứng dụng đã phát hành | API/worker có mã nguồn riêng, cần tạo image từ source |
| Phụ thuộc tại máy chạy | Docker Engine và quyền truy cập image khi cần pull | Docker Engine, builder, Dockerfile, các tệp trong context và base image |
| Khi thay mã nguồn ứng dụng | Container không tự thay đổi nếu image/tag không đổi | Phải chạy build lại để đưa mã nguồn mới vào image |
| Trong CI/CD | Dễ triển khai image đã được build/kiểm thử và đẩy lên registry | Hữu ích ở bước build/kiểm thử trước khi phát hành |
| Điểm cần kiểm soát | Tag, digest, nguồn registry, xác thực và cập nhật image | Build context, Dockerfile, dependency, cache, secret và kiến trúc đích |

**Ba khái niệm không nên nhầm:**

- **Image** là tập lớp filesystem, metadata và thiết lập cần thiết để tạo container.
- **Container** là một thực thể chạy từ image tại thời điểm tạo; build image mới không tự thay đổi container đang chạy.
- **Service** là cấu hình Compose quản lý container theo một vai trò. Service còn có thể chứa cổng, network, environment, volumes, healthcheck, restart policy và dependency; không chỉ chọn image.

Một service cần có nguồn image hợp lệ. Thông thường đó là **image**, **build** hoặc cả hai khi cần kết hợp xây dựng và gắn tên phát hành. Đừng xem **image** và **build** là hai kiểu container khác nhau.

### 3. Chọn **image** khi đã có artifact đáng tin cậy

Cấu hình ngắn nhất để chạy một Redis độc lập:

~~~yaml
services:
  cache:
    image: redis:7-alpine
~~~

Tên **redis:7-alpine** gồm repository **redis** và tag **7-alpine**. Nếu image phù hợp đã có trên máy và chính sách pull cho phép sử dụng, Compose có thể dùng bản local. Nếu cần lấy từ registry, Docker sẽ tải các lớp image. Khi không ghi registry, tên image chuẩn như **redis** thường được tìm trên Docker Hub theo cấu hình Docker hiện tại.

Ví dụ khác với image ứng dụng đã được đội CI phát hành:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.4.2
    environment:
      APP_ENV: staging
~~~

Đường dẫn **registry.example.com** chỉ là ví dụ, không phải registry công khai có sẵn image để pull. Trong thực tế, bạn phải được cấp quyền truy cập repository đó và image phải thực sự tồn tại.

**Khi nên ưu tiên image:**

- Chạy các thành phần phổ biến đã được đóng gói: database, reverse proxy, cache, message broker.
- Dùng image của ứng dụng đã qua pipeline build, quét bảo mật và kiểm thử để triển khai tới staging/production.
- Muốn nhiều môi trường dùng **cùng artifact đã phát hành**, tránh mỗi máy build từ trạng thái source/dependency khác nhau.
- Muốn giảm yêu cầu về công cụ build và source code trên máy vận hành.

**Lưu ý về phiên bản:** Tag là tên tham chiếu và có thể được nhà phát hành trỏ sang nội dung khác. **latest** không có nghĩa là đã được kiểm thử tương thích với ứng dụng. Với môi trường cần độ tái tạo cao, có thể pin theo digest đã xác minh trong CI (dạng **repository@sha256:...**). Digest chứa mã băm thực tế, không phải chuỗi **...** trong ví dụ này. Pin digest giữ cố định nội dung image được tham chiếu, nhưng bạn vẫn cần quy trình cập nhật khi có bản vá bảo mật.

### 4. Chọn **build** khi bạn sở hữu mã nguồn ứng dụng

Nếu API là mã nguồn của nhóm, bạn có thể yêu cầu Compose build image từ một **Dockerfile**:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Ở đây:

- **context: ./api** chọn thư mục chứa dữ liệu được gửi tới Docker builder.
- **dockerfile: Dockerfile** chọn tệp Dockerfile **tính tương đối từ build context**.
- Nếu không khai báo **dockerfile**, builder thường tìm tệp mặc định **Dockerfile** trong build context.
- Cách viết rút gọn **build: ./api** tương đương với chọn context **./api** và Dockerfile mặc định trong bài lab này.

Với tệp Compose ở thư mục gốc project, **./api** trỏ đến thư mục con **api**. Khi dùng nhiều tệp Compose bằng **-f**, đường dẫn tương đối chịu quy tắc phân giải theo tệp cấu hình cơ sở (thường là tệp đầu tiên được chỉ định), nên cần kiểm tra lại bằng **docker compose config**.

Ví dụ cấu trúc:

~~~text
project/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

**api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

**api/.dockerignore**:

~~~text
__pycache__/
*.pyc
.venv/
.git/
.env
secrets/
~~~

Tệp **.dockerignore** giúp loại bỏ các tệp không cần thiết khỏi build context và tránh vô tình đưa dữ liệu nhạy cảm vào quá trình build. Một điểm quan trọng: **COPY app.py .** chỉ đọc được **app.py nằm bên trong context** đã chọn. Nếu Dockerfile nằm ở **api/** với context **./api**, bạn không thể dùng **COPY ../private.txt ...** để lấy tệp tùy ý ngoài context.

Khi chạy **docker compose build api**, Docker build image theo Dockerfile. Nếu service chỉ có **build** mà không khai báo **image**, Compose thường đặt tên image theo project và tên service (ví dụ **project-api**), dùng cho container của service đó. Tên cụ thể phụ thuộc project name và cấu hình Compose thực tế.

### 5. Bài thực hành: hai service, hai nguồn image

Mục tiêu: chạy một **gateway Nginx** lấy từ image có sẵn và một **API Python** tự build từ source. Khi truy cập **http://127.0.0.1:8080/**, Nginx chuyển request tới API trong network Compose. API phản hồi chuỗi được truyền qua biến môi trường.

#### 5.1. Chuẩn bị thư mục

Bạn cần Docker Engine đang chạy, Docker Compose v2, kết nối mạng ở lần pull/build đầu, trình soạn thảo UTF-8 và cổng **8080** chưa bị ứng dụng khác chiếm.

Tạo cấu trúc:

~~~text
image-build-lab/
├── compose.yaml
├── api/
│   ├── .dockerignore
│   ├── Dockerfile
│   └── app.py
└── nginx/
    └── default.conf
~~~

Toàn bộ lệnh Compose ở những mục tiếp theo chạy từ thư mục **image-build-lab**.

#### 5.2. Tạo API Python tự build

Nội dung **api/app.py**:

~~~python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = b"ok\n"
        elif self.path == "/":
            message = os.environ.get("APP_MESSAGE", "Hello from API")
            body = (message + "\n").encode("utf-8")
        else:
            self.send_error(404, "Not Found")
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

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
__pycache__/
*.pyc
.venv/
.git/
.env
secrets/
~~~

API sử dụng hoàn toàn thư viện chuẩn Python, không cần cài thêm package. Điều này giúp bài lab tập trung vào **cách chọn nguồn image**. Lệnh **EXPOSE 8000** mô tả cổng trong image, không tự publish cổng này ra host.

#### 5.3. Tạo cấu hình reverse proxy cho Nginx

Nội dung **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
    }
}
~~~

Nginx được cấu hình gọi **api:8000**. Tên **api** là tên service được Docker DNS phân giải trong network Compose; không cần cố định IP của container API. Tệp **default.conf** sẽ được **bind mount** vào container Nginx, không cần tự build image Nginx chỉ để thay một tệp cấu hình ở bài này.

#### 5.4. Khai báo hai service trong compose.yaml

~~~yaml
name: image-build-lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_MESSAGE: "Hello from locally built API"
    networks:
      - backend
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

  gateway:
    image: nginx:stable-alpine
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    ports:
      - "127.0.0.1:8080:80"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:
~~~

So sánh hai service:

| Thuộc tính | **api** | **gateway** |
|---|---|---|
| **Nguồn tạo image** | **build** từ **./api/Dockerfile** | **image: nginx:stable-alpine** |
| **Vì sao chọn nguồn này?** | Có mã nguồn API riêng của nhóm cần đóng gói | Dùng server Nginx đã được phát hành |
| **Mã/config thay đổi thế nào?** | Sửa **app.py**, rồi build lại image | Sửa **nginx/default.conf** qua bind mount; tạo lại/reload container tùy thay đổi |
| **Truy cập mạng** | Nghe cổng 8000 trong network **backend** | Gọi **api:8000**, publish cổng 8080 của host |
| **Phụ thuộc khởi động** | Có healthcheck GET **/health** | Chờ **api** đạt **service_healthy** |

Cả hai tham gia network **backend**, vì thế Nginx có thể kết nối API theo tên service. **api** không có **ports** do máy host chỉ cần truy cập gateway; container trong cùng network vẫn có thể gọi cổng **8000** của API. **depends_on** giúp chờ lúc khởi tạo nhưng không thay cơ chế chịu lỗi, retry và khôi phục kết nối khi API gián đoạn ở runtime.

**Lưu ý:** Tag **nginx:stable-alpine** là tag có thể thay đổi theo lần phát hành. Bài lab dùng tag này để đơn giản; môi trường CI/production nên có chính sách pin phiên bản/digest, quét image và kiểm thử sau khi cập nhật.

#### 5.5. Kiểm tra và khởi động

Mở terminal ở thư mục chứa **compose.yaml**, chạy:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose build api
docker compose pull gateway
docker compose up -d
docker compose ps
docker compose images
~~~

Ý nghĩa theo thứ tự:

1. **version** xác nhận có Compose plugin.
2. **config --quiet** kiểm tra YAML và Compose schema; chưa tạo image hoặc container.
3. **config --services** liệt kê **api**, **gateway**.
4. **build api** tạo image local cho API từ Dockerfile.
5. **pull gateway** lấy image Nginx mà service gateway khai báo (có thể bỏ bước tách này vì **up** thường kéo image cần thiết).
6. **up -d** tạo network và container, chạy service ở chế độ nền.
7. **ps** hiển thị trạng thái service/container.
8. **images** hiển thị các image mà container của project đang dùng sau khi đã tạo.

Bạn cũng có thể thực hiện thao tác build và khởi chạy bằng một lệnh:

~~~bash
docker compose up -d --build
~~~

Tùy trạng thái local/registry và chính sách pull, Compose có thể pull image cho **gateway** khi cần. Nếu cổng 8080 còn trống, truy cập API qua Nginx bằng:

~~~bash
curl http://127.0.0.1:8080/
~~~

Trên Windows PowerShell, dùng **curl.exe** nếu **curl** trỏ tới lệnh khác. Kết quả mong đợi:

~~~text
Hello from locally built API
~~~

Kiểm tra trực tiếp từ bên trong container API:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('gateway'))"
~~~

Lệnh này cho thấy tên service **gateway** được phân giải thành địa chỉ mạng nội bộ. Không hardcode địa chỉ IP hiển thị trong cấu hình.

#### 5.6. Thay source để thấy vì sao cần build lại

Đổi giá trị phản hồi mặc định trong **api/app.py**, chẳng hạn **Hello from API** thành **API version 2**, đồng thời tạm xóa **APP_MESSAGE** trong **compose.yaml** để endpoint **/** sử dụng chuỗi mặc định trong code. Sau đó chạy:

~~~bash
docker compose up -d --build
curl http://127.0.0.1:8080/
~~~

Kỳ vọng: nhận **API version 2**. Thay **app.py** mà chỉ **restart** container từ image cũ sẽ không đưa mã nguồn mới vào image, bởi Dockerfile dùng **COPY app.py .** khi build. Nếu bạn chỉ sửa **APP_MESSAGE** trong Compose, một lệnh **docker compose up -d** có thể tạo lại container theo cấu hình mới mà không cần build lại image vì mã nguồn không đổi.

**Mục đích của hai thao tác khác nhau:**

- **Build lại** khi thay đổi Dockerfile, source code hoặc các tệp được đóng gói vào image.
- **Recreate/reconfigure container** khi chỉ thay đổi cấu hình runtime như environment, ports hoặc volume mounts; Compose sẽ phát hiện thay đổi khi chạy **up**, nhưng không tự biến nội dung một bind mount thành layer image mới.

Để kết thúc bài lab:

~~~bash
docker compose down
~~~

Lệnh này xóa container và network thuộc project; image đã pull/build vẫn có thể nằm trong local image store. Trong bài lab không khai báo named volume dữ liệu. Với project khác, **down** mặc định giữ named volume; **down -v** có thể xóa dữ liệu và không nên dùng để khắc phục lỗi image/build một cách tùy tiện.

### 6. Khi khai báo cả **image** và **build** trong một service

Hai trường này có thể tồn tại **đồng thời**. Ví dụ nhóm muốn build ứng dụng từ source và gắn tên image để đẩy lên registry sau khi kiểm thử:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    pull_policy: build
~~~

Vai trò của từng phần:

- **build** mô tả **cách tạo** image.
- **image** mô tả **tên/tag** của image mà service sử dụng, giúp việc lưu, kiểm tra và phát hành artifact thuận tiện hơn.
- **pull_policy: build** yêu cầu Compose build image từ source cho service này thay vì ưu tiên dùng image đã pull. Cần sử dụng phiên bản Compose có hỗ trợ giá trị chính sách đó.

Nếu **image** và **build** cùng có mặt nhưng không đặt **pull_policy**, hành vi lựa chọn giữa pull và build phụ thuộc quy tắc của Compose Build Specification: Compose có thể **thử pull image trước**, rồi build nếu image không tìm được ở registry hoặc local theo điều kiện áp dụng. Vì thế, **không nên mặc định rằng cứ có build là Compose luôn build mới trong mọi lệnh**. Muốn chủ động build lại khi làm bài lab, dùng **docker compose build** hoặc **docker compose up --build**. Trong pipeline, xác định rõ **pull_policy**, phiên bản plugin và chiến lược artifact.

Một workflow thường gặp:

~~~mermaid
flowchart LR
    A["Mã nguồn + Dockerfile"] --> B["CI build và test"]
    B --> C["Gắn tag / digest"]
    C --> D["Đẩy image lên registry"]
    D --> E["Môi trường staging/production dùng image"]
~~~

Trên máy build hoặc trong CI, có thể khai báo cả **build** và **image**. Trên môi trường triển khai, đội vận hành có thể dùng **chỉ image** đã phát hành, ví dụ:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.4.2
~~~

Đoạn trên là ví dụ cấu trúc, không phải lệnh triển khai được ngay nếu registry/tên image không tồn tại. Để push image, cần đăng nhập registry, quyền ghi repository, tên/tag rõ ràng và quy trình kiểm thử/quét bảo mật phù hợp.

### 7. Những tùy chọn build cần hiểu khi mở rộng

Cấu hình **build** có thể chứa nhiều tùy chọn ngoài context và Dockerfile. Đừng thêm hàng loạt thuộc tính khi chưa có nhu cầu; mỗi thuộc tính mới ảnh hưởng tính tái tạo và thời gian build.

| Thuộc tính | Công dụng | Điều cần nhớ |
|---|---|---|
| **build.context** | Xác định tệp gửi đến builder | **COPY** chỉ truy cập tài nguyên nằm trong context; quản lý bằng **.dockerignore** |
| **build.dockerfile** | Chọn Dockerfile khác mặc định | Đường dẫn tương đối được hiểu từ build context |
| **build.args** | Truyền build arguments cho Dockerfile | Không dùng làm nơi chứa mật khẩu/token |
| **build.target** | Chọn stage đích trong Dockerfile nhiều stage | Tên phải khớp **AS <stage>** trong Dockerfile |
| **build.cache_from / cache_to** | Khai báo nguồn/đích build cache | Cần kiểm tra hỗ trợ của builder và phiên bản Compose |
| **build.platforms** | Chọn kiến trúc/nền tảng image đích | Cần builder hỗ trợ kiến trúc tương ứng |
| **build.secrets** | Cấp secret tại thời điểm build khi dùng cơ chế secret mount | Phân biệt secret lúc build với secret được mount khi container chạy |

Ví dụ dùng **args** cho giá trị **không nhạy cảm**:

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        BUILD_LABEL: dev
~~~

Muốn sử dụng **BUILD_LABEL** trong Dockerfile, cần khai báo **ARG BUILD_LABEL** ở phạm vi thích hợp. Build arguments không phải phương thức bảo vệ bí mật; nhiều giá trị có thể lộ qua metadata/cache/lịch sử build hoặc log. Đối với secret thực sự cần khi build, dùng cơ chế **BuildKit secret mounts** hoặc phương án quản lý bí mật tương đương. Biến môi trường runtime phải khai báo dưới **services.api.environment**, không tự động xuất hiện chỉ vì đã có **build.args**.

Ví dụ Dockerfile nhiều stage:

~~~dockerfile
FROM python:3.12-slim AS base
WORKDIR /app
COPY app.py .

FROM base AS development
ENV APP_MODE=development

FROM base AS runtime
ENV APP_MODE=production
CMD ["python", "-u", "app.py"]
~~~

Nếu chọn **target: runtime** thì builder sử dụng stage có tên **runtime**:

~~~yaml
services:
  api:
    build:
      context: ./api
      target: runtime
~~~

Đoạn nhiều stage trên minh họa cấu trúc; muốn chạy ngay cần có **app.py** đúng như bài lab và quyết định cách dùng biến **APP_MODE**. Tính năng nhiều stage giúp tạo image cuối gọn hơn khi một stage build phụ thuộc nặng; không mặc nhiên an toàn hay tối ưu nếu Dockerfile không được thiết kế phù hợp.

### 8. Chọn nguồn image theo từng loại môi trường

| Tình huống | Phương án thường phù hợp | Lý do |
|---|---|---|
| Dùng Redis/PostgreSQL/Nginx có sẵn | **image** với tag/digest được kiểm soát | Không cần tự viết Dockerfile cho sản phẩm đã đóng gói |
| Nhóm đang phát triển API từ source | **build** từ thư mục source | Dễ kiểm tra thay đổi code trong môi trường local |
| CI cần build, test rồi đẩy artifact | **build + image** có chính sách rõ ràng | Build từ source và gắn tên artifact để publish |
| Staging/production dùng artifact đã qua kiểm thử | **image** đã phát hành; ưu tiên digest khi cần cố định | Các máy dùng cùng image, giảm sai khác do rebuild |
| Cần tùy chỉnh image cơ sở bằng package hoặc code mới | **build** với Dockerfile | Kiểm soát rõ nội dung mới được thêm vào image |
| Chỉ đổi file config của image có sẵn | Cân nhắc **image + bind mount/config** trong môi trường phù hợp | Có thể không cần build image chỉ để sửa một tệp runtime |

Không có lựa chọn đúng tuyệt đối cho mọi service. Một stack thường kết hợp cả hai: **api** hoặc **worker** tự build; **database** và **reverse proxy** lấy image đã phát hành. Điểm cốt lõi là nguồn image phải **rõ ràng, kiểm soát được phiên bản và lặp lại được kết quả**.

### 9. Phân biệt lệnh thao tác với image và container

| Lệnh | Tác động chính | Dùng khi |
|---|---|---|
| **docker compose config --quiet** | Kiểm tra cấu hình Compose; không tạo image/container | Trước khi build hoặc chạy |
| **docker compose pull gateway** | Tải image tham chiếu bởi service **gateway** | Cần cập nhật/lấy image có sẵn |
| **docker compose build api** | Build image service **api** từ source | Dockerfile/source thay đổi hoặc cần artifact mới |
| **docker compose build --no-cache api** | Build lại không dùng cache build cho các bước được kiểm soát | Điều tra cache build gây kết quả sai; có thể tốn thời gian |
| **docker compose up -d** | Tạo/khởi chạy/recreate container khi cần | Dùng image đã có và áp dụng cấu hình runtime |
| **docker compose up -d --build** | Chủ động build các service có cấu hình build trước khi chạy | Muốn cập nhật code được COPY vào image |
| **docker compose restart api** | Restart container hiện tại, không rebuild image hay áp dụng mọi thay đổi Compose | Chỉ cần khởi động lại tiến trình với cấu hình container hiện có |
| **docker compose images** | Liệt kê image gắn với container của project đã tạo | Kiểm tra image đang được sử dụng |
| **docker compose down** | Xóa container và network của project | Kết thúc lab, giữ image/volume mặc định |

Một câu hỏi thường gặp: **Sửa app.py xong, chạy restart có đủ không?** Không nếu source được **COPY** vào image lúc build. **restart** chỉ khởi động lại container hiện có; cần build image mới và tạo lại container để dùng nội dung mới. Ngược lại, nếu source đang được bind mount trong môi trường phát triển, việc thấy code mới còn phụ thuộc cơ chế reload của ứng dụng — đó là hành vi runtime, không phải build image.

### 10. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra, xử lý |
|---|---|---|
| **pull access denied** hoặc **repository does not exist** | Sai tên image, registry cần đăng nhập, thiếu quyền | Kiểm tra tên/tag; đăng nhập registry và xác minh quyền truy cập |
| **manifest unknown** | Registry không có tag/digest tương ứng | Kiểm tra danh sách tag/digest hợp lệ; sửa tham chiếu image |
| **no matching manifest for ... platform** | Image không hỗ trợ kiến trúc máy/target | Kiểm tra **platform**, kiến trúc image, builder và tag |
| **failed to read dockerfile** hoặc **Dockerfile not found** | **build.context** hoặc **build.dockerfile** sai đường dẫn | Kiểm tra cấu trúc thư mục và đường dẫn tương đối |
| **COPY failed**, **not found in build context** | Tệp ngoài context, bị **.dockerignore** loại hoặc đường dẫn COPY sai | So cấu hình context, Dockerfile và .dockerignore |
| **unexpected EOF** hoặc lỗi tải image | Lỗi kết nối mạng/registry hoặc tải layer bị gián đoạn | Thử lại sau khi kiểm tra mạng, proxy, quyền registry |
| Container chạy code cũ | Source thay đổi nhưng image/container chưa được làm mới | **docker compose up -d --build api**; kiểm tra image/tag và logs |
| **port is already allocated** | Cổng host 8080 đang bị chiếm | Đổi mapping host thành cổng trống hoặc dừng tiến trình chiếm cổng |
| Gateway không gọi được **api:8000** | API chưa sẵn sàng hoặc khác network/hostname | **docker compose ps**, **logs**, kiểm tra **backend** và service **api** |
| **Additional property build is not allowed** | Đặt **build** sai vị trí hoặc phiên bản công cụ không hiểu cấu trúc | Kiểm tra cấu trúc **services.<service>.build** và **docker compose version** |
| Build có secret bị lộ | Đưa credential vào **ARG**, **ENV**, lệnh **RUN** hoặc context | Loại secret khỏi layer/log/cache; dùng build secret mount và rotate credential khi cần |

Các lỗi này rơi vào ba giai đoạn khác nhau:

1. **Đọc Compose:** **docker compose config --quiet**, kiểm tra khóa, kiểu và đường dẫn.
2. **Pull/build image:** xem thông báo của **docker compose pull** hoặc **docker compose build**, tập trung registry, Dockerfile, context, cache và quyền.
3. **Chạy container:** **docker compose ps**, **docker compose logs**, cổng host, healthcheck và network.

Ví dụ, **config --quiet** thành công không chứng minh image đã tồn tại trên registry hoặc Dockerfile build được. Tương tự, build thành công không đảm bảo container khởi động hay ứng dụng sẵn sàng.

### 11. Kiểm soát chất lượng và khả năng tái tạo

Trong bài lab, **python:3.12-slim** và **nginx:stable-alpine** giúp bắt đầu nhanh. Đối với hệ thống cần tái tạo nghiêm ngặt, cần bổ sung:

- **Pin image nguồn:** xác định phiên bản hoặc digest base image/ứng dụng, theo dõi và cập nhật có kiểm thử.
- **Khóa dependency:** khai báo phiên bản package trong ứng dụng và kiểm soát cách giải dependency; tag base image không tự khóa thư viện của app.
- **Giảm build context:** dùng **.dockerignore** để không gửi repository rộng, file tạm, credential hoặc dữ liệu không liên quan.
- **Không đóng gói secret vào image:** không dùng **COPY** secret, không hardcode password vào Dockerfile/source, không xem **ARG** là cơ chế lưu secret.
- **Phân biệt build-time và runtime:** **build.args** phục vụ quá trình tạo image, **environment** cung cấp cấu hình tiến trình container, **secrets** dùng cơ chế cấp dữ liệu nhạy cảm theo nhu cầu.
- **Kiểm thử đúng artifact:** image được đẩy lên registry phải là image đã qua kiểm thử; chạy lại build không kiểm soát ở môi trường khác có thể tạo artifact khác.
- **Quản lý dữ liệu:** thay image/container không tự bảo vệ được dữ liệu ứng dụng; các service có trạng thái cần volume, backup/restore và quy trình migration độc lập.
- **Quan sát trạng thái chạy:** healthcheck, log, restart policy và timeout giúp xác định lỗi runtime; chúng không sửa được Dockerfile hay image tag sai.

Nếu triển khai trên CI hoặc máy khác, cần cân nhắc phiên bản Compose plugin, Docker builder, quyền registry, kiến trúc CPU và đường dẫn bind mount. Cùng một **compose.yaml** sẽ dễ tái tạo hơn khi nguồn image và đầu vào build được xác định rõ.

### 12. Bài tập thực hành có đáp án kỳ vọng

**Bài A — Phân loại nguồn image.** Với các cấu hình dưới đây, cho biết service nào lấy image có sẵn, service nào build tại máy, service nào vừa build vừa đặt tên image:

~~~yaml
services:
  db:
    image: postgres:16-alpine

  worker:
    build: ./worker

  api:
    image: registry.example.com/team/api:dev
    build:
      context: ./api
    pull_policy: build
~~~

Đáp án: **db** dùng image; **worker** dùng build; **api** có **build** để tạo image và **image** làm tên/tag, với **pull_policy: build** để ưu tiên build theo chính sách được khai báo. Các thư mục **./worker**, **./api** phải thực sự có Dockerfile tương ứng để cấu hình này build được; registry là địa chỉ ví dụ.

**Bài B — Đổi cấu hình từ image sang build.** Một service **api** đang dùng **image: company/api:dev**. Bạn được giao mã nguồn và Dockerfile ở **./api**. Hãy đổi cấu hình để API được build local, rồi mô tả hai lệnh kiểm tra cần thiết. Đáp án mẫu:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Kiểm tra bằng **docker compose config --quiet** và **docker compose build api**; muốn chạy tiếp dùng **docker compose up -d**. Để image build được, Dockerfile và mọi tệp được COPY phải nằm trong context tương ứng.

**Bài C — Tìm lỗi path.** Cấu trúc thư mục là **project/api/Dockerfile**, **project/api/app.py**, nhưng file Compose ghi **build.context: ./src**. Hãy dự đoán lỗi và sửa. Đáp án: nếu **src** không tồn tại hoặc không có tệp Dockerfile phù hợp, build thất bại; sửa thành **context: ./api**, hoặc tổ chức lại Dockerfile/context theo cấu trúc thực tế.

**Bài D — Phân biệt restart và rebuild.** Thực hành với stack **image-build-lab**: sửa **app.py**, dùng **docker compose restart api** và quan sát; sau đó dùng **docker compose up -d --build api**, kiểm tra lại qua gateway. Nếu giá trị **APP_MESSAGE** còn ghi đè phản hồi, xóa hoặc thay nó theo yêu cầu ở mục 5.6. Giải thích vì sao chỉ thao tác thứ hai đưa mã nguồn mới được COPY vào image.

**Bài E — Quyết định theo môi trường.** Bạn có image API đã được pipeline CI kiểm thử và publish dưới digest xác định. Ở môi trường staging, nên chọn **image** hay **build**? Đáp án gợi ý: dùng **image** đã phát hành để tái sử dụng đúng artifact được kiểm thử; chỉ build ở staging nếu quy trình có nhu cầu cụ thể và đã kiểm soát các đầu vào tạo image.

### 13. Checklist tự đánh giá

- [ ] Chỉ ra được trong **compose.yaml** service nào dùng **image**, service nào dùng **build**.
- [ ] Giải thích được Dockerfile nằm ở đâu và **build.context** ảnh hưởng **COPY** như thế nào.
- [ ] Chạy được **docker compose config --quiet**, **build**, **pull**, **up**, **ps**, **images** trên lab.
- [ ] Truy cập **http://127.0.0.1:8080/** và nhận phản hồi đi qua Nginx tới API đã tự build.
- [ ] Sửa mã nguồn API và làm mới image/container bằng lệnh phù hợp.
- [ ] Nêu được vai trò của **image** khi đồng thời khai báo **build**, cùng ảnh hưởng của **pull_policy**.
- [ ] Nhận biết và sửa được lỗi sai tên image, sai Dockerfile/context hoặc ứng dụng chạy code cũ.
- [ ] Giải thích được vì sao cần quản lý tag/digest, build context và thông tin nhạy cảm.

**Kết quả mong đợi:** Bạn có thể chọn nguồn tạo container cho từng service trong một stack Compose với lý do rõ ràng: dùng **image** để tái sử dụng artifact có sẵn, dùng **build** khi cần tạo artifact từ source, hoặc kết hợp cả hai với chính sách pull/build xác định. Đây là nền tảng để xây dựng stack nhiều container có thể tái tạo, kiểm thử và vận hành an toàn hơn.
