# Đẩy và tải image bằng docker push, docker pull

Khi một ứng dụng đã được đóng gói bằng Dockerfile và BuildKit, image mới chỉ tồn tại trong **image store của Docker Engine hoặc builder** nơi bạn xây dựng. Để máy khác, máy chủ triển khai hoặc hệ thống CI/CD sử dụng đúng image đó, cần đưa image đến một **container registry** rồi tải về ở môi trường đích. Hai lệnh cơ bản của quy trình là **`docker push`** và **`docker pull`**.

Bài học thuộc chương **Registry** của module Docker về kiến trúc Docker Engine, image và layer, Dockerfile, BuildKit, Compose, triển khai và bảo mật chuỗi cung ứng. Bạn sẽ hiểu cách đặt tên image theo registry/repository/tag, xây dựng và đẩy image, tải image về một môi trường khác, phân biệt tag với digest, kiểm chứng artifact đã triển khai, xử lý xác thực/TLS và tránh những thao tác có thể làm mất dữ liệu hoặc phát hành nhầm phiên bản.

## 1. Registry nằm ở đâu trong vòng đời Docker image?

**Image** là artifact gồm cấu hình và các filesystem layer để khởi tạo container. **Registry** là dịch vụ lưu trữ và phân phối những artifact image đó theo tên repository và tham chiếu tag/digest.

Một vòng đời thường gặp:

~~~mermaid
flowchart LR
    SRC["Mã nguồn + Dockerfile"] --> BUILD["BuildKit / docker build"]
    BUILD --> LOCAL["Image có trong image store<br/>của Engine/builder"]
    LOCAL --> TAG["docker tag<br/>gắn tên repository đích"]
    TAG --> PUSH["docker push"]
    PUSH --> REG["Container registry<br/>manifest + config + layers"]
    REG --> PULL["docker pull"]
    PULL --> HOST["Image trên Engine đích"]
    HOST --> RUN["docker run / Compose<br/>tạo container"]
~~~

**`docker push` không chạy container**, cũng không tự triển khai ứng dụng. Nó đưa dữ liệu image có thể phân phối lên registry. **`docker pull` không chạy ứng dụng**; nó lấy image về image store của Engine mà lệnh Docker hiện đang kết nối. Bước `docker run` hoặc `docker compose up` mới tạo container từ image.

### 1.1. Phân biệt bốn khái niệm

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Registry** | `docker.io`, `registry.example.com:5000` | Máy chủ/dịch vụ nhận và phân phối image |
| **Namespace / repository** | `team/order-api` | Đường dẫn/tên nhóm artifact bên trong registry |
| **Tag** | `1.4.0`, `staging`, `latest` | Tên tham chiếu thuận tiện, có thể được gán lại |
| **Digest** | `sha256:...` | Tham chiếu dựa trên nội dung của manifest/index, dùng để xác định artifact bất biến theo digest |

Một tên image đầy đủ thường có dạng:

~~~text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
~~~

Hoặc tham chiếu bằng digest:

~~~text
REGISTRY_HOST/NAMESPACE/REPOSITORY@sha256:<manifest-or-index-digest>
~~~

Dấu `<...>` trong ví dụ là placeholder, **không phải chuỗi digest thật**. Với Docker Hub, tên không có registry host thường được hiểu là repository trên **Docker Hub**, ví dụ `nginx:alpine` tương ứng với namespace chính thức `docker.io/library/nginx:alpine`. Với repository của cá nhân, thường dùng dạng `tendangnhap/ten-image:tag`.

**Cần nhớ:** phần trước dấu `/` đầu tiên **không nhất thiết là registry host**. Docker dùng quy tắc phân giải tên: thành phần đầu mang dấu chấm hoặc dấu hai chấm, hoặc là `localhost`, thường được hiểu là hostname registry; nếu không, Docker sẽ dùng registry mặc định.

### 1.2. Image ID, tag và digest không đồng nghĩa

- **Image ID**: nhận diện image config theo nội dung ở image store cục bộ.
- **Tag**: tên có thể thay đổi đích trỏ. `order-api:latest` hôm nay và tuần sau có thể là hai image khác.
- **Repository digest (RepoDigest)**: tham chiếu có tên repository kèm digest do registry cung cấp, thường có dạng `repository@sha256:...`.
- **Manifest/index digest**: nhận diện manifest cụ thể hoặc image index đa nền tảng; không nhất thiết trùng Image ID.

Sau khi build, cùng một image có thể được gắn nhiều tag mà **không nhân đôi mọi image layer**. Khi push, registry lưu blob và manifest liên quan; khi pull, Engine chọn artifact tương ứng với tham chiếu và nền tảng.

## 2. Cách hiểu luồng `docker push` và `docker pull`

Ở cấp độ logic, một image phân phối qua registry gồm:

1. **Manifest hoặc image index**: mô tả image theo nền tảng và tham chiếu tới config/layer blob.
2. **Image config**: metadata như command, entrypoint, environment, kiến trúc và thông tin layer.
3. **Layer blobs**: nội dung thay đổi filesystem; dữ liệu trên registry có thể được nén.
4. **Các artifact liên quan** khi được xuất bản: ví dụ metadata provenance, chữ ký hoặc SBOM theo công cụ và quy trình phát hành.

