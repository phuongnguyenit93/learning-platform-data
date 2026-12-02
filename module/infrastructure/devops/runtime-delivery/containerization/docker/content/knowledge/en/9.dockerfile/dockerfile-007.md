# ARG trong lúc dựng và ENV trong cấu hình image

Trong Dockerfile, cả `ARG` và `ENV` đều có vẻ là cách khai báo biến. Tuy nhiên, hai chỉ dẫn này phục vụ **hai thời điểm khác nhau**. `ARG` chủ yếu nhận tham số để **xây dựng image**, còn `ENV` đặt biến môi trường được **lưu trong cấu hình image** và sẽ có mặt khi khởi chạy container, trừ khi được ghi đè.

Nhầm lẫn giữa chúng có thể khiến người mới học gặp những tình huống như: build với `--build-arg APP_MODE=production` nhưng khi chạy container không thấy `APP_MODE`; thay biến môi trường lúc `docker run` nhưng phát hiện package đã được cài theo cấu hình build khác; hoặc đưa mật khẩu vào `ARG` vì tưởng rằng giá trị sẽ tự biến mất hoàn toàn sau khi build.

Bài học này thuộc chương **Dockerfile** của module Docker. Trọng tâm là phạm vi và vòng đời của `ARG`/`ENV`, cách ảnh hưởng đến Dockerfile, BuildKit, image layer, cache, Compose và bảo mật chuỗi cung ứng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tham số **build-time** với cấu hình **image/runtime**, lựa chọn `ARG` hay `ENV` đúng mục đích.
2. Truyền giá trị bằng `docker build --build-arg`, hiểu giá trị mặc định và cách phạm vi `ARG` thay đổi trước/sau `FROM`.
3. Giải thích `ENV` tồn tại trong metadata image, được các bước build phía sau sử dụng và được kế thừa khi chạy container.
4. Hiểu quan hệ giữa `ARG`, `ENV`, nhiều stage, biến đặc biệt của BuildKit và cache build.
5. Kiểm chứng bằng `docker image inspect`, `docker run -e`, `docker history` và một Dockerfile có thể tự thực hành.
6. Tránh đưa secret vào `ARG` hoặc `ENV`; sử dụng BuildKit secret mounts và phương án cấp secret runtime phù hợp.

## 1. Hai giai đoạn: build image và chạy container

Một Dockerfile là bản hướng dẫn tạo image. Trong quá trình build, Docker/BuildKit xử lý `FROM`, `RUN`, `COPY` và các chỉ dẫn khác để tạo filesystem layer cùng cấu hình image. Sau đó, Docker Engine sử dụng image để tạo container, áp dụng thêm những thiết lập runtime như port, network, volume, biến môi trường hoặc giới hạn tài nguyên.

```mermaid
flowchart LR
    A["Dockerfile"] --> B["docker build / BuildKit"]
    BA["--build-arg KEY=value"] --> B
    B --> I["Image: layer + image config"]
    I --> R["docker run / Compose"]
    RE["-e KEY=value / environment"] --> R
    R --> C["Container đang chạy"]
```

Ở sơ đồ trên:

- `ARG` cung cấp dữ liệu cho **bản dựng**. Giá trị của nó không tự động xuất hiện như biến môi trường trong container được tạo từ image.
- `ENV` là chỉ dẫn thuộc Dockerfile, được lưu vào **image config**. Những `RUN` phía sau có thể dùng biến đó; khi container chạy, biến thường được cấp cho tiến trình trong container.
- Biến truyền ở runtime bằng `docker run -e` hoặc Compose `environment` có thể ghi đè mặc định `ENV` cho container cụ thể; nó không sửa image đã build.

### Bảng so sánh nhanh

| Tiêu chí | `ARG` | `ENV` |
| --- | --- | --- |
| Mục đích chính | Tham số hóa quá trình build | Thiết lập môi trường build về sau và mặc định runtime |
| Khai báo | `ARG NAME[=default]` | `ENV NAME=value` |
| Truyền giá trị từ lệnh build | `docker build --build-arg NAME=value` | Không có tham số `--env` tương ứng cho Dockerfile build; có thể gián tiếp đặt qua `ARG` rồi `ENV` |
| Các bước `RUN` phía sau đọc được? | Có, **trong phạm vi stage** mà `ARG` có hiệu lực | Có, kể từ `ENV` được khai báo |
| Tồn tại trong cấu hình image sau build? | **Không tự động** như `Config.Env` | **Có** trong `Config.Env` |
| Có trong biến môi trường khi `docker run`? | Không, trừ khi được chuyển thành `ENV` hoặc cấp runtime | Có, trừ khi bị ghi đè |
| Có thể thay khi `docker run -e`? | Không thay đổi tham số đã dùng ở build | Có thể ghi đè giá trị ENV của container |
| Ảnh hưởng đến cache/layer? | Có thể làm thay đổi kết quả và cache key của bước phụ thuộc | Thay đổi metadata và có thể ảnh hưởng các bước build tiếp theo |
| Dùng để chứa secret? | **Không** | **Không** |

