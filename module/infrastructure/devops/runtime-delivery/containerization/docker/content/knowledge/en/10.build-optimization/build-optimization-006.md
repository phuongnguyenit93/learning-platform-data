# Giảm kích thước image mà vẫn giữ phụ thuộc cần lúc chạy

Một image Docker chứa cả compiler, package manager, source code, test, cache và log build có thể **chạy được** nhưng nặng, mất thời gian tải và mang thêm phần mềm không cần thiết vào production. Ngược lại, nếu cố làm image “nhỏ nhất có thể” bằng cách xóa thư viện, chứng chỉ hoặc dữ liệu hệ thống mà ứng dụng đang dùng, container có thể khởi động thất bại hoặc chỉ lỗi khi gặp một tình huống cụ thể.

Mục tiêu của tối ưu bản dựng không phải là xóa càng nhiều file càng tốt, mà là tạo một **runtime image đủ nhỏ, vẫn chứa toàn bộ phụ thuộc thực sự cần khi chạy** và có thể kiểm chứng bằng quy trình build, test và triển khai. Đây là một năng lực quan trọng trong module Docker khi làm việc với Dockerfile, BuildKit, cache, Docker Engine, Compose, giới hạn tài nguyên và an toàn chuỗi cung ứng.

> **Phạm vi:** Bài tập chạy trên Docker Engine/Docker Desktop với Linux container. Ví dụ Go sử dụng `golang:1.26-alpine` để build và `scratch` làm final stage; một số ví dụ Node.js/Python là mẫu tham khảo, cần được điều chỉnh theo dependency thực tế. Các lệnh chỉ thao tác với image/container do bài thực hành tạo.

## 1. Hiểu đúng kích thước image và phụ thuộc runtime

Image Docker được cấu thành từ **filesystem layers** và metadata cấu hình. Các image chia sẻ layer nền có thể dùng chung nội dung lưu trữ; khi kéo image từ registry, layer được tải và giải nén theo manifest. Một số khái niệm về kích thước dễ bị nhầm:

| Khái niệm | Thể hiện điều gì? | Không nên hiểu thành |
| --- | --- | --- |
| Kích thước image local qua `docker image ls` | Số liệu kích thước image theo cách Docker hiển thị | Chính xác số byte cần tải qua mạng ở mọi registry |
| `.Size` qua `docker image inspect` | Số liệu tổng kích thước image theo Docker API | Kích thước RAM thực tế ứng dụng dùng |
| `docker image history` | Các bước lịch sử/layer liên quan, kích thước ghi nhận | Một bản kê đầy đủ mọi file hoặc đủ để chứng minh image an toàn |
| Dung lượng BuildKit cache | Dữ liệu trung gian phục vụ **build nhanh hơn** | Dung lượng được đưa toàn bộ vào final image |
| Kích thước manifest/layer nén trên registry | Dữ liệu truyền khi pull theo platform, phụ thuộc nén/dedup | Luôn bằng kích thước file image hiển thị tại local |
| Writable layer/container data | Dữ liệu phát sinh khi container chạy | Nội dung mặc định được đóng gói vào image |

**Phụ thuộc lúc build** là những thứ chỉ cần để tạo artifact, chẳng hạn compiler, header C/C++, TypeScript compiler, test framework, package cache hoặc source code không cần cho quá trình vận hành.

**Phụ thuộc lúc chạy** là những thành phần cần khi tiến trình thực thi, ví dụ:

- Binary hoặc mã ứng dụng đã build, runtime/interpreter phù hợp, production dependencies.
- Thư viện động của hệ điều hành (`libc`, `libstdc++`, OpenSSL...), native module, runtime loader nếu chương trình liên kết động.
- CA certificates để xác thực HTTPS/TLS; dữ liệu timezone hoặc locale nếu code sử dụng.
- File mẫu/template, migration, font, asset tĩnh, cấu hình mặc định **không nhạy cảm** hoặc dữ liệu hệ thống cần thiết.
- Quyền truy cập file, thư mục có thể ghi và UID/GID phù hợp khi chạy non-root.

Tập hợp những gì chương trình **thực sự cần để chạy mọi luồng chức năng được hỗ trợ** thường được gọi một cách thực dụng là *runtime dependency closure*. Tối ưu là chuyển **đúng tập này** sang final image, không mang cả môi trường build theo.

