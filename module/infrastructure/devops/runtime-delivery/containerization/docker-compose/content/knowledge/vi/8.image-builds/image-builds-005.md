# Xây dựng image

## Kết hợp build với image và hiểu tên image đầu ra

Khi khai báo một service trong Docker Compose, bạn có thể viết **image** để dùng image đã được tạo sẵn, viết **build** để tạo image từ Dockerfile, hoặc đặt **cả image và build** nhằm tự xây dựng image nhưng gắn cho kết quả một tên/tag rõ ràng. Ba cách viết này đều dẫn đến việc Docker Engine sử dụng **image** để tạo container, nhưng khác nhau về nguồn image, chính sách pull/build, cách gắn tên và quy trình phát hành.

Trong module **DEVOPS_DOCKER_COMPOSE**, mục tiêu là dựng và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và dữ liệu bền vững. Việc chọn nguồn image và hiểu tên image đầu ra giúp nhóm có thể dựng lại cùng một stack phát triển hoặc kiểm thử tích hợp, xác định container đang chạy artifact nào, phát hành đúng image lên registry và xử lý lỗi khi mã nguồn đã thay đổi nhưng ứng dụng vẫn chạy phiên bản cũ.

Bài này tập trung vào câu hỏi thực tế: **Nếu một service có cả build và image, Compose build ra image tên gì? Nếu chỉ có build thì tên nào được sinh? Làm sao kiểm soát việc Compose pull hay build, và chứng minh image được container sử dụng?**

### 1. Mục tiêu học tập

Sau bài này, bạn sẽ có thể:

1. Phân biệt **service name**, **image reference**, **tag**, **image ID**, **container ID** và **project name**.
2. Mô tả ba cách khai báo **image**, **build**, **image + build** và cách Compose lựa chọn nguồn.
3. Giải thích quy tắc tên image build đầu ra: tên do **image** chỉ định hoặc tên mặc định theo **project-service**.
4. Dùng **pull_policy: build** khi muốn Compose chủ động build từ source thay vì tìm image cùng tag từ registry.
5. Kiểm tra image/tag thực tế bằng **docker compose images**, **docker image ls** và trạng thái service bằng **docker compose ps**.
6. Hiểu vì sao build lại image chưa đồng nghĩa container đang chạy đã dùng image mới; biết áp dụng **up --build** khi cần.
7. Tránh nhầm tên image local với tên image có thể push/pull từ registry.

### 2. Nắm rõ các đối tượng được đặt tên

~~~mermaid
flowchart TB
    C["compose.yaml: service api"] -->|"build.context"| D["Dockerfile + build context"]
    D --> B["Builder tạo image"]
    I["image: demo-compose-api:dev"] -->|"đặt tên/tag"| B
    B --> IMG["Image: tag + image ID"]
    IMG --> CON["Docker Engine tạo container"]
    C --> CON
    CON --> S["Compose quản lý service api"]
~~~

Các tên sau có vai trò riêng:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Project name** | **image-output-lab** | Phạm vi tài nguyên mà Compose quản lý; ảnh hưởng tên tài nguyên mặc định |
| **Service name** | **api**, **worker** | Khóa dưới **services**; dùng trong lệnh **docker compose build api**, DNS nội bộ và quan hệ phụ thuộc |
| **Image repository** | **demo-compose-api** | Phần tên image, có thể có registry/namespace |
| **Image tag** | **dev** | Nhãn tham chiếu tới một phiên bản image; có thể trỏ lại nội dung khác theo thời gian |
| **Image ID** | Mã định danh dạng **sha256:...** | Định danh nội dung image mà Docker đã tạo/lưu; khác tên và tag |
| **Container ID** | Mã định danh container do Docker tạo | Xác định một container cụ thể được tạo từ image |
| **Container name** | Tên Compose tạo từ project/service/replica | Dùng để nhận diện container, không phải tên image |

**Đừng suy image name từ container name.** Một image có thể tạo nhiều container. Một service có thể tạo lại container mà vẫn dùng cùng image. Ngược lại, một tag như **demo-compose-api:dev** có thể được gán cho image mới sau lần build tiếp theo; container đang chạy từ image cũ không tự biến thành container dùng image mới.

Với Docker Compose v2, khi không khai báo **container_name**, Compose đặt tên container theo thông tin project, service và replica. Bạn không cần tự chỉ định **container_name** để điều khiển tên image; đặt **container_name** thủ công còn hạn chế một số cách scale service.

### 3. Ba cách khai báo nguồn image

#### 3.1. Chỉ dùng **image**

~~~yaml
services:
  cache:
    image: redis:7-alpine
~~~

Compose sử dụng image được tham chiếu là **redis:7-alpine**, từ local image store hoặc registry theo trạng thái hiện tại và chính sách pull. Không có **build** nên Compose không có Dockerfile của riêng service này để tự đóng gói mã nguồn.

