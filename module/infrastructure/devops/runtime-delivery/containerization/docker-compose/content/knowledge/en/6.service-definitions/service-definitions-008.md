# Phân biệt tài nguyên được khai báo với hành vi ứng dụng bên trong container

## Mục tiêu và bối cảnh

Trong chương **Khai báo service** của module **DEVOPS_DOCKER_COMPOSE**, người học sử dụng Docker Compose để mô tả một ứng dụng nhiều container: service nào chạy từ image nào, kết nối network ra sao, gắn volume nào, nhận biến môi trường hay secrets gì, phụ thuộc vào service nào và được healthcheck thế nào. Những khai báo này giúp dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo.

Tuy nhiên, có một ranh giới rất quan trọng: **Compose khai báo cách chuẩn bị và vận hành container; chương trình chạy bên trong container quyết định phần lớn hành vi nghiệp vụ của ứng dụng**. Viết `ports: ["8080:80"]` không khiến chương trình tự mở cổng 80. Khai báo `environment: {CACHE_HOST: cache}` không khiến chương trình tự kết nối Redis. Gắn volume vào `/data` không khiến mọi dữ liệu của chương trình tự động được ghi ở `/data`.

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **cấu hình mong muốn** trong Compose YAML và **trạng thái/hành vi thực tế** khi container chạy.
- Phân tích đúng vai trò của `image`, `build`, `command`, `entrypoint`, `ports`, `environment`, `volumes`, `networks`, `depends_on`, `healthcheck`, `restart` và `secrets`.
- Dùng lệnh Compose để kiểm tra lần lượt cấu hình đã được phân tích, container đã tạo, tiến trình đang chạy và kết quả ứng dụng thực sự trả về.
- Thực hành một stack Python HTTP + Redis và cố ý tạo lỗi để nhận diện phần nào thuộc trách nhiệm Compose, phần nào thuộc chương trình.

## 1. Ba lớp cần phân biệt khi đọc `compose.yaml`

Hãy hình dung cùng một ứng dụng qua ba lớp:

~~~mermaid
flowchart TD
    A["Khai báo Compose YAML<br/>image, ports, environment, volumes..."]
    B["Docker Engine tạo tài nguyên<br/>container, network, volume, cấu hình chạy"]
    C["Tiến trình trong container<br/>mở socket, đọc biến, truy cập file, xử lý request"]
    D["Kết quả quan sát được<br/>HTTP response, log, dữ liệu, sức khỏe"]
    A -->|"docker compose up"| B
    B -->|"khởi động entrypoint / command"| C
    C --> D
    E["docker compose config<br/>kiểm tra lớp khai báo"] -.-> A
    F["docker compose ps / inspect<br/>kiểm tra lớp runtime"] -.-> B
    G["logs / exec / HTTP request<br/>kiểm tra ứng dụng"] -.-> C
~~~

1. **Mô hình Compose**: nói Docker cần tạo những tài nguyên nào và truyền cấu hình nào vào container.
2. **Runtime container**: Docker Engine tạo container, network, volume, mount, quy tắc publish port; khởi chạy tiến trình chính từ image theo cấu hình.
3. **Hành vi ứng dụng**: mã nguồn của chương trình quyết định có đọc biến môi trường không, có lắng nghe cổng nào không, có ghi dữ liệu vào volume không, có kết nối được tới service khác không.

Một tệp YAML **hợp lệ** chưa chứng minh một ứng dụng **hoạt động đúng**. `docker compose config` có thể thành công trong khi container vừa khởi động đã thoát, cổng HTTP trả lỗi hoặc ứng dụng không truy cập được database.

## 2. Bảng đối chiếu: khai báo nào thực sự bảo đảm điều gì?

