# Tách giai đoạn phụ thuộc, biên dịch, kiểm thử và đóng gói

## 1. Bối cảnh và mục tiêu

Một Dockerfile có thể dùng ngay image chứa compiler, tải toàn bộ dependency, sao chép mã nguồn, chạy test rồi khởi động ứng dụng. Cách làm này tiện ở giai đoạn đầu nhưng thường gặp ba vấn đề: **image phát hành giữ lại công cụ build không cần thiết**, **thay đổi mã nguồn làm cài lại dependency** và **khó kiểm soát liệu bản phát hành đã vượt qua kiểm thử hay chưa**.

**Multi-stage build** cho phép đặt nhiều chỉ thị `FROM` trong một Dockerfile. Mỗi `FROM` tạo một *giai đoạn (stage)* có filesystem và chuỗi bước build riêng. Các giai đoạn có thể tham chiếu lẫn nhau bằng tên, chia sẻ artifact có chọn lọc và cuối cùng chỉ xuất ra image thuộc giai đoạn đích. Đây là công cụ quan trọng của BuildKit, Dockerfile và quy trình phát hành image qua Docker Engine/registry.

Bài thuộc chương **Build đa giai đoạn** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, phục vụ mục tiêu đóng gói ứng dụng bằng Dockerfile/BuildKit/Compose, tối ưu bản dựng, bảo vệ chuỗi cung ứng và xử lý lỗi khi triển khai, vận hành.

Sau khi học, bạn có thể:

- Phân định bốn trách nhiệm: **dependency**, **compile/build**, **test** và **package/runtime**.
- Thiết kế đồ thị stage có thứ tự phụ thuộc rõ ràng, thay vì chỉ đặt nhiều `FROM` nối tiếp.
- Dùng `FROM ... AS`, `COPY --from=...` và `docker buildx build --target` để lấy artifact từ đúng stage.
- Phân biệt test được chạy trong một pipeline với test **bắt buộc nằm trên đường tạo image phát hành**.
- Sử dụng cache BuildKit, `.dockerignore` và lockfile để thay đổi source không vô hiệu hóa quá nhiều cache.
- Xây dựng ví dụ Node.js và Go, bao gồm cách chạy unit test, tạo binary, đóng gói runtime non-root.
- Kiểm tra image cuối cùng về dependency, kích thước, nền tảng CPU, bảo mật và khả năng khởi chạy.

## 2. Một Dockerfile, nhiều stage: cơ chế cốt lõi

### 2.1 Stage khác layer như thế nào?

Một **stage** được mở bởi `FROM`, dùng một image nền hoặc một stage đã đặt tên làm điểm bắt đầu. Trong stage, các chỉ thị như `COPY` và `RUN` tạo ra trạng thái build mới. **Layer** là đơn vị nội dung/hệ thống file được xây dựng và chia sẻ trong image/cache; không nên xem mỗi stage là đúng một layer.

Ví dụ:

```dockerfile
FROM alpine:3.21 AS prepare
RUN mkdir -p /work
RUN printf 'hello\n' > /work/message.txt

FROM alpine:3.21 AS runtime
COPY --from=prepare /work/message.txt /message.txt
CMD ["cat", "/message.txt"]
```

Stage `prepare` tạo file `/work/message.txt`. Stage `runtime` **không kế thừa toàn bộ filesystem** của `prepare`: nó bắt đầu từ `alpine:3.21` và chỉ copy đúng file được yêu cầu. Nếu không dùng `COPY --from` hoặc `FROM prepare`, file tạo ở stage trước sẽ không tự xuất hiện trong stage sau.

Chỉ thị `COPY --from=prepare` truyền **nội dung file**, không chạy lại lệnh của stage trước lúc container được khởi động. Khi build hoàn thành, Docker Engine khởi chạy container từ **image đầu ra**, chứ không chạy từng stage ở runtime.

### 2.2 Đặt tên stage giúp Dockerfile bền vững

Stage được đánh chỉ số từ 0, nhưng nên dùng tên có ý nghĩa:

```dockerfile
FROM alpine:3.21 AS dependencies
# ...

FROM dependencies AS compile
# ...

FROM compile AS tests
# ...

FROM alpine:3.21 AS runtime
COPY --from=tests /out/app /app
```

Ưu tiên `AS dependencies`, `AS compile`, `AS tests`, `AS runtime` thay vì `COPY --from=2`: khi thêm/đảo stage, tên vẫn thể hiện đúng ý định và ít gây copy nhầm.

Một Dockerfile có nhiều stage **không có nghĩa tất cả stage đều được chạy ở mọi lần build**. BuildKit có thể bỏ qua stage không cần để tạo target được chọn. Khi stage `runtime` thực sự cần artifact từ `tests`, builder mới phải xử lý đường phụ thuộc đó.

### 2.3 Build stage cuối và build target riêng

Thông thường, khi không nêu target, builder tạo output từ **stage cuối cùng**:

```bash
docker buildx build --progress=plain -t example-app:runtime .
```

Chọn một stage để dừng build tại đó:

```bash
docker buildx build --progress=plain --target tests .
docker buildx build --progress=plain --target compile .
```

`--target tests` hữu ích khi chỉ cần chạy bước test trong CI. Tuy nhiên, **build target `runtime` không tự động chạy mọi stage có tên `tests`** nếu stage đó không nằm trong đồ thị phụ thuộc của `runtime`. Đây là ranh giới quan trọng khi xây pipeline chất lượng.

## 3. Bốn giai đoạn có trách nhiệm khác nhau

| Giai đoạn | Đầu vào | Việc cần làm | Đầu ra | Không nên mang sang runtime |
| --- | --- | --- | --- | --- |
| **Dependency** | Manifest/lockfile, nguồn package tin cậy | Tải/cài package và chuẩn bị module cache | Dependency tree hoặc môi trường cài đặt tái sử dụng | Credentials, cache download, package quản lý build không cần thiết |
| **Compile / build** | Dependency và mã nguồn | Biên dịch, bundle, generate assets, kiểm tra cú pháp | Binary, `dist/`, JAR hoặc artifact tương đương | Compiler, source tree, debug tools nếu không cần |
| **Test** | Artifact, mã test, dữ liệu test | Chạy unit/integration test phù hợp phạm vi build | Thành công/thất bại, kết quả kiểm thử cho CI | Fixture/credentials, test framework, test report không cần cho runtime |
| **Package / runtime** | Artifact đã chọn và runtime dependencies | Tạo image tối giản, user, entrypoint, metadata | Image để triển khai | Source và build-time dependencies không cần thiết |

