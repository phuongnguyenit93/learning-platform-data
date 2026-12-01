# Truyền build args và phân biệt với biến môi trường lúc chạy

Trong Docker Compose, cùng một chuỗi như `APP_MODE=production` có thể xuất hiện ở nhiều chỗ nhưng mang ý nghĩa hoàn toàn khác nhau. Nếu truyền nó qua `build.args`, giá trị phục vụ quá trình **xây dựng image**. Nếu khai báo qua `environment` hoặc `env_file` của service, giá trị được cung cấp cho **tiến trình chạy trong container**. Nhầm hai giai đoạn có thể khiến image build đúng nhưng ứng dụng thiếu cấu hình, hoặc khiến thông tin bí mật bị ghi vào image.

Bài thuộc chương **Xây dựng image** của module **DEVOPS_DOCKER_COMPOSE**. Sau bài này, bạn có thể truyền và kiểm tra build args một cách có chủ đích; phân biệt `ARG`, `ENV` trong Dockerfile với `build.args`, `environment`, `env_file`, `.env` trong Compose; và quyết định đâu là cấu hình cần cố định tại lúc build, đâu là cấu hình cần thay theo môi trường khi vận hành stack nhiều service.

## 1. Hai giai đoạn độc lập: build image và chạy container

```text
Compose file + biến dùng để nội suy
          │
          ├── services.app.build.args ────────┐
          │                                   ▼
          │                           Dockerfile ARG
          │                                   │
          │                         docker compose build
          │                                   │
          │                                   ▼
          │                              Docker image
          │                            (RUN, COPY, ENV...)
          │                                   │
          └── services.app.environment ──┐    │
              services.app.env_file ──────┼────┘
                                         ▼
                              Container được tạo/chạy
                                   (tiến trình app)
```

**Build time** là thời điểm Dockerfile được thực thi để tạo image. Những tham số như phiên bản thư viện, chế độ đóng gói asset hay nhãn bản build có thể được truyền vào bằng `ARG`. **Runtime** là thời điểm Docker Engine tạo container từ image; cấu hình như địa chỉ database, cổng lắng nghe nội bộ, mức log và tên môi trường thường được cấp bằng biến môi trường lúc chạy.

| Cơ chế | Nơi khai báo | Tác dụng chính | Có tự xuất hiện trong môi trường tiến trình container không? |
| --- | --- | --- | --- |
| Dockerfile `ARG` | `ARG BUILD_LABEL=dev` | Định nghĩa tham số khả dụng trong phạm vi của stage build | **Không.** Chỉ còn thấy nếu Dockerfile cố tình ghi nó vào artifact hoặc `ENV`, hoặc runtime khai báo một biến cùng tên. |
| Compose `build.args` | `build: { args: ... }` | Truyền giá trị cho `ARG` lúc build image | **Không**, trừ khi Dockerfile đưa giá trị vào image. |
| Dockerfile `ENV` | `ENV APP_HOME=/app` | Đặt biến có hiệu lực cho các lệnh build tiếp theo và mặc định ở runtime của image | **Có**, trừ khi bị override khi chạy. |
| Compose `environment` | `environment: { LOG_LEVEL: info }` | Cấp hoặc ghi đè biến của container khi tạo service | **Có**; không tự truyền vào Dockerfile `RUN`. |
| Compose `env_file` của service | `env_file: ./runtime.env` | Nạp biến từ tệp vào container | **Có**; không đồng nghĩa với `build.args`. |
| `.env` / CLI `--env-file` | Biến cho nội suy chuỗi `${NAME}` trong Compose | Cung cấp giá trị để Compose tính cấu hình | **Không tự động**; phải được tham chiếu qua `environment`, `env_file` hoặc `build.args` theo mục đích. |

Một lần `docker compose up` có thể khởi tạo container mà không build lại image đã có. Đổi biến runtime không bắt buộc phải build lại; ngược lại, đổi build arg mà không rebuild sẽ không biến image cũ thành image mới.

## 2. Hiểu `ARG` và `ENV` trong Dockerfile

Xét ví dụ:

```dockerfile
FROM alpine:3.20

ARG BUILD_LABEL=from-dockerfile
RUN printf '%s\n' "$BUILD_LABEL" > /opt/build-label

ENV RUNTIME_MODE=from-image

CMD ["sh", "-c", "echo BUILD_ARTIFACT=$(cat /opt/build-label); echo RUNTIME_MODE=$RUNTIME_MODE; echo ARG_AS_ENV=${BUILD_LABEL:-unset}"]
```

