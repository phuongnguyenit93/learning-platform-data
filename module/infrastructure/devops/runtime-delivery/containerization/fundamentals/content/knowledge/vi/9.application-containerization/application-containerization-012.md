# Kiểm chứng cùng một image với nhiều bộ cấu hình môi trường

Một ứng dụng thường được triển khai ở nhiều môi trường như development, staging và production. Mỗi môi trường có thể dùng endpoint API, database, mức log, feature flag và thông tin xác thực khác nhau. Để kiểm chứng rằng khác biệt đến từ cấu hình triển khai, nhóm phát triển nên build một image đã xác định rồi chạy chính image đó với từng bộ cấu hình môi trường.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image đóng gói ứng dụng và cách runtime tạo container từ image. Bài học này tập trung vào việc giữ artifact nhất quán giữa các môi trường, cung cấp cấu hình lúc chạy và thiết kế kiểm thử để phát hiện lỗi do cấu hình mà không phải build một image riêng cho từng môi trường.

## 1. Nguyên tắc: một artifact, nhiều cấu hình runtime

Image chứa ứng dụng, runtime và các dependency đã được đóng gói. Khi container khởi động, Docker tạo tiến trình từ image và cung cấp cấu hình runtime như biến môi trường, mount, network, user và giới hạn tài nguyên.

Vì vậy, có thể dùng cùng một image cho nhiều môi trường:

```mermaid
flowchart TD
    A[Source code và build pipeline] --> B[Build một image]
    B --> C[Image được định danh bằng digest]
    C --> D[Development]
    C --> E[Staging]
    C --> F[Production]
    D --> G[dev.env / dev config]
    E --> H[staging.env / staging config]
    F --> I[production config và secrets]
```

Điều cần giữ ổn định là nội dung image được phát hành. Mỗi môi trường có thể cung cấp giá trị cấu hình khác nhau, nhưng không cần build lại image chỉ để thay URL database hoặc mức log.

Ví dụ:

| Thành phần | Development | Staging | Production |
|---|---|---|---|
| Image | `team/api@sha256:...` | Cùng digest | Cùng digest |
| `APP_ENV` | `development` | `staging` | `production` |
| API endpoint | API phát triển | API kiểm thử | API thật |
| Database | DB dev | DB staging | DB production |
| Log level | `debug` | `info` | `warn` hoặc `info` |
| Secret | Credential dev | Credential staging | Secret production |

Nếu mỗi môi trường dùng một image được build từ một nhánh code hoặc Dockerfile khác nhau, kết quả kiểm thử staging không còn chứng minh trực tiếp image được triển khai production có cùng nội dung. Giữ image bất biến giúp tách câu hỏi “artifact có đúng không?” khỏi câu hỏi “cấu hình môi trường có đúng không?”.

## 2. Phân biệt cấu hình build-time và runtime

Dockerfile có các cơ chế phục vụ build và các cơ chế xác định mặc định khi chạy. Cần phân biệt chúng để tránh đưa cấu hình của một môi trường vào artifact.

| Cơ chế | Thời điểm | Ví dụ | Có nên dùng để cấu hình riêng từng môi trường? |
|---|---|---|---|
| `ARG` | Trong quá trình build | `ARG BUILD_VERSION` | Không dùng cho cấu hình runtime; giá trị có thể ảnh hưởng nội dung build |
| `ENV` trong Dockerfile | Giá trị mặc định được lưu trong image | `ENV LOG_LEVEL=info` | Chỉ dùng cho mặc định an toàn, có thể ghi đè |
| `docker run -e` | Khi tạo container | `-e APP_ENV=staging` | Có |
| `docker run --env-file` | Khi tạo container | `--env-file config/staging.env` | Có |
| Bind mount hoặc volume | Khi tạo container | Mount file cấu hình vào `/etc/app` | Có |
| Secret mount | Khi chạy workload theo nền tảng hỗ trợ | Credential được mount thành file | Có, cho dữ liệu nhạy cảm |

Ví dụ Dockerfile đặt mặc định không nhạy cảm:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENV LOG_LEVEL=info
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Image này có mặc định `LOG_LEVEL=info`. Khi chạy ở development, có thể ghi đè thành `debug` bằng `-e LOG_LEVEL=debug`. Giá trị được cung cấp lúc chạy sẽ có hiệu lực trong container đó mà không thay đổi image.

