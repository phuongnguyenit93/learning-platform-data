# Image cho linux/amd64, linux/arm64 và yêu cầu của máy chạy

## 1. Vì sao cùng một tên image lại có thể chứa chương trình khác nhau?

Docker giúp đóng gói ứng dụng cùng các thư viện, cấu hình và filesystem cần thiết, nhưng **container không phải máy ảo tự mang theo CPU và kernel riêng**. Tiến trình trong Linux container vẫn thực thi thông qua kernel của môi trường Linux đang chạy Docker Engine. Mã máy bên trong executable phải phù hợp với kiến trúc CPU thực thi, hoặc môi trường phải cung cấp cơ chế tương thích/emulation.

Hai nền tảng Linux rất thường gặp là:

- **`linux/amd64`:** Linux chạy trên kiến trúc x86-64 (thường còn gọi là AMD64 hoặc x86_64), xuất hiện trên nhiều server Intel/AMD, máy developer và VM.
- **`linux/arm64`:** Linux chạy trên kiến trúc Arm 64-bit (AArch64), xuất hiện trên server Arm, thiết bị edge, một số môi trường cloud và máy phát triển dùng CPU Arm.

Một chương trình Go/Java/C/C++/Node.js có thể được đóng gói bằng Dockerfile giống nhau, nhưng **binary, thư viện native, package của hệ điều hành và image nền** bên trong các biến thể `amd64` và `arm64` có thể khác nhau. Một tag như `example.com/team/api:1.0` có thể trỏ tới **nhiều image theo platform**, thay vì chỉ một image cho mọi máy.

```mermaid
flowchart TD
    T["registry.example.com/team/api:1.0"] --> I["Image index / manifest list"]
    I --> A["Manifest linux/amd64"]
    I --> B["Manifest linux/arm64"]
    A --> A1["Config + layers chứa binary x86-64"]
    B --> B1["Config + layers chứa binary AArch64"]
    X["Docker trên máy x86-64"] --> A
    Y["Docker trên máy Arm64"] --> B
```

**Mục tiêu của bài:** xác định đúng platform của image và máy chạy, giải thích cách Docker chọn biến thể image, phân biệt chạy native với emulation, build và phát hành cả hai kiến trúc bằng Buildx, rồi kiểm tra các giới hạn runtime khi triển khai.

## 2. Đọc đúng `os/architecture[/variant]`

Platform trong hệ sinh thái container thường được mô tả bằng `OS/ARCH` và đôi khi kèm `variant`:

| Platform | Hệ điều hành/ABI chính | Kiến trúc CPU | Tên hay gặp trong công cụ hệ điều hành |
|---|---|---|---|
| `linux/amd64` | Linux | x86-64 64-bit | `x86_64` |
| `linux/arm64` | Linux | Arm AArch64 64-bit | `aarch64` hoặc `arm64` |
| `linux/arm/v7` | Linux | Arm 32-bit, variant v7 | `armv7l` (tùy hệ thống) |
| `windows/amd64` | Windows container | x86-64 64-bit | Windows x64 |

Lưu ý:

1. **`amd64` không có nghĩa chỉ dùng được CPU AMD.** Đây là tên kiến trúc x86-64 dùng chung cho phần lớn CPU Intel/AMD hiện đại.
2. **`arm64` khác `arm/v7`.** Tệp executable 32-bit và 64-bit, thư viện đi kèm và khả năng tương thích không thể coi là tương đương.
3. **OS cũng là một thành phần của platform.** Image `windows/amd64` không tự trở thành Linux image chỉ vì CPU đều là x86-64.
4. Docker/OCI dùng các tên kiến trúc đã chuẩn hóa; lệnh `uname -m` có thể trả tên khác, không nên so sánh chuỗi một cách máy móc.
5. `linux/arm64` không bảo đảm mọi **tính năng mở rộng** của CPU Arm đều tồn tại; tương tự `linux/amd64` không bảo đảm mọi host đều có AVX2/AVX-512.

Về mặt thực thi, có ba mức tương thích cần phân biệt: **OS/kernel**, **ISA của CPU** và **ABI/thư viện người dùng**. Ví dụ, image có binary Linux ARM64 có thể gặp lỗi nếu chạy trên host x86-64 không có emulation; image Linux x86-64 có thể chạy trên hai máy x86-64 nhưng một máy thiếu tập lệnh CPU được binary yêu cầu; hoặc ứng dụng bị lỗi do thiếu thư viện `glibc`/`musl` dù kiến trúc đúng.

