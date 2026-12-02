# Tách cấu hình môi trường khỏi image có thể tái sử dụng

Trong chương **Cấu hình runtime và quản lý thông tin nhạy cảm**, bài học này hướng dẫn thiết kế image có thể dùng lại ở nhiều môi trường bằng cách tách cấu hình triển khai khỏi quá trình build. Image chứa ứng dụng và các thành phần cần để chạy; mỗi môi trường cung cấp giá trị cấu hình khi tạo container hoặc thông qua hệ thống điều phối.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Tách cấu hình khỏi image giúp cùng một artifact được kiểm thử, phát hành và triển khai ở development, staging và production mà không cần build một image riêng cho từng môi trường.

## 1. Vấn đề khi đóng cấu hình môi trường vào image

Một ứng dụng thường cần các giá trị thay đổi theo môi trường, chẳng hạn:

- Địa chỉ database, cache, message broker hoặc dịch vụ bên ngoài.
- Cổng lắng nghe, hostname công khai và URL callback.
- Chế độ chạy, mức log, timeout và giới hạn xử lý.
- Feature flag hoặc tùy chọn tích hợp.
- Thông tin xác thực và khóa truy cập.

Nếu ghi các giá trị này trực tiếp vào Dockerfile, file cấu hình được COPY vào image hoặc mã nguồn, nhóm phát triển dễ tạo ra một image khác nhau cho mỗi môi trường. Cách làm đó có một số vấn đề:

- Image production có thể khác image đã được kiểm thử ở staging.
- Thay đổi cấu hình nhỏ cũng buộc phải build và phân phối lại image.
- Secret có thể bị lưu trong image layer, image config hoặc lịch sử build.
- Quy trình rollback khó xác định liệu khác biệt đến từ code hay cấu hình.
- Image khó tái sử dụng ở môi trường khác vì phụ thuộc địa chỉ và tài nguyên cố định.

Thiết kế phù hợp hơn là build một image từ một phiên bản source, sau đó truyền cấu hình cần thiết khi tạo container. Mỗi môi trường dùng cùng image digest nhưng có bộ cấu hình riêng.

```mermaid
flowchart TB
    SRC[Source code] --> BUILD[Build một image]
    BUILD --> IMG[Image bất biến<br/>app + runtime + defaults]
    IMG --> DEV[Container development<br/>config dev]
    IMG --> STG[Container staging<br/>config staging]
    IMG --> PROD[Container production<br/>config production]
    DEV -->|cùng image digest| IMG
    STG -->|cùng image digest| IMG
    PROD -->|cùng image digest| IMG
```

Image cung cấp phần dùng chung. Runtime configuration cung cấp các giá trị phụ thuộc môi trường. Secret được quản lý qua kênh riêng có kiểm soát truy cập.

## 2. Nguyên tắc image bất biến và cấu hình bên ngoài

Image nên được xem như artifact đã đóng gói và có thể nhận diện bằng tag hoặc digest. Sau khi build và kiểm thử, cùng image đó được đưa qua các môi trường. Khi triển khai, nền tảng cung cấp các giá trị cấu hình phù hợp.

Ví dụ một image `orders-api:1.4.2` có thể chạy ở ba môi trường:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Image | `orders-api:1.4.2` | `orders-api:1.4.2` | `orders-api:1.4.2` |
| `APP_ENV` | `development` | `staging` | `production` |
| `DB_HOST` | `db-dev` | `db-staging.internal` | `db-prod.internal` |
| `LOG_LEVEL` | `DEBUG` | `INFO` | `INFO` |
| Secret database | Secret dev | Secret staging | Secret production |

Image không cần biết trước địa chỉ database của production. Ứng dụng đọc cấu hình khi khởi động và kết nối đến endpoint được cấp cho container.

Một số nguyên tắc:

1. Build một artifact từ một source revision đã xác định.
2. Không đặt địa chỉ hạ tầng cụ thể của từng môi trường vào image.
3. Cấp cấu hình khi tạo container hoặc qua nền tảng điều phối.
4. Quản lý secret riêng với cấu hình thông thường.
5. Ghi nhận image digest và phiên bản cấu hình để có thể truy vết triển khai.
6. Thay đổi cấu hình phải có quy trình kiểm tra, phê duyệt và rollback.