Trong Dockerfile này:

1. `ARG BUILD_LABEL=from-dockerfile` khai báo giá trị mặc định chỉ dùng lúc build, có thể được thay từ Compose.
2. `RUN ... > /opt/build-label` **cố tình ghi giá trị build vào tệp trong image** để phục vụ bài thực hành. Vì tệp là artifact đã được đóng gói, nội dung của nó tồn tại khi chạy container; đó **không phải** bằng chứng biến `ARG` còn tồn tại trong runtime environment.
3. `ENV RUNTIME_MODE=from-image` trở thành giá trị mặc định có trong image, khả dụng ở runtime.
4. `CMD` chạy sau khi container được tạo. Nó đọc tệp được tạo lúc build, in biến môi trường `RUNTIME_MODE` và thử đọc `BUILD_LABEL`. Nếu không có ai cấp `BUILD_LABEL` ở runtime, dòng cuối in `ARG_AS_ENV=unset`.

### Phạm vi của `ARG` và Dockerfile nhiều stage

`ARG` có phạm vi theo vị trí khai báo và build stage. Nếu một giá trị dùng để chọn base image trong `FROM`, có thể khai báo `ARG` trước `FROM`:

```dockerfile
ARG ALPINE_TAG=3.20
FROM alpine:${ALPINE_TAG} AS build

# Khai báo lại để có thể tham chiếu ARG này trong các lệnh của stage
ARG ALPINE_TAG
RUN echo "Building with Alpine ${ALPINE_TAG}"
```

`ARG` ở phạm vi toàn cục trước `FROM` có thể dùng trong chỉ thị `FROM`, nhưng không tự khả dụng cho mọi lệnh `RUN` trong stage nếu không được tiêu thụ/khai báo ở phạm vi stage tương ứng. Khi có nhiều stage độc lập, xem kỹ stage nào khai báo hoặc kế thừa `ARG`; đừng giả định giá trị truyền một lần sẽ hiện ở mọi stage và ở runtime.

Có thể chuyển build arg thành biến môi trường của image bằng:

```dockerfile
ARG APP_VARIANT=standard
ENV APP_VARIANT=${APP_VARIANT}
```

Đây là **một lựa chọn có chủ ý**: `APP_VARIANT` sẽ hiện trong môi trường container, kể cả khi Compose không khai báo `environment`. Tuy nhiên, giá trị bị cố định trong image cho đến khi runtime ghi đè, và có thể lộ trong metadata của image. Chỉ dùng cách này cho thông tin công khai, ổn định, thực sự cần là mặc định của image.

## 3. Cú pháp `build.args` trong Docker Compose

Compose truyền build arguments qua khóa `build.args` của service; Dockerfile phải có `ARG` phù hợp nếu muốn dùng giá trị đó trong các bước build.

**Dạng mapping** dễ review:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        BUILD_LABEL: "commit-a1b2"
        ASSET_PROFILE: "production"
        ENABLE_DOCS: "false"
```

**Dạng danh sách** cũng hợp lệ:

```yaml
services:
  api:
    build:
      context: .
      args:
        - BUILD_LABEL=commit-a1b2
        - ASSET_PROFILE=production
