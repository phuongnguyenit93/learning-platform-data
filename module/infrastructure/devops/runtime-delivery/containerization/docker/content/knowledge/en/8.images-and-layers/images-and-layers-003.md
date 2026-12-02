# Image ID, tag và digest khác nhau thế nào

## 1. Vì sao một Docker image có nhiều định danh?

Một nhóm triển khai ứng dụng từ `registry.example.com/team/api:prod`. Tuần sau, tên `:prod` vẫn giữ nguyên nhưng bản ứng dụng đã khác. Trên Docker host, `docker image inspect` hiện một chuỗi `sha256:...`; trong registry lại hiện một chuỗi SHA-256 khác. Điều này có thể hoàn toàn đúng: **tag, Image ID và digest xác định những đối tượng khác nhau**.

Trong chương **Image và layer** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, hiểu ba khái niệm này là nền tảng cho Docker Engine, đóng gói bằng Dockerfile/BuildKit, quản lý các lớp filesystem, phát hành qua registry, triển khai bằng Compose và bảo mật chuỗi cung ứng.

- **Tag** là tên tham chiếu dễ đọc, ví dụ `nginx:alpine` hoặc `team/api:1.4.2`. Tag có thể được trỏ sang nội dung mới.
- **Image ID** định danh **image configuration** (config JSON) của image, thường ở dạng `sha256:<64 ký tự hex>`. Docker dùng nó để nhận diện image tại local image store.
- **Digest** trong `repository@sha256:...` thường là hash của **image manifest** hoặc **image index** trên registry, dùng để pin nội dung artifact.

Sau bài học, bạn có thể đọc và giải thích ba giá trị qua CLI, hiểu vì sao chúng khác nhau, xử lý tình huống image đa nền tảng, và chọn tham chiếu đáng tin cậy cho CI/CD, triển khai, audit và rollback.

> Chuỗi có dấu giữ chỗ như `<64 ký tự hex>` chỉ là ký hiệu minh họa; không phải digest có thể đưa nguyên văn vào Docker CLI. Bài thực hành giả định Docker Engine kết nối được và có quyền pull image công khai.

## 2. So sánh ba loại định danh

| Tiêu chí | Tag | Image ID | Digest registry |
| --- | --- | --- | --- |
| Ví dụ | `alpine:3.21` | `sha256:abc...` | `alpine@sha256:def...` |
| Định danh | Tên tham chiếu repository/image | Nội dung JSON **image config** | Nội dung **manifest** hoặc **image index** |
| Mutable? | **Có**: tag có thể trỏ sang image mới | Nội dung config đổi thì hash phải đổi | Nội dung manifest/index đổi thì digest phải đổi |
| Xem bằng Docker CLI | `docker image ls`, `.RepoTags` | IMAGE ID, `.Id` trong inspect | `docker pull`, `.RepoDigests`, `image ls --digests` |
| Phù hợp để | Đặt tên phiên bản và nhánh phát hành | So sánh image config cục bộ | Pin artifact đã publish, audit, triển khai |
| Điểm hạn chế | Cùng tên có thể là build khác | Không là tham chiếu manifest để pull từ registry | Không tự xác thực người tạo hoặc độ an toàn |

Trong bảng, `abc...` và `def...` là viết tắt, không phải checksum hợp lệ. Docker thường rút ngắn cột **IMAGE ID** khi hiển thị; phải dùng `docker image inspect --format '{{.Id}}'` để xem giá trị đầy đủ trước khi so sánh.

## 3. Cấu trúc image: manifest, config và các layer

Theo định dạng OCI/Docker, một image dành cho platform cụ thể có ba loại dữ liệu quan trọng:

1. **Image manifest**: tài liệu JSON mô tả config và danh sách layer blobs qua digest, kích thước và media type.
2. **Image config**: JSON chứa `Env`, `Cmd`, `Entrypoint`, `User`, `WorkingDir`, OS/architecture, lịch sử build và `rootfs.diff_ids`.
3. **Filesystem layer blobs**: nội dung filesystem theo lớp, thường được truyền qua registry ở dạng nén. Runtime kết hợp các lớp với writable layer riêng của container.

