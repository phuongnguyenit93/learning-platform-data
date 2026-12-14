# Multi-stage build để tách môi trường biên dịch và thực thi

> **Chương:** Dockerfile an toàn  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Thiết kế và kiểm chứng Dockerfile nhiều giai đoạn, chuỗi cung ứng phần mềm, đặc quyền của tiến trình và các yêu cầu vận hành container trên Docker/Kubernetes.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích **build-time environment** khác **runtime environment** ở mục đích, quyền hạn, dữ liệu, package và trách nhiệm vá lỗ hổng.
2. Sử dụng chính xác các chỉ thị `FROM ... AS`, `COPY --from`, `--target`, `ARG`, `ENV`, `WORKDIR`, `USER`, `ENTRYPOINT` và các tính năng BuildKit như cache mount và secret mount.
3. Thiết kế Dockerfile nhiều stage để **không đóng gói compiler, build tools, dependency phát triển, cache và credentials** vào runtime image.
4. Hiểu vì sao tách stage giúp giảm attack surface nhưng **không tự ngăn secret leak, dependency compromise, CVE trong static binary, lỗi ứng dụng hoặc lỗ hổng host**.
5. Xây một ứng dụng Go HTTP nhỏ từ source, chạy unit tests, đóng gói hai final targets (`scratch` và distroless) và kiểm chứng image cuối theo chức năng, UID, filesystem và network.
6. Áp dụng pattern tương đương cho Node.js, Python, Java và chương trình cần thư viện động, với lưu ý tương thích ABI, native extensions và runtime files.
7. Thiết lập kiểm soát CI/CD: pin base digest, lock dependencies, SBOM, vulnerability scanning, secret scanning, image signing/provenance, canary và continuous rebuilding.
8. Chẩn đoán lỗi `COPY --from`, thiếu loader/thư viện, CA/DNS, file permissions, cache, target build và sự khác biệt khi BuildKit tối ưu dependency graph.

## 1. Vấn đề mà multi-stage build giải quyết

Ứng dụng cần **biên dịch** bằng compiler, package manager, test tools và có thể phải tải dependencies. Nhưng khi **chạy**, ứng dụng thường chỉ cần executable hoặc bộ mã đã đóng gói, những runtime libraries nhất định và dữ liệu cấu hình được phép.

Nếu dùng một stage duy nhất để vừa build vừa chạy, final image dễ mang theo:

- Compiler, linker, header files, SDK, `git`, `make`, `curl`.
- Unit-test frameworks, lint tools, development dependencies.
- Source code, cache của package manager, file trung gian và build artifacts.
- Shell và package manager không cần cho production.
- File cấu hình hoặc secret vô tình đi vào build context/layers.

Không phải file nào trong số đó cũng là lỗ hổng. Nhưng **mỗi thành phần bổ sung** có thể tăng diện tích cần quản lý bản vá, dữ liệu vô tình lộ và công cụ sẵn có khi attacker chiếm được tiến trình.

### 1.1. Hai môi trường có nhiệm vụ khác nhau

| Chiều đánh giá | Môi trường build | Môi trường runtime |
|---|---|---|
| Mục đích | Chuyển source/dependency thành artifact đã kiểm tra | Chạy artifact để cung cấp dịch vụ |
| Công cụ | Compiler, package manager, test runner, security tooling | Binary/interpreter và runtime files **cần thiết** |
| Quyền | Có thể cần quyền tạm cho package install; phải kiểm soát CI runner | Non-root, drop capabilities, no-new-privileges, filesystem hạn chế |
| Network | Có thể cần truy cập repository/registry được duyệt | Egress tối thiểu theo nghiệp vụ |
| Credential | Build-time token, SSH credential qua cơ chế secret/identity ngắn hạn | Workload identity và runtime secrets riêng |
| Artifact đầu ra | Binary, bundle, wheels, JAR, native libs | Image phát hành có digest xác định |
| Quan sát | Build logs, cache, test result, provenance | Metrics, logs, traces, health checks |
| CVE cần theo dõi | Builder image và công cụ CI **vẫn cần vá** | Final image cùng kernel/runtime host **cũng cần vá** |

**Tách bằng Dockerfile không làm CI runner an toàn trước mã chưa tin cậy.** Lệnh `RUN` trong builder thực sự thực thi chương trình trong môi trường build. Với PR không tin cậy, cần runner/sandbox/VM, secret scope, network và cache isolation phù hợp.

### 1.2. Sơ đồ kiến trúc

```mermaid
flowchart LR
    S["Source + lockfile"]
    B["Build stage: compiler, SDK, dependency tools"]
    T["Test stage: unit/integration/security tests"]
    A["Artifact được duyệt"]
    R["Runtime stage: ứng dụng + dependency cần thiết"]
    Q["SBOM / scan / ký theo final digest"]
    D["Registry / Kubernetes deployment"]
    S --> B --> T --> A --> R --> Q --> D
```

Mũi tên thể hiện **quy trình xây dựng và kiểm soát**, không phải luồng syscall khi container chạy. Trong runtime, ứng dụng Linux thường dùng kernel của node; bản thân image không tạo kernel riêng.

### 1.3. Vì sao không chỉ “xóa compiler” ở stage cuối?

Ví dụ Dockerfile **không nên dùng trong production**:

```dockerfile
# Minh họa anti-pattern một stage.
FROM golang:1.25-bookworm
WORKDIR /src
COPY . .
RUN go build -o /app ./cmd/server
RUN rm -rf /usr/local/go /src
EXPOSE 8080
CMD ["/app"]
```

Vấn đề:

1. Filesystem cuối có thể không hiển thị một số file bị xóa, nhưng **các layer trước có thể vẫn chứa nội dung**; “xóa sau” không xóa lịch sử layer.
2. Những package OS, interpreter/helper khác và cấu hình của builder vẫn có thể có trong final image.
3. Cài package và build khi chạy dưới root thường khiến image mặc định chạy UID 0 nếu không có `USER`.
4. Lệnh `COPY . .` có thể vô tình chứa dữ liệu không nên gửi đến builder.
5. Artifact được deploy gắn với môi trường build cồng kềnh, khó áp runtime policy đọc-only.

Trong multi-stage build, final `FROM` bắt đầu một filesystem/image configuration mới, và chỉ những thứ được chọn qua `COPY --from` hoặc các lệnh tiếp theo mới xuất hiện trong final image. **Nhưng** không được suy rằng mọi secret từng dùng trong quá trình build đã an toàn; cần xem logs, build context, cache, provenance và nguồn artifact riêng.

## 2. Cách Dockerfile nhiều giai đoạn hoạt động

### 2.1. Stage bắt đầu bằng `FROM`

```dockerfile
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM debian:bookworm-slim AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

Đây là ví dụ cú pháp, **chưa phải Dockerfile an toàn đầy đủ**. Mỗi `FROM` mở một stage mới. `AS build` và `AS runtime` gán tên cho stage để tham chiếu ổn định thay vì dựa vào index số.

Trong ví dụ này:

- Builder giữ Go SDK và source trong các layer của **build stage**.
- Runtime stage thừa hưởng filesystem/config từ `debian:bookworm-slim`.
- `COPY --from=build /out/server /server` lấy **đúng đường dẫn file** từ filesystem của builder.
- Runtime **không tự kế thừa** `WORKDIR`, `ENV`, `USER`, `ENTRYPOINT` của builder. Nếu các trường đó cần, phải khai báo ở runtime stage hoặc kế thừa có chủ đích qua `FROM <stage>`.
- Những thư viện động cần thiết của binary vẫn phải được cung cấp bởi runtime base hoặc copy có kiểm soát.

### 2.2. `COPY --from` không phải copy toàn bộ image

Có ba ý quan trọng:

1. `COPY --from=build /out/server /server` copy dữ liệu file/directory, **không copy metadata người dùng của source stage** như `USER` hoặc `ENV`.
2. Nếu copy cả thư mục chứa source, cache hoặc secret, bạn có thể **tự đưa chúng trở lại runtime**; multi-stage không bảo vệ khỏi một lệnh `COPY` quá rộng.
3. Có thể copy từ stage khác, image external hoặc named context theo tính năng builder, nhưng phải quản lý **nguồn/digest và quyền truy cập** cho mọi nguồn.

Ví dụ:

```dockerfile
# Tốt khi /out chỉ chứa binary đã duyệt:
COPY --from=build /out/server /usr/local/bin/server

# Rủi ro khi builder /src chứa source, .npmrc, .env, cache:
# COPY --from=build /src /app
```

### 2.3. Đặt tên stage để tránh phụ thuộc thứ tự

```dockerfile
FROM golang:1.25-bookworm AS compiler
# ...
FROM compiler AS tests
# ...
FROM scratch AS release
COPY --from=tests /out/server /server
```

Nếu dùng `COPY --from=0`, một lần chèn stage đầu vào Dockerfile có thể vô ý thay nội dung tham chiếu. Tên `compiler`/`tests`/`release` có ý nghĩa hơn và dễ review.

**Lưu ý:** Stage `FROM compiler AS tests` kế thừa filesystem và image config của `compiler` vì nó lấy một stage làm base. Stage `FROM scratch AS release` thì **không** kế thừa compiler filesystem; chỉ copy file rõ ràng.

### 2.4. `--target` chọn stage nào làm kết quả

```bash
# Build một stage cụ thể:
docker build --target compiler -t demo:compiler .
docker build --target tests -t demo:tests .
docker build --target release -t demo:release .
```

`--target` hữu ích cho debug hoặc CI test stage. Nhưng:

- Build `--target compiler` cho ra **builder image**; không phải artifact production.
- Build `--target tests` có thể chứa SDK/test tools; tuyệt đối tránh push hoặc deploy nhầm.
- Build `--target release` mới là final image dự kiến.
- BuildKit có thể **bỏ qua những stage không nằm trên dependency path** của target. Vì vậy chỉ viết một stage tên `tests` không bảo đảm stage đó đã được chạy trước khi build `release`.

### 2.5. Bẫy quan trọng: stage test tồn tại nhưng không được thực thi

Dockerfile sau **không bảo đảm** `go test` đã được chạy khi build target `release`:

```dockerfile
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM build AS tests
RUN go test ./...

FROM scratch AS release
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

**Vì sao?** `release` tham chiếu trực tiếp `build`, không phụ thuộc `tests`. Trên một BuildKit build graph, `tests` có thể không cần được xử lý để dựng `release`.

Có hai lựa chọn có kiểm soát:

- CI chạy `docker build --target tests` thành một **gate riêng** rồi chỉ build/push release nếu test thành công.
- Hoặc thiết kế `release` **phụ thuộc trực tiếp** vào kết quả stage `tests` đã chạy, ví dụ `COPY --from=tests /out/server /server` nếu tests stage kế thừa binary và chạy test thành công.

Không suy rằng “Dockerfile có dòng `RUN go test`” đồng nghĩa mọi release đều được kiểm thử. **Hãy xác minh dependency graph và CI pipeline thực tế.**

## 3. Những thứ multi-stage cần và không thể bảo vệ

### 3.1. Giá trị bảo mật thực sự

| Biện pháp multi-stage | Giá trị có thể đạt | Giới hạn |
|---|---|---|
| Loại compiler/SDK khỏi runtime | Giảm công cụ không cần, footprint và package cần vá | Không chặn mã độc/RCE trong ứng dụng |
| Chỉ copy artifact đã chọn | Hạn chế đưa source/cache vào final | Lệnh `COPY --from` quá rộng vẫn có thể mang dữ liệu nhạy cảm |
| Tách builder base và runtime base | Cho phép chọn runtime-only/distroless/scratch | Cần kiểm thử ABI, thư viện, TLS/CA, timezone |
| Chạy test stage | Phát hiện regression khi được gắn đúng pipeline/graph | Không bảo đảm test đầy đủ hoặc logic không có bug |
| Build runtime non-root | Giảm quyền khi chạy container | Không tự làm Docker daemon/kubelet rootless |
| Pin base image digest | Xác định chính xác artifact nguồn | Digest cũ vẫn có thể mang CVE |
| Quét/ký final image | Có evidence provenance, vulnerability state | Chữ ký không là bằng chứng phần mềm vô lỗi |

### 3.2. Bí mật ở đâu vẫn có thể lộ?

- **Build context** có thể gửi file private, token hoặc `.git` tới builder trước cả khi có `COPY`.
- **`ARG`/`ENV`** không phải kênh secret; nội dung có thể xuất hiện trong history, metadata, logs hoặc provenance tùy builder.
- **`RUN echo "$TOKEN"`** có thể ghi secret vào build logs, một layer hoặc cache.
- **`COPY` secret vào stage builder rồi `rm`** có thể vẫn để lại trong layer/cache builder, dù final image không copy.
- Build tools có thể gửi credential qua network hoặc lưu lại trong cache manager.
- Một hệ thống registry/CI có thể lưu image/cache intermediate hoặc phát hành nhầm target `build`/`tests`.

**Nguyên tắc:** Giữ secret **ngoài image layers**, cấp đúng bước thực thi cần thiết bằng cơ chế secret/SSH forwarding được bảo vệ; dùng CI runner không tin cậy và credential giới hạn riêng; review cả artifact, cache, logs, attestation.

### 3.3. Builder vẫn là tài sản có rủi ro

Tách builder khỏi final **không** miễn trách nhiệm:

1. Vá builder OS, Go/Node/Python SDK, git, package manager, build tools.
2. Kiểm soát quyền chạy lệnh của build scripts/dependency install hooks.
3. Giảm network egress của runner khi có thể và xác minh registry/package sources.
4. Tách CI PR chưa review khỏi release signing/production credential.
5. Có cache isolation; không để PR của tenant khác ghi đè nội dung mà trusted build sử dụng.
6. Dùng SBOM/provenance đối với **artifact cuối**, đồng thời giám sát CVE trong build tooling có ảnh hưởng tới kết quả.

Không để một bước `RUN npm install` hoặc `RUN curl ... | sh` từ nguồn không kiểm chứng chạy với signing token hoặc cloud-admin credentials.

## 4. Lab có thể lặp lại: Go HTTP service với test stage và hai runtime targets

