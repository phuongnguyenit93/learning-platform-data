# Secret mount để cấp bí mật mà không đưa vào layer

Một Dockerfile cần tải dependency từ kho riêng, gọi một API nội bộ hoặc xác thực với dịch vụ lưu trữ artifact trong lúc build. Nếu đưa access token vào `ARG`, `ENV` hoặc `COPY`, bí mật có thể bị lưu trong metadata, lịch sử build, image layer hoặc output CI/CD. Xóa file chứa token ở một chỉ thị `RUN` sau đó **không bảo đảm token biến mất khỏi các layer trước**.

**BuildKit secret mount** cho phép cấp bí mật **tạm thời cho đúng bước `RUN` cần sử dụng**, thay vì đưa bí mật thành một phần của filesystem layer kết quả. Cùng với `docker buildx build --secret`, cơ chế này là nền tảng để build image có xác thực nhưng giảm nguy cơ lộ thông tin.

Bài học thuộc chương **BuildKit và Buildx** trong module Docker về Docker Engine, image, container, Dockerfile, BuildKit, Compose, tối ưu build và bảo mật chuỗi cung ứng. Mục tiêu là hiểu cú pháp cấp secret, kiểm tra nó không tự nằm trong image, phân biệt secret mount với build argument/cache/volume, biết những giới hạn bảo mật quan trọng và vận dụng trong CI/CD.

## 1. Vấn đề: cần bí mật khi build, nhưng không cần bí mật trong image

Giả sử dự án phải tải thư viện private từ registry:

~~~text
Dockerfile
  |
  +-- Install dependencies from private registry
  |     +-- cần token trong lúc build
  |
  +-- Copy application files
  +-- Produce final image
           |
           +-- chạy ở dev, staging, production
~~~

Token chỉ cần ở giai đoạn truy cập registry. **Image phát hành không nên chứa token**: một image có thể được push lên registry, tải về nhiều máy, chia sẻ giữa các nhóm hoặc phân tích bởi scanner; người có quyền đọc image có thể trích xuất filesystem layer và metadata.

Hai nguyên tắc:

1. **Đầu vào bí mật phải đến đúng bước cần nó**, có quyền truy cập tối thiểu và vòng đời ngắn.
2. **Artifact đầu ra phải độc lập với giá trị bí mật**, trừ nội dung đã xác thực và được chủ động lựa chọn cho image.

Không đưa token vào layer là điều kiện quan trọng, nhưng **chưa đủ để khẳng định quy trình build an toàn**. Một lệnh `RUN` có thể in token ra log, sao chép nó vào file kết quả, gửi nó tới endpoint không tin cậy hoặc lưu nó trong cache của công cụ. Do đó phải đánh giá cả lệnh đang sử dụng secret.

### 1.1. Tại sao không dùng ARG, ENV hoặc COPY?

| Cách truyền bí mật | Vấn đề |
|---|---|
| `ARG ACCESS_TOKEN=...` hoặc `--build-arg ACCESS_TOKEN=...` | Build arg không được thiết kế để giữ secret. Giá trị có thể lộ qua metadata, provenance/history hoặc công cụ build, tùy cách sử dụng và cấu hình |
| `ENV ACCESS_TOKEN=...` | Biến môi trường được ghi vào image config ở stage tương ứng; có nguy cơ lộ qua `docker image inspect` hoặc các cách trích xuất image |
| `COPY .env /app/.env` | File được đưa vào một image layer; xóa bằng `RUN rm` ở layer sau không loại bỏ nội dung ở layer trước |
| `RUN echo "$TOKEN" > /tmp/token` | Nếu token đã có trong môi trường build, thao tác ghi có thể đưa nó vào layer, log hoặc snapshot/cache |
| Nhúng trực tiếp token trong Dockerfile | Token có thể vào Git, mã nguồn, lịch sử thay đổi và artifact build, rất khó thu hồi toàn bộ bản sao |

Một ví dụ **không nên sử dụng**:

~~~dockerfile
# KHÔNG AN TOÀN: chỉ để nhận diện lỗi thiết kế
FROM alpine:3.21
ARG ACCESS_TOKEN
RUN echo "$ACCESS_TOKEN" > /tmp/token \
    && wget -q -O /tmp/artifact "https://example.invalid/private"
RUN rm -f /tmp/token
~~~

Bỏ qua việc URL ở đây chỉ là ví dụ, lỗi chính nằm ở việc token đã được đưa vào filesystem layer trước và có thể ảnh hưởng metadata/cache. Một `RUN rm` ở layer sau chỉ che/xóa file khỏi góc nhìn filesystem cuối; nó **không bảo đảm xóa dấu vết trong layer lịch sử**.

## 2. Secret mount hoạt động như thế nào?

BuildKit hỗ trợ cú pháp `RUN --mount=type=secret` để tạo **mount tạm** chứa bí mật trong lúc chạy một thao tác build.

~~~mermaid
flowchart LR
    DEV["Máy phát triển / CI<br/>file hoặc biến môi trường"] -->|"docker buildx build --secret"| BK["BuildKit builder"]
    BK -->|"Chỉ trong bước RUN có khai báo mount"| SEC["/run/secrets/<id><br/>mount tạm"]
    SEC --> CMD["Lệnh cài package / tải artifact"]
    CMD --> FS["Kết quả filesystem hợp lệ<br/>của RUN"]
    FS --> IMG["Image layer / final image"]
    SEC -.->|"Mount không tự commit vào layer"| IMG
    BK --> CACHE["Build cache"]
    CMD -.->|"Không được ghi token vào log/file/cache"| CACHE
~~~

Trình tự khái niệm:

1. Người build cung cấp secret từ **file** hoặc **biến môi trường** ở phía Docker CLI/Buildx.
2. BuildKit nhận dữ liệu và gắn nó vào môi trường của **bước `RUN` khai báo đúng `id`**.
3. Lệnh trong bước `RUN` đọc secret ở đường dẫn mount hoặc biến môi trường được cấu hình.
4. Khi bước kết thúc, mount tạm bị tháo. **Nội dung mount không tự trở thành lớp filesystem được commit**.
5. Các bước `RUN` khác **không tự nhìn thấy** secret, trừ khi chính chúng cũng khai báo mount tương ứng và builder được cấp secret.

Cú pháp nền tảng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token \
    && echo "secret-available-for-this-step"
~~~

`id=build_token` là định danh logic để ghép secret mà build client cấp với mount trong Dockerfile. Khi không khai báo `target`, đường dẫn mặc định ở dạng **`/run/secrets/<id>`**. Tùy chọn `required=true` khiến bước RUN thất bại nếu secret được yêu cầu nhưng không được cấp; nếu không yêu cầu, secret mount có thể tùy chọn.

**Secret mount chỉ xuất hiện khi bước có `RUN --mount=type=secret` được thực thi**. Nó không phải Docker volume, không phải đường dẫn được copy vào image và không tự xuất hiện ở container chạy từ image sau khi build.

### 2.1. Những gì được bảo vệ, và những gì không được bảo vệ

Secret mount giúp tránh **vô tình lưu trực tiếp chính file/giá trị mount vào layer**. Tuy nhiên:

- Lệnh `cat /run/secrets/build_token` sẽ **in secret ra log**; secret mount không ngăn hành động này.
- Lệnh `cp /run/secrets/build_token /app/token` sẽ **chủ động tạo bản sao vào filesystem kết quả**, có nguy cơ làm lộ token trong image.
- Nếu công cụ tự ghi credential vào cache, file cấu hình hoặc artifact, các nội dung đó **vẫn có thể bị đưa vào layer hoặc build cache**.
- Dockerfile, dependency hoặc script build độc hại có thể đọc secret rồi gửi ra mạng khi bước RUN được cấp quyền.
- Người quản lý builder/host, hệ thống CI hoặc máy từ xa xử lý build có thể có phạm vi tin cậy rộng hơn một người chỉ đọc final image.

Bởi vậy, **dùng secret mount không biến một Dockerfile không đáng tin thành đáng tin**. Phải kiểm soát người có quyền sửa Dockerfile/CI, builder mà lệnh kết nối đến và đích mạng được phép truy cập.

## 3. Hai nguồn secret: file và biến môi trường

### 3.1. Cấp secret từ file cục bộ

Giả sử người phát triển có file `.lab-secret` nằm ở máy đang gọi build. Từ thư mục dự án, lệnh Buildx có thể là:

~~~bash
docker buildx build \
  --secret id=build_token,src=.lab-secret \
  --tag secret-lab:1.0 \
  --load \
  .
~~~

Giải thích:

- `--secret`: khai báo secret **đầu vào build**.
- `id=build_token`: khớp với `id` trong Dockerfile.
- `src=.lab-secret`: file **phía máy thực hiện lệnh Docker CLI**, không phải file được tự động `COPY` vào image.
- `--tag secret-lab:1.0`: gán tag cho image kết quả.
- `--load`: nạp kết quả image một nền tảng vào image store cục bộ trong những builder hỗ trợ; hữu ích với `docker-container` builder để chạy `docker run` sau khi build.
- Dấu `.` cuối: build context (thư mục hiện tại), **khác với nguồn secret** được truyền qua `--secret`.

Với Docker BuildKit thông thường, `docker build --secret id=build_token,src=.lab-secret -t secret-lab:1.0 .` cũng có thể dùng khi môi trường hỗ trợ. Đừng giả định mọi phiên bản Docker/Buildx đều có đúng cùng chức năng; kiểm tra `docker buildx version` và `docker buildx build --help` khi gặp lỗi tùy chọn.

**Không cần đưa file secret vào build context.** Nên đưa file này vào `.dockerignore` và quy tắc ignore của hệ thống version control. `.dockerignore` là biện pháp giảm rủi ro `COPY . .` vô tình lấy file; nó **không bảo mật được secret nếu giá trị đã bị commit vào Git**.

### 3.2. Cấp secret từ biến môi trường

Khi CI cung cấp credential dưới dạng biến môi trường của job, Buildx có thể lấy giá trị trực tiếp:

~~~bash
export BUILD_TOKEN='demo-only-not-a-real-credential'
docker buildx build \
  --secret id=build_token,env=BUILD_TOKEN \
  -t secret-lab:env \
  --load \
  .
unset BUILD_TOKEN
~~~

`env=BUILD_TOKEN` ở **phía Buildx CLI** nghĩa là lấy giá trị biến `BUILD_TOKEN` của shell/CI nơi gọi build. `id=build_token` vẫn là ID mà Dockerfile đọc. Nó **không có nghĩa `ENV BUILD_TOKEN` được ghi vào final image**.

Trong PowerShell:

~~~powershell
$env:BUILD_TOKEN = 'demo-only-not-a-real-credential'
docker buildx build --secret id=build_token,env=BUILD_TOKEN -t secret-lab:env --load .
Remove-Item Env:BUILD_TOKEN
~~~

Các ví dụ dùng **giá trị giả**. Với token thật, không nên gõ trực tiếp vào lịch sử shell, gửi vào chat, lưu trong file không được kiểm soát hay in ra log. Cấu hình secret store của hệ thống CI hoặc môi trường vận hành để cấp dữ liệu đúng lúc và thu hồi/rotate theo chính sách.

### 3.3. Secret dưới dạng file mount hoặc biến môi trường trong RUN

Dạng file thường tương thích và dễ kiểm soát:

~~~dockerfile
RUN --mount=type=secret,id=build_token,target=/run/secrets/build_token,required=true \
    test -s /run/secrets/build_token
