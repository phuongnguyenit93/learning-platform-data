# Dùng BUILDPLATFORM, TARGETPLATFORM và các tham số kiến trúc

Bạn phát triển ứng dụng trên laptop ARM64 nhưng cần phát hành Docker image chạy trên máy chủ AMD64. Bạn dùng `docker buildx build --platform linux/amd64`, bản dựng báo thành công, nhưng khi chạy image lại nhận lỗi `exec format error`. Một khả năng là **base image đã được chọn cho AMD64 nhưng binary bạn chép vào image vẫn được biên dịch cho ARM64**. Một khả năng khác là bản dựng phải chạy chương trình AMD64 ngay trên host ARM64 nhưng môi trường build không hỗ trợ giả lập tương ứng.

Để giải quyết đúng, cần phân biệt **nền tảng của builder**, **nền tảng của image đích** và **kiến trúc thực tế của chương trình bên trong image**. BuildKit cung cấp các tham số dựng sẵn như `BUILDPLATFORM`, `TARGETPLATFORM`, `BUILDOS`, `BUILDARCH`, `TARGETOS`, `TARGETARCH` và `TARGETVARIANT` để Dockerfile nhận biết từng yếu tố.

Bài thuộc chương **Đa nền tảng** của module Docker, kết nối Dockerfile, BuildKit/Buildx, multi-stage build, lựa chọn image, cache và kiểm tra hiện vật khi phát hành ứng dụng cho nhiều kiến trúc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt nền tảng **nơi lệnh build được thực thi** và nền tảng **image được yêu cầu tạo ra**.
2. Giải thích và sử dụng đúng các ARG tự động `BUILDPLATFORM`, `TARGETPLATFORM` và các biến OS/architecture/variant.
3. Biết vì sao `FROM --platform=$BUILDPLATFORM` thích hợp cho stage biên dịch chéo và vì sao `ARG TARGETARCH` phải được khai báo **bên trong stage** trước khi tham chiếu từ `RUN`.
4. Viết Dockerfile nhiều stage có thể build binary Go cho `linux/amd64` và `linux/arm64` khi toolchain hỗ trợ.
5. Thực hành kiểm tra giá trị tham số kiến trúc và xác minh image sau build bằng Buildx, inspect và manifest.
6. Chẩn đoán lỗi sai kiến trúc, thiếu giả lập QEMU/binfmt, sai base image, sai kiến trúc thư viện, cache hoặc lỗi khi `--load`/`--push`.
7. Thiết kế quy trình build đa nền tảng có kiểm chứng và bảo mật nguồn gốc hiện vật.

## 1. “Nền tảng” trong Docker gồm những gì?

Trong ngữ cảnh Docker image, platform thường có dạng:

```text
os/architecture[/variant]
```

Ví dụ:

| Platform | Ý nghĩa | Môi trường thường gặp |
| --- | --- | --- |
| `linux/amd64` | Linux chạy trên kiến trúc x86-64 | Server x86-64, nhiều runner CI |
| `linux/arm64` | Linux chạy trên kiến trúc ARM 64-bit | Server ARM64, laptop Apple Silicon chạy Linux VM |
| `linux/arm/v7` | Linux ARM 32-bit với biến thể v7 | Một số thiết bị nhúng |
| `windows/amd64` | Image Windows cho x86-64 | Máy chủ/host Windows tương thích |

**OS, kiến trúc và variant phải cùng phù hợp với chương trình.** Platform không chỉ là “mã CPU”; một image Windows không chạy trực tiếp như Linux container chỉ vì đều là AMD64. Các ràng buộc kernel, runtime, base image và khả năng hệ thống vẫn cần được đáp ứng.

Ở đây cần phân biệt ba thực thể:

- **Máy chạy Docker CLI:** nơi bạn gõ lệnh, có thể là laptop.
- **BuildKit worker/builder:** nơi các bước `RUN` trong Dockerfile thực sự được thực thi; có thể trên máy khác hoặc trong builder container/cluster.
- **Image đích:** image sẽ chạy trên hệ thống dự kiến triển khai, được lựa chọn bằng `--platform` và các input build tương ứng.

Với remote builder, kiến trúc laptop **không quyết định** `BUILDPLATFORM` của worker từ xa.

```mermaid
flowchart TD
    CLI["Docker CLI trên laptop ARM64"] --> BX["Buildx điều khiển builder"]
    BX --> W["BuildKit worker: linux/amd64"]
    BX --> T["Target: linux/arm64"]
    W --> R["Stage build: toolchain chạy trên AMD64"]
    T --> A["Binary được tạo cho ARM64"]
    R --> A
    A --> F["Stage runtime ARM64"]
    F --> M["Image/manifest cho đích ARM64"]
```

Đây là mô hình **cross-compilation**: công cụ biên dịch chạy trên một nền tảng nhưng tạo mã máy cho nền tảng khác. Nó khác với **emulation**, nơi builder chạy một chương trình được biên dịch cho kiến trúc không phải native của worker.

## 2. Danh sách các ARG platform tự động của BuildKit

Khi BuildKit xử lý Dockerfile, một số build arguments tự động có sẵn trong **global scope**:

| Biến | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `BUILDPLATFORM` | `linux/amd64` | Platform của node/worker đang thực hiện build |
| `BUILDOS` | `linux` | Hệ điều hành của build platform |
| `BUILDARCH` | `amd64` | Kiến trúc CPU của build platform |
| `BUILDVARIANT` | Có thể rỗng | Variant của build platform nếu có |
| `TARGETPLATFORM` | `linux/arm64` | Platform đích của kết quả build |
| `TARGETOS` | `linux` | Hệ điều hành đích |
| `TARGETARCH` | `arm64` | Kiến trúc CPU đích |
| `TARGETVARIANT` | Có thể rỗng hoặc `v7` | Variant của kiến trúc đích khi được xác định |