Tách cấu hình không có nghĩa mọi giá trị đều phải là environment variable. File cấu hình được mount read-only, config object của orchestrator hoặc dịch vụ quản lý cấu hình cũng là lựa chọn phù hợp.

## 3. Phân biệt ENV, ARG và cấu hình runtime

### 3.1. ENV trong Dockerfile

`ENV` khai báo biến môi trường mặc định được lưu trong image config:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENV APP_PORT=8080
ENV LOG_LEVEL=INFO

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Khi container được tạo, tiến trình nhận các giá trị `APP_PORT` và `LOG_LEVEL` này nếu runtime không ghi đè. `ENV` phù hợp với default chung của ứng dụng, ví dụ cổng mặc định hoặc level log mặc định.

Không nên đặt password, access token, private key hoặc credential trong `ENV` của Dockerfile. Các giá trị ENV được lưu trong image config và có thể được xem bằng `docker image inspect`. Chúng trở thành một phần của artifact được phân phối.

### 3.2. ARG trong Dockerfile

`ARG` khai báo biến dùng trong quá trình build:

```dockerfile
ARG APP_VERSION=1.0.0
LABEL org.opencontainers.image.version=${APP_VERSION}
```

Có thể truyền giá trị lúc build:

```bash
docker build --build-arg APP_VERSION=1.4.2 -t orders-api:1.4.2 .
```

`ARG` chủ yếu phục vụ lựa chọn hoặc tham số build. Nó không tự trở thành environment variable runtime như `ENV`. Tuy nhiên, không dùng ARG làm kênh bí mật: giá trị build argument có thể xuất hiện trong metadata, lịch sử build, cache hoặc provenance tùy builder và cách sử dụng.

### 3.3. Runtime environment variables

Khi chạy container, có thể truyền biến môi trường bằng `-e` hoặc `--env`:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=production \
  -e DB_HOST=db-prod.internal \
  -e APP_PORT=8080 \
  -p 8080:8080 \
  orders-api:1.4.2
```

Các giá trị được cung cấp cho container này. Image vẫn giữ default đã khai báo, còn container nhận cấu hình runtime tương ứng. Một container khác được tạo từ cùng image có thể nhận giá trị khác.

### 3.4. Bảng so sánh

| Cơ chế | Thời điểm sử dụng | Phạm vi | Có phù hợp lưu secret? |
|---|---|---|---|
| `ARG` | Build time | Một lần build/stage theo phạm vi khai báo | Không |
| `ENV` trong Dockerfile | Build và runtime mặc định | Được lưu trong image config | Không |
| `docker run -e` | Khi tạo container | Một container | Có thể truyền được nhưng không phải lựa chọn ưu tiên cho secret |
| `--env-file` | Khi tạo container | Một lần chạy/container | Tránh commit file; vẫn cần bảo vệ file và môi trường |
| Compose `environment` / `env_file` | Khi Compose tạo container | Service/container | Không nên dùng làm kho secret dài hạn |
| Secret manager / orchestrator secret | Runtime hoặc lúc ứng dụng cần secret | Theo quyền và vòng đời secret | Có, nếu nền tảng được cấu hình phù hợp |

## 4. Đọc cấu hình trong ứng dụng

Ứng dụng cần có một cách thống nhất để lấy giá trị cấu hình từ môi trường runtime. Với Spring Boot, có thể dùng externalized configuration để đọc environment variables, command-line arguments, file cấu hình và các nguồn cấu hình được hỗ trợ.

Ví dụ trong `application.yml`:

```yaml
server:
  port: ${APP_PORT:8080}

spring:
  application:
    name: orders-api
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}

logging:
  level:
    root: ${LOG_LEVEL:INFO}
```

Các placeholder có dạng `${VARIABLE:default}` cho phép dùng giá trị mặc định nếu biến chưa được cung cấp. Với `DB_URL` và `DB_USERNAME`, ví dụ không khai báo default để ứng dụng báo lỗi nếu cấu hình bắt buộc còn thiếu.

Có thể đọc biến môi trường trực tiếp trong Java:

```java
String appEnv = System.getenv("APP_ENV");
String dbHost = System.getenv("DB_HOST");
```

Tuy nhiên, với ứng dụng Spring Boot nên ưu tiên cơ chế configuration properties để chuyển đổi kiểu dữ liệu, kiểm tra ràng buộc và gom cấu hình liên quan thành nhóm.

Ví dụ:

```java
@ConfigurationProperties(prefix = "orders")
@Validated
public record OrdersProperties(
        @NotBlank String region,
        @Min(1) @Max(1000) int maxBatchSize) {
}
```

Và cấu hình tương ứng:

```yaml
orders:
  region: ${ORDERS_REGION}
  max-batch-size: ${ORDERS_MAX_BATCH_SIZE:100}