## 3. Máy chạy thực sự là máy nào?

Khi dùng Docker, không phải lúc nào CPU và hệ điều hành của terminal host cũng trùng với Docker Engine:

- **Docker Engine trên Linux server:** daemon và container thường dùng kernel Linux của máy chủ đó.
- **Docker Desktop trên Windows/macOS:** Linux container chạy trong môi trường Linux do Docker Desktop quản lý. Ví dụ trên Mac Apple Silicon, máy vật lý là Arm64, Linux VM thường có khả năng chạy image `linux/arm64` native; Windows/macOS terminal không phải kernel mà Linux container đang dùng.
- **Remote Docker context:** `docker run` có thể thao tác trên **máy chủ khác**, thậm chí có kiến trúc khác laptop đang gõ lệnh.
- **Buildx remote/multi-node builder:** CPU build, Docker Engine dùng để chạy thử và máy production có thể là **ba môi trường khác nhau**.

### 3.1. Các lệnh quan sát

```bash
# Docker CLI đang chọn Engine nào?
docker context show

# OS và kiến trúc của Docker Engine hiện được kết nối.
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'

# Những builder và platform mà Buildx quảng bá.
docker buildx ls
docker buildx inspect --bootstrap
```

Trên Linux, có thể kiểm tra thêm CPU/kernel tại máy đang đứng:

```bash
uname -s
uname -m
```

Đừng suy luận từ `uname -m` của laptop rằng một **Docker context từ xa** cũng có kiến trúc đó. Thông tin `Platforms` ở `docker buildx inspect` cho biết các platform builder tuyên bố hỗ trợ, **không bảo đảm** tất cả có hiệu năng native, đủ thư viện, hoặc chạy thành công mọi chương trình CPU-specific.

### 3.2. Ba câu hỏi trước khi triển khai

1. **Image có manifest cho platform đích không?** Kiểm tra ở registry, không chỉ xem tag.
2. **Docker Engine và host có chạy được binary trong image không?** Native hay cần emulator? Kernel/CPU feature có đủ?
3. **Ứng dụng đã được kiểm thử trên đúng platform chưa?** Tính đúng đắn, hiệu năng và các thư viện native có thể thay đổi theo kiến trúc.

## 4. Một tag đa nền tảng được lưu như thế nào?

OCI image có những cấu phần quan trọng:

- **Image config:** metadata như `os`, `architecture`, `variant` (nếu có), `Cmd`, `Entrypoint` và danh sách diff IDs của filesystem.
- **Image manifest:** tham chiếu image config cùng các blob layer của **một** image cụ thể.
- **Image index / Docker manifest list:** danh sách descriptor trỏ đến nhiều manifest, thường phân biệt bằng `platform`.

```text
Tên tag: registry.example.com/team/api:1.0
  └── Image index (sha256:index-...)
      ├── linux/amd64 -> manifest digest A -> config A + layers A
      └── linux/arm64 -> manifest digest B -> config B + layers B
```

Docker client/Engine chọn manifest dựa trên platform yêu cầu và khả năng của môi trường. Với tag đa nền tảng, hai host có thể pull **hai manifest khác nhau nhưng cùng tên tag**. Một số filesystem layer kiến trúc-độc lập có thể có nội dung chung; không nên mặc định toàn bộ image có hai bản sao hoàn toàn khác hoặc hoàn toàn giống nhau.

### 4.1. Xem biến thể từ registry

```bash
docker buildx imagetools inspect alpine:3.20
```

Lệnh truy vấn metadata manifest/index ở registry. Đọc các mục `Platform` và digest của manifest con để tìm `linux/amd64`, `linux/arm64`. Output cụ thể tùy phiên bản Docker, registry và kiểu image. Một số image hiện đại có descriptor `unknown/unknown` dùng cho attestation/provenance; **đừng đếm nhầm chúng là một kiến trúc chạy ứng dụng**.

`docker manifest inspect` cũng là công cụ hỗ trợ, nhưng `docker buildx imagetools inspect` thường thuận tiện trong quy trình Buildx.

### 4.2. Phân biệt digest

