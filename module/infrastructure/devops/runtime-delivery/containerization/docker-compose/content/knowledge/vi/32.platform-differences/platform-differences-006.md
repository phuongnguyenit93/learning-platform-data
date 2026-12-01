# Phân biệt kiến trúc amd64 với arm64 khi chọn hoặc build image

## 1. Tình huống: Compose chạy trên máy Intel nhưng lỗi trên máy Apple Silicon

Nhóm phát triển một stack **Docker Compose** gồm API, Redis, PostgreSQL và worker. Trên một máy Linux x86-64, `docker compose up -d` chạy bình thường. Khi đồng nghiệp dùng Mac có chip Apple Silicon hoặc CI chuyển sang runner ARM64, service API không khởi động, báo một trong các lỗi:

```text
no matching manifest for linux/arm64 in the manifest list entries
exec /usr/local/bin/app: exec format error
```

Có người đề nghị thêm:

```yaml
services:
  api:
    platform: linux/amd64
```

Lệnh có thể chạy nếu nền tảng có emulation phù hợp, nhưng nó cũng có thể chậm, làm dependency native lỗi hoặc che việc image chưa hỗ trợ ARM64. Thêm `platform` không tự tạo image ARM64; và Docker Compose **không tự chuyển đổi instruction set của binary**.

Để chẩn đoán và chọn cách làm đúng, cần hiểu ba tầng độc lập:

1. **Docker Engine/runtime đang chạy trên kiến trúc gì?** Đừng chỉ nhìn kiến trúc laptop dùng CLI.
2. **Registry có image phù hợp với kiến trúc đích không?** Một tag có thể trỏ tới **một image** hoặc một **manifest list/OCI image index** chứa nhiều platform variants.
3. **Code và dependency trong image có thực sự tương thích không?** Container image mang đúng nhãn `linux/arm64` vẫn có thể chứa executable `amd64` bị copy sai.

Bài thuộc chương **Khác biệt nền tảng** của module **DEVOPS_DOCKER_COMPOSE**. Nội dung giúp bạn lựa chọn và build image cho ứng dụng nhiều container có service, network, volumes, environment, healthcheck và secrets, để môi trường phát triển/kiểm thử có thể tái tạo trên cả **amd64** lẫn **arm64**.

> **Nguyên tắc:** Ưu tiên **image multi-platform thật** và chạy **native** trên kiến trúc đích. Chỉ ép một kiến trúc khác bằng `platform` khi đã kiểm tra builder/runtime hỗ trợ và biết rõ chi phí emulation.

## 2. Bảng thuật ngữ: amd64, arm64, OS và platform

### 2.1. amd64 và arm64 là hai bộ lệnh CPU khác nhau

| Thuộc tính | amd64 | arm64 |
|---|---|---|
| Họ kiến trúc | x86-64 (AMD64) | AArch64 (ARM 64-bit) |
| Alias thường gặp trên Linux | `x86_64` | `aarch64` |
| Giá trị OCI/Docker architecture | `amd64` | `arm64` |
| Platform Linux thường dùng | `linux/amd64` | `linux/arm64` |
| Máy thường thấy | Server/desktop Intel, AMD | Apple Silicon, ARM server, ARM dev board |
| Binary native | ELF machine x86-64 | ELF machine AArch64 |
| Tự chạy chéo không cần hỗ trợ? | Không | Không |

Không nhầm:

- `arm64` **khác** `arm` 32-bit, ví dụ `linux/arm/v7`.
- `x86_64` là tên Linux/`uname` hay dùng; trong Compose, viết `amd64`.
- `aarch64` là tên nhiều toolchain dùng; trong Compose, viết `arm64`.
- `linux/arm64/v8` đôi khi xuất hiện dưới dạng platform có variant. Phần lớn ví dụ Compose dùng `linux/arm64`; không tự biến nó thành `linux/arm/v8` vì `arm` là kiến trúc 32-bit khác.
- Một CPU hỗ trợ x86-64 **không bảo đảm** mọi instruction extension x86-64 mới như AVX2/AVX-512; một image đúng `amd64` vẫn có thể báo `Illegal instruction` nếu binary đòi mức CPU mới.

### 2.2. Docker platform là tổ hợp OS/architecture/variant

Cú pháp thông dụng:

```text
OS/ARCH[/VARIANT]
```

Ví dụ:

```text
linux/amd64
linux/arm64
linux/arm64/v8
linux/arm/v7
windows/amd64
```

Phần `linux` và `windows` quan trọng không kém CPU: một Windows container image không tự chạy trên Linux Engine chỉ vì CPU đều là AMD64. Docker Desktop trên macOS/Windows thường chạy **Linux containers trong một VM Linux**. Do đó máy Mac `darwin/arm64` có thể điều khiển Docker Engine `linux/arm64`.

### 2.3. Bốn thông số dễ bị trộn

| Thông số | Ví dụ | Ai quyết định? |
|---|---|---|
| **CLI client OS/Arch** | `darwin/arm64` | Máy bạn chạy lệnh `docker` |
| **Docker Engine OS/Arch** | `linux/amd64` | Daemon/VM/remote host của Docker context |
| **Build platform** | `linux/amd64` | Node thực thi các bước build |
| **Target image platform** | `linux/arm64` | `--platform` lúc build hoặc `build.platforms` |
| **Runtime requested platform** | `linux/arm64` | `services.api.platform` hoặc default Engine |

Sơ đồ:

```mermaid
flowchart LR
    CLI["Laptop chạy Docker CLI<br/>darwin/arm64"]
    ENG["Docker Engine / VM hoặc remote<br/>linux/amd64"]
    BUILDER["BuildKit builder<br/>linux/amd64 + emulation nếu có"]
    REG["Registry tag<br/>OCI image index"]
    A["manifest linux/amd64"]
    B["manifest linux/arm64"]
    RUN["Compose service api<br/>runtime platform"]
    CLI -->|"Docker context"| ENG
    CLI -->|"buildx"| BUILDER
    BUILDER --> REG
    REG --> A
    REG --> B
    ENG --> RUN
    RUN -->|"chọn đúng manifest"| REG
```

Đừng suy `uname -m` ở máy chạy CLI là platform mà remote Docker Engine đang sử dụng. Khi điều tra, ghi **cả client, server, context và builder**.

## 3. Xác định chính xác kiến trúc máy và Docker Engine

### 3.1. Các lệnh kiểm tra không sửa state

```bash
docker context show
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker buildx version
docker buildx ls
```

`docker version` thường hiển thị hai phần **Client** và **Server**, mỗi phần có `OS/Arch` riêng. `docker info` phản ánh Engine đang kết nối; giá trị architecture có thể hiện theo alias như `x86_64` thay vì chuỗi OCI `amd64`.

Ví dụ tình huống hợp lệ:

```text
Client OS/Arch: darwin/arm64
Server OS/Arch: linux/amd64
Selected context: remote-linux-x86
```

Nó có nghĩa bạn đang gõ lệnh trên Mac ARM nhưng container chạy trên **remote Engine AMD64**. Kết luận “Docker sẽ tự pull ARM64 vì laptop ARM” trong tình huống này là sai.

Trên Linux host có thể kiểm tra CPU host thêm bằng:

```bash
uname -m
```

`uname -m` trong WSL2/Docker Desktop VM/remote shell cũng phụ thuộc **máy và namespace đang thực hiện lệnh**. Hãy ưu tiên `docker version` / `docker info` để xác định **đích Docker**.

### 3.2. Xem builder riêng với Engine

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

`docker buildx inspect --bootstrap` báo builder driver, nodes và `Platforms` mà BuildKit công bố. Một builder `docker-container` có thể là daemon BuildKit riêng; các builder node cũng có thể chạy trên nhiều máy.

**Đừng nhầm** “builder quảng bá `linux/arm64`” với “CI chắc chắn chạy test ARM64 native”. Builder có thể dùng QEMU để thực thi `RUN` cho kiến trúc khác. Và việc build thành công không chứng minh runtime/ứng dụng hoạt động trên server ARM thật.

### 3.3. Xem đúng image đã được Docker Engine tải

Sau khi image có trong local image store:

```bash
docker image inspect python:3.12-alpine \
  --format 'OS={{.Os}} Architecture={{.Architecture}} Variant={{.Variant}}'
```

Kết quả thường là một **variant cục bộ** theo daemon/image store, không nhất thiết đại diện toàn bộ các kiến trúc mà tag đang có trên registry.

