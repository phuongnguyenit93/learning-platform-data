# Chuyển bản dựng một giai đoạn sang multi-stage build

## 1. Tình huống: Docker image chạy đúng nhưng mang theo cả môi trường build

Một nhóm phát triển có Dockerfile gồm các bước: cài compiler, tải dependencies, copy mã nguồn, biên dịch và chạy ứng dụng. Container hoạt động, nhưng image cuối cùng còn chứa compiler, mã nguồn, package cache và nhiều công cụ chỉ cần trong lúc build.

Ví dụ về sơ đồ của một **single-stage build**:

```text
Source code ──► Dockerfile một giai đoạn
                  ├── Base image có compiler
                  ├── Build dependencies
                  ├── Source files
                  ├── Generated binary
                  └── Runtime container chạy trong cùng filesystem
```

Khi mọi bước nằm trong cùng một stage, image được xuất ở cuối thường chứa cả lớp công cụ build, trừ khi Dockerfile tự dọn. Dùng `RUN rm -rf /...` ở một layer sau **không nhất thiết thu hồi các bytes đã tồn tại trong layer trước**. Hơn nữa, compiler và package manager là những thành phần không cần thiết trong runtime của một số ứng dụng.

**Multi-stage build** cho phép tách quá trình tạo artifact khỏi image dùng để chạy:

```mermaid
flowchart LR
    S["main.go"] --> B["Stage build: Go toolchain"]
    B --> A["/out/server - executable"]
    A --> R["Stage runtime: FROM scratch"]
    R --> I["Image cuối: binary + metadata"]
    T["Go compiler + build cache"] -. "Không COPY" .-> X["Không thuộc runtime image"]
```

Bài thực hành dùng ứng dụng HTTP Go standard library, nhằm tạo một binary có thể chạy mà không cần Go compiler trong runtime. Chúng ta sẽ giữ nguyên hành vi ứng dụng, chuyển Dockerfile từ một stage sang hai stages, so sánh kết quả, kiểm tra healthcheck, quyền user, kích thước image và rủi ro khi triển khai.

Trong phạm vi `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, ví dụ này kết nối Dockerfile, BuildKit/Buildx, image layers, security, multi-platform build, CI/CD, quản lý tài nguyên và troubleshooting.

### 1.1. Mục tiêu sau bài học

Sau khi hoàn thành, bạn có thể:

1. Giải thích vì sao single-stage image có thể chứa build toolchain và file không cần chạy.
2. Dùng nhiều lệnh `FROM`, đặt stage name và `COPY --from` đúng cách.
3. Chọn runtime base phù hợp như `scratch`, slim hoặc distroless theo yêu cầu ứng dụng.
4. Biên dịch Go static binary cho target OS/architecture bằng BuildKit.
5. Giữ hành vi HTTP, readiness/healthcheck và tín hiệu dừng khi chuyển image.
6. So sánh image size, layers, config và những thành phần có/không có trong runtime.
7. Tránh những lỗi runtime khi không còn shell, CA certificates, dynamic libraries hoặc timezone data.
8. Tích hợp việc xác minh này vào pipeline build/test/scan/publish/deploy.

### 1.2. Tiêu chí hoàn thành

Bản chuyển đổi được coi là thành công khi:

- Source application **không bị sửa** để che một lỗi Dockerfile.
- Single-stage và multi-stage trả cùng response cho `/`, `/live`, `/ready`.
- Container mới chạy bằng UID không phải root.
- Healthcheck của cả hai image đạt `healthy` sau thời gian probe hợp lý.
- Runtime image multi-stage không chứa Go compiler hay shell từ builder.
- Image size được đo bằng công cụ, không đoán số phần trăm.
- Không đưa secret/source/build cache không cần thiết vào runtime.
- Có thể xác định image nào đang triển khai và có đường rollback nếu xuất hiện hồi quy.

## 2. Cơ chế nhiều stage của Dockerfile

Dockerfile có thể có nhiều lệnh `FROM`. Mỗi `FROM` bắt đầu một build stage mới, tạo filesystem và môi trường riêng để thực thi các lệnh tiếp theo.

```dockerfile
# Minh họa nguyên lý, chưa phải Dockerfile lab hoàn chỉnh.
FROM golang:1.26-alpine AS build
WORKDIR /src
COPY main.go .
RUN mkdir -p /out && go build -o /out/server main.go

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

Ở đây:

- `build` có Go toolchain, source code và compiler.
- `runtime` bắt đầu từ filesystem rỗng của `scratch`.
- `COPY --from=build` chỉ sao chép **artifact được chỉ định**, không tự sao chép toàn bộ root filesystem của builder.
- Image cuối mặc định là **stage cuối cùng**, trừ khi build chỉ rõ `--target`.
- Những layers của builder có thể tồn tại trong build cache trên máy builder, nhưng **không mặc nhiên thuộc image runtime được push**.

**Điểm phân biệt:** “Compiler không nằm trong runtime image” **không** đồng nghĩa “compiler/build cache đã bị xóa khỏi máy runner”. Docker/BuildKit có cơ chế lưu cache riêng; việc dọn cache là bài toán vận hành khác, nhất là trên shared CI runner.

### 2.1. Tên stage đáng tin cậy hơn số thứ tự

```dockerfile
FROM golang:1.26-alpine AS build
# ...
FROM scratch AS runtime
COPY --from=build /out/server /server
```

Dùng `--from=build` thay vì `--from=0` giúp Dockerfile không phụ thuộc số thứ tự stage khi bạn thêm một stage `test` hoặc `assets` ở phía trước.

Tên stage chỉ là tên trong Dockerfile; image runtime không chứa source của builder trừ khi bạn sao chép nó có chủ đích.

### 2.2. `--target` hữu ích khi kiểm thử builder

```bash
# Template: cần Dockerfile.multi tồn tại như trong lab.
docker buildx build --target build \
  -f Dockerfile.multi -t e2e-msb:build-stage --load .
```

Lệnh trên xuất **stage build** để inspect/debug. Image đó có toolchain, nên **không phải image runtime dành cho production**. Trong CI thực, stage build cũng có thể chứa credentials tạm, source hoặc artifacts; chỉ lưu/xuất builder image khi thực sự cần và có kiểm soát.

### 2.3. Không phải ứng dụng nào cũng nên dùng `scratch`

`scratch` có filesystem gần như rỗng, không có shell, package manager, CA bundle, timezone database hay dynamic linker. Nó phù hợp khi binary static và phụ thuộc runtime được xác định đầy đủ.

| Runtime base | Ưu điểm | Điều cần kiểm tra |
|---|---|---|
| `scratch` | Rất ít file, không có package manager/shell | Binary static, user numeric, CA/timezone, debug từ ngoài container |
| Distroless runtime | Tập trung vào runtime libraries cần thiết, ít công cụ | Chọn biến thể đúng ngôn ngữ/libc/architecture, debug khó hơn |
| Alpine runtime | Nhỏ, có package manager và musl libc | libc compatibility, packages/certificates, cập nhật bản vá |
| Debian/Ubuntu slim | Dễ tương thích với glibc và công cụ vận hành | Runtime footprint và cập nhật packages |
| Full SDK/toolchain image | Tiện build và debug | Thường không cần compiler trong runtime, diện tích tấn công lớn hơn |

**Mục tiêu là runtime đúng, đủ và có thể vận hành**, không phải bằng mọi giá đạt image nhỏ nhất.

## 3. Chuẩn bị bài lab

### 3.1. Điều kiện và giới hạn

Bài lab giả định:

- Docker Engine đang chạy **Linux containers** và Docker CLI kết nối được.
- Có Docker Buildx/BuildKit để build Dockerfile multi-stage với automatic platform arguments.
- Có quyền tải base image ví dụ `golang:1.26-alpine`, hoặc base tương đương đang được chính sách tổ chức cho phép.
- Có `curl` trên host để thực hiện smoke test qua published port.
- Chạy trong máy lab/Engine dành cho phát triển, **không triển khai image minh họa lên production**.
- Các tên image/container `e2e-msb:*`, `e2e-msb-single`, `e2e-msb-multi` chưa thuộc workload khác.
- Host port `18084` còn trống; nếu không, đổi thành cổng loopback khác trong tất cả lệnh liên quan.

Các ví dụ shell dành cho POSIX shell (Linux, macOS, Git Bash/WSL). Trên Windows PowerShell, cú pháp biến/hậu kiểm có thể khác; Docker Engine vẫn cần Linux container mode.

Tag `golang:1.26-alpine` trong tài liệu là ví dụ có thể thay thế bởi **phiên bản được hỗ trợ và đã được kiểm duyệt**. Tag có thể thay đổi; production nên pin base image bằng digest thực. Không dùng một digest tự tạo.

### 3.2. Cấu trúc thư mục

```text
multi-stage-lab/
├── .dockerignore
├── main.go
├── Dockerfile.single
└── Dockerfile.multi
```

Đây là những file **người học tạo trong thư mục bài tập của mình**; bài Markdown là tài liệu hướng dẫn, không tự tạo các file này trong repository nội dung học.

### 3.3. File `.dockerignore`

```dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
dist/
build/
coverage/
```

`.dockerignore` giúp tránh gửi những file không liên quan/nhạy cảm vào Docker build context. Nó khác `.gitignore`: file bị Git bỏ qua vẫn có thể vào Docker context nếu không bị Docker ignore.

Trong lab, chỉ cần `main.go`. Hai Dockerfiles được truyền bằng `-f`; BuildKit nhận Dockerfile theo cơ chế của build frontend mà không đòi sao chép chúng vào runtime.

### 3.4. File `main.go`: một HTTP service có healthcheck tích hợp

```go
package main

import (
    "context"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    // Healthcheck chạy cùng binary, nhưng không khởi động server mới.
    if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
        client := &http.Client{Timeout: 2 * time.Second}
        response, err := client.Get("http://127.0.0.1:8080/ready")
        if err != nil {
            fmt.Fprintln(os.Stderr, err)
            os.Exit(1)
        }
        defer response.Body.Close()
        if response.StatusCode != http.StatusOK {
            fmt.Fprintln(os.Stderr, "unexpected status:", response.StatusCode)
            os.Exit(1)
        }
        return
    }

    mux := http.NewServeMux()
    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, "hello from multi-stage lab")
    })
    mux.HandleFunc("/live", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, "live")
    })
    mux.HandleFunc("/ready", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, "ready")
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    stop := make(chan os.Signal, 1)
    signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
    go func() {
        <-stop
        ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("shutdown failed: %v", err)
        }
    }()

    log.Println("listening on :8080")
    if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
        log.Fatal(err)
    }
}
```

Ứng dụng chỉ dùng Go standard library và không cần database/registry riêng hoặc tài khoản cloud. Các endpoint:

| Endpoint | Kết quả mong đợi | Mục đích |
|---|---|---|
| `GET /` | HTTP 200, `hello from multi-stage lab` | Smoke test ứng dụng |
| `GET /live` | HTTP 200, `live` | Liveness đơn giản |
| `GET /ready` | HTTP 200, `ready` | Readiness đơn giản |
| `/server healthcheck` | Exit 0 khi GET `/ready` trả 200; khác 0 khi không đạt | Dùng làm Docker HEALTHCHECK |

Lab không có dependency, vì vậy `/ready` chỉ kiểm tra HTTP service còn đáp ứng. Trong production, readiness phải phản ánh điều kiện nhận traffic có ý nghĩa; một endpoint luôn 200 không đủ để khẳng định database/cache đã sẵn sàng.

**Chi tiết quan trọng:** Tạo healthcheck ngay trong Go executable giải quyết vấn đề `scratch` **không có `/bin/sh` hay `curl`**. Không đặt `HEALTHCHECK CMD curl ...` cho scratch image nếu không sao chép curl và các dependencies của nó vào runtime.

## 4. Bản ban đầu: single-stage Dockerfile

Tạo `Dockerfile.single`:

```dockerfile
FROM golang:1.26-alpine

WORKDIR /app
COPY main.go .

RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" \
    -o /app/server /app/main.go

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/app/server", "healthcheck"]
ENTRYPOINT ["/app/server"]
```

### 4.1. Vì sao single-stage này không tối ưu cho runtime?

- `FROM golang:1.26-alpine` cung cấp SDK/compiler để build.
- `COPY main.go .` đưa source code vào cùng filesystem.
- `RUN go build ...` tạo executable tại `/app/server`.
- `USER 10001:10001` giúp process runtime không chạy với UID 0, nhưng không làm compiler biến mất.
- Image cuối **vẫn dựa trên toàn bộ filesystem của golang image**, trừ khi Dockerfile có các thao tác khác.

Dù bạn chạy `rm main.go` ở một `RUN` sau, source vẫn có thể tồn tại trong layer đã ghi trước đó; **đừng copy secrets vào build context/image rồi cố xóa để “làm sạch”**.

### 4.2. Ý nghĩa các flags Go

| Tùy chọn | Vì sao dùng trong lab |
|---|---|
| `CGO_ENABLED=0` | Tránh phụ thuộc CGO/các thư viện C trong chương trình pure Go |
| `-trimpath` | Giảm phụ thuộc đường dẫn build trong debug metadata |
| `-ldflags="-s -w"` | Loại bỏ symbol/debug information để giảm kích thước executable, có thể làm mất một số thông tin phục vụ debug |
| `-o /app/server` | Chọn vị trí output binary rõ ràng |

`CGO_ENABLED=0` **không làm mọi ứng dụng Go tự chạy được trên mọi OS/CPU**. Nếu source hoặc dependencies cần CGO, binary có thể không build được hoặc chức năng runtime khác; cần chọn đúng runtime base/libraries và kiểm thử thật.

### 4.3. Build và kiểm tra image một giai đoạn

Chạy trong thư mục `multi-stage-lab`:

```bash
docker context show
docker version

docker build \
  -f Dockerfile.single \
  -t e2e-msb:single \
  .

docker image inspect e2e-msb:single \
  --format 'ID={{.Id}} SizeBytes={{.Size}} User={{.Config.User}}'

docker history e2e-msb:single
```

Nếu không pull được base image, cần xử lý tên/registry/network/CA trước khi đánh giá kỹ thuật multi-stage. Không tự bật `insecure-registries` hoặc hạ TLS verification.

Đừng sử dụng một con số kích thước từ bài viết làm chuẩn. Kích thước thực phụ thuộc base image digest, Go version, architecture, builder và output artifact.

### 4.4. Chạy thử ứng dụng baseline

```bash
# Chỉ thực hiện khi tên container và host port chưa được dùng.
docker run --rm -d \
  --name e2e-msb-single \
  -p 127.0.0.1:18084:8080 \
  e2e-msb:single

curl -fsS http://127.0.0.1:18084/
curl -fsS http://127.0.0.1:18084/live
curl -fsS http://127.0.0.1:18084/ready

docker ps --filter name=e2e-msb-single
docker logs e2e-msb-single
```

Kỳ vọng lần lượt nhận:

```text
hello from multi-stage lab
live
ready
```

Chờ ít nhất đủ chu kỳ healthcheck rồi quan sát:

```bash
docker inspect e2e-msb-single \
  --format 'Status={{.State.Status}} Health={{.State.Health.Status}}'

docker exec e2e-msb-single /app/server healthcheck
```

Kết quả health thường chuyển `healthy` sau khi probe thành công. Nếu Docker mới tạo container, status có thể tạm là `starting`; không kết luận thất bại ngay lập tức.

**Lưu ý về mạng:** Các lệnh `curl` trên `127.0.0.1:18084` giả định Docker Engine local hoặc Docker Desktop hỗ trợ forwarding vào host đang chạy curl. Nếu CLI dùng **remote Docker context**, host port được publish trên **máy chạy daemon**, không tự xuất hiện ở localhost của laptop. Khi ấy kiểm tra từ đúng host hoặc dùng quy trình network test thích hợp đã được cấp phép.

### 4.5. Ghi baseline trước khi chuyển

| Thuộc tính | Cần ghi lại |
|---|---|
| Image | `e2e-msb:single`, `.Id`, `.Size` |
| Runtime user | `.Config.User` phải là `10001:10001` |
| HTTP | Status/body của `/`, `/live`, `/ready` |
| Health | `starting` rồi `healthy` theo probe |
| Logs | `listening on :8080` |
| Lifecycle | Start/stop bằng Docker, exit không bất thường |
| Build history | Các lệnh copy source, build và toolchain base |

Sau khi thu baseline, dừng container cũ để giải phóng host port cho image mới:

```bash
docker stop e2e-msb-single
```

Do container được chạy với `--rm`, nó thường được tự xóa sau khi dừng. **Không gọi `docker rm -f` trên một tên container không chắc thuộc lab**.

## 5. Chuyển sang multi-stage build: chỉ giữ executable trong runtime

Tạo file `Dockerfile.multi`:

```dockerfile
# syntax=docker/dockerfile:1

# BuildKit sử dụng kiến trúc của builder để chạy compiler.
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build

ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY main.go .

# Biên dịch binary thuần Go cho OS/CPU mà image đích sẽ chạy.
RUN mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" \
    -o /out/server /src/main.go

# Một filesystem runtime mới không mang theo Go toolchain.
FROM scratch AS runtime
COPY --from=build --chown=10001:10001 /out/server /server

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/server", "healthcheck"]
ENTRYPOINT ["/server"]
```

Đây là **Dockerfile chính của lab sau chuyển đổi**. Giữ cùng source `main.go`, build flags và HTTP port để so sánh được với bản single-stage.

### 5.1. Stage `build` làm gì?

1. `FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build` khởi tạo stage compiler trên platform builder, thay vì buộc chạy compiler từ một image target-architecture qua emulation trong các trường hợp cross-build.
2. `ARG TARGETOS` và `ARG TARGETARCH` đưa **automatic platform args của BuildKit** vào scope stage để dùng trong `RUN`.
3. `WORKDIR /src` và `COPY main.go .` đưa source cần build vào stage này.
4. `RUN mkdir -p /out ...` biên dịch static Go executable vào một đường dẫn xác định.

Với build mặc định trên Linux Engine và Buildx hỗ trợ, `TARGETOS` thường là `linux`; `TARGETARCH` theo target platform như `amd64` hoặc `arm64`. Khi dùng BuildKit, không cần đặt các giá trị này bằng tay nếu build target đã được xác định đúng.

### 5.2. Stage `runtime` làm gì?

1. `FROM scratch` khởi tạo image filesystem mới gần như rỗng.
2. `COPY --from=build --chown=10001:10001 /out/server /server` sao chép **một executable duy nhất**, thiết lập owner numeric.
3. `USER 10001:10001` chạy process dưới UID/GID không phải root.
4. `HEALTHCHECK ... CMD ["/server", "healthcheck"]` chạy chính binary ở chế độ probe; không phụ thuộc shell/curl.
5. `ENTRYPOINT ["/server"]` dùng **exec form**, giúp process nhận signal trực tiếp và gọi logic graceful shutdown.

Trong output runtime **không có** `/usr/local/go`, `/src/main.go` hoặc `/bin/sh` từ stage builder. Điều đó đúng vì chỉ copy `/out/server`. Tuy nhiên binary chứa Go standard library/link code cần thiết; **không thể suy rằng mọi lỗ hổng hoặc thành phần có rủi ro đã biến mất**.

### 5.3. Chú ý đường dẫn trong `COPY --from`

`COPY --from=build /out/server /server` lấy source từ filesystem của stage `build`, **không phải từ build context máy host**. Nếu builder xuất binary vào `/app/server` nhưng runtime stage lại copy từ `/out/server`, quá trình build sẽ thất bại vì file không tồn tại ở stage nguồn.

Việc đặt đường output rõ ràng giúp tránh lỗi này. Một cách thực hành tốt là **không dùng glob mơ hồ** như `COPY --from=build /out/* /` khi build tạo nhiều artifacts; chỉ copy những file runtime thật sự cần.

### 5.4. Vì sao không cần `RUN apk add ...` trong runtime?

`scratch` không có shell, package manager hoặc libc. Ứng dụng Go lab đã được build với `CGO_ENABLED=0` nên executable không cần libc loader trong hình thức này.

Nếu ứng dụng thật dùng thư viện native qua CGO, subprocess bên ngoài, dynamic TLS library, Chromium, font renderer hoặc timezone/CA files, việc dùng scratch **có thể làm runtime lỗi**. Khi ấy nên chọn base có đủ dependencies hoặc copy tập runtime files được xác minh (không copy cả toolchain). Xem phần 9–10.

## 6. Build image multi-stage và xác minh hành vi

### 6.1. Build với Buildx

```bash
# Thực hiện từ thư mục chứa main.go và Dockerfile.multi.
docker buildx version

docker buildx build \
  -f Dockerfile.multi \
  -t e2e-msb:multi \
  --load \
  .
```

`--load` nạp output một platform vào Docker image store của Engine hiện tại để `docker run` có thể sử dụng trong lab. Với Buildx builder/driver khác nhau, cơ chế xuất output có thể khác; nếu runner không hỗ trợ local load, chọn builder hoặc exporter phù hợp thay vì nghĩ rằng lệnh build đã tự push lên registry.

Trong lab này không chỉ định `--platform`, nên dự kiến build cho platform mặc định của builder/Engine đang dùng. **Xác minh platform trước khi chạy** nếu máy có nhiều kiến trúc hoặc Buildx được cấu hình remote.