Sự tách biệt không phải quy định “mỗi stage chỉ được chứa một câu lệnh”. Ví dụ `npm ci` ở dependency stage có thể phải giải quyết cây package; compile có thể gồm transpile và bundle; test có thể chia thành unit test và kiểm tra binary. Mục tiêu chính là **một đường đi rõ ràng từ đầu vào đáng tin đến artifact có thể triển khai**.

### 3.1 Hai đường đi dễ nhầm trong đồ thị

```mermaid
flowchart LR
    SRC["Source + manifest + lockfile"] --> DEPS["dependencies"]
    DEPS --> BUILD["compile"]
    BUILD --> TESTS["tests"]
    TESTS --> RUNTIME["runtime: lấy artifact từ tests"]
    RUNTIME --> IMAGE["Image phát hành"]
    DEP2["prod-dependencies (nếu cần)"] --> RUNTIME
    SRC --> DEP2
```

Trong sơ đồ, stage `runtime` **phụ thuộc trực tiếp hoặc gián tiếp** vào stage `tests`, do đó khi build runtime, đường này phải được thực hiện hoặc được tái sử dụng từ cache hợp lệ. Các giai đoạn không phụ thuộc có thể thực thi song song hoặc được bỏ qua theo cơ chế builder.

Nếu thay mũi tên `tests → runtime` bằng `compile → runtime`, việc build runtime có thể hoàn tất **mà không cần chạy tests**, dù trong Dockerfile có stage `tests`. Điều đó không nhất thiết sai khi CI đã có cổng chất lượng độc lập, nhưng phải là quyết định **có chủ đích và được kiểm soát**.

### 3.2 Độ tin cậy không chỉ đến từ tên stage

Tên `tests` không tự chứng minh các phép thử thật sự có ý nghĩa. Stage có thể chỉ chạy `echo ok`, bỏ qua lỗi bằng `|| true` hoặc chạy lệnh không bao phủ ứng dụng. Cổng chất lượng yêu cầu:

- Bước test thực sự chạy với tập test đã định nghĩa.
- Lỗi làm build trả exit code khác 0, không bị nuốt.
- Dữ liệu kiểm thử và phiên bản dependency được kiểm soát.
- Pipeline không tiếp tục phát hành nếu kiểm thử bắt buộc thất bại.
- Kết quả/metadata build có thể truy vết về commit và artifact được phát hành.

## 4. Ví dụ Node.js: tách dependency, build, test và runtime

Giả sử dự án Node.js dùng TypeScript hoặc bundler có cấu trúc:

```text
project/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── tsconfig.json
├── src/
│   └── server.ts
└── test/
    └── ...
```

Giả định `package.json` định nghĩa `npm run build` để tạo `dist/server.js` và `npm test` để chạy unit test. Cần có `package-lock.json` khớp manifest vì `npm ci` yêu cầu lockfile hợp lệ.

### 4.1 Dockerfile hoàn chỉnh theo bốn trách nhiệm

```dockerfile
# syntax=docker/dockerfile:1

# Stage chung: cùng họ distro và Node major cho build và runtime.
FROM node:22-bookworm-slim AS base
WORKDIR /app

# 1) Dependency phục vụ build/test, bao gồm devDependencies.
FROM base AS dependencies
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# 2) Biên dịch/bundle; sửa source không cần chạy lại npm ci nếu lockfile không đổi.
FROM dependencies AS compile
COPY . .
RUN npm run build

# 3) Kiểm thử dựa trên cây dependency và mã/artifact đã build.
FROM compile AS tests
RUN npm test

# Dependency production: cài riêng để không đưa devDependencies vào runtime.
FROM base AS production-dependencies
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev

# 4) Đóng gói: chỉ nhận output đã đi qua stage tests và dependency production.
FROM base AS runtime
ENV NODE_ENV=production
COPY --from=production-dependencies --chown=node:node /app/node_modules ./node_modules
COPY --from=tests --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json package-lock.json ./
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Ý nghĩa:

1. `base` định nghĩa môi trường Node và distro chung. Chọn base theo ABI/native dependencies, trạng thái hỗ trợ, policy bảo mật và platform triển khai.
2. `dependencies` sao chép **manifest/lockfile trước**, chạy `npm ci` một lần để chuẩn bị toàn bộ công cụ build/test.
3. `compile` sao chép source sau bước cài dependency, tạo `dist/`. Việc sửa một file TypeScript thường chỉ làm mất cache của `COPY . .` và các bước phụ thuộc sau đó.
4. `tests` kế thừa `compile` và phải hoàn tất `npm test`.
5. `production-dependencies` cài lại chỉ những runtime dependencies theo lockfile bằng `--omit=dev`, không copy toàn bộ `node_modules` từ stage build.
6. `runtime` nhận `/app/dist` **từ stage `tests`**, khiến artifact phát hành có đường phụ thuộc qua bước kiểm thử. Image cuối không cần copy source, `tsconfig.json`, mã test hoặc compiler nếu các phần đó không được yêu cầu lúc chạy.
7. `USER node` giảm quyền của tiến trình chạy so với root. Hai lệnh `COPY --chown` giúp file artifact thuộc đúng user; có thể phải chuẩn bị thêm thư mục ghi tạm theo nhu cầu thực tế.

**Điều kiện áp dụng:** đây là mẫu cho dự án thực sự có `npm run build`, `npm test` và output `dist/server.js`. Một ứng dụng Next.js, NestJS, Vite hoặc framework khác có cấu trúc artifact và runtime khác nhau; phải chỉnh path, command, cách cài dependency và chính sách output phù hợp.

### 4.2 Vì sao cần stage production-dependencies riêng?

`npm ci` ở `dependencies` cài cả `devDependencies` để build/test có công cụ. Nếu lấy nguyên `node_modules` của stage này sang runtime, image có thể mang theo test runner, compiler, plugin build và dependency không cần cho sản phẩm cuối.

`npm ci --omit=dev` cố gắng cài dependency cần thiết cho production theo lockfile. Tác dụng:

- Giảm các package không cần trong runtime.
- Giảm nội dung đưa tới registry/host triển khai.
- Giúp phân định dependency cho phát triển với dependency phải chạy thật.
- Tạo cơ sở scan runtime image đúng với thành phần được phát hành.

**Cảnh báo:** một số package có native addon hoặc lifecycle scripts cần toolchain lúc cài đặt. Nếu `production-dependencies` thất bại hoặc tạo binary khác ABI, cần điều chỉnh cách build native module, không bỏ qua lỗi. Image build và runtime nên dùng nền distro tương thích; không tùy tiện chuyển `node_modules` đã cài trên Alpine/musl sang Debian/glibc.

### 4.3 Cổng kiểm thử trong Dockerfile này có được bảo đảm?

Vì `runtime` dùng:

```dockerfile
COPY --from=tests --chown=node:node /app/dist ./dist
```

BuildKit phải có kết quả từ stage `tests` để lấy `dist`. Nếu `npm test` trả lỗi, build runtime không thể hoàn thành bình thường. Khi bước test được báo `CACHED`, điều đó nghĩa builder tái sử dụng một kết quả phù hợp theo cache key; không phải bộ kiểm thử tự chạy lại ở mọi lần build.

Cần hiểu một trường hợp khác:

```dockerfile
FROM compile AS tests
RUN npm test

