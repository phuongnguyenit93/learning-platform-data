# Kiểm thử trên nền tảng đích thay vì chỉ dựa vào kết quả dựng

Một pipeline có thể thông báo `docker buildx build --platform linux/amd64,linux/arm64` thành công, registry có đủ manifest và image vẫn **không chạy được** trên máy ARM64 thực tế. Nguyên nhân có thể là binary được biên dịch sai architecture, thư viện native thiếu, CPU không hỗ trợ một tập lệnh, hệ thống thiếu chứng chỉ CA, hoặc ứng dụng chỉ gặp lỗi khi giao tiếp với database và filesystem thật. **Build thành công chứng minh builder tạo được artifact; kiểm thử trên nền tảng đích mới cung cấp bằng chứng về hành vi khi artifact được thực thi.**

Bài học thuộc chương **Đa nền tảng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kỹ năng kiểm thử theo platform gắn trực tiếp với Docker Engine, image/layer, Dockerfile, BuildKit/Buildx, container, network, volume và Compose; đồng thời giúp phát hiện lỗi trước khi phát hành, kiểm soát tiêu thụ tài nguyên và xác minh bảo mật chuỗi cung ứng. Bài tập trung vào việc **thiết kế ma trận kiểm thử, lựa chọn môi trường thực thi, kiểm tra đúng artifact và đặt điều kiện chặn phát hành**.

## 1. Vì sao build đa nền tảng thành công chưa đủ?

Giả sử CI chạy trên host Linux AMD64:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/api:1.0 .
```

Lệnh trên minh họa cách build và push nhiều platform; registry và quyền push phải được cấu hình trước. Nếu lệnh thành công, ta biết builder có thể xuất các image tương ứng tới registry. Tuy nhiên điều đó **không tự chứng minh**:

- Binary được `ENTRYPOINT` hoặc `CMD` gọi có định dạng và architecture chính xác.
- Runtime image chứa đủ ELF loader, shared libraries, CA certificates và dữ liệu hệ thống.
- Một service khởi động được, lắng nghe đúng cổng và xử lý request.
- Chương trình tương thích với CPU thực tế, kể cả tập lệnh mở rộng ngoài mức architecture chung.
- DNS, TLS, database driver, filesystem mount và quyền user hoạt động tại môi trường triển khai.
- Ứng dụng đáp ứng yêu cầu hiệu năng và memory trên mỗi loại host.
- Artifact đã được kiểm thử là **chính artifact** được triển khai sau đó.

### Bốn mức bằng chứng khác nhau

| Mức | Bằng chứng | Chưa chứng minh được |
| --- | --- | --- |
| **Build** | Buildx tạo image không báo lỗi | Container chạy được và ứng dụng đúng |
| **Manifest** | OCI index/manifest có platform được khai báo | Binary/libraries bên trong thật sự tương thích |
| **Smoke test** | Container chạy và vượt qua một số kiểm tra cơ bản | Tích hợp với dependencies, hiệu năng, hồi quy đầy đủ |
| **Target-platform tests** | Workload vượt qua test trên hardware/OS/kernel và cấu hình đích | Không chứng minh mọi môi trường hoặc thời điểm đều không có lỗi |

Mục tiêu không phải luôn kiểm thử *mọi* combination có thể tưởng tượng, mà là xác định **những nền tảng được cam kết hỗ trợ** và có mức bằng chứng tương xứng cho từng nền tảng.

## 2. Xác định đúng “nền tảng đích”

Một platform image Docker/OCI có dạng:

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

Nhưng **nền tảng triển khai thực tế** thường còn bao gồm kernel, thư viện native, CPU features, cơ chế container runtime, filesystem và phần cứng:

| Lớp | Giá trị cần ghi nhận | Ví dụ rủi ro |
| --- | --- | --- |
| OS của image/Engine | Linux hay Windows, phiên bản tương thích | Linux binary không chạy trực tiếp trong Windows container |
| CPU architecture | `amd64`, `arm64`, `arm` | `exec format error` |
| Architecture variant | `arm/v6`, `arm/v7` khi phù hợp | ARMv7 binary không chạy trên ARMv6 |
| Mức tập lệnh CPU | AVX/AVX2, ARM CPU features khi liên quan | `Illegal instruction` dù cùng `amd64` |
| ABI/libc | glibc, musl, shared libraries, dynamic loader | `no such file or directory` dù binary tồn tại |
| Host kernel / runtime | Kernel, capabilities, seccomp, cgroups | Lỗi syscall hoặc permission chỉ xuất hiện khi chạy |
| Kết nối và dữ liệu | DNS, TLS, mount, database, timezone | Lỗi khi tích hợp dù chương trình đã start |
| Chính sách vận hành | UID/GID, read-only filesystem, CPU/RAM limits | OOM, không ghi được tệp hoặc startup thất bại |

**Cùng chuỗi `linux/amd64` không đồng nghĩa hai host giống nhau hoàn toàn.** Một máy x86-64 cũ và máy mới có thể khác CPU ISA; hai cluster dùng seccomp profile hoặc filesystem khác nhau có thể biểu hiện lỗi khác nhau.

### Native, emulation và cross-compilation là ba khái niệm riêng

- **Native execution:** image/binary chạy trực tiếp trên CPU tương thích của host đích.
- **Emulation:** runtime dùng QEMU/binfmt hoặc cơ chế khác để thực thi binary kiến trúc khác; hữu ích khi chưa có máy đích nhưng có giới hạn.
- **Cross-compilation:** compiler chạy trên một architecture, **tạo binary** cho architecture khác. Việc tạo binary thành công không đồng nghĩa đã thực thi binary đó.

```mermaid
flowchart LR
    SOURCE["Cùng một source"] --> BUILD["BuildKit / Buildx"]
    BUILD --> A["Image linux/amd64"]
    BUILD --> B["Image linux/arm64"]
    A --> TESTA["Kiểm thử native trên AMD64"]
    B --> TESTB["Kiểm thử native trên ARM64"]
    TESTA --> GATE{"Đủ test và policy?"}
    TESTB --> GATE
    GATE -->|Có| RELEASE["Công bố artifact được duyệt"]
    GATE -->|Không| FIX["Điều tra và sửa"]
    FIX --> BUILD