Một repository cũng có thể phát hành **image index/manifest list** để gom nhiều manifest theo platform, chẳng hạn `linux/amd64` và `linux/arm64`.

```mermaid
flowchart TD
    Tag["repository:tag\nTên có thể thay đổi"] --> Index{"Đối tượng registry"}
    Index -->|Đa nền tảng| List["OCI image index\nDigest của index"]
    Index -->|Một nền tảng| ManifestA["Manifest AMD64\nDigest của manifest"]
    List --> ManifestA
    List --> ManifestB["Manifest ARM64\nDigest khác"]
    ManifestA --> ConfigA["Config JSON AMD64\nDigest = Image ID"]
    ManifestA --> LayersA["Compressed layer blobs\nDigests riêng"]
    ManifestB --> ConfigB["Config JSON ARM64\nDigest = Image ID"]
    ManifestB --> LayersB["Compressed layer blobs\nDigests riêng"]
```

**Điểm mấu chốt:** không phải mọi `sha256:...` đều được tính trên cùng nội dung. Digest của manifest là hash của **manifest JSON**, Image ID là hash của **config JSON**, còn digest của layer trong manifest thường là hash của **blob đã nén**.

Ví dụ cấu trúc manifest đã rút gọn:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:<config-digest>",
    "size": 1800
  },
  "layers": [{
    "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
    "digest": "sha256:<compressed-layer-digest>",
    "size": 600000
  }]
}
```

Đây là ví dụ **không hợp lệ để push** do dùng các placeholder digest. Nó giúp bạn nhận ra manifest **tham chiếu đến** config và layers nhưng bản thân manifest cũng có digest riêng.

Image config lưu `rootfs.diff_ids`, tức các checksum của nội dung layer **chưa nén**. Chúng thường khác layer blob digest đã nén trong manifest. Lệnh `docker image inspect --format '{{json .RootFS.Layers}}'` hiển thị những DiffID này; không nên so sánh trực tiếp với layer digest của manifest.

Cũng cần nhớ: một số lệnh Dockerfile như `ENV`, `USER` hoặc `CMD` có thể thay config mà không tạo filesystem layer mới. Thay config khiến Image ID có thể đổi dù dữ liệu filesystem giống nhau. Đổi tag, trái lại, không sửa config hoặc layers.

## 4. Image ID: định danh nội dung config

### 4.1. Quan sát Image ID local

```bash
docker pull alpine:3.21

# Docker rút ngắn cột IMAGE ID khi hiển thị.
docker image ls alpine

# Giá trị đầy đủ.
docker image inspect --format '{{.Id}}' alpine:3.21
```

Giá trị đầy đủ thường có dạng:

```text
sha256:<64-hex-character-config-digest>
```

Một image có thể có nhiều tag với **cùng Image ID**. Hãy thử tạo hai tham chiếu local:

```bash
docker image tag alpine:3.21 image-identity-lab:dev
docker image tag alpine:3.21 image-identity-lab:qa

docker image inspect --format '{{.Id}}' image-identity-lab:dev
docker image inspect --format '{{.Id}}' image-identity-lab:qa
docker image ls image-identity-lab
```

Hai lệnh inspect sẽ trả cùng Image ID vì `docker image tag` chỉ gán thêm tên cho image đã có; nó không build thêm lớp nào và cũng không tự push image lên registry.

Dọn các tag thử nghiệm:

```bash
docker image rm image-identity-lab:dev
docker image rm image-identity-lab:qa
```

Gỡ tag không nhất thiết xóa image/layers vì `alpine:3.21` và các tham chiếu khác vẫn có thể sử dụng chúng. Không dùng `docker image prune -a` để dọn bài lab vì lệnh đó có thể tác động image khác.

### 4.2. Image ID khác Container ID

Một image có thể tạo nhiều container với **Container ID khác nhau**:

```bash
docker create --name imageid-a alpine:3.21 sleep 60
docker create --name imageid-b alpine:3.21 sleep 60

docker inspect --format \
  'container={{.Id}} image={{.Image}}' imageid-a

docker inspect --format \
  'container={{.Id}} image={{.Image}}' imageid-b

