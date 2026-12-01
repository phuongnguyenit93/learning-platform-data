# Gộp nhiều biến thể image trong một tham chiếu công bố

## 1. Vấn đề: một tên image, nhiều nền tảng thực thi

Trong một hệ thống Docker, các máy triển khai không nhất thiết dùng cùng kiến trúc CPU. Một máy chủ hoặc runner có thể chạy **Linux/AMD64**, trong khi máy ARM64 hoặc thiết bị biên chạy **Linux/ARM64**. Nếu chỉ build một image chứa binary AMD64 rồi đưa cùng tag đó tới máy ARM64, container có thể thất bại với lỗi `exec format error` hoặc registry không cung cấp biến thể thích hợp.

Đội phát triển không muốn buộc từng người dùng nhớ các tag tách biệt như `myapp:amd64` và `myapp:arm64`. Thay vào đó, hệ sinh thái Docker/OCI cho phép **một tham chiếu công bố** (ví dụ `registry.example.com/team/myapp:1.0`) trỏ tới một **danh sách manifest hoặc image index**, bên dưới chứa các image được build cho từng nền tảng. Docker Engine và runtime sẽ chọn biến thể phù hợp khi pull/run theo hệ điều hành, kiến trúc và các tiêu chí platform được hỗ trợ.

Bài thuộc chương **Đa nền tảng** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Kiến thức này kết nối Docker Engine, image, Dockerfile, BuildKit, Buildx, registry, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng để phát hành ứng dụng nhất quán trên nhiều môi trường.

Sau khi học, bạn có thể:

- Phân biệt **image manifest**, **OCI image index**, **Docker manifest list**, **repository/tag** và **digest**.
- Giải thích cách một tag có thể đại diện cho nhiều biến thể `os/architecture[/variant]`, nhưng mỗi biến thể vẫn có filesystem/binary phù hợp riêng.
- Xây và đẩy một image đa nền tảng bằng `docker buildx build --platform ... --push`.
- Gộp những image đã được build riêng thành một index bằng `docker buildx imagetools create` khi phù hợp.
- Kiểm tra các platform được công bố bằng `docker buildx imagetools inspect`, đối chiếu index digest với manifest digest từng nền tảng.
- Hiểu hành vi `docker pull`/`docker run`, lựa chọn platform, emulation, giới hạn local image store và kiểm thử thực tế.
- Thiết kế quy trình CI an toàn: tách build/test, ghép image, kiểm tra digest, chữ ký, SBOM/provenance và quyền registry.
- Chẩn đoán lỗi `no matching manifest`, sai kiến trúc, tag bị ghi đè, thiếu biến thể hoặc lỗi khi push index.

## 2. Mô hình dữ liệu: image manifest và image index

Một **image manifest** thường mô tả một biến thể image cụ thể: tham chiếu đến **image configuration** và các **filesystem layers**. Image configuration chứa thông tin runtime như entrypoint/command, environment, labels và các thuộc tính liên quan, còn layers chứa filesystem đã đóng gói.

Một **image index** của OCI (hoặc **manifest list** theo định dạng Docker) là một tài liệu ở cấp trên, liệt kê nhiều descriptor trỏ đến các manifest con hoặc descriptor liên quan. Với image đa nền tảng, các descriptor của manifest image chứa thông tin platform để client chọn đúng biến thể.

```mermaid
flowchart TB
    TAG["registry.example.com/team/api:1.0"] --> INDEX["OCI image index / Docker manifest list"]
    INDEX --> AMD["Image manifest: linux/amd64"]
    INDEX --> ARM["Image manifest: linux/arm64"]
    AMD --> CONFAMD["Image config AMD64"]
    AMD --> LAYAMD["Filesystem layers AMD64"]
    ARM --> CONFARM["Image config ARM64"]
    ARM --> LAYARM["Filesystem layers ARM64"]
    INDEX -.-> ATTEST["Descriptor bổ sung: provenance/SBOM, nếu có"]
```

**Những điểm không được nhầm:**

- `registry.example.com/team/api:1.0` là một **tên tham chiếu** mà người dùng sử dụng; tên này không trực tiếp chứa hai binary trong một filesystem duy nhất.
- Index chứa **các tham chiếu theo digest** tới manifest con, không đơn giản là một danh sách URL tùy ý.
- Manifest riêng của AMD64 và ARM64 có thể tham chiếu các layer khác nhau; một số dữ liệu chung vẫn có thể được registry chia sẻ theo digest nếu nội dung giống nhau.
- Khi chọn ARM64, client dùng manifest ARM64 và các layer/config mà manifest đó tham chiếu. Docker không tự biến binary AMD64 thành binary ARM64 chỉ nhờ có index.
- Một tham chiếu khác có thể trỏ trực tiếp tới **một manifest đơn nền tảng** thay vì một image index. Không phải image nào cũng đa nền tảng.

### 2.1 So sánh bốn khái niệm

| Khái niệm | Đối tượng | Công dụng | Dễ nhầm |
| --- | --- | --- | --- |
| **Tag** | Tên như `team/api:1.0` trong repository | Đường dẫn thuận tiện để phát hành/pull | Tag có thể bị cập nhật để trỏ sang digest khác |
| **Index / manifest list** | Tài liệu cấp trên gồm các descriptors | Công bố nhiều biến thể bằng **một tham chiếu** | Không phải image filesystem hợp nhất |
| **Manifest của một biến thể** | Mô tả config/layers cho image nhất định | Xác định dữ liệu cần pull cho platform phù hợp | Không phải toàn bộ index |
| **Digest** | Hash nội dung của một tài liệu/đối tượng được tham chiếu | Định danh theo nội dung, hỗ trợ kiểm soát phiên bản | Digest của **index** không giống digest của **manifest con** |

Một tag chỉ là con trỏ ở registry. **Đổi tag** không sửa được một binary đã build sai kiến trúc. **Pin index digest** giúp khóa chính xác tập descriptor/metadata của index; muốn nhận bản vá cho một biến thể, cần cập nhật artifact, tạo index mới và phát hành digest mới.

### 2.2 OCI image index và Docker manifest list

Trong thực tế, bạn có thể gặp hai dạng media type tương đương về mục đích chọn biến thể:

- `application/vnd.oci.image.index.v1+json`: **OCI image index**.
- `application/vnd.docker.distribution.manifest.list.v2+json`: **Docker manifest list**.