```

Những giá trị trông giống boolean hoặc số nên đặt trong dấu nháy ở YAML mapping để tránh bị parser diễn giải thành kiểu khác. Tên `ARG` phân biệt chữ hoa và chữ thường; khai báo `ARG BUILD_LABEL` trong Dockerfile thì nên truyền `BUILD_LABEL`, không phải `build_label`.

Khi đặt:

```dockerfile
ARG BUILD_LABEL=from-dockerfile
```

thì giá trị truyền rõ ràng từ `build.args.BUILD_LABEL` sẽ ghi đè mặc định `from-dockerfile`. Nếu không truyền giá trị, Dockerfile dùng mặc định đã khai báo. Đừng để `args` không có giá trị rồi trông chờ mọi CLI hoặc CI đều tự chọn một giá trị như nhau; nên truyền tường minh hoặc định nghĩa mặc định rõ ràng trong Dockerfile.

Trong lệnh build, có thể ghi đè giá trị cho một lần thực thi:

```bash
docker compose build --build-arg BUILD_LABEL=ci-run-42 api
```

`--build-arg` là tùy chọn cho **lần build đó**. Nó không tương đương `docker compose run -e BUILD_LABEL=...`, vốn chỉ đặt biến ở runtime của container.

## 4. Phòng lab tự chứa: nhìn thấy sự khác nhau bằng kết quả chạy

Tạo một thư mục thực hành riêng, ví dụ `compose-arg-env-lab`, và đặt vào đó **hai tệp** sau. Cần Docker Engine/Desktop đang chạy và plugin Docker Compose V2. Image `alpine:3.20` có thể cần truy cập registry trong lần build đầu tiên.

Tệp `Dockerfile`:

```dockerfile
FROM alpine:3.20
ARG BUILD_LABEL=from-dockerfile
RUN printf '%s\n' "$BUILD_LABEL" > /opt/build-label
ENV RUNTIME_MODE=from-image
CMD ["sh", "-c", "echo BUILD_ARTIFACT=$(cat /opt/build-label); echo RUNTIME_MODE=$RUNTIME_MODE; echo ARG_AS_ENV=${BUILD_LABEL:-unset}"]
```

Tệp `compose.yaml`:

```yaml
services:
  probe:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        BUILD_LABEL: "build-A"
    environment:
      RUNTIME_MODE: "dev"
```

Tệp Compose dùng giá trị literal để lần chạy đầu tiên không phụ thuộc `.env` hay biến shell của máy bạn. `probe` không publish cổng, không khai báo volume và không cần healthcheck, vì mục tiêu ở đây là kiểm tra nguồn gốc giá trị cấu hình, không vận hành ứng dụng server.

### Bước 1 — Kiểm tra mô hình và build image

Chạy từ thư mục chứa hai tệp:

```bash
docker context show
docker compose version
docker compose -p arg-env-lab-003 -f compose.yaml config --quiet
docker compose -p arg-env-lab-003 -f compose.yaml config
docker compose -p arg-env-lab-003 -f compose.yaml build probe
```

Trong kết quả `config`, kiểm tra `services.probe.build.args.BUILD_LABEL=build-A` và `services.probe.environment.RUNTIME_MODE=dev`. `config` giúp xem cấu hình mà CLI hiểu trước khi build; nó **chưa** chứng minh image tạo được hay container chạy đúng.

### Bước 2 — Chạy container và đối chiếu ba dòng

```bash
docker compose -p arg-env-lab-003 -f compose.yaml run --rm probe
```

Kết quả dự kiến:

```text
BUILD_ARTIFACT=build-A
RUNTIME_MODE=dev
ARG_AS_ENV=unset
```

`build-A` được truyền qua `build.args` lúc build, xuất hiện dưới dạng **nội dung tệp `/opt/build-label`**. `dev` đến từ `services.probe.environment` khi container được tạo và ghi đè `ENV RUNTIME_MODE=from-image`. Biến `BUILD_LABEL` bản thân nó không tồn tại ở runtime: `ARG_AS_ENV=unset`.

### Bước 3 — Chỉ thay runtime environment, không build lại

```bash
docker compose -p arg-env-lab-003 -f compose.yaml run --rm -e RUNTIME_MODE=qa probe
```

Kết quả:

```text
BUILD_ARTIFACT=build-A
RUNTIME_MODE=qa
ARG_AS_ENV=unset
```

Lệnh `run -e` chỉ ghi đè biến runtime cho container **tạm thời** này. Tệp build artifact không đổi vì image không được build lại. Tương tự, nếu chỉnh `environment.RUNTIME_MODE` trong Compose rồi tạo container mới, giá trị runtime sẽ đổi mà không cần dựng lại image.

### Bước 4 — Chỉ thay build arg và build lại

```bash
docker compose -p arg-env-lab-003 -f compose.yaml build --build-arg BUILD_LABEL=build-B probe
docker compose -p arg-env-lab-003 -f compose.yaml run --rm probe
```

Kỳ vọng:

```text
BUILD_ARTIFACT=build-B
RUNTIME_MODE=dev
ARG_AS_ENV=unset
```

Giá trị `build-B` tác động vào `RUN` trong quá trình build mới và thay nội dung artifact. Biến runtime `RUNTIME_MODE` vẫn là `dev` do Compose file không đổi. Nếu muốn ép build mới bỏ qua cache trong một bài chẩn đoán thật sự cần thiết, có thể dùng `docker compose build --no-cache`, nhưng không cần tùy chọn này cho mọi lần build thông thường.

### Bước 5 — Tạo biến runtime trùng tên `ARG`

```bash
docker compose -p arg-env-lab-003 -f compose.yaml run --rm -e BUILD_LABEL=runtime-only probe
```

Kỳ vọng:

```text
BUILD_ARTIFACT=build-B
RUNTIME_MODE=dev
ARG_AS_ENV=runtime-only
```

Lúc này `BUILD_LABEL` **có mặt ở runtime vì được truyền bằng `-e`**, không phải vì Docker tự mang `ARG` từ Dockerfile sang container. Quan sát tệp build vẫn là `build-B` cho thấy tên biến giống nhau không khiến hai giai đoạn tự đồng bộ.

### Bước 6 — Dọn bài thực hành

```bash
docker compose -p arg-env-lab-003 -f compose.yaml down
```

`run --rm` xóa các container một lần chạy sau khi chúng kết thúc; `down` dọn những network/container còn thuộc project. Image vừa build vẫn được giữ trong cache Docker, phục vụ lần thực hành sau. Nếu muốn xóa image, hãy xác minh đúng image và liệu stack khác có sử dụng hay không trước khi dọn. Bài lab không cần dùng `down --volumes`.

## 5. Nội suy biến Compose: `.env` không tự thành runtime environment

Để dùng các giá trị khác nhau theo môi trường, Compose thường nội suy biến vào những khóa liên quan:

```yaml
services:
  api:
    build:
      context: .
      args:
        BUILD_LABEL: "${BUILD_LABEL:-local-build}"
    environment:
      RUNTIME_MODE: "${RUNTIME_MODE:-development}"