docker rm imageid-a imageid-b
```

`.Id` của hai container khác nhau; `.Image` thường cùng là Image ID của image gốc. Container có vòng đời, writable layer và cấu hình runtime riêng. Không dùng **Container ID** làm định danh image phát hành.

### 4.3. Khi nào dùng Image ID?

Image ID hữu ích để so sánh hai tag **trên cùng host**, xác định image config mà container được tạo từ đó, phát hiện thay đổi metadata sau build hoặc điều tra local image store. Nhưng Image ID không bao gồm tên repository, không tự là manifest/index digest, nên không phải lựa chọn chuẩn để host khác pull image mới từ registry.

## 5. Tag: tên dễ đọc nhưng có thể di chuyển

Cấu trúc tham chiếu quen thuộc:

```text
[registry[:port]/][namespace/]repository[:tag]
```

Ví dụ `nginx:alpine`, `alpine:3.21`, `registry.example.com/team/api:1.4.2`, `registry.example.com/team/api:prod`.

Một tag `1.4.2` hay `prod` mang ý nghĩa do nhóm phát hành quy định; Docker không tự bảo đảm tag bất biến hoặc tương ứng một phiên bản mã nguồn cụ thể.

### 5.1. `latest` không phải “phiên bản mới nhất”

`docker pull alpine` thường tương đương yêu cầu tag `alpine:latest`. Docker không duyệt mọi tag rồi chọn phiên bản có số lớn nhất. `latest` có thể bị cập nhật như các tag khác; nó không chứng minh tính mới, tính ổn định hay mức độ an toàn.

### 5.2. Cùng tag, hai thời điểm có thể khác artifact

| Thời điểm | Tên image | Đối tượng mà registry gắn |
| --- | --- | --- |
| Thứ Hai | `team/api:prod` | Build A |
| Thứ Ba | `team/api:prod` | Build B |
| Thứ Tư | `team/api:prod` | Build B, nhưng host chưa pull lại có thể vẫn giữ A |

`docker pull repo:tag` có thể cập nhật local tag theo nội dung registry hiện tại. `docker run repo:tag` có thể dùng image đã có local theo pull policy, thường không nhất thiết hỏi lại registry khi image tồn tại.

```bash
# Yêu cầu kiểm tra/pull từ registry trước khi chạy image lab.
docker run --rm --pull=always alpine:3.21 cat /etc/alpine-release
```

`--pull=always` không biến tag thành bất biến; nó chỉ tác động cách Docker tìm image ở thời điểm chạy.

### 5.3. Thay tag không tự cập nhật container

Một container đã được tạo vẫn dùng image/config lúc tạo, kể cả khi tag local được gán lại sang image mới. `docker restart` không rebuild hoặc cập nhật image. Muốn triển khai bản mới cần tạo container mới từ artifact phù hợp, bảo toàn volume và cấu hình cần thiết rồi kiểm tra hoạt động. Trong Compose, `docker compose restart` cũng không thay thế một lần deploy/tái tạo container bằng image mới.

## 6. Digest: tham chiếu nội dung manifest/index trên registry

Một tham chiếu pin digest có dạng:

```text
registry.example.com/team/api@sha256:<64-hex>
```

Trong trường hợp phổ biến, chuỗi sau `@` định danh **manifest** hoặc **image index** mà registry phân phối. Cách phân biệt:

```text
Image ID           = sha256( image config JSON )
Manifest digest    = sha256( manifest JSON bytes )
Image index digest = sha256( image index JSON bytes )
Layer blob digest  = sha256( compressed layer content )
RootFS DiffID      = sha256( uncompressed layer content )
```

Vì đối tượng được hash khác nhau, **Image ID không cần bằng registry digest**. Không tự ghép `repo@<image-id>` rồi coi đó là manifest digest để pull.

### 6.1. Xem RepoDigests

```bash
docker pull alpine:3.21

