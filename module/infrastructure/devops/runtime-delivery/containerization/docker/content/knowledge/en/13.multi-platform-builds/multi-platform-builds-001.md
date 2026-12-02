# Phân biệt hệ điều hành, kiến trúc CPU và biến thể nền tảng

Một image Docker có thể chạy tốt trên laptop dùng Intel/AMD nhưng lỗi ngay khi chuyển sang máy ARM; một image khác được build trên Windows lại không chạy được như Linux container, dù tên ứng dụng và Dockerfile có vẻ giống nhau. Nguyên nhân thường nằm ở **platform**: tổ hợp **hệ điều hành (OS)**, **kiến trúc CPU (architecture)** và đôi khi là **biến thể kiến trúc (variant)**. Đây là các thuộc tính khác nhau, không phải ba cách gọi của một thông tin.

Bài học thuộc chương **Đa nền tảng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu platform giúp chọn đúng Docker image/layer, thiết kế Dockerfile và BuildKit/Buildx, triển khai bằng Docker Engine hoặc Compose, tối ưu cache/tài nguyên và xử lý những lỗi thực tế như `exec format error`, thiếu manifest phù hợp hoặc binary không tương thích. Bài tập trung vào mô hình image Docker/OCI, những trường hợp Linux phổ biến và sự khác biệt cần chú ý với Windows containers.

## 1. Platform là gì? Ba thành phần cần tách riêng

Một chuỗi platform Docker thường có dạng:

```text
os/architecture[/variant]
```

Ví dụ:

```text
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

| Thành phần | Mô tả | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **OS** | Hệ điều hành mà image/container được thiết kế để sử dụng | `linux`, `windows` | Binary cần API/kernel thuộc hệ nào? |
| **Architecture** | Kiến trúc tập lệnh CPU chính của binary | `amd64`, `arm64`, `arm`, `386` | CPU/ABI nào được chương trình biên dịch hướng đến? |
| **Variant** | Biến thể trong một họ kiến trúc, khi cần để phân biệt mục tiêu | `v6`, `v7` trong họ `arm` | Trong cùng họ CPU, cần mức biến thể nào? |

Platform **không phải** tên Linux distribution (`debian`, `alpine`, `ubuntu`), phiên bản ngôn ngữ (`python:3.12`) hay tên nhà sản xuất chip (`Intel`, `AMD`, `Apple`). Những thứ đó có thể ảnh hưởng tương thích, nhưng không thay thế ba thành phần của platform.

Ví dụ `python:3.12-slim` và `python:3.12-alpine` đều có thể cung cấp image **`linux/amd64`**. Tuy nhiên image thứ nhất thường dựa trên môi trường libc kiểu glibc, còn Alpine dùng musl. **Cùng platform vẫn có thể khác ABI thư viện và dependency**.

### Cách đọc một platform

```text
linux/arm/v7
  │    │   │
  │    │   └── variant: ARM v7
  │    └────── architecture: ARM 32-bit
  └─────────── OS: Linux
