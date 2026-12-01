# Chỉ đưa thư viện và tệp cần thiết vào image cuối

Khi đóng gói ứng dụng với Docker, một image dùng để **biên dịch** thường cần compiler, package manager, header, công cụ kiểm thử và nhiều tệp nguồn. Nhưng container chạy ở môi trường triển khai chỉ cần **chương trình đã build cùng các thư viện, chứng chỉ và cấu hình phục vụ thực thi**. Nếu bê nguyên môi trường build vào production, image có thể lớn hơn mức cần thiết, tải lên/tải xuống lâu hơn và mở rộng bề mặt tấn công.

**Multi-stage build (build đa giai đoạn)** giải quyết vấn đề bằng cách dùng nhiều câu lệnh `FROM` trong một Dockerfile, rồi **chọn lọc những artifact cần dùng** từ stage build sang stage runtime với `COPY --from`. Nguyên tắc trọng tâm của bài này là: *image cuối phải chỉ chứa đúng các thành phần cần để ứng dụng chạy an toàn, không phải toàn bộ những gì đã tham gia tạo ra ứng dụng*.

Đây là một kỹ năng của chương **Build đa giai đoạn** trong module Docker: kết hợp hiểu biết về Docker Engine, image/layer, Dockerfile, BuildKit, Buildx, volume, network, Compose và bảo mật chuỗi cung ứng để tạo image nhỏ, dễ kiểm chứng và vận hành được.

Sau bài này, bạn có thể:

- Giải thích ranh giới giữa **build stage**, **test stage** và **runtime stage**.
- Phân biệt những file cần cho quá trình build với những file bắt buộc tại runtime.
- Viết `FROM ... AS ...`, `COPY --from=...`, `--target` và các ví dụ cho ứng dụng Go/Node.js.
- Kiểm chứng image `scratch` nhỏ vẫn có đủ binary và chứng chỉ CA khi cần.
- Tránh lỗi thiếu shared library, CA certificate, timezone, quyền thư mục hoặc binary không đúng kiến trúc.
- Tối ưu cache BuildKit mà không mang build cache, secret, test artifact và công cụ build vào image cuối.
- Phân biệt việc **không đưa file vào runtime image** với việc **bảo vệ dữ liệu nhạy cảm trong toàn bộ pipeline build**.

## 1. Multi-stage build thay đổi điều gì?

Một Dockerfile truyền thống có thể cài công cụ build, copy source, biên dịch và chạy ứng dụng **trong cùng một stage**. Dù sau đó dùng `RUN rm` xóa compiler hoặc file tạm, những dữ liệu đã tồn tại trong layer trước vẫn có thể góp phần vào kích thước và nội dung image.

Trong Dockerfile multi-stage, mỗi `FROM` bắt đầu một stage. Stage cuối có thể dựa trên một base image **hoàn toàn khác** với stage biên dịch:

~~~dockerfile
FROM golang:1.24-alpine AS build
# Biên dịch, kiểm thử trong stage này.

FROM scratch AS runtime
# Chỉ copy binary và những file thật sự cần.
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Sơ đồ luồng:

~~~mermaid
flowchart LR
    A["Source + build context"] --> B["Stage build: compiler, dependencies"]
    B --> C["Artifact đã biên dịch"]
    B --> D["Stage test: kiểm thử"]
    C --> E["Stage runtime: chỉ COPY artifact"]
    F["CA cert, runtime libs nếu cần"] --> E
    E --> G["Image cuối đưa lên registry"]
~~~

**Điểm mấu chốt:** khi build image cuối, Docker/BuildKit chỉ cần giữ các thành phần liên quan tới **stage được chọn** trong artifact xuất ra. Những layer của stage builder không được mặc định đưa vào manifest/layer của image runtime chỉ vì chúng từng được dùng để biên dịch. Tuy nhiên, dữ liệu trung gian vẫn có thể còn trong **builder cache**, log, artifact cache được export hoặc các bản build được xuất riêng. Multi-stage **không** phải cơ chế bảo vệ secret đã bị đưa vào builder.

### 1.1. Từ stage này sang stage khác bằng COPY --from

Cú pháp:

~~~dockerfile
COPY --from=<tên-stage> <đường-dẫn-nguồn> <đường-dẫn-đích>
~~~

Ví dụ:

~~~dockerfile
FROM alpine:3.21 AS producer
RUN mkdir -p /out && printf 'hello\n' > /out/message.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=producer /out/message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
~~~

Ở stage runtime, chỉ tệp `message.txt` được copy từ stage `producer`; không phải toàn bộ filesystem của producer. Dạng `COPY --from=producer` dễ đọc hơn dạng dùng chỉ số stage (ví dụ `--from=0`), bởi đổi thứ tự các stage không làm tên tham chiếu thay đổi.

**Lưu ý:** `COPY --from` cũng có thể lấy dữ liệu từ một image được chỉ định, không chỉ stage trong Dockerfile. Nếu gõ sai tên stage, builder có thể thử diễn giải tên đó như một nguồn image tùy ngữ cảnh. Nên đặt tên stage rõ ràng và đọc kỹ log khi xuất hiện yêu cầu pull một image ngoài dự kiến.

### 1.2. Multi-stage không có nghĩa càng ít file càng tốt bằng mọi giá