Các ví dụ là **giá trị minh họa**, không phải giá trị cố định cho mọi builder. Chúng được BuildKit xác định từ môi trường build và platform yêu cầu; không nên đoán chúng từ kiến trúc laptop.

### Vì sao có cả chuỗi đầy đủ và các thành phần riêng?

`BUILDPLATFORM` hoặc `TARGETPLATFORM` hữu ích khi chọn image/stage theo cú pháp platform đầy đủ. Các thành phần `TARGETOS`, `TARGETARCH`, `TARGETVARIANT` thuận tiện khi truyền tham số vào compiler hoặc script đóng gói.

Ví dụ Go thường cần:

```bash
GOOS=linux GOARCH=arm64 go build -o app ./cmd/app
```

Trong khi lệnh Buildx sẽ chọn cả image đích bằng:

```bash
docker buildx build --platform linux/arm64 ...
```

**Cảnh báo:** tên kiến trúc của Docker, compiler và package manager không luôn trùng nhau. Docker dùng `amd64` cho x86-64; một số công cụ gọi nó là `x86_64`. Debian có tên package architecture riêng; ARM có các quy tắc mapping theo variant. Với ngôn ngữ/toolchain khác Go, phải dùng mapping được tài liệu công cụ đó chấp nhận, không ghép tên theo cảm tính.

## 3. Phạm vi: tự động dùng trong `FROM` nhưng phải khai báo trong stage để dùng ở `RUN`

Đây là điểm quan trọng nhất về cú pháp.

Các platform ARG tự động được BuildKit đưa vào **global scope** của Dockerfile. Do đó, chúng có thể được tham chiếu trong chỉ dẫn `FROM` mà không cần viết một dòng `ARG` riêng trước đó:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS builder
```

Nhưng nếu muốn đọc giá trị trong lệnh `RUN` của stage, bạn cần **khai báo/tiêu thụ** ARG tương ứng **trong stage đó**:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS builder

ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

RUN printf 'build=%s target=%s os=%s arch=%s variant=%s\n' \
    "$BUILDPLATFORM" "$TARGETPLATFORM" "$TARGETOS" \
    "$TARGETARCH" "$TARGETVARIANT"
```

Nếu bỏ các dòng `ARG` trong stage, shell chạy `RUN` có thể nhìn thấy các biến là rỗng/chưa khai báo, dù `FROM --platform=$BUILDPLATFORM` vẫn hoạt động. Không suy diễn rằng “builder biết giá trị” nghĩa mọi tiến trình shell tự nhận được giá trị đó.

### ARG trước `FROM` khác ARG bên trong stage

Các `ARG` tự khai báo trước `FROM` cũng có global scope và có thể được sử dụng để lựa chọn image base:

```dockerfile
ARG GO_VERSION=1.24
FROM --platform=$BUILDPLATFORM golang:${GO_VERSION}-alpine AS build

ARG GO_VERSION
ARG TARGETOS
ARG TARGETARCH

RUN echo "Go version=$GO_VERSION target=$TARGETOS/$TARGETARCH"
```

`GO_VERSION` được khai báo lại sau `FROM` để bước `RUN` dùng được giá trị global. `TARGETOS` và `TARGETARCH` cũng phải được tiêu thụ trong stage để dùng trong `RUN`. Đừng lặp các giá trị mặc định ở nhiều vị trí nếu có thể gây mâu thuẫn.

### Stage độc lập không tự nhận mọi ARG từ stage trước

```dockerfile
FROM --platform=$BUILDPLATFORM alpine:3.21 AS build
ARG TARGETARCH
RUN echo "Build stage target=$TARGETARCH"

FROM alpine:3.21 AS runtime
ARG TARGETARCH
RUN echo "Runtime stage target=$TARGETARCH"
```

Stage `runtime` bắt đầu từ base image riêng nên khai báo lại `ARG TARGETARCH` nếu muốn dùng giá trị trong `RUN` của nó. Nếu một stage dùng `FROM build AS child`, stage con có thể kế thừa các ARG đã được tiêu thụ trong stage cha. Khi thay đổi cấu trúc multi-stage, hãy kiểm tra lại nơi biến có hiệu lực.

**ARG không phải ENV runtime.** Các giá trị `TARGETARCH`, `TARGETOS` dùng lúc build không tự trở thành biến môi trường trong container sau khi chạy. Chỉ đặt `ENV` nếu ứng dụng có nhu cầu thật và giá trị không nhạy cảm.

## 4. `BUILDPLATFORM` và `TARGETPLATFORM` khác nhau thế nào trong `FROM`?

Trong một multi-platform build, chỉ dẫn:

```dockerfile
FROM alpine:3.21
```

thường được giải quyết theo **target platform của stage**. Khi build với `--platform linux/amd64,linux/arm64`, builder có thể chọn các biến thể Alpine khác nhau cho từng target.

Bạn **không cần** viết:

```dockerfile
FROM --platform=$TARGETPLATFORM alpine:3.21
```

vì platform đích đã là lựa chọn mặc định cho `FROM` trong kịch bản này; cách viết tường minh thường dư thừa.