```

`linux/arm64` là một mục tiêu **ARM 64-bit**, khác `linux/arm/v7` là ARM **32-bit**. Một số công cụ/registry có thể biểu diễn biến thể ARM64 là `linux/arm64/v8`, nhưng thường dùng `linux/arm64` khi không cần ghi rõ variant. **Không nên giả định bỏ variant luôn tương đương với bất kỳ variant nào**, đặc biệt với ARM 32-bit.

## 2. OS: Linux container khác Windows container

**OS field** xác định loại môi trường hệ điều hành cần thiết cho image. Chẳng hạn:

- `linux/amd64` dùng tiến trình/binary Linux cho AMD64.
- `windows/amd64` dùng môi trường Windows container cho AMD64.
- Chúng **không tương đương** dù architecture đều là `amd64`.

Một Linux container chạy trên máy macOS/Windows thông qua Docker Desktop thường dựa vào **môi trường Linux do Desktop cung cấp**, ví dụ Linux VM. Điều đó không khiến image Linux trở thành image `darwin/arm64` hoặc `windows/amd64`. Docker Desktop có thể chạy Linux containers trên Apple Silicon, nhưng image được chọn vẫn là image **Linux**.

Với Windows containers, ngoài `os=windows` và `architecture=amd64`, **khả năng tương thích phiên bản Windows kernel/base image** còn là ràng buộc quan trọng. OCI platform có trường tùy chọn như `os.version`, có thể được sử dụng để chọn manifest phù hợp. Vì vậy, việc thấy cùng chuỗi `windows/amd64` chưa đủ để kết luận image Windows sẽ chạy được trên mọi Windows host.

| Môi trường | Image điển hình | Điều cần nhớ |
| --- | --- | --- |
| Linux Engine trên máy x86-64 | `linux/amd64` | Thường chạy native với CPU tương ứng |
| Linux Engine trên ARM64 | `linux/arm64` | Thường chạy native; image AMD64 có thể cần emulation |
| Docker Desktop trên macOS ARM64 | Thường `linux/arm64` | Linux image chạy trong môi trường Linux; không phải macOS binary |
| Docker Desktop trên Windows ở chế độ Linux containers | Thường `linux/amd64` với host x86-64 | Linux kernel/runtime được Desktop quản lý |
| Docker Engine ở chế độ Windows containers | `windows/amd64` và Windows base phù hợp | Cần xét Windows OS version/isolation compatibility |

**Emulation CPU không tự chuyển Linux binary thành Windows binary.** Dùng QEMU cho một kiến trúc Linux khác không giải quyết sự khác biệt kernel API giữa Linux và Windows.

## 3. Architecture: tập lệnh CPU, không phải tên chip

Các tên kiến trúc thông dụng trong ecosystem Docker/OCI:

| Architecture chuẩn | Tên thường gặp ngoài Docker | Ghi chú |
| --- | --- | --- |
| `amd64` | x86-64, x64 | Bao gồm CPU AMD và Intel tương thích x86-64 |
| `arm64` | AArch64 | ARM 64-bit, ví dụ nhiều cloud instance và Apple Silicon |
| `arm` | ARM 32-bit | Cần lưu ý biến thể như `v6`, `v7` |
| `386` | x86 32-bit | Ít được hỗ trợ trong một số image hiện đại |
| `ppc64le` | PowerPC 64-bit little-endian | Phụ thuộc image/runtime hỗ trợ |
| `s390x` | IBM Z 64-bit | Phụ thuộc image/runtime hỗ trợ |
| `riscv64` | RISC-V 64-bit | Tính khả dụng của image, builder và runtime phải được xác minh |

Khi Docker dùng `amd64`, điều đó **không** có nghĩa image chỉ dành cho CPU do AMD sản xuất. Intel x86-64 cũng thường chạy được. Tương tự, `arm64` là kiến trúc, không phải tên một nhà sản xuất cụ thể.

Một ứng dụng chỉ chứa HTML hoặc script vẫn thường sử dụng **runtime image phụ thuộc architecture**: interpreter, shell, OpenSSL, libc và các binary khác trong base image có kiến trúc riêng. Vì thế không được coi mọi image dùng Node.js/Python/Java là “architecture independent” theo nghĩa có thể dùng nguyên cùng một filesystem cho mọi CPU.

### CPU architecture và ABI của thư viện là hai trục khác nhau

Giả sử hai image cùng ghi `linux/amd64`:

```text
python:3.12-slim     -> thường có glibc và hệ packages tương ứng
python:3.12-alpine   -> dùng musl libc
```

Một native extension Python được build cho hệ glibc có thể không chạy được trực tiếp trên musl dù CPU architecture giống nhau. Tương tự, chương trình dùng dynamic loader, OpenSSL ABI, JNI hoặc C++ runtime phải có các thư viện thích hợp.

**Quy tắc:** Platform đúng là điều kiện cần để chọn image/binary, **không đủ** để chứng minh mọi native dependency đều tương thích.

## 4. Variant: tại sao `arm/v7` không giống `arm64`?

**Variant** làm rõ biến thể kiến trúc khi một giá trị `architecture` bao phủ nhiều cấp độ CPU. Trường hợp thường gặp là họ `arm` 32-bit:

```text
linux/arm/v6
linux/arm/v7
```

Một image cho ARMv7 có thể sử dụng tập lệnh không hỗ trợ bởi CPU ARMv6. Khi dùng thiết bị ARM 32-bit, cần xem hỗ trợ của hardware, kernel, runtime và các manifest image.

Ở họ ARM64, giá trị `arm64` thường đủ dùng cho nhiều môi trường. Một số dữ liệu OCI có thể có variant `v8`. Không nên **tự bịa variant** hoặc viết `linux/arm/v8` để chỉ ARM 64-bit; kiến trúc 64-bit đúng trong Docker là `arm64`.

**Variant cũng không phải toàn bộ danh sách tính năng CPU.** Chẳng hạn, hai CPU cùng `amd64` có thể khác nhau về AVX, AVX2, AVX-512 hoặc các mức microarchitecture. Một binary được biên dịch với cờ tối ưu yêu cầu instruction mới vẫn có thể gặp lỗi `Illegal instruction` trên CPU cũ, dù image ghi `linux/amd64`.

Trong Go, các mức như `GOAMD64=v2`, `v3`, `v4` liên quan đến minimum ISA target khi biên dịch. OCI platform `linux/amd64` **không tự chứng nhận** mọi CPU AMD64 đều hỗ trợ binary được build theo mức ISA cao hơn. Phải kiểm tra hardware thực tế và thiết kế fallback/target thích hợp.

## 5. Image đa nền tảng hoạt động nhờ manifest/index như thế nào?

Một **tag image** có thể tham chiếu:

1. **Một manifest cho một platform**, ví dụ chỉ `linux/amd64`.
2. **Một image index (OCI) hoặc manifest list (Docker)** chứa descriptors trỏ tới nhiều manifest nền tảng, ví dụ `linux/amd64` và `linux/arm64`.

```mermaid
flowchart TD
    T["Tag: registry.example.com/team/api:1.0"] --> I["OCI image index / manifest list"]
    I --> A["Manifest linux/amd64"]
    I --> B["Manifest linux/arm64"]
    I --> C["Manifest linux/arm/v7 (nếu có)"]
    A --> AC["Config AMD64"]
    A --> AL["Layers AMD64"]
    B --> BC["Config ARM64"]
    B --> BL["Layers ARM64"]
    C --> CC["Config ARMv7"]
    C --> CL["Layers ARMv7"]
