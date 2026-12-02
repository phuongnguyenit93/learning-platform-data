# Dọn tệp tạm đúng layer và tránh tưởng đã xóa bí mật khỏi lịch sử

Một Dockerfile có thể tải gói cài đặt, tạo file tạm rồi xóa chúng trước khi container chạy. Lệnh `ls` trong container không còn nhìn thấy các file đó, nhưng Docker image vẫn có thể **mang nguyên dữ liệu ở layer trước**. Vì vậy, hai câu hỏi phải được kiểm tra riêng: **filesystem cuối cùng có sạch không** và **artifact image cùng lịch sử build có thực sự không chứa dữ liệu thừa hoặc bí mật không**.

Đây là chủ đề trọng tâm của **Tối ưu bản dựng**: giảm kích thước image, giảm thời gian build/push/pull, tận dụng BuildKit cache mà không vô tình phân phối package cache, token, khóa SSH hoặc thông tin xác thực. Kiến thức này liên quan đến Docker Engine, image/layer, Dockerfile, BuildKit, registry, container runtime, Docker Compose và bảo mật chuỗi cung ứng. Một image gọn nhưng chứa secret vẫn nguy hiểm; một image đã xóa file trên lớp cuối vẫn có thể lớn và rò rỉ dữ liệu.

Sau bài này, bạn có thể:

- Giải thích vì sao `RUN rm` ở layer sau **không thu hồi bytes** đã lưu ở layer trước.
- Phân biệt image layer, snapshot/cache của builder, writable layer của container, volume và build context.
- Tổ chức các bước cài đặt và dọn cache trong **cùng một `RUN`** khi thích hợp.
- Dùng `.dockerignore`, BuildKit cache mount, secret mount, SSH mount và multi-stage build đúng mục tiêu.
- Nhận diện đường rò rỉ qua `COPY`, `ARG`, `ENV`, `RUN`, history, image config, provenance, log và cache.
- Kiểm tra image bằng `docker history`, `docker image inspect`, `docker image save` và biết giới hạn của từng công cụ.
- Lập quy trình xử lý khi secret đã xuất hiện trong một image từng được phát hành.

## 1. Mô hình cần nhớ: image là tập hợp các diff bất biến

Một image Docker gồm **metadata** và các filesystem layer được áp dụng theo thứ tự. Layer phía trên có thể thêm file, thay file hoặc thông báo xóa file của layer phía dưới. Layer phía dưới không vì thế bị sửa hoặc biến mất. Khi tạo container, runtime kết hợp các layer chỉ đọc của image và thêm một **writable layer** dành riêng cho container.

~~~mermaid
flowchart BT
    A["L0: base image"] --> B["L1: RUN tải file tạm 12 MiB"]
    B --> C["L2: RUN rm file tạm"]
    C --> D["Merged filesystem: không thấy file tạm"]
    B --> E["Dữ liệu 12 MiB vẫn thuộc L1"]
    C --> F["L2 lưu dấu xóa (whiteout)"]
    E --> G["Image/registry vẫn có thể phân phối L1"]
    F --> G
~~~

Trong định dạng filesystem layer OCI, yêu cầu xóa thường được diễn đạt bằng **whiteout**: bản diff của layer mới ghi dấu entry trước đó phải bị ẩn khỏi góc nhìn filesystem hợp nhất. Ví dụ `/tmp/.wh.archive.tar` có thể biểu thị việc xóa `/tmp/archive.tar` từ một layer bên dưới. Whiteout là cách biểu diễn **thay đổi**, không phải thao tác ghi đè hoặc xóa vật lý nội dung layer trước.

| Khái niệm | Có thể chứa gì? | Dọn bằng cách nào? |
| --- | --- | --- |
| Image layer | File được tạo/sửa ở một bước đã commit | Thiết kế lại build và phát hành image không mang layer ấy |
| Writable layer của container | File phát sinh khi container đang chạy | Xóa container khi dữ liệu không cần giữ; chú ý mount |
| Bind mount/named volume | Dữ liệu bên ngoài lớp image | Quản lý/backup riêng theo vòng đời dữ liệu |
| BuildKit cache | Snapshot trung gian và cache mount hỗ trợ build nhanh | Chính sách cache/garbage collection của builder; khác với xóa layer đã phát hành |
| Build context | File gửi từ máy build vào builder | Giới hạn bằng `.dockerignore` và cách chọn context |
| Registry artifact | Manifest, config, layer blobs, đôi khi có attestation | Quản lý tag/digest, retention và garbage collection của registry |

Lưu ý: **không phải mọi dòng Dockerfile tạo filesystem layer**. `ENV`, `CMD`, `USER` thường thay image config, còn `RUN` và `COPY` có thể tạo layer chứa diff filesystem. Một chỉ thị thay metadata vẫn có thể tạo dấu vết trong lịch sử build hoặc config, nên “layer kích thước 0 B” không đồng nghĩa “không có thông tin nhạy cảm”.