Ngược lại:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
```

yêu cầu stage compiler sử dụng image phù hợp **nền tảng của worker thực hiện build**. Mục đích là cho các lệnh `RUN go ...` hoạt động trên kiến trúc builder có thể thực thi trực tiếp, giảm nhu cầu chạy compiler qua emulation.

| Cách viết | Platform của stage | Khi nào phù hợp |
| --- | --- | --- |
| `FROM alpine:3.21` | Theo target được builder chọn mặc định | Runtime stage và các thao tác cần filesystem của nền tảng đích |
| `FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build` | Theo nền tảng build worker | Compiler stage thực hiện cross-compilation |
| `FROM --platform=linux/amd64 ...` | Luôn cố định AMD64 | Chỉ khi có lý do rất cụ thể; có thể phá khả năng đa nền tảng |
| `FROM --platform=$TARGETPLATFORM ...` | Theo target, thường dư thừa | Thường không cần khai báo |

**Điểm dễ mắc lỗi:** nếu bạn cố định `FROM --platform=linux/amd64` cho **stage runtime** rồi build nhiều platform, image có thể mang filesystem sai nền tảng, gây cảnh báo hoặc lỗi khi chạy. Chỉ khóa platform ở vị trí hiểu rõ mục tiêu, nhất là stage compiler.

## 5. Ba chiến lược để tạo image cho nhiều kiến trúc

Có ba cách triển khai phổ biến. Buildx có thể hỗ trợ tất cả nhưng yêu cầu cấu hình khác nhau.

### 5.1. Emulation bằng QEMU/binfmt

Builder AMD64 chạy các lệnh của image ARM64 nhờ cơ chế giả lập phù hợp. Với một Dockerfile sử dụng `FROM alpine:3.21` và `RUN apk ...` cho `linux/arm64` trên worker AMD64, hệ thống có thể phải chạy chương trình ARM64 bằng emulation.

**Ưu điểm:** dễ dùng cho nhiều Dockerfile không hỗ trợ cross-compilation, nếu môi trường đã cài sẵn emulation.

**Giới hạn:** không phải host/builder nào cũng có binfmt/QEMU; giả lập có thể chậm, tốn CPU, hoặc gặp vấn đề với syscall và workload nặng. Một số lỗi `exec format error` xảy ra vì runtime không có khả năng thực thi binary của target platform.

Không tự động cài binfmt vào Docker host/runner production chỉ để thử nghiệm khi chưa có quyền và chưa đánh giá ảnh hưởng hệ thống.

### 5.2. Nhiều node native trong một Buildx builder

Một builder instance có thể sử dụng nhiều node, chẳng hạn node `linux/amd64` và node `linux/arm64`. BuildKit phân phối công việc phù hợp với nền tảng mà node hỗ trợ.

**Ưu điểm:** mỗi nền tảng có thể chạy lệnh build bằng CPU native; thích hợp cho dự án nhiều thư viện native hoặc workload build lớn.

**Giới hạn:** phải quản lý endpoint, quyền truy cập, phiên bản BuildKit, kết nối registry, TLS/CA, cache, network và tài nguyên của từng node. Builder nhiều node **không tự đồng bộ mọi cache** hay bảo đảm code chạy giống nhau.

### 5.3. Cross-compilation

Compiler chạy native trên `BUILDPLATFORM` và tạo binary cho `TARGETOS`/`TARGETARCH`. Đây là mẫu rất phù hợp với Go hoặc Rust khi toolchain hỗ trợ đầy đủ.

**Ưu điểm:** tránh giả lập compiler và thường nhanh hơn emulation đối với tác vụ compile.

**Giới hạn:** toolchain, thư viện native và liên kết động phải thật sự hỗ trợ target. Ví dụ Go thuần với `CGO_ENABLED=0` thường thuận lợi, nhưng dự án có CGO hoặc C/C++ dependencies có thể cần cross-compiler và thư viện tương ứng target.

```mermaid
flowchart LR
    P["--platform linux/amd64,linux/arm64"] --> B["Buildx / BuildKit"]
    B --> C1["Target AMD64"]
    B --> C2["Target ARM64"]
    C1 --> G1["Compiler chạy trên BUILDPLATFORM"]
    C2 --> G2["Compiler chạy trên BUILDPLATFORM"]
    G1 --> X1["Binary cho amd64"]
    G2 --> X2["Binary cho arm64"]
    X1 --> R1["Runtime image amd64"]
    X2 --> R2["Runtime image arm64"]
    R1 --> M["Image index / manifest đa nền tảng"]
    R2 --> M
```

Đây là đồ thị khái niệm cho chiến lược cross-compilation, không có nghĩa BuildKit luôn phải chạy hai compiler process trên cùng một node. Builder có thể tối ưu hoặc phân phối công việc theo cấu hình thực tế.

## 6. Bài thực hành tự chứa: in ra các giá trị platform thật

Thí nghiệm dưới đây chỉ cần một Dockerfile, không cần source code. Mục đích là **quan sát các tham số tự động** và phân biệt build platform/target platform. Cần Docker Engine, Buildx/BuildKit và quyền tải `alpine:3.21` nếu image chưa có.

Tạo thư mục lab với file `Dockerfile` sau:

```dockerfile
# syntax=docker/dockerfile:1

# Bước tạo dữ liệu chạy theo nền tảng worker.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS metadata
ARG BUILDPLATFORM
ARG BUILDOS
ARG BUILDARCH
ARG BUILDVARIANT
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

RUN mkdir -p /out \
    && printf 'build=%s\nbuild_os=%s\nbuild_arch=%s\nbuild_variant=%s\n' \
         "$BUILDPLATFORM" "$BUILDOS" "$BUILDARCH" "$BUILDVARIANT" \
         > /out/platform.txt \
    && printf 'target=%s\ntarget_os=%s\ntarget_arch=%s\ntarget_variant=%s\n' \
         "$TARGETPLATFORM" "$TARGETOS" "$TARGETARCH" "$TARGETVARIANT" \
         >> /out/platform.txt

