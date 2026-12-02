# Truyền build secrets hoặc SSH theo khả năng hỗ trợ trong Docker Compose

## Mục tiêu bài học

Một số image không thể build chỉ từ mã nguồn công khai: quá trình cài dependency cần token truy cập private package registry, hoặc bước lấy thư viện từ Git phải xác thực bằng SSH. Nếu truyền token bằng `ARG`, `ENV` hoặc sao chép private key vào build context, bạn có thể vô tình lưu thông tin nhạy cảm vào layer, metadata, lịch sử build hoặc log.

Docker Compose hỗ trợ khai báo **đầu vào bí mật ở thời điểm build** thông qua `build.secrets` và **chuyển tiếp quyền xác thực SSH** qua `build.ssh` khi builder, Dockerfile frontend và phiên bản Compose đang dùng hỗ trợ. Đây là những tính năng của quá trình **xây dựng image**, khác với secrets mà container sử dụng sau khi đã chạy.

Sau bài này, bạn có thể:

- Phân biệt `build.args`, `build.secrets`, `build.ssh` và `services.<service>.secrets` theo thời điểm, mục đích và cách sử dụng.
- Khai báo build secret từ một file cục bộ và đọc file đó tại một chỉ thị `RUN --mount=type=secret` trong Dockerfile.
- Xác định khi nào cần `RUN --mount=type=ssh`, cách dùng SSH agent và các điều kiện cần để lấy private Git dependency.
- Kiểm tra hỗ trợ BuildKit/Compose, phát hiện lỗi thiếu secret, thiếu agent, lỗi quyền truy cập hoặc lỗi host key.
- Giữ bí mật ngoài Git, build context, image, log và pipeline; hiểu giới hạn của cơ chế mount tạm.
- Thực hành build một service, chạy healthcheck và xác nhận build secret không tự trở thành runtime secret.

> Ví dụ dưới đây dùng giao diện Compose v2 (`docker compose`) với builder hỗ trợ Dockerfile BuildKit mounts. Tính năng phụ thuộc phiên bản của Docker Compose, Docker Engine, BuildKit/Buildx, driver builder và hệ điều hành. Không mặc định mọi môi trường CI, remote builder hoặc Docker cũ đều hỗ trợ giống nhau; hãy kiểm tra năng lực công cụ trước khi áp dụng.

## 1. Hai giai đoạn khác nhau của vòng đời container

Khi khai báo service trong Compose, cần tách **build time** và **run time**:

~~~mermaid
flowchart LR
    Host["Máy build / CI<br/>file secret hoặc SSH agent"]
    Compose["Docker Compose<br/>build.secrets / build.ssh"]
    Build["BuildKit: Dockerfile RUN<br/>mount tạm theo chỉ thị"]
    Image["Image tạo thành"]
    Run["Container chạy<br/>service + network + volume"]
    Runtime["Runtime secrets (nếu khai báo)"]
    Host --> Compose --> Build --> Image --> Run
    Runtime --> Run
~~~

| Cơ chế | Thời điểm | Đường truyền điển hình | Mục đích |
|---|---|---|---|
| `build.args` | Build | `build.args` → Dockerfile `ARG` | Tham số build **không nhạy cảm**, ví dụ chọn target hoặc cờ tính năng. |
| `build.secrets` | Build | Secret source → `RUN --mount=type=secret` | Tạm cấp token, file cấu hình registry hoặc chứng chỉ cho một bước build. |
| `build.ssh` | Build | SSH agent/key source → `RUN --mount=type=ssh` | Xác thực tới private Git server mà không chép private key vào image. |
| `services.web.environment` | Run | Biến môi trường → tiến trình trong container | Cấu hình runtime, ví dụ `APP_MODE` hoặc host database. |
| `services.web.secrets` | Run | Secret source → file trong container đang chạy | Mật khẩu hoặc khóa mà ứng dụng phải đọc **sau** khi image đã build. |
| `volumes` | Run | Named volume hoặc bind mount → filesystem container | Dữ liệu bền vững hoặc chia sẻ file ở thời điểm chạy. |

**Quy tắc quan trọng:** Đặt secret ở mục `secrets` cấp cao của Compose mới chỉ khai báo **nguồn**. Để dùng khi build, service phải liệt kê ở `build.secrets`; để đọc khi chạy, service phải liệt kê ở `services.<name>.secrets`. Hai phạm vi **không tự động cấp quyền thay cho nhau**.

Mục tiêu của `RUN --mount=type=secret` và `RUN --mount=type=ssh` là đưa đầu vào đến đúng bước build cần sử dụng, thay vì lưu chúng trong một layer. Tuy nhiên, lệnh trong `RUN` vẫn có thể cố ý hoặc vô tình ghi secret vào file output, stdout, cache ứng dụng hoặc artifact. Mount tạm **không bảo vệ được một Dockerfile hay builder không đáng tin cậy**.