## 2. Thí nghiệm có thể lặp lại: dọn muộn và dọn đúng layer

Chỉ dùng **dữ liệu ngẫu nhiên không nhạy cảm** để quan sát. Thí nghiệm tạo hai image cùng không còn file `payload.bin` trong filesystem cuối, nhưng một image vẫn giữ dữ liệu của file ở layer trước.

Tạo thư mục thực hành:

~~~text
cleanup-lab/
├── Dockerfile.bad
└── Dockerfile.good
~~~

### 2.1. Bản không tối ưu: hai RUN tách biệt

`Dockerfile.bad`:

~~~dockerfile
FROM alpine:3.21

# Tạo khoảng 8 MiB dữ liệu ít nén được ở một layer.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8

# Xóa ở layer tiếp theo: merged filesystem không còn thấy file.
RUN rm /tmp/payload.bin

CMD ["sh"]
~~~

Build:

~~~bash
docker build -f Dockerfile.bad -t cleanup-lab:bad .
~~~

Tệp `/tmp/payload.bin` được ghi vào layer sau `RUN dd`. Lệnh `RUN rm` trong bước tiếp theo tạo một thay đổi xóa; nó **không quay lại sửa** nội dung layer đã được build. Hành vi này đúng dù `docker run cleanup-lab:bad ls /tmp` không thấy tên file nữa.

### 2.2. Bản tối ưu: tạo và xóa trong cùng RUN

`Dockerfile.good`:

~~~dockerfile
FROM alpine:3.21

# File tạm chỉ tồn tại trong quá trình thực thi một RUN.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8 \
    && rm /tmp/payload.bin

CMD ["sh"]
~~~

Build:

~~~bash
docker build -f Dockerfile.good -t cleanup-lab:good .
~~~

Trong một bước `RUN`, builder tạo snapshot/diff sau khi câu lệnh hoàn tất; file đã được tạo rồi xóa trong cùng bước nên **không cần xuất hiện trong filesystem diff cuối của bước đó**. Image tốt thường gần kích thước base image hơn.

Đây là cách dọn **file tạm không nhạy cảm** để tối ưu kích thước; không được xem là cơ chế đưa secret vào build an toàn tuyệt đối. Secret có thể lộ qua build input, command metadata, log, cache trung gian hoặc artifact khác, dù file không còn trong một filesystem diff.

### 2.3. Đối chiếu filesystem, history, image size

Chạy lần lượt:

~~~bash
docker run --rm cleanup-lab:bad sh -c 'test ! -e /tmp/payload.bin && echo absent'
docker run --rm cleanup-lab:good sh -c 'test ! -e /tmp/payload.bin && echo absent'

docker history cleanup-lab:bad
docker history cleanup-lab:good
docker image inspect --format '{{.Size}}' cleanup-lab:bad
docker image inspect --format '{{.Size}}' cleanup-lab:good
~~~

Cả hai container thường in `absent`, nhưng `history` và `Size` của image `bad` cho thấy một bước đã lưu dữ liệu lớn. Vì nội dung là ngẫu nhiên, nó khó nén hơn file toàn số 0, thuận lợi khi so sánh archive thực tế. Kích thước chính xác phụ thuộc phiên bản base image, builder, cách lưu/nén layer và mức chia sẻ dữ liệu.

| Quan sát | `cleanup-lab:bad` | `cleanup-lab:good` |
| --- | --- | --- |
| File trong container sau build | Không còn | Không còn |
| Bước `RUN` tạo file | Layer chứa 8 MiB | Bước RUN không giữ lại file ở diff cuối |
| Bước xóa file | Layer khác ghi dấu xóa | Cùng bước với tạo file |
| `docker history` | Có bước thêm dữ liệu | Không cần lưu dữ liệu tạm vào image cuối |
| Dung lượng image cuối | Thường lớn hơn | Thường nhỏ hơn đáng kể |

### 2.4. Image save khác container export

~~~bash
docker image save --output bad-image.tar cleanup-lab:bad
docker image save --output good-image.tar cleanup-lab:good
~~~

`docker image save` xuất image cùng layer cần thiết, vì vậy archive `bad-image.tar` thường lớn hơn. Với Bash/zsh có thể kiểm tra bằng `ls -lh bad-image.tar good-image.tar`; với PowerShell dùng `Get-Item bad-image.tar, good-image.tar | Select-Object Name, Length`.

Ngược lại, `docker export` xuất **filesystem hợp nhất** của một container, không bảo toàn lịch sử layer của image. Nó có thể không thấy file đã bị whiteout. Vì thế **không dùng export, ls hoặc docker run để kết luận một secret đã biến mất khỏi image**.

