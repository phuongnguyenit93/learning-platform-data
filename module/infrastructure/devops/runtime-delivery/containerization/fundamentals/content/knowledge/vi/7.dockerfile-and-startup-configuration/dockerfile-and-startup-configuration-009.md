# Viết Dockerfile và cấu hình khởi chạy ứng dụng

## Phân biệt ARG lúc build với ENV mặc định lúc chạy

`ARG` và `ENV` đều khai báo biến trong Dockerfile, nhưng chúng phục vụ hai giai đoạn khác nhau. `ARG` cung cấp giá trị cho quá trình build image: chọn phiên bản base image, cấu hình bước biên dịch hoặc truyền tham số cho một lệnh build. `ENV` khai báo biến môi trường được lưu trong cấu hình image và trở thành giá trị mặc định khi container chạy. Có thể ghi đè giá trị `ENV` bằng cấu hình runtime như `docker run -e`, Compose hoặc nền tảng điều phối.

Phân biệt đúng hai chỉ thị giúp image có thể tái lập và sử dụng lại ở nhiều môi trường. Nhóm có thể dùng `ARG` để chọn toolchain hoặc chế độ build, đồng thời dùng `ENV` cho các mặc định ứng dụng cần lúc chạy. Những giá trị thay đổi giữa development, staging và production thường nên được cấp khi khởi chạy container. Secret cần cơ chế quản lý riêng, không nên đưa vào `ARG` hoặc `ENV` trong Dockerfile.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu vòng đời của biến `ARG` và `ENV` giúp tạo image đúng mục đích, tránh vô tình đóng cứng cấu hình môi trường và kiểm soát dữ liệu nhạy cảm trong chuỗi build/deploy.

### 1. Hai giai đoạn: build image và chạy container

Quá trình container hóa có thể chia thành hai giai đoạn chính:

1. **Build:** Docker đọc Dockerfile, lấy base image, thực thi các chỉ thị như `RUN`, `COPY`, `ADD` và tạo image configuration cùng filesystem layers. Giá trị build argument có thể ảnh hưởng đến việc chọn image, câu lệnh build hoặc nội dung artifact.
2. **Run:** container engine tạo container từ image, thiết lập filesystem, network, namespaces, giới hạn tài nguyên và khởi chạy tiến trình. Các biến `ENV` đã lưu trong image được cung cấp làm môi trường mặc định cho tiến trình; người triển khai có thể ghi đè chúng.

```mermaid
flowchart TD
    D[Dockerfile] --> A[ARG: tham số build]
    A --> B[Build steps: FROM, RUN, COPY...]
    B --> I[Image: layers và image configuration]
    I --> R[Docker run / Compose / orchestrator]
    R --> E[ENV mặc định từ image]
    R --> O[Runtime overrides: -e, env_file, platform config]
    E --> P[Tiến trình container]
    O --> P
```

`ARG` tồn tại trong phạm vi build stage theo quy tắc Dockerfile. `ENV` được lưu trong image configuration và tiếp tục có hiệu lực khi container được tạo, trừ khi bị ghi đè. Vì vậy, hai biến có cùng tên vẫn có thể có giá trị khác nhau ở hai giai đoạn.

### 2. `ARG`: biến chỉ phục vụ quá trình build

Khai báo `ARG` có dạng:

```dockerfile
ARG NAME
ARG NAME=default-value
```

Giá trị có thể được cung cấp lúc build bằng `--build-arg`:

```bash
docker build \
  --build-arg NAME=release \
  -t example/app:1.0 .
```

Nếu Dockerfile khai báo giá trị mặc định, build sử dụng giá trị đó khi không truyền đối số tương ứng. Nếu khai báo `ARG NAME` mà không có mặc định và không truyền `--build-arg`, biến có giá trị rỗng khi được sử dụng. Nên đặt mặc định cho các tham số có giá trị mặc định hợp lý, đồng thời tránh mặc định những giá trị phụ thuộc môi trường triển khai.

Ví dụ:

```dockerfile
FROM alpine:3.20
ARG BUILD_MODE=release
ARG APP_VERSION=1.0.0

RUN echo "Build mode: ${BUILD_MODE}" \
    && echo "App version: ${APP_VERSION}"
```

Build với mặc định:

```bash
docker build -t demo-app:1.0 .
```

Build với giá trị thay thế:

```bash
docker build \
  --build-arg BUILD_MODE=debug \
  --build-arg APP_VERSION=1.1.0-rc1 \
  -t demo-app:1.1-rc1 .
```

Trong các chỉ thị hỗ trợ thay thế biến, Docker dùng giá trị `ARG` đã khai báo tại vị trí phù hợp. Trong `RUN` dạng shell, biến cũng có thể được shell đọc như biến môi trường của bước build. `ARG` không tự động trở thành biến môi trường mặc định trong container sau khi image được tạo.

### 3. Phạm vi của `ARG` và vị trí khai báo

Vị trí khai báo `ARG` ảnh hưởng đến phạm vi sử dụng.

#### 3.1. `ARG` trước `FROM`

Một `ARG` khai báo trước chỉ thị `FROM` nằm trong phạm vi toàn cục của phần Dockerfile trước các stage. Nó có thể được dùng để thay thế biến trong `FROM`, ví dụ chọn phiên bản base image. Tuy nhiên, khai báo toàn cục đó không tự động có sẵn trong các lệnh `RUN`, `COPY` hoặc chỉ thị khác bên trong stage.

```dockerfile
ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-alpine AS build

# NODE_VERSION toàn cục chưa được đưa vào scope của stage.
# Nếu cần dùng trong các lệnh stage, hãy khai báo lại.
ARG NODE_VERSION
RUN node --version
```

`ARG NODE_VERSION` sau `FROM` đưa giá trị đã khai báo toàn cục vào phạm vi stage. Có thể truyền giá trị khác khi build:

```bash
docker build --build-arg NODE_VERSION=20 -t web-app:node20 .
```

#### 3.2. `ARG` bên trong một stage

Khi khai báo sau `FROM`, `ARG` có hiệu lực từ vị trí khai báo trở đi trong stage đó. Các chỉ thị trước nó không thể dùng biến này.

```dockerfile
FROM alpine:3.20

RUN echo "This command runs before BUILD_FLAVOR is declared"

ARG BUILD_FLAVOR=standard
RUN echo "Building flavor: ${BUILD_FLAVOR}"
```

Nếu có nhiều stage độc lập, `ARG` khai báo trong một stage không tự động xuất hiện ở stage khác. Có thể khai báo lại cùng tên ở mỗi stage cần dùng. Một stage được tạo từ stage trước bằng `FROM previous-stage` có thể kế thừa các `ARG` đã khai báo trong stage cha theo quy tắc kế thừa stage của Dockerfile.

#### 3.3. Nhiều stage và việc khai báo lại

Ví dụ Dockerfile nhiều stage:

```dockerfile
ARG GO_VERSION=1.23

FROM golang:${GO_VERSION}-alpine AS build
ARG GO_VERSION
ARG BUILD_TAG=release
WORKDIR /src
COPY . .
RUN echo "Go version: ${GO_VERSION}; tag: ${BUILD_TAG}" \
    && go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
ARG APP_RELEASE
WORKDIR /app
COPY --from=build /out/service /app/service
LABEL org.opencontainers.image.version=${APP_RELEASE}
ENTRYPOINT ["/app/service"]
```

`GO_VERSION` toàn cục được dùng trong `FROM`, sau đó được khai báo lại trong stage `build` để dùng ở lệnh `RUN`. `BUILD_TAG` chỉ thuộc stage build. `APP_RELEASE` được khai báo trong stage runtime vì label ở stage này cần giá trị đó. Nếu muốn cùng một `ARG` có mặt ở nhiều stage độc lập, hãy khai báo lại tại mỗi stage.

### 4. `ENV`: biến môi trường mặc định trong image và container

Khai báo `ENV` có dạng:

```dockerfile
ENV NAME=value
```

Có thể khai báo nhiều cặp trong một chỉ thị:

```dockerfile
ENV APP_ENV=production \
    APP_PORT=8080 \
    LOG_LEVEL=info
```

Các giá trị `ENV` được lưu trong image configuration. Khi tạo container từ image, Docker đưa chúng vào môi trường của tiến trình, trừ khi người triển khai ghi đè. `ENV` cũng có thể được dùng để thay thế trong các chỉ thị Dockerfile xuất hiện sau đó.

Ví dụ:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . /app

ENV APP_ENV=production \
    APP_PORT=8080 \
    PYTHONUNBUFFERED=1

CMD ["python", "app.py"]
```

Chạy container với mặc định:

```bash
docker run --rm my-python-app:1.0
```

Ghi đè một biến lúc chạy:

```bash
docker run --rm \
  -e APP_ENV=staging \
  -e APP_PORT=9090 \
  my-python-app:1.0
```

Tiến trình trong container sẽ nhận `APP_ENV=staging` và `APP_PORT=9090`; các biến khác như `PYTHONUNBUFFERED` vẫn dùng giá trị mặc định từ image nếu không bị ghi đè ở nơi khác.

### 5. Ghi đè `ENV` tại thời điểm chạy

Docker hỗ trợ nhiều cách cung cấp biến môi trường khi tạo container:

| Cách | Ví dụ | Mục đích |
|---|---|---|
| `-e KEY=value` | `docker run -e APP_ENV=staging image` | Ghi đè một giá trị cụ thể |
| `-e KEY` | `docker run -e APP_ENV image` | Lấy giá trị từ môi trường của client nếu có |
| `--env-file` | `docker run --env-file app.env image` | Nạp nhiều biến từ file |
| Compose `environment` | `environment: APP_ENV: staging` | Khai báo môi trường theo service |
| Compose `env_file` | `env_file: app.env` | Nạp file môi trường cho service |
| Nền tảng điều phối | Kubernetes `env`, ConfigMap hoặc Secret | Cấp cấu hình theo workload và môi trường triển khai |

Ví dụ file `app.env`:

```dotenv
APP_ENV=staging
APP_PORT=9090
LOG_LEVEL=debug
```

Chạy:

```bash
docker run --rm \
  --env-file app.env \
  my-python-app:1.0
```

Giá trị truyền lúc chạy ghi đè mặc định `ENV` trong image nếu cùng tên biến. Cần thống nhất nguồn cấu hình để tránh một biến được khai báo ở nhiều nơi với giá trị khác nhau. Khi chẩn đoán, có thể dùng `docker inspect` để xem cấu hình môi trường container, nhưng cần bảo vệ đầu ra vì có thể chứa dữ liệu nhạy cảm.

### 6. So sánh trực tiếp `ARG` và `ENV`

| Tiêu chí | `ARG` | `ENV` |
|---|---|---|
| Giai đoạn chính | Build image | Build và runtime |
| Khai báo | `ARG NAME=default` | `ENV NAME=value` |
| Cấp giá trị từ CLI | `docker build --build-arg NAME=value` | Không dùng `--build-arg` để ghi đè trực tiếp ENV runtime |
| Có trong môi trường container mặc định? | Không tự động | Có |
| Lưu trong image configuration như biến môi trường? | Không | Có |
| Phạm vi | Global trước `FROM` hoặc từng build stage | Có hiệu lực từ vị trí khai báo và được lưu trong image stage cuối |
| Ghi đè lúc chạy | Không phải cơ chế cấu hình runtime | Có thể qua `docker run -e`, env file hoặc nền tảng điều phối |
| Trường hợp phù hợp | Phiên bản toolchain, build mode, tham số biên dịch | Port mặc định, chế độ ứng dụng mặc định, cấu hình không bí mật |

Một cách nhớ thực tế: `ARG` trả lời “build image bằng lựa chọn nào?”, còn `ENV` trả lời “container sẽ nhận giá trị môi trường mặc định nào khi chạy?”.

### 7. Dùng cùng tên `ARG` và `ENV`

Có thể dùng `ARG` để cung cấp giá trị mặc định cho một `ENV`, nhưng cần hiểu rằng từ thời điểm khai báo `ENV`, biến môi trường sẽ có giá trị được lưu trong image. Ví dụ:

```dockerfile
FROM alpine:3.20

