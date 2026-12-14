# SSH forwarding khi tải phụ thuộc riêng tư

## 1. Bối cảnh và mục tiêu

Trong quy trình build container, ứng dụng thường phải tải mã nguồn hoặc thư viện từ GitHub Enterprise, GitLab, Bitbucket hay Git server nội bộ. Những phụ thuộc này có thể nằm trong repository riêng tư; lệnh như **go mod download**, **npm ci**, **pip install** hoặc **git clone** phải xác thực trước khi tải. Nếu đưa khóa SSH vào Dockerfile bằng **COPY**, **ARG** hoặc **ENV**, khóa có nguy cơ lọt vào layer, lịch sử image, build cache hoặc log của CI/CD.

**SSH forwarding của Docker BuildKit** cho phép một lệnh **RUN** tạm thời sử dụng SSH agent từ máy phát lệnh build. BuildKit cung cấp socket để tiến trình trong bước build yêu cầu agent thực hiện thao tác xác thực; khóa riêng vẫn do agent quản lý và không cần được sao chép vào filesystem của image. Socket chỉ có mặt trong lệnh **RUN** được cấp quyền mount.

Bài học này thuộc chương **Bảo mật build** của module **DEVSECOPS_CONTAINER_SECURITY**. Nó tập trung vào bảo vệ thông tin xác thực khi lấy phụ thuộc riêng tư, đồng thời nối với chuỗi bảo mật container: kiểm soát nguồn dependency, tạo image tối giản, bảo vệ cache/registry, tạo SBOM và quét lỗ hổng trước khi phân phối.

Sau khi học, bạn có thể:

1. Giải thích vì sao SSH agent forwarding phù hợp khi build cần truy cập repository riêng tư.
2. Cấu hình SSH agent, danh tính được phép truy cập và khóa xác thực host cho BuildKit.
3. Viết Dockerfile chỉ mở SSH mount ở lệnh thực sự tải dependency.
4. Kiểm tra build thành công với agent hợp lệ và thất bại có chủ đích khi thiếu agent.
5. Nhận diện các rủi ro còn lại: agent bị lợi dụng trong lúc mount, dữ liệu riêng tư trong build cache, host key giả mạo và quyền CI quá rộng.

## 2. Cơ chế hoạt động

Một SSH agent giữ khóa hoặc điều phối thao tác ký bằng khóa; với khóa phần cứng, việc ký có thể diễn ra trong thiết bị bảo mật. Docker CLI/Buildx chuyển tiếp kết nối đến agent qua phiên BuildKit. Lệnh **RUN --mount=type=ssh** nhận một socket tạm thời rồi dùng SSH client/Git để yêu cầu xác thực.

~~~mermaid
sequenceDiagram
    participant C as Máy phát lệnh build / CI
    participant A as ssh-agent
    participant B as BuildKit builder
    participant R as RUN trong Dockerfile
    participant G as Git server riêng tư
    C->>B: docker buildx build --ssh default
    B->>R: Cấp socket SSH tạm thời
    R->>G: Kết nối SSH, kiểm tra host key
    G->>R: Yêu cầu xác thực SSH
    R->>B: Yêu cầu agent ký qua socket
    B->>A: Chuyển yêu cầu ký
    A-->>B: Chữ ký xác thực
    B-->>R: Kết quả từ agent
    R->>G: Hoàn tất xác thực và tải dependency
    Note over B,R: Socket chỉ tồn tại trong RUN có SSH mount
~~~

So sánh các cách truyền thông tin xác thực vào build:

| Cách làm | Đặc điểm | Đánh giá |
| --- | --- | --- |
| Sao chép khóa riêng bằng COPY | Khóa thành dữ liệu của layer build; xóa ở layer sau không xóa lịch sử layer trước | Không dùng |
| Đưa khóa/token vào ARG hoặc ENV | Có thể xuất hiện trong cấu hình image, lịch sử build hoặc log | Không dùng cho bí mật |
| BuildKit secret mount | Cung cấp tệp bí mật tạm thời trong một lệnh RUN, phù hợp token HTTPS | Nên dùng khi công cụ cần token |
| BuildKit SSH mount | Cung cấp socket SSH agent tạm thời cho Git/SSH client | Nên dùng khi truy cập bằng SSH |

