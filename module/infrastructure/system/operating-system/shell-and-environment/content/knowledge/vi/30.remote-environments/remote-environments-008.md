# Cấu hình lúc tạo image và cấu hình khi chạy container

## 1. Tại sao cùng một image có thể tạo nhiều container khác nhau?

Một nhóm xây ứng dụng trong **image container**, đẩy image lên registry rồi chạy cùng image ở máy phát triển, môi trường thử nghiệm và production. Mã nguồn và dependency trong image có thể giống nhau, nhưng URL dịch vụ, token, cấu hình mount, cổng công bố, giới hạn CPU/RAM và danh tính thực thi lại khác.

Nếu “đóng cứng” mọi thông tin vào image, mỗi thay đổi URL hay token sẽ đòi build lại và dễ để lộ bí mật trong layer. Ngược lại, nếu cài dependencies và biên dịch mỗi lần container khởi động, hệ thống có thể chậm, phụ thuộc mạng và khó tái hiện.

Phân biệt hai pha:

1. **Build time — lúc tạo image:** builder xử lý Dockerfile, build context, base image, dependencies, build arguments và tạo filesystem layers cùng image metadata.
2. **Run time — lúc tạo/chạy container:** runtime lấy image làm nền rồi áp cấu hình lúc khởi tạo container: biến môi trường, mounts, network, user, resource limits, command/arguments và secret injection.

```text
Source + Dockerfile + dependencies
                 |
               Build
                 v
             image:app-v1
               /     \
              /       \
     staging container   production container
       APP_ENV=test        APP_ENV=production
       test storage        production storage
       staging token       production token
```

**Image là mẫu có thể dùng lại; container là instance có cấu hình và trạng thái riêng.**

Bài **“Cấu hình lúc tạo image và cấu hình khi chạy container”** thuộc chương **Môi trường từ xa** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nó gắn với mục tiêu chung: làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và tiến trình trên nhiều nền tảng, phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

**Sau bài học, bạn sẽ:**

- Phân biệt `ARG`, `ENV`, `RUN` trong Dockerfile với `docker run -e`, `--env-file`, `--mount`, `--user` và orchestrator settings.
- Chỉ ra thông tin nào chỉ tồn tại khi build, thông tin nào nằm trong **image config**, thông tin nào chỉ xuất hiện khi **container được tạo**.
- Hiểu `CMD`/`ENTRYPOINT`, shell/exec forms, lệnh khởi động, PID 1, tín hiệu và exit status.
- Giảm rủi ro lưu secrets, endpoint hoặc trạng thái phụ thuộc môi trường vào image.
- Thiết kế **một artifact cho nhiều môi trường**, có test build/run độc lập và checklist vận hành.

> **Phạm vi ví dụ:** Dockerfile/Docker CLI và Docker Compose là ví dụ chính; các OCI runtimes/orchestrators khác có chức năng tương đương nhưng syntax có thể khác. Các đoạn lệnh chỉ có tính giáo dục, không yêu cầu chạy trên image/container production.

## 2. Vòng đời: build context → image → container process

```mermaid
flowchart TD
    A["Source + Dockerfile + context"] --> B["Builder"]
    G["ARG + base image"] --> B
    S["Secret/SSH mounts khi build"] --> B
    B --> I["Image: filesystem layers + config"]
    I --> R["Container create/start"]
    C["Env, mounts, user, network, limits"] --> R
    R --> P["Process PID 1 và các process con"]
    P --> O["Stdout/stderr + exit status"]
    V["Volume/bind mounts"] <--> P
```

### 2.1. Image không phải process đang chạy

Image thường có filesystem layers và image config: environment defaults, working directory, user, entrypoint, command, exposed ports và metadata khác. Image có thể được đẩy lên registry hoặc tham chiếu qua tag/digest. **Build image không tự chạy ứng dụng**.

Container runtime kết hợp image và runtime configuration để tạo filesystem view, isolation và process. Cùng image có thể có nhiều instance với mount, environment, network và resource limits khác nhau.

### 2.2. Build artifact và trạng thái có thể thay đổi

Tag có thể được gán lại, còn digest gắn với nội dung image manifest cụ thể. Container thường có một writable filesystem layer bên trên image layers, trừ khi được cấu hình read-only; mounts có vòng đời và quyền khác.

**Image immutable không đồng nghĩa mọi file trong container đều bất biến.** Process có thể ghi vào writable layer hoặc volume. Khi xóa rồi tạo container mới, dữ liệu chỉ nằm ở writable layer cũ có thể không còn. Dữ liệu cần bền vững phải có **volume/storage strategy riêng**.

## 3. Ma trận những gì được giữ lại sau build

| Cấu hình/thao tác | Có hiệu lực khi build? | Có lưu trong image? | Có dùng khi container chạy? |
|---|---|---|---|
| `FROM` | Chọn base image và stage | Filesystem và metadata từ base | Có, trong final image |
| `COPY/ADD` | Sao chép nội dung vào build stage | Có, nếu thuộc final image hoặc được copy sang final | File có thể dùng được |
| `RUN` | Thực thi trong build step | Filesystem changes được snapshot theo layer/build stage | **Không** chạy lại lệnh RUN khi start |
| `ARG NAME=...` | Build parameter trong scope | Không tự là runtime ENV; có thể lộ qua metadata/history/provenance | Không tự xuất hiện nếu không chuyển tiếp |
| `ENV NAME=value` | Đặt environment cho các build steps tiếp theo | **Có**, trong image config | Là default runtime, có thể override |
| `RUN export NAME=x` | Chỉ trong shell/process của RUN đó | Không tự lưu như environment của bước sau | Không tự tồn tại |
| `WORKDIR /app` | CWD cho bước sau | **Có**, image config | CWD mặc định nếu không override |
| `USER app` | User mặc định cho các bước phù hợp | **Có**, image config | User mặc định nếu không override |
| `CMD` | Ghi default command | **Có**, image config | Được dùng/override khi start |
| `ENTRYPOINT` | Ghi entrypoint | **Có**, image config | Được dùng/override khi start |
| `EXPOSE 8080` | Ghi thông tin cổng dự kiến | **Có**, metadata | **Không tự publish** ra host |
| `VOLUME /data` | Khai báo điểm mount dự kiến | **Có**, metadata | Có thể phát sinh anonymous volume theo runtime, không phải persistent storage policy đầy đủ |
| `docker run -e NAME=value` | Không | Không thay image | Có trong container tạo từ lần run đó |
| `docker run --mount ...` | Không | Không thay image | Mount hiện diện cho instance được tạo |
| `docker run --memory ...` | Không | Không thay image | Runtime resource policy nếu OS/runtime hỗ trợ |

**Không có nghĩa mọi giá trị trong build ARG đều bí mật:** build args có thể xuất hiện trong lịch sử build, cache metadata hoặc provenance/attestations. **Tuyệt đối không coi ARG là nơi cất secrets.**

### 3.1. Một hiểu lầm điển hình

```dockerfile
FROM alpine:3.21
RUN export MY_MODE=staging
RUN printf 'MY_MODE=%s\n' "$MY_MODE"
CMD ["printenv", "MY_MODE"]
```

Trong Dockerfile này, `RUN export MY_MODE=staging` được thực thi trong **process build-step riêng**. Nó không lưu biến `MY_MODE` vào metadata image. Bước `RUN` tiếp theo và container runtime **không mặc định thấy** giá trị ấy; lệnh `printenv` cuối có thể trả nonzero vì thiếu biến.

Nếu muốn **runtime default**, dùng `ENV`. Nếu chỉ muốn **build parameter**, dùng `ARG`. Nếu muốn **giá trị thay đổi giữa deploy**, inject tại run time thay vì làm mới image.

## 4. Dockerfile parser, shell build và container process là ba tầng khác nhau

Dockerfile **không phải file Bash**. Instruction `FROM`, `ARG`, `ENV` do Dockerfile frontend/builder hiểu; shell chỉ xuất hiện khi instruction chọn shell-form (ví dụ `RUN echo hello`), hoặc khi runtime thực thi shell-form `CMD/ENTRYPOINT`.

```dockerfile
# Ví dụ mang tính giáo dục; base tag cần được dự án pin/review.
FROM alpine:3.21
ARG APP_VERSION=dev
ENV APP_HOME=/opt/demo
WORKDIR /opt/demo
RUN printf 'version=%s\n' "$APP_VERSION" > version.txt
CMD ["cat", "/opt/demo/version.txt"]
```

**Build:** shell trong `RUN` xử lý `$APP_VERSION` và redirect `>`. File `/opt/demo/version.txt` là kết quả của build step. **Runtime:** `CMD` lưu cấu hình để runtime chạy `cat` sau này, không tự chạy khi build. Image vẫn có thể build thành công nhưng lỗi lúc start nếu file/quyền/executable không phù hợp.

### 4.1. Shell form và exec form không giống nhau

```dockerfile
# Shell form, mặc định thường chạy /bin/sh -c trên Linux:
RUN echo "Building..."

# Exec form, JSON array; không nhờ shell parse operator:
RUN ["sh", "-c", "echo Building..."]

# Exec form của runtime command:
CMD ["my-server", "--port", "8080"]

# Shell form: runtime dùng shell theo quy tắc của image:
# CMD my-server --port "$PORT"
```

Với **exec form**, mỗi phần tử JSON array là một argument; shell không tự expand `$PORT`, `*`, `&&`, `|`. Với **shell form**, command string có shell parsing/expansion và tạo thêm process shell trong một số cấu hình. Lựa chọn sai làm mất signal handling hoặc đưa user input vào lệnh được parser hiểu như mã.

### 4.2. Vai trò của `SHELL` và khác biệt Windows

Dockerfile có instruction `SHELL` để đổi default shell dùng cho shell-form instructions sau đó. Trên Linux mặc định phổ biến là `["/bin/sh", "-c"]`; trên Windows containers có quy tắc mặc định khác và có thể cấu hình PowerShell/CMD.

Không copy `RUN export X=y` kiểu POSIX sang Windows image và nghĩ nó chạy đúng. PowerShell dùng `$env:X`; CMD dùng `set "X=y"`. Nhưng ngay cả trên Windows, **biến chỉ set trong process RUN đó không tự được lưu** thành runtime default nếu không có `ENV` hoặc cấu hình tương ứng.

### 4.3. Shell tại build time không phải shell mà ứng dụng dùng khi chạy