Không dùng `ARG` hoặc `ENV` để nhúng password, access token, private key hay credential vào image. Giá trị build có thể xuất hiện trong metadata, history hoặc các lớp image; cấu hình runtime cũng có thể lộ qua quyền truy cập Docker API hoặc thông tin inspect. Secret cần được quản lý bằng cơ chế phù hợp và chỉ cấp cho workload cần dùng.

## 3. Xác định hợp đồng cấu hình của ứng dụng

Trước khi tạo file cấu hình cho từng môi trường, hãy thống nhất những tham số ứng dụng hỗ trợ. Ví dụ một API service có thể dùng:

| Key | Bắt buộc? | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `APP_ENV` | Có | Tên môi trường đang chạy | `staging` |
| `HTTP_PORT` | Có hoặc có mặc định | Cổng ứng dụng lắng nghe bên trong container | `8080` |
| `LOG_LEVEL` | Có mặc định | Mức log | `info` |
| `API_BASE_URL` | Tùy ứng dụng | Endpoint của dịch vụ phụ thuộc | `https://api.staging.example.test` |
| `DB_HOST` | Nếu dùng database | Hostname database trong network của môi trường | `db-staging` |
| `DB_NAME` | Nếu dùng database | Tên database | `payments_staging` |
| `DB_PASSWORD_FILE` | Nếu dùng database có xác thực | Đường dẫn file chứa password | `/run/secrets/db_password` |
| `FEATURE_NEW_CHECKOUT` | Tùy tính năng | Bật/tắt feature flag | `false` |

Ứng dụng nên kiểm tra cấu hình lúc khởi động và trả lỗi rõ ràng khi thiếu giá trị bắt buộc, sai định dạng hoặc không tương thích. Ví dụ, `HTTP_PORT` phải là số trong phạm vi hợp lệ; `APP_ENV` phải thuộc tập môi trường được hỗ trợ; URL cần đúng scheme và hostname.

Không nên âm thầm dùng endpoint production làm giá trị mặc định khi thiếu `API_BASE_URL`. Với tham số bắt buộc, fail fast giúp phát hiện lỗi cấu hình ngay khi container khởi động thay vì gửi request đến nhầm dịch vụ.

### 3.1. Quy định thứ tự ưu tiên cấu hình

Ứng dụng có thể đọc cấu hình từ nhiều nguồn: giá trị mặc định trong code, file cấu hình, environment variables, command-line arguments hoặc secret file. Hãy xác định thứ tự ưu tiên một cách rõ ràng và nhất quán.

Ví dụ một quy ước có thể là:

1. Giá trị mặc định an toàn của ứng dụng.
2. File cấu hình được mount vào container.
3. Environment variables ghi đè các giá trị trong file.
4. Command-line arguments ghi đè cuối cùng nếu ứng dụng quy định như vậy.

Đây là quy ước ở cấp ứng dụng, không phải quy tắc tự động áp dụng cho mọi framework. Hãy ghi rõ trong tài liệu vận hành và kiểm thử các trường hợp có nhiều nguồn cùng khai báo một key.

Ở phía Docker CLI, giá trị truyền bằng `-e` có thể ghi đè giá trị cùng tên từ `--env-file`; giá trị runtime cũng ghi đè mặc định `ENV` trong image. Với Docker Compose, thứ tự ưu tiên còn phụ thuộc các trường `environment`, `env_file`, file `.env` dùng cho interpolation và các tùy chọn CLI. Không nên suy luận thứ tự Compose từ quy tắc của `docker run`.

## 4. Tạo bộ cấu hình riêng cho từng môi trường

Có thể quản lý các file cấu hình không chứa secret trong repository hoặc hệ thống cấu hình được kiểm soát:

```text
deploy/
└── config/
    ├── development.env
    ├── staging.env
    └── production.env
```

Ví dụ `development.env`:

```dotenv
APP_ENV=development
HTTP_PORT=8080
LOG_LEVEL=debug
API_BASE_URL=https://api-dev.example.test
DB_HOST=db-dev
DB_NAME=payments_dev
FEATURE_NEW_CHECKOUT=true
```

Ví dụ `staging.env`:

```dotenv
APP_ENV=staging
HTTP_PORT=8080
LOG_LEVEL=info
API_BASE_URL=https://api-staging.example.test
DB_HOST=db-staging
DB_NAME=payments_staging
FEATURE_NEW_CHECKOUT=true
```