| Khai báo trong Compose | Compose / Docker thực hiện | Không tự bảo đảm |
| --- | --- | --- |
| `image: nginx:alpine` | Dùng image để tạo container | Ứng dụng đã cấu hình phù hợp mọi yêu cầu của bạn |
| `build: .` | Build image theo cấu hình build | Source build thành công trong mọi môi trường, ứng dụng chạy đúng |
| `command:` / `entrypoint:` | Chọn lệnh/tiến trình khởi động | Tiến trình không lỗi, xử lý tín hiệu đúng hoặc sẽ chạy mãi |
| `ports: ["8088:8000"]` | Publish host port 8088 tới container port 8000 | Có chương trình thực sự lắng nghe trên cổng 8000 |
| `expose: ["8000"]` | Công bố metadata về cổng container; không publish ra host | Mở socket hoặc giới hạn quyền truy cập giữa các container |
| `environment:` / `env_file:` | Đưa biến vào môi trường tiến trình trong container | Ứng dụng biết hoặc chịu dùng các biến đó |
| `volumes:` | Mount volume/bind mount vào đường dẫn chỉ định | Ứng dụng ghi dữ liệu đúng vào đường dẫn được mount |
| `networks:` | Kết nối container vào các network đã chọn | Ứng dụng tự thiết lập phiên TCP hoặc giao thức nghiệp vụ |
| `depends_on:` | Điều phối thứ tự tạo/khởi động; có thể chờ trạng thái healthy | Dịch vụ phụ thuộc luôn sẵn sàng trong suốt vòng đời |
| `healthcheck:` | Thực thi phép kiểm tra và ghi nhận trạng thái sức khỏe | Toàn bộ nghiệp vụ hoạt động tốt hoặc container tự được sửa chữa |
| `restart:` | Áp dụng chính sách khởi động lại theo sự kiện được hỗ trợ | Sửa lỗi ứng dụng hoặc tự restart chỉ vì healthcheck unhealthy |
| `secrets:` | Cấp secret đã khai báo cho service qua cơ chế mount được hỗ trợ | Ứng dụng đọc secret, xác thực thành công hoặc secret được mã hóa đầu cuối |

Bảng trên là cách đọc thực tế để tránh đồng nhất “đã khai báo” với “đã sử dụng thành công”.

## 3. Image, build, command và entrypoint: container thật sự chạy gì?

### 3.1. `image` chỉ chọn nền tảng thực thi

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Compose sử dụng image `nginx:alpine` để tạo container. Image thường có filesystem, metadata, chương trình và chỉ dẫn mặc định `ENTRYPOINT`/`CMD`. Compose không tự tạo cấu hình Nginx tùy chỉnh hoặc trang web nghiệp vụ; nếu cần, phải cung cấp đúng file cấu hình, image tùy chỉnh hoặc các tham số mà ứng dụng hỗ trợ.

Tương tự:

~~~yaml
services:
  api:
    image: python:3.12-alpine
~~~

Image Python có trình thông dịch, **không tự chứa API của bạn**. Bạn phải cung cấp mã nguồn và lệnh chạy phù hợp, hoặc build image ứng dụng riêng.

### 3.2. `build` định nghĩa cách tạo image, không thay thế ứng dụng

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
~~~

`build` yêu cầu Compose dùng build context và Dockerfile để tạo image. Build có thể hoàn thành nhưng chương trình vẫn lỗi khi chạy do thiếu biến môi trường, chưa có database, sai cổng lắng nghe hoặc lỗi mã nguồn.

### 3.3. `command` và `entrypoint` điều khiển tiến trình đầu tiên

Ví dụ một tác vụ chỉ in thông tin rồi thoát:

~~~yaml
services:
  job:
    image: alpine:3.21
    command: ["sh", "-c", "echo job-completed"]
~~~

Container `job` có thể chuyển sang trạng thái `exited (0)` ngay sau khi in `job-completed`. Đây là **hành vi bình thường của một tác vụ chạy xong**, không có nghĩa Compose thất bại.

Hai trường cần phân biệt:

- `entrypoint` có thể ghi đè ENTRYPOINT mặc định từ image, xác định chương trình được gọi trước.
- `command` có thể ghi đè CMD mặc định; khi kết hợp với entrypoint, nó thường là các đối số/lệnh được truyền theo cơ chế của image.
- Với lệnh cần shell expansion, pipe hay redirect, hãy gọi shell một cách tường minh, ví dụ `command: ["sh", "-c", "echo hello > /tmp/out"]`. Compose không mặc nhiên diễn giải mọi chuỗi `command` như một lệnh shell.
- Nếu thay `entrypoint`, cần kiểm tra lại image vì việc ghi đè có thể làm mất cơ chế khởi tạo quan trọng của image.

Tiến trình chính có kết thúc, bắt tín hiệu dừng và thoát êm hay không là hành vi của chương trình; `stop_grace_period` chỉ cho thời gian để chương trình xử lý việc dừng.

## 4. `ports` không có chức năng mở cổng bên trong ứng dụng

Xét cấu hình:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "8088:8000"
~~~

Hai con số mang vai trò khác nhau:

~~~text
Trình duyệt trên host: localhost:8088
              |
        Docker publish port
              |
Container api: cổng 8000 <--- Python HTTP server phải thực sự lắng nghe
~~~

- **8088** là cổng công bố trên máy host.
- **8000** là cổng đích **bên trong container**.
- Tiến trình Python phải lắng nghe cổng 8000 và địa chỉ giao diện thích hợp, thường là `0.0.0.0`, để nhận kết nối từ bên ngoài chính container.

Nếu sửa thành:

~~~yaml
ports:
  - "8088:9000"
~~~

nhưng Python vẫn lắng nghe 8000, Compose có thể tạo container và thiết lập publish port thành công; truy cập `localhost:8088` vẫn thất bại do **không có tiến trình phục vụ tại container port 9000**.

Nếu ứng dụng chỉ bind `127.0.0.1` **bên trong container**, nó thường không nhận kết nối được chuyển tới địa chỉ network của container từ host/container khác. Phải chỉnh cấu hình lắng nghe của **ứng dụng**, không thể chỉ sửa `ports` để giải quyết.

### `expose` cũng không khởi chạy máy chủ

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    expose:
      - "8000"
~~~

`expose` là metadata về cổng container; nó không publish ra host, không tự làm chương trình lắng nghe, và cũng không hoạt động như firewall chỉ cho phép đúng một cổng. Các container cùng network Compose có thể truy cập các cổng mà tiến trình thực sự mở dù không khai báo `expose`, tùy cấu hình mạng và ứng dụng.

## 5. Biến môi trường: Compose truyền giá trị, ứng dụng quyết định sử dụng

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_MESSAGE: "Xin chao"
      CACHE_HOST: cache
~~~

Hai biến sẽ xuất hiện trong môi trường container `web`, nhưng Nginx mặc định **không tự thay nội dung trang HTML vì có `APP_MESSAGE`**, cũng không tự kết nối một service tên `cache` chỉ vì nhận `CACHE_HOST`.

Để biến phát huy tác dụng, cần một trong các điều kiện:

- Ứng dụng có logic **đọc** `APP_MESSAGE`, `CACHE_HOST` và sử dụng giá trị.
- Entrypoint hoặc script khởi động chuyển biến thành cấu hình thực tế mà ứng dụng hiểu.
- Công cụ cấu hình/template sinh file từ biến trước khi khởi chạy ứng dụng.

Vì vậy cần đọc tài liệu của từng image/ứng dụng để biết **tên biến được hỗ trợ và ý nghĩa chính xác**.

### Phân biệt nội suy Compose với biến môi trường của container

~~~yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "${HOST_PORT:-8088}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