Một image có thể dùng shell để cài dependency trong `RUN`, nhưng sau cùng khởi động executable trực tiếp qua exec-form `ENTRYPOINT`. Một distroless image thậm chí có thể **không có shell trong final stage**. Đừng kỳ vọng `docker exec container sh` hoạt động chỉ vì Dockerfile trước đó từng có shell.

## 5. `ARG`: tham số dành cho quá trình build

`ARG` khai báo một **build argument**: giá trị default hoặc giá trị builder nhận khi `docker build --build-arg`. Build args thường dùng để lựa chọn phiên bản dependency, tham số compile hoặc target platform. Chúng **không tự trở thành environment lúc container chạy**.

```dockerfile
FROM alpine:3.21

ARG APP_VERSION=local
RUN printf 'version=%s\n' "$APP_VERSION" > /version.txt

CMD ["cat", "/version.txt"]
```

```sh
# Ví dụ cú pháp, chỉ thực thi trong workspace demo có Dockerfile này:
docker build --build-arg APP_VERSION=1.2.3 -t demo-config:1.2.3 .
docker run --rm demo-config:1.2.3
```

Kết quả kỳ vọng khi runtime là nội dung file `/version.txt` được tạo lúc build. Nếu bạn chạy `docker run -e APP_VERSION=9.9 ...` trên cùng image, **file đã build không tự thay** — biến môi trường mới không quay ngược thời gian để chạy lại `RUN`.

### 5.1. Phạm vi của `ARG` trong nhiều build stage

```dockerfile
ARG BASE_TAG=3.21
FROM alpine:${BASE_TAG} AS builder
ARG APP_VERSION=dev
RUN printf '%s\n' "$APP_VERSION" > /build-version

FROM alpine:3.21
COPY --from=builder /build-version /build-version
CMD ["cat", "/build-version"]
```

`ARG` **trước FROM** có thể dùng trong `FROM`; muốn dùng một global ARG **trong** các instructions sau `FROM` thì phải khai báo lại trong scope stage theo quy tắc Dockerfile. ARG khai báo trong một stage không mặc định có cùng scope ở một stage hoàn toàn độc lập (trừ những quy tắc kế thừa stage).

Việc `COPY --from=builder` lấy file **đã được tạo từ giá trị build arg**, không có nghĩa bản thân `APP_VERSION` sẽ là runtime environment của final stage.

### 5.2. `ARG` không phải chỗ lưu credential

**Không dùng**:

```dockerfile
# ANTI-PATTERN — chỉ minh họa, không dùng thực:
# ARG PRIVATE_TOKEN
# RUN curl -H "Authorization: Bearer $PRIVATE_TOKEN" ...
```

Build args có thể lộ qua history, build cache, logs hoặc provenance/attestations tùy cách build. Xóa biến sau `RUN` không làm các bản ghi lịch sử/cache biến mất. Nếu cần credential để tải dependency private, dùng **build-time secret mount hoặc SSH mount** của builder phù hợp, hạn chế quyền và không copy secret sang final image.

### 5.3. Build arg vẫn có thể ảnh hưởng cache và artifact

Khi giá trị ARG thay đổi và được dùng trong instruction, một số cache keys/build steps có thể phải chạy lại. **Không** coi cache hit là bằng chứng dependency vẫn cập nhật; nếu base tag, package index hoặc remote dependency thay đổi, cần chính sách pin/digest/rebuild. Ngược lại, build args không được dùng trong một step có thể không làm step đó invalidated như người học dự đoán.

### 5.4. Chọn giá trị build hay runtime bằng câu hỏi nghiệp vụ

Nếu thay giá trị đòi biên dịch/tạo file/đóng gói lại, có thể là **build-time input**. Nếu chỉ là lựa chọn endpoint, feature mode hoặc secret cho deployment, thường nên là **runtime config**. Có trường hợp cần cả hai (ví dụ ứng dụng frontend “bake” API URL vào JavaScript khi build), nhưng đó là quyết định kiến trúc: cùng image khi ấy **không** còn độc lập môi trường cho trường cấu hình đó.

## 6. `ENV`: default có thể tồn tại ở cả build và runtime

`ENV NAME=value` lưu biến môi trường trong **image config**. Nó có hiệu lực với các bước build tiếp theo trong stage và là default được container nhận khi khởi tạo, trừ khi bị override.

```dockerfile
FROM alpine:3.21
ENV APP_MODE=production
ENV APP_HOME=/opt/app
WORKDIR /opt/app
CMD ["printenv", "APP_MODE"]
```

```sh
# Minh họa cơ chế runtime override trên image đã build:
docker run --rm demo-env:example
docker run --rm -e APP_MODE=staging demo-env:example
```

Trong ví dụ, `demo-env:example` là **tag giả định** cần build từ Dockerfile nếu thực hành. Lệnh đầu in default `production`; lệnh thứ hai dự kiến in `staging`, vì runtime `-e` override image default cho container đó. **Image không bị sửa** bởi `docker run -e`.

### 6.1. Giá trị `ENV` có thể bị đọc từ image metadata

Không đặt password, access token, private key, API key dài hạn trong `ENV` của Dockerfile. Giá trị có thể xuất hiện khi inspect image hoặc trong các hệ thống phân phối/bảo quản image. Runtime environment injection cũng cần quản lý quyền truy cập process/container diagnostics; secret trong env **không tự an toàn tuyệt đối**.

### 6.2. `ENV` có thể ảnh hưởng quá trình build

Nếu đặt `ENV DEBIAN_FRONTEND=noninteractive` ở image dùng Debian, biến ấy còn có thể ảnh hưởng chương trình chạy **sau này** trong container khi không hề cần. Khi chỉ muốn áp một biến cho một build step, có thể đặt nó trong chính `RUN` thay vì persist qua `ENV`.

```dockerfile
# Đặt biến chỉ cho process của bước build này:
RUN MY_BUILD_FLAG=1 some-build-command
```

Ví dụ giả định command tồn tại; cú pháp assignment-before-command thuộc POSIX-like shell, không chuyển nguyên sang Windows shell. Nó giúp giới hạn scope của biến, nhưng không có nghĩa biến bí mật không thể bị command log hoặc filesystem ghi lại.

### 6.3. Build ARG chuyển sang ENV có chủ đích

```dockerfile
FROM alpine:3.21
ARG DEFAULT_MODE=production
ENV APP_MODE=${DEFAULT_MODE}
CMD ["printenv", "APP_MODE"]
```

Ở đây build arg được dùng để **tạo một runtime default** trong image. Đây là thao tác có chủ đích: giá trị sẽ đi vào image config. Không dùng mẫu ấy với secret. Runtime `docker run -e APP_MODE=...` vẫn có thể override theo Docker CLI.

### 6.4. `ENV` không phải cơ chế reload config động

Runtime environment thường được đưa vào process khi process được tạo. Nếu sửa file `.env` hoặc deployment settings **sau khi container đã chạy**, process không tự nhận biến mới. Muốn dùng config mới thường phải **tạo lại container/pod** hoặc dùng cơ chế reload chính thức của ứng dụng. `docker restart` không nhất thiết áp các thay đổi trong Compose file hay `.env` nếu container hiện có không được tái tạo.

## 7. `RUN`: thực thi lúc build, snapshot filesystem, không chạy lại lúc start

Instruction `RUN` thực thi build step trong stage hiện hành. Kết quả thay đổi filesystem có thể được đóng vào layer; thay đổi trạng thái **chỉ nằm trong process** như `cd`, `export`, shell variable, process background thường không chuyển tiếp sang RUN khác. Build có thể cache step theo input và cấu hình builder.

### 7.1. `cd` trong một RUN khác với `WORKDIR`

```dockerfile
FROM alpine:3.21
RUN mkdir -p /opt/app
RUN cd /opt/app && printf 'ready\n' > result.txt
# Một RUN mới không tự kế thừa cwd của shell RUN trước.
RUN pwd
WORKDIR /opt/app
RUN pwd
CMD ["cat", "/opt/app/result.txt"]
```

Ở step `RUN cd /opt/app && ...`, `cd` có hiệu lực trong shell của bước đó. Bước `RUN pwd` tiếp theo không mặc định tiếp tục cwd ấy. `WORKDIR /opt/app` mới là instruction cập nhật working directory mặc định cho các build instructions tiếp theo và runtime default.

### 7.2. Gộp thao tác liên quan không biến RUN thành runtime init

```dockerfile
RUN set -eu; \
    mkdir -p /opt/app; \
    printf 'generated during build\n' > /opt/app/marker.txt
```

Đoạn này dùng POSIX shell-form RUN. `set -e` không là hệ thống xử lý mọi lỗi tuyệt đối; pipeline, command substitution và điều kiện có semantics riêng. File `marker.txt` được tạo trong filesystem của stage lúc build. Khi container chạy, file ấy hiện hữu (nếu thuộc final image), nhưng **lệnh ghi không tự được thực thi lại**.

### 7.3. Build cache không chứng minh dependency còn mới

Nếu `RUN apk add ...` hoặc `RUN curl ...` được cache, builder có thể dùng lại kết quả mà không gọi network. Rebuild cùng Dockerfile không chắc kéo package mới. Ngược lại, nếu cache invalidated, dependency không pin có thể kéo bản mới dù source code không đổi.

Để tăng reproducibility: pin base/dependencies theo policy; quản lý lockfile và build context; xác định chính sách cache/rebuild; ghi version/provenance phù hợp **không gồm secrets**; test final image thay vì chỉ nhìn RUN thành công.

### 7.4. Không chạy daemon dài hạn trong `RUN`

`RUN my-server &` không phải cách định nghĩa service runtime. Process của build step không phải process do runtime quản lý sau khi tạo image. Nếu cần chạy ứng dụng khi start, khai báo `ENTRYPOINT`/`CMD` hoặc cơ chế khởi tạo phù hợp.

## 8. Secrets lúc build khác secrets lúc chạy

Build có thể cần quyền **đọc private registry** để tải dependency; runtime cần quyền **kết nối database**. Đây là hai mục đích và hai phạm vi secret khác nhau.

### 8.1. Vì sao `ARG SECRET` và `ENV SECRET` không an toàn

Build args và ENV values có thể lưu trong image metadata, history/cache/provenance hoặc log. Ngay cả khi xóa secret ở một `RUN` sau, byte secret đã ghi ở layer trước vẫn có thể còn tồn tại. Một file private key được `COPY` vào image rồi `RUN rm` **không bảo đảm xóa khỏi layers cũ**.