Chỉ dùng image thử nghiệm ở phần này khi tạo archive; không xuất/lưu một image thật nghi chứa secret vào nơi chia sẻ ngoài phạm vi được phép.

## 3. Dọn file đúng thời điểm: các mẫu Dockerfile

Hầu hết vấn đề phát sinh khi tải dependency, giải nén công cụ, dùng package manager hoặc copy artifact rồi dọn dẹp ở một layer khác.

### 3.1. Debian/Ubuntu: apt-get update và danh sách package

Mẫu dễ gây dư layer:

~~~dockerfile
# Không tối ưu: danh sách apt được tạo ở layer trước.
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends ca-certificates
RUN rm -rf /var/lib/apt/lists/*
~~~

Mẫu phù hợp hơn:

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

`apt-get update` và `apt-get install` nên nằm trong cùng một `RUN` để tránh tận dụng danh sách package cũ không tương thích và để dọn file danh sách trước khi layer được commit. Dùng `--no-install-recommends` khi workload không cần các gói đề xuất, đồng thời kiểm tra dependency thực tế.

**Phân biệt hai loại dữ liệu:** danh sách dưới `/var/lib/apt/lists` không giống mọi cache của `apt` ở `/var/cache/apt`. Cấu hình base image và Dockerfile frontend có thể ảnh hưởng cache; trước khi thêm lệnh dọn khác, hãy kiểm tra đường dẫn package manager thực sự sử dụng.

### 3.2. Alpine: ưu tiên apk --no-cache

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
~~~

`apk add --no-cache` tránh giữ index cache thông thường của apk trong image theo cách cài đặt đó. Nếu cần tải tệp tạm hoặc build dependency riêng, vẫn phải quản lý file phát sinh. Không mặc định `--no-cache` áp dụng cho mọi loại cache của mọi lệnh.

### 3.3. pip và npm: cache của package manager khác dependency runtime

Ví dụ cài Python package từ requirements đã được cung cấp:

~~~dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
~~~

`--no-cache-dir` giúp pip không ghi cache tải package không cần cho runtime, nhưng **các thư viện đã cài vẫn phải tồn tại**. Ví dụ này yêu cầu dự án có `requirements.txt` và thư mục `src`; không chạy độc lập nếu thiếu những file đó.

Với npm, một mẫu khác cho ứng dụng Node có lockfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

`npm ci` dựa vào lockfile và thư mục dependency cần được giữ cho runtime; cache tải package dưới `/root/.npm` được đưa ra **BuildKit cache mount** thay vì chép vào layer đã commit. Mẫu này giả định ứng dụng chạy với quyền phù hợp, đã có `package-lock.json` và file `src/server.js`. Nếu chọn user không phải root cho các bước `RUN` sau này, phải cấp `uid/gid` phù hợp cho cache mount và đường dẫn ghi.

### 3.4. Tải, giải nén và xóa archive

Mẫu kém:

~~~dockerfile
RUN curl -fsSL https://example.invalid/tool.tar.gz -o /tmp/tool.tar.gz
RUN tar -xzf /tmp/tool.tar.gz -C /opt/tool
RUN rm /tmp/tool.tar.gz
~~~

Mẫu hợp lý về **cách nhóm thao tác**:

~~~dockerfile
RUN curl -fsSL https://example.invalid/tool.tar.gz -o /tmp/tool.tar.gz \
    && tar -xzf /tmp/tool.tar.gz -C /opt/tool \
    && rm /tmp/tool.tar.gz
~~~

Địa chỉ `.invalid` là ví dụ minh họa, **không tải được** và không dùng làm lệnh thực hành. Trong Dockerfile thật cần dùng nguồn tin cậy, kiểm tra checksum/chữ ký, có xử lý lỗi và dọn file khi thất bại phù hợp. Chỉ gộp thao tác trong một `RUN` không xác minh tính an toàn của nội dung đã tải.

## 4. Tối ưu layer không đồng nghĩa gộp tất cả lệnh

Mỗi lần thay Dockerfile, builder xem xét khả năng tái sử dụng cache. Nếu gộp toàn bộ thao tác thành một `RUN` khổng lồ, thay đổi nhỏ có thể làm mất cache của nhiều công đoạn và khó chẩn đoán.

Một thứ tự thường hợp lý:

1. Chọn base image phù hợp và được duy trì.
2. Cài dependency hệ thống tương đối ổn định, dọn file tạm của **chính bước cài đó**.
3. Copy manifest/lockfile trước, cài dependency ứng dụng; tận dụng cache mount khi thích hợp.
4. Copy mã nguồn thường xuyên thay đổi sau.
5. Build/test artifact; tách stage nếu cần công cụ build nặng.
6. Chỉ mang artifact runtime, đặt user không đặc quyền và metadata cần thiết ở image cuối.

~~~mermaid
flowchart TD
    A["Thay đổi Dockerfile hoặc build context"] --> B["BuildKit tra cache từng bước"]
    B --> C{"Input của bước còn phù hợp cache?"}
    C -->|Có| D["Tái sử dụng cache"]
    C -->|Không| E["Chạy bước build mới"]
    D --> F["Tạo artifact cuối"]
    E --> F
    F --> G["Kiểm tra image size, history và nội dung"]
~~~

Ví dụ trước/sau:

~~~dockerfile
# Kém về cache: mã nguồn thay đổi sẽ làm hỏng cache cài dependency.
COPY . .
RUN npm ci --omit=dev
~~~

~~~dockerfile
# Tốt hơn khi có lockfile:
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
~~~

**Mục tiêu kép:** không đưa file thừa vào image **và** giảm số lần phải tải/cài dependency. Không cần một số lượng layer cố định cho mọi dự án; hiệu quả phải được kiểm chứng bằng thời gian build, cache hit, kích thước image, khả năng bảo trì và yêu cầu bảo mật.

## 5. Chặn dữ liệu ngay từ build context bằng .dockerignore

Một anti-pattern nguy hiểm:

~~~dockerfile
FROM alpine:3.21
COPY . /app
RUN rm -f /app/.env /app/id_rsa
~~~

Nếu hai file có mặt trong build context và không bị loại bỏ, bước `COPY` **đã lưu chúng ở layer trước**. Lệnh `RUN rm` chỉ ẩn chúng khỏi filesystem cuối; dữ liệu trong layer trước vẫn có thể trích xuất từ image.

Tạo `.dockerignore` trước khi build:

~~~dockerignore
.git
.env
.env.*
**/.env
**/.env.*
*.pem
*.key
id_rsa
**/id_rsa
lab-token.txt
node_modules
__pycache__
coverage
tmp
*.log
~~~

