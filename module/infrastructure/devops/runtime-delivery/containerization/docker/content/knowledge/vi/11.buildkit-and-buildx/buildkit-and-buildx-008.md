# SSH mount để truy cập phụ thuộc riêng trong lúc dựng

Khi xây dựng Docker image, ứng dụng có thể cần tải **thư viện, module, mã nguồn hoặc artifact nằm trong một Git repository riêng tư**. Máy lập trình viên hoặc CI runner có quyền truy cập repository đó qua SSH, nhưng tiến trình thực hiện `RUN git clone ...` bên trong Docker build không tự có khóa SSH của host. Giải pháp sai thường gặp là `COPY` private key vào image, truyền khóa qua `ARG` hoặc vô hiệu hóa xác thực SSH host; các cách này có thể làm lộ danh tính và bí mật trong layer, log hoặc artifact.

**BuildKit SSH mount** giải quyết nhu cầu xác thực theo từng bước build: `docker buildx build --ssh` chuyển quyền truy cập SSH agent vào builder, và chỉ những lệnh `RUN --mount=type=ssh` được chỉ định mới dùng được socket tạm đó. Khóa riêng vẫn do SSH agent quản lý, thay vì phải lưu trực tiếp trong Dockerfile hay filesystem của image.

Bài thuộc chương **BuildKit và Buildx** của module Docker, gắn với Dockerfile, multi-stage build, cache, giới hạn quyền khi xây dựng image, Docker Compose và bảo mật chuỗi cung ứng. Mục tiêu là có thể dùng một private dependency đúng cách, giải thích ranh giới tin cậy và xử lý lỗi khi thực hành hoặc chạy CI/CD.

> **Phạm vi:** Các ví dụ chính dùng Linux container, Docker CLI có Buildx/BuildKit và SSH agent đã được cấu hình ở **máy chạy lệnh build**. Repository riêng tư trong ví dụ là địa chỉ minh họa; bạn phải thay bằng nguồn có quyền truy cập. Không cần đưa private key, token hay mật khẩu thật vào bài tập hoặc vào Dockerfile.

## 1. Vấn đề: builder không mặc nhiên dùng được SSH của host

Một Dockerfile thông thường có thể tải các gói công khai:

```dockerfile
FROM alpine:3.22
RUN apk add --no-cache git openssh-client
RUN git clone https://github.com/git/git.git /tmp/git-source
```

Với repository riêng tư sử dụng SSH, lệnh clone lại cần:

- Một **danh tính SSH** được máy chủ Git chấp nhận, ví dụ deploy key chỉ đọc hoặc danh tính của CI runner.
- **SSH agent** có thể thực hiện ký/xác thực bằng danh tính đó, nhất là khi khóa có passphrase.
- **Host key** hợp lệ của máy chủ Git trong `known_hosts` để xác minh đang kết nối đúng máy chủ.
- Kết nối DNS, TCP/22 (hoặc cổng SSH được cấu hình), quyền repository và phiên bản Git/SSH client phù hợp.

Build được thực thi trong môi trường builder, có thể nằm trên một container/VM hoặc trên máy khác; nó **không nên** tự động thấy `~/.ssh/id_ed25519` của máy người dùng. Đây là một ranh giới an toàn có chủ đích.

```mermaid
sequenceDiagram
    participant U as Docker CLI / CI runner
    participant A as SSH agent tại runner
    participant B as BuildKit builder
    participant R as Lệnh RUN --mount=type=ssh
    participant G as Git server riêng tư
    U->>B: buildx build --ssh default
    U->>B: Cấp SSH agent forwarding qua build session
    B->>R: Mount socket tạm trong RUN được phép
    R->>G: Git SSH handshake + xác minh host key
    G-->>R: Yêu cầu chứng minh danh tính
    R->>A: Yêu cầu agent ký qua socket chuyển tiếp
    A-->>R: Kết quả ký, không xuất private key
    R-->>B: Git fetch / clone dữ liệu được phép
    B-->>U: Tạo image từ output của RUN
```

**Quan trọng:** SSH agent forwarding không đồng nghĩa private key đã được copy vào filesystem build. Tuy nhiên, **lệnh chạy trong RUN có socket** có thể yêu cầu agent ký/xác thực trong thời gian mount còn hiệu lực. Vì vậy chỉ build Dockerfile đáng tin, dùng khóa phạm vi tối thiểu và không cho mã nguồn không tin cậy chạy cùng bước SSH mount.

## 2. Hai phía của SSH mount: CLI và Dockerfile

Phải có **đủ hai phía**, không chỉ một:

| Vị trí cấu hình | Cú pháp | Vai trò |
| --- | --- | --- |
| Lệnh build tại host/CI | `docker buildx build --ssh default ...` | Cho phép phiên build truy cập SSH agent với ID `default` |
| Dockerfile, ở bước cần mạng riêng | `RUN --mount=type=ssh,id=default,required=true ...` | Cấp socket SSH **tạm thời cho riêng lệnh RUN đó** |
| Máy có CLI/CI runner | `ssh-agent`, `ssh-add` | Quản lý khóa; danh tính phải có quyền repo |
| Bên trong môi trường build | `git`, `openssh-client`, `known_hosts` | Thực hiện truy cập Git SSH và xác minh máy chủ |

Ví dụ Dockerfile cực ngắn chỉ thể hiện cú pháp:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh,id=default,required=true \
    git clone git@git.example.com:team/private-lib.git /src/private-lib
```

`git.example.com:team/private-lib.git` là repository **giả định**, không thể chạy nguyên văn nếu không có Git server và quyền tương ứng. Dockerfile trên cũng **chưa** cấu hình `known_hosts`; chỉ minh họa cặp tham số, không được dùng nguyên trạng để xây image production.

Đối với Buildx, lệnh thường dùng trên Bash/Linux/macOS (sau khi đã có agent):

```bash
docker buildx build --ssh default --progress=plain -t demo:private .
```

Có thể chỉ rõ socket bằng `--ssh default=$SSH_AUTH_SOCK`. Với Docker CLI và Buildx có tích hợp BuildKit, nhiều môi trường cũng hỗ trợ `docker build --ssh default ...`. Việc image xuất hiện trong local image store hay không phụ thuộc driver/exporter của builder; nếu dùng builder `docker-container` và muốn chạy image vừa build trên host, thường phải thêm `--load` (với kết quả single-platform thích hợp) hoặc xuất/đẩy image theo `--output`/`--push`.

### 2.1. Ý nghĩa các tùy chọn của RUN --mount=type=ssh

| Tham số | Giá trị mặc định / ý nghĩa | Khi cần |
| --- | --- | --- |
| `type=ssh` | Chọn kiểu mount SSH agent/socket | Bắt buộc |
| `id=default` | Tên danh tính/socket do lệnh build cung cấp; mặc định `default` | Đặt ID riêng khi dùng nhiều SSH identities |
| `required=true` | **Fail sớm** nếu mount không được cấp; mặc định `false` | Nên bật cho bước chắc chắn cần SSH |
| `target=...` | Đường dẫn socket bên trong build step; mặc định dạng `/run/buildkit/ssh_agent.N` | Khi cần socket ở đường dẫn cụ thể |
| `uid`, `gid` | Chủ sở hữu của socket mount; mặc định 0/0 | Khi `RUN` thực thi bằng user khác root |
| `mode` | Quyền trên socket, mặc định `0600` | Điều chỉnh có chủ đích, không mở quyền quá rộng |

Khi dùng cùng một ID, tên phải **khớp** giữa `--ssh internal=...` của Buildx và `id=internal` trong Dockerfile. `RUN --mount=type=ssh` không tồn tại ngoài bước RUN tương ứng; không có ý nghĩa sử dụng socket đó trong `CMD` ở runtime.

## 3. Chuẩn bị SSH agent trước khi chạy build

### 3.1. Kiểm tra trên Linux/macOS Bash

Nếu đã được cấp deploy key hoặc SSH identity hợp lệ, kiểm tra agent có đang hoạt động và đang giữ danh tính:

```bash
echo "$SSH_AUTH_SOCK"
ssh-add -l
```

- `SSH_AUTH_SOCK` là đường dẫn tới socket SSH agent hiện thời; biến có thể rỗng nếu chưa kết nối agent.
- `ssh-add -l` liệt kê public-key fingerprint của danh tính agent quản lý, **không in private key**. Nếu chưa có danh tính, lệnh có thể báo `The agent has no identities`.
- Nếu cần tạo agent trong shell hiện tại (chỉ với môi trường được quản lý và có quyền):

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
ssh-add -l
```

Ví dụ `~/.ssh/id_ed25519` chỉ là **đường dẫn thường gặp**; không giả định máy nào cũng có khóa đó. Dùng identity được tổ chức cấp phép và xác nhận là có quyền với đúng repository. Agent sẽ yêu cầu passphrase khi cần; **không viết passphrase vào Dockerfile, ARG hoặc log CI**.

### 3.2. Windows và CI runners

Với Windows/PowerShell, khả năng chuyển tiếp phụ thuộc loại Docker CLI, buildx builder, SSH agent và việc nó có cung cấp socket phù hợp. Nếu `--ssh default` không lấy được agent ở PowerShell, môi trường WSL/Linux shell có SSH agent có thể đơn giản hơn. Không suy rằng một đường dẫn named pipe của Windows tương đương đường dẫn socket Unix trong Linux builder.