Các công cụ và registry hiện đại thường hỗ trợ cả hai, nhưng khi tích hợp với registry cũ, proxy cache, scanner hoặc phần mềm triển khai chuyên dụng phải xác minh hỗ trợ media type cụ thể. Đừng suy ra một lệnh thành công ở registry A chắc chắn tương thích registry B.

Với OCI, một index còn có thể chứa descriptor phục vụ artifact/attestation tùy quy trình. Khi phân tích đầu ra, không mặc định mọi descriptor đều là một biến thể chạy được.

## 3. Nền tảng là tập thuộc tính, không chỉ tên CPU

Một **platform** thường được biểu diễn dưới dạng:

```text
<os>/<architecture>[/<variant>]
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

Trong đó:

- **OS:** môi trường hệ điều hành yêu cầu, ví dụ Linux hoặc Windows.
- **Architecture:** kiến trúc CPU, ví dụ `amd64` hoặc `arm64`.
- **Variant:** biến thể khi cần phân biệt khả năng/ABI cụ thể; thường gặp `arm/v7`.
- Một số trường metadata khác có thể quan trọng với Windows image, như phiên bản OS, hoặc tính năng được runtime/registry hỗ trợ.

`amd64` là tên architecture trong hệ sinh thái Docker/Go cho họ x86-64; `arm64` tương ứng AArch64. Hai tên này không phải tên riêng của hai bản phân phối Linux.

### 3.1 Platform của builder và platform của image đầu ra

Trong BuildKit cần phân biệt:

| Thuật ngữ | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `BUILDPLATFORM` | Bản dựng được thực thi trên nền tảng nào? | Builder chạy `linux/amd64` |
| `TARGETPLATFORM` | Image được tạo ra cho nền tảng nào? | Muốn `linux/arm64` |
| `TARGETOS` | Hệ điều hành mục tiêu là gì? | `linux` |
| `TARGETARCH` | Kiến trúc mục tiêu là gì? | `arm64` |
| `TARGETVARIANT` | Có variant mục tiêu cụ thể không? | `v7` khi dùng `linux/arm/v7` |

Lưu ý: Dockerfile có thể dùng các biến tự động của BuildKit trong `FROM --platform=...`. Muốn sử dụng `TARGETOS`/`TARGETARCH` bên trong một stage, thường khai báo lại `ARG TARGETOS`/`ARG TARGETARCH` trong stage đó.

### 3.2 Vì sao index không giải quyết việc cross-compile?

Index là **cấu trúc phân phối**. Nó cho phép một tham chiếu chỉ tới những artifact cho từng platform **đã được tạo đúng từ trước**. Để tạo các artifact đó, builder cần một trong những chiến lược:

1. Chạy build trên **host/runner native** của từng kiến trúc.
2. Dùng **giả lập** như QEMU/binfmt khi môi trường cho phép, chấp nhận chi phí và các giới hạn.
3. Dùng **cross-compilation** của toolchain, kiểm soát OS/arch/ABI và runtime dependency.

Nếu cả hai manifest con đều vô tình chứa binary AMD64, index có ghi `linux/arm64` cũng không làm biến thể ARM64 chạy được. Không được coi `imagetools create` là phép chuyển đổi hoặc biên dịch lại.

## 4. Registry chọn biến thể như thế nào?

Khi người dùng yêu cầu một tham chiếu đa nền tảng, Docker Engine/registry client thực hiện đại ý:

```mermaid
flowchart TD
    REQ["docker pull team/api:1.0"] --> REF["Phân giải tag thành index/manifest"]
    REF --> Q{"Tham chiếu có nhiều platform?"}
    Q -->|"Có"| PLATFORM["Xác định platform được yêu cầu hoặc mặc định của daemon"]
    PLATFORM --> MATCH{"Có manifest phù hợp?"}
    MATCH -->|"Có"| IMG["Lấy image config và layers của biến thể"]
    MATCH -->|"Không"| ERR["Lỗi no matching manifest / unsupported platform"]
    Q -->|"Không"| SINGLE["Đọc manifest đơn nền tảng"]
    SINGLE --> COMPAT{"Tương thích với host/runtime?"}
    COMPAT -->|"Có"| IMG
    COMPAT -->|"Không"| ERR
    IMG --> RUN["Tạo container và chạy ứng dụng"]
```

Phần lớn môi trường Linux phổ biến tự chọn biến thể phù hợp với OS/architecture của Docker Engine. Bạn có thể yêu cầu rõ platform bằng `--platform` khi công cụ hỗ trợ.

**Quan trọng:** `docker pull` thành công hoặc có manifest phù hợp **không đủ chứng minh ứng dụng khởi chạy đúng**. Container vẫn có thể lỗi vì binary sai, thiếu dynamic loader, native libraries, cấu hình app sai hoặc không tương thích CPU features.

### 4.1 Khác biệt giữa metadata và khả năng chạy

Ví dụ:

- Một index quảng bá `linux/arm64`: điều đó thể hiện người phát hành khai báo có biến thể tương ứng.
- Manifest ARM64 được pull thành công: registry cung cấp nội dung cần thiết.
- Container ARM64 khởi động thành công: binary và runtime dependencies thực sự tương thích tới mức có thể chạy.
- Unit/integration tests chạy đạt trên ARM64: bằng chứng sâu hơn về ứng dụng trong môi trường mục tiêu.

Bốn cấp này **không tương đương**. Trong release quan trọng, cần kiểm tra cả manifest/index và thực thi smoke/integration test.

## 5. Công bố đa nền tảng bằng Buildx trong một lệnh

Cách phổ biến nhất là dùng Buildx tạo các biến thể và công bố một index với một tag:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.0 \
  --push \
  --progress=plain \
  .
```

Đây là **cú pháp minh họa**. Phải thay registry/repository/tag bằng đích có thật và đã được cấp quyền trước khi chạy. Lệnh có thể đẩy image tới registry và tạo hoặc cập nhật tag công bố, do đó chỉ chạy trong dự án thử nghiệm hoặc pipeline đã được phê duyệt.

Giải thích:

- `--platform linux/amd64,linux/arm64` yêu cầu hai biến thể từ cùng Dockerfile/build context.
- `--tag ...:1.0` đặt **một tham chiếu công bố** cho output tổng hợp.
- `--push` gửi manifest/layers và index phù hợp tới registry.
- `--progress=plain` in từng bước BuildKit, thuận tiện xem kiến trúc từng stage, cache, emulation hoặc lỗi.
- `.` là build context; nếu Dockerfile/source không phù hợp cho đa kiến trúc, build vẫn có thể thất bại.

### 5.1 Yêu cầu trước khi build

1. **Docker Engine/Buildx hoạt động:** kiểm tra `docker version` và `docker buildx version`.
2. **Builder hỗ trợ multi-platform:** dùng `docker buildx ls` và `docker buildx inspect --bootstrap` để xem driver và platforms có thể dùng.
3. **Có chiến lược thực thi:** native runner, cross-compile hoặc emulation phù hợp.
4. **Image nền có biến thể tương ứng:** tham chiếu `FROM` phải có base image cho platform cần build hoặc được xử lý cross-platform hợp lệ.
5. **Đã xác thực registry:** tài khoản có quyền push, repo tồn tại hoặc được phép tạo.
6. **Build context/lockfile đúng:** cùng nguồn được kiểm soát; không nhầm source giữa hai platform.
7. **Quyền và bảo mật:** hạn chế secret, không push thử nghiệm vào tag production.

### 5.2 Chọn builder phù hợp

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

Buildx có nhiều driver. Driver `docker` dùng khả năng build của Docker Engine hiện tại, còn `docker-container` chạy BuildKit trong container riêng, thường hữu ích cho cấu hình multi-platform và cache bên ngoài. Hỗ trợ build đa kiến trúc và xuất image phụ thuộc **driver, image store, Docker Engine và thiết lập của máy**.

Một cấu hình thử nghiệm phổ biến khi cần builder riêng:

```bash
docker buildx create --name multi-lab-006 --driver docker-container --use
docker buildx inspect --bootstrap
```

Lệnh tạo builder chỉ minh họa cho môi trường thử nghiệm; có thể tạo container builder, tiêu thụ tài nguyên và thay builder đang chọn. Không tạo hoặc đổi builder trên Engine dùng chung nếu chưa biết ảnh hưởng đến các job khác. Builder `docker-container` không tự động nạp mọi output đa kiến trúc vào image store của Docker Engine local nếu không có cấu hình xuất phù hợp.

### 5.3 `--push` và `--load` không giống nhau

| Output | Thường dùng để | Giới hạn cần nhớ |
| --- | --- | --- |
| `--push` | Phát hành image/index lên registry | Cần quyền registry và mạng, cập nhật tag ở đích |
| `--load` | Nạp output vào Docker Engine image store cục bộ | Khả năng chứa **index đa nền tảng** phụ thuộc image store và builder; nhiều cấu hình classic store chỉ hỗ trợ nạp một nền tảng |
| `--output=type=oci,dest=...` | Xuất artifact OCI theo tính năng của builder | Cần công cụ xử lý OCI archive/manifest, không tự đồng nghĩa đã phát hành |
| Build không nêu output ở driver nhất định | Giữ result trong cache của builder hoặc hành vi phụ thuộc driver | Không mặc định image sẽ có trong `docker images` hay registry |

Để phát hành một tham chiếu dùng chung trên registry, **`--push` thường là đường đi rõ ràng nhất**. Không kết luận thất bại đa nền tảng chỉ vì `docker images` trên máy local không thấy một manifest list sau build: image store có thể khác hoặc output chưa được load.

## 6. Dockerfile đúng cách cho nhiều nền tảng

Ví dụ dự án Go có `go.mod`, `go.sum` và chương trình tại `./cmd/server`. Với điều kiện mã hỗ trợ `CGO_ENABLED=0`, ta có thể chạy compiler trên kiến trúc builder rồi biên dịch cho target.

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=build --chown=65532:65532 /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Vì sao mẫu này phù hợp với nhiều platform:**

- Stage build dùng `--platform=$BUILDPLATFORM`: toolchain Go chạy theo kiến trúc builder, tránh ép compiler chạy qua emulation nếu không cần.
- `TARGETOS`/`TARGETARCH` được BuildKit cung cấp và khai báo trong stage để `go build` tạo binary đúng target.
- Runtime stage **không ghim cứng `--platform=linux/amd64`**: builder sẽ chọn biến thể của distroless base theo target platform được yêu cầu.
- Output cuối có binary khác nhau cho AMD64 và ARM64. Buildx có thể công bố các image đó trong cùng index khi build hai target.
- Runtime dùng non-root và không mang compiler/source. Không nên đưa binary build khác platform vào đúng manifest rồi chỉ sửa nhãn metadata.

**Giới hạn:** nếu dự án dùng CGO, C/C++ libraries, native plugins hoặc code phụ thuộc kiến trúc, cần toolchain và runtime riêng theo target. Test chỉ chạy trên `BUILDPLATFORM` không thay thế smoke test trên máy `TARGETPLATFORM`.

### 6.1 Tránh ép platform bằng giá trị cố định

Đừng vô tình viết:

```dockerfile
FROM --platform=linux/amd64 golang:1.25-bookworm AS build
```

cho mọi stage nếu mục tiêu là hỗ trợ ARM64. Việc ghim cứng như vậy có thể khiến build dùng giả lập/kiến trúc không mong muốn, bị cảnh báo của BuildKit hoặc tạo artifact không tương thích. Dùng biến automatic platform khi cần và kiểm tra mỗi stage nhận đúng input.

### 6.2 `FROM` đa nền tảng nhưng output vẫn sai

Một image nền có cả AMD64/ARM64 không chứng minh chương trình được biên dịch đúng. Ví dụ một lệnh `COPY ./prebuilt/server /server` có thể mang binary AMD64 từ máy phát triển vào cả hai biến thể. Buildx có thể tạo index chứa hai manifest nhưng runtime ARM64 không chạy được. Hãy xác nhận việc biên dịch/copy binary được phân nhánh theo target OS/arch hoặc thực hiện riêng trên native runners.

## 7. Một tham chiếu công bố từ các image build riêng

Không phải mọi pipeline có thể build hai kiến trúc trong cùng builder. Có hệ thống dùng runner AMD64 và ARM64 native, build/push **hai image riêng**, sau đó ghép các manifest thành một index tổng hợp.

### 7.1 Bước A — Build và push hai biến thể