## 2. Vì sao không truyền mật khẩu bằng `ARG`, `ENV` hoặc `COPY`?

Ví dụ sau có rủi ro:

~~~dockerfile
FROM alpine:3.20
ARG PRIVATE_TOKEN
RUN echo "using token: $PRIVATE_TOKEN"
~~~

~~~yaml
services:
  app:
    build:
      context: .
      args:
        PRIVATE_TOKEN: ${PRIVATE_TOKEN}
~~~

Nếu dùng cách này, token có thể lọt vào log build, metadata/provenance, lịch sử image, dữ liệu lưu trong layer hoặc hệ thống CI. Dù kết quả cụ thể còn tùy builder và cách ghi Dockerfile, **build arg không được thiết kế để giữ bí mật**.

Cách khác cũng không phù hợp:

~~~dockerfile
COPY .ssh/id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@github.com:example/private-repo.git
RUN rm /root/.ssh/id_ed25519
~~~

Lệnh `rm` ở một layer sau không chắc loại private key khỏi layer trước đó. Nếu đưa key vào build context hoặc copy vào image, nguy cơ lộ khóa tồn tại cả khi file không còn hiện ở filesystem cuối.

Tương tự, không nên dùng `ENV TOKEN=...`, truyền credential trong URL `https://token@host/...` hoặc đặt password trực tiếp ở `command` chỉ để build. Các giá trị này có thể bị lộ qua image config, logs hoặc lệnh kiểm tra cấu hình.

**Thay thế phù hợp:** Dùng BuildKit secret mount cho file/token; dùng SSH forwarding cho xác thực Git bằng SSH; và thiết kế bước build để đầu ra không chứa credential.

## 3. Kiểm tra điều kiện hỗ trợ trước khi thực hành

Trên máy đã cài Docker, kiểm tra:

~~~bash
docker compose version
docker buildx version
docker info
docker compose build --help
~~~

- `docker compose version` xác nhận đang dùng Compose v2; các bản quá cũ có thể thiếu hoặc xử lý khác một số mục trong Compose Build Specification.
- `docker buildx version` cho biết Buildx CLI có sẵn. Các lệnh `RUN --mount=type=secret` và `RUN --mount=type=ssh` cần BuildKit frontend/builder hỗ trợ.
- `docker info` kiểm tra khả năng kết nối Docker Engine và thông tin môi trường.
- `docker compose build --help` giúp xác nhận các cờ build mà phiên bản thực tế cung cấp; cùng với `docker compose config` để kiểm tra khai báo Compose.

Dockerfile ví dụ bắt đầu bằng:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

Chỉ thị này chọn Dockerfile frontend theo nhánh ổn định v1 trong môi trường có hỗ trợ tải và chạy frontend đó. Nếu builder bị chặn tải image frontend hoặc quá cũ, bước build có thể thất bại trước khi tới secret. Hãy xử lý điều kiện hạ tầng hoặc chọn frontend phù hợp thay vì thay secret bằng `ARG`.

**Khi nào nên có phương án khác?** Nếu builder đang dùng không hỗ trợ `build.secrets` hoặc `build.ssh`, hãy nâng cấp Compose/BuildKit hoặc dùng quy trình build được môi trường đó hỗ trợ và có bảo vệ credential tương đương. Không nên tự động hạ cấp sang `COPY` private key hay `ARG` password để “build cho qua”.

## 4. Bài thực hành A: truyền build secret từ một file

Ví dụ này cố tình **không dùng token thật để truy cập dịch vụ bên ngoài**. Nó kiểm tra rằng secret file được BuildKit cấp tạm ở bước build rồi không xuất hiện trong container chạy, giúp học viên thử ngay trên máy phát triển.

Tạo cấu trúc sau:

~~~text
build-secret-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── .gitignore
├── public/
│   └── index.html
└── secrets/
    └── build_token.txt
~~~

### 4.1. Chuẩn bị file secret

Trên Linux/macOS/WSL với shell Bash:

~~~bash
mkdir -p secrets public
printf 'local-demo-token-change-me\n' > secrets/build_token.txt
~~~

Đây là **giá trị giả dành cho lab**, không phải token production. Nếu dùng credential thật trong các bài nâng cao, lấy từ nguồn được phép, cấp quyền file phù hợp và không đưa nội dung vào terminal, commit hay log.

Trong `.gitignore`:

~~~gitignore
secrets/
.env
~~~

Trong `.dockerignore`:

~~~dockerignore
secrets/
.git/
.env
~~~