**Phân biệt “không tồn tại trong `Config.Env`” với “không để lại dấu vết”.** Giá trị `ARG` vẫn có thể xuất hiện trong lịch sử build, provenance, log, cache hoặc file được tạo bởi một lệnh `RUN`. Vì vậy `ARG` **không phải cơ chế bảo mật secret**.

## 2. `ARG`: biến cho quá trình dựng image

Ví dụ đơn giản:

```dockerfile
FROM alpine:3.21
ARG BUILD_CHANNEL=dev
RUN printf 'Building channel: %s\n' "$BUILD_CHANNEL"
```

Nếu build mà không truyền giá trị:

```bash
docker build -t arg-demo:dev .
```

Bước `RUN` sử dụng mặc định `dev`. Nếu truyền tham số:

```bash
docker build --build-arg BUILD_CHANNEL=staging -t arg-demo:staging .
```

Bước `RUN` nhận `staging`. Lưu ý `--build-arg` là **đầu vào của lần build cụ thể**; lệnh này không thiết lập biến môi trường vĩnh viễn cho host hoặc cho mọi container chạy về sau.

### Định nghĩa có và không có mặc định

```dockerfile
ARG CHANNEL=dev
ARG BUILD_NUMBER
```

- `CHANNEL` có giá trị mặc định `dev` nếu lệnh build không truyền giá trị mới.
- `BUILD_NUMBER` không có giá trị mặc định; nếu không được cấp, nó thường được xem như chưa có giá trị trong ngữ cảnh shell.
- Khi truyền `--build-arg CHANNEL=release`, giá trị từ CLI thay thế giá trị mặc định của `ARG` trong lần build đó.
- Có thể truyền nhiều tham số bằng cách lặp `--build-arg`.

```bash
docker build \
  --build-arg CHANNEL=release \
  --build-arg BUILD_NUMBER=42 \
  -t app:release .
```

Không phải mọi biến môi trường ở terminal tự được Docker gửi vào build. Hãy phân biệt biến host, tham số `--build-arg` và biến môi trường của từng bước build. Nếu không muốn phụ thuộc shell đang dùng, hãy truyền giá trị một cách tường minh.

### `ARG` không tự biến thành ENV runtime

Giả sử Dockerfile:

```dockerfile
FROM alpine:3.21
ARG BUILD_CHANNEL=dev
CMD ["sh", "-c", "echo BUILD_CHANNEL=${BUILD_CHANNEL:-unset}"]
```

Khi build với `--build-arg BUILD_CHANNEL=release` rồi chạy, đầu ra của lệnh `CMD` thường là `BUILD_CHANNEL=unset`. Nguyên nhân: thời điểm chạy container, Docker không tự đưa `BUILD_CHANNEL` vào môi trường; `ARG` chỉ có hiệu lực ở build.

Có thể tạo nội dung file dựa trên `ARG` trong `RUN`, và **nội dung file đó vẫn có trong image nếu đã được lưu vào layer**. Điều này không có nghĩa bản thân biến `ARG` trở thành biến môi trường runtime.

## 3. `ENV`: mặc định được lưu trong image

Chỉ dẫn `ENV` đặt một cặp khóa–giá trị trong cấu hình image:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=development
ENV LOG_LEVEL=info
RUN echo "Building in mode=$APP_MODE"
CMD ["sh", "-c", "echo APP_MODE=$APP_MODE LOG_LEVEL=$LOG_LEVEL"]
```

Khi build, `RUN` có thể nhìn thấy `APP_MODE` do `ENV` đã được khai báo trước đó. Khi chạy container, `APP_MODE` và `LOG_LEVEL` cũng có trong môi trường mặc định.

```bash
docker build -t env-demo:1.0 .
docker run --rm env-demo:1.0
docker run --rm -e APP_MODE=production env-demo:1.0
```

Lần chạy đầu sử dụng mặc định `APP_MODE=development`. Lần chạy thứ hai ghi đè thành `APP_MODE=production` **cho container đó**, còn cấu hình image vẫn giữ giá trị mặc định ban đầu.

`ENV` có thể khai báo theo kiểu:

```dockerfile
ENV APP_MODE=development LOG_LEVEL=info
```

Ưu tiên cú pháp `ENV KEY=value` thay cho dạng cũ có dấu cách, vì dễ đọc và giảm nhầm lẫn khi khai báo nhiều biến.

### Docker lưu `ENV` ở đâu?

Kiểm tra trực tiếp image:

```bash
docker image inspect env-demo:1.0 \
  --format '{{json .Config.Env}}'
```

Nếu chạy một container từ image rồi ghi đè giá trị runtime, kiểm tra cấu hình container:

```bash
docker run -d --name env-check -e APP_MODE=production \
  env-demo:1.0 sleep 60