~~~

Các Dockerfile frontend mới hơn có thể hỗ trợ cung cấp secret trực tiếp như **biến môi trường chỉ trong bước RUN**, ví dụ khi dùng syntax tương ứng:

~~~dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.21
RUN --mount=type=secret,id=build_token,env=BUILD_TOKEN,required=true \
    test -n "$BUILD_TOKEN"
~~~

Ở đây có hai nơi tên `env` xuất hiện với ý nghĩa khác nhau:

- `docker buildx build --secret id=build_token,env=BUILD_TOKEN`: **đọc secret từ biến môi trường nguồn ở CLI**.
- `RUN --mount=type=secret,id=build_token,env=BUILD_TOKEN`: **đưa secret thành biến môi trường tạm ở RUN**, nếu Dockerfile frontend hỗ trợ.

Nếu môi trường chưa hỗ trợ thuộc tính `env` trong `RUN --mount`, hãy dùng **file secret mount** qua `target`. Dù chọn cách nào, đừng xuất biến bí mật thành `ENV` của Dockerfile hay in nó ra output.

## 4. Các thuộc tính của `RUN --mount=type=secret`

| Thuộc tính | Tác dụng | Gợi ý sử dụng |
|---|---|---|
| `id` | Định danh của secret được builder cung cấp | Chọn tên mô tả mục đích, ví dụ `pip_conf`, `repo_netrc`; **không đặt giá trị token làm ID** |
| `target` hoặc `dst` | Đường dẫn file mount trong bước RUN | Đặt đúng nơi công cụ đọc được, ví dụ `/etc/pip.conf` |
| `required` | Nếu `true`, bước RUN yêu cầu secret phải có | Dùng cho thao tác bắt buộc xác thực; tránh âm thầm đi đường không xác thực |
| `mode` | Quyền mode của file mount (mặc định thường là `0400`) | Hạn chế quyền đọc, không mở rộng `0777` chỉ để sửa lỗi |
| `uid` | UID sở hữu file mount | Chỉnh nếu bước RUN chạy bằng user không phải root |
| `gid` | GID sở hữu file mount | Phối hợp `uid` và `mode` |
| `env` | Tên biến môi trường cấp trong RUN khi frontend hỗ trợ | Không vô tình in/truyền giá trị vào output, subprocess list hoặc file |

Ví dụ build bằng **non-root user**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

USER 10001:10001
RUN --mount=type=secret,id=build_token,target=/run/secrets/build_token,required=true,uid=10001,gid=10001,mode=0400 \
    test -s /run/secrets/build_token \
    && echo "authorized-build-step"
~~~

Nếu giữ mode `0400` với owner root mặc định nhưng `RUN` lại chạy bằng UID 10001, tiến trình có thể không đọc được file. Sửa `uid`/`gid`/`mode` theo **quyền tối thiểu cần thiết**, không đổi toàn bộ build thành root nếu không cần.

Lưu ý mount kiểu này chỉ áp dụng cho **bước RUN tương ứng**, không phải mặc định cho mọi bước sau hay mọi stage trong Dockerfile.

## 5. Lab A — Chứng minh secret có mặt lúc build nhưng không tự nằm trong image

Bài thực hành dùng image Alpine và **token giả**, không truy cập mạng bên ngoài ngoài việc tải image nền nếu máy chưa có. Mục tiêu là kiểm tra ba điều: secret **có thể được đọc trong bước RUN**, **không tự xuất hiện ở bước sau**, và **không xuất hiện khi chạy container từ image**.

### 5.1. Tạo thư mục và file

Trong một thư mục mới tên `secret-mount-lab`, tạo ba file sau:

~~~text
secret-mount-lab/
├── Dockerfile
├── .dockerignore
└── .lab-secret
~~~

Nội dung file `.lab-secret` **chỉ là ví dụ, không phải token thật**:

~~~text
temporary-training-token-not-a-real-secret
~~~

Nội dung `.dockerignore`:

~~~text
.lab-secret
.git
.env
.env.*
**/*.pem
**/*private*
~~~

Các pattern minh họa giúp giảm nguy cơ vô tình đưa file nhạy cảm vào build context. Hãy điều chỉnh phù hợp dự án; ignore quá rộng có thể loại bỏ file thật sự cần thiết. Với thông tin xác thực thật, còn cần chính sách ignore của Git và secret store an toàn.

