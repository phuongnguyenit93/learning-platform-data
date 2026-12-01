# Tránh đưa bí mật vào ARG, lớp image và build context

> **Chương:** Xây dựng image  
> **Module:** DEVOPS_DOCKER_COMPOSE — khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; tạo stack phát triển/kiểm thử tích hợp có thể tái tạo.

Khi ứng dụng cần tải thư viện từ registry riêng, truy cập Git repository private hoặc dùng chứng chỉ nội bộ trong lúc build, nhóm phát triển thường phải cấp một loại thông tin xác thực cho quá trình xây dựng image. Cách đơn giản như đưa token vào `ARG`, ghi mật khẩu vào `ENV` hoặc `COPY . .` toàn bộ thư mục dự án có thể khiến bí mật xuất hiện trong **metadata, lịch sử image, layer, build cache, bản image đẩy lên registry hoặc dịch vụ build từ xa**. Xóa file bằng một lệnh `RUN rm` sau đó chưa chắc loại bỏ được dữ liệu đã ghi ở layer trước.

Bài học trình bày ranh giới giữa **build context**, **các bước build** và **image cuối**, cách Docker Compose chuyển build secrets cho BuildKit, và một bài thực hành chứng minh secret chỉ có mặt trong một bước `RUN`. Nội dung đặc biệt hữu ích khi xây image API, worker và test runner trong cùng stack Compose, nơi cả build và runtime đều có thể cần thông tin nhạy cảm nhưng tại **thời điểm khác nhau**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra các đường rò rỉ khi dùng `ARG`, `ENV`, `COPY`, `ADD`, `RUN`, log và cache.
2. Phân biệt Dockerfile/image layers với build context và giải thích vì sao `.gitignore` không bảo vệ build context.
3. Viết `.dockerignore` theo đúng phạm vi của context để ngăn các file nhạy cảm bị gửi vào builder.
4. Dùng **BuildKit secret mount** thông qua `build.secrets` trong Docker Compose, thay cho build argument chứa token.
5. Phân biệt secret **lúc build** với secret **lúc container chạy**, và biết khi nào dùng SSH mount thay cho secret file.
6. Kiểm tra cấu hình và image đã build, nhận biết giới hạn của cách kiểm tra, rồi xử lý nếu secret đã bị lộ.

**Điều kiện trước khi thực hành:** Docker Engine hoặc Docker Desktop chạy được, Docker Compose V2 hoạt động và có một terminal. Kiểm tra:

```bash
docker compose version
docker version
docker buildx version
```

`docker version` cần hiển thị cả Client và Server. Build secrets sử dụng các khả năng của **BuildKit**; các cài đặt Docker hiện đại thường đã tích hợp BuildKit/Buildx. Nếu môi trường dùng builder cũ hoặc chính sách CI riêng, kiểm tra lại tính tương thích trước khi chạy ví dụ.

## 2. Nhìn rõ đường đi của dữ liệu trong quá trình build

```text
Máy lập trình viên / CI runner
   |
   +-- Thư mục build context (.)
   |     +-- Source code, Dockerfile, package metadata
   |     +-- Nguy cơ: .env, private key, token file, .git/...
   |     +-- .dockerignore lọc những đường dẫn không cần gửi
   |
   +-- Build arguments (ARG)
   |     +-- Thích hợp: VERSION, TARGET_ENV không nhạy cảm
   |     +-- Nguy cơ: token xuất hiện ở history/provenance/build log
   |
   +-- BuildKit secrets / SSH agent forwarding
         +-- Được cấp riêng cho bước RUN cần sử dụng
         +-- Không tự trở thành layer hoặc ENV của image
                  |
                  v
            Builder (local hoặc remote)
                  |
                  +-- Các bước FROM, COPY, RUN tạo layers/cache
                  |
                  v
            Image cuối -> Registry -> Container runtime
                  |
                  +-- Nếu secret lọt vào layer/metadata:
                      người nhận image có thể khai thác nó
```

| Khái niệm | Bản chất | Rủi ro liên quan |
|---|---|---|
| **Build context** | Tập file mà builder có thể sử dụng khi chạy `docker build` hoặc `build.context` của Compose | File nhạy cảm bị gửi tới builder; có thể bị `COPY` vào layer |
| **`ARG`** | Tham số build; không giống runtime environment | Giá trị nhạy cảm có thể lộ qua metadata/history/provenance, log hoặc cách dùng trong `RUN` |
| **`ENV`** | Biến môi trường được ghi trong cấu hình image | Giá trị tồn tại trong image và container tạo từ image, dễ bị inspect |
| **Image layer** | Thay đổi filesystem được lưu như một phần của image/cache | Xóa file ở layer sau không xóa bản sao trong layer trước |
| **Build cache** | Kết quả trung gian để tái sử dụng build nhanh hơn | Layer chứa secret có thể tồn tại ở cache hoặc được chia sẻ/xuất ra nơi khác |
| **BuildKit secret mount** | File/biến bí mật được mount tạm cho một lệnh `RUN` | An toàn hơn nếu lệnh không sao chép/in secret vào image hoặc log |
| **Runtime secret** | Thông tin nhạy cảm được service nhận khi container chạy | Cần cơ chế khác với build secrets; không tự giải quyết bước pull/build |