FROM base AS runtime
COPY --from=compile /app/dist ./dist
```

Ở phiên bản thứ hai, target `runtime` không phụ thuộc vào `tests`. BuildKit có thể **bỏ qua tests**, do đó Dockerfile chứa `RUN npm test` vẫn **chưa chứng minh pipeline phát hành đã kiểm thử**.

### 4.4 Cấu hình .dockerignore cho ví dụ Node

```dockerignore
.git
node_modules/
dist/
coverage/
.npm/
*.log
.env
.env.*
```

Không đưa `node_modules` từ máy phát triển vào build context; tree đó có thể chứa native modules không tương thích và làm context rất lớn. Không sao chép `dist/` cũ từ máy host nếu cần bảo đảm artifact được tạo đúng trong stage `compile`.

Nếu ứng dụng có file cấu hình đặc biệt cần ở runtime, phải chủ động copy file **không nhạy cảm** đó hoặc cung cấp thông qua runtime config/secret. Không xem `.dockerignore` là biện pháp bảo vệ bí mật duy nhất: secrets không nên nằm trong build context ngay từ đầu.

## 5. Ví dụ Go: dependency → biên dịch → test → image chạy tối giản

Go thể hiện rõ việc biên dịch thành một binary và tách khỏi toolchain. Mẫu sau có thể dùng với một dự án có:

- `go.mod` và `go.sum` hợp lệ.
- Package `main` tại `./cmd/service`.
- Các bài unit test chạy bằng `go test ./...` mà không cần database hoặc dịch vụ ngoài.
- Các dependency hỗ trợ build với `CGO_ENABLED=0`.

### 5.1 Dockerfile nhiều stage cho Go

```dockerfile
# syntax=docker/dockerfile:1

# 1) Dependency: toolchain chạy theo kiến trúc của builder.
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS dependencies
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# 2) Compile: copy source sau khi tải module.
FROM dependencies AS compile
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/service ./cmd/service

# 3) Test: chạy native unit test trên build platform.
FROM compile AS tests
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go test ./...

# 4) Runtime: không mang Go compiler và cây source.
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests /out/service /service
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/service"]
```

Tại sao chọn cấu trúc này?

- `FROM --platform=$BUILDPLATFORM` chọn toolchain cho máy build. `ARG TARGETOS` và `ARG TARGETARCH` giúp bước biên dịch tạo binary cho target platform được yêu cầu trong BuildKit.
- `dependencies` chỉ sao chép `go.mod` và `go.sum`; sửa code thường không làm bước `go mod download` mất cache.
- `compile` tạo binary với `CGO_ENABLED=0`, giảm phụ thuộc C runtime nếu code và thư viện hỗ trợ.
- `tests` kế thừa build stage nên có source và compiler để chạy `go test ./...`.
- `runtime` copy binary từ `tests`, khiến test stage nằm trong đồ thị phụ thuộc.
- Base distroless static không mang Go compiler, shell hoặc package manager, phù hợp binary đã chuẩn bị đúng. Chạy dưới UID/GID non-root.

Với Go project **không có file `go.sum`**, `COPY go.mod go.sum ./` sẽ lỗi. Có thể sửa stage dependency cho đúng cấu trúc project hoặc tạo `go.sum` hợp lệ bằng `go mod tidy` nếu thực sự có module bên ngoài; không tạo checksum giả.

### 5.2 Test trên build platform không đồng nghĩa kiểm thử mọi target

Khi build `linux/arm64` trên máy AMD64, dòng `go build` với `TARGETARCH=arm64` tạo binary ARM64. Nhưng `go test ./...` trong stage `tests` thường chạy trên **build platform** vì stage Go toolchain được ghim theo `BUILDPLATFORM` và lệnh test không thay `GOARCH`.

Điều đó hữu ích để tránh thực thi unit test dưới giả lập CPU không cần thiết, nhưng **không chứng minh binary ARM64 đã được thực thi và kiểm thử trên ARM64**. Nếu cần kiểm tra chính xác target:

- Chạy smoke/integration test trong container/runtime ở một runner ARM64 native.
- Hoặc dùng môi trường giả lập/kiểm thử được tổ chức cho phép và xác minh độ tương thích.
- Kiểm tra manifest multi-platform và native dependencies.
- Ghi riêng bằng chứng build thành công và bằng chứng chạy thành công trên kiến trúc đích.

### 5.3 Điều kiện về runtime image

Không phải mọi ứng dụng Go đều phù hợp `distroless/static`:

- Dự án dùng CGO/native library có thể cần glibc, musl hoặc các shared libraries thích hợp.
- TLS có thể cần CA certificates; timezone, font hoặc dữ liệu tĩnh cần được cung cấp nếu ứng dụng sử dụng.
- Image không có `/bin/sh` nên `docker exec ... sh` không phải cách debug mặc định.
- Cần quan sát qua stdout/stderr, metrics, healthcheck hoặc công cụ chẩn đoán ngoài container phù hợp.

Chọn runtime base dựa trên dependency thật, không chỉ vì kích thước nhỏ. Đồng thời kiểm tra base tag/digest còn được duy trì và đáp ứng chính sách nguồn gốc image.

## 6. Thực hành có thể tái lập: dịch vụ Go bốn giai đoạn

Mục tiêu là tạo một dịch vụ HTTP rất nhỏ, dùng một dependency ngoài để stage `dependencies` có công việc thực sự, chạy unit test trong `tests` và chỉ đưa binary vào runtime image.

**Điều kiện:** Docker Engine/Buildx thử nghiệm, có kết nối registry để lấy image và tải Go module, có quyền tạo thư mục lab riêng. **Không thực thi trên repository học liệu được giao**; đây là hướng dẫn cho người học thực hành ở thư mục riêng của họ.

### Bước 1 — Chuẩn bị cấu trúc

```text
multistage-lab/
├── Dockerfile
├── .dockerignore
├── go.mod
├── go.sum            # tạo bằng go mod tidy
└── cmd/
    └── service/
        ├── main.go
        └── main_test.go
```

File `go.mod`:

```go
module example.com/multistage-lab

go 1.25.0