# Runtime stage dùng base image theo target platform mặc định.
FROM alpine:3.21 AS runtime
COPY --from=metadata /out/platform.txt /platform.txt
CMD ["cat", "/platform.txt"]
```

**Tại sao stage metadata dùng `BUILDPLATFORM`?** `RUN` chỉ cần chạy shell, `printf` và tạo tệp text. Nó có thể thực thi trên nền tảng native của worker và tạo nội dung tùy thuộc target args. Runtime stage lấy base image tương ứng target; việc copy một tệp text không cần chạy mã máy của target trong build stage.

### 6.1. Kiểm tra builder

```bash
docker context show
docker buildx version
docker buildx ls
```

Xem driver, endpoint, trạng thái và nền tảng được báo hỗ trợ. Nếu builder bạn chọn là `docker-container`, nó có thể cần bootstrap trước khi dùng. Không cần tạo builder mới nếu builder hiện có đã đáp ứng thí nghiệm.

### 6.2. Build mặc định cho một nền tảng và chạy

```bash
docker buildx build --progress=plain \
  --load -t platform-lab:native .

docker run --rm platform-lab:native
```

Ví dụ kết quả trên một worker AMD64 và target AMD64:

```text
build=linux/amd64
build_os=linux
build_arch=amd64
build_variant=
target=linux/amd64
target_os=linux
target_arch=amd64
target_variant=
```

Giá trị thực tế phụ thuộc builder. Đặc biệt, trên laptop ARM64 dùng remote builder AMD64, `build_arch` có thể là `amd64` chứ không phải `arm64` của laptop.

Khi chạy `docker run`, image phải tương thích với Docker daemon đang chạy container. Với lệnh build mặc định cùng môi trường local, platform thường phù hợp; nếu builder remote có lựa chọn khác, cần kiểm tra.

### 6.3. Build riêng AMD64 hoặc ARM64

Ví dụ:

```bash
docker buildx build --platform linux/amd64 \
  --progress=plain --load -t platform-lab:amd64 .
```

Hoặc:

```bash
docker buildx build --platform linux/arm64 \
  --progress=plain --load -t platform-lab:arm64 .
```

Sau khi build và load thành công, kiểm tra metadata:

```bash
docker image inspect platform-lab:amd64 \
  --format 'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}'
```

**Không bắt buộc chạy cả hai image trên một host.** Một host AMD64 không thể mặc nhiên chạy ARM64 image nếu không có emulation/nền tảng tương thích, dù bạn đã build và load được image đó. Nếu muốn chạy image target khác host, phải có runtime hỗ trợ phù hợp hoặc chạy kiểm thử trên host native tương ứng.

Dùng hai tag khác nhau ở ví dụ để tránh việc load biến thể sau ghi đè tham chiếu tag của biến thể trước trong image store chỉ hỗ trợ một platform cho mỗi tag.

### 6.4. Quan sát sự khác nhau giữa build platform và target platform

Nếu bạn đang ở worker AMD64 và tạo image `linux/arm64`, nội dung `/platform.txt` được tạo ở stage metadata có thể cho thấy:

```text
build=linux/amd64
...
target=linux/arm64
target_os=linux
target_arch=arm64
```

Bạn đã **thực hiện phần việc sinh metadata ở AMD64** nhưng **đóng gói runtime base cho ARM64**. Điều đó chứng minh cross-platform build không yêu cầu mọi `RUN` trong mọi stage đều chạy chương trình thuộc nền tảng đích.

Lưu ý rằng thành công của bài lab **không chứng minh một dự án có native dependency đã được cross-compile đúng**. File text không có yêu cầu kiến trúc CPU; một binary có yêu cầu.

### 6.5. Dọn dữ liệu lab

Sau khi hoàn tất và chắc chắn không có container đang dùng các image thử nghiệm:

```bash
docker image rm \
  platform-lab:native \
  platform-lab:amd64 \
  platform-lab:arm64
```

Bỏ những tag bạn chưa tạo hoặc đã xóa. Không dùng các lệnh prune toàn cục chỉ để hoàn thành bài lab; có thể ảnh hưởng image/cache mà dự án khác đang dùng.

## 7. Ví dụ thực tế: cross-compile ứng dụng Go bằng TARGETOS và TARGETARCH

Giả sử một dự án Go có `go.mod`, `go.sum` và mã ứng dụng tại `./cmd/server`. Dockerfile multi-stage có thể viết:

```dockerfile
# syntax=docker/dockerfile:1

# Công cụ biên dịch chạy trên platform của BuildKit worker.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .

# Cần khai báo trong stage để RUN thấy các giá trị này.
ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

# Runtime image tự chọn biến thể theo target platform.
FROM alpine:3.21 AS runtime
COPY --from=build --chmod=0555 /out/server /usr/local/bin/server

USER 65532:65532
ENTRYPOINT ["/usr/local/bin/server"]
```

### Phân tích từng bước

- `FROM --platform=$BUILDPLATFORM golang...`: lấy image chứa Go toolchain chạy native trên worker, ví dụ compiler AMD64 nếu builder là AMD64.
- `ARG TARGETOS` và `ARG TARGETARCH`: cho phép lệnh `RUN` sử dụng mục tiêu mà BuildKit đã xác định từ `--platform`.
- `GOOS=$TARGETOS GOARCH=$TARGETARCH`: yêu cầu Go compiler tạo binary cho target.
- `CGO_ENABLED=0`: giúp giảm phụ thuộc native trong nhiều dự án Go thuần, **không bảo đảm tương thích cho mọi ứng dụng**; phần sử dụng CGO/C thường cần toolchain và thư viện target riêng.
- `COPY --from=build`: chỉ chuyển binary được biên dịch sang image runtime, không mang toàn bộ toolchain hoặc mã nguồn.
- `FROM alpine:3.21` không khóa AMD64/ARM64, nên builder có thể chọn filesystem base tương ứng từng target.
- `USER 65532:65532` giảm quyền chạy; ứng dụng vẫn phải được cấp quyền phù hợp với các file/volume cần dùng.

Nếu ứng dụng cần HTTPS, CA certificates, timezone data hoặc thư viện động, runtime stage phải có các thành phần phù hợp. **Không mặc định một image Alpine tối giản đã chứa đủ tất cả dependency**. Nếu thêm `RUN apk add ...` trong stage runtime của target khác worker, thao tác đó có thể yêu cầu emulation hoặc node native target; một cách khác là chuẩn bị dependencies theo chiến lược phù hợp trước khi đưa sang runtime.

### Build cho một nền tảng local

```bash
docker buildx build \
  --platform linux/amd64 \
  --load -t example-go-service:amd64 .