```

Khi pull một tham chiếu đa nền tảng, Docker Engine/registry client có thể **chọn manifest khớp OS/architecture/variant** với môi trường chạy hoặc với platform được chỉ định. Người dùng vẫn thấy cùng tên tag nhưng image được dùng trên hai máy có thể chứa **binary và layers khác nhau**.

Những điểm không được nhầm:

- **Tag** có thể được cập nhật tới index/manifest mới.
- **Index digest** là digest của index; khác digest từng manifest con.
- **Manifest digest** là digest của manifest một platform; khác **config digest/image ID**.
- **Image config** chứa cấu hình/lịch sử và các filesystem DiffID cho phiên bản image được chọn.
- Các blob layer cho từng architecture thường khác nhau nếu chứa native binaries; một số layer dữ liệu không phụ thuộc architecture có thể được dùng chung nếu nội dung giống hệt.
- Một image index có thể chứa thêm descriptor cho artifact phụ trợ như attestation; một vài công cụ hiển thị entry `unknown/unknown`, **không phải nền tảng chạy ứng dụng**.

**Cùng tag không bảo đảm hai máy đang chạy cùng artifact config/layers.** Khi điều tra sự cố chỉ xảy ra trên ARM, cần ghi cả digest index, manifest được chọn và platform.

## 6. Quan sát platform từ Docker CLI

### 6.1. Xác định môi trường Engine đang kết nối

```bash
docker context show
docker version
docker info
```

Docker context có thể chỉ tới Engine cục bộ hoặc từ xa. Kiến trúc laptop bạn đang dùng **không nhất thiết là kiến trúc Engine** đang thực thi container.

Với Docker CLI/Engine hỗ trợ Go template:

```bash
docker version --format \
  'server_os={{.Server.Os}} server_arch={{.Server.Arch}}'
```

Thông tin server là một điểm xuất phát để hiểu khả năng runtime. Giá trị kiến trúc theo báo cáo của hệ thống có thể xuất hiện bằng alias khác, chẳng hạn `x86_64` so với `amd64`; cần chuẩn hóa theo tên platform mà Docker/OCI sử dụng khi so sánh.

### 6.2. Xem image cụ thể đang có ở local Engine

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}' \
  alpine:3.21
```

Lệnh yêu cầu image `alpine:3.21` đã tồn tại cục bộ; nếu chưa có, có thể pull qua nguồn được phép:

```bash
docker pull alpine:3.21
```

`docker image inspect` thường cho thấy **image/platform ở image store cục bộ**; hành vi với index và nhiều biến thể tại chỗ còn phụ thuộc Docker Engine và image store. Nó không phải cách duy nhất để liệt kê **mọi** platform của một tag trên registry.

### 6.3. Xem các platform của artifact ở registry

Nếu có Buildx và quyền truy cập registry:

```bash
docker buildx imagetools inspect alpine:3.21
```

Công cụ này có thể cho thấy media type, digest và danh sách manifest/platform của tham chiếu registry. Khi cần xem dữ liệu thô:

```bash
docker buildx imagetools inspect --raw alpine:3.21
```

**Chú ý:** output phụ thuộc registry, media type, tool version; có thể gồm cả descriptor không phải image chạy được. Không kết luận platform đã được hỗ trợ chỉ từ việc tag tồn tại.

### 6.4. `uname -m` có phải câu trả lời cuối cùng?

```bash
uname -m
```

`uname -m` cho biết kiến trúc máy/kernel theo góc nhìn môi trường thực thi, có thể chịu ảnh hưởng VM hoặc emulation. Nó **không chứng minh một image đa nền tảng có chứa những manifest nào**, cũng không thay thế metadata image. Tương tự, chỉ kiểm tra architecture của host không chứng minh binary bên trong image được build đúng platform.

Nên đối chiếu **Engine platform**, **image manifest**, **image config** và **binary thực tế**.

## 7. Chỉ định platform lúc pull và run

Docker hỗ trợ yêu cầu một platform khi thao tác trên image đa nền tảng:

```bash
docker pull --platform linux/amd64 alpine:3.21
docker pull --platform linux/arm64 alpine:3.21
```

Trong một số cấu hình image store, việc lưu nhiều biến thể của cùng một tag cục bộ có giới hạn. Các lệnh liên tiếp không nhất thiết chứng minh Engine đang giữ đồng thời cả hai variant dưới cùng một tag. Khi kiểm tra, xem image store/Engine version và image cụ thể được dùng.

Có thể chỉ định lúc chạy:

```bash
docker run --rm --platform linux/amd64 alpine:3.21 uname -m
```

**Nhưng `--platform` không phải bộ giả lập CPU.** Nếu host chạy ARM64 và không có khả năng emulation AMD64 phù hợp, lệnh trên có thể thất bại mặc dù image AMD64 đã được pull. Ngược lại, nếu runtime có QEMU/binfmt hoặc cơ chế tương thích khác, image có thể chạy dưới emulation nhưng thường chậm hơn chạy native.

