# Truyền build secret và SSH mount mà không nhúng khóa vào image

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, một số bước build cần truy cập tài nguyên riêng tư như package registry, kho mã nguồn hoặc dịch vụ lưu trữ artifact. Những bước này có thể cần token, mật khẩu, chứng thư hoặc SSH key. Nếu đưa credential vào Dockerfile bằng **ARG**, **ENV** hay **COPY**, thông tin nhạy cảm có nguy cơ xuất hiện trong layer, metadata, lịch sử build hoặc image được phân phối.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào BuildKit secret mount và SSH mount, giúp một bước build sử dụng credential trong thời gian cần thiết mà không đưa trực tiếp credential vào filesystem của image.

Sau bài học, người học có thể:

- Giải thích rủi ro khi truyền secret bằng ARG, ENV hoặc sao chép khóa vào image.
- Sử dụng RUN --mount=type=secret để cấp file secret tạm thời cho một bước build.
- Truyền secret từ CLI hoặc pipeline bằng --secret.
- Sử dụng RUN --mount=type=ssh để truy cập kho Git riêng tư qua SSH agent forwarding.
- Phân biệt SSH mount với việc sao chép private key vào build context.
- Hiểu ảnh hưởng của secret mount, SSH mount và cache BuildKit.
- Thiết kế Dockerfile, build context và quy trình CI để hạn chế lộ credential.

## 1. Vì sao không đưa credential trực tiếp vào Dockerfile?

Một quy trình build có thể cần credential để:

- Tải package từ registry riêng tư.
- Cài dependency từ repository Git nội bộ.
- Tải artifact yêu cầu xác thực.
- Truy cập dịch vụ cloud hoặc kho lưu trữ riêng tư.
- Ký hoặc xác minh artifact trong một bước build.

Ví dụ không an toàn:

~~~dockerfile
FROM node:22
ARG NPM_TOKEN
RUN echo "//registry.example.com/:_authToken=$NPM_TOKEN" >> /root/.npmrc
RUN npm ci
~~~

Hoặc:

~~~dockerfile
FROM alpine:3.20
COPY id_rsa /root/.ssh/id_rsa
RUN chmod 600 /root/.ssh/id_rsa && git clone git@example.com:team/private.git
RUN rm -f /root/.ssh/id_rsa
~~~

Hai cách trên tạo rủi ro vì:

- Giá trị build argument có thể xuất hiện trong metadata, lịch sử build hoặc thông tin provenance tùy builder và cách sử dụng.
- Lệnh RUN có thể ghi credential vào filesystem của một layer.
- Xóa file ở layer sau không xóa byte đã được lưu trong layer trước. Image cuối có thể không nhìn thấy file nhưng dữ liệu vẫn tồn tại trong layer.
- File khóa có thể bị đưa vào build context, cache, log hoặc artifact trung gian.
- Người có quyền đọc image hoặc cache có thể khôi phục credential nếu nó đã được lưu vào dữ liệu build.

Xóa token khỏi Dockerfile sau khi build cũng không thu hồi token đã bị lộ. Nếu credential từng được đưa vào image hoặc log, cần coi nó là có nguy cơ bị lộ và xoay vòng hoặc thu hồi.

## 2. BuildKit và cơ chế mount tạm thời

**BuildKit** là builder hỗ trợ các tính năng build hiện đại của Docker, trong đó có secret mount và SSH mount. Thay vì sao chép credential vào filesystem image, BuildKit gắn credential vào môi trường của một lệnh RUN cụ thể.

Hai kiểu mount thường dùng:

- **Secret mount**: cung cấp nội dung bí mật dưới dạng file hoặc biến môi trường cho một bước RUN.
- **SSH mount**: cung cấp SSH agent socket hoặc SSH key cho một bước RUN cần xác thực bằng SSH.

~~~mermaid
flowchart TD
    A["Máy phát triển hoặc CI giữ credential"]
    B["Docker CLI / Buildx truyền secret hoặc SSH agent"]
    C["BuildKit thực hiện một bước RUN"]
    D["Mount chỉ có trong bước RUN"]
    E["Lệnh tải dependency riêng tư"]
    F["Bước RUN kết thúc, mount được gỡ"]
    G["Layer kết quả không chứa credential nếu lệnh không tự ghi nó"]
    A --> B --> C --> D --> E --> F --> G
~~~