```

Giả sử tệp `.env` phục vụ nội suy chứa:

```dotenv
BUILD_LABEL=commit-123
RUNTIME_MODE=staging
```

Nếu không có nguồn ưu tiên cao hơn ghi đè, giá trị hiệu lực sẽ là:

- `build.args.BUILD_LABEL = commit-123`: giá trị được truyền đến bước build image khi thực sự build.
- `environment.RUNTIME_MODE = staging`: giá trị cấp cho container khi được tạo.

Hai biến có nguồn từ `.env` nhưng đi đến **hai mục tiêu khác nhau** vì chúng được tham chiếu ở hai nhánh YAML khác nhau. Nếu xóa toàn bộ phần `environment` và chỉ giữ tệp `.env`, không thể mặc định kết luận `RUNTIME_MODE` sẽ được truyền vào container.

Nguồn nội suy có quy tắc ưu tiên: environment của shell thường có thể ghi đè giá trị trong `.env`; `--env-file` trên CLI có thể chọn tệp cung cấp giá trị nội suy. Khi cần kiểm tra chính xác những nguồn và giá trị đã được Compose dùng, hãy xem cấu hình hiệu lực:

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
```

Với các bản Compose hỗ trợ, `docker compose config --environment` cho thấy biến được dùng để nội suy. **Không đưa kết quả đầy đủ vào log công khai khi chứa token, mật khẩu hoặc endpoint nội bộ.**

### Ba khái niệm có tên tương tự