### 8.2. BuildKit secret mount cho build-only credentials

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Chỉ minh họa sử dụng mount, không hard-code secret.
RUN --mount=type=secret,id=repo_token \
    test -s /run/secrets/repo_token
```

```sh
# Cú pháp BuildKit nếu đã có secret file do team quản lý:
# docker build --secret id=repo_token,src=/secure/path/token.txt -t demo:secret-test .
```

BuildKit secret mount được thiết kế để secret **không tự bị persist vào image layers** như file bình thường. Nhưng command build **vẫn có thể ghi/in secret** ra artifact, stdout hoặc log, nên không có bảo đảm tự động chống mọi kiểu lộ bí mật. Hạn chế scope/quyền, không log nội dung secret và quản lý retention của build logs/cache.

### 8.3. SSH mount cho dependency private

BuildKit `RUN --mount=type=ssh` có thể giúp dùng SSH agent mà không copy private key vào image. Builder/runner cần được provision SSH agent forwarding đúng; phải kiểm soát host key trust. **Không tắt host-key verification** để “chữa” lỗi build.

### 8.4. Secrets khi runtime

Ứng dụng có thể nhận secret qua orchestrator secret store, file mount bảo vệ hoặc identity-based secret provider. Runtime environment injection cũng phổ biến nhưng environment có thể bị child kế thừa, hiển thị trong diagnostics khi quyền cho phép, hoặc bị script in nhầm. Không commit password/API key production vào Dockerfile, `docker build --build-arg` hoặc label.

**Ví dụ chính sách:** builder chỉ có read-only token cho registry; runtime production có credential chỉ cho phép thao tác đúng database/service. Hai token không được dùng chung chỉ vì đều có tên `TOKEN`.

### 8.5. Kiểm tra tồn tại, không hiển thị giá trị

```sh
if [ -n "${APP_TOKEN-}" ]; then
    printf 'Token configured\n'
else
    printf 'Token missing\n' >&2
fi
```

Mẫu chỉ kiểm tra **biến hiện có**, không chứng minh token hợp lệ/đủ quyền và không biến env thành secret store an toàn tuyệt đối. Runtime secret tốt phải có scope nhỏ, rotation, audit và policy truy cập.

## 9. Multi-stage build: giữ tooling ở build stage, runtime image gọn

Multi-stage Dockerfile cho phép dùng compiler/toolchain trong builder stage, rồi copy **chỉ artifact cần chạy** sang final stage. Nhờ đó giảm dependencies không cần khi runtime, nhưng không thay thế việc scan và kiểm soát secrets.

```dockerfile
# Ví dụ độc lập với framework, tạo một script demo đơn giản.
FROM alpine:3.21 AS builder
WORKDIR /work
RUN printf '#!/bin/sh\nprintf "ready\\n"\n' > /work/start.sh \
    && chmod 755 /work/start.sh

FROM alpine:3.21
WORKDIR /app
COPY --from=builder /work/start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
```

Lệnh shell ở builder chỉ tạo file script; final stage nhận file đã copy, **không tự có mọi package/cache/secret của builder**. Tuy nhiên nếu artifact có nhúng secret hoặc malware, chúng vẫn sang final image; chọn artifact để copy và kiểm chứng nội dung.

### 9.1. `COPY --from` khác giữ toàn bộ stage

Khi dùng `FROM ... AS builder` rồi `FROM ...`, final stage bắt đầu từ base image mới; chỉ dữ liệu được copy từ builder hoặc được tạo trong final stage mới xuất hiện. `ENV` đặt riêng ở builder **không tự truyền** sang một final stage độc lập. Nếu final stage dựa trên stage trước (chẳng hạn `FROM builder`), cơ chế kế thừa sẽ khác.

### 9.2. Runtime image thiếu shell là chuyện bình thường

Một ứng dụng có thể chạy từ distroless/scratch final image và không có `/bin/sh`, `bash`, `ps`, `curl`. Khi cần debug, dùng logs/health checks và công cụ debug do platform quản lý; **đừng yêu cầu install shell tại runtime production** chỉ vì thói quen `docker exec -it ... sh`.

### 9.3. Build context và `.dockerignore`

Builder có thể truy cập build context; `COPY . .` có nguy cơ đưa file local không mong muốn (secret, token, cache, log) vào image. Dùng `.dockerignore` và copy có chọn lọc. Nhưng ignore không là policy bảo mật hoàn hảo: secret đã nằm trong build context/remote builder có thể chịu những rủi ro khác. Tốt nhất **không lưu secret plaintext trong cây source/build context** nếu có phương án secret injection phù hợp.

### 9.4. Build theo đúng kiến trúc đích

Build-time `TARGETPLATFORM`, `BUILDPLATFORM` (với BuildKit hỗ trợ) và runtime architecture ảnh hưởng native binary. Image build trên host x86 không mặc định chạy trên ARM nếu chỉ có binary x86. Việc chọn image multi-platform hoặc cross-compilation là quyết định **build time**, còn scheduler cần chọn image variant phù hợp khi deploy.

## 10. `docker run`: cấu hình cho một container instance

Về ý tưởng, `docker run` có thể tương đương quá trình **create + start** container với image và các tùy chọn được chỉ định. Những tùy chọn như environment, port publishing, bind mounts, network, user, working directory và resource limits không làm Dockerfile được thực thi lại.

```sh
# Ví dụ chạy ngắn hạn, không yêu cầu thay cấu hình host:
docker run --rm --name demo-one \
  -e APP_MODE=staging \
  -w /work \
  --user 10001:10001 \
  alpine:3.21 \
  /bin/sh -c 'printf "mode=%s cwd=%s uid=%s\n" "$APP_MODE" "$PWD" "$(id -u)"'
```

Các lệnh trên chỉ là **mẫu thực hành**; Docker daemon phải cho phép tạo container, image có `/bin/sh`, `id`, và working directory có thể được tạo theo behavior của runtime tương ứng. Nếu mount host path hoặc chạy bằng UID không có quyền, output có thể khác. `--rm` tự xóa container sau khi kết thúc (không xóa image), nên không dùng nếu cần giữ container để điều tra.

### 10.1. Cùng image, nhiều lựa chọn runtime

```sh
# Image ví dụ đã được build và tag theo đúng dự án:
docker run --rm -e APP_MODE=staging demo-app:v1
docker run --rm -e APP_MODE=production demo-app:v1
```

Nếu ứng dụng đọc `APP_MODE` khi start, hai container có thể xử lý khác nhau. Nhưng **artifact/byte trong image** không thay vì chỉ đưa `-e`. Với ứng dụng đã bake API endpoint vào build artifact, runtime `-e` có thể không có tác dụng: cách ứng dụng tiêu thụ cấu hình quyết định điều đó.

### 10.2. Cấu hình runtime được gắn với container đã tạo

Thay các flags khi gọi một `docker run` sau không sửa container đang chạy trước đó. Khi đổi environment/mounts/ports, thường phải **tạo container mới** (Compose: recreate; Kubernetes: rollout/new Pod). Có một số settings runtime có thể được update bằng công cụ thích hợp, nhưng không coi mọi property của container là dynamic.

### 10.3. Default ở image không phải giới hạn security

Dockerfile `USER app` đặt user mặc định; runtime `--user` có thể override. Image `EXPOSE 8080` chỉ khai báo cổng dự kiến; runtime `-p` mới yêu cầu publish. `CMD` là default, có thể override command. Vì vậy phải kiểm tra **runtime deployment configuration thực tế**, không chỉ đọc Dockerfile.

## 11. Runtime environment: `-e`, `--env-file` và thứ tự ưu tiên

Docker CLI hỗ trợ truyền biến môi trường khi tạo container:

```sh
# Đặt đúng một biến:
docker run --rm -e APP_MODE=staging demo-app:v1

# Dùng file chứa các biến runtime được team bảo vệ:
docker run --rm --env-file ./app.env demo-app:v1
```

`--env-file` đọc **file từ máy/CLI-side context dùng lệnh**, không phải một file Dockerfile phải `COPY` vào image. Các giá trị được dùng để cấu hình environment của container mới. File chứa secret cần được quản lý quyền và loại khỏi Git/build context nếu không cần.

### 11.1. Thứ tự override trong Docker CLI

Một môi trường thường có các mức:

```text
Image ENV defaults
      |
      +--> runtime --env-file
               |
               +--> explicit docker run -e KEY=value (ưu tiên hơn cùng KEY)
```

Nếu cùng một key xuất hiện trong image `ENV`, env-file và explicit `-e`, runtime override được chọn theo quy tắc CLI, với explicit `-e` là nguồn ưu tiên cao trong tình huống này. Với nhiều file/env values, nên định nghĩa policy nội bộ và kiểm tra kết quả thực trên phiên bản Docker/Compose được dùng.

### 11.2. `-e NAME` khác `-e NAME=value`

Khi `docker run -e NAME` không kèm `=value`, Docker CLI có thể lấy giá trị biến `NAME` từ môi trường hiện hành của client, và behavior khi không có biến phụ thuộc contract của CLI. Đây là phụ thuộc **ngầm vào terminal/CI host**. Với automation nghiêm túc, ưu tiên `-e NAME=value` lấy từ secret/config store được khai báo hoặc env-file được quản lý, đồng thời test trường hợp biến rỗng/thiếu.

Đặc biệt: `-e APP_TOKEN=...` có thể đưa secret vào command-line arguments được log/quan sát bởi cơ chế có quyền phù hợp. Nếu có orchestrator secret mechanism chuyên dụng thì nên dùng nó.

### 11.3. Environment của host không tự biến thành environment của container

```text
Host shell:
  export APP_MODE=staging

Container:
  không mặc định nhận mọi biến của host
  chỉ có image defaults + biến được runtime inject/cấu hình
```

Đừng suy từ `echo "$APP_MODE"` trên host rằng ứng dụng trong container thấy cùng giá trị. Bản thân Docker daemon, container runtime, container image và shell đang chạy trong container có thể có environment **khác nhau**.

### 11.4. Khi biến chứa dấu cách/đô la/ký tự đặc biệt

Với shell host POSIX:

```sh
docker run --rm \
  -e 'GREETING=Hello world' \
  -e 'LITERAL=$HOME' \
  alpine:3.21 printenv GREETING
