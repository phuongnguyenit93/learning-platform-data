# Tổ chức giai đoạn phát triển có công cụ và giai đoạn chạy tối giản

Trong quá trình phát triển ứng dụng, lập trình viên cần SDK, compiler, trình kiểm thử, Git, shell, công cụ kiểm tra HTTP và đôi khi debugger. Nhưng khi ứng dụng đã được biên dịch và triển khai, hầu hết công cụ này **không cần có trong container đang phục vụ người dùng**. Đưa tất cả vào một image duy nhất khiến bản phát hành thường lớn hơn, khó kiểm soát thành phần và mang thêm phần mềm không phục vụ vận hành.

**Multi-stage build** cho phép định nghĩa nhiều giai đoạn trong cùng một Dockerfile: có thể có **development** để viết và chẩn đoán code, **test** để chạy kiểm thử, **build** để tạo artifact, và **runtime** chỉ chứa thứ ứng dụng thật sự cần. Lệnh build chọn một giai đoạn mục tiêu (*target*), trong khi kết quả image cuối không phải mang theo toàn bộ công cụ từ các giai đoạn khác.

Bài học thuộc chương **Build đa giai đoạn** của module Docker, liên hệ với Dockerfile, BuildKit/Buildx, Docker Compose, kiểm soát tài nguyên, image layers và bảo mật chuỗi cung ứng. Trọng tâm là **tổ chức stage theo nhiệm vụ và dùng đúng stage ở từng môi trường**, không chỉ tối ưu số MB.

> **Phạm vi:** Bài lab dùng Linux container với Docker Engine/Docker Desktop, Go trong development/build stage và một runtime image từ `scratch`. Tên tag và cổng đều phục vụ thực hành. Các lệnh ví dụ giả định Docker CLI có BuildKit/Buildx; không chạy chúng trên Docker host production.

## 1. Phân biệt nhu cầu ở môi trường phát triển và vận hành

Một ứng dụng có thể cần những thành phần rất khác nhau theo vòng đời:

| Thành phần hoặc tác vụ | Development | Test/build | Runtime |
| --- | --- | --- | --- |
| Compiler, SDK, công cụ định dạng code | Cần để sửa và chạy thử | Cần để tạo/kiểm tra artifact | Thường không cần với ứng dụng đã biên dịch |
| Git, Bash, curl, công cụ chẩn đoán | Hữu ích cho lập trình viên | Có thể cần trong pipeline | Thường không cần |
| Mã nguồn, unit tests, test fixtures | Cần | Cần | Chỉ giữ file thật sự cần lúc chạy |
| Development-only dependencies | Có | Có nếu phục vụ build/test | Không |
| Binary/build output | Có thể chưa tồn tại | Được tạo | Thường cần |
| Runtime interpreter / shared libraries | Cần khi thực thi trực tiếp | Có thể cần để test | **Phải có** nếu ứng dụng phụ thuộc |
| CA certificates, assets và runtime data | Tùy chức năng | Nên được kiểm tra | **Phải có khi ứng dụng cần** |
| Server chính và cấu hình port | Chạy ở chế độ dev | Kiểm tra khởi động | Phải chạy đúng |
| Quyền truy cập secret/volume/network | Môi trường giả lập, phạm vi dev | Quyền tối thiểu cho CI | Cấp theo chính sách production |

Để thiết kế Dockerfile, đặt hai câu hỏi độc lập:

1. **Để tạo và kiểm thử artifact, tôi cần những công cụ gì?** Đó là nhiệm vụ của development/test/build stages.
2. **Khi chỉ chạy artifact, tiến trình cần những file và thư viện nào?** Đó là phạm vi của runtime stage.

Chuyển trực tiếp toàn bộ filesystem từ development sang runtime thường đánh mất lợi ích quan trọng nhất của multi-stage: cô lập công cụ xây dựng khỏi image phát hành.

## 2. Sơ đồ tổ chức nhiều giai đoạn

Một thiết kế thực tế có thể chia:

```mermaid
flowchart TD
    B["base<br/>SDK và working directory"] --> D["development<br/>Git, Bash, curl, code"]
    B --> T["test<br/>source + go test"]
    B --> C["build<br/>source + compiler → /out/server"]
    CERT["certificates<br/>CA bundle"] --> R["runtime<br/>binary + CA + non-root user"]
    C -->|"COPY --from=build /out/server"| R
    D -->|"docker build --target development"| DI["Image dành cho lập trình viên"]
    T -->|"docker build --target test"| TI["Kiểm tra trong CI"]
    R -->|"docker build --target runtime"| RI["Image đưa vào triển khai"]
```