Image runtime nhỏ nhưng **thiếu thư viện thực thi, chứng chỉ CA hoặc file cấu hình hợp lệ** sẽ không khởi động được hoặc gây lỗi khi kết nối dịch vụ. Mục tiêu là **tối thiểu nhưng đầy đủ**, thay vì xóa mọi thành phần có thể nhìn thấy.

| Nhóm thành phần | Có cần ở runtime? | Cách quyết định |
| --- | --- | --- |
| Compiler, header, build tool, unit-test framework | Thường **không** | Giữ ở build/test stage |
| Source code dùng để build binary | Không cần nếu runtime chỉ chạy binary | Không copy sang runtime, trừ nhu cầu thực tế |
| Binary/JAR/static assets đã build | **Có** | Copy đúng phiên bản và đường dẫn |
| Runtime library hoặc interpreter | **Có**, nếu artifact phụ thuộc | Chọn runtime base tương thích, kiểm tra dependency |
| CA certificate bundle | **Có thể cần** | Nếu client cần xác thực TLS tới hệ thống ngoài |
| Timezone database/locales | Tùy ứng dụng | Chỉ bổ sung khi có chức năng sử dụng |
| File cấu hình không chứa secret | Tùy | Copy chọn lọc hoặc cấp qua runtime config |
| Secret/token/SSH private key của build | **Không** | Dùng BuildKit secret/SSH mount, không copy |
| Thư mục cache của package manager | Thường **không** | Dùng BuildKit cache mount, tránh copy vào runtime |
| Test fixture, coverage, benchmark output | Thường **không** | Chỉ phục vụ kiểm thử trong stage riêng |
| Log và dữ liệu sinh khi ứng dụng chạy | Không bake sẵn như dữ liệu bền | Ghi stdout/stderr, volume hoặc hệ thống lưu trữ phù hợp |

## 2. Bài thực hành Go: từ source đến image scratch

Ví dụ này dùng một HTTP server Go chỉ sử dụng thư viện chuẩn. Build stage có Go compiler; runtime stage dùng **`scratch`**, không có shell, package manager hay interpreter. Để hỗ trợ ứng dụng cần gọi HTTPS ra ngoài trong tương lai, image cuối chỉ nhận thêm **CA certificate bundle**, không mang toàn bộ môi trường Alpine vào runtime.

Yêu cầu: Docker Engine/Buildx hoạt động và có mạng để pull image nền lần đầu. Thư mục:

~~~text
multistage-go-lab/
├── Dockerfile
├── go.mod
├── main.go
├── main_test.go
└── .dockerignore
~~~

### 2.1. Mã nguồn ứng dụng

`go.mod`:

~~~go
module example.com/multistage-go-lab

go 1.24
~~~

`main.go`:

~~~go
package main

import (
    "context"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func newHandler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        fmt.Fprintln(w, "ok")
    })
    return mux
}

func main() {
    server := &http.Server{
        Addr:              ":8080",
        Handler:           newHandler(),
        ReadHeaderTimeout: 5 * time.Second,
    }
    stop, cancelSignals := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer cancelSignals()

    shutdownDone := make(chan struct{})
    go func() {
        defer close(shutdownDone)
        <-stop.Done()
        ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("Graceful shutdown error: %v", err)
            _ = server.Close()
        }
    }()

    log.Println("Listening on :8080")
    err := server.ListenAndServe()
    if err != nil && !errors.Is(err, http.ErrServerClosed) {
        log.Printf("HTTP server failed: %v", err)
        os.Exit(1)
    }
    if errors.Is(err, http.ErrServerClosed) {
        // ListenAndServe trả về trước khi mọi request đã drain xong.
        <-shutdownDone
    }
    log.Println("Server stopped")
}
~~~

`main_test.go`:

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    recorder := httptest.NewRecorder()
    newHandler().ServeHTTP(recorder, req)

    if recorder.Code != http.StatusOK {
        t.Fatalf("status=%d, want=%d", recorder.Code, http.StatusOK)
    }
    if !strings.Contains(recorder.Body.String(), "ok") {
        t.Fatalf("body=%q, want ok", recorder.Body.String())
    }
}
~~~

Ứng dụng lắng nghe ở cổng 8080 và có endpoint `/healthz` để thử bằng HTTP từ host. Nó xử lý SIGTERM/SIGINT để dừng mềm; điều này quan trọng khi triển khai và thay container. Ví dụ không đọc/ghi file ở runtime nên thích hợp chạy bằng UID không đặc quyền với filesystem tối giản.

### 2.2. Dockerfile có build, test, certs và runtime

~~~dockerfile
# syntax=docker/dockerfile:1

# Stage 1: chứa compiler và source.
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY main.go main_test.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server .

# Stage 2: kiểm thử. Runtime phụ thuộc stage này để test được thực thi.
FROM build AS test
RUN --mount=type=cache,target=/root/.cache/go-build \
    go test ./...

# Stage 3: tạo nguồn CA certificates cho runtime.
FROM alpine:3.21 AS certs
RUN apk add --no-cache ca-certificates

# Stage 4: image cuối không có shell hay package manager.
FROM scratch AS runtime
COPY --from=test /out/server /server
COPY --from=certs /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

**Đọc theo luồng dữ liệu:**