Trong CI, thường nạp **deploy key chỉ đọc và giới hạn vào repository cần thiết** vào một agent của job, chuyển agent vào build bằng `--ssh`, rồi thu hồi/loại bỏ identity sau job. Tuyệt đối không lưu private key vào Git repository, image layer, Dockerfile hoặc artifact build. Mỗi nhà cung cấp CI có cấu hình agent riêng; cần xác nhận quyền và cơ chế xóa secret của runner.

### 3.3. Kiểm tra agent forwarding mà chưa truy cập repository riêng tư

Bạn có thể làm một **smoke test** chỉ kiểm tra socket và identity, không yêu cầu repository riêng nào. Tạo file `Dockerfile.ssh-check` trong một thư mục thực hành riêng:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN apk add --no-cache openssh-client
RUN --mount=type=ssh,id=default,required=true \
    test -S "$SSH_AUTH_SOCK" && ssh-add -l >/dev/null
CMD ["echo", "SSH agent forwarding check finished"]
```

Build trên host có agent và ít nhất một identity đang được nạp:

```bash
docker buildx build --no-cache --ssh default \
  --progress=plain -f Dockerfile.ssh-check -t ssh-mount-check:local --load .
docker run --rm ssh-mount-check:local
```

`--no-cache` ở đây giúp ép bước kiểm tra SSH được thực thi **thật** thay vì nhận lại kết quả cache; không cần dùng `--no-cache` thường xuyên cho build production. `--load` hữu ích khi builder hỗ trợ xuất kết quả single-platform về local image store, để có thể chạy image demo. Kết quả chạy container chỉ in `SSH agent forwarding check finished`; **runtime không cần agent và không nhận socket SSH**.

Nếu build thất bại vì `ssh-add -l` trả mã khác 0, kiểm tra agent có identity. Nếu BuildKit báo mount SSH `required` không sẵn có, xác minh `--ssh` và socket có được truyền từ CLI. Bài test này **không chứng minh** repository riêng tư đã cấp quyền, kết nối SSH host hợp lệ hoặc mạng đến Git server hoạt động; đó là các bước riêng.

## 4. Xác minh host key: bỏ qua bước này là một lỗi bảo mật

SSH có **hai hướng xác thực khác nhau**:

1. **Client xác minh server:** khóa host trong `known_hosts` giúp phát hiện kết nối đến máy chủ giả mạo.
2. **Server xác minh client:** SSH agent ký để chứng minh danh tính được cấp quyền repository.

Một agent có khóa hợp lệ **không thay thế known_hosts**. Nếu thiếu host key và build không tương tác, Git thường lỗi `Host key verification failed`. Tránh “sửa nhanh” bằng:

```text
StrictHostKeyChecking=no
UserKnownHostsFile=/dev/null
```

Hai tùy chọn trên bỏ hoặc làm suy yếu xác minh máy chủ SSH, tăng nguy cơ kết nối nhầm kẻ trung gian.

### 4.1. Tạo known_hosts đáng tin

Cách phù hợp là dùng một file `known_hosts` **đã được xác minh trước** rồi đưa **public host key** này vào build context để Dockerfile copy. Khóa host của server là thông tin **công khai**, không phải private key của người dùng. Nên kiểm tra fingerprint/host key từ nguồn độc lập đáng tin (tài liệu chính thức của nhà cung cấp Git, bộ phận hạ tầng hoặc kênh quản trị).

`ssh-keyscan` có thể thu thập các khóa host đang được quảng bá để làm **dữ liệu đối chiếu**:

```bash
# Chạy ở host được phép truy cập Git server, không tự tin tưởng kết quả này
ssh-keyscan -t ed25519 git.example.com > candidate_known_hosts
ssh-keygen -lf candidate_known_hosts
```

**Sau khi** đối chiếu fingerprint với nguồn đáng tin, mới dùng nội dung đã xác thực làm `known_hosts` của bài build. Chỉ chạy `ssh-keyscan ... >> known_hosts` mà không xác minh fingerprint **không chống được MITM** vì kết quả có thể đến từ server giả.

Host key có thể thay đổi hợp lệ khi nhà cung cấp luân chuyển; cần quy trình cập nhật/trusted review. Không tự bỏ kiểm tra hoặc xóa tất cả entry chỉ để làm build “chạy qua”. Nếu dùng GitHub, GitLab hoặc Git server nội bộ, hãy lấy danh sách host key theo tài liệu chính thức của **chính dịch vụ đang sử dụng**.

### 4.2. Quyền truy cập file known_hosts trong builder

Trong stage `fetch`, nên tạo thư mục `/root/.ssh` có quyền `0700` rồi copy file host key đã được xác minh:

```dockerfile
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts
RUN chmod 0644 /root/.ssh/known_hosts
```

Nếu chuyển sang `USER` non-root, cần đặt file known_hosts đúng `HOME` hoặc cấu hình `UserKnownHostsFile` cho SSH client, bảo đảm user đọc được; đồng thời cấu hình `uid/gid/mode` của SSH socket tương ứng.

## 5. Ví dụ hoàn chỉnh: lấy dependency riêng và chỉ đưa artifact cần thiết vào final image

Giả định nhóm có một repository riêng `git@git.example.com:team/private-assets.git`, chứa file **được phép đóng gói** là `assets/schema.json`. Trong trường hợp thực, bạn phải thay hostname, đường dẫn Git và ref bằng giá trị được phê duyệt. Bài này không giả định có quyền truy cập vào repo ví dụ.

Thư mục build context:

```text
private-build-lab/
├── Dockerfile
└── known_hosts        # Chứa public host key đã đối chiếu fingerprint
```

Nội dung Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1

FROM alpine:3.22 AS fetch
RUN apk add --no-cache git openssh-client
WORKDIR /src
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts
RUN chmod 0644 /root/.ssh/known_hosts

# Gắn ref cụ thể để tránh nhầm trạng thái nhánh mới thay đổi.
ARG PRIVATE_REF
RUN --mount=type=ssh,id=default,required=true \
    test -n "$PRIVATE_REF" \
    && git clone git@git.example.com:team/private-assets.git /src/private-assets \
    && cd /src/private-assets \
    && git checkout --detach "$PRIVATE_REF" \
    && test -f assets/schema.json

# Stage cuối KHÔNG có git, openssh-client hay private key.
FROM busybox:1.36 AS runtime
WORKDIR /app
COPY --from=fetch /src/private-assets/assets/schema.json ./schema.json
CMD ["cat", "/app/schema.json"]
```