```mermaid
flowchart TD
    A["Build context + Dockerfile"] --> B["Build stage: compiler, dev deps, toolchain, cache"]
    B --> C["Artifact cần chạy"]
    B --> D["Dev deps, source/test, cache, build tools"]
    C --> E["Final/runtime stage"]
    R["CA, runtime libs, assets, user/permissions"] --> E
    D -. "Không đưa vào final image" .-> X["Loại khỏi image phát hành"]
    E --> F["Test startup, TLS, DB, file, locale, graceful shutdown"]
    F -->|"Đạt"| G["Image phát hành"]
    F -->|"Thiếu phụ thuộc"| R
```

## 2. Những nguyên tắc giảm image size có hiệu quả thực tế

| Kỹ thuật | Lợi ích chính | Rủi ro nếu áp dụng máy móc |
| --- | --- | --- |
| **Multi-stage build** | Chỉ copy artifact và runtime dependencies từ builder sang image cuối | Bỏ sót thư viện động, assets, chứng chỉ, migration |
| Chọn base phù hợp (`slim`, Alpine, distroless, `scratch`) | Giảm package và bề mặt tấn công không cần thiết | Sai `glibc`/`musl`, thiếu shell/cert/locale |
| Cài **chỉ** package runtime cần thiết | Giảm kích thước và số package cần vá | Loại nhầm native libs, font, timezone hoặc TLS CA |
| `.dockerignore` | Giảm build context, tránh copy file không liên quan | Ignore nhầm file cần ở runtime |
| Gom cài đặt và xóa cache **trong cùng RUN** | Tránh giữ cache không cần trong layer | Xóa nhầm phần mềm runtime |
| Phân tách production và development dependencies | Không chuyển build/test tools vào runtime | Nhầm module runtime thành dev dependency |
| Cache mounts BuildKit | Tăng tốc rebuild mà không cần đưa cache package vào image | Nhầm tốc độ build với dung lượng image |
| Multi-stage + `COPY --from` có chọn lọc | Kiểm soát chính xác file đến final stage | Bỏ sót file data, symlink hoặc quyền sở hữu |

Một phép tối ưu **chỉ được tính là thành công** nếu (1) kết quả chạy đúng, (2) kích thước hoặc chi phí liên quan thực sự giảm theo phép đo, và (3) không tăng rủi ro bảo trì/bảo mật vượt mức chấp nhận.

### Vì sao xóa file ở layer sau không đủ?

Docker image ghi lại các thay đổi filesystem theo layer. Ví dụ **không tốt**:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*
```

Ở dạng này, cache được tạo trong instruction `RUN` đầu tiên có thể vẫn chiếm byte ở layer thấp hơn, dù đã bị “ẩn/xóa” ở layer sau. Cách tốt hơn:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Lưu ý `ca-certificates` ở đây chỉ là một ví dụ **package runtime thực sự cần** cho workload truy cập TLS. Không phải ứng dụng nào cũng cần cùng một danh sách package. Nếu không cần `curl` ở runtime, thay vì cài rồi xóa, **đừng cài nó vào final image**.

Một kỹ thuật tốt hơn nữa khi build có compiler và dependency lớn là **không đưa chúng vào final stage ngay từ đầu**, nhờ multi-stage build.

## 3. Multi-stage build: tách môi trường biên dịch và môi trường chạy

Mỗi lệnh `FROM` tạo một **stage**. Stage đầu có thể sử dụng image lớn với SDK và toolchain; stage cuối dùng base nhỏ hơn và chỉ nhận những file được `COPY --from=<stage>` chọn.

```mermaid
flowchart LR
    S["Stage build<br/>Go SDK + source + compiler"] -->|"COPY --from=build /out/server"| F["Stage runtime<br/>binary + CA certs"]
    S -->|"Không copy"| O["Compiler, source, cache, build tools<br/>không thuộc final image"]
    F --> D["docker run / deployment"]
```

**Nguyên tắc:** Final image chỉ chứa **artifact đã build** và mọi runtime dependency cần thiết; đừng đưa cả thư mục `/usr/local/go`, package cache hay test results từ builder sang final stage.

### 3.1. Bài lab có thể chạy: HTTP server Go tối giản

Trong **thư mục mới, trống** trên máy có Docker CLI, tạo file `main.go`:

```go
package main

import (
    "fmt"
    "log"
    "net/http"
)