**Nguyên tắc:** Secret cần cho **build** chỉ nên tồn tại ở bước build có nhu cầu thực tế. Secret cần cho **runtime** chỉ nên được cấp khi container chạy, với phạm vi quyền tối thiểu. Nếu một giá trị chỉ là cấu hình công khai như `APP_VERSION`, không cần dùng secret mount.

## 3. Vì sao `ARG` và `ENV` không phù hợp để chứa bí mật

### 3.1. Mẫu không an toàn: đưa token vào `ARG`

**Không áp dụng mẫu sau với token thật:**

```dockerfile
FROM alpine:3.20
ARG PRIVATE_REPO_TOKEN
RUN echo "Token trong build: $PRIVATE_REPO_TOKEN" > /tmp/build-note
```

Và khi gọi Compose:

```yaml
services:
  app:
    build:
      context: .
      args:
        PRIVATE_REPO_TOKEN: "KHONG-DUNG-TOKEN-THAT"
```

Ví dụ cố ý minh họa cách **không nên làm**:

- `ARG` không tạo cơ chế bảo mật. Tham số build có thể xuất hiện trong lịch sử build, metadata/provenance, log hoặc các công cụ vận hành, tùy cách sử dụng và cấu hình builder.
- Giá trị `PRIVATE_REPO_TOKEN` trong `compose.yaml` có thể bị commit vào Git, sao chép vào CI log hoặc hiển thị khi xem cấu hình.
- Lệnh `RUN` đã ghi secret ra một file trong filesystem của image; image/layer chứa bản sao đó ngay cả khi secret không còn là biến môi trường.
- Đổi tên `PRIVATE_REPO_TOKEN` thành một khóa khó đoán cũng không giải quyết nguy cơ.

Đừng sử dụng `--build-arg TOKEN=...`, `build.args` hoặc Dockerfile `ARG` làm kênh truyền thông tin xác thực. `ARG` phù hợp với tham số **không nhạy cảm** như phiên bản ứng dụng, chế độ tối ưu build, nhãn package hoặc cờ lựa chọn kiến trúc.

### 3.2. `ENV` còn lưu giá trị trong cấu hình image

**Ví dụ không an toàn:**

```dockerfile
FROM alpine:3.20
ENV API_TOKEN="KHONG-DUNG-TOKEN-THAT"
```

`ENV` ghi giá trị vào cấu hình image. Container dùng image đó có thể nhận biến mặc định, và người có quyền lấy image có thể kiểm tra metadata. Việc dùng `RUN unset API_TOKEN` trong một bước build sau **không xóa** giá trị `ENV` khỏi image. Cần thay đổi cấu hình build thay vì cố che giấu trong Dockerfile.

Đối với cấu hình không nhạy cảm cần dùng ở runtime, `ENV` có thể phù hợp. Đối với token, private key, mật khẩu DB hoặc khóa ký, hãy dùng cơ chế secret tương ứng ở **runtime**, không đóng gói sẵn vào image.

### 3.3. Nhúng token vào URL, lệnh shell hoặc log cũng có rủi ro

Một lỗi khác là viết lệnh tương tự:

```dockerfile
# Ví dụ PHẢN MẪU: không thay placeholder bằng token thật.
RUN git clone https://user:KHONG-DUNG-TOKEN-THAT@example.invalid/private/repo.git
```

Giá trị nhạy cảm có thể nằm trong Dockerfile, lịch sử lệnh, dòng log, URL được công cụ in ra hoặc file cấu hình Git lưu lại. Bọc chuỗi bằng dấu nháy, chuyển sang biến shell, hoặc sử dụng `set +x` chỉ giảm một số đường in log; chúng **không biến kênh truyền bằng ARG/URL thành an toàn**.

Tốt hơn: cấp credential bằng BuildKit secret mount/SSH mount và cấu hình công cụ dùng credential từ file/agent theo tài liệu chính thức. Không in secret, không bật shell tracing `set -x` quanh thao tác xác thực, và không ghi token vào output artifact.

## 4. Image layer: xóa file sau `COPY` chưa giải quyết rò rỉ

### 4.1. Dockerfile không an toàn