Ví dụ `production.env`:

```dotenv
APP_ENV=production
HTTP_PORT=8080
LOG_LEVEL=warn
API_BASE_URL=https://api.example.com
DB_HOST=db-production
DB_NAME=payments
FEATURE_NEW_CHECKOUT=false
```

Các giá trị hostname và domain trên chỉ là ví dụ. Hãy thay bằng endpoint thực tế của từng môi trường. Không đưa password, token hoặc private key vào những file này nếu chúng được commit vào source control.

### 4.1. Truyền file environment bằng Docker CLI

Giả sử image đã được build và pull về máy. Chạy cùng image với file cấu hình development:

```bash
IMAGE_REF='registry.example.com/team/payments-api@sha256:<digest>'

docker run -d \
  --name payments-dev \
  --env-file deploy/config/development.env \
  -p 18080:8080 \
  "$IMAGE_REF"
```

Chạy image đó với cấu hình staging:

```bash
docker run -d \
  --name payments-staging \
  --env-file deploy/config/staging.env \
  -p 28080:8080 \
  "$IMAGE_REF"
```

Hai container có tên và cổng host khác nhau, nhưng dùng cùng tham chiếu image. Cổng ứng dụng bên trong container vẫn là `8080`; Docker publish nó ra các cổng khác nhau trên host.

Nếu chỉ cần ghi đè một giá trị trong file:

```bash
docker run --rm \
  --env-file deploy/config/staging.env \
  -e LOG_LEVEL=debug \
  registry.example.com/team/payments-api@sha256:<digest>
```

Trong ví dụ này, `LOG_LEVEL=debug` được truyền qua CLI và ghi đè giá trị `LOG_LEVEL` trong file environment. Đây là thao tác tiện cho kiểm thử; production nên quản lý cấu hình có kiểm soát thay vì thêm override thủ công không được ghi nhận.

### 4.2. Truyền file cấu hình qua read-only mount

Một số ứng dụng đọc cấu hình dạng YAML, JSON, TOML hoặc properties. Có thể mount file phù hợp vào container:

```bash
docker run -d \
  --name payments-staging-config \
  --mount type=bind,src="$(pwd)/deploy/config/staging.yaml",dst=/etc/payments/config.yaml,readonly \
  registry.example.com/team/payments-api@sha256:<digest> \
  --config /etc/payments/config.yaml
```

Bind mount `readonly` giúp tiến trình trong container đọc file mà không sửa file nguồn trên host. Đường dẫn nguồn phải tồn tại trên host và được Docker daemon truy cập. Trên Docker Desktop, đường dẫn được chia sẻ với Linux backend theo cấu hình Desktop.

Nếu file chứa thông tin nhạy cảm, hãy bảo vệ file nguồn, quyền truy cập và cơ chế phân phối. Read-only mount ngăn container ghi vào file qua mount đó; nó không tự mã hóa nội dung hoặc thay thế hệ thống quản lý secret.

## 5. Quản lý secret tách khỏi cấu hình thông thường

Secret như database password, signing key, API token và certificate private key cần được cấp qua cơ chế có kiểm soát. Không lưu secret trong:

- Dockerfile `ARG` hoặc `ENV`.
- Image layer hoặc file được copy vào image.
- File `.env` được commit vào repository.
- Label, command-line argument hoặc log ứng dụng.
- Script build và output build công khai.

Ứng dụng có thể đọc secret từ file được mount. Ví dụ, quy ước `DB_PASSWORD_FILE=/run/secrets/db_password` cho phép ứng dụng đọc nội dung file tại đường dẫn đó. Cách tạo mount phụ thuộc nền tảng triển khai: Docker Compose hỗ trợ khai báo `secrets`; Docker Swarm có cơ chế secret riêng; các nền tảng điều phối khác có cơ chế tương ứng.

Ví dụ Docker Compose rút gọn:

```yaml
services:
  api:
    image: registry.example.com/team/payments-api@sha256:<digest>
    environment:
      APP_ENV: production
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là ví dụ cấu hình local. Cách lưu trữ và cấp secret trong production cần phù hợp với nền tảng, quyền truy cập, backup và quy trình xoay vòng credential. Không commit file secret thật vào repository.

## 6. Xác nhận các môi trường dùng cùng một image

Dùng cùng tag chưa đủ để chứng minh image giống nhau vì tag có thể được cập nhật để trỏ đến nội dung khác. Khi phát hành, nên định danh image bằng digest bất biến.

### 6.1. Lấy digest từ registry

Sau khi push image:

```bash
docker buildx imagetools inspect registry.example.com/team/payments-api:1.8.2
```

Ghi lại digest của đối tượng phát hành. Có thể triển khai bằng tham chiếu dạng:

```text
registry.example.com/team/payments-api@sha256:<digest>
```

Thay `<digest>` bằng digest thật được registry trả về. Khi pull theo digest, client yêu cầu đúng nội dung đã được định danh, ngay cả khi tag `1.8.2` sau đó được di chuyển sang một bản build khác.

Với image đa nền tảng, digest có thể định danh image index chứa nhiều manifest nền tảng. Mỗi host chọn manifest phù hợp với OS/architecture của nó. Nếu cần so sánh chính xác biến thể, hãy ghi nhận cả platform và manifest digest tương ứng.

### 6.2. Kiểm tra image đã pull

Pull image theo digest:

```bash
docker pull registry.example.com/team/payments-api@sha256:<digest>
```

Xem ID và RepoDigests của image local:

```bash
docker image inspect \
  --format '{{.Id}} {{json .RepoDigests}} {{.Os}}/{{.Architecture}}' \
  registry.example.com/team/payments-api@sha256:<digest>
```

`RepoDigests` cho biết digest tham chiếu từ registry khi có. `.Id` là image ID dựa trên config digest; nó không nhất thiết giống manifest digest hoặc index digest. Hãy so sánh đúng loại định danh.

### 6.3. Kiểm tra image ID của container đang chạy

Sau khi tạo container ở từng môi trường, lấy image ID mà container sử dụng:

```bash
docker inspect --format '{{.Image}}' payments-dev
docker inspect --format '{{.Image}}' payments-staging
```

Với cùng platform và cùng image config, hai container phải tham chiếu cùng image ID. Kiểm tra thêm OS và kiến trúc của image khi môi trường có thể khác phần cứng:

```bash
DEV_IMAGE_ID=$(docker inspect --format '{{.Image}}' payments-dev)
STAGING_IMAGE_ID=$(docker inspect --format '{{.Image}}' payments-staging)
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' $DEV_IMAGE_ID
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' $STAGING_IMAGE_ID
```

Nếu chạy trên nhiều kiến trúc, image ID hoặc manifest con có thể khác vì index chọn biến thể phù hợp. Khi đó, xác nhận cùng index digest phát hành và ghi lại platform-specific manifest digest của từng môi trường.

## 7. Thiết kế kiểm thử cùng image với nhiều cấu hình

Kiểm chứng cần xác nhận cả hai điều: image không đổi và ứng dụng hoạt động đúng với từng bộ cấu hình.

### 7.1. Kiểm tra tính nhất quán của artifact

Trước khi chạy test:

- Pull image theo digest phát hành ở từng môi trường.
- Xác nhận digest và platform được ghi lại trong release record.
- Xác nhận image ID của container tương ứng nếu các môi trường dùng cùng kiến trúc.
- Không rebuild image trong bước triển khai chỉ để chèn endpoint hoặc tên môi trường.

### 7.2. Kiểm tra cấu hình trước khi khởi động

Kiểm tra file cấu hình và giá trị bắt buộc:

- Tên môi trường đúng với môi trường đích.
- Endpoint API và database trỏ đúng host.
- Port bên trong container khớp cấu hình ứng dụng và port publishing.
- Feature flag có giá trị được phê duyệt.
- File config mount tồn tại và có quyền đọc.
- Secret được cấp đúng đường dẫn, không bị in ra log.
- Không có biến môi trường cũ hoặc override ngoài dự kiến.

Nếu ứng dụng hỗ trợ lệnh kiểm tra cấu hình, hãy chạy lệnh đó trước khi nhận traffic. Ví dụ:

```bash
docker run --rm \
  --env-file deploy/config/staging.env \
  registry.example.com/team/payments-api@sha256:<digest> \
  --check-config
