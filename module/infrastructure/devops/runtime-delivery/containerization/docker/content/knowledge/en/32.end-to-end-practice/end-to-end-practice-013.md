# Dựng và kiểm tra image cho hai kiến trúc CPU

## 1. Bài toán thực hành: một tên image, hai loại máy chủ

Một nhóm phát triển xây dựng API trong môi trường Linux `x86_64`, đẩy image lên registry rồi triển khai lên hai loại máy:

- Một nhóm node dùng CPU **x86-64/AMD64**.
- Một nhóm node dùng CPU **ARM64/AArch64**.

Nếu image chỉ chứa chương trình được biên dịch cho AMD64, container trên máy ARM64 có thể không khởi động được và báo lỗi như `exec format error`. Ngược lại, việc build một binary ARM64 không có nghĩa image đã có metadata đúng, registry đã lưu đủ hai biến thể, hay ứng dụng đã được thử nghiệm trên máy ARM64 thật.

Yêu cầu của bài này là tạo **một image reference** được publish vào registry, có cả:

- `linux/amd64` cho máy Linux x86-64.
- `linux/arm64` cho máy Linux AArch64.

Sau đó phải **kiểm tra bằng bằng chứng** rằng mỗi platform có một artifact đúng và, khi có runtime tương ứng, chạy thử ứng dụng để xác minh hệ điều hành, kiến trúc và hành vi HTTP. Một pipeline báo `docker buildx build` thành công **chưa đủ** để kết luận image chạy đúng trên hai CPU architectures.

Đây là bài **Thực hành tổng hợp** trong module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, liên kết kiến thức về Docker Engine, image/container, mạng, volume, Dockerfile, BuildKit, Compose, bảo mật chuỗi cung ứng, tối ưu bản dựng và xử lý lỗi khi triển khai/vận hành.

### 1.1 Kết quả đầu ra cần đạt

Sau khi thực hành, bạn có thể:

1. Phân biệt CPU architecture, OS, image platform, image index và container runtime.
2. Đọc `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH` mà BuildKit cung cấp.
3. Viết Dockerfile **multi-stage** có build stage chạy trên platform builder và cross-compile ứng dụng Go sang cả AMD64/ARM64.
4. Tạo builder bằng `docker buildx`, kiểm tra drivers, workers và platform support.
5. Build riêng `linux/amd64`, `linux/arm64` và nạp từng artifact vào local image store khi phù hợp.
6. Thực hiện runtime smoke test ở **đúng CPU kiến trúc**, hoặc nêu rõ khi đang chạy thông qua emulation.
7. Build/push **multi-platform image index** lên registry với một image tag.
8. Dùng `docker buildx imagetools inspect` để kiểm tra image index, child manifests và platform descriptors.
9. Phân biệt **index digest**, **platform manifest digest**, **config digest/local image ID** và mutable image tag.
10. Tổ chức CI để build, kiểm tra và phát hành image có provenance/secret/cache controls.
11. Phân loại lỗi `exec format error`, thiếu emulator, builder không hỗ trợ, image index thiếu platform, base image không có ARM64 hoặc registry auth fail.
12. Ghi bằng chứng và chuẩn nghiệm thu/rollback để tái lập một bản build đa kiến trúc.

### 1.2 Một lần build thành công cần được chia thành ba mức bằng chứng

| Mức | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Build** | BuildKit tạo artifact cho AMD64 và ARM64 chưa? | Build logs không lỗi, outputs/manifest descriptors |
| **Publish/metadata** | Registry có image index chỉ tới đúng hai platform manifests chưa? | `imagetools inspect` từ registry |
| **Runtime/behavior** | Binary thực sự chạy và HTTP behavior đúng trên từng platform chưa? | Smoke test trên native AMD64, native ARM64 hoặc emulation được ghi rõ |

**Tiêu chí trọng tâm:** muốn khẳng định "**đã kiểm tra trên ARM64 thật**", phải có evidence từ máy/runner ARM64 thật. QEMU emulation có ích, nhưng **không thay thế hoàn toàn** kiểm thử native platform, nhất là mã có native libraries, CPU-specific optimizations hoặc phụ thuộc kernel.

## 2. Phân biệt kiến trúc CPU, hệ điều hành và platform của image

### 2.1 Một platform không chỉ có tên CPU

Docker/OCI thường mô tả platform bằng:

```text
os/architecture[/variant]
```

Ví dụ:

| Platform | Ý nghĩa |
| --- | --- |
| `linux/amd64` | Linux trên CPU x86-64, thường gọi x86_64/AMD64 |
| `linux/arm64` | Linux trên CPU ARM 64-bit, thường gọi aarch64/AArch64 |
| `linux/arm/v7` | Linux trên ARM 32-bit biến thể v7; **khác** ARM64 |
| `windows/amd64` | Windows trên x86-64; **khác** Linux/AMD64 |
| `linux/386` | Linux x86 32-bit; **khác** AMD64 |
| `linux/ppc64le` | Linux PowerPC little-endian; ngoài phạm vi lab |

Ở bài này, chỉ target **`linux/amd64` và `linux/arm64`**. Không hiểu ARM64 là ARMv7, không hiểu macOS ARM64 host đồng nghĩa có thể chạy Linux ARM64 binary ngoài một Linux container/VM layer.

### 2.2 Tên kiến trúc ở những công cụ khác nhau

Một host Linux có thể trả:

```bash
uname -m
```

Thông thường:

- `x86_64` tương ứng Docker platform architecture `amd64`.
- `aarch64` tương ứng Docker platform architecture `arm64`.

Tên này không phải phép đổi chuỗi cho mọi CPU/OS; cần xem output và architecture support thực tế. Trên Docker Desktop, Docker Engine chạy bên trong một Linux VM; giá trị `uname -m` của terminal host và architecture của Engine/builder có thể liên quan nhưng không được đánh đồng nếu context trỏ remote Engine.

### 2.3 Image metadata và executable phải đồng ý với nhau

Một image có manifest ghi `linux/arm64` nhưng lại chứa binary AMD64 là **artifact sai**. Registry có thể chấp nhận manifest, scheduler có thể chọn image theo descriptor, nhưng kernel ARM64 sẽ không thực thi binary AMD64 native.

Ngược lại, image chứa binary ARM64 đúng nhưng được publish dưới descriptor `amd64` cũng là lỗi metadata ảnh hưởng pull/run.

Vì vậy phải kiểm tra đồng thời:

1. **Manifest/index platform** được registry quảng bá.
2. **Executable architecture** qua cross-compiler/toolchain hoặc binary inspector.
3. **Runtime response** từ ứng dụng chạy trên native/emulated target.
4. **Compatibility** với hệ điều hành và thư viện động nếu có.

### 2.4 ELF, ABI và libc

Trên Linux, executable thường theo định dạng ELF. Nó có machine type, ABI và phụ thuộc dynamic libraries/interpreter nếu không phải static binary.

Một lỗi phổ biến:

- Cross compile Go sang ARM64 thành công.
- Image runtime dùng một thư viện động chỉ có AMD64.
- Chạy trên ARM64 báo lỗi loader/library hoặc process crash.

Trong bài này, ta dùng **Go standard library**, build `CGO_ENABLED=0` và final image `scratch` chứa binary tĩnh, để giảm dependency vào libc và tránh phải build native C extension. Đây là **lựa chọn có chủ đích của lab**, không phải công thức áp dụng cho mọi ứng dụng Java, Node.js, Python, C/C++ hoặc ứng dụng dùng CGO.

### 2.5 CPU architecture không phải chỉ số tương thích duy nhất

Một binary có thể mang tên platform đúng nhưng vẫn lỗi vì:

- Đòi kernel/system call khác kernel host.
- Dùng CPU instruction set mới hơn CPU thực.
- Phụ thuộc GPU/accelerator hoặc device driver.
- Cần thư viện động/CA certificates/timezone database không có trong final image.
- Network/mount permissions hoặc user ID sai.
- App crash vì bug nghiệp vụ chỉ biểu hiện trên một architecture.

Do đó **multi-platform image** là một điều kiện triển khai, chưa phải bằng chứng mọi workload production hoạt động.

## 3. Image index, platform manifest và layer: điều gì thật sự được push?

### 3.1 Một tag có thể trỏ tới một index thay vì một image manifest

```mermaid
flowchart TD
    TAG["registry.example.invalid/team/dualarch-app:lab-013"] --> INDEX["OCI image index / Docker manifest list"]
    INDEX --> A["Linux/amd64 image manifest"]
    INDEX --> B["Linux/arm64 image manifest"]
    A --> AC["AMD64 image config"]
    A --> AL["AMD64 layers"]
    B --> BC["ARM64 image config"]
    B --> BL["ARM64 layers"]
    INDEX -.-> AT["Optional provenance/SBOM attestations"]
```

Một **image index** (hoặc Docker manifest list) chứa danh sách manifests con với metadata platform. Client/daemon có thể chọn manifest phù hợp với platform yêu cầu. Mỗi child manifest trỏ tới image config và layers tương ứng.

Khi bạn chạy:

```bash
docker pull --platform linux/arm64 <approved-image-ref>
```

client/daemon cố chọn biến thể ARM64 theo image reference/index, thay vì âm thầm chuyển đổi một AMD64 binary thành ARM64.

### 3.2 Ba loại digest dễ bị nhầm

| Giá trị | Nó nhận diện cái gì? | Dùng làm gì? |
| --- | --- | --- |
| **Index digest** | Danh sách manifests/attestations của bản phát hành đa platform | Pin một release multi-platform chung |
| **Child manifest digest** | Image manifest cụ thể của một platform | Xác minh đúng bản image từng kiến trúc |
| **Config digest / local image ID** | Image config object (có metadata, history...) | Quan sát image local; thường **không bằng** index digest |

Một tag như `dualarch-app:lab-013` có thể được gán lại ở registry. Digest `sha256:...` xác định nội dung cụ thể và thích hợp cho release record, rollback và đối chiếu nguồn gốc.

**Không được tạo một digest ví dụ rồi coi đó là artifact thật.** Trong lab này mọi digest ghi trong văn bản đều là **placeholders**, phải lấy từ registry/Buildx sau khi build thật.

### 3.3 Có thể có platform descriptors phụ cho provenance

Khi BuildKit/buildx xuất provenance hoặc SBOM attestations, output index có thể chứa các descriptors **không đại diện cho executable image**, đôi khi hiển thị platform `unknown/unknown` tùy exporter/format.

Nếu `imagetools inspect --raw` thấy thêm descriptor dạng này:

- Không vội kết luận index chứa architecture thứ ba để chạy app.
- Xác định media type, annotations/attestation role và hai child manifests thực cho `linux/amd64` và `linux/arm64`.
- Không xóa provenance chỉ vì cần danh sách đơn giản.
- Ghi rõ exporter/buildx version khi so sánh kết quả giữa các môi trường.

### 3.4 Vì sao cần một index chung?

Nếu chỉ push:

```text
team/app:amd64
team/app:arm64
```

mỗi người deploy phải tự chọn tag và tự duy trì mapping. Một index chung cho:

```text
team/app:release
```

giúp mỗi node chọn platform tương thích thông qua registry metadata, **nhưng vẫn cần đảm bảo tất cả biến thể được build từ cùng source/release policy**.

Cần phân biệt việc có **một tag** với việc dùng **một binary chạy trên mọi CPU**: đa phần các ngôn ngữ compiled dùng binary khác nhau theo architecture; image index kết nối những artifacts đó thành một release logical.

## 4. Chọn chiến lược build cho AMD64 và ARM64

### 4.1 Ba lựa chọn chính

| Cách tiếp cận | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Cross compilation** | Compiler chạy ở build host nhưng xuất binary target architecture | Nhanh cho Go/Rust/C toolchain phù hợp | Native libraries/cgo/build scripts khó hơn |
| **Emulation** | Thực thi target-architecture binaries qua QEMU/binfmt trên build host | Có thể chạy các `RUN` thuộc target architecture | Chậm, không thay hoàn toàn native behavior |
| **Native multi-node builders** | Buildx dùng workers thật ở AMD64 và ARM64 | Phù hợp dependency native/performance test | Cần máy/runner, bảo mật và quản trị thêm |