**Phân biệt quan trọng:** SSH mount bảo vệ việc *truyền khóa*, không tự động bảo vệ toàn bộ sản phẩm của lệnh tải. Mã nguồn riêng tư, module đã tải, file tạm và các kết quả build vẫn có thể được ghi vào layer hoặc cache nếu lệnh build tạo ra chúng. Multi-stage build giúp kiểm soát thứ được đưa vào image cuối, nhưng quyền truy cập build cache vẫn phải được bảo vệ.

## 3. Điều kiện trước khi triển khai

Ví dụ chính sử dụng một ứng dụng Go phụ thuộc module riêng tư tại **github.com/ORG/private-lib**. Thay **ORG**, tên repository, đường dẫn chương trình và version bằng giá trị thật trong môi trường của bạn.

Cần có:

- Docker hỗ trợ BuildKit/Buildx; kiểm tra bằng **docker buildx version** và **docker buildx ls**.
- SSH client cùng SSH agent trên máy phát lệnh build hoặc runner CI.
- Một khóa SSH có quyền đọc repository chứa dependency; nên dùng *deploy key chỉ đọc*, cấp đúng phạm vi repository.
- Git server và khóa host đã được xác minh qua kênh tin cậy.
- Ứng dụng Go có **go.mod**, **go.sum** đã quản lý phiên bản và mã nguồn tại **./cmd/app** (điều chỉnh theo ứng dụng).

Các lệnh terminal bên dưới sử dụng Bash trên Linux/macOS hoặc runner CI dùng shell tương thích. Dockerfile chạy trên Linux bên trong builder. Nếu dùng Windows, cần khởi động dịch vụ OpenSSH Authentication Agent hoặc agent tương đương và kiểm tra cách Docker CLI nhận **SSH_AUTH_SOCK**; không giả định lệnh Bash có thể chạy nguyên xi trong PowerShell.

### 3.1. Khởi động và nạp khóa vào agent

~~~bash
# Chỉ chạy lệnh khởi động khi chưa có agent khả dụng.
eval "$(ssh-agent -s)"

# Nạp khóa được cấp quyền đọc repository riêng tư.
ssh-add "$HOME/.ssh/id_ed25519"

# Kiểm tra agent đang có danh tính (hiển thị fingerprint, không in khóa riêng).
ssh-add -l

# Kiểm tra quyền truy cập theo cơ chế SSH của GitHub.
ssh -T git@github.com
~~~

Với GitHub, kết nối thử **ssh -T** thường hiển thị thông báo xác thực thành công nhưng có thể trả mã thoát **1** do dịch vụ không cung cấp shell tương tác. Hãy đọc thông báo, đồng thời dùng **git ls-remote** với repository có quyền truy cập để xác minh thật sự:

~~~bash
git ls-remote git@github.com:ORG/private-lib.git HEAD
~~~

Nếu SSH agent đã được tổ chức cung cấp, dùng lại agent hiện có; tránh khởi tạo nhiều agent không cần thiết. Không in nội dung private key vào màn hình, log, file Docker context hoặc biến build.

### 3.2. Xác minh host key để chống kết nối đến server giả

SSH client trong container build cần biết khóa công khai của máy chủ Git. Chỉ chạy **ssh-keyscan** rồi tin ngay kết quả sẽ chưa đủ an toàn: kẻ đứng giữa có thể trả một khóa giả khi lần đầu lấy khóa. Quy trình đúng là lấy khóa, so sánh fingerprint với tài liệu/channels tin cậy do nhà cung cấp hoặc quản trị Git công bố, sau đó lưu khóa đã được xác minh.

~~~bash
mkdir -p build-ssh

# Thu thập khóa host công khai; BƯỚC NÀY CHƯA XÁC MINH TÍNH THẬT.
ssh-keyscan -t ed25519 github.com > build-ssh/known_hosts

# Hiển thị fingerprint để đối chiếu với nguồn tin cậy độc lập.
ssh-keygen -lf build-ssh/known_hosts -E sha256
~~~

Sau khi đối chiếu fingerprint thành công, có thể quản lý **build-ssh/known_hosts** bằng Git như một cấu hình công khai được review. Nếu công ty dùng Git server nội bộ, thay hostname và phương thức lấy fingerprint bằng quy trình chính thức của công ty. Khi server đổi host key hợp lệ, cập nhật bản ghim thông qua review; không tắt kiểm tra host key để build “chạy cho được”.