```

`--check-config` là command minh họa; thay bằng tùy chọn thực tế mà ứng dụng cung cấp. Nếu không có chế độ kiểm tra riêng, có thể kiểm tra khi khởi động và từ chối chạy khi cấu hình sai.

### 7.3. Kiểm tra health và hành vi

Sau khi khởi động, kiểm tra:

1. Tiến trình chính chạy thành công và không thoát ngay.
2. Health check hoặc readiness endpoint báo sẵn sàng.
3. Ứng dụng kết nối đúng database, queue và API phụ thuộc.
4. Một số luồng nghiệp vụ quan trọng hoạt động với cấu hình của môi trường.
5. Log, metric và trace gắn đúng nhãn môi trường, không chứa secret.
6. Ứng dụng dừng có kiểm soát khi nhận tín hiệu dừng.

Container có trạng thái `running` không đồng nghĩa ứng dụng đã sẵn sàng phục vụ. Health check và smoke test cần xác minh chức năng mà workload thực sự cung cấp.

### 7.4. Ma trận kiểm thử

| Kiểm tra | Development | Staging | Production |
|---|---|---|---|
| Image digest | Đúng digest phát hành | Cùng digest | Cùng digest |
| OS/architecture | Platform dự kiến | Platform dự kiến | Platform production |
| Config validation | PASS | PASS | PASS |
| Database endpoint | DB dev | DB staging | DB production |
| Secret source | Credential dev | Credential staging | Secret manager/secret mount |
| Health/readiness | PASS | PASS | PASS sau rollout |
| Smoke test | Luồng phát triển | Bộ test gần production | Kiểm tra sau triển khai |
| Log/telemetry | Đúng môi trường | Đúng môi trường | Đúng môi trường, không lộ secret |

Không phải mọi test phải chạy trực tiếp trên production. Có thể kiểm tra sâu ở staging và dùng smoke test có giới hạn sau rollout production. Mục tiêu là kiểm chứng cấu hình đúng mà không gây tác động ngoài ý muốn lên dữ liệu thật.

## 8. Ví dụ triển khai cùng digest bằng hai cấu hình

Giả sử pipeline đã build và push image, sau đó lưu digest vào biến `IMAGE_REF`:

```bash
IMAGE_REF='registry.example.com/team/payments-api@sha256:<digest>'
```

Chạy development:

```bash
docker run -d \
  --name payments-dev \
  --env-file deploy/config/development.env \
  -p 18080:8080 \
  "$IMAGE_REF"
```

Chạy staging:

```bash
docker run -d \
  --name payments-staging \
  --env-file deploy/config/staging.env \
  -p 28080:8080 \
  "$IMAGE_REF"
```

Xác nhận image ID:

```bash
docker inspect --format '{{.Image}}' payments-dev
docker inspect --format '{{.Image}}' payments-staging
```

Xem cấu hình môi trường đã truyền vào container (chỉ dùng với các giá trị không nhạy cảm):

```bash
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' payments-dev
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' payments-staging
```

`docker inspect` có thể hiển thị giá trị environment, vì vậy không chạy hoặc chia sẻ output này ở nơi công khai nếu container có chứa credential. Với secret, ưu tiên file mount và kiểm tra sự tồn tại/quyền truy cập thay vì in nội dung.

Gọi endpoint kiểm tra của ứng dụng:

```bash
curl http://localhost:18080/health
curl http://localhost:28080/health
```

Đường dẫn `/health` chỉ là ví dụ. Dùng endpoint thật của ứng dụng và bổ sung test nghiệp vụ cần thiết cho từng môi trường.

## 9. Dùng Docker Compose cho các bộ cấu hình khác nhau

Docker Compose có thể mô tả cùng một service image và cung cấp file environment khác nhau khi chạy từng project hoặc từng lệnh. Ví dụ service cơ bản:

```yaml
services:
  api:
    image: registry.example.com/team/payments-api@sha256:<digest>
    ports:
      - "${HOST_PORT}:8080"
    environment:
      APP_ENV: ${APP_ENV}
      LOG_LEVEL: ${LOG_LEVEL}
      API_BASE_URL: ${API_BASE_URL}
      DB_HOST: ${DB_HOST}