Bài chọn **cross compilation Go** để vừa reproducible vừa tránh phụ thuộc emulator trong bước biên dịch. Bài cũng hướng dẫn test runtime native hoặc emulated và giải thích khi nào cần native workers.

### 4.2 Build stage chạy ở architecture nào?

Dockerfile có thể khai báo:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
```

Ý nghĩa: image `golang` trong **build stage** được chọn cho platform mà builder worker thực thi step đó. Nếu builder đang là Linux/AMD64, các lệnh `RUN go build` chạy native AMD64. Nếu worker là ARM64, chúng chạy native ARM64.

Trong build stage, dùng compiler flags để **xuất binary cho `TARGETOS` và `TARGETARCH`**:

```dockerfile
ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/app .
```

Lệnh `RUN` chạy **ở build platform**, nhưng binary được tạo cho **target platform**. Vì vậy có thể xây ARM64 image trên AMD64 builder **mà không cần chạy ARM64 executable trong build stage**.

### 4.3 `TARGETPLATFORM` và `BUILDPLATFORM` là hai mục đích khác nhau

Ví dụ Buildx được gọi:

```bash
docker buildx build --platform linux/amd64,linux/arm64 ...
```

Với một AMD64 worker:

| Biến | Trong lần build AMD64 | Trong lần build ARM64 |
| --- | --- | --- |
| `BUILDPLATFORM` | `linux/amd64` | `linux/amd64` |
| `TARGETPLATFORM` | `linux/amd64` | `linux/arm64` |
| `TARGETOS` | `linux` | `linux` |
| `TARGETARCH` | `amd64` | `arm64` |

Đây là **ví dụ giả định worker AMD64**. Với builder có nhiều native workers, `BUILDPLATFORM` có thể khác tùy worker được chọn. `TARGETVARIANT` có thể có ý nghĩa với một số ARM sub-architectures; đừng hardcode ARM64 như `arm/v7`.

### 4.4 Automatic build arguments cần khai báo đúng scope

BuildKit cung cấp các platform arguments ở global scope. Muốn sử dụng trong một build stage, **khai báo lại `ARG` trong stage** theo Dockerfile semantics:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG TARGETOS
ARG TARGETARCH
ARG APP_VERSION=dev
```

Không tự gán `TARGETARCH=amd64` cố định, vì như vậy cả lần build `linux/arm64` cũng có thể tạo binary AMD64. Sai lầm này nguy hiểm hơn build fail: image ARM64 **có thể được publish** nhưng không chạy được.

### 4.5 Buildx không tự có nghĩa đang cross-compile

`docker buildx build --platform linux/arm64` yêu cầu builder xuất image platform ARM64. Nhưng nếu Dockerfile chỉ có:

```dockerfile
FROM ubuntu:24.04
RUN apt-get update
```

thì `RUN` trong ARM64 stage có thể cần **QEMU emulation** trên AMD64 builder hoặc một native ARM64 worker. Buildx không tự biến một `RUN` binary ARM64 thành lệnh native AMD64.

Đổi lại, Dockerfile với `FROM --platform=$BUILDPLATFORM` và cross-compiler được cấu hình đúng có thể tránh emulation. **Phải đọc Dockerfile từng stage** trước khi kết luận cần cài QEMU/binfmt.

## 5. Điều kiện lab, phạm vi an toàn và tiêu chí nghiệm thu

### 5.1 Cần có gì?

- Docker Engine hỗ trợ BuildKit và Docker Buildx plugin, môi trường Linux containers.
- CLI có quyền trên **Engine lab riêng**, không phải Engine production.
- Kết nối để pull `golang:1.25-alpine` từ registry được phép.
- Ít nhất vài GB dung lượng trống cho base image, build cache và hai artifacts.
- Một terminal có Docker CLI, POSIX shell cho mẫu `$PWD` và script.
- Có thể dùng `curl` trên máy kiểm thử.
- Một registry/repository thử nghiệm có quyền push **nếu thực hiện phần publish**, với TLS và credential scope hẹp.
- Để test runtime native cả hai kiến trúc: **một Linux AMD64 environment và một Linux ARM64 environment**; hoặc ghi rõ dùng emulator cho platform còn lại.

**Không cần Docker Swarm/Kubernetes cho lab build image.** Triển khai lên orchestrator là phần vận dụng sau khi đã xác minh image.

### 5.2 Không dùng engine/registry chưa được xác minh

Trước mọi thao tác ghi:

```bash
docker context show
docker version
docker buildx version
docker info --format '{{.Name}} | {{.OSType}} | {{.Architecture}}'
```

Kiểm tra:

1. Docker context đang trỏ đúng host/VM thử nghiệm.
2. Đây không phải production daemon hoặc remote context bất ngờ.
3. Builder name, image names và container names lab chưa bị người khác dùng.
4. Registry namespace là của lab, không trỏ tới release tag đang được consumer sử dụng.
5. Các lệnh cleanup sẽ chỉ xóa resources **của lab**, không có `docker system prune -a --volumes`.

Người học không cần chạy lệnh thay đổi `binfmt_misc` ở **máy production**. Nếu phải cài emulation trên Linux lab, cần quyền quản trị và sự đồng ý của chủ host, vì nó có thể ảnh hưởng toàn kernel/binfmt configuration.

### 5.3 Tên lab nhất quán

Ta dùng:

```text
Project:          dualarch-lab-013
Local tag amd64:  dualarch-lab-013:amd64
Local tag arm64:  dualarch-lab-013:arm64
Local run name:   dualarch-app-lab-013
Local host port:  127.0.0.1:18093
Builder name:     dualarch-builder-013
Remote example:   registry.example.invalid/team/dualarch-lab-013:lab-013
Platforms:        linux/amd64, linux/arm64
```

`registry.example.invalid` là **placeholder không truy cập được**; không chạy lệnh publish nguyên văn. Phần phát hành yêu cầu thay bằng registry thật đã cấp quyền và xác minh repository không chứa artifacts của người khác.

### 5.4 Những tiêu chí PASS/FAIL

| Kiểm tra | PASS khi | FAIL khi |
| --- | --- | --- |
| Source | Có `go.mod`, `main.go`, `Dockerfile`, `.dockerignore` khớp bài | Thiếu hoặc có secrets trong context |
| Build riêng AMD64 | Buildx xuất `linux/amd64` thành công | Compiler không tạo AMD64 hoặc output sai |
| Build riêng ARM64 | Buildx xuất `linux/arm64` thành công | ARM64 output fail hoặc sai arch |
| Local metadata | `docker image inspect` báo OS/arch đúng cho từng tag | Cả hai tags vô tình cùng AMD64 |
| Runtime AMD64 | HTTP trả `goarch=amd64` trên native AMD64 | Binary không chạy hoặc response sai |
| Runtime ARM64 | HTTP trả `goarch=arm64` trên native ARM64, hoặc ghi rõ emulation nếu dùng | Chưa chạy mà tuyên bố “native PASS” |
| Registry index | Index chứa child manifests cho cả hai platform | Registry chỉ có một architecture |
| Source/release | Cùng commit/release và image digest được ghi lại | Không biết artifacts từ đâu |
| Security | Không có token trong image/layers/logs; push identity ít quyền | Secrets bị lộ hoặc dùng production keys |
| Cleanup | Chỉ xóa builder/containers/images lab sau khi xác minh owner | Xóa cache/volumes của người khác |

## 6. Cấu trúc repository thực hành

Tạo **trong thư mục lab riêng**, không phải ngay tại module learning-platform:

```text
dualarch-lab-013/
├── go.mod
├── main.go
├── Dockerfile
├── .dockerignore
└── .github/
    └── workflows/
        └── multiarch.yml      # Tùy chọn ở phần CI/CD
```

Bốn file đầu đủ cho local build và registry push. File CI chỉ thêm khi bạn thực hành pipeline trên repository được phép.

### 6.1 `go.mod`

```go
module example.com/dualarch-lab-013

go 1.25.0
```

Ứng dụng dùng **Go standard library**, nên không có dependencies ngoài và thường không cần `go.sum` nếu không import module ngoài. `go 1.25.0` yêu cầu toolchain Go phù hợp. Trong production nên pin base image digest, quản lý phiên bản Go có hỗ trợ và scanner/advisory policy, không phụ thuộc tag trôi.

### 6.2 Vì sao chọn Go standard library?

- Go có hỗ trợ cross-compilation cho `linux/amd64` và `linux/arm64`.
- `CGO_ENABLED=0` giảm phụ thuộc vào libc C/native libraries ở target.
- HTTP server nhỏ giúp kiểm tra runtime bằng `curl`.
- Chúng ta có thể đưa binary vào `scratch` để minh họa multi-stage, tối ưu kích thước và attack surface.
- Không cần kéo dependency từ internet trong bước build, giúp lab tập trung vào **khác biệt kiến trúc và image index**.

Đây không phải lời khuyên rằng mọi backend production nên được viết Go hoặc chạy `scratch`. Với ứng dụng cần CA bundles, libc, timezones, dynamic libraries hoặc diagnostic tools, phải chọn runtime image và dependencies theo workload.

## 7. Viết ứng dụng Go tự công bố OS, architecture và version

Tạo file `main.go`:

```go
package main

import (
    "context"
    "encoding/json"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os/signal"
    "runtime"
    "sync/atomic"
    "syscall"
    "time"
)

// Giá trị được thay ở bước link với -ldflags -X main.version=...
var version = "dev"

func main() {
    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()

    mux.HandleFunc("/live", func(w http.ResponseWriter, _ *http.Request) {
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("alive\n"))
    })

    mux.HandleFunc("/ready", func(w http.ResponseWriter, _ *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ready\n"))
    })

    mux.HandleFunc("/info", func(w http.ResponseWriter, _ *http.Request) {
        w.Header().Set("Content-Type", "application/json")
        if err := json.NewEncoder(w).Encode(map[string]string{
            "goos":    runtime.GOOS,
            "goarch":  runtime.GOARCH,
            "version": version,
        }); err != nil {
            log.Printf("encode response: %v", err)
        }
    })

    mux.HandleFunc("/", func(w http.ResponseWriter, _ *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = fmt.Fprintf(w, "dualarch-app version=%s os=%s arch=%s\n",
            version, runtime.GOOS, runtime.GOARCH)
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    serverErr := make(chan error, 1)
    go func() {
        log.Printf("starting app version=%s platform=%s/%s",
            version, runtime.GOOS, runtime.GOARCH)
        serverErr <- srv.ListenAndServe()
    }()

    sigCtx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGTERM, syscall.SIGINT,
    )
    defer stop()

    select {
    case err := <-serverErr:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("http server failed: %v", err)
        }
        return

    case <-sigCtx.Done():
        ready.Store(false)
        log.Printf("shutdown signal received")
        ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
        defer cancel()

        if err := srv.Shutdown(ctx); err != nil {
            log.Printf("graceful shutdown exceeded: %v", err)
            _ = srv.Close()
        }

        err := <-serverErr
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Printf("http server exit error: %v", err)
        }
        log.Printf("shutdown completed")
    }
}
```

### 7.1 Những điểm quan trọng trong ứng dụng

- `runtime.GOARCH` báo kiến trúc mà **Go binary được biên dịch để chạy**: `amd64` hoặc `arm64`.
- `runtime.GOOS` báo OS target, trong lab kỳ vọng là `linux`.
- `version` được điền lúc link; giúp phân biệt artifact v1/v2 cùng platform.
- `/info` trả JSON để CI smoke test không phải đoán từ log.
- `/ready` hỗ trợ biết app đang nhận việc mới hay bắt đầu drain.
- `SIGTERM` được xử lý để container dừng mềm; đây là ứng dụng HTTP lab không có database/queue.
- `Addr: ":8080"` tương đương lắng nghe tất cả network interfaces trong container ở cổng 8080, cần thiết để published port hoạt động.
- `ReadHeaderTimeout` giúp tránh một số tình huống giữ connection gửi headers quá chậm; chưa phải bộ hardening HTTP đầy đủ.