Mount tạm thời không tự động bảo vệ mọi dữ liệu mà lệnh tạo ra. Nếu script đọc secret rồi ghi nó vào /app/config, in ra log hoặc đóng gói vào artifact, dữ liệu đó vẫn có thể bị lưu. BuildKit ngăn credential mount tự động trở thành một phần của layer; người viết Dockerfile vẫn phải bảo đảm lệnh sử dụng secret không sao chép hoặc tiết lộ nội dung đó.

## 3. Khai báo cú pháp BuildKit trong Dockerfile

Để dùng cú pháp mount của Dockerfile frontend, có thể khai báo parser directive ở đầu file:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

Chỉ thị này yêu cầu builder sử dụng Dockerfile frontend tương thích với cú pháp đang dùng. Môi trường build cần hỗ trợ BuildKit. Các tính năng mới hơn có thể yêu cầu phiên bản frontend hoặc BuildKit mới hơn; nên ghim phiên bản frontend theo chính sách của dự án nếu cần tính nhất quán.

Secret mount thường được khai báo trên một lệnh RUN:

~~~dockerfile
RUN --mount=type=secret,id=mysecret,target=/run/secrets/mysecret \
    command-that-needs-secret
~~~

Các tham số chính:

| Tham số | Ý nghĩa |
|---|---|
| type=secret | Chọn loại mount chứa secret |
| id | Tên định danh secret được truyền từ CLI hoặc cấu hình build |
| target | Đường dẫn file secret bên trong bước RUN |
| required | Yêu cầu secret phải được cấp; nếu thiếu, bước build thất bại |
| uid, gid | UID và GID sở hữu file mount |
| mode | Quyền truy cập của file mount |
| env | Đưa secret vào biến môi trường của lệnh RUN trên frontend hỗ trợ tính năng này |

Nếu không chỉ định target, secret thường được mount dưới /run/secrets/<id>. Có thể đặt required=true để tránh trường hợp build tiếp tục trong khi thiếu credential bắt buộc.

## 4. Truyền file secret bằng --secret

Giả sử ứng dụng Node.js cần tải package từ registry riêng tư và thông tin xác thực nằm trong file cấu hình npm trên máy build.

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
CMD ["node", "server.js"]
~~~

Trong bước RUN:

- BuildKit gắn secret có ID npmrc vào /root/.npmrc.
- npm ci đọc cấu hình và token để xác thực với registry.
- Khi RUN kết thúc, mount secret được gỡ khỏi môi trường của bước đó.
- File .npmrc từ máy build không được sao chép thành một file trong layer chỉ vì được mount.

Truyền file từ CLI:

~~~bash
docker buildx build \
  --secret id=npmrc,src=$HOME/.npmrc \
  -t web-app:1.0 .
~~~

src là đường dẫn file trên máy chạy lệnh build. Thay đường dẫn ví dụ bằng vị trí credential thực tế và bảo đảm file chỉ có quyền đọc đối với tài khoản cần thiết.

Nếu dùng Docker CLI với builder hỗ trợ BuildKit, có thể dùng cú pháp docker build --secret tương ứng. Trong pipeline, secret nên được lấy từ kho quản lý secret của CI và truyền vào bước build qua cơ chế bảo mật của nền tảng.

### Dùng đường dẫn mount mặc định

Nếu không cần đường dẫn tùy chỉnh, có thể dùng:

~~~dockerfile
RUN --mount=type=secret,id=npmrc,required=true \
    npm ci
~~~

Trong ví dụ này, BuildKit cung cấp file tại /run/secrets/npmrc. Nếu công cụ cần file cấu hình ở vị trí khác, chỉ định target như ví dụ trước.

## 5. Truyền secret qua biến môi trường trong bước RUN

Một số phiên bản Dockerfile frontend hỗ trợ tùy chọn env cho secret mount. Cách này đưa secret vào environment của tiến trình trong đúng bước RUN thay vì mount thành file.

Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.20

RUN --mount=type=secret,id=api_token,env=API_TOKEN,required=true \
    ./download-private-artifact.sh
~~~

Truyền giá trị từ biến môi trường trên máy build:

~~~bash
docker buildx build \
  --secret id=api_token,env=API_TOKEN \
  -t artifact-fetcher:1.0 .
~~~

Tùy chọn env yêu cầu Dockerfile frontend có hỗ trợ tương ứng. Nếu builder hoặc frontend chưa hỗ trợ, dùng file secret mount với target để đạt khả năng tương thích rộng hơn.

Biến môi trường vẫn là dữ liệu nhạy cảm trong tiến trình đang chạy. Không in toàn bộ environment, không bật trace shell khi có thể lộ giá trị và không truyền token thành đối số có thể xuất hiện trong danh sách tiến trình hoặc log.