Trên host Linux AMD64, yêu cầu `linux/amd64` thường là trường hợp native. Trên ARM64, yêu cầu `linux/arm64` thường là trường hợp native. Nếu image **không có manifest** của platform yêu cầu, lỗi có thể xuất hiện ngay ở giai đoạn pull.

**Không dùng `--platform linux/amd64` làm phương pháp sửa mọi lỗi ARM**. Điều đó chỉ thay platform được chọn, không sửa native dependency, CPU instruction thiếu, Windows/Linux khác kernel hoặc logic ứng dụng.

## 8. Build platform và target platform trong BuildKit

Trong xây dựng đa nền tảng, phải tách:

- **Build platform:** nền tảng mà builder thực sự thực thi các lệnh build.
- **Target platform:** nền tảng mà image cuối được tạo để chạy trên đó.

Ví dụ runner CI là Linux AMD64 nhưng cần build image Linux ARM64:

```text
Build platform  = linux/amd64
Target platform = linux/arm64
```

Dockerfile frontend của BuildKit hỗ trợ các build arguments tự động như:

| Biến | Ý nghĩa |
| --- | --- |
| `BUILDPLATFORM` | OS/architecture/variant của môi trường build được chọn |
| `BUILDOS` | OS của build platform |
| `BUILDARCH` | Architecture của build platform |
| `BUILDVARIANT` | Variant của build platform nếu có |
| `TARGETPLATFORM` | Platform đích đầy đủ |
| `TARGETOS` | OS đích |
| `TARGETARCH` | Architecture đích |
| `TARGETVARIANT` | Variant đích nếu có |

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build

ARG TARGETOS
ARG TARGETARCH

RUN echo "target=$TARGETOS/$TARGETARCH"
```

`FROM --platform=$BUILDPLATFORM` yêu cầu image nền của **stage build** khớp môi trường builder, giúp các công cụ như Go compiler chạy native thay vì phải emulation. `TARGETOS`/`TARGETARCH` cho biết mục tiêu mà compiler sẽ xuất binary.

Các biến platform này được BuildKit cung cấp trong **phạm vi toàn cục**, nhưng để dùng chúng bên trong câu lệnh `RUN` của một stage, cần khai báo `ARG` tương ứng ở stage đó. Dùng một biến toàn cục trong `FROM` khác với việc nó tự động tồn tại như environment variable trong mọi `RUN`.

### `FROM --platform=$BUILDPLATFORM` khác với pin cố định architecture

Tránh viết:

```dockerfile
# Ví dụ không phù hợp nếu muốn image cuối đa nền tảng:
FROM --platform=linux/amd64 alpine:3.21
```

trong stage **runtime cuối** rồi kỳ vọng `--platform linux/amd64,linux/arm64` tạo ra các image ARM64 đúng. Việc khóa cứng platform của base image ở stage cuối có thể làm mất ý nghĩa của quá trình build đa nền tảng hoặc khiến công cụ cảnh báo.

Trong nhiều trường hợp, nên để stage runtime dùng **target platform mặc định**, chỉ dùng `--platform=$BUILDPLATFORM` cho stage công cụ build khi có chiến lược cross-compilation phù hợp.

## 9. Ba chiến lược build đa nền tảng

Buildx có thể xây nhiều nền tảng theo các cách khác nhau:

| Chiến lược | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Emulation** | Dùng QEMU/binfmt hoặc cơ chế tương tự để chạy binary của CPU khác | Thuận tiện với Dockerfile thông thường có `RUN` | `RUN` tính toán nặng/native compile có thể chậm và phát sinh lỗi |
| **Nhiều builder node native** | Dùng các máy/nodes khác kiến trúc trong cùng builder | Build/kiểm thử native cho từng platform | Cần quản lý hạ tầng, kết nối, cache và quyền |
| **Cross-compilation** | Toolchain chạy trên build platform và xuất binary cho target platform | Thường hiệu quả cho Go/Rust/C/C++ nếu toolchain và dependency hỗ trợ | Cần cấu hình compiler, libc, CGO/native libs và thử binary đích |

### 9.1. Emulation không hoàn toàn tương đương chạy native

Một Dockerfile có `RUN apk add ...`, `RUN pip install ...` hoặc `RUN make ...` trong stage ARM64 có thể được thực thi qua emulation trên builder AMD64 nếu môi trường đã cài khả năng tương ứng. Nhưng tốc độ, khả năng tương thích syscall, native extension và kết quả đo hiệu năng cần được cân nhắc.

Không giả định mọi máy có Docker Desktop hoặc Buildx đều hỗ trợ mọi architecture; kiểm tra:

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

Output của Buildx thường liệt kê những platform builder báo cáo có thể xử lý. **Danh sách đó không bảo đảm build cụ thể luôn thành công** hoặc kiểm thử đã chạy đúng trên hardware native.

### 9.2. Nhiều node native

Trong hệ thống CI lớn, có thể dùng builder gồm node Linux AMD64 và node Linux ARM64. Buildx phân phối công việc phù hợp tới từng node theo cấu hình builder/driver.

Cần quản lý các vấn đề: credential registry, cache chia sẻ, đồng bộ build context, cấu hình network, package availability và kiểm thử kết quả. Không nên thêm node production vào builder thử nghiệm khi chưa có quyền và quy trình.

### 9.3. Cross-compilation

Với Go không dùng cgo, biến môi trường `GOOS`/`GOARCH` cho phép biên dịch cho platform khác:

```bash
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o app-arm64 .
```

Lệnh trên là ví dụ chạy trong môi trường đã có Go và mã nguồn hợp lệ, **không phải Dockerfile**. Với ứng dụng dùng cgo hoặc thư viện liên kết động, phải cung cấp cross-compiler và bộ thư viện đích tương thích. Chỉ set `GOARCH` không tự chuẩn bị mọi native dependency.

**Cross-compile thành công không thay thế kiểm thử runtime** trên máy/thiết bị mục tiêu, nhất là các trường hợp kiến trúc, syscall, crypto, filesystem và concurrency có khác biệt.

## 10. Thực hành: tạo một image cho AMD64 và ARM64 bằng Go + Buildx

Bài thực hành dùng một chương trình Go nhỏ chỉ sử dụng standard library, để giảm phụ thuộc native. Stage build chạy trên `BUILDPLATFORM`; binary được biên dịch sang `TARGETOS`/`TARGETARCH`; stage cuối dùng `scratch` để minh họa image runtime độc lập toolchain.

**Điều kiện:** Docker Engine hoặc Docker Desktop chạy Linux containers, Docker CLI có Buildx, truy cập được `golang:1.24-alpine`, và có một thư mục làm việc riêng. Bài không yêu cầu host có sẵn Go vì toolchain chạy trong image stage build. Các lệnh trong ví dụ dùng cú pháp shell Bash/sh khi xuống dòng.

### Bước 1 — Tạo ba file

Cấu trúc:

```text
platform-lab/
├── Dockerfile
├── go.mod
└── main.go
```

File `go.mod`:

```go
module example.com/platform-lab