~~~mermaid
sequenceDiagram
    participant CLI as Docker CLI
    participant E as Docker Engine
    participant R as Registry
    CLI->>E: docker push registry/team/app:1.0
    E->>R: Kiểm tra quyền và blob/manifest
    E->>R: Upload blob còn thiếu
    E->>R: Đăng manifest, gắn tag
    R-->>E: Trả digest/trạng thái
    E-->>CLI: Hiển thị kết quả push
    CLI->>E: docker pull registry/team/app:1.0
    E->>R: Lấy manifest/index của tag
    R-->>E: Manifest và các digest
    E->>R: Download blob chưa có
    R-->>E: Blob tương ứng
    E-->>CLI: Image sẵn sàng trên Engine đích
~~~

Đây là sơ đồ khái niệm; thực tế có nhiều yêu cầu mạng, kiểm tra digest, đàm phán xác thực, tải song song và cơ chế lưu trữ khác nhau tùy Engine/registry.

### 2.1. Push có đẩy mọi thứ trong máy phát triển không?

**Không.** Những gì `docker push` phân phối là artifact image tương ứng với repository/tag hoặc đối tượng mà lệnh chọn. Nó **không tự đẩy**:

- Container đang chạy hoặc đã dừng.
- **Writable layer** phát sinh trong một container sau `docker run`.
- Named volume, bind mount, database và file lưu trữ ứng dụng trong volume.
- Secret runtime, biến môi trường được cấp riêng lúc chạy, hay file cấu hình nằm ngoài image.
- Build cache của mọi builder (trừ khi dùng một cơ chế cache export chuyên biệt, độc lập với lệnh push image thông thường).

Ví dụ một container ghi `/data/app.db` vào **named volume**: push image của ứng dụng **không chứa database ấy**. Muốn di chuyển dữ liệu phải có phương án backup/migration riêng.

### 2.2. Vì sao push lần sau có thể nhanh hơn?

Image layer được xác định theo nội dung/digest. Nếu registry đã có blob phù hợp, quá trình push có thể **tái sử dụng blob sẵn có** thay vì upload lại toàn bộ byte. Tương tự, khi pull nhiều image cùng chung lớp nền, Engine có thể tránh tải trùng những nội dung đã tồn tại.

Vì vậy, thông báo kiểu `Layer already exists` thường là hành vi bình thường. Nó **không đồng nghĩa push thất bại**. Kết quả thành công phải được xác nhận bằng trạng thái lệnh, tag/digest trả về và khả năng truy xuất từ registry.

Số byte truyền qua mạng **không nhất thiết bằng** cột `SIZE` của `docker image ls`: layer trên registry có thể nén; Engine còn có dữ liệu đã tải từ lần trước và backend lưu trữ có cơ chế riêng.

## 3. Các lệnh cốt lõi và thứ tự thực hiện

Một quy trình phát hành cơ bản:

~~~text
docker build  ->  docker tag  ->  docker login  ->  docker push
                                            |
                                     Registry từ xa
                                            |
                                     docker pull
                                            |
                                docker run / compose up
~~~

Cú pháp:

~~~bash
docker build -t local-app:1.0 .
docker tag local-app:1.0 REGISTRY/NAMESPACE/app:1.0
docker push REGISTRY/NAMESPACE/app:1.0

# Trên Engine đích hoặc Docker context khác:
docker pull REGISTRY/NAMESPACE/app:1.0
docker run --rm REGISTRY/NAMESPACE/app:1.0
~~~

Đây là **mẫu mô tả**: `REGISTRY` và `NAMESPACE` phải được thay bằng địa chỉ/tên thực và bạn cần quyền đẩy image. Trong phần thực hành sau, ta sẽ dùng lệnh thật với registry local hoặc Docker Hub.

### 3.1. `docker tag` làm gì?

~~~bash
docker tag local-app:1.0 registry.example.com/team/app:1.0
~~~

Lệnh tạo thêm **một tên tham chiếu** cho cùng image cục bộ. Nó không tự kết nối tới registry và không upload dữ liệu. Khi bạn chạy `docker push registry.example.com/team/app:1.0`, Engine tìm image theo **tên đích** và tải nội dung của nó lên registry đó.

Không dùng `docker push local-app:1.0` rồi hy vọng Docker tự suy ra repository trên registry nội bộ. Nếu không có registry host, cách phân giải mặc định có thể trỏ tới Docker Hub; nếu không có namespace/permission phù hợp, push thất bại hoặc gửi tới nơi không mong muốn.

### 3.2. `docker login` dùng khi nào?

Registry private hoặc repository mà bạn cần **push** thường yêu cầu xác thực. Một repository public có thể cho phép pull không đăng nhập, tùy chính sách registry và giới hạn truy cập.

Docker Hub, ví dụ đăng nhập bằng tên người dùng:

~~~bash
docker login --username YOUR_DOCKERHUB_USER
~~~