## 6. Sử dụng SSH mount để lấy mã nguồn riêng tư

Khi build cần clone repository Git qua SSH, không cần sao chép private key vào image. Có thể chuyển tiếp SSH agent socket bằng BuildKit SSH mount.

SSH agent giữ khóa và thực hiện thao tác ký xác thực. BuildKit cung cấp socket cho bước RUN; lệnh SSH sử dụng socket để xác thực mà không cần đọc hoặc ghi private key vào filesystem image.

### Chuẩn bị SSH agent trên máy build

Trên Linux hoặc macOS, kiểm tra agent:

~~~bash
ssh-add -l
~~~

Nếu chưa có khóa trong agent, nạp khóa cần dùng:

~~~bash
ssh-add ~/.ssh/id_ed25519
~~~

Không cần chép file id_ed25519 vào build context hoặc Dockerfile. Trong môi trường CI, nên dùng SSH agent hoặc cơ chế cấp credential ngắn hạn do nền tảng hỗ trợ.

### Dockerfile dùng SSH mount

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS source

RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts

RUN --mount=type=ssh,id=git,required=true \
    GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=/root/.ssh/known_hosts -o StrictHostKeyChecking=yes" \
    git clone git@github.com:example/private-library.git /src/private-library
~~~

Trong ví dụ:

- Stage cài Git và OpenSSH client.
- File known_hosts chứa host key đã được xác minh của máy chủ Git.
- SSH mount cung cấp agent socket cho lệnh clone.
- StrictHostKeyChecking=yes yêu cầu xác minh host key; build sẽ dừng nếu máy chủ trình bày host key không khớp.

known_hosts chứa public host key, không phải private key. Nên lấy và xác minh host key qua kênh tin cậy rồi quản lý file này như một cấu hình được kiểm soát. Không nên coi kết quả ssh-keyscan lấy tùy tiện trong cùng bước build là bằng chứng xác thực máy chủ.

Truyền agent vào BuildKit:

~~~bash
docker buildx build \
  --ssh git=$SSH_AUTH_SOCK \
  -t private-source:1.0 .
~~~

ID git trong --ssh git=... phải khớp với id=git trong Dockerfile. Nếu dùng ID mặc định, có thể khai báo --mount=type=ssh và truyền --ssh default theo cấu hình tương ứng.

### Sử dụng SSH agent trong CI

Trong CI, pipeline có thể khởi chạy agent, nạp deploy key được cấp từ secret store rồi truyền socket cho BuildKit. Cần bảo đảm:

- Key chỉ có quyền đọc repository cần thiết.
- Agent chỉ tồn tại trong thời gian job cần dùng.
- Không ghi private key ra log hoặc artifact.
- Socket không được mount vào các bước build không cần truy cập repository.
- Job không tin cậy từ pull request bên ngoài không được nhận quyền truy cập khóa riêng tư.

SSH mount cấp khả năng sử dụng agent trong bước RUN. Nếu lệnh trong bước đó bị kiểm soát bởi mã nguồn không đáng tin cậy, mã nguồn có thể yêu cầu agent ký xác thực trong phạm vi quyền của agent. Vì vậy, cần kiểm soát nguồn build và quyền của deploy key.

## 7. Secret mount và SSH mount khác nhau thế nào?

| Tiêu chí | Secret mount | SSH mount |
|---|---|---|
| Mục đích | Cung cấp token, mật khẩu, file cấu hình hoặc credential dạng file/env | Cấp SSH agent socket hoặc khóa SSH cho client SSH/Git |
| Khai báo trong RUN | --mount=type=secret | --mount=type=ssh |
| Truyền từ CLI | --secret id=...,src=... hoặc env=... | --ssh id=...=... hoặc agent mặc định |
| Cách lệnh sử dụng | Đọc file mount hoặc biến môi trường | Kết nối agent socket để xác thực |
| Ví dụ | npm token, package registry credential | Clone Git repository qua SSH |
| Dữ liệu được lưu trong layer? | Mount tự nó không được lưu vào layer | Socket/agent mount tự nó không được lưu vào layer |

Chọn đúng loại mount theo giao thức và công cụ cần dùng. Nếu package registry nhận token qua file cấu hình, secret mount thường phù hợp. Nếu Git server hỗ trợ SSH và pipeline có agent, SSH mount giúp tránh chuyển private key vào filesystem build.