```

File `development.env` hoặc `staging.env` có thể cung cấp giá trị interpolation cho Compose. Chạy với file tương ứng:

```bash
docker compose --env-file deploy/config/development.env -p payments-dev up -d
docker compose --env-file deploy/config/staging.env -p payments-staging up -d
```

Trong ví dụ, `HOST_PORT` cần được đặt thành `18080` trong `development.env` và `28080` trong `staging.env`. `--env-file` của lệnh Compose cung cấp biến cho quá trình interpolation trong file Compose. Nếu muốn service nhận environment trực tiếp từ file, có thể dùng `env_file:` trong service hoặc ánh xạ rõ các biến qua `environment:` như ví dụ. Cần phân biệt file interpolation với `env_file` của service vì chúng có phạm vi và thứ tự ưu tiên khác nhau.

Hai project có tên khác nhau giúp tránh xung đột tên container, network và volume do Compose quản lý. Trong thực tế, cần cấu hình port, domain và tài nguyên phù hợp nếu hai project cùng chạy trên một host.

## 10. Kiểm soát khác biệt giữa môi trường

Không phải mọi khác biệt cấu hình đều an toàn. Hãy phân loại:

| Nhóm khác biệt | Ví dụ | Cách kiểm soát |
|---|---|---|
| Endpoint và kết nối | URL API, DB host, broker | Validate hostname, TLS và network access |
| Secret | Password, token, certificate | Secret manager, mount, quyền tối thiểu và rotation |
| Mức vận hành | Log level, sampling, timeout | Giá trị được phê duyệt theo môi trường |
| Feature flag | Bật tính năng mới ở staging | Ghi nhận trạng thái flag và test cả nhánh liên quan |
| Resource limit | CPU, memory, replica count | Kiểm thử tải và cấu hình phù hợp năng lực môi trường |
| Dữ liệu | DB schema, seed data | Migration có kiểm soát và dữ liệu test riêng |

Nếu staging dùng một feature flag khác production, test staging không chứng minh nhánh production đã được kiểm thử. Hãy ghi lại những khác biệt có ảnh hưởng đến hành vi và bổ sung test tương ứng.

Database schema cũng là một phụ thuộc môi trường. Cùng image có thể cần schema version tối thiểu; triển khai phải kiểm tra migration và khả năng tương thích ngược. Không nên tự động chạy migration phá hủy dữ liệu chỉ vì container khởi động.

## 11. Chẩn đoán lỗi khi cùng image chạy khác nhau

Nếu cùng image hoạt động ở staging nhưng lỗi ở production, hãy kiểm tra theo thứ tự:

1. **Artifact:** xác nhận digest, image ID và platform đúng với bản phát hành.
2. **Configuration:** so sánh tên key và giá trị không nhạy cảm; xác nhận không có override ngoài dự kiến.
3. **Secrets:** xác nhận secret tồn tại, đúng phiên bản, có quyền đọc và chưa hết hạn; không in nội dung secret.
4. **External dependencies:** kiểm tra DNS, network, TLS, database, queue và quyền truy cập dịch vụ.
5. **Data/schema:** xác nhận schema, migration, dữ liệu và feature flag tương thích.
6. **Runtime environment:** kiểm tra CPU/memory limit, filesystem permissions, timezone và kiến trúc host.
7. **Application behavior:** đọc log đã lọc thông tin nhạy cảm, health check, metric và trace.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Container thoát ngay khi start | Thiếu biến bắt buộc, config parse lỗi hoặc secret file không đọc được | `docker logs`, exit code, config validation |
| Ứng dụng kết nối nhầm database | `DB_HOST` hoặc config override sai | Xác nhận hostname và nguồn cấu hình được ứng dụng ưu tiên |
| TLS handshake thất bại ở một môi trường | CA, hostname, certificate hoặc proxy khác nhau | Kiểm tra trust store, thời hạn và DNS; không tắt xác thực TLS để né lỗi |
| Health check fail nhưng process vẫn chạy | Dependency chưa sẵn sàng hoặc readiness logic không đúng | Kiểm tra endpoint, dependency và health check command |
| Cùng tag nhưng image khác | Tag đã được cập nhật hoặc host dùng cache khác nhau | So sánh digest và image ID; triển khai bằng digest |
| Chỉ lỗi trên một kiến trúc | Image index chọn manifest khác hoặc binary không tương thích | Kiểm tra OS/architecture và manifest digest |
| Production lỗi sau rollout nhưng staging ổn | Secret, schema, feature flag hoặc network khác | So sánh cấu hình đã chuẩn hóa và kiểm tra dependency production |

Không gửi toàn bộ output `docker inspect`, environment hoặc log lên hệ thống công khai nếu có thể chứa secret. Hãy lọc đúng trường cần kiểm tra và che giá trị nhạy cảm.

## 12. Rollback khi cấu hình mới gây lỗi

Khi triển khai thất bại, cần biết rollback thành phần nào. Nếu image digest vẫn giữ nguyên nhưng cấu hình mới gây lỗi, có thể khôi phục phiên bản cấu hình trước đó mà không build image khác. Nếu artifact mới có lỗi, triển khai lại digest của bản image trước cùng bộ cấu hình tương thích.

Release record nên lưu:

- Image repository và digest.
- OS/architecture hoặc platform-specific manifest digest.
- Phiên bản hoặc checksum của bộ cấu hình không nhạy cảm.
- Phiên bản tham chiếu secret, không ghi nội dung secret.
- Database schema/migration version.
- Kết quả smoke test và thời điểm rollout.

Rollback cần xét tương thích giữa image cũ và schema dữ liệu hiện tại. Một bản image cũ có thể không chạy với schema đã được migration theo hướng phá vỡ tương thích. Hãy thiết kế migration theo giai đoạn khi cần rollback an toàn.

## 13. Những nhầm lẫn cần tránh

**Cho rằng cùng tag luôn là cùng image.** Tag có thể thay đổi; dùng digest để khóa artifact phát hành.

**Cho rằng đổi `APP_ENV` cần build image mới.** Nếu khác biệt chỉ là cấu hình runtime, truyền giá trị lúc tạo container hoặc qua config mount.

**Đưa secret vào Dockerfile hoặc image.** Secret có thể bị lưu trong layer, metadata hoặc log. Hãy dùng cơ chế secret phù hợp.

**Cho rằng container `running` nghĩa là ứng dụng hoạt động đúng.** Cần health/readiness và smoke test.

**Cho rằng kiểm thử staging tự động bao phủ production.** Hai môi trường có thể khác secret, network, dữ liệu, schema và feature flag; phải ghi nhận và kiểm tra khác biệt quan trọng.

**So sánh image ID với manifest digest như cùng một loại định danh.** Image ID dựa trên config digest; registry digest có thể là manifest hoặc image index digest.

**In toàn bộ environment để debug production.** Output có thể chứa credential; chỉ kiểm tra trường không nhạy cảm và che dữ liệu bí mật.

## 14. Quy trình kiểm chứng có thể lặp lại

1. Build image một lần từ commit đã xác định.
2. Push image lên registry và ghi nhận digest phát hành.
3. Pull cùng digest ở từng môi trường.
4. Cung cấp bộ cấu hình runtime riêng, quản lý secret qua kênh phù hợp.
5. Xác nhận image digest, image ID và platform.
6. Validate cấu hình trước khi nhận traffic.
7. Chạy health check, smoke test và các kiểm thử tích hợp phù hợp.
8. Ghi lại các khác biệt cấu hình có ảnh hưởng đến hành vi.
9. Lưu release record đủ thông tin để truy vết và rollback.

## 15. Ghi nhớ

- Một image bất biến có thể chạy ở nhiều môi trường bằng cách cung cấp cấu hình runtime khác nhau.
- Phân biệt `ARG` build-time, `ENV` mặc định trong image và environment truyền lúc tạo container.
- Dùng `--env-file`, `-e` hoặc config mount để cung cấp cấu hình; thống nhất thứ tự ưu tiên của các nguồn.
- Không đưa secret vào Dockerfile, image layer, file cấu hình được commit hoặc log.
- Dùng digest thay vì chỉ dựa vào tag để xác nhận artifact giống nhau.
- Image ID, manifest digest và index digest là các định danh khác nhau; kiểm tra cả platform khi triển khai đa kiến trúc.
- Kiểm tra cấu hình, secret, dependency ngoài, schema, health và hành vi ứng dụng ở từng môi trường.
- `running` không đồng nghĩa `ready`; cần health check và smoke test.
- Lưu image digest cùng phiên bản cấu hình và schema để hỗ trợ truy vết, rollback.

Khi giữ image nhất quán và kiểm tra từng bộ cấu hình runtime một cách có hệ thống, nhóm triển khai có thể xác định lỗi đến từ artifact hay môi trường, phát hành cùng một bản build qua nhiều giai đoạn và rollback có căn cứ.