**known_hosts không phải private key.** File này chứa public host key nhằm nhận diện server. Cần phân biệt nó với **id_ed25519** hay các tệp khóa riêng: tuyệt đối không sao chép khóa riêng vào build context.

## 4. Ví dụ hoàn chỉnh: Go module riêng tư qua SSH

Giả sử **go.mod** của ứng dụng khai báo phụ thuộc **github.com/ORG/private-lib** và công cụ Go sẽ tải dependency trong quá trình build. Địa chỉ GitHub dạng HTTPS thường là mặc định của Git; ta cần cấu hình Git trong builder để dùng SSH cho tổ chức này.

### 4.1. Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.24-alpine AS build

# Công cụ cần thiết để Go tải module bằng Git qua SSH.
RUN apk add --no-cache git openssh-client ca-certificates

WORKDIR /src

# Chỉ đưa host key đã được xác minh vào builder.
COPY build-ssh/known_hosts /etc/ssh/ssh_known_hosts

# Không dùng public Go proxy/checksum database cho module riêng tư thuộc ORG.
ENV GOPRIVATE=github.com/ORG/*

# Git sử dụng SSH khi Go truy cập github.com bằng URL HTTPS.
RUN git config --global url."ssh://git@github.com/".insteadOf "https://github.com/"

# Tách tệp mô tả dependency để tận dụng cache khi source code thay đổi.
COPY go.mod go.sum ./

# Chỉ lệnh cần tải dependency mới được dùng agent.
# required=true làm build thất bại rõ ràng khi không có SSH forwarding.
RUN --mount=type=ssh,id=default,required=true \
    go mod download

# Sau khi tải dependency, những bước sau không cần SSH socket.
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/app

# Image chạy ứng dụng chỉ nhận binary; không lấy SSH config, Git hay Go cache.
FROM gcr.io/distroless/static-debian12:nonroot

COPY --from=build /out/app /app
USER nonroot:nonroot
ENTRYPOINT ["/app"]
~~~

Giải thích các điểm then chốt:

- Dòng khai báo **syntax=docker/dockerfile:1** chọn Dockerfile frontend hỗ trợ cú pháp SSH mount của BuildKit.
- **RUN --mount=type=ssh,id=default,required=true** tạo socket tạm thời trong đúng bước tải dependency. **id=default** phải khớp tên SSH forwarding ở lệnh build.
- **GOPRIVATE** cho Go biết phạm vi module không được tra public proxy và public checksum database. Do đó cần kiểm soát nguồn Git, phiên bản, **go.sum** và chính sách truy cập riêng của tổ chức. **GOPRIVATE** tự nó không thực hiện xác thực SSH.
- Cấu hình **insteadOf** đổi URL Git HTTPS thành SSH khi Git tải phụ thuộc. Nếu thiếu cấu hình này, build có thể vẫn thử HTTPS và báo yêu cầu nhập username/password dù agent đã được chuyển tiếp.
- Stage cuối là image tối giản, chạy user không phải root. Cấu hình Git và các phụ thuộc tải về trong stage **build** không được tự động sao chép sang stage cuối.

**Lưu ý về phạm vi:** Cấu hình Git ở trên chuyển mọi GitHub HTTPS URL sang SSH trong stage build. Nếu ứng dụng còn lấy dependency công khai qua HTTPS, bạn có thể giới hạn phép rewrite theo cách tổ chức quản lý repository, hoặc thiết kế thêm host alias / cấu hình Git phù hợp để tránh đòi khóa SSH cho kho công khai.

Để Docker không vô tình gửi khóa riêng, file môi trường hoặc Git metadata vào build context, quản lý **.dockerignore** phù hợp. Ví dụ:

~~~dockerignore
.git
.env
.env.*
**/id_rsa
**/id_ed25519
**/*.pem
~~~

Đây là lớp phòng vệ bổ sung; không phải cơ chế thay thế cho việc giữ bí mật ngoài build context. Nếu dự án cần file PEM công khai hoặc test fixture, điều chỉnh rule sau khi review. File **build-ssh/known_hosts** vẫn cần được giữ trong context để Dockerfile có thể COPY.

### 4.2. Build với SSH agent được chuyển tiếp

~~~bash
# Xác nhận có SSH agent và khóa trước khi build.
test -n "$SSH_AUTH_SOCK"
ssh-add -l

# Buildx kích hoạt SSH forwarding từ agent hiện hành.
docker buildx build \
  --ssh default \
  --progress=plain \
  --load \
  -t private-go-demo:local \
  .
~~~

**--ssh default** truyền quyền truy cập agent qua phiên build, không truyền nội dung khóa dưới dạng Dockerfile ARG. **--load** nạp image đơn nền tảng về local Docker image store để kiểm tra; nếu tổ chức dùng builder/registry khác, điều chỉnh lựa chọn output theo pipeline. Bảo đảm máy phát lệnh build thực sự có thể dùng agent: với remote builder, BuildKit chuyển tiếp qua kết nối builder/build client, nhưng khả năng xác thực vẫn phụ thuộc agent và cấu hình client.

**Không sử dụng** các cách như sau:

~~~dockerfile
# SAI: khóa riêng có thể tồn tại trong layer/cache.
COPY id_ed25519 /root/.ssh/id_ed25519

# SAI: build ARG không phải kênh truyền secret an toàn.
ARG SSH_PRIVATE_KEY

# SAI: bỏ kiểm tra host key, chấp nhận server giả.
RUN ssh -o StrictHostKeyChecking=no git@github.com
~~~

Việc xóa khóa ở một **RUN** sau đó không xóa dữ liệu đã ghi trong layer trước. Tương tự, **docker history** không phải phương pháp chứng minh mọi secret đã được loại bỏ.

## 5. Biến thể thực tế cho Git, npm và Python

Không phải dự án nào cũng dùng Go. Nguyên tắc không đổi: SSH client trong bước **RUN** cần có host key tin cậy và lệnh đó mới được cấp SSH mount.

**Git clone từ repository riêng tư:**

~~~dockerfile
RUN --mount=type=ssh,required=true \
    git clone --depth 1 git@github.com:ORG/private-tools.git /tmp/private-tools
~~~

Nếu lấy mã nguồn tại nhánh mặc định, kết quả có thể thay đổi theo thời gian. Với chuỗi cung ứng yêu cầu tính tái lập, nên ghim commit được review và kiểm tra chữ ký/nguồn xuất xứ khi có chính sách tương ứng. Không để mã riêng tư trong image cuối nếu không cần cho ứng dụng chạy.

**npm với dependency Git qua SSH:**

~~~dockerfile
# Giả sử package-lock.json đã khóa dependency dạng git+ssh.
COPY package.json package-lock.json ./
RUN --mount=type=ssh,required=true npm ci
~~~

Một số package có **install/postinstall scripts** chạy trong lúc **npm ci**. Khi SSH mount còn mở, các script này cũng có thể truy cập agent. Chỉ cấp agent cho dependency và script đã được đánh giá; cân nhắc **npm ci --ignore-scripts** nếu dự án hỗ trợ, rồi thực thi riêng các script thật sự cần thiết sau khi mount kết thúc. Đừng bật **--ignore-scripts** một cách máy móc nếu ứng dụng cần native bindings hoặc bước cài đặt hợp lệ.

**pip với dependency từ Git:**

~~~dockerfile
RUN --mount=type=ssh,required=true \
    pip install --no-cache-dir \
    "git+ssh://git@github.com/ORG/private-pkg.git@COMMIT_SHA"
~~~

**COMMIT_SHA** là commit đã được kiểm duyệt, không phải một tên bí mật. Cần cấu hình known_hosts và cài Git/OpenSSH client trước lệnh này. Với Python, hãy giữ pin phiên bản và dùng hash/nguồn cung ứng đã được tổ chức chấp nhận khi khả thi.

**Nhiều Git host hoặc nhiều agent:** Docker hỗ trợ SSH mount có **id** riêng; tên khai báo trong Dockerfile phải trùng tên được gửi vào Buildx.

~~~dockerfile
RUN --mount=type=ssh,id=gitlab,required=true \
    git ls-remote git@gitlab.example.com:team/lib.git HEAD
~~~

~~~bash
docker buildx build --ssh "gitlab=$SSH_AUTH_SOCK" -t my-image:local --load .
~~~

Với ví dụ này, **known_hosts** cũng phải chứa host key đã xác minh của **gitlab.example.com**. Agent phải nắm khóa được GitLab cấp quyền phù hợp.

## 6. Sử dụng trong Docker Compose và CI/CD

### 6.1. Docker Compose

Khai báo SSH forwarding cho dịch vụ có **build**:

~~~yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      ssh:
        - default
~~~

Sau khi SSH agent đang hoạt động trên máy chạy Compose:

~~~bash
docker compose build app
~~~

Trường **build.ssh** dùng cho *build*, không tự cấp socket SSH cho container khi chạy. Nếu chương trình production cần kết nối SSH, phải thiết kế một cơ chế runtime tách biệt, được quản lý theo chính sách bảo mật workload.

### 6.2. Quy trình CI/CD mẫu

Một runner Linux có thể lấy deploy key từ secret manager của nền tảng CI, nạp vào agent tạm thời và gọi Buildx. Pseudocode shell cho bước build:

~~~bash
# Biến PRIVATE_DEPLOY_KEY phải do CI secret manager cấp qua secret masking;
# không lưu khóa này trong Git, Dockerfile hoặc build context.
set +x
eval "$(ssh-agent -s)"
printf '%s\n' "$PRIVATE_DEPLOY_KEY" | ssh-add -

# Kiểm tra danh tính, không xuất nội dung khóa.
ssh-add -l

# Build với socket của agent do runner quản lý.
docker buildx build \
  --ssh default \
  --progress=plain \
  --load \
  -t private-go-demo:ci \
  .
~~~

Trong một số hệ thống CI, mỗi step chạy shell mới: cần đảm bảo **SSH_AUTH_SOCK** được truyền đúng giữa step khởi động agent và step build, hoặc đặt cả hai trong cùng một step. Nếu runner dùng key có passphrase, cần cơ chế agent/secret manager tương thích; đừng ghi passphrase vào Docker build arguments.

Quy tắc triển khai:

1. Dùng khóa riêng dành cho CI, tốt nhất là deploy key chỉ đọc cho đúng repository.
2. Giới hạn quyền và thời gian sống của runner/agent; thu hồi khóa khi bị lộ hoặc không còn được dùng.
3. Chỉ cho job thuộc nhánh, commit và workflow đáng tin cậy dùng secret. Tránh cấp agent cho pull request chưa được kiểm duyệt.
4. Không bật shell tracing (**set -x**) ở bước nạp secret; giới hạn quyền xem log và cache.
5. Chỉ push image tới registry sau khi đã hoàn thành các bước kiểm tra dependency, scan lỗ hổng, tạo SBOM và áp chính sách build của tổ chức.

## 7. Kiểm chứng đúng và sai

Thực hiện trên một dự án mẫu có repository riêng tư hợp lệ. Nếu chưa có dependency riêng tư, bạn cần tạo hoặc chỉ định một repository test và khóa chỉ đọc trước khi kiểm chứng luồng xác thực; một bài test chỉ truy cập Git public sẽ không chứng minh SSH forwarding hoạt động đúng.

| Phép kiểm tra | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Agent có khóa | **ssh-add -l** | Hiển thị fingerprint của ít nhất một khóa được phép dùng |
| Quyền đối với repository | **git ls-remote git@github.com:ORG/private-lib.git HEAD** | Trả về commit HEAD mà không hỏi mật khẩu Git |
| Build tích cực | **docker buildx build --ssh default ...** | Bước **go mod download** lấy được module riêng tư và image được build |
| Build thiếu forwarding | Build lại với **--no-cache**, bỏ **--ssh** | Thất bại tại lệnh **RUN** có **required=true** |
| Host key không hợp lệ | Dùng môi trường kiểm thử với host key không khớp bản ghim | SSH từ chối kết nối, không âm thầm bỏ qua |
| Image cuối | Xem **docker image history**, **docker image inspect**, quét filesystem image | Không có private key hay SSH agent socket; chỉ có thành phần runtime cần thiết |

Ví dụ negative test không có forwarding:

~~~bash
# Không truyền --ssh; --no-cache tránh kết quả cache che mất phép thử.
docker buildx build \
  --no-cache \
  --progress=plain \
  --load \
  -t private-go-demo:no-ssh \
  .
~~~

Khi đi đến bước **RUN --mount=type=ssh,required=true**, BuildKit phải báo thiếu SSH forwarding/nguồn SSH hợp lệ. Nếu lỗi xảy ra trước bước đó (mạng, base image, thiếu go.sum...), sửa lỗi môi trường rồi mới kết luận về kiểm thử.

Kiểm tra image cuối:

~~~bash
docker image history --no-trunc private-go-demo:local
docker image inspect private-go-demo:local
~~~

Có thể dùng công cụ scan image hoặc xuất filesystem vào **môi trường kiểm tra riêng** để tìm những đường dẫn như **.ssh/**, tên khóa riêng, token và repository không mong muốn. Việc **không tìm thấy bí mật qua history/inspect** chỉ là tín hiệu hỗ trợ; phải kết hợp review Dockerfile, kiểm tra final filesystem, cache và pipeline log. Với image distroless trong ví dụ, không thể giả định có sẵn **/bin/sh** để chạy lệnh kiểm tra bên trong container.