docker inspect env-check --format '{{json .Config.Env}}'
docker rm -f env-check
```

Lưu ý: với Dockerfile ví dụ đã đặt `CMD`, khi truyền `sleep 60` ở cuối `docker run` Docker sẽ **ghi đè `CMD`**, vì image không định nghĩa `ENTRYPOINT` riêng. Điều này giúp container sống đủ lâu để inspect. Không dùng lệnh dọn tên `env-check` trên tài nguyên production.

### `ENV` cũng có mặt trong các bước build kế tiếp

```dockerfile
FROM alpine:3.21
ENV CACHE_DIR=/tmp/cache
RUN mkdir -p "$CACHE_DIR"
```

Biến `CACHE_DIR` được truyền đến shell trong `RUN` vì `ENV` xuất hiện phía trước. Các biến `ENV` có thể được các stage sau kế thừa nếu stage đó dựa trên stage đã định nghĩa ENV; không phải mọi stage độc lập đều tự nhận ENV từ stage khác.

**Không nhầm `ENV` với runtime-only configuration.** `ENV` đặt một giá trị **vào image**. Những giá trị nhạy cảm hoặc phụ thuộc môi trường như password, private key hay token không nên nhúng ở đây; hãy cấp từ môi trường triển khai qua cơ chế secret phù hợp.

## 4. Thực hành đầy đủ: build một lần, chạy với nhiều cấu hình

Thí nghiệm dưới đây không cần mã nguồn bên ngoài Dockerfile. Chỉ cần Docker Engine hoặc Docker Desktop chạy Linux container, có thể tải `alpine:3.21` nếu máy chưa có image này.

Tạo file `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

ARG ALPINE_VERSION=3.21
FROM alpine:${ALPINE_VERSION}

# Khai báo lại để dùng ARG toàn cục trong các lệnh của stage.
ARG ALPINE_VERSION
ARG BUILD_CHANNEL=dev

# ENV trở thành mặc định runtime của image.
ENV APP_MODE=development

WORKDIR /app

# Cố ý lưu build parameters vào file để minh họa sự khác nhau
# giữa giá trị ARG và hệ quả mà RUN ghi vào layer.
RUN printf 'base=%s\nchannel=%s\n' \
    "$ALPINE_VERSION" "$BUILD_CHANNEL" > /app/build-info.txt

# Dùng shell để mở rộng biến lúc container chạy.
CMD ["sh", "-c", "echo \"APP_MODE=$APP_MODE BUILD_CHANNEL=${BUILD_CHANNEL:-unset}\"; cat /app/build-info.txt"]
```

Giải thích:

- `ARG ALPINE_VERSION` trước `FROM` cho phép chọn tag của base image.
- `ARG ALPINE_VERSION` được khai báo lại trong stage để bước `RUN` dùng được nó.
- `BUILD_CHANNEL` là ARG riêng của stage; nó quyết định nội dung file được ghi tại thời điểm build.
- `ENV APP_MODE=development` được giữ trong image config và được cung cấp cho container.
- `CMD` có shell để mở rộng biến khi ứng dụng chạy. Nếu dùng exec form kiểu `CMD ["echo","$APP_MODE"]`, đối số `$APP_MODE` **không được Docker tự mở rộng**, vì không có shell làm việc đó.

### Bước 1. Build với giá trị mặc định

```bash
docker build -t arg-env-lab:dev .
docker run --rm arg-env-lab:dev
```

Kết quả dạng:

```text
APP_MODE=development BUILD_CHANNEL=unset
base=3.21
channel=dev
```

Dòng `channel=dev` đến từ **file được tạo trong một bước `RUN`**, không phải một biến runtime. Trong khi đó, `BUILD_CHANNEL=unset` trên dòng đầu cho thấy giá trị ARG không tự được truyền đến môi trường container.

### Bước 2. Truyền một ARG tại build-time

```bash
docker build \
  --build-arg BUILD_CHANNEL=qa \
  -t arg-env-lab:qa .

docker run --rm arg-env-lab:qa
```

Kết quả dạng:

```text
APP_MODE=development BUILD_CHANNEL=unset
base=3.21
channel=qa
```

Vậy giá trị ARG đã thay đổi **hành vi build** và làm thay đổi file trong image mới, nhưng vẫn không trở thành environment variable tự động ở runtime.

### Bước 3. Ghi đè ENV lúc chạy

```bash
docker run --rm -e APP_MODE=production arg-env-lab:qa
```

Kết quả dạng:

```text
APP_MODE=production BUILD_CHANNEL=unset
base=3.21
channel=qa
```

`APP_MODE` thay đổi cho lần chạy đó; file `build-info.txt` vẫn mang giá trị được ghi ở build. Thao tác runtime **không chạy lại `RUN`** và không rebuild image.

### Bước 4. So sánh metadata image

```bash
docker image inspect arg-env-lab:qa \
  --format '{{json .Config.Env}}'

docker image inspect arg-env-lab:qa \
  --format '{{json .Config.Cmd}}'

