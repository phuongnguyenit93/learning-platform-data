# Registry, repository và tag trong tên image đầy đủ

Khi gõ `docker pull nginx:latest` hoặc `docker run ghcr.io/team/service:1.4.0`, Docker cần biết **lấy image ở đâu**, **thuộc nhóm/lưu trữ nào** và **chọn phiên bản nào**. Những thông tin đó nằm trong *image reference* (tên tham chiếu image). Hiểu sai một dấu hai chấm, một đoạn đường dẫn hoặc tag mặc định có thể khiến Docker kéo nhầm image, không tìm thấy repository, hoặc đẩy artifact vào registry ngoài ý muốn.

Bài thuộc chương **Registry** của module Docker. Nội dung nối tiếp kiến thức về Docker Engine, image/layer, Dockerfile, BuildKit/Buildx và Compose: từ image được build trên máy đến cách đặt tên, lưu trữ, tải về, phân phối và truy vết image trong quy trình CI/CD.

**Ý chính cần nhớ:** `registry` xác định dịch vụ lưu trữ image; `repository` xác định bộ sưu tập image dưới một đường dẫn trong registry; `tag` là **nhãn tham chiếu có thể thay đổi** đến một manifest/image; còn `digest` là định danh dựa trên nội dung, giúp chốt chính xác đối tượng được tham chiếu.

> **Phạm vi:** Ví dụ dưới đây dùng Docker CLI trên Linux, macOS hoặc Docker Desktop. Địa chỉ `registry.example.com`, `registry.internal.example` và một số tên tài khoản là **minh họa**, không phải registry có sẵn để thử đăng nhập hay push. Các bài lab đầu tiên chỉ làm việc với image local; các lệnh push cần quyền của bạn trên registry tương ứng.

## 1. Cấu trúc một tên image đầy đủ

Ví dụ:

```text
registry.example.com:5000/team/payments-api:2.4.1
└───────── registry ─────────┘ └── repository ──┘ └tag┘

Registry : registry.example.com:5000
Namespace: team
Repository name/path: team/payments-api
Tag      : 2.4.1
```

Theo quy ước diễn giải cho người học, ta có thể tách thành **registry host**, **namespace**, **repository name** và **tag**. Về cú pháp Docker, **namespace nằm trong đường dẫn repository**: toàn bộ `team/payments-api` là tên repository tương đối với registry, trong đó `team` thường đại diện người dùng, tổ chức hoặc nhóm sở hữu.

Một biểu diễn khái quát:

```text
[REGISTRY_HOST[:PORT]/]REPOSITORY_PATH[:TAG]

Hoặc tham chiếu theo digest:

[REGISTRY_HOST[:PORT]/]REPOSITORY_PATH@sha256:<digest-64-hex>
```

Không đặt `https://` vào image reference khi gõ `docker pull` hay `FROM` trong Dockerfile. Docker sử dụng giao thức registry qua HTTPS theo cấu hình kết nối, nhưng **tên image không phải URL HTTP**.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Registry | `registry.example.com:5000` | Tên DNS/IP và cổng của dịch vụ registry |
| Repository path | `team/payments-api` | Đường dẫn kho image bên trong registry |
| Namespace | `team` | Thành phần đầu của repository path, thường biểu thị chủ sở hữu |
| Tag | `2.4.1`, `stable`, `latest` | Nhãn chọn một manifest được gắn trong repository |
| Digest | `sha256:...` | Định danh nội dung của manifest hoặc image index cụ thể |

Registry có thể cho phép nhiều thành phần đường dẫn, chẳng hạn `registry.example.com/platform/backend/payments-api:2.4.1`. Quy định namespace, số cấp và quyền truy cập có thể khác nhau giữa Docker Hub, GHCR và registry riêng; đừng giả định mọi registry tổ chức repository theo đúng một cấp.

### 1.1. Sơ đồ quan hệ

```mermaid
flowchart TD
    R["Registry<br/>registry.example.com"] --> A["Repository<br/>team/payments-api"]
    R --> B["Repository<br/>team/orders-api"]
    A --> T1["Tag 2.4.1"]
    A --> T2["Tag stable"]
    A --> T3["Tag latest"]
    T1 --> M["Manifest hoặc image index"]
    T2 --> M
    T3 --> N["Manifest hoặc image index khác"]
    M --> L["Cấu hình, layer và nền tảng tương ứng"]
    N --> K["Cấu hình, layer và nền tảng khác"]
```