CLI có thể yêu cầu password hoặc **personal access token (PAT)** theo chính sách dịch vụ. Không đặt mật khẩu trực tiếp vào tham số `--password` vì có thể lộ trong lịch sử lệnh hoặc process list. Khi login không chỉ định username, Docker Hub có thể dùng luồng đăng nhập tương tác qua thiết bị/trình duyệt tùy phiên bản CLI.

Với registry công ty:

~~~bash
docker login registry.example.com
~~~

**Ghi đúng host (và port nếu cần)**, không thêm tên repository vào đối số login. Docker CLI có thể lưu credential trong credential helper của hệ điều hành; nếu không có helper, thông tin xác thực có thể nằm dưới dạng không được mã hóa thực sự trong cấu hình Docker CLI. Cần bảo vệ máy, thư mục cấu hình Docker và quyền của CI runner.

Đối với automation, nếu môi trường hỗ trợ token trong biến bí mật:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

Đây là cú pháp cho Bash/WSL/macOS; biến `REGISTRY_TOKEN` phải được hệ thống CI/secret manager cấp an toàn. Không bật shell tracing `set -x` khi xử lý token, không in token ra log và chỉ cấp quyền push/pull thật sự cần.

### 3.3. `docker pull` và việc cập nhật image cục bộ

~~~bash
docker pull nginx:alpine
docker image ls nginx
~~~

Lệnh pull yêu cầu Engine lấy image của tag đó từ registry theo nền tảng phù hợp. Nếu nội dung đã có, Engine có thể tái sử dụng layer và chỉ cập nhật metadata/tag cần thiết.

**Pull không đổi image của container đã tạo.** Container cũ giữ image ID và cấu hình khi được tạo; `docker restart` không tự chuyển nó sang image mới vừa pull. Với Compose, quy trình triển khai cần pull image mới rồi **tái tạo** container khi phù hợp.

## 4. Thực hành A — Push/pull với registry chạy trên localhost

Lab đầu tiên không cần tạo tài khoản trên registry công cộng. Bạn sẽ chạy **một registry riêng trong container**, build một image Alpine nhỏ, tag theo tên registry local, push, pull và chạy image đã tải.

**Điều kiện:** Docker Engine chạy Linux containers, cổng TCP 5000 trên máy chưa được sử dụng, có kết nối tải image nền lần đầu nếu chúng chưa được cache. Các tên tài nguyên bắt đầu bằng `registry-pushpull-lab` được dành cho bài này; hãy đổi tên nếu máy đang có đối tượng trùng.

**Giới hạn bảo mật:** registry này phục vụ **lab trên loopback** và có thể dùng HTTP không xác thực. Không mở nó ra mạng nội bộ/Internet hoặc đưa vào production. Với registry thật, dùng HTTPS hợp lệ, xác thực và phân quyền.

### 4.1. Khởi chạy registry local

~~~bash
docker run -d --rm \
  --name registry-pushpull-lab \
  -p 127.0.0.1:5000:5000 \
  registry:2
~~~

Lệnh tạo container registry và publish cổng **chỉ trên địa chỉ loopback của host**. `--rm` yêu cầu Docker tự xóa container khi dừng, phù hợp với thí nghiệm dữ liệu tạm. Không lưu artifact quan trọng trong registry lab này.

Kiểm tra:

~~~bash
docker ps --filter name=registry-pushpull-lab
docker logs --tail 20 registry-pushpull-lab
~~~

Một registry local không nhất thiết có giao diện web. Nếu có `curl`, endpoint API đơn giản có thể kiểm tra bằng:

~~~bash
curl http://127.0.0.1:5000/v2/
~~~

Với registry không yêu cầu xác thực, endpoint này thường trả phản hồi thành công (có thể là `{}`). Trên PowerShell, dùng `curl.exe` nếu cần tránh alias.

Nếu Engine không chấp nhận kết nối HTTP tới `localhost:5000`, kiểm tra cấu hình registry và môi trường Docker trước khi tiếp tục. Nhiều cài đặt Docker xử lý địa chỉ loopback như ngoại lệ phát triển; **không cấu hình cho phép HTTP insecure registry với host production rộng rãi** chỉ để lab hoạt động.

### 4.2. Tạo Dockerfile và build image

Tạo một thư mục mới `registry-pushpull-demo`, trong đó có `Dockerfile`:

~~~dockerfile
FROM alpine:3.21
LABEL org.opencontainers.image.title="registry-pushpull-demo"
LABEL org.opencontainers.image.description="Lab push and pull"
CMD ["sh", "-c", "echo registry-lab-version=1"]
~~~

Trong thư mục đó, chạy:

~~~bash
docker build -t registry-pushpull-demo:1.0 .
docker image ls registry-pushpull-demo
docker image inspect registry-pushpull-demo:1.0 --format 'id={{.Id}}'
~~~

Lúc này image nằm ở image store cục bộ. Nó **chưa có tên đầy đủ của registry đích**, nên ta cần tag trước khi push.

### 4.3. Gắn tên registry và push

~~~bash
docker tag registry-pushpull-demo:1.0 \
  localhost:5000/learning/registry-pushpull-demo:1.0

docker image ls registry-pushpull-demo
docker image ls localhost:5000/learning/registry-pushpull-demo
~~~