docker image history arg-env-lab:qa
```

Bạn có thể thấy `APP_MODE=development` trong `Config.Env` nhưng không có một biến `BUILD_CHANNEL=qa` được tự lưu vào `Config.Env`. Trong bài lab, giá trị ARG đã được cố ý ghi vào `/app/build-info.txt`; do đó vẫn có dấu vết ở filesystem image.

**Kết luận thực nghiệm:** `ARG` là đầu vào để tạo **nội dung image**; `ENV` là một phần của **cấu hình image** và trở thành mặc định ở runtime. Cả hai có thể ảnh hưởng build, nhưng mức tồn tại sau build là khác nhau.

## 5. `ARG` trước và sau `FROM`: khác biệt về phạm vi

Đây là một trong những lỗi Dockerfile phổ biến nhất. `ARG` khai báo **trước `FROM` đầu tiên** có phạm vi toàn cục dành cho các dòng `FROM`; nó không tự động trở thành ARG có thể đọc trong từng stage của Dockerfile.

Ví dụ:

```dockerfile
ARG ALPINE_VERSION=3.21
FROM alpine:${ALPINE_VERSION}

# Trong stage này chưa có ARG ALPINE_VERSION được khai báo.
RUN echo "value=${ALPINE_VERSION:-not-set}"
```

Ở dòng `FROM`, Dockerfile builder sử dụng được `ALPINE_VERSION` để chọn base image. Nhưng trong `RUN`, một biến có tên `ALPINE_VERSION` không được khai báo lại trong stage có thể rỗng/chưa có. Cách sửa:

```dockerfile
ARG ALPINE_VERSION=3.21
FROM alpine:${ALPINE_VERSION}

ARG ALPINE_VERSION
RUN echo "Base tag: $ALPINE_VERSION"
```

Việc khai báo lại `ARG ALPINE_VERSION` trong stage **tiêu thụ giá trị** đã được xác định ở global scope, bao gồm giá trị từ `--build-arg` nếu được truyền. Không cần lặp lại mặc định nếu bạn muốn dùng giá trị global. Việc gán một default khác trong stage có thể khiến logic khó đọc; ưu tiên một nguồn mặc định rõ ràng.

### Phạm vi trong multi-stage build

```dockerfile
ARG ALPINE_VERSION=3.21

FROM alpine:${ALPINE_VERSION} AS base
ARG ALPINE_VERSION
ARG BUILD_CHANNEL=dev
RUN echo "Base=$ALPINE_VERSION channel=$BUILD_CHANNEL"

# Stage kế thừa từ stage base.
FROM base AS child
RUN echo "Inherited build channel=$BUILD_CHANNEL"

# Stage độc lập: không tự kế thừa ARG của stage base.
FROM alpine:${ALPINE_VERSION} AS independent
ARG ALPINE_VERSION
ARG BUILD_CHANNEL
RUN echo "Independent base=$ALPINE_VERSION channel=${BUILD_CHANNEL:-unset}"
```

Các quy tắc:

1. `ARG` có hiệu lực từ **vị trí được khai báo trở đi** trong stage.
2. Stage bắt đầu bằng `FROM base` có thể kế thừa ARG đã được khai báo/tiêu thụ trong stage `base`.
3. Stage bắt đầu từ một image khác **không tự nhận** ARG khai báo trong stage độc lập trước đó; muốn dùng thì khai báo lại tại nơi cần.
4. Global ARG trước `FROM` dùng được khi chọn base image ở các dòng `FROM`, nhưng để dùng trong `RUN` của một stage thì cần khai báo lại.

Cần đặc biệt chú ý khi copy một Dockerfile multi-stage: một biến có trong stage build không có nghĩa nó sẽ xuất hiện trong stage runtime cuối cùng. Đây có thể là điều **mong muốn**, nhất là khi không cần mang các giá trị build vào image cuối.

## 6. `ARG` và `ENV` trùng tên: cái nào thắng?

Ví dụ:

```dockerfile
FROM alpine:3.21

ARG APP_MODE=dev
ENV APP_MODE=production

RUN echo "During build: $APP_MODE"
CMD ["sh", "-c", "echo Runtime: $APP_MODE"]
```

Trong bước `RUN` sau chỉ dẫn `ENV`, shell thấy giá trị `production`. Ở runtime, container mặc định cũng thấy `production`. Dù build với `--build-arg APP_MODE=staging`, `ENV APP_MODE=production` sẽ đặt giá trị môi trường được dùng ở các bước sau.

Nếu muốn **chủ động chuyển** một ARG sang ENV của image:

```dockerfile
FROM alpine:3.21