Sơ đồ cho thấy nhiều tag **có thể** trỏ cùng một đối tượng; một tag cũng có thể được cập nhật để trỏ sang đối tượng khác theo thời gian. Tag không tương đương bản sao vật lý mới của tất cả layer.

## 2. Docker Hub và các giá trị mặc định bị ẩn

Khi bạn không ghi registry, Docker thông thường giả định **Docker Hub**, với tên registry chuẩn hóa là `docker.io`. Với image chính thức chỉ có một tên đơn, Docker dùng namespace mặc định `library`. Khi không ghi tag hoặc digest, Docker mặc định dùng tag `latest`.

| Bạn viết | Tên được hiểu theo quy ước mặc định |
| --- | --- |
| `alpine` | `docker.io/library/alpine:latest` |
| `alpine:3.22` | `docker.io/library/alpine:3.22` |
| `nginx:stable` | `docker.io/library/nginx:stable` |
| `myuser/myapp` | `docker.io/myuser/myapp:latest` |
| `myorg/api:1.0.0` | `docker.io/myorg/api:1.0.0` |
| `ghcr.io/myorg/api:1.0.0` | Registry là `ghcr.io`, không phải Docker Hub |
| `localhost:5000/demo/api:dev` | Registry được chỉ định là `localhost:5000` |

**Đặc biệt:** `library` là namespace dành cho Docker Official Images trên Docker Hub; một người dùng bình thường không thể tùy ý push image của mình dưới `docker.io/library/...`. Với image tự xây dựng để chia sẻ qua Docker Hub, thông thường cần namespace là tên tài khoản hoặc tổ chức mà bạn có quyền push.

### 2.1. latest là tên tag, không phải lời hứa

`latest` **không được Docker tự xác định** là phiên bản mới nhất theo ngày tạo, phiên bản ứng dụng cao nhất hay bản ổn định nhất. Đó là một **tag có tên cụ thể** mà người quản trị repository quyết định gắn vào manifest nào.

Hai thao tác sau có ý nghĩa khác nhau:

```bash
docker pull alpine
docker pull alpine:3.22
```

Lệnh thứ nhất dùng `alpine:latest` do mặc định. Lệnh thứ hai yêu cầu tag `3.22`. Nội dung thực tế của mỗi tag tùy registry tại thời điểm pull. Một repository có thể **không có tag latest**; khi đó bỏ tag không tự chọn một tag khác.

Vì tag có thể chuyển sang nội dung mới, sử dụng `FROM alpine:3.22` vẫn chưa bảo đảm bản dựng hôm nay và vài tháng sau nhận đúng cùng một manifest. Khi cần khả năng tái tạo nghiêm ngặt, nhóm có thể **pin digest** và quản lý quy trình cập nhật phiên bản/bảo mật.

### 2.2. Nhận biết đâu là registry host

Trong cách phân tích image reference của Docker, thành phần đầu trước dấu `/` thường được coi là registry host khi nó chứa dấu chấm `.`, dấu hai chấm `:`, hoặc là `localhost`. Ví dụ:

```text
example.com/team/app:1.0        # example.com là registry host
registry.internal:5000/app:v1   # registry.internal:5000 là registry host
localhost/team/app:v1          # localhost là registry host
team/app:v1                    # Docker Hub, namespace là team
```

Đây là lý do bạn không nên dùng `registry/app:1.0` rồi mặc nhiên nghĩ `registry` là một server trong mạng LAN: nếu không có dấu chấm/cổng hoặc ký hiệu `localhost`, Docker có thể hiểu `registry` là namespace trên Docker Hub. Để dùng registry riêng, viết hostname có thể phân biệt rõ, chẳng hạn `registry.internal.example/team/app:1.0` hoặc `registry:5000/team/app:1.0`.

## 3. Repository khác image, tag và Git repository như thế nào?

**Registry** là dịch vụ hỗ trợ lưu và phân phối image artifacts thông qua API; registry có thể chạy nội bộ, trên cloud hoặc do nhà cung cấp quản lý. **Repository** là một đường dẫn trong registry, nơi các tag và manifests liên quan được tổ chức. Một **tag** là một tham chiếu có tên, không phải thư mục chứa source code.

| Thuật ngữ | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| Registry | `ghcr.io` | Image được lưu ở dịch vụ nào? |
| Image repository | `acme/payments-api` | Nhóm artifacts thuộc ứng dụng/kho nào? |
| Tag | `1.4.0` | Nhãn phiên bản hay kênh triển khai nào? |
| Manifest | OCI/Docker image manifest | Những config/layer nào tạo thành image một platform? |
| Image index | OCI index/manifest list | Những manifest nào ứng với các platform khác nhau? |
| Git repository | `git.example.com/team/payments-api.git` | Mã nguồn và lịch sử commit nằm ở đâu? |