| Stage | Vai trò | Tồn tại dưới dạng final image khi nào? |
| --- | --- | --- |
| `base` | Thiết lập công cụ hoặc môi trường chung cho các stage phía sau | Khi build nhắm tới `base`; thường chỉ được tham chiếu |
| `development` | Chạy ứng dụng từ source, có công cụ tương tác/debug | `--target development` |
| `test` | Chạy kiểm thử và dừng build nếu test thất bại | `--target test` hoặc khi stage khác phụ thuộc nó |
| `build` | Biên dịch, đóng gói artifact | `--target build` hoặc được runtime tham chiếu |
| `certificates` | Chuẩn bị một tập file hỗ trợ runtime | Chỉ khi được chọn hoặc được tham chiếu |
| `runtime` | Chạy ứng dụng với ít thành phần nhất có thể | Thường là **stage cuối** và là image phát hành |

**Quy tắc chọn target:** Với Dockerfile có nhiều `FROM`, lệnh `docker build` thông thường tạo image từ **stage cuối cùng** khi không khai báo `--target`. Chọn `--target development` thì build chỉ nhằm tạo image của stage development, không tự chuyển qua runtime.

**Lưu ý quan trọng với BuildKit:** BuildKit có thể **bỏ qua các stage không nằm trong đồ thị phụ thuộc của target**. Vì vậy `test` xuất hiện trước `runtime` **không đồng nghĩa** lệnh build runtime đã chạy unit tests. CI cần gọi riêng `--target test` hoặc thiết kế một dependency được ràng buộc rõ ràng.

## 3. Bài lab: một Dockerfile, hai trải nghiệm khác nhau

Ví dụ sau tự chứa, chỉ dùng thư viện chuẩn Go. Kết quả là HTTP server có endpoint `/health`. Ta sẽ dùng cùng source để tạo:

- Image `stage-lab:dev` có Go SDK, Bash, Git và curl, phù hợp chạy thử và quan sát.
- Image `stage-lab:runtime` chỉ có Go binary tĩnh và CA bundle cần thiết cho trường hợp mở rộng có kết nối HTTPS.
- Một target `test` cho phép CI thất bại nếu unit test không đạt.

### 3.1. Tạo source code và unit test

Trong một **thư mục lab riêng** trên máy có Docker CLI, tạo các file:

`go.mod`

```go
module example.com/multi-stage-lab

go 1.26
```

`main.go`

```go
package main

import (
    "fmt"
    "log"
    "net/http"
)

func handler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        w.WriteHeader(http.StatusOK)
        fmt.Fprintln(w, "ok")
    })
    return mux
}

func main() {
    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", handler()))
}
```

`main_test.go`

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealth(t *testing.T) {
    request := httptest.NewRequest(http.MethodGet, "/health", nil)
    response := httptest.NewRecorder()
    handler().ServeHTTP(response, request)

    if response.Code != http.StatusOK {
        t.Fatalf("expected 200, got %d", response.Code)
    }
    if response.Body.String() != "ok\n" {
        t.Fatalf("unexpected response %q", response.Body.String())
    }
}
```

Điểm thiết kế: hàm `handler()` tách việc tạo HTTP router khỏi bước mở listener, nên unit test không cần mở cổng thật. Trong dự án lớn, stage test sẽ thêm dependency test hoặc tích hợp phù hợp, nhưng **stage runtime không cần mang theo các file `*_test.go`**.

### 3.2. Dockerfile với development, test, build và runtime

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: nền chung chỉ phục vụ development/test/build.
FROM golang:1.26-alpine AS base
WORKDIR /workspace

# Stage 2: môi trường phát triển có công cụ tương tác.
FROM base AS development
RUN apk add --no-cache bash curl git
COPY go.mod ./
COPY main.go main_test.go ./
EXPOSE 8080/tcp
CMD ["go", "run", "."]

# Stage 3: CI chỉ tập trung vào việc kiểm thử.
FROM base AS test
COPY go.mod ./
COPY main.go main_test.go ./
RUN go test -v ./...

# Stage 4: tạo binary. Artifact nằm ở /out/server.
FROM base AS build
COPY go.mod ./
COPY main.go ./
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server .

# Stage phụ: chuẩn bị CA trust store, không đưa package manager vào runtime.
FROM alpine:3.22 AS certificates
RUN apk add --no-cache ca-certificates

# Stage cuối: không có Go SDK, Git, Bash, curl hoặc source code.
FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=certificates \
    /etc/ssl/certs/ca-certificates.crt \
    /etc/ssl/certs/ca-certificates.crt
USER 65532:65532
EXPOSE 8080/tcp
ENTRYPOINT ["/server"]
```