Trên runner AMD64, từ cùng source/commit đã được xác nhận:

```bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/team/api:1.0-amd64 \
  --push .
```

Trên runner ARM64:

```bash
docker buildx build \
  --platform linux/arm64 \
  --tag registry.example.com/team/api:1.0-arm64 \
  --push .
```

**Các tag `:1.0-amd64` và `:1.0-arm64` là tag trung gian**, không phải yêu cầu người dùng cuối phải chọn thủ công. Cả hai job phải dùng **cùng source revision, dependency lockfile, chính sách base image và thông tin build**, nếu không chỉ gộp hai artifact khác phiên bản dưới một tag.

Việc build riêng mang thêm yêu cầu đồng bộ test/scan/supply-chain: không gộp một biến thể đã qua kiểm thử với một biến thể chưa kiểm thử.

### 7.2 Bước B — Ghép index/manifest list ở registry

Khi cả hai biến thể đã được push và xác minh:

```bash
docker buildx imagetools create \
  --tag registry.example.com/team/api:1.0 \
  registry.example.com/team/api:1.0-amd64 \
  registry.example.com/team/api:1.0-arm64
```

`docker buildx imagetools create` thao tác trên các tham chiếu image trong registry, tạo hoặc công bố index chứa các nguồn được chỉ định theo cách công cụ hỗ trợ. Nó **không tự biên dịch lại mã** và không sửa CPU architecture của các binary.

Tác vụ này cần quyền ghi tag đích, quyền đọc các nguồn, registry hỗ trợ media type/manifest tương ứng. Khi nguồn là single-platform manifest, việc tạo index sẽ gom các descriptor thích hợp; nếu nguồn đã là index có nhiều platform hoặc chứa attestation, cần kiểm tra output cụ thể thay vì suy đoán số descriptor.

Sau khi tạo, người dùng cuối pull `registry.example.com/team/api:1.0`. Việc chọn biến thể là trách nhiệm của client/runtime theo platform, không còn cần chọn tag hậu tố architecture trong trường hợp thông thường.

### 7.3 Có thể chọn digest thay vì tag trung gian

Tag trung gian có thể bị ghi đè giữa lúc build và lúc ghép. Trong CI nghiêm ngặt, nên lưu **digest của từng manifest/output** sau khi push và tạo index từ các **tham chiếu đã ghim digest** (với cú pháp registry cho phép), thay vì phụ thuộc vào tag mutable.

Mỗi job nên báo: commit, target platform, digest, kiểm thử đạt/không đạt và provenance. Job ghép chỉ chạy khi đủ kết quả đã xác minh. Index digest cuối cũng cần được ghi nhận để các giai đoạn deployment tham chiếu chính xác artifact được phát hành.

### 7.4 So sánh hai chiến lược phát hành

| Phương án | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| **Một Buildx lệnh đa nền tảng** | Đơn giản; một Dockerfile/source và lệnh push tạo index | Builder phải có cách tạo mọi platform; emulation có thể chậm |
| **Nhiều runner native + imagetools create** | Tận dụng phần cứng phù hợp, chạy test theo platform và gom về một tag | Phải đồng bộ commit/digest, chặn khi một job thất bại, quyền ghép manifest |
| **Phát hành hai tag riêng không có index** | Thực hiện đơn giản nếu chỉ phục vụ từng máy được cấu hình sẵn | Người dùng và deployment phải tự chọn tag, dễ chọn sai kiến trúc |

**Lựa chọn:** nếu Buildx đa nền tảng trên một builder đạt yêu cầu về tốc độ và tính đúng, cách đầu tiên thường dễ quản lý. Nếu build native song song ở CI nhanh hơn và yêu cầu thử nghiệm riêng từng CPU, cách thứ hai phù hợp khi có job tổng hợp/gating rõ ràng.

## 8. Xác minh một index đã được công bố

### 8.1 Kiểm tra qua registry

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
```

Ví dụ kết quả **minh họa**, không phải log thực tế:

```text
Name:      registry.example.com/team/api:1.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<index-digest>

Manifests:
  Name:     registry.example.com/team/api@sha256:<amd64-manifest-digest>
  Platform: linux/amd64
  Name:     registry.example.com/team/api@sha256:<arm64-manifest-digest>
  Platform: linux/arm64
```

Các chuỗi `<index-digest>`, `<amd64-manifest-digest>`, `<arm64-manifest-digest>` chỉ là **placeholder** để phân biệt cấp tham chiếu, không phải digest hợp lệ để pull. Định dạng in thực tế có thể khác theo phiên bản Buildx và OCI/Docker media type.

Điều cần kiểm tra:

1. Tag đích phân giải được từ registry.
2. Root descriptor là **image index / manifest list** thay vì một manifest đơn lẻ (nếu yêu cầu nhiều nền tảng).
3. Danh sách có **`linux/amd64`** và **`linux/arm64`** với platform đúng.
4. Mỗi mục có một manifest digest và được registry truy cập được.
5. Index digest được ghi vào release records; khi tag bị thay đổi, có thể phát hiện tham chiếu mới.
6. Những entry bổ sung như attestation được hiểu đúng, không xem là runtime image.

### 8.2 Xem JSON gốc

```bash
docker buildx imagetools inspect --raw registry.example.com/team/api:1.0
```

Đầu ra có thể là OCI index hoặc Docker manifest list chứa `schemaVersion`, `mediaType` và mảng `manifests`. Đối với index OCI, ví dụ rút gọn:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "size": 1200,
      "platform": { "os": "linux", "architecture": "amd64" }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 1200,
      "platform": { "os": "linux", "architecture": "arm64" }
    }
  ]
}
```

Đây là **JSON minh họa**, digest là giá trị giả và size mang tính ví dụ. Ngoài những trường trên, descriptor có thể chứa `annotations`, `urls` hoặc dữ liệu khác tùy định dạng và mục đích.

**Cần phân biệt:** digest của **index** không nằm trong mảng như một `platform` riêng; nó là hash của chính tài liệu index. Digest của từng `manifests[]` trỏ tới manifest con. Nếu thay một manifest con bằng digest mới, index phải thay đổi và nhận digest mới.

### 8.3 Định dạng, kiểm chứng và bảo mật

Một index chứa đúng hai dòng platform chưa phải bằng chứng ứng dụng an toàn. Hãy kết hợp:

- Xem base image có được bảo trì và các package runtime có được kiểm tra lỗ hổng không.
- Kiểm tra **provenance/attestation/SBOM** theo chính sách phát hành.
- Đối chiếu digest đã push với artifact được build và test từ commit đã phê duyệt.
- Thử pull và chạy container trên máy đại diện của từng architecture.
- Kiểm tra các chữ ký liên quan đến **index digest** và/hoặc các manifest digest theo mô hình ký đang áp dụng.

Một index có thể chứa manifest/descriptor phục vụ **attestation** hiển thị `unknown/unknown` trong một số công cụ và phiên bản BuildKit. Không vội kết luận đó là biến thể CPU bị lỗi, cũng không mặc nhiên coi mọi entry unknown là attestation hợp lệ; phải xem media type, annotations và metadata.

## 9. Pull và chạy image được chọn tự động

Một khi đã công bố index ở registry:

```bash
docker pull registry.example.com/team/api:1.0
docker run --rm registry.example.com/team/api:1.0 --help
```

Lệnh `docker run ... --help` chỉ là ví dụ **nếu ứng dụng thật hỗ trợ `--help` và có thể thoát thành công**. Không phải mọi image có thể được chạy với argument này; dùng lệnh healthcheck/smoke-test tương ứng để kiểm tra đúng ứng dụng.

Docker thường chọn biến thể theo platform của daemon. Để kiểm tra một biến thể cụ thể:

```bash
docker pull --platform linux/arm64 registry.example.com/team/api:1.0
docker run --rm --platform linux/arm64 registry.example.com/team/api:1.0 --help
```

Tác động của `--platform`:

- Chỉ định platform cần lấy/chạy **nếu image có biến thể đó**.
- Không tự bảo đảm host có thể thực thi binary của kiến trúc khác; có thể cần emulation hoặc host native.
- Không sửa lại index trên registry.
- Trong một số cấu hình image store, cùng tag local với nhiều platform có những giới hạn khác nhau; khi cần chắc chắn nên dùng image store có hỗ trợ index hoặc thao tác rõ platform/digest.

Với Compose, có thể khai báo platform cụ thể ở service khi yêu cầu môi trường triển khai, nhưng thường **không cần ghi cứng** nếu image đa nền tảng và muốn client tự chọn native platform:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

Compose này chỉ minh họa hình thức tham chiếu **một tag dùng chung**. Nó không bảo đảm app lắng nghe cổng 8080 hoặc registry placeholder có thật. Nếu muốn buộc một platform (ví dụ để test), Compose có thuộc tính `platform: linux/arm64`, nhưng phải hiểu khả năng chạy của host.

## 10. Thực hành A: tạo một index từ cùng Dockerfile

**Mục tiêu:** tạo một image Linux/AMD64 và Linux/ARM64 từ cùng source và công bố một tag dùng chung. Dùng registry thử nghiệm được phép push; các ví dụ có namespace placeholder, **không chạy nguyên trạng**.

### 10.1 Chuẩn bị mã Go tối giản

Tạo một thư mục lab riêng gồm `go.mod`, `main.go` và `Dockerfile`.

`go.mod`:

```go
module example.com/multi-platform-lab

go 1.25.0
```

`main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
```

Đây là chương trình thuần Go và không sử dụng thư viện bên ngoài; một tệp `go.sum` có thể chưa xuất hiện trong bài lab này. Dockerfile dưới đây vì thế chỉ cần `COPY go.mod` rồi copy source, không bắt buộc `go.sum`.

### 10.2 Dockerfile multi-platform

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod ./
COPY main.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/app ./main.go

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build --chown=65532:65532 /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

Stage build chạy trên `BUILDPLATFORM` nhưng tạo binary theo `TARGETOS`/`TARGETARCH`. Stage runtime chọn distroless image tương ứng nền tảng target. Trước khi dùng sản xuất phải xác minh hỗ trợ platform, digest nguồn và bản vá của base images.

### 10.3 Kiểm tra builder và công bố

```bash
docker context show
docker buildx ls
docker buildx inspect --bootstrap
```

Chọn builder có khả năng tạo hai biến thể. Nếu không hỗ trợ, phải chuẩn bị builder riêng, multi-node build hoặc emulation phù hợp theo quyền của môi trường.

Sau khi đặt một tag thuộc registry thử nghiệm có thật:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --progress=plain \
  --push \
  -t registry.example.com/lab/multi-platform-006:1.0 .
```

Lệnh này đòi hỏi quyền push. Khi chạy thành công trên builder và registry phù hợp, output thường là index/manifest list chứa hai biến thể. Với app Go ở trên, mỗi biến thể in ra platform của chính binary khi khởi chạy.

### 10.4 Đọc index và ghi nhận digest

```bash
docker buildx imagetools inspect registry.example.com/lab/multi-platform-006:1.0
docker buildx imagetools inspect --raw registry.example.com/lab/multi-platform-006:1.0
```

Ghi nhận index digest và hai manifest digest. Nếu thiếu một platform, không coi release đạt yêu cầu. Cần xem lỗi build, tên platform được yêu cầu, tag đã push và việc registry có thực sự lưu index hay không.

### 10.5 Kiểm tra chạy trên từng host

Trên host Linux/AMD64 native:

```bash
docker run --rm registry.example.com/lab/multi-platform-006:1.0
```

Kỳ vọng đầu ra chương trình ví dụ:

```text
hello from linux/amd64
```

Trên host Linux/ARM64 native:

```bash
docker run --rm registry.example.com/lab/multi-platform-006:1.0
```

Kỳ vọng:

```text
hello from linux/arm64
```

Đây là kết quả **dự kiến theo mã mẫu** khi cả hai máy native có daemon truy cập registry và image chạy đúng. Không tuyên bố đã chạy thực tế khi chưa có log từ người học. Nếu chỉ có máy AMD64, có thể thử `--platform linux/arm64` khi môi trường đã cấu hình emulation, nhưng phép thử đó **không thay thế** kiểm thử trên host ARM64 thật.

### 10.6 Bảng nghiệm thu kết quả

| Điều kiện | Kết quả cần xác minh |
| --- | --- |
| Cùng `go.mod` và `main.go` cho hai platform | Source revision được cố định trong CI |
| Buildx build thành công | Cả hai variant có manifest/output hợp lệ |
| Registry tag `:1.0` tồn tại | Tag phân giải tới index, không phải manifest đơn |
| `imagetools inspect` | Có `linux/amd64` và `linux/arm64` |
| Run trên host AMD64 | Chương trình in `linux/amd64` |
| Run trên host ARM64 | Chương trình in `linux/arm64` |
| Ghi nhận release | Index digest và thông tin test/provenance được lưu |

## 11. Thực hành B: ghép các biến thể do hai runner xây riêng

Giả sử tổ chức có runner AMD64 và ARM64. Hai job đã được kiểm thử độc lập, đẩy hai tag trung gian `api:1.0-amd64` và `api:1.0-arm64` từ cùng commit. Job tổng hợp sẽ:

### Bước 1 — Xem từng nguồn

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.0-amd64
docker buildx imagetools inspect registry.example.com/team/api:1.0-arm64
```