Git repository chứa **mã nguồn và lịch sử thay đổi**. Image repository trong registry chứa **image manifests/layers** và tags. Hai hệ thống này có thể dùng đường dẫn gần giống nhau nhưng không phải một đối tượng; bản build từ một Git commit có thể được đẩy lên nhiều registry/repository khác nhau, với các tag do pipeline đặt.

### 3.1. Một repository có thể có nhiều tag

Ví dụ cùng một repository `ghcr.io/acme/payments-api`:

```text
ghcr.io/acme/payments-api:1.4.0
ghcr.io/acme/payments-api:1.4
ghcr.io/acme/payments-api:stable
ghcr.io/acme/payments-api:build-20261130
```

Đây là **những tham chiếu khác nhau**, không khẳng định chúng luôn chứa các byte khác nhau. Ngược lại, tag `stable` có thể được thay đổi sang bản phát hành mới. Một repository còn có thể giữ nhiều image cho các platform thông qua manifest index.

### 3.2. Chính sách đặt tag

| Loại tag | Ví dụ | Lợi ích | Điều cần lưu ý |
| --- | --- | --- | --- |
| Semantic version | `1.4.2` | Dễ trao đổi về phiên bản phát hành | Tag vẫn có thể bị ghi lại nếu registry không ngăn |
| Commit identifier | `git-a1b2c3d` | Liên hệ được với source revision | Phải xác minh build thực sự xuất phát từ commit đó |
| Build ID | `build-1042` | Dễ truy vết pipeline | Build ID cần duy nhất trong phạm vi tổ chức |
| Channel | `dev`, `staging`, `stable` | Biểu thị luồng phát hành | Thường là **moving tag** |
| Default | `latest` | Ngắn, tiện khi thử nhanh | Không chứng minh mới nhất hay ổn định |

Trong môi trường phát hành, nên ghi cả **tag dễ hiểu** và **digest thực tế sau khi push**. Khi yêu cầu triển khai lặp lại chính xác cùng image, pin digest thay vì chỉ tin vào tính bất biến của tên tag.

## 4. Tag không phải image ID và digest

Docker quản lý nhiều kiểu định danh, dùng cho mục đích khác nhau:

| Kiểu tham chiếu | Hình thức | Tính chất |
| --- | --- | --- |
| Tên + tag | `ghcr.io/acme/api:1.4.0` | Dễ đọc; tag có thể bị cập nhật |
| Tên + digest | `ghcr.io/acme/api@sha256:<64-hex>` | Ghim đối tượng manifest/index theo nội dung |
| Image ID local | `sha256:<64-hex>` trong `docker image inspect` | Định danh image config trong kho ảnh của Engine |
| Layer digest | `sha256:...` | Định danh một layer blob/dữ liệu; không thay cho manifest digest |

**Phân biệt quan trọng:** Digest hiển thị sau `docker pull` hoặc `docker push` thường là digest của **manifest hoặc image index trên registry**. Image ID local thường dựa trên **image configuration**. Chúng có thể đều bắt đầu bằng `sha256:` nhưng **không bắt buộc trùng nhau** và không thể hoán đổi tùy tiện.

### 4.1. Pull theo digest

Khi cần dùng đúng artifact đã duyệt, lấy digest **có thật** từ registry, lịch sử `docker push`, kết quả `docker pull` hoặc công cụ inspection tương ứng; sau đó dùng:

```bash
# Thay DIGEST_SHA256 bằng 64 chữ số hex thực tế đã xác minh.
docker pull ghcr.io/acme/api@sha256:DIGEST_SHA256
```

Lệnh minh họa ở trên **không chạy được nguyên văn** vì `DIGEST_SHA256` là placeholder và `ghcr.io/acme/api` chỉ là repository ví dụ. Một reference được pin hợp lệ có dạng `repository@sha256:` theo sau là checksum hex thực.

Dockerfile cũng có thể tham chiếu base image theo digest:

```dockerfile
# Cú pháp minh họa: thay phần checksum bằng digest hợp lệ từ registry.
FROM alpine@sha256:DIGEST_SHA256
```

Ghim digest giúp tránh bị đổi nội dung do tag di chuyển. Tuy nhiên, **nó không tự bảo đảm image an toàn** và cũng có nghĩa bạn **không tự động nhận bản vá mới**; cần cơ chế phát hiện bản cập nhật, kiểm tra provenance, lỗ hổng và chủ động nâng digest.