### 7.2 Những gì endpoint `/info` chứng minh và không chứng minh

Nếu `/info` trả:

```json
{"goarch":"arm64","goos":"linux","version":"lab-013"}
```

thì app đang chạy **một Go binary được build cho ARM64**. Tuy nhiên, nếu test trên host AMD64 có QEMU, output vẫn là `arm64`; **nó không chứng minh đã chạy trên CPU ARM64 thật**. Cần ghi riêng machine/runner architecture và có/không emulator.

Endpoint cũng không chứng minh index/manifest đã được publish; đó là nhiệm vụ của `imagetools inspect`.

### 7.3 Đơn giản hóa phạm vi lab

Ứng dụng không:

- Ghi dữ liệu vào volume.
- Đòi DB, queue, external API hay secret.
- Dùng native C/CGO.
- Cấp admin endpoint.
- Tạo background worker phức tạp.

Nhờ đó, các lỗi được khoanh vùng tốt hơn ở Dockerfile, BuildKit, image metadata và nền tảng CPU. Để vận dụng vào production, phải bổ sung authentication, observability, dependency checks, security policy và deployment rollout phù hợp.

## 8. Viết Dockerfile multi-stage với `BUILDPLATFORM` và `TARGETARCH`

Tạo file `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Build stage luôn chạy bằng Go toolchain native của builder worker.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

WORKDIR /src

COPY go.mod ./
COPY main.go ./

# BuildKit khai báo các biến target tự động ở global scope.
# Muốn dùng chúng trong stage, phải khai báo lại ARG.
ARG TARGETOS
ARG TARGETARCH
ARG APP_VERSION=lab-013

# Không dùng cgo trong lab để tránh cross-link native libraries.
ENV CGO_ENABLED=0

RUN GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build \
    -trimpath \
    -ldflags="-s -w -X main.version=$APP_VERSION" \
    -o /out/app \
    .

# Final image không mang theo compiler, shell hay source code.
FROM scratch

COPY --from=build /out/app /app

# User không có đặc quyền; numeric UID/GID dùng được với scratch.
USER 65532:65532
EXPOSE 8080

ENTRYPOINT ["/app"]
```

### 8.1 Từng chỉ thị có tác dụng gì?

| Chỉ thị | Vai trò | Cạm bẫy |
| --- | --- | --- |
| `# syntax=docker/dockerfile:1` | Chọn Dockerfile frontend phù hợp BuildKit | Frontend image/tag/version vẫn cần pin/policy |
| `FROM --platform=$BUILDPLATFORM` | Chạy Go compiler native trên builder worker | Nếu bỏ, `RUN` ARM64 có thể cần emulator |
| `COPY go.mod` | Nạp thông tin module | Thiếu file thì build fail |
| `COPY main.go` | Nạp mã nguồn | Thay code làm invalidate các bước sau |
| `ARG TARGETOS TARGETARCH` | Nhận platform target cho compiler | Nếu quên, output có thể theo build host |
| `CGO_ENABLED=0` | Đơn giản hóa static cross-build | Không phù hợp mã bắt buộc CGO |
| `GOOS/GOARCH` | Chọn binary target OS/CPU | Phải khớp image platform |
| `-trimpath` | Giảm phụ thuộc đường dẫn build nội bộ | Không tự bảo đảm reproducible tuyệt đối |
| `-ldflags` | Rút gọn symbol và gắn version | Không dùng để gắn secrets |
| `FROM scratch` | Runtime image rất tối giản | Không có shell, package manager, CA bundle mặc định |
| `USER 65532:65532` | Chạy app không root | Phải xử lý ownership nếu cần ghi file |
| `EXPOSE 8080` | Metadata cổng container | Không tự publish host port |
| `ENTRYPOINT` exec-form | Trực tiếp thực thi binary, nhận SIGTERM phù hợp | Binary sai architecture sẽ fail |

### 8.2 Tại sao final stage không cố định `--platform=$BUILDPLATFORM`?

Final stage:

```dockerfile
FROM scratch
```

được BuildKit xử lý trong ngữ cảnh **target platform** của từng build. Vì vậy output AMD64 và ARM64 được gán platform tương ứng. Nếu cố đặt:

```dockerfile
# Ví dụ sai cho mục tiêu tạo output theo TARGETPLATFORM.
FROM --platform=$BUILDPLATFORM scratch
```

thì final image có nguy cơ mang metadata của build platform dù binary đã được cross-compile cho target khác. Trong lab **không gắn `BUILDPLATFORM` cho final stage**.

### 8.3 Vì sao final image `scratch` vẫn có thể chạy?

Binary Go được build với `CGO_ENABLED=0` trong lab, chỉ dùng standard library và không gọi native shared libraries. File `/app` có executable permissions do quá trình build/copy giữ lại; Linux kernel có thể chạy ELF phù hợp CPU target.

Nhưng `scratch` **không có**:

- `/bin/sh`, `bash`, `curl`, `wget`.
- Hầu hết OS tools và package manager.
- `/etc/passwd`/`group` mặc định.
- CA root certificates/timezone data nếu không copy bổ sung.
- Các thư viện động của distro.

Do đó, `docker exec <container> sh` sẽ thất bại không phải vì app lỗi mà vì image không có shell. Kiểm tra bằng **HTTP endpoint/logs/inspect** hoặc tooling ngoài image. Production app gọi HTTPS ra ngoài phải bổ sung trust store phù hợp, hoặc chọn distroless/runtime image đã kiểm soát.

### 8.4 Tránh hiểu sai khi xây ảnh multi-platform

Nếu chỉ viết:

```dockerfile
FROM golang:1.25-alpine AS build
RUN go build -o /out/app .
```

và gọi `--platform linux/amd64,linux/arm64`, BuildKit thường chọn base image của từng target, rồi chạy `RUN` ở target architecture. Trên AMD64-only builder, ARM64 build stage có thể yêu cầu emulation.

Mẫu dùng `BUILDPLATFORM + TARGETOS/TARGETARCH` cố ý **cross compile** để tránh phụ thuộc vào QEMU ở build stage. Với Java/Node/Python và native modules, quy trình khác: có thể cần native builders, emulation hoặc artifact platform-specific theo hệ sinh thái.

## 9. `.dockerignore` để ổn định context và tránh lộ dữ liệu

Tạo file `.dockerignore`:

```dockerignore
.git
.github
.env
.env.*
secrets/
backups/
tmp/
dist/
*.pem
*.key
*.log
Dockerfile.local
compose.override.yaml
```

### 9.1 Tại sao một lab nhỏ vẫn cần ignore?

BuildKit có thể gửi/đọc build context theo file operations trong Dockerfile. Nếu context có:

- `.git` history lớn.
- Log/test reports.
- `.env` chứa token.
- SSH keys/private certificates.
- Local build output cho architecture khác.

thì thời gian build, cache và security posture có thể xấu đi. Không đưa secrets vào context bằng bất cứ cách nào nếu không cần; dùng BuildKit secret mounts cho bước thực sự cần credential, với threat model phù hợp.

### 9.2 Không dùng Docker build ARG cho token

`APP_VERSION=lab-013` là version string **không nhạy cảm**. Không thay nó bằng registry password/API key. Build args/ENV/history/provenance có thể lưu hoặc làm lộ giá trị tùy build/toolchain.

Mẫu không cần secrets. Khi thêm private dependency, dùng secret manager và BuildKit `RUN --mount=type=secret`/SSH mounts đúng quyền, nhưng nhớ build script vẫn có thể đọc secret khi được cấp mount; không chạy untrusted Dockerfile với production credentials.

### 9.3 Source consistency quan trọng với hai kiến trúc

Cả `amd64` và `arm64` phải được build từ **cùng source commit và logical release**. Tránh xây AMD64 ngày hôm nay, đổi code ngày mai, rồi gắn ARM64 vào cùng tag release mà không có version/provenance.

Một CI tốt đóng băng commit, Dockerfile, toolchain, dependency lock và build inputs trước khi xuất cả hai variants.

## 10. Kiểm tra Docker Engine và tạo Buildx builder riêng cho lab

### 10.1 Preflight trên Engine lab

```bash
docker context show
docker version
docker buildx version
docker info --format '{{.Name}} | {{.OSType}} | {{.Architecture}}'
docker buildx ls
```

Chỉ tiếp tục nếu Docker context và Engine là lab đã được cấp phép. Một laptop có thể chứa nhiều contexts; image/builder được tạo ở remote Engine nếu context trỏ remote.

### 10.2 Vì sao dùng driver `docker-container`?

Buildx hỗ trợ các builder drivers. Với `docker-container`, BuildKit daemon chạy trong một container do Docker Engine quản lý, cung cấp khả năng build/cache/export linh hoạt trong nhiều cấu hình.

Ví dụ tạo builder **chỉ trên daemon lab**:

```bash
docker buildx create \
  --name dualarch-builder-013 \
  --driver docker-container \
  --use

docker buildx inspect --bootstrap
```

`--bootstrap` yêu cầu khởi động builder khi cần, có thể pull BuildKit image và tạo builder container. Builder không phải workload application: nó là hạ tầng build có thể giữ cache/layers, tiêu tốn disk/CPU/RAM trên daemon.

**Nếu builder tên `dualarch-builder-013` đã tồn tại, không tự xóa**: xác minh owner/điều kiện của Engine trước khi quyết định tái sử dụng hoặc chọn tên khác.

### 10.3 Builder platforms và worker architecture

Output `docker buildx inspect --bootstrap` có thể liệt kê các platforms mà worker/builder hỗ trợ. Nhưng:

- Danh sách hỗ trợ có thể phụ thuộc QEMU/binfmt.
- Cross-compilation Go trong Dockerfile của bài dùng native build stage.
- Khả năng **build một image platform** và khả năng **chạy binary platform đó** là hai việc khác.
- Môi trường build có thể khác runtime deploy.
- Không suy ra CPU ARM64 native chỉ vì danh sách builder có `linux/arm64`.

Nếu builder không hỗ trợ một target do cấu hình hiện tại, xem toolchain/BuildKit/driver và Dockerfile trước khi cài emulation trên host.

### 10.4 Không ghi đè builder mặc định của đội

`--use` đặt builder hiện dùng cho Docker CLI context của người thao tác. Trong lab, điều này tiện, nhưng ở môi trường dùng chung có thể khiến build tiếp theo dùng builder khác mong đợi.

Khi hướng dẫn trên hệ thống đã có builders, nên ghi rõ:

```bash
docker buildx build --builder dualarch-builder-013 ...
```

thay vì phụ thuộc hoàn toàn vào selected builder. Cuối lab chuyển lại builder đã chọn trước đó hoặc chọn một builder hợp lệ mà bạn sở hữu, không xóa builder của job khác.

## 11. Lab A — Build riêng image `linux/amd64` và kiểm tra metadata

### 11.1 Build một platform, nạp vào local image store

Trong thư mục chứa `Dockerfile`, `go.mod`, `main.go` và `.dockerignore`:

```bash
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/amd64 \
  --build-arg APP_VERSION=lab-013 \
  --tag dualarch-lab-013:amd64 \
  --load \
  .
```

Ý nghĩa:

- `--builder` chọn BuildKit builder lab.
- `--platform linux/amd64` chỉ yêu cầu artifact AMD64.
- `--build-arg APP_VERSION` gắn version không nhạy cảm.
- `--tag` tạo local reference phân biệt architecture.
- `--load` nạp **single-platform output** vào local image store của Docker Engine mà CLI/builder hướng đến theo khả năng driver.
- Dấu `.` là build context hiện tại.

Nếu Dockerfile build stage hoạt động trên AMD64 builder, compiler Go native chạy ở AMD64 và tạo binary AMD64. Nếu builder đang chạy ARM64, Go vẫn có thể cross-compile cho AMD64 với mẫu này.

### 11.2 Kiểm tra image local

```bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}} {{.Id}}' \
  dualarch-lab-013:amd64
```

Expected **về cấu trúc**:

```text
linux/amd64 sha256:<local-config-digest>
```