### 4.1. Phạm vi, điều kiện và an toàn

Lab chỉ thực hiện trên **Linux VM/laptop hoặc CI sandbox được cho phép**, không chạy lệnh build/run trực tiếp trên production Kubernetes node. Cần:

- Docker Engine với BuildKit/buildx được môi trường hỗ trợ; các ví dụ BuildKit dùng `# syntax=docker/dockerfile:1`.
- Registry nội bộ hoặc khả năng lấy **base images đã được tổ chức duyệt**. Các tag trong bài chỉ là **ví dụ dạy học**, không phải tuyên bố phiên bản mới nhất hoặc bảo đảm đã được vá ở mọi thời điểm.
- Terminal của user có quyền build và chạy container trong VM lab. **Quyền vào socket Docker rootful rất nhạy cảm**; khi phù hợp dùng rootless engine hoặc VM dành riêng.
- Không sử dụng token, customer data hoặc network endpoint production.
- Chỉ publish HTTP demo lên `127.0.0.1:18080` để không công khai dịch vụ không có authentication.
- Không dùng `--privileged`, `--network=host` hoặc mount socket container runtime vào ứng dụng.

**Đầu ra:** Hai final images từ cùng source, test stage được gắn vào dependency graph:

| Target | Runtime | Các file chủ yếu | Công dụng |
|---|---|---|---|
| `release-scratch` | `scratch` | Binary Go thuần và CA bundle đã chọn | Minh họa runtime filesystem gần như rỗng |
| `release-distroless` | Distroless static | Binary Go + runtime files do distroless cung cấp | So sánh với runtime chuyên biệt không có shell |

Nếu VM không có Docker được phép, bài vẫn có thể thực hiện ở mức **review Dockerfile và phân tích kết quả kỳ vọng**, không tự nâng quyền hay thay daemon.

### 4.2. Bố cục dự án độc lập trong thư mục học viên

Các file dưới đây là **nội dung minh họa để học viên tạo trong thư mục lab riêng của mình**, không phải yêu cầu Worker ghi thêm file vào hệ thống bài học.

```text
secure-multistage-lab/
├── go.mod
├── cmd/
│   └── server/
│       ├── main.go
│       └── main_test.go
├── Dockerfile
└── .dockerignore
```

Bài mẫu chỉ dùng Go standard library nên không cần tải third-party modules. Với dự án thật, cần `go.sum`, dependency lock/checksums và kiểm tra module nguồn.

### 4.3. `go.mod`

```go
module example.com/secure-multistage-lab

go 1.24
```

`go 1.24` chỉ là cấu hình ngôn ngữ tối thiểu cho đoạn code minh họa. Khi triển khai, chọn toolchain còn được hỗ trợ và đã nhận bản vá phù hợp thay vì giữ một compiler lỗi thời chỉ vì Dockerfile ban đầu dùng nó.

### 4.4. `cmd/server/main.go`: ứng dụng HTTP không cần shell

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os/signal"
    "syscall"
    "time"
)

func newHandler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("secure multistage lab\n"))
    })
    return mux
}

func main() {
    srv := &http.Server{
        Addr:              ":8080",
        Handler:           newHandler(),
        ReadHeaderTimeout: 5 * time.Second,
    }

    ctx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer stop()

    go func() {
        <-ctx.Done()
        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 10*time.Second,
        )
        defer cancel()
        if err := srv.Shutdown(shutdownCtx); err != nil {
            log.Printf("shutdown failed: %v", err)
        }
    }()

    log.Printf("serving on %s", srv.Addr)
    if err := srv.ListenAndServe(); err != nil &&
        !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }
}
```

Ứng dụng cố ý đơn giản:

- Không cần compiler, `bash`, `curl` hoặc package manager ở runtime.
- Trả `200 OK` từ `/healthz` và `/`.
- Sử dụng port 8080 để có thể chạy UID không đặc quyền.
- Ghi log stdout/stderr, không ghi vào root filesystem.
- Lắng nghe SIGTERM/INT để có thể shutdown có kiểm soát.
- Không tạo tài khoản, không gửi dữ liệu đến hệ thống ngoài hoặc đọc secret.

Đây **không phải HTTP server production hoàn chỉnh**. Sản phẩm thật cần thêm authentication, authorization, request body limits, TLS/network controls, timeout và các biện pháp ứng dụng tùy threat model.

### 4.5. `cmd/server/main_test.go`: kiểm thử bắt buộc

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    rec := httptest.NewRecorder()
    newHandler().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("expected 200, got %d", rec.Code)
    }
    if rec.Body.String() != "ok\n" {
        t.Fatalf("unexpected body: %q", rec.Body.String())
    }
}

func TestRoot(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/", nil)
    rec := httptest.NewRecorder()
    newHandler().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("expected 200, got %d", rec.Code)
    }
    if rec.Body.String() != "secure multistage lab\n" {
        t.Fatalf("unexpected body: %q", rec.Body.String())
    }
}
```

**Vì sao thêm test stage?** Nó cho phép chứng minh release target chỉ được tạo nếu ít nhất các bài unit test của source hiện tại đã chạy thành công. Test trên builder **không thay** integration/runtime test của final image.

### 4.6. `.dockerignore`: không gửi mọi file trong repository tới builder

```text
.git
.gitignore
.env
.env.*
*.pem
*.key
*.p12
*.pfx
*.log
coverage
dist
build
node_modules
.cache
Dockerfile.debug
```

Đặt file ignore phù hợp với dự án thật. Nó không phải cơ chế đủ để bảo vệ secret nếu chính repo/source đã chứa chúng, hoặc builder dùng nguồn/context bổ sung. Đừng đưa secret vào source/build context ngay từ đầu; áp secret scanning và quản lý CI credentials.

### 4.7. Dockerfile hoàn chỉnh: build → tests → hai releases

```dockerfile
# syntax=docker/dockerfile:1
#
# Bài lab: các tag chỉ là ví dụ. Khi dùng CI/production,
# pin cả builder và runtime base bằng digest đã xác minh.

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

COPY go.mod ./
COPY cmd/ ./cmd/

ARG TARGETOS
ARG TARGETARCH

# Chứng minh nguồn CA tồn tại khi muốn copy vào scratch.
RUN test -r /etc/ssl/certs/ca-certificates.crt

# Build cache ở BuildKit; không đưa compiler cache vào runtime image.
RUN --mount=type=cache,target=/root/.cache/go-build \
    mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=false -ldflags="-s -w" \
    -o /out/server ./cmd/server

# Stage này kế thừa builder, chạy unit tests và static checks.
FROM build AS tests
RUN --mount=type=cache,target=/root/.cache/go-build \
    go test ./... && go vet ./...

# Artifact cuối A: chỉ file được copy.
FROM scratch AS release-scratch
COPY --from=tests /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
    /etc/ssl/certs/ca-certificates.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]

# Artifact cuối B: distroless static runtime thay scratch.
FROM gcr.io/distroless/static-debian12:nonroot AS release-distroless
COPY --from=tests /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Tại sao hai runtime targets thực sự phụ thuộc test?** Cả hai đều `COPY --from=tests /out/server /server`. Muốn lấy file từ stage `tests`, builder phải xử lý dependency graph gồm stage `tests`; `RUN go test ... && go vet ...` phải hoàn tất thành công cho graph đó (hoặc có cache hợp lệ cho cùng input).

**Các giới hạn cần nắm:**

- `--platform=$BUILDPLATFORM` và `TARGETOS`/`TARGETARCH` dựa vào automatic platform args của BuildKit; kiểm tra builder hỗ trợ khi dùng cross-build.
- Với app thuần Go, `CGO_ENABLED=0` có thể giúp tạo binary tĩnh phù hợp `scratch`; **không áp dụng mặc định** cho dependency yêu cầu CGO.
- `go test` chạy trên **build platform** của stage `tests`. Nó kiểm tra logic cơ bản nhưng **không chứng minh** binary cross-compiled sẽ chạy trên một target architecture khác. Phải kiểm thử image final trên target runtime thực.
- Cả hai tag `golang:1.25-bookworm` và `static-debian12:nonroot` chỉ là **ví dụ cấu trúc**, không phải tuyên bố tag mới nhất/còn support. Chọn dòng version được hỗ trợ và pin digest thật.
- Image `scratch` không có shell, package manager, dynamic loader hoặc `/etc/passwd` mặc định; binary và data files phải đủ.
- `COPY` từ `tests` mang binary, **không** mang toàn bộ toolchain của tests stage.
- `USER 65532:65532` dùng numeric UID/GID, tránh lệ thuộc user DB nếu ứng dụng không cần name lookup.

### 4.8. Build từng target và hiểu điều gì xảy ra

Các lệnh minh họa **dành cho VM lab của học viên**, không phải một yêu cầu chạy lệnh trên host của tài liệu:

```bash
# Từ thư mục secure-multistage-lab, với builder được duyệt:
docker buildx version

# Xem test target; kết quả này vẫn là image chứa Go toolchain.
docker build --target tests -t secure-lab:tests .

# Build final release targets riêng biệt.
docker build --target release-scratch -t secure-lab:scratch .
docker build --target release-distroless -t secure-lab:distroless .

# Chỉ quan sát image đã build:
docker image ls secure-lab
```

Khi build `release-scratch` hoặc `release-distroless`, test stage là dependency. Tuy nhiên BuildKit có thể **tái sử dụng cache đã tạo hợp lệ** nếu source/dependency/lệnh không đổi; “cache hit” không nhất thiết là test runner thực thi lại từng lần. CI phải gắn test evidence với commit, inputs và final digest, và có cơ chế kiểm soát cache nếu môi trường không tin cậy.

Không push `secure-lab:tests` hoặc `secure-lab:build` lên production registry. Trong CI, tạo quy tắc rõ ràng chỉ cho phép export/push final release targets đã qua gate.

### 4.9. Chạy HTTP demo theo nguyên tắc ít quyền

Chỉ chạy **một** image mỗi lần để tránh trùng port:

```bash
docker run -d \
  --name secure-multistage-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  secure-lab:scratch

curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
curl --max-time 5 -fsS http://127.0.0.1:18080/
docker logs secure-multistage-demo
```

Kỳ vọng `ok` và `secure multistage lab`. Bài demo không dùng database, secrets hoặc public HTTP endpoint; không được publish lên `0.0.0.0` hay IP public.

Dọn đúng container rồi thử distroless:

```bash
docker stop secure-multistage-demo
docker rm secure-multistage-demo

docker run -d \
  --name secure-multistage-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  secure-lab:distroless

curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
docker logs secure-multistage-demo

docker stop secure-multistage-demo
docker rm secure-multistage-demo
```

Không chạy `docker system prune -a --volumes` để dọn lab vì nó có thể xóa image/volume/container không thuộc bài học. Các resource limits trong Docker không tự chứng minh enforcement ở mọi rootless cgroup configuration; khi thật sự cần bảo vệ workload không tin, kiểm tra giới hạn trên runtime/cgroup thực.

### 4.10. Vì sao không chọn một image có shell cho tiện?

Thiết kế final image không có shell giúp giảm thành phần runtime không cần; tuy nhiên:

- **Không có shell không chứng minh không thể khai thác RCE.**
- App vẫn cần security tests, network controls, least privilege và host patching.
- Debug phải qua `docker logs`, `inspect`, metrics, traces hoặc debug image/ephemeral container được quản lý.
- Không chạy `docker exec ... /bin/sh` như một điều kiện “PASS” cho image `scratch`/distroless.

## 5. Kiểm soát ranh giới dữ liệu giữa các stages

### 5.1. Phân loại thứ gì được phép đi sang runtime

Một runtime image lý tưởng không cần giữ **toàn bộ directory build**; thay vào đó phải có danh sách những file cần chạy ứng dụng:

| Loại file | Thường ở builder | Có thể cần ở runtime? | Quy tắc |
|---|---|---|---|
| Compiler/SDK, headers, static analyzers | Có | Thường không | Không copy sang runtime nếu không phục vụ chức năng |
| Source và test files | Có | Thường không | Không `COPY --from=build /src /app` bừa bãi |
| Executable hoặc bundled app | Có | Có | Chỉ copy artifact đã được kiểm thử |
| Shared libraries/loader | Có hoặc runtime base cung cấp | Có nếu binary động cần | Đúng ABI, version và kiến trúc |
| CA certificates | Có tùy builder | Có nếu TLS client cần | Dùng trust store đáng tin, bảo đảm đường cập nhật |
| Timezone/locale/fonts/templates | Có tùy builder | Tùy nhu cầu thực | Test code path, không copy tất cả mặc định |
| `/etc/passwd`, `/etc/group` | Có ở distro builder | Có khi app cần user lookup | Tạo metadata tối thiểu, không copy host `/etc/shadow` |
| Cache package manager | Có | Không | Không copy vào runtime; cache/build runner cũng phải bảo vệ |
| Build-time SSH/token | Có thể cấp tạm | **Không** | Không lưu vào layers/context/logs |
| Runtime Secret | Không đưa vào image | Có thể cần khi process chạy | Cấp qua workload identity hoặc secrets manager theo policy |
| SBOM/provenance/signature | Sinh hoặc gắn với build | Không nhất thiết nằm trong root filesystem | Liên kết bằng final digest và registry/attestation |

**Câu hỏi review:** Nếu `COPY --from` lấy nguyên directory, ai có bằng chứng directory đó không chứa `.env`, private key, cache tải mã ngoài, test fixtures nhạy cảm hoặc file không cần? Nếu không có, nên copy đường dẫn file cụ thể.

### 5.2. Phân biệt stage image, final image và cache artifact

- `build` stage có filesystem và layer riêng, có thể được builder/cache lưu lại.
- `tests` stage kế thừa filesystem `build`; cũng có thể giữ source, SDK, tool và logs.
- `release-scratch` chỉ nhận các file được `COPY --from` vào rootfs của stage `scratch`.
- `release-distroless` có filesystem base distroless và file được `COPY` thêm.
- CI/registry có thể lưu **cache manifests/layers** ngoài final image khi sử dụng cache exporter; chính sách bảo vệ và retention của cache là nhiệm vụ độc lập.

Một final image không chứa `go.mod`/`.git` không chứng minh build server đã không nhận được những file đó. Phân biệt **rủi ro phát hành artifact** với **rủi ro môi trường build**.

### 5.3. Tên stage có thể giống tên một image khác

`COPY --from=build` ưu tiên tham chiếu một named stage tồn tại; cú pháp `--from` cũng có thể chỉ tới image hoặc context khác tùy builder. Vì vậy:

- Dùng tên stage rõ ràng, tránh tên gây nhầm với registry image.
- Kiểm tra mọi external source và pin digest nếu nguồn từ registry.
- Không chấp nhận `COPY --from=random/unverified:latest` trong pipeline cần provenance nghiêm ngặt.
- Với named contexts, giới hạn các nguồn được CI truyền vào, tránh builder vô tình lấy artifact bên ngoài trust boundary.

### 5.4. Tài nguyên file không chỉ là bytes

Khi copy file, metadata như mode/ownership cũng ảnh hưởng tới khả năng chạy. Ví dụ:

```dockerfile
FROM scratch
COPY --from=build --chown=65532:65532 \
    --chmod=0555 /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Đây là fragment cho môi trường **hỗ trợ flags tương ứng**. `--chmod` là tính năng Dockerfile frontend/BuildKit cần kiểm tra version; có thể đơn giản giữ executable permissions của binary build. `COPY --chown` và `USER` liên quan nhưng không thay yêu cầu quyền ghi volume và user namespace mapping.