go 1.24
```

File `main.go`:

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

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod ./
COPY main.go ./

ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" \
    go build -trimpath -o /out/platform-lab .

FROM scratch AS runtime
COPY --from=build /out/platform-lab /platform-lab

USER 65532:65532
ENTRYPOINT ["/platform-lab"]
```

Giải thích:

1. `FROM --platform=$BUILDPLATFORM` chọn Go toolchain chạy được trên builder.
2. `ARG TARGETOS`/`ARG TARGETARCH` đọc mục tiêu của từng build do BuildKit cung cấp.
3. `CGO_ENABLED=0` cho ví dụ thuần Go không phụ thuộc thư viện C động.
4. `GOOS`/`GOARCH` tạo binary cho platform đích.
5. Stage `scratch` không có shell/package manager, chỉ chứa binary được `COPY`.
6. `USER` chạy theo UID/GID số, không cần bản ghi tên user trong `/etc/passwd`.

**Giới hạn:** ví dụ không truy cập HTTPS, không cần CA cert, timezone hoặc font. Một service thực tế có thể cần các file đó, hoặc cần base runtime khác. `scratch` không tự làm image an toàn nếu binary có lỗi hoặc pipeline không bảo đảm nguồn gốc.

### Bước 2 — Kiểm tra builder trước

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
```

Nhìn các platform mà builder công bố và xác nhận builder hiện chọn hoạt động. Nếu có nhiều builder, có thể chỉ định `--builder TEN_BUILDER` cho từng lệnh thay vì thay builder mặc định. Không tự sửa quyền hoặc thêm QEMU trên máy chia sẻ nếu chưa có quyền quản trị.

### Bước 3 — Build một platform để kiểm tra local

Ví dụ tạo bản AMD64:

```bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t platform-lab:amd64 .
```

`--load` đưa image đầu ra vào Docker image store cục bộ trong cấu hình hỗ trợ image một platform. Xem metadata:

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}}' \
  platform-lab:amd64
```

Nếu Engine thực sự là Linux AMD64, chạy:

```bash
docker run --rm platform-lab:amd64
```

Kết quả dự kiến:

```text
hello from linux/amd64
```

Nếu Engine là ARM64 và **không hỗ trợ chạy AMD64 qua emulation**, đừng cố chạy image này. Thay `--platform linux/amd64` bằng `--platform linux/arm64`, thay tag thành `platform-lab:arm64` và chạy bản ARM64 trên Engine ARM64. Trong bài tập này, **build chéo không đòi hỏi chạy binary mục tiêu trong stage build** vì compiler Go chạy ở build platform.

### Bước 4 — Build và push multi-platform image

Để xuất **một tag** với hai nền tảng, cần registry có quyền push và builder/exporter hỗ trợ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/platform-lab:1.0 .
```

`registry.example.com/team/platform-lab:1.0` là chỗ giữ chỗ, **không phải địa chỉ mặc định có thể push**. Hãy thay bằng repository thực sự được cấp phép, đăng nhập registry và chỉ push khi đang trong quy trình phát hành phù hợp.

Khi thành công, registry thường giữ một OCI image index hoặc Docker manifest list trỏ tới hai manifest/platform. Kiểm tra:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/platform-lab:1.0
```