## 8. Giới hạn và rủi ro còn lại

Secret mount và SSH mount giảm nguy cơ credential bị đóng gói trực tiếp vào layer, nhưng không tự động làm toàn bộ quy trình build an toàn.

### Lệnh RUN có thể tự làm lộ secret

Ví dụ không nên dùng:

~~~dockerfile
RUN --mount=type=secret,id=token \
    cat /run/secrets/token
~~~

Lệnh trên in secret ra output của build. Dù file mount không được lưu vào layer, log build có thể ghi lại nội dung.

Một trường hợp khác:

~~~dockerfile
RUN --mount=type=secret,id=token \
    cp /run/secrets/token /app/token.txt
~~~

Lệnh này chủ động sao chép secret vào filesystem. File đích có thể được lưu trong layer kết quả. BuildKit không thể ngăn script tự ghi nội dung mount ra ngoài.

Hãy chỉ truyền secret cho công cụ cần xác thực, tránh in biến môi trường, bật trace shell hoặc sao chép file mount sang đường dẫn thông thường.

### Secret có thể xuất hiện ở nơi khác

Credential vẫn có thể bị lộ qua:

- Build log hoặc log của script.
- Artifact do bước build tạo ra.
- File cấu hình được đóng gói vào binary hoặc cache ứng dụng.
- Build context chứa file khóa không được ignore.
- Metadata, provenance hoặc command line nếu dùng cách truyền không phù hợp.
- Cache hoặc intermediate layer nếu lệnh build ghi credential vào filesystem.

Nếu phát hiện secret bị lộ, hãy thu hồi hoặc xoay vòng credential, xác định các image/artifact/cache đã bị ảnh hưởng và xử lý theo quy trình bảo mật của tổ chức.

### Không đưa private key vào build context

File .dockerignore nên loại các khóa và file cấu hình nhạy cảm:

~~~text
.git
.env
.npmrc
.ssh
id_rsa
id_ed25519
*.pem
*.key
~~~

Điều chỉnh danh sách theo cấu trúc dự án. Nếu ứng dụng cần một file cấu hình công khai trong image, hãy phân biệt rõ file đó với credential cá nhân hoặc secret của CI. .dockerignore giảm nguy cơ gửi nhầm file vào builder nhưng không thay thế secret mount.

## 9. Ảnh hưởng của secret và SSH mount đến cache

BuildKit không đưa nội dung secret vào checksum cache của lệnh RUN theo cách thông thường. Điều này có nghĩa là thay đổi giá trị secret không nhất thiết làm bước build chạy lại nếu các đầu vào cache khác không đổi.

Ví dụ, nếu bước npm ci đã được cache, thay token trong .npmrc không tự động buộc BuildKit chạy lại bước đó. Đây là hành vi có chủ đích: secret không được dùng như dữ liệu build thông thường để tạo cache key.

Nếu cần chạy lại bước khi dependency hoặc quyền truy cập thay đổi, hãy dùng một đầu vào không nhạy cảm để điều khiển cache:

~~~dockerfile
ARG PRIVATE_DEPENDENCY_REVISION=1

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    test -n "$PRIVATE_DEPENDENCY_REVISION" && npm ci
~~~

Thay đổi PRIVATE_DEPENDENCY_REVISION khi muốn làm mới bước build. Giá trị này không phải credential; tuyệt đối không dùng token hoặc nội dung secret làm cache-busting argument.

Có thể yêu cầu builder bỏ qua cache cho build hoặc stage phù hợp bằng tùy chọn build tương ứng, nhưng cần cân nhắc thời gian build và khả năng tái sử dụng cache. Với dependency Git riêng tư, nên pin commit hoặc tag bất biến thay vì clone một nhánh thay đổi mà không kiểm soát.

SSH agent cũng không làm cho nội dung repository từ xa tự động trở thành một đầu vào cache có thể theo dõi. Nếu repository thay đổi nhưng lệnh clone nằm trong cache, BuildKit có thể tái sử dụng kết quả cũ. Pin commit hash, cập nhật revision không nhạy cảm hoặc chủ động làm mới cache khi cần.

## 10. Kết hợp secret/SSH mount với multi-stage build

Multi-stage build giúp tách bước tải dependency và biên dịch khỏi image runtime. Secret mount hoặc SSH mount có thể được dùng trong stage lấy source/build; stage cuối chỉ nhận artifact cần thiết.

Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM alpine:3.20 AS fetch
RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts
RUN --mount=type=ssh,id=git,required=true \
    GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=/root/.ssh/known_hosts -o StrictHostKeyChecking=yes" \
    git clone git@github.com:example/private-service.git /src