### 6.2. Quan sát kích thước và layers

```bash
docker image inspect e2e-msb:multi \
  --format 'ID={{.Id}} SizeBytes={{.Size}} User={{.Config.User}}'

docker history e2e-msb:multi

docker image ls --filter reference='e2e-msb:*'
```

Bạn nên thấy:

- Runtime image size giảm đáng kể trong nhiều trường hợp vì không còn Go SDK và Alpine filesystem.
- Lịch sử image multi-stage chỉ phản ánh những thành phần thuộc runtime image được xuất, không phải toàn bộ các lệnh build stage như một runtime layer.
- Build cache và base images vẫn có thể hiện diện trên Docker/BuildKit host, vì image output và local cache có vòng đời khác nhau.

**Không tuyên bố “giảm đúng 90%” trước khi đo.** Kết quả thực tế phụ thuộc binary, architecture, options, image base versions và build engine.

### 6.3. Chạy image mới qua đúng port cũ

```bash
# Chỉ khi container single đã dừng và tên chưa bị chiếm.
docker run --rm -d \
  --name e2e-msb-multi \
  -p 127.0.0.1:18084:8080 \
  e2e-msb:multi

curl -fsS http://127.0.0.1:18084/
curl -fsS http://127.0.0.1:18084/live
curl -fsS http://127.0.0.1:18084/ready

docker ps --filter name=e2e-msb-multi
docker logs e2e-msb-multi
```

Kết quả HTTP phải **giống baseline**:

```text
hello from multi-stage lab
live
ready
```

Nếu `curl` chạy quá sớm trước khi server mở port, một request đầu có thể bị refused. Dùng retry có deadline để kiểm tra startup thay vì coi một lỗi thời điểm đầu là sự cố kiến trúc. Không retry vô hạn và không xóa logs khi test thất bại.

### 6.4. Xác minh healthcheck thật sự chạy trong scratch

```bash
docker inspect e2e-msb-multi \
  --format 'Status={{.State.Status}} Health={{.State.Health.Status}}'

docker exec e2e-msb-multi /server healthcheck
```

Lệnh `docker exec ... /server healthcheck` chạy một process nhỏ bên trong container, gọi loopback `/ready` rồi thoát với mã phù hợp. Không cần `sh` hoặc `curl` bên trong image.

Nếu output `Health=starting`, xem `start_period`, `interval`, `timeout` và `retries`, chờ chu kỳ probe. Nếu `unhealthy`, kiểm tra output health log và ứng dụng trước khi tăng các timeout một cách mù quáng.

### 6.5. Thử chứng minh shell không tồn tại — đây là kết quả dự kiến

```bash
# THỬ NGHIỆM CÓ CHỦ ĐÍCH FAIL; không dùng làm healthcheck.
docker exec e2e-msb-multi /bin/sh
```

Kỳ vọng báo không tìm thấy `/bin/sh` hoặc không thể khởi động process đó. Đây là một **đặc tính của scratch runtime**, không phải bằng chứng ứng dụng lỗi. Lệnh `docker exec e2e-msb-multi /server healthcheck` ở trên mới là cơ chế chẩn đoán có chủ đích.

Muốn debug sâu hơn, có thể dùng logs, `docker inspect`, metrics, công cụ bên ngoài container hoặc debug image/stage dành riêng **trong môi trường được phép**. Đừng cài shell vào production scratch image chỉ để thỏa một thói quen `docker exec sh`.

### 6.6. Dừng sạch và kiểm tra quyền process

```bash
docker inspect e2e-msb-multi \
  --format 'User={{.Config.User}} ReadonlyRootFS={{.HostConfig.ReadonlyRootfs}}'

docker stop --time 10 e2e-msb-multi
```

`User=10001:10001` cho biết Docker cấu hình user numeric, nhưng để xác minh mọi boundary bảo mật cần kiểm tra thêm capabilities, mounts, read-only rootfs và policy runtime. `ReadonlyRootFS=false` mặc định **không phải lỗi trong lab**, vì ví dụ chưa bật `--read-only`; `scratch` rỗng không tự đồng nghĩa root filesystem đã bị mount chỉ đọc.

Ứng dụng Go đã lắng nghe `SIGTERM` và gọi `Shutdown`, nên `docker stop` có cơ hội kết thúc gracefully. Nếu quá `stop timeout`, Docker có thể buộc dừng process; production cần kế hoạch flush state riêng.

## 7. So sánh có bằng chứng: trước và sau chuyển đổi

### 7.1. Bảng quan sát gợi ý

| Tiêu chí | Single-stage | Multi-stage | Ý nghĩa |
|---|---|---|---|
| Dockerfile | `Dockerfile.single` | `Dockerfile.multi` | Tách hay không tách builder/runtime |
| Base runtime | `golang:1.26-alpine` | `scratch` | Có/không mang toolchain và Alpine |
| Source trong runtime image | Có `/app/main.go` | Không có `/src/main.go` | Giảm file thừa |
| Compiler/toolchain | Có từ Go base | Không copy compiler từ builder | Giảm footprint runtime |
| Executable | `/app/server` | `/server` | Khác path, cùng behavior |
| Runtime UID/GID | `10001:10001` | `10001:10001` | Invariant về quyền |
| HTTP `/ready` | 200 | 200 | Invariant về readiness |
| Healthcheck | Binary probe | Binary probe | Không phụ thuộc shell/curl |
| Host port | `127.0.0.1:18084` | Giống | Giữ API exposure như cũ |
| Image size | Đo bằng `docker image inspect` | Đo bằng cùng lệnh | Không dự đoán số cụ thể |
| Shell có sẵn | Thường có `/bin/sh` từ Alpine | Không có shell | Debug strategy thay đổi |
| Build cache trên runner | Có | Có thể vẫn có | Không được nhầm cache với final image |

### 7.2. Lệnh thu thập số liệu

```bash
docker image inspect e2e-msb:single \
  --format 'single bytes={{.Size}} layers={{len .RootFS.Layers}}'

docker image inspect e2e-msb:multi \
  --format 'multi  bytes={{.Size}} layers={{len .RootFS.Layers}}'

docker image inspect e2e-msb:single \
  --format 'user={{.Config.User}} entry={{json .Config.Entrypoint}}'

docker image inspect e2e-msb:multi \
  --format 'user={{.Config.User}} entry={{json .Config.Entrypoint}}'
```

`.Size` cho biết image size do daemon báo, **không phải số byte disk sẽ được giải phóng** nếu xóa một tag, vì các layers có thể được chia sẻ. Các công cụ `docker history` và image metadata cũng không phải một phần mềm quét lỗ hổng đầy đủ.

### 7.3. Tính phần trăm thay đổi mà không làm tròn giả

Nếu muốn so sánh:

\[
\text{Mức giảm (\%)} =
\frac{\text{Size}_{single}-\text{Size}_{multi}}
{\text{Size}_{single}}\times 100
\]

Khi dùng số đo thực, điền vào công thức. Nếu image multi-stage lớn hơn trong một trường hợp bất thường (ví dụ copy nhầm assets lớn), công thức có thể cho kết quả âm; đó là tín hiệu cần điều tra, không phải lý do sửa số liệu.

### 7.4. Đừng chỉ so image size

Ngoài dung lượng, hãy kiểm tra:

- Image cuối còn secrets, source archives, package caches hoặc file không cần chạy không?
- Image có đúng kiến trúc cho môi trường deploy?
- Có đầy đủ CA certificates, timezone/locale data, dynamic libraries nếu ứng dụng cần không?
- User/capabilities/mounts/network exposure có khác ngoài dự kiến?
- Ứng dụng chạy, shutdown, ghi logs và healthcheck đúng không?
- Lỗ hổng runtime dependencies giảm hay chỉ số lượng packages giảm?
- Image artifacts có được gắn với source commit/digest đã kiểm thử không?

Một runtime image nhỏ nhưng mất quyền truy cập TLS, không xử lý shutdown hoặc không chứa dữ liệu cần thiết **không phải là một optimization thành công**.

## 8. Giải thích đúng về image layers và build cache

### 8.1. Vì sao xóa trong cùng stage có thể không thu hồi dữ liệu cũ?

Ví dụ:

```dockerfile
FROM alpine:3.20
COPY large-build-artifact.tar /tmp/large-build-artifact.tar
RUN rm /tmp/large-build-artifact.tar
```

Nếu file đã được ghi vào layer bởi `COPY`, một lệnh `rm` ở layer sau tạo thay đổi filesystem logic nhưng không nhất thiết xóa bytes khỏi layer trước trong image distribution.

Đây không phải hướng dẫn tạo image thật với file đó; ví dụ chỉ minh họa cơ chế layer. Đặc biệt, **không bao giờ copy secret rồi xóa sau**: dữ liệu có thể còn trong layers, build cache hoặc provenance metadata.

### 8.2. Multi-stage tách artifact boundary

Với:

```dockerfile
FROM golang:1.26-alpine AS build
# Tạo /out/server trong builder...

FROM scratch
COPY --from=build /out/server /server
```

Layer chứa Go toolchain/source ở stage builder không được tham chiếu làm runtime layers của image cuối. Chỉ file được `COPY --from` tạo thành phần cần thiết ở runtime.

**Tuy nhiên:** builder cache trên CI runner có thể còn lưu build source/intermediate state. Nếu build pipeline xử lý secrets, phải sử dụng BuildKit secret mounts/credential handling đúng cách và policy GC/retention riêng. Không kết luận multi-stage tự động ngăn mọi lộ lọt.

### 8.3. `docker history` và `docker system df` không trả lời cùng một câu hỏi

```bash
docker history e2e-msb:multi
docker system df
```

`docker history` giúp quan sát lớp/history được cấu thành trong image. `docker system df` cho biết tổng quan dung lượng objects trên Engine. Một image nhỏ sau multi-stage **có thể cùng tồn tại với build cache lớn**, đặc biệt trên runner lâu sống. Không chạy `docker system prune -a --volumes` trên shared CI host để “chứng minh optimization”.

### 8.4. Multi-stage có giúp build nhanh hơn không?

Không phải lúc nào. Multi-stage chủ yếu giúp **tách trách nhiệm và giảm runtime footprint**, còn build speed phụ thuộc cache, dependency download, Dockerfile ordering, BuildKit, remote cache và hardware.

- Khi cache hợp lệ, một số bước có thể được reuse giữa builds.
- Khi build cache lạnh, thời gian build còn bao gồm tải compiler/base image.
- Khi multi-platform, cross-compilation hoặc emulation có thể làm thời gian khác.
- `scratch` giúp runtime nhẹ, nhưng không làm compile Go tự động nhanh hơn.

