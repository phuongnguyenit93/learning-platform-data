# Khai báo image có sẵn hoặc build từ Dockerfile cho từng service

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, mỗi service cần một container image để khởi chạy. Image có thể đã được build và phân phối từ registry, hoặc được tạo từ source code của dự án bằng Dockerfile. Compose cho phép khai báo hai cách này độc lập cho từng service trong cùng một file cấu hình, vì vậy một ứng dụng có thể kết hợp database image có sẵn, reverse proxy image có sẵn và các service ứng dụng được build tại chỗ.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào trường image và build trong Compose, cách chọn image có sẵn hoặc Dockerfile cho từng service, cách đặt tag, xác định build context và điều khiển quá trình build/pull.

Sau bài học, người học có thể:

- Phân biệt service dùng image có sẵn với service cần build từ source.
- Khai báo image, build hoặc kết hợp cả hai trong một service.
- Chọn đúng build context và Dockerfile cho từng service.
- Cấu hình build arguments, target stage, platform và cache ở mức phù hợp.
- Điều khiển việc pull image và build image bằng Docker Compose CLI.
- Kết hợp service ứng dụng tự build với service nền tảng lấy từ registry.
- Bảo vệ secret, SSH credential và build context trong quá trình build.
- Kiểm tra image được Compose sử dụng trước khi tạo container.

## 1. Vai trò của image và build trong một service

Một service Compose mô tả cách tạo và chạy container. Để tạo container, Compose cần biết image nào sẽ được sử dụng.

Hai trường quan trọng:

- **image** chỉ định tên image, tag hoặc digest mà service sử dụng.
- **build** mô tả cách tạo image từ build context và Dockerfile.

Có thể khai báo một trong hai trường hoặc cả hai:

| Khai báo | Ý nghĩa |
|---|---|
| Chỉ image | Dùng image đã có hoặc tải từ registry theo chính sách pull |
| Chỉ build | Build image từ source/context cho service |
| Cả image và build | Build từ context và dùng image làm tên/tag image đầu ra; hành vi pull/build còn chịu ảnh hưởng của pull_policy |

Compose xử lý từng service riêng. Ví dụ, database có thể dùng image PostgreSQL đã phát hành, trong khi api và worker được build từ Dockerfile trong repository.

## 2. Dùng image có sẵn với trường image

Khi image đã được build và đẩy lên registry, service chỉ cần khai báo image reference:

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD: example-password
    volumes:
      - database-data:/var/lib/postgresql/data

volumes:
  database-data:
~~~

Trong ví dụ:

- Compose dùng image postgres:16.
- Không có build context hoặc Dockerfile cho service này.
- Nếu image chưa có trong image store, Compose có thể pull image theo chính sách pull của service và phiên bản Compose.
- Volume giữ dữ liệu database qua vòng đời container.

Tên image có thể là:

- Image public như postgres:16.
- Image private như registry.example.com/team/api:1.4.2.
- Image nội bộ đã nạp bằng docker load.
- Image được tham chiếu bằng digest để khóa nội dung cụ thể.

Ví dụ tham chiếu digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest giúp tham chiếu nội dung image bất biến theo manifest tương ứng. Trong thực tế, thay chuỗi ví dụ bằng digest thật do registry cung cấp.

### Khi nào chọn image có sẵn?

Phù hợp khi:

- Service là phần mềm nền tảng đã được nhà cung cấp phát hành, như database, message broker hoặc reverse proxy.
- Image đã qua quy trình build, scan và phê duyệt của tổ chức.
- Source code không nằm trong repository triển khai.
- Muốn tách trách nhiệm build image khỏi trách nhiệm triển khai stack.
- Cần dùng một image đã được kiểm thử hoặc pin theo digest.

Không cần khai báo build cho service chỉ tiêu thụ image đã có.

## 3. Build image từ Dockerfile với trường build

Khi source code thuộc dự án và cần tạo image trong quy trình Compose, khai báo build:

~~~yaml
services:
  api:
    build: ./api
    ports:
      - "8080:8080"
~~~