| Đối tượng | Ý nghĩa | Cách dùng |
|---|---|---|
| **Tag** `api:1.0` | Tên do registry gán, có thể được cập nhật | Thuận tiện cho người dùng; chưa đủ để khẳng định nội dung cố định |
| **Index digest** | Định danh image index chứa nhiều descriptor | Pin **tập biến thể** đa platform được công bố |
| **Manifest digest** | Định danh manifest của một image/platform cụ thể | Pin **biến thể cụ thể** đã duyệt |
| **Image ID cục bộ** | Thường là digest của config image được lưu local | Nhận diện image tại Docker Engine; khác với digest manifest ở registry |
| **Layer diff ID** | Digest của nội dung filesystem layer chưa nén | Phân tích cấu trúc layer; không phải tên phát hành |

Ví dụ cú pháp ghim index/manifest, với placeholder **không chạy nguyên văn**:

```text
registry.example.com/team/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

Để tái lập hoặc rollback có căn cứ, lưu digest thực và platform được chọn. Nếu pin **index digest**, các máy đích có thể lấy các manifest con khác nhau nhưng vẫn từ cùng một tập index đã cố định. Nếu pin **manifest riêng cho amd64**, không được mặc định manifest đó sẽ chạy native trên arm64.

## 5. Docker chọn platform khi pull và run

Thông thường khi chỉ định một tag đa nền tảng:

```bash
docker pull alpine:3.20
docker run --rm alpine:3.20 echo hello
```

Docker tìm biến thể phù hợp với mặc định của Docker Engine và kiến trúc môi trường. Để **yêu cầu rõ** một platform, dùng `--platform`:

```bash
docker pull --platform linux/amd64 alpine:3.20
docker run --rm --platform linux/amd64 alpine:3.20 echo amd64

docker pull --platform linux/arm64 alpine:3.20
docker run --rm --platform linux/arm64 alpine:3.20 echo arm64
```

Hai nhóm lệnh trên **không bảo đảm thành công trên mọi host**: host cần chạy được biến thể tương ứng, hoặc có runtime/emulation phù hợp; registry phải có manifest cho platform đó. Các lần pull cùng tag trên image store có khả năng lưu một biến thể cũng có thể thay đổi image local được gắn tag; cần dựa trên manifest/digest khi kiểm tra.

**`--platform` chọn hoặc yêu cầu biến thể image. Nó không tự biến CPU x86-64 thành Arm64 và không tự cài QEMU.** Nếu chọn biến thể khác kiến trúc host mà không có cơ chế chạy tương thích, container có thể thất bại khi khởi động binary.

### 5.1. Kiểm tra kiến trúc image đã có ở local

```bash
docker image inspect alpine:3.20 \
  --format 'OS={{.Os}} ARCH={{.Architecture}} VARIANT={{.Variant}} ID={{.Id}}'