Xây dựng:

```bash
# Chỉ dùng ref/tag/commit đã được duyệt trong repo có quyền truy cập
docker buildx build --ssh default \
  --build-arg PRIVATE_REF=v1.2.3 \
  --progress=plain --load \
  -t private-assets-demo:local .

docker run --rm private-assets-demo:local
```

`v1.2.3` là tag ví dụ; không đảm bảo tag này có thật. Để tăng khả năng tái tạo, **ưu tiên pin commit hash đã kiểm tra** (hoặc ref bất biến theo quy trình tổ chức). Việc dùng `ARG PRIVATE_REF` là hợp lý vì ref không phải secret; giá trị có thể hiện trong metadata/build log. **Không truyền private key qua ARG.**

Vì sao mẫu này tốt hơn copy khóa vào builder?

- SSH mount chỉ được cấp cho **một lệnh RUN** clone/checkout; các bước khác không được mặc nhiên kết nối agent.
- `known_hosts` giúp xác thực Git server; file chứa **public host key** nên có thể review trong source.
- Kết quả trong final image là **một artifact đã được cho phép**, không chứa Git client, `.git` và toàn bộ cây mã nguồn của repository riêng.
- Repo Git và các object của nó vẫn có thể nằm trong layer/cache của **fetch stage** trên builder. Ai có quyền truy cập builder/cache hoặc artifact trung gian có thể đọc được; không nên nghĩ private source tự biến mất khỏi toàn bộ hạ tầng build.
- Muốn giảm dữ liệu bí mật đi vào image, **không copy** file config chứa token, khóa API hoặc credentials từ private repository sang final image. Khi cần secret runtime, dùng cơ chế Docker/Compose secrets hoặc hệ quản lý bí mật được cấp quyền.

### 5.1. Khác nhau giữa copy một artifact và đóng gói private source

Việc repository được giữ riêng tư ở Git **không có nghĩa mọi file trong đó đều được phép nằm trong image**. Trước khi `COPY --from=fetch`, cần xác nhận:

1. Artifact cần được ứng dụng đọc lúc chạy hay chỉ phục vụ build/test?
2. Artifact có chứa dữ liệu nhạy cảm, khóa riêng, token, cấu hình môi trường hoặc bản quyền bị giới hạn phát tán không?
3. Có thể thay bằng artifact được biên dịch/đóng gói riêng, không cần mang cả source hay lịch sử Git?
4. Image cuối sẽ được đẩy lên registry nào, ai có quyền pull và có kiểm soát access/log/audit không?