Kết quả cần tìm là hai platform `linux/amd64` và `linux/arm64`, kèm digest tương ứng. Buildx/registry có thể kèm descriptors attestation (`unknown/unknown`), không nên tính chúng là image chạy được.

**Vì sao không chỉ `--load` khi build hai platform?** Với image store Docker kiểu truyền thống, việc `--load` một multi-platform image không được hỗ trợ như `--push`. Một số phiên bản/cấu hình Docker có containerd image store có thể hỗ trợ multi-platform local store. Vì thế, dùng `--push` là lựa chọn phổ biến để chia sẻ image đa nền tảng qua registry, còn khả năng `--load` phụ thuộc môi trường.

### Bước 5 — Xác nhận ở hai môi trường chạy

Ở Engine AMD64 được phép:

```bash
docker run --rm \
  --platform linux/amd64 \
  registry.example.com/team/platform-lab:1.0
```

Ở Engine ARM64 được phép:

```bash
docker run --rm \
  --platform linux/arm64 \
  registry.example.com/team/platform-lab:1.0
```

Thay tham chiếu registry mẫu trước khi thực hiện. Hai môi trường dự kiến in `hello from linux/amd64` và `hello from linux/arm64` tương ứng. Đây mới là thử nghiệm chạy thực tế theo platform; chỉ xem manifest chưa chứng minh ứng dụng hoạt động.

### Bước 6 — Dọn dẹp local

```bash
docker image rm platform-lab:amd64
```

Chỉ xóa tag local đã được tạo trong bài tập. Nếu đã tạo `platform-lab:arm64`, có thể xóa tag đó theo chủ đích. **Không xóa registry repository hoặc digest đã push** chỉ để dọn một bài thực hành khi artifact có thể đang được người khác dùng.

## 11. Docker Compose và platform

Trong Compose, một service có thể yêu cầu platform cho image/container:

```yaml
services:
  api:
    image: example/api:1.0
    platform: linux/amd64
```

`platform` ở đây là yêu cầu chọn image/platform để chạy service `api` khi Engine hỗ trợ. Nó không cài emulator và không tự biên dịch lại application binary.

Với service có cấu hình build, Compose còn có thể chỉ định những nền tảng mục tiêu được hỗ trợ bởi phiên bản Compose/Buildx:

```yaml
services:
  api:
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
    image: example/api:1.0
```

Đây là ví dụ cấu hình; muốn build/push multi-platform image thành công vẫn cần builder, output/registry và quyền phù hợp. `services.api.platform` (platform runtime) và `services.api.build.platforms` (platforms lúc build) có phạm vi khác nhau. Khi kết hợp chúng, phải bảo đảm mục tiêu runtime phù hợp tập mục tiêu build mà Compose yêu cầu.

Kiểm tra cấu hình đã giải quyết:

```bash
docker compose config
```

Nếu chỉ đổi `platform` hoặc image tag trong Compose rồi gọi `docker compose restart`, container cũ không tự được tạo lại theo platform mới. Cần quy trình `docker compose up`/recreate phù hợp và xác nhận image thực tế đang chạy sau triển khai.

## 12. Những lỗi thường gặp khi chọn sai OS/architecture/variant

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Image/tag không chứa manifest ARM64 phù hợp | `docker buildx imagetools inspect`, chọn tag hoặc build ARM64 |
| `exec format error` | Binary/entrypoint sai architecture, không có emulation, hoặc script/shebang lỗi | Inspect platform, kiểm tra binary và entrypoint; xét CRLF/shebang |
| `Illegal instruction` | Binary dùng CPU instruction không hỗ trợ dù cùng `amd64` | Xem cờ compiler, CPU features và mức ISA |
| `standard_init_linux.go`/runtime không chạy executable | Lỗi platform, path, permission hoặc executable | Đọc lỗi gốc, kiểm tra file/format/quyền |
| Binary có file nhưng báo `no such file or directory` | Có thể thiếu ELF interpreter/dynamic loader hoặc dependency | Kiểm tra dynamic libraries, libc, architecture |
| Image ARM64 build được nhưng không chạy trên host AMD64 | Build chéo thành công, host không có runtime tương thích | Thử trên ARM64 native hoặc bật emulation được phê duyệt |
| `--platform linux/arm64` nhưng Dockerfile vẫn xuất binary AMD64 | Toolchain mặc định build cho BUILDARCH, không dùng TARGETARCH | Kiểm tra Dockerfile, biến `TARGETOS/TARGETARCH`, binary |
| Build đa nền tảng rất chậm | `RUN` đang chạy qua QEMU, native compile dưới emulation | Cross-compile hoặc builder nhiều node native |
| `--load` báo không hỗ trợ multi-platform | Image store/exporter không hỗ trợ nhiều platform cùng lúc | Dùng `--push` hoặc image store hỗ trợ |
| Buildx báo platform được hỗ trợ nhưng test runtime lỗi | Danh sách platform không chứng minh dependency/ứng dụng tương thích | Chạy test trên mỗi platform đích |
| Cùng tag chạy khác trên hai server | Tag trỏ index đa nền tảng hoặc digest/tag đã thay đổi | Ghi index digest, manifest digest, image ID và platform |
| Linux image không chạy ở Windows containers mode | Sai OS family/kernel API | Chuyển đúng mode hoặc dùng Windows image tương thích |
| Windows image không chạy dù đều `windows/amd64` | Base image và Windows kernel version không tương thích | Kiểm tra `os.version`, isolation mode và tài liệu hỗ trợ |
| Thư viện native lỗi trên Alpine | Cùng arch nhưng khác musl/glibc/ABI | Dùng dependency phù hợp hoặc base glibc |
| Docker Desktop cảnh báo chạy image AMD64 trên ARM64 | Runtime dùng emulation hoặc chọn sai variant | Dùng image ARM64 khi có; đo tác động emulation |
| `COPY --from` mang binary sai architecture | Build stage xuất binary của build host thay vì target | Tách build/target platform, cấu hình compiler và test file |