require github.com/google/uuid v1.6.0
```

Sau khi tạo mã nguồn ở bước tiếp theo, chạy `go mod tidy` bằng toolchain Go phù hợp để sinh `go.sum` chứa checksum module. Khi đó Dockerfile `COPY go.mod go.sum ./` có đủ đầu vào.

### Bước 2 — Viết ứng dụng HTTP

File `cmd/service/main.go`:

```go
package main

import (
    "encoding/json"
    "log"
    "net/http"

    "github.com/google/uuid"
)

func handler(w http.ResponseWriter, r *http.Request) {
    switch r.URL.Path {
    case "/health":
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok"))
    case "/id":
        w.Header().Set("Content-Type", "application/json")
        _ = json.NewEncoder(w).Encode(map[string]string{"id": uuid.NewString()})
    default:
        http.NotFound(w, r)
    }
}

func main() {
    log.Fatal(http.ListenAndServe(":8080", http.HandlerFunc(handler)))
}
```

Đây là ứng dụng thực hành, không phải server production hoàn chỉnh: còn thiếu graceful shutdown, giới hạn request, observability, các chính sách bảo mật và quản lý tài nguyên theo môi trường.

### Bước 3 — Thêm unit test

File `cmd/service/main_test.go`:

```go
package main

import (
    "encoding/json"
    "net/http"
    "net/http/httptest"
    "testing"

    "github.com/google/uuid"
)

func TestHealth(t *testing.T) {
    rec := httptest.NewRecorder()
    handler(rec, httptest.NewRequest(http.MethodGet, "/health", nil))
    if rec.Code != http.StatusOK {
        t.Fatalf("expected HTTP 200, got %d", rec.Code)
    }
}

func TestID(t *testing.T) {
    rec := httptest.NewRecorder()
    handler(rec, httptest.NewRequest(http.MethodGet, "/id", nil))

    if rec.Code != http.StatusOK {
        t.Fatalf("expected HTTP 200, got %d", rec.Code)
    }

    var body struct {
        ID string `json:"id"`
    }
    if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
        t.Fatal(err)
    }
    if _, err := uuid.Parse(body.ID); err != nil {
        t.Fatalf("invalid UUID: %v", err)
    }
}
```

Unit test xác minh endpoint có phản hồi và giá trị UUID hợp lệ; nó **không** kiểm tra hành vi mạng thực giữa container và Docker bridge. Điều đó thuộc smoke/integration test ở runtime.

Sinh checksum:

```bash
go mod tidy
go test ./...
```

Nếu máy người học không có Go toolchain, có thể dùng môi trường phát triển/container builder được cấp quyền để thực hiện `go mod tidy`, rồi đưa `go.mod`/`go.sum` vào build context. Không điền checksum thủ công.

### Bước 4 — Dùng Dockerfile Go bốn stage

Sao chép Dockerfile ở mục 5.1 vào thư mục lab. Thêm file `.dockerignore`:

```dockerignore
.git
.vscode
.idea
dist/
bin/
coverage/
*.log
.env
.env.*
```

Không loại `go.mod`, `go.sum` hoặc mã nguồn cần biên dịch. Nếu project thực có generated files cần cho build, phải giữ lại theo thiết kế.

### Bước 5 — Build target test

```bash
docker context show
docker buildx ls
docker buildx build --progress=plain --target tests .
```

Đầu ra có thể cho thấy các vertex `dependencies`, `compile` và `tests`, tương ứng tải module, biên dịch và unit test. Nếu test thất bại, build trả lỗi; phải sửa nguồn hoặc test trước khi phát hành.

### Bước 6 — Build image phát hành

```bash
docker buildx build --progress=plain \
  --target runtime \
  --platform linux/amd64 \
  --load \
  -t multistage-lab:demo .
```

Ở máy ARM64, có thể chọn `linux/arm64` và sử dụng builder hỗ trợ. `--load` phù hợp cho image một platform và builder cho phép nạp vào local Docker Engine. Nếu dùng builder từ xa hoặc xây nhiều platform, có thể cần output mode/registry khác; không mặc định mọi builder có khả năng load một manifest đa kiến trúc vào mọi image store.

Build `runtime` tham chiếu `tests`, vì vậy các bước bắt buộc trên đường đó phải hoàn tất hoặc có kết quả cache phù hợp. Kiểm tra output để phân biệt `DONE` với `CACHED`.

### Bước 7 — Chạy và quan sát container

```bash
docker run -d --name multistage-lab-003 \
  -p 127.0.0.1:8080:8080 \
  multistage-lab:demo

docker ps --filter name=multistage-lab-003
docker logs multistage-lab-003
docker image inspect multistage-lab:demo
```

Nếu Docker Engine ở host từ xa, cổng host 8080 nằm ở phía Engine, không đương nhiên trên máy đang chạy Docker CLI. Khi kiểm tra từ máy chứa Engine có thể gọi `http://127.0.0.1:8080/health` và `/id`. Cổng 8080 phải đang rảnh trước khi chạy.

Lưu ý: ứng dụng demo **chưa có Dockerfile `HEALTHCHECK`**, vì bài này tập trung tách stage. Nếu muốn có healthcheck, cần thêm một phép kiểm tra tương thích runtime distroless, ví dụ một subcommand của binary hoặc cấu hình ở tầng điều phối; không mặc định distroless có shell/curl.

Dọn lab:

```bash
docker rm -f multistage-lab-003
docker image rm multistage-lab:demo
```

Chỉ xóa các đối tượng do bài lab tạo. Không dùng `docker system prune` hay xóa builder cache dùng chung chỉ để dọn một bài thử.

### Bước 8 — Chứng minh cổng kiểm thử thực sự có hiệu lực

Thử sửa `TestHealth` để kỳ vọng `http.StatusCreated` (201) thay vì 200, nhưng giữ nguyên ứng dụng đang trả 200. Sau đó build target runtime:

```bash
docker buildx build --progress=plain --target runtime .
```

Lần này build phải dừng do `go test ./...` thất bại, nếu stage và Dockerfile vẫn đúng mẫu. Nếu build vẫn thành công, cần xem lại liệu `runtime` có thật sự tham chiếu `tests` hay không hoặc test có bị bỏ qua/nuốt lỗi không.

**Khôi phục kỳ vọng 200 sau thí nghiệm.** Không đưa thay đổi cố tình làm test thất bại vào source control.

## 7. Cổng chất lượng: chạy test trong Dockerfile hay trong CI?

Có hai mô hình chính, đều hợp lý khi được cấu hình đúng.

### 7.1 Mô hình A — Test là phụ thuộc của runtime stage

```dockerfile
FROM compile AS tests
RUN go test ./...

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests /out/service /service
ENTRYPOINT ["/service"]
```