```

Nếu chưa có ARM64 runner native, có thể chạy smoke test ARM64 dưới emulation để **giảm rủi ro ban đầu**, nhưng phải ghi rõ kết quả là *emulated* và không gọi đó là kiểm thử trên hardware đích.

## 3. Thiết kế ma trận kiểm thử theo cam kết hỗ trợ

Một dự án API chạy trên máy x86-64, ARM64 cloud và thiết bị ARMv7 có thể có ma trận:

| Nền tảng | Môi trường kiểm thử | Mức tối thiểu | Kiểm thử bổ sung |
| --- | --- | --- | --- |
| `linux/amd64` | Runner Linux AMD64 native | Startup, HTTP, TLS, database, shutdown | Tải, CPU ISA cũ, resource limits |
| `linux/arm64` | Runner Linux ARM64 native | Startup, HTTP, TLS, database, shutdown | Native libraries, benchmark, OOM |
| `linux/arm/v7` | Thiết bị ARMv7 hoặc farm test tương ứng | Startup, filesystem, network, health | Variant/toolchain, memory và storage hạn chế |
| `windows/amd64` nếu có yêu cầu | Windows runner có base/kernel phù hợp | Startup và tích hợp Windows | Isolation mode, `os.version`, filesystem/path |

Không tự đưa `windows/amd64` vào cam kết hỗ trợ chỉ vì Go/Rust hoặc Docker có khả năng build cho Windows. Windows containers cần image, Dockerfile và runtime tương thích; nhiều thao tác shell/mount/Linux-only không thể dùng nguyên.

### Tập kiểm thử nên được phân tầng

1. **Static/artifact validation:** index/manifest đúng, OS/architecture/variant, digest, image config và dependency inventory.
2. **Start-up smoke:** tiến trình chính chạy, không crash ngay, exit code/healthcheck phù hợp.
3. **Functional:** API hoặc CLI trả kết quả đúng với input mẫu trên từng nền tảng.
4. **Integration:** DNS, TLS, database/cache/message broker, volume, auth và service discovery.
5. **Lifecycle/resilience:** signal dừng, restart, timeout, mất kết nối, cgroup limit và recovery.
6. **Performance/resource:** latency, throughput, CPU/RAM, I/O và startup; đo ở hardware mục tiêu.
7. **Security/supply chain:** vulnerability scan/SBOM theo từng image variant, chữ ký/provenance và policy.
8. **Release validation:** image digest test trùng với digest sẽ triển khai.

Các bước sâu như load test có thể chạy ở pipeline định kỳ hoặc trước release quan trọng; còn **smoke và functional tests trên tất cả platform được hỗ trợ** nên là điều kiện tối thiểu cho phát hành.

## 4. Nhận diện nền tảng của builder, image và runtime

Trước khi tin một kết quả test, cần biết **đã test cái gì, ở đâu**.

### Kiểm tra Engine và builder

```bash
docker context show
docker version
docker info
docker buildx ls
docker buildx inspect --bootstrap
```

Docker CLI trên laptop có thể đang kết nối Engine từ xa. Do đó architecture của terminal hoặc laptop không nhất thiết là architecture của máy chạy container.

Nếu Engine hỗ trợ:

```bash
docker version --format \
  'server_os={{.Server.Os}} server_arch={{.Server.Arch}}'
```

`docker buildx ls` có thể báo các platforms builder hỗ trợ, nhưng danh sách đó **không xác nhận runner đang chạy native**. Khả năng emulation có thể khiến một builder AMD64 hỗ trợ build ARM64.

### Kiểm tra image tại local Engine

```bash
docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}}' \
  IMAGE
```

Thay `IMAGE` bằng tag/digest thực tế. Image inspect thường cho biết image/platform mà Engine đang giữ, không phải luôn là danh sách toàn bộ manifest đa kiến trúc trên registry.

### Kiểm tra registry artifact

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api:1.0
```

Công cụ đọc cấu trúc artifact trong registry; cần quyền truy cập và tham chiếu đúng. Một số index có descriptors attestation hoặc metadata khác với platform `unknown/unknown`; không tính chúng là biến thể ứng dụng có thể chạy.

### Kiểm tra môi trường chạy

Với máy Linux, có thể quan sát host CPU bằng công cụ hệ thống như `uname -m`, `lscpu` và inventory CI. Nếu container có shell/công cụ:

```bash
docker run --rm IMAGE uname -m
```

Tuy nhiên `uname` trong container hoặc dưới emulation **không đủ chứng minh native execution**. Cần biết phần cứng của host, cấu hình runner/Engine và có hay không cơ chế giả lập. Với image distroless hoặc `scratch` không có shell, không nên suy ra image lỗi chỉ vì lệnh `uname` không tồn tại.

**Ghi vào kết quả test:** runner ID/loại CPU, OS/kernel, Docker context, image digest, platform đã chọn, hình thức native/emulated, thời điểm và test suite version.

## 5. Các lỗi chỉ xuất hiện khi chạy ở nền tảng đích

### 5.1. Sai binary hoặc entrypoint

Một Dockerfile có thể build image ARM64 từ base ARM64 nhưng `COPY` nhầm binary được build sẵn cho AMD64. Image manifest vẫn có thể ghi `linux/arm64`; runtime ARM64 sẽ gặp `exec format error`.

