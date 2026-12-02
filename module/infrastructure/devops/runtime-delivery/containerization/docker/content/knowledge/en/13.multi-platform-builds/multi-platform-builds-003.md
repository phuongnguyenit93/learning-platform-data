# Tạo bản dựng cho nền tảng đích bằng --platform

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Đọc đúng chuỗi nền tảng `os/architecture[/variant]` như `linux/amd64`, `linux/arm64` và `linux/arm/v7`; phân biệt nền tảng của **builder**, **image** và **máy chạy container**.
- Dùng `docker buildx build --platform` để tạo image cho **một** hoặc **nhiều** nền tảng; hiểu khi nào nên dùng `--load`, `--push` hay một exporter OCI.
- Giải thích image index/manifest list giúp một tag có thể phân phối nhiều biến thể theo CPU architecture, thay vì một image binary duy nhất chạy trên mọi máy.
- Phân biệt ba cách build đa nền tảng: **emulation**, **nhiều build node native** và **cross-compilation**; nhận ra điều kiện, chi phí và rủi ro mỗi cách.
- Dùng chính xác các biến tự động của BuildKit như `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS` và `TARGETARCH` trong Dockerfile.
- Thực hiện một bài lab Go tự chứa: build cho AMD64/ARM64 bằng `--platform`, nạp riêng từng image để kiểm tra và tùy chọn xuất OCI image đa nền tảng.
- Xác minh output bằng `docker image inspect` hoặc `docker buildx imagetools inspect`, chẩn đoán lỗi platform, `exec format error` và các giới hạn của Docker Engine/Buildx.

## 1. Vì sao phải build cho nền tảng đích?

Một ứng dụng container có thể được build trên máy lập trình viên dùng CPU ARM64 nhưng triển khai lên server AMD64, hoặc ngược lại. Docker image giúp đóng gói filesystem và cấu hình chạy, **không tự khiến binary native cho một kiến trúc CPU chạy trên kiến trúc khác**.

Ví dụ:

- Máy phát triển: Mac Apple Silicon, Docker Desktop chạy Linux VM dựa trên ARM64.
- Máy triển khai: Linux server có CPU x86-64 (AMD64).
- CI builder: Linux AMD64.
- Phát hành: một image tag phục vụ cả node AMD64 và ARM64.

Khi tạo bản dựng, cần xác định **đích chạy** trước, thay vì để builder tùy chọn mặc định theo chính nó.

~~~mermaid
flowchart LR
    A["Dockerfile và source code"] --> B["Buildx / BuildKit builder"]
    B -->|"--platform linux/amd64"| X["Image variant AMD64"]
    B -->|"--platform linux/arm64"| Y["Image variant ARM64"]
    X --> Z["Image index tại registry<br/>một tag, nhiều manifest"]
    Y --> Z
    Z --> P["Linux server x86-64<br/>chọn AMD64"]
    Z --> Q["Linux server ARM64<br/>chọn ARM64"]
~~~

**Mục tiêu:** một quy trình build có thể tạo đúng **artifact cho mỗi platform** và công bố chúng dưới định danh có thể xác minh. Điều này khác với việc ép một image sai kiến trúc chạy bằng giả lập.

## 2. Cách đọc platform: OS, architecture và variant

Docker/OCI biểu diễn nền tảng bằng các phần:

~~~text
os/architecture[/variant]
~~~

| Platform | Diễn giải | Ghi chú |
| --- | --- | --- |
| `linux/amd64` | Linux trên họ CPU x86-64. | Thường gặp trên server Intel/AMD; tên OCI/Docker là `amd64`. |
| `linux/arm64` | Linux trên ARM 64-bit. | Thường gặp trên máy chủ ARM, SBC và Apple Silicon thông qua Linux VM. |
| `linux/arm/v7` | Linux trên ARM 32-bit, variant v7. | Không đồng nghĩa `arm64`; toolchain có thể cần cấu hình variant. |
| `linux/386` | Linux trên x86 32-bit. | Không phải mọi base image hay dependency còn cung cấp. |
| `windows/amd64` | Windows containers trên AMD64. | Có yêu cầu Windows kernel/base image riêng; không áp dụng ví dụ Linux bên dưới. |

Tên kiến trúc của công cụ host có thể khác tên OCI: `x86_64` thường tương ứng `amd64`, `aarch64` thường tương ứng `arm64`. Trên ARM, variant như `v7` có thể ảnh hưởng tập lệnh và cấu hình trình biên dịch.

**Platform không chỉ là CPU**. Một binary Windows AMD64 không chạy trực tiếp trong image Linux AMD64 vì OS/kernel interface khác. Ngay cả cùng `linux/amd64`, thiếu dynamic loader, libc hoặc thư viện runtime vẫn có thể khiến chương trình lỗi.

### Ba loại “kiến trúc” phải phân biệt

| Phạm vi | Câu hỏi | Nơi kiểm tra |
| --- | --- | --- |
| **Build platform** | Lệnh `RUN` trong build stage thực sự chạy trên OS/CPU nào? | Builder node, `BUILDPLATFORM`. |
| **Target platform** | Image kết quả phải dành cho OS/CPU nào? | `--platform`, `TARGETPLATFORM`, inspect metadata image. |
| **Runtime platform** | Docker Engine/node triển khai chạy hệ điều hành/CPU nào? | `docker info` trên đúng daemon, node inventory. |

Trong build native, build platform và target platform thường trùng nhau. Trong cross-compilation, chúng có thể khác nhau **có chủ đích**.

## 3. Một tag đa nền tảng hoạt động như thế nào?

Một image tag đơn có thể tham chiếu **OCI image index** (còn được gọi là manifest list theo cách gọi Docker). Image index trỏ đến các **image manifest** tương ứng với platform; mỗi manifest liên hệ image configuration và filesystem layers.

~~~mermaid
flowchart TD
    T["registry.example.org/team/api:1.0"] --> I["OCI image index<br/>digest: sha256:INDEX"]
    I --> M1["Manifest linux/amd64<br/>digest: sha256:AMD64"]
    I --> M2["Manifest linux/arm64<br/>digest: sha256:ARM64"]
    M1 --> C1["Config + layers AMD64"]
    M2 --> C2["Config + layers ARM64"]
~~~