docker image inspect --format '{{.Id}}' alpine:3.21
docker image inspect --format '{{json .RepoTags}}' alpine:3.21
docker image inspect --format '{{json .RepoDigests}}' alpine:3.21
docker image ls --digests alpine
```

`.RepoDigests` chứa các tham chiếu `repository@sha256:...` đã được Docker ghi nhận. Image mới build local có thể hiện `RepoDigests=[]` và `docker image ls --digests` hiện `<none>` trong cột DIGEST. **Đó không có nghĩa image thiếu Image ID hoặc không chạy được.**

Khi `docker pull` in `Digest: sha256:...`, giá trị này thường định danh đối tượng manifest/index lấy từ registry. Để biết đó là index đa nền tảng hay manifest riêng, cần xem registry metadata.

### 6.2. Mutable tag và immutable digest

Giả sử `team/api:prod` ban đầu gắn với digest D1, sau đó bị đổi sang D2:

- `team/api:prod` hiện trỏ D2.
- `team/api@sha256:D1` vẫn xác định nội dung cũ, **nếu registry còn giữ và cho phép truy xuất**.
- `team/api@sha256:D2` xác định nội dung mới.
- Container đang chạy từ D1 không tự đổi sang D2.

Digest pin xác định artifact, nhưng không bảo đảm registry giữ artifact vĩnh viễn. Retention/garbage collection có thể khiến rollback theo digest thất bại nếu đối tượng đã bị xóa.

Một số registry có tính năng **immutable tag** để chặn ghi đè tag release. Đó là **chính sách registry**, không phải tính chất vốn có của tag. Ghi digest vẫn có ích cho audit.

## 7. Multi-platform: cùng index digest, khác Image ID

Một image release có thể có `linux/amd64` và `linux/arm64` dưới cùng một tag, thông qua **OCI image index** trỏ tới các manifest theo platform.

```mermaid
flowchart TD
  Index["team/api:1.4\nrepo@sha256:INDEX"] --> List["OCI index\nMột digest chung"]
  List --> AMD["Manifest AMD64\nDigest M_amd64"]
  List --> ARM["Manifest ARM64\nDigest M_arm64"]
  AMD --> CfgAMD["Config AMD64\nImage ID C_amd64"]
  ARM --> CfgARM["Config ARM64\nImage ID C_arm64"]
```

Khi hai host pull cùng **index digest**:

- Host AMD64 thường nhận manifest, config và layers của AMD64.
- Host ARM64 thường nhận manifest, config và layers của ARM64.
- Hai host có thể cùng tham chiếu **một index digest** trong khi Image ID khác nhau.

Đây là hành vi đúng của image đa nền tảng, không chứng minh hai host đã deploy nhầm release.

```bash
# Xem platform thực tế của image cục bộ.
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' alpine:3.21

# Xem index/manifest từ registry, cần Buildx và mạng.
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Index có thể bao gồm descriptor dành cho attestation/metadata ngoài manifest thực thi; phải xem media type và platform khi đọc danh sách.

| Tham chiếu | Điều được cố định | Ý nghĩa khi chạy đa kiến trúc |
| --- | --- | --- |
| `repo:1.4` | Chỉ tên tag, có thể di chuyển | Chọn platform từ index mà tag hiện trỏ đến |
| `repo@sha256:INDEX` | Nội dung index | Chọn manifest theo platform trong index đã pin |
| `repo@sha256:M_amd64` | Manifest AMD64 cụ thể | Có thể không phù hợp host ARM64 |
| Image ID `sha256:C_amd64` | Config image local | Không tự là repository reference để pull |

Các ký hiệu INDEX, M_amd64 và C_amd64 là tên tượng trưng, không phải digest hợp lệ. Với release chạy trên nhiều kiến trúc, pin **index digest** thường giúp xác định rõ tập các biến thể được phát hành.

## 8. Thực hành phân biệt Image ID, tag và RepoDigests

Bài thực hành dùng Docker Engine được phép sử dụng và chỉ thêm/xóa tên tag local dành riêng cho bài lab. Không cần quyền push lên registry. Nếu image đã có sẵn, bạn vẫn có thể inspect mà không cần pull lại.

### Bước 1 — Pull và quan sát cột Docker image

```bash
docker version
docker pull alpine:3.21
docker image ls --digests alpine
```

Ghi lại các cột `REPOSITORY`, `TAG`, `DIGEST` và `IMAGE ID`. Hãy lưu **giá trị thực** tại máy thay vì sử dụng digest sao chép từ một bài viết, bởi registry có thể cập nhật nội dung tag.