Dạng rút gọn trên yêu cầu Compose dùng thư mục ./api làm build context. Theo quy ước thông thường, Dockerfile nằm ở ./api/Dockerfile.

Dạng đầy đủ giúp chỉ định rõ context và Dockerfile:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "8080:8080"
~~~

context xác định tập tin mà builder được phép tham chiếu trong quá trình build. dockerfile chỉ định file hướng dẫn build, được phân giải tương đối với build context trong cấu hình thông thường.

Khi không khai báo image, Compose tạo tên image cục bộ dựa trên project và service. Có thể xem image thực tế sau build bằng:

~~~bash
docker compose images
~~~

Nếu muốn tên image ổn định để dùng ở bước phát hành hoặc đẩy lên registry, nên khai báo thêm image.

## 4. Kết hợp image và build trong cùng service

Một service có thể vừa khai báo build vừa khai báo image:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Trong cấu hình này:

- Compose build image từ ./api.
- image là tên/tag dùng cho image đầu ra.
- Image có thể được dùng cục bộ, sau đó push lên registry theo quy trình phát hành.

Khi đồng thời có image và build, hành vi mặc định của Compose có thể thử pull image trước rồi build nếu image không có, tùy pull_policy và phiên bản Compose. Nếu muốn chỉ rõ ý định, khai báo pull_policy:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:dev
    pull_policy: build
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

pull_policy: build yêu cầu Compose build image thay vì ưu tiên pull image reference. Với môi trường production, hãy chọn chính sách nhất quán với quy trình phát hành và không dựa vào hành vi mặc định khi cả image lẫn build cùng được khai báo.

Nếu muốn triển khai đúng image đã phát hành, chỉ khai báo image và dùng tag/digest đã được phê duyệt. Nếu muốn build source tại môi trường triển khai, khai báo build cùng chính sách pull/build rõ ràng.

## 5. Một file Compose có thể kết hợp nhiều cách khai báo

Một ứng dụng thường có nhiều loại service. Ví dụ:

~~~yaml
services:
  proxy:
    image: nginx:1.27
    ports:
      - "80:80"
    depends_on:
      - api

  api:
    image: local/catalog-api:dev
    build:
      context: ./services/catalog-api
      dockerfile: Dockerfile
    environment:
      APP_ENV: development
    depends_on:
      - database

  worker:
    build:
      context: ./services/worker
      dockerfile: docker/Worker.Dockerfile
    environment:
      QUEUE_HOST: broker
    depends_on:
      - broker

  database:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD: local-only-password
    volumes:
      - database-data:/var/lib/postgresql/data

  broker:
    image: redis:7.4

volumes:
  database-data:
~~~

Trong ví dụ:

- proxy, database và broker dùng image có sẵn.
- api vừa khai báo image vừa khai báo build, nên image build có tag local/catalog-api:dev.
- worker chỉ khai báo build; Compose đặt tên image cục bộ theo project/service.
- Mỗi service có thể chọn cách cung cấp image riêng.

Các mật khẩu trong ví dụ chỉ để minh họa cú pháp. Không lưu credential production trực tiếp trong Compose file; hãy dùng secrets hoặc cơ chế quản lý cấu hình an toàn phù hợp.

## 6. Hiểu build context và đường dẫn Dockerfile

Build context là thư mục hoặc nguồn dữ liệu được gửi tới builder để xử lý các chỉ thị như COPY và ADD. Nó ảnh hưởng đến:

- Những file Dockerfile có thể sao chép vào image.
- Dung lượng dữ liệu cần gửi tới builder.
- Khả năng tái sử dụng cache.
- Nguy cơ vô tình đưa secret hoặc file không cần thiết vào quá trình build.

Ví dụ cấu trúc repository:

~~~text
project/
  compose.yaml
  services/
    api/
      Dockerfile
      .dockerignore
      pom.xml
      src/
    worker/
      docker/
        Worker.Dockerfile
      .dockerignore
      package.json
      src/
~~~

Compose:

~~~yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile

  worker:
    build:
      context: ./services/worker
      dockerfile: docker/Worker.Dockerfile
~~~