Các giá trị `sha256:INDEX`, `sha256:AMD64` và `sha256:ARM64` ở sơ đồ chỉ là **nhãn minh họa**, không phải digest dùng được.

Khi một Docker Engine pull một tag đa nền tảng, registry trả metadata để client/runtime chọn manifest phù hợp với platform được yêu cầu hoặc platform của daemon (tùy lệnh). Đó là lý do **cùng một tag** có thể được pull và chạy ở hai loại máy khác nhau mà không cần tên `api-amd64` và `api-arm64` riêng.

### Index digest, manifest digest và image ID khác nhau

| Loại định danh | Đối tượng thường được định danh | Cần chú ý |
| --- | --- | --- |
| **Index digest** | OCI index chứa nhiều manifest/platform. | Pin index thường giữ nguyên tập manifest mà nó tham chiếu. |
| **Manifest digest** | Manifest của một image cụ thể. | Có thể chỉ đại diện cho một platform. |
| **Image ID** | Theo mô hình Docker image, digest của image config JSON. | Không nên nhầm với manifest hoặc index digest. |
| **Layer DiffID** | Nội dung filesystem layer chưa nén. | Khác digest blob đã nén được registry phân phối. |

Đừng suy luận rằng việc thấy cùng `repository:tag` bảo đảm hai máy đã chạy **cùng binary**. Với tag đa nền tảng, chúng thường chạy **hai biến thể binary khác nhau được phát hành chung**. Khi cần truy xuất nguồn gốc, hãy ghi rõ index digest, platform và manifest/digest được chọn.

## 4. `--platform` ở build khác với pull và run

Tùy chọn `--platform` có ở nhiều lệnh Docker nhưng trả lời các câu hỏi khác nhau:

| Lệnh | Ví dụ | Ý nghĩa chính |
| --- | --- | --- |
| **Build** | `docker buildx build --platform linux/arm64 ...` | Yêu cầu build **image kết quả** cho ARM64. |
| **Pull** | `docker pull --platform linux/arm64 alpine:3.21` | Yêu cầu lấy biến thể ARM64 của image từ registry. |
| **Run** | `docker run --platform linux/arm64 ...` | Yêu cầu runtime chọn/chạy biến thể ARM64 có sẵn hoặc có thể pull. |

**Không lẫn các thao tác:**

- `docker run --platform linux/arm64` không biên dịch lại một ứng dụng AMD64 thành ARM64.
- `docker pull --platform linux/arm64` không tự biến một image chỉ có manifest AMD64 thành multi-platform.
- `docker buildx build --platform linux/arm64` đặt **mục tiêu build**, nhưng Dockerfile và toolchain phải có khả năng tạo artifact phù hợp.

### Cú pháp build đơn và đa nền tảng

~~~bash
# Một nền tảng
docker buildx build --platform linux/amd64 -t myapp:amd64 .

# Hai nền tảng
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.org/team/myapp:1.0 --push .
~~~

Các tên image và registry trong khối này là minh họa. Đối với câu lệnh đa nền tảng, muốn `--push` thành công bạn phải có registry thật, quyền push, builder và Dockerfile hỗ trợ các platform đó.

## 5. Xác định platform của Engine và khả năng builder