### Bước 2 — So sánh ID và RepoDigests

```bash
docker image inspect \
  --format 'id={{.Id}}' alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}}' alpine:3.21

docker image inspect \
  --format 'digests={{json .RepoDigests}}' alpine:3.21

docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}}' alpine:3.21
```

Quan sát: `.Id` xác định config image local; `.RepoDigests` có thể chứa digest của manifest hoặc image index. Hai chuỗi không nhất thiết bằng nhau.

### Bước 3 — Thêm hai tag không tạo thêm image

```bash
docker image tag alpine:3.21 identity-lab:dev
docker image tag alpine:3.21 identity-lab:qa

docker image inspect --format '{{.Id}}' identity-lab:dev
docker image inspect --format '{{.Id}}' identity-lab:qa

docker image ls identity-lab
```

Hai tag mới cùng trỏ đến một Image ID. Nếu số lượng filesystem layer không thay đổi, đó là kết quả mong đợi: gán tên tag mới không tạo layer.

### Bước 4 — Xem filesystem layer DiffIDs

```bash
docker image inspect \
  --format '{{json .RootFS.Layers}}' \
  identity-lab:dev

docker image history identity-lab:dev
```

`.RootFS.Layers` thường liệt kê **DiffID của layer chưa nén**. `docker image history` mô tả lịch sử lệnh/metadata, không bảo đảm mỗi dòng tương ứng đúng một filesystem layer. Đừng nhầm hai loại thông tin.

### Bước 5 — Gỡ chỉ các tag lab

```bash
docker image rm identity-lab:dev
docker image rm identity-lab:qa

docker image inspect --format '{{.Id}}' alpine:3.21
```

Image `alpine:3.21` gốc thường vẫn tồn tại. Nếu Docker báo đối tượng đang được sử dụng, kiểm tra tham chiếu trước khi quyết định thao tác khác; tránh `image prune -a` hoặc ép xóa những image phục vụ công việc ngoài lab.

### Bước 6 — Quan sát index tại registry

Nếu có Buildx và kết nối registry:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

So sánh digest hiển thị trên registry, danh sách platform và Image ID của image cục bộ. Nếu Buildx không được cài, ghi nhận giới hạn môi trường; có thể hoàn thành năm bước đầu mà không cần bước này.

**Kết quả mong đợi:** Bạn giải thích được lý do tag khác nhau nhưng Image ID giống nhau, vì sao Image ID khác registry digest, và vì sao một image index có thể tương ứng nhiều Image ID theo platform.

## 9. Build, tag, push: định danh nào xuất hiện ở bước nào?

Một pipeline build và phát hành thường diễn ra theo chuỗi:

```mermaid
flowchart LR
  A["Source + Dockerfile"] --> B["BuildKit build"]
  B --> C["Test và scan"]
  C --> D["Tag phiên bản"]
  D --> E["Push registry"]
  E --> F["Ghi manifest/index digest"]
  F --> G["Deploy repo@digest"]
  G --> H["Audit + rollout verification"]
```

Ở mỗi chặng:

- **Build**: Docker/BuildKit tạo các layer và image config. Nếu image được load vào local Docker Engine, có thể dùng Image ID để nhận diện nó.
- **Tag**: đặt tên dễ đọc, ví dụ `registry.example.com/team/api:1.4.2`. Đây là tham chiếu local cho đến khi được push.
- **Push**: registry nhận manifest hoặc image index và các blob cần thiết; artifact có **digest của manifest/index được publish**.
- **Deploy**: môi trường đích pull theo `repository@digest` để xác định chính xác đối tượng mà release đã phê duyệt.

Điểm cần tránh là lấy **Image ID cục bộ** của một job build rồi tự coi nó là **digest của registry**. Trong trường hợp Buildx xây dựng đa nền tảng, có thể push một **image index** trực tiếp; không nhất thiết tất cả platform đều được load vào local image store.

### 9.1. Một Dockerfile minh họa sự khác nhau giữa thay config và thay tag

Trong một thư mục lab riêng, tạo Dockerfile:

```dockerfile
FROM alpine:3.21
LABEL org.example.lesson="identity"
CMD ["sh", "-c", "echo image ready"]
```

Build và inspect:

```bash
docker build -t identity-build-lab:1.0 .
docker image inspect --format '{{.Id}}' identity-build-lab:1.0

docker image tag identity-build-lab:1.0 identity-build-lab:stable
docker image inspect --format '{{.Id}}' identity-build-lab:stable
```

Hai tag cùng Image ID. Nếu sửa giá trị `LABEL` rồi **build lại** vào cùng tag, config có thể đổi và Image ID mới cũng đổi. Việc dùng tag giống nhau không bảo đảm bản build giống nhau. Với reproducible builds, tính tái lập còn phụ thuộc base image, input, toolchain, metadata/timestamp, cấu hình và quy trình build.

Dọn tên lab khi xong:

```bash
docker image rm identity-build-lab:stable
docker image rm identity-build-lab:1.0
```

### 9.2. Registry digest sau push quan trọng thế nào?

Giả sử pipeline đã publish `registry.example.com/team/api:1.4.2`. Cần ghi lại:

| Thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| Repository và tag | `team/api:1.4.2` | Nhận diện phiên bản dễ đọc |
| Manifest/index digest đã publish | `sha256:...` đầy đủ | Pin đúng artifact từ registry |
| Platform được build | `linux/amd64`, `linux/arm64` | Chứng minh các biến thể được hỗ trợ |
| Source commit/build ID | Commit hoặc mã build CI | Truy ngược source/toolchain |
| Chứng cứ kiểm thử, scan, chữ ký | Artifact CI và attestation | Xác minh chính sách phát hành |

Một số registry hỗ trợ **immutable tag** để cấm ghi đè `1.4.2`. Đây là chính sách registry, không phải quy tắc bắt buộc của Docker tag; vẫn nên ghi digest khi phát hành.

## 10. Chọn tag hay digest khi triển khai bằng Docker Compose

### 10.1. Môi trường phát triển

Với development, tag dễ đọc thường thuận tiện:

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    ports:
      - "127.0.0.1:8080:8080"
```

Tag `dev` có thể thay đổi sau mỗi lần push. Việc kéo image mới và tái tạo container phụ thuộc thao tác triển khai và pull policy. Chỉ `docker compose restart` container hiện có sẽ **không tự thay thế image**.

### 10.2. Môi trường cần khả năng truy vết

Trong deployment đã phê duyệt, có thể dùng reference **repository@digest**:

```yaml
services:
  api:
    # Thay placeholder bằng digest thực đã xác nhận từ registry.
    image: "registry.example.com/team/api@sha256:<64-hex-digest>"
    ports:
      - "127.0.0.1:8080:8080"