```

Trường `Variant` có thể rỗng hoặc không được hiển thị trong một số tình huống. `docker image inspect` đọc **biến thể được chọn/lưu trong Engine local**, không thay thế `imagetools inspect` để xem **toàn bộ image index** ở registry.

Không dùng một mình `uname -m` bên trong container làm bằng chứng tuyệt đối về manifest đã pull: dưới emulation hoặc môi trường đặc biệt, tên kiến trúc do kernel/công cụ báo và cách runtime chọn image có thể khác nhau. Ưu tiên metadata image, kiến trúc binary và quan sát thực thi.

## 6. Native, QEMU emulation và cross-compilation

Ba cách xử lý đa nền tảng giải quyết **những vấn đề khác nhau**:

| Phương án | Chương trình build chạy trên kiến trúc nào? | Ứng dụng kết quả chạy ở đâu? | Ưu điểm | Giới hạn |
|---|---|---|---|---|
| **Native build** | Builder node cùng ISA với target | Host target cùng platform | Nhanh, ít khác biệt CPU khi test | Cần node/worker cho mỗi kiến trúc |
| **Emulation (QEMU/binfmt_misc)** | Có thể thực thi binary target khác ISA ngay trên build host | Image kết quả vẫn dành cho platform target | Dễ khởi đầu, nhiều Dockerfile giữ nguyên | Có thể chậm đáng kể, có lỗi với toolchain hoặc syscall |
| **Cross-compilation** | Compiler chạy native ở build platform, xuất binary cho target | Binary cần host/emulator tương ứng ở runtime | Hiệu quả cho Go/Rust/C/C++ khi toolchain hỗ trợ | Phải quản lý target OS/ARCH, libc, CGO/native dependency |

**Phân biệt hai câu hỏi:** “Tôi build được image cho ARM64 trên máy AMD64 không?” và “Tôi có chạy được ARM64 image trên máy AMD64 không?”. Cross-compilation có thể trả lời **có** cho câu đầu, nhưng câu sau vẫn cần cơ chế tương thích/emulation để chạy binary.

### 6.1. Emulation

Trên Linux, Docker có thể dựa vào đăng ký `binfmt_misc` cùng QEMU user-mode để chạy executable khác kiến trúc. Docker Desktop thường có hỗ trợ emulation tích hợp cho một số tình huống. Trên Linux server tự quản, có thể cần cấu hình bởi quản trị viên.

Một lệnh thường gặp trong tài liệu môi trường thử nghiệm:

```bash
# Ví dụ thao tác quản trị host; không thực hiện tùy tiện trên máy production.
docker run --privileged --rm tonistiigi/binfmt --install all
```

Lệnh này có thể thay đổi đăng ký `binfmt_misc` trên host và cần đặc quyền cao; **không phải bước bắt buộc cho mọi máy**, không nên dùng trên hạ tầng chia sẻ nếu chưa được phê duyệt. Trong doanh nghiệp, ưu tiên chuẩn bị node native hoặc môi trường builder được quản trị. Trước khi chạy, cần tin cậy image công cụ và kiểm tra chính sách bảo mật.

Emulation làm **mã máy của chương trình** có thể được thực thi qua tầng tương thích. Nó không đảm bảo tốc độ, tất cả CPU extension, driver, thiết bị hoặc hành vi kernel giống host native. Một số workload kiểm thử nhanh qua QEMU nhưng gặp lỗi/hiệu năng khác khi triển khai native.

### 6.2. Cross-compilation

Với ngôn ngữ hỗ trợ cross-compilation như Go, có thể biên dịch executable cho `linux/amd64` và `linux/arm64` trên một builder node mà không chạy compiler của kiến trúc target. Việc này thường nhanh hơn emulation toàn bộ toolchain.

Trong Dockerfile sử dụng BuildKit:

- `BUILDPLATFORM`: platform của builder node thực thi stage build.
- `TARGETPLATFORM`: platform đích của kết quả.
- `TARGETOS`, `TARGETARCH`, `TARGETVARIANT`: các thành phần platform đích.

Các giá trị tự động này do BuildKit cung cấp ở phạm vi global; nếu cần dùng trong lệnh `RUN` của stage, hãy **khai báo lại `ARG` trong stage** để đưa chúng vào phạm vi của stage đó.

## 7. Thực hành tự chứa: xây hai image từ một Dockerfile Go

Mục tiêu là tạo hai binary khác kiến trúc từ một nguồn Go, rồi nạp/chạy biến thể tương thích với Docker Engine hiện tại. Cần Docker CLI, Buildx, builder hỗ trợ BuildKit và quyền tải base image. Không cần cài Go trực tiếp trên host.

Tạo thư mục `platform-demo`:

```text
platform-demo/
├── Dockerfile
├── main.go
└── .dockerignore
```

### 7.1. Chương trình in kiến trúc binary

File `main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("Hello OS=%s ARCH=%s\n", runtime.GOOS, runtime.GOARCH)
}
```

`runtime.GOOS` và `runtime.GOARCH` ở đây phản ánh **target được biên dịch vào binary Go**, không phải thao tác đọc kiến trúc CPU trực tiếp tại runtime. Vì vậy chương trình là phép kiểm chứng hữu ích cho đầu ra cross-compilation.

File `.dockerignore`:

```dockerignore
.git
out
dist
*.log
.env
**/.env
```

### 7.2. Dockerfile với stage build theo BUILDPLATFORM

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/hello ./main.go

FROM scratch
COPY --from=build /out/hello /hello
USER 65532:65532
ENTRYPOINT ["/hello"]
```

Phân tích:

1. `FROM --platform=$BUILDPLATFORM ... AS build` chọn image compiler cho **kiến trúc builder**; mục tiêu là tránh phải chạy compiler Go qua QEMU khi không cần.
2. `ARG TARGETOS` và `ARG TARGETARCH` đưa các giá trị platform đích vào stage; `GOOS`/`GOARCH` yêu cầu Go xuất binary phù hợp.
3. `CGO_ENABLED=0` đơn giản hóa ví dụ thành binary không cần liên kết tới thư viện C của target. Với ứng dụng thực tế dùng CGO/native library, cross-compilation cần toolchain và thư viện target tương thích.
4. `-trimpath` giảm dấu vết đường dẫn build trong binary. Tùy yêu cầu tái lập, vẫn phải kiểm soát base image, toolchain, metadata và source.
5. Stage cuối `FROM scratch` không có shell, package manager hoặc runtime shell riêng; chỉ có binary và cấu hình khởi chạy. Vì vậy `docker exec CONTAINER sh` không thể dùng trên image này.
6. `USER 65532:65532` chọn UID/GID không phải root cho chương trình đơn giản; không cấp tự động quyền truy cập file/thiết bị nhạy cảm.

Đây là ví dụ dễ kiểm chứng, không phải tuyên bố image đã đủ security hardening cho mọi workload production. Tag compiler trong ví dụ thuận tiện cho thực hành; khi phát hành cần ghim digest, policy cập nhật và kiểm soát provenance.

### 7.3. Build và nạp từng platform vào local image store

Trong thư mục chứa Dockerfile:

```bash
# Biến thể x86-64.
docker buildx build --platform linux/amd64 \
  --load -t demo/platform:amd64 .

# Biến thể Arm64.
docker buildx build --platform linux/arm64 \
  --load -t demo/platform:arm64 .
```

Đây là **hai lần build single-platform**, phù hợp với Docker image store chỉ hỗ trợ nạp một platform mỗi lần. Nếu builder có thể cross-compile Go với stage `BUILDPLATFORM`, không nhất thiết phải emulation để **tạo** hai binary. Tuy nhiên, một số bước của builder, image nền hoặc công cụ kiểm thử có thể yêu cầu hỗ trợ platform riêng.

Đọc metadata:

```bash
docker image inspect demo/platform:amd64 \
  --format 'OS={{.Os}} ARCH={{.Architecture}}'
docker image inspect demo/platform:arm64 \
  --format 'OS={{.Os}} ARCH={{.Architecture}}'
```

Kết quả mong đợi lần lượt là `linux/amd64` và `linux/arm64`.

**Chạy thử biến thể phù hợp với máy chạy:**

```bash
# Trên Docker Engine linux/amd64:
docker run --rm --platform linux/amd64 demo/platform:amd64

# Trên Docker Engine linux/arm64:
docker run --rm --platform linux/arm64 demo/platform:arm64
```

Đầu ra dự kiến:

```text
Hello OS=linux ARCH=amd64
Hello OS=linux ARCH=arm64
```

Đây là **hai kết quả tương ứng với hai môi trường**, không nhất thiết cùng chạy được trên một host. Nếu thử chạy biến thể khác ISA trên host không có emulation, có thể gặp `exec format error` hoặc lỗi tương thích khác. Đó là một kết quả chẩn đoán bình thường, không chứng minh build sai.

### 7.4. Đo sự khác biệt giữa build platform và target platform

Buildx có thể hiển thị platform của builder:

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

Trên laptop ARM64, nếu builder có platform `linux/arm64` native và build ra binary `linux/amd64` theo `GOARCH=amd64`, nghĩa là Go đã **cross-compile**; không phải CPU laptop đã thay kiến trúc. Tương tự khi build `linux/arm64` từ node AMD64.

Để kiểm tra kiến trúc thực của executable ở môi trường có công cụ hỗ trợ, có thể sử dụng `file`, `readelf` hoặc các công cụ phân tích binary. Image `scratch` không chứa các công cụ đó, nên thực hiện kiểm tra ở build stage/hệ thống host tin cậy thay vì giả định luôn có shell bên trong runtime image.

## 8. Phát hành một tag chứa cả amd64 và arm64

Đối với CI/CD, mục tiêu thường là **một tag** mà Docker tự chọn biến thể dựa trên host. Buildx có thể tạo và push một image index đa nền tảng:

```bash
# Ví dụ cú pháp: thay hostname/repository bằng registry có quyền hợp lệ.
docker login registry.example.com

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/platform-demo:1.0 \
  --push .
```

Đây là lệnh mẫu, **không sử dụng registry.example.com như một đích phát hành thực tế**. Builder và registry phải hỗ trợ multi-platform; các base image phải cung cấp các platform cần thiết.

Sau khi push thành công:

```bash
docker buildx imagetools inspect registry.example.com/team/platform-demo:1.0
```