**Đo build time trên cùng runner/cùng điều kiện** nếu mục tiêu của bạn còn bao gồm tốc độ CI.

## 9. Những thứ thường bị mất khi đổi base runtime

Một trong những nguyên nhân migration thất bại là chỉ kiểm tra image build thành công mà không kiểm tra **runtime dependencies**. Stage mới có thể nhỏ hơn nhưng không còn những file mà ứng dụng âm thầm sử dụng.

### 9.1. Dynamic linker và CGO

Với binary dynamically linked, Linux kernel có thể yêu cầu dynamic loader như `/lib64/ld-linux-x86-64.so.2` hoặc thư viện `libc.so`. Nếu chuyển binary đó vào `scratch` mà không copy đúng linker/libraries, lệnh `ENTRYPOINT` có thể báo:

```text
exec /server: no such file or directory
```

Điều gây nhầm lẫn: file `/server` **thực sự có tồn tại**, nhưng dynamic linker mà binary cần không có. Cần kiểm tra loại binary và dependencies trong builder/debug environment, không vội kết luận `COPY --from` sai.

Với lab, `CGO_ENABLED=0` và Go standard library giúp tạo binary không cần libc. Nhưng một ứng dụng dùng SQLite driver native, image processing, FFI hoặc native crypto có thể phải dùng CGO và một runtime base phù hợp.

**Chọn runtime theo dependencies**, không ép mọi ngôn ngữ sang `scratch`.

### 9.2. CA certificates và HTTPS client

Go HTTP server của lab chỉ phục vụ HTTP trên loopback/port 8080; nó không tải dữ liệu HTTPS bên ngoài. Nếu một ứng dụng thực có outbound request tới `https://api.example.com` hoặc private registry/service, `scratch` có thể thiếu CA trust store, dẫn tới:

```text
x509: certificate signed by unknown authority
```

Một giải pháp khi thực sự cần CA bundle là thêm một stage chuyên trách đã được review:

```dockerfile
# Snippet minh họa cho một Dockerfile khác, không thay thế
# trực tiếp toàn bộ file Dockerfile.multi của lab.
FROM alpine:3.21 AS certs
RUN apk add --no-cache ca-certificates

# ... stage build tạo /out/server ...

FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=certs /etc/ssl/certs/ca-certificates.crt \
     /etc/ssl/certs/ca-certificates.crt
USER 10001:10001
ENTRYPOINT ["/server"]
```

Đây là **mẫu tích hợp khi app có HTTPS outbound**; cần có stage `build` như phần 5 và quyền pull/cài package tương ứng. Base image và package versions nên được quản lý/pin theo policy. Đừng sao chép cert từ một endpoint đáng ngờ rồi tin cậy ngay: CA phải đến từ nguồn PKI hợp lệ.

Một lựa chọn khác là dùng runtime base có CA bundle được duy trì (slim/distroless phù hợp). Dù dùng phương án nào, phải test HTTPS/TLS verification từ runtime thật. **Không tắt xác minh TLS** để hợp thức hóa một image thiếu CA.

### 9.3. Timezone, locale và user database

`scratch` không có đầy đủ `/usr/share/zoneinfo`, locale files hoặc `/etc/passwd` như nhiều distro images.

- Chương trình cần timezone IANA cụ thể có thể cần `tzdata` hoặc cách nhúng dữ liệu timezone trong ứng dụng.
- Các thao tác tra tên user từ `/etc/passwd` có thể thất bại khi chỉ khai báo `USER 10001:10001`. Numeric UID vẫn có ý nghĩa ở Linux kernel và Docker runtime.
- Những thư viện dựa trên locale, fonts hoặc hệ thống chứng chỉ có thể cần runtime files riêng.

**Không khắc phục bằng cách chuyển về root** nếu lỗi thực do thiếu user database; hãy xác định đúng dependencies và thiết kế user/FS.

### 9.4. Không có shell/curl/package manager để debug

Chuyển sang `scratch` thường làm các thói quen sau thất bại:

```bash
# MINH HỌA lệnh dự kiến FAIL trong scratch image lab.
docker exec e2e-msb-multi sh
docker exec e2e-msb-multi curl http://127.0.0.1:8080/ready
```

Giải pháp có kiểm soát:

1. Thiết kế health/probe trong ứng dụng hoặc binary phụ nhỏ chỉ phục vụ chẩn đoán.
2. Quan sát logs, image metadata và Docker health history từ host.
3. Dùng debug container/image riêng được phê duyệt, chạy cùng network hoặc namespace **khi cần và an toàn**, không bổ sung công cụ vào production image mặc định.
4. Có runbook để người trực vận hành hiểu sự khác biệt giữa “thiếu shell” và “ứng dụng đã crash”.

Việc giảm tools runtime là một **trade-off vận hành**, không chỉ là một điểm số bảo mật.

### 9.5. File permissions và writable paths

Khi sao chép binary sang scratch với `--chown=10001:10001`, process có thể đọc và thực thi binary. Nhưng những ứng dụng cần ghi logs ra file, tạo upload/cache ở `/tmp` hoặc ghi certificates có thể thất bại vì các thư mục không tồn tại hoặc không có quyền ghi.

Nguyên tắc tốt:

- In log ra stdout/stderr, để Docker logging driver/collector thu thập.
- Tạo/mount volumes hoặc tmpfs có ownership phù hợp cho đường cần ghi.
- Tránh ghi vào root filesystem nếu thiết kế có thể dùng `read_only`.
- Kiểm tra quyền thật của UID/GID runtime, không chỉ Dockerfile `USER`.

Lab không ghi dữ liệu ra file nên giữ được runtime tối giản. Nếu mở rộng app, phải bổ sung acceptance tests tương ứng.

## 10. Không phải mọi Dockerfile đều chuyển theo cùng một công thức

Lab Go minh họa trường hợp **compiled static executable**. Với những công nghệ khác, runtime còn cần interpreter/VM hoặc shared libraries.

### 10.1. Node.js

Một ứng dụng Node có thể build TypeScript/assets ở stage builder, nhưng runtime vẫn cần Node.js:

```dockerfile
# CẤU TRÚC MINH HỌA, chưa đủ để build một project bất kỳ.
FROM node:24-alpine AS build
WORKDIR /app
# Copy lockfile, install dependencies, build...

FROM node:24-alpine AS runtime
WORKDIR /app
# Chỉ copy output, dependencies production và package metadata cần thiết.
# Không copy toàn bộ dev tools/source không cần thiết.
```

Không copy chỉ `dist/` rồi kỳ vọng app chạy nếu nó còn cần runtime dependencies. Phải kiểm thử thư viện native trên Alpine/musl hoặc chọn base tương thích với packages sử dụng.

### 10.2. Java

Java có thể biên dịch và đóng gói JAR bằng JDK/Maven/Gradle ở stage build, sau đó chạy với runtime chỉ có JRE:

```text
Stage builder: JDK + build tool + source
         ↓ tạo app.jar
Stage runtime: JRE + app.jar + runtime cert/config
```

`scratch` không thể chạy file `.jar` thông thường nếu không có Java runtime phù hợp. Cần chọn JVM/JRE version tương thích, CA/timezone và memory settings; không copy trọn toolchain nếu runtime chỉ cần JRE.

### 10.3. Python

Ứng dụng Python thường cần interpreter, installed runtime wheels/packages và native libraries. Multi-stage có thể tạo wheels/virtualenv ở builder rồi copy artifacts cần thiết vào Python slim runtime tương thích:

```text
Stage builder: Python + compilers + build deps → wheels
Stage runtime: Python interpreter + wheels/runtime deps
```

Copy virtualenv giữa hai images có base paths/glibc khác nhau có thể lỗi; hãy bảo đảm Python version, ABI, native dependencies và đường dẫn phù hợp.

### 10.4. Frontend tĩnh

Một frontend build JavaScript assets ở Node builder có thể chỉ cần Nginx/Caddy/HTTP static server ở runtime:

```text
Node build stage: npm ci + npm run build → static assets
Runtime: web server nhẹ phục vụ assets
```

Nhưng phải giữ cấu hình server, MIME types, cache headers, fallback routing cho SPA, TLS và user permissions. Sự tối giản image không thay thế kiểm thử HTTP behavior.

### 10.5. Checklist khi chọn runtime base

| Câu hỏi | Go lab scratch | Ứng dụng có interpreter/native deps |
|---|---|---|
| Exe có chạy không cần libc không? | Có, do `CGO_ENABLED=0` | Phải kiểm chứng |
| Có cần shell/process supervisor? | Không | Tùy app |
| Có cần CA trust store? | Không cho app demo; có nếu outbound HTTPS | Thường cần |
| Có cần timezone/font/locale? | Không trong lab | Có thể cần |
| Có cần ghi file vào đường dẫn nào? | Không | Cần xác minh mount/permission |
| Có thể chạy non-root? | Có | Nên thiết kế và test |
| Healthcheck có chạy không cần curl? | Có, nhờ binary mode | Phải chuẩn bị probe phù hợp |
| Debug runtime bằng cách nào? | Logs, inspect, healthcheck, debug stage ngoài | Tùy runtime |

**Công thức tổng quát:** builder chứa công cụ **tạo artifact**, runtime chứa **artifact và mọi dependencies cần chạy**, không ít hơn và cũng không nhiều hơn nếu không cần.

## 11. Multi-stage và BuildKit caching: tối ưu thêm mà không làm sai output

### 11.1. Tối ưu thứ tự `COPY`/dependencies

Trong lab chỉ có `main.go`, nên Dockerfile đơn giản. Với ứng dụng Go thực có `go.mod`/`go.sum`, có thể tận dụng cache:

```dockerfile
# Snippet dành cho dự án Go modules thực, không chạy với lab chỉ có main.go.
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

Nếu chỉ source code thay nhưng `go.mod`/`go.sum` không đổi, bước tải modules có cơ hội reuse cache. Trong sản phẩm thật, cần pin module versions, kiểm tra checksums, trust proxy và kiểm soát build context.

### 11.2. Cache mount của BuildKit

Với BuildKit frontend phù hợp:

```dockerfile
# Ví dụ ý tưởng cho Go modules; yêu cầu go.mod/go.sum và module cache.
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/server ./cmd/server
```

Cache mounts có thể giảm thời gian build, nhưng **không thuộc runtime output** trừ khi bị copy vào artifact. Chúng không nên được dùng để giữ secrets hoặc dữ liệu cần tính đúng đắn như nguồn duy nhất.

Nếu builder chạy trên runner dùng chung, đừng tự gọi `docker builder prune -a` trong mỗi job. Nên có policy quản trị cache/quotas/TTL và không để một pipeline xóa cache của pipeline khác.

### 11.3. `--no-cache` không phải giải pháp triển khai

`docker build --no-cache` hữu ích để điều tra một số giả thuyết về cache, nhưng không giải quyết:

- Source/Docker build context sai.
- Base image tag thay đổi.
- Dependency không được pin.
- Runtime binary thiếu CA hoặc dynamic linker.
- Container chưa được recreate sau khi image/config đổi.

Thực hành tốt là xác định đúng cache inputs, không tắt cache vĩnh viễn vì nghi ngờ.

### 11.4. Build reproducibility khác với runtime image nhỏ

Image multi-stage có thể rất nhỏ nhưng vẫn không tái lập được nếu:

- Base image dùng tag mutable.
- `go build` lấy modules chưa pin.
- Build tools/metadata/timestamps khác nhau.
- CI runner thêm file không nằm trong Git.
- Toolchain khác version hoặc target platform.

Khi phát hành, dùng commit SHA cố định, base digest được phê duyệt, lockfiles và Buildx builder version có kiểm soát; ghi registry manifest/index digest sau push. Một image nhỏ không chứng minh source provenance hoặc chữ ký hợp lệ.

## 12. Mở rộng: build multi-platform cho `linux/amd64` và `linux/arm64`

Multi-stage và multi-platform là **hai ý tưởng khác nhau**:

- Multi-stage: tách các **vai trò builder/runtime** trong Dockerfile.
- Multi-platform: tạo image manifests cho **nhiều OS/CPU architectures**, thường được phân phối qua OCI image index.

Dockerfile lab dùng `FROM --platform=$BUILDPLATFORM` và `ARG TARGETOS TARGETARCH` để ứng dụng pure Go có thể được cross-compile từ kiến trúc của builder sang target architecture.

### 12.1. Vì sao `--platform=$BUILDPLATFORM` có ích?

Ví dụ builder chạy `linux/amd64` nhưng cần output `linux/arm64`:

```text
BUILDPLATFORM = linux/amd64   → chạy Go compiler amd64
TARGETPLATFORM = linux/arm64  → biên dịch binary GOARCH=arm64
```

Nếu đặt compiler stage lên target platform ARM64, một builder AMD64 không có native ARM có thể cần QEMU/emulation để chạy compiler, làm build chậm hơn hoặc lỗi. Với **pure Go + CGO disabled**, cross-compile thường giúp tránh việc thực thi compiler qua emulation. Tuy nhiên có thể vẫn cần emulation/native runners cho tests hoặc các lệnh build khác.

### 12.2. Kiểm tra builder đang dùng

```bash
docker buildx ls
docker buildx inspect
```

Đây là các lệnh quan sát. Builder driver/config sẽ quyết định platforms và exporters có thể dùng. Không tự tạo/xóa builder dùng chung chỉ để chạy ví dụ.

### 12.3. Build cho một platform và kiểm thử

Nếu host của bạn chạy AMD64 và builder hỗ trợ:

```bash
docker buildx build \
  --platform linux/amd64 \
  -f Dockerfile.multi \
  -t e2e-msb:amd64 \
  --load \
  .
```

Sau đó có thể chạy kiểm thử trên host AMD64. Nếu máy là ARM64, yêu cầu `linux/amd64` có thể load được nhưng **không bảo đảm execute được** khi runtime thiếu binary emulation. Cần kiểm thử trên target architecture thật hoặc môi trường tương thích đã được cấu hình.

### 12.4. Phát hành nhiều platform qua registry

Trong một pipeline **đã được cấp phép push** và có biến `IMAGE_REPO`, `RELEASE_TAG` hợp lệ:

```bash
# TEMPLATE cho CI release; không chạy nguyên văn khi chưa có credentials.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -f Dockerfile.multi \
  --tag "$IMAGE_REPO:$RELEASE_TAG" \
  --provenance=mode=min \
  --push \
  .

docker buildx imagetools inspect "$IMAGE_REPO:$RELEASE_TAG"
```

Một multi-platform build thường dùng `--push` để xuất manifest/index lên registry. `--load` vào classic Docker image store thường có giới hạn với multi-platform output; một số image stores hỗ trợ nhiều platform, nên phải kiểm tra Engine/driver thực thay vì giả định mọi máy xử lý giống nhau.

Sau push, ghi **index digest hoặc manifest digest phù hợp với release target**. Nếu deployment dùng `repo@sha256:digest`, đó phải là descriptor thực ở registry đích, không phải `docker image inspect .Id` của một local image config.

### 12.5. Build success không thay test trên từng platform

| Kết quả | Nó chứng minh | Chưa chứng minh |
|---|---|---|
| Buildx xuất hai manifests thành công | Có output cho hai target platforms | Ứng dụng chạy đúng trên cả hai |
| `imagetools inspect` thấy amd64/arm64 | Registry index chứa descriptors phù hợp | Runtime dependencies không bị thiếu |
| Smoke test trên amd64 pass | Artifact amd64 chạy được trong môi trường test | Artifact arm64 cũng pass |
| Smoke test trên arm64 pass | Artifact arm64 chạy được trong môi trường test | Hành vi production dưới tải đã đủ |

Khi dùng native CGO libraries hoặc cross-build không thuần Go, cần toolchain và sysroot phù hợp cho target architecture. `GOOS`/`GOARCH` chỉ giải quyết một phần vấn đề.

## 13. Tích hợp phiên bản multi-stage vào Docker Compose

Nếu dự án đã triển khai bằng Compose, có thể chỉ định stage runtime bằng Dockerfile build settings.

### 13.1. File `compose.lab.yaml` tùy chọn

Bạn có thể tạo thêm file sau **trong thư mục lab** (không cần để hoàn thành phần 4–7):

```yaml
name: e2e-msb-lab

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.multi
      target: runtime
    image: e2e-msb:compose
    ports:
      - "127.0.0.1:18084:8080"
    restart: "no"
```

`target: runtime` là tên stage `AS runtime`, không phải đường dẫn file. Docker Compose truyền build settings qua Builder hỗ trợ. Nếu project đã dùng biến môi trường, build args hoặc override khác, cần kiểm tra merged config thực trước khi áp dụng.

### 13.2. Chạy thử Compose mà không va chạm container trước

Chỉ thực hiện sau khi đã dừng `e2e-msb-single` và `e2e-msb-multi` để giải phóng host port:

```bash
docker compose -f compose.lab.yaml config
docker compose -f compose.lab.yaml up -d --build
docker compose -f compose.lab.yaml ps -a

curl -fsS http://127.0.0.1:18084/ready
docker compose -f compose.lab.yaml logs --tail=30 api
```

Kiểm tra Docker health khi probe chạy đủ lâu. Nếu Compose version hỗ trợ `--wait`, có thể chọn một bước chờ readiness có giới hạn; dù vậy **healthcheck không thay end-to-end test nghiệp vụ**.

### 13.3. Dọn đúng Compose project sau lab

```bash
docker compose -f compose.lab.yaml down
```

Đây chỉ là lab không có volume. Không dùng `down -v` hoặc `docker system prune` để “chắc chắn sạch”: những lệnh đó có phạm vi rộng hơn, có thể xóa tài nguyên cần giữ của workflow khác.

Không dùng lại project name `e2e-msb-lab` nếu trên Engine đang có project khác cùng tên; trong CI dùng project name riêng theo job attempt. Các tags đã build có thể nằm trong cache hợp lệ sau `down`.

### 13.4. Compose `restart` khác recreate image

Sau khi thay Dockerfile:

- `docker compose restart` chỉ restart container đã tồn tại, **không tự rebuild image hay đảm bảo tạo container mới**.
- `docker compose up -d --build` yêu cầu build theo config hiện hành và áp dụng thay đổi có thể dẫn tới recreate.
- Người vận hành vẫn phải xác minh **container/image ID và behavior** sau rollout.

Một Dockerfile multi-stage viết đúng nhưng production container vẫn chạy single-stage image cũ thì migration **chưa được áp dụng**.

## 14. CI/CD: xây đúng target, test đúng artifact, xuất đúng image

### 14.1. Quy trình khuyến nghị

```mermaid
flowchart TD
    A["Checkout source commit đã duyệt"] --> B["Validate source + Dockerfile"]
    B --> C["Build multi-stage target runtime"]
    C --> D["Static/runtime security checks"]
    D --> E["Test container health và HTTP contract"]
    E --> F{"PASS?"}
    F -->|"Không"| G["Lưu logs/evidence, fail pipeline"]
    F -->|"Có"| H["Push đúng artifact / index"]
    H --> I["Ghi digest, SBOM/provenance"]
    I --> J["Verify source, signature và digest"]
    J --> K["Deploy image@sha256"]
    K --> L["Smoke test, health và monitor"]
    L --> M["Giữ rollback digest"]
```

Điểm quan trọng là **không tuyên bố “đã test image X” nếu pipeline lại build ra artifact Y để push mà không kiểm chứng nó**. Nếu pipeline build lại ở job khác, output có thể khác do base tag/toolchain/dependencies/time.

### 14.2. Mẫu smoke test CI dùng container riêng theo job

Đây là ví dụ Bash/Buildx dành cho một runner lab, **không cần publish host port**. CI cấp `CI_JOB_ID` dạng số và `CI_RUN_ATTEMPT` riêng; nếu runner chia sẻ Engine, nền tảng phải bảo đảm tên container duy nhất trên phạm vi đó.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI job ID required}"
: "${CI_RUN_ATTEMPT:=1}"
[[ "$CI_JOB_ID" =~ ^[0-9]+$ ]] || exit 2
[[ "$CI_RUN_ATTEMPT" =~ ^[0-9]+$ ]] || exit 2

NAME="e2e-msb-ci-${CI_JOB_ID}-${CI_RUN_ATTEMPT}"
IMAGE="e2e-msb:ci-${CI_JOB_ID}-${CI_RUN_ATTEMPT}"
CID=""

cleanup() {
  original_rc=$?
  trap - EXIT
  if [ -n "$CID" ]; then
    docker rm -f "$CID" >/dev/null 2>&1 || {
      echo "Cleanup failed for $CID" >&2
      if [ "$original_rc" -eq 0 ]; then
        original_rc=70
      fi
    }
  fi
  exit "$original_rc"
}
trap cleanup EXIT

# Bản build này có một target platform để load và test local.
docker buildx build \
  -f Dockerfile.multi \
  --target runtime \
  -t "$IMAGE" \
  --load \
  .

# Không xóa container trùng tên: nếu tên đã có, create phải fail.
CID=$(docker run -d \
  --name "$NAME" \
  --label "com.example.ci.job-id=$CI_JOB_ID" \
  "$IMAGE")

ready=0
for ((attempt=1; attempt<=20; attempt++)); do
  if docker exec "$CID" /server healthcheck >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done

if [ "$ready" -ne 1 ]; then
  docker logs "$CID" >&2 || true
  echo "Readiness timeout" >&2
  exit 1
fi

docker inspect "$CID" \
  --format 'User={{.Config.User}} Status={{.State.Status}}'
echo "Multi-stage runtime smoke test passed"
```