```

Ứng dụng cần bật cơ chế đăng ký configuration properties phù hợp, ví dụ `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties`. Các annotation validation yêu cầu dependency validation tương ứng trong dự án.

## 5. Cấp cấu hình bằng Docker CLI

### 5.1. Dùng -e hoặc --env

Truyền từng biến:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=staging \
  -e DB_HOST=db-staging.internal \
  -e DB_PORT=5432 \
  -e LOG_LEVEL=INFO \
  orders-api:1.4.2
```

Có thể truyền giá trị từ environment của shell hiện tại:

```bash
docker run -d \
  --name orders-api \
  -e DB_HOST \
  -e LOG_LEVEL \
  orders-api:1.4.2
```

Trong trường hợp này, Docker lấy giá trị từ môi trường của tiến trình gọi Docker CLI. Nếu biến không tồn tại trong shell, cần kiểm tra cách Docker xử lý biến không được đặt và không giả định ứng dụng đã nhận giá trị mong muốn.

### 5.2. Dùng --env-file

Khi có nhiều biến, có thể đặt chúng trong file riêng:

```text
APP_ENV=staging
DB_HOST=db-staging.internal
DB_PORT=5432
LOG_LEVEL=INFO
```

Lưu nội dung trên trong file cấu hình môi trường không chứa secret, ví dụ `config/staging.env`, rồi chạy:

```bash
docker run -d \
  --name orders-api \
  --env-file config/staging.env \
  orders-api:1.4.2
```

`--env-file` giúp quản lý một nhóm biến cùng nhau. File cần được bảo vệ khỏi sửa đổi ngoài ý muốn và không nên chứa secret nếu có phương án secret management phù hợp. Không commit file có credential vào repository.

Có thể truyền nhiều file env theo cú pháp được Docker CLI hỗ trợ; cần kiểm tra thứ tự và quy tắc ghi đè của phiên bản Docker đang dùng. Khi cùng một biến được truyền trực tiếp bằng `-e` và qua env file, giá trị truyền tường minh bằng `-e` có độ ưu tiên cao hơn.

### 5.3. Kiểm tra cấu hình container

Có thể kiểm tra biến môi trường đã được gắn vào cấu hình container:

```bash
docker inspect orders-api --format '{{json .Config.Env}}'
```

Lệnh này có thể hiển thị cả giá trị nhạy cảm nếu chúng được truyền dưới dạng environment variable. Chỉ thực hiện trong môi trường có quyền truy cập phù hợp và không dán output chứa secret vào ticket, log hoặc kênh công khai.

Biến môi trường thường được thiết lập khi tạo process. Thay đổi biến trên shell host sau khi container đã chạy không tự cập nhật môi trường của process bên trong container. Để áp dụng cấu hình mới, thông thường cần recreate container hoặc dùng cơ chế reload mà ứng dụng hỗ trợ.

## 6. Tách cấu hình trong Docker Compose

Compose cung cấp nhiều cách đưa cấu hình vào container. Cần phân biệt file `.env` dùng để nội suy Compose với `env_file` dùng để truyền biến vào môi trường của service.

### 6.1. environment

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.4.2
    environment:
      APP_ENV: staging
      DB_HOST: database
      DB_PORT: "5432"
      LOG_LEVEL: INFO
```

Các giá trị dưới `environment` được đưa vào environment của container. Có thể dùng dạng mapping hoặc list theo cú pháp Compose.

### 6.2. env_file

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.4.2
    env_file:
      - ./config/staging.env
```

`env_file` đọc file và đưa các biến trong file vào environment của container. Nếu cùng một biến xuất hiện trong `env_file` và `environment`, giá trị khai báo trong `environment` được ưu tiên.

### 6.3. File .env dùng để nội suy Compose

File `.env` cạnh Compose file thường được Compose dùng để thay thế biến trong cấu hình YAML:

```dotenv
IMAGE_TAG=1.4.2
DEPLOY_ENV=staging
```

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:${IMAGE_TAG}
    environment:
      APP_ENV: ${DEPLOY_ENV}
```

Điểm quan trọng: `.env` được Compose dùng để nội suy giá trị trong Compose model; nó không tự động đưa tất cả biến trong file vào container. Muốn đưa biến vào container, khai báo `environment` hoặc `env_file`.

### 6.4. Một Compose file dùng ở nhiều môi trường

Có thể giữ image và cấu trúc service ổn định, thay đổi giá trị theo file env:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:${IMAGE_TAG}
    env_file:
      - ${APP_ENV_FILE:-./config/default.env}
    environment:
      APP_ENV: ${DEPLOY_ENV:-development}
      DB_HOST: ${DB_HOST:?DB_HOST must be set}
    ports:
      - "${HOST_PORT:-8080}:8080"
```

Chạy với file nội suy chỉ định:

```bash
docker compose --env-file config/staging.compose.env up -d
```

File `staging.compose.env` ở đây cung cấp giá trị cho các placeholder như `IMAGE_TAG`, `APP_ENV_FILE`, `DEPLOY_ENV`, `DB_HOST` và `HOST_PORT`. File được chỉ định ở `env_file` của service mới là file đưa các biến cấu hình vào container. Hai vai trò này có thể dùng hai file khác nhau để tránh nhầm lẫn.

Không nên tạo một Compose file riêng biệt hoàn toàn cho từng môi trường nếu chỉ khác giá trị cấu hình. Hãy giữ phần cấu trúc dùng chung và thay các giá trị qua biến, file env hoặc override file có kiểm soát.

## 7. Phân biệt configuration và secret

Configuration thông thường mô tả cách ứng dụng hoạt động, ví dụ:

- `APP_ENV=production`.
- `LOG_LEVEL=INFO`.
- `DB_HOST=database.internal`.
- `HTTP_TIMEOUT_SECONDS=5`.
- `FEATURE_X_ENABLED=false`.

Secret là dữ liệu cho phép xác thực hoặc cấp quyền truy cập, ví dụ:

- Database password.
- API token hoặc OAuth client secret.
- Private key và certificate key.
- Signing key, encryption key.
- Credential của registry hoặc dịch vụ bên ngoài.

Không phải mọi giá trị nhạy cảm đều có vẻ giống mật khẩu. URL kết nối có thể chứa username/password; certificate hoặc token cũng là secret. Hãy phân loại theo khả năng cấp quyền hoặc tiết lộ dữ liệu, không chỉ dựa vào tên biến.

### 7.1. Vì sao không đặt secret trong Dockerfile?

Không đưa secret vào:

```dockerfile
ENV DB_PASSWORD=super-secret
ARG API_TOKEN=super-secret
```

Các giá trị này có thể bị lộ qua image config, metadata, build history, cache, provenance hoặc công cụ inspect. Xóa secret trong một layer sau đó không đảm bảo loại bỏ dữ liệu khỏi các layer trước đó.

Không COPY file `.env` chứa secret vào image. Thêm file vào `.dockerignore` để tránh gửi nhầm file đó trong build context:

```text
.env
.env.*
secrets/
*.pem
*.key
```

Điều chỉnh `.dockerignore` theo dự án để không loại bỏ các file cấu hình mẫu thực sự cần cho build. Secret không nên được cung cấp như build input thông thường.

### 7.2. Environment variable không phải secret store

Có thể truyền password bằng `docker run -e DB_PASSWORD=...`, nhưng environment variable có thể xuất hiện trong cấu hình container, output inspect, process environment hoặc diagnostic dump tùy quyền truy cập và nền tảng. Nó cũng có thể bị ứng dụng vô tình ghi vào log.

Nếu nền tảng hỗ trợ secret mount hoặc secret manager, ưu tiên cung cấp secret qua file hoặc API được bảo vệ. Ứng dụng đọc secret từ đường dẫn hoặc lấy từ secret provider khi cần.

## 8. Dùng Docker secrets và secret file

### 8.1. Docker Swarm secrets

Docker Swarm cung cấp secret object để phân phối dữ liệu nhạy cảm cho service được cấp quyền. Secret được lưu và truyền theo cơ chế bảo vệ của Swarm, sau đó được mount vào task container tại `/run/secrets/`.

Ví dụ tạo secret từ file:

```bash
printf '%s' "$DB_PASSWORD" | docker secret create db_password -
```

Khai báo secret cho service:

```bash
docker service create \
  --name orders-api \
  --secret db_password \
  --env DB_PASSWORD_FILE=/run/secrets/db_password \
  registry.example.com/platform/orders-api:1.4.2
```

Ứng dụng phải hỗ trợ đọc password từ file được chỉ định bởi `DB_PASSWORD_FILE`, hoặc cần wrapper/configuration phù hợp. Docker không tự chuyển mọi secret file thành environment variable.

Secret trong Swarm có phạm vi cấp cho service/task được khai báo. Khi cần cập nhật secret, cần theo quy trình versioning và cập nhật service; secret object hiện có không được chỉnh sửa nội dung tại chỗ theo cách tùy ý.

### 8.2. Docker Compose secrets

Compose hỗ trợ khai báo secret và mount vào service:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.4.2
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Compose mount secret được cấp vào `/run/secrets/db_password`. Ứng dụng cần đọc nội dung file. Với local Compose, secret từ file thường dựa trên cơ chế mount file của môi trường host; không nên mặc định nó có cùng mô hình mã hóa và phân phối như Docker Swarm secrets hoặc secret manager của nền tảng cloud. Bảo vệ file nguồn, quyền truy cập host và pipeline vẫn là trách nhiệm của người vận hành.

### 8.3. BuildKit secrets dành cho build time

Nếu quá trình build cần truy cập private package registry, dùng BuildKit secret mount thay vì đưa token vào `ARG` hoặc `ENV`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=repo_token \
    TOKEN="$(cat /run/secrets/repo_token)" \
    && ./download-private-dependencies.sh
```

Truyền secret khi build:

```bash
docker build \
  --secret id=repo_token,src=./repo-token.txt \
  -t orders-api:1.4.2 .
```

BuildKit mount secret trong phạm vi lệnh RUN cần dùng. Secret không được đưa vào image layer chỉ vì được mount theo cơ chế này, miễn là lệnh build không tự sao chép hoặc in nội dung secret ra output. Không ghi token vào file output, artifact, cache hoặc log.

BuildKit secret mount phục vụ bí mật cần thiết trong lúc build. Nó không thay thế secret runtime mà ứng dụng cần sau khi container khởi chạy.

## 9. Cấu hình bằng file mount và hệ thống điều phối

Environment variables phù hợp với các giá trị đơn giản và nhỏ. Với cấu hình nhiều dòng, cấu trúc lồng nhau hoặc cần reload, có thể mount file cấu hình read-only:

```bash
docker run -d \
  --name orders-api \
  --mount type=bind,src="$(pwd)/config/production.yml",dst=/app/config/application.yml,readonly \
  orders-api:1.4.2