Trong Docker Engine/API mới có hỗ trợ image store multi-platform, `docker image inspect --platform linux/arm64 ...` có thể chọn variant cụ thể (Docker API **1.49+**); không giả định flag này có trên mọi CLI. Dùng `docker buildx imagetools inspect` để kiểm tra **manifest ở registry** thay vì chỉ inspect một image đã pull.

### 3.4. Nguyên tắc ghi nhận trong ticket lỗi

```text
Compose project: <project thực>
Docker context: <context thực>
CLI OS/Arch: <client thực>
Engine OS/Arch: <server thực>
Buildx builder: <driver/node/platforms thực>
Image reference: <repository:tag hoặc digest>
Requested service.platform: <có/không; giá trị thực>
Image local .Os/.Architecture: <đã kiểm tra>
Runtime platform: <đã xác minh>
Error: <lỗi chính xác và thời điểm>
```

Không coi giá trị ví dụ thành số liệu đã đo. Metadata image có thể gắn với tag **mutable**; khi cần tái lập incident, ghi digest và thời điểm deploy.

## 4. Một image tag có thể chứa nhiều kiến trúc như thế nào?

### 4.1. Manifest đơn và OCI image index

Registry có thể lưu:

- Một **image manifest** cụ thể cho `linux/amd64`.
- Một image manifest khác cho `linux/arm64`.
- Một **OCI image index** hoặc Docker manifest list trỏ tới cả hai, mỗi entry kèm `os`/`architecture`/`variant` và digest.

```mermaid
flowchart TD
    TAG["registry.example.invalid/team/api:1.0"]
    INDEX["OCI image index<br/>digest sha256:INDEX"]
    AMD["Image manifest<br/>linux/amd64<br/>digest sha256:AMD"]
    ARM["Image manifest<br/>linux/arm64<br/>digest sha256:ARM"]
    CL["Docker Engine chọn variant<br/>theo requested platform"]
    TAG --> INDEX
    INDEX --> AMD
    INDEX --> ARM
    CL --> INDEX
```

Các `sha256:INDEX`/`sha256:AMD` chỉ là nhãn sơ đồ, **không phải digest hợp lệ để copy vào lệnh**.

Khi bạn chạy:

```bash
docker compose up -d
```

với image multi-platform và không ép `platform`, Docker thường chọn variant khớp platform mà Engine/runtime cần. **Một tên tag thống nhất không có nghĩa mọi máy tải cùng một byte image**: mỗi kiến trúc có thể có layers khác nhau.

### 4.2. Kiểm tra manifest ở registry, không phải đoán từ tên tag

```bash
docker buildx imagetools inspect python:3.12-alpine
```

Quan sát các mục `Platform: linux/amd64`, `Platform: linux/arm64` nếu tag đang có chúng. Registry có thể thay đổi danh sách theo tag/release; hãy kiểm tra **đúng tag/digest sắp triển khai**, không suy từ logo Docker Official Image hoặc kết quả kiểm tra một tag khác.

Lệnh thay thế cho người cần raw JSON:

```bash
docker buildx imagetools inspect --raw python:3.12-alpine
```

Trong image index mới, có thể xuất hiện một vài descriptor `unknown/unknown` dùng cho attestations/provenance. **Không** xem `unknown/unknown` là kiến trúc CPU sẽ chạy ứng dụng; xác nhận entry thực sự có `os=linux` và `architecture=amd64/arm64`.

### 4.3. Tag, digest của index và digest của variant

| Tham chiếu | Tác động |
|---|---|
| `team/api:1.0` | Tag có thể mutable; platform được chọn theo index/runtime |
| `team/api@sha256:<INDEX_DIGEST>` | Pin index; Engine vẫn chọn variant phù hợp trong index |
| `team/api@sha256:<AMD64_MANIFEST_DIGEST>` | Pin một manifest AMD64 cụ thể; không tự trở thành ARM64 |
| `team/api-amd64:1.0` | Tag dành riêng AMD64 nếu publisher chỉ xuất một variant |
| `team/api-arm64:1.0` | Tag dành riêng ARM64 |

Nếu mục tiêu là **một release dùng trên cả AMD64 và ARM64**, pin **digest index multi-platform** có thể vừa đảm bảo tính bất biến vừa cho phép runtime chọn variant. Pin chỉ digest của leaf manifest AMD64 rồi deploy sang ARM64 thường không giải quyết được bài toán.

**Bảo mật chuỗi cung ứng:** index đúng platform không thay thế kiểm tra nguồn image, chữ ký, SBOM, provenance, CVE và policy. Mỗi variant có thể có tập native libraries khác nhau nên cần scan/test cả hai.

### 4.4. Một tag chỉ AMD64 trên máy ARM sẽ ra sao?

Nếu registry không có manifest `linux/arm64` cho tag bạn yêu cầu, Engine có thể trả:

```text
no matching manifest for linux/arm64 in the manifest list entries
```

Giải pháp ưu tiên:

1. Kiểm tra lại tag/digest thực sự được Compose dùng.
2. Xem manifest list và danh sách platform do nhà phát hành công bố.
3. Chọn tag có ARM64 variant nếu có.
4. Nếu image tự build, bổ sung pipeline build+test ARM64 và publish index nhiều kiến trúc.
5. Chỉ cân nhắc chạy AMD64 qua emulation nếu runtime hỗ trợ và rủi ro hiệu năng/compatibility chấp nhận được.

Không sửa `platform: linux/amd64` vô điều kiện trên mọi service để che việc một dependency chưa có ARM64 image.

## 5. platform của service trong Compose quyết định điều gì?

### 5.1. Không đặt platform: chọn platform phù hợp Engine

```yaml
services:
  api:
    image: python:3.12-alpine
```

Đây là lựa chọn đơn giản khi image có nhiều platform variants: Linux AMD64 Engine chọn AMD64; Linux ARM64 Engine chọn ARM64, theo khả năng image/registry.

**Không cam kết** image trong cache đã tải đúng phiên bản: có thể cần `docker compose pull`/`up --pull` theo chính sách release và kiểm tra resolved digest.

### 5.2. Đặt platform: yêu cầu runtime cụ thể

```yaml
services:
  api:
    image: python:3.12-alpine
    platform: linux/amd64
```

Đoạn trên yêu cầu service tạo container cho **linux/amd64**, ngay cả khi Engine là linux/arm64. Nếu Engine có emulation phù hợp, container có thể chạy nhưng sẽ là AMD64 **được emulation**, không tự trở thành binary ARM64. Nếu không hỗ trợ, việc pull/start có thể lỗi.

Tương tự:

```yaml
services:
  api:
    image: python:3.12-alpine
    platform: linux/arm64
```

yêu cầu variant ARM64. Trên Engine AMD64, việc chạy có thể cần emulation hoặc không được hỗ trợ.

### 5.3. Giá trị platform dùng ở bước pull **và** build

Theo Compose Specification, `services.api.platform` xác định platform container; khi service còn có `build`, Compose cũng dùng platform đó trong việc chọn target build tương thích. Nếu không khai báo `build.platforms`, Compose đưa service platform vào tập target mặc định.

Ví dụ:

```yaml
services:
  api:
    image: team/api:local
    platform: linux/arm64
    build:
      context: .
```

Về ý định, Compose cần image ARM64 để chạy. **Không** giả định máy AMD64 tự cross-compile mọi code sang ARM64: Dockerfile/build system vẫn cần thực thi/biên dịch cho platform đích và có BuildKit support.

### 5.4. Lưu ý DOCKER_DEFAULT_PLATFORM

Docker CLI có thể chịu ảnh hưởng của biến môi trường `DOCKER_DEFAULT_PLATFORM`. Một shell còn biến này từ lần thử trước có thể làm pull/build/run chọn platform ngoài dự kiến.

Trên Bash/Zsh:

```bash
printenv DOCKER_DEFAULT_PLATFORM
```

Trên PowerShell:

```powershell
Get-Item Env:DOCKER_DEFAULT_PLATFORM -ErrorAction SilentlyContinue
```

Nếu được tổ chức cho phép và biến đó **không phải cấu hình có chủ đích**, xóa ở phiên shell hiện tại để điều tra lại:

```bash
unset DOCKER_DEFAULT_PLATFORM
```

Trên PowerShell:

```powershell
Remove-Item Env:DOCKER_DEFAULT_PLATFORM -ErrorAction SilentlyContinue
```

Không thay đổi môi trường CI/production của người khác một cách tùy tiện. Ghi rõ biến này trong runbook/preflight nếu nhóm chủ ý dùng nó.

## 6. build.platforms khác gì services.platform?

### 6.1. Một platform chạy, một tập platform để build

