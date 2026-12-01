# Thiết lập chính sách build hoặc pull theo mục đích sử dụng

## 1. Vì sao Docker Compose cần chính sách lấy image?

Trong một ứng dụng Docker Compose nhiều container, các service có thể nhận image theo những cách khác nhau:

- **Build tại chỗ:** dịch vụ API do nhóm phát triển viết, có Dockerfile và mã nguồn trong repository.
- **Pull từ registry:** PostgreSQL, Redis, Nginx hoặc image ứng dụng đã được pipeline CI build và phát hành.
- **Dùng image đã có trong máy:** môi trường không có Internet, image đã tải trước hoặc image đã được kiểm tra và đưa vào kho cục bộ của Docker Engine.

Nếu không định nghĩa rõ hành vi, hai người dùng cùng một `compose.yaml` có thể chạy các image khác nhau: một người dùng image cũ trong cache, người khác kéo tag mới từ registry; pipeline CI có thể vô tình phụ thuộc image đã tồn tại trên runner; còn việc thay đổi mã nguồn không bảo đảm image đang chạy đã được build lại.

Bài học thuộc chương **Xây dựng image** trong module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là chọn đúng giữa **build, pull và sử dụng image local**, thiết lập `build`, `image` và `pull_policy`, kết hợp lệnh CLI phù hợp để dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo. Các ví dụ còn minh họa tác động của chính sách image lên service, network, volume, biến môi trường, healthcheck, secrets và xử lý sự cố.

> **Nguyên tắc:** image là gói phần mềm; container là bản chạy từ image. Quyết định **build/pull image** khác với quyết định **tạo/chạy lại container**. Muốn chương trình trong container sử dụng image mới, thường phải yêu cầu Compose tạo lại container tương ứng bằng `up`.

## 2. Đọc đúng ba trường: image, build và pull_policy

Ví dụ ba service có ba ý định khác nhau:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: local-api:dev
    pull_policy: build

  db:
    image: postgres:17-alpine
    pull_policy: missing

  tooling:
    image: team-tooling:verified
    pull_policy: never
```

| Trường | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| `image` | Tham chiếu image cần dùng hoặc tên/tag gán cho image sau khi build | Không phải Dockerfile; không tự chứa mã nguồn. |
| `build` | Khai báo build context, Dockerfile và tùy chọn build cho service | Không phải thao tác chạy container. |
| `pull_policy` | Quy tắc khi nào Compose tìm, tải hoặc build image | Không phải chính sách restart của container. |

Trong ví dụ:

1. `api` có source trong `./api`; `pull_policy: build` yêu cầu build image khi triển khai theo chính sách đó và tag kết quả là `local-api:dev`.
2. `db` dùng image có sẵn từ registry; `pull_policy: missing` chỉ yêu cầu tải khi image phù hợp chưa có trong kho image của Engine. Có ngoại lệ với tag `latest` cần chú ý ở phần sau.
3. `tooling` yêu cầu image `team-tooling:verified` đã tồn tại trong image store của Engine; `pull_policy: never` không lấy từ registry. Nếu image không có, thao tác phụ thuộc image sẽ thất bại.

Khóa `build` và `image` được đặt **bên trong mỗi service**. Khóa `pull_policy` cũng thuộc service, không phải một cấu hình top-level tự động áp dụng cho tất cả service.

### Image được lưu ở đâu?

Docker Engine/daemon và builder dùng kho image mà chúng quản lý. Khi dùng Docker context trỏ đến Engine từ xa, image trên laptop không nhất thiết xuất hiện trong image store của Engine từ xa. Vì vậy:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker image ls
```

ba lệnh trên cần được chạy trong **đúng môi trường/context** trước khi kết luận image có hay không. Một image `local-api:dev` tồn tại trên Engine A không tự tồn tại trên Engine B.

## 3. Chính sách pull_policy hoạt động thế nào?

Compose Specification hỗ trợ nhiều giá trị `pull_policy` cho service. Tên và mức hỗ trợ của các giá trị thời gian phụ thuộc phiên bản Docker Compose; hãy kiểm tra `docker compose version` trên máy thực tế.

| Chính sách | Hành vi chủ yếu | Tình huống phù hợp |
|---|---|---|
| `always` | Yêu cầu pull image từ registry mỗi khi chính sách được áp dụng | Muốn thường xuyên kiểm tra tag trên registry; không nên dựa vào tag biến đổi để bảo đảm reproducibility. |
| `missing` hoặc `if_not_present` | Dùng image trong kho local nếu đã có, nếu thiếu thì pull | Phát triển/CI với image dependency được quản lý phiên bản; giảm lượt pull lặp lại. |
| `never` | Không pull; bắt buộc image đã có cục bộ | Môi trường air-gapped hoặc image đã được chuẩn bị/kiểm chứng. |
| `build` | Build image từ cấu hình `build:`; có thể tận dụng cache build | Service phát triển từ source trong repository. |
| `daily` | Pull khi lần kiểm tra trước đã quá chu kỳ khoảng một ngày | Môi trường muốn làm mới theo nhịp ngày, nếu phiên bản Compose hỗ trợ. |
| `weekly` | Pull khi tới chu kỳ khoảng một tuần | Môi trường muốn hạn chế pull theo nhịp tuần. |
| `every_<duration>` | Pull khi quá khoảng thời gian định sẵn, ví dụ `every_12h` | Muốn kiểm soát chu kỳ kiểm tra registry; cần bản Compose hỗ trợ. |