Trong môi trường production, tách **builder stage chứa mã nội bộ** và **runtime stage tối thiểu**; thường chỉ copy binary, module đã build, static asset hoặc package đã kiểm soát vào runtime.

### 5.2. Một biến thể dành cho module Go riêng tư

Một ứng dụng Go sử dụng private modules qua SSH có thể cần cấu hình `GOPRIVATE` và chuyển URL repository HTTPS do module resolver yêu cầu sang SSH Git:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-alpine AS build
RUN apk add --no-cache git openssh-client
WORKDIR /src

RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts

ENV GOPRIVATE=git.example.com/team/*
RUN git config --global url."git@git.example.com:".insteadOf \
    "https://git.example.com/"

COPY go.mod go.sum ./
RUN --mount=type=ssh,id=default,required=true \
    --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

Đây là **đoạn mẫu để điều chỉnh**, không phải project độc lập: cần source Go hợp lệ, đường module đúng và commit/module version đã chốt trong `go.mod`/`go.sum`. Việc rewrite `https://git.example.com/` sang `git@git.example.com:` phụ thuộc quy ước URL của Git server thật. Nếu bước build sau `go mod download` lại cố lấy dependency riêng (chưa cache hoặc có lệnh Git khác), bước đó cũng phải được cấp SSH mount tương ứng.

Đối với Go, `GOPRIVATE` giúp điều chỉnh cách truy cập modules riêng tư, tránh dùng public proxy/checksum database cho các module khớp pattern; nhưng nó **không tự cung cấp SSH identity**. Vẫn cần agent forwarding và cấu hình Git phù hợp.

## 6. Dùng trong Docker Compose

Với service có thuộc tính `build`, Compose build specification hỗ trợ danh sách `ssh`:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      ssh:
        - default
      args:
        PRIVATE_REF: v1.2.3
    image: private-assets-demo:local
```

Ví dụ này giả định Dockerfile từ mục 5, file `known_hosts` đã xác minh và agent host sẵn có. Chạy:

```bash
docker compose build app
docker compose run --rm app
```

`build.ssh` là cấu hình **lúc build**, không đồng nghĩa service đang chạy được cấp quyền SSH agent. Không thêm mount `~/.ssh` hoặc biến `SSH_AUTH_SOCK` vào phần `volumes` / `environment` của service để “tiếp tục dùng SSH”, trừ khi có nhu cầu runtime đã được đánh giá riêng.

Trong CI, Compose có thể được dùng tương tự với danh tính agent chỉ đọc; bảo đảm CI runner truy cập được Docker daemon/builder và DNS/network của Git server.

## 7. SSH mount, secret mount và những cơ chế khác

| Cơ chế | Dùng để làm gì? | Lưu ý |
| --- | --- | --- |
| `RUN --mount=type=ssh` | Cấp SSH agent/socket cho Git SSH trong một RUN | Phù hợp SSH identity, có thể dùng khóa được bảo vệ bằng passphrase |
| `RUN --mount=type=secret` | Cấp token hoặc file bí mật tạm cho một RUN | Hợp với registry token, credential HTTP, API key; không phải SSH agent forwarding |
| `--build-arg` / Dockerfile `ARG` | Đưa tham số build **không nhạy cảm** như ref hoặc phiên bản | Giá trị có thể lộ qua history, metadata, log/provenance |
| Dockerfile `ENV` | Đặt biến môi trường lưu trong image | Không dùng để lưu khóa/token |
| `COPY ~/.ssh/...` hoặc đưa khóa vào context | Cố đưa file khóa vào layer | **Không khuyến nghị**; rủi ro lộ khóa qua layer/cache/artifact |
| Git context remote hoặc `ADD git@...` | Builder tải source trực tiếp từ Git | Cơ chế auth có thể là **pre-flight** hoặc auth dành cho Git source, cần đọc đúng tài liệu từng phương pháp |

Đối với **remote Git build context** qua HTTPS, BuildKit có các secret pre-flight như `GIT_AUTH_TOKEN` hoặc `GIT_AUTH_HEADER`, khác với `RUN --mount=type=ssh` tải dependency **từ bên trong Dockerfile**. Còn khi dùng Git URL qua SSH làm context hoặc nguồn `ADD`, Builder cũng có thể yêu cầu SSH credentials qua `--ssh`, nhưng không nhất thiết đi qua một lệnh `RUN` do bạn tự viết.

Đừng nhầm `--secret` với `--ssh`: cả hai đều giúp tránh ghi trực tiếp bí mật vào image, nhưng **giao thức sử dụng, API và cách cấp quyền khác nhau**. Nên chọn đúng loại cho dependency.

## 8. Bảo mật của SSH agent forwarding

SSH mount an toàn hơn việc COPY private key vào image **nếu được dùng đúng**, nhưng nó không đảm bảo mọi build tự động an toàn.

### Ranh giới cần bảo vệ

- **Dockerfile không tin cậy:** mã trong lệnh RUN có socket có thể cố dùng agent để xác thực tới các server khác mà key được phép. Không cấp agent cho Dockerfile từ pull request, nguồn ngoài hoặc dependency script chưa được review.
- **Least privilege:** dùng deploy key **read-only** chỉ cho đúng repository; hạn chế quyền push/admin và dùng identity riêng cho từng pipeline thay vì khóa cá nhân có quyền rộng.
- **Giới hạn bước:** đặt `--mount=type=ssh` chỉ ở RUN cần fetch, không gắn ở mọi lệnh build; dùng `required=true` khi cần fail sớm.
- **Xác minh Git host key:** duy trì `known_hosts` đã được review, không tắt `StrictHostKeyChecking` để né lỗi.
- **Bảo vệ cache và output:** SSH socket không tồn tại trong final image theo cơ chế mount, nhưng **file Git đã tải về và output command** có thể nằm trong layer builder/cache. Kiểm tra nội dung final stage, BuildKit cache exporter, log và registry ACL.
- **Không log credential:** không chạy `env` để in tất cả biến CI, không dùng `set -x` trong bước shell có token, không lưu key hoặc output nhạy cảm dưới dạng build artifact.
- **Quản lý thời gian hiệu lực:** CI cấp danh tính trong lúc build cần thiết; dọn agent, thu hồi key/rotate khi có nghi vấn; không chuyển agent vào container runtime.

Một lớp tấn công thường bị đánh giá thấp là **supply-chain dependency**: khi RUN đang có quyền agent, hook/script do dependency không tin cậy kiểm soát có thể cố lợi dụng socket. Nên xem xét tải dependency có kiểm soát, pin commit và tránh chạy script không tin cậy khi SSH mount đang hiện diện.

### Đối chiếu những gì nằm trong final image

Sau build (với repo thật và kết quả được phép):

```bash
docker image inspect private-assets-demo:local
docker image history --no-trunc private-assets-demo:local
docker run --rm private-assets-demo:local
```

`image inspect` và `history` giúp kiểm tra metadata/lịch sử, **không chứng minh tuyệt đối** mọi byte nhạy cảm đã vắng mặt. Với artifact nội bộ cần quét file/layer, phân quyền registry, kiểm tra SBOM và đối chiếu nội dung final stage. Tránh chia sẻ toàn bộ kết quả inspect nếu có metadata nhạy cảm.

## 9. Cache và khả năng tái tạo với private dependencies

BuildKit có thể dùng cache của bước `RUN` trước đó. **Nội dung private key hoặc trạng thái agent không phải cơ chế invalidate cache thông thường**; builder có thể coi bước clone đã có kết quả phù hợp và **không cần truy cập Git server trong lần build kế tiếp**.

Ví dụ Dockerfile chứa:

```dockerfile
ARG PRIVATE_REF
RUN --mount=type=ssh,required=true \
    git clone git@git.example.com:team/private-assets.git /src/private-assets \
    && cd /src/private-assets \
    && git checkout --detach "$PRIVATE_REF"
```

Lệnh build với **cùng** Dockerfile và `PRIVATE_REF` có thể tái sử dụng cache, dù nội dung một branch/tag trên Git server đã thay đổi. Điều này khiến build dựa trên ref mutable khó kiểm soát:

1. **Pin dependency** theo commit/digest bất biến khi quy trình cho phép; không chỉ dựa vào branch `main`.
2. Ghi ref, commit, phiên bản toolchain và nguồn Git vào nhật ký phát hành; `ARG PRIVATE_REF` làm ref trở thành một phần input được quản lý của bước build.
3. Khi cần **kiểm tra lại thật** kết nối SSH/permission, dùng `docker buildx build --no-cache ...` hoặc cách vô hiệu cache thích hợp, không kết luận “key đã hoạt động” từ build chỉ toàn cache hit.
4. Tách fetch dependency khỏi runtime image; chỉ đưa artifact đã phê duyệt qua `COPY --from`.
5. Nếu dependency hoặc key bị thu hồi, xem xét cache đã chứa dữ liệu nội bộ và áp dụng chính sách lưu/xóa cache của builder/CI theo quyền truy cập.

Cache giúp tiết kiệm thời gian nhưng **không phải kho bí mật**. Đừng xuất builder cache chứa private source sang registry công khai hoặc cho người không có quyền đọc.

## 10. Các lỗi thường gặp và cách chẩn đoán

| Lỗi/hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `invalid flag --mount`, cú pháp Dockerfile không được hiểu | Build không dùng BuildKit/frontend Dockerfile phù hợp | Dùng BuildKit/Buildx và `# syntax=docker/dockerfile:1`; kiểm tra phiên bản builder |
| `SSH_AUTH_SOCK` rỗng, `ssh-add -l` không thấy key | Agent chưa chạy hoặc chưa nạp identity | Kiểm tra agent ở host/CI, nạp đúng deploy key rồi thử lại |
| `required SSH mount ... not found` | Quên `--ssh`, sai ID, agent socket không truy cập được | Đối chiếu `--ssh default` với `id=default, test `--no-cache` |
| `Permission denied (publickey)` | Agent có key nhưng key không được phép repo, sai user/URL SSH, server từ chối | Kiểm tra identity, repo ACL, host/user SSH, deploy key scope; không in private key |
| `Host key verification failed` | Thiếu/sai `known_hosts` hoặc máy chủ thay host key | Xác minh host fingerprint với nguồn tin cậy, cập nhật file có review |
| `ssh: Could not resolve hostname` | DNS/network builder không tới Git server | Kiểm tra DNS trong builder, proxy/VPN/network policy |
| `Connection timed out` / `Connection refused` | Firewall/port SSH, route, proxy, VPN, service down | Xem kết nối từ môi trường builder và cổng SSH của Git host |
| `git: not found` / `ssh: not found` | Image builder thiếu git/openssh-client | Cài tool trong **builder stage**, không cần giữ ở final image |
| `Permission denied` trên socket mount khi dùng `USER` non-root | UID/GID/mode socket không phù hợp | Điều chỉnh `uid`, `gid` hoặc dùng bước fetch chạy root có giới hạn |
| Build thành công dù chưa cấp agent | Bước fetch được trả từ cache hoặc `required=false` và logic lệnh không thực sự dùng SSH | Build `--no-cache` để thử forwarding, dùng `required=true` |
| Local build được, CI không được | CI chưa cấp SSH agent, ref/ACL khác, builder driver, known_hosts hoặc network khác | Đối chiếu môi trường runner, secrets và cấu hình build SSH |
| Runtime image chứa source/private package không mong muốn | Copy toàn bộ fetch stage hoặc các file nhạy cảm sang runtime | Chỉ `COPY --from` artifact cần, quét output và quyền registry |
| Thay Git tag nhưng output vẫn cũ | Tag mutable, cache hit, build arg không đổi | Pin commit, ghi lại ref và kiểm soát invalidation |

### Thứ tự kiểm tra khuyến nghị

```mermaid
flowchart TD
    A["Build không tải được private repo"] --> B{"Agent trên máy gọi build có identity?"}
    B -->|Không| C["Khởi tạo/nạp agent và kiểm tra SSH_AUTH_SOCK"]
    B -->|Có| D{"Có --ssh và RUN mount cùng id?"}
    D -->|Không| E["Sửa --ssh / id, required=true, thử --no-cache"]
    D -->|Có| F{"Lỗi host key?"}
    F -->|Có| G["Xác minh fingerprint và known_hosts tin cậy"]
    F -->|Không| H{"Lỗi publickey?"}
    H -->|Có| I["Kiểm tra quyền repo, user và SSH identity"]
    H -->|Không| J["Kiểm tra DNS, port, VPN, Git URL và Git client"]
```

**Đừng in private key để debug.** Nếu cần log BuildKit rõ hơn, dùng `--progress=plain` với mức log không chứa token và không bật chế độ shell tracing trên lệnh bí mật. Không được thay lỗi xác minh host key bằng việc tắt SSH verification.

## 11. Checklist áp dụng trong CI/CD

1. **Nguồn được tin cậy:** Dockerfile và dependency fetch script phải được review; PR không tin cậy không tự được dùng agent có quyền repository nội bộ.
2. **Danh tính riêng:** Deploy key/read-only identity phục vụ đúng repository; agent chỉ được cấp trong job/phạm vi cần thiết.
3. **Host key tin cậy:** File `known_hosts` quản lý trong source/config đã qua xác minh fingerprint; có quy trình thay khóa server.
4. **Builder hợp lệ:** BuildKit/Buildx đã cấu hình; `--ssh` ID khớp với `RUN --mount=type=ssh,id=...`.
5. **Phân tách stage:** Builder có Git/SSH client; final image không chứa private key, socket, toàn bộ repo hoặc toolchain không cần thiết.
6. **Khóa phụ thuộc:** Pin version/commit được phê duyệt và lưu provenance cần thiết; tránh reliance vào branch mutable.
7. **Kiểm thử:** Khi cần, xác minh không dùng cache, sau đó chạy smoke/integration test với image cuối; kiểm tra TLS, cổng, UID/GID, giới hạn tài nguyên.
8. **Bảo vệ artifact:** Registry, builder cache và build logs có chính sách quyền truy cập; quét image và kiểm soát dữ liệu nội bộ.
9. **Không mang credential sang runtime:** Docker Compose `build.ssh` chỉ dành cho build; runtime secret được cấp qua giải pháp riêng.
10. **Khả năng thu hồi:** Có quy trình rotate/revoke key và làm sạch cache/artifact có thể chứa private source khi xảy ra sự cố.

## 12. Bài tập thực hành và câu hỏi

### 12.1. Bài lab không cần repository riêng

1. Kiểm tra SSH agent của shell bằng `echo "$SSH_AUTH_SOCK"` và `ssh-add -l`. Nếu được phép, dùng identity thử nghiệm có quyền tối thiểu và đã được nạp.
2. Tạo `Dockerfile.ssh-check` ở mục 3.3, build bằng `docker buildx build --no-cache --ssh default --progress=plain -f Dockerfile.ssh-check --load -t ssh-mount-check:local .`.
3. Bỏ `--ssh default` rồi build lại với `--no-cache`. Giải thích vì sao `required=true` giúp nhận ra cấu hình thiếu agent trước khi chạy lệnh SSH.
4. Nếu có **Git repository riêng mà bạn được cấp quyền**, chuẩn bị `known_hosts` đã được đối chiếu fingerprint và thử Dockerfile fetch ở mục 5 với commit đã phê duyệt.
5. So sánh những gì có trong builder stage và runtime stage. Xác minh image cuối chỉ có artifact cần thiết, không có agent socket.
6. Dọn image demo trên máy của bạn bằng `docker image rm ssh-mount-check:local` khi không còn container sử dụng nó. Chỉ xóa đúng image do bài tập tạo.

### 12.2. Câu hỏi suy luận

1. Vì sao không nên dùng `COPY id_ed25519 /root/.ssh/id_ed25519` rồi xóa file đó ở một `RUN` sau?
2. `--ssh default` ở lệnh build và `RUN --mount=type=ssh,id=default` trong Dockerfile liên hệ thế nào?
3. `required=true` có lợi ích gì? Vì sao build thành công từ cache không chứng minh agent hiện tại có quyền?
4. Vì sao cần `known_hosts` dù SSH agent đã có đúng deploy key?
5. SSH mount có làm private key xuất hiện trong final image không? Tại sao vẫn cần bảo vệ builder cache và mã RUN không tin cậy?
6. Khi gặp `Host key verification failed` và `Permission denied (publickey)`, nguyên nhân và hướng khắc phục khác nhau thế nào?
7. `GOPRIVATE` giúp Go xử lý private modules ra sao, và vì sao nó không thay thế cơ chế SSH authentication?
8. Khi nào nên dùng `type=secret` thay vì `type=ssh`? Vì sao `ARG PRIVATE_KEY=...` không phù hợp?
9. Vì sao không nên tải dependency theo nhánh `main` không khóa ref rồi tuyên bố build có thể tái tạo?
10. Trong Compose, `build.ssh` có đồng nghĩa container service khi chạy được truy cập agent không?

## Tài liệu tham khảo

- [Dockerfile reference — RUN --mount=type=ssh](https://docs.docker.com/reference/dockerfile/#run---mounttypessh): cú pháp, thuộc tính `id`, `required`, `uid`, `gid`, `mode` và ví dụ agent forwarding.
- [Docker CLI — docker buildx build / --ssh](https://docs.docker.com/reference/cli/docker/buildx/build/#set-the-ssh-agent-socket-or-keys-to-expose-to-the-build---ssh): cách cung cấp SSH agent/key cho build.
- [Docker Docs — Build secrets, SSH mounts](https://docs.docker.com/build/building/secrets/#ssh-mounts): sự khác nhau giữa SSH mount, secret mount và Git authentication.
- [Docker Docs — Build secrets, Git authentication for remote contexts](https://docs.docker.com/build/building/secrets/#git-authentication-for-remote-contexts): pre-flight authentication với remote Git context qua HTTPS.
- [Docker Compose Build Specification — ssh](https://docs.docker.com/reference/compose-file/build/#ssh): `build.ssh` cho service được build bằng Compose.
- [Docker Docs — Using secrets with GitHub Actions](https://docs.docker.com/build/ci/github-actions/secrets/): mẫu tải private Go modules và cấu hình SSH mount trong CI.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): vì sao thay đổi secrets không tự bảo đảm cache invalidation.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách công cụ/source trong builder khỏi artifact runtime.