Tạo `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

WORKDIR /opt/lab

# Secret xuất hiện chỉ trong bước RUN này.
RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token \
    && printf '%s\n' 'secret-available-during-build' \
    && printf '%s\n' 'public-artifact-without-token' > /opt/lab/result.txt

# Bước RUN khác không được tự nhận secret mount.
RUN test ! -e /run/secrets/lab_token \
    && printf '%s\n' 'secret-not-mounted-in-next-step'

CMD ["sh", "-c", "test ! -e /run/secrets/lab_token && cat /opt/lab/result.txt"]
~~~

Dockerfile chỉ kiểm tra rằng file secret **không rỗng** và in ra thông báo vô hại. Nó **không in token, không sao chép file secret và không dùng giá trị token làm artifact**. Bước RUN thứ hai không khai báo mount nên không được cấp secret.

### 5.2. Build bằng secret file

Chạy từ thư mục có Dockerfile:

~~~bash
docker buildx build \
  --progress=plain \
  --secret id=lab_token,src=.lab-secret \
  -t secret-mount-lab:1.0 \
  --load \
  .
~~~

Output dự kiến có:

~~~text
secret-available-during-build
secret-not-mounted-in-next-step
~~~

Dòng log của BuildKit có thể được rút gọn hoặc cache hit nếu đã build trước đó. Với build mới, các bước `RUN` thực thi và in những thông báo này. Đừng suy từ việc thông báo không xuất hiện ở lần build sau rằng secret mount lỗi: **bước RUN có thể đã được cache và không chạy**.

Chạy image kết quả:

~~~bash
docker run --rm secret-mount-lab:1.0
~~~

Kết quả dự kiến:

~~~text
public-artifact-without-token
~~~

Lệnh trong CMD kiểm tra rằng `/run/secrets/lab_token` không còn tồn tại trong container runtime. File `/opt/lab/result.txt` chỉ chứa chuỗi công khai mà Dockerfile chủ động ghi ra.

### 5.3. Kiểm tra image config và history

~~~bash
docker image inspect secret-mount-lab:1.0 --format '{{json .Config.Env}}'
docker image history --no-trunc secret-mount-lab:1.0
~~~

Bạn có thể thấy chỉ thị Dockerfile, tên/ID mount và những thông tin về lệnh build; **không nên có giá trị token giả được đưa vào bằng cơ chế mount**. Không phải cứ `docker history` không hiển thị token là image chắc chắn sạch: công cụ build có thể đã sao chép secret vào một file hay artifact khó quan sát. Lab này chứng minh hành vi của **Dockerfile đang dùng**, không thể chứng minh cho mọi Dockerfile khác.

Với secret thật, không tìm cách “xác minh” bằng cách in nguyên giá trị token ra stdout. Hãy kiểm tra cấu hình, lệnh RUN, nội dung artifact được phát hành và cơ chế quét dữ liệu nhạy cảm theo chính sách, đồng thời thay token nếu phát hiện nghi vấn lộ lọt.

### 5.4. Thử tình huống quên cấp secret

Để kiểm tra `required=true`, buộc thực thi lại bước RUN thay vì cho builder dùng cache:

~~~bash
docker buildx build \
  --no-cache \
  --progress=plain \
  -t secret-mount-lab:no-secret \
  --load \
  .
~~~

Lần này **không truyền `--secret`**, nên bước RUN có `required=true` phải thất bại khi builder cố mount secret.

**Tại sao phải dùng `--no-cache`?** Nếu bước build cũ được reuse từ cache, BuildKit có thể không thực thi bước RUN và do đó không cần truy cập secret ở lần build đó. Kết quả build thành công nhờ cache **không chứng minh secret đã được truyền đúng hay token vẫn hợp lệ**. Điều này đặc biệt quan trọng với bước tải dependency private.

### 5.5. Dọn tài nguyên lab

~~~bash
docker image rm secret-mount-lab:1.0
~~~

Image tag `secret-mount-lab:no-secret` thường chưa được tạo vì build thiếu secret thất bại. Build cache có thể được BuildKit giữ lại; không chạy `docker system prune -a --volumes` trên máy chung chỉ để xóa thí nghiệm. Với file `.lab-secret` chứa token giả, có thể xóa sau lab; nếu vô tình dùng token thật, xử lý theo chính sách thu hồi/rotate secret, không chỉ xóa file.

## 6. Lab B — Cấp secret từ biến môi trường CI

Tái sử dụng Dockerfile trong Lab A (nó vẫn đọc mount `id=lab_token`). Trong CI/CD, credential thường được cung cấp bởi secret manager của runner mà không cần viết ra file trong build context.

Một ví dụ từ shell có biến môi trường:

~~~bash
export LAB_TOKEN='demo-only-from-ci-variable'
docker buildx build \
  --no-cache \
  --progress=plain \
  --secret id=lab_token,env=LAB_TOKEN \
  --tag secret-mount-lab:from-env \
  --load \
  .
unset LAB_TOKEN
docker run --rm secret-mount-lab:from-env
~~~

Kết quả ứng dụng vẫn chỉ là:

~~~text
public-artifact-without-token
~~~

`--secret id=lab_token,env=LAB_TOKEN` là **đầu vào Buildx**, không phải `ARG LAB_TOKEN` hay `ENV LAB_TOKEN` ghi vào image.

Trong hệ thống CI thực tế:

- Cấp credential ở **bước build đúng job** qua cơ chế secret store của CI, với quyền hạn tối thiểu.
- Dùng token có thời hạn ngắn và phạm vi chỉ đủ đọc gói/artifact cần thiết, không cấp quyền ghi/xóa nếu không bắt buộc.
- Không bật trace shell hoặc log nguyên environment. Tránh lưu thông tin xác thực trong command history hoặc biến môi trường không được bảo vệ.
- Kiểm tra build context và quyền truy cập builder, nhất là khi Buildx sử dụng **builder từ xa**; dữ liệu secret được cung cấp cho RUN cần nó ở builder ấy.
- Không cho untrusted pull request tùy ý sửa Dockerfile/script build rồi sử dụng credential production, vì mã độc có thể đọc secret tại bước RUN.

Sau khi thử:

~~~bash
docker image rm secret-mount-lab:from-env
~~~

## 7. Ví dụ ứng dụng thật: cấu hình pip để tải dependency private

Một tình huống phổ biến là `pip` cần truy cập Python package index nội bộ. Thay vì:

~~~dockerfile
# KHÔNG NÊN: URL chứa username/token có thể xuất hiện trong layer,
# history, log hoặc metadata.
ARG PRIVATE_INDEX_URL
RUN python -m pip install --index-url "$PRIVATE_INDEX_URL" -r requirements.txt
~~~

có thể cấp **file cấu hình pip** qua secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt ./requirements.txt

# /etc/pip.conf chỉ là file mount tạm của RUN.
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf,required=true \
    python -m pip install --no-cache-dir -r requirements.txt

COPY app.py ./app.py
USER 10001:10001
CMD ["python", "-u", "app.py"]
~~~

Ví dụ Buildx:

~~~bash
docker buildx build \
  --secret id=pip_conf,src=/secure/location/pip.conf \
  -t internal-api:1.0 \
  --load \
  .
~~~

Đường dẫn `/secure/location/pip.conf` là **đường dẫn tượng trưng**: phải thay bằng nơi chứa file thật được bảo vệ ngoài repository. File có thể chứa cấu hình truy cập index, bao gồm credential cần thiết. **Không đưa nội dung cấu hình thật vào tài liệu, Dockerfile hoặc Git.**

Cần kiểm tra thêm:

1. `requirements.txt` khai báo dependency/version/hashes phù hợp chính sách, tốt nhất quản lý bằng lockfile hoặc constraints có thể tái lập.
2. Địa chỉ index/package source có HTTPS và cấu hình xác thực đúng; tránh vô tình tải dependency từ nguồn không tin cậy qua cơ chế fallback/mix index.
3. Log của pip và proxy không ghi ra URL chứa credential. Cần xác minh chế độ log, masking/redaction của CI và chính sách mirror.
4. Các dependency đã cài vào image là **nội dung được chủ động phát hành**, còn file `pip.conf` chứa credential không nằm trong image layer do mount.
5. Nếu pip hoặc công cụ phụ ghi token vào cache/config file ngoài mount, phải sửa cấu hình hoặc dọn **trong cùng bước RUN**; secret mount không tự dọn bản sao mà ứng dụng tạo ra.

`--no-cache-dir` ở ví dụ giúp tránh để cache tải gói pip nằm trong layer. Nó **không tắt** Docker/BuildKit build cache. Nếu muốn tăng tốc tải gói ở các lần build mà vẫn giữ secret tách biệt, có thể kết hợp cache mount riêng cho **dữ liệu package an toàn**, nhưng phải đánh giá nguy cơ cache chứa URL/token hoặc artifact riêng tư và bảo đảm quyền cô lập.

### 7.1. Tách cache mount và secret mount

~~~dockerfile
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf,required=true \
    --mount=type=cache,id=project-pip-cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt
~~~

Ở bước này:

- **Secret mount**: cung cấp credential cho `pip` và không tự được commit vào layer.
- **Cache mount**: giữ artifact tải về có thể sử dụng lại, tùy thiết lập pip và garbage collection của builder.
- **Image layer**: giữ các dependency đã cài vào filesystem của image.

Nếu cache của trình quản lý gói có thể lưu URL xác thực, metadata nhạy cảm hoặc package private, không nên chia sẻ chung giữa các dự án/tenant không tin cậy. Cache mount không phải secret store. Cần cô lập cache ID/quyền và xác minh loại dữ liệu thực sự được cache.

## 8. Build secret khác với runtime secret và Docker volume

Một build secret chỉ được sử dụng **trong quá trình xây image**. Nếu ứng dụng chạy cần password của database, khóa API hoặc certificate để kết nối khi khởi động, **build secret không tự đi theo container**.

| Công cụ | Thời điểm có dữ liệu | Vai trò | Có nên dùng để giữ secret chạy ứng dụng? |
|---|---|---|---|
| BuildKit `RUN --mount=type=secret` | Trong **bước RUN của image build** | Xác thực để tải dependency/artifact hoặc thực hiện tác vụ build | **Không**: secret chỉ có trong build step |
| Docker `--build-arg` | Trong quá trình build theo ARG | Tham số cấu hình **không nhạy cảm**, có thể tác động cache/metadata | **Không** |
| Dockerfile `ENV` | Image config và tiến trình dùng image | Giá trị mặc định cấu hình **không nhạy cảm** | **Không** nếu secret cần bảo mật |
| Bind mount file ở lúc `docker run` | Khi container chạy | Cấp file từ host theo quyền được cấu hình | Có thể dùng nếu kiểm soát được file/host/quyền |
| Compose service-level `secrets` | Khi **service container chạy** | Gắn secret cho service, thường qua file trong `/run/secrets` | Có, trong phạm vi hỗ trợ và kiểm soát của môi trường |
| Named volume | Khi container chạy | Lưu dữ liệu bền vững qua các lần thay container | Không phải secret manager |
| SSH mount của BuildKit | Trong bước RUN yêu cầu SSH | Chuyển tiếp SSH agent/socket phù hợp | Dùng cho xác thực SSH **lúc build**, không thay runtime secret |

Một nguyên tắc quan trọng: **không bake secret runtime vào image để “deploy thuận tiện”**. Image nên là artifact có thể phân phối; secret runtime được cấp tại môi trường chạy bằng hệ thống quản lý bí mật hoặc mount phù hợp, kết hợp phân quyền, rotation và auditing.

### 8.1. Secret trong Compose lúc build khác lúc chạy

Compose có thể khai báo secret dùng cho build và secret dùng cho container runtime. Hai cơ chế này phải được cấu hình **ở đúng phạm vi**.

Ví dụ Compose **chỉ cấp secret cho bước build** (sử dụng Dockerfile Lab A và file `.lab-secret`):

~~~yaml
services:
  demo:
    build:
      context: .
      secrets:
        - lab_token
    image: secret-mount-lab:compose

secrets:
  lab_token:
    file: ./.lab-secret
~~~

Chạy:

~~~bash
docker compose config --quiet
docker compose build --no-cache demo
docker compose run --rm demo
~~~

`build.secrets` cấp secret theo yêu cầu `RUN --mount=type=secret,id=lab_token` khi builder thực thi lệnh. **Nó không tự cấp secret runtime** cho service `demo`. Vì thế khi chạy container từ image, kiểm tra mặc định của lab vẫn cho kết quả `public-artifact-without-token`.

Nếu mục tiêu là cấp secret **lúc chạy**, cần dùng **service-level `secrets`**, ví dụ một service khác:

~~~yaml
services:
  application:
    image: alpine:3.21
    command:
      - sh
      - -c
      - 'test -s /run/secrets/runtime_token && echo runtime-secret-available'
    secrets:
      - runtime_token

secrets:
  runtime_token:
    file: ./.runtime-secret
~~~

Đây là ví dụ **riêng**, không được ghép nguyên văn vào Compose của Lab A nếu chưa tạo file `.runtime-secret` và chưa cân nhắc việc đưa dữ liệu thật vào nguồn quản lý. Cơ chế triển khai của Compose standalone có thể dùng mount file trên host; đừng đồng nhất nó với hệ thống secret store được quản lý/encrypt của Swarm hoặc một nền tảng điều phối khác.

Với cả hai, cần kiểm tra môi trường hỗ trợ đúng phiên bản Compose/Buildx và quyền đọc nguồn secret. Tên top-level `secrets` có thể giống nhau, nhưng **`build.secrets` và `services.<name>.secrets` là hai pha khác nhau**.

## 9. BuildKit SSH mount: khi cần truy cập repository qua SSH

Một số bước build cần `git clone` repository private qua SSH. BuildKit có **SSH mount** dành riêng cho việc chuyển tiếp SSH agent/socket, khác với cấp file token thông thường.

Ví dụ cú pháp Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN apk add --no-cache git openssh-client

# Các bước xác thực host SSH và thiết lập known_hosts tin cậy
# phải được cung cấp theo chính sách, không bỏ qua host-key checking.
RUN --mount=type=ssh,required=true \
    git clone git@github.com:example-org/example-private-repo.git /src
~~~

Lệnh Buildx phía máy phát triển:

~~~bash
docker buildx build --ssh default -t ssh-example:lab --load .
~~~

Đây **chỉ là ví dụ cấu trúc**; repository trong lệnh không phải repository được xác nhận truy cập được. Máy gọi build phải có SSH agent/identity phù hợp; builder và Dockerfile phải tin cậy, mạng và cấu hình `known_hosts` phải đáp ứng chính sách. Không dùng `StrictHostKeyChecking=no` để “sửa nhanh” lỗi xác minh server.

So sánh:

- `--secret` + `type=secret`: cấp dữ liệu bí mật dưới dạng file hoặc env tạm cho RUN.
- `--ssh` + `type=ssh`: chuyển tiếp kết nối xác thực SSH (thường qua agent/socket), tránh copy private key vào image.

**Không giả định SSH mount tuyệt đối ngăn rò rỉ quyền truy cập**: mã độc chạy ở bước được cấp SSH agent vẫn có thể lợi dụng agent để xác thực theo quyền được mở trong thời gian đó. Hãy giới hạn nguồn, repo, host và quyền của CI; chỉ kích hoạt SSH mount cho bước thực sự cần nó.

## 10. Secret và cache: vì sao đổi token không bắt buộc chạy lại RUN?

BuildKit sử dụng cache cho các bước Dockerfile. **Giá trị secret không được đưa vào cache key của bước RUN theo cách một file input thông thường được hash**. Vì vậy, nếu mọi đầu vào khác của bước giữ nguyên, builder có thể **re-use kết quả từ lần build trước** dù secret bạn cấp đã thay đổi.

Điều này chủ đích để tránh đưa nội dung secret vào các thành phần xác định cache, nhưng tạo ra ba hệ quả:

1. **Thay token không tự bảo đảm bước dùng token được thực thi lại.**
2. Build cache hit **không chứng minh token hiện tại còn hiệu lực**; bước có thể không cần xác thực trong lần build đó.
3. Nếu nội dung artifact tải về thay đổi ở bên ngoài mà Dockerfile/lockfile không đổi, BuildKit **không tự biết** và có thể dùng kết quả cũ.

Khi cần chủ động chạy lại bước để kiểm tra credential hoặc cập nhật artifact:

~~~bash
docker buildx build \
  --no-cache \
  --secret id=lab_token,src=.lab-secret \
  -t secret-mount-lab:refreshed \
  --load \
  .
~~~

`--no-cache` là lựa chọn đơn giản cho thí nghiệm hoặc build cần ép thực thi, nhưng làm giảm hiệu suất toàn bộ build. Trong pipeline lớn có thể dùng **ARG không bí mật** để thay đổi input có kiểm soát của một bước:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG REFRESH_MARKER=default
RUN --mount=type=secret,id=lab_token,required=true \
    printf '%s\n' "$REFRESH_MARKER" >/dev/null \
    && test -s /run/secrets/lab_token \
    && echo "refreshed-public-build-step"
~~~

Ví dụ CLI:

~~~bash
docker buildx build \
  --build-arg REFRESH_MARKER=release-2026-11 \
  --secret id=lab_token,src=.lab-secret \
  -t secret-mount-lab:refresh \
  --load \
  .
~~~

`REFRESH_MARKER` là **giá trị không nhạy cảm**, chỉ phục vụ cache busting/đánh dấu phiên build; không được dùng token thật làm build arg. Thực tế nên ưu tiên **phiên bản dependency và checksum/digest artifact** làm đầu vào xác định kết quả, cùng quy trình định kỳ cập nhật và quét lỗ hổng. Không nên chỉ ép rebuild rồi để lệnh tự tải artifact “mới nhất” không có kiểm soát.

### 10.1. Export build cache và bí mật

Buildx có thể export cache ra registry hoặc backend CI. Giá trị của một secret mount **không được tự commit như một layer**, nhưng dữ liệu được công cụ build **ghi ra filesystem hoặc cache khác** có thể xuất hiện trong output/cached snapshot và được chia sẻ theo cơ chế cache.

Do đó:

- Không sao chép secret vào thư mục build output hoặc cache mount dài hạn.
- Không ghi token vào lệnh, log, artifacts, test reports hay file cấu hình được copy sang stage tiếp theo.
- Đặt quyền tin cậy phù hợp cho remote cache; không import/export cache từ nguồn không được phép.
- Quét artifact và theo dõi phiên bản dependency khi publish image; không mặc định secret mount thay thế các bước bảo vệ chuỗi cung ứng.

## 11. Kiểm tra an toàn trước khi phát hành image

Khi phát hành image có bước build cần xác thực, quy trình kiểm tra nên gồm:

| Kiểm tra | Câu hỏi cần trả lời |
|---|---|
| **Quyền cấp secret** | Ai có quyền đọc secret ở CI? Bước build nào nhận secret? Quyền token có tối thiểu không? |
| **Nguồn secret** | Secret đến từ file/secret store được bảo vệ, hay đã nằm trong Git/build context? |
| **Dockerfile** | Có lệnh `COPY .env`, `ARG`/`ENV` chứa credential, hoặc `RUN` in/ghi token không? |
| **Mount** | `RUN --mount=type=secret` có đúng `id`, `target`, `required` và UID/GID/mode không? |
| **Builder** | Buildx đang dùng builder local hay remote? Ai quản lý builder và đường truyền tới builder? |
| **Log & output** | Tool có log URL chứa token, in environment, bật shell trace hoặc tạo file tạm không? |
| **Filesystem artifact** | Image cuối có file cấu hình bí mật, thư mục cache chứa credential hoặc token bị copy không? |
| **Image metadata** | Các trường `Config.Env`, `History`, provenance/attestations chứa dữ liệu nào? |
| **Cache** | Cache layer/remote cache có chứa artifact phụ sinh ra từ secret không? |
| **Vận hành** | Container runtime có cần credential riêng qua secret manager/volume có kiểm soát không? |
| **Vòng đời secret** | Token có thời hạn, được rotate và bị thu hồi nếu nghi ngờ lộ không? |

Các lệnh quan sát image sau build:

~~~bash
docker image inspect YOUR_IMAGE:TAG --format '{{json .Config.Env}}'
docker image history --no-trunc YOUR_IMAGE:TAG
docker inspect YOUR_CONTAINER --format '{{json .Config.Env}}'
~~~

Thay tên image/container bằng đối tượng có thật. Kiểm tra metadata **không đủ để chứng minh sạch secrets**: secret có thể nằm trong layer, file ẩn, ứng dụng bundle hoặc artifact được publish riêng. Cần thêm kiểm tra nội dung image ở môi trường bảo mật phù hợp, scanner/kiểm soát chính sách và review mã build. Không in secret thật ra terminal để so sánh.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân hay gặp | Kiểm tra và khắc phục |
|---|---|---|
| Bước RUN báo thiếu `/run/secrets/...` | `--secret` không được cấp hoặc `id` không khớp | So sánh `id` trong CLI với `RUN --mount`; kiểm tra file nguồn và `required=true` |
| Build với secret sai vẫn thành công | Bước RUN được lấy từ build cache nên không đọc secret | Ép thực thi có kiểm soát bằng `--no-cache`; kiểm tra chứng thực thực tế |
| Cấu hình `--secret id=...,src=...` báo không thấy file | Đường dẫn `src` là đường dẫn phía máy gọi CLI, không phải đường dẫn trong container | Dùng path đúng, kiểm tra workdir/shell và quyền đọc file |
| Secret mount có nhưng `Permission denied` | RUN dùng user không phải root, mount owner/mode không phù hợp | Khai báo `uid`, `gid`, `mode` đúng quyền tối thiểu |
| Token lộ trong CI log dù dùng secret mount | Tool in URL/headers, script có `set -x` hoặc `cat` token | Tắt trace, kiểm soát output, sửa tool, thu hồi token đã lộ |
| File bí mật xuất hiện trong image | Dockerfile/script copy secret hoặc build context chứa file nhạy cảm | Kiểm tra Dockerfile/`.dockerignore`, làm sạch source; rotate secret nếu đã lộ |
| `RUN --mount=type=secret,env=...` bị lỗi cú pháp | Dockerfile frontend quá cũ hoặc cấu hình BuildKit không hỗ trợ | Dùng file mount qua `target` hoặc cập nhật frontend theo quy trình được phép |
| Đã đổi `--build-arg` nhưng secret vẫn lộ | Build arg không phải cơ chế secret | Chuyển sang `--secret`, rà soát history/cache/provenance và rotate token |
| Compose build không thấy secret | Đã khai báo ở service-level `secrets` thay vì `build.secrets` | Kiểm tra phần `build.secrets` và top-level `secrets`, dùng `docker compose config` |
| Container runtime không đọc được `/run/secrets/...` | Secret chỉ được cấp lúc build, không có service runtime secret | Cấp runtime secret riêng bằng Compose/secrets manager |
| Build trên CI chậm hoặc pull lại package dù có secret | Secret phục vụ xác thực, **không phải cache** | Cân nhắc BuildKit cache mounts/remote cache an toàn; xem log `CACHED` |
| Cấu hình pip riêng không được dùng | Sai đường dẫn `target` hoặc pip đọc config khác | Kiểm tra pip config path/version và mount không in giá trị credential |
| Buildx remote có hành vi khác máy local | Builder, network, quyền, cache và phiên bản khác nhau | `docker buildx ls`, `docker buildx inspect`, kiểm tra endpoint/driver có quyền |
| Lỗi xác minh host SSH khi dùng `type=ssh` | Thiếu known_hosts/agent hoặc host key không đúng | Xác minh fingerprint theo nguồn tin cậy; không tắt host-key checking |
| Image chứa token sau multi-stage build | Tool đã đưa token vào artifact, log/cache hoặc vô tình copy giữa stage | Review nội dung stage/copy, thu hồi secret, sửa quy trình build |

### 12.1. Quy trình điều tra theo thứ tự

1. **Xác định builder:** `docker buildx ls`, `docker buildx inspect`; kiểm tra BuildKit và Dockerfile syntax.
2. **Xác định nguồn secret:** file hay env ở phía CLI? Có đúng tên và quyền không?
3. **Kiểm tra điểm nhận:** `id`/`target`/`env`/`uid` trong `RUN --mount` có khớp không?
4. **Kiểm tra cache:** RUN có thực sự chạy hay đã hiện `CACHED`?
5. **Kiểm tra ứng dụng dùng secret:** có đọc đúng đường dẫn, không in giá trị, không cache credential không?
6. **Kiểm tra output:** image config, các file artifact và metadata có dữ liệu nhạy cảm không?
7. **Xác định nơi cần secret:** chỉ trong build, hay còn ở runtime? Hai pha cần hai cơ chế cấp dữ liệu tương ứng.
8. **Nếu phát hiện lộ:** dừng phát hành artifact, thu hồi/rotate credential, xử lý log/image/cache đã lộ theo quy trình ứng phó sự cố.

Đừng khắc phục lỗi mount bằng cách chuyển token sang `ARG` hoặc `COPY` chỉ để “build chạy được”; đó là chuyển lỗi cấu hình thành nguy cơ rò rỉ bí mật.

## 13. Bài tập tổng hợp và tiêu chí hoàn thành

**Tình huống:** một nhóm phát hành ứng dụng dùng dependency nội bộ. CI cần token read-only để tải package private, nhưng image sẽ được push lên registry để nhiều môi trường triển khai. Nhóm từng đưa token qua `ARG` rồi xóa file `/tmp/token` ở lệnh RUN sau. Gần đây họ đổi token nhưng build vẫn thành công dù quyền của token cũ đã hết. Hãy thiết kế lại Dockerfile, pipeline và phép kiểm chứng.

| Bước | Việc cần làm | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Chỉ ra rủi ro của `ARG`, `ENV`, `COPY` và xóa file ở layer sau | Vì sao final filesystem không chứa file chưa đủ chứng minh layer sạch? |
| 2 | Chuyển sang `RUN --mount=type=secret,id=...` | Secret được cung cấp vào bước nào, đường dẫn nào, trong bao lâu? |
| 3 | Cấp secret bằng file hoặc env của Buildx | `id` và `src`/`env` ở CLI khác `target`/`env` trong RUN ra sao? |
| 4 | Chạy Lab A có `required=true` và thử build không cấp secret với `--no-cache` | Vì sao cache hit có thể che việc thiếu credential? |
| 5 | Kiểm tra image bằng `docker run`, inspect và history | Tại sao không nên thấy token ở runtime, và các phép kiểm này có giới hạn gì? |
| 6 | Đưa ví dụ pip.conf private index vào secret mount | Làm sao tránh token trong log và package-manager cache? |
| 7 | Định nghĩa quyền CI và builder | Ai được sửa Dockerfile? Secret manager cấp token tới đâu? |
| 8 | Phân biệt Compose `build.secrets` với service `secrets` | Khi app cần token lúc chạy, có thể tái sử dụng build secret không? |
| 9 | Đề xuất quy trình cache/rebuild và bản vá dependency | Secret không ảnh hưởng cache key; làm sao chủ động cập nhật artifact an toàn? |
| 10 | Hoàn thiện checklist review khi publish image | Kiểm tra provenance, artifact, cache, log và quy trình thu hồi token như thế nào? |

**Tự đánh giá:**

- **Secret mount có tự ghi bí mật vào image layer không?** Không. Nội dung mount là tạm thời và không tự commit; nhưng lệnh RUN có thể cố ý hoặc vô tình sao chép/làm rò rỉ bí mật.
- **`docker buildx build --secret id=x,src=...` và `RUN --mount=type=secret,id=x` liên hệ thế nào?** CLI cấp dữ liệu theo ID; Dockerfile yêu cầu mount có cùng ID ở bước RUN.
- **Tại sao phải đặt `required=true`?** Để bước bắt buộc xác thực báo lỗi rõ khi secret vắng mặt và bước đó được thực thi.
- **Đổi token có làm BuildKit tự invalid cache không?** Không nhất thiết. Nội dung secret không được dùng làm cache key như một file input bình thường.
- **Có thể dùng ARG thay secret mount nếu ARG chỉ tồn tại trong một stage không?** Không nên: ARG không được thiết kế để giữ credential và có nguy cơ lộ trong metadata, history hoặc output.
- **`.dockerignore` có thay thế secret mount không?** Không. Nó chỉ loại file khỏi build context; không cấp secret cho bước RUN và không xóa dữ liệu đã commit vào Git.
- **Cache mount và secret mount có giống nhau không?** Không. Cache mount lưu dữ liệu tái sử dụng, còn secret mount cấp thông tin nhạy cảm tạm thời.
- **Secret lúc build có tự có trong container khi chạy không?** Không. Nếu cần tại runtime, cấp bằng cơ chế runtime secrets riêng.
- **Dùng secret mount có đủ an toàn khi Dockerfile lấy từ pull request không tin cậy không?** Không. Bước RUN có quyền đọc secret có thể cố ý gửi nó ra mạng hoặc ghi vào output.
- **Phải làm gì nếu token đã xuất hiện trong image hoặc log?** Coi đó là sự cố: thu hồi/rotate token, giới hạn/phong tỏa artifact và làm sạch các bản sao theo chính sách.

Khi hiểu **nguồn bí mật ở CLI/CI, mount tạm trong RUN, giới hạn của build cache và vòng đời artifact phát hành**, bạn có thể xây dựng Dockerfile xác thực được mà không mặc nhiên đưa credential vào image. Kết hợp BuildKit secret/SSH mounts, kiểm soát builder, bảo mật dependency, Buildx và Docker Compose đúng phạm vi sẽ giúp quy trình build vừa hiệu quả, vừa có thể kiểm chứng và an toàn hơn cho chuỗi cung ứng phần mềm.