Sau khi tag, bạn có **hai tên cục bộ** trỏ cùng một image ID. Không phải hai bản sao filesystem đầy đủ.

Push lên registry local:

~~~bash
docker push localhost:5000/learning/registry-pushpull-demo:1.0
~~~

Các thông báo thường cho thấy lớp nào được push, lớp nào đã tồn tại và một **digest** của artifact sau khi push. Ghi lại kết quả push nhưng không nhầm digest được báo với Image ID. Nếu lệnh lỗi, kiểm tra registry container còn chạy và cổng 5000 đã sẵn sàng.

Có thể push cùng tag **một lần nữa** để quan sát dữ liệu layer đã có được tái sử dụng:

~~~bash
docker push localhost:5000/learning/registry-pushpull-demo:1.0
~~~

Registry có thể không cần nhận lại blob đã lưu, dù metadata/manifest vẫn được trao đổi. Thời gian hoàn thành còn phụ thuộc môi trường; không dùng tốc độ lab để dự đoán hiệu năng production.

### 4.4. Pull image và xác minh kết quả

Trước tiên pull ngay trên cùng Engine:

~~~bash
docker pull localhost:5000/learning/registry-pushpull-demo:1.0
docker image inspect localhost:5000/learning/registry-pushpull-demo:1.0 \
  --format 'id={{.Id}} repodigests={{json .RepoDigests}}'
~~~

Khi image đã có cục bộ, pull có thể báo đã có nội dung và **không tải lại mọi layer**. Để minh họa một lần pull sau khi bỏ alias cục bộ của lab, bạn có thể xóa **hai tên image do chính lab tạo** trước khi pull. Chỉ làm khi không có container hoặc dự án khác đang dùng chúng:

~~~bash
docker image rm \
  registry-pushpull-demo:1.0 \
  localhost:5000/learning/registry-pushpull-demo:1.0

docker pull localhost:5000/learning/registry-pushpull-demo:1.0
~~~

Ngay cả sau khi bỏ tag, **build cache hoặc image store có thể còn giữ một số blob**; vì vậy lần pull tiếp theo không nhất thiết tải lại toàn bộ byte. Nếu muốn kiểm chứng trong môi trường hoàn toàn độc lập, cần một Docker Engine/context thứ hai hoặc máy sạch, không nên chạy lệnh prune phá dữ liệu trên host chung.

Cuối cùng chạy image đã tải:

~~~bash
docker run --rm localhost:5000/learning/registry-pushpull-demo:1.0
~~~

Kết quả dự kiến:

~~~text
registry-lab-version=1
~~~

Điều đó cho thấy Docker Engine có thể tạo container từ artifact mang tên registry. Đây là smoke test, không phải bằng chứng đầy đủ về bảo mật hoặc khả năng tái lập của build.

### 4.5. Dọn tài nguyên đúng phạm vi

Khi chắc chắn không cần dữ liệu demo:

~~~bash
docker image rm localhost:5000/learning/registry-pushpull-demo:1.0
docker stop registry-pushpull-lab
~~~

Vì registry container chạy với `--rm`, nó được xóa sau khi stop; dữ liệu lưu trữ tạm/anonymous volume theo vòng đời container lab cũng có thể được dọn. **Không dùng registry này để lưu image quan trọng.** Nếu cần registry bền vững, phải dùng storage backend/volume riêng có backup và chính sách bảo mật phù hợp.

Đừng chạy `docker system prune -a --volumes` chỉ để dọn lab: nó có phạm vi rộng và có thể ảnh hưởng các dự án khác.

## 5. Thực hành B — Push image lên Docker Hub

Lab registry local giúp thấy cơ chế. Để phát hành cho đồng nghiệp ở máy khác, bạn có thể sử dụng Docker Hub hoặc registry do tổ chức quản lý.

**Cần chuẩn bị:** một tài khoản Docker Hub bạn có quyền sử dụng, namespace phù hợp, repository `registry-pushpull-demo` trong namespace ấy nếu dịch vụ yêu cầu tạo trước, và quyền **push**. Chọn chế độ **public/private** có chủ đích, không mặc định artifact được phép công khai.

### 5.1. Đăng nhập và build

Trong shell Bash/WSL/macOS, đặt biến username:

~~~bash
export DOCKERHUB_USER=YOUR_DOCKERHUB_USER
docker login --username "$DOCKERHUB_USER"
docker build -t registry-pushpull-demo:1.0 .
~~~

Thay `YOUR_DOCKERHUB_USER` bằng tài khoản thực mà bạn sở hữu. Sau lệnh `docker login`, CLI sẽ yêu cầu xác thực phù hợp; không viết mật khẩu/PAT trong Dockerfile hoặc lệnh `docker build`. Trong PowerShell, có thể nhập trực tiếp username vào các lệnh `docker login`, `docker tag`, `docker push`.

### 5.2. Tag và push

~~~bash
docker tag registry-pushpull-demo:1.0 \
  "$DOCKERHUB_USER/registry-pushpull-demo:1.0"

docker push "$DOCKERHUB_USER/registry-pushpull-demo:1.0"
~~~