`${HOST_PORT}` được Compose **nội suy trước khi tạo container**, giúp chọn host port. `HOST_PORT` **không tự xuất hiện trong môi trường container** trừ khi khai báo thêm vào `environment:` hoặc `env_file:`. Ngược lại, `APP_MODE` được đưa vào container bởi trường `environment:`, nhưng Python chỉ dùng nó khi mã nguồn có đọc biến này.

Tệp `.env` thường cung cấp giá trị cho nội suy Compose. `env_file:` ở cấp service là cơ chế **đưa biến vào môi trường container**. Hai cơ chế có thể phối hợp nhưng không đồng nghĩa.

## 6. Volume: dữ liệu bền vững chỉ khi chương trình ghi đúng vị trí

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Compose tạo/gắn named volume `cache_data` tại `/data`. Redis với `--appendonly yes` sử dụng cơ chế AOF để lưu trạng thái xuống đường dẫn dữ liệu, nên có thể giữ dữ liệu khi container được tạo lại **nếu các tệp dữ liệu thật sự nằm trong mount**.

Nếu chương trình lại ghi vào `/tmp/state.json` hoặc một thư mục khác ngoài mount, việc gắn volume vào `/data` **không bảo vệ** dữ liệu đó khi container bị xóa. Tương tự, cấu hình bind mount `./uploads:/uploads` không khiến ứng dụng tự chuyển nơi lưu file upload sang `/uploads`.

| Tình huống | Trạng thái dữ liệu |
| --- | --- |
| `docker compose stop` | Container và volume còn; lớp ghi của container cũng còn |
| `docker compose down` | Container bị gỡ; named volume được giữ theo mặc định |
| `docker compose down -v` | Named/anonymous volume do Compose quản lý có thể bị xóa cùng dữ liệu trong đó |
| Tái tạo container không có volume phù hợp | Dữ liệu trong lớp ghi container cũ không còn |
| Dùng bind mount từ thư mục host | File trong thư mục host không tự bị xóa bởi `down -v` |

Một volume có thể che khuất nội dung đã có trong thư mục image tại điểm mount. Kiểm tra kỹ đường dẫn thực tế, quyền ghi, user chạy tiến trình và cách ứng dụng flush dữ liệu. **“Đã có volume” là điều kiện hạ tầng, không phải chứng nhận backup hoặc bảo đảm dữ liệu đã được lưu.**

## 7. Network và phụ thuộc: có đường kết nối chưa có nghĩa ứng dụng đã giao tiếp

Các service trong một project Compose mặc định thường tham gia network chung. Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
  cache:
    image: redis:7-alpine
~~~

Trên network mặc định, container `web` có thể phân giải hostname `cache` theo tên service. Nhưng Nginx mặc định **không biết cần giao tiếp Redis**; ứng dụng hoặc cấu hình proxy/driver phải chủ động tạo kết nối tới `cache:6379`.

### `depends_on` quyết định thứ tự, không viết logic retry cho ứng dụng

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      cache:
        condition: service_started

  cache:
    image: redis:7-alpine
~~~

`service_started` chỉ yêu cầu `cache` đã được khởi động theo thứ tự do Compose điều phối; điều đó **không chứng minh Redis đã sẵn sàng nhận yêu cầu**.

Một lựa chọn mạnh hơn:

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
~~~

Trong `docker compose up`, Compose chờ healthcheck của `cache` đạt healthy trước khi khởi động service phụ thuộc theo điều kiện này. Nhưng ứng dụng `web` vẫn cần cơ chế retry và xử lý lỗi kết nối, vì Redis có thể mất kết nối **sau khi web đã chạy**.

Và dù `web` có phụ thuộc vào `cache`, Compose không tự truyền dữ liệu, tự gọi API hay tự cấu hình Nginx làm Redis client.

## 8. Healthcheck, trạng thái running và hành vi nghiệp vụ

Một container có thể ở trạng thái `running` vì tiến trình chính chưa thoát, nhưng vẫn không phản hồi HTTP hoặc đang bị lỗi logic.

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
~~~