| Cách viết | Nơi dùng | Ý nghĩa |
| --- | --- | --- |
| Tệp `.env` ở thư mục dự án | Compose CLI đọc theo quy tắc cấu hình của CLI | Nguồn giá trị cho nội suy `${VAR}` trong YAML. |
| `docker compose --env-file ./ci.env ...` | Tùy chọn dòng lệnh của Compose | Chọn tệp môi trường cho quá trình nội suy, thay vì dựa vào nguồn mặc định phù hợp ngữ cảnh. |
| `services.api.env_file: ./runtime.env` | Khai báo trong service | Nạp biến vào **container khi chạy**, không tự thành `ARG` của Dockerfile. |

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: "debug"
```

Nếu `runtime.env` có `LOG_LEVEL=info`, giá trị `LOG_LEVEL` do `environment` khai báo sẽ ưu tiên hơn giá trị cùng tên từ `env_file`. Còn `ENV LOG_LEVEL=warn` trong Dockerfile (nếu image được build từ Dockerfile) chỉ là mặc định thấp hơn những giá trị runtime được Compose cung cấp.

Với `docker compose run -e LOG_LEVEL=trace api`, lần chạy đó nhận `trace`, ghi đè cấu hình `environment` trong ví dụ. Đừng nhầm **ưu tiên biến runtime** với **ưu tiên nguồn nội suy** của YAML; chúng là hai quá trình riêng.

## 6. Giá trị nào nên đưa vào build args?

Một nguyên tắc thực dụng: **build args phù hợp với giá trị thực sự làm thay đổi sản phẩm build; runtime env phù hợp với giá trị thay đổi cách cùng một image hoạt động ở từng môi trường.**

| Nhu cầu | Chọn cơ chế | Lý do |
| --- | --- | --- |
| Chọn phiên bản base image trong `FROM` | `ARG` trước `FROM`, truyền qua `build.args` | Phải biết từ lúc build. |
| Bật/tắt tính năng biên dịch hoặc profile tạo asset | `build.args` và `ARG` | Có thể thay đổi artifact; đổi giá trị thường cần rebuild. |
| Ghi nhãn commit công khai trong file asset/metadata | `build.args` nếu có `ARG` tiêu thụ giá trị | Thông tin build không nhạy cảm, có thể cần truy vết image. |
| Chọn host database của dev/test | `environment` hoặc `env_file` ở runtime | Cùng image nên chạy được ở nhiều môi trường. |
| Thay `LOG_LEVEL` khi kiểm thử | `environment` hoặc `docker compose run -e` | Không nên rebuild chỉ để thay mức log. |
| Chọn URL API cho JavaScript bundle được đóng gói sẵn | Tùy kiến trúc: build args nếu URL bị bake vào bundle; runtime config nếu app hỗ trợ nạp lúc chạy | Nếu thông tin bị nhúng vào asset tại build time, thay runtime env sau đó không tự sửa được bundle. |
| Password, API token, private registry credential dùng trong build | BuildKit build secret hoặc cơ chế xác thực registry thích hợp | Không đưa secrets vào build arg hoặc Dockerfile `ENV`. |
| Secret ứng dụng cần khi chạy | Runtime secret theo môi trường (hoặc secret store) | Không đóng gói thông tin nhạy cảm vào image. |

Nếu muốn cùng một image chạy tại dev, staging và production, hãy chuyển các giá trị phụ thuộc deployment như database URL, API key và mức log sang runtime config. Ngược lại, những thứ như target platform, bộ dependency, tính năng compile-time và asset đã được bake vào image cần được xử lý ở build time.

### Khả năng tái tạo build và caching

Thay `ARG` chỉ có tác dụng lên image sau **một lần build thực sự**. Docker/BuildKit có thể tái sử dụng cache cho các bước không bị ảnh hưởng; những bước tham chiếu build arg thường được xem xét lại khi giá trị đổi. Nhưng nếu Dockerfile không hề dùng arg, thay nó không buộc artifact phải khác. Khi chỉ thay `environment`, build cache/image không cần đổi.

Khi chạy stack:

```bash
# Build lại image trước khi chạy/recreate service
docker compose build api
docker compose up -d --force-recreate api

# Hoặc yêu cầu build trong lệnh up
docker compose up -d --build api
```

Đây là ví dụ cho service `api` ở một dự án thực có Dockerfile và cấu hình hợp lệ; không phải các lệnh tiếp tục lab `probe` phía trên. Nếu service đang chạy mà bạn chỉ thực hiện `docker compose build`, **container cũ không tự thay image** cho đến khi được tạo lại. Với nhiều service, cần quan tâm `depends_on`, healthcheck và chiến lược cập nhật để không làm gián đoạn dữ liệu.

## 7. Build args không phải kênh bí mật

Không truyền password hay token qua:

```yaml
# Ví dụ KHÔNG an toàn — không sử dụng trong dự án
services:
  api:
    build:
      context: .
      args:
        PRIVATE_TOKEN: "token-khong-duoc-hard-code"
```

Build arg có thể lộ qua quá trình build, history, cache, log hoặc metadata/provenance tùy builder và thao tác Dockerfile. Chuyển `ARG PRIVATE_TOKEN` thành `ENV PRIVATE_TOKEN=...` còn khiến token tồn tại trong cấu hình image. Việc xóa một tệp bí mật ở bước Dockerfile sau đó cũng không chắc loại bỏ bí mật khỏi các layer trước đó.

Khi thật sự cần bí mật trong giai đoạn build, dùng **BuildKit secrets** và không ghi giá trị vào layer. Ví dụ minh họa cơ chế, không thuộc lab bắt buộc:

```yaml
services:
  package-check:
    build:
      context: .
      secrets:
        - build_token