```

Mẫu chứa `<64-hex-digest>` chưa chạy được nguyên văn. Trong thực tế, CI/CD thường chèn digest thật vào manifest/config triển khai hoặc cấp biến môi trường đã kiểm tra; không copy ví dụ có placeholder để triển khai.

Nếu đã tạo cấu hình hợp lệ, kiểm tra:

```bash
docker compose config
docker compose up -d
docker compose ps
```

`docker compose config` chỉ xác minh cấu hình sau nội suy; không tự chứng minh registry có artifact, image có chữ ký, ứng dụng có thể chạy hay database tương thích.

Trong một số reference hợp lệ, tag và digest có thể xuất hiện cùng lúc như `repo:tag@sha256:digest`; khi có digest, **nội dung được pin theo digest**. Để người vận hành dễ nhận diện, có thể dùng `repo@digest` trong triển khai và ghi tag phiên bản ở metadata release riêng.

### 10.3. Rollback cần digest cũ và artifact còn tồn tại

Nếu tag `prod` đã chuyển từ build A sang build B, gọi lại `repo:prod` **không khôi phục A**. Cần dùng digest D1 của build A đã lưu từ release trước, đồng thời bảo đảm registry còn giữ D1.

Nhưng pin digest mới chỉ giải quyết **đúng image artifact**. Rollback có thể vẫn thất bại nếu schema database đã migration không tương thích, dữ liệu/volume thay đổi, secret/config không còn hoặc giao thức dependency không tương thích. Vì vậy cần kiểm thử cả rollback ứng dụng và dữ liệu.

### 10.4. Pin base image trong Dockerfile

Ngoài deployment, digest cũng có thể xuất hiện khi chọn base image:

```dockerfile
# Ví dụ định dạng; phải thay digest giữ chỗ bằng digest thật.
FROM alpine:3.21@sha256:<64-hex-digest>
```

Cách này làm rõ **base artifact** được dùng để build. Khi release cần cập nhật bản vá bảo mật, pipeline phải chủ động chọn digest mới, build/test/scan rồi phát hành artifact mới. Image index digest có thể phục vụ nhiều platform; digest manifest riêng cần khớp platform build đích.

## 11. Digest pin và bảo mật chuỗi cung ứng

Digest là cơ sở cho tính toàn vẹn và khả năng truy vết: một tag bị ghi đè không làm cùng chuỗi digest bất ngờ chỉ sang nội dung khác. Tuy nhiên, **content hash không chứng minh nguồn gốc đáng tin, trạng thái không có lỗ hổng hoặc tính hợp pháp của image**. Một image độc hại vẫn có digest hợp lệ.

| Mục tiêu | Digest hỗ trợ | Cần bổ sung |
| --- | --- | --- |
| Triển khai đúng bytes image đã xác nhận | Pin manifest/index đã publish | Registry có khả năng lưu giữ và phân phối artifact |
| Phát hiện tag đã thay đổi | So sánh digest trước/sau | Metadata release, giám sát quyền ghi registry |
| Xác minh nguồn gốc image | Digest định danh đối tượng cần xác minh | Chữ ký, provenance/attestation, danh tính builder |
| Phát hiện dependency có lỗ hổng | Scan cùng artifact được deploy | SBOM, vulnerability scanner, chính sách cập nhật |
| Vận hành dịch vụ ổn định | Tái triển khai đúng image | Healthcheck, tài nguyên, network, dữ liệu và backup |
| Rollback | Ghi digest release cũ | Artifact retention và kiểm tra migration/tính tương thích |

Pin digest cũng có thể khiến một image cũ tồn tại lâu nếu không có quy trình cập nhật. Vì vậy, cần chu kỳ review CVE, cập nhật base/dependency, build lại bằng Dockerfile/BuildKit, kiểm thử, phát hành digest **mới** và triển khai có kiểm soát.

Trong hệ thống có nhiều platform, chữ ký/attestation và chính sách kiểm tra cũng cần hiểu **đối tượng nào đang được ký**: index release, manifest riêng hoặc artifact khác. Không chỉ so sánh chuỗi SHA-256 một cách cơ học.

## 12. Những suy luận sai và lỗi thường gặp

| Triệu chứng/suy luận | Nguyên nhân | Cách xác minh |
| --- | --- | --- |
| Hai tag khác nhau chắc phải là hai image khác | Nhiều tag cùng trỏ config image local | So sánh `.Id` của hai tham chiếu |
| Image ID không bằng digest khi pull | Config digest khác manifest/index digest | So sánh `.Id`, `.RepoDigests` và cấu trúc OCI |
| Cột DIGEST là `<none>` | Image build local chưa có RepoDigest được ghi nhận | Xem `.RepoDigests`; image vẫn có Image ID |
| Cùng tag nhưng hai host chạy khác code | Tag bị đổi; host pull ở thời điểm khác nhau hoặc cache cũ | Đọc digest, platform và thời điểm pull |
| Cùng index digest nhưng Image ID khác | Host chọn AMD64/ARM64 config khác nhau | Xem `.Os`/`.Architecture` và image index |
| `latest` chưa có bản vá mới | `latest` là tag thông thường, không được bảo đảm mới nhất | Kiểm tra nội dung release, digest và metadata |
| Sau `docker restart` ứng dụng vẫn phiên bản cũ | Restart không tái tạo container từ image mới | Pull/build rồi tạo lại container |
| `manifest unknown` khi pull digest | Sai repository/digest, không còn blob, quyền registry hoặc loại manifest không hỗ trợ | Kiểm tra repo, digest, credentials, retention, registry |
| `no matching manifest for linux/...` | Index thiếu biến thể tương ứng platform | Inspect index; chọn image/platform đúng |
| Digest hợp lệ nhưng image có lỗ hổng | Hash không xác thực chất lượng hay nguồn | SBOM, scan, signature/provenance và chính sách |
| Rollback theo digest thất bại | Artifact đã bị xóa hoặc hệ thống ngoài image không tương thích | Retention, backup/mirror, migration và config |

Quy trình xem nhanh metadata của image local:

```bash
docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  alpine:3.21