Healthcheck chạy lệnh Python **bên trong container** để thử yêu cầu HTTP tới loopback container trên cổng 8000. Nếu phép kiểm tra thất bại đủ số lần, Docker ghi trạng thái `unhealthy`.

Phân biệt:

- **Running:** tiến trình chính còn hoạt động.
- **Healthy:** lệnh healthcheck được cấu hình gần đây trả về thành công.
- **Ứng dụng đúng nghiệp vụ:** những chức năng thật sự quan trọng vẫn trả kết quả đúng, cần được kiểm chứng riêng.

Phép kiểm tra `GET /` thành công **không chứng minh** mọi endpoint, database transaction hoặc external API đều ổn. Hơn nữa, trạng thái `unhealthy` **không mặc định làm Compose tự restart container**. Chính sách `restart: unless-stopped` thường phản ứng với việc tiến trình container thoát, không phải với một healthcheck thất bại khi tiến trình vẫn chạy.

## 9. Secrets: có file secret không có nghĩa ứng dụng sẽ đọc

Compose có thể khai báo secret từ một file nguồn, sau đó cấp quyền cho service:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "test -r /run/secrets/api_token && echo secret-file-available"
    secrets:
      - api_token

secrets:
  api_token:
    file: ./api-token.txt
~~~

Trong ví dụ này, trước khi chạy phải có file `api-token.txt` tại đường dẫn được chỉ định. Compose cung cấp file secret cho container dưới `/run/secrets/api_token` theo cấu hình mặc định. Lệnh minh họa chỉ **kiểm tra file có thể đọc** và không in giá trị; một ứng dụng thực tế cần chủ động mở file hoặc được cấu hình trỏ tới đường dẫn đó.

Lưu ý: cơ chế `secrets` của Compose không tự làm image/ứng dụng hiểu bí mật, cũng không bảo đảm file nguồn trên host đã được mã hóa hoặc quản lý vòng đời đúng cách. Không đưa mật khẩu thật vào ví dụ, log hoặc file Compose được commit công khai.

## 10. Lab: một Compose stack nhưng hai trách nhiệm riêng

Thí nghiệm sử dụng HTTP service Python và Redis. Mục đích là quan sát **cùng lúc**:

1. Compose chuyển `APP_MESSAGE` vào container; **mã Python đọc biến này** để tạo phản hồi HTTP.
2. Compose cũng chuyển `CACHE_HOST=cache`; nhưng mã Python **chưa đọc và chưa kết nối Redis**.
3. Compose publish cổng host `8088` đến container `8000`; Python **chủ động lắng nghe** `0.0.0.0:8000`.
4. Compose gắn volume Redis; Redis **chủ động ghi dữ liệu** vào `/data`.
5. Healthcheck và `depends_on` kiểm tra/điều phối khởi động; chúng không thay thế nghiệp vụ ứng dụng.

**Điều kiện:** Docker Engine/Desktop đang chạy, `docker compose version` thành công, có kết nối tới registry để tải image và cổng host 8088 chưa được dùng. Tạo thư mục lab riêng với duy nhất tệp `compose.yaml` sau.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: declared-vs-runtime-lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import os
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                message = os.getenv("APP_MESSAGE", "default-message")
                data = (message + "\n").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    environment:
      APP_MESSAGE: "Xin chao tu Docker Compose"
      CACHE_HOST: cache
    ports:
      - "8088:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

Đây là thí nghiệm tối giản, không yêu cầu Dockerfile. Python chạy mã nhúng qua `command`; Redis dùng image có sẵn và AOF để duy trì dữ liệu. Service `web` không có thư viện Redis client hay đoạn mã gọi Redis, vì vậy **không nên suy đoán nó đã kết nối `cache`** chỉ từ `CACHE_HOST` và `depends_on`.

### Bước 2: Kiểm tra YAML và khởi chạy

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=30 web
~~~