**Chú thích về version:** Các tag `golang:1.26-alpine` và `alpine:3.22` là ví dụ; trong hệ thống thực cần chọn version đang được duy trì, kiểm tra kiến trúc và cân nhắc pin digest để truy vết. Không mặc định các tag luôn bất biến theo thời gian.

Đọc các lệnh:

- `FROM ... AS name` khai báo **một stage có tên**. Dùng tên thay cho số thứ tự để các bước `COPY --from=...` dễ đọc và ít hỏng khi chèn thêm stage.
- `FROM base AS development` kế thừa filesystem và cấu hình từ `base`, sau đó cài công cụ và code phục vụ lập trình viên. Nó **không** thay đổi nội dung stage `base` đã dùng cho build và test.
- `FROM base AS test` chạy `go test` khi **target test được build**; stage này không đưa toolchain/test data vào final runtime.
- `FROM base AS build` dùng compiler và chỉ tạo artifact `/out/server`. `CGO_ENABLED=0` phù hợp ví dụ Go thuần; không nên dùng mặc định nếu ứng dụng cần CGO/native library.
- `ARG TARGETOS` và `ARG TARGETARCH` lấy giá trị target platform do BuildKit cung cấp, phục vụ `GOOS/GOARCH`. Đối với build cross-platform, cần bảo đảm builder có thể thực thi công cụ build trên platform được chọn; có thể dùng `--platform=$BUILDPLATFORM` cho stage compiler và cross-compile theo target nếu phù hợp.
- `FROM scratch` tạo runtime stage rỗng, sau đó chỉ copy Go binary và CA bundle. Không có package manager hay shell.
- `USER 65532:65532` dùng UID/GID số vì `scratch` không có sẵn database người dùng. Binary demo chỉ lắng nghe port 8080 và ghi log ra stdout nên không cần quyền root.
- `EXPOSE` chỉ mô tả cổng; để truy cập từ host cần publish bằng `-p` hoặc Compose `ports`.

### 3.3. Thêm .dockerignore để kiểm soát build context

Trong cùng thư mục, tạo `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.log
bin/
coverage/
tmp/
```

File này giúp hạn chế dữ liệu không liên quan đi vào build context; với bài lab, Dockerfile đã dùng `COPY` chọn lọc nên không tự copy mọi file từ host. Trong dự án thực tế, **không vô tình loại khỏi context file mà builder cần**, chẳng hạn `go.mod`, `go.sum` hoặc assets.

> **Điểm quan trọng:** `.dockerignore` giảm nguy cơ vô tình đưa dữ liệu vào build context nhưng **không phải cơ chế quản lý secrets**. Với credentials cần thiết khi build, dùng BuildKit secret/SSH mount phù hợp.

## 4. Chạy các target và quan sát khác biệt

### 4.1. Chạy stage development

Từ thư mục chứa source và Dockerfile:

```bash
docker build --target development -t stage-lab:dev .

docker run -d --name stage-lab-dev \
  -p 127.0.0.1:18080:8080 \
  stage-lab:dev

docker logs stage-lab-dev
curl --fail http://127.0.0.1:18080/health
```

Lần đầu `go run .` sẽ biên dịch ứng dụng lúc container chạy nên có thể mất thời gian trước khi HTTP server sẵn sàng. Nếu `curl` thất bại ngay sau `docker run -d`, hãy xem `docker logs` và thử lại **sau khi** server báo đang lắng nghe; không vội kết luận mapping sai.

Container development có đủ công cụ để kiểm tra:

```bash
docker exec stage-lab-dev go version
docker exec stage-lab-dev git --version
docker exec stage-lab-dev bash -lc 'curl -fsS http://127.0.0.1:8080/health'
```

Trong container, `127.0.0.1:8080` là loopback **của container**; khi gọi từ host, dùng port đã publish `127.0.0.1:18080`. Sự có mặt của `go`, `git`, `bash` và `curl` là **chủ đích thiết kế cho môi trường phát triển**, không phải vấn đề phải “tối ưu” ngay trong stage này.

### 4.2. Chạy unit tests riêng bằng --target test

```bash
docker build --target test --progress=plain -t stage-lab:test .
```

Trong log build, tìm kết quả `go test -v ./...` và `TestHealth`. Nếu test fail, stage test thất bại và không được xem là đạt tiêu chí phát hành.

**Không suy luận rằng lệnh `docker build --target runtime` đã chạy test** chỉ vì Dockerfile chứa `FROM base AS test` trước stage runtime. Trong thiết kế này, runtime phụ thuộc vào `build` và `certificates`, **không** phụ thuộc vào `test`. Pipeline chuẩn cần một bước build target test trước khi phát hành:

```text
Kiểm tra source → build --target test → build --target runtime
→ kiểm thử runtime image → push/deploy
```

Đây là một **cổng kiểm tra trong CI/CD**. Nếu ứng dụng có integration tests hoặc end-to-end tests, chúng cần thêm điều kiện hạ tầng phù hợp, không thể thay thế bằng unit tests duy nhất.

### 4.3. Build và chạy runtime image tối giản

```bash
docker build --target runtime -t stage-lab:runtime .

docker run -d --name stage-lab-runtime \
  -p 127.0.0.1:18081:8080 \
  stage-lab:runtime

curl --fail http://127.0.0.1:18081/health
docker logs stage-lab-runtime
```

Kết quả kỳ vọng của hai bản dev/runtime đều là `ok` tại endpoint `/health`. Sự khác nhau nằm ở **cách image chứa công cụ và artifact**, không phải ở hợp đồng HTTP của ứng dụng.

Thử chạy shell trong runtime image:

```bash
docker exec stage-lab-runtime /bin/sh
```

Lệnh trên **dự kiến thất bại** vì `scratch` không có shell. Đó không phải bằng chứng runtime image bị lỗi; nó thể hiện sự tối giản có chủ đích. Dùng logs, metrics, healthcheck hoặc một debug image được cấp quyền riêng để kiểm tra runtime thay vì cài shell vào production image.

## 5. Kiểm chứng image runtime không mang công cụ phát triển

Xem image và lịch sử:

```bash
docker image ls stage-lab
docker image history stage-lab:dev
docker image history stage-lab:runtime
docker image inspect --format '{{.Size}}' stage-lab:dev
docker image inspect --format '{{.Size}}' stage-lab:runtime
docker image inspect --format '{{json .Config.Entrypoint}}' stage-lab:runtime
docker image inspect --format '{{json .Config.User}}' stage-lab:runtime
```

Thường image development lớn hơn vì có Go SDK và nhiều công cụ; runtime chỉ chứa binary và certificate bundle. **Không đặt một con số MB cố định**: kích thước thay đổi theo base image digest, kiến trúc, compiler và ứng dụng. Image size trên local không giống số byte nén phải truyền qua registry.

Nhìn vào `docker image history` cần phân biệt **layer filesystem** và lịch sử instruction metadata: `USER`, `CMD`, `EXPOSE` có thể không tạo filesystem layer. Việc runtime không có Git/Bash/curl được bảo đảm bởi cách chọn `FROM scratch` và copy artifact có kiểm soát, không phải chỉ nhờ số dòng history.

Kiểm chứng về mặt chức năng cũng thiết yếu: runtime phải thực sự chạy được, có quyền đọc file và kết nối dịch vụ cần thiết. “Không có shell” hoặc “nhỏ hơn” **không tự chứng minh** an toàn hay sẵn sàng production.

## 6. Tổ chức stage cho Docker Compose development và production

Docker Compose hỗ trợ `build.target` để chọn stage trong Dockerfile. Ví dụ `compose.yaml` dùng **cùng Dockerfile** cho hai service có cách chạy riêng:

```yaml
services:
  dev:
    profiles: ["dev"]
    build:
      context: .
      target: development
    volumes:
      - ./:/workspace
      - go-build-cache:/root/.cache/go-build
    ports:
      - "127.0.0.1:18080:8080"

  prod:
    build:
      context: .
      target: runtime
    ports:
      - "127.0.0.1:18081:8080"

volumes:
  go-build-cache:
```

Khởi chạy từng môi trường:

```bash
# Chạy riêng service phát triển khi cần
docker compose --profile dev up -d --build dev
docker compose --profile dev logs -f dev

# Chạy service dùng runtime image (đây vẫn là mô phỏng local)
docker compose up -d --build prod

# Dọn các service của project lab
docker compose --profile dev down
```

**Điều cần hiểu:**