docker image inspect \
  --format '{{json .RootFS.Layers}}' alpine:3.21

docker image ls --digests alpine
```

Đọc lần lượt **ID local → tên tag/digest → platform → DiffIDs**. Để xác định đối tượng chính xác trên registry, kiểm tra tiếp manifest/index thông qua registry hoặc Buildx.

## 13. Tình huống và bài tự kiểm tra

### Tình huống A: Staging và production cùng tag `prod`

Hai môi trường đều khai báo `team/api:prod`. Staging đã pull tag sau bản push mới, production vẫn chạy container được tạo trước đó.

Hãy giải thích vì sao cấu hình tag giống nhau chưa chứng minh hai môi trường chạy cùng artifact. Đề xuất dùng repository@digest đã phê duyệt và ghi lại platform, thông tin CI cùng các phép kiểm tra readiness sau rollout.

### Tình huống B: Index đa nền tảng

Pipeline phát hành một OCI index cho `linux/amd64` và `linux/arm64`. Hai host pull cùng `repo@sha256:INDEX` nhưng `docker image inspect .Id` khác nhau.

Hãy mô tả lần lượt các đối tượng hash: **index → manifest theo platform → image config → layer blobs**. Giải thích vì sao cùng index digest và khác Image ID hoàn toàn không mâu thuẫn.

### Tình huống C: Đổi tag nhưng không build lại

Bạn đã pull `alpine:3.21` rồi chạy `docker image tag alpine:3.21 identity-lab:qa`. Image ID không đổi.

Hãy chỉ ra phần nào đã thay đổi trong **tham chiếu tên**, phần nào giữ nguyên trong **config/layers**, và vì sao không thể kết luận image đã được publish lên registry.

### Câu hỏi tự kiểm tra

1. Image ID là digest của đối tượng nào?
2. Tag `latest` có chắc chứa bản mới nhất của ứng dụng không?
3. Vì sao hai tag khác nhau có thể cùng Image ID?
4. Vì sao Image ID thường khác `repository@sha256:digest`?
5. `RootFS.Layers` lưu DiffIDs và manifest lưu layer blob digests: hai giá trị này hash nội dung giống nhau không?
6. Khi nào `.RepoDigests` có thể rỗng dù image dùng được?
7. Vì sao một OCI image index digest có thể ứng với nhiều Image ID?
8. Lệnh `docker restart` có làm container đang chạy nhận image mới từ tag không?
9. Pin digest mang lại lợi ích gì cho audit và rollback, và còn giới hạn nào?
10. Vì sao digest không đủ để chứng minh image được tạo bởi pipeline đáng tin?
11. Khi phát hành multi-platform, nên ghi metadata gì ngoài tag phiên bản?
12. Vì sao người vận hành cần xác minh registry retention trước khi hứa rollback theo digest?

**Bài thực hành:** Hoàn thành sáu bước ở mục 8 rồi tạo bảng **Tên tham chiếu — Nội dung được định danh — Có thể thay đổi hay không** cho Image ID, tag, manifest digest, index digest và layer DiffID. Dựa trên output thật, giải thích được hai tình huống: “cùng tag nhưng khác Image ID” và “cùng index digest nhưng khác Image ID”.

**Ghi nhớ:** **Tag** trả lời “tên này hiện trỏ tới đâu?”, **Image ID** trả lời “image config local là nội dung nào?”, còn **repository@digest** trả lời “manifest hoặc index cụ thể nào được tham chiếu trên registry?”. Khi release cần truy vết, dùng tag để dễ đọc nhưng ghi và triển khai bằng digest đã kiểm chứng, kèm platform, provenance và chính sách bảo mật phù hợp.