Xác minh từng tag tham chiếu đúng platform đã xây. Nếu image ARM64 bị báo thành AMD64 hoặc một nguồn chứa nhiều platform không mong đợi, không tiếp tục ghép.

### Bước 2 — Gộp thành một tham chiếu

```bash
docker buildx imagetools create \
  -t registry.example.com/team/api:1.0 \
  registry.example.com/team/api:1.0-amd64 \
  registry.example.com/team/api:1.0-arm64
```

Tag đầu ra là điểm công bố duy nhất. Đừng chạy job này nếu bất kỳ biến thể nào chưa qua cổng test/scan hoặc digest nguồn chưa được xác nhận.

### Bước 3 — Kiểm lại đúng index đích

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
```

Chụp lại **index digest cuối cùng** vào release record. Nếu một trong hai platform thiếu, job phải thất bại, không “công bố tạm” rồi hy vọng client tự sửa. Cần phân biệt một tag `:1.0` đang tham chiếu index mới hay bị job khác ghi đè thành manifest đơn lẻ.

### Bước 4 — Tình huống bị ghi đè tag

Giả sử job AMD64 ghi `api:1.0` trước, rồi job ARM64 cũng ghi `api:1.0`. Nếu mỗi job chỉ push image một platform trực tiếp vào **cùng tag**, job chạy sau có thể làm tag trỏ sang manifest khác, khiến nền tảng trước không còn được công bố dưới tag đó. **Không phải cứ push cùng tag từ hai máy là registry tự gộp chúng.**

Giải pháp: dùng tag/digest trung gian riêng cho từng platform, sau đó có **một job tổng hợp duy nhất** tạo index và được quyền cập nhật tag công bố. Đây là một trong những lỗi CI quan trọng nhất đối với multi-platform release.

## 12. Digest, ký image và triển khai không bị trôi tag

### 12.1 Ba cấp định danh

Giả sử có:

```text
registry.example.com/team/api:1.0
  -> index digest D_index
      -> linux/amd64 manifest digest D_amd64
      -> linux/arm64 manifest digest D_arm64
```

Các giá trị `D_index`, `D_amd64` và `D_arm64` **khác nhau**, bởi chúng là hash của những tài liệu khác nhau. Khi cập nhật chỉ biến thể ARM64:

- Manifest ARM64 có thể nhận digest mới.
- Index thay đổi vì descriptor ARM64 đổi, nên **index digest mới**.
- Manifest AMD64 có thể giữ digest cũ nếu nội dung không đổi.
- Tag `:1.0` có thể được cập nhật trỏ tới index mới nếu registry cho phép và pipeline thực hiện.

Vì vậy, ghi “đã deploy tag 1.0” là bằng chứng yếu khi tag có thể thay đổi. Cần ghi index digest trong release record, và khi cần khóa toàn bộ tập biến thể, tham chiếu qua digest đó.

Ví dụ cú pháp tổng quát:

```text
registry.example.com/team/api@sha256:<index-digest-thuc-te>
```

Dấu giữ chỗ phải được thay bằng digest thực tế từ registry trước khi dùng. Một digest của **manifest AMD64** không thể thay thế digest **index** nếu muốn cùng một tham chiếu có khả năng chọn nhiều platform.

### 12.2 Chữ ký, SBOM và provenance

Trong pipeline kiểm soát chuỗi cung ứng:

- Xác minh nguồn base image cho từng platform, không chỉ một bản.
- Quét vulnerability và tạo SBOM phù hợp cho **những biến thể thực sự phát hành**; nội dung layer có thể khác nhau theo platform.
- Lưu provenance/attestation về builder, source revision, parameters và outputs.
- Đặt chính sách ký/xác thực theo artifact được deploy; phải hiểu hệ thống ký trỏ tới **index digest** hay **manifest digest**, và đảm bảo trường hợp nhiều platform được bao phủ.
- Không in credential registry, token hoặc secret BuildKit vào output CI.
- Chỉ job đã qua review mới được quyền đẩy/ghi đè tag tổng hợp của production.

**Một index hợp lệ không bảo đảm các image bên trong an toàn**. Nó chỉ là cơ chế đóng gói nhiều tham chiếu thành một điểm phân phối.

### 12.3 Bản cập nhật bảo mật trên từng kiến trúc

Bản vá từ nhà cung cấp có thể xuất hiện ở thời điểm khác nhau giữa các base image hoặc package cho AMD64 và ARM64. Pipeline không nên phát hành index nếu một biến thể yêu cầu đã hết hỗ trợ hoặc thiếu bản vá quan trọng mà chính sách không cho phép.

Cần đánh giá lại test/scan và tạo index mới sau cập nhật. Pin digest mà không có quy trình cập nhật sẽ làm artifact dần lỗi thời.

## 13. CI/CD: thiết kế một cổng phát hành đa nền tảng

Có thể tổ chức pipeline theo hai mô hình.

### 13.1 Một job Buildx đa platform

```mermaid
flowchart LR
    CODE["Commit đã kiểm soát"] --> TEST["Unit tests, lint và kiểm tra nguồn"]
    TEST --> GATE{"Pass?"}
    GATE -->|"Không"| FAIL["Chặn phát hành"]
    GATE -->|"Có"| BUILD["Buildx: amd64 + arm64"]
    BUILD --> PUSH["Push index vào registry thử nghiệm"]
    PUSH --> CHECK["Inspect index, kiểm thử runtime từng platform"]
    CHECK --> VERIFY{"Đủ platform và test pass?"}
    VERIFY -->|"Không"| FAIL
    VERIFY -->|"Có"| RELEASE["Promote/ký/ghi index digest"]