- `build.target: development` chọn stage phát triển, có công cụ như Git, Bash, curl.
- `build.target: runtime` tạo image từ stage cuối tối giản, không có toolchain.
- Bind mount `./:/workspace` cho service dev làm source tại host xuất hiện trong container, hỗ trợ chỉnh code mà không cần build lại image vì một thay đổi file nguồn nhỏ.
- **Bind mount không tự tạo hot reload.** Trong ví dụ, `go run .` được thực thi một lần lúc startup; sửa source có thể cần khởi động lại service hoặc sử dụng file watcher có kiểm soát như một công cụ phát triển bổ sung.
- Named volume `go-build-cache` lưu Go compilation cache trong môi trường dev để tránh biên dịch mọi thứ lại từ đầu; đây là **runtime volume của service dev**, không đồng nghĩa BuildKit cache.
- Không đưa bind mount source code, cache build hoặc công cụ phát triển vào service prod. `profiles` chỉ giúp chọn service khi vận hành Compose, **không phải kiểm soát quyền truy cập** vào Docker host.
- Trong triển khai thật, Compose có thể sử dụng image đã được CI build và push thay vì build lại tại host production; cấu hình runtime environment, volume, network, resource limits và secret cần được quản lý riêng.

Khi dùng Compose, tên `prod` chỉ là tên service ở ví dụ, **không làm nó tự đạt chuẩn production**. Chất lượng triển khai còn phụ thuộc TLS, secrets, logging, rollback, healthcheck, policy mạng và bảo mật host.

## 7. Tổ chức stage để giảm lặp lại nhưng không mang nhầm dependency

### 7.1. Kế thừa có chủ đích

Một cách phổ biến là có stage `base` chứa SDK và working directory, rồi phát triển các nhánh:

```dockerfile
FROM golang:1.26-alpine AS base
WORKDIR /workspace

FROM base AS development
RUN apk add --no-cache bash git curl

FROM base AS build
# Chỉ dùng công cụ nền cần thiết để biên dịch.

FROM scratch AS runtime
# Chỉ COPY artifact thực sự cần từ build stage.
```

**Không đặt Git/debug toolchain vào `base` nếu chỉ development cần chúng.** Mặc dù việc này không tự làm final `scratch` lớn hơn, nó khiến cả build/test stages kế thừa tool không cần thiết, tăng thời gian và bề mặt tấn công của môi trường build.

Khi nhiều stage cần cùng bộ dependencies, có thể tạo stage `deps` dành riêng cho cài đặt phụ thuộc có kiểm soát. Lựa chọn cho mỗi project phụ thuộc ngôn ngữ và build system; tránh một stage “chứa hết mọi thứ” chỉ để đỡ viết Dockerfile.

### 7.2. Thứ tự COPY và hiệu quả cache

Với project Go sử dụng module bên ngoài, thường nên tách tải dependency khỏi thay đổi source:

```dockerfile
# Ví dụ mẫu, yêu cầu go.mod và go.sum thật sự tồn tại.
FROM golang:1.26-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

Khi code thay đổi nhưng `go.mod`/`go.sum` không đổi, bước tải module có cơ hội dùng cache. Các cache mount được BuildKit quản lý, **không tự copy vào runtime image**. Ví dụ lab ở mục 3 chỉ dùng thư viện chuẩn nên không tạo `go.sum`; không áp nguyên đoạn mẫu này vào bài lab khi file đó chưa tồn tại.

Khi xử lý secret trong build, không đưa khóa/token vào `ARG` hoặc `ENV`. Hãy dùng `RUN --mount=type=secret` hoặc `RUN --mount=type=ssh` tùy giao thức và chỉ cấp tại bước cần thiết.

### 7.3. Build đúng target trong CI/CD

Một pipeline tối thiểu có thể viết dưới dạng:

```bash
docker buildx build --target test --progress=plain .
docker buildx build --target runtime --load -t stage-lab:ci .

# Smoke test của final image, trước khi quyết định publish/deploy:
docker run --rm -d --name stage-lab-ci \
  -p 127.0.0.1:18082:8080 \
  stage-lab:ci