Tương tự, script bị thiếu shebang hoặc có CRLF có thể tạo lỗi khi exec; cần kiểm tra cả **định dạng entrypoint** chứ không chỉ architecture.

### 5.2. CPU instruction ngoài mức tương thích

Binary `linux/amd64` được biên dịch với cờ yêu cầu AVX2/AVX-512 hoặc Go `GOAMD64` quá cao có thể chạy trên runner mới nhưng lỗi `Illegal instruction` trên host production cũ. OCI platform không thể hiện mọi chi tiết CPU feature.

Kiểm thử ở **mức hardware thấp nhất được cam kết hỗ trợ**, hoặc lựa chọn baseline compiler tương thích và có runtime dispatch/fallback được kiểm thử.

### 5.3. libc, native extension và dynamic loader

Hai image cùng `linux/arm64` nhưng khác glibc/musl có thể khác khả năng tải native dependency. Một lỗi kiểu:

```text
exec /app/service: no such file or directory
```

khi file thực sự có mặt có thể do thiếu **ELF interpreter/dynamic loader** hoặc shared library, không nhất thiết do thiếu file `/app/service`. Phân tích binary bằng `file`, `readelf`, `ldd` trong môi trường debug phù hợp; không giả định các công cụ đó có sẵn ở distroless/scratch.

### 5.4. DNS, TLS, timezone và dữ liệu runtime

Image tối giản có thể thiếu CA bundle hoặc timezone data. Ứng dụng vẫn khởi động, endpoint `/healthz` trả `200` nhưng chỉ thất bại khi kết nối HTTPS hoặc thực hiện nghiệp vụ dùng múi giờ địa phương.

Vì vậy **smoke chỉ là cửa kiểm đầu**, cần các integration tests trên môi trường gần với production.

### 5.5. CPU, bộ nhớ, filesystem và kernel

Một workload có hiệu năng tốt trên AMD64 nhưng tốn bộ nhớ hơn trên ARM64; một thiết bị ARMv7 có RAM hạn chế hoặc filesystem khác cloud host. Những khác biệt về syscall, seccomp, cgroups, file permissions và mount flags cũng có thể tạo lỗi riêng.

Không suy ra giới hạn CPU/RAM từ độ lớn image hoặc architecture. Phải đo và kiểm thử với resource limits mà service thực sự dùng.

## 6. Thực hành: một ứng dụng Go, hai image và kiểm thử native

Thực hành dùng Go standard library để giảm phụ thuộc bên ngoài. Dockerfile cross-compile trên build platform, sau đó tạo image Linux cho một hoặc nhiều architecture. Bài kiểm tra **lệnh smoke và HTTP endpoint**; chạy trên native hardware của từng platform mới là tiêu chí hoàn thành đầy đủ.

**Điều kiện:** Docker Engine hoặc Docker Desktop hỗ trợ Linux containers, Docker CLI có Buildx, quyền pull `golang:1.24-alpine`, quyền tạo image/container. Tạo một thư mục thực hành riêng tên `target-test-lab/`. Các tên image và container trong bài chỉ dành cho môi trường thử nghiệm.

### 6.1. Tạo các file

Cấu trúc:

```text
target-test-lab/
├── Dockerfile
├── go.mod
├── main.go
└── marker.txt
```

Nội dung `go.mod`:

```go
module example.com/target-test-lab

go 1.24
```

Nội dung `marker.txt`:

```text
runtime-artifact-v1
```

Nội dung `main.go`:

```go
package main

import (
    "encoding/json"
    "fmt"
    "log"
    "net/http"
    "os"
    "runtime"
    "strings"
    "time"
)

func smoke() {
    expected := os.Getenv("EXPECTED_ARCH")
    if expected == "" || runtime.GOOS != "linux" || runtime.GOARCH != expected {
        log.Fatalf(
            "FAIL os=%s arch=%s expected_arch=%q",
            runtime.GOOS, runtime.GOARCH, expected,
        )
    }

    data, err := os.ReadFile("/app/marker.txt")
    if err != nil {
        log.Fatalf("FAIL reading marker: %v", err)
    }
    if strings.TrimSpace(string(data)) != "runtime-artifact-v1" {
        log.Fatalf("FAIL wrong artifact marker: %q", string(data))
    }

    fmt.Printf(
        "PASS os=%s arch=%s marker=%s\n",
        runtime.GOOS, runtime.GOARCH, strings.TrimSpace(string(data)),
    )
}

func main() {
    if len(os.Args) > 1 && os.Args[1] == "smoke" {
        smoke()
        return
    }

    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "application/json")
        _ = json.NewEncoder(w).Encode(map[string]string{
            "status": "ok",
            "os": runtime.GOOS,
            "arch": runtime.GOARCH,
        })
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }
    log.Printf("listening on :8080 os=%s arch=%s", runtime.GOOS, runtime.GOARCH)
    log.Fatal(srv.ListenAndServe())
}
```

Chương trình có hai chế độ:

- `smoke`: kiểm tra OS/architecture mục tiêu được truyền vào và đọc một file thực tế trong image; trả mã thoát khác 0 nếu không đạt.
- Mặc định: mở HTTP listener `:8080`, phục vụ `/healthz` để thử network/port nội bộ.

`runtime.GOARCH` xác minh kiến trúc **binary đang chạy**, nhưng **không chứng minh CPU host là native**: dưới emulation một binary ARM64 vẫn trả `arm64`. Đây là lý do cần kết hợp inventory phần cứng của runner.

### 6.2. Tạo Dockerfile cross-compilation

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod main.go ./

ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" \
    go build -trimpath -o /out/target-test .

FROM scratch AS runtime
WORKDIR /app