Cách này thường phù hợp với database, cache, proxy và image ứng dụng đã được pipeline CI build, kiểm thử và phát hành.

#### 3.2. Chỉ dùng **build**

~~~yaml
services:
  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile
~~~

Compose biết **cách tạo image** nhưng bạn chưa chỉ định tên image. Với Compose v2 hiện đại, image do Compose build thường được tag mặc định theo dạng:

~~~text
<project-name>-<service-name>
~~~

Ví dụ project tên **image-output-lab**, service tên **worker** thì image đầu ra thường được hiển thị là **image-output-lab-worker:latest**. Đây là tên do Compose sinh theo project và service, không phải tên lấy từ **FROM** trong Dockerfile.

Tên mặc định phụ thuộc project name thực tế. Nếu dùng **-p other-lab** hoặc đặt **COMPOSE_PROJECT_NAME** với độ ưu tiên phù hợp, phần project trong tên mặc định có thể thay đổi. Với một số phiên bản/cấu hình khác, cách hiển thị tài nguyên có thể khác; hãy kiểm chứng bằng lệnh CLI trên máy của bạn.

#### 3.3. Kết hợp **image + build**

~~~yaml
services:
  api:
    image: demo-compose-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    pull_policy: build
~~~

Khai báo này thể hiện hai ý khác nhau:

- **build:** chỉ ra **nguồn và cách tạo** image, gồm build context, Dockerfile và tùy chọn build.
- **image:** chỉ ra **tên và tag đích** cho image được build và được service dùng, ở ví dụ này là **demo-compose-api:dev**.
- **pull_policy: build:** yêu cầu Compose build image theo nguồn **build** thay vì ưu tiên sử dụng một image cùng tên có sẵn qua thao tác pull.

Lệnh **docker compose build api** sẽ tạo image và gắn tên **demo-compose-api:dev** cho kết quả. Sau khi build và tạo container, **docker compose images** cho biết image mà container service đang dùng.

**Điểm dễ nhầm:** **image** trong cấu hình **không tự động đẩy image lên registry**. Nó chỉ đặt reference/tag dùng cho image. Muốn push cần registry đích, quyền truy cập và thao tác publish riêng. Với ví dụ **demo-compose-api:dev** không có hostname registry, đừng hiểu đây là một artifact đã được upload.

### 4. Quy tắc tên image đầu ra và yếu tố project name

Có thể tóm tắt quy tắc thường gặp:

| Khai báo service | Tên image dự kiến | Ai quyết định tên? |
|---|---|---|
| **image: redis:7-alpine** | **redis:7-alpine** | Giá trị trường **image** |
| **build: ./api** với project **shop**, service **api** | **shop-api:latest** | Compose tạo tên mặc định theo project-service |
| **image: shop/api:dev** + **build: ./api** | **shop/api:dev** | Giá trị trường **image** |
| **image: registry.example.com/team/api:1.2.0** + **build: ./api** | **registry.example.com/team/api:1.2.0** | Giá trị trường **image**, chứa registry/namespace/tag |
| **build: ./api** với **-p ci-run-42**, service **api** | **ci-run-42-api:latest** | Project name được ghi đè bằng tham số **-p** |

Một project Compose có thể được đặt tên bằng trường top-level **name**, biến **COMPOSE_PROJECT_NAME** hoặc tham số **-p**. Trong các cách này, **-p** khi gọi CLI có độ ưu tiên cao nhất, kế đến là biến môi trường **COMPOSE_PROJECT_NAME**, rồi tên khai báo trong Compose. Khi không có các cách trên, Compose chọn tên theo ngữ cảnh thư mục/tệp cấu hình.

Ví dụ:

~~~yaml
name: image-output-lab

services:
  api:
    image: demo-compose-api:dev
    build: ./app

  worker:
    build: ./app
~~~

Với project name **image-output-lab**:

- Image build của **api** có tag đích **demo-compose-api:dev**.
- Image build của **worker** thường có tag mặc định **image-output-lab-worker:latest**.
- Nếu gọi **docker compose -p alternate-lab build worker**, tên mặc định cho worker theo project mới thường là **alternate-lab-worker:latest**.
- Tag **demo-compose-api:dev** của API vẫn giữ nguyên khi đổi project name vì nó được chỉ định tường minh. Điều này có thể gây va chạm tag nếu nhiều project cùng build tới một tên trên một Docker Engine.

**Khuyến nghị:** Với artifact cần chia sẻ, kiểm soát hoặc publish, đặt **image** tường minh theo quy ước nhóm và phiên bản rõ ràng. Với lab local đơn giản, để Compose tự đặt tên theo project-service là đủ. Không tạo nhiều stack cùng ghi vào một tag như **api:dev** nếu bạn muốn phân biệt chính xác artifact từng stack.

### 5. Vì sao **pull_policy** quan trọng khi kết hợp image và build?