```

Ví dụ chỉ chạy được khi cấu trúc dự án Go đúng như giả định, builder có thể build và output local được hỗ trợ.

### Build đa nền tảng và phát hành qua registry

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/server:1.0.0 \
  --push .
```

Đây là cú pháp minh họa; registry phải có thật, có quyền đăng nhập/push và builder phải hỗ trợ các target. Buildx có thể tạo image cho hai kiến trúc và publish một **image index/manifest list** trỏ đến từng biến thể. Host triển khai sau đó kéo biến thể phù hợp.

**Quan trọng:** `--platform` không tự thực hiện cross-compilation mã Go. Nếu bạn bỏ `GOOS`/`GOARCH` và compiler vẫn tạo binary cho build platform, image đích có thể chứa binary sai kiến trúc. Cũng cần xét dependency CGO, assembly, binary tải sẵn và scripts đang sử dụng.

## 8. TARGETVARIANT và những kiến trúc cần xử lý đặc biệt

`TARGETARCH` thường đủ cho `amd64` và `arm64` trong nhiều dự án Go. Nhưng một số hệ sinh thái cần thông tin cụ thể hơn.

Ví dụ khi build target:

```bash
docker buildx build --platform linux/arm/v7 ...
```

BuildKit có thể cung cấp:

```text
TARGETOS=linux
TARGETARCH=arm
TARGETVARIANT=v7
```

Trong Go, biến `GOARM` có thể cần được đặt dựa trên biến thể ARM32. Tuy nhiên, **không nên gán máy móc chuỗi `v7` cho `GOARM`** vì Go có định dạng và hỗ trợ riêng. Cần chuyển đổi theo quy tắc toolchain, chẳng hạn trích phần số thích hợp sau khi xác minh target hỗ trợ.

Tương tự:

- Các compiler C/C++ có thể đòi triplet như `aarch64-linux-gnu` hoặc `x86_64-linux-gnu`.
- Một package manager có thể dùng tên kiến trúc khác Docker.
- Binary tải từ nguồn ngoài có thể đặt tên file theo `x86_64`, `aarch64`, `armv7` chứ không phải `amd64`/`arm64`/`arm/v7`.

**Mục tiêu đúng** là có một hàm/bảng mapping tường minh từ Docker platform sang target mà compiler và package manager chấp nhận, đồng thời test binary tạo ra trên nền tảng tương ứng.

### Ví dụ logic chọn artifact tải sẵn

```sh
case "$TARGETARCH" in
  amd64) artifact_arch="x86_64" ;;
  arm64) artifact_arch="aarch64" ;;
  *) echo "Unsupported TARGETARCH=$TARGETARCH" >&2; exit 1 ;;
esac

echo "Selected artifact architecture: $artifact_arch"
```

Đây là **mẫu mapping**, không tự xác minh URL download hay chữ ký artifact. Khi dùng với một sản phẩm cụ thể, phải kiểm tra tên platform thực tế, checksum, phiên bản và nguồn phát hành.

## 9. `--platform` ở lệnh build, trong Dockerfile và khi chạy khác nhau

Ba vị trí này có ý nghĩa khác nhau:

| Vị trí | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Buildx CLI** | `docker buildx build --platform linux/arm64` | Yêu cầu builder tạo kết quả image cho ARM64 |
| **Dockerfile stage** | `FROM --platform=$BUILDPLATFORM ...` | Chọn image platform cho riêng stage; thường dùng cho compiler |
| **Runtime Docker CLI** | `docker run --platform linux/arm64 IMAGE` | Yêu cầu Docker chọn/chạy biến thể ARM64, **không tự cài giả lập** |
| **Compose build** | `build.platforms: [linux/amd64, linux/arm64]` | Yêu cầu các platform build khi cấu hình Compose hỗ trợ |
| **Compose runtime** | `platform: linux/arm64` | Chọn platform cho container service, không tự sửa binary bên trong image |

Ví dụ Compose minh họa:

```yaml
services:
  api:
    image: registry.example.com/team/server:1.0.0
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
```

Khi sử dụng Compose thực tế, cần xét phiên bản Compose, builder được chọn, cơ chế export/push, quyền registry và quy tắc kết hợp `build.platforms` với `platform`. **Không suy ra rằng `docker compose up --build` trên laptop một nền tảng sẽ tự triển khai hai phiên bản container đồng thời.** Build đa nền tảng tạo nhiều biến thể của một image; chạy service vẫn chọn biến thể thích hợp.

Một cấu hình runtime cố định `platform: linux/amd64` có thể không phù hợp trên host ARM64 nếu không có hỗ trợ emulation.

## 10. Kết quả image đa nền tảng được lưu và phân phối thế nào?