**Chú ý đặc biệt với `latest`:** theo chính sách `missing`, image có tag `latest` là trường hợp ngoại lệ: Compose có thể luôn thử pull dù đã có bản local. Vì vậy, tránh dùng `latest` làm cơ sở để kỳ vọng hoàn toàn không có truy cập registry. Nếu cần reproducibility, dùng tag phiên bản cụ thể hoặc tốt hơn là **digest cố định**.

### 3.1. pull_policy: always

```yaml
services:
  gateway:
    image: nginx:1.27-alpine
    pull_policy: always
```

Khi triển khai, Compose cố gắng liên hệ registry để lấy image theo tag đã khai báo. Nếu registry không truy cập được hoặc thông tin đăng nhập sai, việc pull có thể thất bại, ngay cả khi trên máy có image phù hợp từ trước.

`always` có thể giúp cập nhật phiên bản mới được phát hành dưới cùng một tag, nhưng **không chứng minh các lần chạy có cùng nội dung**. Tag như `1.27-alpine` vẫn có thể được nhà phát hành cập nhật. Nếu hệ thống yêu cầu tái tạo chính xác, nên pin image bằng digest và có quy trình nâng cấp rõ ràng.

### 3.2. pull_policy: missing / if_not_present

```yaml
services:
  cache:
    image: redis:7.4-alpine
    pull_policy: missing
```

Nếu image tương ứng có trong kho của Engine, Compose thường dùng lại, tránh tải từ mạng. Nếu image chưa có, Compose sẽ thử pull. Điều này tiện cho môi trường phát triển, nhưng **không tự phát hiện image mới trên registry** khi tag đã có trong local cache, ngoại trừ hành vi đặc biệt với `latest`.

Chính sách này phù hợp khi bạn biết dependency nào cần nâng cấp bằng thao tác riêng. Với mục tiêu tái tạo chính xác giữa các runner, nên pin digest hoặc quản lý việc preload cùng image.

### 3.3. pull_policy: never

```yaml
services:
  helper:
    image: internal-helper:tested
    pull_policy: never
```

Khi image chưa hiện diện trong local image store của Engine, Compose **không tự tải** và lệnh khởi tạo container sẽ thất bại. Điều đó có thể là chủ đích: một môi trường offline hoặc hệ thống chỉ chạy image đã vượt qua kiểm định nội bộ.

`never` chỉ kiểm soát việc pull, **không xác nhận chữ ký hoặc chất lượng image**, cũng không bảo đảm image local là phiên bản bạn mong đợi nếu tag bị trỏ lại. Cần quy trình chuẩn bị và xác minh image riêng.

### 3.4. pull_policy: build

```yaml
services:
  api:
    build:
      context: ./api
    image: company-api:dev
    pull_policy: build
```

Compose yêu cầu xây dựng image cho service bằng định nghĩa `build`. Image sau build có thể được tag `company-api:dev`. Chính sách `build` không có nghĩa mọi lớp của Dockerfile được build lại từ đầu: Docker/BuildKit vẫn có thể dùng **build cache** nếu điều kiện cho phép.

Nếu mục tiêu là kiểm tra toàn bộ các bước build mà không dùng cache, sử dụng thêm lệnh `docker compose build --no-cache`. Nếu cần kiểm tra base image mới từ registry, dùng `docker compose build --pull` khi build. Hai tùy chọn này giải quyết hai vấn đề **khác nhau**.

### 3.5. daily, weekly và every_<duration>

```yaml
services:
  helper:
    image: alpine:3.21
    pull_policy: every_12h
```

Thời điểm Compose quyết định pull được tính từ thông tin lần pull trước của chính sách. Các giá trị này là chính sách **kiểm tra/tải image khi có lệnh Compose liên quan**, không phải một scheduler tự bật lên và cập nhật container đang chạy sau mỗi 12 giờ.

Muốn ứng dụng đang chạy nhận image mới, vẫn cần lệnh triển khai phù hợp, chẳng hạn `docker compose up -d` để Compose đánh giá có cần thay thế container. Nếu môi trường sử dụng Docker Compose chưa hỗ trợ giá trị chính sách này, kiểm tra lại bằng `docker compose config --quiet` và chọn giá trị đơn giản được hỗ trợ.

## 4. Khi khai báo đồng thời build và image