Ưu điểm:

- Khi build target runtime, đồ thị phụ thuộc có `tests`.
- Không phải dựa hoàn toàn vào việc người gọi nhớ chạy `--target tests`.
- Dễ tái sử dụng cache stage compile/test nếu input giống nhau.

Đánh đổi:

- Chạy test có thể làm build output mất thời gian, nhất là test chậm.
- Nếu test yêu cầu dịch vụ ngoài hoặc credential khó cấp trong build stage, thiết kế sẽ phức tạp.
- Test có kết quả cache hit sẽ không được thực thi lại nếu input/cache key không đổi; cần chính sách CI kiểm tra định kỳ và nguồn cache đáng tin.

### 7.2 Mô hình B — CI chạy test rồi mới cho phép build/push

```mermaid
flowchart LR
    CODE["Commit / PR"] --> TEST["CI job: unit + integration tests"]
    TEST --> GATE{"Pass?"}
    GATE -->|"Có"| BUILD["CI job: build runtime image"]
    GATE -->|"Không"| STOP["Không phát hành"]
    BUILD --> SCAN["Scan + verify artifact"]
    SCAN --> PUB["Push / deploy có phê duyệt"]
```

Ở mô hình này, runtime image **không bắt buộc** có đường phụ thuộc vào stage test, vì pipeline kiểm soát thứ tự và điều kiện phát hành. Cách tổ chức này phù hợp khi test integration cần database, queue, trình duyệt hoặc nhiều service.

Điều quan trọng là CI phải thực sự **chặn job build/push/deploy** khi test thất bại, không chỉ có một job `tests` chạy độc lập rồi bị bỏ qua.

### 7.3 Kết hợp hai mô hình

Nhiều dự án chạy unit test trong stage `tests` và integration/end-to-end tests trong CI trên image ứng dụng đã build. Một quy trình có thể là:

1. Build target `tests` hoặc build runtime có phụ thuộc test để xác minh unit tests.
2. Build image runtime từ cùng commit, với base/dependency được kiểm soát.
3. Chạy container trong môi trường kiểm thử và thực hiện smoke/integration/security tests.
4. Chỉ khi đạt cổng chất lượng, push/promote đúng image digest đã kiểm thử.

**Không build lại một image khác theo tag trôi rồi tuyên bố đó là artifact đã test.** Khi cần promotion, hãy theo dõi digest của image thực sự đã qua cổng chất lượng và đưa chính artifact đó sang môi trường tiếp theo.

## 8. Cache BuildKit khi chia stage

### 8.1 Vì sao dependency stage giúp build nhanh?

Hãy so sánh hai cách:

**Chưa tốt:**

```dockerfile
FROM node:22-bookworm-slim
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Thay mã ứng dụng có thể đổi checksum của `COPY . .`, làm bước `npm ci` mất cache dù lockfile không đổi.

**Tách input:**

```dockerfile
FROM node:22-bookworm-slim AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM dependencies AS compile
COPY . .
RUN npm run build
```

Khi chỉ mã `src/` thay đổi và builder có cache phù hợp, `npm ci` thường có thể được tái sử dụng. Khi `package-lock.json` đổi, việc cài lại dependency là đúng và cần thiết.

### 8.2 Cache result và cache mount không giống nhau

- **Cache của build step:** khi input/parent khớp, BuildKit có thể ghi `CACHED` và **bỏ qua thực thi lệnh**.
- **`RUN --mount=type=cache`:** khi lệnh vẫn cần thực thi, tool như npm/pip/Go có thể dùng thư mục download/cache giữa các build.
- **External cache:** với CI dùng builder tạm thời, có thể dùng `--cache-from`/`--cache-to` phù hợp để lấy/lưu cache ở registry hoặc backend hỗ trợ.

Cache mount thường **không được đưa vào image runtime**. Builder có thể dọn cache; lệnh build phải đúng ngay cả khi cache mount trống. Không dùng cache mount để giữ dữ liệu bắt buộc duy nhất cho output.

### 8.3 Đọc output để tìm cache miss

```bash
docker buildx build --progress=plain --target runtime .
```

Ví dụ minh họa:

```text
#5 [dependencies 2/3] COPY go.mod go.sum ./
#5 CACHED
#6 [dependencies 3/3] RUN go mod download
#6 CACHED
#9 [compile 2/2] RUN go build ...
#9 DONE 10.3s
#11 [tests 1/1] RUN go test ./...
#11 DONE 3.8s
```

Các thời gian chỉ mang tính minh họa. Từ đây có thể hiểu: dependency input không đổi nên hai bước đầu được cache, còn compile/test có công việc mới. Không cộng thời gian mọi vertex rồi coi đó là wall-clock vì BuildKit có thể chạy một số việc song song.

Một bước báo `CACHED` không chứng minh các dependency còn mới nhất trên Internet hoặc không có CVE. Phải có chính sách cập nhật dependency/base image riêng.

### 8.4 Khi nào stage khác gây build lại?

| Thay đổi | Stage thường bị ảnh hưởng | Cách hạn chế |
| --- | --- | --- |
| Chỉ sửa mã nguồn | `compile`, `tests`, `runtime` artifact | Copy manifest trước, source sau |
| Sửa lockfile | `dependencies` và mọi stage dựa vào nó | Chấp nhận rebuild đúng, kiểm tra dependency |
| Đổi base image digest | Các stage dựa trên base đó | Ghi rõ phiên bản/digest và kiểm thử khi cập nhật |
| Đổi test source | `tests` và runtime nếu runtime phụ thuộc tests | Hợp lý nếu có cổng unit test trong Dockerfile |
| Thêm file không liên quan vào context | Có thể làm `COPY . .` miss | Dùng `.dockerignore` và `COPY` có phạm vi |
| Runner CI mới không có cache | Nhiều bước RUN sẽ thực thi lại | Import cache được kiểm soát |
| Đổi `--platform` hoặc toolchain | Build và artifact theo target mới | Có builder/platform rõ ràng |
| Chỉ đổi metadata ở final runtime stage | Phần runtime có thể đổi, dependency/build vẫn dùng cache | Giữ metadata không liên quan ở stage cuối |

## 9. Kiểm soát việc stage nào thực sự được build

### 9.1 BuildKit chỉ xử lý stage cần cho target

Một số người đặt các stage theo thứ tự:

```dockerfile
FROM node:22-bookworm-slim AS compile
# ... build

FROM compile AS tests
RUN npm test