### 4.2. Image đa kiến trúc: một tag, nhiều bản thực thi

Nhiều image hiện nay là **multi-platform image**: cùng tag có thể trỏ đến một **image index** (Docker manifest list) chứa manifest riêng cho `linux/amd64`, `linux/arm64` và những platform khác.

```mermaid
flowchart TD
    TAG["Repository:tag<br/>acme/api:1.4.0"] --> IDX["Image index<br/>digest sha256:..."]
    IDX --> AMD["Manifest linux/amd64<br/>digest sha256:..."]
    IDX --> ARM["Manifest linux/arm64<br/>digest sha256:..."]
    AMD --> L1["Layers + config amd64"]
    ARM --> L2["Layers + config arm64"]
```

Do vậy, hai máy cùng pull `alpine:3.22` có thể nhận **binary/layers khác nhau phù hợp kiến trúc**, dù reference tag giống nhau. Nếu dùng digest của index, registry chọn manifest tương ứng với platform; nếu dùng digest của manifest dành riêng cho một platform, phải bảo đảm platform đó phù hợp với host hoặc có cơ chế chạy tương thích.

Kiểm tra một reference có thật trên registry:

```bash
docker buildx imagetools inspect alpine:3.22
docker pull --platform linux/amd64 alpine:3.22
```

Lệnh `imagetools inspect` đọc metadata trên registry, không nên hiểu là lệnh download toàn bộ image giống `pull`. Lệnh `--platform` giúp chọn biến thể mong muốn khi repository hỗ trợ; lựa chọn kiến trúc khác máy chạy không tự bảo đảm binary có thể khởi động nếu không có khả năng emulation/virtualization thích hợp.

## 5. Từ docker build đến docker tag, docker push và docker pull

Quy trình phát hành điển hình:

```mermaid
flowchart LR
    SRC["Source + Dockerfile"] --> B["docker build / buildx"]
    B --> L["Image ở local builder/Engine"]
    L --> T["docker tag<br/>đặt reference đích"]
    T --> P["docker push<br/>tải manifest/layer lên registry"]
    P --> R["Registry<br/>repository:tag"]
    R --> Q["docker pull<br/>tải về Engine khác"]
    Q --> RUN["docker run / Compose"]
```

**Các bước này độc lập:** `docker tag` chỉ gắn **một tên tham chiếu khác vào image đang có ở local**, không tự upload layer và không build lại; `docker push` mới gửi nội dung cần thiết đến registry; `docker pull` tải image từ registry về môi trường có quyền truy cập.

### 5.1. Gắn một tag mới cho image local

Ví dụ thực hành an toàn với một image công khai phổ biến:

```bash
# Có thể cần kết nối internet nếu image chưa được tải.
docker pull busybox:1.36

# Đặt hai tên khác cho cùng một image local.
docker tag busybox:1.36 local-lab/busybox-demo:0.1.0
docker tag busybox:1.36 local-lab/busybox-demo:dev

# Quan sát tên, tag và image ID.
docker image ls local-lab/busybox-demo
docker image inspect --format '{{.Id}}' local-lab/busybox-demo:0.1.0
docker image inspect --format '{{.Id}}' local-lab/busybox-demo:dev
```

Trong thí nghiệm, hai tag mới có **cùng image ID** vì chúng trỏ tới cùng image vừa được gắn tên. Docker không tạo hai bản sao vật lý đầy đủ của image chỉ vì gọi `docker tag` hai lần.

Ở đây `local-lab/busybox-demo` **vẫn là cú pháp repository theo Docker Hub mặc định**, dù bạn chỉ tạo tag ở local. Tên `local-lab` không tự chỉ định một registry chạy trên localhost. **Không chạy docker push** các tag này nếu không có quyền và chủ đích đưa chúng lên Docker Hub.

Kiểm tra metadata:

```bash
docker image inspect --format '{{json .RepoTags}}' local-lab/busybox-demo:0.1.0
docker image inspect --format '{{json .RepoDigests}}' local-lab/busybox-demo:0.1.0
docker image ls --digests local-lab/busybox-demo
```

`RepoTags` cho thấy các tên/tag local liên quan, còn `RepoDigests` và cột `DIGEST` có thể rỗng hoặc `<none>` cho một image chỉ build/tag tại local chưa có thông tin digest registry. Không tự tạo manifest digest bằng cách lấy `.Id` rồi ghép vào `repo@sha256:...`.