`.gitignore` giúp tránh commit local secret; `.dockerignore` loại secret khỏi **build context** nên câu lệnh `COPY . .` trong Dockerfile về sau khó vô tình đưa chúng vào image. Hai cơ chế có vai trò khác nhau. Tệp secret vẫn có thể được Compose đọc **từ host** như nguồn riêng của BuildKit, dù thư mục `secrets/` bị loại khỏi build context.

Tạo `public/index.html`:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Build secret lab</title>
  <body><h1>Image built successfully</h1></body>
</html>
~~~

### 4.2. Dockerfile đọc secret chỉ trong một `RUN`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /srv

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token && \
    echo "Build secret mount is available"

COPY public/index.html /srv/index.html

EXPOSE 8000

CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
~~~

Lệnh `RUN` dùng mount loại `secret`, có `id=build_token` và `required=true`. Với vị trí mặc định, secret xuất hiện **trong bước RUN đó** ở `/run/secrets/build_token`. `test -s` chỉ kiểm tra file tồn tại và không rỗng; nó không in token.

Phần `echo` chỉ in một thông điệp cố định. Không dùng `cat /run/secrets/build_token` trong log build, không copy file secret vào `/srv` và không truyền nội dung secret vào `ENV`. Các chỉ thị `RUN` tiếp theo không được mặc nhiên nhìn thấy cùng mount trừ khi khai báo lại `--mount=type=secret`.

`required=true` giúp fail sớm khi BuildKit không nhận được secret mà bước build bắt buộc phải có. Trạng thái cache có thể ảnh hưởng việc có thực thi lại bước `RUN` hay không; phần 7 sẽ xử lý điều này.

### 4.3. Khai báo Compose: `build.secrets`

Tạo `compose.yaml`:

~~~yaml
name: build-secret-lab

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - build_token
    image: local/build-secret-lab:dev
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

secrets:
  build_token:
    file: ./secrets/build_token.txt
~~~

Có **hai nơi tham chiếu cùng tên**:

1. `secrets.build_token.file` cấp nguồn file secret trên host; đường dẫn tương đối theo ngữ cảnh của project/tệp Compose.
2. `services.web.build.secrets: [build_token]` cấp secret đó cho build của service `web`.

Trong Dockerfile, `id=build_token` trùng với tên secret mà build nhận được. Không khai báo `services.web.secrets`, vì server HTTP sau khi khởi động **không cần** token này.

### 4.4. Build, chạy và xác nhận

Từ thư mục lab:

~~~bash
docker compose config -q
docker compose build --no-cache web
docker compose up -d web
docker compose ps
docker compose logs --tail=50 web
curl -i http://127.0.0.1:8080/
~~~

Kỳ vọng:

- `config -q` trả mã 0 nếu Compose chấp nhận mô hình.
- Lệnh `build` chạy được bước `RUN --mount=type=secret` và in `Build secret mount is available`, không in nội dung token.
- `web` khởi động và lần lượt đạt `running` rồi `healthy` nếu healthcheck thành công.
- `curl` trả HTTP `200` và nội dung `Image built successfully` từ file HTML.

Thử chứng minh secret **không được khai báo cho runtime**:

~~~bash
docker compose exec -T web sh -c \
  'if [ -e /run/secrets/build_token ]; then echo unexpected-runtime-secret; exit 1; else echo no-runtime-secret; fi'
~~~

Nếu chỉ dùng đúng Compose/Dockerfile của bài, kết quả kỳ vọng là `no-runtime-secret`. Việc secret không được tự động gắn vào container **không phải bằng chứng tuyệt đối rằng image không thể chứa secret do một lệnh build khác ghi lại**; để bảo vệ dữ liệu thật phải kiểm tra cả Dockerfile, script build và artifact đầu ra.

Sau khi thực hành:

~~~bash
docker compose down
~~~

Stack này không cần named volume. Nếu mở rộng sang ứng dụng có database và dữ liệu bền vững, `down` thông thường giữ named volume, còn `down -v` xóa volume do project quản lý. Build secret và runtime volume giải quyết những vấn đề khác nhau.

## 5. Mẫu dùng secret cho tác vụ thật: private package registry

Trong thực tế, build secret hữu ích khi cần cài dependency riêng tư. Giả sử một ứng dụng Node.js có `package.json` và `package-lock.json` tham chiếu package trong private registry; công cụ `npm` cần file `.npmrc` chứa thông tin xác thực.

Ví dụ Compose:

~~~yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - npmrc

secrets:
  npmrc:
    file: ./secrets/npmrc
~~~

Ví dụ một phần Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Ở đây:

- `id=npmrc` liên kết tới build secret trong Compose.
- `target=/root/.npmrc` đặt file credential vào vị trí mà `npm` đang chạy với user root có thể đọc.
- `npm ci` dùng file đó trong **duy nhất bước RUN** để tải dependency.
- File `.npmrc` từ secret mount không bị BuildKit tự đưa vào layer, miễn là script không tự copy hoặc ghi nội dung của nó sang vị trí khác.