```

Quoting ở **host shell** quyết định argument nào truyền cho Docker CLI. Nếu giá trị sẽ được đọc trong shell của container, còn một tầng parsing/expansion nữa khi khởi động shell. Không ghép command strings để chuyển user input qua cả host shell và `sh -c`; mỗi lớp parser làm tăng rủi ro injection.

## 12. Runtime storage: bind mount, named volume và writable layer

File dữ liệu và cấu hình có thể đi vào container theo nhiều cơ chế:

| Loại | Nguồn dữ liệu | Dùng khi | Cẩn trọng |
|---|---|---|---|
| File có sẵn trong image | `COPY`/build artifact | Code, static assets, dependency cố định | Đổi file thường cần rebuild image |
| Writable container layer | Write của process vào filesystem container | Dữ liệu tạm không cần persist | Mất khi container bị xóa/recreate |
| Bind mount | Path của host được mount vào container | Dev source, host-managed config | Quyền, path, host coupling; source có thể thay độc lập image |
| Named volume | Volume do engine/driver quản lý | Persistent application data | Backup, owner, driver, lifecycle riêng |
| tmpfs mount | Memory-backed storage khi runtime hỗ trợ | Dữ liệu tạm nhạy cảm ngắn hạn | Dung lượng và cách xóa, không mặc định persistence |
| Orchestrator secret/config mount | Data được quản lý bên ngoài | Secrets/config runtime | Quyền file, update semantics và reload policy |

### 12.1. Ví dụ bind mount chỉ đọc

```sh
# Host path /srv/demo/config phải tồn tại và có quyền phù hợp:
docker run --rm \
  --mount type=bind,src=/srv/demo/config,dst=/app/config,readonly \
  demo-app:v1
```

`readonly` áp dụng lên mount theo ngữ nghĩa runtime; không có nghĩa mọi filesystem trong container read-only. Container vẫn có thể ghi vào path khác, network hoặc writable volumes nếu được phép.

Nếu bind mount đè lên directory có file đã nằm trong image, **những file image bên dưới mountpoint có thể bị che** khi container chạy. Đây là nguyên nhân thường gặp của lỗi “image có config nhưng runtime không thấy”.

### 12.2. Named volume dành cho dữ liệu bền vững

```sh
# Chỉ là ví dụ; volume tạo ra có lifecycle độc lập container.
docker run --rm \
  --mount type=volume,src=demo-data,dst=/data \
  demo-app:v1
```

`--rm` xóa container sau exit nhưng **không mặc định xóa named volume**. Named volume cần backup, quota, permission và cleanup policy riêng. Không coi `docker run --rm` là phép dọn sạch mọi dữ liệu được ghi ra ngoài image.

### 12.3. Permission của mounted files không đến từ `COPY --chown` trong image

`COPY --chown=app:app` có thể thiết lập owner của file **được copy trong image** trên Linux, nhưng khi runtime mount host directory đè lên path ấy, ownership và quyền của **mounted content** mới quyết định access. UID/GID mapping, ACL, SELinux labels, rootless/userns và Windows filesystem semantics có thể làm tình huống phức tạp hơn.

Không “chữa” lỗi mounted volume bằng cách chạy toàn app root hoặc `chmod -R 777`. Provision đúng user/group/ACL/volume permissions.

### 12.4. Mount không chạy lại `RUN`

Một image build chứa `/app/config/default.yml`. Nếu mount runtime một thư mục config vào `/app/config`, file default từ image có thể bị che; build step tạo nó **không chạy lại để khôi phục**. Muốn merge defaults + user config phải thiết kế thao tác khởi tạo có chính sách rõ, không trông đợi Docker tự hòa trộn hai directory.

## 13. `USER`, `WORKDIR` và quyền của process lúc chạy

`USER` và `WORKDIR` là Dockerfile instructions có default đi vào image config. Tuy nhiên runtime có thể override bằng `docker run --user` hoặc `-w`. Hai lớp này khác nhau:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app \
    && mkdir -p /app && chown app:app /app
USER app
WORKDIR /app
CMD ["id"]
```

```sh
# Trên image đã build từ Dockerfile tương ứng:
docker run --rm demo-user:example
docker run --rm --user 10000:10000 -w /tmp demo-user:example
```

Mẫu `addgroup`/`adduser` dùng tiện ích của Alpine/BusyBox, không portable nguyên sang mọi image Linux. `USER app` đặt identity mặc định; `docker run --user` có thể chọn UID/GID khác. Process cần đủ quyền truy cập paths/mounts tương ứng; `-w /tmp` chỉ chọn cwd, không cấp permission thêm.

### 13.1. Build-time user và runtime user

Nếu Dockerfile đặt `USER app` **trước** một `RUN apk add ...` cần quyền admin, build step có thể thất bại vì chạy với identity thiếu quyền. Thường cài package/chuẩn bị file bằng build identity phù hợp, điều chỉnh ownership, rồi đặt `USER` không đặc quyền cho runtime. Tuy vậy, root trong container không đồng nghĩa full host root; đánh giá user namespaces/capabilities/mounts.

### 13.2. User default không thay policy của orchestrator

Kubernetes `securityContext.runAsUser`, runtime flags và admission policies có thể override/giới hạn identity. Trong một số môi trường, UID ngẫu nhiên được áp đặt để giảm rủi ro. Đừng mặc định có entry `/etc/passwd` cho UID runtime hoặc thư mục `/home/app` luôn writable; thiết kế quyền directory theo UID/GID/group policy được hệ thống dùng.

### 13.3. Privilege và filesystem policy vẫn quan trọng

`USER app` là một bước giảm quyền nhưng **không phải sandbox hoàn chỉnh**. Capability grants, privileged mode, host socket/host mounts, filesystem ACL, network policy và seccomp/MAC vẫn ảnh hưởng quyền thực. Một non-root process vẫn có thể gây hại trên những tài nguyên mà nó được cấp write.

### 13.4. Mount runtime có thể làm quyền image bị che

Nếu `/app/data` trong image đã `chown app`, nhưng runtime mount host path vào chính thư mục đó, quyền của mounted path chi phối việc đọc/ghi. Không kỳ vọng `chown` trong Dockerfile đã sửa quyền trên host volume. Cần provisioning volume phù hợp với runtime identity.

## 14. Network, ports và resource limits là cấu hình runtime

Dockerfile có thể khai báo `EXPOSE 8080` để mô tả cổng ứng dụng dự kiến sử dụng. Nó **không tự publish host port**.

```dockerfile
FROM alpine:3.21
EXPOSE 8080
CMD ["sleep", "60"]
```

```sh
# Chỉ minh họa syntax; image phải thực sự có server lắng nghe port 8080:
docker run --rm -p 127.0.0.1:18080:8080 demo-server:v1
```

`-p 127.0.0.1:18080:8080` yêu cầu publish host loopback port 18080 tới container port 8080 trong môi trường Docker phổ biến. **Có port mapping không chứng minh service đã lắng nghe** hoặc host firewall/network policy cho phép kết nối. Cách bind host IP và tính khả dụng từ hệ thống khác còn phụ thuộc Docker Engine/network/host configuration.

### 14.1. `EXPOSE` chỉ là metadata

- `EXPOSE 8080`: chỉ dẫn container thường dùng cổng 8080, không mở host firewall.
- `-p HOST:CONTAINER`: publish cụ thể theo policy runtime.
- `-P`: có thể publish các ports đã được image `EXPOSE` ra host ports được runtime chọn.
- Docker Compose `ports` và Kubernetes Service/Ingress có cấu hình riêng.

Không hard-code mọi host port vào image; một image có thể phục vụ nhiều instances với mapping khác nhau.

### 14.2. Network namespace và tên service

Ứng dụng có thể dùng `DB_HOST` runtime thay vì hard-code `localhost` trong image. Trong network namespace của container, `localhost` thường trỏ về **chính container**, không mặc định là DB trên host hoặc service khác. Với Compose/Kubernetes, DNS/service discovery có contract của mạng và orchestrator riêng.

### 14.3. Runtime resource limits và observability

```sh
# Cú pháp ví dụ; không chạy vào image của người khác:
docker run --rm --memory=256m --cpus=1 demo-worker:v1
```

Resource limits phụ thuộc Docker/host OS và cách runtime thực thi cgroups/job objects. **Process có thể bị OOM-killed** dù build và startup thành công. Không coi image metadata là tài nguyên được bảo đảm; phải quan sát runtime exit reason/metrics và đặt quotas hợp lý.

### 14.4. Health check trong image và readiness của ứng dụng

Dockerfile có `HEALTHCHECK` để cấu hình phép kiểm tra container theo Docker runtime phù hợp, nhưng một image không tự bảo đảm service sẵn sàng. Health checks có thể bị override/disable lúc deploy. Kubernetes phân biệt readiness/liveness/startup probes theo cơ chế riêng. Đừng dựa vào log in `Ready` hoặc prompt shell làm chứng cứ duy nhất; kiểm tra API/port/operation thật.

## 15. `CMD` và `ENTRYPOINT`: “chạy cái gì” và “truyền args nào”

Hai instructions này thiết lập **default startup configuration** của image. Khác với `RUN`, chúng không thực thi tại build; runtime dùng chúng để tạo process lúc start.

### 15.1. Không có ENTRYPOINT: CMD là default command

```dockerfile
FROM alpine:3.21
CMD ["echo", "default command"]
```

```sh
docker run --rm demo-cmd:v1
docker run --rm demo-cmd:v1 echo overridden
```

Lệnh sau thay default `CMD` bằng command `echo overridden`; không làm image thay đổi. Đường dẫn executable và arguments phải được runtime phân giải theo OS/ image environment.

### 15.2. ENTRYPOINT + CMD dạng exec form

```dockerfile
FROM alpine:3.21
ENTRYPOINT ["echo"]
CMD ["default message"]
```

```sh
docker run --rm demo-entry:v1
docker run --rm demo-entry:v1 "custom message"
```

Khi ENTRYPOINT ở exec form, `CMD` thường là **default arguments** cho entrypoint. Lệnh `docker run IMAGE ARG...` thay arguments CMD, vẫn giữ entrypoint trừ khi override qua `--entrypoint`.

### 15.3. Shell-form ENTRYPOINT có hậu quả đáng chú ý

```dockerfile
# Anti-pattern nếu PID1 cần trực tiếp nhận tín hiệu:
# ENTRYPOINT my-server --port "$PORT"

# Thường phù hợp hơn khi args cố định:
ENTRYPOINT ["/usr/local/bin/my-server"]
CMD ["--port", "8080"]
```