Với service worker, Dockerfile nằm trong docker/Worker.Dockerfile, còn build context là services/worker. Vì vậy, đường dẫn trong COPY được tính từ context, không phải từ thư mục chứa Dockerfile.

Ví dụ Dockerfile:

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
COPY src ./src
~~~

Các đường dẫn nguồn trên được tìm trong services/worker.

### Dùng .dockerignore

Mỗi build context nên có .dockerignore phù hợp:

~~~text
.git
node_modules
target
build
dist
.env
*.pem
*.key
~~~

Điều chỉnh danh sách theo công nghệ và nhu cầu build. .dockerignore giảm dữ liệu gửi tới builder, tránh đưa file không cần thiết vào context và hạn chế việc vô tình đóng gói credential.

Không loại bỏ một file chỉ vì tên của nó xuất hiện trong ví dụ; cần xác nhận Dockerfile không cần file đó cho build.

## 7. Chọn Dockerfile riêng cho từng service

Một repository có thể chứa nhiều Dockerfile:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: services/api/Dockerfile

  worker:
    build:
      context: .
      dockerfile: services/worker/Dockerfile

  scheduler:
    build:
      context: .
      dockerfile: services/scheduler/Dockerfile
~~~

Trong ví dụ, các service dùng chung repository root làm context nhưng chọn Dockerfile khác nhau. Cách này phù hợp khi các service cần dùng chung source hoặc thư viện trong repository.

Tuy nhiên, context ở repository root sẽ gửi nhiều file hơn. Nếu các service độc lập, nên thu hẹp context:

~~~yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile
  worker:
    build:
      context: ./services/worker
      dockerfile: Dockerfile
~~~

Chọn context nhỏ giúp build nhanh hơn, giảm phạm vi file có thể được tham chiếu và giảm nguy cơ gửi nhầm dữ liệu.

## 8. Truyền build arguments và chọn target stage

build.args truyền build argument vào Dockerfile. Ví dụ:

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_VERSION: "1.4.2"
        BUILD_MODE: "production"
~~~

Dockerfile:

~~~dockerfile
ARG APP_VERSION
ARG BUILD_MODE

FROM node:22-alpine
ARG APP_VERSION
ARG BUILD_MODE

LABEL org.opencontainers.image.version=$APP_VERSION
ENV APP_MODE=$BUILD_MODE
~~~

Build arguments thích hợp cho tham số build không nhạy cảm như phiên bản, cờ biên dịch hoặc tên môi trường. Không dùng ARG hoặc ENV để truyền password, token hay private key; chúng có thể xuất hiện trong metadata hoặc layer tùy cách sử dụng.

### Chọn multi-stage target

Dockerfile có thể có nhiều stage:

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN go build -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12 AS runtime
COPY --from=builder /out/api /api
ENTRYPOINT ["/api"]
~~~

Compose có thể chọn stage bằng build.target:

~~~yaml
services:
  api:
    build:
      context: ./api
      target: runtime
~~~

Nếu muốn build một target debug riêng, có thể khai báo service hoặc override riêng trỏ tới target tương ứng. Không cần thay Dockerfile chỉ để chuyển giữa stage nếu các stage đã được thiết kế rõ ràng.

## 9. Chọn platform cho service và build

Khi triển khai trên máy có kiến trúc CPU khác máy build, cần chú ý platform.

Service có thể yêu cầu platform:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    platform: linux/arm64
~~~

Với service build, có thể khai báo platform đầu ra trong cấu hình build khi builder hỗ trợ:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    build:
      context: ./api
      platforms:
        - linux/amd64
        - linux/arm64
~~~

Khả năng build nhiều platform phụ thuộc BuildKit, builder và cấu hình môi trường. Một số platform cần emulation hoặc builder chạy trên kiến trúc phù hợp. Không giả định image build trên amd64 luôn chạy native trên arm64.

Kiểm tra platform image:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' local/catalog-api:dev
~~~

## 10. Điều khiển pull và build bằng Docker Compose CLI

Các lệnh CLI thường dùng:

| Lệnh | Mục đích |
|---|---|
| docker compose pull | Pull image của các service có image reference |
| docker compose build | Build các service có cấu hình build |
| docker compose build api worker | Chỉ build các service được chỉ định |
| docker compose build --no-cache api | Build service mà không dùng cache build thông thường |
| docker compose build --pull api | Cố gắng pull base image mới hơn khi build |
| docker compose up -d | Tạo/cập nhật và chạy service |
| docker compose up -d --build | Build các service cần build trước khi khởi chạy |
| docker compose up -d --no-build | Không build image trong lần up đó |

### Chỉ pull image có sẵn

~~~bash
docker compose pull proxy database broker
docker compose up -d --no-build
~~~

Các service này cần có image reference. Nếu service chỉ khai báo build và không có image reference phù hợp, lệnh pull không thay thế được bước build.

### Chỉ build các service ứng dụng

~~~bash
docker compose build api worker
docker compose up -d --no-build
~~~

Quy trình này tách bước build khỏi bước chạy. Nó hữu ích trong pipeline muốn kiểm tra hoặc scan image sau build trước khi tạo container.

### Build và chạy trong một lệnh

~~~bash
docker compose up -d --build
~~~

Lệnh này thuận tiện trong môi trường phát triển. Trong production, có thể build và kiểm tra image ở pipeline riêng, đẩy image lên registry rồi triển khai bằng image tag/digest đã phê duyệt.

## 11. Hiểu pull_policy khi có image và build

pull_policy quyết định Compose xử lý việc lấy image từ registry như thế nào. Một số giá trị thường gặp:

- always: luôn pull image theo reference trước khi chạy.
- missing: chỉ pull khi image chưa có cục bộ; đây là hành vi mặc định phổ biến, với một số ngoại lệ như tag latest.
- never: không pull; yêu cầu image đã có cục bộ.
- build: build image từ source theo cấu hình build.

Ví dụ phát triển:

~~~yaml
services:
  api:
    image: local/api:dev
    pull_policy: build
    build:
      context: ./api
~~~

Ví dụ triển khai image đã phát hành:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    pull_policy: always
~~~

Chính sách thực tế cần phù hợp với phiên bản Compose đang sử dụng. Với môi trường offline, pull_policy: never có thể phù hợp nếu image đã được nạp hoặc build sẵn ở máy đích. Nếu image không tồn tại cục bộ, Compose sẽ không thể tự lấy image từ registry.

## 12. Build secrets và SSH cho service cần dependency riêng tư

Một số Dockerfile cần truy cập package registry hoặc Git repository riêng tư. Không đưa token hoặc private key vào build.args, ENV hay COPY.

Compose hỗ trợ khai báo build secret và SSH mount khi builder tương ứng hỗ trợ.

Ví dụ cấu hình secret:

~~~yaml
services:
  api:
    build:
      context: ./api
      secrets:
        - npmrc

secrets:
  npmrc:
    file: ./secrets/npmrc
~~~

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
~~~

Secret chỉ được mount cho bước RUN cần dùng. Không in nội dung secret ra log và không sao chép nó vào filesystem image.

Với SSH agent:

~~~yaml
services:
  api:
    build:
      context: ./api
      ssh:
        - default
~~~

Dockerfile có thể dùng:

~~~dockerfile
RUN --mount=type=ssh git clone git@example.com:team/private-library.git
~~~

Credential phải được cấp qua agent hoặc secret store của môi trường build. Giới hạn quyền của key và chỉ cấp cho job/build đáng tin cậy.

## 13. Build cache và tái lập kết quả

BuildKit có thể tái sử dụng cache giữa các lần build. Cấu hình build có thể khai báo cache source và destination:

~~~yaml
services:
  api:
    build:
      context: ./api
      cache_from:
        - type=registry,ref=registry.example.com/cache/api:build
      cache_to:
        - type=registry,ref=registry.example.com/cache/api:build,mode=max
~~~

Khả năng cache phụ thuộc builder và loại backend. Trong pipeline, cache giúp giảm thời gian build nhưng không thay thế việc pin dependency và kiểm tra artifact.