func main() {
    http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        w.WriteHeader(http.StatusOK)
        fmt.Fprintln(w, "ok")
    })

    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", nil))
}
```

Vì source demo chỉ dùng **Go standard library**, lệnh build có thể nhận trực tiếp file `main.go` mà chưa cần `go.mod`. Ứng dụng thực tế thường dùng Go modules với `go.mod`/`go.sum` được quản lý và khóa phiên bản dependency.

Tạo `Dockerfile.naive` để thấy cách **một stage** giữ lại SDK:

```dockerfile
FROM golang:1.26-alpine
WORKDIR /src
COPY main.go .
RUN go build -o /server ./main.go
EXPOSE 8080
CMD ["/server"]
```

Build image này bằng:

```bash
docker build -f Dockerfile.naive -t build-lab:naive .
```

Image `build-lab:naive` chứa Go SDK, toolchain và nhiều nội dung cần cho **build**, dù khi container chạy chỉ cần chương trình `/server` và các thư viện/runtime phụ thuộc.

### 3.2. Dockerfile tối ưu với builder và scratch

Tạo file `Dockerfile` ở cùng thư mục:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
WORKDIR /src

# Bảo đảm có CA bundle để copy cho ứng dụng HTTPS khi cần
RUN apk add --no-cache ca-certificates

COPY main.go .
ARG TARGETOS
ARG TARGETARCH

# Demo dùng standard library, tắt CGO để tạo Linux binary tĩnh
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./main.go

FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt

# Tài khoản số; scratch không có /etc/passwd
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Giải thích những điểm quan trọng:

- `FROM --platform=$BUILDPLATFORM` chọn image builder trên kiến trúc của máy build; `TARGETOS`/`TARGETARCH` là build arguments do BuildKit cung cấp cho nền tảng đích. Kết hợp này hữu ích trong build đa kiến trúc.
- `CGO_ENABLED=0` phù hợp với ứng dụng Go thuần và thường tạo binary Linux **không phụ thuộc dynamic loader của libc**. Nếu dự án dùng C/C++/CGO hoặc native library, không thể đơn giản tắt CGO mà không thay đổi hành vi.
- `-trimpath` loại bỏ đường dẫn build khỏi một phần metadata của Go binary; `-ldflags="-s -w"` giảm symbol/debug data trong binary. Đổi lại, khả năng debug/symbolication có thể bị hạn chế; cần cân nhắc lưu debug symbols ở artifact riêng cho production.
- `FROM scratch` tạo final stage tối giản, **không có shell, libc, package manager hoặc file hệ thống mặc định**. Nó chỉ nhận những file được copy và metadata được khai báo.
- CA bundle được copy vì ứng dụng **có thể** cần xác minh TLS khi truy cập dịch vụ HTTPS. Endpoint demo chỉ trả `/health`, nhưng đây là ví dụ về một phụ thuộc dễ bị bỏ quên khi tối ưu image.
- `USER 65532:65532` khiến tiến trình chạy dưới UID/GID không phải root. Ứng dụng hiện tại chỉ lắng nghe cổng 8080 và không ghi vào root filesystem, nên không cần thư mục có quyền ghi đặc biệt.
- `EXPOSE 8080` mô tả cổng của ứng dụng, **không publish cổng ra host**. Khi chạy thử phải dùng `-p` nếu muốn gọi từ host.

Build và kiểm tra:

```bash
docker build -t build-lab:multi .

docker run -d --name build-lab-http \
  -p 127.0.0.1:18080:8080 \
  build-lab:multi