Danh sách cần điều chỉnh theo dự án và build context thực tế. Không loại bỏ một thư mục build output nếu quy trình cần copy nó, nhưng **không để credential hoặc private key lọt vào context chỉ vì `COPY . .` dễ viết**. Với nhiều Dockerfile hoặc named build contexts, phải kiểm tra ngữ nghĩa và thứ tự quy tắc ignore tương ứng.

**Hai giới hạn quan trọng:** `.dockerignore` chỉ kiểm soát file thuộc build context được gửi tới builder; nó **không ngăn** lệnh `RUN` tải một file từ Internet, clone source có credential hoặc tạo secret từ `ARG`. Và việc đặt file vào `.dockerignore` **không xóa secret đã từng đi vào image phát hành trước đó**.

## 6. Bí mật có thể tồn tại ở đâu ngoài filesystem cuối?

Vấn đề bảo mật không chỉ nằm ở bytes của một file đã bị whiteout.

| Đường rò rỉ | Ví dụ không an toàn | Vì sao `rm` không giải quyết? |
| --- | --- | --- |
| Layer đã commit | `COPY .env /app/.env` rồi xóa ở `RUN` sau | Layer copy vẫn mang payload |
| Image config | `ENV API_TOKEN=...` | Biến môi trường có thể ở metadata image |
| Build arguments | `ARG TOKEN` rồi dùng trong lệnh build | Build args không phải kênh secret; có thể lộ trong history/metadata/provenance tùy build |
| Lịch sử lệnh | `RUN echo "token-value" ...` | Command/giá trị có thể xuất hiện trong lịch sử, log hoặc metadata build |
| Build logs | In token khi debug, `set -x`, lệnh verbose | Log độc lập với filesystem layer |
| BuildKit cache | Bước trung gian hoặc cache được xuất tới nơi khác chứa dữ liệu nhạy cảm | Xóa file ở stage cuối không thu hồi mọi cache/snapshot |
| Provenance/attestations | Một số chế độ ghi thông tin build arguments/nguồn | Artifact metadata có vòng đời khác file trong container |
| Registry và bản sao | Image đã push và được pull nhiều nơi | Tag mới không xóa tất cả blob/bản sao của digest cũ |

### 6.1. ENV và ARG không phải kho bí mật

Hai mẫu **không được sử dụng với credential thật**:

~~~dockerfile
# MẪU KHÔNG AN TOÀN — minh họa, không build với token thật.
FROM alpine:3.21
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
RUN rm /tmp/token
~~~

~~~dockerfile
# MẪU KHÔNG AN TOÀN — giá trị ENV có thể tồn tại trong config.
FROM alpine:3.21
ENV PRIVATE_TOKEN=do-not-store-credentials-here
~~~