Giả sử thư mục dự án vô tình có file `private-key.pem`:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY . .
RUN rm -f private-key.pem
CMD ["sh", "-c", "echo app ready"]
```

Lệnh `COPY . .` có thể đưa `private-key.pem` vào layer. `RUN rm` tạo thay đổi ở **layer tiếp theo**, khiến file không còn nhìn thấy trong filesystem cuối, nhưng bản sao từ layer đã tạo trước đó vẫn có thể tồn tại trong image/cache. Người có quyền truy xuất layer hoặc image archive có thể phục hồi dữ liệu đó.

**Sai lầm thường gặp:** Chạy `docker run image ls /app` rồi không thấy file, sau đó kết luận secret không tồn tại trong image. Việc không nhìn thấy file ở filesystem cuối **không chứng minh** mọi layer đã sạch.

### 4.2. Các nguồn rò rỉ khác ngoài `COPY . .`

- `COPY credentials.json /app/` hoặc `ADD backup.tar.gz /app/` trực tiếp vào image.
- Lệnh `RUN` tạo `~/.npmrc`, `pip.conf`, `.netrc` hoặc SSH key từ biến bí mật rồi để lại file.
- Công cụ package manager tự ghi token vào file cấu hình hoặc cache cục bộ trong image.
- Kết quả của lệnh `RUN` chứa token trong report, artifact hoặc log build.
- Multi-stage build có stage trung gian từng chứa secret; image cuối có thể không sao chép layer đó, nhưng **cache và artifact trung gian** vẫn có nguy cơ nếu bị chia sẻ/đẩy lên registry.
- Xuất build cache ra registry hoặc cho phép người khác truy cập builder từ xa có thể mở rộng phạm vi ảnh hưởng.

Nếu cần cấp credentials để tải private dependency, ưu tiên secret mount tạm trong chính bước tải. Sau đó chỉ giữ **đầu ra không chứa thông tin xác thực** trong artifact/image.

### 4.3. Multi-stage giúp image gọn hơn nhưng không tự làm sạch secret

Multi-stage có ích để chỉ đưa file build cần thiết sang stage cuối:

```dockerfile
# Chỉ minh họa cấu trúc multi-stage, không có token.
FROM alpine:3.20 AS builder
WORKDIR /src
COPY . .
RUN mkdir -p /out && printf '%s\n' 'ok' > /out/result.txt

FROM alpine:3.20
COPY --from=builder /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

Tuy nhiên, nếu stage `builder` chứa private key, secret đó có thể nằm trong intermediate layers/cache hoặc log. Nếu secret bị sao chép vào `/out`, stage cuối **vẫn bị lộ**. Multi-stage là kỹ thuật kiểm soát artifact và tối ưu image; nó không thay thế secret management.

## 5. Build context: những file nào đang được gửi cho builder?

### 5.1. Context là đường dẫn do lệnh build xác định

Ví dụ trong Compose:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
```

`context: .` đặt thư mục hiện tại của project làm **gốc build context**. Trong Dockerfile, `COPY . .` có thể copy các file nằm trong context đã lọc bởi `.dockerignore`. Nếu project chứa `.env`, `id_rsa`, bản dump DB hoặc token file, những file đó có nguy cơ được gửi tới builder, kể cả khi ứng dụng không cần chúng.

Với `docker build -f deploy/Dockerfile .`, context vẫn là dấu `.` cuối lệnh, không tự chuyển thành thư mục `deploy`. Với Compose, `build.context` là phần quyết định phạm vi file được đưa vào build; đường dẫn `dockerfile` chỉ chỉ ra file hướng dẫn build.

Nếu build dùng **remote builder**, dữ liệu trong context có thể rời máy đang phát triển để đến máy build. Vì vậy loại bỏ file không cần thiết khỏi context vừa giảm thời gian truyền, vừa giảm nguy cơ phát tán.

### 5.2. `.gitignore` khác `.dockerignore`

| File | Mục đích | Không nên nhầm |
|---|---|---|
| `.gitignore` | Hướng dẫn Git bỏ qua các đường dẫn chưa được theo dõi | Không mặc nhiên ngăn Docker gửi file vào build context |
| `.dockerignore` | Loại trừ đường dẫn khỏi build context mà builder nhận | Không mặc nhiên ngăn Git commit secret |
| `compose.yaml` | Khai báo build context, Dockerfile, service và nguồn secrets | Không nên chứa token thật trong `build.args` hoặc biến nội suy |

Một file đã nằm trong Git history vẫn là vấn đề dù sau này thêm vào `.gitignore`. Tương tự, một file có thể bị Git ignore nhưng vẫn bị `COPY . .` nếu không bị `.dockerignore` loại khỏi context.

### 5.3. Ví dụ `.dockerignore` tối thiểu

Tạo `.dockerignore` **ở gốc build context**:

```dockerignore
.git
.env
.env.*
!.env.example
build-token.txt
**/*.pem
**/id_rsa
**/id_rsa.*
node_modules
coverage
*.log
```

Diễn giải:

- `.git`, các file `.env`, token, key và log không nên được gửi vào builder.
- `!.env.example` cho phép tài liệu mẫu không có bí mật nằm trong context.
- `node_modules`/`coverage` là dữ liệu dev, thường không nên được copy vào image nếu dự án tự cài/build dependency.
- Dấu `!` có thể tạo ngoại lệ, và **thứ tự các quy tắc** có thể làm file được đưa trở lại context. Cần review các dòng `!` để không vô tình đưa secret trở lại.

Quy tắc cần phù hợp từng dự án. Nếu có tệp cấu hình `.env.example` không nhạy cảm, giữ nó làm template; file `.env` thật nên nằm ngoài Git **và** build context. Đối với Dockerfile riêng có file ignore riêng theo cơ chế Docker hỗ trợ, bảo đảm bạn đang sửa **đúng** file ignore của build thực tế.

**Giới hạn của `.dockerignore`:** Nó lọc build context thông thường, không thu hồi credential đã commit vào Git, không lọc các secret do một lệnh khác cố ý tải từ mạng trong `RUN`, và không tự ngăn bạn đưa secret qua `ARG`. Cần phối hợp với cơ chế cấp secrets và kiểm soát artifact.

## 6. BuildKit secrets: cấp tạm thời cho một bước `RUN`

### 6.1. Vì sao secret mount phù hợp hơn `ARG`

BuildKit cho phép khai báo secret **từ nguồn bên ngoài build context** và mount nó tạm trong bước `RUN` cần dùng. Mặc định secret mount dạng file nằm tại `/run/secrets/<id>`; nó không tự biến thành `ENV` hay được lưu trong filesystem layer kết quả.

Ví dụ về ý tưởng:

```text
Nguồn secret ở máy build/CI secret store
       |
       v