Kiểm tra index có các manifest dành cho `linux/amd64` và `linux/arm64`. Docker trên mỗi host có thể pull/tag đó và chọn biến thể thích hợp:

```bash
docker pull --platform linux/amd64 \
  registry.example.com/team/platform-demo:1.0

docker pull --platform linux/arm64 \
  registry.example.com/team/platform-demo:1.0
```

Hai dòng pull chỉ minh họa cách yêu cầu từng platform; trên host thật chỉ cần lấy biến thể phù hợp. Trước khi triển khai production, kiểm tra digest, chữ ký/attestation nếu chính sách yêu cầu, và chạy test **trên node native của mỗi kiến trúc**. Kết quả image chỉ bao gồm manifest cho một platform nếu quy trình build/push bỏ sót platform còn lại.

### 8.1. Vì sao `--load` có thể không nạp được multi-platform?

`docker buildx build --platform linux/amd64,linux/arm64 --load ...` có thể thất bại trên Docker Engine sử dụng **image store cổ điển** không hỗ trợ nạp image index đa nền tảng. Với cấu hình dùng **containerd image store** phù hợp, một số phiên bản Engine có khả năng lưu index đa platform.

Điều kiện này là **khả năng của image store/exporter**, khác với việc builder có thể biên dịch được cả hai kiến trúc. Vì vậy trong pipeline phát hành multi-platform, `--push` vào registry là lựa chọn phổ biến; khi debug local nên `--load` từng platform như phần trước.

## 9. Kiến trúc đúng chưa bảo đảm ứng dụng chạy đúng

### 9.1. CPU instruction extensions

Một image `linux/amd64` có binary được biên dịch yêu cầu AVX2/AVX-512 hoặc CPU level cụ thể; không phải host x86-64 nào cũng có những tính năng này. Chương trình có thể bị `illegal instruction` mặc dù Docker đã chọn đúng manifest `linux/amd64`.

Với Arm64, binary có thể sử dụng extension chỉ có trên một số thế hệ CPU Arm. Cần xác định baseline ISA và cờ compiler phù hợp với **nhóm máy triển khai**, không chỉ tên `linux/arm64`.

### 9.2. Kernel, libc và native dependency

- Container Linux sử dụng kernel Linux của môi trường chạy; image không mang kernel tùy ý để bù cho kernel host quá cũ hoặc thiếu tính năng.
- Binary liên kết động cần thư viện tương thích trong filesystem image. Ví dụ runtime image `alpine` dùng `musl`, trong khi binary liên kết `glibc` có thể không chạy chỉ vì có cùng CPU architecture.
- Các thư viện native, Python wheels, Node.js native addons, Java JNI, drivers hoặc phần mềm cần GPU có thể chỉ phát hành binary cho một kiến trúc.
- Tính năng đặc biệt như eBPF, io_uring, thiết bị phần cứng, seccomp, cgroups và Linux capabilities còn phụ thuộc kernel host, cấu hình Docker và chính sách vận hành.

Một image `linux/arm64` có đủ manifest nhưng package manager không cung cấp dependency cho Arm64 sẽ thất bại ở **build time**. Một image đã build xong nhưng thiếu shared library phù hợp có thể thất bại ở **runtime**. Cần tách hai lớp lỗi này khi điều tra.

### 9.3. Mạng, dữ liệu và runtime configuration

Ngay cả khi image giống phiên bản và ứng dụng chạy được, hai platform có thể có hiệu năng CPU khác nhau. Cấu hình `--cpus`, `--memory`, volume, network, secrets và các external services có thể làm kết quả ứng dụng khác nhau. Đánh giá tính tương đương cần test API, độ trễ, mức tiêu thụ RAM/CPU và shutdown trên từng kiến trúc.