Vì tên không chỉ định registry host, Docker hiểu đây là repository thuộc Docker Hub. Nếu push thất bại với `denied` hoặc `unauthorized`, kiểm tra **quyền của namespace/repository**, trạng thái đăng nhập và chính sách token trước khi thử lại.

Không cần chạy `docker logout` sau mỗi lần push trên máy phát triển nếu bạn còn công việc liên quan; nhưng với CI runner dùng một lần hoặc máy dùng chung, cần áp dụng chính sách quản lý/thu hồi credential và phiên đăng nhập của tổ chức.

### 5.3. Pull từ máy khác

Trên Docker Engine khác hoặc máy khác có quyền truy cập repository:

~~~bash
docker pull YOUR_DOCKERHUB_USER/registry-pushpull-demo:1.0
docker run --rm YOUR_DOCKERHUB_USER/registry-pushpull-demo:1.0
~~~

Với image private, máy đích phải xác thực bằng tài khoản/token có **quyền pull**. Không cần quyền push để chỉ tải image.

Một quy trình release đầy đủ nên **ghi lại digest** của image đã push, dùng tên artifact có version rõ và triển khai từ artifact đã xác minh thay vì chỉ trông vào tag có thể đổi.

## 6. Tag thay đổi được; digest dùng để ghim artifact

Một tag như `api:1.4` hoặc `api:latest` chỉ là tham chiếu theo tên. Người có quyền push có thể đẩy artifact mới vào cùng tag. Do đó:

~~~bash
docker pull example/team/api:latest
~~~

lấy **nội dung mà registry đang gắn với tag tại thời điểm pull**, không bảo đảm đó là đúng image mà bạn đã kiểm tra hôm trước.

### 6.1. Tham chiếu bằng digest

Có thể dùng tham chiếu:

~~~text
registry.example.com/team/api@sha256:<ACTUAL_DIGEST>
~~~

Ví dụ khi đã có digest thật được xác minh:

~~~bash
docker pull registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Lệnh trên **chỉ là mẫu cú pháp**: thay phần sau `sha256:` bằng digest hex thật từ registry/pipeline. Tham chiếu digest yêu cầu registry cung cấp đối tượng tương ứng; nó không có nghĩa artifact được tin cậy về nguồn gốc chỉ vì có hash.

So sánh:

| Tiêu chí | Tag | Digest |
|---|---|---|
| Ví dụ | `team/api:1.4.0` | `team/api@sha256:...` |
| Dễ đọc, dễ quảng bá phiên bản | Có | Cần metadata release để diễn giải |
| Có thể bị gán lại sang artifact khác | **Có**, trừ khi registry có chính sách bảo vệ tag | Digest đã tính từ nội dung không đổi theo cùng đối tượng |
| Giúp triển khai chính xác artifact đã xác minh | Chỉ khi quy trình bảo vệ tag đủ chặt | Tốt hơn khi pin đúng digest |
| Tự chứng minh tác giả/image an toàn | Không | **Không**; vẫn cần trust/signature/scanning/policy |

**Digest có thể là digest của image index đa nền tảng hoặc của một platform manifest cụ thể.** Khi báo cáo/triển khai, cần ghi rõ đã pin đối tượng nào và kiến trúc nào.

### 6.2. Xem digest ở đâu?

~~~bash
docker image ls --digests
docker image inspect YOUR_IMAGE:TAG --format '{{json .RepoDigests}}'
docker buildx imagetools inspect YOUR_REGISTRY/YOUR_REPOSITORY:TAG
~~~

Thay placeholder bằng image thực tế. `RepoDigests` có thể trống nếu image mới chỉ build cục bộ, chưa có mối liên hệ với một registry reference; lệnh `imagetools inspect` cần truy cập registry và quyền phù hợp.

Kết quả `docker push` thường in digest của đối tượng đã đẩy. Sau khi push, pipeline có thể tra metadata trên registry, ghi digest trong release manifest hoặc hệ thống triển khai. Không tự tạo digest giả từ tên tag.

### 6.3. Tại sao “pull rồi restart” chưa phải triển khai bản mới?

Giả sử service đang chạy container tạo từ `team/api:1.0`. Khi registry đổi tag đó sang image khác và bạn chạy `docker pull team/api:1.0`, image store có thể cập nhật tham chiếu cục bộ. **Container đang chạy vẫn dùng image ID của nó khi được tạo.**

Cần thực hiện quy trình thay thế container theo thứ tự có kiểm soát, có healthcheck, rollback và lưu dữ liệu trong volume/service bền vững. Với Compose:

~~~bash
docker compose pull
docker compose up -d
docker compose ps
~~~

Compose sẽ đối chiếu image/config để tạo lại container khi cần; kiểm tra thực tế bằng `docker compose ps`, image ID và healthcheck. `docker compose restart` **không tự tạo lại container** để dùng image mới.

Không cố tình phát hành nhiều image khác nhau dưới cùng tag mơ hồ như `latest` rồi dựa vào restart để “cập nhật tự động”.

## 7. Multi-platform image khi push/pull