COPY --from=build /out/target-test /target-test
COPY marker.txt /app/marker.txt

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/target-test"]
```

- Stage `build` chạy compiler trên `BUILDPLATFORM`; `TARGETOS`/`TARGETARCH` là mục tiêu do BuildKit cung cấp và được khai báo trong stage để dùng trong `RUN`.
- Stage `runtime` chọn target platform mặc định và dùng `scratch`, chỉ đưa vào binary và file marker.
- Vì ví dụ chỉ dùng Go standard library, `CGO_ENABLED=0` tránh phụ thuộc libc động của target trong trường hợp minh họa.
- `scratch` **không có shell, `curl`, package manager hoặc CA bundle** mặc định. Bài chỉ chạy HTTP nội bộ; nếu ứng dụng thực cần HTTPS outbound, timezone, fonts hoặc dynamic libraries, phải đóng gói đúng dữ liệu hoặc chọn runtime base phù hợp.
- `USER` là UID/GID số; ví dụ không cần ghi file lúc runtime nên tránh yêu cầu cấp quyền ghi đặc biệt.

Tạo `.dockerignore` trong thư mục bài tập nếu có các tệp dư:

```dockerignore
.git
.env
.env.*
*.log
*.pem
*.key
```

### 6.3. Build một image tương ứng với runner native

Trên runner **Linux AMD64 thực**, dùng:

```bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t target-test:amd64 .
```

Trên runner **Linux ARM64 thực**, dùng:

```bash
docker buildx build \
  --platform linux/arm64 \
  --load \
  -t target-test:arm64 .
```

Mỗi lệnh chỉ build **một** platform và `--load` vào image store trong cấu hình hỗ trợ. Không cần chạy cả hai trên cùng máy. Nếu chỉ có máy AMD64, bạn có thể build ARM64 nhưng **không được coi việc build đó là kiểm thử native ARM64**.

### 6.4. Smoke test trên đúng runner

Trên runner AMD64 native:

```bash
docker run --rm \
  --platform linux/amd64 \
  -e EXPECTED_ARCH=amd64 \
  target-test:amd64 smoke
```

Trên runner ARM64 native:

```bash
docker run --rm \
  --platform linux/arm64 \
  -e EXPECTED_ARCH=arm64 \
  target-test:arm64 smoke
```

Kết quả dự kiến, tương ứng:

```text
PASS os=linux arch=amd64 marker=runtime-artifact-v1
```

```text
PASS os=linux arch=arm64 marker=runtime-artifact-v1
```

Nếu lệnh trả mã khác 0, pipeline phải coi là **FAIL**. Nếu lệnh trả 0 dưới QEMU trên máy không đúng architecture, ta chỉ có bằng chứng **emulated smoke pass**, chưa đạt native target test.

### 6.5. Kiểm tra HTTP ở runtime

Trên từng runner, chạy image phù hợp. Ví dụ trên AMD64:

```bash
docker run -d \
  --name target-test-http \
  -p 127.0.0.1:18080:8080 \
  --platform linux/amd64 \
  target-test:amd64
```

Trên ARM64 thay platform và tag thành `linux/arm64`, `target-test:arm64`. Sau đó, từ **host chạy Docker Engine**:

```bash
curl --fail http://127.0.0.1:18080/healthz
docker logs target-test-http
```

Kết quả JSON dự kiến có `status=ok`, `os=linux` và `arch` khớp image. Vì ứng dụng có startup timing, một request ngay lập tức có thể gặp `connection refused`; trong kiểm thử tự động, hãy **retry có giới hạn** thay vì dùng một thời gian ngủ cố định.

Port `-p 127.0.0.1:18080:8080` hướng tới loopback host tương ứng. Nếu Docker context trỏ tới daemon **từ xa**, `127.0.0.1` của laptop không tự truy cập được port trên máy chạy daemon. Nếu cổng 18080 đã dùng, chọn một cổng thử nghiệm khác.

Dọn đúng container bài tập:

```bash
docker stop target-test-http
docker rm target-test-http
```

Các image vẫn còn cho tới khi được xóa theo chủ đích; không xóa tất cả image/container trên host dùng chung.

### 6.6. Kiểm tra đúng platform bằng metadata

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  target-test:amd64
```

Thay tag khi trên runner ARM64. Metadata là bằng chứng về **image được chọn**, còn smoke/HTTP là bằng chứng **ứng dụng chạy**. Nếu cần điều tra `exec format error`, phải kiểm tra thêm định dạng binary bằng công cụ ở môi trường debug phù hợp, bởi metadata image có thể không phản ánh binary bị `COPY` nhầm.

## 7. Các bài kiểm thử bắt buộc ngoài smoke test

Một lệnh `smoke` trả `PASS` chưa đủ cho workload thực. Tùy đặc tính ứng dụng, hãy mở rộng kiểm thử theo các lớp sau.

### 7.1. Tích hợp network, DNS và TLS

Kiểm thử từ mỗi platform đích:

- Resolve DNS tên service qua network namespace và hệ thống DNS được dùng tại staging.
- Kết nối HTTPS tới endpoint được phép bằng CA trust store của **image runtime cuối**.
- Kết nối tới database/message broker theo giao thức thật, xác thực đúng phương thức.
- Xem timeout, IPv4/IPv6, proxy và certificate verification ở cấu hình tương đương production.
- Thử request qua reverse proxy/load balancer nếu pipeline triển khai qua các thành phần đó.

Ví dụ kiểm tra từ host hoặc container **đã có công cụ**:

```bash
curl --fail --show-error https://example.com/healthz
```

URL là ví dụ, không phải endpoint được bảo đảm tồn tại. Không gắn debug container vào network production hoặc dùng credential thực cho bài học khi chưa có chính sách cấp quyền.