ARG APP_MODE=development
ENV APP_MODE=$APP_MODE
CMD ["sh", "-c", "echo APP_MODE=$APP_MODE"]
```

Khi build:

```bash
docker build --build-arg APP_MODE=staging -t promoted-env:staging .
docker run --rm promoted-env:staging
```

Image mới sẽ giữ `APP_MODE=staging` làm giá trị ENV mặc định. Đây là một hành động **cố ý làm giá trị build-time tồn tại ở runtime**.

### Khi nào nên và không nên làm vậy?

Phù hợp khi muốn đặt giá trị mặc định **không nhạy cảm** thực sự gắn với image, chẳng hạn:

- Phiên bản dữ liệu/tài nguyên được đóng gói.
- Chế độ ứng dụng mặc định mà tổ chức muốn đi cùng image.
- Metadata ứng dụng cần được truy cập bởi tiến trình runtime (đã cân nhắc loại thông tin và khả năng ghi đè).

Không phù hợp nếu chỉ cần build bằng proxy, token truy cập dependency, password hoặc key. Những giá trị đó không nên trở thành `ENV` của image.

**Khuyến nghị:** nhiều cấu hình phụ thuộc môi trường triển khai như hostname database, địa chỉ API và log level nên được cấp tại **runtime** thay vì khiến team phải build lại một image cho mỗi môi trường. Điều đó hỗ trợ mô hình **build một lần, triển khai cùng image đã kiểm thử ở nhiều nơi**.

## 7. Docker Compose: `build.args` khác `environment`

Compose thường là nơi sự nhầm lẫn xuất hiện rõ nhất, vì YAML có cả biến dùng lúc build và biến dùng lúc chạy.

Giả sử sử dụng Dockerfile ở phần thực hành. File `compose.yaml`:

```yaml
services:
  lab:
    build:
      context: .
      args:
        ALPINE_VERSION: ${ALPINE_VERSION:-3.21}
        BUILD_CHANNEL: ${BUILD_CHANNEL:-dev}
    image: arg-env-compose:demo
    environment:
      APP_MODE: ${APP_MODE:-production}
```

Chạy:

```bash
docker compose config
docker compose up --build
```

Giải thích:

- `build.args` truyền các giá trị **cho quá trình build image**; chúng tương đương mục đích `docker build --build-arg`.
- `environment` thiết lập biến môi trường **cho container được tạo**, ghi đè mặc định `ENV` của image nếu trùng tên.
- Biểu thức `${NAME:-default}` là cú pháp **nội suy biến của Docker Compose** từ môi trường gọi lệnh và/hoặc tệp cấu hình môi trường mà Compose sử dụng, không phải lệnh `ARG` trong Dockerfile.
- `env_file` của một Compose service cấp biến **runtime** cho container; không tự đồng nghĩa với `build.args`.
- Thay giá trị Compose `environment` có thể chỉ cần tạo lại container, còn thay `build.args` có thể yêu cầu build image lại để kết quả khác đi.

Trong dự án thật, hãy phân biệt ba nơi: tệp `.env` mà Compose dùng để nội suy YAML, cấu hình `build.args` cho builder và `environment`/`env_file` cho container runtime. Không coi các vị trí đó là một kho biến duy nhất.

**Bảo mật:** `docker compose config` có thể in ra giá trị biến đã nội suy, bao gồm dữ liệu nhạy cảm được cấu hình sai. Không dán nguyên đầu ra này vào issue hoặc pipeline log công khai.

### Tái sử dụng một image trên nhiều môi trường

Một cách triển khai phổ biến:

- CI build image đã kiểm thử, lưu vào registry với tag/digest rõ ràng.
- Staging và production kéo **cùng image digest**.
- Mỗi môi trường cấp `APP_MODE`, URL dịch vụ, tài nguyên, mount và secret ở runtime.
- Không sử dụng `ARG` cho dữ liệu nhất thiết phải thay đổi khi container đã được tạo.

Cách làm này hỗ trợ truy vết bản phát hành. Nó cũng tránh tình trạng “staging và production đều ghi version 1.0 nhưng thực chất đã build ra hai image khác nhau với cấu hình cứng khác nhau”.

## 8. Cache BuildKit và thay đổi giá trị biến

Dockerfile và BuildKit tận dụng cache để tránh chạy lại những bước đã có kết quả phù hợp. `ARG` và `ENV` có thể ảnh hưởng cache, nhưng không theo quy tắc đơn giản “mỗi khi đổi ARG thì mọi layer đều bị rebuild”.

Xét:

```dockerfile
FROM alpine:3.21

ARG BUILD_CHANNEL=dev
RUN echo "Packaging channel=$BUILD_CHANNEL" > /channel.txt