**Lưu ý script:**

- Tên/label chỉ giúp quản lý resources, không phải boundary bảo mật giữa jobs có quyền Docker API; ưu tiên runner cô lập cho code không tin cậy.
- `CID` chỉ được gán sau khi `docker run` thành công. Nếu tên trùng, lệnh create fail và `cleanup` **không xóa container cùng tên của người khác**.
- Cleanup bảo toàn exit code test; nếu test pass nhưng xóa container fail, trả code khác 0 để CI không coi cleanup thành công.
- Dùng retry có giới hạn cho readiness thay vì `sleep` một lần rồi đoán.
- Smoke test gọi `/ready` từ **inside container** bằng binary healthcheck, không kiểm tra host publishing/ingress. CI thực cần thêm integration test qua đúng network path.
- Image tag local và builder cache còn có thể nằm trên runner sau job; để platform quản lý policy GC. Không prune shared cache trong hook cleanup.
- Với CI provider không dùng IDs dạng số, cần quy tắc tạo tên unique khác, không thay bằng một tên cố định.

### 14.3. Kiểm tra release identity

Trong pipeline phát hành, image từ multi-stage nên gắn với **source commit đã xác minh** và OCI digest. Ví dụ:

```text
Source commit: <full Git SHA>
Dockerfile: Dockerfile.multi, target runtime
Build platform: linux/amd64, linux/arm64
Runtime base: scratch (+ explicit runtime dependencies)
Registry artifact: repo@sha256:<digest>
Tests: HTTP/health, non-root, platform, resource/security
```

Ghi một tag như `app:latest` không chứng minh artifact đã được test. Nếu dùng `--provenance` hoặc SBOM của Buildx, cần verify attestation subject digest và builder/source identity theo release policy; **tạo metadata không đồng nghĩa xác minh metadata**.

### 14.4. Scan đúng runtime image và cả build chain

Multi-stage giảm số package/công cụ trong image cuối, nên security scanner của runtime image có thể thấy ít dependencies hơn. Nhưng:

- Builder base/toolchain vẫn là **build-chain dependency** cần cập nhật/kiểm soát.
- Go binary có thể embed libraries/modules không xuất hiện như OS packages.
- Vulnerability scanners có coverage và false negatives khác nhau.
- Source, SBOM, provenance, signatures và CI permissions vẫn quan trọng.
- Giảm số CVE scanner báo không đồng nghĩa fix mọi rủi ro hoặc đảm bảo compliance.

Một security gate tốt vừa kiểm tra **runtime artifact**, vừa kiểm soát **builder/source/dependencies**, thay vì chỉ đếm số lượng packages.

### 14.5. Rollout và rollback

Giả sử single-stage image đã chạy production:

```text
Old release: source commit S → runtime digest D1 (single-stage)
New release: source commit S → runtime digest D2 (multi-stage)
```

Migration có thể giữ cùng source commit `S` để giảm số biến thay đổi. Nếu behavior khác, ta ưu tiên kiểm tra runtime packaging, dependencies hoặc config thay vì đồng thời đoán lỗi source code mới.

Trước khi deploy D2, giữ D1 và chuẩn bị rollback **đúng digest D1**, không dựa vào mutable tag. Nếu có thay đổi database/schema/volume/config, cần đánh giá tương thích riêng; rollback image không tự rollback dữ liệu.

## 15. Troubleshooting khi chuyển single-stage sang multi-stage

Không phải mọi lỗi sau migration đều do `scratch`. Phải phân biệt lỗi **build**, **image export**, **container startup** và **runtime request** để sửa đúng lớp.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và khắc phục |
|---|---|---|
| `failed to calculate checksum` hoặc `COPY main.go: not found` | Build context sai, file thiếu hoặc `.dockerignore` loại file | Kiểm tra dấu `.` cuối lệnh build, tên file và context thực |
| `COPY --from=build ... not found` | Builder xuất binary sang đường khác, hoặc target stage chưa build được | Đối chiếu `-o /out/server` với `COPY --from=build /out/server` |
| `RUN go build` báo không có `go.mod`/package | Lệnh build giả định module/package không tồn tại | Lab build trực tiếp `/src/main.go`; dự án thực cần `go.mod` và dependencies |
| Build không nhận `BUILDPLATFORM`/`TARGETARCH` | Legacy builder hoặc Dockerfile dùng args sai scope | Dùng BuildKit/Buildx tương thích; khai báo `ARG TARGETOS TARGETARCH` trong stage |
| `GOOS`/`GOARCH` sai | Target platform không được đặt/chuyển đúng | Xác minh `docker buildx inspect` và build `--platform` |
| `exec /server: no such file or directory` dù binary đã copy | Dynamic loader hoặc runtime dependency thiếu; cũng có thể đường binary sai | Kiểm tra file target, static/dynamic linking, interpreter và architecture |
| `exec format error` | Binary cho OS/CPU khác môi trường chạy | Build đúng `TARGETOS/TARGETARCH`; kiểm tra manifest và node architecture |
| `permission denied` khi chạy `/server` | Executable mode, filesystem mount option hoặc quyền chưa đúng | Kiểm tra mode artifact, COPY/USER, mount policy; không dùng root để che vấn đề |
| Container dừng ngay | Entrypoint/args sai, startup lỗi | `docker logs`, `docker inspect .State`, chạy test binary từ stage/debug phù hợp |
| `docker exec ... sh` thất bại | Scratch không có shell | Đây là hành vi dự kiến; dùng `/server healthcheck` và logs |
| Healthcheck `unhealthy` | Probe fail, timing sai hoặc ứng dụng chưa ready | Kiểm tra Docker Health.Log, status HTTP, startup timing |
| Host `curl` refused nhưng container healthy | Published port sai, Docker context remote, firewall/port conflict | Kiểm tra `docker port`, Engine host và đường truy cập |
| HTTPS outbound báo `x509 unknown authority` | Scratch thiếu CA bundle hoặc CA chưa được trust | Bổ sung CA từ nguồn hợp lệ hoặc chọn runtime base có CA; không tắt TLS |
| Local timezone không hoạt động | Runtime thiếu zoneinfo data | Dùng UTC hoặc cung cấp tzdata/embedded zone database phù hợp |
| Ứng dụng dùng CGO crash/không start | Native libs/loader không tồn tại trong scratch | Chọn runtime base tương thích, copy đúng native runtime dependencies |
| Ghi `/tmp`/`/data` bị từ chối | Directory thiếu hoặc UID/GID không đủ quyền | Cấu hình tmpfs/volume và ownership theo nhu cầu |
| `docker buildx build --load` multi-platform lỗi | Exporter/image store không hỗ trợ multi-platform load theo cấu hình | Dùng registry exporter `--push` hoặc store hỗ trợ; test platform riêng |
| Image multi-stage không nhỏ hơn | Copy nhầm cả source/deps, runtime base lớn hoặc build sai target | Xem `docker history`, `inspect .Size`, `--target` và COPY paths |
| `docker system df` không giảm dù image runtime nhỏ | Builder cache/base layers vẫn còn trên Engine | Phân biệt runtime distribution size với host cache; GC theo platform policy |
| `docker compose up` vẫn chạy image cũ | Không rebuild/recreate đúng service hoặc context | `docker compose config`, `up -d --build`, inspect container image |
| Base image pull thất bại | Auth, registry, DNS, proxy, TLS/rate limit | Sửa đúng đường pull tại builder/Engine; không mở insecure registry |
| CI green nhưng production lỗi | Test chỉ chạy một platform/path, runtime config khác | Smoke test artifact theo digest/target architecture và observability sau deploy |

### 15.1. Sơ đồ điều tra

```mermaid
flowchart TD
    A["Multi-stage image không đạt"] --> B{"Build stage thành công?"}
    B -->|"Không"| C["Context, COPY, Go args, dependencies"]
    B -->|"Có"| D{"Runtime image xuất đúng?"}
    D -->|"Không"| E["--target, --load/--push, manifest"]
    D -->|"Có"| F{"Container khởi động?"}
    F -->|"Không"| G["Binary path, exec format, dynamic loader, permissions"]
    F -->|"Có"| H{"Health và HTTP đúng?"}
    H -->|"Không"| I["Logs, probe, runtime files, network"]
    H -->|"Có"| J{"Security/data/size invariants đạt?"}
    J -->|"Không"| K["Inspect image, UID, mounts, deps, scan"]
    J -->|"Có"| L["Test platform, ghi digest và phát hành có kiểm soát"]
```

### 15.2. Lệnh đọc trạng thái hữu ích

```bash
docker image inspect e2e-msb:multi
docker history e2e-msb:multi

# Chỉ khi container lab đang tồn tại.
docker logs e2e-msb-multi
docker inspect e2e-msb-multi \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Health={{json .State.Health}}'

docker buildx ls
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
```

`docker inspect` có thể chứa biến môi trường hoặc đường mount nhạy cảm trong hệ thống thật. **Không lưu nguyên output vào ticket công khai**; chọn field cần thiết và che secret.

### 15.3. Khi xảy ra lỗi `no such file or directory` bất thường

Đừng vội sửa `COPY` nếu Dockerfile đã copy đúng file. Thực hiện theo thứ tự:

1. Xác minh image thực trong container là `e2e-msb:multi` đúng ID/digest.
2. Xác minh `ENTRYPOINT` trỏ tới path có trong runtime stage đã build.
3. Xem binary target OS/CPU và loại executable ở **builder/debug environment**, không phụ thuộc shell trong scratch.
4. Kiểm tra dynamic interpreter và shared libraries nếu không dùng pure Go static binary.
5. Nếu lỗi chỉ xảy ra trên ARM64/AMD64, đối chiếu manifest/index và runtime architecture.

Với Go app của lab, `CGO_ENABLED=0` làm giả thuyết thiếu libc ít khả năng hơn; lỗi path/arch hoặc output image vẫn cần kiểm chứng bằng bằng chứng.

### 15.4. Khi runtime thiếu TLS certificates

Nếu app phát sinh x509 chỉ sau khi chuyển sang scratch, hãy so sánh:

- Image cũ có CA bundle ở đâu?
- Image mới có CA bundle không và Go runtime có đọc được không?
- URL/hostname của dịch vụ đích có SAN/chain hợp lệ?
- Có private CA hoặc corporate TLS inspection cần cấp trust chính thức?

Chỉ khi xác minh đúng certificate chain mới bổ sung CA hợp lệ hoặc chọn runtime base phù hợp. Không dùng `curl -k` hay bỏ qua TLS verification để “chứng minh image chạy được”.