```yaml
services:
  api:
    image: registry.example.invalid/team/api:1.0
    platform: linux/amd64
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
```

- `platform: linux/amd64`: container API của service **chạy** theo variant AMD64.
- `build.platforms: [...]`: yêu cầu builder tạo image cho **hai target platforms**.
- Build spec yêu cầu tập `build.platforms` chứa platform mà service cần chạy nếu có khai báo `platform`.
- Một builder/image store không hỗ trợ xuất/storing image multi-platform sẽ từ chối hoặc cần dùng một output phù hợp như registry push.

Đừng dùng `build.platforms` để yêu cầu Compose **tự chạy hai container, một AMD64 và một ARM64**. Service chỉ có một `platform` cho lần tạo container; `build.platforms` là **đầu ra build**.

### 6.2. Cấu hình mâu thuẫn

```yaml
services:
  api:
    platform: linux/amd64
    build:
      context: .
      platforms:
        - linux/arm64
```

Ví dụ này **mâu thuẫn**: yêu cầu runtime AMD64 nhưng chỉ build ARM64. Compose Build Specification quy định phải có target khớp platform của service trong danh sách `build.platforms`.

**Không** sửa bằng việc thêm một tag giả định sẽ cho AMD64; cần nhất quán architecture mục tiêu.

### 6.3. Single-platform build thường dễ kiểm tra hơn

Khi phát triển local, build **một** variant phù hợp Engine:

```yaml
services:
  api:
    build:
      context: .
    image: team/api:dev-local
```

Khi muốn build cho một mục tiêu cụ thể:

```yaml
services:
  api:
    platform: linux/arm64
    build:
      context: .
      platforms:
        - linux/arm64
```

Cấu hình thứ hai có thể build được trên builder không-native (đặc biệt Dockerfile không có `RUN` cần emulation), nhưng **chạy** container ARM64 trên AMD64 vẫn phụ thuộc runtime hỗ trợ. Đây là hai câu hỏi tách riêng.

### 6.4. Không dùng Compose config để “test image đã chạy được”

```bash
docker compose config --quiet
docker compose config --images
```

`config --quiet` kiểm tra syntax/consistency của model; `--images` liệt kê **tham chiếu image**, không xác minh manifests, native dependencies, executable hoặc QEMU. Phải kiểm tra registry/builders và chạy smoke tests thật trên mỗi kiến trúc.

## 7. Chiến lược build cho amd64 và arm64

### 7.1. Ba chiến lược chính theo Docker Docs

| Chiến lược | Cơ chế | Khi nên dùng | Giới hạn |
|---|---|---|---|
| **Emulation (QEMU/binfmt)** | Builder chạy lệnh target-arch thông qua emulator | Demo, image ít native compile, CI nhỏ | Có thể chậm, nhất là compile/compression; phụ thuộc kernel/runner |
| **Nhiều native nodes** | BuildKit điều phối node AMD64 và ARM64 thật | CI/prod multiarch cần tốc độ/tin cậy | Cần hạ tầng, cache, secret isolation và quyền builder |
| **Cross-compilation** | Compiler chạy trên build host, xuất binary cho TARGETARCH | Go/Rust/C/C++ khi toolchain hỗ trợ | Native libraries, CGO, linker và package của target phải đúng |

### 7.2. Emulation không đồng nghĩa binary được biên dịch lại

QEMU user-mode giúp chạy instruction của một kiến trúc trên kiến trúc khác. Một process AMD64 trên host ARM64 có thể nhận kết quả `platform.machine()` phù hợp guest nếu emulation hoạt động; nó **không** phải chương trình ARM64 native.

- Có thể cần emulation để thực thi `RUN apt-get`/`RUN pip install` trong image foreign arch.
- Docker Desktop hỗ trợ các kịch bản multi-platform thông dụng, nhưng hiệu năng và tùy chọn có thể thay đổi theo VM manager/phiên bản.
- Docker Engine Linux tự quản có thể cần QEMU/binfmt registration phù hợp; **không mặc định cài** trong lab này.
- Không chạy `docker run --privileged ... binfmt --install all` trên host chia sẻ/production chỉ để vượt qua lỗi. Thao tác chỉnh binfmt host cần quyền và phê duyệt riêng.
- Một hệ thống chỉ có builder cross-platform nhưng runtime không hỗ trợ chạy foreign binary vẫn có thể **build được, run lỗi**.

### 7.3. Buildx kiểm tra builder trước

```bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
```

`Platforms` trong output giúp thấy target mà builder quảng bá. Nếu thiếu target, phải xem builder driver, node và emulation availability. Không thêm `--platform linux/arm64` một cách mù quáng rồi cho rằng builder chắc chắn có thể thực thi mọi `RUN`.

### 7.4. --push và --load khác nhau

Với multi-platform publication:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/team/api:1.0 \
  --push .