Đây là output minh họa, không phải image ID thật. Nếu image inspect báo `linux/arm64` hoặc không thấy image, đừng tiếp tục tuyên bố AMD64 PASS. Kiểm tra Buildx output, builder context và lệnh `--load`.

### 11.3 Chạy smoke test trên host AMD64 thực

Nếu **Docker Engine thực thi Linux AMD64 native** và port `127.0.0.1:18093` chưa bận:

```bash
docker run -d \
  --name dualarch-app-lab-013 \
  --platform linux/amd64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  dualarch-lab-013:amd64

curl -fsS http://127.0.0.1:18093/live
curl -fsS http://127.0.0.1:18093/ready
curl -fsS http://127.0.0.1:18093/info
```

Dự kiến endpoint `/info` trả:

```json
{"goarch":"amd64","goos":"linux","version":"lab-013"}
```

Nếu Engine đang là ARM64, câu lệnh trên có thể cần emulator cho AMD64. **Không gọi test này là AMD64 native** nếu host không phải AMD64; thay bằng test trên AMD64 runner hoặc ghi rõ emulation.

### 11.4 Tại sao dùng ba tùy chọn hardening?

- `--read-only`: runtime root filesystem chỉ đọc; app lab không cần ghi dữ liệu.
- `--cap-drop ALL`: bỏ Linux capabilities không cần thiết theo khả năng container.
- `--security-opt no-new-privileges`: hạn chế privilege escalation khi process exec.

Chúng giảm bề mặt rủi ro cho HTTP lab, nhưng không bảo đảm sandbox tuyệt đối. Khi chuyển sang ứng dụng production có writable temp/cache, cần mount tmpfs/volume tối thiểu và quyền UID/GID thích hợp. Không thêm `--privileged` để “fix” một image sai architecture.

### 11.5 Xác minh container đang chạy đúng image

```bash
docker inspect \
  --format '{{.Image}} {{.State.Status}} {{.State.ExitCode}}' \
  dualarch-app-lab-013

docker logs --tail 30 dualarch-app-lab-013
```

`docker inspect .Image` thường là local image config digest; nó **không mặc định bằng index digest trên registry**. Logs có thể chứa thông tin platform/version do ứng dụng in ra, nhưng không dùng log thay cho metadata và runtime test.

### 11.6 Dọn riêng container AMD64 lab

```bash
docker stop dualarch-app-lab-013
docker rm dualarch-app-lab-013
```

Chỉ dừng/xóa container **đúng tên do bạn tạo**. Không xóa image/cache ở bước này vì phần kế tiếp vẫn cần kiểm tra.

## 12. Lab B — Build riêng `linux/arm64` và tránh kết luận nhầm về emulation

### 12.1 Dùng cùng source để tạo biến thể ARM64

Trên **cùng builder/source commit** vừa build AMD64:

```bash
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/arm64 \
  --build-arg APP_VERSION=lab-013 \
  --tag dualarch-lab-013:arm64 \
  --load \
  .
```

Lệnh dùng Dockerfile `FROM --platform=$BUILDPLATFORM` và Go `GOOS/GOARCH`. Nếu worker build là AMD64, quá trình **biên dịch** vẫn có thể chạy native AMD64 rồi tạo **binary Linux ARM64** nhờ Go cross compiler.

**Điểm đặc biệt:** thành công của lệnh không chứng minh container ARM64 chạy được trên CPU ARM64 thật. Lệnh chỉ xác minh bước build và load image single-platform; runtime cần kiểm thử riêng.

### 12.2 So sánh metadata của hai image local

```bash
docker image inspect \
  --format '{{.RepoTags}} {{.Os}}/{{.Architecture}} {{.Id}}' \
  dualarch-lab-013:amd64

docker image inspect \
  --format '{{.RepoTags}} {{.Os}}/{{.Architecture}} {{.Id}}' \
  dualarch-lab-013:arm64
```

Ví dụ kết quả **mang tính minh họa**:

```text
[dualarch-lab-013:amd64] linux/amd64 sha256:<amd64-config-id>
[dualarch-lab-013:arm64] linux/arm64 sha256:<arm64-config-id>
```

Image IDs thường khác nhau vì binary/architecture metadata khác nhau. Nhưng không suy ra rằng mọi layer đều khác nhau: các layers thuần dữ liệu có thể được chia sẻ/deduplicate nếu content và registry mechanics cho phép.

### 12.3 Nếu host runtime thực là ARM64

Trên **một Linux ARM64 Engine đã cấp quyền**, sau khi image ARM64 có sẵn trong daemon đó (build local hoặc pull từ registry):

```bash
docker run -d \
  --name dualarch-app-lab-013 \
  --platform linux/arm64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  dualarch-lab-013:arm64

curl -fsS http://127.0.0.1:18093/info
```

Expected:

```json
{"goarch":"arm64","goos":"linux","version":"lab-013"}
```

**Chỉ gọi native ARM64 PASS** khi kết quả được lấy từ một Linux ARM64 Engine/runner thật và có bằng chứng host architecture. Nếu Docker context trỏ remote ARM64, port `127.0.0.1:18093` là loopback **trên remote daemon host**, không phải localhost của máy chạy Docker CLI.

### 12.4 Nếu chỉ có host AMD64: runtime test qua emulation

Trên Docker Desktop hoặc Linux Engine đã có **QEMU/binfmt hỗ trợ ARM64**, bạn có thể chạy thử image ARM64:

```bash
# Chỉ chạy khi host lab hỗ trợ emulation và port còn trống.
docker run --rm \
  --name dualarch-arm64-emulated-lab-013 \
  --platform linux/arm64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  dualarch-lab-013:arm64
```

Lệnh chạy ở foreground. Từ **terminal khác**:

```bash
curl -fsS http://127.0.0.1:18093/info
```

Nếu emulation hoạt động, `goarch` vẫn trả `arm64`. Tuy nhiên đây là **ARM64 emulated runtime**, không phải native ARM64, và có thể khác đáng kể về performance, timing, kernel behavior hoặc CPU instructions.

Nếu thấy `exec format error`, đừng lập tức đánh dấu image hỏng. Trước hết kiểm tra:

1. Image metadata có `linux/arm64` không?
2. Host thực có CPU ARM64 không?
3. Nếu host AMD64, binfmt/QEMU đã được cấu hình chưa?
4. Binary bên trong image có thật là ARM64 không?
5. Docker context có đang trỏ daemon khác không?

### 12.5 Về cài QEMU/binfmt trên Linux host

Một số hướng dẫn dùng container đặc quyền để đăng ký `binfmt_misc` trên host, ví dụ các ảnh tiện ích QEMU. Đây là thao tác thay **kernel-level emulation registrations** và thường cần quyền cao.

**Bài thực hành này không bắt buộc và không khuyến khích chạy lệnh cài emulator đặc quyền trên runner/host dùng chung.** Nếu cần:

- Ưu tiên native ARM64 runner hoặc Docker Desktop/platform đã cấu hình sẵn.
- Chỉ để quản trị viên làm trên **VM lab tách biệt** theo chính sách.
- Kiểm tra tác động tới các builds/process khác.
- Pin helper image/version, xem supply-chain.
- Không xem QEMU như bằng chứng tương đương native regression tests.

### 12.6 Vì sao có thể build ARM64 mà không chạy ARM64?

```mermaid
flowchart LR
    SRC["Go source chung"] --> BUILDER["AMD64 BuildKit worker\nGo compiler AMD64"]
    BUILDER --> A["GOARCH=amd64\nELF AMD64"]
    BUILDER --> B["GOARCH=arm64\nELF ARM64"]
    A --> IA["Image linux/amd64"]
    B --> IB["Image linux/arm64"]
    IB --> TEST{"Runtime ARM64 có sẵn?"}
    TEST -->|"Native ARM64"| PASS["Native smoke test"]
    TEST -->|"AMD64 + QEMU"| EMU["Emulated smoke test"]
    TEST -->|"Không"| BLOCK["Chưa thể xác nhận runtime ARM64"]
```

Đây là **cross-compilation**, không phải **emulation**. Chỉ có phép thử runtime mới cần CPU target hoặc emulator. Nếu Dockerfile thêm `RUN /out/app` trong **target stage** khi binary đã là ARM64, lúc đó build trên AMD64 worker có thể lại cần emulation cho bước `RUN` đó.

### 12.7 Dọn container ARM64 lab

Trên Engine mà bạn vừa chạy runtime test, chỉ dừng/xóa đúng container có tên lab nếu nó còn tồn tại:

```bash
docker stop dualarch-app-lab-013
docker rm dualarch-app-lab-013
```

Nếu dùng `--rm` foreground, container đã được dọn khi process dừng, không cần hai lệnh trên. Không xóa container khác chỉ vì tên giống một project; kiểm tra owner/labels trước.

## 13. Lab C — Build và push một multi-platform image index

### 13.1 Vì sao `--load` và `--push` là hai chiến lược output khác nhau?

Với một builder `docker-container`:

- `--load`: nạp output image vào local Engine image store trong những định dạng/khả năng được hỗ trợ. **Single-platform image** là đường đi dễ hiểu nhất.
- `--push`: xuất image/manifests/layers tới một **registry**, có thể publish một **image index multi-platform**.
- Nếu chạy multi-platform `--load`, kết quả phụ thuộc image store/driver. **Classic Docker image store không hỗ trợ nạp một multi-platform index theo mọi cấu hình**, trong khi containerd image store mới có khả năng khác; không mặc định một lệnh `--load` hai platform hoạt động trên mọi Engine.
- Nếu không khai báo output với `docker-container` driver, build artifacts có thể chỉ nằm trong builder cache và không xuất hiện như image có thể chạy ở local Engine.

Cho nên phần publish dùng **`--push` tới registry lab** để có thể kiểm tra index như người dùng thật.

### 13.2 Chọn image reference thật và đăng nhập

Trong ví dụ, tag mẫu:

```text
registry.example.invalid/team/dualarch-lab-013:lab-013
```

`registry.example.invalid` là placeholder; phải thay bằng registry thật có TLS, account và repository thử nghiệm.

Quy trình preflight:

1. Kiểm tra registry hostname/repository đã được cấp quyền.
2. Bảo đảm tag `lab-013` không đang được release khác sử dụng.
3. Xác minh CI/registry credentials có quyền **push đúng repository** nhưng không có quyền quản trị toàn registry.
4. Kiểm tra registry hỗ trợ OCI image index/Docker manifest list.
5. Chuẩn bị network/firewall và image retention để giữ index cùng child manifests.
6. Đảm bảo không push secrets/credential vào image hoặc logs.

Ví dụ cú pháp khi có registry lab thật:

```bash
# IMAGE_REF phải được THAY bằng image ref thuộc registry/repo bạn sở hữu.
IMAGE_REF="registry.example.invalid/team/dualarch-lab-013:lab-013"

# Chỉ minh họa đăng nhập. Nhập credential theo secret provider/CLI
# trong môi trường đã được phê duyệt, không viết password vào command history.
docker login registry.example.invalid
```

Cách `docker login` cụ thể thay đổi theo registry/CI; thường nên dùng short-lived token qua stdin/credential helper, không hardcode token trong bài, Dockerfile hoặc pipeline logs.

### 13.3 Build cả hai platform trong một lần

Sau khi thay IMAGE_REF/đã login đúng repository:

```bash
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/amd64,linux/arm64 \
  --build-arg APP_VERSION=lab-013 \
  --tag "$IMAGE_REF" \
  --push \
  .
```

**Đừng chạy với placeholder.** Với Dockerfile đã soạn, BuildKit tạo hai variants:

- AMD64: binary `GOARCH=amd64`, final image descriptor `linux/amd64`.
- ARM64: binary `GOARCH=arm64`, final image descriptor `linux/arm64`.

Buildx push các image manifests/layers và tạo index phù hợp registry/exporter. Nếu builder/toolchain có thể xuất provenance/attestations theo config, có thể có thêm descriptors phụ.

### 13.4 Ghi lại source và image ref

Một release record lab tối thiểu:

```text
source_commit: <git commit or lab snapshot identifier>
dockerfile: <reviewed Dockerfile version>
go_toolchain: golang:1.25-alpine (lab; production pin digest)
buildx_builder: dualarch-builder-013
build_platform: <actual worker architecture>
target_platforms: linux/amd64,linux/arm64
app_version: lab-013
image_ref: <actual registry ref>
image_index_digest: <from registry inspection>
amd64_child_manifest_digest: <from index>
arm64_child_manifest_digest: <from index>
test_amd64_native: <PASS/FAIL/NOT_RUN>
test_arm64_native: <PASS/FAIL/NOT_RUN>
test_arm64_emulated: <PASS/FAIL/NOT_RUN>
```

Không điền `PASS` cho native ARM64 nếu chỉ dùng QEMU, dù output `/info` đúng. Mỗi nguồn test có host/OS/architecture riêng.

## 14. Lab D — Kiểm tra image index và hai child manifests ở registry

### 14.1 Inspect image ref ngay sau push

```bash
# IMAGE_REF là biến đã trỏ tới registry lab thật.
docker buildx imagetools inspect "$IMAGE_REF"
```

Một output đúng cần có hai platform entries thực:

```text
linux/amd64
linux/arm64
```

Output thật còn có media types, manifests, digests, annotations và có thể các provenance descriptors. **Đừng hardcode phần trình bày** vì Buildx versions có thể thay đổi cách hiển thị.

### 14.2 Xem raw OCI index/manifest list

```bash
docker buildx imagetools inspect --raw "$IMAGE_REF"
```

Khi registry trả một **index**, JSON có các trường về media type và `manifests`. Ví dụ **cấu trúc rút gọn minh họa**:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<amd64-child-manifest-digest>",
      "platform": {"os": "linux", "architecture": "amd64"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<arm64-child-manifest-digest>",
      "platform": {"os": "linux", "architecture": "arm64"}
    }
  ]
}
```

Đây không phải JSON có digest hợp lệ để push/pull; các digest values là placeholders. Registry có thể dùng **Docker manifest list media type** thay vì OCI index, và có thể chứa thêm attestation descriptors. Hãy dựa vào **platform descriptors và manifest data thật**, không đòi media type phải giống đúng ví dụ này.

### 14.3 Trường nào phải được kiểm chứng?

- Có `schemaVersion: 2` theo format phù hợp.
- Root object là **index/manifest list** cho release multi-platform.
- Có ít nhất **một runnable image manifest** cho `linux/amd64`.
- Có ít nhất **một runnable image manifest** cho `linux/arm64`.
- Mỗi child manifest có digest chuẩn `sha256:...` hợp lệ.
- Không bị ghi đè tag thành single-platform manifest do một pipeline khác.
- Các manifest child/layers có thể pull bởi runner/node theo quyền.
- Nếu có provenance entries không chạy được, phân loại chúng **khác** runnable platforms.

Không chấp nhận output `imagetools inspect` chỉ có `linux/amd64` rồi gọi là "đa kiến trúc".

### 14.4 Dùng digest thay vì tag cho release

Sau khi registry phản hồi **index digest thật**, một production deployment có thể tham chiếu:

```text
registry.example.invalid/team/dualarch-lab-013@sha256:<actual-index-digest>
```

Khi dùng index digest ở những nodes khác nhau, registry/daemon có thể chọn child manifest phù hợp platform. Nhưng **trước khi triển khai**, xác minh cả platforms, runtime compatibility và registry access.

Giữ release record rõ cả **index digest** và **child digest**. Chỉ ghi tag `lab-013` không đủ nếu tag có thể bị overwrite.

### 14.5 Vì sao `docker image inspect` không thay `imagetools inspect`?

`docker image inspect dualarch-lab-013:amd64` đọc image metadata trong **local daemon**. Nó không chứng minh một tag ở remote registry hiện trỏ tới index chứa cả hai platforms.

`imagetools inspect "$IMAGE_REF"` đọc metadata của **registry reference**. Nó không tự chứng minh binary bên trong child manifest thực sự thực thi trên CPU thật.

Hai lệnh kiểm tra **những đối tượng khác nhau**, cả hai đều cần thiết trong quá trình nghiệm thu.

### 14.6 Test pull theo platform trên đúng Engine

Trên **AMD64 Engine** đã cấp quyền:

```bash
docker pull --platform linux/amd64 "$IMAGE_REF"

docker image inspect \
  --format '{{.Os}}/{{.Architecture}} {{.Id}}' \
  "$IMAGE_REF"
```

Trên **ARM64 Engine** đã cấp quyền:

```bash
docker pull --platform linux/arm64 "$IMAGE_REF"

docker image inspect \
  --format '{{.Os}}/{{.Architecture}} {{.Id}}' \
  "$IMAGE_REF"
```

Nếu cả hai lệnh thực hiện ở **hai daemons khác nhau**, cùng tag có thể được pull thành platform-specific local image đúng cho daemon đó. Nếu cố pull hai platforms nối tiếp **vào một classic local image store cùng tag**, tag có thể bị thay reference và kiểm tra sau cùng không đại diện cho cả hai platform cùng lúc. Tránh kết luận sai bằng cách test trên **hai daemons/contexts độc lập** hoặc inspect manifest index ở registry.

## 15. Lab E — Kiểm thử runtime native trên hai CPU architectures

### 15.1 Vì sao đây là bước không thể thay bằng image index?

Image index có thể ghi đúng platform nhưng binary/app vẫn lỗi. Smoke test trả lời:

- Container start được hay `exec format error`?
- Ứng dụng có bind đúng port/container interface?
- `/live` và `/ready` hoạt động?
- `/info` trả `goarch` và `goos` đúng?
- Binary có đúng version/release?
- Process có chạy non-root và không cần ghi root filesystem?
- Khi nhận SIGTERM container có thể thoát mềm?
- Có lỗi platform-specific ở logs?

### 15.2 Bảng tổ chức runner

| Bài test | Engine cần dùng | Image variant | Bằng chứng |
| --- | --- | --- | --- |
| AMD64 native | Linux AMD64 worker/VM | `linux/amd64` | `uname -m` tương ứng x86_64, `/info goarch=amd64` |
| ARM64 native | Linux ARM64 worker/VM | `linux/arm64` | `uname -m` tương ứng aarch64, `/info goarch=arm64` |
| ARM64 emulated | Linux AMD64 + QEMU/binfmt | `linux/arm64` | Ghi nhãn **EMULATED**, không dùng thay native sign-off |
| AMD64 emulated | Linux ARM64 + QEMU/binfmt | `linux/amd64` | Ghi nhãn **EMULATED** |
| Registry inspection | Bất kỳ client có registry access | Image index | Có hai child manifests đúng |

### 15.3 Quy trình runtime trên mỗi host native

Thực hiện trên **mỗi Engine native** riêng, sau khi pull đúng platform từ registry:

```bash
# Ví dụ trên host AMD64: thay platform cho host ARM64.
docker run -d \
  --name dualarch-app-lab-013 \
  --platform linux/amd64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  "$IMAGE_REF"

curl -fsS http://127.0.0.1:18093/live
curl -fsS http://127.0.0.1:18093/ready
curl -fsS http://127.0.0.1:18093/info

docker logs --tail=40 dualarch-app-lab-013
```

Trên ARM64 host, thay thành `--platform linux/arm64` và kiểm tra kết quả `goarch=arm64`. Test được gọi trên **máy/terminal tương ứng Engine host**; nếu Docker CLI điều khiển remote daemon, `localhost` của terminal client không tự là `localhost` của remote host.

### 15.4 Có thể kiểm tra response tự động không dùng `jq`

Một kiểm tra đơn giản, sau khi bảo đảm endpoint reachable:

```bash
# Trên AMD64 native host:
curl -fsS http://127.0.0.1:18093/info \
  | grep -F '"goarch":"amd64"'

# Trên ARM64 native host:
curl -fsS http://127.0.0.1:18093/info \
  | grep -F '"goarch":"arm64"'
```

**Chỉ chạy dòng phù hợp với host thực**, không chạy đồng thời cả hai trên một runtime rồi mong cả hai PASS. Go JSON encoder có thể thay cách format khi code thay đổi; CI production nên parse JSON có cấu trúc và kiểm tra thêm `version`/`goos`.

### 15.5 Kiểm tra image thực đang chạy

```bash
docker inspect \
  --format '{{.Config.Image}} {{.Image}} {{.State.Status}} {{.State.Running}}' \
  dualarch-app-lab-013
```

Những trường này giúp xác định image ref và config digest trong daemon. Đối chiếu với release record và registry manifest/index. Không dùng một container đang chạy từ tag cũ rồi khẳng định image mới đã được thử.

### 15.6 Test stop/graceful shutdown

```bash
docker stop --timeout 30 dualarch-app-lab-013
docker logs --tail=50 dualarch-app-lab-013
docker inspect \
  --format '{{.State.Status}} {{.State.ExitCode}}' \
  dualarch-app-lab-013