Một image có thể cung cấp nhiều biến thể theo **OS/architecture** như `linux/amd64` và `linux/arm64`. Registry thường phân phối cấu trúc **image index/manifest list**, từ đó Docker chọn manifest phù hợp với nền tảng khi pull.

~~~mermaid
flowchart TD
    REF["team/app:1.0"] --> INDEX["Image index / manifest list"]
    INDEX --> AMD["Manifest linux/amd64<br/>config + layer blobs"]
    INDEX --> ARM["Manifest linux/arm64<br/>config + layer blobs"]
    AMD --> A["Docker Engine trên máy amd64"]
    ARM --> B["Docker Engine trên máy arm64"]
~~~

Cùng một tag có thể dẫn tới **các image ID/layer khác nhau trên hai kiến trúc**, dù về mặt release chúng cùng một version ứng dụng.

Kiểm tra:

~~~bash
docker buildx imagetools inspect nginx:alpine
~~~

Đây là lệnh đọc metadata từ registry, không chạy container. Nếu registry/image yêu cầu đăng nhập, phải xác thực trước.

Khi cần **build và push image đa kiến trúc**, có thể dùng Buildx với builder hỗ trợ những platform tương ứng:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t YOUR_DOCKERHUB_USER/your-app:1.0 \
  --push \
  .
~~~

Đây là **mẫu cho dự án đã cấu hình multi-platform**, không bảo đảm mọi Dockerfile chạy trên cả hai kiến trúc. Hệ thống cần builder, emulator hoặc node native phù hợp, image nền có variant tương ứng và dependency/native binary tương thích.

Phân biệt:

- `docker buildx build --push` có thể xuất/push artifact trực tiếp từ Buildx builder tới registry; không bắt buộc đi qua image store cục bộ của Engine theo cách `docker build` thông thường.
- `docker buildx build --load` thường dùng để nạp kết quả single-platform vào image store cục bộ trong những driver hỗ trợ.
- `docker push` đẩy image/reference mà Engine/image store cục bộ có thể truy cập; **không được mặc định nó sẽ tạo một image index multi-platform chỉ vì Dockerfile có thể build đa nền tảng**.
- `docker pull --platform linux/arm64 ...` yêu cầu biến thể arm64 nếu registry có; pull thành công **không bảo đảm máy hiện tại có thể thực thi binary arm64** nếu thiếu CPU/emulation tương ứng.

## 8. Bảo mật khi đẩy và tải image

### 8.1. Chỉ push artifact đã qua kiểm tra

Đừng xem registry là kho trung tính cho mọi thứ vừa build. Một image có thể chứa:

- Credential do `ARG`/`ENV` hoặc `COPY .env` đưa vào image.
- Binary/dependency có lỗ hổng hoặc không rõ nguồn.
- Mã độc bị chèn vào base image, build script hoặc package.
- File tạm/log hoặc dữ liệu cá nhân đã copy nhầm qua build context.
- Trường cấu hình runtime không phù hợp, ví dụ dùng root hoặc mở service không cần thiết.

Quy trình phát hành cần xác minh Dockerfile, base image/dependency, SBOM hoặc báo cáo kiểm tra tương ứng, các kết quả test và nguyên tắc **không đưa secret vào image**. Với BuildKit, dùng secret mount cho bí mật lúc build; với container chạy, dùng runtime secret thích hợp. Push image **không chuyển theo** secret mount tạm từ build.

### 8.2. Giao tiếp và quyền truy cập registry

Với registry thực tế:

1. Dùng **HTTPS/TLS hợp lệ** và xác minh certificate/trust store.
2. Cấp token theo **quyền tối thiểu**: CI release có quyền push đúng repository; node production chỉ cần pull.
3. Chọn public/private phù hợp, cấm publish ngẫu nhiên image nội bộ ra registry công cộng.
4. Quản lý credential bằng helper hoặc secret store; dùng token ngắn hạn/rotate khi có thể.
5. Kiểm soát ai có thể sửa tag hoặc xóa artifact; dùng tag bất biến/retention nếu registry hỗ trợ.
6. Lưu digest và liên kết image với commit/build/test, chú ý cả image platform.
7. Kiểm tra chữ ký, provenance và chính sách nguồn đáng tin khi tổ chức yêu cầu; **docker pull tự nó không đồng nghĩa đã kiểm chứng chữ ký của tác giả**.

**Registry local ở mục 4 là ngoại lệ dùng cho học tập trên loopback**, không phải mẫu cấu hình triển khai Internet. Không tắt kiểm tra TLS hoặc thêm wildcard insecure registries chỉ để xử lý một certificate lỗi.

### 8.3. Push/pull trong CI/CD

Một pipeline đơn giản có thể:

~~~text
Source commit
    -> Test / dependency scan
    -> Build image
    -> Tag theo version/commit
    -> Authenticate registry bằng secret manager
    -> Push image
    -> Ghi lại digest + metadata release
    -> Deploy bằng digest hoặc tag được bảo vệ
    -> Healthcheck, quan sát, rollback nếu lỗi
~~~

Khi chạy song song nhiều job:

- **Không dùng cùng một tag mutable mà không có quy tắc khóa/phát hành** vì hai job có thể ghi đè tag theo thứ tự không mong đợi.
- Hạn chế quyền push ở branch phát hành; không cấp token registry production cho build script của pull request không tin cậy.
- Giữ image của các release cần rollback theo retention có chủ đích.
- Phân biệt thành công của lệnh `docker push` với việc rollout thật sự: registry có image **không có nghĩa** service đích đã dùng đúng digest.

## 9. Các lỗi thường gặp khi `docker push` và `docker pull`

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| `An image does not exist locally with the tag ...` khi push | Chưa tag image theo repository đích hoặc tag sai | `docker image ls`, `docker tag SOURCE DEST` rồi push `DEST` |
| `requested access to the resource is denied` | Không có quyền push, sai namespace hoặc repository không tồn tại theo chính sách | Kiểm tra username, project/repo, token scope và quyền trên registry |
| `unauthorized: authentication required` | Chưa login, credential hết hạn/sai hoặc registry đòi quyền pull | `docker login REGISTRY`, xem đúng host/port và scope |
| `repository does not exist` / `manifest unknown` | Sai tên repository/tag/digest, image chưa push hoặc đã xóa | Kiểm tra chính xác tên và danh sách artifact ở registry |
| `server gave HTTP response to HTTPS client` | Registry dùng HTTP nhưng Docker thử TLS | Với lab local dùng loopback/cấu hình phù hợp; production thiết lập HTTPS đúng |
| `x509: certificate signed by unknown authority` | CA/certificate registry chưa được trust | Cài chain CA và cấu hình trust đúng theo hệ thống, không vô hiệu TLS tùy tiện |
| `connection refused` / timeout | Registry không chạy, sai host/port, DNS/proxy/firewall | Kiểm tra `docker ps`, URL, kết nối từ host Engine, proxy/firewall |
| `Layer already exists` nhưng tưởng lệnh lỗi | Registry đã có blob tương ứng | Xem exit status và digest push; đây thường là thông báo thành công |
| Push chậm hoặc đứng ở một layer | Mạng, proxy, registry storage, kích thước blob lớn | Kiểm tra băng thông, quota/đĩa registry, log server và retry có kiểm soát |
| Pull bị rate limit | Registry áp giới hạn tải theo tài khoản/IP/chính sách | Xác thực hợp lệ, dùng mirror/cache nội bộ được quản trị, điều chỉnh pipeline |
| `no matching manifest for linux/...` | Repository/tag không có image cho nền tảng yêu cầu | Kiểm tra `imagetools inspect`, build/push variant phù hợp |
| Pull thành công nhưng chạy `exec format error` | Binary/image sai kiến trúc hoặc không có emulation | Kiểm tra `--platform`, build multi-platform và binary native |
| Đã push tag mới nhưng host khác vẫn chạy bản cũ | Host chưa pull hoặc container cũ chưa được recreate | Đối chiếu digest, pull và rollout có kiểm chứng |
| `docker login` thành công nhưng push vẫn denied | Token chỉ có quyền đọc; push vào namespace không sở hữu | Xác minh repository scope và role; không xin quyền admin mặc định |
| Image pull đúng nhưng app mất dữ liệu khi thay container | Dữ liệu nằm ở writable layer container cũ, không phải volume | Dùng named volume/DB và quy trình backup/migration |

### 9.1. Quy trình chẩn đoán theo thứ tự

Với một image mà bạn có quyền truy cập:

~~~bash
docker context show
docker info --format '{{.Name}}'
docker image ls --digests
docker image inspect YOUR_LOCAL_IMAGE:TAG --format '{{.Id}}'
docker buildx imagetools inspect YOUR_REGISTRY/YOUR_REPOSITORY:TAG
~~~

Thay placeholder bằng reference thực tế. Kết quả của `docker context show` giúp tránh nhầm **Docker Engine local, Docker Desktop, remote host hoặc CI runner**. Cùng tên image nhưng trên hai Engine khác nhau có thể trỏ những image ID khác nhau hoặc chưa có artifact.

Một chuỗi điều tra hợp lý:

1. **Đúng Engine và đúng registry host chưa?** Kiểm tra Docker context, namespace và port.
2. **Có image cục bộ với tag muốn push chưa?** `docker image ls` và `docker image inspect`.
3. **Đã đăng nhập đúng registry chưa?** Kiểm tra quyền read/push, phạm vi token và thời hạn.
4. **Registry nhận và trả digest gì?** Xem output push và metadata manifest/index nếu có quyền.
5. **Máy đích tải đúng nền tảng không?** Dùng `imagetools inspect` và thông tin kiến trúc host.
6. **Container đã được tạo từ artifact mới chưa?** Đối chiếu image ID, digest tham chiếu và rollout.
7. **Dữ liệu runtime được lưu ở đâu?** Bảo vệ volume/database trước khi thay container.

Khi gặp lỗi mạng/registry, **không xóa volume hay prune toàn bộ hệ thống**. Phạm vi sự cố chủ yếu là tên image, quyền, TLS, mạng, registry storage và metadata artifact.

## 10. Bài tập tổng hợp: phát hành và triển khai một image