Một cấu hình có cả hai trường nhưng không ghi rõ chính sách:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build:
      context: ./api
~~~

Có thể gây bất ngờ: theo quy tắc của Compose Build Specification, khi không có **pull_policy**, Compose có thể **thử lấy image** được chỉ định trước; nếu image không tìm thấy ở registry hoặc cache thích hợp thì mới build từ source theo quy định áp dụng. Nếu registry có image cùng tag, kết quả của **up** có thể không phải build mới từ source bạn vừa sửa.

Để biểu đạt ý định build local rõ ràng trong lab, dùng:

~~~yaml
services:
  api:
    image: demo-compose-api:dev
    build:
      context: ./api
    pull_policy: build
~~~

Các kiểu chính sách cần phân biệt:

| Cách cấu hình | Ý định chính | Thích hợp |
|---|---|---|
| **pull_policy: build** | Yêu cầu Compose build image từ source | Phát triển local, pipeline xây dựng image |
| **pull_policy: always** | Yêu cầu Compose lấy image từ registry | Môi trường dùng artifact đã phát hành, không cần build lại local |
| **pull_policy: missing** | Sử dụng image local khi có, pull khi thiếu theo chính sách áp dụng | Môi trường muốn tận dụng image đã lưu local |
| Không khai báo **pull_policy** khi có cả **image** và **build** | Dùng hành vi mặc định theo Compose Specification | Chỉ phù hợp khi nhóm đã hiểu/kiểm soát rõ kết quả |

**Phiên bản công cụ:** Tùy chọn **pull_policy** và các giá trị cụ thể được hỗ trợ theo phiên bản Compose. Hãy kiểm tra **docker compose version** và tài liệu đúng phiên bản nếu schema báo trường/giá trị chưa được hỗ trợ. Dùng Compose v2 hiện đại cho các ví dụ dưới đây.

Bạn cũng có thể chủ động yêu cầu build bằng **docker compose build api** hoặc **docker compose up -d --build api**. Đừng dựa vào việc cùng lúc khai báo hai trường để suy ra rằng Compose sẽ luôn build mới ở mọi câu lệnh.

### 6. Bài lab: hai service, hai kiểu tên image đầu ra

Ta tạo một ứng dụng gồm:

- **api:** cung cấp HTTP endpoint, có **image + build + pull_policy: build**, image tên **demo-compose-api:dev**.
- **worker:** gọi API định kỳ, chỉ khai báo **build**, image mặc định có dạng **image-output-lab-worker:latest**.

Hai service dùng **cùng build context** để dễ so sánh, nhưng được build với **build argument** khác nhau. Cách này phục vụ bài học về tên image; với ứng dụng thực tế, nếu API và worker thật sự dùng cùng image, bạn có thể tạo một artifact có tên rồi tái sử dụng image đó cho nhiều service để tránh build trùng lặp.

#### 6.1. Chuẩn bị thư mục và công cụ

Cần Docker Engine, Docker Compose plugin v2, kết nối Internet cho lần tải base image đầu tiên, trình soạn thảo và cổng TCP **8080** của host còn trống.

Kiểm tra:

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
image-output-lab/
├── compose.yaml
└── app/
    ├── .dockerignore
    ├── Dockerfile
    ├── app.py
    └── worker.py
~~~

Chạy tất cả lệnh Compose trong bài **từ thư mục image-output-lab**.

#### 6.2. Viết API và worker bằng thư viện chuẩn Python

Tạo **app/app.py**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status = 200
            payload = {"status": "ok"}
        elif self.path == "/":
            status = 200
            payload = {
                "service": "api",
                "build_label": os.getenv("BUILD_LABEL", "unset"),
                "message": os.getenv("APP_MESSAGE", "hello"),
            }
        else:
            status = 404
            payload = {"error": "not found"}

        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Tạo **app/worker.py**:

~~~python
import os
import time
import urllib.request


while True:
    try:
        with urllib.request.urlopen("http://api:8000/", timeout=3) as response:
            body = response.read().decode("utf-8")
        print(
            f"worker_build_label={os.getenv('BUILD_LABEL')} "
            f"api_response={body}",
            flush=True,
        )
    except Exception as exc:
        print(f"worker_error={exc}", flush=True)
    time.sleep(10)
~~~

API trả lại **BUILD_LABEL** đã được đóng vào image ở lúc build. Worker cũng in **BUILD_LABEL** của chính image mình. Worker dùng hostname **api** để gọi API qua DNS network nội bộ Compose; nó không gọi **localhost:8000** vì localhost của worker trỏ về container worker.

Tạo **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

ARG BUILD_LABEL=local
ENV BUILD_LABEL=$BUILD_LABEL

WORKDIR /app
COPY app.py worker.py ./

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Trong Dockerfile:

- **FROM python:3.12-slim** chọn base image.
- **ARG BUILD_LABEL** nhận giá trị từ **build.args** khi build; giá trị mặc định là **local**.
- **ENV BUILD_LABEL=$BUILD_LABEL** đưa nhãn build vào metadata image và môi trường của container được tạo từ image đó.
- **COPY** đóng gói hai file Python vào image.
- **CMD** là lệnh mặc định cho API; service worker sẽ ghi đè bằng **command** trong Compose.

**Không dùng ARG/ENV để truyền mật khẩu thực.** Build argument và image environment có thể bị quan sát trong metadata, cache, log hoặc khi inspect image/container. Ở đây **BUILD_LABEL** chỉ là nhãn công khai phục vụ quan sát.

Tạo **app/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

Tệp này giúp giảm nội dung gửi đến builder và hạn chế vô tình đưa tệp không liên quan vào image. Build context vẫn là **./app**; Dockerfile chỉ **COPY** được những tài nguyên builder truy cập trong context phù hợp.

#### 6.3. Khai báo Compose với hai cách đặt tên

Tạo **compose.yaml**:

~~~yaml
name: image-output-lab

services:
  api:
    image: demo-compose-api:dev
    build:
      context: ./app
      dockerfile: Dockerfile
      args:
        BUILD_LABEL: "api-v1"
    pull_policy: build
    environment:
      APP_MESSAGE: "Hello from Compose"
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

  worker:
    build:
      context: ./app
      dockerfile: Dockerfile
      args:
        BUILD_LABEL: "worker-v1"
    command: ["python", "-u", "worker.py"]
    depends_on:
      api:
        condition: service_healthy
~~~

Đọc từng quyết định trong cấu hình:

| Service | Khai báo nguồn | Image được dự kiến tạo | Lệnh chạy container |
|---|---|---|---|
| **api** | **image + build**, có **pull_policy: build** | **demo-compose-api:dev** | **CMD** mặc định từ Dockerfile: **python -u app.py** |
| **worker** | Chỉ **build**, không có **image** | **image-output-lab-worker:latest** | **command** ghi đè CMD: **python -u worker.py** |

Hai service được Compose đặt trong default network, nên worker gọi **http://api:8000/** mà không cần publish cổng API cho worker. Trường **ports** của API chỉ phục vụ truy cập từ máy host tới **127.0.0.1:8080**. Healthcheck của API dùng **/health**; worker chờ API **healthy** tại giai đoạn khởi động nhờ **depends_on**.

Phần **environment.APP_MESSAGE** là cấu hình runtime. Khác với **build.args.BUILD_LABEL**, nó được truyền lúc container được tạo và không yêu cầu build image mới nếu chỉ thay đổi nội dung biến này. Bài lab chưa có cơ sở dữ liệu và volume; ở stack có dữ liệu thật, cần quản lý volume, secrets, backup và migration độc lập với thao tác build image.

#### 6.4. Build, chạy và kiểm tra image thực tế

Chạy:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose images
~~~

**Kỳ vọng:**

- **config --quiet** không báo lỗi.
- **config --services** liệt kê **api** và **worker**.
- **up -d --build** build image được khai báo và chạy hai service.
- **ps** cho biết container của API và worker. Sau các chu kỳ healthcheck, API chuyển sang **healthy**.
- **images** hiển thị image mà container của mỗi service đang dùng. Bạn sẽ nhận diện image/tag **demo-compose-api:dev** cho API và image dự kiến **image-output-lab-worker:latest** cho worker.

Kiểm tra thêm local image store:

~~~bash
docker image ls demo-compose-api
docker image ls image-output-lab-worker
~~~

Một trong các lệnh hữu ích nhất sau build là **docker compose images**, vì nó liên hệ **container của project** với image được dùng. **docker image ls** cho thấy các reference trong local image store, kể cả những image hiện không được project chạy.

Gọi API từ máy host:

~~~bash
curl http://127.0.0.1:8080/
~~~

Nếu PowerShell ánh xạ **curl** sang lệnh khác, hãy dùng **curl.exe**. Phản hồi mong đợi:

~~~json
{
  "service": "api",
  "build_label": "api-v1",
  "message": "Hello from Compose"
}
~~~

Quan sát worker:

~~~bash
docker compose logs --tail=20 worker
~~~

Một dòng log sẽ có **worker_build_label=worker-v1** và nội dung **api_response** là JSON API đã trả về. Như vậy ta kiểm tra được **hai image khác tag**, và thấy worker có thể truy cập API bằng tên service.

### 7. Nhận diện image ID và container ID

Đừng chỉ dựa vào tag khi kiểm tra artifact. Tag như **demo-compose-api:dev** là một tên có thể được gắn lại cho image mới. Sau khi build, Docker quản lý image bằng **image ID**; container được tạo từ một image cụ thể và có **container ID** riêng.

Các lệnh quan sát:

~~~bash
docker compose images
docker image inspect demo-compose-api:dev
docker compose ps -q api
docker compose ps -q worker
~~~

- **docker compose images** hiển thị repository/tag/image ID cho image đang được các container của project dùng.
- **docker image inspect** trả metadata image, trong đó có **Id**, các giá trị **Env** và thông tin cấu hình.
- **docker compose ps -q api** trả container ID của service API; đó **không phải** image ID.
- Sau khi tạo lại API từ image mới, container ID có thể thay đổi; tag image vẫn có thể giữ nguyên là **demo-compose-api:dev**.

**Điểm quan trọng:** image ID khác với **registry digest** trong image reference **repository@sha256:...**. Image ID thường xác định image config trong local store, còn digest của registry là tham chiếu nội dung được registry phát hành. Chúng có vai trò khác nhau và không nên xem hai chuỗi này là một.

### 8. Thực hành đổi build argument nhưng giữ nguyên tên image

Đây là thí nghiệm trọng tâm để hiểu tag có thể trỏ tới image mới.

Trong service **api** của **compose.yaml**, đổi:

~~~yaml
args:
  BUILD_LABEL: "api-v1"
~~~

thành:

~~~yaml
args:
  BUILD_LABEL: "api-v2"
~~~

Sau đó:

~~~bash
docker compose config --quiet
docker compose up -d --build api
docker compose images
docker image ls demo-compose-api
curl http://127.0.0.1:8080/
~~~

Kỳ vọng **build_label** trong JSON chuyển sang **api-v2**. **Tên/tag** được khai báo trong Compose vẫn là **demo-compose-api:dev**. Tuy nhiên nội dung cấu hình image thay đổi (vì **ENV BUILD_LABEL** nhận build argument mới), nên kết quả build sẽ là image mới với ID tương ứng. Compose tạo lại container API khi cần để chạy image mới.

**Có hai tầng thay đổi:**

1. **Image đầu ra đổi nội dung:** builder build lại với **BUILD_LABEL=api-v2**, nhưng vẫn gắn tag **demo-compose-api:dev** cho kết quả.
2. **Container phải dùng image mới:** lệnh **up --build** vừa yêu cầu build, vừa cập nhật container của API khi image khác. **docker compose build api** một mình chỉ tạo image, không tự thay container API đang chạy.

Nếu muốn kiểm chứng riêng bước build không thay container:

~~~bash
docker compose ps -q api
docker compose build api
docker compose ps -q api
~~~

Khi không có tiến trình khác thao tác trên project, hai lần **ps -q api** cho cùng ID vì **build** không phải lệnh recreate container. Để đưa image vừa build vào service, chạy:

~~~bash
docker compose up -d api
~~~

**Không dùng docker compose restart api để kỳ vọng nhận image mới.** Restart giữ container hiện tại, nên không áp dụng image mới được build sau khi container đã tạo.

Một điểm thực tế: nếu bạn build lại mà các đầu vào không đổi và builder sử dụng cache, image ID có thể không đổi. Do đó không nên coi mỗi lần gọi **build** là một phiên bản image mới về nội dung.

### 9. Thực hành đổi project name để quan sát tên mặc định

Project name ảnh hưởng tới image do Compose tự đặt tên cho service **chỉ build**. Ví dụ lệnh dưới đây build **worker** dưới tên project khác mà không khởi chạy project đó:

~~~bash
docker compose -p alt-image-lab build worker
docker image ls alt-image-lab-worker
~~~

Kỳ vọng xuất hiện image có repository gần dạng **alt-image-lab-worker**. Bởi worker không khai báo **image**, Compose sinh tên theo project name **alt-image-lab** và service name **worker**. Lệnh **-p** được chỉ định tường minh nên ghi đè **name: image-output-lab** của tệp Compose trong lần gọi đó.

Nếu thực hiện với API:

~~~bash
docker compose -p alt-image-lab build api
docker image ls demo-compose-api
~~~

Tên đích của API **vẫn là demo-compose-api:dev** vì trường **image** đã định nghĩa rõ. Hãy cẩn thận: build từ nhiều project tới **cùng tag tường minh** trên một Docker Engine có thể làm tag đó trỏ tới image được build gần nhất. Đừng dùng các lệnh minh họa này đồng thời với quy trình phát hành thật mà không có quy ước tag độc lập.

**Lưu ý thao tác:** Đổi **-p** tạo một namespace project khác; nếu tiếp tục chạy **up** với project mới, container/network/volume mặc định cũng được đặt tên trong phạm vi project mới, và cổng host có thể bị xung đột với stack cũ. Trong thí nghiệm này chỉ cần **build**, không chạy thêm stack thứ hai.

### 10. Nội suy tên image bằng biến môi trường

Trong quy trình thực tế, tên image thường thay đổi theo nhánh, commit, build number hoặc phiên bản release. Compose có thể nội suy biến môi trường trong trường **image**:

~~~yaml
services:
  api:
    image: "demo-compose-api:${APP_TAG:-dev}"
    build:
      context: ./app
    pull_policy: build
~~~

Nếu shell hoặc tệp **.env** dùng cho Compose cung cấp:

~~~dotenv
APP_TAG=rc-1
~~~

thì tên image hiệu lực thành **demo-compose-api:rc-1**. Kiểm tra bằng:

~~~bash
docker compose config
~~~

**Điểm phân biệt quan trọng:**

- **APP_TAG** trong biểu thức tên image điều khiển **tên/tag của artifact build**.
- **build.args** điều khiển **giá trị chuyển vào Dockerfile khi build**.
- **environment** điều khiển **biến của tiến trình runtime bên trong container**.
- Một biến có trong **.env** không tự xuất hiện trong container nếu service không truyền nó qua **environment** hoặc **env_file**.

Nếu CI phải truyền tag bắt buộc, có thể dùng cú pháp nội suy yêu cầu biến:

~~~yaml
image: "registry.example.com/team/api:${CI_TAG:?CI_TAG is required}"
~~~

Khi **CI_TAG** chưa được đặt hoặc rỗng, Compose sẽ báo lỗi thay vì vô tình đẩy/triển khai một image thiếu tag mong muốn. Tên **registry.example.com** chỉ là địa chỉ minh họa; cần thay bằng registry hợp lệ của tổ chức.

Không đưa thông tin bí mật vào tên/tag image hoặc build arguments. Dùng secret mount lúc build hoặc cơ chế quản lý secrets phù hợp cho dữ liệu nhạy cảm.

### 11. Đặt tên image để publish và triển khai

Một quy trình thường gặp:

~~~mermaid
flowchart LR
    SRC["Source + Dockerfile"] --> B["CI build image"]
    B --> T["Tag bằng phiên bản/commit"]
    T --> TEST["Kiểm thử image"]
    TEST --> PUSH["Push vào registry"]
    PUSH --> DEPLOY["Staging/production pull image đã phát hành"]
~~~

Trong môi trường build/CI, có thể dùng cả **image** và **build** để chỉ định tên artifact phát hành:

~~~yaml
services:
  api:
    image: "registry.example.com/team/orders-api:${CI_TAG:?CI_TAG is required}"
    build:
      context: ./api
    pull_policy: build
~~~

Sau khi build và kiểm thử thành công, đội CI có thể sử dụng **docker compose push api** hoặc lệnh Docker push phù hợp để phát hành image. Việc push yêu cầu registry tồn tại, tài khoản có quyền ghi và Docker đã được xác thực. Chỉ có trường **image** trong Compose không tự thực hiện push.

**Phân biệt hai trường hợp:**

| Cấu hình | Có tên image rõ ràng để push qua Compose? | Hướng vận hành |
|---|---|---|
| **build** không có **image** | Không có reference registry tường minh; lệnh push của Compose có thể bỏ qua service/cảnh báo | Thêm **image** theo quy ước registry nếu muốn phát hành |
| **image + build** trỏ tới registry/team/tag | Có, nếu đã build và có quyền publish | Build, kiểm thử, xác thực registry, push rồi triển khai |
| **image** không có **build** | Tham chiếu artifact đã có | Pull và chạy artifact, không có source để build từ Compose |

Để môi trường staging/production dùng đúng artifact được kiểm thử, một phương án phổ biến là cấu hình triển khai **chỉ có image**, trỏ đến tag release bất biến theo quy trình hoặc digest đã xác minh:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.4.2
~~~

Mẫu trên chỉ minh họa tên image; sẽ không pull thành công nếu registry/repository/tag đó không tồn tại hoặc không có quyền. Thay tag bằng digest có thể tăng mức cố định nội dung image được tham chiếu, nhưng vẫn cần kiểm soát cập nhật bảo mật.

### 12. Những nhầm lẫn phổ biến

| Nhận định dễ nhầm | Điều đúng cần nhớ |
|---|---|
| “Có **build** thì Compose lúc nào cũng build từ source khi **up**.” | Khi có cả **image** và **build**, cần xem **pull_policy** và lệnh đang gọi; không mặc định mọi đường chạy đều build mới. |
| “**image** chỉ dùng cho image tải từ registry.” | **image** cũng có thể là tên/tag đầu ra cho image build local. |
| “Dockerfile quyết định tên image theo dòng FROM.” | **FROM** chỉ chọn base image; tên image build đầu ra do Compose hoặc lệnh build/tag quyết định. |
| “Chỉ có build thì image không có tên.” | Compose v2 thường gắn tên mặc định theo **project-service**. |
| “Đổi project name luôn đổi image name.” | Chỉ rõ với tên Compose tự sinh; tên trong trường **image** vẫn là tên đã khai báo. |
| “Build lại xong container đang chạy tự cập nhật.” | **build** không tự thay container. Cần **up** để service chạy image mới khi phù hợp. |
| “Image tag là image ID cố định.” | Tag có thể được chuyển sang image mới; image ID phản ánh nội dung image. |
| “Đặt image trỏ registry sẽ tự push.” | Push là bước riêng, cần quyền và thao tác rõ ràng. |
| “build.args và environment giống nhau.” | Một cái truyền dữ liệu cho builder/Dockerfile, một cái truyền cấu hình runtime cho container. |
| “Chỉ cần dùng tag latest để luôn có bản đúng.” | Tag có thể di chuyển và không nói lên mức tương thích; cần pin/kiểm thử theo quy trình. |