### 5.2. Đặt tên cho registry khác

Đặt một **reference local** cho registry riêng không cần kết nối registry ngay:

```bash
docker tag local-lab/busybox-demo:0.1.0 \
  registry.internal.example:5000/lab/busybox-demo:0.1.0

docker image ls registry.internal.example:5000/lab/busybox-demo
```

Lệnh trên chỉ thêm tên local. Nó **không chứng minh** registry `registry.internal.example:5000` tồn tại, đã đăng nhập, có quyền push hoặc hỗ trợ HTTP/TLS phù hợp.

### 5.3. Push lên registry thuộc quyền quản lý

Một chuỗi lệnh **minh họa**, yêu cầu registry thực, DNS/network, TLS, quyền repository và credentials hợp lệ:

```bash
# Đăng nhập vào registry của tổ chức; không ghi password vào command history.
docker login registry.internal.example:5000

# Phát hành image đã được kiểm thử, tag và push đúng đích.
docker push registry.internal.example:5000/lab/busybox-demo:0.1.0
```

**Không thực hiện phần push ở bài lab nếu không sở hữu registry đó.** Tên `registry.internal.example` chỉ là placeholder. Khi làm thật, cần xác minh đúng tổ chức/registry/repository/visibility và chính sách cho phép upload; một lệnh push sai có thể công bố artifact ngoài phạm vi mong muốn.

Nếu dùng token CI để đăng nhập, thay vì truyền mật khẩu trên dòng lệnh, có thể dùng:

```bash
# REGISTRY_TOKEN/REGISTRY_USER phải được CI cấp bằng cơ chế secret an toàn.
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.internal.example:5000 \
    --username "$REGISTRY_USER" --password-stdin
```

Docker có hỗ trợ cơ chế credential store/helper. Kiểm tra quyền và vị trí lưu credential của môi trường CI; tránh in token vào log, commit `config.json` của Docker hoặc cho job từ nguồn không tin cậy sử dụng quyền push.

### 5.4. Pull và chạy ở môi trường khác

Một máy có quyền truy cập registry có thể chạy:

```bash
docker pull registry.internal.example:5000/lab/busybox-demo:0.1.0
docker run --rm registry.internal.example:5000/lab/busybox-demo:0.1.0 echo ok
```

Đây là lệnh minh họa dựa trên một tag đã tồn tại. Đối với image ứng dụng thật, CI/CD nên ghi lại digest sau push, test image đã phát hành và dùng cùng artifact khi chuyển từ staging lên production thay vì build lại từ source tại mỗi môi trường.

### 5.5. Buildx và nơi xuất image

Với Docker Buildx, một lệnh build chưa chắc tự tải kết quả vào **local Docker Engine image store**. Cách export phụ thuộc driver và output:

```bash
# Build single-platform và nạp kết quả vào image store local nếu builder hỗ trợ.
docker buildx build --platform linux/amd64 \
  --load -t local-lab/app:1.0.0 .

# Build và đẩy trực tiếp lên registry có quyền, thường dùng trong CI.
docker buildx build --platform linux/amd64,linux/arm64 \
  --push -t registry.internal.example:5000/team/app:1.0.0 .
```

Hai lệnh cần **Dockerfile và build context có thật**; lệnh thứ hai còn cần build đa nền tảng, builder có khả năng build các platform đích và registry đích có quyền ghi. **Không chạy lệnh --push** với registry minh họa ở trên.

Khi dùng `--push`, Buildx xuất image trực tiếp sang registry; nó không cần thực hiện một lệnh `docker tag` riêng nếu reference đích đã được đặt trong `-t`. Đây là lý do tên image có vai trò quan trọng ngay từ lúc build.

## 6. Registry và repository có các giới hạn về quyền và bảo mật

**Tên repository không phải quyền truy cập.** Một đường dẫn `mycompany/payments-api` không tự bảo đảm chỉ nhân viên công ty mới kéo được image; quyền phụ thuộc cấu hình registry, namespace, repository visibility và chính sách xác thực.

| Chủ đề | Điều cần kiểm tra |
| --- | --- |
| Public/private repository | Ai có quyền xem manifest và tải layers? |
| Pull permission | Runtime/CI cần token read-only hay login không? |
| Push permission | Chỉ pipeline phát hành được phép ghi tag và manifest? |
| TLS/registry trust | Hostname và certificate có đáng tin? Có dùng HTTPS hợp lệ? |
| Tag overwrite | Registry có cho ghi đè hoặc xóa tag đã phát hành không? |
| Retention | Tag cũ, manifest và blobs bị giữ/xóa theo chính sách nào? |
| Scanner/signature/SBOM | Artifact có được quét, xác thực nguồn và đáp ứng policy triển khai? |
| Multi-platform support | Registry/index hỗ trợ những OS/architecture cần thiết? |