```

Ứng dụng cần được cấu hình để đọc file tại đường dẫn đó. Bind mount file host thuận tiện cho một số môi trường, nhưng phụ thuộc đường dẫn và quyền của host. Trong nền tảng điều phối, nên dùng cơ chế ConfigMap/config object hoặc config provider tương ứng.

Ví dụ trên Kubernetes:

- ConfigMap phù hợp với cấu hình không bí mật.
- Secret dành cho dữ liệu nhạy cảm, kết hợp RBAC, encryption at rest và secret provider theo chính sách cluster.
- Pod nhận cấu hình qua environment variables hoặc volume mount.

Không nên giả định một Kubernetes Secret được bảo vệ chỉ vì tên có chữ Secret. Cần cấu hình quyền truy cập, mã hóa dữ liệu lưu trữ và kiểm soát ai được đọc hoặc tạo secret.

## 10. Thứ tự ưu tiên và quản lý giá trị cấu hình

Một ứng dụng có thể nhận cấu hình từ nhiều nguồn: default trong ứng dụng, file cấu hình, environment variables, command-line arguments hoặc secret/config provider. Thứ tự ưu tiên phụ thuộc framework và công cụ triển khai.

Với Docker:

- `ENV` trong image cung cấp giá trị mặc định.
- `docker run -e` hoặc `--env-file` cung cấp giá trị cho container và có thể ghi đè default.
- Các giá trị được truyền tường minh bằng `-e` có ưu tiên hơn giá trị tương ứng trong `--env-file`.

Với Compose:

- `.env` hoặc `--env-file` ở cấp CLI chủ yếu cung cấp giá trị để nội suy Compose model.
- `env_file` của service đưa biến vào environment container.
- `environment` của service có ưu tiên hơn `env_file` khi cùng khai báo một biến.
- `docker compose run -e` có thể ghi đè biến cho lần chạy one-off.

Trong Spring Boot, property sources cũng có thứ tự ưu tiên riêng; command-line arguments và environment variables có thể ghi đè giá trị trong file cấu hình tùy nguồn. Cần xem tài liệu phiên bản framework và cấu hình thực tế thay vì áp dụng một bảng ưu tiên chung cho mọi công cụ.

Nên ghi rõ nguồn của từng giá trị quan trọng và tránh khai báo cùng một biến ở nhiều nơi mà không có quy tắc. Khi có xung đột, ứng dụng có thể chạy với giá trị khác dự kiến mà không báo lỗi.

## 11. Kiểm tra và xác thực cấu hình khi khởi động

Ứng dụng nên xác thực cấu hình bắt buộc ngay khi khởi động thay vì đợi đến lúc có request mới phát hiện thiếu giá trị.

Ví dụ các điều kiện cần kiểm tra:

- `DB_URL` có mặt và đúng định dạng URL.
- `DB_USERNAME` không rỗng.
- Cổng nằm trong phạm vi hợp lệ.
- Timeout và connection pool size là số dương.
- `APP_ENV` thuộc tập môi trường được hỗ trợ.
- Secret file tồn tại và process có quyền đọc.
- Các endpoint phụ thuộc có hostname và port hợp lệ.

Với Spring Boot, có thể dùng `@ConfigurationProperties`, `@Validated` và các constraint như `@NotBlank`, `@Min`, `@Max` để kiểm tra dữ liệu cấu hình. Khi cấu hình bắt buộc không hợp lệ, ứng dụng nên dừng khởi động với thông báo chỉ ra tên thuộc tính bị lỗi nhưng không in giá trị secret.

Không ghi toàn bộ environment vào log lúc khởi động. Nếu cần quan sát cấu hình, chỉ log những giá trị không nhạy cảm và đã được cho phép, chẳng hạn tên môi trường, phiên bản ứng dụng hoặc mức log.

## 12. Thay đổi cấu hình và vòng đời container

Environment variables thường được thiết lập khi container được tạo. Sửa file env trên host hoặc thay biến trong shell không tự cập nhật tiến trình đang chạy.

Quy trình áp dụng cấu hình mới thường là:

1. Cập nhật nguồn cấu hình được quản lý.
2. Xác thực định dạng và giá trị.
3. Tạo hoặc cập nhật container/service theo cơ chế nền tảng.
4. Chờ ứng dụng khởi động và health check thành công.
5. Kiểm tra log, metric và hành vi nghiệp vụ.
6. Rollback về phiên bản cấu hình trước nếu triển khai thất bại.

Một số ứng dụng hỗ trợ reload file cấu hình hoặc nhận tín hiệu để tải lại cấu hình. Không nên mặc định mọi framework tự reload environment variables. Với thay đổi biến môi trường, thường phải recreate container để process mới nhận giá trị mới.

Secret rotation cần được thiết kế theo vòng đời credential: cấp secret mới, cập nhật service, xác minh kết nối, chuyển traffic và thu hồi secret cũ sau khi không còn được dùng. Tránh thay password database mà không có kế hoạch phối hợp giữa ứng dụng, database và các consumer khác.

## 13. Thực hành: dùng một image ở hai môi trường

Giả sử image `orders-api:1.4.2` đã được build và push. Dockerfile chỉ giữ default chung:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENV APP_PORT=8080
ENV LOG_LEVEL=INFO
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Tạo file `config/dev.env`:

```dotenv
APP_ENV=development
DB_HOST=dev-db
DB_PORT=5432
LOG_LEVEL=DEBUG
```

Tạo file `config/staging.env`:

```dotenv
APP_ENV=staging
DB_HOST=staging-db.internal
DB_PORT=5432
LOG_LEVEL=INFO
```

Chạy development:

```bash
docker run -d \
  --name orders-api-dev \
  --env-file config/dev.env \
  -p 8081:8080 \
  orders-api:1.4.2
```

Chạy staging:

```bash
docker run -d \
  --name orders-api-staging \
  --env-file config/staging.env \
  -p 8082:8080 \
  orders-api:1.4.2