## 10. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `no matching manifest for linux/arm64` | Registry/tag không chứa biến thể Arm64 | Dùng `imagetools inspect`, kiểm tra base image và publish cả hai manifest |
| Docker cảnh báo platform image không khớp host | Pull/run một biến thể khác ISA mặc định | Xem `docker info`, `docker image inspect`, thêm `--platform` đúng mục đích |
| `exec format error` | Binary sai ISA, shebang/interpreter hoặc môi trường không hỗ trợ | Kiểm tra architecture của image/binary, emulation/binfmt và đường dẫn executable |
| `illegal instruction` | Binary dùng CPU extension host không hỗ trợ | Kiểm tra CPU flags và compiler target/baseline |
| Build ARM64 rất chậm trên AMD64 | Emulation toàn bộ toolchain qua QEMU | Dùng node Arm64 native hoặc cross-compilation với `BUILDPLATFORM` |
| Build multi-platform được nhưng `--load` lỗi | Image store/exporter không hỗ trợ image index đa nền tảng | `--push` registry hoặc `--load` một platform mỗi lần |
| `COPY --from=build` có binary sai kiến trúc | Build stage dùng kiến trúc builder nhưng chưa cross-compile đúng target | Kiểm tra `TARGETOS`/`TARGETARCH`, cờ compiler và lệnh build |
| Build thất bại vì package không có trên Arm64 | Repository/SDK/native addon không hỗ trợ Arm64 | Xác minh phân phối dependency, chọn bản tương thích hoặc thiết kế lại |
| Binary có đúng ISA nhưng báo `not found` | Dynamic loader hoặc thư viện cần thiết không tồn tại trong image | Kiểm tra interpreter/ELF dependencies và libc |
| Chạy với QEMU được, lên production native lại khác | Test chưa bao phủ CPU features, kiến trúc và môi trường | Kiểm thử smoke/integration/performance trên host native |
| Cùng tag nhưng hai máy lấy image khác ID | Tag trỏ image index nhiều platform hoặc tag đã cập nhật | Đối chiếu digest index/manifest, platform và thời điểm pull |
| Lệnh `uname -m` không khớp cách gọi `amd64`/`arm64` | Khác quy ước tên hoặc đang xem kernel/host thay vì image metadata | Dùng `image inspect`, `imagetools inspect`, xác minh binary |
| Container Windows không chạy Linux image | OS container khác dù CPU cùng amd64 | Sử dụng đúng môi trường Linux container/Windows container |

### 10.1. Quy trình chẩn đoán từng lớp

```bash
# 1. Engine/host thực tế.
docker context show
docker info --format 'OS={{.OSType}} ARCH={{.Architecture}}'

# 2. Registry đang cung cấp manifest nào?
docker buildx imagetools inspect alpine:3.20

# 3. Image local có metadata kiến trúc gì?
docker image inspect alpine:3.20 \
  --format 'OS={{.Os}} ARCH={{.Architecture}} ID={{.Id}}'

# 4. Builder và platform khả dụng.
docker buildx ls
docker buildx inspect --bootstrap

# 5. Nếu container đã tạo bị lỗi: xem exit code và log.
docker ps -a
docker logs TEN_CONTAINER
docker inspect TEN_CONTAINER \
  --format 'Exit={{.State.ExitCode}} Error={{.State.Error}}'
```

Ba lệnh cuối với `TEN_CONTAINER` chỉ là mẫu; thay bằng tên container **còn tồn tại**. Nếu sử dụng `docker run --rm` và container kết thúc ngay, container có thể đã bị xóa; khi tái hiện lỗi nên tạm bỏ `--rm` để giữ log/inspect.

Các trường `.Architecture` của Engine, `.Architecture` của image và target platform của builder **không phải cùng một dữ liệu**. Hãy ghi riêng từng giá trị trước khi kết luận lỗi do CPU, emulation hay cấu hình source.

## 11. Bảo mật, kiểm chứng và vận hành đa nền tảng

Multi-platform image không bảo đảm tất cả biến thể có **cùng trạng thái bảo mật**:

- Base image và package ở `linux/amd64` có thể khác `linux/arm64`. Quét lỗ hổng cần kiểm tra từng manifest/platform, không chỉ nhìn tag.
- Một thư viện native hoặc driver chỉ tồn tại ở một platform có thể làm image còn lại thiếu security fix hoặc sử dụng dependency khác.
- Pin image index digest giúp cố định tập các manifest, nhưng cần pin/cập nhật có kiểm soát và kiểm tra biến thể ứng dụng thực sự chọn ở production.
- Build provenance, SBOM và chữ ký có thể gắn với index hoặc manifest/artifact cụ thể. Công cụ kiểm tra phải hiểu phạm vi của chứng cứ và xác minh cả hai platform theo chính sách.
- Việc cài `binfmt_misc` hoặc chạy container `--privileged` để chuẩn bị emulation làm thay đổi bề mặt tin cậy của builder host. Trong CI nên quản lý runner, builder, quyền registry và image công cụ có kiểm soát.