Docker Compose build.secrets / BuildKit
       |
       v
RUN --mount=type=secret,id=repo_token
       |
       +-- /run/secrets/repo_token chỉ sẵn trong RUN này
       +-- Công cụ tải dependency sử dụng credential
       +-- Không copy/in credential ra image, artifact hay log
       |
       v
RUN kế tiếp và image cuối không tự có secret mount
```

**Cảnh báo về phạm vi:** Secret mount giúp bí mật không bị tự động đóng vào layer. Nếu chính lệnh `RUN` thực hiện `cp /run/secrets/repo_token /app/token.txt`, ghi nó vào log, lưu vào cấu hình package manager hoặc gói vào artifact, dữ liệu **vẫn rò rỉ**. Cần kiểm soát cách chương trình sử dụng secret trong bước build.

### 6.2. Tệp Compose dùng `build.secrets`

Một service build từ Dockerfile:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - repo_token
    image: myapp:dev

secrets:
  repo_token:
    file: ./repo-token.txt
```

Trong ví dụ:

- `build.secrets` cho phép **bước build** của service `app` sử dụng secret có tên `repo_token`.
- Khóa `secrets` cấp root khai báo nguồn file `./repo-token.txt` từ môi trường chạy Compose.
- `repo-token.txt` nên bị loại khỏi build context và Git, đồng thời được cấp từ nguồn quản lý secret thích hợp (local dev hoặc CI).
- Không khai báo `services.app.secrets` nên secret này **không tự được mount lúc container chạy**.

Đối với môi trường CI, file bí mật có thể được tạo tạm tại vị trí an toàn từ secret store theo vòng đời job. Đừng commit file chứa token và đừng đưa nội dung file vào Compose YAML.

### 6.3. Dockerfile nhận secret qua mount

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/repo_token; \
               echo "Co mount secret trong RUN (khong in gia tri)"'

CMD ["sh", "-c", "echo Image da build"]
```

`required=true` yêu cầu secret phải được cấp; khi thiếu, bước build sẽ thất bại thay vì âm thầm chạy mà không có secret. `test -s` chỉ kiểm tra file không rỗng; ví dụ này **không hiển thị hoặc sao chép giá trị secret**. Trong build thật, thay logic kiểm tra bằng công cụ tải private dependency sử dụng credential từ mount.

Một số công cụ hỗ trợ đọc file cấu hình trực tiếp từ đường dẫn secret. Ví dụ về **mẫu ý tưởng**, chỉ dùng khi công cụ và registry của bạn hỗ trợ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache curl

# /run/secrets/curl_config chứa tùy chọn xác thực của curl.
# URL bên dưới chỉ là placeholder, không chạy khi chưa có endpoint thật.
RUN --mount=type=secret,id=curl_config,required=true \
    curl --fail --silent --show-error \
      --config /run/secrets/curl_config \
      https://packages.example.invalid/private/archive.tar.gz \
      -o /tmp/archive.tar.gz
```

Trong ví dụ thực tế, cần kiểm tra cả nội dung gói tải về: **artifact không được chứa credential**. Tránh truyền token thành đối số dòng lệnh nếu có thể (ví dụ `curl -H "Authorization: Bearer TOKEN" ...`), vì đối số có thể bị quan sát trong tiến trình/log. Không sử dụng `set -x` quanh đoạn xác thực.