```

**Ví dụ trên không chạy được nguyên văn** vì `registry.example.invalid` là placeholder không có thật. Thay bằng registry/repository mà bạn **có quyền publish**, login an toàn và chỉ dùng nguồn code đã được review.

- `--push` đẩy manifests/layers lên registry, tạo một tham chiếu multi-platform cho deployment.
- `--load` truyền image vào Docker Engine local image store, thường phù hợp **single-platform**. Với builder driver `docker-container` và **classic Docker image store**, không thể load một multi-platform index như cách push lên registry. Engine có **containerd image store** hỗ trợ multi-platform có hành vi khác.
- Một lệnh buildx dùng driver `docker-container` **không có `--push`/`--load`** có thể chỉ lưu kết quả trong build cache: `docker compose up` sau đó không thấy image đã build.
- `docker compose build --push` là lệnh khác có thể xuất/push service images khi cấu hình image/builder cho phép; vẫn phải kiểm tra output có đúng các variants.

### 7.5. Chi phí và kiểm thử native

QEMU phù hợp để kiểm tra tính tương thích cơ bản, không phải số liệu hiệu năng production. Để đo throughput, latency hoặc native extensions, ưu tiên runner AMD64 và ARM64 **thật** (hoặc môi trường đại diện được đội vận hành phê duyệt).

Một release multiarch nên có:

- Build cho mọi target bắt buộc.
- Smoke test/healthcheck **trên từng kiến trúc**.
- Test database driver, crypto, compression, native modules.
- Kiểm tra manifest index trước deploy.
- Pin digest, scan/security attestation cho cả variants.
- Ghi kết quả tách AMD64 và ARM64, không gộp một trạng thái “build passed”.

## 8. Dockerfile và binary phụ thuộc kiến trúc

### 8.1. Code Python thuần vs native wheels

Một script Python chỉ dùng thư viện chuẩn thường dễ đóng gói multiarch: image `python:3.12-alpine` cung cấp interpreter phù hợp theo platform, script `.py` không chứa machine code của app.

Nhưng:

- Python packages có `.so` native extensions (ví dụ cryptography/numpy/psycopg binary variants) cần wheel đúng **OS + arch + ABI + libc**.
- Node.js native addon `.node` có kiến trúc và ABI riêng.
- Go/C/Rust native executable mang target architecture.
- Java bytecode thường portable, nhưng JNI/native libraries, JRE base image và system packages vẫn là platform-specific.
- Nếu bạn `COPY` thư mục `node_modules`/`venv` hoặc binary đã build trên laptop AMD64 vào ARM64 image, tag ARM64 **không sửa binary bên trong**.

### 8.2. Không copy dependency native từ host vào image

Phản ví dụ:

```dockerfile
FROM node:22-alpine
COPY node_modules/ /app/node_modules/
COPY . /app/
CMD ["node", "/app/server.js"]
```

Nếu `node_modules` được cài trên host AMD64, nó có thể chứa native add-ons AMD64 trong một image được build với target ARM64. Đây là nguyên nhân rất phổ biến của `exec format error`, `invalid ELF header` hoặc lỗi load shared library.

Thực hành tốt hơn:

- `.dockerignore` loại trừ `node_modules`, `venv`, build artifacts host.
- Cài dependencies **bên trong build stage cho target thích hợp**.
- Với toolchain cross compile, đặt `TARGETOS`/`TARGETARCH` rõ ràng.
- Nếu dùng prebuilt binaries, chọn download URL/checksum theo target architecture.
- Kiểm thử binary bằng `file`/`readelf` trên Linux khi có công cụ; không lấy image metadata làm bằng chứng duy nhất.

### 8.3. libc là một chiều tương thích riêng

Cùng `linux/amd64`, image Alpine thường dùng **musl libc**, Debian/Ubuntu thường dùng **glibc**. Một binary động được link glibc có thể không chạy trong Alpine dù kiến trúc CPU đúng. Ngược lại, `manylinux` và `musllinux` wheels không phải khái niệm đồng nghĩa.

Phân loại lỗi:

| Dấu hiệu | Có thể thuộc chiều nào? |
|---|---|
| `no matching manifest` | Registry thiếu image variant cho platform |
| `exec format error` | Binary/interpreter sai CPU arch hoặc format |
| `no such file or directory` khi binary tồn tại | Dynamic loader/shebang interpreter thiếu, đôi khi khác libc |
| `Error loading shared library` | Sai libc/ABI/dependency |
| `Illegal instruction` | Binary đòi CPU instruction extension không có |
| Python `No matching distribution found` | Thiếu wheel/sdist phù hợp target/Python version |
| `qemu: uncaught target signal` | Lỗi ứng dụng hoặc giới hạn emulation/native dependency |
| Container `Up` nhưng healthcheck fail | Runtime đã start nhưng app/dependency chưa khỏe |

## 9. Lab tự chứa: build API native và đọc kiến trúc runtime

Lab dùng Python 3.12 Alpine và **không cần cài package ngoài**, phù hợp để kiểm tra sự khác biệt amd64/arm64 trước khi đụng native dependencies.

**Mục tiêu:**

1. Phân biệt Client và Server OS/Arch.
2. Kiểm tra danh sách platform của base image trên registry.
3. Build một image theo kiến trúc native mặc định của Docker Engine.
4. Dùng endpoint `/arch` để nhìn kiến trúc mà process Python báo cáo.
5. Kiểm tra `docker image inspect` và container ID để đối chiếu.
6. Dùng **override** `platform: linux/amd64` hoặc `linux/arm64` có chủ đích, **chỉ khi runtime cho phép**.
7. Phân biệt hạn chế platform builder/runtime với lỗi YAML.

**Không cần Docker Hub account** cho phần lab native, nhưng cần tải image `python:3.12-alpine` nếu chưa cache; phần buildx publish ở mục sau là **tùy chọn** và cần registry riêng.

### 9.1. Cấu trúc tệp

```text
compose-platform-lab/
├── compose.yaml
├── compose.amd64.yaml
├── compose.arm64.yaml
├── Dockerfile
├── .dockerignore
└── app.py
```

Tạo một thư mục test riêng trên máy của bạn; các tệp trên là **nội dung lab**, không phải những tệp trong repository bài học hiện tại. Không thực hành trên Docker context production.

### 9.2. app.py — endpoint trả architecture runtime

```python
import json
import os
import platform
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def canonical_arch(machine):
    normalized = machine.lower()
    aliases = {
        "x86_64": "amd64",
        "amd64": "amd64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }
    return aliases.get(normalized, normalized)


RAW_ARCH = platform.machine()
ACTUAL_ARCH = canonical_arch(RAW_ARCH)
EXPECTED = os.getenv("EXPECTED_TARGET_ARCH", "")

if EXPECTED and ACTUAL_ARCH != EXPECTED:
    print(
        "[PLATFORM_MISMATCH]",
        f"expected={EXPECTED}, actual={ACTUAL_ARCH}",
        file=sys.stderr,
        flush=True,
    )
    raise SystemExit(2)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/ready":
            self.respond(200, {"ready": True})
            return
        if self.path == "/arch":
            self.respond(
                200,
                {
                    "service": "api",
                    "python_platform": sys.platform,
                    "machine_raw": RAW_ARCH,
                    "machine_normalized": ACTUAL_ARCH,
                    "expected_arch": EXPECTED or None,
                    "pid": os.getpid(),
                },
            )
            return
        self.respond(404, {"error": "not_found"})


print(
    "[START]",
    f"machine={RAW_ARCH}",
    f"normalized={ACTUAL_ARCH}",
    f"expected={EXPECTED or 'auto'}",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Giới hạn phép đo:** `platform.machine()` cho biết kiến trúc mà runtime Python nhìn thấy trong container. Dưới emulation, đó thường là **kiến trúc của process guest**, không phải CPU vật lý. Vì vậy nó phải được đọc cùng `docker version`/`docker image inspect`; không dùng `machine_normalized` làm bằng chứng chương trình chạy native.

### 9.3. Dockerfile: không mang binary của laptop vào container

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

- Base image sẽ được chọn theo target platform.
- Chỉ copy **source code Python thuần**.
- Không chạy `RUN` để cài native package, giảm yêu cầu emulation trong quá trình build.
- Chạy UID/GID không phải root; không cần ghi dữ liệu ra root filesystem.
- Không dùng lệnh tải binary AMD64 cứng trong Dockerfile.
- `EXPOSE 8000` chỉ mô tả cổng container, không tự mở cổng trên host.

### 9.4. .dockerignore

```dockerignore
.git
__pycache__/
*.pyc
.venv/
venv/
node_modules/
dist/
build/
*.log
.env
secrets/
```

Nó ngăn build context vô tình chứa virtualenv/node_modules/binaries được build trên kiến trúc host, đồng thời giảm nguy cơ đưa secret/log vào image. Không coi `.dockerignore` là biện pháp ngăn secret đã nằm trong Git history hoặc image layers cũ.

### 9.5. compose.yaml — không ép architecture

```yaml
name: compose-platform-lab

services:
  api:
    image: compose-platform-lab-api:native
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:18080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s
```

**Điểm quan trọng:** Không có `platform` và `build.platforms`. Mặc định ta muốn image phù hợp với Engine/builder của môi trường thực hành. API chỉ publish host port trên loopback, không có database/secret thật hoặc volume chứa dữ liệu.

### 9.6. compose.amd64.yaml — override tùy chọn cho AMD64

```yaml
services:
  api:
    image: compose-platform-lab-api:amd64
    platform: linux/amd64
    build:
      platforms:
        - linux/amd64
    environment:
      EXPECTED_TARGET_ARCH: amd64
```

### 9.7. compose.arm64.yaml — override tùy chọn cho ARM64

```yaml
services:
  api:
    image: compose-platform-lab-api:arm64
    platform: linux/arm64
    build:
      platforms:
        - linux/arm64
    environment:
      EXPECTED_TARGET_ARCH: arm64
```

Hai override **không phải hai service** được chạy đồng thời. Chúng được ghép với cùng base Compose trong hai lần thử **riêng**, mỗi lần chạy một target architecture.

`image` cũng có tag khác nhau để tránh vô tình dùng lại image local AMD64 cho lần kiểm tra ARM64. `build.platforms` được cố ý giữ một target tương ứng với `platform` của service.

### 9.8. Preflight trên Engine thử nghiệm

```bash
docker context show
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker buildx inspect --bootstrap
docker buildx imagetools inspect python:3.12-alpine
docker compose config --quiet
```

`docker buildx imagetools inspect` truy cập registry; nếu offline, bước này có thể không chạy được. Không coi lỗi mạng thành bằng chứng image thiếu ARM64.

Ghi vào sổ thực hành platform **Server** và các target builder hỗ trợ, đừng chỉ xem Client.

### 9.9. Build native và khởi động

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=30 api
```

Nếu Compose hỗ trợ `--wait`, có thể dùng:

```bash
docker compose up -d --build --wait --wait-timeout 90
```

Nếu CLI chưa hỗ trợ `--wait`, quan sát healthcheck bằng `ps` và chờ `healthy` trước khi kiểm tra endpoint.

Từ Docker host local:

```bash
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/arch
```

Kết quả **minh họa trên Engine AMD64**:

```json
{
  "service": "api",
  "python_platform": "linux",
  "machine_raw": "x86_64",
  "machine_normalized": "amd64",
  "expected_arch": null,
  "pid": 1
}
```

Trên Engine ARM64, thường thấy `machine_raw: aarch64` và `machine_normalized: arm64`. Không ép mọi nền tảng phải in đúng alias giống ví dụ; công cụ/runtime có thể dùng tên khác.

### 9.10. Xác nhận image/container thực đang chạy

```bash
docker image inspect compose-platform-lab-api:native \
  --format 'Image={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
```

Với Bash/Zsh:

```bash
id="$(docker compose ps -q api)"
docker inspect "$id" --format 'Container={{.Id}} ImageID={{.Image}}'
docker compose exec api python -c "import platform; print(platform.machine())"
```

Trong PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format 'Container={{.Id}} ImageID={{.Image}}'
docker compose exec api python -c "import platform; print(platform.machine())"
```

Không dùng container name cố định hoặc đoán ID. Nếu `id` rỗng, kiểm tra `docker compose ps -a` và logs/output build trước khi inspect.

**Điều đã chứng minh:** image local có metadata platform, container chạy và process in architecture. **Điều chưa chứng minh:** image chạy trên *kiến trúc kia*, không có native dependency lỗi, hoặc hiệu năng production tương đương.

### 9.11. Thử AMD64 hoặc ARM64 có chủ đích (chỉ khi được hỗ trợ)

Trước tiên **dừng lab native** để tránh tranh host port:

```bash
docker compose down
```

Với Engine AMD64 và muốn thử **đúng native AMD64**:

```bash
docker compose -f compose.yaml -f compose.amd64.yaml config --quiet
docker compose -f compose.yaml -f compose.amd64.yaml up -d --build
docker compose -f compose.yaml -f compose.amd64.yaml ps
```

Với Engine ARM64 và muốn thử **đúng native ARM64**:

```bash
docker compose -f compose.yaml -f compose.arm64.yaml config --quiet
docker compose -f compose.yaml -f compose.arm64.yaml up -d --build
docker compose -f compose.yaml -f compose.arm64.yaml ps
```

Sau đó:

```bash
curl -i http://127.0.0.1:18080/arch
```

**Cross-architecture thử nghiệm tùy chọn:** chỉ khi builder có target phù hợp và runtime có emulation, người dùng Engine ARM64 mới thử `compose.amd64.yaml`, hoặc người dùng Engine AMD64 mới thử `compose.arm64.yaml`. Khi thiếu QEMU/binfmt hoặc image không hỗ trợ, lệnh có thể fail; đó là kết quả cần chẩn đoán, **không phải lý do bật `privileged` trên môi trường dùng chung**.

Lưu ý `docker compose -f...` ảnh hưởng cả các lệnh `logs`, `ps`, `down`. Khi đang dùng override, cần dùng cùng cặp `-f` để tránh nhầm cấu hình đã chạy.

### 9.12. Dọn dẹp đúng stack

Sau mỗi lần dùng override:

```bash
docker compose -f compose.yaml -f compose.amd64.yaml down
```

Hoặc nếu đang dùng ARM64 override:

```bash
docker compose -f compose.yaml -f compose.arm64.yaml down
```

Nếu chỉ chạy base:

```bash
docker compose down
```

Bài lab không tạo named volume. Không cần `docker system prune` hoặc xóa images của dự án khác để “sửa platform”. Nếu muốn xóa image demo, xác minh **đúng tag/ID** trong `docker images` và tuân theo chính sách không xóa nhầm cache cần thiết.

**Không dùng `docker compose down -v` để xử lý `exec format error`.** Trong lab không có volume cần giữ, nhưng trong stack thật tùy chọn `-v` có thể xóa named volumes chứa PostgreSQL/Redis. Lỗi CPU architecture phải sửa ở image, executable, builder hoặc runtime; không cần xóa dữ liệu bền vững.

## 10. Từ lab native tới publish image multi-platform

### 10.1. Builder và registry phải sẵn sàng

Để publish một image có cả AMD64 và ARM64, cần:

1. Registry/repository mà bạn có quyền **push**.
2. Dockerfile không copy binary sai kiến trúc.
3. Buildx builder hỗ trợ target platforms thực tế.
4. Các lệnh `RUN`/build dependencies chạy được hoặc cross-compile phù hợp.
5. Permission và token registry được quản lý an toàn, không hard-code trong Dockerfile.
6. CI/test có thể kiểm tra cả variants sau khi publish.

Không lấy registry thật của tổ chức hay tag production làm nơi thử nghiệm nếu chưa được phép.

### 10.2. Ví dụ buildx build --platform hai target

Với đúng `Dockerfile`/`app.py` lab, sau khi có registry thử nghiệm:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/training/compose-platform-api:1.0 \
  --push .
```

Đây là **lệnh mẫu**, `registry.example.invalid` phải được thay bằng một registry thật mà bạn có quyền ghi. Việc `--push` sẽ đẩy image lên registry; không thực hiện khi chưa được phê duyệt hoặc khi source chưa được review.

Vì Dockerfile lab không có `RUN`, build cross-platform có thể chỉ cần giải nén/copy layers cho target. Tuy nhiên builder vẫn phải hỗ trợ xuất artifacts multi-platform và pull đúng base image; điều đó **không xác nhận** runtime có emulation hoặc app native extension hoạt động.

### 10.3. Kiểm tra manifest sau khi push

```bash
docker buildx imagetools inspect \
  registry.example.invalid/training/compose-platform-api:1.0
```

Sau khi thay placeholder bằng image đã publish, bạn phải thấy cả:

```text
Platform: linux/amd64
Platform: linux/arm64
```

Có thể có thêm manifests kiểu attestation `unknown/unknown`; không tính chúng là CPU variants. Nếu chỉ có một architecture, **không** công bố release đã đạt multiarch.

### 10.4. Compose khi tiêu thụ image multi-platform đã publish

Một model production định hướng:

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:<MULTIARCH_INDEX_DIGEST>
    # Không đặt platform cố định nếu muốn Engine tự chọn variant native.
    restart: unless-stopped
```

Đây là mẫu khái niệm với **placeholder không hợp lệ** cho digest. Khi dùng thực tế, thay bằng digest index từ registry, kiểm tra image scan/provenance và deployment policies.

Khi một fleet có cả AMD64/ARM64, cùng một image index digest cho phép từng Engine chọn variant của nó; **không cần hai service names chỉ để tách CPU architecture**. Các vấn đề network, database schema, volumes, secrets và healthchecks vẫn cần thiết kế/kiểm chứng như bình thường.

### 10.5. Tại sao không nên pin Dockerfile FROM --platform=linux/amd64 vô cớ?

```dockerfile
# Phản ví dụ cho image multiarch cần runtime native:
FROM --platform=linux/amd64 python:3.12-alpine
```

Nếu `FROM` bị pin cứng sang AMD64, nó có thể làm image kết quả chứa layers/binaries AMD64 ngay cả khi pipeline đang build target ARM64. Docker build checks có thể cảnh báo về constant platform pinning.

Với ứng dụng Python multiarch thông thường, để:

```dockerfile
FROM python:3.12-alpine
```

để BuildKit chọn base theo target platform. **Ngoại lệ:** cross-compilation multi-stage thường pin **builder stage** vào `$BUILDPLATFORM`, không pin final runtime stage sang AMD64.

## 11. Cross-compilation đúng với BUILDPLATFORM và TARGETARCH

### 11.1. Các biến BuildKit tự cung cấp

Trong Dockerfile BuildKit có các build args tự động như:

- `BUILDPLATFORM`, `BUILDOS`, `BUILDARCH`: nơi công cụ build chạy.
- `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`, `TARGETVARIANT`: platform image đích được yêu cầu.

Chúng có sẵn ở **global scope**, nhưng nếu muốn dùng trong `RUN` của một build stage, cần khai báo `ARG` trong stage.

### 11.2. Ví dụ multi-stage Go cross-compile (không phải lab Python)

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app .

FROM alpine:3.21
COPY --from=build /out/app /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Đoạn này **giả định** repository có `go.mod` và `main.go` hợp lệ; nó mô tả pattern, không phải phần lab Python runnable ở mục 9.

- Builder stage `--platform=$BUILDPLATFORM` chạy compiler **native** trên builder node, tránh emulation cho toàn bộ quá trình biên dịch.
- `TARGETOS`/`TARGETARCH` được dùng để xuất binary đúng mục tiêu.
- Final stage không pin platform để BuildKit chọn Alpine base của target; binary được copy tương ứng.
- `CGO_ENABLED=0` đơn giản hóa liên kết native; nếu cần CGO/C libraries, phải có target toolchain và kiểm tra ABI.
- Không tự giả định mọi ngôn ngữ hỗ trợ cross-compilation dễ dàng như Go trong ví dụ.

### 11.3. Lỗi rất thường gặp với FROM --platform=$BUILDPLATFORM

Nếu final image cũng pin `--platform=$BUILDPLATFORM` mà vẫn copy một target binary kiến trúc khác, image config/OS packages và binary có thể **mismatch**.

Lưu ý kiểm tra cả:

- Kiến trúc compiler chạy.
- Kiến trúc binary đã được tạo.
- Kiến trúc base image cuối.
- Kiến trúc native libraries/dynamic loader.
- Metadata OCI manifest của artifact được publish.

**Build success** chưa đủ nếu các chiều đó không nhất quán.

## 12. Khác biệt platform trong stack nhiều service và dependencies

Một stack Compose không chỉ có API. Khi chọn amd64/arm64, phải kiểm tra **mọi service có trong luồng nghiệp vụ**.

Ví dụ, đối chiếu manifests của các image dependency **đúng tag** được dùng trong dự án (lệnh chỉ đọc registry):

```bash
docker buildx imagetools inspect postgres:17-alpine
docker buildx imagetools inspect redis:7.4-alpine
```

Kết quả phụ thuộc tag và thời điểm kiểm tra; không suy rằng mọi tag PostgreSQL/Redis đều có cùng danh sách variants.

| Service/khâu | Ví dụ vấn đề | Cách đánh giá |
|---|---|---|
| API image tự build | Binary copy từ máy AMD64 vào ARM64 | Build per-target, inspect binary, test /ready |
| PostgreSQL/Redis | Tag/image/plugin không có variant hoặc extension native | Kiểm tra manifest **đúng tag**, test DB version/schema/volume |
| Worker | Native module/codec/ML dependency khác architecture | Build matrix và test queue/ack/retry |
| Reverse proxy | Plugin/module động không khớp CPU | Kiểm tra image và module compatibility |
| Database migration job | CLI DB driver chỉ có wheel AMD64 | Test chạy migrate trên cả hai nền |
| Integration test container | Test runner image không có ARM64 | Chọn multiarch runner hoặc native CI matrix |
| Sidecar telemetry | Exporter image có kiến trúc bị thiếu | Verify manifests, ports, health |
| Dev tool (mailcatcher/DB GUI) | Image bên thứ ba chỉ hỗ trợ AMD64 | Chạy profile riêng hoặc tìm alternative ARM64 |
| Volume dữ liệu bền vững | Data files/version/collation, host filesystem differences | Backup/restore/version compatibility, không copy raw PGDATA tùy tiện |
| Secret/mount/UID | Docker Desktop bind mount khác Linux server | Kiểm tra path, permissions, user namespaces riêng |

**Cốt lõi:** thêm `platform: linux/amd64` cho API **không tự đổi** PostgreSQL, Redis hoặc worker sang AMD64; mỗi service được giải quyết platform riêng. Một container dependency có thể không có ARM64 variant dù API có.

### 12.1. Không dùng architecture để giải thích mọi lỗi Compose

Các sự cố sau thường nằm ở chiều khác:

- `port is already allocated`: host port conflict, không liên quan CPU arch.
- `Permission denied` trên bind mount: UID/GID/ACL/file sharing.
- `database system is starting up`: readiness/startup dependency.
- `no space left on device`: disk hoặc inode.
- `healthcheck failed`: probe sai port/binary/dependency hoặc app không ready.
- Docker Desktop file sharing path khác Linux Engine: khác biệt host/VM, không phải instruction set.

Chẩn đoán theo bằng chứng thay vì gắn mọi lỗi trên Apple Silicon với ARM64.

## 13. Ma trận kiểm thử phát hành và CI cho multi-platform image

### 13.1. Các cổng chất lượng cần đạt

Một release muốn được coi là hỗ trợ `linux/amd64` và `linux/arm64` nên có kết quả riêng cho từng kiến trúc:

| Bước | amd64 | arm64 | Điều kiện PASS |
|---|---|---|---|
| Base image manifest | Có | Có | Manifest/digest hỗ trợ target |
| Build target | Có | Có | Không lỗi compiler/native dependencies |
| Image metadata | amd64 | arm64 | `Os/Architecture` đúng |
| Runtime smoke test | Có | Có | Binary start; HTTP readiness và nghiệp vụ |
| Compose stack test | Có | Có | API + DB/cache/worker kết nối đúng |
| Native extension test | Có | Có | Không lỗi ELF/libc/ABI |
| Security scan/SBOM | Có | Có | Theo policy riêng mỗi variant |
| Load/latency test nếu cần | Native representative | Native representative | Theo SLO, không lấy QEMU làm chuẩn |
| Release manifest | Index | Index | Tag/digest trỏ đúng OCI index |

### 13.2. Quy trình pipeline ví dụ

```mermaid
flowchart TD
    Git["Commit/tag đã review"]
    BuildA["Native AMD64 builder<br/>hoặc cross-compile"]
    BuildB["Native ARM64 builder<br/>hoặc cross-compile"]
    TestA["AMD64 runtime tests"]
    TestB["ARM64 runtime tests"]
    Index["Publish multi-platform index"]
    Inspect["imagetools inspect<br/>amd64 + arm64"]
    Scan["Scan/SBOM/provenance<br/>cả variants"]
    Deploy["Deploy theo index digest<br/>native selection"]
    Git --> BuildA --> TestA --> Index
    Git --> BuildB --> TestB --> Index
    Index --> Inspect --> Scan --> Deploy
```

Có thể dùng buildx multi-platform trong một invocation hoặc hai builders tạo artifacts rồi tổng hợp manifests. Dù pipeline là cách nào, phải giữ tính nhất quán **cùng source revision/configuration**, không ghép ngẫu nhiên image AMD64 của phiên bản cũ với ARM64 phiên bản mới.

### 13.3. Test nhiều kiến trúc khác với chạy hai platform trong cùng một local Compose project

Compose local thông thường quản lý container trên **một Docker Engine**. Nếu Engine là AMD64, một service đặt ARM64 có thể chạy qua emulation, không chứng minh bạn đã test trên ARM64 host thật.

Để có coverage native:

1. Chạy cùng repository/tag/digest trên runner/Engine AMD64.
2. Chạy cùng repository/tag/digest trên runner/Engine ARM64.
3. Thực hiện `docker compose config --quiet`, `up --wait`, healthcheck và smoke/integration tests.
4. Ghi server OS/Arch, image digest, runtime logs, exit code.
5. Tổng hợp hai job thành release gate.

Không cố chạy `docker compose up --scale api=2` rồi nghĩ hai replica tự trải lên một AMD64 và một ARM64 host: Docker Compose local **không** là orchestrator đa host.

## 14. Troubleshooting: từ lỗi đến bằng chứng

| Triệu chứng | Giả thuyết ưu tiên | Kiểm tra và hướng xử lý |
|---|---|---|
| `no matching manifest for linux/arm64` | Tag không chứa ARM64 variant | `buildx imagetools inspect` đúng tag/digest; chọn multiarch hoặc build ARM64 |
| `no matching manifest for linux/amd64` | Tag chỉ ARM64 | Kiểm tra registry và requested platform |
| `exec format error` ngay khi start | Binary/script interpreter sai arch/format | Inspect image `.Architecture`, `file` binary, shebang và Dockerfile COPY |
| Image metadata ARM64 nhưng binary AMD64 | Copy artifact từ host hoặc build stage sai | Dọn host artifacts khỏi context, compile theo TARGETARCH |
| `standard_init_linux.go ... exec format error` | Runtime không thực thi được entrypoint | Tách image manifest, executable, QEMU support |
| `Illegal instruction` | CPU thiếu extension/flag cần thiết | Phân tích binary/compiler flags, CPU features và test native |
| `no such file or directory` dù executable tồn tại | Thiếu dynamic linker hoặc sai shebang | `file`/`readelf -l`, base glibc vs musl |
| Python package không có wheel | Missing arch/Python ABI/libc distribution | Chọn version/package hỗ trợ hoặc build from source per-target |
| Node addon báo invalid ELF header | `node_modules` build cho CPU/libc khác | Loại host modules, install trong target build |
| Buildx multiarch lỗi output store | Builder/Engine store không lưu OCI index local | Dùng `--push` vào registry hoặc store hỗ trợ multiarch |
| Buildx build xong nhưng `docker images` không có tag | Docker-container builder chỉ cache, chưa export | Dùng `--load` cho single arch hoặc `--push` |
| Cross build `RUN` treo/chậm | QEMU emulation đặc biệt với compile | Native nodes hoặc cross-compile |
| ARM64 image chạy được nhưng rất chậm trên AMD64 | Chạy qua emulation | Chuyển sang native variant hoặc đo trên target host |
| Mac ARM CLI nhưng Engine image AMD64 | Đang trỏ remote context AMD64 | `docker context show` + `docker version`, không đoán từ Mac CPU |
| `docker compose config` pass nhưng container lỗi | Config validation không chạy executable | Run/inspect/healthcheck trên target platform |
| `platform` và `build.platforms` mâu thuẫn | Target run không nằm trong build list | Sửa để list bao gồm requested platform |
| `platform: linux/amd64` vẫn lỗi trên ARM | Không có emulation hoặc runtime không hỗ trợ | Kiểm tra builder/runtime; dùng ARM64 variant đúng |
| Một sidecar không có ARM64 | Kiểm tra mới mỗi API | Manifest audit tất cả service, chọn alternative |
| Docker Desktop Windows chạy Windows containers | OS mismatch với `linux/arm64` | Chọn Linux-container Engine đúng, không chỉ đổi arch |
| CI tag same nhưng có regress chỉ trên ARM | Native library khác, config drift, image variants lệch release | Pin index digest, test mỗi variant, xem build provenance |
| `docker image inspect` chỉ thấy một arch | Local image store có một selected variant | Kiểm tra registry `imagetools inspect` và Engine store |
| Mất dữ liệu sau đổi image/platform | Thay project/volume hoặc DB version/permissions khác | Kiểm tra mounts/backup/schema; không xóa volume |
| Healthcheck API fail nhưng process chạy | Không phải chỉ architecture | Logs, readiness, dependencies, config/environment |
| Forced foreign arch trên production host | Emulation gây latency/rủi ro | Chính sách chỉ dùng native verified image trên prod |

### 14.1. Bộ lệnh chẩn đoán ít phá dữ liệu

```bash
docker context show
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker compose config --quiet
docker compose config --images
docker buildx inspect --bootstrap
docker buildx imagetools inspect python:3.12-alpine
docker compose ps -a
docker compose logs --tail=100 api
```

Đây là các lệnh quan sát chủ yếu. Khi chưa có quyền thay đổi stack, **không** chạy `docker compose down -v`, `prune`, cài binfmt privileged hoặc rebuild image production chỉ để thu thêm log.

### 14.2. Sơ đồ xử lý một image không chạy

```mermaid
flowchart TD
    Fail["Image/container không chạy"]
    Engine["Engine OS/Arch và context?"]
    Manifest{"Registry có đúng<br/>platform variant?"}
    Missing["Chọn tag multiarch<br/>hoặc build/publish target"]
    Image{"Image metadata<br/>khớp target?"}
    Build["Kiểm tra --platform,<br/>build.platforms, store"]
    Binary{"Entrypoint/binary đúng<br/>ELF/ABI/libc?"}
    Compile["Kiểm tra COPY, wheel,<br/>cross compile, dynamic loader"]
    Emu{"Requested platform<br/>native với Engine?"}
    Emulator["Nếu foreign:<br/>QEMU/binfmt + policy"]
    Test["Run smoke + health<br/>trên từng kiến trúc"]
    Fail --> Engine --> Manifest
    Manifest -->|"Không"| Missing
    Manifest -->|"Có"| Image
    Image -->|"Không"| Build
    Image -->|"Có"| Binary
    Binary -->|"Không"| Compile
    Binary -->|"Có"| Emu
    Emu -->|"Không"| Emulator --> Test
    Emu -->|"Có"| Test
```

Đi từ manifest tới image metadata, binary và runtime emulation; không nhảy thẳng sang “tăng memory” hoặc “cài QEMU” nếu chưa biết lỗi ở lớp nào.

## 15. Những hiểu nhầm thường gặp

### 15.1. “Chỉ cần thêm platform: linux/amd64 là xong”

**Sai trong nhiều trường hợp.** Nó ép Docker yêu cầu một variant AMD64 và có thể cần emulation trên host ARM64. Không khắc phục thiếu base image, khác biệt libc, native dependencies, bảo mật và hiệu năng.

**Cách đúng:** ưu tiên build/pull ARM64 image native nếu kiến trúc đích là ARM64; chỉ ép AMD64 khi chấp nhận foreign-arch operation.

### 15.2. “Image tag giống nhau thì binary giống nhau”

**Không.** OCI image index có thể trỏ tới nhiều image manifests với layer và binary khác nhau. Một release multiarch cần kiểm chứng các variant xuất phát từ **cùng source/version**.

### 15.3. “Buildx build thành công nghĩa Compose sẽ chạy được”

**Không.** Build output có thể chỉ nằm trong BuildKit cache hoặc ở registry; Compose cần pull/load image. Hơn nữa, chạy foreign binary cần runtime support; test ứng dụng mới chứng minh chức năng.

### 15.4. “CPU host ARM64 thì Compose chắc chạy ARM64”

**Không phải luôn luôn.** Docker CLI có thể trỏ Engine AMD64 qua remote context; hoặc service có `platform: linux/amd64`; hoặc `DOCKER_DEFAULT_PLATFORM` tồn tại. Cần đọc đúng Engine, image và service model.

### 15.5. “Alpine và Debian cùng linux/amd64 nên native wheel dùng chung”

**Không chắc.** libc/ABI khác; cần phân biệt musl/glibc, Python ABI và package wheels tương thích.

### 15.6. “QEMU giúp benchmark ARM64 performance trên AMD64”

**Không.** QEMU mô phỏng instruction set và có chi phí, không đại diện native CPU ARM64. Dùng ARM64 runner thật để đánh giá hiệu năng và resource requirements production.

### 15.7. “Compose build.platforms tạo hai replica để test”

**Không.** Build platforms là tập artifacts; mỗi service container có một runtime requested platform. CI phải chạy test ở từng Engine/architecture thích hợp.

### 15.8. “Xóa volume rồi build lại là cách sửa exec format error”

**Không.** Volume chứa dữ liệu bền vững không quyết định ABI của executable. Xóa volume có thể làm mất DB, Redis, file upload mà vẫn không sửa image sai architecture.

## 16. Checklist trước khi chọn hoặc build image

1. **Xác nhận Docker context và Engine OS/Arch**, không chỉ kiến trúc laptop.
2. **Xác nhận Engine dùng Linux containers** nếu target image là `linux/...`.
3. **Liệt kê mọi service/dependency** cần chạy trên AMD64 và ARM64.
4. **Kiểm tra OCI manifest của đúng tag/digest** bằng `buildx imagetools inspect`.
5. **Phân biệt tag/index digest với platform-specific manifest digest**.
6. **Ưu tiên image multi-platform thật** thay vì ép foreign arch.
7. **Không đặt service platform cố định nếu không cần**, để Engine chọn native variant.
8. **Nếu đặt `platform`, bảo đảm đúng target và runtime có hỗ trợ**.
9. **Nếu đặt `build.platforms`, bảo đảm danh sách chứa `services.platform`**.
10. **Biết builder driver/node/Platforms**, xem `buildx inspect --bootstrap`.
11. **Không giả định QEMU có sẵn hoặc có hiệu năng native**.
12. **Không đăng ký binfmt/privileged trên host chia sẻ nếu chưa được duyệt**.
13. **Không copy node_modules/venv/native artifacts của host vào target image**.
14. **Cross-compile dùng `TARGETOS`/`TARGETARCH`**, không chỉ đổi tên tag.
15. **Kiểm tra dynamic linker, libc/ABI và CPU extensions** khi binary không start.
16. **Dùng `--push`/`--load` đúng builder và image store**; không nhầm build cache với image deploy.
17. **Có runtime healthcheck và smoke test cho cả AMD64 và ARM64**.
18. **Kiểm tra tất cả database/worker/sidecar images**, không chỉ API.
19. **Đo hiệu năng trên host native đại diện**, không dùng emulation làm chuẩn.
20. **Pin image index digest và theo dõi provenance/SBOM/CVE** theo chính sách release.
21. **Giữ environment, secrets, volumes và schema tương thích**, không coi đổi arch là migration dữ liệu.
22. **Tránh `down -v` và prune tùy tiện** khi sửa lỗi CPU architecture.
23. **Ghi lại Engine, builder, tag/digest, platform và output test** khi báo cáo sự cố.
24. **Có hướng rollback** nếu ARM64 variant chưa sẵn sàng, không để production dùng QEMU ngoài ý muốn.

## 17. Bài tập tự kiểm tra

### Câu 1 — amd64 khác x86_64?

Docker Compose yêu cầu `linux/amd64` nhưng máy Linux in `uname -m = x86_64`. Có mâu thuẫn không?

**Đáp án:** Không. `amd64` là tên architecture trong OCI/Docker, còn `x86_64` là alias thường gặp ở Linux cho cùng họ CPU 64-bit x86.

### Câu 2 — arm64 và arm/v7 có giống nhau?

Một image hỗ trợ `linux/arm/v7` nhưng thiếu `linux/arm64`. Có chắc chạy native trên ARM64 userland không?

**Đáp án:** Không. `arm/v7` là ARM 32-bit; khả năng chạy 32-bit còn phụ thuộc hệ điều hành/runtime và không thay thế variant ARM64.

### Câu 3 — Client ARM, Server AMD64

Mac của bạn là `darwin/arm64` nhưng `docker version` báo Server `linux/amd64` vì remote context. Nếu không đặt `platform`, Compose chọn loại image nào trên remote Engine?

**Đáp án:** Thông thường chọn `linux/amd64` theo Engine/runtime, không theo laptop Mac.

### Câu 4 — Image tag không có ARM64 variant

`docker compose up` trên Engine ARM64 báo `no matching manifest for linux/arm64`. Lựa chọn ưu tiên?

**Đáp án:** Kiểm tra registry manifest của đúng tag; chuyển sang tag có ARM64 hoặc build/publish ARM64. Đừng ép AMD64 vô điều kiện.

### Câu 5 — platform thay đổi runtime chứ không “dịch” binary

Trên ARM64 host, Compose `platform: linux/amd64`. Container có tự biến executable AMD64 thành ARM64 không?

**Đáp án:** Không. Nếu chạy được là nhờ emulation/hỗ trợ runtime; executable vẫn mang kiến trúc AMD64.

### Câu 6 — build.platforms và platform không khớp

`platform: linux/amd64` nhưng `build.platforms: [linux/arm64]`. Có ổn không?

**Đáp án:** Không. Compose Build Specification yêu cầu build targets chứa platform service cần chạy; cần sửa cấu hình cho nhất quán.

### Câu 7 — Có hai platform trong build nghĩa hai container?

`build.platforms` có AMD64 và ARM64, service không có `scale`. `docker compose up` tạo hai container, mỗi cái một CPU arch?

**Đáp án:** Không. Build platforms là tập image outputs, không phải số lượng replicas hoặc cơ chế lịch trình đa kiến trúc.

### Câu 8 — Local image inspect chỉ thấy AMD64

`docker image inspect python:3.12-alpine` in `amd64`. Có thể kết luận registry không có ARM64 image cho tag này không?

**Đáp án:** Không. Local image store có thể chỉ giữ variant đã pull. Dùng `docker buildx imagetools inspect` xem manifest/index ở registry.

### Câu 9 — Multiarch index digest khác leaf digest?

Tag `api:1.0` trỏ tới OCI index hai platform. Nếu pin digest của manifest AMD64 thay vì index, ARM64 runtime có chắc chọn được image ARM64 không?

**Đáp án:** Không. Leaf AMD64 digest xác định một variant. Pin index digest nếu muốn giữ cùng release bất biến mà vẫn cho Engine chọn đúng native variant.

### Câu 10 — Buildx driver docker-container không tự load

Bạn chạy `docker buildx build --platform linux/amd64,linux/arm64 -t app:1.0 .` nhưng Docker Engine không thấy tag. Nguyên nhân khả dĩ?

**Đáp án:** Với `docker-container` driver, output có thể chỉ ở build cache. Dùng `--push` để xuất index lên registry; `--load` thường cho single-platform với classic store.

### Câu 11 — QEMU có giúp tăng hiệu năng?

Một API AMD64 qua QEMU trên Mac ARM chậm hơn native. Có thể lấy kết quả đó làm benchmark ARM64 production không?

**Đáp án:** Không. Emulation có overhead; phải đo native ARM64 variant trên host representative.

### Câu 12 — Lỗi exec format dù metadata đúng ARM64

Image inspect báo `arm64` nhưng entrypoint binary vẫn là `x86_64` do copy từ host. Có thể xảy ra không?

**Đáp án:** Có. Metadata image không tự kiểm tra mọi file executable bên trong. Kiểm tra COPY/build stage, binary bằng `file`/`readelf` và rebuild đúng target.

### Câu 13 — Python wheels khác nền tảng

API Python chạy được trên Debian AMD64 nhưng lỗi import native module trên Alpine ARM64. Chỉ đổi `platform` có chắc sửa được không?

**Đáp án:** Không. Phải kiểm tra wheel theo Python ABI, arch và musl/glibc, base image và native dependency compatibility.

### Câu 14 — Illegal instruction khác exec format error

Binary `linux/amd64` chạy trên một CPU AMD64 cũ nhưng báo `Illegal instruction`. Có chắc sai kiến trúc ARM64/AMD64 không?

**Đáp án:** Không. Binary có thể được biên dịch cho một x86-64 ISA extension mới không có trên CPU đó.

### Câu 15 — Compose config pass, app fail

`docker compose config --quiet` pass trên máy ARM nhưng API exit với `exec format error`. Có mâu thuẫn không?

**Đáp án:** Không. Compose config kiểm tra model, không thực thi binary hoặc bảo đảm emulation, native packages và executable hợp lệ.

### Câu 16 — Builder hỗ trợ arm64 nhưng runtime không

Buildx quảng bá ARM64 và xuất image ARM64 thành công trên builder AMD64. Vậy `docker compose up` ARM64 trên Engine AMD64 chắc thành công?

**Đáp án:** Không. Chạy foreign-arch image vẫn cần runtime/QEMU hoặc host native phù hợp; build capability không bằng run capability.

### Câu 17 — Phân biệt Windows/Linux và CPU

Docker Desktop Windows đang ở Windows containers mode, image chỉ có `linux/amd64`. Thêm `platform: linux/amd64` có tự chuyển Engine sang Linux không?

**Đáp án:** Không. OS trong platform và engine mode phải phù hợp; cần chọn đúng Linux-container Engine theo hướng dẫn Docker Desktop.

### Câu 18 — Vì sao cần kiểm tra sidecar?

API đã build multiarch, nhưng CI ARM64 vẫn không start toàn stack vì một exporter image chỉ có AMD64. Bài học?

**Đáp án:** Tính tương thích là của **toàn Compose stack**, không chỉ API. Phải audit manifests cho DB, Redis, worker, migration và telemetry sidecars.

### Câu 19 — Dockerfile pin base AMD64

Bạn viết `FROM --platform=linux/amd64 python:3.12-alpine`, sau đó build target ARM64. Đây có phải pattern tốt cho final runtime stage multiarch không?

**Đáp án:** Không. Dùng base stage theo target; nếu cross-compile thì chỉ pin build/compiler stage theo `$BUILDPLATFORM` và chọn final runtime base đúng target.

### Câu 20 — Khi đổi architecture có nên xóa volume?

App báo `exec format error` sau khi đổi `platform`. Đồng đội đề nghị `docker compose down -v` để reset. Có nên?

**Đáp án:** Không. Named volume chứa state có thể mất; lỗi executable architecture phải giải ở image/builder/runtime, không phải xóa dữ liệu.

---

## Tài liệu tham khảo

- [Docker Docs — Multi-platform builds: OCI index, emulation, native nodes, cross-compilation](https://docs.docker.com/build/building/multi-platform/)
- [Docker Docs — Build variables: BUILDPLATFORM, TARGETOS, TARGETARCH](https://docs.docker.com/build/building/variables/)
- [Docker Docs — Compose Container Specification: platform](https://docs.docker.com/reference/compose-file/container-spec/#platform)
- [Docker Docs — Compose Build Specification: build.platforms và consistency](https://docs.docker.com/reference/compose-file/build/#platforms)
- [Docker Docs — docker buildx build: --platform, --push và outputs](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker Docs — docker buildx inspect và supported platforms](https://docs.docker.com/reference/cli/docker/buildx/inspect/)
- [Docker Docs — docker buildx imagetools inspect: registry manifests](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Docs — docker image inspect và --platform (API 1.49+)](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Docker version, Client và Server OS/Arch](https://docs.docker.com/reference/cli/docker/version/)
- [Docker Docs — Docker Desktop settings: Rosetta/x86 emulation trên Apple Silicon](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker Docs — Image stores: classic vs containerd và multi-platform](https://docs.docker.com/build/building/multi-platform/#prerequisites)
- [OCI Image Specification — image index và platform](https://github.com/opencontainers/image-spec/blob/main/image-index.md)

**Ghi nhớ:** `linux/amd64` và `linux/arm64` mô tả **kiến trúc executable khác nhau**; `x86_64`/`aarch64` là các tên tương ứng thường gặp. Trong Docker Compose, `services.platform` yêu cầu kiến trúc **chạy container**, còn `build.platforms` chọn các kiến trúc **đầu ra của build**. Hãy kiểm tra **Docker Engine Server OS/Arch**, builder, manifest/index và binary thực tế trước khi đặt `platform`. Ưu tiên image multi-platform với **native variant**; dùng Buildx/emulation/nhiều native nodes hoặc cross-compilation có kiểm soát để publish cả AMD64 và ARM64, rồi kiểm thử riêng trên từng kiến trúc. Đừng nhầm build thành công với runtime thành công, và tuyệt đối không xóa volumes chỉ để xử lý `exec format error`.