Nếu Dockerfile chuyển sang `USER node` trước bước cài dependency, đường dẫn `/root/.npmrc` và quyền đọc có thể không phù hợp. Hãy đặt `target` ở vị trí user thực thi có quyền đọc hoặc sử dụng các tùy chọn mount như `uid`, `gid` và `mode` theo khả năng frontend. Kiểm tra lại bằng build thật; không bật chế độ debug in token.

Ví dụ này **cần một registry thật và file npmrc hợp lệ**; đó là tình huống áp dụng, không phải một bài lab chạy được chỉ bằng cách sao chép snippet. File `secrets/npmrc` cần được cấp phát an toàn bởi người có quyền hoặc CI secret store, không để trong repository. Khi dùng CI, hãy cung cấp file secret tạm theo cơ chế của CI và xóa an toàn sau phiên build phù hợp.

Một số công cụ package manager có cache riêng và cách ghi log riêng. Mount secret đúng cách không bảo đảm mọi script dependency đều an toàn; hãy kiểm soát chính sách build và nội dung package được tải.

## 6. Khi nào dùng SSH forwarding thay cho secret file?

**SSH build mount** phù hợp khi một bước Dockerfile cần truy cập Git server hoặc dịch vụ tương thích với SSH public-key authentication. Ý tưởng là để builder sử dụng **khả năng ký/xác thực của agent**, thay vì sao chép private key vào layer của image.

Ví dụ lấy thông tin từ repository riêng tư:

~~~text
git@github.com:YOUR_ORG/PRIVATE_REPOSITORY.git
~~~

Đây là địa chỉ **minh họa**. Để chạy thật, thay bằng repository bạn có quyền đọc và cấu hình đúng SSH host. Lệnh sẽ không thành công nếu chưa có key được cấp quyền hoặc builder không nhận được SSH agent.

### 6.1. Kiểm tra SSH agent trên máy build

Trên Linux, macOS hoặc WSL, một cách kiểm tra thường dùng:

~~~bash
echo "$SSH_AUTH_SOCK"
ssh-add -l
~~~

- `SSH_AUTH_SOCK` thường chỉ đường dẫn socket của SSH agent đang hoạt động.
- `ssh-add -l` liệt kê identity mà agent đang quản lý; nó không in private key.
- Nếu agent chưa có key, cần khởi động/cấu hình agent và nạp **key được phép dùng** theo quy trình của môi trường đó.

Windows PowerShell, Windows OpenSSH agent, WSL hoặc Docker Desktop có cơ chế tích hợp khác nhau; việc `ssh-add -l` chạy được trên host **chưa đủ** bảo đảm Docker builder trong máy ảo/remote nhận được agent. Hãy kiểm tra khả năng chuyển tiếp của builder đang chọn. Trong CI, cần service/credential forwarding được nền tảng đó hỗ trợ; không mặc định socket từ máy phát triển tồn tại trong runner.

### 6.2. Khai báo `build.ssh` trong Compose

Một ví dụ riêng, đặt trong file `compose.ssh.yaml`:

~~~yaml
name: ssh-build-lab

services:
  verify-private-repo:
    build:
      context: .
      dockerfile: Dockerfile.ssh
      ssh:
        - default
    image: local/ssh-build-lab:dev
~~~

`build.ssh: [default]` yêu cầu Compose cấp định danh SSH tên `default` cho builder từ khả năng SSH agent hoặc nguồn SSH mà môi trường build hỗ trợ. Không có mục `services.verify-private-repo.secrets`, vì đây là xác thực phục vụ **build**, không phải cấp private key cho container cuối.

Trên hệ thống hỗ trợ và khi cần chỉ định nguồn cụ thể, cú pháp Compose có thể nhận dạng như `default=${SSH_AUTH_SOCK}` hoặc một SSH ID gắn với key source. Cách lựa chọn nguồn thay đổi theo Compose/builder và hệ điều hành; ưu tiên agent forwarding được kiểm soát, kiểm tra `docker compose build --help` cùng tài liệu phiên bản đang dùng. Không commit đường dẫn hay nội dung private key như một thành phần cố định của dự án.

### 6.3. Dockerfile dùng `RUN --mount=type=ssh`

Ví dụ `Dockerfile.ssh`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh

# Tệp này chỉ chứa SSH host public keys đã xác minh,
# không chứa private key hay nội dung agent.
COPY build/known_hosts /root/.ssh/known_hosts
RUN chmod 600 /root/.ssh/known_hosts

RUN --mount=type=ssh,id=default,required=true \
    git ls-remote git@github.com:YOUR_ORG/PRIVATE_REPOSITORY.git HEAD > /dev/null

CMD ["sh", "-c", "echo SSH verification image built"]
~~~