### 6.4. Dùng secret file và secret environment như nguồn

Khi thực hiện build trực tiếp qua Buildx, có thể cấp secret từ file hoặc environment:

```bash
# Ví dụ ID đồng nhất với RUN --mount=type=secret,id=repo_token.
docker buildx build --secret id=repo_token,src=./repo-token.txt .
```

Biến environment của CI cũng có thể là nguồn theo cú pháp secret env của Buildx; trong cả hai trường hợp, cơ chế được dùng là **`--secret`**, không phải `--build-arg`. Với Docker Compose, `build.secrets` và khai báo `secrets` là giao diện phù hợp để cấp secret khi chạy `docker compose build`.

Nếu token đến từ environment, nhớ rằng secret đã có trong môi trường tiến trình CI; chỉ những người/process được cấp quyền mới nên đọc được nó. Đừng in `env` hoặc `printenv` không lọc trong pipeline có secrets.

## 7. Phân biệt build-time secrets và runtime secrets trong Compose

Hai cơ chế có tên gần giống nhưng khác thời điểm cấp quyền.

| Trường | Thời điểm sử dụng | Đường đi |
|---|---|---|
| `services.app.build.secrets` | Khi **build image**, trong các bước `RUN --mount=type=secret` tương ứng | Từ nguồn secret của build tới builder |
| `services.app.secrets` | Khi **container chạy** | Secret được mount vào service/container runtime |
| `build.args` | Khi build, cho các tham số thường | **Không dùng cho secret** |
| `environment`/`env_file` | Tham số môi trường runtime; một số giá trị cũng tham gia nội suy Compose | Không thay thế cơ chế secrets cho password/token |

Ví dụ kết hợp (nguồn build và runtime độc lập):

```yaml
services:
  api:
    build:
      context: .
      secrets:
        - build_repo_token
    secrets:
      - runtime_db_password

secrets:
  build_repo_token:
    file: ./build-repo-token.txt
  runtime_db_password:
    file: ./runtime-db-password.txt
```

Đoạn cấu hình chỉ minh họa việc cấp secrets, chưa phải stack ứng dụng chạy độc lập (cần Dockerfile, cấu hình API/DB hợp lệ). Secret `build_repo_token` phục vụ bước build; `runtime_db_password` dành cho container được tạo sau đó. Không nên dùng cùng một token có quyền rộng cho cả hai mục đích.

**Quan trọng với `docker compose config`:** Lệnh này giúp xem mô hình Compose nhưng không phải công cụ kiểm toán mọi khả năng rò rỉ. Nếu bạn đưa secret vào `build.args` hoặc một biến nội suy, output hoặc log có thể phản ánh giá trị; tránh chia sẻ cấu hình đã render có dữ liệu nhạy cảm.

## 8. Thực hành: build image không chứa token của bài lab

Bài tập này cố ý dùng chuỗi **giả lập, không phải credential thật**. Ta tạo một secret file có nội dung vô hại, loại nó khỏi context và Git, dùng BuildKit mount chỉ trong bước `RUN`, rồi kiểm tra image đã tạo. Không cần truy cập private registry.

### 8.1. Cấu trúc thư mục

Tạo một thư mục riêng `compose-build-secret-lab` với các file:

```text
compose-build-secret-lab/
  compose.yaml
  Dockerfile
  .dockerignore
  .gitignore
  build-token.txt      # file giả lập secret, không commit
```

Tạo `build-token.txt` chứa đúng một dòng:

```text
demo-only-not-a-secret
```

Đây là **giá trị minh họa an toàn**, không dùng mật khẩu/token thật. Khi làm việc ở dự án thật, nguồn secret phải được lấy từ secret store hoặc quy trình cấp credential được phép.

### 8.2. Tạo `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN --mount=type=secret,id=build_token,required=true \
    sh -eu -c 'test -s /run/secrets/build_token; \
               echo "Build secret mount: OK (value hidden)"'

CMD ["sh", "-c", "echo Container started"]
```

Secret được kiểm tra ở bước `RUN` rồi không được ghi vào layer, log hoặc file artifact. Trong Dockerfile không có `ARG build_token`, `ENV build_token` hoặc `COPY build-token.txt`.

### 8.3. Tạo `compose.yaml`

```yaml
name: compose-build-secret-lab

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - build_token
    image: compose-build-secret-lab:local

secrets:
  build_token:
    file: ./build-token.txt
