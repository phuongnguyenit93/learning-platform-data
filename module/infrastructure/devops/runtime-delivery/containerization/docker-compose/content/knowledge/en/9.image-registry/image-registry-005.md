# Gắn tên image cho bản build để phục vụ push và chia sẻ

Khi Docker Compose build một service, kết quả là **Docker image** có thể được dùng để tạo nhiều container. Nếu muốn nhóm khác, máy CI hoặc môi trường kiểm thử tích hợp sử dụng **đúng bản build đó**, bạn cần đặt một tên image có thể tham chiếu từ registry, gắn tag phù hợp rồi đẩy image lên registry. Chỉ có Dockerfile và lệnh `docker compose up` chưa đủ để chia sẻ một image đã build trên máy của bạn.

Bài thuộc chương **Image và registry** của module **DEVOPS_DOCKER_COMPOSE**. Chúng ta sẽ phân biệt tên image, repository, tag và digest; học cách kết hợp `build:` với `image:` trong Compose; thực hành build và kiểm tra tên image ở máy local; sau đó thực hiện quy trình xác thực, push, pull và kiểm chứng để nhiều môi trường có thể dùng chung artifact. Cách làm này giúp phát hành một stack nhiều service có network, volume, biến môi trường, secrets và healthcheck mà không phải build lại ứng dụng ở từng máy triển khai.

## 1. Image, repository, tag và registry là gì?

Một tham chiếu image đầy đủ thường có dạng:

```text
registry.example.com:5000/team/catalog-api:1.4.2
│                         │             │
│                         │             └── tag: tên phiên bản/phát hành
│                         └──────────────── repository: vùng tên + image
└────────────────────────────────────────── registry host và cổng (nếu có)
```

Trong thực tế có những cách viết thường gặp:

| Tham chiếu | Giải thích |
| --- | --- |
| `nginx:stable-alpine` | Tên ngắn; Docker mặc định phân giải image trên Docker Hub với namespace phù hợp. |
| `docker.io/acme-team/catalog-api:1.4.2` | Repository `acme-team/catalog-api` trên Docker Hub, tag `1.4.2`. |
| `ghcr.io/acme-team/catalog-api:1.4.2` | Image trên GitHub Container Registry (GHCR). |
| `registry.example.com:5000/team/catalog-api:1.4.2` | Registry tự quản lý, có thể chạy ở cổng riêng. |
| `docker.io/acme-team/catalog-api@sha256:<digest>` | Tham chiếu bằng digest nội dung manifest, dùng để xác định artifact chính xác. |

Các tên `acme-team` và `registry.example.com` chỉ để minh họa, không phải tài khoản hay registry có sẵn để push.

**Repository** là vị trí lưu các phiên bản image trên registry. **Tag** là tên dễ đọc trỏ tới một manifest image; có thể dùng tag mô tả phiên bản như `1.4.2`, commit như `sha-a1b2c3d` hoặc môi trường như `staging`. **Digest** (ví dụ bắt đầu bằng `sha256:`) nhận diện nội dung manifest theo hàm băm. Đối với image đa kiến trúc, digest của manifest list/index có thể khác digest của manifest cho từng platform.

Đừng nhầm tag Docker image với Git tag: hai loại tag ở hai hệ thống độc lập. Tag image **có thể được ghi đè** trên registry nếu chính sách registry cho phép. Vì vậy `myapp:latest` hoặc `myapp:staging` không phải bằng chứng một bản build bất biến. Với môi trường cần tái tạo chính xác, có thể dùng tag duy nhất cho mỗi bản build và tham chiếu bằng digest ở bước triển khai.

## 2. Hai khóa quan trọng trong Compose: `build` và `image`