Shell-form ENTRYPOINT thường chạy dưới một shell và có thể ảnh hưởng việc truyền args CMD/cli và xử lý signals. Với server phải nhận SIGTERM để shutdown, exec form thường thuận tiện vì executable chính trở thành process được runtime quản lý. Nếu cần shell init logic, dùng script entrypoint ngắn và kết thúc bằng **`exec "$@"`** theo Bash/POSIX phù hợp, để thay shell bằng process ứng dụng.

### 15.4. Exec form không tự mở rộng biến shell

```dockerfile
ENV APP_PORT=8080
CMD ["echo", "$APP_PORT"]
```

Ở exec form này, chương trình `echo` nhận literal string `$APP_PORT` (trừ khi **chính chương trình** tự diễn giải). Muốn đọc biến môi trường, ứng dụng nên dùng environment API; hoặc nếu thật sự cần shell expansion:

```dockerfile
CMD ["sh", "-c", "exec my-server --port \"$APP_PORT\""]
```

Mẫu shell đòi image có `sh` và `my-server`, phải kiểm soát giá trị biến/argument; khi input từ user không tin cậy, không đưa trực tiếp vào command text mà không thiết kế boundaries. `exec` bên trong shell thay process shell bằng `my-server` nếu exec thành công.

### 15.5. Override entrypoint có thể phá invariant của image

`docker run --entrypoint ...` hữu ích khi debug, nhưng có thể bỏ qua bước tạo directory, validate config hoặc drop privilege mà image dự kiến chạy trước khi start server. Nếu deploy cần override entrypoint, hãy review hậu quả security/initialization thay vì xem đó chỉ là thay một command string.

## 16. PID 1, tín hiệu và lifecycle: build-time shell khác runtime process

Một container thường được coi là đang chạy khi **process chính** còn sống. Process chính có PID 1 trong PID namespace của container trong cách triển khai phổ biến. Nó không chỉ là một dòng lệnh: nó cần nhận tín hiệu dừng và xử lý process con/zombie đúng khi phù hợp.

### 16.1. Shell wrapper không `exec` có thể ngăn tín hiệu tới ứng dụng

```sh
#!/bin/sh
# Anti-pattern cho server cần shutdown graceful:
my-server --port 8080
```

Trong cách chạy này, script shell có thể là PID 1 và `my-server` là child. Signal gửi tới PID 1 của container **không mặc định được shell forward đúng** cho mọi child/job. Nếu command trong script không cần logic sau, nên:

```sh
#!/bin/sh
set -eu
exec my-server --port 8080
```

`exec` thay process shell bằng executable ứng dụng, không tạo thêm shell chạy song song. Ứng dụng phải có signal handling riêng; `exec` **không tự thêm** cleanup code vào ứng dụng.

### 16.2. `docker stop` và exit status

Trong Docker Engine thông dụng, stop gửi một tín hiệu dừng (thường SIGTERM với Linux container nếu không cấu hình khác), đợi một khoảng grace period rồi có thể gửi tín hiệu mạnh hơn nếu container chưa dừng. `STOPSIGNAL` trong Dockerfile và runtime options có thể ảnh hưởng tín hiệu phù hợp. Windows containers có semantics khác Linux signals.

Automation nên:

1. Có chính sách **graceful shutdown** với thời gian tối đa.
2. Ghi trạng thái/cancellation và kiểm tra dữ liệu đã flush.
3. Không suy việc container bị stop là nghiệp vụ đã thành công.
4. Thu mã exit và lý do termination từ runtime/orchestrator.

### 16.3. PID 1 và xử lý zombie processes

PID 1 còn có trách nhiệm đặc thù với các process con bị mồ côi/đã kết thúc trong một số mô hình container. Nếu ứng dụng spawn nhiều grandchildren nhưng không reap, có thể tích tụ zombie. Docker có option `--init` dùng init nhỏ để hỗ trợ tín hiệu/reaping trong những trường hợp phù hợp; hoặc dùng process supervisor có chủ đích. **Không giải quyết mọi lỗi lifecycle bằng cách thêm shell wrapper**.

### 16.4. Health check khác exit code

Một server có thể còn sống nhưng API không phản hồi; health check phát hiện tình trạng này nếu được thiết kế. Ngược lại, một job batch **cố ý exit 0** sau khi hoàn thành là bình thường, dù container không chạy dài hạn. Không dùng “container vẫn running” làm tiêu chí thành công cho one-shot job; kiểm tra exit code/artifact/hậu điều kiện.

## 17. Docker Compose: `.env`, `env_file` và `environment` không tương đương

Compose gom runtime configuration nhiều services trong một file YAML. Một điểm dễ nhầm là `.env` của Compose thường được dùng làm **nguồn giá trị cho interpolation trong Compose model**, còn `env_file` hoặc `environment` dùng để khai báo environment của container.

### 17.1. Ví dụ Compose dùng biến để chọn image và runtime environment

```yaml
services:
  web:
    image: "example/web:${APP_TAG:-dev}"
    environment:
      APP_MODE: "${APP_MODE:-staging}"
      LOG_LEVEL: "info"
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Compose biến `APP_TAG` vào **tag được chọn** trước khi pull/create image, còn `APP_MODE` vào **runtime environment** của web container do bạn đã khai báo key dưới `environment`. Dấu `:-` trong interpolation có semantics của Compose; không trộn với Bash parameter expansion khi đọc YAML.

Khi file `.env` chứa `APP_MODE=production`, Compose có thể dùng nó cho interpolation tùy các nguồn ưu tiên của Compose CLI. Nhưng **không phải mọi biến trong .env được inject vào container nếu compose.yaml không tham chiếu/khai báo**.

### 17.2. `env_file` inject vào container

```yaml
services:
  worker:
    image: example/worker:dev
    env_file:
      - ./worker.env
    environment:
      LOG_LEVEL: debug
```

`worker.env` được Compose đọc làm nguồn environment cho service worker theo format hỗ trợ. `LOG_LEVEL` khai báo trực tiếp trong `environment` có độ ưu tiên cao hơn cùng key từ `env_file` theo quy tắc Compose. Image `ENV` defaults chỉ có tác dụng cho keys không được runtime override.

File `.env` mặc định (cho interpolation) và `env_file` (container environment) **đều thường có dạng key=value**, nhưng vai trò khác nhau. Cú pháp/escaping/quote và precedence cụ thể có thể khác giữa Docker CLI, Compose và các phiên bản; không dùng một parser env-file tự viết rồi giả định tương đương mọi công cụ.

### 17.3. Ma trận ưu tiên cần phân biệt theo công cụ

| Nguồn | Docker CLI `docker run` | Docker Compose |
|---|---|---|
| Image `ENV` | Default nếu không override | Default nếu service không override |
| `--env-file` | Inject container env | Compose dùng `env_file` ở service |
| Explicit `-e NAME=value` | Override runtime env | Compose `environment`, và `docker compose run -e` trong trường hợp one-off |
| `.env` của Compose | Không phải cơ chế mặc định của `docker run` | Nguồn interpolation của Compose CLI tùy ngữ cảnh |
| Host shell env | Có thể được dùng khi truyền `-e NAME` | Có thể là nguồn interpolation với precedence riêng |
| Build `ARG` | Dùng lúc `docker build`, không inject tự động | `build.args` dùng cho build, không đồng nghĩa runtime env |

Không phát biểu một thứ tự ưu tiên duy nhất cho **mọi** công cụ. Trong Compose, runtime env precedence chi tiết còn có trường hợp biến được nội suy từ shell/`.env`, `docker compose run -e`, file env và image default. Khi có giá trị trùng, cần đọc **Compose model đã được resolve** và test container thực.

### 17.4. `docker compose config` giúp xem cấu hình đã resolve

```sh
# Chỉ dùng trên Compose project demo đã được review:
docker compose config
```

Lệnh này thường hiển thị Compose model sau merge/interpolation, hữu ích để phát hiện image tag, ports, mounts và biến env sai trước khi chạy. **Cẩn trọng:** kết quả có thể chứa giá trị cấu hình nhạy cảm, kể cả runtime env; không đăng output nguyên văn lên CI log công khai.

### 17.5. Thay `.env` không tự sửa container hiện đang chạy

Nếu thay Compose file hoặc `.env` sau `docker compose up`, container hiện có không tự nhận environment mới chỉ vì file trên host đổi. Thường cần Compose **recreate** service/container theo quy trình deployment; một số mounted files có thể đổi nội dung trong lúc chạy, nhưng ứng dụng vẫn phải có cơ chế reload. Không suy **`docker compose restart` = đọc lại cấu hình mới** trong mọi trường hợp.

## 18. Kubernetes: image được chọn ở deployment, config inject vào Pod

Kubernetes có thể dùng một image đã build rồi cấu hình Pod khi tạo: `image`, `env`, `envFrom`, `volumeMounts`, `resources`, `securityContext`, `command` và `args`.

### 18.1. Mẫu workload với ConfigMap reference

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-worker
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-worker
  template:
    metadata:
      labels:
        app: demo-worker
    spec:
      containers:
        - name: worker
          image: example/worker:1.0
          env:
            - name: APP_MODE
              value: "production"
            - name: DB_HOST
              valueFrom:
                configMapKeyRef:
                  name: worker-config
                  key: dbHost
          resources:
            requests:
              memory: "64Mi"
            limits:
              memory: "256Mi"
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
```

Đây là schema minh họa: `worker-config` phải tồn tại trong namespace và image phải hỗ trợ UID 10001. `example/worker:1.0` không phải artifact được xác minh. `env` từ ConfigMap tạo runtime environment cho process **mới**, không tự cập nhật trong process đang chạy.

### 18.2. ConfigMap và Secret không phải image layers

ConfigMap chứa cấu hình không bí mật; Secret là object riêng cho dữ liệu nhạy cảm với cơ chế/quyền cần thiết lập đúng. Cả hai có thể inject qua env hoặc volume. Không xem “dùng Kubernetes Secret” là mặc định có encryption-at-rest, RBAC tối thiểu hay không thể bị đọc qua API/diagnostics; phải xét policy của cluster.

**Khác biệt reload:** environment từ ConfigMap/Secret không cập nhật trong process đang chạy. Nội dung projected volume **có thể** được runtime cập nhật với độ trễ và ngoại lệ (chẳng hạn `subPath` không theo cơ chế update của volume thường). Ứng dụng phải tự reload nếu cần.

### 18.3. `command` và `args` là runtime overrides

Kubernetes `command` và `args` có ý nghĩa gần với override image entrypoint và arguments. Chúng không tự là Bash script chỉ vì chứa `|`, `&&` hoặc `$VAR`. Muốn shell syntax, phải chủ động chọn executable shell **có trong image**, rồi quản lý quoting, PID1 và tín hiệu.