Trong ví dụ:

- `id=default` phải phù hợp với SSH ID được Compose cấp.
- `required=true` giúp build báo lỗi nếu builder không nhận được SSH forwarding bắt buộc.
- `git ls-remote` xác minh khả năng đọc repository mà không copy private key hoặc toàn bộ repository vào image.
- `build/known_hosts` chứa **public host keys đã xác minh từ nguồn đáng tin cậy** để SSH kiểm tra đúng máy chủ. Không lấy `ssh-keyscan` rồi tin ngay khóa vừa nhận được mà không đối chiếu fingerprint với thông tin được nhà cung cấp công bố hoặc quy trình tin cậy của tổ chức.

Nếu mục tiêu là clone dependency thật, có thể dùng:

~~~dockerfile
RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:YOUR_ORG/PRIVATE_REPOSITORY.git /tmp/private-src
~~~

Nhưng khi clone mã riêng tư, **nội dung repository** có thể bị lưu vào image layer ở build stage; chỉ **private key** được forwarding tạm. Hãy dùng multi-stage build và copy đúng artifact được phép sang stage cuối. Không lẫn “SSH key không nằm trong image” với “mã nguồn lấy bằng SSH sẽ không thể xuất hiện trong artifact”.

### 6.4. Chạy build SSH khi môi trường đã sẵn sàng

Từ thư mục có `compose.ssh.yaml`, `Dockerfile.ssh` và `build/known_hosts` đã chuẩn bị:

~~~bash
docker compose -f compose.ssh.yaml config -q
docker compose -f compose.ssh.yaml build --no-cache verify-private-repo
~~~

Để thành công, cần **đồng thời** có BuildKit hỗ trợ SSH mount, SSH agent/identity được chuyển tiếp đúng, host key được xác thực và tài khoản có quyền đọc private repository. Nếu thiếu một điều kiện, build có thể thất bại ở bước kết nối hoặc xác thực.

Lệnh này không có kỳ vọng chạy thành công với nguyên địa chỉ `YOUR_ORG/PRIVATE_REPOSITORY.git`. Hãy thay bằng repository mà bạn được quyền sử dụng. Khi xử lý lỗi, nên kiểm tra khả năng kết nối từ host, SSH ID và tài liệu host key; không tắt `StrictHostKeyChecking` chỉ để bỏ qua lỗi xác minh máy chủ.

## 7. Hai loại mount khác nhau và vòng đời của cache

### So sánh BuildKit mounts

| Thuộc tính | `RUN --mount=type=secret` | `RUN --mount=type=ssh` |
|---|---|---|
| Nguồn | File hoặc nguồn secret được cấp cho builder. | SSH agent/socket hoặc nguồn xác thực SSH được builder hỗ trợ. |
| Dockerfile | `id=build_token`, có thể thêm `target`, `required`. | `id=default`, thường thêm `required=true`. |
| Cách ứng dụng dùng | Đọc file token/config trong bước build. | SSH client dùng socket/agent để xác thực. |
| Cách cấp quyền từ Compose | `build.secrets`. | `build.ssh`. |
| Có tự vào image cuối? | Không do mount tạm; lệnh build vẫn có thể làm rò rỉ. | Private key không tự được copy từ SSH mount; nội dung clone có thể nằm trong layer. |
| Có tự xuất hiện khi container chạy? | Không. | Không. |
| Điều kiện | BuildKit secret mount và source secret hợp lệ. | BuildKit SSH mount, agent/identity hợp lệ, quyền repo và host key đáng tin. |

### Cache không tự thay đổi khi secret đổi

Điểm dễ gây nhầm: **nội dung build secret không tự tạo cache key mới** cho một bước `RUN`. Nếu bạn đổi file `secrets/build_token.txt` nhưng các input build được theo dõi vẫn không đổi, builder có thể sử dụng cache cũ và **không chạy lại** bước cần secret.

Để ép thực hiện lại khi điều tra lab:

~~~bash
docker compose build --no-cache web
~~~

Trong pipeline thật, hãy thiết kế chính sách cache phù hợp. Có thể dùng tham số build không nhạy cảm làm dấu thay đổi nếu cần, hoặc chủ động làm mới một stage; **không** đặt token vào `ARG` chỉ để vô hiệu hóa cache.

Tương tự, kết quả build phụ thuộc vào mạng, tình trạng private registry, commit/ref được tải và thời điểm chạy. Build secret hoặc SSH cung cấp quyền truy cập, **không tự bảo đảm image có thể tái tạo byte-for-byte**. Với dependency riêng tư, nên pin phiên bản/commit, dùng lockfile và kiểm soát nguồn.

### Mỗi `RUN` là một phạm vi sử dụng

Ví dụ:

~~~dockerfile
RUN --mount=type=secret,id=build_token,required=true \
    test -r /run/secrets/build_token

RUN test -e /run/secrets/build_token
~~~

Bước `RUN` thứ hai **không có secret mount** nên thường thất bại nếu file chỉ tồn tại nhờ mount ở bước trước. Muốn đọc lại secret ở `RUN` khác, phải khai báo lại mount trên bước đó. Đừng giải quyết bằng cách copy secret vào filesystem trung gian.

Cũng vậy, `RUN --mount=type=ssh` chỉ cấp khả năng SSH trong chính chỉ thị `RUN` chứa mount. Một bước clone Git ở RUN khác không tự được cấp agent forwarding.

## 8. Tránh rò rỉ credential trong pipeline build

Một cách khai báo đúng vẫn có thể không an toàn nếu câu lệnh build tự in hoặc ghi credential. Áp dụng những nguyên tắc sau:

1. **Không ghi token vào Dockerfile, Compose, `ARG`, `ENV` hoặc URL chứa thông tin đăng nhập.** Dùng build secret hoặc SSH agent khi phù hợp.
2. **Không `cat` secret ra stdout/stderr.** Build log có thể được lưu lâu trong CI, artifact hay hệ thống quan sát.
3. **Không `COPY` thư mục chứa secret/private key vào build context.** Dùng `.dockerignore` và kiểm tra nội dung artifact; `.gitignore` chỉ kiểm soát commit, không thay thế `.dockerignore`.
4. **Chỉ cấp đúng secret/SSH ID cho service cần build.** Không đưa mọi credential của tổ chức vào mọi bước build.
5. **Xác minh nguồn build đáng tin.** Một Dockerfile, script `npm install` hoặc dependency không đáng tin có thể đọc secret khi mount được cấp và gửi ra mạng.
6. **Bảo vệ file nguồn trên host và CI.** BuildKit không tự quản lý vòng đời, luân chuyển hay phân quyền credential ngoài host. Secret store, chính sách truy cập và thời hạn sống vẫn do môi trường chịu trách nhiệm.
7. **Không chia sẻ nguyên output `docker compose config --environment` hoặc log verbose nếu có biến nhạy cảm.** `docker compose config` có thể in giá trị biến được nội suy trong `environment`/`build.args`; riêng build secret file thường chỉ hiện tham chiếu nguồn, nhưng cần review trước khi đăng.
8. **Kiểm tra artifact đầu ra theo yêu cầu bảo mật.** Secret mount không tự có mặt trong image, nhưng lệnh build có thể ghi lại credential trong file, cache package manager, layer hoặc tập tin xuất ra.

Khi cần truyền mật khẩu hoặc token tới **ứng dụng ở runtime**, hãy dùng `services.<service>.secrets` và API/biến `*_FILE` mà image hỗ trợ. Đừng giữ build secret trong image để ứng dụng đọc sau khi đã start.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Compose báo không biết `build.secrets` hoặc `build.ssh` | Compose/Build Specification implementation quá cũ hoặc không hỗ trợ trường đó. | Xem `docker compose version`, `docker compose config -q`, tài liệu của phiên bản và cân nhắc nâng cấp. |
| Dockerfile báo không hiểu `RUN --mount` | Builder/frontend không hỗ trợ BuildKit Dockerfile mounts. | Kiểm tra `# syntax=docker/dockerfile:1`, BuildKit/Buildx và builder đang chọn. |
| `RUN --mount=type=secret` báo secret không được cung cấp | Chưa liệt kê trong `build.secrets`, sai `id`, source file không tồn tại hoặc builder không nhận source. | Đối chiếu tên top-level secret, `build.secrets`, `id` Dockerfile, đường dẫn và quyền đọc host. |
| Secret file có mặt nhưng ứng dụng không đọc được | `target` không đúng, user thực thi không có quyền hoặc công cụ tìm file ở vị trí khác. | Kiểm tra đường dẫn/`uid`/`gid`/`mode` và user của bước `RUN`; không in giá trị secret. |
| Thay nội dung secret mà bước build không chạy lại | Layer `RUN` được lấy từ cache. | Thử `docker compose build --no-cache SERVICE` trong lab; thiết kế cache policy ở CI. |
| `SSH_AUTH_SOCK` rỗng hoặc `ssh-add -l` không có identity | Agent chưa chạy hoặc chưa có key được phép sử dụng. | Cấu hình agent theo hệ điều hành/CI; xác minh identity mà không xuất private key. |
| Build báo `invalid empty ssh agent socket` hoặc không có SSH ID | Builder không nhận được forwarding/SSH ID được cấp. | Đối chiếu `build.ssh` với `id` trong Dockerfile, agent socket và khả năng hỗ trợ của builder. |
| `Permission denied (publickey)` | Agent chuyển tiếp được nhưng key không có quyền hoặc Git host từ chối. | Kiểm tra tài khoản, key công khai đã đăng ký, quyền repo và URL SSH. |
| `Host key verification failed` | Thiếu/sai `known_hosts` hoặc host key thay đổi. | Xác minh fingerprint từ nguồn tin cậy, cập nhật file host keys; không tắt xác minh host. |
| Build SSH thành công trên máy cá nhân nhưng lỗi trong CI | Runner không có agent/key, network bị chặn hoặc cơ chế forwarding khác. | Xác định CI secret/SSH setup, quyền repo và hỗ trợ BuildKit trong runner. |
| Build thành công nhưng app runtime không thấy token | Secret chỉ được cấp trong build; không có runtime secret. | Nếu app cần token khi chạy, khai báo `services.<name>.secrets` theo đúng yêu cầu; không bake token vào image. |
| `docker compose config -q` PASS nhưng `build` FAIL | Parse Compose thành công không có nghĩa builder truy cập được registry, key hay nguồn secret. | Đọc lỗi từng bước trong `docker compose build`, phân biệt cấu hình với quyền và hạ tầng. |