FROM node:22-bookworm-slim AS runtime
COPY --from=compile /app/dist ./dist
```

Rồi chạy:

```bash
docker buildx build --target runtime .
```

Họ tưởng `RUN npm test` chắc chắn được thực hiện vì `tests` đứng trước `runtime` trong file. **Không phải**: `runtime` chỉ cần `compile`; với BuildKit, stage `tests` có thể bị bỏ qua.

Muốn test là bắt buộc cho target runtime thì sửa thành `COPY --from=tests ...`, cho runtime `FROM tests` khi phù hợp (cẩn thận không kéo toolchain vào image cuối), hoặc dùng cổng CI độc lập thực sự chặn publish.

### 9.2 Cảnh giác với stage chứa nhiều artifact

Một stage `tests` có thể chứa compiler, test reports, source và secret giả lập. **Copy từ `tests` không đồng nghĩa copy tất cả**. Ví dụ:

```dockerfile
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests /out/service /service
```

Lệnh này chỉ chuyển file cụ thể. Ngược lại:

```dockerfile
COPY --from=tests / /
```

là lựa chọn rủi ro vì có thể đưa vào runtime nhiều thành phần build/test, phá tính tối giản và gây xung đột filesystem. Đừng copy toàn bộ root filesystem từ builder nếu không có lý do và kiểm soát rất chặt.

### 9.3 Stage debug chỉ phục vụ vận hành

Có thể thêm stage `debug` từ build/runtime để dùng shell hoặc công cụ chẩn đoán:

```dockerfile
FROM dependencies AS debug
CMD ["sh"]
```

Stage debug **không nên trở thành image phát hành mặc định**; trong CI phải chỉ rõ `--target runtime` và lưu artifact với tag rõ ràng. Một lệnh `docker build --target debug` tạo image khác về nội dung/quyền so với image runtime.

## 10. Build đa nền tảng và ranh giới giữa builder với target

### 10.1 Ba biến quan trọng

Trong BuildKit, các biến tự động hỗ trợ xây dựng đa nền tảng:

- `BUILDPLATFORM`: nền tảng đang chạy builder/toolchain.
- `TARGETPLATFORM`: nền tảng image đầu ra được yêu cầu.
- `TARGETOS` và `TARGETARCH`: các thành phần OS/architecture của target.

Ví dụ Go:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS compile
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/service ./cmd/service
```

Ở runtime stage, thường không cố định `--platform=linux/amd64`; để builder chọn base image phù hợp với target khi dùng `docker buildx build --platform ...`.

### 10.2 Cần kiểm tra native dependencies

`CGO_ENABLED=0` không phù hợp mọi chương trình Go. Với Node/Python/C/C++, cần kiểm tra native addons, shared libraries và ABI. Không thể tùy tiện cài dependency cho AMD64 rồi copy binary sang runtime ARM64.

Khi nhiều nền tảng khác nhau, bản build cũng có thể có cache key/output riêng. Việc stage build thành công trên AMD64 không đảm bảo ứng dụng chạy được trên ARM64, nhất là khi có native module hoặc tài nguyên phụ thuộc OS.

### 10.3 Multi-platform build có tác động đến kiểm thử

`docker buildx build --platform linux/amd64,linux/arm64 --push ...` có thể xây nhiều biến thể image và đẩy index tới registry nếu builder hỗ trợ. Unit test chạy ở build platform không mặc nhiên kiểm tra runtime target. Với bản phát hành quan trọng, cần thêm kiểm thử trên runner native của từng nền tảng hoặc môi trường kiểm thử đã được xác minh.

## 11. Bảo mật chuỗi cung ứng trong multi-stage build

### 11.1 Multi-stage giúp giảm thành phần runtime, nhưng không tự làm image an toàn

Khi chỉ copy binary/dist và production dependencies, runtime thường không chứa compiler, test framework hay source. Điều đó có thể làm giảm bề mặt tấn công, nhưng **không đảm bảo**:

- Artifact không có lỗ hổng logic.
- Runtime dependencies không chứa package bị tấn công.
- Base image không có CVE đã công bố.
- Build không sử dụng secret sai cách.
- Image được ký, có SBOM và provenance đáng tin.

Cần kiểm soát nguồn base image, khóa dependency, scan image cuối, xem quyền và cấu hình container (user, capabilities, network, volumes), và theo dõi bản vá.

### 11.2 Không đưa secret vào stage rồi cho rằng đã bị xóa

Ví dụ rủi ro:

```dockerfile
ARG REPOSITORY_TOKEN
RUN echo "$REPOSITORY_TOKEN" > /tmp/token
```

Ngay cả khi stage chứa token không được copy sang runtime, secret có thể lộ qua logs, metadata, registry cache được xuất hoặc các hệ thống build khác. Không sử dụng build args hoặc `ENV` để truyền secret nhạy cảm.

Ưu tiên BuildKit secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN --mount=type=secret,id=repo_token \
    /usr/local/bin/fetch-private-package --token-file /run/secrets/repo_token
```

Đây là mẫu cấu trúc: image minh họa phải thật sự có chương trình `fetch-private-package` mới chạy được. Trong một build thực, secret được cấp bởi CLI/CI với phạm vi tối thiểu và không in giá trị vào log.

Ngoài ra, **thay secret không tự làm cache key của RUN đổi**. Nếu output phụ thuộc credential/nguồn riêng, cần chiến lược invalidation an toàn mà không đưa secret vào cache metadata.

### 11.3 Kiểm soát cache bên ngoài

Cache registry có thể chứa các kết quả trung gian của build stage. Không coi việc “final image không có compiler” là đủ để an toàn khi **export cache của build stage** sang một nơi chia sẻ công khai. Cần đánh giá:

- Quyền ghi/đọc cache và độ tin cậy của branch/PR.
- Nội dung có thể được đưa vào cache của các stage trước.
- Chính sách retention và phân biệt môi trường production với CI không tin cậy.
- Provenance/attestation và khả năng kiểm chứng artifact cuối.
- Hạn chế cache poisoning từ job không được phê duyệt.

### 11.4 User và quyền filesystem của runtime

Không chỉ chọn base distroless/non-root; cần xác minh file, thư mục và cổng ứng dụng phù hợp:

```dockerfile
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests --chown=65532:65532 /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Bản build có thể thành công nhưng runtime lỗi nếu chương trình cần ghi `/app`, tạo socket hoặc đọc file thuộc quyền root. Hãy dùng volume/thư mục ghi được cấu hình thích hợp, không cấp quyền root bừa bãi chỉ để “chạy được”.

## 12. Đo hiệu quả tối ưu: không chỉ nhìn kích thước

### 12.1 Phân biệt bốn số đo