Để kết quả có thể tái lập:

- Pin base image bằng tag có quản lý hoặc digest khi cần độ ổn định cao.
- Khóa phiên bản dependency bằng lockfile.
- Tránh tải dependency không cố định từ nhánh thay đổi.
- Dùng build context gọn và .dockerignore rõ ràng.
- Ghi nhận image digest sau khi build/push.
- Tách build argument không nhạy cảm khỏi secret.

## 14. Kiểm tra cấu hình Compose trước khi build

Trước khi chạy, có thể kiểm tra danh sách service:

~~~bash
docker compose config --services
~~~

Xem cấu hình đã được Compose hợp nhất:

~~~bash
docker compose config
~~~

Lệnh này hữu ích để phát hiện lỗi YAML, biến môi trường chưa được thay thế hoặc đường dẫn cấu hình không như mong muốn. Cần cẩn thận khi xuất cấu hình đã resolve nếu file có chứa giá trị nhạy cảm.

Kiểm tra cấu hình build và service:

~~~bash
docker compose config --quiet
docker compose build --progress=plain api
docker compose images
~~~

--progress=plain giúp xem log build theo từng bước. Log có thể chứa thông tin mà script build in ra; không để Dockerfile in credential.

Sau build, kiểm tra image:

~~~bash
docker image ls
docker image inspect local/api:dev
~~~

Nếu image không có tên như dự kiến, xem image trong service, project name và output của docker compose images.

## 15. Những lỗi cấu hình thường gặp

**Đường dẫn context không đúng.** Compose không tìm thấy Dockerfile hoặc COPY không tìm thấy file vì context khác với dự kiến. Kiểm tra context và cấu trúc thư mục.

**Chọn sai Dockerfile.** Nhiều service dùng chung repository nhưng mỗi service cần Dockerfile khác. Khai báo build.dockerfile rõ ràng.

**Đưa quá nhiều file vào context.** Context ở repository root có thể gửi cả thư mục build output, .git, secret hoặc dependency cục bộ. Thu hẹp context và thêm .dockerignore.

**Khai báo image nhưng nghĩ Compose sẽ tự build source.** Trường image một mình chỉ tham chiếu image. Cần khai báo build nếu service phải được build từ Dockerfile.

**Khai báo build nhưng quên tag image cần phát hành.** Nếu muốn push hoặc tham chiếu image theo tên ổn định, khai báo image rõ ràng.

**Image tag trùng giữa các service.** Hai service có thể vô tình ghi đè hoặc dùng nhầm cùng tag. Chọn tên/tag riêng theo service và phiên bản.

**Nhầm build args với secret.** Build args không phải kênh truyền credential. Dùng secret mount hoặc SSH mount.

**Dùng pull_policy: never khi image chưa có.** Compose không pull image và service không thể khởi chạy nếu image chưa được nạp hoặc build.

**Build trên sai platform.** Image có thể được build cho kiến trúc không tương thích với máy chạy. Kiểm tra platform và metadata image.

## 16. Thực hành: Compose kết hợp image có sẵn và service tự build

Giả sử repository có cấu trúc:

~~~text
catalog-platform/
  compose.yaml
  api/
    Dockerfile
    .dockerignore
    src/
  worker/
    Dockerfile
    .dockerignore
    src/
~~~

Tạo compose.yaml:

~~~yaml
services:
  proxy:
    image: nginx:1.27
    ports:
      - "8080:80"
    depends_on:
      - api

  api:
    image: local/catalog-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
      target: runtime
    environment:
      APP_ENV: development

  worker:
    image: local/catalog-worker:dev
    build:
      context: ./worker
      dockerfile: Dockerfile
      args:
        WORKER_MODE: async

  database:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD: local-only-password
    volumes:
      - catalog-data:/var/lib/postgresql/data

volumes:
  catalog-data:
~~~

Trong cấu hình này:

- proxy và database dùng image có sẵn.
- api build từ ./api và gắn tag local/catalog-api:dev.
- worker build từ ./worker và gắn tag local/catalog-worker:dev.
- database lưu dữ liệu trong named volume catalog-data.