```

Hai container dùng cùng image nhưng nhận cấu hình khác nhau. File env ví dụ chỉ chứa giá trị không nhạy cảm; password và token cần được cấp qua secret management riêng.

Kiểm tra image ID của hai container:

```bash
docker inspect orders-api-dev --format '{{.Image}}'
docker inspect orders-api-staging --format '{{.Image}}'
```

Hai giá trị image ID phải giống nhau nếu cả hai container được tạo từ cùng image local. Có thể kiểm tra tên image và cấu hình không nhạy cảm riêng; tránh in secret qua `docker inspect` hoặc log.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Mỗi môi trường phải build image khác nhau | Endpoint hoặc cấu hình môi trường được ghi vào Dockerfile/source | Chuyển giá trị sang runtime configuration hoặc config provider |
| Container vẫn dùng giá trị ENV mặc định | Biến runtime không được truyền hoặc tên biến sai | Kiểm tra lệnh run/Compose và mapping sang property của ứng dụng |
| Sửa file env nhưng ứng dụng không thay đổi | Container/process đã chạy với môi trường cũ | Recreate container hoặc dùng cơ chế reload mà ứng dụng hỗ trợ |
| Compose đọc được `.env` nhưng container không có biến | Nhầm file nội suy Compose với `env_file` của service | Khai báo `environment` hoặc `env_file` để đưa biến vào container |
| Secret xuất hiện trong image inspect | Secret được khai báo bằng Dockerfile ENV hoặc bị ghi vào layer | Loại bỏ secret khỏi image, xoay vòng credential và dùng secret provider phù hợp |
| Secret lộ trong build history | Dùng ARG hoặc lệnh RUN chứa token | Dùng BuildKit secret mount, tránh echo/copy secret vào layer hoặc log |
| Ứng dụng khởi động nhưng không kết nối database | DB_HOST/URL sai, DNS hoặc network không đúng, credential thiếu | Kiểm tra config không nhạy cảm, network, secret mount và log lỗi đã được lọc |
| Ứng dụng chạy sai môi trường | Giá trị APP_ENV bị ghi đè từ nguồn có ưu tiên cao hơn | Kiểm tra nguồn và thứ tự ưu tiên của Docker, Compose và framework |
| Rollback image nhưng cấu hình vẫn lỗi | Cấu hình thay đổi độc lập với image và chưa được version hóa | Lưu phiên bản cấu hình, triển khai rollback đồng bộ |

## 15. Nguyên tắc vận hành an toàn

- Dùng cùng image digest qua các môi trường khi artifact không thay đổi.
- Chỉ đặt default chung, không đặt endpoint riêng của production trong image.
- Dùng `ARG` cho tham số build không nhạy cảm; không dùng `ARG` hoặc `ENV` làm secret store.
- Dùng runtime environment variables cho giá trị đơn giản và không nhạy cảm.
- Dùng file config read-only hoặc config provider cho cấu hình có cấu trúc.
- Dùng secret manager hoặc secret mount có kiểm soát truy cập cho password, token và key.
- Không commit file env chứa secret hoặc COPY chúng vào image.
- Xác thực cấu hình bắt buộc khi khởi động và không in giá trị bí mật ra log.
- Version hóa cấu hình quan trọng và phối hợp rollback với image.
- Có quy trình rotation cho secret và kiểm tra quyền truy cập của service account.

## 16. Kết luận

Tách cấu hình môi trường khỏi image giúp một artifact đã build và kiểm thử có thể được tái sử dụng ở nhiều môi trường. Dockerfile chỉ nên chứa default chung và cấu hình không nhạy cảm; Docker CLI, Compose hoặc nền tảng điều phối cung cấp giá trị cụ thể khi tạo container. `ARG` dành cho build time, `ENV` tạo default trong image và runtime overrides thay đổi cấu hình của container được tạo.

Configuration thông thường và secret cần được quản lý theo cách khác nhau. Environment variables thuận tiện cho nhiều giá trị cấu hình, nhưng không phải secret store. Password, token và private key nên được cấp qua secret manager hoặc secret mount phù hợp, tránh xuất hiện trong image, build history và log. Kết hợp validation, versioning, health check và rollback giúp triển khai cùng image một cách nhất quán mà vẫn đáp ứng yêu cầu riêng của từng môi trường.