Đối với khả năng cung cấp dịch vụ, triển khai phiên bản mới cần theo dõi tỷ lệ lỗi và hiệu năng riêng của node x86-64/Arm64. Khi tag đa nền tảng được thay, hãy giữ digest cũ của từng lần phát hành để rollback chính xác. Không suy luận mọi node tự cập nhật image chỉ vì registry đã thay tag; công cụ triển khai phải pull/rollout theo quy trình rõ ràng.

### 11.1. Checklist trước khi phát hành

1. Ghi rõ platform hỗ trợ: `linux/amd64`, `linux/arm64` hoặc biến thể khác nếu có.
2. Kiểm tra manifest/index bằng `docker buildx imagetools inspect`.
3. Ghim base image và kiểm tra dependency/native library trên từng platform.
4. Dùng native builder hoặc cross-compilation có kiểm soát; biết khi nào cần QEMU.
5. Kiểm tra binary và startup trên **host native của mỗi kiến trúc**.
6. Chạy test API, healthcheck, signal handling và benchmark đủ đại diện.
7. Quét image/SBOM và xác minh provenance/digest theo từng đối tượng cần bảo vệ.
8. Push một image index khi có đủ biến thể, ghi nhận digest phát hành và cách rollback.

## 12. Câu hỏi tự kiểm tra

1. `linux/amd64` và `linux/arm64` khác nhau ở điểm nào? Vì sao AMD64 không có nghĩa chỉ dùng CPU AMD?
2. Một tag image đa nền tảng trỏ trực tiếp tới từng layer hay thông qua manifest/index?
3. Nếu một image index có cả hai platform nhưng máy ARM64 kéo ra manifest khác máy AMD64, đó có phải lỗi Docker không?
4. `--platform linux/arm64` có tự cài QEMU trên host x86-64 không? Khi nào chạy được binary Arm64?
5. Vì sao Buildx có thể build cho hai platform nhưng Docker image store cục bộ lại không nạp được một index multi-platform bằng `--load`?
6. `BUILDPLATFORM` khác `TARGETPLATFORM` như thế nào? Vì sao cần khai báo `ARG TARGETOS` và `ARG TARGETARCH` trong build stage?
7. Trong ví dụ Go, `CGO_ENABLED=0` hỗ trợ việc cross-compilation như thế nào?
8. Vì sao `illegal instruction` có thể xảy ra ngay cả khi image đúng `linux/amd64`?
9. Digest image index và digest manifest từng platform có giống mục đích không? Cần lưu cái nào trong release record?
10. Tại sao chương trình Go in `runtime.GOARCH=arm64` không đủ để khẳng định đang chạy trên CPU Arm64 native?
11. Có nên dùng kết quả test qua QEMU thay thế hoàn toàn test trên host native trước khi phát hành không?
12. Một image có `linux/arm64` đúng nhưng thiếu thư viện native. Lỗi thuộc platform selection, nội dung image hay kernel host?

### Gợi ý đối chiếu

- **Câu 1–3:** Platform gồm OS/kiến trúc; image index trỏ tới manifest từng nền tảng và Docker chọn biến thể phù hợp theo host.
- **Câu 4–5:** `--platform` chọn yêu cầu, không tự cung cấp emulation; multi-platform build capability khác image store capability.
- **Câu 6–7:** `BUILDPLATFORM` là kiến trúc compiler chạy, `TARGETPLATFORM` là đích; Go cross-compile qua `GOOS`/`GOARCH` và vô hiệu CGO khi phù hợp.
- **Câu 8–9:** Tập lệnh CPU mở rộng nằm ngoài tên kiến trúc cơ bản; index digest xác định tập biến thể, manifest digest xác định biến thể.
- **Câu 10–12:** Kiến trúc binary không chứng minh ISA host native. Test qua emulator chỉ bổ sung; thiếu thư viện thường là lỗi nội dung/ABI của image.

**Kết luận:** Đa nền tảng trong Docker không phải phép biến đổi binary tự động lúc `docker run`. Đó là quá trình **xây hoặc cung cấp đúng image cho từng OS/CPU**, công bố các biến thể qua image index và bảo đảm máy chạy có kernel, ISA, thư viện và tài nguyên tương thích. Nắm rõ `linux/amd64`, `linux/arm64`, native build, cross-compilation và emulation giúp triển khai cùng một phiên bản ứng dụng trên nhiều loại host mà vẫn kiểm soát được tính đúng đắn, hiệu năng và bảo mật.