Với pipeline production, nên bổ sung unit/integration test, vulnerability scan, phân tích SBOM và kiểm tra chính sách registry. SSH forwarding chỉ giải quyết một điểm trong vòng đời bảo mật container.

## 8. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng khắc phục |
| --- | --- | --- |
| **ssh agent requested but not provided** hoặc thông báo thiếu SSH mount | Không truyền **--ssh**; agent không hoạt động; socket không khả dụng | Chạy **ssh-add -l**, kiểm tra **SSH_AUTH_SOCK**, thêm **--ssh default**, khớp **id** |
| **Permission denied (publickey)** | Agent không có đúng khóa hoặc repository chưa cấp quyền | Kiểm tra fingerprint, deploy key, quyền đọc repo; thử **git ls-remote** ngoài Docker |
| **Host key verification failed** | known_hosts thiếu, sai hostname hoặc server đã đổi khóa | Lấy fingerprint qua kênh tin cậy; cập nhật bản ghim sau khi xác minh |
| **terminal prompts disabled**, lỗi username/password HTTPS | Git/Go vẫn dùng HTTPS | Kiểm tra rewrite **insteadOf**, URL dependency và phạm vi **GOPRIVATE** |
| Local chạy nhưng CI thất bại | CI step không kế thừa **SSH_AUTH_SOCK**, secret bị giới hạn theo nhánh, quyền runner khác | Giữ agent và build trong cùng step hoặc truyền socket đúng cách; kiểm tra chính sách CI |
| Build dùng kết quả cũ khi quyền/trang thái dependency thay đổi | BuildKit tái sử dụng cache; thay đổi khóa SSH không mặc nhiên làm cache mất hiệu lực | Khóa version/commit, cập nhật lockfile, thử **--no-cache** khi điều tra |
| SSH xác thực đúng nhưng tải dependency vẫn lỗi | Tên module/repo sai, tag không tồn tại, repo đòi quyền bổ sung | Kiểm tra đường dẫn, phiên bản, **go.mod/go.sum**, ACL của Git server |
| Lệnh build treo hoặc hỏi input | Khóa cần passphrase nhưng agent chưa nạp; host key cần xác nhận tương tác | Nạp khóa vào agent trước; dùng known_hosts được xác minh; tránh prompt tương tác trong build |