Đây là chỗ dễ suy luận sai nhất trong phần image builds.

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
```

**`build` không tự bảo đảm Compose sẽ luôn build trước; `image` không tự bảo đảm Compose sẽ luôn pull.** Khi cả `build` và `image` cùng xuất hiện, Compose xét `pull_policy` để quyết định hành vi. Nếu **không khai báo `pull_policy`**, theo Compose Build Specification, Compose có thể **thử pull image trước**, rồi build từ source nếu không tìm thấy image phù hợp ở registry hoặc cache nền tảng.

Vì thế, cách khai báo như trên có thể gây ngạc nhiên: người học sửa code nhưng lần `up` tiếp theo lại dùng image có sẵn. Để ý định rõ ràng, chủ động viết một trong hai dạng sau.

**Dùng source local là chính:**

```yaml
services:
  api:
    build:
      context: ./api
    image: local-api:dev
    pull_policy: build
```

**Dùng image đã được pipeline đóng gói và phát hành:**

```yaml
services:
  api:
    image: registry.example.com/team/api:1.8.2
    pull_policy: always
```

Trong cấu hình thứ hai, không có `build`, nên máy deploy không cần mã nguồn hoặc Dockerfile của API. Đây là mẫu rõ ràng cho một pipeline tách giai đoạn build/push và deploy/pull.

### Quyết định build hay pull theo câu hỏi

```mermaid
flowchart TD
    A["Service cần một image để chạy"]
    B{"Image do chính repo<br/>này build trong môi trường hiện tại?"}
    C["Khai báo build.context<br/>và pull_policy: build"]
    D{"Image đã được phát hành<br/>trên registry đáng tin?"}
    E["Khai báo image: theo tag/digest<br/>và pull_policy phù hợp"]
    F{"Môi trường chỉ cho phép<br/>image preload/offline?"}
    G["Khai báo image:<br/>và pull_policy: never"]
    H["Bổ sung bước build/push<br/>hoặc chuẩn bị image"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Có"| G
    F -->|"Không"| H
```

Không nên để cả build và pull xảy ra theo thói quen mà không hiểu tính ưu tiên. Quy tắc cụ thể có thể thay đổi theo phiên bản Compose và tùy chọn CLI; nên kiểm tra cấu hình cuối cùng bằng `docker compose config` và chạy thử ở môi trường phát triển/CI.

## 5. Các lệnh CLI liên quan và khác biệt của chúng

Docker Compose có các lệnh riêng để build, pull và triển khai; chúng không tương đương.

| Lệnh | Tác dụng chính | Khi nào dùng? |
|---|---|---|
| `docker compose config --quiet` | Kiểm tra và chuẩn hóa cấu hình Compose, không tạo container | Trước build/pull/up. |
| `docker compose build api` | Build image cho service `api` có `build:` | Khi source/Dockerfile thay đổi. |
| `docker compose build --pull api` | Build, đồng thời cố gắng lấy bản mới hơn của base image | Khi cần cập nhật image dùng trong `FROM`. |
| `docker compose build --no-cache api` | Build mà không tái sử dụng cache build | Khi cần kiểm chứng khả năng build mới từ các bước Dockerfile. |
| `docker compose pull db` | Pull image cho service `db` từ registry | Khi cần tải/làm mới dependency rõ ràng. |
| `docker compose pull --ignore-buildable` | Bỏ qua các service có cấu hình build trong thao tác pull | Khi chỉ muốn tải image của các service dùng image có sẵn. |
| `docker compose up -d` | Tạo/chạy stack từ image theo cấu hình, chính sách và trạng thái hiện tại | Triển khai hoặc đồng bộ ứng dụng. |
| `docker compose up -d --build` | Yêu cầu build image trước khi tạo/chạy container | Khi muốn chạy phiên bản source đã chỉnh sửa. |
| `docker compose up -d --no-build` | Không build image trước lúc khởi động | Khi image đã được chuẩn bị qua bước riêng. |
| `docker compose images` | Xem image đang được container thuộc project sử dụng | Kiểm tra image thực tế sau khi triển khai. |

Một số khác biệt quan trọng:

1. **`docker compose build` không tự khởi động container.** Sau build cần dùng `docker compose up -d` để Compose áp dụng image mới cho service.
2. **`docker compose pull` không build Dockerfile và không tự khởi động lại container.** Sau pull, dùng `up` để áp dụng image mới nếu image được cập nhật.
3. **`docker compose up --build` không có nghĩa `--no-cache`.** Build vẫn có thể tái sử dụng cache của BuildKit.
4. **`docker compose build --pull` khác với `pull_policy: always`.** Tùy chọn build hướng tới **base image trong Dockerfile**; chính sách pull của service hướng tới **image của service**.
5. **`--no-build` không phải giải pháp thay thế cho chuẩn bị image**. Nếu service chỉ có `build` hoặc local image cần thiết chưa có, việc bỏ build có thể khiến `up` thất bại.

### Lệnh ưu tiên với mục đích rõ ràng

**Phát triển từ source local:**

```bash
docker compose build api
docker compose up -d api
```

Hoặc gọn hơn:

```bash
docker compose up -d --build api
```

**Tải image database rồi cập nhật stack:**

```bash
docker compose pull db
docker compose up -d db
```

**Kiểm tra build sạch và base image mới:**

```bash
docker compose build --pull --no-cache api
docker compose up -d api
```

Dùng build không cache có thể tốn thời gian/tài nguyên. Trong CI, chỉ bật khi yêu cầu kiểm chứng hoặc khắc phục lỗi cache thực sự cần thiết. Muốn build tái tạo được, phải kiểm soát cả phiên bản dependency, file lock, base image và đầu vào ngoài mạng; chỉ thêm `--no-cache` là chưa đủ.

## 6. Bài thực hành: một service tự build và một service pull từ registry

Ví dụ tạo stack phát triển nhỏ gồm:

- `api`: web server Python thuần thư viện chuẩn, image **build từ source local**.
- `db`: PostgreSQL **pull từ registry** khi image chưa có trong Docker Engine.
- Một named volume cho dữ liệu PostgreSQL, healthcheck cho database và secret file cho mật khẩu local.

Bài thực hành tập trung vào **chính sách image**. API trong ví dụ chỉ trả nội dung HTTP và **chưa truy vấn PostgreSQL**, để các lệnh build/pull có thể kiểm tra độc lập; khi tích hợp thật cần driver DB và logic retry.

### 6.1. Cấu trúc thư mục

```text
image-policy-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── secrets/
    └── db_password.txt
```

Tạo các file trong một thư mục thực hành riêng; không tạo chúng trong thư mục lưu bài học Markdown. File `secrets/db_password.txt` chỉ chứa mật khẩu thử nghiệm và không được commit vào Git.

### 6.2. Tạo image API bằng Dockerfile

Nội dung `api/Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

WORKDIR /app
COPY app.py ./app.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "app.py"]
```

`ARG` là giá trị **build-time**, còn `ENV` được ghi vào image để chương trình đọc lúc runtime. Không đưa mật khẩu, token hoặc khóa bí mật vào `ARG`/`ENV` trong Dockerfile: giá trị có thể bị lộ trong metadata, lịch sử image, logs hoặc cấu hình.

Nội dung `api/app.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        payload = (
            "Docker Compose image policy lab\n"
            f"APP_VERSION={os.getenv('APP_VERSION', 'unset')}\n"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Image Python trong ví dụ có mã nguồn được COPY vào `/app`, chạy dưới UID/GID không phải root, lắng nghe cổng 8000 trong container. Không cần cài thư viện bên ngoài.

### 6.3. Khai báo Compose cho cả hai chính sách

Nội dung `compose.yaml`:

```yaml
name: image-policy-lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      args:
        APP_VERSION: "dev-1"
    image: image-policy-api:dev
    pull_policy: build
    ports:
      - "127.0.0.1:18080:8000"

  db:
    image: postgres:17-alpine
    pull_policy: missing
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Bảng đọc nhanh:

| Khai báo | Tác dụng |
|---|---|
| `services.api.build.context` | Chọn thư mục chứa Dockerfile và source để build API. |
| `services.api.image` | Tag image sau khi build: `image-policy-api:dev`. |
| `services.api.pull_policy: build` | Chủ đích dùng image build từ mã nguồn. |
| `services.db.image` | Chọn image PostgreSQL công khai từ registry mặc định. |
| `services.db.pull_policy: missing` | Chỉ pull khi image tương ứng chưa sẵn có ở Engine, theo quy tắc của chính sách. |
| `services.api.ports` | Publish HTTP API trên loopback host ở cổng 18080. |
| `db_data` | Giữ dữ liệu PostgreSQL khi container bị recreate. |
| `db.healthcheck` | Kiểm tra database phản hồi cơ bản sau khi startup. |
| `db_password` | Cấp mật khẩu database qua file secret cho service `db`. |

Tạo `secrets/db_password.txt` với một dòng mật khẩu giả dùng riêng cho lab:

```text
change-this-local-lab-password
```

Secret dạng file trong Compose **không phải một secret manager có mã hóa**. Hãy tránh commit file lên Git, phân quyền hợp lý và dùng secret manager/giải pháp tương ứng trong triển khai thực tế. Docker image PostgreSQL hỗ trợ biến `POSTGRES_PASSWORD_FILE` ở bước khởi tạo khi dữ liệu mới; thay đổi file này **không tự thay đổi mật khẩu của database đã khởi tạo trong named volume**.

Compose sẽ tự tạo default network cho project. API và DB nằm trong cùng project, nhưng ví dụ HTTP API không cần kết nối DB, vì mục tiêu là quan sát chính sách image.

### 6.4. Chạy theo từng bước và quan sát kết quả

Từ thư mục `image-policy-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
```

Kiểm tra trước khi tác động tới image: Docker Engine đang nhận lệnh là nơi lưu image build và image pull. Sau đó:

```bash
docker compose build api
docker compose pull db
docker compose up -d
docker compose ps
docker compose images
```

Ý nghĩa:

- `build api` đọc `api/Dockerfile`, dùng build context `./api` để tạo image `image-policy-api:dev`.
- `pull db` tải PostgreSQL theo khai báo của service DB.
- `up -d` chạy các service. Với `pull_policy: build`, Compose vẫn có thể thực hiện lại bước build API theo chính sách; build cache giúp tránh làm lại các lớp không đổi.
- `images` giúp quan sát image mà container của project đang sử dụng.

Kiểm tra HTTP API:

```bash
curl http://127.0.0.1:18080/
```

Đầu ra mong đợi:

```text
Docker Compose image policy lab
APP_VERSION=dev-1
```

Nếu dùng PowerShell có alias `curl`, có thể lấy nội dung phản hồi bằng:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/').Content
```

Kiểm tra database:

```bash
docker compose ps
docker compose logs --tail=50 db
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

### 6.5. Thay source hoặc build args để thấy sự khác biệt

Thay trong `compose.yaml`:

```yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_VERSION: "dev-2"
    image: image-policy-api:dev
    pull_policy: build
    ports:
      - "127.0.0.1:18080:8000"
```

Đây là **đoạn thay thế riêng cho phần service API**; giữ nguyên service `db`, `volumes` và `secrets` từ cấu hình ban đầu. Sau đó:

```bash
docker compose up -d --build api
curl http://127.0.0.1:18080/
```

Đầu ra API dự kiến đổi thành `APP_VERSION=dev-2`. Compose build lại image cần thiết và cập nhật container của service khi phát hiện khác biệt về image/cấu hình. Khi chỉ sửa `app.py`, cơ chế tương tự áp dụng; với image có Dockerfile, thay code chưa đồng nghĩa container cũ đang chạy tự thay đổi.

Nếu chỉ chạy `docker compose build api` mà không chạy `up`, container hiện tại có thể vẫn dùng image cũ vì vòng đời container **không tự thay đổi** sau build.

### 6.6. Kiểm tra chính sách never một cách có kiểm soát

Sau khi đã build `image-policy-api:dev` trên đúng Engine, có thể thử một cấu hình override riêng cho bài lab:

```yaml
services:
  api:
    pull_policy: never
```

Dùng tệp override trong thực hành, ví dụ `compose.offline.yaml`, rồi kiểm tra:

```bash
docker compose -f compose.yaml -f compose.offline.yaml config --quiet
```

**Chú ý:** service gốc đang có `build:`. Để minh họa chính sách `never` rõ ràng nhất, nên tạo một service **chỉ có `image`, không có `build`**, hoặc dùng tệp Compose độc lập cho bài test offline. Không ghép `pull_policy: never` với `build:` rồi giả định mọi triển khai có cùng hành vi build.

Ví dụ độc lập minh họa ý định chạy từ image đã có:

```yaml
services:
  offline-check:
    image: image-policy-api:dev
    pull_policy: never
    ports:
      - "127.0.0.1:18081:8000"
```

Nếu image `image-policy-api:dev` chưa có trong kho image của Engine đích, `up` cho service này sẽ không pull và có thể báo lỗi không tìm thấy image. Khi đã chuẩn bị image từ trước, Compose dùng bản local.

### 6.7. Dừng stack và giữ dữ liệu

```bash
docker compose down
```

`down` dừng/xóa container và network của project theo hành vi mặc định, nhưng **không xóa named volume** `db_data` và không dọn image đã build/pull. Muốn xóa dữ liệu database thử nghiệm, chỉ khi đã xác minh đúng Engine/project và chủ ý hủy dữ liệu mới dùng:

```bash
docker compose down -v
```

Vì `-v` có thể xóa named volume và nội dung PostgreSQL, không dùng tùy tiện trên môi trường giữ dữ liệu.

## 7. Chính sách theo tình huống sử dụng

### 7.1. Development: ưu tiên build từ source

Trong môi trường dev, mục tiêu là thấy thay đổi source một cách rõ ràng, dễ debug và hạn chế việc vô tình chạy bản image cũ trên registry:

```yaml
services:
  api:
    build: ./api
    image: my-api:dev
    pull_policy: build

  db:
    image: postgres:17-alpine
    pull_policy: missing
```

Chạy:

```bash
docker compose up -d --build
```

Thực hành này phù hợp khi API được build từ source trong repo và dependency DB được lấy theo tag đã lựa chọn. Nếu dùng bind mount/source watch để phát triển nhanh, cơ chế đồng bộ mã nguồn là **một quyết định riêng**; không nên đồng nhất cập nhật file trong container với build image.

### 7.2. CI kiểm thử tích hợp: đầu vào có thể tái tạo

Một pipeline có thể chọn build API và dùng image DB đã được pin phiên bản:

```yaml
services:
  api:
    build: ./api
    image: local-test-api:ci
    pull_policy: build

  db:
    image: postgres:17-alpine
    pull_policy: missing
```

Luồng thực tế:

```bash
docker compose config --quiet
docker compose build --pull api
docker compose up -d --wait
docker compose ps
```

Lệnh `up -d --wait` đợi các service ở trạng thái running/healthy khi bản Compose hỗ trợ; service không có healthcheck có thể chỉ được kiểm tra trạng thái running. Nó không bảo đảm mọi phép thử nghiệp vụ sẽ thành công. Sau bước khởi động, cần có service test hoặc bước test thích hợp. Bài này tập trung image nên không dựng đầy đủ pipeline test.

Để CI tái tạo đúng hơn:

- Ghim base image và dependency bằng phiên bản/digest hoặc lockfile phù hợp.
- Cân nhắc build image trong một bước riêng, gắn tag không trùng giữa các job hoặc sử dụng digest sau khi xuất bản.
- Không dùng `latest` làm căn cứ duy nhất để xác định chính xác bản build.
- Kiểm tra Docker context/Engine của runner; image cache khác nhau giữa các runner có thể tạo ra hành vi khác.
- Khi nhiều job cùng dùng Engine, đặt project name riêng và tránh xung đột host port, network/volume dùng chung.

### 7.3. Staging/production: triển khai image đã phát hành

Thông thường pipeline build/test một lần, push image đã được kiểm tra lên registry, sau đó máy chạy dịch vụ **pull image đã phát hành**:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.8.2
    pull_policy: always
```

Một quy trình đơn giản:

```bash
docker compose config --quiet
docker compose pull api
docker compose up -d api
docker compose ps
```

`pull_policy: always` là lựa chọn khi muốn luôn kiểm tra registry; vẫn nên **pin digest** (ví dụ định dạng `registry.example.com/team/api@sha256:<digest>` với digest thực) nếu cần biết chính xác nội dung image. Một tag phiên bản có thể bị ghi đè trừ khi registry áp dụng chính sách bất biến.

Nếu image đã được chuẩn bị qua cơ chế phân phối nội bộ và không được phép liên hệ registry lúc chạy, dùng `pull_policy: never` cùng một quy trình xác minh image/digest riêng. Đừng chỉ đổi `always` thành `never` mà bỏ qua khâu chuẩn bị image trên Engine đích.

### 7.4. Offline/air-gapped: image phải có sẵn

Trong môi trường không có Internet, có thể tải/truyền image theo quy trình được phê duyệt rồi yêu cầu Compose không pull:

```yaml
services:
  db:
    image: postgres:17-alpine
    pull_policy: never
```

Môi trường đích phải có image tương ứng trong kho của Docker Engine. Có thể kiểm tra:

```bash
docker image inspect postgres:17-alpine
```

Nếu lệnh báo không tìm thấy image, cần chuẩn bị image (qua registry nội bộ, `docker load` hoặc phương thức quản trị phù hợp) **trước khi chạy Compose**. Chính sách `never` không tự mang image từ máy khác sang.

### Bảng chọn nhanh

| Môi trường/mục tiêu | Gợi ý chính sách | Cơ sở lựa chọn |
|---|---|---|
| API đang phát triển từ source | `build` + `pull_policy: build` | Chủ động build bản mã nguồn hiện tại. |
| Database phụ thuộc trong môi trường dev | `image` + `pull_policy: missing` | Tái dùng image cache; chủ động nâng cấp khi cần. |
| Service phải làm mới image theo registry mỗi lần triển khai | `image` + `pull_policy: always` | Kiểm tra registry mỗi lần; tốt nhất kết hợp tag/digest rõ ràng. |
| Môi trường offline/preload | `image` + `pull_policy: never` | Không truy cập registry, thất bại nếu image chưa được chuẩn bị. |
| Job kiểm tra base image mới | `docker compose build --pull` | Làm mới base image được dùng bởi Dockerfile khi build. |
| Job cần build không dùng cache | `docker compose build --no-cache` | Bỏ qua cache các bước build; không thay thế pin dependency. |
| Deploy image đã qua CI | `image` gắn digest cụ thể | Cùng nội dung image giữa các môi trường. |

## 8. Những chi tiết dễ bị bỏ sót

### 8.1. Tag khác digest

Tag như `my-api:1.8.2` là **tên tham chiếu có thể được registry gắn lại** với nội dung khác. Digest `sha256:...` xác định nội dung manifest/image tương ứng và thích hợp khi muốn cố định artifact. Với image đa kiến trúc, digest của manifest list/index có thể dẫn đến các bản cho kiến trúc khác nhau, nên việc tái tạo runtime còn cần kiểm soát platform và môi trường chạy.

Không đặt một chuỗi digest giả trong cấu hình dùng thật. Lấy digest chính xác từ registry hoặc pipeline phát hành, sau đó kiểm tra image trên Engine đích.

### 8.2. Build cache không phải image cache

| Loại cache | Được dùng ở đâu? | Hệ quả |
|---|---|---|
| **Image store** | Engine lưu image sau pull hoặc build | `pull_policy: missing` có thể dùng image local đã có. |
| **Build cache** | Builder/BuildKit lưu kết quả các bước build | `pull_policy: build` và `docker compose build` vẫn có thể nhanh khi không đổi Dockerfile/source. |
| **Container writable layer** | Mỗi container có lớp dữ liệu ghi riêng | Có thể mất khi container bị xóa/tạo lại nếu chưa lưu vào volume/bind mount. |
| **Named volume** | Docker Engine quản lý dữ liệu ngoài vòng đời container | Dữ liệu có thể tồn tại sau `up` recreate hoặc `down` thông thường. |

Thêm `--no-cache` chỉ điều khiển việc dùng build cache trong thao tác build; không tự xóa database volume. `docker compose down -v` là thao tác khác và có rủi ro mất dữ liệu.

### 8.3. Build từ remote Engine có khác build cục bộ?

Docker Compose CLI đọc `compose.yaml` và chuẩn bị build context theo cấu hình; builder/Engine thực hiện việc build tùy Docker context và builder đang chọn. Vì vậy image sau build có thể nằm ở một Engine/builder khác với nơi người dùng đang kiểm tra bằng lệnh khác, nhất là khi dùng remote builder.

Luôn xác minh:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose build api
docker image ls
```

Nếu cần kiểm tra image có thật ở nơi container sẽ chạy, thực hiện các lệnh quan sát trên **đúng Engine/context**, đồng thời xem builder hoặc cơ chế xuất image đang sử dụng. Đừng giả định source local đồng nghĩa image local, hoặc image đã build ở một context sẽ tự có ở context khác.

### 8.4. Build args không phải secrets

Sai ý tưởng: truyền token vào `build.args` rồi dùng `ARG TOKEN` trong Dockerfile. Thông tin nhạy cảm có thể bị lộ trong metadata/layers/logs/caches. Với Docker BuildKit, khi cần secret trong lúc build, nên cân nhắc BuildKit secret mount qua cấu hình `build.secrets` và `RUN --mount=type=secret` theo khả năng công cụ. Với container runtime, dùng `secrets` hoặc secret manager phù hợp; không tự động cho rằng `.env` là nơi lưu mật khẩu an toàn.

### 8.5. Healthcheck và depends_on không thay thế chính sách image

`pull_policy` quyết định nguồn image; `healthcheck` kiểm tra trạng thái container; `depends_on` điều phối phụ thuộc lúc khởi tạo. Một image kéo thành công không bảo đảm database sẵn sàng; một service healthy không chứng minh image là bản mới nhất. Cần thiết kế riêng các lớp đó và cấu hình retry trong ứng dụng.

## 9. Chẩn đoán các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Sửa code nhưng API vẫn chạy phiên bản cũ | Chưa build image hoặc chưa recreate container; image từ registry đang được ưu tiên | Xem `build`/`pull_policy`, chạy `docker compose build api` rồi `docker compose up -d api`; đối chiếu image đang chạy. |
| `pull_policy: always` báo không thể truy cập registry | DNS/proxy/network/đăng nhập hoặc registry lỗi | Kiểm tra network, quyền truy cập registry, thông tin login và Docker context. |
| `pull_policy: never` báo không tìm thấy image | Image chưa có trên Engine đích | `docker image ls`/`inspect` trong đúng context; chuẩn bị image trước khi chạy. |
| `pull_policy: build` báo thiếu Dockerfile | `build.context` hoặc `dockerfile` sai đường dẫn | `docker compose config`; kiểm tra Dockerfile và build context đã khai báo. |
| `docker compose build` xong nhưng app chưa thay đổi | Container cũ còn chạy | `docker compose up -d` và kiểm tra có recreate hay không. |
| Build nhanh dù dùng `pull_policy: build` | BuildKit tái sử dụng cache | Hành vi bình thường; chỉ dùng `--no-cache` khi thật sự cần. |
| Base image không được cập nhật dù rebuild | Build dùng base image local/cache | `docker compose build --pull` và quy trình kiểm tra base image/digest. |
| Hai máy chạy cùng tag nhưng khác phần mềm | Tag thay đổi hoặc cache ở hai Engine khác nhau | Pin digest, quản lý quá trình phát hành và kiểm tra image ID/digest. |
| `pull` thành công nhưng container vẫn image cũ | Pull không tự khởi động lại service | `docker compose up -d <service>` và xác minh image container. |
| Image chạy được nhưng DB báo unhealthy | Lỗi runtime/healthcheck/config/volume/secrets, không nhất thiết lỗi pull | `docker compose ps`, `logs db`, kiểm tra quyền volume và secret, cấu hình DB. |
| Build trong CI gặp lỗi xác thực nguồn | Không có quyền registry/git hoặc secret build chưa được cấp | Phân biệt auth tải base image/source và runtime secret; không ghi token thẳng vào Dockerfile. |
| Local có image nhưng remote Engine không thấy | Docker context/Engine khác | `docker info`, `docker context show`, kiểm tra image store trên Engine đích. |

### Quy trình điều tra theo lớp

```mermaid
flowchart TD
    A["Service khởi động sai image hoặc thất bại"]
    B["Kiểm tra đúng Docker context/Engine"]
    C["docker compose config:<br/>image, build, pull_policy"]
    D{"Có build: từ source?"}
    E["Kiểm tra Dockerfile/context<br/>build cache/base image"]
    F["Kiểm tra tag/digest, registry,<br/>quyền pull và image local"]
    G["docker compose up -d<br/>để áp dụng image cần dùng"]
    H["docker compose ps/logs/images<br/>kiểm tra runtime, healthcheck"]
    A --> B --> C --> D
    D -->|Có| E --> G
    D -->|Không| F --> G
    G --> H
```

Đừng xóa volume, xóa toàn bộ image hoặc chạy `down -v` chỉ vì thấy source cũ. Trước tiên xác định lỗi nằm ở **chính sách image**, **quá trình build/pull**, **bản image container đang dùng**, hay **ứng dụng runtime**.

## 10. Bài tập tự kiểm tra

### Câu 1 — Có image và build cùng lúc

Cấu hình:

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build: ./api
```

Người học nghĩ rằng có `build` nên mỗi `up` chắc chắn build lại source local. Điều này có đúng không? Cần thêm gì để thể hiện mục tiêu?

**Đáp án:** Chưa đúng. Khi có cả `image` và `build`, Compose xét `pull_policy`; nếu không đặt, có thể thử pull image trước rồi mới build nếu không có image phù hợp. Nếu muốn source local là nguồn chính, khai báo `pull_policy: build` và chủ động chạy `docker compose up --build` khi cần.

### Câu 2 — Không thấy image trên môi trường offline

Cấu hình `image: internal-api:tested` và `pull_policy: never`. Engine đích không có image đó. Khi chạy `docker compose up -d`, Compose có tự pull hoặc build không?

**Đáp án:** Theo chính sách `never`, Compose không tự pull; nếu image không có, việc khởi tạo container thất bại. Cần tải/chuyển image vào Engine đích trước hoặc chọn chính sách khác phù hợp. Nếu muốn build, phải có `build` và quy trình build rõ ràng.

### Câu 3 — Vì sao pull thành công mà server chưa cập nhật?

Bạn chạy `docker compose pull api`, thấy một image mới đã tải nhưng HTTP response của container hiện tại không đổi. Bước nào còn thiếu?

**Đáp án:** `pull` không tự thay container đang chạy. Cần chạy `docker compose up -d api` để Compose áp dụng image mới, rồi quan sát `docker compose ps` và `docker compose images`.

### Câu 4 — Chọn chính sách cho ba service

Một stack gồm API đang code, Redis dùng image có sẵn và công cụ nội bộ bắt buộc đã preload, không được truy cập Internet. Đề xuất `build`/`image`/`pull_policy` cho từng loại.

**Gợi ý đáp án:**

```yaml
services:
  api:
    build: ./api
    image: app-api:dev
    pull_policy: build

  redis:
    image: redis:7.4-alpine
    pull_policy: missing

  offline-tool:
    image: company-tool:verified
    pull_policy: never
```

Cần chắc chắn image `company-tool:verified` đã có trên Engine. Nếu toàn bộ môi trường air-gapped, Redis cũng phải được preload và nên đặt chính sách phù hợp, không trông chờ pull khi thiếu.

### Câu 5 — Cache và dữ liệu

Kỹ sư chạy `docker compose build --no-cache api`. Điều đó có xóa dữ liệu PostgreSQL trong named volume không? Có tự cập nhật container API đang chạy không?

**Đáp án:** Không. `--no-cache` điều khiển build cache. Named volume thuộc vòng đời dữ liệu khác, và build image không tự recreate container. Cần `up` để áp dụng image mới.

### Câu 6 — CI dùng tag mới nhưng runner cũ

Hai runner CI cùng dùng tag `my-api:latest` với `pull_policy: missing`. Có thể kết luận hai runner luôn chạy cùng image không? Cách nào bảo đảm tốt hơn?

**Đáp án:** Không. `latest` có xử lý pull đặc biệt, tag có thể đổi theo thời gian, thời điểm pull khác nhau và registry có thể cập nhật nội dung. Cần phát hành image có digest xác định, giữ nguyên input build và deploy bằng digest đó.

---

## Tài liệu tham khảo

- [Docker Docs — Compose Specification: pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Docs — Compose Build Specification: Using build and image](https://docs.docker.com/reference/compose-file/build/#using-build-and-image)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/)

**Ghi nhớ:** `build` mô tả **cách tạo image từ source**, `image` chỉ ra **artifact sẽ chạy**, còn `pull_policy` xác định **cách Compose lựa chọn nguồn image**. Với development, thường chủ động build; với môi trường triển khai, ưu tiên pull image đã được build/test và pin version/digest; với môi trường offline, yêu cầu image có sẵn. Luôn phân biệt build cache với image store, thao tác pull/build với recreate container, và vòng đời container với dữ liệu trong named volume để stack Docker Compose có thể vận hành ổn định, tái tạo và dễ chẩn đoán.