COPY app.sh /app.sh
CMD ["/bin/sh", "/app.sh"]
```

Nếu đổi `BUILD_CHANNEL` từ `dev` sang `qa`, bước `RUN` có sử dụng giá trị đó nên kết quả và cache liên quan có thể thay đổi. Những bước về sau phụ thuộc kết quả trước cũng có thể cần build lại. Một bước không phụ thuộc đầu vào vừa thay đổi có thể vẫn dùng cache, tùy cấu trúc build và khả năng phân tích của builder.

`ENV` còn là metadata của image; nếu đổi một ENV được sử dụng ở các bước sau, lệnh `RUN` phía sau có thể nhận giá trị khác và tạo filesystem khác.

### Cách tổ chức để tận dụng cache

Đối với ứng dụng Node.js, mẫu thường gặp:

```dockerfile
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY . .
CMD ["node", "server.js"]
```

Bước cài dependency được đặt trước bước copy toàn bộ mã ứng dụng để nó có thể được cache khi chỉ đổi source code và lockfile không thay đổi.

Nếu `ARG` chỉ dùng cho bước đóng gói cuối, nên khai báo và dùng nó gần chỗ cần thiết, tránh đưa các giá trị thường thay đổi vào trước những bước cài package tốn thời gian mà không cần.

**Phân biệt cache với ENV runtime:** ghi đè `APP_MODE` bằng `docker run -e` không làm Docker build lại image và không tạo lại cache; đó là thay đổi cấu hình của **lần chạy**, không phải của bản dựng.

## 9. Các ARG đặc biệt dành cho build đa nền tảng

BuildKit cung cấp một số tham số build được định nghĩa sẵn, thường gặp:

| Tên | Ý nghĩa |
| --- | --- |
| `BUILDPLATFORM` | Nền tảng nơi builder đang thực hiện build |
| `BUILDOS` / `BUILDARCH` / `BUILDVARIANT` | Thành phần hệ điều hành, CPU và biến thể của nền tảng build |
| `TARGETPLATFORM` | Nền tảng mục tiêu của image đang build |
| `TARGETOS` / `TARGETARCH` / `TARGETVARIANT` | Các thành phần của nền tảng đích |

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS tools

ARG TARGETPLATFORM
ARG TARGETARCH

RUN echo "Target: $TARGETPLATFORM (arch=$TARGETARCH)"
```

Các build arguments tự động này có sẵn trong phạm vi toàn cục của Dockerfile khi dùng BuildKit; nếu muốn đọc chúng từ các lệnh `RUN` trong stage, cần khai báo bằng `ARG` ở stage đó.

Có thể chọn nền tảng đích từ lệnh:

```bash
docker buildx build --platform linux/amd64 -t demo-platform:amd64 .
```

Ví dụ trên minh họa tùy chọn nền tảng; khả năng thực hiện build và chạy đúng nền tảng còn phụ thuộc builder, máy host, emulation và trình điều khiển Buildx. Không nên hiểu `ARG TARGETARCH` là một cơ chế tự động biến mã native AMD64 thành ARM64: mã biên dịch và dependency phải thực sự hỗ trợ nền tảng được chọn.

## 10. Vì sao không lưu mật khẩu vào `ARG` hoặc `ENV`?

Cả `ARG` và `ENV` đều không phải kênh bảo mật thông tin xác thực.

### Rủi ro khi dùng `ENV`

```dockerfile
# KHÔNG LÀM TRONG PRODUCTION
ENV DATABASE_PASSWORD=super-secret-value
```

Giá trị sẽ tồn tại trong cấu hình image và có thể được đọc bằng `docker image inspect` hoặc có mặt trong môi trường container. Bất cứ ai được phép truy cập image hoặc cấu hình môi trường tương ứng có thể nhìn thấy thông tin.

### Rủi ro khi dùng `ARG`

```dockerfile
# KHÔNG LÀM TRONG PRODUCTION
ARG API_TOKEN
RUN curl -H "Authorization: Bearer $API_TOKEN" https://example.invalid/api
```

Tưởng rằng `ARG` biến mất sau build nên an toàn là sai. Giá trị có thể lộ qua lịch sử image, metadata/provenance build, cache, log CI, script hoặc những file được ghi trong các bước build. Khi sử dụng remote builder hoặc hệ thống CI, số nơi tiếp cận metadata còn có thể nhiều hơn.

### Dùng BuildKit secret mount khi build cần secret

Ví dụ Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=package_token \
    test -s /run/secrets/package_token && \
    echo "Build step can access the supplied secret"