ARG APP_MODE=production
ENV APP_MODE=${APP_MODE}

CMD ["sh", "-c", "echo APP_MODE=$APP_MODE"]
```

Build với mặc định:

```bash
docker build -t mode-demo:default .
docker run --rm mode-demo:default
```

Build với giá trị khác:

```bash
docker build --build-arg APP_MODE=staging -t mode-demo:staging .
docker run --rm mode-demo:staging
```

Image thứ hai lưu `APP_MODE=staging` làm ENV mặc định. Có thể ghi đè lần nữa khi chạy:

```bash
docker run --rm -e APP_MODE=development mode-demo:staging
```

Khi một biến cùng tên được khai báo bằng `ENV`, giá trị `ENV` có ưu tiên cho các chỉ thị tiếp theo và môi trường runtime; truyền `--build-arg APP_MODE=...` không tự ghi đè `ENV` đã khai báo trước đó. Nếu cần dùng giá trị build arg để tạo ENV mặc định, hãy đặt `ARG` trước `ENV` và chủ động thực hiện phép gán như ví dụ.

Không nên áp dụng cách này cho mọi cấu hình. Nếu `APP_MODE` phải khác nhau giữa staging và production nhưng image cần giống hệt nhau, hãy để `ENV` chứa một mặc định phù hợp hoặc không khai báo mặc định, rồi cấp giá trị qua `docker run -e` hay nền tảng triển khai. Nếu build arg thay đổi giá trị `ENV`, các môi trường có thể vô tình nhận những image khác nhau dù cùng mã nguồn.

### 8. Tác động tới cache và khả năng tái lập build

Build argument có thể ảnh hưởng đến cache của các bước build sử dụng nó. Khi giá trị `ARG` thay đổi, những bước phụ thuộc vào giá trị đó có thể cần chạy lại. Nên đặt các `ARG` ở gần bước sử dụng nếu có thể, để thay đổi tham số không làm vô hiệu hóa cache của các bước không liên quan.

Ví dụ:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY package-list.txt .
RUN apk add --no-cache $(cat package-list.txt)

ARG BUILD_LABEL=local
COPY src/ ./src/
RUN echo "Build label: ${BUILD_LABEL}" > /app/build-info.txt
```

Việc thay `BUILD_LABEL` không nhất thiết phải làm lại bước cài package phía trước nếu bước đó không phụ thuộc vào biến. Tuy nhiên, chi tiết cache phụ thuộc Dockerfile, builder và các đầu vào của từng instruction.

Các nguyên tắc giúp build tái lập:

- Đặt mặc định rõ ràng cho tham số build không phụ thuộc môi trường.
- Ghi nhận giá trị build arg quan trọng trong metadata/artifact để truy vết phiên bản build.
- Pin phiên bản base image và dependency theo chính sách dự án.
- Tránh dùng giá trị thay đổi ngẫu nhiên như timestamp hiện tại nếu không thực sự cần, vì nó có thể làm mất cache và giảm khả năng tái lập.
- Tách cấu hình runtime khỏi tham số build nếu muốn dùng cùng một image cho nhiều môi trường.

`ARG` có thể xuất hiện trong metadata liên quan đến quá trình build, image history, cache hoặc provenance tùy builder và cách sử dụng. Không nên xem `ARG` là kênh bí mật chỉ vì nó không trở thành ENV mặc định của container.

### 9. Không dùng `ARG` hoặc `ENV` để truyền secret

Không truyền mật khẩu, access token, private key hoặc credential qua `ARG` hay `ENV` trong Dockerfile. Giá trị có thể bị lưu trong metadata, lịch sử build, image configuration, log, cache hoặc được đọc bởi người có quyền inspect image/container. Xóa biến ở một layer sau cũng không bảo đảm loại bỏ dữ liệu đã ghi vào layer trước.