### 13. Xử lý lỗi liên quan tên image và build

| Dấu hiệu | Nguyên nhân có thể | Bước xử lý |
|---|---|---|
| **pull access denied** hoặc **manifest unknown** | Image/tag không tồn tại, registry thiếu quyền hoặc Compose đang cố pull thay vì build | Kiểm tra **image**, **pull_policy**, quyền registry; dùng **build** rõ ràng nếu ý định là build local |
| Lệnh **docker compose images** không có service mong đợi | Container service chưa được tạo/chạy trong project đang chọn | Xác nhận project name và **docker compose ps**; chạy **up** khi cần |
| Image worker có tên khác tài liệu | Project name thực tế khác, dùng **-p**, **COMPOSE_PROJECT_NAME**, hoặc Compose phiên bản khác | Xem project name đang dùng và **docker image ls** |
| Hai project build cùng tag **demo-compose-api:dev** | Trường **image** tường minh trùng tên, không phân biệt theo project | Đặt tag/repository theo dự án, branch, commit hoặc môi trường |
| Sửa code nhưng HTTP trả code cũ | Chưa build image mới hoặc container chưa được tạo lại từ image mới | **docker compose up -d --build api**; kiểm tra build context và kết quả HTTP |
| **failed to read dockerfile** | Sai **build.context** hoặc **build.dockerfile** | Xác nhận Dockerfile tồn tại đúng đường dẫn tương đối từ context |
| **COPY ... not found** | Tệp ngoài context, đường dẫn COPY sai hoặc bị **.dockerignore** loại | Xem **context**, cấu trúc thư mục, **.dockerignore** |
| **Additional property pull_policy is not allowed** | Plugin Compose cũ, khóa sai cấp hoặc schema không hiểu | Kiểm tra **docker compose version**, đặt **pull_policy** dưới đúng service và cập nhật plugin nếu cần |
| Push thất bại hoặc service không có image để push | Chỉ có **build** hoặc registry chưa đúng/quyền thiếu | Khai báo **image** dạng registry/repository/tag; xác thực quyền ghi |
| Tên tag đúng nhưng image ID khác mong đợi | Tag đã được build lại/pull lại, hoặc đầu vào build thay đổi | Kiểm tra **docker compose images**, **docker image inspect**, quy trình tag/pin |
| Image build thành công nhưng container **unhealthy** | Lỗi runtime, healthcheck hoặc dependency | **docker compose ps**, **docker compose logs**, kiểm tra endpoint và kết nối |

Quy trình điều tra thường hiệu quả:

1. Kiểm tra **docker compose version** và **docker compose config --quiet**.
2. Xem **compose.yaml**: service có **image**, **build** và **pull_policy** nào?
3. Chạy build rõ ràng bằng **docker compose build <service>** nếu cần theo dõi đầu ra builder.
4. Quan sát image/tag bằng **docker image ls** và **docker image inspect**.
5. Chạy **docker compose up -d <service>** hoặc **up -d --build** theo mục tiêu.
6. So kết quả **docker compose images**, **docker compose ps**, log và phản hồi ứng dụng.

Trước khi chia sẻ log build/inspect, cần loại thông tin nhạy cảm nếu có. Không giải quyết lỗi tag bằng cách xóa bừa volume chứa dữ liệu ứng dụng.

### 14. Dữ liệu bền vững, secrets và những thứ image không giải quyết

Image đóng gói filesystem và metadata ở thời điểm build. Nó **không thay thế** các cấu hình runtime quan trọng:

- **Environment:** cấu hình biến của tiến trình container. Thay **environment** thường cần cập nhật/recreate container, không bắt buộc build lại image.
- **Network:** kết nối giữa các service dựa vào tên service và network Compose, độc lập với tên tag của image.
- **Volume:** dữ liệu cần tồn tại qua recreate phải được lưu ở nơi phù hợp. **Build lại image không phải thao tác sao lưu dữ liệu**.
- **Secrets:** password/token nên được cấp qua cơ chế thích hợp ở build-time hoặc runtime, tránh đưa vào image layer, build args hay tag.
- **Healthcheck và depends_on:** hỗ trợ đánh giá độ sẵn sàng và thứ tự khởi tạo; không thay đổi cách đặt tên image.
- **Restart/recreate:** restart container cũ không đưa image mới vào sử dụng; recreate container có thể làm mất dữ liệu nằm trong lớp ghi container cũ, trong khi named volume có vòng đời độc lập.