| Thước đo | Lệnh/công cụ quan sát | Điều cần tránh |
| --- | --- | --- |
| **Wall-clock build time** | Thời gian CI và `--progress=plain` | Không cộng mọi vertex vì BuildKit có thể song song |
| **Cache hit/miss** | Vertex `CACHED`/`DONE` | Không coi 100% cached là đúng khi dependency cần cập nhật |
| **Image size/layers** | `docker image ls`, `docker image inspect`, `docker image history` | Không đánh đồng kích thước trên disk với RAM runtime |
| **Sức khỏe runtime** | Chạy container, `docker logs`, healthcheck/metrics | Image nhỏ không đảm bảo app hoạt động ổn định |

Khi đổi từ Dockerfile một stage sang multi-stage, so sánh trước/sau trong điều kiện tương đương: cùng source, lockfile, target platform, builder/cache trạng thái tương đương và cách export image tương đương.

### 12.2 Kiểm tra bằng CLI

```bash
docker buildx build --progress=plain --target tests .
docker buildx build --progress=plain --target runtime --load -t app:runtime .
docker image ls app
docker image inspect app:runtime
docker image history app:runtime
```

`docker image history` có thể cho thấy các bước tạo image runtime nhưng **không trực tiếp chứng minh một bài test đã chạy trong lần build hiện tại**; phải xem BuildKit log/cổng CI và kết quả tương ứng.

Nếu image đã bị đẩy lên registry bằng `--push` thay vì `--load`, image có thể chưa có trong local image store; cần dùng công cụ registry/manifest phù hợp để inspect.

### 12.3 Phân tích thời gian compile và test

BuildKit có thể tái sử dụng một số kết quả và chạy các stage không phụ thuộc song song. Nếu thấy `RUN npm ci` tốn 90 giây mỗi lần, nguyên nhân có thể do builder mới, cache invalidation hoặc package install. Nếu `RUN npm test` tốn thời gian lớn, hãy xác định đó là unit test hay integration test; có thể tách test loại nặng sang CI với service thực, nhưng **đừng bỏ cổng chất lượng** chỉ để giảm thời gian build.

## 13. Compose và phân biệt build-time với runtime

Docker Compose có thể chỉ định build target:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      target: runtime
    image: example-api:demo
    ports:
      - "127.0.0.1:8080:8080"