Ví dụ một service tự build và có tên image rõ ràng:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: "docker.io/acme-team/catalog-api:1.4.2"
```

Hai khóa có trách nhiệm khác nhau:

- `build:` chỉ ra **nguồn để tạo image**: build context, Dockerfile, build args, secrets phục vụ build và các tùy chọn được Compose CLI hỗ trợ.
- `image:` đặt **tham chiếu cho image thành phẩm**. Khi build service này, Compose gắn tag theo giá trị `image:` để image có thể được tìm thấy và push qua registry tương ứng.

Nếu service chỉ có `build:` mà không có `image:`, Compose vẫn có thể build để chạy local và thường đặt tên image theo project/service. Tuy nhiên, đó không phải tên repository publish rõ ràng mà các môi trường khác sẽ dùng; lệnh `docker compose push` thường cảnh báo hoặc bỏ qua service không khai báo `image:`. Để chủ động push và chia sẻ, **khai báo `image:` tường minh**.

Nếu service chỉ có `image:` mà không có `build:`, Compose có thể pull image từ registry và chạy container, phù hợp với máy staging/production không có source code hay Dockerfile.

| Cấu hình service | Hành vi mong muốn | Trường hợp sử dụng |
| --- | --- | --- |
| Chỉ `build:` | Tạo image từ mã nguồn ở máy hiện tại, dùng nội bộ | Phát triển local; chưa có quy trình publish rõ ràng. |
| `build:` và `image:` | Build image từ source và đặt đúng tên/tag để push | Build trong CI, tạo bản release hoặc image dùng chung. |
| Chỉ `image:` | Pull và chạy image có sẵn | Deploy hoặc chạy kiểm thử từ artifact đã phát hành. |

**Không mặc định rằng `docker compose up` luôn build lại.** Với service có cả `build` và `image`, việc Compose ưu tiên pull hay build còn chịu ảnh hưởng từ `pull_policy`, cache và phiên bản CLI. Khi cần chắc chắn tạo image mới từ source, dùng lệnh `docker compose build` tường minh hoặc `docker compose up --build`. Khi cần chắc chắn chạy artifact đã publish, cấu hình deployment nên dùng `image:` đã chốt, sau đó `docker compose pull` và kiểm chứng tag/digest.

## 3. Phòng lab: build một image có tên và tag tại local

Phòng lab này không yêu cầu tài khoản registry. Bạn chỉ cần Docker Engine hoặc Docker Desktop đang chạy, Docker Compose V2 và kết nối để lấy base image nếu máy chưa có cache. Hãy tạo một thư mục thực hành mới, đặt **hai tệp** dưới đây trong đó.

Tệp `Dockerfile`:

```dockerfile
FROM alpine:3.20

ARG BUILD_REVISION=local
RUN printf '%s\n' "$BUILD_REVISION" > /opt/build-revision

CMD ["sh", "-c", "printf 'Image revision: '; cat /opt/build-revision"]
```

Tệp `compose.yaml`:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        BUILD_REVISION: "demo-001"
    image: "compose-tag-lab/api:${IMAGE_TAG:-dev}"
```

`compose-tag-lab/api` ở đây là **tên repository local**; tag mặc định `dev` đến từ phép nội suy `${IMAGE_TAG:-dev}`. Tham chiếu này chưa phải repository bạn có quyền push trên một registry công cộng. Giá trị `BUILD_REVISION` được ghi thành file trong image để ta nhìn thấy nội dung artifact; không nên đưa secret vào build arg như cách minh họa này.

### Bước 1 — Kiểm tra cấu hình hiệu lực trước khi build

Chạy từ thư mục chứa hai tệp:

```bash
docker compose version
docker context show
docker compose -p image-tag-lab -f compose.yaml config --quiet
docker compose -p image-tag-lab -f compose.yaml config --images
```

Kỳ vọng lệnh `config --images` hiển thị `compose-tag-lab/api:dev`. Nó cho biết **tên image mà Compose sẽ dùng**, chưa chứng minh image đã được build. Nếu plugin Compose quá cũ không hỗ trợ một tùy chọn của `config`, kiểm tra phiên bản CLI và xem output cấu hình đầy đủ bằng `docker compose ... config`.

### Bước 2 — Build và kiểm tra tag của image

```bash
docker compose -p image-tag-lab -f compose.yaml build api
docker image ls compose-tag-lab/api
docker image inspect compose-tag-lab/api:dev --format '{{.Id}}'
```

Kỳ vọng `docker image ls` cho thấy repository `compose-tag-lab/api` với tag `dev`; `inspect` in ID của image local. ID là mã định danh của image trong Docker Engine, **không phải** đường dẫn registry hay digest manifest dùng để pull ở máy khác.

Chạy một container tạm từ image:

```bash
docker compose -p image-tag-lab -f compose.yaml run --rm api
```