curl --fail http://127.0.0.1:18082/health
docker rm -f stage-lab-ci
```

Trong CI thật nên dùng cơ chế chờ health/readiness và dọn container cả khi test thất bại, thay vì chỉ chạy `curl` ngay sau `docker run -d`. Với builder loại `docker-container`, `--load` thường cần khi muốn đưa một image single-platform về local image store; còn khi triển khai qua registry, dùng `--push` và các quy trình ký/kiểm chứng phù hợp.

**Chú ý:** Đừng coi một lệnh build thành công từ cache là bằng chứng các bài test đã thực thi lại trong lần chạy này. Khi mục tiêu là xác minh lại test với trạng thái dependency hiện tại, xem log của stage và cân nhắc cách vô hiệu cache phù hợp.

## 8. Phụ thuộc cần giữ lại trong runtime stage

Nguyên tắc “chỉ copy binary” chỉ đúng với ứng dụng đủ điều kiện. Ví dụ Go trong bài dùng `CGO_ENABLED=0`, chỉ thư viện chuẩn và copy CA bundle nên phù hợp `scratch`; dự án khác có thể cần nhiều thứ hơn.

| Loại ứng dụng | Builder/development cần | Runtime thực sự có thể cần |
| --- | --- | --- |
| Go thuần, binary tĩnh | Go SDK, Git, debugger | Binary, CA, timezone data nếu có chức năng theo múi giờ |
| Go với CGO/native C | C compiler, header, linker | Dynamic loader, `libc` và shared libraries phù hợp |
| Node.js/TypeScript | Node SDK, TypeScript compiler, test/dev dependencies | Node runtime, JS output, production packages và native addons |
| Python | Pip, wheel compiler, build tools, test deps | Python interpreter, runtime wheels/packages, shared libraries, templates |
| Java | JDK, Maven/Gradle, test tools | JVM/JRE phù hợp hoặc jlink runtime, JAR, CA và runtime data |
| Ứng dụng cần render PDF/ảnh | Font/build tool, renderer | Fonts, fontconfig, native rendering libraries theo nhu cầu |

Trong runtime tối giản, những lỗi dễ gặp gồm:

- **Thiếu CA certificates:** HTTPS outbound báo lỗi xác minh chứng chỉ, dù endpoint HTTP local vẫn trả đúng.
- **Thiếu timezone/locale:** ứng dụng chạy nhưng tính lịch hoặc hiển thị ngày sai trong một số múi giờ.
- **Thiếu native loader hoặc thư viện:** binary có tồn tại nhưng `exec` báo “no such file or directory”, “error loading shared libraries” hoặc kiến trúc không tương thích.
- **Thiếu assets/templates:** route chính hoạt động nhưng việc xuất report, gửi email hoặc render HTML lỗi.
- **Sai UID/GID:** runtime non-root không đọc được file được copy, hoặc không có quyền ghi vào thư mục dữ liệu.
- **Không có shell:** debug bằng `docker exec -it CONTAINER sh` thất bại; cần observability phù hợp thay vì sửa image cho dễ thao tác.

Tập phụ thuộc runtime cần được **đo và kiểm thử bằng image cuối**, không thể xác định chỉ bằng việc nhìn tên framework.

## 9. So sánh với cách tổ chức Node.js/TypeScript

Với một dự án Node.js có `package-lock.json`, script `build` và entrypoint `dist/server.js`, có thể tổ chức:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS base
WORKDIR /app
COPY package.json package-lock.json ./

FROM base AS development
RUN npm ci
COPY . .
CMD ["npm", "run", "dev"]

FROM development AS build
RUN npm run build

FROM base AS production-deps
RUN npm ci --omit=dev

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=production-deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
USER node
CMD ["node", "dist/server.js"]
```

Đây là **mẫu minh họa** cho project có package scripts tương ứng, không thể chạy độc lập nếu thiếu source/lockfile. Chú ý:

1. Development cần `npm ci` đầy đủ để chạy bundler, test runner và tooling.
2. Build stage lấy environment đã có devDependencies để chạy `npm run build`.
3. Production dependency stage chỉ chạy `npm ci --omit=dev`, giúp phân biệt runtime packages với công cụ build.
4. Runtime vẫn chứa **Node interpreter** và các dependency cần khi chạy, không thể chuyển sang `scratch` chỉ vì TypeScript đã được biên dịch thành JavaScript.
5. Nếu runtime đọc templates, static assets hoặc migrations, phải copy đúng thư mục đó. Nếu dùng native addons, cần bảo đảm kiến trúc/ABI và system shared libs tương thích ở production stage.
6. Cần `.dockerignore` để tránh copy `node_modules` từ host đè lên phụ thuộc đã cài trong container.

Đây là điểm cốt lõi: **development stage có thể nhiều công cụ; runtime stage không chỉ cần ít file, mà cần đúng file**. Chỉ giảm kích thước bằng cách bỏ package tùy tiện có thể tạo image không hoạt động.

## 10. Bảo mật và vận hành các stage

### 10.1. Tại sao không dùng development image cho production?

Development image thường chứa shell, Git, SDK, debugger, mã nguồn và đôi khi test fixtures. Những thứ đó có ích cho lập trình, nhưng trên production sẽ:

- Mở rộng bề mặt cần theo dõi và cập nhật lỗ hổng bảo mật.
- Có thể để lộ source hoặc cấu hình không nên có trong artifact phát hành.
- Làm image lớn hơn, tăng thời gian pull và chi phí lưu trữ/truyền tải.
- Khuyến khích sửa trực tiếp container đang chạy thay vì build lại từ source.