FROM golang:1.23 AS builder
WORKDIR /src
COPY --from=fetch /src/ ./
RUN go build -o /out/service ./cmd/service

FROM gcr.io/distroless/static-debian12
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

Trong ví dụ, SSH mount chỉ được dùng trong stage fetch. Stage builder nhận source code và biên dịch; stage cuối chỉ nhận binary. Private key không được sao chép giữa các stage.

Multi-stage không tự xóa credential nếu một stage đã ghi nó vào layer hoặc artifact. Secret mount phải được dùng đúng cách ngay trong stage có quyền truy cập. Cache của builder cũng có thể giữ intermediate data do lệnh build tạo ra; cần quản lý cache và artifact theo chính sách bảo mật.

## 11. Thực hành: cài package riêng tư bằng secret mount

Giả sử dự án Node.js cần package từ registry nội bộ. File .npmrc trên máy phát triển chứa token và không được commit vào repository.

### Bước 1: Chuẩn bị Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
CMD ["node", "server.js"]
~~~

### Bước 2: Build với secret

Trên shell Linux/macOS:

~~~bash
docker buildx build \
  --secret id=npmrc,src=$HOME/.npmrc \
  --load \
  -t private-node-app:dev .
~~~

--load nạp image kết quả vào image store cục bộ khi builder hỗ trợ kiểu xuất này. Với pipeline publish lên registry, cấu hình output và push theo quy trình của tổ chức.

### Bước 3: Kiểm tra image

~~~bash
docker history --no-trunc private-node-app:dev
docker image inspect private-node-app:dev
~~~

Kiểm tra Dockerfile và history để bảo đảm không có bước nào in hoặc sao chép token. Có thể dùng công cụ quét image và kiểm tra layer để tìm dấu vết credential. Việc không thấy token trong filesystem cuối không đủ để chứng minh nó chưa từng được ghi vào layer hoặc log.

## 12. Thực hành: clone repository riêng tư bằng SSH mount

Giả sử máy build đã có SSH agent với deploy key chỉ đọc một repository. File known_hosts đã được tạo từ host key xác minh trước.

### Bước 1: Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts

RUN --mount=type=ssh,id=git,required=true \
    GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=/root/.ssh/known_hosts -o StrictHostKeyChecking=yes" \
    git clone git@github.com:example/private-library.git /opt/private-library
~~~

### Bước 2: Nạp key vào agent và build

~~~bash
ssh-add ~/.ssh/deploy_readonly
docker buildx build --ssh git=$SSH_AUTH_SOCK --load -t private-library:dev .
~~~

BuildKit truy cập agent qua socket mount trong đúng bước RUN. Dockerfile không cần biết đường dẫn private key và không sao chép key vào image.

### Bước 3: Xác minh kết quả

~~~bash
docker run --rm private-library:dev ls -la /opt/private-library
docker history --no-trunc private-library:dev
~~~

Kiểm tra source đã được tải và xem lịch sử layer. Không đưa nội dung agent socket hoặc private key vào image. Nếu build thất bại vì xác thực host, kiểm tra known_hosts và quyền của agent thay vì tắt xác minh host key.

## 13. Quy trình bảo vệ build secret trong CI/CD

Trong pipeline, có thể áp dụng quy trình:

1. Lưu token, deploy key hoặc file cấu hình trong secret store của CI.
2. Chỉ cấp secret cho job và nhánh build được tin cậy.
3. Khởi tạo SSH agent hoặc file secret trong vùng làm việc có quyền hạn hạn chế.
4. Gọi BuildKit/Buildx với --secret hoặc --ssh.
5. Giới hạn mount vào đúng bước RUN cần truy cập.
6. Không in secret, bật trace hoặc lưu file mount vào artifact.
7. Pin phiên bản dependency hoặc commit Git để kết quả build có thể truy vết.
8. Quản lý cache và intermediate artifact theo chính sách lưu giữ.
9. Thu hồi credential sau job nếu đó là credential ngắn hạn hoặc chỉ dùng một lần.
10. Xoay vòng token/key khi có dấu hiệu lộ hoặc khi chính sách yêu cầu.

Với build từ pull request không đáng tin cậy, không cấp secret có quyền truy cập repository hoặc môi trường production. Một Dockerfile có thể thực thi lệnh tùy ý trong bước RUN; người có thể thay đổi Dockerfile có thể sửa lệnh để đọc hoặc gửi secret ra ngoài trong thời gian mount.