Khi chạy:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/server:1.0.0 --push .
```

Kết quả thường là một **OCI image index hoặc Docker manifest list** chứa các mục cho từng nền tảng, mỗi mục trỏ đến manifest và layer tương ứng.

```mermaid
flowchart TD
    T["Tag: team/server:1.0.0"] --> I["Image index / manifest list"]
    I --> A["linux/amd64 manifest"]
    I --> B["linux/arm64 manifest"]
    A --> LA["Config + layers AMD64"]
    B --> LB["Config + layers ARM64"]
    H1["Host AMD64"] -->|"docker pull"| A
    H2["Host ARM64"] -->|"docker pull"| B
```

**Một tag không có nghĩa tất cả host nhận cùng một binary.** Đối tượng index trỏ đến các image thích hợp cho từng platform, và registry/client lựa chọn biến thể dựa trên yêu cầu khi pull.

### Kiểm tra image index đã push

```bash
docker buildx imagetools inspect registry.example.com/team/server:1.0.0
```

Công cụ này xem metadata manifest ở registry nếu có quyền truy cập. Cần xác nhận index chứa đúng `linux/amd64`, `linux/arm64` và các digest tương ứng. Kết quả có thể còn chứa các manifest phụ trợ như attestation tùy quy trình build.

### `--load` không phải lựa chọn mặc định cho mọi multi-platform build

`--load` yêu cầu xuất image vào image store của Docker Engine. Với image store truyền thống, việc load **một image index nhiều platform** có thể không được hỗ trợ; hỗ trợ còn phụ thuộc driver/image store và phiên bản Docker. Bài lab thường dùng `--load` cho **một platform** để `docker run` dễ kiểm chứng.

Với phát hành nhiều platform, `--push` đến registry phù hợp thường là lựa chọn rõ ràng. Image store hỗ trợ containerd có thể có năng lực lưu image index tốt hơn, nhưng không nên giả định mọi môi trường có cùng cấu hình.

### `docker image inspect` và `imagetools inspect` khác nhau

- `docker image inspect IMAGE` hỏi image metadata trong image store của daemon hiện tại, theo các platform đã có sẵn.
- `docker buildx imagetools inspect IMAGE` xem manifest/index ở registry của một tham chiếu có thể truy cập.
- `docker image ls` chỉ cho biết những image/tag local đã có; không xác nhận image đa nền tảng đã push đủ các variant.

Trong CI, việc “build thành công” phải đi kèm **kiểm tra output thực sự ở đích phát hành**.

## 11. Cache, builder instance và lựa chọn platform

Buildx dùng một **builder instance** gồm một hoặc nhiều BuildKit node. Hai bản dựng giống Dockerfile nhưng khác target platform có thể có kết quả cache khác nhau vì các thao tác phụ thuộc OS/architecture.

Ví dụ:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
RUN echo "$TARGETOS/$TARGETARCH"
```

Nếu target đổi từ `linux/amd64` sang `linux/arm64`, giá trị `TARGETARCH` được dùng trong `RUN` đổi; kết quả tương ứng cần được tính cho platform mới, dù compiler stage vẫn chạy native trên builder.

Nhưng BuildKit có thể chia sẻ cache của những bước **thật sự độc lập với target**. Ví dụ tải một tập source code và một số metadata chung có thể tái sử dụng, trong khi compile binary phải tạo kết quả khác nhau cho từng target.

**Không nên giả định:**

- Tất cả cache của AMD64 và ARM64 luôn tách biệt hoàn toàn.
- Tất cả thao tác dùng `--platform` khác nhau đều có thể dùng chung cache.
- Chỉ đổi `TARGETARCH` bằng `--build-arg` tương đương build đúng platform.
- Một builder CI mới có đầy đủ cache của laptop.

Cách làm đúng là dùng `--platform` để chỉ định target, quan sát `docker buildx build --progress=plain` và cấu hình `--cache-to`/`--cache-from` khi cần chia sẻ cache giữa runner.

### Tại sao không nên tự truyền TARGETARCH để “giả lập” nền tảng?

`TARGETARCH` là một ARG **tự động** mà BuildKit gắn với target platform. Nếu cố ý ghi đè hoặc dựng một giá trị không khớp với `--platform`, bạn có thể tạo binary mang kiến trúc không phù hợp với image config/layer runtime. Để chọn target, sử dụng **`--platform`**; để biên dịch, dùng giá trị `TARGETOS`/`TARGETARCH` được tiêu thụ trong stage.

## 12. Điều kiện để cross-compilation thực sự hoạt động

Chỉ có `ARG TARGETARCH` và `--platform` **chưa đủ**. Mỗi dự án cần đánh giá:

**Compiler và toolchain.** Ngôn ngữ phải hỗ trợ cross-compile theo target tương ứng. Go thuần thường thuận lợi; C/C++/Rust với dependency native có thể cần target toolchain, linker và package repository riêng.

**Các bước `RUN` trong target stage.** Khi stage sử dụng `FROM` mặc định theo target ARM64 và thực hiện `RUN` trên builder AMD64, có thể cần QEMU/binfmt hoặc node ARM64 native. Nếu không có, có thể nhận `exec format error` trước cả khi ứng dụng được đóng gói.

**Thư viện và dynamic loader.** Một binary cross-compiled có thể yêu cầu `libc`, OpenSSL hoặc shared library phù hợp target. Không nên lấy thư viện AMD64 từ build stage rồi copy vào runtime ARM64.

**Dữ liệu cấu hình runtime.** CA certificates, timezone, config, file permissions, user/group ID và entrypoint phải đáp ứng yêu cầu ứng dụng. Một image nhỏ nhưng thiếu dependency vẫn là image không chạy được.

**Kiểm thử trên target.** Khi có thể, chạy smoke test cho từng platform thực tế hoặc trên môi trường emulation phù hợp. Build thành công không chứng minh mọi syscall, dependency và hiệu năng trên target đều đúng.