```

- `build.target: runtime` chọn stage cần xuất thành image cho service.
- `image: example-api:demo` định danh image đầu ra theo cách Compose áp dụng.
- `ports` publish cổng từ host đến container trong ví dụ. Nếu Engine ở host từ xa, cổng published thuộc host chạy daemon.
- `docker compose build` xây image, `docker compose up -d` tạo/chạy container theo cấu hình; build các stage không tự tạo service đang chạy.

Nếu Dockerfile có target `tests`, bạn có thể dùng pipeline CI để build target test riêng. Không sửa Compose production để chạy test stage có compiler/source như một service production.

### 13.1 Một số trường hợp cần nhiều image từ cùng Dockerfile

Cùng repository có thể dùng một Dockerfile để tạo:

- `--target tests`: image/target có môi trường kiểm thử.
- `--target runtime`: image chạy ứng dụng được phát hành.
- `--target debug`: image phục vụ điều tra trong môi trường kiểm soát.

Cần đặt tag rõ ràng và chính sách push để tránh nhầm môi trường. Không cho hệ thống deploy tự chọn “image nào mới nhất” khi có các target khác nhau.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Runtime build thành công dù test cố tình lỗi | `runtime` không tham chiếu `tests`, CI không chặn phát hành | Kiểm tra DAG và `COPY --from=tests` hoặc sửa dependency CI |
| `COPY --from=build` báo `not found` | Sai tên stage, sai đường dẫn artifact hoặc bước build không sinh file | Xem `AS ...`, output build và `COPY` |
| Copy xong binary báo `no such file or directory` | Dynamic loader/shared library thiếu, shebang sai, kiến trúc khác | Kiểm tra liên kết động, platform và runtime base |
| `exec format error` lúc chạy | Artifact build cho CPU/OS khác target | Xác minh `TARGETOS/TARGETARCH`, `--platform`, image manifest |
| App chạy được trong build image nhưng runtime thất bại | Runtime thiếu CA, timezone, config, assets hoặc production deps | Kiểm tra dependencies được copy có chọn lọc |
| `npm ci --omit=dev` thất bại trong stage prod | Package lifecycle cần build tool/native deps | Kiểm tra script và ABI, điều chỉnh build native/dependency strategy |
| `go mod download` lặp lại sau sửa source | `COPY . .` đặt trước tải module hoặc cache không còn | Tách manifest/lockfile; kiểm tra builder/cache |
| Test chạy lâu, làm chậm mọi lần build | Unit test nặng hoặc integration test không phù hợp build stage | Đo timing, phân lớp test và đặt gate CI riêng khi cần |
| Stage `tests` không xuất hiện trong log | BuildKit bỏ qua stage không phụ thuộc | Đặt target tests hoặc tạo đường phụ thuộc từ runtime |
| Image cuối chứa compiler và code test | `FROM build AS runtime` hoặc copy quá rộng | Runtime từ base riêng; chỉ copy artifact |
| Build succeeds nhưng non-root không ghi được file | UID/GID và permission không phù hợp | `COPY --chown`, chuẩn bị writable dirs/volume |
| Remote builder không thấy cache local | Builder/driver khác hoặc runner tạm thời | Kiểm tra `docker buildx ls`, cache import/export |
| Không tìm thấy `go.sum` | Repo không có file nhưng Dockerfile COPY yêu cầu | Sinh checksum hợp lệ hoặc điều chỉnh stage theo repo thực |
| Image tag trôi làm build thay đổi bất ngờ | Base image/tag hoặc dependency đã cập nhật | Pin digest/lockfile, kiểm soát lịch update |
| Không chạy được `sh` trong distroless | Runtime không có shell | Debug ở stage khác hoặc dùng công cụ ngoài container |
| Integration test cần database nhưng stage test không có | Test cần dịch vụ ngoài mà Docker build không tự cung cấp | Tạo môi trường kiểm thử CI/Compose riêng, không nhúng DB vào runtime |
| Lỗi hết bộ nhớ khi compile/test | Builder thiếu RAM, concurrency cao | Theo dõi tài nguyên builder, tối ưu toolchain và giới hạn |
| Artifact test khác artifact đã phát hành | Pipeline build lại tag trôi hoặc dùng source/args khác | Theo dõi image digest, build provenance và promote cùng artifact |

### 14.1 Quy trình chẩn đoán ngắn

1. Chạy `docker buildx build --progress=plain --target runtime ...` để nhìn đồ thị stage được dùng.
2. Tìm **stage không được thực thi** nhưng lẽ ra phải có, đặc biệt `tests`.
3. Kiểm tra file artifact ở đường dẫn copy bằng cách build target compile/test và dùng phương pháp debug phù hợp; không chỉnh bừa runtime image.
4. Xem base image, runtime dependencies, quyền file và target platform khi lỗi chỉ xuất hiện sau khi chạy container.
5. Đối chiếu build logs với cache hit, lockfile và nguồn dependency khi test/compile không được cập nhật.
6. Tái chạy và đo trong điều kiện tương đương trước khi kết luận tối ưu thành công.

## 15. Nguyên tắc thiết kế một pipeline multi-stage bền vững

### 15.1 Chỉ rõ đầu ra mong đợi của mỗi stage

Trước khi viết Dockerfile, xác định hợp đồng:

| Stage | Điều kiện thành công | Artifact cần cho stage sau |
| --- | --- | --- |
| `dependencies` | Lockfile hợp lệ, package tải/cài đúng phiên bản | Module cache, `node_modules` hoặc môi trường build |
| `compile` | Build/compile trả exit 0, artifact tồn tại | Binary hoặc thư mục `dist` |
| `tests` | Các kiểm thử bắt buộc trả exit 0 | Artifact đã vượt qua test gate, bằng chứng CI |
| `runtime` | Copy đúng artifact, user/cmd/runtime deps hợp lệ | Image triển khai có thể chạy |

Viết hợp đồng giúp tránh stage `compile` vô tình copy file cũ, stage `tests` kiểm tra nhầm source hoặc runtime copy artifact không qua gate.

### 15.2 Tối ưu theo thứ tự tác động

1. **Đúng chức năng:** artifact được xây từ source/dependency kiểm soát.
2. **Đúng cổng chất lượng:** test và scan không bị bỏ qua.
3. **Đúng runtime:** có libraries, CA, assets, quyền và entrypoint phù hợp.
4. **Tái lập:** kiểm soát base/digest, lockfile, platform, build args.
5. **Nhanh:** cấu trúc COPY và cache BuildKit hiệu quả.
6. **Gọn:** chỉ giữ artifact/runtime dependencies cần thiết.
7. **Dễ vận hành:** log, metrics, healthcheck và phương án debug rõ ràng.

Đừng đưa tiêu chí “image nhỏ nhất” lên trước tính đúng đắn và khả năng phục hồi. Một image chỉ có binary nhưng thiếu certificate để kết nối TLS sẽ không hữu ích trong sản xuất.

### 15.3 Kiểm soát lỗi có chủ đích

Trong stage build/test, một lệnh thất bại cần làm build thất bại. Tránh:

```dockerfile
RUN npm test || true
```

Dòng này khiến build tiếp tục ngay cả khi test thất bại, làm cổng chất lượng trở nên vô nghĩa. Nếu có test được phép thất bại, ghi rõ phân loại và chính sách ở CI/reporting thay vì nuốt exit code một cách không kiểm soát.

## 16. Câu hỏi tự kiểm tra

1. **Multi-stage build là gì?** Một Dockerfile có nhiều giai đoạn bắt đầu bởi `FROM`, có thể chia sẻ artifact có chọn lọc để tạo image đầu ra.
2. **Stage và layer có phải một không?** Không. Stage là đơn vị tổ chức quá trình build; image/cache gồm các lớp và metadata theo cơ chế builder.
3. **`COPY --from=compile` có copy cả filesystem stage compile không?** Không, chỉ copy đường dẫn được yêu cầu; copy toàn bộ root là một lựa chọn riêng rất rủi ro.
4. **Vì sao cần đặt tên stage?** Tăng khả năng đọc và tránh phụ thuộc thứ tự số stage khi thêm/sửa Dockerfile.
5. **`--target tests` có thay đổi image runtime của production không?** Không; nó yêu cầu builder xây target tests. Production build cần target riêng và cổng phát hành phù hợp.
6. **Nếu runtime copy từ compile thay vì tests, có đảm bảo unit test chạy không?** Không. BuildKit có thể bỏ qua stage tests không cần cho target runtime.
7. **Mẫu Node.js nên cài devDependencies ở đâu?** Ở stage phục vụ build/test; runtime chỉ cần production dependencies và artifact.
8. **Sửa source nhưng không đổi lockfile có nên cài lại dependency không?** Không bắt buộc; tách COPY manifest để tận dụng cache.
9. **Cache mount có đồng nghĩa lệnh `RUN` được bỏ qua không?** Không. Cache mount giúp tool tái sử dụng nội dung khi RUN thực thi; `CACHED` là tái dùng kết quả của build step.
10. **Tại sao `COPY . .` trước `npm ci` dễ làm mất cache?** Vì mã nguồn hoặc file bất kỳ thay đổi làm thay đổi checksum COPY, kéo theo bước cài dependency.
11. **Test stage chạy trên BUILDPLATFORM có xác nhận binary TARGETARCH hoạt động không?** Không; cần smoke/integration test thực sự trên target platform.
12. **Vì sao `scratch` hoặc distroless có thể lỗi runtime dù build thành công?** Thiếu dynamic libraries, CA, shell, assets hoặc quyền cần thiết.
13. **Chỉ dùng multi-stage có bảo đảm secret không rò rỉ không?** Không; build logs, ARG/ENV, cache và registry vẫn có thể chứa dữ liệu nhạy cảm nếu thiết kế sai.
14. **Có nên copy toàn bộ `node_modules` từ stage build sang runtime không?** Thường không, vì chứa devDependencies và có thể không tương thích; cân nhắc stage production dependencies riêng.
15. **Khi integration test cần database, nên đặt ở đâu?** Thường trong CI/staging với các service thực, có cổng chất lượng chặn phát hành.
16. **Nếu build target runtime có `CACHED` ở stage tests, điều đó nói gì?** Builder tái sử dụng kết quả test stage theo cache key; không phải test vừa được thực thi lại.
17. **Cần giữ gì để tái lập image?** Base digest/phiên bản, manifest/lockfile, source commit, toolchain/platform, build args và provenance.
18. **Khi nào image runtime nên có compiler?** Chỉ khi workload thật sự cần compiler trong vận hành và đã đánh giá bảo mật; đa số ứng dụng đóng gói không cần.

**Ghi nhớ:** Tách **dependency → compile → tests → runtime** giúp Dockerfile dễ cache, dễ kiểm soát chất lượng và giảm thành phần không cần thiết trong image phát hành. Tuy nhiên, **stage chỉ được thực hiện khi nằm trên đường phụ thuộc của target**; muốn test bắt buộc, hãy để runtime phụ thuộc kết quả tests hoặc có cổng CI chặn phát hành thực sự. Tối ưu nhiều stage phải đi cùng lockfile, cache đáng tin, kiểm tra platform, bảo vệ secret và vận hành image cuối an toàn.