Kết quả dự kiến:

```text
Image revision: demo-001
```

Tệp `/opt/build-revision` đã được đóng gói vào image lúc build. Lệnh `run --rm` tạo container tạm và xóa container đó khi kết thúc; nó **không** xóa image.

### Bước 3 — Đổi tag mà không đổi mã nguồn

Bạn có thể gắn thêm một tag cho **cùng image đã build**:

```bash
docker image tag compose-tag-lab/api:dev compose-tag-lab/api:0.1.0
docker image inspect compose-tag-lab/api:dev --format '{{.Id}}'
docker image inspect compose-tag-lab/api:0.1.0 --format '{{.Id}}'
```

Hai lệnh `inspect` thường in **cùng image ID**, vì `docker image tag` tạo một tham chiếu tên/tag mới tới image đã có, không chạy lại Dockerfile. Đây là thao tác hữu ích khi CI quyết định tên release sau khi đã build và kiểm thử một artifact.

Nếu thay `BUILD_REVISION` trong Compose file và muốn nội dung `/opt/build-revision` đổi, bạn cần **build lại**; chỉ đổi tên/tag sẽ không làm thay đổi các layer. Nếu đặt `IMAGE_TAG` thành giá trị mới rồi gọi `docker compose build`, Compose sẽ gắn tag ứng với giá trị nội suy mới. Hai việc **thay tên image** và **thay nội dung image** cần được đánh giá riêng.

## 4. Từ image local tới tên có thể push

Để người khác pull được, tên image phải trỏ tới registry và repository bạn có quyền ghi. Ví dụ với Docker Hub:

```text
docker.io/<dockerhub-user>/compose-tag-lab-api:0.1.0
```

Thay `<dockerhub-user>` bằng namespace thực mà bạn quản lý. Đối với registry khác, dùng hostname và namespace tương ứng, ví dụ `ghcr.io/<organization>/compose-tag-lab-api:0.1.0` hoặc `registry.company.example/team/compose-tag-lab-api:0.1.0` theo tài liệu của registry.

Có hai cách hợp lệ để đặt tên publish cho image:

**Cách A — Gắn tag từ image local:**

```bash
# Chỉ là cú pháp minh họa: thay YOUR_USER bằng namespace thật của bạn
docker image tag compose-tag-lab/api:dev docker.io/YOUR_USER/compose-tag-lab-api:0.1.0
docker image ls docker.io/YOUR_USER/compose-tag-lab-api
```

Sau bước này, image local có thêm tham chiếu `docker.io/YOUR_USER/compose-tag-lab-api:0.1.0`. Khi đã xác thực với Docker Hub và có quyền push, chạy `docker push docker.io/YOUR_USER/compose-tag-lab-api:0.1.0` để đẩy tham chiếu đó. Lệnh `docker image tag` **không** tự tải image lên mạng.

**Cách B — Khai báo tên publish trong Compose (khuyến nghị cho pipeline):**

Giữ `compose.yaml` của lab và tạo thêm `compose.publish.yaml`:

```yaml
services:
  api:
    image: "${PUBLISH_IMAGE:?Set PUBLISH_IMAGE to a full registry/repository:tag}"
```

Tệp publish chỉ ghi đè trường `image`; `build` và `build.args` từ tệp nền vẫn có hiệu lực. Các lệnh dùng **cùng thứ tự `-f`** để build và push:

```bash
# Bash / Zsh: thay YOUR_USER bằng namespace Docker Hub thật
export PUBLISH_IMAGE="docker.io/YOUR_USER/compose-tag-lab-api:0.1.0"

docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --quiet
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --images
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml build api
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

Trên Windows PowerShell, đặt biến tương đương:

```powershell
$env:PUBLISH_IMAGE = "docker.io/YOUR_USER/compose-tag-lab-api:0.1.0"
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --images
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml build api
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

**Chỉ chạy `push` khi đã thay namespace mẫu, xác định đúng registry, đăng nhập và có quyền publish.** Nếu chưa có registry, có thể thực hiện đến `config` và `build` để thấy image được đặt tên thế nào, rồi bỏ qua bước push. `build` có thể tận dụng cache khi nội dung build không đổi; tên publish vẫn được gắn trên image đầu ra.