Build hai service ứng dụng:

~~~bash
docker compose build api worker
~~~

Kiểm tra image:

~~~bash
docker compose images
docker image inspect local/catalog-api:dev
docker image inspect local/catalog-worker:dev
~~~

Pull các image nền tảng:

~~~bash
docker compose pull proxy database
~~~

Khởi chạy stack mà không build lại:

~~~bash
docker compose up -d --no-build
~~~

Kiểm tra trạng thái và log:

~~~bash
docker compose ps
docker compose logs --tail=100 api worker
~~~

Khi muốn build lại service ứng dụng trong môi trường phát triển:

~~~bash
docker compose up -d --build api worker
~~~

## 17. Quyết định image hay build theo môi trường

Cùng một service có thể được triển khai theo hai chiến lược khác nhau tùy giai đoạn.

| Môi trường | Cách làm thường phù hợp | Lý do |
|---|---|---|
| Phát triển local | build hoặc image kết hợp build | Sửa source và build nhanh |
| CI | Build từ Dockerfile, scan và gắn tag theo commit/release | Tạo artifact có thể truy vết |
| Kiểm thử tích hợp | Dùng đúng image vừa build hoặc image theo digest | Kiểm thử artifact sẽ phát hành |
| Production | Thường chỉ khai báo image theo tag/digest đã phê duyệt | Tách build khỏi triển khai, kiểm soát nguồn image |
| Mạng cô lập | Dùng image đã nạp từ archive hoặc registry nội bộ | Không phụ thuộc registry Internet |

Không có một cách khai báo duy nhất phù hợp cho mọi service. Database và reverse proxy thường dùng image được duy trì riêng; service ứng dụng thường được build từ Dockerfile trong pipeline. Quan trọng là xác định rõ artifact nào được build, artifact nào được pull và image nào thực sự chạy.

## 18. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Một service chỉ khai báo image: postgres:16. Compose lấy image từ đâu và cần cấu hình gì nếu máy không có mạng?
2. Một service khai báo build: ./api nhưng không có image. Compose dùng context nào và image đầu ra được đặt tên ra sao?
3. Vì sao nên khai báo cả image và build cho service cần tạo image có tag ổn định?
4. Hai service trong cùng repository dùng hai Dockerfile khác nhau. Hãy viết cấu hình build.context và build.dockerfile phù hợp.
5. Vì sao COPY trong Dockerfile được tính tương đối với build context thay vì thư mục chứa Dockerfile?
6. Một service cần token để tải package riêng tư. Vì sao không truyền token qua build.args và nên dùng cơ chế nào?
7. Khi nào dùng docker compose pull, docker compose build, docker compose up --build và docker compose up --no-build?
8. Hai service vô tình dùng cùng image tag nhưng có Dockerfile khác nhau. Rủi ro là gì và cách đặt tag ra sao?
9. Vì sao production thường triển khai image theo digest hoặc tag phát hành thay vì build lại source trên máy production?
10. Một image được build cho linux/amd64 nhưng host là linux/arm64. Cần kiểm tra và xử lý gì?

## 19. Ghi nhớ

- image chỉ định image mà service sử dụng; build mô tả cách tạo image từ context và Dockerfile.
- Có thể dùng image có sẵn, chỉ build, hoặc khai báo cả image và build cho từng service.
- build.context xác định tập file builder được phép tham chiếu; build.dockerfile chọn Dockerfile dùng để build.
- Đường dẫn trong COPY được tính từ build context, không phải từ thư mục chứa Dockerfile.
- Dùng image để đặt tên/tag image đầu ra ổn định khi cần phát hành hoặc push lên registry.
- Dùng pull_policy để làm rõ Compose nên pull hay build khi cả image và build cùng xuất hiện.
- Build arguments dành cho tham số không nhạy cảm; dùng build secret hoặc SSH mount cho credential.
- Kiểm tra cấu hình bằng docker compose config, build đúng service và xác minh image trước khi triển khai.
- Phát triển có thể build tại chỗ; production thường dùng image đã được build, kiểm tra và phê duyệt trong pipeline.