Docker mặc định sử dụng HTTPS cho registry thông thường; với registry tự ký CA, nên cài đặt trust cho đúng Docker daemon/builder hoặc dùng giải pháp TLS được tổ chức phê duyệt. Không tùy tiện cấu hình `insecure-registries` hay bỏ xác thực TLS để làm một lệnh push chạy qua, vì có thể làm lộ credential hoặc tạo cơ hội can thiệp lưu lượng.

**Docker context/daemon:** Khi thao tác với Docker Engine từ xa, đường dẫn registry được phân giải và kết nối theo cơ chế daemon/builder. `localhost:5000` không phải lúc nào cũng trỏ đến máy CLI của bạn; nó có thể là loopback của máy Engine/VM/builder. Cần xác minh đường mạng trước khi thử private registry trên localhost.

## 7. Image reference được sử dụng ở đâu?

Cùng một cách định danh xuất hiện ở nhiều nơi trong Docker:

### Trong Dockerfile

```dockerfile
# Base image từ Docker Hub, có tag rõ ràng.
FROM python:3.13-slim

WORKDIR /app
COPY . .
CMD ["python", "app.py"]
```

`FROM python:3.13-slim` tương đương tham chiếu repository `docker.io/library/python` với tag `3.13-slim`, không có nghĩa Python interpreter được tải trực tiếp từ GitHub. Với production, cân nhắc pin digest và quản lý cập nhật định kỳ.

### Trong docker run

```bash
docker run --rm busybox:1.36 echo hello
```

Docker Engine tạo container từ image local phù hợp, hoặc có thể pull theo chính sách/thiết lập nếu chưa có. Lệnh `docker run` không mặc định kiểm tra registry mỗi lần chạy để xem tag local có đổi chưa; nếu cần mới nhất theo tag, hãy dùng `docker pull` hoặc cơ chế pull policy phù hợp trước khi tạo container mới.

### Trong Docker Compose

```yaml
services:
  api:
    image: ghcr.io/acme/payments-api:1.4.0
    restart: unless-stopped
```

Compose dùng reference này để biết image nào được kéo/chạy theo pull policy và cấu hình triển khai. Tên `image:` không tự cấp quyền registry; môi trường triển khai vẫn phải có credential thích hợp nếu repository private.

### Trong CI/CD

```text
Git commit / CI job
    → docker buildx build -t REGISTRY/REPO:VERSION --push
    → ghi lại digest do registry trả về
    → kiểm tra/chứng thực artifact
    → deploy REGISTRY/REPO@sha256:<digest-đã-xác-minh>
```

Không nhầm **image version** với **application release**: một lần build từ cùng source có thể cho digest khác nếu base, dependency hoặc môi trường build khác. Tag cần kèm metadata provenance thích hợp để nhóm biết *image nào thực sự được triển khai*.

## 8. Sai lầm thường gặp khi đọc và viết tên image

| Câu viết hoặc thao tác | Vấn đề | Cách hiểu/khắc phục |
| --- | --- | --- |
| `docker pull app` | Tự dùng Docker Hub và `latest`; có thể không đúng image riêng | Chỉ định registry, namespace, repository và tag theo nguồn đã duyệt |
| `docker pull team/app:1.0` | `team` có thể là namespace Docker Hub, không phải host mạng nội bộ | Viết rõ hostname registry, ví dụ `registry.example.com/team/app:1.0` |
| `docker pull https://registry.example.com/team/app:1.0` | Nhầm URL và image reference | Bỏ `https://` khỏi tên image |
| `registry.example.com:5000/team/app:1.0` | Có hai dấu hai chấm với hai vai trò | `:5000` là cổng registry; `:1.0` là tag |
| `docker tag app:1.0 repo:prod` rồi cho rằng đã deploy | Tag local không upload hay chạy lại container | Push image, pin digest, triển khai đúng pipeline |
| `latest` luôn mới nhất | Tag có thể không tồn tại hoặc trỏ bản bất kỳ | Chọn tag có chính sách phát hành rõ và pin digest khi cần |
| `myteam/app:stable` | Tên nghe có vẻ ổn định nhưng tag có thể bị di chuyển | Lưu digest đã phê duyệt và chính sách ghi đè |
| `RepoDigests` rỗng cho image local | Không có metadata registry digest thích hợp | Không dùng image ID local thay manifest digest |
| `repo@sha256:...` được pin | Bảo đảm nội dung manifest/index, **không bảo đảm an toàn** | Kiểm tra nguồn, signatures, scan, cập nhật định kỳ |
| Pull tag đúng nhưng chạy lỗi `exec format error` | Sai OS/CPU architecture hoặc binary trong image không tương thích | Inspect platform, image index, `--platform`, build lại đúng kiến trúc |