```

Build command:

```bash
docker build --secret id=package_token,env=PACKAGE_TOKEN -t secret-demo:lab .
```

Với cú pháp trên, builder đọc secret từ biến môi trường `PACKAGE_TOKEN` **của shell chạy lệnh build**, rồi gắn nó tạm thời tại `/run/secrets/package_token` **chỉ trong bước `RUN` được chỉ định**. Secret không tự trở thành một filesystem layer của image kết quả.

Để ví dụ chạy được, bạn phải đặt biến môi trường `PACKAGE_TOKEN` trong shell trước khi build bằng một giá trị thử không nhạy cảm hoặc nguồn secret được cho phép. Nếu biến rỗng/chưa có, `test -s` sẽ thất bại. Trong ví dụ, secret chỉ được kiểm tra tồn tại và **không được in ra**.

Tuy vậy, secret vẫn có thể lộ nếu chính lệnh `RUN` sao chép nó vào file của image, in ra log, gửi đến endpoint không đáng tin hoặc đưa vào artifact. Secret mount chỉ giảm nguy cơ bị giữ lại theo mặc định; trách nhiệm xử lý dữ liệu an toàn vẫn thuộc quy trình build.

### Secret ở runtime

Runtime secret nên được cấp qua cơ chế secret manager, secret mount, quyền truy cập được kiểm soát hoặc cơ chế phù hợp với nền tảng triển khai. Biến môi trường runtime có thể cần thiết cho một số ứng dụng, nhưng cũng có rủi ro bị in ra log, lộ qua inspect hoặc quy trình hỗ trợ. Không hardcode secret trong Dockerfile, Compose YAML được commit công khai hoặc shell history.

## 11. Những hiểu nhầm thường gặp

| Nhận định | Đánh giá | Giải thích |
| --- | --- | --- |
| “`ARG` và `ENV` chỉ khác cú pháp.” | Sai | Chúng có mục đích và vòng đời khác nhau |
| “`ARG` được truyền bằng `--build-arg` sẽ tự có trong container.” | Sai | Cần chủ động chuyển sang `ENV` hoặc cấp lại ở runtime |
| “`ENV` chỉ có tác dụng khi container chạy.” | Sai | Nó cũng có hiệu lực với các bước build phía sau |
| “`ARG` trước `FROM` dùng được ở mọi lệnh `RUN`.” | Sai | Cần khai báo lại ARG trong từng stage muốn tiêu thụ |
| “Dùng `ENV NAME=$NAME` sau `ARG NAME` khiến giá trị build trở thành mặc định runtime.” | Đúng | Đây là chủ đích chuyển giá trị vào image config |
| “Dùng `-e NAME=value` sẽ sửa image đã build.” | Sai | Nó áp dụng cho cấu hình container khi tạo |
| “Dùng `ARG` để truyền token luôn an toàn vì Docker không lưu biến ARG trong `Config.Env`.” | Sai | Có thể lộ qua history, provenance, cache, log hoặc file |
| “`ARG` thay đổi có thể ảnh hưởng cache build.” | Đúng | Tùy bước sử dụng giá trị và quan hệ phụ thuộc |
| “Stage mới bắt đầu bằng một base image độc lập tự kế thừa mọi ARG của stage trước.” | Sai | Phạm vi ARG phải được khai báo hoặc kế thừa từ stage cha |
| “Mọi giá trị nội suy trong `compose.yaml` đều là ARG.” | Sai | `build.args` là đầu vào build; `environment` là runtime |

## 12. Chẩn đoán lỗi ARG/ENV trong thực tế

### Lỗi A: biến có ở build nhưng trống khi chạy

**Triệu chứng:** `RUN echo "$BUILD_CHANNEL"` đúng nhưng `docker run IMAGE env` không thấy `BUILD_CHANNEL`.

**Nguyên nhân:** Giá trị chỉ tồn tại trong phạm vi `ARG` lúc build.

**Cách xử lý:** Nếu ứng dụng cần giá trị mặc định ở runtime và nó không nhạy cảm, chuyển có chủ đích bằng `ENV BUILD_CHANNEL=$BUILD_CHANNEL`. Nếu giá trị thuộc cấu hình của từng môi trường, dùng `docker run -e` hoặc Compose `environment` thay vì bake vào image.

### Lỗi B: biến dùng được trong `FROM` nhưng rỗng trong `RUN`

**Triệu chứng:** `FROM alpine:${ALPINE_VERSION}` hợp lệ, `RUN echo "$ALPINE_VERSION"` lại in trống.

**Nguyên nhân:** ARG được định nghĩa trong global scope trước `FROM` chưa được khai báo lại trong stage.

**Cách xử lý:** Thêm `ARG ALPINE_VERSION` ngay sau `FROM` của stage cần đọc.

### Lỗi C: giá trị runtime thay đổi nhưng file build vẫn cũ

**Triệu chứng:** chạy `-e APP_MODE=production` nhưng file `/app/build-info.txt` vẫn chứa giá trị `dev`.

**Nguyên nhân:** File đã được tạo trong `RUN` khi build; thay ENV runtime không chạy lại Dockerfile.

**Cách xử lý:** Nếu dữ liệu cần thay theo môi trường, tạo nó tại thời điểm ứng dụng khởi động hoặc cấp từ config/volume phù hợp; không trộn build-time artifact với runtime setting.

### Lỗi D: ARG bị ảnh hưởng bởi ENV cùng tên

**Triệu chứng:** build dùng `--build-arg APP_MODE=qa` nhưng sau `ENV APP_MODE=production`, bước `RUN` thấy `production`.

**Nguyên nhân:** ENV cùng tên có hiệu lực trong môi trường của lệnh build phía sau.

**Cách xử lý:** Đặt tên khác nhau cho build input và runtime setting nếu chúng mang ý nghĩa khác nhau, hoặc chủ động gán `ENV APP_MODE=$BUILD_DEFAULT_MODE` để tránh nhập nhằng.

### Lỗi E: đổi `compose.yaml` nhưng image không được build lại

**Triệu chứng:** sửa `build.args` rồi chạy một container cũ nhưng không thấy hiệu lực.

**Nguyên nhân:** `build.args` chỉ tác động khi build. Một image hoặc container hiện có không tự thay đổi vì file YAML sửa.

**Cách xử lý:** Chạy `docker compose up --build` hoặc quy trình build/recreate được tổ chức sử dụng; kiểm tra image tag/digest và container vừa được tạo.

### Quy trình kiểm tra ngắn

```bash
# Xác định daemon/context đang dùng.
docker context show