Runtime image tối giản không bảo đảm an toàn tuyệt đối; phải còn cập nhật base, quét dependency, quản lý secrets, kiểm soát network, runtime user và resource limits.

### 10.2. Build cache và intermediate stages cũng là tài sản cần bảo vệ

Không copy toolchain vào runtime không có nghĩa các file build đã **biến mất khỏi builder**. BuildKit có thể lưu cache, intermediate snapshots và metadata ở máy build hoặc external cache. Nếu dùng private source, build secrets hay dependency riêng:

- Không copy bí mật vào image layer ngay cả ở builder stage.
- Dùng BuildKit secret mount/SSH mount đúng cách, giới hạn quyền và thời gian tồn tại.
- Không đẩy cache chứa dữ liệu nội bộ lên registry công khai.
- Phân quyền CI runner, Docker socket/Engine và registry; quản lý cache retention.
- Với production image, chỉ copy artifact cần thiết và kiểm tra image/layer trước khi phát hành.

### 10.3. Tránh “debug bằng cách sửa image runtime”

Khi runtime stage không có shell hoặc curl, các hướng điều tra tốt hơn thường là:

- `docker logs`, `docker inspect`, metrics và health endpoints.
- Một `debug` target độc lập dùng cùng source/artifact nhưng có công cụ chẩn đoán, không publish image đó làm bản chính.
- Debug container tạm ở cùng network khi có quyền, thay vì thêm SDK vào runtime.
- Đối với sự cố phụ thuộc thiếu, bổ sung đúng thành phần vào runtime stage, build lại và chạy test, không sửa filesystem container rồi `docker commit` làm phương án phát hành.

## 11. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| `docker build` mặc định tạo image runtime nhưng người học muốn vào Bash | Docker chọn stage cuối; runtime không có Bash | Build `--target development` và chạy image dev |
| `docker run stage-lab:dev` chậm lúc đầu | `go run .` biên dịch lúc container startup | Xem logs, chờ ready; production dùng binary đã build |
| Lệnh build runtime PASS nhưng code có unit test đang fail | Test stage không nằm trong dependency graph của runtime | CI phải build `--target test` riêng, kiểm tra exit code |
| `COPY --from=build` báo không tìm thấy file | Artifact chưa được tạo hoặc đường dẫn output không khớp | Xem đường dẫn `go build -o /out/server` và `COPY` |
| Dev có thể chạy nhưng runtime báo thiếu thư viện | Final stage chưa chứa tất cả runtime deps | Dò dynamic loader, shared libs, CA, assets; chọn base phù hợp |
| Runtime có file server nhưng không chạy được | Sai kiến trúc CPU/OS, quyền file hoặc missing ELF loader | Kiểm tra platform, `CGO_ENABLED`, quyền file và ABI |
| `docker exec ... sh` thất bại trên runtime | Image `scratch` không chứa shell | Dùng logs, debug stage hoặc công cụ riêng |
| Dev source sửa mà HTTP output không đổi | Bind mount không tự restart `go run .` | Khởi động lại dev process hoặc thêm file watcher |
| `go.mod` bị thiếu khi COPY | Context sai hoặc `.dockerignore` lọc nhầm | Kiểm tra `docker build ... .`, file và ignore rules |
| `npm ci --omit=dev` làm Node runtime thiếu module | Package runtime khai báo nhầm vào `devDependencies` | Sửa package manifest rồi test image cuối |
| Image dev và runtime bị dùng lẫn trong triển khai | Cùng tag, target/build config không rõ | Đặt tag riêng, quản lý `build.target` và kiểm tra digest/artifact |
| Build CI bị chậm hoặc cache liên tục miss | COPY source trước dependency manifest; cache không ổn định | Tách cài dependency và source, dùng cache mount phù hợp |

## 12. Checklist chọn stage đúng mục đích

Trước khi đưa image vào môi trường có người dùng thật, nhóm nên xác nhận:

1. Dockerfile có **stage được đặt tên rõ**; stage phát triển chứa công cụ cần thiết, stage runtime chỉ chứa tập phụ thuộc đã kiểm chứng.
2. CI chạy `--target test` và kiểm tra kết quả, không dựa vào thứ tự các `FROM`.
3. Build runtime sử dụng đúng `--target runtime` hoặc biết chắc runtime là stage cuối.
4. Các lệnh `COPY --from` chỉ đưa **artifact dự kiến** sang final image; không tự copy toàn bộ source, dependency cache hoặc file secrets.
5. Runtime đáp ứng startup, API, TLS, timezone, assets, permission, health và shutdown theo yêu cầu.
6. Image phát hành không mang compiler, Git, test tools hoặc shell nếu chúng không cần thiết.
7. Build cache, private dependencies, CI credentials, registry và Docker socket được quản lý quyền phù hợp.
8. Compose/manifest chỉ định đúng image, target, port, volume, môi trường và giới hạn tài nguyên; các dev bind mounts không được đưa vào cấu hình production.
9. Có số liệu so sánh image size, build duration và pull time khi thay đổi Dockerfile; không tuyên bố tối ưu bằng phỏng đoán.
10. Có phương án rollback và khả năng tái tạo image từ source và dependency versions đã quản lý.