```

Ở đây tên `build_token` thống nhất giữa top-level `secrets`, `build.secrets` và `id` trong Dockerfile. Service **không có** `secrets` runtime, vì vậy sau khi build, token không tự xuất hiện tại `/run/secrets/build_token` trong container.

### 8.4. Tạo `.dockerignore` và `.gitignore`

`.dockerignore`:

```dockerignore
build-token.txt
.env
.env.*
!.env.example
.git
**/*.pem
```

`.gitignore`:

```gitignore
build-token.txt
.env
.env.*
!.env.example
```

**Tại sao BuildKit vẫn đọc được file?** `.dockerignore` chỉ ngăn `build-token.txt` được gửi dưới dạng **file trong build context**. Compose cấp nội dung file đó qua kênh **build secret riêng** khi xử lý `build.secrets`. Đây chính là ranh giới cần hiểu: không thể `COPY build-token.txt` từ context đã ignore, nhưng `RUN --mount=type=secret` vẫn đọc được secret được cấp đúng cách.

### 8.5. Build và quan sát

Trong thư mục bài lab:

```bash
docker compose config --quiet
docker compose build app
docker image inspect --format '{{json .Config.Env}}' compose-build-secret-lab:local
docker history --no-trunc compose-build-secret-lab:local
```

Kỳ vọng:

1. `docker compose config --quiet` thành công, chứng minh cấu hình Compose được chấp nhận.
2. Build hoàn thành và log có dòng `Build secret mount: OK (value hidden)`, **không chứa nội dung file**.
3. `docker image inspect` không hiển thị `build_token` như một biến môi trường do lab khai báo.
4. `docker history` có thể hiển thị lệnh `RUN --mount=type=secret...`, nhưng không chứa giá trị `demo-only-not-a-secret` do lab không nhúng giá trị này vào Dockerfile/lệnh.

Hãy phân biệt **chứng cứ** với **giới hạn kiểm tra**: `inspect` và `history` hữu ích để phát hiện một số sai sót, nhưng riêng chúng **không chứng minh tuyệt đối image và toàn bộ cache không chứa secret**. Để kiểm soát thực tế, cần review Dockerfile, context, thao tác với secret trong từng `RUN`, artifact, log và nơi xuất cache.

### 8.6. Kiểm tra container runtime

```bash
docker compose run --rm app
docker compose run --rm app sh -c 'test ! -e /run/secrets/build_token && echo "Build secret not mounted at runtime"'
```

Lệnh thứ hai được chạy trong container mới theo service `app` nhưng không có `services.app.secrets`; vì vậy file build secret không tự tồn tại ở runtime. Nếu bài lab được sửa để mount runtime secret, kết quả kiểm tra này có thể khác — khi đó phải đánh giá cấu hình mới.

### 8.7. Thử lỗi có kiểm soát

Sau khi build thành công, tạm thời **di chuyển** `build-token.txt` sang vị trí nằm ngoài thư mục bài lab, rồi thử:

```bash
docker compose build --no-cache app
```

Vì top-level secret nguồn file không còn, Compose hoặc BuildKit sẽ báo lỗi không đọc/cấp được secret. Khôi phục `build-token.txt` rồi build lại. Nếu muốn kiểm chứng điều kiện `required=true` độc lập, bạn cần thực hiện một build mà mount không được cấp; thao tác như vậy nên được thử riêng trên một cấu hình thí nghiệm, không sửa project thật.

Đừng dùng token thật để “test xem có bị lộ không”. Bài lab cần đủ để quan sát đường đi của build secret mà không tạo rủi ro cho credential sản xuất.

## 9. SSH mount và build từ Git private

Khi cần lấy source/dependency bằng SSH, BuildKit có hỗ trợ **SSH mount**. Nó cho phép bước build truy cập SSH agent/socket được cấp quyền mà không phải `COPY` private key vào image.

Ví dụ Compose rút gọn:

```yaml
services:
  app:
    build:
      context: .
      ssh:
        - default
```

Dockerfile minh họa bước cần SSH:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh \
    git clone git@github.com:example/private-repo.git /tmp/private-source
```

Đây là **ví dụ cấu trúc**, không chạy được nếu không có repository và SSH agent hợp lệ. Build host cần SSH agent đang hoạt động, builder được cho phép sử dụng agent, và SSH host key phải được xác minh bằng phương thức tin cậy phù hợp; **không** vô hiệu kiểm tra host key chỉ để build qua được. Cũng cần xem xét repository được clone có chứa secret hoặc dữ liệu không được phép đóng vào image hay không.

SSH mount và secret mount giải quyết hai kiểu xác thực khác nhau:

- SSH mount thuận tiện cho Git/SSH khi đã có agent/key phù hợp.
- Secret mount phù hợp cho token, certificate hoặc cấu hình mà công cụ có thể đọc từ file.

Nếu Docker cần truy cập một **remote Git build context** ngay trước khi chạy Dockerfile, luồng xác thực có thể cần cơ chế pre-flight Git authentication secrets/SSH được hỗ trợ bởi BuildKit. Không mặc định rằng một `RUN --mount=type=secret` ở bên trong Dockerfile có thể xác thực bước lấy remote context **diễn ra trước** chính Dockerfile đó.

## 10. Cache, provenance và các đường lộ không dễ thấy

### 10.1. Cache của bước dùng secret

BuildKit cố ý không dùng **nội dung secret** làm thành phần tự động để vô hiệu build cache. Nếu token thay đổi nhưng Dockerfile và input build khác giữ nguyên, bước `RUN` dùng secret có thể được lấy từ cache, tức là chưa chắc công cụ thực sự gọi lại registry bằng token mới.

Nếu cần chạy lại bước tương tác với hệ thống private vì credential hoặc nội dung đã thay đổi, hãy xác định chiến lược invalidation phù hợp, chẳng hạn build không dùng cache cho thí nghiệm hoặc một tham số **không nhạy cảm** dùng để thay đổi khóa cache. **Không đưa giá trị secret thật vào ARG để “ép” cache bust**.

### 10.2. Build cache và image provenance

Một pipeline có thể push image, cache hoặc build attestations tới registry. Tham số build, thông tin source và metadata có thể xuất hiện trong attestation tùy chế độ cấu hình, builder, môi trường CI và chính sách xuất artifact. Đây là một lý do nữa để tránh secret trong `ARG` dù image cuối không có `ENV` tương ứng.

Với builder từ xa hoặc shared CI runners, quyền đọc cache/log/artifact cũng cần được kiểm soát. Xóa file khỏi máy developer không thể đảm bảo đã xóa mọi bản sao trong cache remote hoặc registry đã đẩy đi.

### 10.3. Không để pipeline in secret khi debug

Những thao tác cần tránh quanh bước xác thực:

- In toàn bộ environment bằng `env`/`printenv` trong job có chứa secrets.
- Bật shell trace `set -x`, verbose HTTP headers hoặc verbose package manager nếu công cụ có thể in token.
- Gửi `docker compose config` đã chứa biến nội suy nhạy cảm lên log công khai.
- Dùng credential thật trong thông báo lỗi, URL, tên file hoặc build argument.
- Lưu cache/artifact trung gian có `.npmrc`, `.netrc` hoặc key mà không kiểm soát phạm vi truy cập.

Chỉ log tình trạng thành công/thất bại, status code cần thiết và dữ liệu đã được che; tuyệt đối tránh in giá trị secret để xác nhận file tồn tại.

## 11. Khi secret đã bị đưa vào image hoặc Git thì làm gì?

Nếu phát hiện token thật đã xuất hiện ở `ARG`, `ENV`, file trong context, layer hoặc log, coi đó là một **sự cố lộ credential** cho đến khi xác minh được phạm vi ảnh hưởng.

1. **Ngừng sử dụng credential cũ** và thu hồi/rotate token, API key, private key theo cơ chế của hệ thống cấp quyền. Việc xóa file khỏi image không tự vô hiệu thông tin đã lộ.
2. **Xác định đường phát tán:** Git commit/history, CI logs, build cache, image registry, bản backup, artifact, builder remote và người có quyền truy cập.
3. **Loại bỏ nguyên nhân trong Dockerfile/Compose/context:** chuyển sang BuildKit secret/SSH mount, cấu hình `.dockerignore` và `.gitignore`, ngừng dùng `ARG`/`ENV` chứa secret.
4. **Build lại và phân phối image sạch** với credential mới; kiểm tra các artifact được phép giữ và thu hồi các bản image/cache có chứa dữ liệu nhạy cảm theo quy trình tổ chức.
5. **Xem xét Git history** nếu secret đã được commit. Xóa ở commit mới không tự làm sạch lịch sử hoặc bản sao đã clone; xử lý theo quy trình bảo mật và phối hợp với người quản trị repository.
6. **Giám sát việc sử dụng credential cũ** và đánh giá quyền bị tác động, đặc biệt nếu token có quyền ghi hoặc quyền quản trị.

Không tự chạy các lệnh xóa cache/volume trên builder chung khi chưa biết dự án nào đang sử dụng chúng. Trong production, sự cố credential cần xử lý theo quy trình quản lý bí mật và kiểm toán của tổ chức.

## 12. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `RUN --mount=type=secret` không được nhận dạng | Builder/Dockerfile frontend chưa hỗ trợ hoặc BuildKit chưa bật đúng cách | Kiểm tra `docker buildx version`, Dockerfile syntax và builder được Compose sử dụng |
| `secret build_token: not found` hoặc lỗi đọc file | Chưa khai báo `build.secrets`, sai tên `id` hoặc file nguồn không tồn tại | So khớp `RUN id`, `build.secrets`, top-level `secrets` và đường dẫn file |
| File bị ignore, nhưng secret mount vẫn dùng được | Đây là hành vi **đúng**: mount cấp từ kênh riêng | Giữ `.dockerignore`; không `COPY` secret |
| `COPY .env` thất bại vì file không có trong context | `.dockerignore` loại file như dự định | Không bỏ ignore chỉ để đưa secret vào image; dùng secret mount/thiết kế runtime phù hợp |
| Secret vẫn xuất hiện trong history/log | Token được nội suy vào lệnh, ghi thành file, in bởi shell/công cụ hoặc đưa qua ARG | Bỏ đường truyền đó, rotate credential thật, review Dockerfile và pipeline |
| Token đổi mà build không gọi lại registry | Cache của bước `RUN` vẫn hợp lệ | Kiểm tra cache invalidation bằng đầu vào không nhạy cảm hoặc build không cache khi cần |
| Build thành công, container runtime không có `/run/secrets/id` | Secret chỉ được cấp bằng `build.secrets` | Nếu app cần secret lúc chạy, cấu hình runtime secrets riêng |
| Build context quá lớn hoặc có file nhạy cảm | `context` bao cả repository, `.dockerignore` thiếu/chưa đúng | Thu hẹp context, chỉnh ignore và review các ngoại lệ `!` |
| Build từ remote Git thất bại trước mọi `RUN` | Thiếu credential cho bước lấy context | Dùng cơ chế xác thực remote context/SSH pre-flight phù hợp |
| Image cuối không thấy secret nhưng nghi lộ | Secret có thể nằm ở layer/cache/provenance/artifact | Kiểm tra toàn bộ quy trình và rotate secret nếu đã dùng thật |

## 13. Checklist trước khi build và push image

- [ ] Trong Dockerfile không có `ARG`/`ENV` chứa token, mật khẩu, private key hoặc certificate riêng.
- [ ] Trong Compose không có `build.args` chứa credential, URL có token hay biến nội suy bí mật vào command build.
- [ ] `build.context` được giới hạn đúng phạm vi; `.dockerignore` loại `.env`, key, token, dump, cache và những file không cần thiết.
- [ ] `.gitignore` cũng loại credential file; không giả định ignore mới xóa được dữ liệu đã commit.
- [ ] Secret chỉ được cấp qua `build.secrets` hoặc SSH mount cho bước cần thiết; `RUN` không in/copy secret sang output.
- [ ] Build script/package manager không tạo artifact hay log chứa credential; quyền repo/token được giới hạn tối thiểu.
- [ ] Các secrets của build và secrets runtime được khai báo theo đúng thời điểm sử dụng.
- [ ] Đã kiểm tra `docker compose config`, `docker image inspect`, `docker history` và review các layer/cache/provenance theo rủi ro.
- [ ] CI/builder/registry chỉ cấp quyền đọc build logs, image, cache và artifact cho đối tượng cần thiết.
- [ ] Khi credential thay đổi, đã hiểu cách cache của BuildKit hoạt động; không dùng token làm cache-busting ARG.
- [ ] Nếu phát hiện lộ bí mật thật, đã thu hồi/rotate và xử lý các bản sao theo quy trình sự cố.

**Câu hỏi tự kiểm tra**

1. Vì sao `ARG PRIVATE_TOKEN` không nên dùng để truyền token khi build, dù `ARG` không giống `ENV` runtime?
2. Tại sao `COPY . .` rồi `RUN rm .env` vẫn có thể để lại dấu vết secret trong image?
3. Nếu file `.env` có trong `.gitignore` nhưng không nằm trong `.dockerignore`, builder có thể nhìn thấy file không?
4. Vì sao `build-token.txt` vẫn được Dockerfile đọc qua `RUN --mount=type=secret` khi file đó bị loại khỏi build context?
5. `services.api.build.secrets` và `services.api.secrets` khác nhau ở thời điểm cấp quyền nào?
6. Khi thay token trong secret file, vì sao một bước build có thể vẫn lấy từ cache?
7. Nếu token đã được push vào registry image rồi xóa khỏi Dockerfile, vì sao vẫn cần rotate credential?
8. Khi dùng private Git remote context, tại sao một secret mount bên trong `RUN` có thể đến quá muộn?

## Tài liệu tham khảo chính thức

- [Docker Build — Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Build — Build variables: ARG và ENV](https://docs.docker.com/build/building/variables/)
- [Docker Build — Build context và .dockerignore](https://docs.docker.com/build/concepts/context/)
- [Docker Compose — Build specification: secrets](https://docs.docker.com/reference/compose-file/build/#secrets)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Build — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/)
- [Docker Build checks — SecretsUsedInArgOrEnv](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/)
- [Docker Build — Build attestations](https://docs.docker.com/build/metadata/attestations/)
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/)

**Ghi nhớ:** Giữ bí mật **ngoài ARG/ENV**, **ngoài build context**, **ngoài layer/image/cache/artifact**, rồi chỉ cấp chúng cho bước cần sử dụng bằng **BuildKit secret hoặc SSH mount**. Đánh giá một lần build không chỉ ở việc container có chạy hay không, mà còn ở việc image và các artifact có an toàn để lưu trữ, chia sẻ và tái tạo hay không.