**Không có shell trong `scratch` để chạy `chmod` lúc runtime.** Nếu cần sửa mode/owner, thực hiện trong builder hoặc khai báo `COPY --chown/--chmod` được hỗ trợ.

### 5.5. Không thêm `RUN apt install` vào runtime stage chỉ để sửa thiếu file

Nếu `release-scratch` thiếu shared library hoặc CA bundle, giải pháp đúng là:

1. Xác định **đúng dependency** qua ELF/app behavior.
2. Chọn runtime base phù hợp hoặc copy file đã được kiểm soát.
3. Có build test cho TLS/DNS/ABI và quyền file.
4. Rebuild/re-scan final image.

Đưa compiler hoặc package manager trở lại stage runtime chỉ để “test cho tiện” có thể phá mục tiêu tách môi trường. Với distroless/scratch, `RUN` gọi shell-form có thể không chạy được do vắng shell.

## 6. BuildKit secrets: dùng đúng và biết giới hạn

### 6.1. Vì sao `ARG`/`ENV` không phải cơ chế cấp secret?

Ví dụ **anti-pattern**, không chạy trên CI thật:

```dockerfile
# NGUY HIỂM: có thể lộ credential ở metadata/history/logs.
ARG PRIVATE_TOKEN
RUN curl -H "Authorization: Bearer $PRIVATE_TOKEN" \
    https://packages.example.invalid/private/file -o /tmp/file
```

Ngay cả khi token không hiện trong final rootfs, giá trị có thể đi vào build metadata, provenance, logs, cache hoặc tool output. Tránh dùng `--build-arg PRIVATE_TOKEN=...` để đưa credential vào build.

### 6.2. Secret mount tồn tại theo phạm vi một `RUN`

BuildKit hỗ trợ secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# Ví dụ cấu trúc; script không có trong bài và không phải lệnh chạy ngay.
RUN --mount=type=secret,id=private_repo_token,required=true \
    /usr/local/bin/fetch-verified-dependency \
    --token-file /run/secrets/private_repo_token
```

Trong CI, cấu hình secret từ secrets manager thông qua interface được builder hỗ trợ, ví dụ:

```bash
# Mẫu tham khảo khi đã có secret nằm tại đường dẫn lab được duyệt:
# docker build --secret id=private_repo_token,src=/safe/path/token \
#   --target release -t registry.example.com/app:reviewed .
```

**Cần hiểu đúng:**

- Secret mount không bị `COPY` tự động vào final image và không được thiết kế để persist thành layer.
- Nhưng `RUN` script vẫn **có thể đọc và ghi lại token** vào output, logs, cache hoặc artifact; bí mật không được bảo vệ nếu script không đáng tin.
- `required=true` giúp bước build fail khi secret không được cung cấp, thay vì lặng lẽ tải từ nguồn không xác thực.
- Secret được cấp phải đúng phạm vi, ngắn hạn và không tồn tại trong source repository.
- Không cài một helper tự tải và chạy code chưa xác minh chỉ vì BuildKit secret mount đang bật.

### 6.3. SSH forwarding

Nếu build cần clone repository private qua SSH, BuildKit có `RUN --mount=type=ssh`; CI cung cấp SSH agent/identity theo chính sách:

```dockerfile
# Fragment trong một builder stage đã có git/SSH client được duyệt:
RUN --mount=type=ssh,required=true \
    git clone --depth=1 \
    ssh://git@example.invalid/team/private-dependency.git \
    /tmp/private-dependency
```

Ví dụ trên **không được chạy nguyên trạng**: URL chỉ minh họa và build cần host key verification/known_hosts, pin commit/tag nguồn, quyền mạng, license và process rõ ràng. Không tắt `StrictHostKeyChecking` để “giúp CI qua lỗi”.

SSH mount giảm nhu cầu copy private key vào layer, nhưng vẫn có rủi ro nếu build script hoặc dependency install process không tin cậy có thể sử dụng agent để truy cập các tài nguyên ngoài ý định. Dành identity riêng cho build, giới hạn repo và khả năng network.

### 6.4. Secret runtime khác secret build-time

| Secret | Ai dùng? | Đặt ở đâu? |
|---|---|---|
| Token đọc private package lúc build | Builder stage với scope ngắn | Secret mount/SSH forwarding, không xuất hiện ở final image |
| Registry push token cho pipeline release | CI release stage | Identity/credential store của CI, không cấp cho source build tùy ý |
| Database credential khi service chạy | Runtime workload | Secrets manager/Workload Identity/Secret volume theo policy |
| Signing key | Service ký/release được phân quyền | KMS/HSM hoặc ký theo identity được hỗ trợ; không mount vào CI PR job |
| Public CA certificate | TLS verification | Trust store/runtime image hoặc config được quản lý, **không phải private secret** |

Đừng dùng `ARG` cho database password rồi đưa vào `ENV` runtime để “tiết kiệm” cơ chế Secrets của Kubernetes. Hãy tách trust boundary giữa builder, registry và workload.

## 7. Cache trong multi-stage: tăng tốc nhưng phải kiểm soát

### 7.1. Build cache hoạt động ngoài runtime image như thế nào?

BuildKit có thể lưu kết quả instruction/layer và các thư mục cache chuyên biệt. Trong Dockerfile Go ở phần 4:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/go-build \
    mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/server ./cmd/server
```

Mount cache giúp toolchain tái sử dụng compile artifacts. Nó **không tự được commit vào final runtime layer**, nhưng nội dung cache vẫn tồn tại ở builder backend và cần security policy riêng.

### 7.2. Thứ tự `COPY` quyết định cache invalidation

Trong dự án có dependencies, một pattern phổ biến:

```dockerfile
FROM node:24-bookworm AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY src/ ./src/
RUN npm run build
```

Nếu chỉ đổi file trong `src/`, dependency install có thể được tái sử dụng khi lockfile/package inputs không đổi. Tuy nhiên:

- Lockfile phải được quản lý và `npm ci` phải dùng đúng registry/lock integrity.
- `npm ci` và package lifecycle scripts **có thể thực thi code từ dependency**; sandbox/CI trust boundary vẫn quan trọng.
- `COPY src/` phải tương ứng dự án; package scripts có thể cần file config khác, cần đưa vào có chủ đích.
- Caching không bảo đảm dependency tiếp tục không có CVE; cần rescan và chính sách refresh.

### 7.3. Các loại cache và nguy cơ khác nhau

| Cache | Tồn tại ở đâu? | Rủi ro |
|---|---|---|
| Layer cache | Builder daemon và có thể remote cache | Dữ liệu từ layers trung gian có thể được lưu/export |
| Cache mount | Builder backend, ví dụ Go/npm/pip cache | Có thể chứa source, package metadata, credential hoặc artifact chưa tin |
| Remote `--cache-to` | Registry/object store theo cấu hình | Có thể chia sẻ giữa trust domains nếu policy lỏng |
| CI workspace cache | Runner filesystem hoặc CI platform | Cache poisoning, lộ file giữa jobs/branches/tenants |
| Runtime image layers | Registry và worker node image cache | Chỉ nên chứa artifact đã được duyệt; không dùng để giữ build secrets |

**Cảnh báo:** BuildKit registry cache `mode=max` có thể xuất nhiều intermediate build results hơn `mode=min` tùy cache exporter. **Không export builder cache từ pipeline có secret hoặc mã nhạy cảm ra registry công khai** khi chưa review từng layer/cache policy. Multi-stage chỉ kiểm soát final image, không tự làm cache export vô hại.

### 7.4. Cache poisoning và nguồn không tin cậy

Một pipeline xử lý PR chưa được review có thể làm bẩn dependency cache, script artifacts hoặc registry cache mà trusted release sử dụng nếu:

- Dùng chung cache key cho untrusted và trusted builds.
- Cho write permission rộng vào remote cache.
- Không kiểm tra checksum/lockfile/nguồn package.
- Reuse cache chứa kết quả từ môi trường có quyền không phù hợp.

**Biện pháp:** phân tách cache namespace và quyền read/write theo branch/trust tier, ưu tiên content-addressed verified dependencies, dùng CI runner ephemeral cho code không tin cậy và ghi provenance. Không dùng việc `docker build --no-cache` như phương án duy nhất: nó có thể loại bỏ tốc độ cache nhưng không khắc phục dependency compromise ở nguồn.

### 7.5. Khi nào cần vô hiệu hóa cache để điều tra?

Có thể dùng `--no-cache` trong VM lab để tái hiện vấn đề cache, nhưng cần lưu ý:

- Kết quả vẫn có thể khác nếu base tag không pin digest hoặc upstream package repository thay đổi.
- Một build không cache có thể tải dependency phiên bản mới hoặc gói mirror khác nếu dependency chưa lock.
- Không được coi “build không cache thành công” là proof artifact tái lập hoặc đã sạch CVE.

Thực hành tốt là **pin inputs, ghi cache policy và có cơ chế invalidation theo CVE/advisory**, không bật/tắt cache tùy cảm giác.

## 8. Build inputs: digest pinning, reproducibility và cross-platform

### 8.1. Pin digest của mọi base stage quan trọng

```dockerfile
# Fragment minh họa; DIGEST_* là placeholder, KHÔNG chạy nguyên trạng.
FROM golang:1.25-bookworm@sha256:REPLACE_WITH_REAL_BUILDER_DIGEST AS build
# ...
FROM gcr.io/distroless/static-debian12:nonroot@sha256:REPLACE_WITH_REAL_RUNTIME_DIGEST AS release
# ...
```

Trên CI thật, pin **digest có thật**, xác minh vendor/source và có job định kỳ đề xuất digest mới. **Digest không tự cập nhật** khi xuất hiện CVE; stale digest có thể giữ lỗi lâu hơn tag di động nếu không có quy trình.

### 8.2. Reproducibility là một mục tiêu có điều kiện

Với cùng source commit và dependency lock, kết quả vẫn có thể khác do:

- Builder version, compiler flags, environment và base digest.
- Timestamp, locale, timezone, random seeds hoặc build IDs.
- External network responses, package repositories hoặc generated code.
- Build arg/target OS, architecture, CPU feature flags.
- Toolchain/path/VCS metadata nhúng vào binary.
- Thứ tự file, filesystem metadata và cơ chế xuất tar/layer.

Các flag Go như `-trimpath`, `-buildvcs=false` có thể giảm một số khác biệt, **không bảo đảm tất cả builds byte-for-byte giống nhau**. Với yêu cầu reproducibility nghiêm ngặt phải có phép so sánh digest/hàm băm và kiểm soát toàn bộ inputs.

### 8.3. Multi-platform build và stage platform

Một số biến BuildKit có ý nghĩa:

| Biến | Vai trò |
|---|---|
| `BUILDPLATFORM` | Kiến trúc/nền tảng nơi builder đang chạy |
| `TARGETPLATFORM` | Nền tảng mục tiêu image final |
| `TARGETOS` | Hệ điều hành target, ví dụ `linux` |
| `TARGETARCH` | Kiến trúc target, ví dụ `amd64`/`arm64` |

`FROM --platform=$BUILDPLATFORM` giúp compiler chạy native trên build host, trong khi `GOOS=$TARGETOS GOARCH=$TARGETARCH` cross-compile executable. Với Go thuần và `CGO_ENABLED=0`, ví dụ này khá phù hợp; với C/C++/native extensions, cross-toolchain/ABI/sysroot/test phức tạp hơn.

Trong VM lab:

```bash
# Minh họa build một nền tảng; VM và buildx phải hỗ trợ.
docker buildx build \
  --platform linux/amd64 \
  --target release-scratch \
  --load \
  -t secure-lab:amd64 .

# Với build đa nền tảng và push lên registry được phê duyệt:
# docker buildx build --platform linux/amd64,linux/arm64 \
#   --target release-scratch --push \
#   -t registry.example.com/lab/server:reviewed .
```

**Không chạy `--push` nếu chưa có quyền registry/approval.** Docker buildx có các cơ chế exporter khác nhau; `--load` trong môi trường mặc định thường phù hợp một platform, khả năng multi-platform local store phụ thuộc backend/config.

### 8.4. Image index và per-platform manifest

Một tag multi-platform có thể chỉ tới **OCI image index**. Mỗi kiến trúc có manifest/digest riêng và binary tương ứng. Khi gắn SBOM/signature/admission policy cần:

- Biết đang tham chiếu digest của index hay manifest một platform.
- Kiểm tra index liệt kê đúng platforms dự kiến.
- Test image thật trên `linux/amd64` và `linux/arm64` nếu production có cả hai.
- Đối chiếu toolchain/OS/ABI cho từng target.
- Không suy chỉ từ tag `:multiarch` rằng ứng dụng đã được build/test cho mọi platform.