### Kiểm tra binary trong artifact

Tùy base image và hệ thống build, công cụ như `file`, `readelf` hoặc `objdump` có thể cho biết kiến trúc binary và interpreter cần thiết. Những công cụ này không có sẵn trong mọi image tối giản; có thể kiểm tra ở build stage hoặc một container debug đáng tin cậy, tránh cài toàn bộ toolchain vào runtime chỉ để kiểm tra.

Với Go, `go version -m /path/to/binary` có thể cung cấp thông tin build của Go binary khi định dạng hỗ trợ. Vẫn nên kết hợp kiểm thử chạy thật trên platform mục tiêu.

## 13. Chẩn đoán lỗi liên quan BUILDPLATFORM và TARGETPLATFORM

```mermaid
flowchart TD
    A["Build/cài đặt/chạy image lỗi theo kiến trúc"] --> B["Kiểm tra docker buildx ls và --platform"]
    B --> C{"Lỗi xảy ra ở đâu?"}
    C -->|"RUN trong Dockerfile"| D["Xem platform của stage thực thi RUN"]
    C -->|"Copy/binary runtime"| E["Kiểm tra GOOS/GOARCH và binary architecture"]
    C -->|"Pull base / manifest"| F["Kiểm tra registry và biến thể image có tồn tại"]
    D --> G{"Stage target chạy trên worker khác arch?"}
    G -->|"Có"| H["QEMU/binfmt, node native hoặc cross-compile"]
    G -->|"Không"| I["Xem lệnh và dependencies ở stage"]
    E --> J["Kiểm tra dynamic loader, kiến trúc và thư viện"]
    F --> K["Chọn base/version có platform phù hợp"]
    H --> L["Build lại rồi test trên target"]
    I --> L
    J --> L
    K --> L
```

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `RUN echo "$TARGETARCH"` in trống | Chưa khai báo `ARG TARGETARCH` trong stage | Thêm `ARG TARGETARCH` trước `RUN` |
| `FROM --platform=$BUILDPLATFORM` thành công nhưng runtime sai kiến trúc | Binary được build cho kiến trúc worker, không phải target | Xem compiler flags và cấu hình binary |
| `exec format error` trong `RUN` | Worker đang chạy binary của target arch không được hỗ trợ | Xem `FROM` của stage, binfmt/QEMU, native nodes |
| `exec format error` khi `docker run` | Image/binary không hợp CPU hoặc chưa có emulation runtime | So sánh `image inspect`, host arch, binary type |
| `no match for platform in manifest` | Base image/tag không cung cấp biến thể target | Kiểm tra manifest của base và platform yêu cầu |
| `no such file or directory` dù binary tồn tại | Thiếu loader/interpreter hoặc sai shebang, không chỉ sai đường dẫn | Kiểm tra linking, base runtime và filesystem |
| `TARGETVARIANT` rỗng dù đã chọn ARM64 | Nhiều platform không cung cấp variant hiển thị riêng | Xem target platform, quy tắc của compiler |
| Image AMD64 chạy được, ARM64 lỗi dependency | Gói native, thư viện/asset theo kiến trúc chưa tương thích | Kiểm tra dependency target và test trên ARM64 |
| `--load` multi-platform thất bại | Image store/exporter hiện tại không hỗ trợ index nhiều platform | Dùng registry `--push` hoặc build/load một target |
| `docker image ls` không thấy image sau Buildx | Driver riêng không tự load output | Dùng `--load`/`--push` và kiểm tra builder/context |
| CI kết quả khác laptop | Builder node, platform mặc định, cache, Docker context khác | Ghi rõ `--platform`, builder và provenance |
| Build chậm bất thường cho ARM64 trên AMD64 | Compiler/chạy tool qua QEMU emulation | Dùng `FROM --platform=$BUILDPLATFORM` khi cross-compile, hoặc node native |

### Bộ lệnh kiểm tra ngắn

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect

# Kiểm tra image đã load vào daemon hiện tại.
docker image inspect IMAGE \
  --format 'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}'