## 9. Chẩn đoán lỗi pull, push và reference

| Lỗi/hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `invalid reference format` | Tên sai cú pháp: có scheme URL, ký tự/cấu trúc không hợp lệ | Kiểm tra chính xác `registry/repository:tag`, bỏ `https://` |
| `repository name must be lowercase` | Đường dẫn image repository có chữ hoa | Dùng repository path chữ thường; tag có thể dùng các ký tự cho phép |
| `manifest unknown` / `not found` | Repository/tag/digest không tồn tại hoặc chưa được push | Kiểm tra registry, namespace, tag, digest và chính sách visibility |
| `pull access denied` / `repository does not exist` | Sai tên hoặc không được cấp quyền đọc | Xác nhận tên đầy đủ, `docker login` đúng registry và repository ACL |
| `unauthorized: authentication required` | Thiếu/hết hạn credentials | Dùng credential/token hợp lệ với quyền tối thiểu |
| `denied: requested access to the resource is denied` khi push | Account/token không có quyền ghi, namespace sai | Xác minh owner/namespace và quyền push của pipeline |
| `x509: certificate signed by unknown authority` | Docker daemon/builder không tin CA của registry | Cấu hình CA trust đúng cách; không tắt TLS tùy tiện |
| `no such host` | DNS registry host sai hoặc DNS trong môi trường Engine không phân giải | Kiểm tra hostname/context, DNS, VPN/network policy |
| `connection refused` | Registry/cổng không chạy hoặc route/firewall sai | Kiểm tra cổng, HTTPS/TLS, firewall, proxy, daemon location |
| `no matching manifest for linux/arm64` | Tag không có biến thể platform được yêu cầu | Kiểm tra `imagetools inspect` và build/publish platform thích hợp |
| `toomanyrequests` / HTTP 429 | Đụng giới hạn pull/rate limit của registry | Kiểm tra chính sách nhà cung cấp, cơ chế auth/cache và retry có kiểm soát |
| Image trong `docker image ls` nhưng pull báo không thấy | Tag local chưa được push hoặc registry đích không giống | Phân biệt local image store với remote registry, xem image reference |

### 9.1. Quy trình điều tra ngắn

1. **Đọc nguyên reference:** có registry host hay đang mặc định `docker.io`? Có đủ namespace, repository và tag/digest chưa?
2. **Kiểm tra trạng thái local:** `docker image ls`, `docker image inspect`, `docker context show` để tránh nhầm Docker daemon.
3. **Phân biệt lỗi mạng và quyền:** DNS, TLS/certificate, kết nối registry, token pull/push, repository visibility.
4. **Kiểm tra manifest và platform:** tag có tồn tại? `docker buildx imagetools inspect REFERENCE` có danh sách platform phù hợp?
5. **Kiểm tra tag và digest:** tag đã bị ghi đè chưa? Có deploy cùng digest đã phát hành không?
6. **Bảo vệ log:** không dán credential, header/token, output registry bí mật hoặc toàn bộ Docker config lên kênh công khai để nhờ debug.

## 10. Bài lab kiểm tra tag local mà không cần quyền push

Thực hiện trên Docker Engine dùng cho học tập. Yêu cầu duy nhất là có `busybox:1.36` (hoặc quyền pull nó từ Docker Hub):

```bash
# 1. Lấy image và đặt thêm hai tag chỉ ở local
docker pull busybox:1.36
docker tag busybox:1.36 local-lab/hello:1.0
docker tag busybox:1.36 local-lab/hello:stable

# 2. Xem các tên cùng tham chiếu một image ID
docker image ls local-lab/hello
docker image inspect --format '{{.Id}}' local-lab/hello:1.0
docker image inspect --format '{{.Id}}' local-lab/hello:stable

# 3. Dùng từng tag chạy cùng lệnh
docker run --rm local-lab/hello:1.0 echo version-1
docker run --rm local-lab/hello:stable echo stable

# 4. Tạo reference chỉ để quan sát cách ghi registry:port
docker tag local-lab/hello:1.0 localhost:5000/lab/hello:1.0
docker image ls localhost:5000/lab/hello
```