### Quy trình điều tra từng lớp

Khi một container không chạy trên máy khác, đừng đổi ngẫu nhiên `--platform`. Hãy điều tra theo thứ tự:

1. **Engine:** `docker context show`, Docker version/info; Engine chạy Linux hay Windows, CPU architecture gì?
2. **Registry:** image tag đang trỏ manifest hay index? Có platform muốn chạy không?
3. **Image local:** `docker image inspect` cho biết OS/architecture/variant nào?
4. **Dockerfile:** các stage build/runtime dùng `BUILDPLATFORM` hay `TARGETPLATFORM`? Biến target đã được khai báo và truyền cho compiler chưa?
5. **Executable:** dùng công cụ `file`, `readelf`, `ldd` tại môi trường debug phù hợp để kiểm tra architecture, loader, dynamic libraries. Image tối giản có thể không có các lệnh này.
6. **Runtime:** máy có chạy native không, có emulation đã được cấu hình không, và có giới hạn CPU ISA không?
7. **Tích hợp:** chạy smoke test, kiểm tra log, DNS/TLS, filesystem, user và dependency trên từng nền tảng.

Khi image không có shell, có thể sử dụng Docker Engine logs/inspect/top, công cụ debug riêng hoặc phân tích artifact trong môi trường xây dựng. Không mặc định cài thêm gói vào production container hoặc dùng quyền đặc biệt để debug.

## 13. Liên hệ cache, kích thước và tối ưu build

Multi-platform build có thể tạo **các filesystem layers khác nhau** cho từng kiến trúc, đặc biệt khi chứa native binaries. Điều đó ảnh hưởng đến dung lượng registry, thời gian push/pull và cache.

Một số điểm quan trọng:

- Cache của `linux/amd64` không tự chứng minh kết quả `linux/arm64` tương đương. Builder xét các đầu vào, platform và dependency theo cơ chế cache.
- Cross-compilation giúp stage công cụ chạy native trên builder, có thể giảm chi phí emulation của bước `RUN`.
- Có thể xuất/import cache BuildKit qua registry hoặc CI cache backend, nhưng nên xét phân tách theo platform/branch khi cần và bảo vệ quyền ghi.
- Các layer chứa tệp không phụ thuộc architecture có thể giống nhau và được chia sẻ theo digest; các layer chứa binary thường khác.
- Một **image index digest** đại diện cấu trúc nhiều manifest; việc cập nhật chỉ image ARM64 vẫn có thể thay digest của index.
- Kích thước image dùng bởi một máy khi pull có thể khác **tổng dung lượng artifact multi-platform** trên registry.
- Không chỉ so thời gian build lạnh; cần xem cache hit, emulation/native, thời gian push/pull và độ chính xác của kết quả.

Ví dụ một Go service có cùng source và image tag nhưng build `amd64`/`arm64` có thể tạo **hai binary khác nhau**, dù giao diện ứng dụng và hành vi mong đợi giống nhau. Do đó kiểm thử và quản lý artifact phải theo từng platform, không chỉ theo tên tag.

## 14. Bảo mật chuỗi cung ứng và kiểm thử đa nền tảng

Phát hành đa nền tảng làm tăng **số artifact cần xác minh**: thường có một index và nhiều manifest/config/layer cho từng OS/architecture.

Checklist bảo mật:

| Việc kiểm tra | Vì sao cần thiết |
| --- | --- |
| Pin base image/digest theo nguồn đáng tin | Tránh thay đổi phụ thuộc không kiểm soát |
| Kiểm tra base image có manifest đúng từng platform | Tránh fallback bất ngờ hoặc build sai |
| Khóa dependency và native packages cho từng kiến trúc | Giảm sai khác ABI và lỗ hổng |
| Quét CVE từng image manifest/platform | Package versions và thư viện có thể khác |
| Tạo SBOM và provenance gắn đúng artifact | Truy vết khác biệt giữa các biến thể |
| Xác minh chữ ký/attestation theo chính sách | Không chỉ tin metadata tự khai báo |
| Chạy integration/smoke tests trên platform thật khi quan trọng | Emulation không thay mọi kiểm thử native |
| Giới hạn quyền builder và registry | Ngăn pipeline không tin cậy phát hành variant sai |
| Tránh secret trong `ARG`/`ENV`/layer/cache | Multi-stage và đa nền tảng không tự xóa bí mật |
| Ghi platform/digest trong release record | Có bằng chứng khi một kiến trúc gặp sự cố riêng |