Nếu cần thêm log, dùng **--progress=plain** và bật verbose của Git/SSH một cách có kiểm soát; không dùng debug mode để in private key, token, biến bí mật hoặc toàn bộ environment của runner lên log CI.

## 9. Phân tích rủi ro: SSH mount giải quyết được gì?

**Rủi ro 1 — Lạm dụng agent trong lúc mount.** Tiến trình chạy trong cùng lệnh **RUN** có thể kết nối đến socket và yêu cầu agent xác thực tới server khác nếu khóa được phép. Vì vậy, không chạy script không tin cậy, package postinstall chưa kiểm duyệt hoặc mã lấy từ pull request chưa xác minh khi mount đang mở. Hãy tách bước tải cần SSH khỏi các bước biên dịch/cài đặt có khả năng chạy script, giới hạn khóa theo repository và cân nhắc agent có chính sách xác nhận/hạn chế đích nếu hạ tầng hỗ trợ.

**Rủi ro 2 — Nội dung riêng tư trong cache.** File tải về có thể đi vào builder layer, remote cache hay artifact dù khóa không được sao chép. Phân quyền truy cập cache, xác định chính sách lưu trữ/xóa cache và không xuất cache chứa nội dung riêng tư sang môi trường ít tin cậy. Tách builder stage khỏi image runtime và chỉ COPY artifact cần thiết.