## 16. Security: multi-stage giúp giảm footprint nhưng không phải bản vá tổng quát

### 16.1. Những bề mặt rủi ro được giảm trong lab

Image multi-stage không còn:

- Go compiler/SDK từ builder.
- Source `main.go` ở runtime filesystem.
- Alpine shell/package manager từ builder.
- Một phần build-related tools và packages vốn không cần cho ứng dụng.

Điều đó có thể giảm số components phải bảo trì trong runtime và giảm một số đường tấn công. Nhưng **không làm mọi CVE biến mất**, không thay vulnerability scanning hoặc runtime hardening.

### 16.2. Những rủi ro vẫn còn

| Lớp | Ví dụ rủi ro còn lại | Biện pháp |
|---|---|---|
| Source code | Logic bug, SSRF, injection | Tests, review, scanning và controls ứng dụng |
| Go binary | Lỗ hổng trong standard library/dependencies được link | Upgrade toolchain, SBOM và rebuild |
| Runtime permissions | Container có thể bị cấp caps/mounts quá rộng | USER, cap drop, read-only FS, mount restrictions |
| Network | Endpoint bị publish ra ngoài không chủ đích | Bind loopback khi lab, firewall/ingress policies |
| Supply chain | Base image/builder/repository bị thay | Pin digest, provenance, signatures và CI identity |
| Build secrets | Credential lọt vào image hoặc cache | BuildKit secret mounts, không dùng ARG/COPY secrets |
| Data | Volume/bind mount sai permissions, mất dữ liệu khi recreate | Backup, identity, mount policy và lifecycle tests |
| Availability | Startup chậm, healthcheck fail, memory/resource limits | Readiness, resource tests, observability và rollback |

### 16.3. Numeric non-root user là một lớp, không phải toàn bộ phòng vệ

`USER 10001:10001` giúp giảm quyền mặc định của process bên trong Linux container. Tuy nhiên:

- UID trên host và user namespace/rootless mode có thể có semantics riêng khi bind mount.
- Docker runtime vẫn cần giới hạn capabilities và các mounts nhạy cảm.
- Nếu image chạy với `--privileged` hoặc mount Docker socket, non-root trong Dockerfile **không giải quyết toàn bộ quyền truy cập host**.
- Không cần file `/etc/passwd` để Linux kernel nhận numeric UID, nhưng một số thư viện/app có thể yêu cầu user database.

Trong production, đánh giá thêm `read_only`, `cap_drop`, `security_opt`, seccomp/AppArmor/SELinux và network policy theo môi trường; không áp dụng flags mù quáng khi chưa test workload.

### 16.4. Tại sao không dùng secret trong build ARG?

`ARG` và một số build metadata/history/provenance có thể làm lộ giá trị không phù hợp để lưu lâu dài. Không viết:

```dockerfile
# ANTI-PATTERN: chỉ minh họa, không dùng trong Dockerfile thực.
ARG GITHUB_TOKEN
RUN echo "$GITHUB_TOKEN"
```

Nếu builder cần download private modules, dùng BuildKit secret mount hoặc SSH forwarding theo tài liệu/chính sách, với scope tối thiểu; bảo đảm build step không ghi secret vào output artifact, logs hoặc persistent cache.

### 16.5. Scan runtime và builder theo hai mục tiêu

- **Runtime image scan:** những thành phần nằm trong image phân phối.
- **Source/dependency/toolchain assessment:** builder image, Go compiler, modules, source code và hành vi CI.
- **Provenance/SBOM:** thông tin để biết image được build từ source/materials nào, theo toolchain hỗ trợ và trust policy.
- **Runtime validation:** application behavior, health, resource limits, security invariants.

Một runtime image trống OS packages không có nghĩa là scanner không cần đánh giá thư viện đã compile vào binary.

## 17. Runbook chuyển đổi cho một dịch vụ thực

Với production, đừng thay source code, base image, database schema, port, user và build strategy cùng lúc nếu không cần. Mục tiêu là **giảm số biến thay đổi** để có thể chứng minh tác động của multi-stage.

### 17.1. Pha 0 — Chốt baseline và quyền thực hiện

Ghi lại:

- Source commit và Dockerfile single-stage đang dùng.
- Registry image digest, platform, base image và release ID hiện hành.
- Image size, history, vulnerability scan baseline.
- Container runtime config: user, ports, volumes, environment, healthcheck và resource limits.
- Hành vi smoke/integration tests, latency/resource metrics và error rate.
- Quy trình deploy/rollback, data compatibility và change window.

Không lấy tag mutable `latest` làm định danh duy nhất của release cũ.

### 17.2. Pha 1 — Tách builder khỏi runtime

1. Đặt tên stage builder rõ ràng, ví dụ `AS build`.
2. Giữ build commands/inputs theo source commit được phê duyệt.
3. Chỉ định output artifact rõ ràng, ví dụ `/out/server`.
4. Thêm runtime stage phù hợp loại ứng dụng: scratch, distroless hoặc slim.
5. Chỉ `COPY --from` các binaries/assets/config runtime cần thiết.
6. Thiết lập user, permissions, entrypoint/command và healthcheck phù hợp.
7. Không copy source, compiler, token hoặc build cache nếu không cần runtime.

### 17.3. Pha 2 — Build và kiểm thử trong môi trường cô lập

- Build cả single-stage và multi-stage từ **cùng source revision** khi có thể.
- So sánh HTTP responses, startup/shutdown, healthcheck và logs.
- Test data/volume, network/TLS, timezone/locale và native libraries có liên quan.
- Chạy tests trên đúng platform kiến trúc sẽ triển khai.
- Đo image size, startup latency và runtime resources trên môi trường so sánh phù hợp.
- Quét runtime image và đánh giá builder/toolchain/dependencies.

Không tự đưa image chưa kiểm thử lên production chỉ vì kích thước giảm.

### 17.4. Pha 3 — Publish và xác minh artifact

Khi đã qua các kiểm thử:

1. Build/push đúng runtime target, không publish stage builder làm production image.
2. Ghi registry manifest/index digest **sau push**.
3. Gắn source commit, builder metadata, SBOM/provenance theo chính sách.
4. Xác minh signer/subject digest/source identity nếu release gate yêu cầu.
5. Test/pull artifact theo digest, không dựa riêng vào tag.
6. Duy trì artifact single-stage trước đó như rollback candidate khi còn phù hợp.

### 17.5. Pha 4 — Rollout, monitor và rollback

Triển khai canary/staging trước nếu hệ thống hỗ trợ. Sau deploy:

- Kiểm tra container dùng đúng digest/image architecture.
- Kiểm tra readiness và đường request thực (host/container/ingress).
- Kiểm tra job processing, data integrity, TLS outbound và volume permissions.
- Quan sát lỗi, resource usage, stop/restart behavior trong cửa sổ phù hợp.
- Nếu có sự cố, rollback theo digest cũ và runbook có đánh giá data/schema.

**Tiêu chí kết thúc migration:** hành vi giữ nguyên hoặc cải thiện theo yêu cầu, không mất runtime dependency, security invariants không bị phá và release mới có thể truy vết/rollback. Image nhỏ hơn chỉ là **một** trong các tiêu chí.

## 18. Bài tập mở rộng để tự kiểm tra kỹ năng

Những bài tập dưới đây áp dụng trên **môi trường lab riêng**. Không thực hiện các thao tác có chủ đích tạo lỗi trên môi trường đang phục vụ người dùng.

### 18.1. Bài A — Chứng minh source chỉ có ở builder

Yêu cầu:

1. Build `e2e-msb:single` và `e2e-msb:multi`.
2. Ghi image IDs/sizes và layer counts.
3. Xem Dockerfiles để xác minh `main.go` chỉ được copy vào stage `build` của bản multi-stage.
4. Chạy hai containers và kiểm tra HTTP response giống nhau.
5. Chạy `docker exec ... /bin/sh` với scratch image, **ghi nhận lỗi dự kiến** thay vì coi là migration fail.

**Đáp án kỳ vọng:** image multi-stage chỉ copy binary từ builder; toolchain/source không phải file trong runtime stage cuối. Không cần chạy shell bên trong scratch để chứng minh app hoạt động.

### 18.2. Bài B — Cố tình làm sai đường `COPY --from`

Trong một bản sao Dockerfile **chỉ dành cho lab**, thay:

```dockerfile
COPY --from=build /out/server /server
```

thành:

```dockerfile
# CỐ Ý SAI: builder không tạo /out/wrong-server.
COPY --from=build /out/wrong-server /server
```

Build lại và quan sát lỗi. Trả lời:

- Lỗi xảy ra ở **build-time** hay runtime?
- File được tạo thật ở đâu?
- Vì sao cần explicit output path giữa các stages?

**Đáp án kỳ vọng:** Docker/BuildKit không tìm thấy source file ở stage build khi thực thi `COPY --from`, nên không tạo được runtime image như mong đợi. Sửa lại đúng path, không cần đổi network, permission hay registry credentials.

### 18.3. Bài C — Tạo lỗi healthcheck có chủ đích

Trong bản sao `Dockerfile.multi` trên Engine lab, thay exec-form healthcheck bằng một shell form không tương thích scratch:

```dockerfile
# CỐ Ý SAI nếu runtime là scratch không có shell:
HEALTHCHECK CMD wget -q -O- http://127.0.0.1:8080/ready
```

Nếu Dockerfile build được, container có thể chạy HTTP bình thường nhưng healthcheck fail vì không tìm thấy shell/wget. Quan sát:

```bash
# Chỉ chạy khi container lab của bản cố ý sai đang tồn tại.
docker inspect TEN_CONTAINER_LAB \
  --format '{{json .State.Health}}'
```

**Đáp án kỳ vọng:** lỗi healthcheck không chứng minh ứng dụng Go không chạy. Cần giữ exec-form probe bằng chính binary hoặc cung cấp công cụ probe phù hợp; không xóa healthcheck chỉ để đổi trạng thái `unhealthy` sang “không có kiểm tra”.

### 18.4. Bài D — Thêm HTTPS outbound có kiểm soát

Giả sử service bắt đầu gọi HTTPS endpoint của tổ chức. Thiết kế:

- CA trust bundle được lấy từ nguồn đáng tin.
- Runtime image có đúng certificate chain.
- Kiểm thử hostname/SAN, expiry và TLS handshake từ container runtime.
- Không đưa private key vào image.
- Không dùng `InsecureSkipVerify` chỉ để tạm hết x509.

Hãy giải thích vì sao `scratch` chưa có CA mặc định và lựa chọn giữa **thêm stage certs** và **runtime base có CA**. Không cần gọi một HTTPS endpoint production hoặc gửi credentials thật trong bài tập.