### 8.5. Phân biệt “pin input” và “khóa luôn CVE”

Một builder image đã pin có thể bị công bố lỗ hổng mới sau ngày release. Chính sách hợp lý là:

1. Pin digest để biết đã dùng bản nào.
2. Scan và theo dõi advisory theo thời gian.
3. Rebuild khi có bản vá, kể cả source app không đổi.
4. Test và ký lại final image theo digest mới.
5. Rollout có giám sát và cơ chế rollback.

Do đó, **digest pinning và cập nhật phụ thuộc là hai yêu cầu bổ sung cho nhau**, không mâu thuẫn.

## 9. Áp dụng pattern multi-stage cho các hệ sinh thái khác

Go thuần Go là trường hợp thuận tiện vì có thể tạo binary gần như tĩnh. Với Node.js, Python, Java, .NET và C/C++, quy tắc cốt lõi vẫn là **tách bộ công cụ build/test khỏi runtime**, nhưng loại artifact và các file cần copy khác nhau.

### 9.1. Node.js và TypeScript: tách dev dependencies, build output và prod dependencies

Ví dụ **phác thảo cho dự án có `package.json`, `package-lock.json`, `src/`, script `build`/`test` và artifact `dist/server.js`**:

```dockerfile
# Ví dụ giáo dục: chọn tag/digest đã được vendor hỗ trợ khi triển khai.
FROM node:24-bookworm AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS build
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build && npm test

FROM node:24-bookworm AS production-dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
COPY --from=production-dependencies /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
```

**Điểm cần kiểm tra:**

- `npm ci` sử dụng lockfile và phù hợp CI hơn `npm install` nếu muốn fail khi manifest/lockfile không khớp.
- `npm ci --omit=dev` tránh copy các package chỉ cần lúc biên dịch/test sang runtime, **nhưng** lifecycle scripts của dependency vẫn có thể thực thi ở build stage.
- `FROM build`, `COPY --from=build` tạo quan hệ phụ thuộc khiến stage `build` chạy; nếu script test nằm trong `RUN` đó thì thất bại chặn target runtime.
- Native modules (`.node`) có thể cần compiler/ABI/`glibc` phù hợp; runtime `bookworm-slim` không tự chứa mọi shared library của builder.
- Base `node:...-slim` không nhất thiết distroless và vẫn có phần userland; đây là pattern **tách stage**, chưa phải mức runtime tối giản nhất.
- `USER node` đòi hỏi image có user `node`; nếu đổi sang distroless/scratch cần kiểm tra user database hoặc dùng numeric UID.
- `COPY src/` và `tsconfig.json` là ví dụ; app thật có thể cần templates, static assets, generated code, certificates và schema.

**Không copy `node_modules` từ máy developer** sang image: module native có thể sai OS/arch và mang dependency không được kiểm soát. Cài dependency trong build environment đã được kiểm chứng.

### 9.2. Python: copy virtual environment nhưng phải giữ tương thích runtime

Với Python, artifact có thể là source/bytecode và một virtual environment (`venv`) chứa Python packages. Ví dụ **cho app có `requirements.txt` và `app/main.py`**, cần một runtime Python phù hợp:

```dockerfile
# Ví dụ; pin digest/version thật ở CI.
FROM python:3.13-slim-bookworm AS dependencies
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH"
COPY --from=dependencies /opt/venv /opt/venv
COPY app/ ./app/
USER 65532:65532
CMD ["python", "-m", "app.main"]
```

Đây là cấu trúc tham khảo, **không có sẵn source và pinned requirements để chạy nguyên trạng**.

Các cảnh báo:

1. Builder và runtime phải có cùng dòng Python/ABI, đường `/opt/venv` phù hợp và native dependencies được cung cấp.
2. Package `psycopg`, `cryptography`, `numpy` hoặc các C extensions khác có thể cần binary wheels/shared libraries tương ứng.
3. `pip install` nếu không có hashes/version locks có thể tải artifact khác giữa các lần build. Dùng pinned requirements/lockfile, checksums, trusted index và policy thích hợp.
4. Python runtime image có thể chứa interpreter, stdlib, một số OS packages; loại compiler khỏi runtime stage không có nghĩa đã dùng distroless.
5. User non-root có thể cần `PYTHONDONTWRITEBYTECODE=1` hoặc writable temp/cache directory; không sửa bằng `USER root`.
6. Nếu muốn distroless Python, phải chọn runtime cung cấp Python và các native modules đúng ABI; `scratch` không tự chứa interpreter.

### 9.3. Java: chuyển JAR sang JRE thay vì giữ JDK/Maven

```dockerfile
# Fragment minh họa các vai trò; thay base/version và đường JAR
# theo dự án, build tool và tài liệu vendor thật.
FROM maven:REVIEWED_JDK_MAVEN_TAG AS build
WORKDIR /src
COPY pom.xml ./
COPY src/ ./src/
RUN mvn -B verify

FROM eclipse-temurin:REVIEWED_JRE_TAG AS runtime
WORKDIR /app
COPY --from=build /src/target/app.jar /app/app.jar
USER 65532:65532
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Không chạy Dockerfile fragment nguyên trạng**, vì các tag/đường dẫn được viết dưới dạng placeholder. Mục đích là làm rõ:

- Builder có JDK, Maven và dependency resolution.
- Runtime cần JRE hoặc Java runtime được tạo có chủ đích, **không cần compiler/Maven**.
- Có thể tạo custom runtime bằng `jlink` nếu ứng dụng và JDK modules phù hợp; không phải mọi Java app chạy được với một module set nhỏ cố định.
- Nhiều ứng dụng Java cần timezone, CA certificates, fonts, locale, native libraries, Java agents; nếu bỏ thiếu, runtime lỗi dù JAR tồn tại.
- `mvn verify` chạy tests theo cấu hình của dự án. Nếu có profile bỏ tests hoặc pipeline truyền `-DskipTests`, ý nghĩa gate thay đổi; phải đọc build evidence.
- Pin Maven plugins/dependencies, bảo vệ settings.xml/registry credentials và không sao chép `~/.m2/settings.xml` vào final image.

### 9.4. C/C++: runtime ABI và shared libraries là ranh giới chính

Một chương trình C/C++ có thể liên kết động và cần `glibc`, `libstdc++`, `libgcc_s` hoặc các thư viện do app sử dụng. Multi-stage thường:

1. Build trong toolchain image với compiler, headers, CMake/Ninja, linker.
2. Chạy tests/static analysis trong build environment hoặc target.
3. Kiểm tra ELF `PT_INTERP`, `DT_NEEDED`, architecture và ABI.
4. Chọn runtime image có loader/shared libs tương thích.
5. Chỉ copy executable, config và libs thực sự cần; quét transitive dependencies.

```bash
# Trên builder/Linux lab, với binary đáng tin:
readelf -h ./app
readelf -l ./app | grep -A1 INTERP || true
readelf -d ./app | grep NEEDED || true
```

Không chạy `ldd` trên executable không tin cậy; một số triển khai `ldd` có thể thực thi mã. Sử dụng `readelf`/`objdump` khi phân tích artifact chưa được tin cậy.

**Phân biệt glibc và musl:** một binary build trên Debian/glibc không mặc nhiên chạy được trên Alpine/musl chỉ vì Alpine nhỏ hơn. Phụ thuộc transitive, plugins/`dlopen`, libnss, timezone và DNS có thể cần thiết.

### 9.5. Rust và .NET: chỉ tối giản khi artifact đáp ứng điều kiện

| Hệ sinh thái | Pattern build | Điều phải xác minh ở runtime |
|---|---|---|
| Rust | `cargo build --release` trong SDK/build image, copy executable vào runtime | Target ABI, OpenSSL/native libs, `musl`/`glibc`, CA/trust store |
| .NET | `dotnet restore/build/test/publish` trong SDK image, copy publish output vào ASP.NET/.NET runtime-only image | Target framework, native dependencies, Globalization/ICU, TLS, filesystem |
| .NET Native AOT | Publish artifact native cho nền tảng được hỗ trợ | Không giả định mọi ứng dụng/nuget package hỗ trợ AOT/static |
| Go CGO | Cross-build với C toolchain/target sysroot khi cần | Dynamic loader/shared libs, NSS và DNS |

Không áp `FROM scratch` cho một artifact động hoặc JavaScript/Python code mà không mang đủ runtime. Chọn **môi trường chạy đúng chức năng trước**, tối giản phần không cần sau.

### 9.6. Cách review một Dockerfile của ngôn ngữ chưa quen

Hãy hỏi sáu câu:

1. Compiler/builder tool là gì và nằm ở stage nào?
2. Artifact sau build là binary, bundle, JAR, wheel, venv hay directory nào?
3. Runtime cần interpreter, dynamic loader hoặc file dữ liệu nào?
4. Test stage có thực sự là dependency của release target hoặc CI gate không?
5. Có secret/source/cache nào đi sang runtime qua `COPY` quá rộng không?
6. Final image chạy dưới user/quyền nào và có thể được quét/đánh giá/rollback ra sao?

**Không đánh giá “đã multi-stage nên đạt chuẩn” chỉ từ việc Dockerfile có hơn một `FROM`.** Đánh giá phải dựa trên artifact final và chứng cứ pipeline.

## 10. Bảo vệ runtime image sau khi tách stage

### 10.1. `USER` phải xuất hiện ở stage phát hành

Một sai sót thường gặp:

```dockerfile
FROM golang:1.25-bookworm AS build
USER 10001:10001
# ...

FROM debian:bookworm-slim AS release
COPY --from=build /out/server /server
# Quên USER ở release: image có thể chạy UID 0 theo base!
ENTRYPOINT ["/server"]
```

**Vì sao?** `FROM debian...` mở stage mới; `USER` của builder không tự kế thừa. Phải khai báo và kiểm tra `USER` ngay trên **final release target**.

Ví dụ:

```dockerfile
FROM scratch AS release
COPY --from=tests /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Numeric UID/GID không yêu cầu tên user tồn tại trong `/etc/passwd` nếu ứng dụng không lookup username/home. Nhưng nếu app dùng thư mục writable, volume ownership phải được thiết kế tương ứng.

### 10.2. Tách image hardening khỏi container runtime policy

| Bên trong image/Dockerfile | Runtime/Kubernetes cần cấu hình độc lập |
|---|---|
| Ít thành phần không cần, `USER`, đúng `ENTRYPOINT` | `runAsNonRoot`, `allowPrivilegeEscalation: false` |
| File permissions, không secret, read-only app files | `readOnlyRootFilesystem: true` và volume writable riêng |
| Port 8080, protocol/app health endpoint | Port publishing/Service/Ingress, NetworkPolicy, app authentication |
| SBOM, digest, provenance/image signature | Admission kiểm tra image, RBAC và service account |
| Binary tương thích runtime target | Kernel, container runtime, CNI/CSI và node patching |
| Không shell/package manager ở runtime | Seccomp, AppArmor/SELinux, drop capabilities, cgroup limits |

**Multi-stage không tự drop capabilities hoặc bật seccomp.** Những quyền này thường do runtime/cluster cấp theo cấu hình, không phụ thuộc việc image có compiler hay không.

### 10.3. Entrypoint và tín hiệu

Ưu tiên:

```dockerfile
ENTRYPOINT ["/server"]
```

Thay vì:

```dockerfile
# Mẫu không phù hợp với scratch/distroless không có /bin/sh:
ENTRYPOINT /server
```

Shell-form thường phụ thuộc `/bin/sh -c`; nếu không có shell, container có thể không chạy. Ngay cả với image có shell, shell-form có thể làm xử lý signal/PID 1 khác dự kiến. Exec-form gọi trực tiếp chương trình và giúp ứng dụng nhận tín hiệu kết thúc theo runtime behavior.

**Không đủ để chỉ viết exec-form:** ứng dụng cũng cần xử lý SIGTERM, shutdown timeout và child process đúng cách. Kiểm thử dừng/restart trên runtime thực và Kubernetes grace period.

### 10.4. File writable và `readOnlyRootFilesystem`

Dockerfile chỉ định file trong image; `readOnlyRootFilesystem: true` là runtime policy làm root filesystem read-only. Nếu app cần `/tmp`, cache, Unix socket hoặc data upload:

- Tạo writable directory/`tmpfs`/volume riêng có giới hạn và owner phù hợp.
- Không mount toàn bộ `/` hoặc `$HOME` của host để giải quyết permission.
- Không chạy root chỉ vì ghi file vào đường dẫn sai.
- Với dữ liệu nghiệp vụ, dùng storage backend/PVC có sao lưu thay vì writable container layer.

### 10.5. CA, DNS và timezone

`scratch` chỉ chứa file được copy; distroless có thể có trust store/runtime data tùy image. Khi chuyển từ builder-base sang runtime:

- TLS outbound cần CA root bundle đáng tin.
- DNS có thể dựa vào `/etc/resolv.conf` do runtime cung cấp nhưng vẫn phải test resolver theo ngôn ngữ.
- Timezone data có thể thiếu; dùng UTC hoặc bổ sung zoneinfo theo nghiệp vụ.
- App dùng `getpwnam`/user name lookup có thể cần `/etc/passwd` tối thiểu.
- Shared libraries và dynamic loader phải có nếu binary không static.

**Đừng chữa lỗi TLS bằng cách tắt certificate verification**, hoặc chữa lỗi filesystem bằng `chmod 777`; điều này biến lỗi tương thích thành lỗ hổng bảo mật.

## 11. Quan sát và phân tích final image

### 11.1. Image inspect, history và layer content

Trong VM lab đã tạo image:

```bash
docker image inspect secure-lab:scratch \
  --format '{{.Os}}/{{.Architecture}} user={{.Config.User}}'
docker image inspect secure-lab:distroless \
  --format '{{.Os}}/{{.Architecture}} user={{.Config.User}}'
docker history --no-trunc secure-lab:scratch
docker history --no-trunc secure-lab:distroless
```

Những lệnh này giúp:

- Kiểm tra target image architecture, configured user và history metadata.
- So sánh final targets và nhận diện các lệnh trong final layer history.
- Tìm một số anti-pattern như `ENV TOKEN=...` đã bị nhúng vào image config.