Trước khi build, kiểm tra **đúng Docker context** và **builder**:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OSType={{.OSType}} Arch={{.Architecture}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

Nếu sử dụng builder được đặt tên:

~~~bash
docker buildx inspect TEN_BUILDER --bootstrap
~~~

Thay `TEN_BUILDER` bằng tên thật. Một số thông tin cần ghi nhận:

- `docker context show`: CLI đang nói chuyện với Docker Engine nào?
- `docker info`: OS/architecture của daemon, có thể ở trong Linux VM nếu dùng Docker Desktop.
- `docker buildx ls`: các builder, driver và platform được thông báo hỗ trợ.
- `docker buildx inspect --bootstrap`: thông tin node của builder, trong đó có `Platforms`.

**Cảnh báo quan trọng:** Danh sách `Platforms` được báo cáo là khả năng builder nhận biết, **không phải lời cam kết mọi Dockerfile sẽ build/run thành công**. Package manager, binary native, base image và kernel support vẫn có thể gây lỗi. Nếu builder có nhiều node, mỗi node có thể có platform khác nhau.

### Chọn driver Buildx phù hợp

| Driver | Đặc điểm | Lưu ý output |
| --- | --- | --- |
| `docker` | BuildKit tích hợp với Docker Engine. | Thường tự load image vào image store của daemon. |
| `docker-container` | BuildKit chạy trong container builder riêng. | Không có output explicit có thể **chỉ giữ kết quả ở build cache**; dùng `--load`, `--push` hay exporter. |
| `remote` / `kubernetes` | BuildKit hoạt động trên hạ tầng khác. | Kiểm tra node/platform và chọn output exporter rõ ràng. |

Với Docker Build Cloud, có thêm quy tắc tự động load trong một số trường hợp single-platform có tag; vì vậy không nên khẳng định **mọi** builder ngoài `docker` đều luôn có hành vi mặc định giống nhau. Trong bài thực hành ta sẽ dùng `--load` rõ ràng để tránh phụ thuộc mặc định.

## 6. Ba cách thực hiện bản dựng khác nền tảng

Khi yêu cầu `--platform linux/arm64` trên một builder có CPU AMD64, BuildKit phải có cách thực hiện những bước cần chạy chương trình ARM64 hoặc có cách **không phải chạy binary ARM64** trong giai đoạn build.

### 6.1. Emulation bằng QEMU/binfmt

Builder có thể dùng cơ chế binfmt và QEMU để chạy một số chương trình cho kiến trúc không native. Docker Desktop thường có sẵn tích hợp giả lập cho nhiều tình huống; Docker Engine Linux độc lập có thể cần host được quản trị cấu hình thêm.

Ưu điểm:

- Phù hợp Dockerfile dùng các lệnh `RUN` thông thường và có base image cho platform cần build.
- Có thể triển khai nhanh cho một số project không tự hỗ trợ cross-compilation.

Giới hạn:

- Build thường chậm hơn native, nhất là tác vụ biên dịch/nén nhiều CPU.
- Có thể gặp thiếu hỗ trợ syscall, QEMU/binfmt hoặc chương trình đặc thù.
- Nếu `RUN` cần tool/library native và package repository không hỗ trợ kiến trúc đích thì giả lập không sửa được.

Không tự cài binfmt bằng container có `--privileged` trên host production/dùng chung. Việc thay đổi hỗ trợ giả lập là thao tác quản trị host, phải theo quy trình hạ tầng được phép.

### 6.2. Nhiều node build native

Buildx có thể điều phối các node có kiến trúc khác nhau, ví dụ node AMD64 và node ARM64, để mỗi biến thể chạy các bước native trên node phù hợp.

Ưu điểm:

- Thường nhanh và tương thích tốt hơn emulation cho các bước build nặng.
- Có thể dùng riêng cache và năng lực CPU của từng node.

Giới hạn:

- Cần quản lý nhiều builder node, credentials và network/registry.
- Cần cân nhắc quyền truy cập source, secret, cache và tính đồng nhất toolchain.
- Build kết quả nhiều platform vẫn cần exporter phù hợp để tập hợp/phát hành image index.

### 6.3. Cross-compilation

Chương trình biên dịch **chạy trên build platform**, nhưng tạo binary cho target platform. Đây là lựa chọn hấp dẫn với ngôn ngữ như Go hoặc Rust khi dependency/toolchain cho phép.

Ví dụ builder AMD64 có thể chạy Go compiler AMD64 và xuất executable ARM64. Ta không cần chạy binary ARM64 ở bước biên dịch, nên có thể tránh QEMU cho phần đó.

~~~mermaid
flowchart LR
    A["Builder linux/amd64"] -->|"Chạy compiler amd64"| B["Compile Go"]
    C["TARGETOS=linux<br/>TARGETARCH=arm64"] --> B
    B --> D["Binary linux/arm64"]
    D --> E["Runtime image linux/arm64"]
~~~

**Giới hạn:** Cross-compilation không tự giải quyết mọi dependency có CGO, thư viện native, assembly, plugin hoặc ứng dụng chỉ build được trên target OS. Phải kiểm tra toolchain, flags, platform, link/runtime dependency và chạy test trên thiết bị đích.

| Chiến lược | Khi nên ưu tiên | Rủi ro chính |
| --- | --- | --- |
| Emulation | Build thông thường có một vài bước khác kiến trúc, yêu cầu tốc độ vừa phải. | Chậm, không phải mọi chương trình hoạt động. |
| Native multi-node | Build nhiều platform thường xuyên, khối lượng lớn. | Quản trị node, nguồn lực và bảo mật CI. |
| Cross-compilation | Toolchain hỗ trợ, có thể xuất binary đích từ builder native. | Sai flags/ABI, native dependencies, thiếu test runtime. |

## 7. Các biến platform tự động của BuildKit

BuildKit định nghĩa các build argument tự động tại **global scope** của Dockerfile:

| Biến | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `BUILDPLATFORM` | Platform của node thực hiện build. | `linux/amd64` |
| `BUILDOS` | Thành phần OS của build platform. | `linux` |
| `BUILDARCH` | Thành phần architecture của build platform. | `amd64` |
| `BUILDVARIANT` | Variant của build platform, nếu có. | Có thể rỗng |
| `TARGETPLATFORM` | Platform của image kết quả trong lần build. | `linux/arm64` |
| `TARGETOS` | Thành phần OS của target. | `linux` |
| `TARGETARCH` | Thành phần architecture của target. | `arm64` |
| `TARGETVARIANT` | Variant mục tiêu, nếu có. | `v7` |

Điểm quan trọng: Các argument này có sẵn ở **global scope**, dùng được trong biểu thức `FROM --platform=$BUILDPLATFORM`. Nhưng muốn **đọc chúng trong một stage bằng `RUN`**, bạn cần khai báo lại `ARG` trong stage đó, **không gán giá trị cứng**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS build
ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
RUN echo "build=$BUILDPLATFORM target=$TARGETPLATFORM"
RUN echo "target os=$TARGETOS arch=$TARGETARCH"
~~~

Nếu chạy:

~~~bash
docker buildx build --platform linux/arm64 --progress=plain .
~~~

Trên builder native AMD64, đầu ra log của hai dòng `RUN echo` có thể cho thấy `build=linux/amd64` và `target=linux/arm64`. Kết quả thực tế phụ thuộc node mà Buildx chọn; không suy ra builder luôn là AMD64.

### Vì sao `FROM --platform=$BUILDPLATFORM` chỉ nên đặt ở build stage?

Chỉ thị này yêu cầu lấy **base image chạy trên platform của builder**, giúp compiler chạy native trong giai đoạn build. Với **stage runtime**, thường **không cố định `--platform`** và để nó thừa hưởng platform mục tiêu từ lệnh build.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG TARGETOS
ARG TARGETARCH
# Chạy compiler native và biên dịch cho target...

FROM scratch AS runtime
# Stage runtime mang platform của kết quả do --platform chỉ định.
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
~~~

Ngược lại, nếu viết `FROM --platform=linux/amd64 ...` như một **hằng số** trong stage runtime chung, Dockerfile dễ bị khóa cứng vào AMD64 và Docker build checks có thể cảnh báo. Hãy truyền mục tiêu bằng **`--platform` ở CLI**, trừ khi bạn cố ý làm stage chuyên biệt cho một kiến trúc cụ thể.

## 8. Thực hành tự chứa: build Go binary cho AMD64 và ARM64

Phòng thực hành này tập trung vào **ý nghĩa của `--platform`**; chương trình nhỏ chỉ in OS/architecture thực tế từ Go runtime rồi thoát. Ta không cần package ngoài Go standard library, không cần database, registry riêng hoặc mã nguồn từ repository khác.

**Điều kiện:**

- Docker Engine chạy Linux containers và có Docker CLI/Buildx.
- Có mạng để lấy base image `golang:1.25-alpine` và chạy builder lần đầu.
- Có quyền tạo builder `docker-container` trong Engine **lab**, không phải production.
- Có đủ CPU/đĩa; lần đầu tải toolchain Go có thể lớn.
- Các lệnh nhiều dòng là kiểu Bash/Zsh; trên PowerShell hãy viết cùng lệnh thành một dòng hoặc đổi ký hiệu nối dòng.

### 8.1. Chuẩn bị context

Tạo một thư mục `platform-lab/` với các file:

~~~text
platform-lab/
├── Dockerfile
├── go.mod
├── cmd/
│   └── platform-demo/
│       └── main.go
└── .dockerignore
~~~

Nội dung `go.mod`:

~~~go
module example.com/platform-demo

go 1.23
~~~

Nội dung `cmd/platform-demo/main.go`:

~~~go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.log
out/
dist/
~~~

Ứng dụng không dùng CGO hay thư viện ngoài, giúp lab phù hợp với cross-compilation. `go.mod` giữ tên module minh họa và phiên bản language thấp hơn toolchain trong build stage.

### 8.2. Viết Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1

# Chạy toolchain Go trên platform native của builder.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod ./
COPY cmd/ ./cmd/

RUN echo "builder=$BUILDPLATFORM target=$TARGETPLATFORM"
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/platform-demo ./cmd/platform-demo

# Tạo một image runtime nhỏ, không dùng compiler hay shell.
FROM scratch AS runtime
COPY --from=build /out/platform-demo /platform-demo
USER 65532:65532
ENTRYPOINT ["/platform-demo"]
~~~

Phân tích:

1. `FROM --platform=$BUILDPLATFORM` lấy Go compiler phù hợp với **nơi build**, tránh yêu cầu chạy toolchain Go cho platform đích bằng QEMU trong ví dụ.
2. Các `ARG TARGETOS` và `ARG TARGETARCH` được khai báo **trong stage** để lệnh `RUN` sử dụng đúng giá trị từ BuildKit.
3. `GOOS` và `GOARCH` hướng dẫn Go tạo binary cho OS/CPU đích. `CGO_ENABLED=0` tránh phụ thuộc thư viện C ở bài lab đơn giản.
4. `FROM scratch` tạo stage cuối không chứa OS userspace; `COPY --from` chỉ chuyển binary đã biên dịch.
5. `USER 65532:65532` đặt danh tính runtime không phải root. Ở bài lab, ứng dụng chỉ in thông tin, không cần ghi filesystem.
6. Binary không cần shell; vì vậy `docker exec ... sh` sẽ không hoạt động trên image runtime này, và đó **không phải lỗi build**.

**Giới hạn của ví dụ:** Một ứng dụng Go dùng CGO, DNS/user lookup đặc biệt, timezone, CA certificates hay thư viện động có thể cần file bổ sung và toolchain phức tạp hơn khi chạy từ `scratch`. Không sao chép Dockerfile này vào production mà bỏ qua các runtime dependency thật.

### 8.3. Kiểm tra builder trước khi tạo mới

Trên Docker Engine lab, khi ở trong thư mục `platform-lab/`:

~~~bash
docker context show
docker buildx ls
docker image ls platform-demo
~~~

Nếu tên builder `platform-lesson-builder` hoặc image `platform-demo:amd64`/`platform-demo:arm64` đã được người khác dùng, hãy **chọn tên riêng** cho toàn bộ bài lab. Không xóa tài nguyên không thuộc bài tập.

Tạo builder mới:

~~~bash
docker buildx create \
  --name platform-lesson-builder \
  --driver docker-container \
  --bootstrap

docker buildx inspect platform-lesson-builder --bootstrap
~~~

Không dùng `--use` để tránh thay builder mặc định của người khác. Mỗi lần build sẽ chọn builder qua `--builder platform-lesson-builder`. Việc dùng `docker-container` giúp quan sát rõ việc cần `--load` nếu muốn image xuất hiện trong local Docker Engine.

### 8.4. Build riêng image linux/amd64

~~~bash
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/amd64 \
  --progress=plain \
  --tag platform-demo:amd64 \
  --load \
  .
~~~

Giá trị quan trọng là **`--platform linux/amd64`**: BuildKit truyền `TARGETOS=linux`, `TARGETARCH=amd64` vào stage biên dịch Go. `--load` yêu cầu nạp image single-platform vào Docker Engine để kiểm tra.

Xác minh:

~~~bash
docker image inspect --format 'OS={{.Os}} Arch={{.Architecture}} ID={{.Id}}' platform-demo:amd64
docker image ls platform-demo
~~~

Mong đợi metadata ghi `OS=linux` và `Arch=amd64`. **Chỉ chạy binary khi host/runtime có khả năng thực thi platform này**:

~~~bash
# Chạy khi Docker Engine native amd64 hoặc đã có emulation phù hợp
docker run --rm --platform linux/amd64 platform-demo:amd64
~~~

Nếu host AMD64, chương trình thường in:

~~~text
hello from linux/amd64
~~~

Trên host ARM64 **không có QEMU/binfmt**, có thể **build và inspect thành công** nhưng `docker run --platform linux/amd64` thất bại. Đây là khác biệt giữa **khả năng tạo binary** và **khả năng chạy binary**.

### 8.5. Build riêng image linux/arm64

~~~bash
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/arm64 \
  --progress=plain \
  --tag platform-demo:arm64 \
  --load \
  .
~~~

Xác minh:

~~~bash
docker image inspect --format 'OS={{.Os}} Arch={{.Architecture}} ID={{.Id}}' platform-demo:arm64
docker image ls platform-demo
~~~

Mong đợi `Arch=arm64`. Chỉ chạy khi Engine host ARM64 hoặc có emulation hỗ trợ:

~~~bash
# Không chạy trên host amd64 không có emulation
docker run --rm --platform linux/arm64 platform-demo:arm64
~~~

Output thành công tương ứng sẽ là:

~~~text
hello from linux/arm64
~~~

**Hai tag lab** giúp so sánh hai image single-platform bằng inspect. Chúng không tạo một **multi-platform image index** chỉ bằng cách gắn hai tên tag.

### 8.6. Tùy chọn: xuất OCI image index đa nền tảng ra file

Nếu chưa có registry để push, có thể dùng OCI exporter trong Buildx/BuildKit hỗ trợ:

~~~bash
# Chạy từ thư mục platform-lab; ghi archive ra thư mục cha,
# tránh kéo archive vào build context ở lần build kế tiếp.
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/amd64,linux/arm64 \
  --progress=plain \
  --output type=oci,dest=../platform-demo-multi.oci.tar \
  .
~~~

Đây là **OCI image layout archive**, không phải thư mục được chạy trực tiếp. Trên môi trường có lệnh `tar`, bạn có thể kiểm tra:

~~~bash
tar -tf ../platform-demo-multi.oci.tar
~~~

Archive thường chứa `oci-layout`, `index.json` và các `blobs/sha256/...`. Đây là những thành phần của định dạng OCI. Để phân tích index/manifests sâu hơn, cần công cụ OCI phù hợp hoặc một quy trình import/registry được hỗ trợ; `docker image ls` không tự có một image mới chỉ vì bạn đã xuất archive ra file.

Nếu backend phiên bản hiện tại không hỗ trợ OCI exporter như cấu hình trên, hãy ghi nhận thông báo lỗi và kiểm tra driver/capabilities; không đổi tùy tiện sang `type=tar` vì **filesystem tar không tương đương OCI image archive**.

### 8.7. Dọn dẹp bài lab

~~~bash
docker image ls platform-demo

# Chỉ gỡ hai tag do bài lab tạo sau khi không còn container dùng chúng.
docker image rm platform-demo:amd64 platform-demo:arm64

# Chỉ xóa builder vừa tạo của bài lab.
docker buildx ls
docker buildx rm platform-lesson-builder
~~~

File `../platform-demo-multi.oci.tar` và thư mục source còn trên máy học; chỉ xóa thủ công khi không còn cần. Nếu lệnh xóa thất bại vì có container đang sử dụng image hoặc builder thuộc công việc khác, **dừng lại kiểm tra**, không thêm `--force` theo phản xạ. Không chạy `docker system prune -a` trên hệ thống dùng chung.

## 9. Phát hành một tag chứa cả AMD64 và ARM64 lên registry

Trong CI/CD có registry riêng, quy trình thường build nhiều platform rồi **push một tag chứa index**:

~~~bash
# MẪU: thay registry/tên và xác minh quyền push trước khi chạy.
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/platform-demo:1.0 \
  --push \
  .
~~~

Đường dẫn `registry.example.org` là placeholder, không phải registry mà bài lab đã cung cấp. Để chạy thật phải có builder tồn tại, registry/credentials hợp lệ và quyền push. Khi build thành công với hai platform, registry có thể cung cấp OCI image index/manifest list tương ứng.

**Vì sao nên push thay vì `--load` cho multi-platform?**

- Docker Engine sử dụng **classic image store** có giới hạn nạp một multi-platform image/index vào local store; `--load` thường dùng cho **một platform**.
- Docker Engine có **containerd image store** và các phiên bản phù hợp có khả năng xử lý image đa nền tảng tốt hơn; không nên coi giới hạn của classic store là quy tắc bất biến.
- Registry là nơi thuận tiện để các node AMD64/ARM64 pull đúng biến thể từ **một tag phát hành**.

### Chọn nền tảng đích cho mỗi lần build

Trong nhiều trường hợp, bạn chỉ muốn phát hành một biến thể để chạy trên một cụm chỉ có AMD64:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.org/team/platform-demo:1.0-amd64 \
  --push \
  .
~~~

Ngược lại, với cụm có cả hai kiến trúc, dùng `--platform linux/amd64,linux/arm64` và kiểm tra index tại registry. **Không thêm platform mà runtime/toolchain không được hỗ trợ chỉ để danh sách platform trông đầy đủ.**

## 10. Kiểm tra image index, manifest và đúng platform sau push

Sau khi push thật vào registry, dùng:

~~~bash
docker buildx imagetools inspect registry.example.org/team/platform-demo:1.0
~~~

Kết quả thường bao gồm digest của image index và các manifest được mô tả theo platform. Nếu cần nội dung metadata raw:

~~~bash
docker buildx imagetools inspect --raw \
  registry.example.org/team/platform-demo:1.0
~~~

Trong một số image hiện đại, index còn chứa **manifest cho provenance/SBOM attestation** có platform dạng `unknown/unknown` hoặc annotation riêng. Đừng vội kết luận một image “sai kiến trúc” chỉ vì thấy thêm descriptor không phải image runnable; hãy phân biệt **platform runnable** với **metadata/attestation**.

### Kiểm tra từng tầng

| Cần chứng minh | Công cụ và đích kiểm tra | Không được kết luận quá mức |
| --- | --- | --- |
| Builder biết target platforms nào | `docker buildx inspect --bootstrap` | Không đảm bảo mọi instruction chạy được. |
| Một image single-platform đã load vào Engine | `docker image inspect IMAGE` | Không chứng minh registry đã có image. |
| Registry có index/manifests | `docker buildx imagetools inspect REPO:TAG` | Không chứng minh ứng dụng chạy khỏe. |
| Binary thực tế đúng OS/arch | Runtime test trên node đích hoặc công cụ phân tích binary thích hợp | Image label `Architecture` không tự sửa binary sai. |
| Container thật chạy đúng image | `docker container inspect`, logs và smoke test | Chỉ thấy trạng thái running chưa chứng minh endpoint healthy. |

**Cẩn thận với tag:** `:1.0` có thể thay đổi nếu publisher push lại. Để tái lập phiên bản chính xác, ghi nhận và pin digest đã xác minh; đánh giá vai trò của **index digest** so với **per-platform manifest digest** trong hệ thống triển khai.

## 11. Dockerfile đúng kiến trúc: các lỗi thiết kế thường gặp

### 11.1. Chỉ đặt `--platform` nhưng COPY binary có sẵn từ host

~~~dockerfile
FROM alpine:3.21
COPY ./bin/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Nếu `./bin/server` chỉ là binary AMD64, rồi chạy:

~~~bash
docker buildx build --platform linux/arm64 --tag server:arm64 --load .
~~~

Builder có thể tạo image khai báo ARM64, nhưng file `server` **không được biên dịch lại chỉ bởi flag `--platform`**. Khi chạy thật có thể gặp `exec format error`.

Hướng xử lý: biên dịch từ source trong stage thích hợp với `TARGETARCH`/`TARGETOS`, hoặc đảm bảo pipeline cung cấp artifact đúng platform; rồi kiểm tra binary và smoke test.

### 11.2. Cố định `FROM --platform=linux/amd64` trong một Dockerfile dùng chung

~~~dockerfile
# Không khuyến khích cho stage runtime đa nền tảng
FROM --platform=linux/amd64 alpine:3.21
~~~

Việc hardcode này làm hẹp tính tái sử dụng và có thể kích hoạt build check cảnh báo. Nếu cần lựa chọn platform mặc định, hãy bỏ flag ở `FROM` và truyền `--platform` ở CLI. Ngoại lệ là stage được thiết kế **cố ý** cho một kiến trúc, tên stage/logic build phải phản ánh quyết định đó.

### 11.3. Nhầm `BUILDARCH` với `TARGETARCH`

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG BUILDARCH
ARG TARGETARCH
RUN echo "compiler runs on $BUILDARCH; binary must target $TARGETARCH"
~~~

Với builder AMD64 và target ARM64, nếu dùng `GOARCH=$BUILDARCH` thì binary sẽ là AMD64. Để cross-compile đúng, dùng **`TARGETARCH`**. `BUILDARCH` dùng để biết môi trường toolchain/builder, không phải nơi triển khai.

### 11.4. Giả định mọi base image đều có đủ biến thể

Một tag image có thể chỉ có `linux/amd64` hoặc chỉ một số architecture. Khi `FROM` chọn base image không tồn tại cho target, BuildKit có thể báo lỗi `no match for platform in manifest` hoặc tương tự.

Khắc phục bằng việc kiểm tra index của base image/registry; nếu publisher không phát hành variant, bạn phải chọn base khác hoặc xây base phù hợp, không thể chỉ thêm `--platform` để tạo biến thể không tồn tại.

## 12. Cache và kích thước khi build đa nền tảng

BuildKit có thể tận dụng một số kết quả chung khi Dockerfile/context giống nhau, nhưng nhiều lớp và kết quả compile **phụ thuộc platform**, nhất là các layer chứa executable native, package của distro hoặc `RUN` chạy trên target architecture.

Một số tác động:

- Source code và file cấu hình thuần văn bản có thể được tái sử dụng như nội dung giống nhau.
- Toolchain, package manager cache, binary và filesystem layer khác nhau theo platform.
- Cache key có thể chứa platform, build args, snapshot và cấu hình builder.
- Multi-platform image index thêm metadata tham chiếu nhiều manifest; size toàn bộ repository không bằng size của một image single-platform.
- Cache trên CI runner mới có thể không được nhập nếu `--cache-from` không được cấu hình.

Ví dụ CI có external cache:

~~~bash
# Mẫu cần registry và quyền phù hợp.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --cache-from type=registry,ref=registry.example.org/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/app:buildcache,mode=max \
  --tag registry.example.org/team/app:1.0 \
  --push \
  .
~~~

**Tách cache khỏi image:** Ref `:buildcache` dùng cho BuildKit import/export, còn `:1.0` là image phát hành. Không coi cache là image triển khai. Cache giữa các nhánh/runner có ranh giới tin cậy và quyền ghi cần được bảo vệ.

### Một lưu ý về độ lớn

Đừng cộng số `SIZE` của các image/platform rồi kết luận dung lượng ổ đĩa hoặc registry bằng tổng đó. Các lớp có thể dùng chung, nén và lưu theo địa chỉ nội dung; cache riêng cũng có thể chiếm không gian bổ sung.

## 13. Kiểm soát tính tái lập và bảo mật chuỗi cung ứng

Build đúng kiến trúc là **điều kiện cần**, chưa đủ để phát hành an toàn.

| Rủi ro | Biện pháp đề xuất |
| --- | --- |
| Tag base image thay đổi theo thời gian | Dùng version rõ ràng; pin digest khi cần tái lập và chủ động cập nhật bản vá. |
| Cùng một tag nhưng hai biến thể có dependency không giống nhau | Kiểm tra SBOM, dependency và bảo mật **theo từng platform**. |
| Binary bị gắn metadata ARM64 dù thực tế biên dịch AMD64 | Dùng `TARGETOS`/`TARGETARCH` đúng, phân tích artifact và test runtime trên host đích. |
| ARM64 build phụ thuộc QEMU nhưng CI chạy quá chậm | Cân nhắc cross-compilation hoặc native ARM64 runner; đo CPU/mạng/cache. |
| Build secret đi vào layer hoặc registry cache | Không `COPY` credential; dùng BuildKit secret/SSH mount và kiểm tra script không ghi secret ra artifact. |
| Image index bị thay đổi dưới cùng tag | Ghi nhận digest, quản lý promotion/signing và các bước xác minh trong CI. |
| Registry được push thành công nhưng node production vẫn không chạy | Smoke test trên architecture đích, kiểm tra runtime dependencies, health và configuration. |

### Không dùng platform label như bằng chứng binary an toàn

`docker image inspect` có thể hiển thị `Architecture=arm64` vì image config của output ghi như vậy. Điều đó không chứng minh mọi executable trong filesystem đều là ARM64 hoặc không chứa lỗ hổng. Một image có thể chứa script đa kiến trúc, binary sai kiến trúc, thư viện không tương thích hoặc một wrapper tải thêm dữ liệu runtime.

Với ứng dụng thực, cần kiểm tra cả:

1. Provenance/source/commit của bản dựng.
2. Toolchain và flags cross-compile.
3. Dependency của từng platform, SBOM và vulnerability scan.
4. Manifest/index digest và chữ ký/attestation nếu chính sách yêu cầu.
5. Smoke/integration tests trên hạ tầng đích.

## 14. Docker Compose: build platform và runtime platform

Compose có hai phạm vi cần phân biệt:

- `services.<name>.platform`: platform được yêu cầu khi **chạy service container**; cũng có thể ảnh hưởng lựa chọn image/build theo quy tắc Compose.
- `services.<name>.build.platforms`: danh sách platform **muốn build image**. Khi build một danh sách nhiều platform, khả năng output còn phụ thuộc builder/image store/registry.

Ví dụ **single-platform service** chạy AMD64:

~~~yaml
services:
  api:
    image: example/api:local-amd64
    platform: linux/amd64
    build:
      context: .
      dockerfile: Dockerfile
      platforms:
        - linux/amd64
~~~

Khác với ví dụ multi-platform registry, cấu hình này yêu cầu một biến thể AMD64 cho service. Nếu chạy trên host ARM64 không có khả năng emulation, container có thể không khởi động dù build thành công.

Ví dụ build để phát hành đa nền tảng có thể khai báo:

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.0
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
~~~

**Không tự suy ra** `docker compose up --build` sẽ push image index lên registry hoặc nạp multi-platform vào classic image store. Chọn quy trình build/push bằng Buildx hoặc cấu hình Compose hỗ trợ và kiểm tra đúng output. Các thuộc tính Compose còn phụ thuộc phiên bản plugin/backend; cần chạy `docker compose config` để xem cấu hình đã được xử lý.

Khi service chạy trên cluster nhiều platform, thường **không cố định một platform duy nhất ở runtime** nếu mục tiêu là mỗi node chọn variant native từ tag đa nền tảng. Cần kiểm tra quy tắc của orchestrator thực tế.

## 15. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Khả năng đầu tiên | Cách xác minh và xử lý |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Base image/registry không có manifest ARM64. | `docker buildx imagetools inspect BASE:TAG`; chọn base có biến thể phù hợp. |
| `exec format error` khi chạy image ARM64 trên AMD64 | Không có emulation hoặc binary trong image sai architecture. | So sánh Engine/target, kiểm tra binary, runner QEMU/binfmt; ưu tiên native runtime. |
| Build AMD64 ổn nhưng ARM64 lỗi ở `RUN` | QEMU thiếu/hỏng, package native thiếu hoặc build step phụ thuộc architecture. | Xem BuildKit logs và node platform; cân nhắc cross-compile/native runner. |
| Build rất chậm khi `--platform linux/arm64` trên host AMD64 | Emulation cho compiler/package manager. | Chọn `FROM --platform=$BUILDPLATFORM` + cross-compile khi toolchain hỗ trợ hoặc dùng native ARM64 node. |
| `TARGETARCH` rỗng trong `RUN` | Chưa khai báo `ARG TARGETARCH` trong stage. | Khai báo lại biến `ARG` không giá trị trước `RUN`. |
| Image được inspect là ARM64 nhưng binary không chạy trên ARM64 | Dockerfile COPY binary AMD64 hoặc flags compile sai. | Dùng `TARGETOS`/`TARGETARCH`, kiểm tra executable, test trên ARM64 thật. |
| Buildx báo success, `docker image ls` không thấy image | Builder driver không tự load và thiếu output exporter. | Kiểm tra `docker buildx ls`; dùng `--load` cho single-platform hoặc `--push`. |
| `--load` multi-platform báo lỗi | Classic image store/driver/exporter không hỗ trợ nhiều platform. | Dùng `--push` hoặc OCI archive; xem khả năng containerd image store. |
| `docker run --platform linux/arm64` báo không hỗ trợ | Runtime host không native và thiếu emulation. | Kiểm tra daemon, binfmt/QEMU, chạy trên ARM64 thật; build lại không sửa khả năng runtime. |
| Image push có index nhưng thiếu ARM64 manifest | Build không phát hành ARM64 như dự định hoặc registry output khác kỳ vọng. | `docker buildx imagetools inspect` và so sánh lệnh build/log. |
| Có manifest `unknown/unknown` trong index | Descriptor attestation/SBOM không phải runnable platform. | Xem media type/annotation và các manifest Linux thật. |
| Compose chạy sai variant | `platform` cố định sai, image local khác registry hoặc context sai. | `docker compose config`, inspect image/runtime và engine đích. |
| CI bị lỗi cache giữa hai architecture | Platform/cache key, cache ref, builder hoặc quyền khác nhau. | Kiểm tra từng Buildx node, cache import/export và logs. |
| Build ra image đa nền tảng nhưng runtime thiếu thư viện | Cross-compile thiếu dependency hoặc base runtime sai ABI. | Kiểm tra CGO, libc/loader, shared libraries và test từng platform. |

### Quy trình điều tra ngắn

1. **Chọn đúng Docker Engine và builder**: `docker context show`, `docker buildx ls`.
2. **Xác nhận target**: Có phải `linux/amd64`, `linux/arm64` hay một variant khác?
3. **Xác nhận nguồn base image**: Registry có manifest của platform đó không?
4. **Xác nhận cách thực thi build**: QEMU, native node hay compiler cross-compile?
5. **Đọc log BuildKit**: `docker buildx build --progress=plain ...`; tìm bước lỗi cụ thể.
6. **Kiểm tra nơi xuất image**: local Engine, registry image index hay OCI archive?
7. **Kiểm tra artifact và chạy trên nền tảng thật**: Docker metadata + binary compatibility + smoke test.

Đừng thử sửa mọi lỗi bằng cách thêm `--privileged`, ép `FROM --platform=linux/amd64` hoặc xóa toàn bộ cache. Những thao tác đó có thể che dấu nguyên nhân thực hoặc làm giảm an toàn của host.

## 16. Case study: laptop ARM64, production AMD64

Một nhóm phát triển API Go trên laptop ARM64 nhưng production gồm các server Linux AMD64. Pipeline cũ build một binary trên laptop rồi `COPY` vào image. Dockerfile có `FROM alpine` nên build vẫn có thể thành công trên ARM64, nhưng khi đẩy image sang server AMD64 ứng dụng không khởi động.

**Phân tích:**

- Base image có thể được chọn đúng theo Dockerfile, nhưng binary được COPY từ laptop vẫn là ARM64.
- Nếu chạy `docker buildx build --platform linux/amd64` mà **không thay đổi cách tạo binary**, flag không tự biên dịch lại artifact có sẵn.
- Cần chuyển bước biên dịch vào một build stage hỗ trợ target: `FROM --platform=$BUILDPLATFORM golang...`, `ARG TARGETOS`, `ARG TARGETARCH` và `GOOS/GOARCH`.
- Sau đó tạo runtime image đúng platform và kiểm thử trên Linux AMD64.

**Quy trình sửa:**

1. Chuyển việc compile vào Dockerfile/CI với source đã kiểm soát.
2. Dùng `--platform linux/amd64` khi build để tạo variant cho production.
3. Kiểm tra `docker image inspect` sau `--load`, hoặc `imagetools inspect` sau `--push`.
4. Chạy thử trên môi trường AMD64 thật, đọc log và quan sát endpoint.
5. Nếu mở rộng production có node ARM64, thêm `linux/arm64` vào danh sách target và phát hành một image index đa nền tảng.

**Rút ra:** “Image đúng platform” gồm cả **metadata, base layers, binary và runtime dependencies**. Đổi tag hoặc manifest không thay thế được quy trình compile/test tương ứng.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Một image tag có manifest cho cả AMD64 và ARM64. Có phải registry chứa duy nhất một binary chạy trên cả hai kiến trúc không?

*Gợi ý:* Không. Image index có thể trỏ tới hai manifest/config/layers chứa hai binary khác nhau, mỗi binary phù hợp platform riêng.

**Câu 2.** Trên builder AMD64, đặt `--platform linux/arm64` có bắt buộc compiler phải chạy dưới QEMU không?

*Gợi ý:* Không. Với cross-compilation và `FROM --platform=$BUILDPLATFORM`, compiler có thể chạy native AMD64 và xuất binary ARM64.

**Câu 3.** Biến `TARGETARCH` được dùng trong `RUN` nhưng luôn rỗng. Bạn kiểm tra gì?

*Gợi ý:* Các biến platform tự động ở global scope phải được khai báo lại bằng `ARG TARGETARCH` trong build stage.

**Câu 4.** Vì sao không nên hardcode `FROM --platform=linux/amd64` trong stage runtime dùng để build cho cả AMD64/ARM64?

*Gợi ý:* Nó cố định stage theo AMD64, gây sai mục tiêu build đa nền tảng; nên để stage runtime dùng target từ lệnh `--platform`.

**Câu 5.** Bạn dùng `--platform linux/arm64` nhưng `COPY bin/app` là binary AMD64. Image có tự chạy trên ARM64 không?

*Gợi ý:* Không. `--platform` không biên dịch lại file có sẵn; phải tạo binary đúng kiến trúc và kiểm tra.

**Câu 6.** Buildx tạo hai platform thành công nhưng `docker image ls` không thấy tag local. Có chắc build lỗi không?

*Gợi ý:* Chưa. Builder `docker-container` có thể chỉ giữ cache nếu không chọn exporter. Multi-platform thường push registry hoặc xuất OCI archive.

**Câu 7.** Tại sao `docker buildx imagetools inspect` phù hợp hơn `docker image inspect` để xác minh image index đã push?

*Gợi ý:* `imagetools` truy vấn registry và cho biết manifest/platform của image index; `image inspect` chỉ xem dữ liệu image local của daemon.

**Câu 8.** Có platform ARM64 trong image index có đủ để kết luận dịch vụ sẽ chạy trên production ARM64 không?

*Gợi ý:* Không. Cần kiểm tra binary/ABI/dependencies và thực hiện smoke/integration test trên node đích.

**Câu 9.** `linux/arm/v7` có đồng nghĩa `linux/arm64` không?

*Gợi ý:* Không. Một bên là ARM 32-bit variant v7, một bên là ARM 64-bit; toolchain, binary và base image có thể khác.

**Câu 10.** Khi một image index có thêm descriptor `unknown/unknown`, đó có chắc chắn là variant không hỗ trợ không?

*Gợi ý:* Không. Đó có thể là artifact attestation/SBOM; cần xem media type/annotation và danh sách platform runnable thực tế.

## 18. Checklist trước khi phát hành đa nền tảng

- [ ] Xác định OS/CPU/variant của các môi trường triển khai, không suy đoán từ laptop của developer.
- [ ] Registry/base image có biến thể tương ứng cho tất cả target cần hỗ trợ.
- [ ] Dockerfile không hardcode platform trong stage runtime dùng chung, trừ khi có lý do rõ ràng.
- [ ] Các biến `BUILDPLATFORM` và `TARGETPLATFORM` được phân biệt; `ARG` được khai báo đúng scope.
- [ ] Toolchain cross-compile dùng đúng `TARGETOS`/`TARGETARCH`; CGO/native dependencies đã được đánh giá.
- [ ] Builder có native workers, emulation hoặc cross-compilation phù hợp với từng bước build.
- [ ] Chọn `--load` cho kiểm tra single-platform local, `--push` cho registry multi-platform, hoặc exporter OCI khi cần archive.
- [ ] Đã xác minh image index và từng runnable manifest ở registry sau push.
- [ ] Đã kiểm tra tag/digest, SBOM, provenance/chữ ký và quét bảo mật theo từng platform nếu yêu cầu.
- [ ] Đã chạy smoke test trên ít nhất một node đại diện của mỗi platform đích.
- [ ] Cache CI, secret và quyền registry được quản lý độc lập với image phát hành.
- [ ] Có kế hoạch cập nhật/rollback cho từng biến thể và không chỉ dựa trên một tag có thể di chuyển.

## 19. Tổng kết

`docker buildx build --platform` xác định **nền tảng đích của image kết quả**, từ một biến thể như `linux/amd64` đến danh sách như `linux/amd64,linux/arm64`. Để làm đúng, cần có base image phù hợp, một cách chạy hoặc cross-compile các bước build, và exporter đưa kết quả đến đúng nơi.

Hãy ghi nhớ: **build platform không luôn là target platform**, **image index không phải một binary phổ quát**, và **platform metadata không tự chứng minh mọi file thực thi bên trong image đúng kiến trúc**. Luồng vận hành đáng tin cậy là **xác định target → kiểm tra builder/base image → build → xuất image → kiểm tra index/manifest → test runtime trên platform đích**. Đây là nền tảng để mở rộng Dockerfile, BuildKit và Compose sang hạ tầng đa kiến trúc mà vẫn giữ tính tái lập và bảo mật chuỗi cung ứng.

## Tài liệu tham khảo chính thức

- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): ba chiến lược emulation, nhiều node và cross-compilation.
- [Docker Docs — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, `--load`, `--push` và output exporters.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM --platform`, biến platform tự động và scope của `ARG`.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS` và `TARGETARCH`.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): driver Docker/Buildx và cách load image.
- [Docker Docs — Build exporters](https://docs.docker.com/build/exporters/): xuất image local, registry và OCI archive.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xem manifest/index tại registry.
- [Docker Docs — Compose build specification](https://docs.docker.com/reference/compose-file/build/): `build.platforms`.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `platform` của service khi chạy.
- [Docker Docs — FROM platform build check](https://docs.docker.com/reference/build-checks/from-platform-flag-const-disallowed/): lý do tránh cố định platform runtime bằng giá trị hằng.