Với BuildKit, dùng secret mount cho dữ liệu chỉ cần trong một bước build:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
RUN npm run build
```

Truyền secret lúc build:

```bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t web-app:1.0 .
```

Secret mount chỉ cung cấp nội dung cho instruction cần dùng và không lưu secret như một phần của layer theo cách thông thường. Vẫn phải bảo đảm lệnh build không sao chép secret sang thư mục output hoặc ghi nó vào log.

Ở runtime, dùng secret manager, Docker secrets trong môi trường phù hợp hoặc cơ chế secret của nền tảng điều phối. Với Docker standalone, có thể mount file secret từ host với quyền truy cập hạn chế, nhưng phải quản lý vòng đời, quyền file và backup của nguồn secret.

### 10. Ví dụ thực tế: cùng image chạy ở staging và production

Một ứng dụng web có thể cần Node.js version xác định lúc build, nhưng endpoint API và log level khác nhau giữa môi trường. Dockerfile:

```dockerfile
ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-alpine AS build

WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:${NODE_VERSION}-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    PORT=8080 \
    LOG_LEVEL=info
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
```

Build image:

```bash
docker build \
  --build-arg NODE_VERSION=22 \
  -t company/web-app:1.0.0 .
```

Chạy staging:

```bash
docker run -d \
  --name web-staging \
  -e API_BASE_URL=https://api.staging.example.net \
  -e LOG_LEVEL=debug \
  -p 8081:8080 \
  company/web-app:1.0.0
```

Chạy production:

```bash
docker run -d \
  --name web-production \
  -e API_BASE_URL=https://api.example.net \
  -e LOG_LEVEL=info \
  -p 8080:8080 \
  company/web-app:1.0.0
```

Hai container sử dụng cùng image digest nhưng nhận endpoint và log level khác nhau. `NODE_VERSION` chỉ ảnh hưởng giai đoạn build và lựa chọn base image; `NODE_ENV` và `PORT` là mặc định runtime từ image; `API_BASE_URL` được cấp tại thời điểm chạy vì nó phụ thuộc môi trường.

### 11. Cấu hình trong Docker Compose

Compose hỗ trợ biến để nội suy file Compose và hỗ trợ khai báo môi trường cho container. Cần phân biệt biến dùng để nội suy cấu hình Compose với biến được truyền vào tiến trình trong container.

Ví dụ:

```yaml
services:
  web:
    build:
      context: .
      args:
        NODE_VERSION: "22"
    image: company/web-app:1.0.0
    environment:
      APP_ENV: staging
      API_BASE_URL: https://api.staging.example.net
    env_file:
      - app.env
```

`build.args` truyền build argument cho Dockerfile. `environment` và `env_file` cung cấp biến môi trường khi container chạy. Một file `.env` cạnh Compose file thường được dùng để nội suy giá trị trong file Compose; nó không tự động có nghĩa mọi biến trong file đó được đưa vào container. Muốn truyền biến vào container, khai báo `environment` hoặc `env_file` trong service.

Có thể xem cấu hình đã được nội suy bằng:

```bash
docker compose config
```

Đầu ra đã nội suy có thể chứa giá trị cấu hình nhạy cảm nếu người viết đặt chúng trong file; không đưa output này vào log công khai hoặc hệ thống lưu trữ không phù hợp.

### 12. Kiểm tra giá trị build và runtime

Để xác minh sự khác biệt giữa `ARG` và `ENV`, có thể kiểm tra theo các bước:

```bash
# Xem image configuration, bao gồm Env mặc định
docker image inspect \
  --format '{{json .Config.Env}}' \
  company/web-app:1.0.0

# Tạo container với runtime override
docker run -d --name env-check \
  -e LOG_LEVEL=debug \
  company/web-app:1.0.0

# Xem cấu hình môi trường container
docker inspect \
  --format '{{json .Config.Env}}' \
  env-check