**Tình huống:** nhóm DevOps xây một image `report-api` bằng multi-stage Dockerfile. CI cần publish image `1.2.0` vào registry công ty, staging pull và chạy trước production. Trong lúc đó, tag `latest` bị cập nhật bởi pipeline khác, còn service production vẫn chạy container tạo từ image cũ.

Hãy thiết kế và kiểm chứng quy trình:

| Bước | Minh chứng cần có | Điều cần giải thích |
|---|---|---|
| 1 | Dockerfile build thành công và `docker image inspect` | Image ID là gì? Khác với tag thế nào? |
| 2 | `docker tag` với tên registry/namespace cụ thể | Tại sao cần tag đích trước khi push? |
| 3 | Push vào registry lab `localhost:5000` | Registry nhận blobs/manifest và trả digest như thế nào? |
| 4 | Pull image cùng tên từ registry | Vì sao có thể tái sử dụng layer cục bộ? |
| 5 | Run image đã pull và kiểm tra log | Push/pull đã phân phối artifact, không tự chạy container ra sao? |
| 6 | Ghi digest và đối chiếu sau pull | Vì sao tag mutable không phù hợp để đảm bảo release chính xác? |
| 7 | Đăng nhập registry công ty với token giới hạn | Phân biệt quyền push của CI và pull của production |
| 8 | Kiểm tra nền tảng image qua `imagetools inspect` | amd64/arm64 có thể dùng blob/config khác nhau thế nào? |
| 9 | Lên kế hoạch rollout bằng Docker Compose | Vì sao `docker compose restart` không thay thế pull + recreate? |
| 10 | Xác minh volume, logs, healthcheck và rollback | Những dữ liệu nào không đi theo image khi push/pull? |

### 10.1. Câu hỏi tự đánh giá

- **`docker push` có upload dữ liệu của named volume không?** Không. Push phân phối image artifact, không sao chép dữ liệu runtime của container.
- **`docker tag` có tự tải image lên registry không?** Không. Nó tạo thêm reference cục bộ; phải push mới gửi dữ liệu.
- **Vì sao push cùng image lần hai thường ít phải upload?** Registry đã có các blob theo digest và có thể tái sử dụng.
- **Pull image mới có tự cập nhật container đang chạy không?** Không. Container đã tồn tại vẫn dùng image/config khi được tạo.
- **Tag `latest` có phải phiên bản mới nhất đã được kiểm thử không?** Không; tên tag không bảo đảm chất lượng hay thứ tự phát hành.
- **Pin digest có chứng minh image do người đáng tin phát hành không?** Không. Digest cố định nội dung tham chiếu, còn độ tin cậy cần chính sách nguồn, xác thực chữ ký/provenance và kiểm tra khác.
- **Vì sao Docker Hub có thể yêu cầu login khi push nhưng cho phép pull public?** Vì quyền đọc và quyền ghi repository có thể khác nhau.
- **Làm gì khi thấy `no matching manifest`?** Kiểm tra platform mong muốn và những variant thực sự có trong image index.
- **Vì sao không nên dùng HTTP registry mở ra Internet?** Dễ bị nghe lén/can thiệp thông tin và artifact, thiếu bảo đảm TLS; lab loopback không phải cấu hình production.
- **Khi nào dùng `docker buildx build --push`?** Khi muốn Buildx xây và xuất image trực tiếp tới registry, đặc biệt với multi-platform, với builder và quyền phù hợp.

## 11. Checklist trước khi đưa image lên registry production

Trước khi phát hành, rà soát các nhóm kiểm tra:

- **Định danh:** repository và namespace đúng; tag theo version/commit có quy tắc; digest được ghi lại.
- **Artifact:** image build/test đạt; runtime image không vô tình chứa compiler, mã nguồn/secret/file tạm không cần thiết; có SBOM hoặc báo cáo kiểm tra theo chính sách.
- **Bảo mật:** registry dùng TLS, quyền push/pull tối thiểu, token được cấp qua secret store/credential helper, có kế hoạch rotate.
- **Kiến trúc:** image hỗ trợ đúng CPU/OS; dependency native được kiểm tra; không suy từ một tag rằng mọi platform đã tồn tại.
- **Triển khai:** pull đúng digest/reference; container mới được tạo khi image/config thay đổi; kiểm tra health/log/exit code; rollback có artifact còn lưu.
- **Dữ liệu:** không coi push là backup volume/database; kiểm tra migration/backup trước khi thay container.
- **Vận hành:** theo dõi quota/rate limit, registry availability, chính sách retention và garbage collection của registry; không xóa manifest/blob đang được release phụ thuộc.

Điểm mấu chốt là **`docker push` đưa artifact image lên registry, `docker pull` lấy artifact về image store của Engine, còn triển khai là một bước tách biệt**. Khi kết hợp đúng cách đặt tên repository, tag/digest, xác thực, kiểm tra platform và quy trình thay container bằng Docker Compose, bạn sẽ phân phối image có thể truy xuất, giảm nhầm lẫn phiên bản và kiểm soát tốt hơn vòng đời phần mềm trong hạ tầng Docker.