`config --quiet` kiểm tra cú pháp/model Compose và giá trị cần nội suy; `config` cho biết cấu hình cuối cùng. `up -d` tạo/khởi động container và tài nguyên. `ps` hiển thị trạng thái; hai container có thể cần thêm thời gian để đạt healthy.

### Bước 3: Kiểm tra hành vi HTTP và biến môi trường

Trên host, dùng trình duyệt mở `http://localhost:8088/`, hoặc gọi:

~~~bash
curl http://localhost:8088/
~~~

Kết quả kỳ vọng:

~~~text
Xin chao tu Docker Compose
~~~

Đây là kết quả do mã Python **đọc `APP_MESSAGE` và gửi HTTP response**. Trong container, kiểm tra:

~~~bash
docker compose exec web printenv APP_MESSAGE
docker compose exec web printenv CACHE_HOST
~~~

Kết quả tương ứng là `Xin chao tu Docker Compose` và `cache`. Tuy nhiên `CACHE_HOST` vẫn chỉ là một chuỗi trong môi trường; không có kết nối Redis nào được tạo tự động vì biến đó.

### Bước 4: Chứng minh Redis ghi được dữ liệu thật

~~~bash
docker compose exec cache redis-cli PING
docker compose exec cache redis-cli SET lesson_key "du-lieu-redis"
docker compose exec cache redis-cli GET lesson_key
~~~

Dự kiến nhận `PONG`, `OK`, `"du-lieu-redis"`. Redis xử lý lệnh, còn volume chỉ cung cấp đường lưu trữ.

Thử gỡ rồi dựng lại stack:

~~~bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson_key
~~~

Dữ liệu trong named volume `redis_data` vẫn còn theo mặc định sau `down`. Nếu ứng dụng ghi dữ liệu ngoài điểm mount, việc tồn tại volume sẽ không mang lại kết quả như vậy.

### Bước 5: Cố ý tạo lỗi “YAML hợp lệ nhưng ứng dụng không truy cập được”

Trong service `web`, chỉ đổi phần `ports:` thành:

~~~yaml
ports:
  - "8088:9000"
~~~

**Giữ nguyên lệnh Python** đang lắng nghe cổng `8000`, rồi chạy:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
~~~

Cấu hình vẫn có thể hợp lệ và container có thể tiếp tục chạy, nhưng truy cập `http://localhost:8088/` sẽ thất bại vì host port 8088 đã được chuyển tới **container port 9000**, nơi Python không lắng nghe. Thậm chí healthcheck `web` có thể tiếp tục báo healthy vì nó kiểm tra **trực tiếp cổng 8000 bên trong container**.

Đây là ví dụ quan trọng: **YAML hợp lệ + container running + healthcheck healthy vẫn chưa chứng minh cổng host đang hoạt động theo mong muốn**.

Sửa lại thành:

~~~yaml
ports:
  - "8088:8000"
~~~

Sau đó chạy `docker compose up -d` để áp dụng thay đổi và kiểm tra HTTP lần nữa.

### Bước 6: Sửa biến nhưng ứng dụng có thực sự dùng không?

Thay `APP_MESSAGE`:

~~~yaml
environment:
  APP_MESSAGE: "Thong diep moi"
  CACHE_HOST: cache
~~~

Chạy:

~~~bash
docker compose up -d
curl http://localhost:8088/
~~~

Phản hồi chuyển thành `Thong diep moi` vì ứng dụng Python **có đọc** `APP_MESSAGE` khi xử lý request và container được tạo lại để nhận giá trị môi trường mới.

Bây giờ thay riêng `CACHE_HOST` thành `some-other-name`. Compose sẽ đưa giá trị mới vào container sau `up -d`, nhưng phản hồi HTTP **không thay đổi**: mã Python không sử dụng biến `CACHE_HOST` cho chức năng HTTP và cũng không thực hiện truy vấn Redis. Việc khai báo một biến không tự sinh ra hành vi ứng dụng.