### Vì sao phải dùng cùng cấu hình khi build và push?

`docker compose push` lấy tên image từ **cấu hình hiệu lực** của service. Nếu bạn build với `compose.yaml` (image `compose-tag-lab/api:dev`) nhưng push bằng `compose.publish.yaml` trỏ tới tên `docker.io/YOUR_USER/...` mà chưa có tag publish tương ứng trên daemon, lệnh push có thể thất bại vì không tìm thấy image local đó. Vì vậy hãy:

- Build theo **cùng tập `-f` và các biến nội suy** sẽ dùng khi push; hoặc
- Gắn tag publish tường minh bằng `docker image tag` rồi dùng `docker push`.

Đặc biệt tránh vô ý thay `-p`, `PUBLISH_IMAGE` hoặc Docker context giữa các bước; điều đó có thể khiến lệnh kiểm tra và lệnh push làm việc với image khác mong đợi. Với Docker daemon ở xa, cache/image nằm tại daemon mà CLI đang giao tiếp, không nhất thiết ở máy chạy terminal.

## 5. Đăng nhập registry và push image

Registry thường yêu cầu xác thực và quyền ghi vào repository. Với Docker Hub, chạy `docker login` rồi làm theo phương thức đăng nhập của CLI. Với registry riêng, dùng `docker login registry.company.example` hoặc tên host cụ thể. Đăng nhập thành công **không đồng nghĩa có quyền push mọi repository**; quyền thường bị giới hạn theo namespace và token.

```bash
# Docker Hub: đăng nhập tương tác theo hướng dẫn của Docker CLI
docker login

# Sau khi đã build và gắn đúng tag publish
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

Lệnh `docker compose push api` đẩy image của service `api` theo thuộc tính `image:` trong cấu hình hiệu lực. Nếu có nhiều service được build, có thể đặt `image:` riêng cho từng service, ví dụ `api` và `worker`, rồi push theo danh sách service cần publish. Các service chỉ tham chiếu image bên thứ ba hoặc không khai báo `image:` không cần dùng `build`/`push` theo cùng cách. `docker compose up` thông thường **không tự push** bản build lên registry.

Trong CI, nên dùng token có quyền tối thiểu và đăng nhập bằng đầu vào chuẩn thay vì đặt mật khẩu trực tiếp trên dòng lệnh:

```bash
# REGISTRY_USER và REGISTRY_TOKEN do secret store của CI cung cấp
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.company.example \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Không đặt token trong `image:`, `build.args`, `environment` của Compose file chia sẻ, không in token ra log và không commit tệp xác thực Docker vào Git. Docker CLI có thể lưu thông tin đăng nhập qua credential helper hoặc cấu hình người dùng; cần bảo vệ môi trường runner và thực hiện `docker logout` trên runner tạm khi chính sách yêu cầu.

Sau push, registry lưu các image layer và manifest cần để client khác pull. Nó **không** nhận dữ liệu từ named volume, thư mục bind mount, file `.env` trên máy local hay database đang chạy trong container. Các thành phần đó có vòng đời, sao lưu và cơ chế phân phối riêng.

## 6. Kiểm chứng image đã có trên registry và chạy từ máy khác

Sau khi push thành công, không nên chỉ dựa vào thông báo lệnh để kết luận nhóm khác có thể chạy cùng artifact. Với **một Docker daemon/context khác** đã được cấp quyền đọc registry, thử pull image theo đúng tham chiếu publish:

```bash
# Thay YOUR_USER bằng namespace thật, và đảm bảo có quyền pull nếu repository riêng tư
docker pull docker.io/YOUR_USER/compose-tag-lab-api:0.1.0
docker run --rm docker.io/YOUR_USER/compose-tag-lab-api:0.1.0
```

Kỳ vọng container in:

```text
Image revision: demo-001
```

Đó là kết quả của Dockerfile trong lab. Nếu thực tế build với `BUILD_REVISION` khác, kết quả tương ứng sẽ khác. Kiểm tra trên **daemon khác hoặc môi trường sạch** đáng tin cậy hơn so với chạy lại image đang có sẵn trong cache của máy build.

Trên máy triển khai, bạn có thể dùng cấu hình Compose chỉ có `image:`:

```yaml
services:
  api:
    image: "${PUBLISH_IMAGE:?Set PUBLISH_IMAGE before deployment}"
```

Giả sử lưu là `compose.deploy.yaml`, đặt `PUBLISH_IMAGE` bằng cùng tên đã push:

```bash
docker compose -p image-deploy-lab -f compose.deploy.yaml config --images
docker compose -p image-deploy-lab -f compose.deploy.yaml pull api
docker compose -p image-deploy-lab -f compose.deploy.yaml run --rm api
```

Vì không có `build:`, Compose không cần source code hoặc Dockerfile để chạy artifact đã publish. Một stack thật vẫn phải cung cấp network, volume, biến môi trường, runtime secrets, healthcheck và các service liên quan theo cấu hình triển khai; **image không đóng gói toàn bộ trạng thái của Compose project**.

### Kiểm tra digest sau khi publish

Trên máy đã pull từ registry, có thể kiểm tra:

```bash
docker image inspect docker.io/YOUR_USER/compose-tag-lab-api:0.1.0 \
  --format '{{json .RepoDigests}}'
```

`RepoDigests` cho biết các tham chiếu digest gắn với image theo trạng thái Docker Engine. Với image mới build local chưa từng pull/push qua registry, trường này có thể trống; đừng suy ra image bị lỗi. Nếu hệ thống có Docker Buildx hỗ trợ, `docker buildx imagetools inspect docker.io/YOUR_USER/compose-tag-lab-api:0.1.0` cho phép xem manifest từ registry, kể cả các platform nếu là image đa kiến trúc.

Khi cần triển khai đúng artifact, lưu **digest từ registry** sau push và xác nhận digest ở bước deploy. Ví dụ một tham chiếu ghim artifact:

```yaml
services:
  api:
    image: "docker.io/acme-team/catalog-api@sha256:<digest-thuc-te>"
```

Đây là cú pháp minh họa: phải thay `<digest-thuc-te>` bằng digest hợp lệ được registry trả về. Không nhập nguyên chuỗi placeholder. Nếu tag `1.4.2` bị gắn lại cho một image mới, digest của artifact cũ vẫn cho phép tham chiếu đúng nội dung đã kiểm chứng (miễn là registry còn lưu giữ manifest và layer tương ứng).

## 7. Quy ước đặt tên/tag cho dev, CI và release

Một repository có thể có nhiều tag cho cùng một artifact hoặc nhiều artifact khác nhau. Đặt tên nên giúp phân biệt **dịch vụ**, **nguồn build** và **bản phát hành**:

| Ngữ cảnh | Ví dụ | Mục đích |
| --- | --- | --- |
| Local chưa push | `compose-tag-lab/api:dev` | Dễ chạy và kiểm thử trên máy build. |
| Commit CI | `docker.io/acme-team/catalog-api:sha-a1b2c3d` | Liên kết image với commit/bản build đã kiểm tra. |
| Release | `docker.io/acme-team/catalog-api:1.4.2` | Dễ truyền đạt phiên bản tới người triển khai. |
| Nhánh phát triển | `docker.io/acme-team/catalog-api:main` | Thuận tiện để theo dõi bản mới nhất của một nhánh; tag có thể thay đổi. |
| Artifact được ghim | `docker.io/acme-team/catalog-api@sha256:<digest>` | Triển khai chính xác bản manifest đã chọn. |

**Khuyến nghị cho CI:** tạo tag duy nhất từ commit SHA đầy đủ hoặc ID build không trùng; build, test rồi push **chính artifact đó**. Nếu cần gắn thêm tag dễ đọc như `1.4.2` hoặc `stable`, hãy xác nhận tag đó trỏ tới cùng artifact đã kiểm thử. Tránh hai job song song ghi đè một tag `latest` rồi khiến môi trường kiểm thử pull nhầm bản.

Không lấy `:latest` làm mặc định để suy ra “mới nhất”. Khi bỏ tag khỏi tham chiếu Docker thông thường, client có thể mặc định dùng tag `latest`, nhưng điều này không bảo đảm image được cập nhật hoặc phù hợp mục tiêu. `docker compose pull` giúp yêu cầu tải lại image theo tham chiếu; với tag mutable, kết quả có thể khác theo thời điểm.

### Multi-platform cần kiểm chứng riêng