1. `build` có Go compiler, source, tệp test; biến `CGO_ENABLED=0` yêu cầu Go build binary không phụ thuộc cgo trong ví dụ này. `-trimpath` và `-ldflags="-s -w"` giúp loại bỏ một phần metadata/symbol không cần cho runtime, đánh đổi thông tin debug.
2. `test` bắt đầu từ stage `build`, chạy `go test ./...`. Vì runtime `COPY --from=test`, stage test là **dependency của kết quả runtime**, nên BuildKit phải hoàn tất test trước khi tạo image cuối.
3. `certs` cài gói `ca-certificates` để lấy file tin cậy phục vụ kết nối TLS ngoài. Runtime chỉ copy file CA bundle, **không copy package manager** hoặc toàn bộ stage Alpine.
4. `runtime` bắt đầu từ `scratch`, chỉ có binary và CA bundle vừa copy cộng metadata OCI/Docker. Nó không có `/bin/sh`, `ls`, `curl`, package database hoặc source Go.
5. `USER 10001:10001` đặt người dùng không đặc quyền. Vì ứng dụng lắng nghe cổng 8080 và không cần ghi file, không phải cấp owner cho một thư mục dữ liệu ở ví dụ này.

Lưu ý: `scratch` là **image nền rỗng**, không phải một Linux distribution hoàn chỉnh. Kernel vẫn là kernel host/backend Linux của Docker Engine. Binary được build ở ví dụ phải phù hợp kiến trúc và không phụ thuộc thư viện động vắng mặt trong runtime.

Tạo `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
coverage
tmp
bin
dist
*.log
~~~

Không bỏ qua `main_test.go` trong bài này vì stage `test` cần nó. Với dự án khác, thiết kế danh sách ignore theo nguồn phải tham gia build và test. `.dockerignore` ngăn chuyển file thừa trong **build context**, nhưng không đảm bảo một stage không thể tải dữ liệu nhạy cảm từ nguồn khác.

### 2.3. Build, chạy và xác minh

Đứng trong thư mục vừa tạo:

~~~bash
docker buildx version
docker buildx build --target runtime --progress=plain --load -t multistage-go:1 .
docker image inspect --format '{{.Config.User}}' multistage-go:1
docker image inspect --format '{{.Size}}' multistage-go:1
docker history multistage-go:1
~~~

`--target runtime` nói rõ stage cần xuất. `--load` nạp kết quả single-platform vào local Docker image store để `docker run` sử dụng; với một số driver/thiết lập, lệnh build thông thường cũng tự nạp. `--progress=plain` giúp quan sát thứ tự build và test. Nếu test lỗi, build image runtime phải thất bại.

Chạy:

~~~bash
docker run -d --name multistage-go -p 127.0.0.1:8088:8080 multistage-go:1
docker ps --filter name=multistage-go
docker logs --tail 30 multistage-go
~~~

Mở `http://127.0.0.1:8088/healthz` trong trình duyệt trên host hoặc gọi:

~~~bash
curl http://127.0.0.1:8088/healthz
~~~

Kết quả kỳ vọng:

~~~text
ok
~~~

Windows PowerShell 5.1 có thể dùng `curl` làm alias, nên dùng `curl.exe` nếu muốn cú pháp curl. Cổng host `8088` chỉ lắng nghe trên loopback và chuyển tiếp đến cổng `8080` của container.

Dừng và xem log:

~~~bash
docker stop multistage-go
docker logs --tail 30 multistage-go
docker rm multistage-go
~~~

Bạn có thể thấy log thông báo nhận tín hiệu và đóng HTTP server. Container không giữ dữ liệu bền; nếu ứng dụng cần lưu dữ liệu lâu dài, bổ sung volume/mạng/tài nguyên phù hợp theo môi trường chạy.

### 2.4. Vì sao không thể docker exec sh vào scratch?

Lệnh sau **dự kiến thất bại** khi container đang chạy:

~~~bash
docker exec -it multistage-go sh
~~~

Lý do: image scratch không có executable `sh`. Đây không phải Docker Engine bị lỗi. Nếu cần chẩn đoán production, ưu tiên log, metric, HTTP health endpoint, metadata `docker inspect` hoặc công cụ debug được tổ chức cho phép. Không thêm shell và package manager vào runtime chỉ để thuận tiện nếu các cơ chế quan sát khác đã đáp ứng yêu cầu.

Trong bài, nếu muốn thử `exec`, hãy thực hiện **trước** khi gọi `docker stop` và `docker rm`. Sau khi container đã dừng, `exec` sẽ báo lỗi vì không còn PID 1 đang chạy.

## 3. Một cách khác: runtime image có hệ điều hành tối thiểu

Không phải mọi ứng dụng đều có thể chạy trên `scratch`. Java cần JVM; Node.js cần Node runtime; Python cần interpreter và module; ứng dụng C/C++ hoặc Go dùng cgo có thể cần libc và các shared library. Khi đó chọn runtime base được duy trì và tương thích thay vì cố ép `scratch`.