Cùng một image tag có thể hiển thị “an toàn” trên AMD64 nhưng ARM64 vẫn chứa dependency khác hoặc chưa được quét. **Scan một platform chưa phải scan mọi platform**. Tương tự, chữ ký của một manifest riêng có phạm vi xác minh khác việc kiểm tra image index; phải thiết kế chính sách theo đúng artifact được ký.

Trong vận hành, giới hạn CPU/memory, user, capabilities, seccomp, network và volume thuộc cấu hình container/runtime; chúng không tự đổi chỉ vì image dùng `arm64` thay `amd64`. Tuy nhiên mức tiêu thụ tài nguyên, performance hoặc cách một thư viện khai thác CPU có thể khác theo kiến trúc, nên vẫn cần đo riêng.

## 15. Checklist trước khi phát hành multi-platform image

1. **Liệt kê rõ OS/architecture/variant đích** dựa trên các host sẽ triển khai.
2. **Kiểm tra base image và các dependency** có hỗ trợ từng platform.
3. **Chọn chiến lược build**: emulation, builder nodes native hay cross-compilation; ghi lại các bước có `RUN`.
4. **Phân biệt `BUILDPLATFORM` và `TARGETPLATFORM`** trong Dockerfile, khai báo `ARG TARGETOS/TARGETARCH` đúng stage.
5. **Tạo image bằng Buildx** với `--platform` và output phù hợp (`--push` cho multi-platform registry trong tình huống thông thường).
6. **Inspect index/manifest** và xác nhận danh sách platform thực tế có trong artifact.
7. **Chạy smoke test/integration test** trên từng nền tảng hoặc môi trường tương đương được phê duyệt.
8. **Đánh giá ABI, libc và CPU ISA** ngoài việc khớp chuỗi platform.
9. **Scan/SBOM/provenance** theo từng artifact liên quan; xác nhận chính sách chữ ký/digest.
10. **Đo build/pull/startup/CPU/RAM** trên các kiến trúc mục tiêu.
11. **Ghi tag, index digest, manifest digest và platform** vào release record.
12. **Triển khai và quan sát theo từng kiến trúc**, có khả năng rollback một bản phát hành lỗi.

## 16. Câu hỏi tự kiểm tra

1. Chuỗi `os/architecture[/variant]` chứa ba loại thông tin gì?
2. Vì sao `linux/amd64` khác `windows/amd64` dù đều là AMD64?
3. `linux/arm/v7` và `linux/arm64` khác nhau ở kiến trúc và độ rộng bit như thế nào?
4. Tại sao Alpine và Debian slim có thể cùng platform nhưng khác tương thích native libraries?
5. `amd64` có phải chỉ dành cho chip do AMD sản xuất không?
6. Vì sao platform `linux/amd64` chưa đảm bảo binary dùng AVX-512 chạy trên mọi CPU x86-64?
7. OCI image index khác image manifest của một platform như thế nào?
8. Khi một tag chứa cả `linux/amd64` và `linux/arm64`, Docker Engine chọn biến thể nào?
9. Image ID/config digest, manifest digest và index digest khác nhau ở đâu?
10. Tại sao `docker image inspect` ở local Engine chưa chắc cho thấy mọi platform của registry tag?
11. `docker pull --platform linux/amd64` có cài sẵn QEMU để chạy AMD64 trên ARM64 không?
12. `BUILDPLATFORM` và `TARGETPLATFORM` khác nhau thế nào trên runner AMD64 build image ARM64?
13. Tại sao phải khai báo `ARG TARGETOS` và `ARG TARGETARCH` bên trong stage khi dùng trong `RUN`?
14. Tác dụng của `FROM --platform=$BUILDPLATFORM` trong stage Go cross-compilation là gì?
15. Ba chiến lược build multi-platform phổ biến là gì, và trade-off của từng cách?
16. Vì sao `--load` multi-platform có thể không hoạt động trên image store kiểu truyền thống?
17. Trong Compose, `platform` của service khác `build.platforms` như thế nào?
18. Khi gặp `exec format error`, cần kiểm tra những gì ngoài architecture?
19. Vì sao build và chạy thành công dưới emulation chưa thay thế kiểm thử trên phần cứng đích?
20. Tại sao scan và phát hành image đa nền tảng cần quản lý digest/SBOM theo từng platform?

**Ghi nhớ:** Platform Docker được mô tả bằng **OS, architecture và khi cần variant**. `linux/amd64`, `linux/arm64` và `linux/arm/v7` là những mục tiêu khác nhau; **distro/libc/ABI và CPU instruction** còn tạo thêm ràng buộc bên ngoài chuỗi platform. **Image index/manifest list** cho phép một tag tham chiếu nhiều bản image; Docker chọn manifest theo môi trường hoặc `--platform`. Khi build bằng BuildKit/Buildx, hãy phân biệt **build platform** với **target platform**, xác minh artifact bằng `imagetools inspect`, kiểm thử trên từng nền tảng và quản lý digest/bằng chứng chuỗi cung ứng tương ứng.