secrets:
  build_token:
    file: ./local-secrets/build_token
```

Đoạn Dockerfile tương ứng (dùng Dockerfile frontend hỗ trợ secret mount):

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

Lúc build, BuildKit cung cấp tệp secret tạm thời cho lệnh `RUN`; mount secret không phải một phần của image cuối theo cơ chế chuẩn. Dù vậy, lệnh `RUN` vẫn có thể tự ghi lộ secrets nếu lập trình viên cố tình copy hoặc in chúng ra. Tệp `./local-secrets/build_token` phải tồn tại, được bảo vệ và không commit vào Git; ví dụ này **không yêu cầu tạo hay lưu token thật**.

Secrets cho **runtime** lại được khai báo ở cấp service:

```yaml
services:
  api:
    image: alpine:3.20
    secrets:
      - runtime_token

secrets:
  runtime_token:
    file: ./local-secrets/runtime_token
```

Với cách triển khai Compose hỗ trợ secret từ file, container nhận secret tại đường dẫn phù hợp như `/run/secrets/runtime_token`. **`build.secrets` và `services.<name>.secrets` là hai cơ chế khác nhau**; khai báo một bên không tự cấp secret cho bên còn lại. Trong dự án thật, hãy cân nhắc quyền đọc, vòng đời xoay vòng khóa và cách ứng dụng nạp secrets an toàn.

## 8. Những lỗi thường gặp khi kết hợp Compose với Dockerfile

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `ARG` có giá trị lúc build nhưng `printenv` trong container không thấy | `ARG` không được tự đưa vào runtime env | Đây là hành vi đúng; nếu runtime cần giá trị, cấp bằng `environment` hoặc cố tình khai báo `ENV` cho dữ liệu không nhạy cảm. |
| Đổi `build.args` nhưng container vẫn in artifact cũ | Chưa build lại hoặc đang chạy container tạo từ image cũ | Chạy `docker compose build`/`up --build` rồi tạo lại container; xác minh đúng project, image và service. |
| Đổi `environment` mà build log không thay | `environment` chỉ cấp biến khi container chạy | Không đợi `RUN` trong Dockerfile đọc được runtime env; chuyển giá trị sang `build.args` khi thực sự cần cho build. |
| Biến đặt trong `.env` không có trong container | Tệp `.env` phục vụ nội suy; chưa được tham chiếu như biến runtime | Khai báo `environment: KEY: "${KEY}"` hoặc dùng `env_file` của service theo chính sách. |
| Giá trị `ARG` mặc định trong Dockerfile không được dùng | Compose truyền `build.args` cùng tên, ghi đè mặc định | Xem mô hình `docker compose config` và lệnh build `--build-arg`. |
| `ARG` dùng trong `RUN` sau `FROM` là rỗng | Khai báo `ARG` ở phạm vi khác, hoặc chưa khai báo lại trong stage | Kiểm tra vị trí `ARG` trước/sau `FROM` và từng stage của Dockerfile. |
| Build hoạt động local nhưng CI sử dụng giá trị khác | CI có nguồn biến nội suy, Compose file, plugin version hoặc tùy chọn build khác | Ghi nhận tên biến (không in secrets), CLI version, `-f`/`--env-file` và giá trị build arg công khai. |
| Build truyền token thành công nhưng scanner phát hiện token trong image | Dùng `ARG`/`ENV`/`RUN` không đúng cho secrets | Chuyển sang BuildKit secret hoặc credential mechanism phù hợp, xoay vòng token đã lộ và kiểm tra image/layer. |
| `docker compose config --quiet` đạt nhưng runtime lỗi | Compose chỉ xác nhận cấu hình hợp lệ, chưa thực thi build/app | Kiểm tra build log, Docker daemon, image, mounts, network, healthcheck và app logs. |

## 9. Quy trình đề xuất cho môi trường phát triển và CI

1. **Phân loại biến:** phân biệt biến tạo artifact, biến runtime, biến môi trường chỉ phục vụ nội suy Compose và secrets.
2. **Đặt mặc định hợp lý:** `ARG` với mặc định công khai trong Dockerfile; `environment` runtime có giá trị phát triển an toàn; không tạo mặc định chứa token thật.
3. **Khai báo rõ đầu vào build:** dùng `build.args` cho các biến cần thiết; pin base image/tag/digest phù hợp yêu cầu tái tạo. Tránh build arg không được Dockerfile sử dụng.
4. **Kiểm tra mô hình hiệu lực:** chạy `docker compose ... config --quiet`, rồi review đầu vào build và runtime khi cần; bảo vệ output có nội suy secrets.
5. **Build và chạy thử có kiểm soát:** `docker compose ... build`, tạo container mới, quan sát env và artifact của image; kiểm tra healthcheck, network và quyền volume nếu có nhiều service.
6. **Bảo toàn dữ liệu:** đổi build arg/image không phải lý do xóa named volume. Trước khi `down --volumes` hoặc chuyển schema database, sao lưu và thử phục hồi dữ liệu quan trọng.
7. **Đồng bộ pipeline:** ghi nhận phiên bản Compose/Engine, cung cấp build arg công khai từ metadata job và runtime env/secret từ hệ thống quản lý cấu hình; chạy kiểm thử tích hợp trên image đã chọn.

Ví dụ lệnh trong CI shell (ở project có service `api` và `ARG BUILD_LABEL`):

```bash
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml build --build-arg BUILD_LABEL="$GIT_COMMIT_SHA" api
docker compose -f compose.yaml run --rm -e RUNTIME_MODE=integration api
```

`GIT_COMMIT_SHA` trong ví dụ là metadata công khai do pipeline đặt; tên biến và cú pháp tham chiếu tùy CI/shell. Đây là ví dụ về cách tổ chức, **không phải lệnh có thể chạy nguyên xi ở mọi repository**. Với image dùng để phát hành, cần thêm chính sách tag/digest, quét lỗ hổng và kiểm thử theo dự án.

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Biết `build.args` chỉ gửi tham số vào quá trình build và Dockerfile phải có `ARG` tương ứng để sử dụng.
- [ ] Phân biệt `ARG` (build time), `ENV` của Dockerfile (mặc định tồn tại trong image) và `environment`/`env_file` của Compose (runtime).
- [ ] Giải thích được vì sao thay `environment` không thay artifact đã build, còn đổi build arg có thể cần rebuild image.
- [ ] Biết `docker compose run -e` ghi đè biến runtime cho lần chạy, không thay `ARG` của image đã tạo.
- [ ] Biết `.env` và `--env-file` phục vụ nội suy, không tự truyền tất cả biến vào container.
- [ ] Biết kiểm tra `docker compose config` và tránh chia sẻ output có giá trị môi trường nhạy cảm.
- [ ] Biết phạm vi `ARG` quanh `FROM` và trong multi-stage Dockerfile.
- [ ] Không dùng `ARG`/`ENV` để chuyển secrets; khi cần dùng BuildKit secret cho build và runtime secret cho ứng dụng.
- [ ] Biết khi nào cần `docker compose build`, `up --build`, tạo lại container và giữ dữ liệu volume.

**Câu hỏi 1:** Dockerfile có `ARG BUILD_LABEL=old` và `RUN echo "$BUILD_LABEL" > /opt/build-label`. Compose truyền `BUILD_LABEL=new` qua `build.args` và đã build lại. Container không được cấp biến `BUILD_LABEL` ở runtime. Kết quả đọc `/opt/build-label` và `printenv BUILD_LABEL` khác nhau thế nào? **Tệp chứa `new`, còn biến runtime không tồn tại.**

**Câu hỏi 2:** Cùng image được dùng ở dev và staging; chỉ `DATABASE_HOST` khác nhau. Có nên build hai image với `ARG DATABASE_HOST` không? **Thông thường không**: nên cấp `DATABASE_HOST` tại runtime để cùng image được tái sử dụng và không bake cấu hình môi trường vào artifact.

**Câu hỏi 3:** Pipeline cần token để tải dependency riêng trong bước build. `build.args.TOKEN` có an toàn không? **Không phải lựa chọn phù hợp.** Dùng BuildKit secret/credential được hỗ trợ và đảm bảo token không bị ghi ra layer, log hoặc artifact.

Khi thiết kế Compose, hãy quyết định **giá trị cần thiết vào thời điểm nào** trước khi chọn cú pháp. `build.args` giúp tạo đúng image; `environment` và `env_file` giúp chạy đúng container; các nguồn nội suy giúp tái sử dụng cấu hình giữa môi trường. Tách rõ ba trách nhiệm này giúp stack được build nhất quán, chạy linh hoạt và tránh làm lộ dữ liệu nhạy cảm.