# Xem môi trường tiến trình thực tế (nếu image có công cụ phù hợp)
docker exec env-check printenv LOG_LEVEL
```

`docker image inspect` cho biết giá trị ENV được lưu trong image. `docker inspect` container hiển thị cấu hình môi trường đã áp dụng cho container; `docker exec printenv` kiểm tra môi trường của tiến trình được tạo thêm. Nếu ứng dụng tự sửa môi trường nội bộ hoặc entrypoint tạo tiến trình con với môi trường khác, cần kiểm tra đúng tiến trình và cách khởi chạy.

`ARG` không được liệt kê như biến môi trường runtime mặc định trong `.Config.Env`. Để truy vết tham số build, dùng metadata build, provenance hoặc label artifact phù hợp; không dựa vào việc `printenv` trong container để kiểm tra build arg.

### 13. Những lỗi và nhầm lẫn thường gặp

| Biểu hiện hoặc nhầm lẫn | Nguyên nhân | Cách xử lý |
|---|---|---|
| `RUN` không nhận giá trị `ARG` | `ARG` được khai báo sau instruction đang dùng | Khai báo trước vị trí sử dụng trong cùng stage |
| `ARG` trước `FROM` không dùng được trong `RUN` | Global ARG chưa được đưa vào scope stage | Khai báo lại sau `FROM` |
| Stage thứ hai không thấy `ARG` | Stage độc lập không tự kế thừa ARG của stage trước | Khai báo lại ở stage cần dùng hoặc kế thừa đúng stage cha |
| Truyền `--build-arg` nhưng container không thấy biến | ARG không tự được lưu thành runtime ENV | Dùng `ENV` nếu cần mặc định runtime hoặc truyền biến khi chạy |
| `--build-arg` không thay đổi ENV | ENV cùng tên đã được khai báo và có ưu tiên | Chủ động gán `ENV NAME=${NAME}` sau `ARG` nếu thật sự muốn bake giá trị vào image |
| Staging và production phải build hai image khác nhau chỉ vì endpoint | Cấu hình runtime bị đưa vào build arg/ENV trong image | Cấp endpoint qua runtime environment hoặc config mount |
| Secret xuất hiện trong image history hoặc metadata | Secret được truyền qua ARG/ENV hoặc ghi vào layer/log | Dùng BuildKit secret mount hoặc secret manager runtime |
| `.env` của Compose không xuất hiện trong container | Nhầm biến nội suy Compose với biến môi trường service | Khai báo `environment` hoặc `env_file` |
| Image có ENV đúng nhưng container nhận giá trị khác | Runtime override ghi đè ENV mặc định | Kiểm tra `docker run -e`, Compose, platform config và inspect container |

### 14. Nguyên tắc lựa chọn `ARG` và `ENV`

- Dùng `ARG` cho giá trị cần thiết để tạo artifact: phiên bản base image, phiên bản toolchain, build mode hoặc tham số biên dịch.
- Dùng `ENV` cho giá trị mặc định không bí mật mà ứng dụng cần khi chạy và có thể hợp lý khi lưu trong image.
- Dùng runtime environment/configuration cho giá trị thay đổi theo môi trường triển khai như endpoint, log level hoặc feature flag.
- Khai báo `ARG` trước `FROM` khi cần nội suy base image; khai báo lại sau `FROM` nếu cần dùng trong stage.
- Khai báo biến trước instruction đầu tiên sử dụng nó và hiểu rõ scope khi có nhiều build stage.
- Tránh đưa secret vào `ARG`, `ENV`, Dockerfile, image layer hoặc build log; dùng secret mount và secret manager.
- Dùng cùng một image đã kiểm thử cho nhiều môi trường khi có thể; thay đổi cấu hình runtime mà không cần build lại artifact.
- Kiểm tra image configuration và container configuration để xác định giá trị thực tế đã được áp dụng.

`ARG` và `ENV` khác nhau ở thời điểm và phạm vi sử dụng. `ARG` điều khiển quá trình build, còn `ENV` lưu giá trị mặc định trong image để tiến trình container nhận khi chạy. Khi tách đúng tham số tạo artifact khỏi cấu hình môi trường, nhóm có thể xây dựng image tái lập, phân phối cùng một artifact qua nhiều giai đoạn và quản lý cấu hình cũng như secret an toàn hơn.