### 7.2. Filesystem, volume và UID/GID

Một image chạy bằng UID 65532 có thể đọc file được `COPY` trong image, nhưng khi Compose bind mount một thư mục host, quyền UID/GID trên từng host có thể khác.

Kiểm tra:

- Thư mục cấu hình hoặc dữ liệu có được mount đúng vị trí không?
- User mặc định của container có quyền đọc/ghi thực sự không?
- Nếu chạy `read_only: true`, các đường dẫn cần ghi có tmpfs/volume thích hợp không?
- Filesystem có case sensitivity/permission semantics hoặc giới hạn I/O ảnh hưởng logic không?
- Dữ liệu ghi ra volume có tương thích khi pod/container được chuyển sang node khác không?

Không đưa dữ liệu nghiệp vụ thay đổi thường xuyên vào writable layer mặc định rồi giả định nó tồn tại khi container bị tạo lại.

### 7.3. Lifecycle, tín hiệu và recovery

Với mỗi platform, kiểm tra `SIGTERM`/`STOPSIGNAL`, shutdown grace period, tiến trình PID 1, xử lý kết nối đang mở, restart policy và lưu trạng thái sau restart. Một script shell có mặt ở image này nhưng không ở image khác có thể khiến entrypoint hoặc signal forwarding hành xử khác nhau.

`docker stop CONTAINER` có thể gửi stop signal rồi chờ một thời gian trước khi buộc dừng. Kiểm thử shutdown phải quan sát log, exit code và tính toàn vẹn của tác vụ đang xử lý, không chỉ thấy container biến mất.

### 7.4. CPU, bộ nhớ và độ ổn định

Trên ARM64 và AMD64, đo latency/throughput/CPU/RSS bằng cùng workload và giới hạn tài nguyên. Hardware khác nhau làm số đo thô khó so sánh; hãy ghi CPU model, core count, memory, kernel và mục tiêu SLA của **từng nhóm node**.

Cũng cần thử:

- Memory pressure và OOM ở giới hạn cgroup dự kiến.
- CPU throttling, thời gian startup/cold start.
- I/O với volume/container filesystem thật.
- Concurrency, timer, lock-free algorithm, races và những test có tính phụ thuộc scheduling.

Không lấy kết quả benchmark dưới QEMU làm đại diện cho hiệu năng native ARM64.

## 8. Buildx đa nền tảng: tạo artifact rồi kiểm thử từng manifest

Một quy trình release nên tách rõ **build artifact**, **kiểm thử từng bản image** và **công bố tag đa nền tảng**.

```mermaid
flowchart TD
    SRC["Commit + Dockerfile được duyệt"] --> BA["Build candidate AMD64"]
    SRC --> BB["Build candidate ARM64"]
    BA --> DA["Lưu digest manifest AMD64"]
    BB --> DB["Lưu digest manifest ARM64"]
    DA --> TA["Kiểm thử native AMD64 theo digest"]
    DB --> TB["Kiểm thử native ARM64 theo digest"]
    TA --> G{"Tất cả gates đạt?"}
    TB --> G
    G -->|Có| IDX["Tạo OCI index / manifest list"]
    G -->|Không| FIX["Chặn phát hành và điều tra"]
    IDX --> V["Inspect index, scan, ký và công bố release"]
```

### 8.1. Tạo candidate image riêng từng platform

Giả sử hai runner có quyền push tới registry thử nghiệm được phê duyệt. Trên AMD64:

```bash
docker buildx build \
  --platform linux/amd64 \
  --push \
  -t registry.example.com/team/target-test:candidate-amd64 .
```

Trên ARM64:

```bash
docker buildx build \
  --platform linux/arm64 \
  --push \
  -t registry.example.com/team/target-test:candidate-arm64 .
```

Registry `registry.example.com` là placeholder; phải dùng registry thật và credential phù hợp. Không push lên repository production nếu chưa được cấp quyền.

**Quan trọng:** ngay sau khi push, ghi nhận **digest manifest của từng candidate**. Tag có thể bị trỏ lại; một hệ thống CI nghiêm túc nên lấy digest từ build output/registry rồi truyền digest đã xác minh sang job kiểm thử, thay vì chỉ truyền tag có thể đổi.

### 8.2. Runner đích chạy candidate theo digest

Cú pháp mang tính mẫu:

```bash
docker run --rm \
  --platform linux/arm64 \
  -e EXPECTED_ARCH=arm64 \
  registry.example.com/team/target-test@sha256:<manifest-digest-arm64> \
  smoke
```

Giá trị `<manifest-digest-arm64>` là placeholder; cần thay bằng digest manifest thực do job build ghi nhận. Bài kiểm tra phải chạy trên **runner ARM64 native** và xác nhận hardware/Engine đúng môi trường. Trên AMD64, chạy manifest AMD64 tương ứng.

Lợi ích kiểm thử theo digest: giảm nguy cơ CI đã test image A nhưng tag bị cập nhật sang image B trước khi deploy. Tuy nhiên digest chỉ xác định nội dung, **không tự chứng nhận artifact an toàn**; vẫn cần kiểm soát nguồn, chữ ký/provenance và chính sách.

### 8.3. Chỉ tạo multi-platform index sau khi test đạt

Sau khi cả hai candidate đã qua test, có thể dùng Buildx imagetools để tạo index:

```bash
docker buildx imagetools create \
  -t registry.example.com/team/target-test:1.0-rc \
  registry.example.com/team/target-test@sha256:<digest-amd64> \
  registry.example.com/team/target-test@sha256:<digest-arm64>
```