```

Cần lưu ý một lệnh `--push` đã ghi dữ liệu/tag vào registry. Nếu chính sách yêu cầu không cho artifact chưa kiểm thử xuất hiện ở tag public/production, hãy **push vào tag staging hoặc vùng registry riêng**, rồi chỉ promote sang tham chiếu chính thức sau khi các test hoàn tất.

### 13.2 Nhiều job native + job ghép

- Job AMD64: build, chạy test, scan, push tag/digest AMD64.
- Job ARM64: build, chạy test, scan, push tag/digest ARM64.
- Job tổng hợp: **đợi cả hai job thành công**, xác minh cùng commit/policy, ghép index.
- Job nghiệm thu: `imagetools inspect`, kiểm tra danh sách platforms và runtime smoke test; ký/ghi index digest theo chính sách.
- Job phát hành: cập nhật tag ổn định hoặc deploy theo index digest đã được phê duyệt.

Không được để hai job native cùng tự ghi đè tag tổng hợp. Không chạy job ghép chỉ vì **một** matrix job đã xong.

### 13.3 Kiểm soát tính tái lập

Để tránh hai biến thể phát hành từ hai nguồn khác nhau, ghi lại:

| Thành phần | Giá trị cần khóa hoặc kiểm tra |
| --- | --- |
| Mã nguồn | Commit SHA hoặc source digest của cùng bản phát hành |
| Dependency | Lockfile và nguồn package phù hợp |
| Dockerfile/build frontend | Phiên bản/cú pháp và nội dung đã review |
| Base image | Tag/digest và variant đúng platform |
| Build args | Chỉ các giá trị đã phê duyệt; không đưa secret vào ARG |
| Target platform | Danh sách `linux/amd64`, `linux/arm64`, variant nếu cần |
| Builder | Version/driver và cách cross-compile/emulation |
| Outputs | Manifest digest từng platform, index digest tổng hợp |
| Quality gates | Test, scan, SBOM, provenance và kết quả nghiệm thu |

Việc tách runner không làm mất tính nhất quán nếu những dữ liệu này được kiểm soát. Ngược lại, ngay cả một Buildx job đa nền tảng cũng có thể không tái lập nếu base tag và dependency không được quản lý.

## 14. Các lỗi thường gặp khi công bố một tham chiếu đa nền tảng

| Biểu hiện | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Index/tag thiếu ARM64 hoặc platform metadata không đúng | `imagetools inspect` tag đích, kiểm tra source và bước push |
| `exec format error` khi chạy ARM64 | Binary AMD64 bị copy vào manifest ARM64 hoặc không có emulation | Kiểm tra target compile, runtime artifact và chạy native test |
| `buildx build --platform ...` báo unsupported platform | Builder chỉ có một kiến trúc, không có emulation/cross-compile | `buildx inspect --bootstrap`, thiết lập native node/QEMU/toolchain phù hợp |
| `FROM` không có manifest cho target | Base image chỉ phát hành một kiến trúc | `imagetools inspect` image nền, chọn base/phiên bản khác |
| Buildx báo multi-platform không được hỗ trợ với driver/store | Driver/image store không hỗ trợ kiểu output yêu cầu | Chọn builder phù hợp, containerd image store hoặc `--push` |
| Sau build không thấy image đa nền tảng trong `docker images` | Output nằm ở builder cache/registry, hoặc local store giới hạn | Kiểm tra `--push`/`--load` và builder driver |
| Hai job push cùng `:1.0`, cuối cùng chỉ còn một platform | Tag bị ghi đè lần lượt, không có job ghép index | Dùng tag/digest trung gian và `imagetools create` |
| `imagetools create` thất bại | Sai ref, thiếu quyền đọc/ghi, registry/media type không tương thích | Kiểm tra login, manifest nguồn, registry support |
| Tag phát hành có hai platform nhưng app lỗi ở một platform | Native library/ABI hoặc runtime config của biến thể đó lỗi | Chạy smoke test trên host native từng platform |
| Push thành công nhưng deploy dùng version cũ | Deployment pin digest/tag khác, pull policy hoặc cache | Kiểm tra index digest thực tế ở registry và tham chiếu deployment |
| Index inspect thấy `unknown/unknown` | Descriptor attestation hoặc entry không phải runtime image | Xem media type/annotations, phân biệt với thiếu platform thật |
| AMD64 chạy nhanh, ARM64 build rất lâu | QEMU emulation hoặc native dependencies | So sánh builder thực thi, dùng native ARM64 runner/cross-compile |
| Build có hai platform nhưng output thứ hai không qua test | Pipeline không chạy test riêng hoặc bỏ qua matrix failure | Cổng test per platform, job ghép chỉ sau khi cả hai pass |
| Tag index bị thay đổi sau khi ký | Re-push, thay một manifest, thêm metadata/attestation | Đối chiếu index digest ký với digest hiện tại; quy trình promote |
| Registry scanner chỉ quét một platform | Scanner không hiểu index hoặc chỉ chọn variant mặc định | Kiểm tra phạm vi scan, chạy scan per-platform theo yêu cầu |
| Pull Windows/Linux trong cùng index thất bại | Host/OS version hoặc isolation không tương thích | Kiểm tra OS platform, Windows base/host compatibility |
| `docker compose up` chạy image x86 trên máy ARM và lỗi | Compose `platform` bị ghim hoặc thiếu manifest native | Kiểm tra `platform` và index, tránh ghim sai |
| Cùng tag nhưng image khác nhau theo host | Đây có thể là hành vi đúng của multi-platform index | So index digest và platform-specific manifest digest |

### 14.1 Trình tự chẩn đoán có hệ thống

Khi container không chạy trên một kiến trúc:

1. Chạy `docker context show` và xác nhận host/runtime đang đích thực ở platform nào.
2. Chạy `docker buildx imagetools inspect <image>` để xem registry tag có trỏ tới index và có platform phù hợp không.
3. Nếu thiếu platform, kiểm tra build command, builder/driver, base image và job push/ghép.
4. Nếu có platform nhưng container lỗi, kiểm tra binary, dynamic loader, OS/ABI, runtime deps và logs.
5. Đối chiếu digest đã test với digest đang deploy; không suy đoán chỉ từ tên tag.
6. Kiểm tra CI gates và provenance của từng biến thể, đặc biệt khi nhiều runner.
7. Sửa đúng nguyên nhân rồi build, thử chạy native, ghép lại và ghi **index digest mới**.

Không dùng mẹo đổi tên tag hoặc sửa metadata platform để che binary sai. Cần **tạo lại artifact đúng kiến trúc**.

## 15. Đảm bảo hiệu năng và giới hạn tài nguyên của quá trình gộp

Việc gộp manifest thường có chi phí khác với việc build image thực tế. `imagetools create` chủ yếu thao tác metadata/manifest qua registry khi nguồn đã tồn tại; còn `buildx build --platform ...` phải biên dịch/tạo filesystem cho từng target và có thể tốn CPU, RAM, I/O.

Vì vậy cần phân biệt:

- **Build bottleneck:** compiler, dependency native, QEMU, base image pull, cache invalidation.
- **Publish bottleneck:** upload layers, nén/export artifact, registry latency.
- **Merge/index bottleneck:** truy xuất manifest nguồn, xác thực registry, ghi index và đảm bảo đồng bộ job.
- **Verification bottleneck:** chờ test per-platform hoặc scanner cho từng biến thể.

### 15.1 Cache theo nền tảng

Cache có thể được chia sẻ cho những bước thật sự dùng chung, nhưng kết quả biên dịch cho AMD64 và ARM64 **không đương nhiên hoán đổi được**. BuildKit xét target platform và nội dung đầu vào theo cache key phù hợp. Cần tách input dependency không đổi khỏi source thay đổi, và sử dụng cache mount/remote cache đúng phạm vi.

Không đánh đổi sự đúng đắn bằng cách ép dùng chung cache chứa native binaries giữa hai kiến trúc.

### 15.2 Tăng quy mô build khi cần

Nếu QEMU quá chậm, cân nhắc native ARM64 runner hoặc builder nhiều node theo quyền và khả năng hạ tầng. Nếu CI mất cache do runner tạm thời, cấu hình `--cache-from`/`--cache-to` thích hợp và bảo vệ quyền registry cache.

Một image đa nền tảng không nhất thiết có tổng kích thước tải về trên mỗi host bằng **tổng kích thước tất cả biến thể**. Host thông thường tải đúng config/layers của manifest được chọn; registry vẫn lưu các nội dung liên quan nhiều platform.

## 16. Câu hỏi tự kiểm tra

1. **Vì sao một tag có thể phục vụ cả AMD64 và ARM64?** Vì tag có thể trỏ đến index/manifest list với descriptors của nhiều manifest image theo platform.
2. **Index có gộp hai binary thành một executable chung không?** Không. Nó chọn giữa các artifact được build riêng đúng kiến trúc.
3. **Manifest digest và index digest có giống nhau không?** Không. Chúng định danh những tài liệu khác nhau theo nội dung.
4. **`docker buildx build --platform linux/amd64,linux/arm64 --push` làm gì?** Xây và công bố các biến thể được yêu cầu rồi tạo tham chiếu index thích hợp nếu builder/registry hỗ trợ.
5. **Có thể tạo index sau khi hai runner đã push hai image riêng không?** Có, dùng `docker buildx imagetools create` khi điều kiện và registry phù hợp.
6. **Hai job cùng push `api:1.0` từ hai kiến trúc có tự gộp index không?** Không. Tag có thể bị ghi đè; cần giai đoạn ghép rõ ràng.
7. **Vì sao `--push` thường thuận lợi cho index?** Registry hỗ trợ lưu/phân phối manifest và index, trong khi local image store có thể giới hạn theo phiên bản/cấu hình.
8. **`--platform linux/arm64` có tự khiến máy AMD64 chạy được ARM64 không?** Không. Cần khả năng thực thi phù hợp như emulation hoặc host ARM64 native.
9. **Tại sao cần kiểm tra index bằng `imagetools inspect`?** Để xác minh thật sự có các biến thể/platform/digest được công bố trên registry.
10. **Nếu index có cả hai platform, đã đủ kết luận ứng dụng chạy đúng chưa?** Chưa; cần kiểm tra binary/ABI và chạy smoke tests trên nền tảng mục tiêu.
11. **`FROM --platform=$BUILDPLATFORM` phù hợp với trường hợp nào?** Với stage toolchain hỗ trợ cross-compile, giúp compiler chạy trên nền tảng builder.
12. **Nếu pin digest của manifest AMD64, có còn tham chiếu nhiều platform không?** Không. Muốn khóa index đa nền tảng thì dùng digest của **index**.
13. **Một entry `unknown/unknown` luôn là lỗi image không?** Không. Có thể là attestation descriptor; cần xem metadata thực tế.
14. **Vì sao ký image phải quan tâm index digest?** Vì thay một biến thể hoặc metadata có thể đổi index digest, và chữ ký phải tương ứng với artifact thực sự deploy.
15. **Khi một nền tảng chưa test thành công, có nên phát hành index đầy đủ không?** Không nếu nền tảng đó thuộc phạm vi release bắt buộc; job ghép/đẩy phải chặn.
16. **Sự khác biệt giữa tối ưu build và tối ưu manifest merge là gì?** Build tạo artifact theo platform, còn merge phần lớn gom tham chiếu/metadata đã tạo; điểm tốn thời gian có thể khác nhau.
17. **Image đa nền tảng có làm một host tải tất cả variants không?** Không nhất thiết; thông thường client chọn một manifest phù hợp để lấy các layer cần dùng.
18. **Khi Windows image không chạy trên host, chỉ nhìn architecture đã đủ không?** Không; cần OS/version/isolation và các giới hạn runtime tương ứng.

**Ghi nhớ:** Một tham chiếu công bố có thể phục vụ nhiều nền tảng nhờ **OCI image index/Docker manifest list**. Buildx tạo những biến thể thật bằng `--platform` và công bố bằng `--push`; hoặc các runner native build riêng rồi **ghép với `imagetools create`**. Hãy xác minh **cả index digest, manifest digest theo platform và việc chạy trên host mục tiêu**, kết hợp kiểm thử, quét bảo mật và provenance trước khi đưa một tag đa nền tảng vào sử dụng.