Kết thúc bài lab:

~~~bash
docker compose down
~~~

Lệnh này xóa container/network của project nhưng thông thường giữ image đã build hoặc pull. Bạn vẫn có thể nhìn thấy **demo-compose-api:dev** và **image-output-lab-worker:latest** qua **docker image ls** sau khi **down**. Nếu muốn dọn image thừa, cần xác định đúng image không còn được sử dụng và áp dụng quy trình dọn dẹp riêng. Không dùng **down -v** để xóa image; cờ này liên quan đến volume và có thể làm mất dữ liệu.

### 15. Bài tập thực hành và tiêu chí hoàn thành

**Bài 1 – Dự đoán tên image.** Với project **inventory** và cấu hình:

~~~yaml
services:
  api:
    image: acme/inventory-api:test
    build: ./api
    pull_policy: build

  worker:
    build: ./worker

  redis:
    image: redis:7-alpine
~~~

Hãy điền tên image dự kiến cho ba service. Đáp án: **api → acme/inventory-api:test**; **worker → inventory-worker:latest** theo cách đặt tên mặc định thông dụng của Compose v2; **redis → redis:7-alpine**. Các thư mục **./api** và **./worker** phải có Dockerfile phù hợp mới build được.

**Bài 2 – Quan sát cùng một tag qua hai lần build.** Chạy lab với **BUILD_LABEL=api-v1**, ghi image ID của API; đổi build argument thành **api-v2**, chạy **docker compose up -d --build api** và ghi image ID lần nữa. Xác nhận response đổi từ **api-v1** sang **api-v2** trong khi tag vẫn là **demo-compose-api:dev**. Giải thích sự khác nhau giữa **image reference** và **image ID**.

**Bài 3 – Thay project name.** Chạy **docker compose -p alt-image-lab build worker** và so tên image worker với lần build bằng project name mặc định. Vì sao tên image API tường minh không thay đổi dù project name khác?

**Bài 4 – Tại sao source mới không xuất hiện?** Một đồng đội sửa **app.py**, chạy **docker compose build api** rồi chỉ chạy **docker compose restart api**. Hãy giải thích vì sao container có thể vẫn chạy image cũ và chọn lệnh áp dụng image mới. Đáp án gợi ý: **docker compose up -d api**, hoặc gộp build và cập nhật bằng **docker compose up -d --build api**.

**Bài 5 – Chọn chiến lược publish.** Nhóm CI muốn push image API vào registry dưới tag gắn với commit. Hãy giải thích vì sao service cần **image** tường minh, tại sao cần quyền registry và cách staging sử dụng cùng artifact sau khi kiểm thử. Trình bày thêm lý do không đưa secret trong **build.args**.

**Bài 6 – Chẩn đoán hành vi pull ngoài ý muốn.** Service có cả **image** và **build** nhưng không có **pull_policy**. Người học chạy **up** và thấy Compose thử pull tag từ registry. Hãy đề xuất sửa để môi trường phát triển build từ source một cách rõ ràng và chỉ ra lệnh kiểm chứng. Đáp án: khai báo **pull_policy: build** trong service (với Compose v2 tương thích), dùng **docker compose up -d --build api** hoặc **docker compose build api**, sau đó xem image và phản hồi ứng dụng.

**Checklist tự đánh giá:**

- [ ] Phân biệt được service name, project name, tag, image ID và container ID.
- [ ] Biết **build** chọn nguồn và **image** có thể là tên của image vừa build.
- [ ] Dự đoán được tên mặc định **project-service** cho build-only service.
- [ ] Giải thích được vai trò của **pull_policy** khi image và build cùng tồn tại.
- [ ] Chạy được lab hai service, kiểm tra image đầu ra và phản hồi API.
- [ ] Thay build argument, áp dụng image mới và chứng minh tag có thể giữ nguyên khi image ID thay đổi.
- [ ] Không nhầm build với up/recreate, và không đưa secret vào image/build arg/tag.
- [ ] Nêu được quy tắc chọn image có tên registry rõ ràng cho CI/CD và image đã phát hành cho môi trường triển khai.

**Kết quả mong đợi:** Bạn có thể kết hợp **build** với **image** để tạo artifact có tên/tag dự đoán được, hiểu tại sao Compose sinh tên **project-service** khi chỉ có **build**, và dùng lệnh CLI để xác minh image nào thực sự được container chạy. Kiến thức này giúp quản lý chính xác việc build, kiểm thử và phát hành từng service trong stack Compose nhiều container có thể tái tạo.