| Loại ứng dụng | Build stage | Runtime stage thường phù hợp | Điều phải xác minh |
| --- | --- | --- | --- |
| Go thuần, `CGO_ENABLED=0` | Image có Go toolchain | `scratch` hoặc distroless/static | Kiến trúc, CA cert, timezone, tài nguyên ghi |
| Go dùng cgo, C/C++ | Compiler, linker, headers | Base có đúng libc và shared libraries | musl/glibc, loader, soname, architecture |
| Java/Kotlin | JDK, Maven/Gradle | JRE hoặc runtime image Java tương thích | Phiên bản Java, trust store, font/TZ nếu dùng |
| Node.js/TypeScript | Node + dev dependencies + transpiler | Node runtime với production dependencies | Native modules, Node ABI, Alpine musl vs Debian glibc |
| Python | Python + compiler/wheel build tools | Python runtime + production dependencies | CPython/ABI, platform wheel, thư viện hệ thống |
| React/Vue static frontend | Node + bundler | Nginx/Caddy/static server | Built assets, route fallback, server config |
| .NET | SDK | ASP.NET runtime hoặc runtime-deps theo kiểu publish | Framework dependency, globalization, certificate |

Thư viện cần giữ **không đồng nghĩa** copy mọi thư viện trong builder. Hãy xác định dependency runtime của artifact, dùng runtime base tương thích và kiểm thử container bằng chức năng thật.

### 3.1. Dynamic linking: lỗi file tồn tại mà không thực thi được

Một lỗi khó hiểu: binary nằm đúng đường dẫn trong image scratch nhưng Docker báo tương tự `no such file or directory` khi khởi động. Nguyên nhân có thể là **dynamic loader** hoặc một shared library được binary tham chiếu không tồn tại, không phải vì file binary vắng mặt.

Ví dụ một chương trình biên dịch với glibc có thể cần loader và library tương ứng. Chép riêng file executable vào Alpine/musl hoặc scratch có thể không chạy dù kiến trúc CPU đúng.

Khi xác minh:

- Dùng `file`, `ldd` hoặc `readelf` trong **môi trường build/debug có công cụ**, nếu loại binary và công cụ hỗ trợ.
- Đối chiếu libc (glibc/musl), phiên bản thư viện, architecture và đường dẫn loader.
- Không chỉ copy thủ công một vài file `*.so` rồi xem là đã đủ; cần kiểm tra closure của runtime dependencies và khả năng vá bảo mật.
- Với Go ví dụ trên, `CGO_ENABLED=0` giúp tạo binary không cần libc đối với các package đang dùng; không áp dụng máy móc cho mọi project Go phụ thuộc cgo.

### 3.2. Chứng chỉ CA, timezone và dữ liệu hệ thống

Ngay cả binary không phụ thuộc shared library vẫn có thể cần **dữ liệu**:

| Dữ liệu | Khi nào cần? | Dấu hiệu nếu thiếu |
| --- | --- | --- |
| CA bundle | Outbound HTTPS/TLS verification | Lỗi xác thực certificate |
| Zoneinfo/tzdata | Ứng dụng dùng múi giờ theo tên như `Asia/Ho_Chi_Minh` | Không nạp được location/timezone tùy runtime |
| Locale/ICU | Sort/format/ngôn ngữ theo locale | Sai format hoặc thiếu dữ liệu globalization |
| `/etc/passwd`, `/etc/group` | Tool cần tra username/group | `whoami` hoặc lookup user lỗi dù UID vẫn hợp lệ |
| `/tmp` hoặc home writable | Tạo tệp tạm, cache, socket | `Permission denied` hoặc không tồn tại đường dẫn |
| Font/media libraries | PDF, ảnh, xử lý văn bản | Thiếu font, lỗi render hoặc load library |

Chỉ copy những tệp có nhu cầu được chứng minh; đồng thời đừng quên kiểm tra license, nguồn, cập nhật bảo mật và chính sách phân phối của runtime data.

Ví dụ Go `scratch` chạy `USER 10001:10001` không có `/etc/passwd` nhưng vẫn chạy được vì kernel dùng UID số. Nếu mã cần `os/user` để tra tên, nên thêm dữ liệu tài khoản phù hợp hoặc dùng base có sẵn thay vì giả định ứng dụng nào cũng không cần.

## 4. Multi-stage cho Node.js: phân biệt dependency build và dependency runtime

Một ví dụ phổ biến khác là TypeScript hoặc ứng dụng có bundler. Stage build cần `devDependencies`, còn runtime thường chỉ cần compiled JavaScript và `dependencies` dùng lúc chạy.

Dockerfile minh họa cho **dự án có `package.json`, `package-lock.json`, script `build` và output `dist/`**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY src/ ./src/
COPY tsconfig.json ./
RUN npm run build

FROM node:24-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
~~~

Ý nghĩa:

- Stage `build` cài cả dev dependencies để compiler/transpiler có thể tạo `dist/`.
- Stage `runtime` cài **production dependencies** theo lockfile; không copy thư mục `node_modules` có dev dependencies từ builder.
- Chỉ `COPY --from=build /app/dist ./dist` mang artifact đã build vào image cuối.
- `USER node` đặt danh tính không phải root nếu runtime không cần ghi ngoài các đường dẫn được phép.
- `RUN --mount=type=cache` là **cache tải package của builder**, không tự commit nội dung mount vào image.

Đây là **mẫu cần điều chỉnh** theo project, không phải Dockerfile tự chạy nếu thiếu source, script `build` và output thực. Với native modules, cùng tag Node nhưng khác kiến trúc hoặc libc vẫn có thể gây lỗi. Nếu runtime chạy dưới non-root và cần ghi file trong `/app`, phải chuẩn bị owner/mount phù hợp.