```

Ứng dụng Go có handler SIGTERM và `http.Server.Shutdown`, nên nếu không có requests/điều kiện bất thường, thường thoát trong thời gian ngắn với log `shutdown completed`. Đây là smoke test lifecycle, chưa chứng minh chịu tải tốt hay long-lived connections được drain an toàn.

Sau khi xác nhận đúng container lab:

```bash
docker rm dualarch-app-lab-013
```

Không chạy cleanup trên container production chỉ để lấy log SIGTERM.

### 15.7 Báo cáo PASS đúng mức

Ví dụ report:

```text
AMD64 build                  PASS
ARM64 build                  PASS
Registry index contains both PASS
AMD64 native runtime         PASS
ARM64 native runtime         NOT_RUN
ARM64 emulated runtime       PASS
Release ready for ARM64      NO (needs native ARM64 test)
```

Đây là ví dụ **minh họa cách ghi trung thực**, không phải kết quả của bài viết. Một pipeline có thể đánh dấu **BUILD/PUBLISH PASS** và vẫn ghi **RELEASE BLOCKED** vì thiếu native ARM64 runtime validation.

## 16. Debug đúng loại lỗi khi chạy không được trên một kiến trúc

### 16.1 `exec format error`

Triệu chứng:

```text
exec /app: exec format error
```

Nguyên nhân có thể:

- ARM64 binary chạy native trên AMD64 mà không có emulation.
- AMD64 binary bị đưa vào image manifest ghi ARM64.
- Dockerfile build app theo build host thay vì `TARGETARCH`.
- File `ENTRYPOINT` là script có shebang sai/CRLF hoặc interpreter không tồn tại.
- Registry/daemon chọn sai platform/tag.
- Binary không phải Linux executable hợp lệ.

**Runbook:**

1. `docker image inspect`: OS/architecture của image local.
2. `imagetools inspect`: child manifest của registry.
3. `docker context show`: đúng daemon chưa?
4. `uname -m` trên host thực, hoặc host information từ remote daemon.
5. Xác minh Dockerfile `ARG TARGETARCH` và `GOARCH=$TARGETARCH`.
6. Nếu cross-CPU test, xác minh emulation registration hoặc dùng native runner.
7. Rebuild với source/toolchain đã xác minh, không ép `--privileged` để “chữa” executable sai.

### 16.2 `no matching manifest for linux/arm64`

Triệu chứng:

```text
no matching manifest for linux/arm64 in the manifest list entries
```

Có thể do registry reference **chỉ chứa AMD64**. Kiểm tra:

```bash
docker buildx imagetools inspect "$IMAGE_REF"
```

Nếu index thiếu ARM64:

- Kiểm tra lệnh build đã có `--platform linux/amd64,linux/arm64`.
- Có dùng `--push` ra đúng repository/tag chưa?
- Có pipeline khác push một single-platform image vào cùng tag sau đó không?
- Có build stage hoặc base image không hỗ trợ ARM64 không?
- Registry có hỗ trợ format multi-platform không?

Không “chữa” bằng cách xóa `--platform` trong deployment nếu runtime thực là ARM64: có thể lấy sai artifact.

### 16.3 Base image không có bản ARM64

Ví dụ:

```text
failed to solve: ... no match for platform in manifest
```

Có thể image `FROM` của một stage không có child manifest cho target platform. Với mẫu `FROM --platform=$BUILDPLATFORM golang:1.25-alpine`, **builder base** cần platform của build worker. Final `scratch` là empty base. Với Dockerfile thực có thêm `FROM vendor/image:tag` ở target stage, image đó cũng phải hỗ trợ target platform.

Cách sửa: chọn base image có platforms phù hợp, pin digest/scan version, hoặc build native dependencies theo từng architecture. Không tự đổi platform metadata bằng lệnh `imagetools create` nếu binary/layers không khớp.

### 16.4 QEMU có thể làm chậm, crash hoặc khác native

Emulation hữu ích nhưng có thể:

- Chậm khi chạy compiler/package manager ở target stage.
- Gặp hạn chế syscall/instruction.
- Tăng timeouts ở CI.
- Không mô phỏng CPU flags/performance đặc trưng.
- Che lỗi chỉ xảy ra trên actual ARM64 hardware.

Trong lab Go, build stage native nên không cần emulation **để cross-compile**. Nếu test runtime ARM64 trên AMD64 qua QEMU, ghi rõ `emulated` và lập kế hoạch native test.

### 16.5 Lỗi `no such file or directory` dù binary tồn tại

Với Linux executable dynamic, kernel có thể báo “not found” khi **ELF interpreter/loader** được binary khai báo không có trong image, dù đường dẫn `/app` tồn tại.

Trong bài này `CGO_ENABLED=0` giúp tránh phụ thuộc libc với Go standard library; nhưng ứng dụng khác dùng CGO/openssl/native modules cần runtime libraries phù hợp.

Không sao chép binary vào `scratch` rồi mặc định mọi app đều chạy. Khi cần debug binary, dùng build-stage tools hoặc một container debug với quyền/volume phù hợp trên lab; `scratch` không có shell.

### 16.6 Lỗi BuildKit cache hoặc platform bị nhầm

Khi Dockerfile có:

```dockerfile
ARG TARGETARCH
RUN echo "$TARGETARCH"
```

mỗi target platform có thể có build args/cache keys khác nhau, nhưng cache không phải nguồn duy nhất xác minh binary output. Với build tối ưu, một số steps có thể tái sử dụng giữa platforms nếu nội dung giống nhau; điều này không tự là bug.

Nếu nghi cache không đúng:

- Kiểm tra Dockerfile `ARG` scope.
- Xem build logs và target platform.
- Xem image config `Architecture`.
- Thử rebuild có kiểm soát trên lab bằng `--no-cache` để so kết quả.
- Không chạy `docker builder prune -a` trên runner shared để reset toàn bộ cache.

## 17. CI/CD: tự động hóa build và publish image hai kiến trúc

### 17.1 Mô hình pipeline đúng

```mermaid
flowchart TD
    SRC["Reviewed source commit"] --> TEST["Unit/lint/secret checks"]
    TEST --> BUILD["Buildx two-platform build"]
    BUILD --> INDEX["Push OCI image index"]
    INDEX --> VERIFY["Inspect index: amd64 + arm64"]
    VERIFY --> A["Native AMD64 runtime smoke"]
    VERIFY --> B["Native ARM64 runtime smoke"]
    A --> GATE{"All required checks PASS?"}
    B --> GATE
    GATE -->|"Có"| PROMOTE["Record/pin release digest"]
    GATE -->|"Không"| BLOCK["Release blocked / investigate"]
    PROMOTE --> DEPLOY["Deploy digest to approved environment"]
    DEPLOY --> MON["Runtime monitoring + rollback readiness"]
```

Một CI job build multiarch **không nhất thiết** phải chạy runtime tests trên mọi platform ngay trong cùng job. Có thể phân tách build/push và test jobs trên runners tương ứng, nhưng phải đảm bảo chúng cùng kiểm tra **một immutable image digest**, không bị thay tag giữa các bước.

### 17.2 GitHub Actions tham khảo

File `.github/workflows/multiarch.yml`, ví dụ cho repository thuộc quyền sở hữu, với repository name viết thường phù hợp GHCR:

```yaml
name: dualarch-image

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  packages: write

jobs:
  build-and-publish:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout exact commit
        uses: actions/checkout@v4

      # QEMU giúp emulation khi cần; Dockerfile Go ở bài có native build stage.
      - name: Prepare QEMU when required
        uses: docker/setup-qemu-action@v3

      - name: Prepare Buildx
        uses: docker/setup-buildx-action@v3

      - name: Login to GHCR
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push both platforms
        id: publish
        uses: docker/build-push-action@v6
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ghcr.io/${{ github.repository }}:sha-${{ github.sha }}
          build-args: |
            APP_VERSION=${{ github.sha }}
          provenance: true

      - name: Inspect multi-platform image index
        run: |
          docker buildx imagetools inspect \
            "ghcr.io/${{ github.repository }}:sha-${{ github.sha }}"
```

**Đây là template để học, không phải pipeline release hoàn chỉnh:** workflow không tự chạy native ARM64 smoke test, và action `inspect` chỉ in evidence chứ chưa tự assert đủ hai platforms. Cần policy gate riêng trước khi production deploy.

### 17.3 Những điểm cần hardening CI

- Chỉ push từ **protected/trusted refs**; untrusted pull requests không được cấp registry write credentials.
- Pin GitHub Actions bằng **commit SHA đã kiểm chứng** trong hệ thống yêu cầu supply-chain hardening, không chỉ major tags.
- Pin base image/toolchain digests và provenance policy; version tags có thể mutable.
- Dùng `GITHUB_TOKEN`/OIDC ở scope hẹp phù hợp registry/package permissions.
- Không truyền secrets qua `ARG`/`ENV` hoặc in nguyên environment vào logs.
- Giới hạn cache read/write của untrusted branches; không cho PR ghi vào trusted release cache.
- Kiểm tra registry image index sau push và lưu **index digest** làm artifact.
- Có native ARM64 job/runner để đạt native ARM64 acceptance.
- Scan SBOM/vulnerabilities theo policy cho cả hai manifests và base dependencies.
- Verify signature/provenance trước deploy nếu tổ chức dùng signing/admission controls.
- Có release promotion/rollback theo immutable digest, không tự deploy mutable tag.

### 17.4 Native ARM64 testing trong CI cần một runner thực

Một job có thể sử dụng runner labels tương ứng với ARM64, ví dụ trong tổ chức đã đăng ký **self-hosted ARM64 runner**. Tuy nhiên, không copy tên runner từ tutorial rồi giả định hệ thống có sẵn. Runner phải:

- Là Linux/ARM64 thật hoặc managed ARM64 instance phù hợp.
- Có Docker Engine/runtime được cấp quyền và isolated image store.
- Có network reach registry để pull đúng index digest.
- Không truy cập production Docker socket khi chạy untrusted source.
- Chạy cùng smoke suite với AMD64 runner.
- Đưa logs/results về CI với thông tin platform và digest.

Nếu chưa có native ARM64 runner, CI có thể đạt **Build + index verification** nhưng phải ghi **ARM64 runtime NOT_RUN** trước khi release.

### 17.5 Đừng nhầm multi-platform build với multi-platform tests

Một số template chỉ:

```yaml
platforms: linux/amd64,linux/arm64
push: true
```

và báo job xanh. Đây là **build pipeline**, không tự thực thi application binary trên ARM64 native. Nếu tổ chức cần khẳng định runtime performance/compatibility, phải thêm native tests ở downstream stage. Emulation có thể là bước sớm để phát hiện lỗi rõ ràng, không phải điều kiện nghiệm thu cuối của mọi workload.

## 18. Image security, provenance và SBOM theo từng platform

### 18.1 Multiarch làm tăng số artifacts phải kiểm soát

Một index có hai manifests có thể bao gồm:

- Hai image configs.
- Các tập binary layers khác nhau.
- Base images/libraries khác nhau theo architecture.
- Vulnerabilities khác nhau giữa AMD64 và ARM64.
- Provenance/SBOM attestations ở cấp manifest hoặc index tùy exporter.
- Chênh lệch behavior/performance do runtime.

Không chỉ quét `linux/amd64` rồi khẳng định cả release an toàn. Scan policy cần biết scanner có **resolve index và kiểm tra từng platform** hay không.

### 18.2 Build provenance nên gắn với source và builder

Một release record tốt gồm:

- Git commit/source digest.
- Dockerfile và `go.mod`/lockfile.
- Toolchain/base digest.
- Buildx/BuildKit versions và builder identity.
- Target platforms.
- Build args không chứa secrets.
- Build timestamp/CI job ID theo policy.
- Registry index và child manifest digests.
- SBOM, scan results, attestations/signatures.
- Native runtime tests với host architecture.
- Approved deployment environment.

Nếu cùng tag có ARM64 binary build từ commit khác AMD64, cần coi đó là **release integrity failure** dù cả hai chạy được.

### 18.3 SBOM không thay runtime kiểm thử

SBOM liệt kê phần mềm/dependencies theo khả năng công cụ; nó không chứng minh:

- Binary đúng instruction set.
- Image metadata đúng.
- App bind port đúng.
- TLS/DB behavior đúng.
- Không có error ở ARM64 CPU thật.
- Không có credentials đã bị lộ qua logs/cache.
- Recovery/rollout đáp ứng RTO.

SBOM và provenance là **bằng chứng nguồn gốc/bảo mật**, còn runtime tests là **bằng chứng vận hành**. Hai lớp bổ sung cho nhau.

### 18.4 Không cho builder full host quyền nếu chỉ cần build

BuildKit/Buildx có nhiều driver/builder topologies. Một job có Docker Engine host socket có thể điều khiển daemon rất mạnh; DinD rootful thường cần privileged container; remote/rootless builders có quyền và rủi ro khác nhau.

Khi thiết kế CI:

- Phân tách trusted release và untrusted PR.
- Không mount production Docker socket vào build runner.
- Quản lý credentials registry theo repository scope.
- Không expose Docker daemon TCP không TLS trên mạng untrusted.
- Cân nhắc ephemeral VMs/native builders nếu build source không tin cậy.
- Giám sát disk/cache và cleanup theo owner.
- Không dùng `docker system prune -a --volumes` trên shared daemon.

Multiarch build không phải lý do để bỏ các nguyên tắc bảo mật này.

## 19. Cache, reproducibility và tối ưu bản dựng đa kiến trúc

### 19.1 Build cache có thể được chia sẻ một phần

Với Dockerfile này:

- `COPY go.mod` và `COPY main.go` mang source giống nhau.
- Build stage có `BUILDPLATFORM` và compiler run step phụ thuộc `TARGETARCH`.
- Binary AMD64/ARM64 sẽ khác nhau.
- Final image configs/platform metadata khác nhau.
- Một số layer steps có thể cache/reuse nếu content phù hợp.

**Không bắt buộc mỗi platform đều có full independent cache từ đầu**, cũng không kỳ vọng cùng một compiled layer cho hai kiến trúc.

### 19.2 Vì sao Dockerfile multi-stage giúp giảm kích thước?

Nếu runtime stage dùng `golang:1.25-alpine`, image chứa compiler/toolchain, source hoặc dependencies không cần thiết khi chạy app. Với `FROM scratch`, runtime chỉ chứa Go binary. Điều này:

- Giảm kích thước kéo image trong nhiều trường hợp.
- Giảm attack surface từ package manager/shell/toolchain.
- Giảm số packages cần patch trong runtime.
- Tăng đòi hỏi quan sát từ bên ngoài vì image không có debug tools.

Kích thước thực phải đo, không tự gán con số MB cố định. Một image nhỏ chưa chắc luôn an toàn hơn nếu thiếu cập nhật binary hoặc hardening runtime.

### 19.3 Làm sao giảm cache invalidation?

- Copy `go.mod` trước source để tách dependency stage khi có dependencies ngoài.
- Dùng `.dockerignore` loại temporary/generated files.
- Pin toolchain/base digests.
- Không dùng timestamp/random build args làm mỗi build invalid cache nếu không cần.
- Với dependencies Go lớn, xem BuildKit cache mounts cho Go build/module caches theo trust boundary.
- Dùng remote/registry cache với ACL khi build trên ephemeral runners.
- Đo build time theo từng platform, không dựa vào một lần cold cache.
- Ghi rõ native vs emulated build workers.

### 19.4 Registry cache có tính bảo mật riêng

Ví dụ BuildKit hỗ trợ cache export/import với registry:

```bash
# Template, yêu cầu registry thật, quyền riêng, exporter được hỗ trợ.
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/amd64,linux/arm64 \
  --cache-from type=registry,ref=registry.example.invalid/team/dualarch-lab-013:buildcache \
  --cache-to type=registry,ref=registry.example.invalid/team/dualarch-lab-013:buildcache,mode=max \
  --tag "$IMAGE_REF" \
  --push \
  .