Hai digest ở đây phải tham chiếu tới **hai manifest một nền tảng** được chấp thuận. Với hệ thống nhiều môi trường, CI có thể cần xử lý annotations/provenance và registry policy phù hợp. Không dùng nguyên placeholder để chạy.

Kiểm tra:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/target-test:1.0-rc
```

Kết quả cần có đúng `linux/amd64` và `linux/arm64` (cùng các descriptor phụ trợ nếu công cụ build tạo ra). Nếu index không chứa đủ platform hoặc gắn sai digest, **không công bố release**.

### 8.4. Kiểm thử cuối và phát hành

Một số pipeline build trực tiếp cả hai platform, push index rồi test manifest theo digest. Cách đó cũng có thể phù hợp nếu **release tag chưa được quảng bá/triển khai cho người dùng** trước khi gates đạt. Điểm bắt buộc là artifact được test phải là artifact sẽ phát hành, có record digest, và việc promotion không thể âm thầm thay nội dung.

Nên lưu lại index digest, từng manifest digest, kết quả test, platform runner, SBOM, scan/provenance/chữ ký và thời điểm phát hành. Khi cần rollback, dùng chính các digest này thay vì dựa hoàn toàn vào tag mutable.

## 9. CI native runners và điều kiện chặn phát hành

Có nhiều cách orchestration CI. Ví dụ dưới đây minh họa một workflow GitHub Actions **cần hai nhóm self-hosted runners được cấp nhãn phù hợp và có Docker/Buildx**. Đây không phải workflow cắm vào mọi repository là chạy ngay; quyền truy cập runner, phiên bản action và chính sách bảo mật phải được cấu hình.

```yaml
name: Target platform smoke

on:
  push:
    branches: [main]
  pull_request:

jobs:
  native-smoke:
    strategy:
      fail-fast: false
      matrix:
        include:
          - platform: linux/amd64
            arch: amd64
            runner: [self-hosted, linux, X64]
          - platform: linux/arm64
            arch: arm64
            runner: [self-hosted, linux, ARM64]

    runs-on: ${{ matrix.runner }}

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure Buildx
        uses: docker/setup-buildx-action@v3

      - name: Record runner and Engine
        run: |
          uname -m
          docker context show
          docker version
          docker buildx ls

      - name: Build image for runner platform
        run: |
          docker buildx build \
            --platform "${{ matrix.platform }}" \
            --load \
            -t target-test:ci .

      - name: Smoke test native workload
        run: |
          docker run --rm \
            --platform "${{ matrix.platform }}" \
            -e EXPECTED_ARCH="${{ matrix.arch }}" \
            target-test:ci smoke