**Không đủ để chứng minh không có secrets:** cần scan toàn bộ final layers/config, build context, intermediate cache và logs theo chính sách. Một secret không xuất hiện trong final image nhưng đã bị ghi vào public CI logs vẫn là sự cố.

### 11.2. Vì sao image size không phải chỉ số bảo mật duy nhất?

Một static binary có thể nhỏ nhưng chứa nhiều thư viện/linkable code dễ bị ảnh hưởng. Ngược lại, một runtime-only image lớn hơn có thể được nhà phát hành cập nhật và scan tốt hơn.

So sánh theo:

| Chỉ số | Điều phản ánh | Điều không phản ánh |
|---|---|---|
| Compressed image size | Dữ liệu cần truyền từ registry theo cơ chế nén/layer | Mức an toàn hoặc memory runtime tuyệt đối |
| Layer count | Số layer của artifact | Số CVE hoặc số dependency một cách đáng tin |
| OS package count | Packages scanner phát hiện | Libraries/module nhúng vào static binary |
| Scanner findings | Lỗ hổng được tool nhận diện theo dữ liệu hiện tại | Mọi lỗi logic, mọi đường exploit, kernel CVE host |
| Cold start time | Kết hợp pull/cache/startup cho môi trường test | Không chứng minh ranh giới quyền |
| UID in image config | Ý định quyền chạy | Không thay runtime admission hoặc kiểm tra actual process |
| Signature | Ai đã ký artifact/digest | Artifact có hoàn toàn không lỗi hay không |

### 11.3. Không nhầm source artifact với runtime artifact

Một kết quả SBOM tạo từ `go.mod` có thể liệt kê dependencies build-time khác final. Một SBOM chỉ scan final filesystem có thể không nhận diện đầy đủ Go modules nhúng trong executable.

Vì vậy, cần:

1. Build metadata/SBOM từ dependency resolution ở builder.
2. Image scan/SBOM trên **release target cuối**.
3. Công cụ hiểu binary/module phù hợp ngôn ngữ.
4. Liên kết bằng source commit, artifact hash, image digest và provenance.
5. Đối chiếu CVE theo advisory/version/distribution; không chỉ đọc điểm số.

**“0 OS packages” trong `scratch` không tương đương “0 dependencies” hoặc “0 CVEs”.**

## 12. SBOM, CVE scanning, ký image và provenance trong pipeline

### 12.1. Bốn câu hỏi mà pipeline phải trả lời

| Câu hỏi | Dữ liệu cần có | Giới hạn |
|---|---|---|
| **Image này từ đâu ra?** | Source commit, build definition, builder identity, approved base digests | Ghi source không bảo đảm source đáng tin |
| **Trong image có gì?** | Final image SBOM và build/dependency SBOM | Scanner có thể bỏ sót static modules |
| **Có lỗ hổng nào đã biết?** | CVE/advisory theo version/distro + reachability/risk review | CVSS không thay điều kiện khai thác |
| **Artifact nào đang chạy?** | Digest đã ký/được admission xác minh, runtime imageID/manifest | Tag có thể trỏ sang digest khác |

### 12.2. SBOM của build stage khác SBOM của runtime stage

Giả sử builder có Go SDK, compiler/linker, `git` và test libraries; final `scratch` chỉ copy binary và CA bundle.

- Nếu scan **builder image**, bạn có thể thấy nhiều CVE trong build packages không tồn tại ở final filesystem.
- Nếu chỉ scan **final scratch**, một scanner dựa vào OS package DB có thể không tìm được Go modules/toolchain metadata nhúng trong binary.
- Nếu static binary chứa dependency dễ bị ảnh hưởng, việc không có `dpkg`/`apk` **không làm dependency biến mất**.
- Nếu builder có CVE cho phép attacker ảnh hưởng build process, dù final image không mang package lỗi, **tính toàn vẹn build artifact** vẫn cần đánh giá.

**Bằng chứng tốt hơn:** tạo SBOM của source/build dependencies và scan final artifact, đối chiếu theo source commit, toolchain version, module graph và final image digest.

### 12.3. Ví dụ với công cụ SBOM/scanner được cấp

Nếu môi trường lab đã có công cụ phù hợp do quản trị viên phê duyệt, có thể dùng:

```bash
# Một lựa chọn sinh SBOM (Syft) khi đã có tool:
syft secure-lab:scratch -o spdx-json > sbom-scratch.spdx.json
syft secure-lab:distroless -o spdx-json > sbom-distroless.spdx.json

# Một lựa chọn quét CVE (Trivy) khi đã có tool:
trivy image secure-lab:scratch
trivy image secure-lab:distroless
```

Đây là **các lựa chọn ví dụ**, không bắt buộc cài đồng thời mọi tool. Cú pháp, registry/local image support, phạm vi phát hiện Go binary và cấu hình DB có thể thay đổi theo version; kiểm tra manual của công cụ thực tế.

Khi diễn giải:

1. Scanner đã nhận diện binary Go, Go toolchain và module metadata chưa?
2. Có OS package database trong image hay không, và scanner có báo thiếu coverage?
3. Advisory nào áp dụng cho đúng version/distro/arch?
4. Package có được distro backport bản vá mặc dù upstream version thấp hơn không?
5. CVE ảnh hưởng code path nào, có exploitability hoặc mitigation liên quan không?
6. Kết quả SBOM/scan gắn với **final image digest** nào?

Không suppress một nhóm CVE chỉ vì image được gọi là `distroless`. Mọi exception cần scope, owner, lý do và hạn xem xét lại.

### 12.4. Image signing và attestation

Sau khi có final image digest, CI có thể dùng cơ chế tổ chức hỗ trợ như Sigstore/cosign để:

- Ký image theo một danh tính build/release được xác nhận.
- Đính kèm hoặc tham chiếu SBOM theo policy.
- Công bố provenance/attestation mô tả nguồn và build process.
- Cho admission controller kiểm tra signer identity, allowed registry và policy trước deploy.

**Cần phân biệt:**

- **Digest:** nội dung artifact được định danh, không tự an toàn.
- **Signature:** một bên đã xác nhận digest theo cơ chế trust, không chứng minh không có bug.
- **Provenance:** claims về cách build, nguồn và môi trường; độ tin cậy tùy builder/attestation validation.
- **Scan result:** trạng thái CVE được công cụ/DB nhận biết tại một thời điểm; không bảo đảm không có lỗ hổng mới về sau.

Pipeline không được tuyên bố `COMPLIANT` chỉ vì image có chữ ký nhưng không kiểm tra signer/identity phù hợp.

### 12.5. Khi nào build stage cũng phải quét?

Tách stage giảm footprint final nhưng có những rủi ro riêng:

- Compiler bị compromise tạo binary không giống source.
- Dependency installer chạy malicious lifecycle script trong CI.
- Runtime build tool ghi secret vào logs/cache.
- Base builder có CVE cho phép vượt isolation ở build worker.

Vì vậy, **đừng bỏ qua an toàn builder**. Pipeline có thể scan builder image/dependencies, harden runners, pin toolchain và kiểm soát network; đồng thời đánh giá CVE policy của **final runtime artifact** riêng. Hai kết quả không được gộp bừa thành một danh sách CVE khiến owner hiểu nhầm nơi cần sửa.

### 12.6. Continuous rebuild và vulnerability response

Một release đã được ký ngày hôm qua có thể bị ảnh hưởng bởi CVE công bố hôm nay. Quy trình nên:

1. Theo dõi CVE mới cho builder, language dependencies, final base và host runtime.
2. Đối chiếu SBOM và deployed digest.
3. Xác định điều kiện ảnh hưởng và patch từ vendor/distro.
4. Nâng dependency/base digest và rebuild trong pipeline.
5. Chạy lại tests/scan/sign, rollout canary, theo dõi SLO.
6. Xác minh node/pod dùng digest mới, ghi nhận exception nếu tạm thời chưa thể vá.

**Không cập nhật trực tiếp bằng `apt upgrade`/`npm install` trong Pod runtime** rồi xem đó là bản vá bền vững. Điều này phá khả năng tái lập image/digest và khiến lần restart dùng lại artifact cũ.

## 13. Thiết kế pipeline CI/CD với gates tách biệt

### 13.1. Luồng đề xuất

```mermaid
flowchart TD
  A["Source review + lockfiles + approved base digests"]
  B["Isolated CI builder"]
  C["Build stage + test stage"]
  D["Final runtime target"]
  E["Runtime integration tests"]
  F["SBOM + CVE + secret/policy scan"]
  G{"Gates PASS?"}
  H["Không phát hành, lưu diagnostic evidence"]
  I["Ký final digest + provenance"]
  J["Push/promote artifact by digest"]
  K["Admission + canary + runtime monitoring"]
  A --> B --> C --> D --> E --> F --> G
  G -->|"Không"| H
  G -->|"Có"| I --> J --> K
```

Thực tế các bước có thể chạy song song, nhưng kết quả phải được gắn với **cùng source/build inputs/final digest**. Một job scan tag `latest` sau khi job build đã tạo digest khác có thể không scan đúng artifact chuẩn bị deploy.

### 13.2. Các gates nên có

| Gate | PASS khi | FAIL/Review khi |
|---|---|---|
| Source/manifest | Code đã review, lockfile và base nguồn được duyệt | Dependency không lock, nguồn builder không rõ |
| Test stage | `go test` và `go vet` của source được báo PASS, đúng commit | Stage bị skip hoặc test bị tắt bởi config |
| Stage graph | Final target phụ thuộc artifact được kiểm thử hoặc CI gate rõ ràng | Chỉ có stage `tests` không nằm trên đường build |
| Artifact identity | Digest và OS/arch khớp target deployment | Binary sai ABI/arch, image tag trôi |
| Runtime test | HTTP, SIGTERM, TLS/DNS khi app cần, non-root, startup đúng | Missing loader/CA/user/permissions |
| Image policy | No secret/layer leak, package/compiler không cần đã loại | Build cache/source bị copy vào final |
| SBOM | Có dữ liệu từ build và final, biết rõ coverage gaps | Không nhận diện binary/deps quan trọng |
| CVE | Lỗ hổng được triage theo policy, có exception được duyệt nếu cần | CVE vượt ngưỡng chưa có xử lý |
| Signing | Final digest được signer hợp lệ xác nhận | Chữ ký/identity/provenance thiếu hoặc không khớp |
| Deployment | Admission pass, canary đạt SLO và security checks | CrashLoopBackOff hoặc regression do runtime base |

### 13.3. Ví dụ quy trình lệnh trong VM lab (không push)

```bash
# Chạy dưới user có quyền trên Docker engine được duyệt.
set -eu

docker build --target tests -t secure-lab:tests .
docker build --target release-scratch -t secure-lab:scratch .

# Đây mới là target dự kiến chạy/deploy:
docker image inspect secure-lab:scratch \
  --format '{{.Os}}/{{.Architecture}} {{.Config.User}}'

docker run --rm \
  --network=none \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  secure-lab:scratch
```

**Giải thích giới hạn:** `--network=none` làm HTTP server vẫn có thể khởi động/listen trong namespace riêng, nhưng không có host port mapping. Lệnh này chủ yếu kiểm tra process có thể chạy với runtime security options; một HTTP smoke test **phải sử dụng** lệnh loopback port publish ở phần 4. Lệnh `docker run` có thể tiếp tục chạy cho đến khi được dừng; trong CI cần timeout/cleanup hoặc container command được thiết kế kết thúc.

Pipeline production cần công cụ test có timeout, exit-code handling, cleanup và permissions rõ ràng, không copy nguyên các lệnh lab thành một job có thể treo vô hạn.

### 13.4. Ai có quyền push release image?

Nên phân biệt:

- **PR/test worker:** được build/test mã chưa tin cậy, không có production registry push hoặc signing key.
- **Trusted release worker:** chỉ nhận source/commit/artifact đã qua review/gates; có identity phát hành ngắn hạn và phạm vi tối thiểu.
- **Registry:** phân quyền repo/path, retention, immutable tags khi phù hợp, audit và khả năng verify digest.
- **Deployment controller:** chỉ được dùng digest/signature theo policy; không tự tin mọi image có tag `prod` đều là artifact tin cậy.

Với build cache chung, PR job không được có quyền ghi đè cache trusted release dùng để tạo artifact ký. Hãy ưu tiên runner ephemeral và cache partition theo trust level.

### 13.5. Không publish intermediate build stages

Trường hợp dễ nhầm:

```bash
# Đây là builder/test image; chứa SDK và source, không phải runtime.
docker build --target tests -t registry.example.com/app:prod .
```

Nếu người vận hành push tag `:prod` từ stage `tests`, multi-stage Dockerfile **không cứu được artifact đã được phát hành sai**. Đặt tên target/CI steps rõ ràng và dùng script/policy kiểm tra:

- Chỉ release stage được phép push.
- Image config/entrypoint/user và SBOM phù hợp runtime expectation.
- Digest được ký/attest sau khi build final.
- Registry admission/deployment từ chối artifact không đúng provenance.

### 13.6. Quan hệ giữa vulnerability threshold và availability

Chặn release chỉ bằng quy tắc “mọi CVE phải bằng 0” có thể không thực tế, nhất là với build tools và distro backports. Chính sách rủi ro có thể xét:

- Severity, exploitability, actual exposure và advisory xác nhận.
- Có patch/fixed package được hỗ trợ hay không.
- Workload có chạy đường code liên quan không.
- Có biện pháp giảm thiểu và owner/expiry cho exception không.
- Việc update image có làm phá vỡ ABI, TLS, timezone hoặc volume permissions không.

**Không coi việc giảm CVE count nhờ bỏ package DB là thành tích.** Một pipeline tốt là pipeline nhận diện rủi ro đúng, vá đúng và giữ dịch vụ hoạt động an toàn.

## 14. Kubernetes: triển khai final image đúng cách

### 14.1. Dockerfile không thay Kubernetes Pod security

`USER 65532:65532` trong image là **mặc định cấu hình image**. Kubernetes còn có thể đặt `securityContext.runAsUser`/`runAsNonRoot` và các giới hạn khác. Muốn mô hình least privilege hoạt động, cần tương thích giữa image, Pod spec, volume ownership và runtime.