**Quan sát:** Cả ba reference mới tạo ở local có thể trỏ cùng image ID. Reference `localhost:5000/lab/hello:1.0` chưa hề được push vào một registry đang chạy trên cổng 5000; đó mới chỉ là một tag local, không tạo registry server.

**Dọn đúng những tag được tạo trong bài lab** (không xóa `busybox:1.36` dùng chung):

```bash
docker image rm local-lab/hello:1.0 local-lab/hello:stable \
  localhost:5000/lab/hello:1.0
```

Thao tác xóa tag có thể thất bại nếu còn container tham chiếu hoặc một tác nhân khác dùng image; chỉ dọn đối tượng bạn vừa tạo. Không cần chạy `docker image prune -a` hoặc `docker system prune` để hoàn thành bài.

### 10.1. Bài tập nâng cao (chỉ khi có registry thử nghiệm của riêng bạn)

Nếu đã có registry riêng mà bạn **được phép push**, hãy:

1. Chọn một namespace/repository dành riêng cho bài lab, không dùng tên ứng dụng production.
2. Tag image `busybox:1.36` sang `REGISTRY_HOST:PORT/NAMESPACE/REPOSITORY:VERSION`, thay toàn bộ các phần bằng giá trị thật.
3. Đăng nhập an toàn bằng credential chỉ có quyền cần thiết, push một tag test.
4. Xem digest ghi nhận sau push; so sánh với image ID ở local để giải thích vì sao hai giá trị không phải cùng loại định danh.
5. Từ một Docker Engine khác có quyền, pull theo tag và sau đó theo digest đã nhận được. Xác nhận khả năng chạy đúng platform.
6. Xóa tag test theo chính sách registry khi đã kết thúc và thu hồi token tạm nếu có.

## 11. Câu hỏi tự kiểm tra

1. Hãy phân tích `registry.company.example:5443/platform/order-service:2026.11.30`: đâu là registry host, cổng, repository path, namespace và tag?
2. `alpine` tương đương reference nào khi Docker áp dụng các giá trị mặc định? Namespace `library` có vai trò gì?
3. Vì sao `team/app:1.0` không nhất thiết chỉ registry nội bộ có hostname `team`?
4. `docker tag` có upload image hay sao chép thêm tất cả layer không? Lệnh nào mới gửi image lên registry?
5. Vì sao `latest` không bảo đảm ứng dụng đang chạy là bản mới nhất hoặc bản ổn định?
6. Một repository chứa tag `1.4.0`, `stable` và `latest`. Ba tag có nhất thiết là ba image khác nhau không?
7. Khi nào nên dùng `repository@sha256:...` thay vì `repository:tag`? Đổi lại cần duy trì hoạt động cập nhật bảo mật nào?
8. Image ID local, manifest digest và layer digest cùng bắt đầu `sha256:`; vì sao không hoán đổi chúng tùy ý?
9. Vì sao một tag có thể hoạt động trên `linux/amd64` nhưng lỗi `no matching manifest` trên `linux/arm64`?
10. Một image xuất hiện trong `docker image ls` nhưng đội vận hành ở máy khác không pull được. Hãy đưa ra các khả năng về tên, push, xác thực và registry network.
11. Vì sao tên repository và tag không tự bảo đảm quyền truy cập hoặc tính đáng tin của image?
12. Khi deploy, việc lưu lại digest sau push giúp bạn truy vết incident và rollback chính xác hơn ra sao?

## Tài liệu tham khảo

- [Docker CLI — docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): cấu trúc registry, namespace, repository, tag và mặc định Docker Hub.
- [Docker CLI — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pull theo tag/digest, pull từ registry khác, lựa chọn platform.
- [Docker CLI — docker image push](https://docs.docker.com/reference/cli/docker/image/push/): upload image và các tags lên registry.
- [Docker CLI — docker image ls](https://docs.docker.com/reference/cli/docker/image/ls/): image local, cột tag, image ID và digest.
- [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): quản lý đăng nhập và credential.
- [Docker Docs — Share your image on Docker Hub](https://docs.docker.com/learn/content/share-your-image-on-docker-hub/): cách đọc registry, namespace, repository và tag trong tên đầy đủ.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/): digest của manifest và image index đa nền tảng.
- [Docker CLI — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xem manifests và danh sách platform trên registry.
- [Docker Docs — OCI image and distribution](https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-registry/): vai trò registry trong việc lưu trữ và phân phối container images.