## 13. Bài tập thực hành và câu hỏi tự kiểm tra

### 13.1. Thực hành

1. Tạo bốn tệp `go.mod`, `main.go`, `main_test.go`, `Dockerfile` theo mục 3.
2. Build `--target development`, chạy container và xác nhận có `go version`, `git --version`, Bash và curl.
3. Build `--target test`, ghi nhận kết quả `TestHealth`. Thử đổi kỳ vọng trong test để thấy stage test báo lỗi, sau đó hoàn tác.
4. Build `--target runtime`, chạy HTTP server trên host port `18081`, xác nhận `/health` hoạt động.
5. Thử `docker exec stage-lab-runtime /bin/sh`, giải thích vì sao thất bại là hành vi dự kiến.
6. Dùng `docker image inspect` và `docker image history` so sánh hai image; ghi kích thước thực tế, không dùng con số giả định.
7. Chạy Compose service `dev` có bind mount; sửa log hoặc nội dung response trong `main.go` rồi giải thích vì sao bind mount cần kết hợp restart/file watcher.
8. Đề xuất cách đưa thêm một file template hoặc một CA trust store vào runtime; kiểm thử chức năng phụ thuộc file đó.

### 13.2. Câu hỏi suy luận

1. Vì sao **development stage** có thể chứa Git, shell, compiler mà **runtime stage** không nhất thiết cần chúng?
2. `--target development` khác `--target runtime` ở kết quả image và mục đích sử dụng như thế nào?
3. Vì sao khai báo `FROM base AS test` trước `FROM scratch AS runtime` không bảo đảm unit tests được chạy khi build runtime?
4. Vì sao image `scratch` chạy được Go binary tĩnh nhưng có thể không chạy được Node.js application hoặc binary Go dùng CGO?
5. Khi `COPY --from=build /out/server /server` thất bại, bước nào nên được kiểm tra trước?
6. Vì sao `go run .` phù hợp với dev nhưng binary biên dịch sẵn phù hợp hơn với runtime?
7. `build.target` của Compose và Docker CLI `--target` có tương đương về mục đích không? Ai quyết định stage sẽ được đưa vào image?
8. Trong một project có nhiều module private, tại sao vẫn phải bảo vệ builder cache ngay cả khi final runtime image không chứa Git hoặc SSH agent?
9. Chọn runtime có shell để debug dễ hơn hay scratch/distroless để tối giản là một quyết định thuần túy về dung lượng hay không? Những yếu tố nào cần đánh giá?
10. Nếu development image chạy tốt nhưng runtime image lỗi HTTPS, có thể stage runtime còn thiếu gì và nên kiểm thử ở đâu?

### 13.3. Dọn môi trường thực hành

Khi đã hoàn tất và chắc chắn chỉ thao tác với đối tượng của bài lab:

```bash
docker rm -f stage-lab-dev stage-lab-runtime
docker image rm stage-lab:dev stage-lab:test stage-lab:runtime stage-lab:ci
```

Nếu không chạy một số biến thể, Docker có thể báo container/image tương ứng không tồn tại; hãy xóa **những đối tượng đã tạo thực tế**. Với Compose, dọn `docker compose --profile dev down` trong đúng thư mục bài tập. Đừng dùng `docker system prune` hoặc xóa volume của dự án khác chỉ để dọn lab.

## Tài liệu tham khảo

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): đặt tên stage, `COPY --from`, `--target` và quan hệ phụ thuộc giữa các stage.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `ARG`, `RUN`, `USER` và `ENTRYPOINT`.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): cấu trúc Dockerfile, chọn base image và nguyên tắc tạo image dễ bảo trì.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): sắp xếp dependency layers, `.dockerignore` và BuildKit cache mounts.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): cấp dữ liệu bí mật trong bước build.
- [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `build.target` để lựa chọn stage.
- [Docker Compose Profiles](https://docs.docker.com/compose/how-tos/profiles/): bật/tắt service phát triển với profiles.
- [Docker Docs — Understanding image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/): layer, kích thước image và sự khác biệt giữa dữ liệu build và runtime.