**Rủi ro 3 — Server giả mạo.** Không dùng **StrictHostKeyChecking=no** hay **UserKnownHostsFile=/dev/null** để “sửa nhanh” lỗi. Ghim host key đã đối chiếu với nguồn đáng tin cậy và có quy trình cập nhật khi khóa host quay vòng.

**Rủi ro 4 — Phụ thuộc bị sửa đổi.** SSH chứng minh quyền truy cập Git nhưng không bảo đảm mã bên trong an toàn. Pin version/commit, review thay đổi dependency, duy trì lockfile, tạo SBOM cho artifact đã build và thực hiện quét lỗ hổng/chính sách trước khi push image lên registry.

**Rủi ro 5 — Đặc quyền CI quá rộng.** Dùng khóa chỉ đọc, tách khóa cho các nhóm dự án, giới hạn job nào có thể truy cập secret và theo dõi nhật ký truy cập Git server. Một agent có nhiều khóa rộng quyền làm tăng thiệt hại nếu bước **RUN** bị chiếm quyền.

## 10. Bài thực hành có tiêu chí hoàn thành

**Tình huống:** Team có ứng dụng Go sử dụng **github.com/ORG/private-lib**. Trong CI, image hiện được build bằng một khóa SSH sao chép vào Docker context. Hãy chuyển sang BuildKit SSH forwarding.