### Bước 7: Dọn môi trường thí nghiệm

Khi đã hoàn tất, dùng:

~~~bash
docker compose down
~~~

Lệnh trên giữ named volume. Chỉ khi không cần dữ liệu thử nghiệm và xác nhận đúng project lab:

~~~bash
docker compose down -v
~~~

Lệnh `-v` xóa named volume do project quản lý, nên không sử dụng tùy tiện với database/file cần bảo tồn.

## 11. Quy trình chẩn đoán: kiểm tra từng lớp theo đúng thứ tự

Khi hệ thống không hoạt động như mong đợi, đặt các câu hỏi sau thay vì chỉ xem `compose.yaml`.

| Câu hỏi cần trả lời | Cách kiểm tra | Kết luận có thể rút ra |
| --- | --- | --- |
| Compose đã hiểu file và biến đúng chưa? | `docker compose config` | Model sau khi merge/nội suy; **chưa** kiểm chứng runtime |
| Container service đã được tạo/chạy chưa? | `docker compose ps -a` | Trạng thái `running`, `exited`, `healthy`, cổng publish |
| Tiến trình thực hiện điều gì? | `docker compose logs web` | Log khởi động, request, lỗi ứng dụng nếu được ghi ra stdout/stderr |
| Biến đã vào container chưa? | `docker compose exec web printenv APP_MESSAGE` | Có biến trong môi trường; **chưa** chứng minh mã nguồn đã dùng |
| Cổng có phản hồi bên trong container không? | Healthcheck hoặc lệnh HTTP phù hợp trong container | Tiến trình có phục vụ endpoint nội bộ |
| Cổng host có nhận kết nối không? | `curl http://localhost:8088/` | Có thể truy cập qua publish port từ host |
| Service phụ thuộc có thực sự sẵn sàng không? | `docker compose ps` và healthcheck/log của service đó | Sức khỏe theo phép kiểm tra được cấu hình |
| Dữ liệu có được lưu vào mount không? | Truy vấn ứng dụng trước/sau `down`–`up`, kiểm tra volume | Có lưu bền vững theo đúng đường dẫn/thiết kế |
| Secret có được cấp và ứng dụng đọc chưa? | Kiểm tra file secret tồn tại và log an toàn của ứng dụng | Chỉ xác minh cách cấp; không in giá trị bí mật |

Mỗi câu trả lời giới hạn ở **lớp được kiểm tra**. Ví dụ: có biến trong `printenv` không chứng minh chương trình dùng biến; có Redis healthy không chứng minh API ứng dụng đã dùng Redis thành công.

## 12. Lỗi tư duy thường gặp và cách sửa

### Nhầm 1: “Đã publish port thì ứng dụng phải truy cập được”

**Sai ở chỗ:** publish port chỉ là ánh xạ network. Chương trình phải lắng nghe đúng container port/giao diện, có thể phải chờ khởi tạo xong. Cần xem `command`, log, healthcheck và thử endpoint từ trong container rồi từ host.

### Nhầm 2: “Khai báo `environment` là ứng dụng sẽ có tính năng đó”

**Sai ở chỗ:** biến chỉ là dữ liệu đầu vào. Image/ứng dụng cần hỗ trợ tên biến hoặc mã phải đọc biến. Đối chiếu tài liệu image, code và cấu hình được sinh ra khi startup.

### Nhầm 3: “`depends_on` nghĩa là các service sẽ luôn kết nối ổn định”

**Sai ở chỗ:** `depends_on` điều phối vòng đời, có thể chờ healthy lúc khởi động nhưng không triển khai cơ chế retry, timeout, circuit breaker hay reconnect trong chương trình.

### Nhầm 4: “Container running là API healthy”

**Sai ở chỗ:** tiến trình có thể còn sống nhưng không phục vụ request hoặc trả kết quả sai. Thiết kế healthcheck đúng mức, thêm kiểm thử nghiệp vụ, log và metrics thích hợp.