### 14.2. Deployment ví dụ cho `release-scratch`

**Manifest minh họa; không deploy nguyên trạng**: registry/digest là placeholder, namespace `secure-lab` chưa chắc tồn tại và chính sách của cluster có thể khác.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-multistage-api
  namespace: secure-lab
  labels:
    app: secure-multistage-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: secure-multistage-api
  template:
    metadata:
      labels:
        app: secure-multistage-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/lab/secure-api@sha256:REPLACE_WITH_VETTED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
```

Những kiểm soát này không đến “miễn phí” từ multi-stage build:

- `runAsNonRoot` xác minh ứng dụng được cấu hình không chạy UID 0.
- `allowPrivilegeEscalation: false` giảm khả năng nhận quyền bổ sung qua exec.
- `capabilities.drop: ["ALL"]` loại Linux capabilities không cần.
- `readOnlyRootFilesystem: true` giữ rootfs chỉ đọc; app thật cần temp data thì mount volume riêng.
- `seccompProfile: RuntimeDefault` dùng profile runtime của node; không thay kernel update.
- Probes dùng HTTP, **không phụ thuộc shell/curl trong image**.
- `automountServiceAccountToken: false` phù hợp app không cần Kubernetes API.
- Image được dùng bằng **digest đã xác minh**, không chỉ tên tag.

**Chú ý:** PSS Restricted còn có nhiều quy định khác tùy version/platform; manifest minh họa không phải chứng nhận tuân thủ mọi chính sách công ty.

### 14.3. Khi runtime cần ghi vào `/tmp`

Ví dụ fragment bổ sung:

```yaml
# Ghép vào Pod spec của manifest thật, không tạo spec/containers trùng.
spec:
  volumes:
    - name: temporary-data
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
  containers:
    - name: api
      volumeMounts:
        - name: temporary-data
          mountPath: /tmp
```

Trong ứng dụng ví dụ không có nhu cầu ghi `/tmp`; fragment chỉ dành cho app thật có temporary files. `emptyDir.medium: Memory` chịu ảnh hưởng memory accounting và không dùng cho dữ liệu cần tồn tại sau khi Pod bị thay.

### 14.4. Kiểm chứng node/runtime đang chạy đúng artifact

```bash
# Read-only trên cluster LAB được phép.
kubectl get deployment secure-multistage-api -n secure-lab -o yaml
kubectl get pods -n secure-lab -o wide
kubectl describe pod POD_NAME -n secure-lab
kubectl get pod POD_NAME -n secure-lab -o yaml
kubectl logs POD_NAME -n secure-lab -c api
```

Kiểm tra:

1. `spec.containers[].image` có digest được phê duyệt?
2. `status.containerStatuses[].imageID` thể hiện artifact thực tế nào?
3. Pod chạy trên `linux/amd64` hay `arm64` tương ứng image?
4. Readiness/liveness/startup probes thực thi và phản ánh health?
5. Kubelet/CRI/runtime có support seccomp/user/group/volume mount như dự kiến?
6. App có lỗi CA/DNS/timezone hoặc UID ownership chỉ xuất hiện ở cluster?
7. Cơ chế admission đã kiểm tra signature/source/provenance chưa?

Một Pod `Running` không tự chứng minh image đã được ký, đủ SBOM hoặc không có CVE. Phải đối chiếu pipeline và runtime evidence.

### 14.5. Canary và rollback theo digest

Khi chuyển từ image một stage sang image multi-stage:

- Chạy cả hai phiên bản trên staging/canary, so error rate/latency, shutdown, TLS/DNS, storage và startup.
- Giữ đủ replica/PDB, quan sát Pod rescheduling và readiness.
- Rollback về digest trước đó **nếu được phê duyệt và tương thích**; đánh giá CVE nếu digest cũ có lỗ hổng.
- Cập nhật IaC, registry references và deployment manifests theo digest mới, tránh rollout một tag trôi.
- Không sửa live container bằng package install hoặc copy binary thủ công rồi xem đó là bản vá lâu dài.

## 15. Troubleshooting: lỗi xảy ra ở stage nào và vì sao?

### 15.1. Bắt đầu từ dependency graph, không từ giả định

Khi build/runtime lỗi, trước hết phân loại:

1. **Source/context:** file nguồn không được đưa vào build, bị `.dockerignore` loại hoặc đường `COPY` sai.
2. **Build dependency:** package/compiler/version/toolchain không phù hợp, thiếu network/registry access hoặc lỗi integrity.
3. **Test stage:** test fail, test bị skip, cache/trust boundary sai hoặc test phụ thuộc platform khác.
4. **Artifact:** file không tồn tại, không executable, sai architecture/ABI hoặc chứa dynamic dependency chưa được xử lý.
5. **Runtime filesystem:** thiếu CA, timezone, interpreter, config, user DB hoặc writable path.
6. **Deployment/runtime policy:** UID/GID, seccomp, LSM, capabilities, port, cgroups, NetworkPolicy, service account.
7. **Supply chain/registry:** digest không tồn tại, signature/provenance mismatch, registry authentication.

Không sửa lỗi build bằng cách chuyển runtime sang `--privileged` hoặc thêm `USER root`. Hãy xác định **giai đoạn phát sinh lỗi** trước.

### 15.2. Bảng sự cố thường gặp

| Biểu hiện | Nguyên nhân có thể | Kiểm tra có kiểm soát |
|---|---|---|
| `COPY --from=build ...: not found` | Sai stage name, source path, build output name | Xem `WORKDIR`, output artifact path trong builder, stage name |
| `failed to compute cache key` | File/context chưa tồn tại hoặc bị `.dockerignore` loại; remote source lỗi | Kiểm tra các `COPY` inputs và ignore patterns |
| `unknown stage/target` | Sai `AS` hoặc `--target` | Đọc tên stage trong Dockerfile và builder support |
| Stage tests không chạy khi build release | Release tham chiếu builder trực tiếp, tests không nằm dependency graph | Kiểm tra `COPY --from` graph và CI gates |
| Build stage thành công, runtime crash | Thiếu loader/ABI/CA/user DB/runtime libs | Kiểm tra artifact ở builder, logs/inspect final image |
| `exec /server: no such file or directory` | File không có hoặc ELF interpreter bị thiếu | `readelf -l`, `COPY` path, target ABI |
| `exec format error` | Cross-build sai `GOARCH`/image platform | ELF header, image manifest, node architecture |
| `permission denied` khi exec | Execute bit, mount `noexec`, owner, LSM | Image file mode/permissions, runtime logs |
| Lỗi `/bin/sh: not found` | Shell-form `RUN`/`CMD`/`ENTRYPOINT` trên `scratch`/distroless | Dùng exec-form entrypoint, thao tác build ở builder |
| `npm ci` khác giữa build và runtime | Native modules, lockfile, env, libc/ABI khác | So toolchain, packages, OS base, app deps |
| Python venv không import được module | Interpreter path/ABI, native libs, wheels khác runtime | Dùng cùng dòng Python/distro và test import |
| Java JAR không chạy | Final image thiếu JRE/modules hoặc app path sai | JRE availability, image files, Java runtime logs |
| HTTPS lỗi cert | Thiếu CA hoặc private CA, hostname/clock/proxy | Test TLS đúng code path, không tắt verification |
| `user unknown`/`HOME` rỗng | App cần user DB/home nhưng runtime chỉ numeric UID | Cung cấp metadata/writable dir tối thiểu |
| `mkdir /tmp: read-only file system` | Runtime rootfs readonly, thiếu volume/tmpfs | Xác định đường ghi, cấp mount nhỏ phù hợp |
| Image có CVE dù đã multi-stage | Runtime base/app deps vẫn vulnerable; scanner nhìn khác scope | Xem SBOM final/build và advisory |
| Container start được, probes fail | App bind sai address/port, HTTP path hoặc network policy | Logs, probe spec, curl từ vị trí được phép |
| CI push nhầm builder image | `--target tests` và tag prod không được phân biệt | Kiểm tra release job, image config, registry provenance |

### 15.3. Cách đọc lỗi dynamic loader

Ví dụ giả định:

```text
/server: ELF 64-bit LSB executable, dynamically linked
INTERP: /lib64/ld-linux-x86-64.so.2
NEEDED: libc.so.6
NEEDED: libcrypto.so.3
```

Nếu stage cuối là `FROM scratch` và chỉ copy executable, sẽ không có loader và thư viện đó trừ khi cố ý đưa vào.

Điều nên làm:

1. Phân tích ELF trong builder bằng `readelf`/`objdump`.
2. Kiểm tra ABI/architecture của runtime base.
3. Dùng runtime image cung cấp thư viện đúng, hoặc đóng gói dependencies theo kiểm kê, không copy toàn bộ `/lib` ngẫu nhiên.
4. Test cả đường code dùng `libcrypto`/DNS nếu app có chức năng đó.
5. Rebuild/re-scan image final và ghi bằng chứng.

### 15.4. Logs và image inspect khi container không có shell

```bash
# Docker VM lab, chỉ quan sát.
docker ps -a --filter name=secure-multistage-demo
docker logs secure-multistage-demo
docker inspect secure-multistage-demo \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
docker image inspect secure-lab:scratch \
  --format '{{.Config.User}} {{json .Config.Entrypoint}}'
```

Lệnh `docker inspect` xem config và status từ runtime; không phải chứng cứ đầy đủ rằng seccomp/AppArmor đã chặn mọi hành vi dự kiến. Với production, dùng metrics, trace và audit phù hợp.

Nếu muốn debug bằng shell:

- Reproduce trong staging bằng **debug target riêng**, cùng artifact và ABI tương ứng.
- Hoặc dùng Kubernetes ephemeral debug container qua RBAC/audit được duyệt.
- Không tự thêm `bash`, `curl` hoặc set `privileged: true` vào image production cho thuận tiện.

### 15.5. Tại sao final image không có compiler vẫn chạy?

Vì compiler làm việc **trước khi phát hành**, tạo artifact có đủ code/runtime được đóng gói. Image runtime không cần compiler nếu không còn nhiệm vụ compile. Tuy nhiên, nếu app thực sự cần JIT (JVM, JavaScript engine) hoặc tạo native code lúc chạy, **runtime phải có những thành phần cần cho chức năng đó**. “Không có compiler” không phải điều kiện tuyệt đối cho mọi ứng dụng.

### 15.6. Đừng dùng một báo cáo image size để chốt root cause

Image size thay đổi có thể do compression, layer sharing, binary debug symbols, base digest hoặc dependencies, không tự chỉ ra:

- CVE đã được vá hay chưa.
- Registry token có bị lộ trong cache không.
- App có dùng đúng dynamic loader không.
- Kubernetes đang chạy digest nào.
- Non-root/securityContext có được áp đúng không.

Luôn tìm bằng chứng từ **nội dung artifact, manifest, runtime, package/advisory và test results**.

## 16. Tình huống thực tế: phát hiện sai sót sau khi chuyển sang multi-stage

### Tình huống A — Tạo stage `tests` nhưng release không phụ thuộc

Nhóm viết `FROM build AS tests` rồi `RUN go test`, nhưng final `COPY --from=build`. Một developer cố ý làm test fail, CI build image cuối vẫn thành công.

**Nguyên nhân:** `tests` không thuộc dependency graph của release target; BuildKit có thể skip stage không cần.

**Khắc phục:** `COPY --from=tests` hoặc CI có job test fail-closed rõ ràng trước push. Thử negative case **trong lab** để xác minh gate: sửa kỳ vọng unit test (không phải chạy exploit) và đảm bảo release bị chặn.

**Bài học:** Có test **trong file** khác với test **được thực thi trong pipeline**.

### Tình huống B — Compiler biến mất nhưng secret vẫn bị lộ

Build image đa stage đã loại compiler khỏi final. Một token từng được truyền bằng `--build-arg` và dùng trong `RUN`; final image scan không tìm thấy token. Nhưng CI logs hoặc remote cache exporter đã giữ giá trị/metadata nhạy cảm.

**Nguyên nhân:** Secret exposure ở build process, không nhất thiết nằm trong final filesystem.

**Khắc phục:** Thu hồi/rotate token theo quy trình, rà soát logs/cache/attestations và quyền truy cập, chuyển sang BuildKit secret mount/identity giới hạn, không in token hoặc đưa vào build args. Không kết luận an toàn chỉ từ `docker run` final.

### Tình huống C — Python runtime thiếu shared library

Builder cài một package Python có C extension và binary wheel liên kết với `libpq`/`libssl`, rồi copy `/opt/venv` sang runtime slim nhưng không có thư viện tương ứng.

**Biểu hiện:** Import error hoặc lỗi `shared object file` khi startup.

**Khắc phục:** Xác định native requirements bằng build metadata/ELF, bổ sung **runtime libs phù hợp** từ package source được duyệt hoặc chọn runtime base đúng ABI. Test import/integration trên image cuối; không copy toàn bộ package manager cache hay developer toolchain.

### Tình huống D — Chuyển sang `scratch` khiến HTTPS thất bại

Ứng dụng Go static khởi động và trả healthz bình thường, nhưng khi gọi API HTTPS nội bộ lại báo lỗi xác minh chứng chỉ.

**Nguyên nhân có thể:** Thiếu CA trust store, private CA, hostname/chain không hợp lệ, clock, proxy hoặc DNS. Không thể suy chỉ từ status HTTP inbound.

**Khắc phục:** Đóng gói/đặt trust store đáng tin, xác minh đường thư viện sử dụng, test TLS hợp lệ và negative certificate cases. **Không dùng `InsecureSkipVerify`** làm phương án production.

### Tình huống E — Không có shell nên healthcheck luôn thất bại

Dockerfile release đã chuyển sang distroless, nhưng healthcheck cũ dùng `CMD-SHELL curl -fsS http://localhost:8080/healthz`.

**Nguyên nhân:** Runtime image không có `/bin/sh` hoặc `curl`; lỗi này khác việc server bị hỏng.