**Bước 1 — Chuẩn bị:** Tạo hoặc dùng deploy key chỉ đọc cho repository test; nạp vào agent. Kiểm tra **git ls-remote** có quyền thực sự.

**Bước 2 — Ghim danh tính Git server:** Thu thập host key, đối chiếu fingerprint với nguồn chính thức và đặt khóa đã xác minh trong **build-ssh/known_hosts**.

**Bước 3 — Chỉnh Dockerfile mẫu:** Bỏ cách COPY khóa riêng; thêm Dockerfile frontend, Git/OpenSSH client, known_hosts, **GOPRIVATE**, Git URL rewrite và lệnh **RUN --mount=type=ssh,required=true** tại bước **go mod download**. Giữ stage runtime tối giản.

**Bước 4 — Chạy thử:** Build bằng **--ssh default** và ghi nhận bước tải module thành công. Sau đó build với **--no-cache** nhưng không truyền **--ssh** và xác minh build thất bại tại bước được bảo vệ.

**Bước 5 — Đánh giá artifact:** Review layer và final filesystem để bảo đảm khóa riêng, socket và file cấu hình builder không nằm trong image cuối. Kiểm tra ai có quyền xem cache, log và image; ghi rõ dependency riêng tư có cần tồn tại trong artifact hay không.

**Điều kiện đạt:** (a) build lấy được dependency riêng tư bằng SSH agent; (b) build thiếu SSH forwarding bị từ chối; (c) host key được xác minh; (d) không sao chép private key vào Dockerfile/context/image; (e) các lệnh không cần SSH không được cấp SSH mount; (f) có bằng chứng review cache, quyền CI và image cuối.

**Câu hỏi tự kiểm tra:**

1. Vì sao **RUN rm /root/.ssh/id_ed25519** ở layer sau không khắc phục được việc đã **COPY** khóa vào layer trước?
2. Khi lệnh **go mod download** kết nối HTTPS mặc dù đã có **--ssh default**, cần kiểm tra những cấu hình nào?
3. Vì sao **ssh-keyscan** không thể tự chứng minh máy chủ Git là thật?
4. Trong quá trình **npm ci**, một postinstall script có thể gây rủi ro gì nếu SSH mount vẫn đang bật?
5. Khi image cuối không chứa SSH key, tại sao vẫn phải giới hạn quyền truy cập build cache?

## 11. Ghi nhớ

- Forward SSH agent bằng **docker buildx build --ssh ...** và chỉ mount socket tại bước **RUN --mount=type=ssh,required=true** thật sự cần xác thực.
- Xác minh host key từ nguồn đáng tin cậy; **known_hosts** là cấu hình nhận diện server, không phải private key.
- Tránh đưa secret vào **COPY**, **ARG**, **ENV**, command line chứa giá trị bí mật hoặc log build.
- Hạn chế quyền của deploy key/agent, nguồn code và script được chạy khi mount, đồng thời quản lý cache như một tài nguyên có thể chứa dữ liệu riêng tư.
- Kết hợp multi-stage build, pin dependency, SBOM, scan image, quyền registry và chính sách runtime để bảo vệ toàn bộ vòng đời container.