```

Không chạy với placeholders. `mode=max` có thể export intermediate build results; nếu Dockerfile ghi secrets vào layer, remote cache có thể chứa chúng. Tách cache refs cho trusted releases và untrusted PRs, có retention/ACL, và không để PR poison trusted release cache.

### 19.5 Build context, platform và digest

Một build đáng tái lập cần kiểm soát:

- Source commit.
- Toolchain version/digest.
- Base image digest.
- Dockerfile frontend/BuildKit version.
- Dependency versions.
- Build args.
- Target platform.
- Timestamps/build metadata khi yêu cầu bit-for-bit reproducibility.
- Registry compression/exporter settings ảnh hưởng manifest/layers.
- Provenance/attestation outputs.

`-trimpath` giúp giảm thông tin đường dẫn trong Go binary nhưng **không tự bảo đảm mọi digest giống nhau ở mọi lần build**. Reproducibility phải được đo/kiểm chứng ở đúng cấp artifact.

## 20. Triển khai multi-platform image vào Compose, Swarm hoặc Kubernetes

### 20.1 Standalone Compose ở một Engine

Ví dụ cấu hình sau khi registry đã có image index thật:

```yaml
name: dualarch-app-lab-013

services:
  app:
    # Thay bằng image index digest thật.
    image: registry.example.invalid/team/dualarch-lab-013@sha256:<actual-index-digest>
    ports:
      - "127.0.0.1:18093:8080"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      # scratch không có shell/curl; probe phải dùng cơ chế phù hợp.
      # Không đặt test ["CMD", "curl", ...] ở image scratch này.
      disable: true