## 14. Những nhầm lẫn thường gặp

**“Dùng ARG rồi xóa biến là an toàn.”** Build argument không phải kênh truyền secret. Giá trị có thể xuất hiện trong metadata, lịch sử hoặc provenance tùy builder.

**“COPY khóa rồi rm ở layer sau là đủ.”** Layer trước vẫn có thể chứa private key. Xóa ở layer sau chỉ làm file biến mất khỏi filesystem hợp nhất.

**“Secret mount bảo đảm lệnh build không thể làm lộ secret.”** Mount không tự được ghi vào layer, nhưng lệnh có thể in, sao chép hoặc đóng gói nội dung secret.

**“SSH mount yêu cầu chép private key vào container.”** SSH mount cung cấp agent socket hoặc credential SSH cho bước RUN. Private key có thể tiếp tục nằm ở máy build hoặc agent.

**“SSH agent chỉ cho phép đọc khóa.”** Tiến trình có quyền truy cập agent socket có thể yêu cầu agent thực hiện xác thực bằng những identity được nạp. Cần giới hạn key và nguồn mã build.

**“Đổi secret thì BuildKit luôn build lại.”** Nội dung secret không được dùng làm cache checksum thông thường. Nếu cần chạy lại bước, dùng cache-busting input không nhạy cảm hoặc tùy chọn làm mới cache.

**“Multi-stage tự loại mọi dấu vết credential.”** Multi-stage chỉ quyết định stage nào được đưa vào image target. Secret đã bị ghi vào layer, log, artifact hoặc cache vẫn cần xử lý riêng.

**“Có thể tắt StrictHostKeyChecking để clone dễ hơn.”** Tắt xác minh host key làm giảm khả năng phát hiện máy chủ giả mạo. Hãy quản lý known_hosts đã xác minh.

## 15. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Một Dockerfile dùng ARG PRIVATE_TOKEN, truyền token khi build rồi xóa biến trong RUN. Vì sao cách này vẫn có nguy cơ lộ credential?
2. Một bước RUN --mount=type=secret đọc token rồi ghi token vào /root/.config/tool. Điều gì xảy ra với file được tạo và vì sao mount tạm thời không bảo vệ file đích?
3. Vì sao secret mount thường phù hợp với npm registry token, trong khi SSH mount phù hợp với Git repository truy cập qua SSH?
4. Khi dùng SSH agent forwarding, private key nằm ở đâu và tiến trình trong RUN được cấp quyền gì?
5. Vì sao known_hosts cần được xác minh qua kênh tin cậy thay vì tin tưởng mù quáng kết quả ssh-keyscan?
6. BuildKit đã cache bước cài package riêng tư. Token được thay đổi nhưng bước RUN không chạy lại. Hãy giải thích cache behavior và cách chủ động làm mới bước mà không dùng token làm cache key.
7. Một build stage có secret mount nhưng script in token ra stdout. Secret có thể xuất hiện ở đâu?
8. Một pipeline build từ pull request không tin cậy yêu cầu SSH key có quyền đọc nhiều repository. Hãy đề xuất cách giới hạn quyền và quyết định có cấp secret cho job hay không.
9. Vì sao multi-stage build giúp image runtime không chứa stage tải source, nhưng không thay thế việc quản lý builder cache?

## 16. Ghi nhớ

- Không truyền token hoặc private key bằng ARG, ENV hay COPY vào image.
- BuildKit RUN --mount=type=secret cấp file hoặc biến môi trường nhạy cảm cho đúng bước build; --secret truyền dữ liệu từ CLI hoặc pipeline.
- RUN --mount=type=ssh cung cấp SSH agent socket hoặc credential SSH cho bước cần truy cập repository riêng tư; --ssh kết nối agent hoặc key từ máy build.
- Secret và SSH mount tự chúng không được lưu vào layer, nhưng lệnh build vẫn có thể làm lộ hoặc sao chép credential ra log, file, artifact hay cache.
- Nội dung secret không tự làm thay đổi cache key thông thường. Dùng revision không nhạy cảm hoặc chủ động làm mới cache khi cần chạy lại bước.
- Pin commit, xác minh host key, giới hạn quyền deploy key và chỉ cấp secret cho build đáng tin cậy.
- Multi-stage giúp tách dependency riêng tư và công cụ build khỏi image runtime; vẫn phải quản lý intermediate layer, cache và artifact theo chính sách bảo mật.