### Quy trình điều tra theo lớp

~~~mermaid
flowchart TD
    Start["Build thất bại"] --> A{"Compose chấp nhận YAML?"}
    A -->|Không| B["Kiểm tra build.secrets / build.ssh<br/>và Compose version"]
    A -->|Có| C{"BuildKit hiểu RUN --mount?"}
    C -->|Không| D["Kiểm tra Dockerfile frontend<br/>BuildKit / builder"]
    C -->|Có| E{"Đang dùng secret hay SSH?"}
    E -->|Secret| F["Kiểm tra source file, id, target,<br/>required, quyền đọc, cache"]
    E -->|SSH| G["Kiểm tra agent/SSH ID,<br/>host key, quyền repo, kết nối"]
    F --> H["Sửa nguyên nhân, build lại<br/>không in credential"]
    G --> H
~~~

Thao tác xem log chi tiết có thể hữu ích:

~~~bash
docker compose build --progress=plain web
~~~

Tuy nhiên, **chỉ dùng khi log có thể được bảo vệ và Dockerfile không tự in bí mật**. Chế độ plain khiến các bước lệnh dễ quan sát hơn, không tự làm secret an toàn hay dễ lộ hơn; rủi ro nằm ở nội dung lệnh, công cụ được gọi và nơi lưu output.

## 10. Lựa chọn cơ chế cho một stack nhiều container

Một ứng dụng có thể đồng thời cần **build secret**, **SSH forwarding** và **runtime secret**, nhưng mỗi thứ phục vụ một mục tiêu khác nhau:

~~~yaml
services:
  api:
    build:
      context: ./api
      secrets:
        - npmrc
      ssh:
        - default
    environment:
      DB_HOST: db
      DB_NAME: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  npmrc:
    file: ./secrets/npmrc
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

Đây là **mẫu kiến trúc để phân tích**, chưa phải ứng dụng chạy độc lập: thư mục `./api` cần Dockerfile, mã nguồn và package registry phù hợp; SSH agent chỉ cần khi Dockerfile dùng `--mount=type=ssh`; MariaDB cần file mật khẩu hợp lệ. Khi áp dụng, cần kết nối `api` và `db` bằng network (Compose default network dùng được nếu không khai báo mạng khác), kiểm tra log, healthcheck và request thực tế.

Luồng truy cập:

- `npmrc` được cấp cho build của `api` qua `build.secrets`; Dockerfile phải chủ động mount và dùng nó.
- `default` SSH ID được cấp cho build qua `build.ssh`; nếu Dockerfile không dùng SSH mount thì không cần khai báo.
- `db_password` và `db_root_password` là **runtime secrets**. Chúng được liệt kê trong từng service cần đọc và image dùng đường dẫn `*_FILE`.
- `db_data` là named volume giữ dữ liệu MariaDB qua lần tạo lại container; nó không phải nơi lưu hoặc vận chuyển build secrets.
- `depends_on: condition: service_healthy` hỗ trợ đợi database healthy khi khởi tạo API; kết nối runtime vẫn cần retry nếu database mất kết nối sau này.

Trong một pipeline CI, quy trình hợp lý là: cung cấp secret/agent đúng quyền → `docker compose config -q` → `docker compose build` → `docker compose up -d --wait` nếu bản Compose hỗ trợ → chạy kiểm thử HTTP/DB → thu log khi lỗi → dọn tài nguyên đúng phạm vi. Mỗi bước có mã thoát riêng, vì vậy đừng chỉ dựa vào việc build thành công để khẳng định ứng dụng nhiều container đã hoạt động.

## 11. Bài thực hành kiểm tra hiểu bài

### Bài A — Mount tạm có hoạt động?