# Xem metadata ENV của image.
docker image inspect IMAGE --format '{{json .Config.Env}}'

# Xem cấu hình ENV trên một container cụ thể.
docker inspect CONTAINER --format '{{json .Config.Env}}'

# Xem history để điều tra các bước build (cẩn thận thông tin nhạy cảm).
docker image history IMAGE
```

Thay `IMAGE` và `CONTAINER` bằng tham chiếu thực tế. Không dán đầu ra chứa secret vào kênh công khai; ở một số môi trường cần thu thập bằng chứng mà không làm lộ giá trị.

## 13. Bài tập tự kiểm tra

**Bài 1.** Dockerfile có `ARG APP_PORT=8080`, rồi `CMD ["sh","-c","echo $APP_PORT"]`. Build với `--build-arg APP_PORT=9090`. Vì sao khi chạy container không chắc thấy `9090`? Sửa thế nào nếu đây là giá trị runtime mặc định không nhạy cảm?

**Bài 2.** Dockerfile khai báo `ARG BASE=alpine:3.21` trước `FROM ${BASE}`. Trong `RUN`, `$BASE` trống. Nêu cách sửa và giải thích phạm vi biến.

**Bài 3.** Một image có `ENV LOG_LEVEL=info`. Môi trường staging muốn `debug`, production muốn `warn`. Có cần build hai image không? Hãy viết hai lệnh `docker run` dùng cùng một image nhưng khác log level.

**Bài 4.** Một build pipeline dùng `--build-arg NPM_TOKEN=...` để cài package private. Vì sao không an toàn ngay cả khi image inspect không cho thấy biến `NPM_TOKEN` trong `Config.Env`? Nêu giải pháp với BuildKit.

**Bài 5.** Trong Compose, nhóm đổi `APP_MODE` trong `environment` nhưng không đổi `build.args`. Những phần nào của image/container có thể khác khi tạo lại service?

**Bài 6.** Dockerfile dùng `ARG CHANNEL=dev`, `ENV CHANNEL=prod` rồi `RUN echo "$CHANNEL"`. Dự đoán kết quả nếu build với `--build-arg CHANNEL=qa`. Làm thế nào để biến build và runtime không tranh chấp tên?

### Đáp án định hướng

1. `ARG` không tự tồn tại ở runtime. Có thể dùng `ARG APP_PORT=8080` rồi `ENV APP_PORT=$APP_PORT` nếu giá trị cần đi cùng image; hoặc cấp runtime bằng `-e APP_PORT=9090`.
2. Khai báo lại `ARG BASE` sau `FROM` để dùng trong stage.
3. Không cần hai image. Có thể dùng `docker run --rm -e LOG_LEVEL=debug IMAGE` và `docker run --rm -e LOG_LEVEL=warn IMAGE` (điều chỉnh lệnh chạy theo ứng dụng thật).
4. ARG có thể lộ qua metadata, history/provenance, log hoặc kết quả build; dùng BuildKit `RUN --mount=type=secret` và truyền secret bằng `docker build --secret`.
5. `environment` ảnh hưởng cấu hình container khi tạo; image không cần build lại nếu chỉ đổi runtime env. Cần tạo lại container/áp dụng cấu hình Compose đúng cách.
6. `RUN` thấy `prod` do `ENV` cùng tên. Dùng tên khác như `ARG BUILD_CHANNEL` và `ENV APP_CHANNEL=...`, chỉ chuyển giá trị khi có chủ đích.

## Kết luận

**`ARG` trả lời câu hỏi “cần tham số gì để tạo image?”; `ENV` trả lời câu hỏi “image định nghĩa biến môi trường mặc định nào cho bước build tiếp theo và container khi chạy?”** Hai chỉ dẫn có mối liên hệ nhưng không thể dùng thay thế hoàn toàn.

Khi viết Dockerfile, hãy xác định thời điểm biến được cần đến, phạm vi stage, khả năng ghi đè ở runtime và nguy cơ xuất hiện trong layer/metadata/cache. Dùng `ARG` cho lựa chọn build không nhạy cảm, `ENV` cho mặc định ứng dụng được phép nằm trong image, cấp cấu hình đặc thù môi trường tại runtime và dùng cơ chế secret chuyên dụng cho thông tin xác thực. Cách phân tách này giúp Dockerfile rõ nghĩa, build bằng BuildKit hiệu quả hơn và triển khai cùng image qua nhiều môi trường có khả năng kiểm soát và truy vết tốt hơn.