**Khắc phục:** Dùng Kubernetes HTTP readiness/liveness/startup probes hoặc app-provided health subcommand khi phù hợp. Không đưa shell vào final chỉ vì một script test phụ thuộc shell.

### Tình huống F — Build cache làm dependency thay đổi không được nhận ra

CI pin Dockerfile base tag nhưng không pin dependency lockfile; một build pass trước đó tái sử dụng cache, trong khi rebuild không cache lấy dependency mới từ mirror. Hai artifact khác nhau mà không rõ nguyên nhân.

**Khắc phục:** Quản lý lockfile/checksum/source, pin base digest và toolchain, ghi build inputs/provenance, kiểm soát cache invalidation và đo khả năng tái lập. Không lấy `--no-cache` làm biện pháp duy nhất giải quyết supply chain.

### Tình huống G — Team push nhầm stage `build`

Một job CI gọi `docker build --target build -t registry.example.com/app:prod`. Kết quả registry chứa Go SDK, source và toolchain thay vì binary runtime target.

**Khắc phục:** Dùng release target name rõ, kiểm tra entrypoint/user/packages trước push, ký/attest artifact cuối theo digest và chặn image thiếu policy/provenance khi deploy. Rà soát source/cache/secret trong intermediate đã bị phát hành.

### Tình huống H — Image `scratch` nhỏ nhưng scanner báo “0 CVE”

Scanner chỉ dùng package database. Binary Go static có một dependency vulnerability nhưng không được phát hiện.

**Khắc phục:** Sinh SBOM từ build dependency graph, dùng scanner hiểu Go binary modules, đối chiếu CVE/advisory và cập nhật dependency/toolchain. Không tính “giảm CVE count” bằng cách loại dữ liệu scanner.

### Tình huống I — `USER` chỉ đặt ở builder

Một reviewer thấy Dockerfile có `USER 10001` trong builder và chấp nhận. Final stage lại `FROM debian:...`, không có `USER` nên process chạy root.

**Khắc phục:** Đặt `USER` ngay ở final target và kiểm tra image Config.User + actual runtime. Thêm CI policy chặn release image root khi không có exception được duyệt.

### Tình huống J — CI đa kiến trúc tạo binary không đúng image index

Buildx push một image index cho `amd64` và `arm64`, nhưng compile step hardcode `GOARCH=amd64`. Pod trên ARM nhận image đúng platform label nhưng executable sai kiến trúc.

**Khắc phục:** Dùng `ARG TARGETOS`/`ARG TARGETARCH` đúng scope, test binary ELF header và chạy smoke test trên từng target platform. Kiểm tra per-platform manifests và digest khi ký/quét.

### Tình huống K — Artifact được build từ nguồn không tin cậy với signing key

Release runner vừa chạy `RUN npm ci` từ PR bên ngoài vừa giữ signing credential và registry push token.

**Rủi ro:** Dependency install scripts hoặc mã contributor có thể tương tác với quyền/credential của build process, dù final image không chứa compiler.

**Khắc phục:** CI untrusted runner riêng và ephemeral, không có signing key; chỉ chuyển artifact/commit đã kiểm chứng tới release trust domain, dùng credential ngắn hạn và cache tách. Multi-stage Dockerfile không thay quy tắc phân quyền CI.

### Tình huống L — Image tối giản chạy local nhưng Kubernetes CrashLoopBackOff

Ứng dụng local được chạy UID root và có writable filesystem. Trong Kubernetes, Pod Security Restricted ép non-root và read-only rootfs; ứng dụng lại muốn ghi `/var/log/app.log` hoặc tạo socket trong `/run`.

**Khắc phục:** Chuyển logs sang stdout, cấp `emptyDir`/`tmpfs` nhỏ tại đường cần ghi, đặt owner/GID phù hợp, cập nhật tests chạy cùng security context với production. Không giảm Pod policy chỉ để “cho image chạy được”.

## 17. Bài tập và thực hành tự đánh giá

### Bài tập 1 — Vẽ dependency graph của các stages

Cho Dockerfile:

```dockerfile
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM build AS unit-tests
RUN go test ./...

FROM build AS audit
RUN go vet ./...

FROM scratch AS release
COPY --from=unit-tests /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

**Yêu cầu:**

1. Vẽ graph `build`, `unit-tests`, `audit`, `release`.
2. Khi build `--target release`, stage nào chắc chắn thuộc dependency graph?
3. `audit` có chắc chạy không? Vì sao?
4. Đề xuất sửa Dockerfile hoặc CI để cả unit tests và static analysis đều là gates.
5. Nếu `go vet` thất bại, chứng minh bằng cách nào release bị chặn?

**Gợi ý:** `release` copy từ `unit-tests`, không tham chiếu `audit`. Có thể tạo stage kiểm tra tổng hợp hoặc chạy `--target audit` như job gate riêng.

### Bài tập 2 — Chuyển Dockerfile một stage sang nhiều stage

Dockerfile **cố ý không an toàn**, chỉ để phân tích:

```dockerfile
FROM golang:1.25-bookworm
WORKDIR /app
COPY . .
RUN go mod download
RUN go test ./...
RUN go build -o server ./cmd/server
EXPOSE 80
CMD ["./server"]
```

**Yêu cầu:**

- Tách `build`, `tests`, `release`.
- Chọn binary static hoặc runtime base phù hợp dựa trên `CGO` và dependencies.
- Chỉ copy executable và file runtime bắt buộc.
- Đặt numeric `USER` non-root và port không đặc quyền.
- Bỏ compiler, source/test files và build cache khỏi final.
- Giải thích vì sao test stage **phải nằm trong dependency graph hoặc CI gate**.
- Nêu ít nhất ba điều multi-stage **chưa tự bảo vệ**.

**Gợi ý:** So sánh final `docker image inspect`, file/metadata, test evidence và phần runtime security còn cần ở Docker/Kubernetes.

### Bài tập 3 — Review build secrets

Hai cách viết giả định:

```dockerfile
# Cách A — không an toàn cho secret:
ARG TOKEN
RUN curl -H "Authorization: Bearer $TOKEN" \
    https://packages.example.invalid/artifact -o /tmp/artifact

# Cách B — secret mount có kiểm soát:
RUN --mount=type=secret,id=build_token,required=true \
    /usr/local/bin/fetch-reviewed-artifact \
    --token-file /run/secrets/build_token
```

**Yêu cầu:**

1. So sánh các rủi ro logs, history, cache, provenance và runtime layer.
2. Giải thích vì sao cách B **không đủ** nếu script cố tình ghi secret vào output.
3. Đặt phạm vi quyền và TTL credential.
4. Đề xuất cách kiểm chứng final artifact và CI logs không lộ token.
5. Nếu token đã lộ trong remote cache, hành động ứng phó là gì?

**Gợi ý:** Secret mount làm giảm nguy cơ token thành layer, nhưng build script vẫn có quyền đọc token trong thời gian thực thi; phải tin cậy runner và code.

### Bài tập 4 — Kiểm tra `COPY --from` quá rộng

Builder có cấu trúc:

```text
/src/
├── app/
├── tests/
├── .env
├── .git/
├── node_modules/
└── dist/
    └── server.js