Image build trên máy `linux/amd64` không mặc nhiên có bản `linux/arm64`. Nếu đội dùng nhiều kiến trúc, hãy xác định yêu cầu `platforms`, builder Buildx, khả năng push manifest đa kiến trúc của CLI/daemon và registry. Ví dụ Compose Build Specification có thuộc tính `build.platforms` khi bản CLI hỗ trợ:

```yaml
services:
  api:
    image: "docker.io/acme-team/catalog-api:1.4.2"
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
```

Đây là mẫu cấu hình, **không phải bảo đảm mọi Docker Engine tự build/push được đa kiến trúc**. Build đa platform cần builder và cách xuất/push phù hợp; kiểm tra manifest trên registry và thử pull từ kiến trúc đích trước khi thông báo release dùng chung.

## 8. Những lỗi thường gặp khi build, tag và push

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `docker compose push` báo service không có image để push | Service chỉ khai báo `build:`, không có `image:` có thể publish | Thêm `image: registry/namespace/repository:tag`, kiểm tra `docker compose config --images`, build rồi push. |
| `image does not exist locally` khi push | Build theo tên khác, dùng override `-f` khác, chưa build hoặc context khác | So khớp tham chiếu từ `config --images` với `docker image ls`; build theo cùng cấu hình hoặc retag đúng. |
| `denied`, `unauthorized`, `insufficient_scope` | Chưa đăng nhập, token không đủ quyền, namespace không thuộc tài khoản | Kiểm tra host registry, `docker login` và quyền push repository; không đưa credential vào log. |
| `repository does not exist` hoặc `name unknown` | Sai đường dẫn namespace/repository hoặc registry chưa cho tạo repo tự động | Kiểm tra chính sách registry và tên repository chính xác. |
| Lỗi `x509`/TLS hoặc kết nối registry | Chứng chỉ, proxy, DNS, HTTPS hoặc network có vấn đề | Xác nhận endpoint và cấu hình TLS với quản trị viên; không tắt xác minh TLS tùy tiện. |
| Push thành công nhưng máy khác chạy bản cũ | Dùng tag mutable/cached, nhầm registry hoặc chưa pull lại | Đối chiếu digest và image tham chiếu; thử `pull` trên daemon khác. |
| Dịch vụ chạy local nhưng image không pull trên arm64 | Registry chỉ có manifest cho một platform | Kiểm tra manifest list, kiến trúc đích và pipeline build đa platform. |
| Chỉ push image mà database/secret chưa có | Image không chứa trạng thái volume hay runtime secrets | Phân phối Compose config và cấu hình runtime riêng; chuẩn bị volume/backup/secret store. |
| Đổi `image:tag` nhưng dữ liệu trong volume vẫn là dữ liệu cũ | Image và volume có vòng đời độc lập | Đánh giá migration dữ liệu; không xóa volume để “đồng bộ” image. |

Lưu ý thêm: nếu service có cả `image:` và `build:`, có thể thấy hành vi pull/build khác nhau khi chạy `up` theo `pull_policy`. Khi debug quy trình publish, tách rõ ba bước **build source → xác minh image local/tag → push registry** để không nhầm lỗi registry với lỗi Dockerfile.

## 9. Quy trình publish gọn cho một pipeline nhiều service

Trong CI, thông thường cần xuất bản các image do đội tự xây dựng (ví dụ `api`, `worker`) và dùng lại image bên thứ ba như `postgres`, `redis` theo tham chiếu đã lựa chọn. Một quy trình có thể áp dụng:

1. **Chốt repository và tag:** mỗi service tự build có `image:` riêng; tag sinh từ commit hoặc release ID đã xác minh, không chứa ký tự không hợp lệ.
2. **Chốt input build:** Dockerfile, context, build args công khai, base image/tag/digest và phiên bản Compose/Buildx/Engine cần thiết. Không truyền secrets qua `build.args`.
3. **Đọc cấu hình hiệu lực:** kiểm tra `docker compose ... config --quiet` và `config --images` để phát hiện namespace, tag hoặc file override sai.
4. **Build image:** `docker compose ... build <service>` hoặc quy trình builder đã được chuẩn hóa. Ghi lại image ID/tag và thực hiện kiểm thử cần thiết trên image đã build.
5. **Xác thực registry:** dùng credential tối thiểu, tốt nhất là token ngắn hạn từ secret store của CI, không hard-code vào YAML.
6. **Push đúng artifact:** dùng `docker compose ... push <service>` với cùng tập cấu hình/tên tag; xác minh artifact có trên registry và lấy digest thực tế.
7. **Triển khai bằng image đã publish:** Compose file ở môi trường chạy chỉ cần `image:` của từng service; cấu hình mạng, phụ thuộc, healthcheck, runtime secrets và volume được quản lý riêng.
8. **Kiểm tra và rollback:** xác minh pull theo digest/tag, trạng thái `docker compose ps`, logs và healthcheck; giữ lại thông tin digest của bản trước để có thể rollback image, đồng thời lưu ý thay đổi schema database có thể cần kế hoạch rollback dữ liệu riêng.

Ví dụ các lệnh của bước build/publish nếu `PUBLISH_IMAGE` đã được pipeline đặt đúng và đã đăng nhập registry:

```bash
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --quiet
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml config --images
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml build api
docker compose -p image-tag-lab -f compose.yaml -f compose.publish.yaml push api
```

Đây là ví dụ cho một service trong lab; với nhiều service, cấu hình và kiểm thử cần mở rộng cho từng image do dự án sở hữu. Đừng tự push image third-party dưới namespace của đội nếu không có nhu cầu và quyền phân phối phù hợp.

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Phân biệt được repository, registry host, tag, digest và image ID local.
- [ ] Hiểu `build:` mô tả cách tạo image, còn `image:` đặt tên cho image thành phẩm.
- [ ] Biết vì sao service muốn dùng `docker compose push` nên khai báo `image:` tường minh.
- [ ] Biết kiểm tra tham chiếu qua `docker compose config --images` và tag local qua `docker image ls`.
- [ ] Biết `docker image tag` chỉ gắn thêm tham chiếu, không build lại và không push.
- [ ] Dùng đúng cấu hình Compose và biến nội suy nhất quán giữa bước build với bước push.
- [ ] Phân biệt `docker compose push` với `docker compose pull` và `docker compose up`.
- [ ] Biết xác thực registry an toàn bằng token/credential helper; không ghi secrets vào Dockerfile `ARG` hoặc Compose.
- [ ] Hiểu tag có thể thay đổi và digest phù hợp hơn để ghim artifact chính xác.
- [ ] Biết image push không chứa named volume, bind mount, runtime secrets hay trạng thái database.
- [ ] Xác nhận platform và manifest khi cần chia sẻ image cho máy có kiến trúc khác.

**Câu hỏi 1:** Compose service có `build: .` nhưng không có `image:`. Có thể khởi chạy local không, và vì sao `docker compose push` có thể bỏ qua service? **Có thể build/chạy local**, nhưng chưa khai báo một tham chiếu repository/tag publish rõ ràng cho service.

**Câu hỏi 2:** Đã build image `compose-tag-lab/api:dev`. Sau lệnh `docker image tag ...:dev ...:0.1.0`, Dockerfile có được chạy lại không? **Không.** Hai tag có thể trỏ cùng image ID; muốn đổi nội dung image phải build lại.

**Câu hỏi 3:** Hai máy cùng pull `catalog-api:latest` vào hai thời điểm khác nhau, liệu chắc chắn nhận cùng image không? **Không**, vì tag có thể bị cập nhật. Muốn xác nhận bản phát hành chính xác, đối chiếu hoặc ghim digest manifest do registry cung cấp.

**Câu hỏi 4:** Nhóm đã push image của PostgreSQL service kèm dữ liệu kiểm thử trong named volume ở laptop. Máy CI pull image đó có tự có database và dữ liệu trong volume không? **Không.** Image và named volume tách vòng đời; dữ liệu cần được khởi tạo/restore theo quy trình riêng.

Đặt tên image rõ ràng bằng `image:` ngay trong Compose giúp nối quá trình **build → kiểm thử → push → pull → vận hành** thành một chuỗi có thể kiểm chứng. Repository/tag cho phép các môi trường cùng tìm thấy image; digest giúp xác nhận artifact chính xác; còn runtime configuration, secrets và dữ liệu bền vững phải được quản lý độc lập với image đã phát hành.