**Không nhầm `devDependencies` với “tất cả package không cần khi chạy”.** Một dependency được khai báo sai nhóm có thể khiến runtime báo `Cannot find module`. Cần kiểm thử image cuối (không chỉ builder) để xác minh dependency closure thực tế.

### 4.1. Vì sao không chỉ RUN rm -rf node_modules rồi cài lại?

Nếu builder đã ghi cả bộ dependency vào một image layer, bước `RUN rm -rf node_modules` sau đó chỉ **ẩn** dữ liệu ở merged filesystem. Layer cũ vẫn có thể được giữ và làm tăng kích thước image.

Trong multi-stage, runtime stage bắt đầu từ base mới và chỉ copy output cần thiết; build-time dependencies của stage builder **không tự đi vào layer của image cuối**. Đây là lợi thế thực chất so với mô hình cài/xóa cùng một stage ở nhiều layer.

## 5. Chọn stage bằng --target để kiểm thử và debug

Docker cho phép chỉ định stage cần xuất:

~~~bash
docker buildx build --target build --load -t multistage-go:builder .
docker buildx build --target test --progress=plain --load -t multistage-go:test .
docker buildx build --target runtime --progress=plain --load -t multistage-go:runtime .
~~~

Những lệnh trên áp dụng cho Dockerfile Go của phần 2 và builder có hỗ trợ xuất image dạng local. Image `builder`/`test` chỉ dành cho phát triển hoặc CI kiểm tra, không phải image cần triển khai production. Runtime là stage đã loại compiler/source.

Không nhất thiết phải **push** mọi stage lên registry. Chỉ xuất image builder/test khi có mục đích được phê duyệt, vì chúng có thể chứa source, công cụ nội bộ, intermediate artifacts và metadata build.

### 5.1. Tránh test không nằm trong dependency graph

Xem ví dụ:

~~~dockerfile
FROM golang:1.24-alpine AS build
# Build binary...

FROM build AS test
# RUN go test ./...

FROM scratch AS runtime
COPY --from=build /out/server /server
~~~

Nếu runtime chỉ copy từ `build` và không tham chiếu `test`, BuildKit có thể **không thực thi stage test** khi chỉ build target runtime. Điều này không phải bug; build chỉ cần các stage mà target phụ thuộc.

Có hai cách kiểm soát:

1. Pipeline chạy `docker buildx build --target test ...` và **chỉ** build/push runtime sau khi test pass.
2. Thiết kế runtime phụ thuộc vào kết quả stage test (như ví dụ phần 2 dùng `COPY --from=test`) nếu muốn gắn điều kiện kiểm thử trực tiếp trong Dockerfile.

Khi CI có nhiều loại test (unit, integration, security), thường nên tách rõ các bước và kết quả thay vì cố nhét mọi phép kiểm tra vào một dòng Dockerfile.

## 6. Cache BuildKit và lý do copy chọn lọc giúp nhanh hơn

Stage builder có nhiều đầu vào: Dockerfile, dependency manifest, source, build args và các artifact tải về. Khi thay source code, ta muốn **không phải tải/cài lại mọi dependency** nếu lockfile không đổi.

Mẫu thường gặp:

~~~dockerfile
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/server .
~~~

Đây là mẫu cho **dự án có cả `go.mod` và `go.sum`**; bài Go nhỏ ở phần 2 không có `go.sum` nên không dùng nguyên khối này. Ý tưởng là copy manifest trước để layer tải dependency có cơ hội tái sử dụng; source thay đổi thường chỉ làm invalidated bước sau.

Với BuildKit, dùng cache mount có thể giữ dữ liệu tải/biên dịch:

~~~dockerfile
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/server .
~~~

**Phân biệt:** BuildKit layer cache có thể **bỏ qua** một bước hợp lệ; cache mount giúp khi bước phải chạy lại thì công cụ vẫn dùng dữ liệu cache. Nội dung mount không tự commit vào image cuối; nhưng binary được đặt ở `/out/server` bên ngoài mount có thể được `COPY --from` sang runtime.

### 6.1. .dockerignore và COPY chọn lọc

`COPY . .` từ build context có thể vô tình đưa `node_modules`, log, test fixture, coverage, `dist` cũ hoặc file nhạy cảm vào builder. Ngay cả khi final image không copy toàn bộ builder, gửi file không cần thiết vào context vẫn có thể tăng thời gian build và rủi ro.

Nên phối hợp:

- `.dockerignore` để loại file không được phép gửi vào context.
- `COPY` chọn lọc để stage chỉ nhận những tệp cần thiết.
- `COPY --from` chọn lọc để image runtime nhận đúng artifact cần chạy.
- Quản lý secret bằng `RUN --mount=type=secret` hoặc SSH mount thay cho `COPY` và `ARG` chứa credential.
- Pin/test dependency phù hợp, cập nhật base image và kiểm tra image digest khi phát hành.

## 7. Build đa nền tảng và tránh copy binary sai kiến trúc

Multi-stage không tự bảo đảm binary được tạo cho đúng CPU architecture. Khi build cho `linux/amd64` và `linux/arm64`, cần chú ý **platform của stage build** và các tham số cross-compilation.