`ARG` dùng cho tham số build thông thường (ví dụ chọn phiên bản dependency, target), không phải bí mật. `ENV` đặt biến môi trường vào image config; dù một lệnh sau cố ghi đè biến bằng chuỗi rỗng, phiên bản trước có thể còn xuất hiện trong history/metadata hoặc cache. Không dùng `ENV SECRET=...` để cấp khóa cho ứng dụng production.

Khi muốn chẩn đoán image, các lệnh:

~~~bash
docker history --no-trunc cleanup-lab:bad
docker image inspect --format '{{json .Config.Env}}' cleanup-lab:bad
~~~

chỉ nên chạy và chia sẻ output của **image thí nghiệm không nhạy cảm**. Với image thật, output history và environment có thể chứa thông tin nội bộ; hãy lọc dữ liệu trước khi đưa vào log CI, ticket hoặc chat.

### 6.2. Multi-stage build giúp gì và không giúp gì?

Multi-stage cho phép stage runtime chỉ nhận artifact cần chạy:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN mkdir -p /out \
    && printf 'ready\n' > /out/app.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=build /out/app.txt ./app.txt
USER 10001:10001
CMD ["cat", "/app/app.txt"]
~~~

Image cuối không cần kế thừa toàn bộ công cụ và file tạm của stage `build`. Điều này giảm kích thước và phạm vi thành phần runtime. Tuy nhiên, **stage trung gian và cache builder vẫn có thể tồn tại hoặc được xuất đi**. Multi-stage không cho phép đưa secret vào stage build rồi xem là an toàn mặc định. Secrets phải được cấp đúng kênh và không được ghi vào file, log hoặc artifact.

### 6.3. BuildKit secret mount: dùng tạm thời mà không COPY

Tạo riêng `Dockerfile.secret`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# File chỉ được mount cho đúng bước RUN có khai báo.
RUN --mount=type=secret,id=lab_token,required=true \
    sh -c 'test -s /run/secrets/lab_token && echo "secret mount available"'

# Bước tiếp theo không còn secret mount đó.
RUN test ! -e /run/secrets/lab_token
CMD ["sh", "-c", "echo build completed"]
~~~

Với bài thực hành **chỉ dùng chuỗi giả**, tạo file `lab-token.txt` ở host chứa `synthetic-lab-value`; bảo đảm nó được loại khỏi build context bởi `.dockerignore`. Sau đó build:

~~~bash
docker build --secret id=lab_token,src=lab-token.txt -f Dockerfile.secret -t cleanup-lab:secret .
docker run --rm cleanup-lab:secret
~~~

Trong bước đầu, BuildKit mount file vào `(mặc định) /run/secrets/lab_token` chỉ trong thời gian chạy lệnh đó. Bước tiếp theo chứng minh đường dẫn không còn được mount. Không lệnh nào trong ví dụ in **nội dung** của file; nó chỉ in thông báo nếu có file.

Secret mount được thiết kế để không đưa giá trị secret vào filesystem layer cuối. Tuy nhiên, **lệnh sử dụng secret** vẫn có thể vô tình ghi nội dung ra artifact, output hoặc log, nên vẫn cần code review và kiểm tra đầu ra. Khi không có `required=true`, một secret không được truyền có thể không gây lỗi ngay tại bước mount; với secret bắt buộc, nên khai báo `required=true` để fail fast.