Tạo project `build-secret-lab` ở phần 4. Chạy:

~~~bash
docker compose config -q
docker compose build --no-cache web
docker compose up -d web
docker compose ps
curl -i http://127.0.0.1:8080/
~~~

**Tiêu chí đạt:** Build thành công khi file secret tồn tại và không rỗng; output không chứa giá trị token; HTTP server hoạt động; runtime container không có secret chỉ được cấp lúc build.

### Bài B — Thiếu secret phải fail

Dùng file lab với credential giả, đổi tên file `secrets/build_token.txt` thành một tên tạm (đừng làm điều này với secret production), sau đó chạy:

~~~bash
docker compose build --no-cache web
~~~

**Tiêu chí đạt:** Compose/builder báo lỗi vì không tìm thấy nguồn secret hoặc vì `required=true` không nhận được secret; không giả định build sẽ tự dùng mật khẩu từ biến môi trường. Khôi phục đúng file sau bài.

Lưu ý `--no-cache` giúp bạn không nhầm một layer lấy từ cache với việc bước mount secret vừa được thực thi thành công.

### Bài C — Chọn cơ chế cho từng tình huống

Giải thích lựa chọn phù hợp:

| Tình huống | Cơ chế nên chọn |
|---|---|
| Build cần `npm ci` từ private registry với file `npmrc` | `build.secrets` + `RUN --mount=type=secret`. |
| Build cần `git clone` qua SSH từ private repository | `build.ssh` + `RUN --mount=type=ssh`. |
| API đang chạy cần password kết nối MariaDB | `services.api.secrets` hoặc cơ chế runtime credential phù hợp. |
| Build chọn `NODE_ENV=production` hoặc target không bí mật | `build.args` / biến cấu hình thích hợp. |
| Database cần giữ bản ghi sau lần tạo lại container | Named `volume`; không liên quan build secret. |

### Bài D — Phân tích lỗi SSH trong CI

Giả sử trên máy phát triển đã dùng `ssh-add -l` và clone repo thành công, nhưng build ở CI báo `Permission denied (publickey)`. Hãy xác định ít nhất bốn kiểm tra cần làm: Compose/builder hỗ trợ `build.ssh`, SSH ID khớp Dockerfile, CI agent được chuyển tiếp, public key có quyền với repository. Sau đó kiểm tra `known_hosts` và quyền kết nối nếu có dấu hiệu host verification hoặc network.

Không đưa private key vào `compose.yaml` hoặc Dockerfile để xử lý lỗi xác thực.

### Bài E — Thiết kế kiểm soát rò rỉ

Hãy review một Dockerfile có đoạn:

~~~dockerfile
ARG TOKEN
RUN curl -H "Authorization: Bearer $TOKEN" https://private.example.invalid/archive -o /tmp/archive
~~~

Chỉ ra các vị trí token có thể bị lộ (arg, metadata, logs, cách dùng command) và phác thảo cách thay bằng mount file secret ở một bước `RUN`, nơi công cụ tải file đọc credential an toàn theo khả năng hỗ trợ. Đảm bảo token không được in hoặc lưu vào artifact; không cần cố truy cập domain `example.invalid` vì đây là ví dụ minh họa.

### Câu hỏi tự kiểm tra

1. Vì sao `build.args` không nên dùng để truyền password hoặc token truy cập private registry?
2. Trong Compose, vì sao chỉ khai báo `secrets: {build_token: ...}` ở cấp cao chưa đủ để Dockerfile `RUN --mount=type=secret` nhận được secret?
3. Vì sao secret mount không tự xuất hiện trong image cuối? Điều gì vẫn có thể khiến secret bị lộ?
4. `RUN --mount=type=ssh` cần những điều kiện nào bên ngoài Dockerfile để hoạt động với private Git?
5. Vì sao cần xác minh `known_hosts` thay vì bỏ kiểm tra host key khi SSH báo lỗi?
6. Vì sao thay đổi nội dung file secret đôi khi không khiến bước `RUN` chạy lại?
7. Khi nào phải dùng `services.<name>.secrets` dù đã có `build.secrets`?
8. Sau khi image build thành công, cần kiểm tra thêm gì để xác nhận stack nhiều container, network, volume và healthcheck hoạt động đúng?

**Ghi nhớ:** `build.secrets` đưa file bí mật đến những bước `RUN --mount=type=secret` cần nó; `build.ssh` cấp xác thực SSH tạm cho `RUN --mount=type=ssh` khi builder hỗ trợ. Cả hai phục vụ **build time**, không tự cấp credential cho container đang chạy. Kiểm tra năng lực BuildKit/Compose, bảo vệ secret nguồn và log, kiểm soát kết quả build, rồi xác minh ứng dụng bằng healthcheck và request thực tế.