```

**Những điều workflow phải được bổ sung trước khi dùng trong production:**

- Self-hosted runners cần được cấp nhãn theo **hardware và Engine thực tế**, không đơn thuần ghi `ARM64` vào tên mà host vẫn là x86 dùng QEMU.
- Không cho code từ pull request không đáng tin chạy với credential/runners có đặc quyền truy cập production. Docker daemon là một bề mặt đặc quyền; dùng runner cô lập và policy an toàn.
- Thêm kiểm thử integration, resource limits, timeout và artifact retention phù hợp.
- Mẫu trên **chỉ build/test local trên từng runner**, chưa push hoặc kết hợp image index. Job phát hành riêng chỉ được chạy sau khi tất cả platform jobs đạt và kiểm thử artifact theo digest được đáp ứng.
- Phiên bản các action và hỗ trợ runner có thể thay đổi; kiểm tra chính sách GitHub/CI thực tế.

Một nhánh không có ARM64 runner có thể chạy bước giả lập để phát hiện lỗi sớm, nhưng pipeline cần thể hiện trạng thái **“chưa đạt native ARM64 gate”** chứ không đánh đồng với test đã hoàn thành.

## 10. Làm thế nào biết test thực sự chạy trên nền tảng đích?

Có ba rủi ro thường gây **false confidence**:

1. **Platform được yêu cầu nhưng runtime giả lập:** `docker run --platform linux/arm64` trên máy AMD64 có QEMU vẫn có thể thành công.
2. **Image được build mới nhưng test chạy tag cũ:** CI không cập nhật tag, image bị cache hoặc job ở Docker context khác.
3. **Image vừa test khác image vừa push:** tag mutable đổi, nhiều job cùng ghi tag, hoặc build lại sau test với base/dependency mới.

### Bằng chứng tối thiểu cho một kết quả PASS

| Bằng chứng | Cách thu thập | Mục đích |
| --- | --- | --- |
| Hardware host và runner ID | Inventory CI, CPU model, `uname`/`lscpu` từ host | Phân biệt native với emulation |
| Docker Engine/context | `docker context show`, `docker version` | Không test nhầm daemon từ xa |
| Artifact digest | Build output/registry manifest, image inspect | Xác định image đã test |
| Target platform | OCI index/manifest, `--platform` | Biết image OS/arch/variant được chọn |
| Runtime result | Exit code, test output, HTTP response | Chứng minh hành vi ứng dụng |
| Test configuration | CI commit, test suite, environment variables an toàn | Có thể tái hiện và so sánh |
| Deployment reference | Manifest/index digest được rollout | Liên kết test với artifact phát hành |

Không nên chỉ dùng một string `runtime.GOARCH=arm64` hoặc `uname -m=aarch64` trong container để chứng nhận test native. Những thông tin đó có thể là góc nhìn của process đang chạy dưới emulation.

### Artifact immutability và promotion

Một quy trình tốt giữ nguyên digest sau khi test: tạo image, test theo digest, rồi **promote cùng nội dung** tới registry/tag phát hành nếu quy trình hỗ trợ. Nếu buộc build lại sau khi test, cần xem đó là **artifact mới** và kiểm thử/xác minh lại theo rủi ro thay đổi.

Trong image đa nền tảng, cần ghi rõ digest của **index** và của **manifest mỗi platform**. Cùng một index digest có thể bao gồm nhiều manifest khác nhau; một platform PASS không tự chứng minh platform còn lại PASS.

## 11. Các lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| `docker buildx build` PASS nhưng container `exec format error` | Binary trong image sai architecture, entrypoint/shebang lỗi | Inspect manifest/config và phân tích binary |
| `no matching manifest for linux/arm64` | Image tag thiếu manifest ARM64 | `imagetools inspect`, kiểm tra pipeline build/push |
| `docker run --platform linux/arm64` PASS trên AMD64 | Runtime đang emulation | Xác nhận hardware runner, không ghi là native PASS |
| ARM64 service crash do native dependency | ABI/glibc/musl hoặc shared library sai | Kiểm tra linker, package/wheel/driver theo ARM64 |
| Ứng dụng lỗi `Illegal instruction` trên host cũ | Compiler yêu cầu ISA cao | Kiểm tra CPU features/flag, hạ baseline hoặc dispatch |
| Startup PASS nhưng HTTPS thất bại | Thiếu CA/cấu hình TLS hoặc DNS | Tích hợp TLS thật trên image runtime cuối |
| `docker image inspect` báo đúng ARM64 nhưng binary sai | Copy nhầm file hoặc builder không dùng `TARGETARCH` | Kiểm tra build stage, artifact và compiler |
| Xây dựng chéo thành công nhưng Go binary dùng cgo lỗi | Toolchain/cross-libraries không phù hợp | Cấu hình cross compiler, test native, xem shared libraries |
| Chạy trên một node, lỗi ở node khác cùng architecture | Kernel/cgroup/seccomp/CPU ISA/filesystem khác | So inventory và runtime policies |
| HTTP health pass nhưng nghiệp vụ lỗi | Health endpoint quá nông | Thêm contract/integration tests |
| ARM64 chậm dưới QEMU | Emulation tăng overhead | Đo trên native host hoặc dùng native builder |
| CI kiểm thử tag nhưng deployment dùng image khác | Tag mutable, push/retag cạnh tranh | Test và deploy theo digest |
| `--load` multi-platform thất bại | Image store/exporter không hỗ trợ multi-platform | `--push` tới registry hoặc dùng image store phù hợp |
| Smoke script bị lỗi trong `scratch` | Không có shell/curl | Dùng binary self-test hoặc test từ host/sidecar |
| Container không ghi được vào volume | UID/GID hoặc mount flags khác trên host đích | Kiểm tra quyền, user và cấu hình volume |
| Container bị OOM chỉ trên thiết bị nhỏ | Resource budget và workload khác | Test cgroup limits, memory profile, telemetry |
| Windows image có cùng arch vẫn không chạy | Windows OS/kernel version hoặc isolation mismatch | Kiểm tra `os.version`, base và host compatibility |
| Test PASS trên image của `docker build` nhưng lỗi sau rebuild | Base tag/dependency thay đổi hoặc build không tái lập | Pin digest/lockfile, test artifact thực sự phát hành |

### Điều tra lỗi theo thứ tự

1. **Xác nhận host/Engine:** OS, architecture, CPU features, native hay emulated.
2. **Xác nhận tham chiếu:** tag/digest đang trỏ index và manifest nào?
3. **Xác nhận image:** OS, architecture, variant, image ID và binary thực tế.
4. **Đọc log và exit code:** lỗi loader, quyền, signal, DNS/TLS hay OOM?
5. **Thu hẹp lỗi:** smoke trong container, test network từ host, native dependency và resource budget.
6. **Sửa nguyên nhân:** Dockerfile, build args, base, dependency, platform selection hoặc cấu hình runtime.
7. **Tạo artifact mới và chạy lại gates:** không tái sử dụng nhãn PASS của artifact cũ.

Không dùng lệnh `docker system prune -a` hay xóa hàng loạt container để “chữa” một lỗi sai platform. Điều đó có thể phá dữ liệu/cache của các workload khác mà không giải quyết nguyên nhân.

## 12. Kết hợp Docker Compose trong kiểm thử nền tảng đích

Compose giúp dựng nhiều service cùng network và volume, nhưng không tự chứng minh hỗ trợ đa nền tảng. Ví dụ một service API:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    platform: linux/arm64
    ports:
      - "127.0.0.1:18080:8080"
    read_only: true
    tmpfs:
      - /tmp
    mem_limit: 256m
```

Ví dụ chỉ mang tính minh họa; image `api:1.0` phải tồn tại và chạy được khi dùng root filesystem read-only, cổng 8080 và memory limit tương ứng. Trên runner AMD64 có QEMU, cấu hình `platform: linux/arm64` **không biến máy thành ARM64 native**.

Khi kiểm thử Compose:

- Chạy trên host của platform mục tiêu và xác minh image digest được chọn.
- Dùng cùng network, DNS, volume, UID/GID và resource policies có liên quan đến production.
- Kết hợp healthchecks, integration tests và quan sát logs.
- Khi đổi `platform`, image hoặc cấu hình, dùng quy trình recreate phù hợp; `docker compose restart` không tự tạo container với cấu hình mới.
- Tránh `docker compose down -v` trong môi trường dùng dữ liệu quan trọng; đây là lệnh có thể xóa volume được quản lý bởi project.

Compose `services.*.platform` chỉ định mục tiêu **runtime**. Nếu service có `build.platforms`, đó là mục tiêu **build**; hai cấu hình phải phù hợp. Không lấy kết quả `docker compose build` thành công làm thay thế kiểm thử trên host của từng platform.

## 13. An toàn và bảo mật khi chạy ma trận kiểm thử

Kiểm thử trên nhiều loại runner tăng số môi trường có quyền truy cập image và dependency. Vì vậy:

- Dùng runner cô lập, quản lý quyền Docker daemon và không đưa credential production vào job của PR không đáng tin.
- Cấp quyền registry theo nguyên tắc tối thiểu; job test cần read image, job release riêng có quyền push/promote.
- Dùng BuildKit secrets cho build-time credentials, không lưu vào Dockerfile `ARG`, image `ENV`, layer hoặc log.
- Pin base image/dependencies, ghi SBOM/provenance theo artifact và platform.
- Quét từng image variant, vì package và native libs của AMD64/ARM64 có thể khác.
- Không coi một chữ ký trên tag là đủ; xác minh chữ ký/attestation theo digest và chính sách nguồn tin cậy.
- Không công khai thông tin môi trường nội bộ qua test HTTP endpoint; ví dụ `/healthz` trong bài thực hành chỉ nên dùng ở mạng thử nghiệm.
- Dọn đúng container, image, cache và dữ liệu test của job; tránh để nhiều jobs cùng sửa/xóa tài nguyên trên một host chia sẻ.
- Đảm bảo test fail thực sự trả mã thoát khác 0; không sử dụng `|| true` để vô tình biến test lỗi thành PASS.

**Cache BuildKit không phải bằng chứng kiểm thử.** Rebuild nhanh nhờ cache vẫn cần chạy test trên image cuối và platform đích.

## 14. Checklist release đa nền tảng có kiểm chứng

| Điều kiện | Cách chứng minh |
| --- | --- |
| Danh sách platform được hỗ trợ rõ ràng | Release requirements và hardware inventory |
| Buildx xuất đúng manifest/index | `docker buildx imagetools inspect` |
| Binary và native libraries đúng platform | Smoke/loader checks và test runtime |
| Test native thực sự chạy trên host phù hợp | Runner hardware record + Docker Engine context |
| Emulation được ghi riêng, không thay native gate | Báo cáo CI phân loại test mode |
| Các platform vượt qua functional tests | Exit code, logs, HTTP/CLI assertions |
| DNS/TLS, database, volume và user đã kiểm thử | Integration test theo mô hình triển khai |
| Signal/shutdown/restart/resource limits đạt | Lifecycle test và telemetry |
| Performance đạt ngưỡng trên từng nhóm hardware | Benchmark với SLA và cgroup tương đương |
| CVE/SBOM/provenance/chữ ký đủ theo policy | Evidence gắn với từng digest |
| Artifact được test trùng artifact deploy | Manifest digest và index digest recorded |
| Chỉ publish/promote khi tất cả platform gates đạt | CI branch protection/release approval |
| Có kế hoạch rollback và điều tra theo platform | Runbook, release record, observability |

**Quy tắc chốt:** Nếu ứng dụng được tuyên bố hỗ trợ cả AMD64 và ARM64, một pipeline chỉ có AMD64 PASS thì trạng thái đúng là **“chưa xác minh đủ”**, không phải “multi-platform đã được kiểm thử”.

## 15. Câu hỏi tự kiểm tra

1. `docker buildx build --platform linux/amd64,linux/arm64` thành công chứng minh được những gì, chưa chứng minh được những gì?
2. Tại sao có đủ manifest trong OCI image index vẫn chưa bảo đảm binary ARM64 chạy đúng?
3. Native execution khác emulation và cross-compilation ở đâu?
4. `docker run --platform linux/arm64` có phải bằng chứng máy chạy container dùng CPU ARM64 thật không?
5. Vì sao phải kiểm tra CPU ISA ngoài chuỗi `linux/amd64`?
6. Khi file binary tồn tại nhưng lỗi `no such file or directory`, cần kiểm tra những thành phần nào?
7. Vì sao image `scratch` vẫn có thể được smoke test dù không có shell?
8. Smoke test trả 0 có đủ chứng minh database/TLS/DNS hoạt động không?
9. Những điều kiện filesystem/volume/UID cần test khi triển khai sang host khác?
10. Vì sao resource limits và performance cần được đo riêng cho từng kiến trúc/hardware?
11. Làm thế nào thiết kế một ma trận hỗ trợ gồm AMD64, ARM64 và ARMv7?
12. `runtime.GOARCH` trong Go chứng minh binary architecture hay native hardware?
13. Vì sao nên gắn kết quả test với manifest digest thay vì chỉ với mutable tag?
14. Image index digest và manifest digest theo platform khác nhau thế nào?
15. Khi test xong rồi build lại trước khi publish, rủi ro gì xuất hiện?
16. Multi-platform index nên được tạo hoặc quảng bá ở giai đoạn nào của release gate?
17. Trong CI, tại sao không nên cấp quyền ghi registry production cho job chạy mã PR không tin cậy?
18. Compose `platform` chỉ định điều gì và vì sao không thay thế native runner?
19. Một ứng dụng PASS trên ARM64 QEMU nhưng chưa được test trên ARM64 native: nên báo trạng thái thế nào?
20. Những bằng chứng tối thiểu cần lưu để điều tra một lỗi chỉ xảy ra trên một platform sau khi phát hành?

**Ghi nhớ:** **Build thành công là điều kiện cần, không phải bằng chứng đủ** cho tính tương thích đa nền tảng. Với mỗi OS/architecture/variant được cam kết hỗ trợ, cần xác nhận **manifest và binary đúng**, chạy **smoke, functional, integration và lifecycle tests** trên **nền tảng đích thực sự**; đánh giá hiệu năng và tài nguyên trên hardware tương ứng. Emulation giúp kiểm tra sớm nhưng không thay thế native test. Hãy liên kết mọi kết quả với **image digest** và chỉ công bố/promote release sau khi các platform gates và chính sách bảo mật đều đạt.