**Lưu ý cách gõ:** các khối lệnh sử dụng `\` cuối dòng của Dockerfile là cú pháp Dockerfile, không phải cách nối dòng PowerShell. Các lệnh `docker build` trên host ở đây được viết một dòng nên phù hợp Bash/zsh/PowerShell có Docker CLI.

### 6.4. BuildKit SSH mount: thay vì COPY private key

Khi cần truy cập Git repository qua SSH trong quá trình build, BuildKit có thể chuyển tiếp một SSH agent/key được cấp quyền bằng `--mount=type=ssh`, ví dụ:

~~~dockerfile
# Cú pháp minh họa, cần có git/ssh client và known_hosts phù hợp.
RUN --mount=type=ssh git clone git@github.com:example/private-repo.git /src
~~~

Lúc build có thể cấp `--ssh default` nếu môi trường có SSH agent phù hợp. Đây chỉ là cú pháp minh họa, **không phải lệnh hoàn chỉnh** khi chưa có client/agent/known_hosts, và không nên vô hiệu hóa host key verification để cho lệnh chạy. Không `COPY` private key vào image rồi xóa sau khi clone. Cân nhắc chọn fetch dependency ở CI hoặc cơ chế cấp credential được tổ chức quản lý.

## 7. Phân biệt ba loại cache

Thuật ngữ “cache” dễ gây nhầm vì nhiều lớp có chức năng khác nhau.

| Cache | Ví dụ | Có nằm trong image cuối? | Cách quản lý |
| --- | --- | --- | --- |
| Cache package manager **ghi trong layer** | `/root/.npm` do một `RUN npm ci` tạo | **Có thể có** nếu không dọn trong cùng bước hoặc dùng mount | Không ghi vào image, dọn đúng RUN, cache mount |
| BuildKit **cache mount** | `RUN --mount=type=cache,target=/root/.npm` | Dữ liệu cache mount không tự commit thành image layer | Chính sách builder cache, chia sẻ/quyền truy cập |
| BuildKit **layer/snapshot cache** | Kết quả build trung gian được dùng lại | Không phải mọi cache trung gian đều là layer của artifact cuối | Builder GC, export/import cache có kiểm soát |

Một lệnh `docker builder prune` hoặc `docker buildx prune` có thể giải phóng cache builder phù hợp nhưng **không thu hồi secret đã push lên registry** và có thể khiến các build sau chậm hơn. Trước khi dọn cache trên runner dùng chung, cần kiểm tra quyền sở hữu, chính sách retention và ảnh hưởng tới các dự án khác.

Với cache mount ghi bởi user không đặc quyền, BuildKit hỗ trợ một số tùy chọn `uid`, `gid`, `mode` khi tạo thư mục cache. Quyền này không đồng nghĩa tự động thay owner mọi file cũ được phục hồi từ cache khác. Cũng không nên chia sẻ một cache chứa thông tin xác thực giữa các job/nhóm không cùng mức tin cậy.

## 8. Kiểm tra image trước khi phát hành

Một quy trình kiểm tra cần trả lời **ba vấn đề khác nhau**: (1) image cuối chạy đúng, (2) image không mang dữ liệu không cần thiết, (3) không có credential hoặc thông tin nhạy cảm trong artifact/hệ thống build.

~~~mermaid
flowchart TD
    A["Dockerfile + context"] --> B["Review .dockerignore và inputs"]
    B --> C["Build/test với BuildKit"]
    C --> D["Kiểm tra runtime và chức năng"]
    D --> E["Kiểm tra history, size, config, layer"]
    E --> F["Quét image, dependency và secrets"]
    F --> G{"Có rủi ro hoặc tệp thừa?"}
    G -->|Có| H["Sửa nguồn build; rebuild sạch"]
    H --> C
    G -->|Không| I["Phát hành image bằng digest"]
~~~

Với image bài thực hành:

~~~bash
docker image inspect --format '{{.Id}} {{.Size}}' cleanup-lab:bad
docker image inspect --format '{{.Id}} {{.Size}}' cleanup-lab:good
docker history --no-trunc cleanup-lab:bad
docker history --no-trunc cleanup-lab:good
docker system df
docker system df -v
~~~

Khi so sánh, lưu ý `docker image inspect .Size` là một thước đo dung lượng image theo metadata; dung lượng registry có thể khác do **compression**, chia sẻ layer và manifest đa nền tảng. `docker system df` mô tả cách Engine cục bộ dùng đĩa, không cho biết mọi bản sao ở registry hoặc máy khác.

**Lệnh kiểm tra không phải bằng chứng tuyệt đối:** một image có history “sạch” có thể chứa secret trong file; image không có `.env` ở filesystem cuối vẫn có thể chứa file trong layer cũ; một scan không phát hiện được mọi khóa bí mật tùy định dạng. Hãy kết hợp kiểm tra Dockerfile, context, provenance/attestations, file trong layer khi được phép và biện pháp quét bảo mật phù hợp.

### 8.1. Kiểm soát build context và artifact trong CI

Checklist hữu ích khi review pipeline:

1. Build context chỉ chứa file phục vụ build; `.dockerignore` được review.
2. Token chỉ được cấp cho bước cần dùng qua secret/SSH mount hoặc cơ chế tương đương của nền tảng.
3. Không dùng `ARG`/`ENV` để truyền secret; không bật log verbose in credential.
4. Build/test đúng image candidate, ghi nhận digest của artifact đã phát hành.
5. Kiểm tra `history`, config, layer và thành phần dependency bằng công cụ phù hợp; không in kết quả nhạy cảm ra log công khai.
6. Cấu hình retention và quyền truy cập đối với build cache, SBOM/provenance, registry, artifact CI.
7. Trong triển khai, tham chiếu image bằng digest khi cần bảo đảm staging/production dùng cùng artifact đã được kiểm thử.

### 8.2. --no-cache không làm secret “chưa từng tồn tại”

`docker build --no-cache` buộc thực thi lại các bước build thay vì tái dùng layer cache tương ứng, nhưng không tự xóa mọi bản build cũ, các tag khác, registry blob, log hoặc cache đã xuất ở nơi khác. Nếu Dockerfile vẫn chứa lệnh `COPY .env`, build lại không có cache **vẫn tạo image không an toàn**. Sửa nguồn phát sinh rò rỉ trước, rồi mới rebuild và thay thế artifact.

## 9. Đã lỡ ghi secret vào layer: quy trình ứng phó

Giả sử image có đoạn:

~~~dockerfile
# MẪU NGUY HIỂM — không dùng với dữ liệu thật.
COPY .env /app/.env
RUN rm /app/.env
~~~

Việc sửa Dockerfile là cần thiết nhưng **không đủ** nếu image cũ đã được lưu hoặc phát hành. Quy trình xử lý nên theo thứ tự ưu tiên:

1. **Thu hồi hoặc xoay vòng credential bị ảnh hưởng** theo quy trình ứng phó sự cố. Giả định secret có thể đã bị đọc nếu layer được phân phối; không chờ tới khi chứng minh có người đã trích xuất.
2. **Xác định phạm vi:** image tag/digest, repository registry, pipeline CI, cache export, máy developer, runner, môi trường đã pull image và bản backup liên quan.
3. **Sửa nguồn:** loại bỏ file khỏi context bằng ignore và copy chọn lọc; thay ARG/ENV bằng secret mount; đảm bảo bước RUN không copy/in giá trị secret.
4. **Build và kiểm tra image mới**, bao gồm history, config, layer, scan; không dùng lại một digest bị nghi chứa secret.
5. **Triển khai bản sạch**, cập nhật tham chiếu image ở các môi trường và xác minh image ID/digest thực tế của container đang chạy.
6. **Dọn artifact cũ** theo chính sách registry, retention, garbage collection và quyền tổ chức; thu hồi credential vẫn là biện pháp chính vì không thể chắc chắn xóa mọi bản sao.
7. **Rà soát quy trình CI và Git:** chặn tái diễn, kiểm tra logs và artifact; nếu secret cũng từng commit trong Git, phải xử lý cả nguồn đó theo quy trình kiểm soát thay đổi và phối hợp với đội bảo mật.

`docker rmi` hoặc đổi tag trên laptop chỉ thay dữ liệu cục bộ, không buộc mọi bản sao ở registry hoặc máy khác biến mất. Tương tự, xóa một tag ở registry không đồng nghĩa mọi digest/blob liên quan được xóa ngay, vì chính sách retention và garbage collection có thể còn giữ chúng.

## 10. Các lỗi và hiểu nhầm thường gặp

| Triệu chứng | Nguyên nhân/hiểu nhầm | Cách xử lý |
| --- | --- | --- |
| Image vẫn lớn sau `RUN rm -rf /tmp/...` | File đã được thêm vào layer trước | Tạo/dọn tạm trong cùng RUN hoặc multi-stage; kiểm tra history |
| `ls` không còn file nên tưởng an toàn | Merged filesystem che layer trước | Kiểm tra artifact/layer; không suy từ runtime view |
| `docker image save` lớn hơn dự kiến | Archive chứa các image layer, kể cả dữ liệu bị whiteout | So sánh bad/good, đánh giá diff và nguồn tạo file |
| `docker export` không có file cũ | Export là merged filesystem, không bảo toàn history layer | Không dùng export để xác minh image không chứa secret |
| Chuyển sang một RUN rất dài làm build chậm hơn | Cache bị invalidated cho quá nhiều bước | Giữ bước ổn định riêng; chỉ gộp thao tác tạo/dọn liên quan |
| Vẫn thấy cache npm/pip trong image | Package manager ghi cache vào layer commit | Dùng `--no-cache-dir`, cache mount hoặc dọn đúng RUN |
| Mẫu `RUN --mount=type=secret` báo thiếu file | Chưa truyền secret cần thiết hoặc sai `id` | Kiểm tra `--secret`, `required=true`, quyền đọc mount |
| Secret mount đọc được với root nhưng lỗi non-root | Mount có `uid/gid/mode` không tương thích | Cấp đúng UID/GID/mode chỉ cho bước RUN cần |
| Dùng `.dockerignore` nhưng image vẫn có file | File được tải/tạo bởi RUN hoặc đi qua context/stage khác | Kiểm tra mọi nguồn và bước COPY/RUN |
| Image cuối không có secret, nhưng lịch sử vẫn có | ARG/ENV/RUN/metadata đã ghi giá trị | Xoay vòng secret, sửa nguồn, rebuild, rà soát registry/log/cache |
| `docker builder prune` không giảm size của image đã push | Build cache cục bộ khác artifact registry | Xem size image, cache, layer sharing và retention riêng |
| `docker build --no-cache` nhưng issue còn | Dockerfile/inputs vẫn không an toàn | Sửa nội dung build, không chỉ thay chế độ cache |
| Multi-stage vẫn leak thông tin | Stage trung gian hoặc cache export chứa dữ liệu nhạy cảm | Không đưa secret vào stage; dùng mount và kiểm soát cache |
| Build chạy local tốt nhưng CI lỗi permission | Cache mount hoặc backend dùng UID/GID khác | Kiểm tra user của RUN và quyền mount/cache |

## 11. Bài thực hành cuối bài

### Bài A — Chứng minh dọn muộn không giải phóng layer

1. Tạo `Dockerfile.bad` và `Dockerfile.good` ở phần 2 với dữ liệu ngẫu nhiên, không dùng secret thật.
2. Build hai image `cleanup-lab:bad` và `cleanup-lab:good`.
3. Chạy `test ! -e /tmp/payload.bin` trong cả hai container để xác minh file đều không còn xuất hiện.
4. Dùng `docker history` và `docker image inspect .Size` đối chiếu dung lượng; giải thích vì sao khác nhau.
5. Dùng `docker image save` xuất hai image **chỉ chứa dữ liệu thử nghiệm** và so sánh archive.

### Bài B — Sửa Dockerfile có cache và file thừa

Đánh giá ví dụ:

~~~dockerfile
FROM python:3.13-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends build-essential
COPY . /app
RUN pip install -r /app/requirements.txt
RUN rm -rf /var/lib/apt/lists/* /app/.env /root/.cache/pip
CMD ["python", "/app/main.py"]
~~~

Hãy trình bày bản sửa theo các nguyên tắc:

- Không `COPY` `.env` vào image; lọc ngay tại build context, copy file chọn lọc.
- Đặt `apt-get update`, `install` và dọn apt lists trong **cùng một RUN**.
- Dùng `pip install --no-cache-dir` hoặc BuildKit cache mount đúng mục đích.
- Xem xét multi-stage nếu compiler chỉ phục vụ build dependency, không cần ở runtime.
- Đảm bảo lệnh runtime chạy với user/quyền phù hợp và ứng dụng vẫn đầy đủ dependency.

### Bài C — Bí mật giả với BuildKit mount

1. Tạo `Dockerfile.secret` ở phần 6.3; chỉ dùng một file `lab-token.txt` chứa giá trị **giả**, không phải credential có hiệu lực.
2. Đảm bảo file này bị loại khỏi build context bởi `.dockerignore`.
3. Build với `--secret id=lab_token,src=lab-token.txt`; xác minh lệnh `test -s` chạy được ở đúng bước mount.
4. Xác minh bước `RUN` sau không còn `/run/secrets/lab_token`.
5. Giải thích vì sao điều này khác với `COPY` token rồi `RUN rm`, và nêu ít nhất hai đường khác mà một lệnh bất cẩn vẫn có thể làm lộ secret.

### Bài D — Quyết định trong CI/CD

Đội vận hành phát hiện một token từng xuất hiện trong `ARG` và image đã push. Bạn hãy nêu thứ tự ưu tiên xử lý: thu hồi token, xác định digest và phạm vi phân phối, sửa build, phát hành image sạch, thay triển khai và rà soát log/cache/registry. Giải thích vì sao chỉ chạy `docker system prune` là chưa đủ.

### Dọn dữ liệu bài thực hành

Chỉ sau khi chắc chắn đó là image của riêng bài thực hành và không còn container phụ thuộc:

~~~bash
docker image rm cleanup-lab:bad cleanup-lab:good cleanup-lab:secret
~~~

Nếu không thực hiện bài C, tag `cleanup-lab:secret` không tồn tại và Docker có thể báo không tìm thấy: chỉ xóa các image bạn thực sự đã tạo. File tar được xuất ra host phải được dọn riêng khi không cần. Không chạy lệnh prune trên builder dùng chung nếu chưa có quyền và không hiểu tác động.

**Tiêu chí hoàn thành:** bạn giải thích được layer bất biến và whiteout, chứng minh vì sao dọn trong RUN sau không loại bỏ bytes khỏi image, tổ chức cache/package manager hợp lý, dùng BuildKit secret mount thay vì ARG/ENV/COPY secret, và nêu được quy trình ứng phó khi artifact đã rò rỉ. Những kỹ năng này giúp xây dựng image nhỏ hơn, nhanh hơn và có bằng chứng bảo mật tốt hơn trước khi triển khai qua Docker Engine, Compose hoặc registry.

### Tài liệu tham khảo chính thức

- [Docker: Understanding image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/)
- [Docker: Dockerfile best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Optimize cache usage](https://docs.docker.com/build/cache/optimize/)
- [Docker: Build cache mounts](https://docs.docker.com/build/cache/optimize/#use-cache-mounts)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files)
- [Docker: Build attestations](https://docs.docker.com/build/metadata/attestations/)
- [Docker CLI: docker image history](https://docs.docker.com/reference/cli/docker/image/history/)
- [Docker CLI: docker image save](https://docs.docker.com/reference/cli/docker/image/save/)
- [OCI image specification: layer filesystem changes](https://github.com/opencontainers/image-spec/blob/main/layer.md)