Một cách Buildx phổ biến với Go:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY go.mod ./
COPY main.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

BuildKit tự cung cấp các ARG platform tích hợp trong ngữ cảnh build; sau khi khai báo `ARG TARGETOS` và `ARG TARGETARCH` trong stage, shell command có thể sử dụng chúng. `FROM --platform=$BUILDPLATFORM` chạy Go toolchain trên nền tảng của builder, còn `GOOS/GOARCH` chọn target binary. Mẫu này phù hợp với ứng dụng Go không cần cgo; những ngôn ngữ/native libraries khác có thể cần cross-toolchain hoặc build trên đúng kiến trúc.

Với registry/builder có hỗ trợ và được cấp quyền, có thể phát hành manifest đa nền tảng:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --push -t registry.example.com/team/app:1 .
~~~

Đây là **lệnh minh họa**; cần thay repository, credentials và bảo đảm pipeline đúng chính sách. `--push` đưa kết quả lên registry. `--load` thường dùng để nạp một platform vào local Docker image store, không nên mặc định kết quả đa nền tảng sẽ được nạp được ở mọi cấu hình image store.

**Điều cần nhớ:** unit test chạy trên architecture của builder **không tự chứng minh** rằng binary cross-compiled hoạt động trên target architecture. Cần chạy integration/smoke test trên nền tảng mục tiêu hoặc môi trường emulation/runner được kiểm soát.

## 8. Quyền file, cấu hình và dữ liệu bền ở runtime

Image nhỏ không được đánh đổi khả năng vận hành an toàn. Với `USER 10001:10001`, cần xác minh:

1. Binary và thư viện runtime có **quyền đọc/thực thi** cho user đó.
2. Thư mục làm việc và file cấu hình cần đọc có quyền tương ứng.
3. Nếu có thư mục ghi, hãy tạo/cấp quyền trước, hoặc mount volume/bind với ownership thích hợp.
4. File log ưu tiên ghi STDOUT/STDERR để Docker logging thu thập; không bắt buộc copy thư mục log vào image.
5. Kết nối mạng/dịch vụ qua cổng và DNS tương thích với ứng dụng; `EXPOSE` chỉ mô tả cổng, `docker run -p` hoặc Compose `ports` mới publish cổng host.

Một ví dụ về runtime có đường dẫn ghi tạm:

~~~dockerfile
FROM alpine:3.21 AS runtime
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app
COPY --from=build /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Đây là **mẫu thay thế** cho ứng dụng cần thư mục ghi, không phải stage bổ sung vào Dockerfile scratch phía trên. Hãy chọn base runtime và owner theo dependency thực tế. Với image scratch, không có `mkdir` hoặc `chown` để chạy ở runtime; thư mục cần ghi phải được chuẩn bị phù hợp khi build hoặc cấp từ mount, và quyền số phải khớp.

**Bind mount/volume có thể che đường dẫn trong image:** `COPY --chown` hay `RUN chown` trong stage runtime **không tự sửa quyền của nguồn mount** trên host hoặc volume đã có dữ liệu. Nếu đổi UID của ứng dụng sau khi triển khai, cần kiểm tra dữ liệu và migration quyền có kế hoạch.

## 9. Bảo mật chuỗi cung ứng: multi-stage không xóa lịch sử phát tán

Giả sử stage build đã thực hiện:

~~~dockerfile
# KHÔNG AN TOÀN: chỉ minh họa, không dùng với secret thật.
FROM alpine:3.21 AS build
COPY .env /src/.env
RUN rm /src/.env

FROM alpine:3.21 AS runtime
CMD ["sh"]
~~~

Runtime image không copy `/src/.env` từ builder. Điều đó **không bảo đảm** secret chưa bao giờ tồn tại trong builder cache, log, build context, provenance hoặc bản image của stage build từng được xuất. Nếu builder bị chia sẻ hoặc cache export ra registry, phạm vi rò rỉ vẫn cần được đánh giá.

Các thực hành cần kết hợp:

- Không đặt secret trong source/build context; dùng `.dockerignore` và kiểm soát repository.
- Dùng BuildKit secret mount hoặc SSH mount để cấp credential cho đúng bước cần thiết.
- Không truyền secret qua Dockerfile `ARG`/`ENV` hoặc in ra build log.
- Không xuất stage builder/test ra registry công khai nếu chúng chứa source/artifact nội bộ.
- Kiểm tra image runtime bằng scan, SBOM/provenance phù hợp, pin digest và chính sách truy cập registry.
- Khi đã lỡ đưa credential vào layer/cache/artifact được phát tán, **thu hồi/xoay vòng credential**, xác định phạm vi, sửa nguồn build và phát hành artifact sạch; xóa một tag hoặc chạy `docker rmi` không đủ để thu hồi mọi bản sao.

Multi-stage có thể **giảm bề mặt tấn công của runtime image** vì không mang compiler, toolchain và nhiều file không cần. Nhưng lỗ hổng vẫn có thể nằm trong binary đã build, runtime base, thư viện được copy hoặc cấu hình vận hành. Image nhỏ chưa chắc không có CVE; image trống shell cũng không tự bảo đảm ứng dụng an toàn.

### 9.1. Đừng giả định --target test luôn được thực thi