curl --fail http://127.0.0.1:18080/health
docker logs build-lab-http
docker rm -f build-lab-http
```

Kết quả mong đợi của `curl` là `ok` và HTTP status 200. Nếu host port `18080` bị chiếm, chọn cổng trống khác. Trong môi trường Docker Desktop, cơ chế port forwarding hoạt động qua nền tảng quản lý của Docker Desktop.

> **Điểm không được bỏ sót:** `scratch` chỉ phù hợp khi bạn đã **kiểm chứng** không cần dynamic loader và đã copy đầy đủ các file runtime cần thiết. Ví dụ Go tối giản không đồng nghĩa mọi ứng dụng Go hoặc ứng dụng viết bằng ngôn ngữ khác đều chạy được trên `scratch`.

## 4. Giữ đầy đủ phụ thuộc runtime: checklist theo loại workload

| Workload | Thứ thường chỉ cần khi build | Thành phần có thể cần khi chạy |
| --- | --- | --- |
| Go thuần, tắt CGO | Go SDK, `go build`, source và module cache | Binary, CA certificates nếu gọi HTTPS, timezone data nếu dùng timezone IANA |
| Go bật CGO | Compiler C, header, linker, SDK | Binary **và các thư viện động/loader** tương thích, có thể gồm `libc` |
| Node.js / TypeScript | TypeScript compiler, bundler, devDependencies, source TS | Node runtime, production `node_modules`, thư viện của native addons, file `dist`, assets |
| Python | Trình biên dịch C, build toolchain, package build/wheel cache, test dependencies | Python interpreter, runtime packages, extension modules và system shared libs tương ứng |
| Java | JDK, Maven/Gradle, source/test | JVM hoặc custom runtime phù hợp, JAR, keystore/cacerts, locale/timezone/agent tùy ứng dụng |
| Ứng dụng tạo PDF/ảnh | Tool build và source | Font, `fontconfig`, thư viện render/image nếu chương trình thực sự dùng |
| API giao tiếp TLS | Tool tải dependency khi build | CA trust store và thư viện crypto/TLS phù hợp |

**Đừng tự động copy tất cả `/usr/lib` từ builder**: cách đó làm tăng kích thước và khiến bạn không biết image cuối thực sự cần gì. Hãy kiểm tra dynamic dependencies (ví dụ `ldd`, `readelf` hoặc công cụ phù hợp trong **builder/debug stage**) và chỉ bổ sung các package runtime có lý do rõ ràng.

### 4.1. Alpine, slim, distroless và scratch không hoán đổi tự do

- **Alpine** thường nhỏ, sử dụng **musl libc**. Binary/native module được build cho **glibc** trên Debian/Ubuntu có thể không chạy được trên Alpine dù copy đủ file ứng dụng.
- **Debian/Ubuntu slim** thường có nền glibc, phù hợp với nhiều runtime và native module phổ biến; lớn hơn một số base cực nhỏ nhưng có thể tiết kiệm thời gian tích hợp, sửa lỗi.
- **Distroless** chỉ chứa môi trường runtime tối thiểu theo từng loại image. Thường không có shell hay package manager; chọn đúng biến thể runtime, kiến trúc, user và thư viện.
- **`scratch`** rỗng hoàn toàn; thích hợp với binary tĩnh và tập dữ liệu hệ thống được copy có chủ đích. Không có `/bin/sh`, không thể trông đợi `docker exec CONTAINER sh` hoạt động.

“Image nhỏ hơn” **không nhất thiết** “runtime phù hợp hơn”. Với workload có native library hoặc yêu cầu debug vận hành, image slim có thể là lựa chọn hiệu quả hơn scratch/distroless về tổng chi phí.

### 4.2. Các phụ thuộc dễ bỏ quên trong runtime tối giản

**CA certificates:** ứng dụng thực hiện HTTPS outbound thường cần CA trust store. Khi không có CA bundle, lỗi có thể chỉ xuất hiện khi gọi API đối tác: “certificate signed by unknown authority”. Với Go và Python/Node, chi tiết tìm chứng chỉ tùy runtime và môi trường.

**Timezone / locale:** một số thư viện cần dữ liệu vùng IANA và locale; môi trường chỉ có UTC có thể đủ cho dịch vụ đơn giản nhưng không đủ cho chức năng tính lịch theo múi giờ. Go có thể dùng `time/tzdata` hoặc copy dữ liệu timezone; lựa chọn tùy thiết kế ứng dụng.

**Thư viện động:** lỗi `no such file or directory` khi chạy một binary **có tồn tại** đôi khi là do **dynamic loader** hoặc shared library bị thiếu, không phải do đường dẫn file ứng dụng sai.

**Assets:** file template, static assets, SQL migrations, schema, fonts hoặc chứng chỉ không tự đi theo một binary/chỉ thư mục `dist`. Nếu runtime có thao tác đọc các file đó, phải copy chúng và kiểm thử chức năng liên quan.

**Quyền ghi:** môi trường chạy non-root thường không ghi được vào `/`, `/app` hoặc thư mục do root sở hữu. Đặt thư mục ghi dữ liệu ở volume hoặc tạo directory có owner/quyền thích hợp; không chuyển về root chỉ để né lỗi.

## 5. Mẫu Node.js: build bằng devDependencies, chạy bằng production dependencies

Với TypeScript hoặc bundler, bộ phụ thuộc dùng để build **khác** bộ phụ thuộc dùng khi chạy. Có thể dùng hai hoặc ba stage, ví dụ một project có `package-lock.json`, script `build` tạo `dist/server.js` và package runtime khai báo đúng trong `dependencies`:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build
RUN npm prune --omit=dev

FROM node:24-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build --chown=node:node /app/package.json ./package.json
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

Đây là **mẫu cần điều chỉnh theo project**, không phải ví dụ chạy độc lập nếu chưa có source, package scripts và lockfile.

- Build stage cần cả devDependencies để chạy TypeScript compiler/bundler; `npm prune --omit=dev` bỏ những package được đánh dấu chỉ dùng phát triển khỏi `node_modules` trước khi copy sang runtime.
- Stage runtime vẫn cần **Node.js**; không thể đổi sang `scratch` chỉ vì đã tạo `dist/server.js`, trừ khi thực sự tạo được artifact độc lập không cần Node.
- Nếu ứng dụng đọc templates, `public/`, migrations hoặc configuration files ở runtime, cần thêm `COPY --from=build` cho những path đó.
- Nếu project dùng native addons, builder và runtime phải có **ABI, kiến trúc và thư viện hệ thống tương thích**. Dùng cùng họ base (`bookworm-slim`) ở hai stage giảm một loại mismatch; không đảm bảo mọi native dependency đều có mặt.
- Việc đặt production module vào `devDependencies` là lỗi khai báo package, **không phải lý do để copy cả devDependencies** vào image cuối.

Một biến thể làm rõ tập dependency là stage `deps` chỉ chạy `npm ci --omit=dev` và copy production `node_modules` từ stage đó sang runtime. Cách này có thể dễ review hơn `npm prune`, nhưng cũng cần đảm bảo native modules khớp kiến trúc/runtime và lockfile.

## 6. Python và native dependencies: không copy một virtualenv mù quáng

Một kỹ thuật thường dùng là build Python wheels trong builder, rồi cài **chỉ** wheels và runtime libraries cần thiết vào Python slim runtime:

```dockerfile
# syntax=docker/dockerfile:1
# Ví dụ phác thảo cho project có requirements.txt
FROM python:3.13-slim-bookworm AS wheels
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels,ro \
    pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt
COPY src/ ./src/
CMD ["python", "-m", "src"]
```

Ví dụ trên giả định các wheels có thể được tạo bằng môi trường build đang có và `src` là Python package có entrypoint phù hợp. Nếu requirements có package cần C headers/compiler, builder có thể phải cài thêm build dependencies; nếu wheel chứa extension `.so` liên kết tới thư viện hệ thống, runtime vẫn cần **những runtime shared libs đó**. Cache và wheel artifacts được giữ ở stage `wheels`; BuildKit dùng **bind mount từ stage đó chỉ trong lúc cài đặt**, nên bản thân kho wheel không trở thành layer dữ liệu của final image. `pip install --no-cache-dir` chỉ hạn chế pip cache, không tự xóa binary dependencies hoặc source cần thiết.

**Tránh lỗi hay gặp:** copy nguyên `venv` từ Debian sang Alpine, đổi phiên bản Python giữa các stage hoặc copy interpreter không tương thích. Path, kiến trúc, ABI và native libs có thể khiến import thất bại. Mẫu nhiều stage phải được kiểm thử bằng chính image cuối trên môi trường mục tiêu.

## 7. Tối ưu build context, cache và lớp dữ liệu

### 7.1. Giảm dữ liệu đầu vào với .dockerignore

Tạo `.dockerignore` ở build context để không gửi các file không liên quan:

```dockerignore
.git
**/*.log
node_modules
.venv
__pycache__
coverage
dist
build
.env
.env.*
tmp
```

Các pattern cần phù hợp với dự án; nếu ứng dụng **cần** file `dist` đã có sẵn trong build context, đừng ignore nó. Nếu runtime cần asset trong thư mục `build`, hãy bảo đảm asset được tạo từ builder hoặc được copy đúng cách.

`.dockerignore` giảm context truyền cho builder và giảm khả năng vô tình đưa file nội bộ vào image. Nhưng **nó không đảm bảo image cuối luôn nhỏ**: chỉ có các bước `COPY`/`ADD` và output build thực sự tạo dữ liệu mới trong layer.

### 7.2. Sắp xếp Dockerfile để tận dụng cache

Trong project Node.js, nên copy manifest/lockfile, cài dependencies, rồi mới copy source:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
```

Thay đổi source không liên quan đến dependency thì có cơ hội tái sử dụng bước `npm ci`. Cache là công cụ **giảm thời gian build**, không đồng nghĩa mọi cache đều được chứa trong final image. Trong multi-stage, file cache và toolchain của builder có thể còn ở kho cache của BuildKit nhưng **không đi vào filesystem runtime image**.

### 7.3. BuildKit cache mounts

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
```

Cache mount giúp tải lại package nhanh hơn giữa các lần build cùng builder, nhưng nội dung cache mount **không mặc nhiên được copy vào image**. Với builder mới trên CI, cache có thể trống; tính đúng đắn của build không được phụ thuộc vào nội dung cache có sẵn.

Với Go, có thể dùng cache mount tới `/go/pkg/mod` và `/root/.cache/go-build`; điều này hữu ích với project có modules. Với `apt`, cache có thể cần `sharing=locked` để tránh xung đột giữa các build đồng thời.

### 7.4. Đừng thêm rồi xóa file lớn trong các layer khác nhau

**Ví dụ sai mục tiêu tối ưu:**

```dockerfile
COPY large-test-fixtures/ /fixtures/
RUN npm run build
RUN rm -rf /fixtures
```

Nội dung fixture có thể vẫn tồn tại trong layer của lệnh `COPY`, dù ở filesystem cuối không nhìn thấy. Nếu fixture chỉ cần để kiểm thử/build, nên dùng multi-stage và chỉ copy artifact sang runtime; hoặc sử dụng BuildKit bind mount cho dữ liệu đầu vào tạm phù hợp.

**Lưu ý:** Gộp mọi lệnh thành một `RUN` thật dài không phải mục tiêu tự thân. Ưu tiên ranh giới layer dễ cache, dễ audit, đồng thời tránh ghi dữ liệu thừa vào image cuối.

## 8. Đo lường trước và sau tối ưu

Đừng tuyên bố một cách tối ưu tiết kiệm bao nhiêu MB khi chưa đo. Với hai image của bài lab Go:

```bash
docker image ls build-lab

docker image inspect --format 'name=build-lab:naive size={{.Size}} bytes' build-lab:naive
docker image inspect --format 'name=build-lab:multi size={{.Size}} bytes' build-lab:multi

docker image history --no-trunc build-lab:naive
docker image history --no-trunc build-lab:multi
```

Cần quan sát **chênh lệch đo được** thay vì suy rằng `scratch` có kích thước bằng 0: final image còn chứa binary và CA bundle. Số byte thay đổi theo phiên bản base, kiến trúc CPU, toolchain, compiler flags và source.

| Chỉ số | Cách đo | Câu hỏi trả lời |
| --- | --- | --- |
| Image size local | `docker image ls` hoặc `image inspect .Size` | Image cuối có nhỏ hơn không? |
| Layer / history | `docker image history` | Bước nào có thể thêm nhiều dữ liệu? |
| Build cache | `docker buildx du` (nếu có Buildx builder phù hợp) | Bao nhiêu dung lượng đang dành cho build cache, **khác final image**? |
| Build duration | Đo thời gian qua CI/build logs của cùng environment | Tối ưu có làm build chậm hơn quá mức không? |
| Thời gian pull | Đo thời gian pull trong mạng/registry tương tự | Có cải thiện truyền tải và startup trong thực tế không? |
| Kết quả runtime | HTTP test, logs, healthcheck, integration test | Image mới có còn chạy đúng không? |

Image nén trên registry có thể khác đáng kể số liệu local. Khi dùng multi-platform image, hãy đo **đúng platform** được deploy và xem cấu trúc manifest/layers nếu so sánh chi phí pull.

## 9. Kiểm thử runtime dependency trước khi phát hành

Một image nhỏ mà chỉ chạy được lệnh `--help` thì chưa đủ để phát hành. Nên kiểm tra qua đúng **final image**, với biến môi trường và giới hạn tài nguyên tương tự production.

| Nhóm kiểm tra | Kịch bản nên có | Lỗi phát hiện |
| --- | --- | --- |
| Startup | Chạy CMD/ENTRYPOINT, xem exit code và log | Thiếu interpreter/loader, file sai path, permission denied |
| Endpoint | Gọi HTTP/health/CLI command chính | Sai port, binary lỗi, config thiếu |
| HTTPS/TLS | Gọi endpoint TLS kiểm thử hợp lệ | Thiếu CA certificates hoặc TLS library |
| Database / native libs | Thực hiện query hoặc gọi chức năng dùng C extension | Thiếu `libpq`, `libstdc++`, ABI không tương thích |
| Assets/templates | Render trang, PDF, template, migration | Thiếu font, static files, schema |
| Timezone/locale | Xử lý timestamp ở timezone yêu cầu | Thiếu IANA timezone data/locale |
| Non-root / read-only | Chạy UID không phải root và mount read-only khi có yêu cầu | Không có thư mục ghi, quyền file không hợp lệ |
| Shutdown | Gửi SIGTERM/stop, quan sát cleanup | PID 1 không nhận tín hiệu, mất dữ liệu |
| CPU/memory | Dùng giới hạn tài nguyên phù hợp | OOM hoặc cấu hình không thích hợp |

Với image `scratch` hoặc distroless không có shell, `docker exec CONTAINER sh` không hoạt động. **Đừng thêm shell vào production image chỉ để debug**: dùng log, HTTP probe, metrics, công cụ trên host hoặc tạo debug stage riêng từ builder để kiểm tra filesystem/binary.

### Một quy trình quyết định

```mermaid
flowchart TD
    A["Đề xuất bỏ package / đổi base"] --> B["Biết package hoặc file đó dùng khi nào?"]
    B -->|Chưa| C["Đọc tài liệu app, kiểm tra dependency và đo"]
    C --> B
    B -->|Có| D["Build final image và đo .Size"]
    D --> E["Test toàn bộ đường chạy runtime quan trọng"]
    E -->|"Thiếu dependency"| F["Thêm đúng thành phần runtime cần thiết"]
    F --> D
    E -->|"Đạt"| G["Đánh giá bảo mật, vận hành và chi phí"]
    G --> H["Ghi nhận kết quả và phát hành"]
```

## 10. Bảo mật chuỗi cung ứng và khả năng bảo trì

Giảm số package thừa thường giảm thành phần phải theo dõi/vá và có thể giảm bề mặt tấn công. Nhưng **kích thước nhỏ không tự chứng minh image an toàn**; một binary 10 MB vẫn có thể chứa lỗ hổng, còn image lớn có thể cần package runtime hợp lệ.

- Chọn base từ nguồn đáng tin cậy và cập nhật theo quy trình; cân nhắc **pin digest** để build có thể truy vết. Tag mutable (kể cả tag phiên bản ngắn) có thể đổi theo thời gian.
- Khóa phiên bản dependency bằng lockfile/module checksum và dùng CI để kiểm chứng nguồn gốc artifact; có thể tạo SBOM và kiểm tra CVE theo chính sách tổ chức.
- Đừng đưa secret vào `ARG`, `ENV` hay `COPY` rồi xóa ở layer sau. Dùng **BuildKit secret mounts** và giải pháp secret runtime phù hợp. Secret trong layer hoặc build logs có thể tiếp tục bị lộ.
- Copy artifact có chọn lọc và dùng `COPY --chown` / `USER` khi cần; không lạm dụng quyền root để sửa lỗi permission.
- Tách debug/test tools khỏi image phát hành bằng stage riêng và `docker build --target` nếu cần. Giữ CI tests thực thi trên image cuối, không chỉ kiểm thử builder.
- Giữ cách rollback rõ ràng. Khi base image được đổi từ `glibc` sang `musl` hoặc từ full sang scratch, phải coi đây là thay đổi runtime cần kiểm thử chứ không chỉ là tối ưu kích thước.

## 11. Tình huống lỗi thường gặp khi tối ưu quá tay

| Triệu chứng | Nguyên nhân cần xét | Hướng xử lý |
| --- | --- | --- |
| `exec /server: no such file or directory` dù file tồn tại | Thiếu dynamic loader, sai CPU architecture hoặc ELF interpreter | Kiểm tra `file`/`readelf`/`ldd` ở builder/debug stage, chọn runtime base phù hợp |
| `error while loading shared libraries` | Thiếu thư viện động | Cài đúng runtime libraries hoặc build static nếu khả thi |
| Node `Cannot find module ...` | `npm prune --omit=dev` xóa dependency thực sự dùng khi chạy | Khai báo package ở `dependencies`, kiểm tra entrypoint và runtime imports |
| Python `ImportError` / `libXYZ.so not found` | Wheel/native extension cần system library hoặc Python ABI khớp | Kiểm tra thư viện và phiên bản interpreter giữa các stage |
| HTTPS báo `certificate signed by unknown authority` | Thiếu CA bundle, sai CA trust/SSL config | Copy/cài đúng CA certificates; kiểm tra TLS chain và chính sách CA |
| Chỉ lỗi tính ngày giờ ở múi giờ địa phương | Thiếu timezone database/locale | Bổ sung dữ liệu cần thiết hoặc dùng cơ chế timezone của runtime |
| Không xuất được PDF hoặc font thay đổi | Thiếu font/config renderer | Đưa đúng font và runtime libs của thư viện render |
| `permission denied` sau `USER` non-root | File do root sở hữu, thư mục không ghi được, volume khác quyền | Kiểm tra UID/GID và path; thay ownership lúc build, cấp volume đúng quyền |
| `docker exec ... sh` thất bại | Runtime dùng `scratch`/distroless, không có shell | Dùng logs, probes hoặc debug stage thay vì đưa shell vào image chỉ để điều tra |
| Image local nhỏ nhưng pull vẫn chậm | Cấu trúc layer/registry, nén, tốc độ mạng hoặc kiến trúc đích | Đo image nén thực tế và pull path, kiểm tra cache/dedup |
| Image không giảm dù xóa cache trong RUN sau | File đã nằm trong layer trước | Dọn trong **cùng RUN** hoặc multi-stage để loại khỏi final image |

## 12. Thực hành tổng hợp và câu hỏi tự đánh giá

### Bài thực hành

1. Tạo `main.go`, `Dockerfile.naive` và `Dockerfile` như mục 3. Build hai image `build-lab:naive` và `build-lab:multi`.
2. Dùng `docker image inspect` lấy `.Size` và `docker image history` để so sánh; ghi số byte thực tế thay vì dùng ước lượng.
3. Chạy image multi-stage, gọi `http://127.0.0.1:18080/health`, xem log và xác minh trả `ok`.
4. Thử build một biến thể final `scratch` **không copy CA bundle**. Dự đoán ứng dụng demo có còn phục vụ `/health` không; giải thích vì sao kiểm tra đó **chưa chứng minh** HTTPS outbound còn hoạt động.
5. Dùng một môi trường có thể kiểm soát, bổ sung kiểm thử HTTPS/TLS hoặc tính toán timezone. So sánh lỗi trước/sau khi bổ sung runtime data cần thiết.
6. Xem một Dockerfile thực tế của dự án học tập; đánh dấu dependency **build-only** và **runtime-needed**. Đề xuất tách stage, `.dockerignore` và các bài test xác nhận không bỏ sót phụ thuộc.

### Câu hỏi suy luận

1. Vì sao chỉ nhìn số dòng `docker image history` không đủ để biết image chứa package nào và package nào thực sự cần khi chạy?
2. Tại sao xóa `/var/lib/apt/lists` trong **RUN sau** có thể không giảm kích thước layer trước?
3. Với Go bật CGO, có nên luôn dùng `scratch` không? Cần kiểm tra những thông tin nào?
4. Vì sao Node.js đã `npm run build` vẫn có thể cần `node_modules` khi chạy? Tình huống nào có thể chạy mà không cần nhiều module runtime?
5. Kết quả `docker buildx du` lớn có đồng nghĩa final image to không? Giải thích điểm khác nhau giữa build cache và runtime image.
6. `.dockerignore` có thể giúp tăng tốc và giảm rủi ro lộ secret thế nào, và tại sao không được xem đó là biện pháp bảo vệ bí mật duy nhất?
7. Một image nhỏ hơn nhưng làm API HTTPS lỗi và không tạo được PDF có được xem là “tối ưu” không? Vì sao?
8. Khi đổi runtime base từ `debian:slim` sang Alpine, loại không tương thích nào có thể xảy ra với native modules?

### Dọn tài nguyên của bài lab

Sau khi hoàn tất, chỉ xóa các image/container **được tạo riêng cho bài học**:

```bash
docker rm -f build-lab-http
docker image rm build-lab:naive build-lab:multi
```

Nếu container đã được xóa ở mục 3, `docker rm -f` có thể báo container không tồn tại; khi đó chỉ cần xóa những đối tượng còn có thật. Không dùng `docker system prune` hoặc xóa volume khác trên host dùng chung để dọn bài tập.

## Tài liệu tham khảo

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): các `FROM` stage và `COPY --from` để chỉ giữ artifact cần thiết.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): chọn base, giảm package thừa, pin phiên bản và bảo trì image.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): thứ tự layer, `.dockerignore`, BuildKit cache mounts và external build cache.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `COPY`, `ARG`, `USER`, multi-stage và `--mount`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): cấp secret trong build mà không phải đưa trực tiếp vào image.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): quan sát lịch sử các bước/layer của image.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): đọc metadata và kích thước image.
- [Docker Docs — Image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/): cơ chế layer và ảnh hưởng đến kích thước image.