### 18.4. Scheduler/reconciler không rebuild image

Khi rollout thay env, securityContext hoặc resource limits, Kubernetes thường tạo **Pod/container mới** theo spec mới; nó không rebuild image từ Dockerfile. Nhưng tag có thể đổi trỏ tới image khác và imagePullPolicy ảnh hưởng pull; cần pin digest/provenance theo release policy.

### 18.5. Runtime security và storage theo Pod

`securityContext` và Pod settings có thể đặt UID/GID/capabilities/filesystem groups tùy platform. PersistentVolumeClaim, ephemeral volume và network policy được orchestrator quản lý. Permission trên mounted volume phải khớp runtime UID/GID/ACL, không chỉ owner được `chown` trong image.

## 19. Thiết kế một image cho staging và production

Giả sử một HTTP service cần binary có version được kiểm soát, listen port 8080, log level và database endpoint khác nhau, volume dữ liệu và secret được cấp theo từng môi trường.

### 19.1. Phân loại thông tin theo thời điểm

| Thông tin | Thời điểm phù hợp | Vì sao |
|---|---|---|
| Source code version, dependency lockfile | Build | Xác định artifact |
| Compiler target, optimization | Build | Ảnh hưởng byte của binary |
| Base OS/runtime libraries | Build | Thuộc image filesystem |
| Default `APP_HOME` | Image `ENV/WORKDIR` | Giá trị không bí mật dùng chung |
| `ENTRYPOINT` mặc định | Image config | Cách khởi động chuẩn |
| `APP_ENV`, `LOG_LEVEL` | Runtime | Khác từng deployment |
| `DB_HOST` | Runtime | Service discovery theo môi trường |
| Database credential | Runtime secret | Không thuộc image/build args |
| Host port/network policy | Runtime | Theo hạ tầng |
| Data volume/backup policy | Runtime/storage | Persistence khác image |
| CPU/memory limits | Runtime | Theo quota/nhu cầu |
| Image digest | Release manifest | Pin artifact và rollback |

### 19.2. Image có phần bất biến, không chứa credentials

```dockerfile
# Schematic: ./server phải tồn tại và là executable đúng OS/architecture.
FROM alpine:3.21
WORKDIR /app
COPY ./server /app/server
RUN chmod 755 /app/server
USER 10001:10001
ENV APP_PORT=8080
EXPOSE 8080
ENTRYPOINT ["/app/server"]
```

**Không chạy nguyên ví dụ nếu không có `./server`**. Trong dự án thật, tạo artifact trong builder stage, kiểm tra kiến trúc và libraries, đảm bảo UID 10001 đọc/chạy file và có output path được cấp quyền đúng.

### 19.3. Cùng image, cấu hình runtime khác nhau

```sh
# Minh họa staging (image tag giả định đã được build):
docker run --rm \
  -e APP_ENV=staging \
  -e LOG_LEVEL=debug \
  -e DB_HOST=staging-db.internal \
  -p 127.0.0.1:18080:8080 \
  demo-server:release
```

Production thường dùng orchestrator config/secret/mount/network/limits riêng. **Một image dùng nhiều môi trường** chỉ đúng nếu ứng dụng **đọc cấu hình từ environment/file/mount khi chạy**, không bake URL hoặc token vào static asset/binary lúc build.

### 19.4. Build once, deploy many

```text
Source + lockfiles
   -> Build image digest D
   -> Scan + unit/integration tests
   -> Approve digest D
   -> Staging: digest D + staging config/secret/volume
   -> Production: digest D + production config/secret/volume

Rollback: previous approved digest + compatible runtime config/data policy
```

Mô hình này giảm sự khác biệt artifact giữa môi trường. Tuy nhiên cùng image digest **không đồng nghĩa luôn cùng hành vi**: database schema, network, secret scope, mounts và runtime flags có thể khác. Release kiểm thử phải gồm cả **môi trường chạy**.

### 19.5. Khi nào cần build image khác?

Nếu code phải biên dịch theo CPU/OS khác, compile-time flag hoặc static frontend asset có endpoint được bake vào lúc build, artifact có thể phải thay. Điều quan trọng là **ghi rõ contract**: trường config nào thay bằng redeploy/recreate, trường nào cần rebuild và xác minh artifact mới.

## 20. Runbook: build thành công nhưng container chạy sai cấu hình

Một lỗi runtime cần được phân tích theo nhiều lớp thay vì lập tức sửa Dockerfile hay bật quyền root.

### Bước 1 — Xác định đúng image đã deploy

```sh
# Chỉ đọc, thay tên image/container bằng giá trị đã được phép xem:
docker image inspect demo-app:v1
docker inspect demo-container
```

`docker image inspect` mô tả image config, `docker inspect` mô tả container instance và runtime settings. **Cả hai có thể in env/secrets hoặc metadata nhạy cảm**; hạn chế quyền truy cập output và tránh dán nguyên văn vào ticket công khai.

Đừng chỉ so tag `latest`: tag mutable có thể trỏ đến artifact khác. Nếu có hệ thống release, đối chiếu **digest, provenance và deployment revision**.

### Bước 2 — Phân biệt cấu hình image và container

Các trường cần đối chiếu tùy Docker Engine:

```text
Image:
  Config.Env, Config.User, Config.WorkingDir
  Config.Entrypoint, Config.Cmd, Config.ExposedPorts

Container:
  Config.Env, Config.Entrypoint, Config.Cmd
  HostConfig.Binds / Mounts, PortBindings
  HostConfig.Memory / NanoCpus
  Process labels/status/exit code
```

Đó là tên trường mô tả thường gặp, **không phải hợp đồng schema bất biến cho mọi runtime/version**. Nếu container không có giá trị `APP_MODE` như mong đợi, kiểm tra **deployment inject** chứ không chỉ Dockerfile.

### Bước 3 — Quan sát process thật, không chỉ metadata

```sh
# Chỉ khi container có tool phù hợp và bạn được phép:
docker exec demo-container printenv APP_MODE
docker top demo-container
docker logs --tail 100 demo-container
```

`docker exec` chỉ hoạt động với container đang chạy và executable tồn tại trong image; image distroless có thể không có shell/printenv. `docker logs` cho biết output của container theo logging driver/config, không nhất thiết gồm mọi log ứng dụng ở file riêng. Đừng in biến secret hay gửi log nhạy cảm ra nơi công khai.

### Bước 4 — Xác minh mount và permissions

Nếu app thấy file khác mặc định:

1. Xem mount source/destination và read-only flags.
2. Kiểm tra mount có **che file image** tại cùng path không.
3. Đối chiếu runtime UID/GID với owner/ACL của mounted directory.
4. Kiểm tra volume persistence có được kỳ vọng không.
5. Không `chown -R` hoặc `chmod 777` trên host volume chỉ để test nhanh.

### Bước 5 — Xác minh process start, signals và failure reason

Một container thoát ngay có thể do CMD/ENTRYPOINT sai, executable không có, architecture mismatch, permission denied, config bắt buộc thiếu hoặc ứng dụng exit có chủ đích. Một container “running nhưng không trả lời” có thể do listen address, port publishing, health/readiness, network policy hoặc deadlock. Thu **mã thoát, stderr, runtime state, health metrics**, không suy từ prompt shell.

### Bước 6 — Thử lại có kiểm soát

Dùng bản sao config đã redacted trong môi trường demo, pin cùng image digest, đổi từng tham số runtime và ghi kết quả. Không chạy thử với production credential hay mount production data lên container debug có quyền rộng. Đảm bảo cleanup những test volumes/containers theo policy; không thực hiện các lệnh xóa trên tài nguyên thật khi không chắc ownership.

### 20.1. Bảng triệu chứng → nguyên nhân thường gặp

| Triệu chứng | Vấn đề cần xem | Phân biệt |
|---|---|---|
| `ARG VERSION` đúng khi build, runtime không thấy | ARG không tự là ENV | Image config và runtime env |
| `RUN export X=y` không thấy ở RUN sau | Environment process không persist | Dùng ENV hoặc build arg theo ý định |
| `ENV APP_MODE` đúng image nhưng app thấy khác | `docker run -e`/Compose/K8s override | Inspect runtime config |
| File có trong image nhưng mất khi run | Bind/volume che mountpoint | Inspect mounts |
| Không ghi được mount path | Runtime UID/GID/ACL | Provision permissions |
| Container exit ngay | CMD/ENTRYPOINT/exec permission/config | Exit code/stderr |
| App không nhận SIGTERM | Shell wrapper/PID 1/signal handling | Exec form, trap/exec/init policy |
| `EXPOSE 8080` nhưng host không truy cập | EXPOSE không publish | `-p`, listener, firewall |
| Sửa `.env` mà app không đổi | Container/process cũ chưa recreate | Deployment restart/recreate semantics |
| Build vẫn dùng package cũ | Cache/lockfile/base tag | Pin/rebuild policy |
| Prod khác staging dù cùng digest | Runtime config/secret/storage/network | Diff deployment manifest |
| Compose `.env` không vào container | Interpolation khác env injection | `environment`/`env_file` |

## 21. Những ranh giới bảo mật và tính tái lập cần kiểm tra

Build và runtime có **hai bề mặt rủi ro** khác nhau, nhưng một lỗi build có thể trở thành lỗi runtime khi artifact chứa code hoặc cấu hình không mong muốn.

### 21.1. Trust của build context, base image và toolchain

Một Dockerfile `COPY . .` vô tình đưa file nhạy cảm vào context/image, hay `RUN curl ... | sh` chạy script remote không được pin, có thể khiến image khác kỳ vọng. Cần review nguồn base image, signature/provenance khi hệ thống hỗ trợ, digest/lockfile, dependency integrity và danh sách những file được copy.

Build cache có thể chứa artifact trung gian, logs và metadata; **không coi cache server là vùng lưu bí mật mặc định**. Khi build trên remote builder/CI của tổ chức, cần kiểm soát ai được truy cập build context và cache.

### 21.2. Runtime overrides có thể phá policy trong image

Ngay cả khi Dockerfile dùng `USER 10001`, deployment vẫn có thể override user, gắn writable host mount, cấp privileged mode, network đặc biệt hoặc mount socket quản trị. Việc cấu hình “non-root trong image” không thể bù cho runtime permissions quá rộng.