Ở phần 2, runtime `COPY --from=test` để ràng buộc kiểm thử trong dependency graph. Nếu bỏ phụ thuộc đó, pipeline nên chạy test như một bước bắt buộc và kiểm tra exit code trước khi build/push image runtime. Một image chạy được không chứng minh mọi test đã được chạy.

### 9.2. Quan sát image có bằng chứng

~~~bash
docker history multistage-go:1
docker image inspect --format '{{.Config.User}}' multistage-go:1
docker image inspect --format '{{.Size}}' multistage-go:1
docker image inspect --format '{{json .Config.Entrypoint}}' multistage-go:1
docker system df
~~~

`docker history` của image runtime không tự liệt kê đầy đủ mọi thao tác của các stage builder mà nó không kế thừa. Dù thế, image runtime vẫn cần được kiểm tra file thực tế, dependency, manifest, lỗ hổng và hành vi vận hành. Kiểm tra metadata image cũng không chứng minh mọi secrets đã không lọt vào cache/trung gian.

## 10. Cách xác định chính xác file và thư viện cần copy

Để tránh copy quá nhiều hoặc thiếu dữ liệu, có thể theo một quy trình cụ thể:

~~~mermaid
flowchart TD
    A["Xác định cách khởi động ứng dụng"] --> B["Liệt kê binary/interpreter và runtime deps"]
    B --> C["Kiểm tra dynamic libraries và data files"]
    C --> D["Xác định config, CA/TZ, assets, runtime writable paths"]
    D --> E["Thiết kế COPY --from và runtime base"]
    E --> F["Build image cuối và smoke test"]
    F --> G{"Chạy được trên platform đích?"}
    G -->|Không| H["Đọc logs và bổ sung đúng dependency"]
    H --> E
    G -->|Có| I["Scan, đo size và phát hành digest"]
~~~

Checklist khi review Dockerfile:

| Câu hỏi | Cách kiểm tra | Quyết định thường gặp |
| --- | --- | --- |
| File nào là artifact chạy chính? | Xem entrypoint, kết quả build | Copy đúng binary/JAR/dist |
| Runtime có cần interpreter? | Xem loại artifact | Chọn image có Node/Python/JRE thích hợp |
| Binary có shared libs? | Kiểm tra linker/runtime dependency | Thêm thư viện hoặc đổi runtime base |
| Có outbound HTTPS? | Test kết nối TLS thật | Đưa CA bundle phù hợp |
| Có cần TZ/locale/font? | Test chức năng sử dụng | Bổ sung data tương ứng, không copy toàn bộ OS vô cớ |
| Có cần ghi file? | Kiểm tra đường dẫn và UID/GID | Cấp mount/ownership phù hợp |
| Artifact đã được kiểm thử? | CI test và smoke test runtime | Chặn phát hành nếu test thất bại |
| Có file build/debug thừa? | Inspect image/layer, SBOM | Không copy vào runtime |
| Có secret trong image? | Review context, command, scan | Cấp secret ở runtime/build theo cơ chế chuyên dụng |

Một số nhóm file có vẻ “nhỏ” nhưng cực kỳ quan trọng: certificate trust store, `/etc/nsswitch.conf` trong vài runtime, native library loader, font được dùng khi tạo PDF hoặc timezone data. Việc copy phải căn cứ vào **chức năng được kiểm thử**, không chỉ size.

## 11. Sự cố thường gặp khi chuyển sang runtime image tối giản

| Triệu chứng | Nguyên nhân cần nghĩ tới | Cách xử lý |
| --- | --- | --- |
| `exec /server: no such file or directory` dù binary có tồn tại | Thiếu dynamic loader/shared library hoặc sai đường dẫn/kiến trúc | Kiểm tra ELF/linking, platform, đường dẫn; dùng runtime base tương thích |
| `exec format error` | Binary sai CPU architecture hoặc định dạng | Kiểm tra `--platform`, GOOS/GOARCH, builder và image manifest |
| `docker exec -it ... sh` báo lỗi | `scratch`/distroless không chứa shell | Dùng logs, inspect, debug stage/công cụ được phép |
| HTTPS outbound báo lỗi certificate | Runtime thiếu CA bundle hoặc trust store sai | Copy/install CA cert phù hợp; thử TLS |
| Load timezone theo tên thất bại | Thiếu tzdata/zoneinfo | Bổ sung khi thực sự dùng |
| `Permission denied` khi chạy hoặc ghi file | Owner/mode không khớp UID, thiếu thư mục ghi hoặc mount che thư mục image | Kiểm tra UID/GID, `COPY --chown`, mode và nguồn mount |
| Node runtime báo `Cannot find module` | Thiếu production dependency hoặc artifact chưa build | Xem `package.json`, lockfile, `dist` và test image cuối |
| Native module chạy ở builder nhưng lỗi ở runtime | Khác libc, ABI, Node version hoặc kiến trúc | Giữ platform/runtime base tương thích, rebuild native deps |
| Lệnh `go test` không xuất hiện khi build runtime | Stage test không nằm trong dependency graph | Pipeline chạy `--target test` hoặc thiết kế runtime phụ thuộc test |
| `COPY --from=...` không tìm thấy path | Output của builder nằm đường dẫn khác hoặc stage sai tên | Inspect build stage, `WORKDIR`, artifact path |
| Image nhỏ nhưng khởi động xong thoát ngay | CMD/ENTRYPOINT sai hoặc PID 1 kết thúc | Xem `docker ps -a`, `docker logs`, exit code |
| Docker buildx build thành công nhưng docker run không thấy tag | Image chưa được nạp vào local image store do driver/output | Dùng `--load` cho single-platform hoặc `--push` rồi pull |
| Cache và registry vẫn chiếm nhiều dung lượng | Builder cache/stage trung gian có vòng đời riêng | Kiểm tra `docker buildx du`, retention/GC theo quyền; không xóa bừa |
| Image đã loại secret ở runtime nhưng nghi lộ | Stage builder/cached artifacts đã chứa credential | Xoay vòng secret, rà soát artifact/cache/log và rebuild sạch |