```

Final stage viết:

```dockerfile
FROM node:24-bookworm-slim
COPY --from=build /src /app
CMD ["node", "/app/dist/server.js"]
```

**Yêu cầu:** Nêu file không nên chuyển; viết các lệnh `COPY` chỉ lấy `dist`, `package.json` và production dependencies đã kiểm tra. Bổ sung `.dockerignore` phù hợp.

**Câu hỏi nâng cao:** Nếu `.env` đã bị gửi tới remote builder nhưng không được copy vào final image, rủi ro nào vẫn tồn tại?

### Bài tập 5 — Thực hành Go với hai final targets

Sử dụng source và Dockerfile trong `4` trên **VM lab được phép**:

1. Build `--target tests` và ghi trạng thái test.
2. Build `release-scratch` và `release-distroless`.
3. Chạy lần lượt trên `127.0.0.1:18080`, kiểm tra `/healthz` và `/`.
4. Đọc `docker image inspect` user, architecture, entrypoint và size.
5. Kiểm tra `docker history` và các field cấu hình cần review.
6. Xác minh container chạy được với `--read-only`, drop ALL capabilities, no-new-privileges.
7. Dọn đúng container lab, không xóa image/volume thuộc ứng dụng khác.

**Bằng chứng cần nộp:** các lệnh đã chạy, phiên bản builder/OS, image digests (nếu có), test result, HTTP response, image config và kết luận những biện pháp đã/ chưa được kiểm chứng.

**Lưu ý:** Không yêu cầu chạy exploit, gỡ seccomp, mở public port hoặc dùng production secret.

### Bài tập 6 — Phân tích lỗi ELF loader

Cho kết quả giả định:

```text
ELF interpreter: /lib64/ld-linux-x86-64.so.2
NEEDED: libc.so.6
NEEDED: libcrypto.so.3
```

Hỏi:

1. Vì sao `FROM scratch` + `COPY /server` có thể không chạy?
2. Khi nào chọn distroless `base`/`cc` hoặc runtime-only Debian image?
3. Những transitive libs, architecture và ABI nào phải kiểm tra?
4. Vì sao `COPY /usr/lib /usr/lib` không là giải pháp đáng tin mặc định?
5. Nếu binary cần plugin `dlopen` chỉ kích hoạt vào ban đêm, test startup có đủ không?

**Gợi ý:** Cần kiểm tra dynamic loader/shared libraries và **đường thực thi nghiệp vụ**, không chỉ thấy file `/server` tồn tại.

### Bài tập 7 — So sánh hai runtime artifacts

Giả sử:

- **A:** Build image lớn chứa compiler và package manager, app non-root.
- **B:** `scratch` chứa binary tĩnh, nhưng runtime được cấp `privileged` và host Docker socket.

**Yêu cầu:** Đánh giá yếu tố nào thuộc Dockerfile, yếu tố nào thuộc runtime policy. Image B có “an toàn hơn” chỉ vì nhỏ hơn không? Ưu tiên sửa rủi ro nào trước?

**Gợi ý:** Việc cấp privileged/host socket là rủi ro quan trọng không được image tối giản tự xử lý; app non-root trên image A vẫn cần multi-stage để bớt thành phần không cần.

### Bài tập 8 — Threat model cho CI build từ PR

Pipeline build code chưa review dùng Dockerfile nhiều stage và registry cache chung với release. Hãy thiết kế:

1. Phân loại quyền nguồn code và các bước có thể chạy `RUN`/dependency scripts.
2. Phân tách PR runner khỏi trusted release/signing.
3. Cấp secret nào cho mỗi trust domain?
4. Phân vùng cache và quyền read/write.
5. Chuyển artifact/source đã xác minh qua release như thế nào?
6. Kiểm chứng ký image theo final digest, không phải builder tag.
7. Cách xử lý khi phát hiện build cache poisoning/credential leak.

**Gợi ý:** Container build stage không phải sandbox đủ mạnh cho mọi source không tin cậy; cần xét host/kernel/runner isolation.

### Bài tập 9 — Node.js và native modules

Team có TypeScript app dùng `bcrypt` hoặc một native addon. Builder dùng Debian/glibc, runtime chuyển sang Alpine/musl; app crash vì shared libraries/ABI.

**Yêu cầu:** Giải thích vì sao tách stages không tự đảm bảo tương thích và cách lựa chọn runtime base. Soạn test import/native code path ở image final, có thêm test đúng architecture.

**Gợi ý:** Cùng Node.js major version chưa chắc đủ nếu libc/native extensions khác nhau.

### Bài tập 10 — SBOM và CVE của builder so với runtime

Cho các kết quả giả định:

| Thành phần | Builder scan | Final scan |
|---|---|---|
| Compiler/SDK packages | Có, một số CVE | Không có package tương ứng |
| Go modules link vào binary | Tool build biết | Scanner final không nhận đầy đủ |
| CA certificates | Có | Có ở `scratch` target |
| Kernel host | Ngoài scope image | Ngoài scope image |

**Yêu cầu:** Thiết kế bảng báo cáo không gộp mọi findings thành một con số; phân loại ảnh hưởng build integrity, runtime exploitability và host security. Nêu thêm nguồn SBOM/metadata cần thiết.

**Gợi ý:** Không gán mọi CVE builder thành CVE runtime image, cũng không bỏ qua builder compromise risk.

### Bài tập 11 — Kubernetes release review

Một Pod chạy digest từ final stage:

- Có `runAsNonRoot`.
- Không có `readOnlyRootFilesystem`.
- Dùng `hostNetwork: true` và mount rootful Docker socket.
- Image đã ký và không có shell.

**Yêu cầu:** Xếp rủi ro theo image, runtime, host và supply chain. Đề xuất policy sửa; nêu vì sao chữ ký và không có shell không bù được host socket.

### Bài tập 12 — Thiết kế gates và rollback

Hãy xây bảng:

| Gate | Input | Điều kiện PASS | Bằng chứng | Hành động khi FAIL |
|---|---|---|---|---|
| Test stage | Source commit | ... | ... | ... |
| Artifact ABI | Binary và target platform | ... | ... | ... |
| Secret scan | Context/layers/logs | ... | ... | ... |
| CVE/SBOM | Final digest | ... | ... | ... |
| Signature/provenance | Final digest | ... | ... | ... |
| Runtime security | Pod/OCI config | ... | ... | ... |
| Canary/SLO | Workload mới | ... | ... | ... |

Thiết kế thêm ngưỡng dừng rollout và phương án rollback về image digest đã được phê duyệt, cân nhắc trường hợp digest cũ có CVE cần mitigation.

### Bài tập 13 — Chẩn đoán stage bị bỏ qua

Một developer thấy build log của target `release` **không chứa** dòng `RUN go vet` nhưng release đã tạo. Đưa ra ít nhất ba giả thuyết:

- `go vet` nằm trong một stage không thuộc dependency graph.
- BuildKit tái sử dụng cache hợp lệ cho stage đó.
- CI thực ra đang build Dockerfile/target khác với người review.

Với từng giả thuyết, nêu một bằng chứng kiểm tra **không cần phá production**. Phân biệt “không thấy dòng chạy” với “test không có hiệu lực” — đây không phải điều đồng nghĩa tuyệt đối khi có caching.

### Bài tập 14 — Tối ưu có điều kiện thay vì tối ưu mù

Một công ty đặt chỉ tiêu “mọi image phải nhỏ hơn 10 MB”. Bạn được giao ứng dụng Java dùng PDF/font rendering, HTTPS và timezone. Hãy phản biện mục tiêu này:

1. Runtime nào thực sự cần?
2. Những file CA, fonts, locale, tzdata có thể cần?
3. Có thể dùng `jlink` hoặc distroless Java theo điều kiện nào?
4. Test chức năng nào phải chạy trên image final?
5. Chỉ số nào tốt hơn một ngưỡng MB duy nhất?

**Gợi ý:** Mục tiêu là **đúng chức năng, giảm bề mặt không cần và có thể vá kịp thời**, không ép image nhỏ đến mức loại dependency nghiệp vụ.

## 18. Checklist review Dockerfile và pipeline trước khi phát hành

### 18.1. Stage design

- [ ] Dockerfile có stage được đặt tên rõ ràng, không dựa vào index dễ lệch.
- [ ] Builder chứa compiler/SDK/test tools; runtime không chứa công cụ không cần.
- [ ] Final stage chỉ copy artifact/config/data được kiểm kê.
- [ ] Không dùng `COPY --from=build /` hoặc copy nguyên directory chứa secret/cache.
- [ ] Stage `tests` hoặc static analysis thực sự là dependency của release **hoặc** CI gate chạy riêng và fail-closed.
- [ ] `--target` được CI chỉ định đúng final stage; không push nhầm builder/test images.
- [ ] Final `ENTRYPOINT`/`CMD` sử dụng exec-form khi phù hợp, không yêu cầu shell nếu image không có shell.
- [ ] Test SIGTERM, graceful shutdown và PID 1 behavior.
- [ ] Runtime base hoặc `scratch` đáp ứng đúng ABI, dynamic loader, thư viện và data files.
- [ ] Đã xử lý CA, DNS, timezone, user database, temporary files theo **nhu cầu**.

### 18.2. Source, dependency và BuildKit

- [ ] Có source commit, dependency lock và checksum/integrity được quản lý.
- [ ] Các builder/runtime base đến từ nguồn phê duyệt và pin digest có thật.
- [ ] Có lịch nâng digest và rebuild khi có CVE, không pin mãi một bản cũ.
- [ ] Build context/`.dockerignore` không chứa secret và file thừa.
- [ ] Không truyền token qua `ARG`/`ENV` hoặc in vào logs.
- [ ] Dùng BuildKit secret mount/SSH forwarding đúng phạm vi khi build thực sự cần credential.
- [ ] Build script chạy với secret được review; không giả định mount tự ngăn script đánh cắp secret.
- [ ] Cache được phân quyền, retention và phân vùng theo trust tier.
- [ ] Không export intermediate cache có dữ liệu nhạy cảm ra public registry.
- [ ] CI runner xử lý PR/code chưa tin không có signing/production credential.
- [ ] Build tools/SDK/runner vẫn được vá và audit dù không có trong final image.

### 18.3. Artifact và runtime security

- [ ] Final image có `USER` không đặc quyền theo policy, kiểm chứng image config và runtime.
- [ ] Volume/file owner và mode cho phép app làm việc mà không cấp root.
- [ ] Container chạy với `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false` khi phù hợp.
- [ ] `seccompProfile: RuntimeDefault` và LSM được quản trị đúng theo node.
- [ ] Root filesystem read-only; các writable mounts giới hạn đúng đường và dung lượng.
- [ ] Không mount Docker/CRI socket host, host filesystem nhạy cảm hoặc dùng privileged mặc định.
- [ ] Resource limits cgroups/PIDs/storage được kiểm chứng, không chỉ khai báo.
- [ ] HTTP/health endpoint/probes không phụ thuộc shell/curl bị loại khỏi runtime image.
- [ ] App logs/metrics/traces hỗ trợ debug mà không cần sửa image production.
- [ ] NetworkPolicy, service auth, Secret/Workload Identity không bị multi-stage làm lu mờ.

### 18.4. Evidence về bảo mật chuỗi cung ứng

- [ ] Có SBOM của build dependencies và final artifact, biết rõ scanner coverage.
- [ ] Scanner nhận diện static binaries/language modules khi phù hợp.
- [ ] CVE được đánh giá theo version/advisory/distro backport/đường ảnh hưởng.
- [ ] Có chủ sở hữu và hạn xử lý cho mọi exception đáng kể.
- [ ] Không chứa secret trong final layers/config/history; logs/cache/attestation đã được review theo rủi ro.
- [ ] Final image digest được ký và có provenance theo chính sách.
- [ ] Deployment/admission xác minh đúng artifact và signer.
- [ ] Có continuous rescan khi CVE mới xuất hiện.
- [ ] Có inventory/patching độc lập cho host kernel, OCI/CRI runtime, CNI/CSI.

### 18.5. Vận hành và khôi phục

- [ ] Thử trên đúng platform/OS/arch, bao gồm native dependency code paths.
- [ ] Test inbound HTTP, outbound TLS/DNS, timezone và file permission theo nghiệp vụ.
- [ ] Có staging/canary, SLO, ngưỡng dừng và khả năng rollback theo digest.
- [ ] Debug target tách khỏi production, không publish nhầm.
- [ ] Có owner phê duyệt release, kết quả scan, SBOM, image digest, source commit và timestamp.
- [ ] Có runbook khi runtime image không có shell hoặc không thể cài package.
- [ ] Không sửa container chạy trực tiếp bằng package manager rồi bỏ qua Dockerfile/CI.

## 19. Những câu hỏi thường gặp

**1. Multi-stage build có làm Docker daemon chạy rootless không?**  
Không. Multi-stage là mô hình đóng gói image. Docker Engine rootless, Podman rootless, Kubernetes user namespaces và `runAsNonRoot` là những cơ chế khác cần cấu hình/kiểm chứng riêng.

**2. Builder có CVE thì có phải final image cũng có CVE đó?**  
Không tự động. Nếu package chỉ có ở builder và không được copy/link vào final artifact, nó có thể không nằm trong runtime filesystem. Nhưng CVE ở builder vẫn có thể ảnh hưởng **tính toàn vẹn build process**, vì vậy cần đánh giá theo đường khai thác và loại tài sản.

**3. Dùng `FROM scratch` có nghĩa không có CVE?**  
Không. Binary tĩnh có thể nhúng dependency vulnerable; host kernel và runtime có CVE riêng. Scanner ít findings có thể do thiếu package DB hoặc thiếu khả năng phân tích executable.

**4. `COPY --from=tests` chắc chắn chạy test mỗi lần?**  
Stage tests là dependency nên kết quả của stage phải được tạo hoặc dùng cache được builder xem là hợp lệ. Không bảo đảm test command thực thi lại mỗi lần build nếu cache hit. CI cần lưu test evidence, bảo vệ cache và khớp source/inputs với final digest.

**5. Có thể dùng `ARG TOKEN` rồi xóa `TOKEN` trong stage final không?**  
Không nên. Build args không phải kênh secret và có thể bị ghi vào metadata/logs/cache/provenance. Dùng secret mount/identity theo scope, kiểm soát code build và kiểm tra mọi nơi có thể rò rỉ.

**6. Stage cuối có `USER 65532` mà app không có file `/etc/passwd` thì sao?**  
Nhiều runtime Linux vẫn có thể khởi chạy theo numeric UID/GID. Nhưng app muốn tra tên user/home có thể cần user database tối thiểu. Đọc nhu cầu thực của ứng dụng và test.

**7. Vì sao `scratch` báo thiếu file trong khi Dockerfile đã copy executable?**  
Có thể là thiếu dynamic loader được ELF khai báo, sai path hoặc permissions. Kiểm tra `readelf`/image filesystem/target arch; không mặc định binary tĩnh.

**8. Alpine luôn an toàn hơn Debian vì nhỏ hơn?**  
Không. Phải xét musl/glibc compatibility, patch/update cadence, dependencies, attack surface, scanner coverage và workload. Một base nhỏ có thể thiếu native libraries hoặc làm debug khó mà không giảm rủi ro thực.

**9. Distroless có thay Kubernetes Pod Security Standards không?**  
Không. Distroless chủ yếu giới hạn nội dung runtime image; PSS/RBAC/seccomp/capabilities/network/volume policy giới hạn quyền khi chạy.

**10. Nếu app cần tệp `/tmp` thì có nên bỏ read-only rootfs?**  
Không nhất thiết. Cấp một `tmpfs`/`emptyDir`/volume đúng đường, ownership và limits phù hợp. Không mở writable toàn bộ image khi chỉ cần temp data nhỏ.

**11. Làm sao debug container không có `sh`?**  
Dùng logs, metrics, traces, runtime inspect, staging debug image hoặc Kubernetes ephemeral container được phê duyệt và có audit. Không cấp privileged/host access chỉ để tiện gõ shell.

**12. Vì sao final image và test stage cùng Dockerfile nhưng hai kết quả scan khác nhau?**  
Chúng là hai artifact khác nhau: test stage chứa SDK/dependencies phát triển, final stage có runtime base khác và file copy chọn lọc. Quản lý SBOM/findings theo **từng artifact và risk scope**.

**13. Pin digest rồi có cần rebuild khi source không đổi không?**  
Có. Security advisory có thể xuất hiện sau release. Nâng compiler/base/dependencies, rebuild, rescan, ký digest mới và rollout khi cần.

**14. Đã có image signature thì còn cần scan hay test không?**  
Có. Signature nói về tính xác thực nguồn ký/digest theo trust policy, không chứng minh code đúng hoặc không có CVE.

**15. Nên tối ưu image size đến mức nào?**  
Đến mức loại các thành phần **không cần**, nhưng không phá ABI, TLS trust, timezone, observability, data access hoặc patch lifecycle. Đo thêm pull time, cold start, memory, SLO và phản ứng với CVE, không chỉ MB.

## 20. Tài liệu tham khảo

- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `FROM ... AS`, `COPY --from`, `--target` và cách chia nhiều stages.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `WORKDIR`, `ARG`, `ENV`, `USER`, `COPY`, `CMD`, `ENTRYPOINT` và syntax.
- [Docker — BuildKit overview](https://docs.docker.com/build/buildkit/): dependency graph, build caching và khác biệt giữa BuildKit với legacy builder.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts và lý do không dùng build arguments cho credential.
- [Docker — Cache optimization](https://docs.docker.com/build/cache/optimize/): cache mounts, instruction order và cache reuse.
- [Docker — Cache backends](https://docs.docker.com/build/cache/backends/): cache exporters và cách kiểm soát phạm vi/nguồn chia sẻ.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): nguồn base, build context, pinning và image rebuild.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): cross-platform builder và target architectures.
- [Docker — Dockerfile Build Checks](https://docs.docker.com/reference/build-checks/): một số static checks dành cho Dockerfile/build.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): image config, layers, manifests/index và digests.
- [GoogleContainerTools — Distroless](https://github.com/GoogleContainerTools/distroless): các runtime-only variants, nonroot và debug images.
- [Go — cgo documentation](https://pkg.go.dev/cmd/cgo): liên kết Go với C và giới hạn khi cross-build/static.
- [Go — testing package](https://pkg.go.dev/testing): unit tests và thông tin framework Go.
- [Node.js — Docker Official Image](https://github.com/nodejs/docker-node): các biến thể image Node và hệ sinh thái runtime.
- [npm — npm ci](https://docs.npmjs.com/cli/commands/npm-ci): tính chất cài dependency từ lockfile cho CI.
- [Python — venv](https://docs.python.org/3/library/venv.html): virtual environments và cấu trúc đường dẫn.
- [SPDX — Specifications](https://spdx.dev/specifications/): SBOM data format.
- [CycloneDX — Standard](https://cyclonedx.org/): SBOM và dữ liệu liên quan supply chain.
- [Sigstore — Documentation](https://docs.sigstore.dev/): signing, verification và artifact identity.
- [SLSA — Framework](https://slsa.dev/): provenance và mức bảo vệ chuỗi cung ứng.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, read-only filesystem và seccomp.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các yêu cầu Baseline/Restricted.
- [Kubernetes — Configure Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): HTTP liveness/readiness/startup probes.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): rủi ro và kiểm soát cho image, registry, runtime và host.

Các tài liệu trên là **nguồn tham khảo để kiểm chứng theo phiên bản và nền tảng cụ thể**. Khi áp dụng thực tế, cần đối chiếu Docker/BuildKit frontend, kernel, distro, ngôn ngữ, runtime, Kubernetes và chính sách của tổ chức; không dùng một ví dụ tag trong bài như cam kết đang là bản mới nhất.

## Tổng kết

**Multi-stage build tách môi trường biên dịch và thực thi bằng ranh giới rõ giữa những stages tạo artifact và final runtime image.** Để tạo một release tốt, không chỉ cần có nhiều `FROM`: phải chọn đúng artifact với `COPY --from`, bảo đảm tests thực sự là gate, kiểm soát build secrets/cache, dùng base digest được phê duyệt, giữ runtime tối thiểu và đúng dependency, chạy ứng dụng ít quyền, có SBOM/scan/provenance/signature và kiểm thử chức năng trên chính image sẽ triển khai.

**Builder và runtime là hai phạm vi bảo mật khác nhau nhưng liên quan chặt chẽ.** Compiler bị compromise vẫn có thể tạo artifact độc hại dù final image không chứa compiler; runtime image nhỏ vẫn có thể chứa logic bug, embedded CVE hoặc được deploy với host socket/privileged quyền quá rộng. Vì vậy, thiết kế multi-stage phải đi cùng **CI runner isolation, secret management, Kubernetes policies, host patching, giám sát và ứng phó sự cố**.

Kết quả mong muốn của DevSecOps không phải image nhỏ nhất hay Dockerfile ngắn nhất, mà là **một chuỗi từ source tới runtime có thể giải thích, tái lập ở mức cần thiết, kiểm chứng được, vá được và khôi phục an toàn khi có lỗi**.