### Nhầm 5: “Thêm volume là dữ liệu chắc chắn bền vững”

**Sai ở chỗ:** phải gắn đúng đường dẫn chương trình dùng, có quyền ghi và bảo đảm ứng dụng thực sự flush dữ liệu. Cần hiểu `down` khác `down -v` và có sao lưu đối với dữ liệu cần giữ.

### Nhầm 6: “Khai báo secret thì ứng dụng tự xác thực”

**Sai ở chỗ:** secret được cấp dưới dạng file theo cấu hình, còn mã hoặc entrypoint phải đọc và dùng đúng giao thức. Cơ chế Compose không thay thế quản lý bí mật của tổ chức.

### Nhầm 7: “`restart: always` sẽ tự sửa lỗi healthy/unhealthy”

**Sai ở chỗ:** restart policy dựa vào điều kiện vòng đời container mà Docker hỗ trợ; nó không tự sửa logic chương trình và không mặc định restart khi riêng healthcheck chuyển thành unhealthy.

## 13. Bài tập tự kiểm tra

1. **Một service khai báo `ports: ["9000:8080"]` nhưng ứng dụng bên trong lắng nghe 7000. Vì sao không truy cập được `localhost:9000`?**  
   Vì Docker chuyển yêu cầu đến container port 8080, nhưng không có chương trình phục vụ tại đó. Phải sửa port mapping hoặc cổng lắng nghe của ứng dụng.

2. **Compose đã truyền `DATABASE_URL`; vì sao API vẫn dùng database mặc định?**  
   Có thể ứng dụng không đọc biến đó, tên biến không đúng hoặc entrypoint/config ưu tiên nguồn khác. Phải kiểm tra tài liệu và mã nguồn.

3. **Service A có `depends_on` B với `condition: service_healthy`. Có cần logic retry khi A gọi B không?**  
   Có. B có thể mất kết nối sau khi A khởi chạy; healthcheck ban đầu không bảo đảm kết nối dài hạn.

4. **Redis dùng named volume ở `/data` nhưng ứng dụng thực tế ghi vào `/other`. Dữ liệu ở `/other` có được volume đó bảo vệ không?**  
   Không. Cần mount tại đúng đường ghi hoặc điều chỉnh cấu hình ứng dụng.

5. **Container đang `running` và có `APP_MESSAGE` trong `printenv`, nhưng trang HTTP không đổi. Điều gì cần xem?**  
   Mã xử lý HTTP, cách tạo phản hồi, cổng/ngữ cảnh request, cách chương trình nạp cấu hình và việc container đã được tạo lại để nhận biến mới hay chưa.

6. **Muốn biết một service đang hoạt động đúng, có nên dừng kiểm tra ở `docker compose config` không?**  
   Không. Cần theo dõi `ps`, `logs`, healthcheck và kiểm tra request/dữ liệu thực tế.

**Ghi nhớ:** Compose mô tả và thiết lập **điều kiện vận hành**; chính process trong container quyết định cách đọc cấu hình, lắng nghe network, xử lý request, ghi dữ liệu và đáp ứng lỗi. Dựng stack có thể tái tạo phải kiểm tra cả **cấu hình Compose** lẫn **hành vi thật của ứng dụng**.

## Tài liệu tham khảo

- Docker Docs — [Compose file reference — services](https://docs.docker.com/reference/compose-file/services/): các trường `image`, `build`, `command`, `entrypoint`, `ports`, `environment`, `volumes`, `depends_on`, `healthcheck`, `restart`.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): network mặc định, service discovery và cổng host/container.
- Docker Docs — [Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, `env_file`; phân biệt với nội suy biến.
- Docker Docs — [Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) và [storage overview](https://docs.docker.com/engine/storage/): mount và dữ liệu bền vững.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): secret dưới dạng file cho service.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/), [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/) và [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): kiểm tra cấu hình, chạy và gỡ stack.