# Kiểm tra các nền tảng được publish ở registry.
docker buildx imagetools inspect REGISTRY/REPOSITORY:TAG
```

Thay `IMAGE` và `REGISTRY/REPOSITORY:TAG` bằng tham chiếu thật. Không giả định chỉ một lệnh `inspect` đủ chứng minh binary runtime và metadata manifest phù hợp nhau: phải đối chiếu kết quả build, stage, dependency và kiểm thử.

## 14. Bảo mật và khả năng tái lập khi build đa nền tảng

Một image đa nền tảng là **một tập biến thể**. Cả các biến thể và các thành phần dùng chung phải được kiểm soát.

- **Khóa nguồn base image và dependencies:** tag có thể được gán lại. Khi cần phát hành có thể truy vết, ghi lại digest của image index và các manifest nền tảng, đồng thời thực hiện quy trình cập nhật bảo mật có chủ đích.
- **Không tải artifact theo kiến trúc mà bỏ qua xác minh:** mỗi URL binary của AMD64/ARM64 phải có version/checksum/signature tương ứng và nguồn đáng tin cậy.
- **Không đưa secret vào `ARG`/`ENV`:** dùng BuildKit `RUN --mount=type=secret` và quyền CI phù hợp; không in secret vào log hoặc ghi vào layer.
- **Tách build stage và runtime stage:** chỉ copy binary/artifact cần thiết bằng `COPY --from`, chọn user không đặc quyền và quản lý CA/library thích hợp.
- **Kiểm thử từng platform:** quét lỗ hổng cho từng biến thể vì package và binary có thể khác, đồng thời chạy smoke/integration test theo mức độ rủi ro.
- **Theo dõi provenance/SBOM:** thu thập bằng cơ chế của tổ chức và builder; kiểm tra tính đầy đủ sau khi push index chứ không chỉ quan sát một image local.
- **Giới hạn quyền builder và cache:** remote builder có thể truy cập source, credential và registry; quyền truy cập endpoint/cache phải được kiểm soát.

**Đừng dùng “cùng một tag” để mặc định mọi nền tảng có đúng cùng dependency.** Các base image cho AMD64 và ARM64 có thể khác thành phần/cách biên dịch dù cùng tên tag. Cần kiểm tra độc lập ở nơi phù hợp.

## 15. Câu hỏi và bài tập thực hành

**Bài 1 – Build vs target.** Một CI worker chạy `linux/amd64` nhưng build với `--platform linux/arm64`. Dự đoán `BUILDPLATFORM`, `TARGETPLATFORM`, `BUILDARCH` và `TARGETARCH`. Vì sao chúng không giống nhau?

**Bài 2 – Phạm vi ARG.** Cho Dockerfile:

```dockerfile
FROM --platform=$BUILDPLATFORM alpine:3.21
RUN echo "$TARGETARCH"
```

Tại sao có thể in giá trị trống? Sửa Dockerfile và giải thích tại sao `FROM` vẫn dùng được `BUILDPLATFORM`.

**Bài 3 – Cross-compilation.** Vì sao `FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build` có thể giúp tránh chạy Go compiler qua QEMU? Cần thêm biến/flags nào khi muốn tạo binary ARM64 từ builder AMD64?

**Bài 4 – Runtime base.** Một nhóm cố định `FROM --platform=linux/amd64 alpine:3.21 AS runtime` trong image dự kiến phát hành cả AMD64 và ARM64. Rủi ro là gì? Hãy đề xuất sửa.

**Bài 5 – ARM32 variant.** Khi `TARGETPLATFORM=linux/arm/v7`, giá trị `TARGETARCH` và `TARGETVARIANT` thường là gì? Vì sao một compiler có thể cần mapping thêm?

**Bài 6 – Output.** Buildx tạo đủ AMD64 và ARM64 nhưng `--load` báo lỗi. Điều đó có chứng minh Dockerfile sai không? Nên xuất multi-platform image bằng cách nào và kiểm tra sau phát hành ra sao?

**Bài 7 – Sai binary.** Pipeline đặt `--platform linux/arm64` nhưng copy binary đã compile trên AMD64 ở bước ngoài Dockerfile. Container ARM64 bị `exec format error`. Hãy nêu phương án khắc phục và cách kiểm chứng.

**Bài 8 – Cache.** Vì sao các thao tác download source có thể dùng chung cache nhưng bước compile Go cho AMD64 và ARM64 lại tạo kết quả khác? `--build-arg TARGETARCH=arm64` có thay thế đúng `--platform linux/arm64` không?

### Đáp án định hướng

1. Thường `BUILDPLATFORM=linux/amd64`, `TARGETPLATFORM=linux/arm64`, `BUILDARCH=amd64`, `TARGETARCH=arm64`. Worker và image đích là hai đối tượng khác nhau.
2. Platform ARG tự động nằm trong global scope; cần `ARG TARGETARCH` bên trong stage trước `RUN`. `FROM` có quyền tham chiếu global `BUILDPLATFORM`.
3. Compiler chạy native trên AMD64; khai báo `ARG TARGETOS`/`ARG TARGETARCH` và chạy `GOOS=$TARGETOS GOARCH=$TARGETARCH` khi toolchain hỗ trợ, cân nhắc `CGO_ENABLED=0` cho dự án phù hợp.
4. Runtime bị khóa sai biến thể, có thể sinh image không nhất quán. Dùng `FROM alpine:3.21 AS runtime` để builder chọn theo target.
5. Thường `TARGETARCH=arm`, `TARGETVARIANT=v7`; compiler/package manager có quy ước tên/version riêng, cần mapping.
6. Không. Có thể do image store/exporter. Dùng `--push` đến registry hỗ trợ multi-platform rồi kiểm tra `docker buildx imagetools inspect`.
7. Biên dịch lại binary cho ARM64 bằng cross-compilation hoặc node ARM64 native, kiểm tra file/linking và chạy test trên runtime ARM64.
8. Cache phụ thuộc input; source không đổi có thể tái sử dụng, compile theo `TARGETARCH` là phép biến đổi khác. Không, phải dùng `--platform` cho target platform chính thức.

## Kết luận

**`BUILDPLATFORM` mô tả nơi công việc build đang chạy; `TARGETPLATFORM` mô tả nơi image được tạo ra để chạy.** Các biến `BUILDOS`, `BUILDARCH`, `TARGETOS`, `TARGETARCH` và `TARGETVARIANT` giúp Dockerfile lựa chọn toolchain, biên dịch đúng binary và xử lý dependency cho từng kiến trúc.

Trong Dockerfile với BuildKit, những biến tự động có thể dùng ở `FROM` theo global scope, nhưng phải được khai báo với `ARG` trong stage khi cần đọc bằng `RUN`. Dùng `FROM --platform=$BUILDPLATFORM` cho stage compiler khi cross-compile, giữ runtime stage theo target mặc định, và chỉ chuyển artifact đã được build đúng nền tảng. Cuối cùng, xác minh image index, image config, binary và hành vi thực tế trên từng nền tảng trước khi phát hành.

Khi thực hiện đúng, Buildx giúp một quy trình Dockerfile có thể tạo và phân phối image cho nhiều kiến trúc, tận dụng cache hợp lý, giảm phụ thuộc vào giả lập và tăng độ tin cậy trong triển khai hệ thống.