Ngược lại, một image mặc định chạy root có thể được orchestrator ép chạy non-root, nhưng nếu file/directory không phù hợp thì app thất bại. Cách đúng là **thiết kế image tương thích quyền tối thiểu và áp runtime policy nhất quán**.

### 21.3. Runtime environment có thể bị lộ

`docker inspect`, `docker compose config`, Pod spec hoặc logs có thể chứa hoặc làm lộ giá trị env. Hạn chế quyền truy cập Docker socket/API và orchestration cluster: ai có quyền điều khiển runtime thường có quyền đáng kể lên workloads hoặc host. Không in `printenv` toàn bộ trong script debug production.

### 21.4. Path, shell quoting và expansion thuộc ba không gian

Một lệnh chạy Docker trên host có thể trải qua:

```text
Host shell           Docker CLI/parser            Container shell/app
   "$VAR"                -e NAME=value              read getenv("NAME")
  quote/glob             env-file/flags             hoặc sh -c "$NAME"
  & / | / >              image, mounts, ports       PID1, argv, stdout/stderr
```

Trên host PowerShell, `$env:APP_MODE` và quoting native arguments khác POSIX Bash. Trên Windows Docker host có thể tạo Linux container với POSIX `/bin/sh`; **shell host không tự là shell bên trong container**. Một chuỗi chứa `$VAR`, `%VAR%` hay `&` phải được phân tích đúng tầng, tránh ghép lệnh chứa user input qua `sh -c` / `cmd /c` không cần thiết.

### 21.5. Runtime config không tự “khôi phục” secrets sau log/debug

Một secret được inject khi run có thể bị process ghi vào file, log hoặc crash dump. Tách build secrets/runtime secrets chỉ giảm phạm vi lộ nếu **ứng dụng thực sự không persist/print** chúng. Cần có chính sách masking, retention, permissions, rotation và incident response.

### 21.6. Dữ liệu có thể còn sau khi xóa container

Một container bị xóa không nhất thiết xóa named volumes, host bind mounts, external database, registry artifacts, build cache hoặc logs. Lifecycle của **image, container, volume, secret và external storage** phải được quản lý riêng. Không dùng cleanup command rộng (như prune/xóa volume) trên môi trường chung khi chưa xác định phạm vi ownership.

## 22. Ma trận kiểm thử build-time so với runtime

Các test tốt cần phân biệt **tác động lên artifact** với **tác động lên một instance**. Không dừng ở “docker build thành công”.

| Ca thử | Thao tác/đầu vào | Kết quả cần xác minh |
|---|---|---|
| ARG thay đổi | Build với `--build-arg VERSION=...` | Artifact/file do RUN tạo thay theo đúng policy |
| ARG không được đưa vào ENV | Chạy image không inject biến đó | Không tự có runtime env từ ARG |
| ENV default | `ENV APP_MODE=production` | Runtime nhận default khi không override |
| ENV override | `docker run -e APP_MODE=test` | Container mới thấy test; image không đổi |
| RUN export | `RUN export X=1` rồi RUN khác | X không tự được giữ |
| WORKDIR | Dockerfile WORKDIR khác `docker run -w` | Runtime -w thắng default của instance |
| USER | Dockerfile USER khác `--user` | Kiểm tra UID thực và quyền mounts |
| CMD override | Có `CMD`, run IMAGE command | Default CMD được thay đúng |
| ENTRYPOINT arguments | Exec-form ENTRYPOINT + CMD | Args được truyền đúng, không lỗi quote |
| Shell-form vs exec-form | Có `$PORT` | Expansion theo đúng parser, không nhầm literal |
| EXPOSE không publish | Image chỉ EXPOSE | Host port không được mở tự động |
| Port mapping | `-p HOST:CONTAINER` | Server lắng nghe đúng và network policy cho phép |
| Bind mount | Runtime mount đè `/app/config` | File image bên dưới bị che như dự kiến |
| Named volume | Container được recreate | Data persistence theo policy, không phụ thuộc writable layer |
| Secret build | BuildKit mount | Không xuất hiện secret trong final artifact/log |
| Secret runtime | Secret được inject | Chỉ process đúng nhận, không in vào log |
| Cache hit/miss | Thay dependency/lockfile | Rebuild theo policy, version đúng |
| Multi-stage | Copy chọn lọc từ builder | Final image thiếu build-only tools/secrets |
| Image digest | Cùng digest hai môi trường | Artifact giống, runtime config có thể khác |
| Compose interpolation | `.env` thay đổi | Resolved model đúng, container nhận biến đã khai báo |
| Compose `env_file` | Cùng key với environment | Precedence đúng theo Compose |
| K8s ConfigMap env | Thay object sau Pod đã chạy | Process env không tự cập nhật |
| Health/readiness | Service lỗi nhưng process còn sống | Probe phát hiện theo contract |
| SIGTERM/PID1 | Stop container | Graceful shutdown hoặc báo lỗi phù hợp |
| Resource pressure | Memory limit nhỏ | OOM/exit reason được báo và xử lý |
| OS/shell mismatch | Linux shell syntax trong Windows container | Test phát hiện không portable |
| Runtime secret missing | Không inject required token | App fail-fast, không dùng build-time fallback |

### 22.1. Unit test khác integration test

**Unit test** có thể kiểm tra logic parse env, default values, validation, output schema và startup error handling của ứng dụng. **Integration test** cần build image thật, chạy container với flags/mount/network phù hợp rồi kiểm tra process exit, env, file, quyền, health, signals và resource limits.

Không cần dùng production token hoặc quyền admin trên host để test. Sử dụng project/registry/namespace test có quyền cô lập, secrets giả và storage demo.

### 22.2. Kiểm tra cấu hình mà không làm lộ secret

Đừng công khai kết quả nguyên bản từ `docker inspect` hoặc `docker compose config` nếu có env nhạy cảm. Test nên xác minh **biến có/không có, giá trị non-secret theo allowlist, hash/metadata không lộ nội dung** và hành vi của ứng dụng. Với secret cần xác minh hợp lệ, dùng phép authentication có quyền được ủy quyền và log status, không in token.

### 22.3. Thử trạng thái âm tính

Một hệ thống đáng tin phải xử lý:

- Runtime env thiếu `DB_HOST`, file config không tồn tại hoặc secret không được inject.
- Mounted path read-only dù ứng dụng muốn ghi; UID không có quyền truy cập.
- Container stop trước khi hoàn tất, startup time dài hơn deadline.
- Port bị chiếm, network policy không cho kết nối, DNS/service discovery sai.
- Image tag chỉ nhầm digest hoặc architecture không tương thích.

Kỳ vọng là **fail có kiểm soát và có thông tin quan sát được**, không tự ghi đè, tự mở rộng quyền hoặc in secrets chỉ để debug.

## 23. Bài tập tình huống có đáp án

### Bài A — Build arg không có ở runtime

**Tình huống:** Dockerfile có `ARG APP_VERSION=1.2.3`. Build thành công, nhưng process container chạy `printenv APP_VERSION` không thấy giá trị.

**Đáp án:** `ARG` là build-time variable theo scope Dockerfile, **không tự trở thành runtime environment**. Nếu cần default runtime non-secret, khai báo `ENV APP_VERSION=...` có chủ đích; nếu cần giá trị theo deployment, inject bằng `docker run -e` hoặc orchestrator.

### Bài B — `RUN export` không giữ qua nhiều RUN

**Câu hỏi:** Vì sao `RUN export MODE=debug` rồi `RUN echo "$MODE"` không in `debug` như mong đợi?

**Đáp án:** Mỗi `RUN` tạo một build process/step riêng; export chỉ tác động environment của process và descendants trong **bước ấy**, không persist metadata. Dùng `ENV` nếu cần biến còn ở bước sau; dùng `ARG` khi muốn build parameter trong stage.

### Bài C — Tác dụng của `docker run -e`

**Tình huống:** Image có `ENV APP_MODE=production`, nhưng chạy `docker run -e APP_MODE=staging`.

**Đáp án:** Container **mới** được tạo sẽ có `APP_MODE=staging` theo runtime override; image giữ default `production`. Container khác chạy không override vẫn có thể dùng production default.

### Bài D — Runtime env có thay file build artifact?

**Tình huống:** Build step ghi `/app/version.txt` từ `ARG VERSION=1`; sau đó chạy image với `-e VERSION=2`.

**Đáp án:** Không. `-e` chỉ inject environment vào instance mới, **không chạy lại build step** và không tự sửa nội dung file đã tạo. Nếu cần ghi config file mỗi lần start, phải có logic runtime được thiết kế rõ và không ghi đè không an toàn.

### Bài E — Chọn build-time hay runtime cho database host?

**Đáp án:** Thông thường **runtime**, vì DB endpoint khác giữa staging/production và không phải phần byte bất biến của ứng dụng. Có thể inject bằng environment/config mount/service discovery. Không bake username/password production vào image.

### Bài F — Secret có an toàn nếu dùng `ARG PASSWORD`?

**Đáp án:** Không. ARG có thể lộ trong build metadata, logs, cache/provenance hoặc artifact khi được dùng. Dùng BuildKit secret/SSH mount cho credential build-only hoặc runtime secret provider cho secret mà ứng dụng cần lúc chạy. Cả hai cách vẫn cần ngăn ứng dụng in/ghi lại secret.

### Bài G — Vì sao `COPY private-key; RUN rm private-key` nguy hiểm?

**Đáp án:** Nếu key đã được copy vào layer trước, việc xóa ở layer sau có thể chỉ thêm một thay đổi mới, không loại byte từ layer cũ/cache. Secret không nên vào build context hoặc image layer; inject qua mechanism chuyên dụng.

### Bài H — `EXPOSE 8080` có mở host port 8080?

**Đáp án:** Không. `EXPOSE` chủ yếu ghi metadata về cổng dự kiến. Port publishing thực tế phải được runtime/orchestrator cấu hình (ví dụ `-p`). Và ngay cả có port mapping, service phải **lắng nghe đúng address/port** và network policy cho phép.

### Bài I — `CMD ["echo", "$APP_MODE"]` có expand biến?

**Đáp án:** Không tự động. Exec-form CMD truyền literal argument `$APP_MODE` cho `echo`. Nếu cần, ứng dụng nên đọc environment, hoặc chủ động chạy shell `sh -c` với thiết kế xử lý input và signal phù hợp.

### Bài J — ENTRYPOINT và CMD tương tác thế nào?

```dockerfile
ENTRYPOINT ["echo"]
CMD ["hello"]
```

**Câu hỏi:** Nếu chạy `docker run IMAGE goodbye`, process thường thực hiện gì?