Các lệnh quan sát hữu ích:

~~~bash
docker ps -a
docker logs --tail 100 multistage-go
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' multistage-go
docker image inspect --format '{{.Id}} {{.Architecture}} {{.Os}}' multistage-go:1
docker history multistage-go:1
docker buildx ls
~~~

Các lệnh `docker logs`/`docker inspect` chỉ hoạt động nếu container còn tồn tại; nếu đã `docker rm` hoặc chạy `--rm` thì không thể đọc metadata container cũ. Hãy giữ container đã thoát khi cần điều tra, và chỉ dọn sau khi thu thập bằng chứng.

## 12. Bài thực hành và tiêu chí hoàn thành

### Bài A: Go multi-stage chạy trên scratch

1. Tạo đủ `go.mod`, `main.go`, `main_test.go`, `Dockerfile` và `.dockerignore` như phần 2.
2. Build target `runtime` với `--progress=plain`; xác nhận stage `test` chạy và test pass.
3. Dùng `docker image inspect` kiểm tra user, size và entrypoint của image.
4. Chạy container rồi gọi `/healthz` để xác nhận artifact dùng được; dừng bằng `docker stop`.
5. Giải thích vì sao `sh` không có trong image scratch và lý do image có CA bundle dù ứng dụng demo không gọi HTTPS.

### Bài B: Stage test và --target

1. Xem quan hệ `build → test → runtime` của Dockerfile.
2. Build riêng target `test` và giải thích nó khác target `runtime` thế nào.
3. Trong một bản sao thử nghiệm, cho runtime copy binary trực tiếp từ `build` và dự đoán stage `test` có còn chắc chắn chạy không.
4. Đề xuất cơ chế CI bảo đảm test pass trước khi push image production, kể cả khi stage test không phải dependency của runtime.

### Bài C: Thiết kế runtime image cho một công nghệ khác

Chọn một trong Node.js, Java, Python hoặc static frontend, rồi xác định:

- Tool và file chỉ phục vụ **build**.
- Artifact phải **copy** sang runtime.
- Interpreter/JRE/shared library và dữ liệu hệ thống còn cần.
- UID/GID, volume và thư mục ghi cần thiết.
- Cách kiểm thử image cuối để không bị thiếu dependency.

Nếu chọn Node.js, hãy giải thích vì sao stage build có thể cần `devDependencies`, nhưng stage runtime chỉ nên cài/copy production dependencies và `dist`.

### Bài D: Bảo mật và phát hành đa nền tảng

1. Giải thích tại sao multi-stage giúp giảm runtime image size nhưng không bảo đảm secret chưa từng đi qua builder cache.
2. Phân biệt BuildKit cache mount với `COPY --from`: dữ liệu nào được giữ trong cache, dữ liệu nào là artifact cuối.
3. Nêu cách build binary Go riêng cho `linux/amd64` và `linux/arm64`, và lý do test trên một platform chưa đủ xác minh platform còn lại.
4. Đề xuất cách ghi image digest của bản đã kiểm thử và sử dụng đúng digest trong triển khai Docker Compose hoặc nền tảng điều phối phù hợp.

### Dọn môi trường thực hành

Sau khi đã kiểm tra và không còn cần các container thử nghiệm:

~~~bash
docker ps -a --filter name=multistage-go
docker image ls multistage-go
~~~

Chỉ xóa **đối tượng của bài thực hành** mà bạn chắc chắn không cần; tránh lệnh prune diện rộng có thể ảnh hưởng cache, image hoặc volume của dự án khác. Nếu có bản image được push lên registry, xóa bản local không đồng nghĩa xóa bản ở registry.

**Tiêu chí đạt:** bạn phân biệt được build/test/runtime stage, chọn đúng artifact và runtime dependency, dùng `COPY --from` và `--target`, chứng minh image cuối chạy được với user không đặc quyền, phát hiện được lỗi shared library/CA/architecture, đồng thời hiểu giới hạn của multi-stage về bảo mật. Đây là nền tảng để đóng gói ứng dụng Docker nhỏ hơn, dễ kiểm thử và vận hành ổn định mà không mang theo môi trường build không cần thiết.

### Tài liệu tham khảo

- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Dockerfile reference: FROM, COPY --from, USER](https://docs.docker.com/reference/dockerfile/)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Build cache optimization](https://docs.docker.com/build/cache/optimize/)
- [Docker: BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/#use-cache-mounts)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
- [Docker: Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker: docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [OCI Image Specification](https://github.com/opencontainers/image-spec)