```

**Đây là YAML tham khảo, không chạy với digest placeholder.** Docker Compose khi pull theo image index có thể chọn child manifest phù hợp với Docker Engine platform. Nếu cố ghi `platform: linux/amd64` trên ARM64 host, bạn đang ép chọn AMD64 variant, có thể yêu cầu emulator hoặc fail.

Với final image `scratch` không có shell/curl, dùng external HTTP probing hoặc một runtime image có healthcheck binary chuyên dụng. Có thể tự viết `/app --healthcheck` nếu app hỗ trợ, nhưng lab hiện tại không có chế độ CLI đó.

### 20.2 Swarm với nhiều node CPU architectures

Nếu cluster Swarm có cả AMD64 và ARM64 nodes, một **image index** giúp các nodes chọn compatible child image **khi được Engine/runtime hỗ trợ**. Nhưng người vận hành vẫn phải:

- Xác minh image index có đúng platforms.
- Kiểm tra mỗi node có registry/network access.
- Không kỳ vọng Swarm tự build khi image thiếu.
- Thiết kế placement/resource constraints phù hợp.
- Đảm bảo app có behavior giống nhau trên cả architectures.
- Có rollback release digest và healthchecks phù hợp.
- Theo dõi task failures ở từng node/CPU type.
- Không sử dụng một image tag mutable làm chứng cứ rollout thành công.

Nếu một service cần tính năng CPU chỉ có trên node đặc biệt, thêm node labels/constraints thay vì đặt `linux/arm64` là đủ.

### 20.3 Kubernetes mixed-architecture cluster

Với Kubernetes, image multiarch index cũng cho phép container runtime trên node pull child manifest theo platform tương ứng. Tuy nhiên Kubernetes scheduler và runtime **không thay thế kiểm thử compatibility**.

Các vấn đề cần xem:

- Node `kubernetes.io/arch` labels và các node selectors/affinity nếu cần.
- Image index chứa architecture thực.
- Application binaries và dynamic libs.
- Node taints/tolerations, capacity và zones.
- Admission policies/image signatures.
- Readiness/liveness probes.
- Persistent data/sessions không gắn riêng một CPU node.
- Rollout/canary giữa architectures.
- Runtime logs/metrics theo node architecture.

Không ép `nodeSelector: kubernetes.io/arch: amd64` trong workload muốn chạy cả ARM64; nếu có selector thì đó là quyết định placement có chủ đích và cần được review.

### 20.4 Deploy theo index digest và theo child digest khác nhau

**Index digest:** chung release; runtime có thể chọn child manifest theo platform.

**Child manifest digest:** cụ thể architecture; dùng khi muốn pin đúng một variant theo thiết kế, nhưng không phù hợp để mọi nodes nhiều kiến trúc dùng chung nếu child chỉ dành cho một platform.

Khi audit rollout, ghi index digest ở release-level và child digest/local image ID trên từng node nếu cần. **Đừng xem hai loại digest khác nhau là có supply-chain tampering mặc định**.

## 21. Troubleshooting: bảng tình huống tổng hợp

| Triệu chứng | Khả năng | Chứng cứ đầu tiên | Hướng xử lý |
| --- | --- | --- | --- |
| `docker buildx: command not found` | Buildx plugin không có/CLI sai | `docker buildx version` | Cài/sử dụng Docker Buildx được hỗ trợ trên lab |
| `Cannot connect to Docker daemon` | Sai context/daemon/socket quyền | `docker context show`, `docker version` | Chọn đúng Engine; không mở API 2375 bừa |
| Builder không start | Image pull, permission, disk, BuildKit lỗi | `docker buildx inspect --bootstrap` | Kiểm tra host, storage, registry |
| Builder không liệt kê arm64 | Thiếu emulator/native worker hoặc worker setup | `buildx inspect`, Dockerfile | Dùng cross-compiler đúng hoặc native ARM64 builder |
| `RUN go build` fail undefined TARGETARCH | Quên ARG trong stage, BuildKit không cấp | Dockerfile build stage | Khai báo `ARG TARGETARCH`, xác minh context |
| Cả hai images báo amd64 | GOARCH bị hardcode hoặc stage sai platform | `image inspect`, Dockerfile ARG | Dùng `TARGETARCH` trong compiler; rebuild |
| ARM64 image `exec format error` | Binary amd64, no emulation hoặc metadata sai | Image config, runner architecture | Xác minh binary, dùng native ARM64 hoặc emulator |
| `no matching manifest for linux/arm64` | Registry index thiếu ARM64 | `imagetools inspect` | Push cả hai platform đúng tag/repo |
| Go compile lỗi CGO | Cross linking native libs | Logs, env CGO_ENABLED | Với lab dùng CGO=0; production dùng toolchain/native builder phù hợp |
| Runtime `/app` not found dù COPY thành công | Dynamic interpreter không có | Binary/toolchain deps | Build static đúng hoặc thêm runtime libs |
| `scratch` không có `sh` | Minimal image là chủ đích | Dockerfile final stage | Debug từ bên ngoài hoặc có debug image |
| HTTP curl refused | App chưa listen, port mapping, wrong host | Logs, inspect ports | Kiểm tra app bind :8080 và container running |
| Remote context localhost curl fail | Port được publish trên daemon remote | Docker context, daemon IP | Test từ remote host hoặc network hợp lệ |
| `/info` trả đúng arm64 nhưng host amd64 | QEMU emulation | Host uname, runner provenance | Ghi EMULATED, cần native ARM64 test |
| Output AMD64/ARM64 version khác | Build args/source lệch | Build record và /info | Build từ cùng commit/version |
| Docker image inspect không thấy image | Buildx không có `--load`/output | Build logs, builder driver | Load single platform hoặc push registry |
| `--load` hai platforms fail | Classic image store không hỗ trợ index | Engine image store/buildx driver | Dùng `--push` hoặc containerd store nếu được hỗ trợ |
| Push bị denied | Registry auth/repo scope sai | Registry login, endpoint | Dùng least-privilege token đúng repo |
| Tag registry chỉ có amd64 sau build multiarch | Job khác overwrite tag, push sai ref | `imagetools inspect`, registry audit | Pin index digest, dùng immutable release tags |
| Registry có unknown/unknown platform | Provenance attestation descriptors | `--raw` media types/annotations | Phân biệt attestation và runnable manifest |
| Dockerfile `FROM` không có ARM64 | Upstream image thiếu variant | Registry inspect base ref | Đổi approved base hoặc worker strategy |
| Multiarch build quá chậm | Emulated `RUN`, cold cache, network | Build timings và stages | Native build stage/cross compile/cache |
| Host disk đầy vì builders | Buildx cache và image store | `docker system df -v`/`buildx du` | Dọn theo owner, không prune shared daemon |
| CI job xanh nhưng ARM64 runtime crash | Chỉ test build/index | CI test matrix | Thêm native ARM64 smoke |
| Image metadata đúng nhưng binary sai | Artifact được gắn platform sai | Binary inspect/runtime test | Rebuild; không tự sửa descriptor |
| File permission denied ở `scratch` | USER non-root cần writable dirs | Logs, mounts | Đặt ownership/tmpfs/volume hợp lệ |
| TLS/CA lỗi khi app gọi HTTPS | Scratch thiếu CA store | App outbound TLS logs | Bổ sung CA bundle/dùng runtime image phù hợp |
| Build context rất lớn | Thiếu `.dockerignore` | Build logs/context files | Giảm context, bỏ secrets/temp |
| App SIGTERM không thoát | Signal handler/long connection | Container logs/stop timeline | Graceful deadline/timeout đúng |
| Multiarch scan chỉ thấy một platform | Scanner không traverse index | Scan config + raw index | Quét từng child manifest nếu policy yêu cầu |
| Registry digest đổi giữa jobs | Mutable tag/attestations/exporter | Source/release record | Pin digest, quản lý provenance |
| Kubernetes ARM64 Pods Pending | Node scheduling/taints/capacity | Pod events, node labels | Sửa placement/capacity policy |
| Swarm ARM64 task không start | Image variant thiếu hoặc incompatible | `service ps --no-trunc` | Kiểm tra index và node platform |
| QEMU helper cần privileged | Host kernel binfmt registration | Runner security policy | Dùng native platform hoặc lab riêng, không nới production |

### 21.1 Không sửa triệu chứng bằng quyền quá rộng

Khi image ARM64 bị `exec format error`, thêm `--privileged` không làm CPU instruction set thay đổi. Khi registry chỉ có AMD64, restart container liên tục không tạo child manifest ARM64. Khi Buildx thiếu output, `docker system prune` không giúp image xuất hiện. **Sửa đúng tầng: compiler/binary, metadata, registry, runtime hoặc network**.

## 22. Runbook xác minh phát hành image đa kiến trúc

### 22.1 Trước build

```text
[ ] Xác nhận Docker context và builder là môi trường được phép
[ ] Source commit và Dockerfile đã review
[ ] Go toolchain/base image version và digest được kiểm soát
[ ] Không có secret trong context/build args
[ ] Đủ disk, CPU/RAM và registry access
[ ] Cấu hình TARGETOS/TARGETARCH đúng scope
[ ] Đã biết target linux/amd64 + linux/arm64
[ ] Có nơi chạy native runtime test cho cả hai, hoặc ghi rõ giới hạn
```

### 22.2 Sau build riêng từng platform

```text
[ ] Build AMD64 thành công, metadata linux/amd64
[ ] Build ARM64 thành công, metadata linux/arm64
[ ] Binary GOARCH khác nhau theo platform
[ ] APP_VERSION khớp một release
[ ] Không dùng dấu thành công từ Buildx để thay native runtime test
[ ] Builder cache không có quyền đọc/ghi chung bất hợp lý
```

### 22.3 Sau push registry

```text
[ ] Image index/manifest list tồn tại với một ref
[ ] Child linux/amd64 và linux/arm64 có digest đúng
[ ] Attestation descriptors được phân loại riêng
[ ] Index digest thật đã ghi release record
[ ] Image không bị tag khác ghi đè bất ngờ
[ ] Registry policy/retention đủ cho rollback
[ ] CI metadata gắn với source commit/toolchain
```

### 22.4 Trước deploy

```text
[ ] AMD64 native smoke test PASS hoặc được chặn
[ ] ARM64 native smoke test PASS hoặc được chặn
[ ] Emulated tests được gắn nhãn đúng
[ ] Runtime image không cần root/shell và có signal handling
[ ] Platform-specific CVE/SBOM checks đạt theo policy
[ ] Deploy dùng index digest hoặc child digest có chủ đích
[ ] Nodes có thể pull registry/artifact
[ ] Rollout/rollback readiness và capacity đã review
```

### 22.5 Sau deploy

```text
[ ] Service thực sự chạy trên cả loại node cần thiết
[ ] Mỗi node/report có architecture và image digest
[ ] HTTP/transaction behavior đạt SLI
[ ] Không có exec format error/image pull failures
[ ] Readiness/graceful stop đúng thời hạn
[ ] Container logs/metrics không lộ secrets
[ ] Rollback artifact/digest còn sẵn
```

**Definition of done:** release image index chứa đúng AMD64/ARM64 manifests, các checks đạt theo tiêu chuẩn và có **runtime evidence tương ứng từng architecture**. Nếu thiếu native ARM64 test, chỉ được ghi **build/publish thành công**, chưa được ghi **native runtime verified**.

## 23. Cleanup lab có kiểm soát

### 23.1 Kiểm tra ownership trước khi xóa

Trong Docker context lab:

```bash
docker context show
docker buildx ls
docker ps -a
docker image ls dualarch-lab-013
```

Chỉ xóa resources có **tên do lab này tạo và thuộc quyền sở hữu của bạn**. Nếu builder `dualarch-builder-013` đang được job khác sử dụng, không xóa.

### 23.2 Dừng/xóa container runtime lab

```bash
# Chạy nếu container này thực sự tồn tại và là của lab.
docker stop dualarch-app-lab-013
docker rm dualarch-app-lab-013
```

Với container đã chạy `--rm` thì không cần. Tránh xóa container khác chỉ vì port trùng.

### 23.3 Xóa image tags local của lab

```bash
# Chỉ khi không có container nào khác đang dùng images đó.
docker image rm dualarch-lab-013:amd64
docker image rm dualarch-lab-013:arm64
```

Các image tags không làm thay remote registry release. Nếu image được gắn thêm tags khác, không force remove image ID khi chưa xác minh owner.

### 23.4 Xóa builder riêng

```bash
# Chỉ khi builder đúng tên do bạn tạo, không còn job dùng.
docker buildx rm dualarch-builder-013
```

Xóa builder có thể xóa cache/buildkit state của builder theo driver/options, nên **không chạy trên builder shared**. Nếu CLI vẫn chọn builder đã xóa, chọn lại một builder hợp lệ theo môi trường.

### 23.5 Remote registry cleanup là quyết định riêng

**Không tự xóa tag/index ở registry** nếu nó đã được CI/deployment dùng làm nguồn. Quy trình dọn registry phải kiểm tra:

- Release đang active/rollback window.
- Attestations/signatures/SBOM liên kết.
- Child manifests còn được image khác tham chiếu không.
- Retention policy và bảo vệ immutable artifacts.
- Quyền và audit log thao tác xóa.

Bài lab không yêu cầu xóa registry artifacts tự động. **Không dùng `docker system prune -a --volumes`** để kết thúc bài trên daemon có thể đang chứa tài nguyên khác.

## 24. Câu hỏi tự kiểm tra

1. **Hai kiến trúc của lab là gì?** `linux/amd64` và `linux/arm64`.
2. **`x86_64` tương ứng Docker architecture nào?** `amd64`.
3. **`aarch64` tương ứng Docker architecture nào?** `arm64`.
4. **`linux/arm/v7` có phải `linux/arm64` không?** Không, đây là hai architecture/variant khác nhau.
5. **Docker image platform gồm những thành phần gì?** OS/architecture và có thể có variant.
6. **Một image tag multi-platform thường trỏ tới đối tượng gì?** OCI image index hoặc Docker manifest list.
7. **Image index chứa gì?** Descriptors tới child manifests, platform metadata và có thể attestations.
8. **Child manifest khác image config digest thế nào?** Manifest tham chiếu config/layers; config digest nhận diện config object.
9. **Vì sao một tag có thể không an toàn cho rollback?** Tag có thể bị gán lại, digest mới định danh artifact bất biến.
10. **`BUILDPLATFORM` nghĩa là gì?** Platform của build worker đang thực thi build stage.
11. **`TARGETPLATFORM` nghĩa là gì?** Platform mà output được build hướng đến.
12. **`TARGETARCH` lấy từ đâu?** BuildKit automatic platform arguments, cần khai báo lại trong stage.
13. **Vì sao `FROM --platform=$BUILDPLATFORM` hữu ích?** Compiler chạy native trên builder khi cross-compile.
14. **Go cần biến gì để xuất binary ARM64?** `GOOS=linux GOARCH=arm64` với toolchain tương ứng.
15. **`CGO_ENABLED=0` phục vụ mục tiêu gì trong lab?** Tránh phụ thuộc native C libraries và hỗ trợ static Go binary.
16. **Vì sao không thêm `--platform=$BUILDPLATFORM` cho final `scratch` stage?** Final image phải mang target platform metadata.
17. **Mục đích của multi-stage Dockerfile?** Tách toolchain/source khỏi runtime image.
18. **Image `scratch` có `sh` không?** Không.
19. **Vì sao `scratch` có thể chạy Go app này?** Binary được cross-compile phù hợp Linux target và không cần libc.
20. **Có thể chạy `docker exec sh` trong image `scratch` không?** Không, vì shell không tồn tại.
21. **`EXPOSE 8080` có mở cổng host không?** Không, chỉ metadata.
22. **`docker buildx build --platform linux/arm64` có tự bảo đảm runtime ARM64 native không?** Không.
23. **Emulation khác cross compilation ra sao?** Emulation chạy target binary trên CPU khác; cross compiler tạo target binary bằng compiler chạy trên build host.
24. **Vì sao lab không bắt buộc QEMU cho bước build?** Go compiler chạy ở BUILDPLATFORM và tạo binary cho TARGETARCH.
25. **Khi nào QEMU có thể cần?** Khi chạy ARM64 binary trên AMD64 hoặc Dockerfile có target-architecture RUN steps mà không có native worker.
26. **`--load` và `--push` khác nhau thế nào?** Một cái nạp local Engine image store, một cái xuất image/index lên registry.
27. **Tại sao không mặc định `--load` hai platforms vào classic image store?** Một số Engine/stores không hỗ trợ multi-platform index local.
28. **Lệnh kiểm tra index ở registry là gì?** `docker buildx imagetools inspect <ref>`.
29. **Vì sao `docker image inspect` chưa đủ chứng minh multiarch registry?** Nó chỉ xem image local của daemon.
30. **`imagetools inspect --raw` giúp gì?** Xem raw index/manifests/platform descriptors.
31. **Platform `unknown/unknown` đôi khi đại diện gì?** Descriptor attestation/provenance, không phải runtime image.
32. **Vì sao index có hai child manifests chưa đủ kết luận app hoạt động?** Metadata không chạy binary; phải runtime test.
33. **`/info` trong lab trả những field nào?** `goos`, `goarch`, `version`.
34. **`goarch=arm64` trên AMD64 + QEMU có nghĩa native ARM64 PASS không?** Không, đó là emulated test.
35. **Kiểm chứng native ARM64 yêu cầu gì?** Linux ARM64 Engine/runner thật và runtime smoke evidence.
36. **Vì sao runtime smoke test nên có /ready và /live?** Đánh giá app đáp ứng ngoài việc container process khởi động.
37. **Tại sao image metadata có thể đúng nhưng `exec format error`?** Binary bên trong sai architecture hoặc không có emulator trên host khác CPU.
38. **Lỗi `no matching manifest for linux/arm64` thường báo gì?** Registry reference thiếu manifest phù hợp platform.
39. **Nếu ARM64 base image không tồn tại thì sao?** Build target stage có thể fail; chọn base khác hoặc build dependencies phù hợp.
40. **Một tag bị single-platform push ghi đè gây hậu quả gì?** Index multiarch bị mất ở ref đó.
41. **Vì sao phải pin base image digest?** Giảm thay đổi ngầm của toolchain/base dependencies.
42. **`.dockerignore` bảo vệ gì?** Giảm context, cache noise và nguy cơ gửi secrets.
43. **Có nên truyền token bằng build ARG?** Không; dùng secret mounts và policy phù hợp khi cần.
44. **Image multiarch có thể có vulnerabilities khác nhau giữa architectures không?** Có, do binaries/base layers/dependencies khác nhau.
45. **SBOM có thay native runtime tests không?** Không.
46. **Buildx builder `docker-container` giữ những tài nguyên nào?** BuildKit container/cache trên Engine được chọn.
47. **Vì sao không xóa builder đang dùng chung?** Có thể làm mất cache và ảnh hưởng builds của người khác.
48. **Tại sao image index digest khác local image ID?** Index và image config là các đối tượng OCI khác nhau.
49. **`docker pull --platform` làm gì?** Yêu cầu daemon chọn platform variant theo image reference.
50. **Một container trên remote Engine publish 127.0.0.1 nằm ở đâu?** Loopback của remote daemon host, không phải máy CLI.
51. **Tại sao Compose/Kubernetes/Swarm không tự sửa image sai architecture?** Orchestrator chỉ pull/schedule artifact theo platform/policy; binary vẫn phải đúng.
52. **Nếu chưa có native ARM64 runner thì report gì?** Build/publish có thể PASS, ARM64 native runtime NOT_RUN.
53. **Một OCI index có bảo đảm source của hai architectures giống nhau không?** Không; cần provenance/CI release policy.
54. **Khi nào dùng child manifest digest thay index digest?** Khi muốn pin một platform riêng theo chiến lược được duyệt.
55. **Vì sao local AMD64 test không đủ cho production hỗn hợp CPU?** Không bao phủ ARM64 runtime, native libs và platform-specific behavior.
56. **Lợi ích của Go static binary và `scratch` là gì?** Đơn giản hóa runtime dependencies và giảm image attack surface cho lab.
57. **Một image nhỏ có bảo đảm an toàn không?** Không; vẫn cần patching, scans, secrets và runtime hardening.
58. **Cách chống cache poisoning giữa PR và release?** Phân quyền cache/ref, tách builder trust domains và verify artifact.
59. **Vì sao cần ghi index digest trong release record?** Đảm bảo deploy/rollback cùng bộ multi-platform artifacts đã được phê duyệt.
60. **Thông điệp cuối bài?** **Build đúng hai target platforms, kiểm chứng image index ở registry và chạy thử ứng dụng trên từng runtime architecture; không dùng một dòng “Buildx SUCCESS” thay cho cả ba.**

**Ghi nhớ:** **Một image đa kiến trúc không phải một binary chạy được trên mọi CPU.** BuildKit/Buildx tạo image variants cho `linux/amd64` và `linux/arm64`; OCI image index/manifest list gắn các variants dưới một release reference. Dùng `BUILDPLATFORM` để chạy toolchain native, `TARGETOS/TARGETARCH` để cross-compile, kiểm tra metadata local bằng `docker image inspect`, kiểm tra index bằng `docker buildx imagetools inspect` và **chạy smoke test trên host/runner đúng architecture**. QEMU emulation chỉ là bằng chứng riêng có giới hạn; đừng gọi nó native testing. Giữ source/toolchain/digest/provenance nhất quán, không đưa secrets vào build, sử dụng image index digest cho release và phân biệt rõ **BUILD PASS**, **REGISTRY PASS** và **RUNTIME PASS** trước khi đưa artifact vào production.