### 18.5. Bài E — Multi-platform image index

Với registry lab đã được cho phép:

1. Build/push `linux/amd64` và `linux/arm64` từ `Dockerfile.multi`.
2. Dùng `docker buildx imagetools inspect` xem platforms.
3. Ghi index digest/manifest descriptors thực.
4. Chạy smoke test trên mỗi platform phù hợp.
5. Giải thích vì sao không thể coi `--load` của một classic image store là cơ chế kiểm chứng cả hai platforms.

Nếu không có registry/runner ARM64, **không giả định bài đã pass**; ghi giới hạn và chỉ hoàn thành phần inspect/build được phép.

### 18.6. Bài F — Chọn đúng runtime cho app không phải Go

Một ứng dụng Python dùng Pillow hoặc một Java service có JAR. Hãy chỉ rõ:

- Stage builder cần compiler/dependency tools nào.
- Runtime cần interpreter/JVM và shared libraries nào.
- Artifacts cần `COPY --from` là gì.
- Cách pin dependencies và kiểm tra ABI.
- Smoke/health/security tests cần bổ sung.

**Đáp án kỳ vọng:** không chọn `scratch` chỉ vì image nhỏ; chọn base đủ runtime requirements, rồi loại các build dependencies không cần.

### 18.7. Bài G — Chứng minh không có hồi quy khi rollout

Lập bảng bằng chứng cho hai phiên bản:

```text
Source revision: cùng commit đã kiểm chứng
Single-stage digest: D1
Multi-stage digest: D2
Target platform: linux/amd64
Test endpoints: /, /live, /ready
Runtime user: 10001:10001
Startup/stop: logs + graceful shutdown
Network/volume/TLS requirements: theo app thực
Result: PASS / FAIL / NOT TESTED, kèm timestamp
```

Một kết luận tốt phải nêu **cái gì đã được kiểm tra, trên môi trường nào và hạn chế còn lại**. Nếu chỉ có HTTP test đơn giản, không tuyên bố đã kiểm chứng data persistence hoặc TLS egress khi app không sử dụng các chức năng đó.

## 19. Checklist chuyển đổi trước khi đưa vào CI/CD

### 19.1. Trước khi thay Dockerfile

1. Đã xác định đúng source commit và Dockerfile cũ của release?
2. Đã ghi baseline image ID/digest, size, history và runtime behavior?
3. Đã hiểu build context và `.dockerignore` để tránh copy secrets?
4. Đã xác định build-time deps khác runtime deps?
5. Đã kiểm tra app có cần CGO/native libraries, JVM/interpreter hay không?
6. Đã đánh giá cần CA bundle, timezone data, locale/fonts và user database?
7. Đã ghi user, ports, healthcheck, ENTRYPOINT/CMD và stop signals hiện hành?
8. Có runner/Engine lab riêng, không ảnh hưởng workload khác?

### 19.2. Trong lúc chuyển

9. Builder stage có tên rõ và dùng đúng toolchain version?
10. Output artifact có đường dẫn xác định, ví dụ `/out/server`?
11. `COPY --from=build` chỉ copy đúng binary/assets runtime cần thiết?
12. Runtime stage có base phù hợp với binary/dependencies?
13. `USER` và file modes/ownership phù hợp cho non-root process?
14. `ENTRYPOINT` ở exec form và xử lý signals phù hợp?
15. HEALTHCHECK không phụ thuộc shell/curl nếu chọn scratch?
16. Dockerfile không chứa credentials trong ARG, COPY hoặc layers?
17. Builder/build cache được quản lý tách với runtime image?
18. Buildx target/platform args có đúng scope và đúng target architecture?

### 19.3. Xác minh kết quả

19. Cả hai image đã build từ cùng source revision (nếu mục tiêu là so sánh packaging)?
20. HTTP endpoints và error behavior còn giống theo contract?
21. Healthcheck chuyển sang `healthy` và có ý nghĩa?
22. Process dừng khi nhận SIGTERM, không tạo zombie hoặc mất dữ liệu?
23. Không có lỗi native linker, cert, timezone hoặc file permission?
24. Runtime user/capabilities/mounts/network exposure không nới rộng ngoài ý định?
25. Kích thước/layers được đo và ghi lại thay vì đoán?
26. Có scan runtime artifact và đánh giá builder/toolchain/dependencies?
27. Với multi-platform, đã test/inspect cả các target architectures cần triển khai?
28. Nếu dùng Compose, đã verify container được recreate với image mới?

### 19.4. Phát hành và vận hành

29. Base image và dependencies được pin/update theo chính sách?
30. Registry digest được ghi sau push, không nhầm local config ID?
31. Source commit, SBOM/provenance và artifact identity được liên kết/verify khi release policy yêu cầu?
32. Artifact đã test đúng artifact sẽ deploy, không rebuild khác rồi dùng tag trôi?
33. Có smoke test sau deploy qua đường ingress/network thực?
34. Có kế hoạch rollback digest cũ, tương thích data và change window?
35. CI cleanup chỉ dọn resources của job, không prune shared cache/images?
36. Có hồ sơ evidence trước–sau, các hạn chế chưa test và owner chịu trách nhiệm?

**Không cần “PASS bằng mọi giá” cho mọi mục không liên quan**, nhưng mỗi yêu cầu runtime thực sự cần thiết phải có bài kiểm tra phù hợp. Một mục bị bỏ qua vì không liên quan khác với một mục **chưa kiểm tra nhưng vẫn còn rủi ro**.

## 20. Câu hỏi tự kiểm tra

1. Multi-stage build khác single-stage ở điểm cốt lõi nào?
2. Vì sao xóa compiler/source ở một layer sau không nhất thiết giảm image size như mong đợi?
3. `FROM ... AS build` và `COPY --from=build` có vai trò gì?
4. Vì sao đặt tên stage tốt hơn copy từ số stage `0` trong Dockerfile phức tạp?
5. Stage cuối có mặc nhiên là image được xuất không? Khi nào dùng `--target`?
6. Vì sao build stage có thể còn trong BuildKit cache dù runtime image không có compiler?
7. Với Go lab, tại sao dùng `CGO_ENABLED=0`?
8. `CGO_ENABLED=0` có tự làm binary tương thích mọi kiến trúc không?
9. Tại sao runtime scratch không chạy được `docker exec ... /bin/sh`?
10. HEALTHCHECK trong scratch image lab chạy bằng cách nào?
11. Vì sao readiness 200 trong lab chưa chứng minh database production sẵn sàng?
12. `USER 10001:10001` và `--chown=10001:10001` khác vai trò gì?
13. Vì sao `scratch` không tự đồng nghĩa filesystem read-only?
14. Tại sao binary có tồn tại nhưng vẫn báo `no such file or directory` khi chạy?
15. Cần xem điều gì khi container báo `exec format error`?
16. Vì sao HTTPS client có thể báo x509 sau khi chuyển từ Alpine sang scratch?
17. Có nên dùng `InsecureSkipVerify` hoặc tắt TLS để sửa lỗi thiếu CA không?
18. Ứng dụng Java/Python/Node có thể dùng nguyên scratch runtime như Go lab không?
19. Vì sao `docker image inspect .Size` khác dung lượng disk được giải phóng khi xóa image tag?
20. Hai build cùng commit SHA có chắc tạo cùng image digest không? Vì sao?
21. `BUILDPLATFORM`, `TARGETOS` và `TARGETARCH` giúp gì trong cross-build Go?
22. Buildx multi-platform `--push` khác `--load` trong image store cổ điển như thế nào?
23. Multi-platform index chứa gì, và vì sao test amd64 không đủ cho arm64?
24. Vì sao dùng `docker compose restart` chưa đủ áp dụng Dockerfile mới?
25. Tại sao nên kiểm tra HTTP behavior và health trước khi so ảnh dung lượng?
26. Multi-stage có tự động làm build time nhanh hơn không?
27. BuildKit cache mounts có mặc nhiên thành files trong runtime image không?
28. Có nên dùng `docker system prune -a --volumes` trong cleanup mỗi CI job không?
29. Vì sao label source revision không phải chữ ký số hoặc proof nguồn gốc?
30. Nếu image mới nhỏ hơn nhưng TLS outbound fail, migration có PASS không?
31. Trong rollback, vì sao digest cũ đáng tin hơn tên tag mutable?
32. Một record migration tốt cần ghi những loại bằng chứng nào?

### Gợi ý đối chiếu

- **Câu 1–6:** Multi-stage dùng nhiều `FROM` và chỉ copy artifacts cần thiết vào runtime; builder cache có vòng đời riêng. Xóa ở layer sau không xóa bytes layer trước.
- **Câu 7–13:** Pure Go/CGO disabled tạo binary ít phụ thuộc C runtime; scratch không shell. Dùng binary probe và numeric USER; read-only rootfs cần cấu hình riêng.
- **Câu 14–18:** Dynamic interpreter, kiến trúc, CA/timezone và runtime VM/interpreter cần được kiểm tra; không tắt TLS để bỏ qua lỗi.
- **Câu 19–23:** Image size khác disk freed; reproducibility cần nhiều inputs. Cross-platform cần target args, image index và test mỗi platform.
- **Câu 24–28:** Dockerfile mới cần build/recreate và regression test. Multi-stage không tự tăng build speed; cache và cleanup phải có policy.
- **Câu 29–32:** Label không phải signature; migration chỉ đạt khi behavior/security đúng, release được ghi theo digest và rollback có căn cứ.

## 21. Tổng kết

Bài thực hành đã chuyển một Dockerfile Go **một giai đoạn** sang **multi-stage build** mà giữ nguyên ứng dụng:

```text
Trước:
  golang base + source + compiler + binary
     └── runtime image còn toolchain

Sau:
  Stage build: Go toolchain + source → /out/server
     └── Stage runtime: scratch + /server
           └── non-root + healthcheck + exec-form ENTRYPOINT
```

Giá trị chính không chỉ là image nhỏ hơn. Multi-stage giúp **đặt ranh giới rõ giữa môi trường build và runtime**, giảm file/công cụ thừa trong artifact phân phối, dễ kiểm soát dependencies và làm rõ bề mặt bảo mật. Đổi lại, runtime tối giản yêu cầu bạn hiểu chính xác những gì ứng dụng cần: binary ABI, CA, timezone, user/permissions, network, healthcheck và debugging.

Một migration thành công phải có **bằng chứng trước–sau**: build đúng source/target, so sánh image/layers bằng dữ liệu thực, HTTP/health/shutdown đạt, security/data invariants được giữ, image multi-platform được kiểm thử đúng nơi và release được gắn với digest có thể rollback. Đây là nền tảng để đưa kỹ thuật multi-stage từ một bài Dockerfile nhỏ vào quy trình CI/CD đáng tin cậy.