**Đáp án:** Với exec-form ENTRYPOINT, runtime giữ entrypoint `echo` và dùng `goodbye` thay default CMD arguments. Việc có image tag/command hợp lệ và executable thực tế phải được kiểm chứng riêng.

### Bài K — Shell wrapper có thể làm container không dừng đúng?

**Tình huống:** ENTRYPOINT gọi `/bin/sh -c "my-server"`, nhưng service không nhận SIGTERM đúng.

**Đáp án:** Shell có thể làm PID 1 và không forward signals/thu hồi children như ứng dụng kỳ vọng. Dùng exec-form ENTRYPOINT gọi server trực tiếp hoặc một startup script kết thúc bằng `exec my-server ...`, với graceful shutdown/timeout và init policy được kiểm thử.

### Bài L — Multi-stage có tự giữ ENV của builder?

**Tình huống:** Stage builder có `ENV BUILD_MODE=debug`, final stage lại bắt đầu bằng `FROM alpine:...` độc lập.

**Đáp án:** Không tự kế thừa environment metadata từ builder stage độc lập. Chỉ những file/artifacts được copy từ builder hoặc được tạo trong final stage tồn tại. Nếu final stage lại `FROM builder` thì quan hệ kế thừa stage khác.

### Bài M — Bind mount làm biến mất file cấu hình trong image

**Tình huống:** Dockerfile `COPY config/default.yml /app/config/default.yml`, nhưng khi chạy mount host directory vào `/app/config`, file đó không còn nhìn thấy.

**Đáp án:** Bind mount có thể **che nội dung image ở mountpoint**. Xem `docker inspect` và mount source/destination; không rebuild mù quáng hoặc chmod toàn bộ thư mục. Quyết định rõ default config ở image hay runtime mount.

### Bài N — `COPY --chown` có chỉnh quyền bind mount host?

**Đáp án:** Không. Nó thiết lập owner của file được copy trong image theo semantics tương ứng. Runtime bind mount đưa **host file/dir** vào path, áp UID/GID/ACL của nguồn và mapping theo platform. Cần provision mounted storage cho runtime identity.

### Bài O — `docker run --rm` có xóa named volume?

**Đáp án:** `--rm` xóa container sau khi dừng; nó **không mặc định xóa named volumes**. Volumes có lifecycle/backup/cleanup riêng. Không tự dùng các lệnh prune/delete trên shared host để “dọn hết” nếu chưa biết ownership.

### Bài P — `.env` trong Compose tự vào container?

**Đáp án:** Không phải mọi biến. Compose thường dùng `.env` để **nội suy Compose model**; muốn inject runtime env, service phải có `environment`/`env_file` hoặc cơ chế tương ứng. Đọc `docker compose config` (bảo vệ output nhạy cảm) và test behavior thực.

### Bài Q — Thay ConfigMap Kubernetes có thay env của process đang chạy?

**Đáp án:** Không. Env được inject lúc container process tạo. Với ConfigMap/Secret volume, runtime có thể cập nhật file theo cơ chế có độ trễ và ngoại lệ; app cần reload. Đổi deployment spec có thể tạo Pod mới nhưng không rebuild image.

### Bài R — Vì sao `localhost` trong container không trỏ tới DB host?

**Đáp án:** `localhost` thường trỏ tới loopback trong **network namespace của chính container**. Database trên host/container khác có địa chỉ/service discovery riêng. Runtime config cần chỉ rõ DB_HOST theo network/orchestrator thay vì bake host-specific address vào image.

### Bài S — Dockerfile `USER app` đủ chống runtime privilege escalation?

**Đáp án:** Chưa đủ. Runtime có thể override user, mount host socket, cấp capabilities, privileged mode, writable hostPath hoặc quyền network rộng. Cần review cả image policy **và** deployment runtime securityContext/flags/ACL/secret scopes.

### Bài T — Thiết kế một release có thể kiểm tra

**Yêu cầu:** Một ứng dụng chạy cùng binary ở staging và production. Nêu các thông tin đặt ở build, runtime và hệ thống giám sát, đồng thời mô tả một thử nghiệm âm tính.

**Đáp án:** **Build**: source revision, dependency lockfile, base image digest, binary và default ENTRYPOINT. **Runtime**: APP_ENV/DB_HOST, secret từ provider, volume, network, UID, ports, CPU/RAM, health/readiness policy. **Audit**: image digest, deployment revision, config reference, timestamps, exit status, logs đã redacted và trạng thái readiness. **Negative test**: không inject DB credential hoặc gắn volume read-only; ứng dụng phải báo lỗi có kiểm soát, không mở rộng quyền và không in secret. Cùng digest phải được kiểm tra với cả staging/production config thích hợp.

## 24. Checklist xây dựng và triển khai image/container

### 24.1. Trước khi build

- [ ] Đã xác định **nội dung cần bất biến trong image**: code, dependencies, binaries, static assets.
- [ ] Base image được chọn/pin theo policy; biết OS, architecture và version.
- [ ] Dockerfile `ARG` dùng cho tham số build **không bí mật**.
- [ ] Dockerfile `ENV` chỉ chứa runtime defaults **không bí mật**, không chứa production credentials.
- [ ] Các `RUN` thực hiện thao tác build, không giả định process/environment được giữ qua bước khác.
- [ ] Đã khai báo `WORKDIR`, `USER`, `CMD/ENTRYPOINT` hợp lý.
- [ ] Không `COPY` token, `.env` bí mật hoặc private key vào image/context.
- [ ] Khi build cần credential, sử dụng cơ chế **BuildKit secret/SSH mount** và giới hạn log/cache.
- [ ] Build context, `.dockerignore`, lockfile, build cache và multi-stage artifacts được review.
- [ ] Đã kiểm tra build reproducibility, image provenance, vulnerability policy và SBOM nếu tổ chức yêu cầu.

### 24.2. Trước khi chạy container

- [ ] Đã chọn **image digest/release** đúng, không chỉ dựa vào tag mutable.
- [ ] Đã khai báo runtime env, config files và secret references rõ.
- [ ] Đã phân biệt Compose `.env` cho interpolation với `env_file` và `environment`.
- [ ] Runtime user/UID/GID và ACL/permission của mounted volumes phù hợp.
- [ ] Mount sources/destinations/read-only flags được kiểm tra; không vô tình che file cần trong image.
- [ ] Named volumes, bind mounts và external data có backup/retention policy.
- [ ] Ports/network/service discovery được cấu hình; `EXPOSE` không bị nhầm là publish.
- [ ] CPU/memory/resource limits, restart policies và log driver được xác định.
- [ ] ENTRYPOINT/CMD args, shell/exec form, PID1, signals, graceful shutdown được thử.
- [ ] Health/readiness/cancellation/timeout và exit status có phương pháp quan sát rõ.
- [ ] Không chạy privileged mode, mount socket quản trị hoặc dùng host mounts quá rộng nếu không có nhu cầu được phê duyệt.
- [ ] Cấu hình runtime không chứa secret bị in ra Docker/Compose inspect/log ở nơi công khai.

### 24.3. Khi thay đổi cấu hình

- [ ] Phân loại **thay đổi cần rebuild image** hay **cần tạo lại container/Pod**.
- [ ] Nếu chỉ thay runtime config, không tự rebuild artifact khác version mà không có lý do.
- [ ] Nếu sửa ConfigMap/Secret, biết env có **cần rollout** và mounted files có semantics update ra sao.
- [ ] Nếu sửa `.env`/Compose, biết khi nào cần `up`/recreate chứ không mặc định restart đủ.
- [ ] Đã test staging và production config với image digest được phê duyệt.
- [ ] Có rollback tương thích với database/data schema và secret rotation.
- [ ] Có báo cáo về changed config references **không làm lộ giá trị bí mật**.

### 24.4. Bốn quy tắc ngắn nhất

1. **Đóng gói thứ bất biến vào image.** Đừng đưa credential và thông tin chỉ đúng cho một deployment vào layers/config của image.
2. **Inject thứ phụ thuộc môi trường lúc runtime.** Environment, mounts, port/network, user và quota có thể thay giữa containers từ cùng image.
3. **Không trộn parser shell với Dockerfile và runtime.** `RUN` là build step; `CMD/ENTRYPOINT` là startup defaults; exec form không tự expand `$VAR`.
4. **Xác minh artifact và instance riêng.** Build pass không chứng minh app start/readiness đúng; cùng image digest không đảm bảo runtime config/secret/storage giống nhau.

**Kết luận:** Kiến trúc container đáng tin cậy tách **build-time inputs** để tạo một image có kiểm soát khỏi **runtime configuration** được cấp cho từng container. Hiểu rõ ranh giới này giúp giảm rebuild không cần thiết, tránh lộ bí mật trong image, kiểm soát process/permissions và dễ chẩn đoán lỗi khi cùng ứng dụng được chạy trên Docker CLI, Compose, CI hoặc Kubernetes.

### Tài liệu tham khảo kỹ thuật

- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `ARG`, `ENV`, `RUN`, `WORKDIR`, `USER`, `COPY`, `CMD`, `ENTRYPOINT`, `HEALTHCHECK`.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/) — ARG/ENV scope, build args, predefined build parameters.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts, SSH mounts và ranh giới với runtime credentials.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — tách builder stage và final image.
- [Docker Docs — Build cache](https://docs.docker.com/build/cache/) — cache reuse, invalidation và nguồn dependency.
- [Docker Docs — Docker build context](https://docs.docker.com/build/concepts/context/) — build context, `.dockerignore` và remote context.
- [Docker Docs — Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/) — runtime environment, user, mounts, network, command và resource settings.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — bind mount, filesystem/permission và mountpoint.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — volume lifecycle và persistence.
- [Docker Docs — Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — `.env` và Compose variable substitution.
- [Docker Docs — Compose environment precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) — thứ tự ưu tiên runtime env sources trong Compose.
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/) — `environment`, `env_file`, `ports`, `volumes`, `user`.
- [Docker Docs — Image/container runtime concepts](https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-container/) — khái niệm image và container instance.
- [Kubernetes — Define environment variables for a container](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/) — runtime `env` cho Pods.
- [Kubernetes — Configure a Pod to use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — ConfigMap env và volume semantics.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — quản lý secret và lưu ý bảo mật.
- [Kubernetes — Manage resources for containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID, groups và policy.
- [Open Container Initiative — Image specification](https://github.com/opencontainers/image-spec) — image format và metadata theo chuẩn OCI.
