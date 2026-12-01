# Build image, tối ưu cache và tổ chức multi-stage build

## Multi-stage build để tách môi trường biên dịch khỏi runtime

Multi-stage build là cách tổ chức Dockerfile thành nhiều build stage, mỗi stage bắt đầu bằng một chỉ thị `FROM`. Một stage có thể chứa compiler, SDK, package manager, source code và công cụ kiểm thử; stage cuối chỉ nhận những artifact cần thiết để chạy ứng dụng. Nhờ đó, image runtime không phải mang theo toàn bộ môi trường biên dịch, giúp giảm kích thước, giảm bề mặt tấn công và làm rõ ranh giới giữa quá trình tạo phần mềm với quá trình thực thi phần mềm.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Multi-stage build kết nối các nội dung đó ở bước tạo image: pipeline biên dịch trong một môi trường phù hợp, sau đó đóng gói artifact cùng đúng runtime dependency cần thiết để container chạy an toàn và nhất quán.

### 1. Vì sao cần tách build environment khỏi runtime?

Môi trường build và môi trường chạy thường có nhu cầu khác nhau.

| Môi trường build | Môi trường runtime |
|---|---|
| Compiler, SDK, build tool, package manager | Runtime cần để thực thi ứng dụng |
| Source code, test, header files, build cache | Binary, JAR, static assets hoặc artifact đầu ra |
| Công cụ debug và phân tích mã | Thư viện runtime và chứng thư cần thiết |
| Có thể cần quyền ghi để tạo artifact | Nên có filesystem và quyền tối thiểu |
| Thường lớn và thay đổi thường xuyên | Nên nhỏ, ổn định và dễ cập nhật |

Nếu dùng một image duy nhất cho cả hai giai đoạn, image cuối có thể chứa compiler, source code, cache dependency và công cụ không cần khi chạy. Những thành phần này làm tăng dung lượng tải xuống, dung lượng lưu trữ và số package cần vá. Chúng cũng có thể cung cấp thêm công cụ cho kẻ tấn công nếu ứng dụng bị xâm nhập.

Multi-stage build cho phép dùng image build đầy đủ ở stage đầu và một image runtime nhỏ hơn ở stage cuối. Chỉ những file được sao chép qua `COPY --from` mới được đưa vào filesystem của stage đích. Các stage trước không tự động trở thành một phần của image cuối.

### 2. Cấu trúc cơ bản của multi-stage build

Mỗi chỉ thị `FROM` bắt đầu một stage mới. Có thể đặt tên stage bằng `AS` và tham chiếu tên đó trong các chỉ thị sau:

```dockerfile
FROM build-image AS build
# Cài công cụ, chép source và tạo artifact

FROM runtime-image AS runtime
# Chỉ sao chép artifact cần để chạy
COPY --from=build /path/to/artifact /app/artifact
```

Ví dụ với ứng dụng Go:

```dockerfile
# Stage 1: biên dịch
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

# Stage 2: runtime
FROM alpine:3.20 AS runtime
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=10001:10001 /out/server /usr/local/bin/server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

Stage `build` sử dụng Go SDK và source code để tạo binary. Stage `runtime` bắt đầu từ một image mới, chỉ nhận binary đầu ra. Go SDK, source code và thư mục module cache không được đưa vào filesystem của image runtime.

Tên stage như `build` và `runtime` giúp Dockerfile dễ đọc, tránh phụ thuộc vào chỉ số stage. Có thể dùng `COPY --from=0` để tham chiếu stage đầu tiên, nhưng tên stage thường rõ nghĩa và ít bị ảnh hưởng khi thêm hoặc sắp xếp lại các stage.

### 3. Docker xử lý các stage như thế nào?

Một Dockerfile multi-stage được đọc theo thứ tự. Mỗi `FROM` tạo môi trường build mới với base image riêng. Các stage có thể độc lập hoặc kế thừa từ một stage trước bằng cách dùng tên stage trong `FROM`.

```mermaid
flowchart TD
    A[Source code] --> B[Stage build: SDK + compiler + dependencies]
    B --> C[Artifact: binary / JAR / static files]
    C --> D[Stage runtime: base image tối thiểu]
    D --> E[COPY --from=build]
    E --> F[Final image]
    F --> G[Container runtime]
```

Các khái niệm quan trọng:

- `FROM image AS name`: tạo stage mới từ base image và đặt tên cho stage.
- `COPY --from=name`: sao chép file hoặc thư mục từ filesystem của stage được chỉ định.
- `FROM previous-stage AS next-stage`: tạo stage mới dựa trên filesystem và cấu hình của stage trước, sau đó có thể bổ sung bước khác.
- `--target name`: yêu cầu builder dừng ở một stage cụ thể thay vì build stage cuối cùng.
- Stage không được stage cuối hoặc stage đích tham chiếu có thể không cần được build, tùy đồ thị phụ thuộc và target được chọn.

`COPY --from` chỉ sao chép đường dẫn được chỉ định. Nó không tự động mang theo các thư viện động, file cấu hình, CA certificates, timezone database hoặc runtime khác mà artifact cần. Người viết Dockerfile phải xác định dependency thực tế của chương trình và cung cấp chúng trong stage cuối.

### 4. Ví dụ Java: Maven build và JRE runtime

Ứng dụng Java thường cần JDK, Maven hoặc Gradle để biên dịch, nhưng khi chạy JAR chỉ cần Java Runtime tương thích. Multi-stage build tách hai môi trường đó:

```dockerfile
# Stage build: Maven và JDK
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Tải dependency trước để tận dụng cache khi source thay đổi
COPY pom.xml .
RUN mvn -B -q dependency:go-offline

# Biên dịch và đóng gói ứng dụng
COPY src ./src
RUN mvn -B -DskipTests package

# Stage runtime: chỉ dùng JRE
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN useradd --system --uid 10001 --no-create-home app
COPY --from=build --chown=10001:10001 \
  /workspace/target/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Stage build sử dụng Maven và JDK để resolve dependency và tạo JAR. Stage runtime sử dụng JRE, chỉ sao chép JAR cần chạy và thực thi dưới UID không đặc quyền. Image runtime không chứa Maven, compiler hoặc source code của ứng dụng.

Tên file JAR trong ví dụ là `/workspace/target/app.jar`; dự án thực tế có thể tạo tên file khác theo `artifactId` và `version`. Cần kiểm tra đầu ra build hoặc cấu hình Maven để dùng đúng đường dẫn.

Nếu ứng dụng Java cần font, timezone database, native library hoặc chứng thư CA bổ sung, phải cài hoặc sao chép các thành phần đó vào runtime image. JRE không đồng nghĩa với mọi dependency hệ điều hành mà ứng dụng có thể cần.

### 5. Ví dụ Node.js: dependency build và runtime

Ứng dụng frontend hoặc Node.js có thể cần compiler, package và dev dependencies trong giai đoạn build. Stage runtime chỉ cần output đã build và production dependencies.

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force
COPY --from=build /app/dist ./dist
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Stage build cài đầy đủ dependency để tạo output trong `dist`. Stage runtime cài production dependency và chỉ sao chép output cần thiết. Tùy ứng dụng, có thể cần sao chép thêm file template, migration, static assets hoặc generated files. Nếu ứng dụng frontend được phục vụ bằng web server tĩnh, stage runtime có thể dùng Nginx hoặc một web server nhỏ thay vì Node.js.

Lưu ý rằng `npm ci --omit=dev` trong stage runtime vẫn cần `package.json` và lockfile phù hợp. Nếu ứng dụng có native addon, runtime cần các thư viện hệ điều hành mà addon liên kết tới; chỉ sao chép `node_modules` từ stage build có thể không đủ nếu hai stage khác kiến trúc hoặc khác ABI.

### 6. Chọn runtime image phù hợp

Image runtime nên nhỏ và chỉ chứa thành phần cần thiết, nhưng không nên chọn image chỉ theo kích thước. Runtime image phải tương thích với artifact, libc, kiến trúc CPU, chứng thư, timezone và yêu cầu vận hành.

| Loại runtime image | Đặc điểm | Khi phù hợp |
|---|---|---|
| Full runtime image | Có shell, package manager và nhiều tiện ích | Ứng dụng cần thư viện hệ thống phổ biến hoặc gỡ lỗi trong môi trường kiểm soát |
| Slim/minimal image | Loại bỏ một số công cụ và package không cần thiết | Dịch vụ production muốn giảm dung lượng nhưng vẫn cần môi trường Linux quen thuộc |
| Distroless | Chỉ chứa runtime và dependency cần thiết, thường không có shell/package manager | Ứng dụng đã đóng gói tốt, có quy trình debug và quan sát từ bên ngoài |
| `scratch` | Filesystem rỗng, không có shell hay thư viện hệ điều hành | Binary tự chứa hoặc static binary đã kiểm tra dependency |

Với Go binary build static, có thể dùng `scratch`:

```dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" \
  -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
  /etc/ssl/certs/ca-certificates.crt
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
```

`scratch` không cung cấp shell, user database, CA certificates hoặc timezone data. Ví dụ sao chép CA bundle từ stage build để ứng dụng có thể xác minh TLS server certificate khi gọi HTTPS. Tùy workload, có thể cần thêm file timezone, dữ liệu locale hoặc cấu hình user. Cờ `CGO_ENABLED=0` chỉ phù hợp khi ứng dụng và dependency có thể build không dùng CGO; cần kiểm tra binary và hành vi thực tế.

Nếu ứng dụng cần libc hoặc native library, chọn runtime image tương thích như Alpine/musl hoặc Debian/glibc tùy artifact. Binary được build trên Alpine có thể không chạy trực tiếp trên image Debian hoặc ngược lại nếu phụ thuộc ABI khác nhau.

### 7. Sao chép đúng artifact và runtime dependency

`COPY --from` là ranh giới chuyển giao giữa build stage và runtime stage. Chỉ sao chép những gì tiến trình cần:

```dockerfile
COPY --from=build /out/server /usr/local/bin/server
COPY --from=build /out/static /app/static
COPY --from=build /out/config-default.yml /app/config-default.yml
```

Không nên sao chép toàn bộ thư mục build nếu trong đó có source code, cache, test report, credential hoặc toolchain không cần chạy. Đồng thời, không bỏ sót các file runtime như:

- Shared libraries mà binary liên kết động cần.
- CA certificate bundle nếu ứng dụng gọi HTTPS.
- Static assets, template, schema hoặc migration cần lúc chạy.
- File cấu hình mặc định không chứa secret.
- User/group hoặc thư mục mà tiến trình cần đọc/ghi.
- Runtime data như timezone database nếu ứng dụng sử dụng.

Có thể dùng `ldd` trên binary Linux có liên kết động để kiểm tra shared library dependency trong môi trường tương thích. Với binary static hoặc image `scratch`, cần xác minh bằng cách chạy thử trong chính runtime image. Không nên giả định lệnh `ldd` có sẵn trong image cuối; có thể kiểm tra ở stage build hoặc công cụ phân tích riêng.

### 8. Tổ chức stage dùng chung và stage kiểm thử

Multi-stage build không chỉ gồm build và runtime. Có thể tạo stage riêng cho lint, unit test, integration test hoặc đóng gói tài liệu. Các stage có thể dùng chung dependency đã cache:

```dockerfile
FROM golang:1.23-alpine AS base
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

FROM base AS test
RUN go test ./...

FROM base AS build
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

FROM alpine:3.20 AS runtime
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=10001:10001 /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

Có thể yêu cầu builder chạy stage test:

```bash
docker build --target test -t app:test .
```

Build target `runtime` không tự động phụ thuộc stage `test` trong ví dụ trên, vì vậy pipeline nên chạy test như một bước riêng hoặc thiết kế đồ thị stage sao cho artifact runtime phụ thuộc kết quả kiểm thử. Chỉ khai báo stage `test` không có nghĩa mọi lệnh `docker build` đều chạy test.

Nếu muốn buộc stage runtime phụ thuộc stage test, có thể thiết kế stage kế thừa hoặc sao chép một artifact marker từ test stage, nhưng cách đó cần được cân nhắc để tránh đưa file kiểm thử vào runtime. Trong CI/CD, thường rõ ràng hơn khi pipeline gọi `docker build --target test`, kiểm tra exit code, rồi build/publish target runtime.

### 9. Tối ưu cache trong multi-stage build

Docker build cache dựa trên instruction và các đầu vào liên quan. Tổ chức thứ tự `COPY` hợp lý giúp dependency layer được tái sử dụng khi source code thay đổi.

Ví dụ chưa tối ưu:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Mọi thay đổi trong source có thể làm mất cache của `COPY . .`, kéo theo bước `npm ci` phải chạy lại. Cách tổ chức tốt hơn:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
```

Dependency chỉ được cài lại khi manifest hoặc lockfile thay đổi. Thay đổi file source không cần thiết làm vô hiệu hóa cache dependency layer.

Với BuildKit, có thể dùng cache mount cho package manager:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
COPY . .
RUN npm run build
```

Cache mount lưu cache ngoài filesystem layer của image; dữ liệu cache có thể được tái sử dụng giữa các lần build trên builder hỗ trợ. Cache không phải artifact runtime và không được đưa vào image cuối nếu chỉ dùng làm cache mount.

### 10. Build arguments, platform và cross-compilation

Có thể dùng `ARG` để chọn phiên bản toolchain hoặc cấu hình build. Với BuildKit, các biến tự động như `BUILDPLATFORM`, `TARGETPLATFORM`, `BUILDARCH` và `TARGETARCH` giúp tạo binary đúng kiến trúc đích.

Ví dụ cross-compile Go:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.23-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/server ./cmd/server

FROM alpine:3.20 AS runtime
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Stage build chạy trên kiến trúc của builder để tận dụng compiler native, còn `TARGETOS`/`TARGETARCH` xác định binary được tạo cho nền tảng đích. Runtime stage cần được build cho cùng target platform theo cấu hình buildx. Với CGO hoặc dependency native, cross-compile phức tạp hơn và cần toolchain/cross compiler phù hợp.

Build đa kiến trúc:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/app:1.0 \
  --push .
```

Multi-platform build tạo manifest list/image index tham chiếu tới image phù hợp từng kiến trúc. Cần xác nhận binary, runtime image và native dependencies tương thích với mỗi platform được công bố.

### 11. Secret và dữ liệu nhạy cảm trong build stage

Build stage có thể cần token để tải dependency private hoặc truy cập registry. Không đưa token vào `ARG`, `ENV`, `COPY` hoặc lệnh ghi credential vào filesystem layer. Với BuildKit, dùng secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
```

Build với secret:

```bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t web-static:1.0 .
```

Secret mount chỉ cung cấp file cho instruction cần dùng, không tự trở thành layer của image. Tuy nhiên, lệnh build vẫn có thể vô tình in secret ra log hoặc sao chép nội dung secret vào artifact; cần bảo đảm script không làm điều đó. Multi-stage build giúp không đưa build tooling và file tạm vào runtime image, nhưng không tự xóa credential đã bị ghi vào layer build hoặc cache của builder.

### 12. Quyền người dùng và filesystem runtime

Stage runtime nên chạy với quyền tối thiểu. Tạo user không đặc quyền hoặc dùng UID/GID số phù hợp, sau đó bảo đảm file ứng dụng và thư mục cần ghi có quyền chính xác.

```dockerfile
FROM alpine:3.20 AS runtime
RUN addgroup -S app && adduser -S -G app -u 10001 app \
    && mkdir -p /var/lib/app \
    && chown -R app:app /var/lib/app

COPY --from=build --chown=app:app /out/server /usr/local/bin/server
USER app
VOLUME ["/var/lib/app"]
ENTRYPOINT ["/usr/local/bin/server"]
```

`USER` ảnh hưởng người dùng chạy các lệnh tiếp theo trong Dockerfile và tiến trình mặc định khi container chạy. Nếu ứng dụng cần ghi dữ liệu lâu dài, hãy gắn volume và quản lý owner/group tương ứng. Không nên dựa vào writable layer của container để lưu dữ liệu cần giữ qua việc xóa và tạo lại container.

Một số image distroless hoặc scratch không có tiện ích tạo user. Có thể đặt `USER 10001:10001` trực tiếp nếu ứng dụng không cần tra cứu username, nhưng cần kiểm tra quyền filesystem, group mapping và khả năng đọc thông tin user của thư viện ứng dụng.

### 13. Build target và sử dụng stage cho debug

Stage build có thể giữ lại compiler, shell và công cụ debug mà không đưa chúng vào image runtime. Trong lúc phát triển, có thể build target `build` hoặc `debug` để kiểm tra artifact:

```dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM build AS debug
RUN apk add --no-cache curl bind-tools
CMD ["sh"]

FROM alpine:3.20 AS runtime
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Build stage debug:

```bash
docker build --target debug -t app:debug .
```

Build stage runtime mặc định:

```bash
docker build --target runtime -t app:1.0 .
```

Không triển khai image debug vào production nếu nó chứa compiler, shell hoặc công cụ không cần thiết. Có thể dùng target debug trong môi trường kiểm thử được kiểm soát để chẩn đoán mà không làm phình image phát hành.

### 14. Các lỗi thường gặp khi tách build và runtime

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| Binary không chạy trong runtime image | Thiếu shared library hoặc sai libc/ABI | Kiểm tra dependency, build static nếu phù hợp hoặc chọn base runtime tương thích |
| Không tìm thấy file cấu hình | Chỉ sao chép binary mà bỏ file runtime cần thiết | Liệt kê artifact và bổ sung `COPY --from` đúng đường dẫn |
| HTTPS lỗi chứng thư | Runtime image tối giản không có CA bundle | Cài hoặc sao chép CA certificates cần thiết |
| Lỗi permission denied | UID runtime không có quyền đọc/ghi file hoặc thư mục | Dùng `COPY --chown`, tạo thư mục với owner đúng và kiểm tra volume permissions |
| Image cuối vẫn lớn | Sao chép cả thư mục build hoặc dùng base image runtime quá đầy đủ | Chỉ copy artifact cần thiết, chọn runtime phù hợp và kiểm tra layer size |
| Thay source làm cài dependency lại | `COPY . .` đặt trước bước cài package | Copy manifest/lockfile trước, cài dependency rồi mới copy source |
| Runtime thiếu tool debug | Chọn image tối giản không có shell/package manager | Dùng debug target hoặc công cụ debug bên ngoài, không thêm tool không cần vào production image |
| Stage runtime không nhận ARG | ARG được khai báo trong stage khác hoặc ngoài scope | Khai báo lại ARG trong stage cần sử dụng |
| Build target không chạy test | Stage test không nằm trong dependency graph của target | Chạy target test riêng trong CI hoặc thiết kế dependency rõ ràng |
| Binary sai kiến trúc | Build trên platform builder mà không chỉ định target | Dùng TARGETOS/TARGETARCH hoặc buildx multi-platform đúng cách |

### 15. Quy trình xây dựng multi-stage image trong CI/CD

Một quy trình thực tế có thể triển khai theo các bước:

1. **Chốt đầu vào build:** source revision, lockfile, base image version/digest và platform đích.
2. **Tạo build stage:** cài toolchain và dependency, dùng cache hợp lý, không đưa secret vào layer.
3. **Chạy kiểm thử:** lint, unit test và các kiểm tra cần thiết trước khi đóng gói runtime.
4. **Tạo artifact:** biên dịch binary, JAR hoặc static assets vào một thư mục output riêng.
5. **Tạo runtime stage:** chọn base image tương thích, chỉ copy artifact và runtime dependency cần thiết.
6. **Thiết lập bảo mật:** chạy non-root, giới hạn filesystem, tránh cài package và tool không cần thiết.
7. **Kiểm tra image cuối:** xác minh command, user, file, dependency, health check và khả năng khởi chạy.
8. **Đóng gói và phân phối:** gắn tag/version, push image và ghi nhận digest.
9. **Triển khai cùng artifact:** đưa cùng image digest qua staging và production, cấp cấu hình/secret riêng khi chạy.

Build stage và runtime stage nên được kiểm tra độc lập. Thành công ở bước biên dịch không bảo đảm runtime image đủ dependency; cần chạy smoke test trên chính image cuối, tốt nhất trong môi trường tương đương nơi triển khai.

### 16. Checklist thiết kế Dockerfile multi-stage

- [ ] Mỗi stage có nhiệm vụ rõ ràng và tên dễ hiểu.
- [ ] Toolchain, compiler, source và test dependency chỉ nằm ở stage cần chúng.
- [ ] Artifact được tạo ở đường dẫn xác định và được copy chính xác sang runtime.
- [ ] Runtime base image tương thích kiến trúc, ABI và dependency của artifact.
- [ ] CA certificates, timezone, native library và file runtime cần thiết đã được cung cấp.
- [ ] Runtime user không có quyền cao hơn yêu cầu của ứng dụng.
- [ ] Không đưa secret vào build argument, image layer hoặc log.
- [ ] Dependency cache được tổ chức để tận dụng khi source thay đổi.
- [ ] Stage test được gọi rõ ràng trong pipeline và không bị bỏ qua ngoài ý muốn.
- [ ] Image cuối đã được chạy thử, quét và kiểm tra trước khi push.
- [ ] Pipeline ghi nhận version, revision, platform và digest của artifact.

Multi-stage build tách môi trường tạo phần mềm khỏi môi trường thực thi bằng cách sử dụng nhiều stage trong cùng Dockerfile và chỉ chuyển artifact cần thiết sang stage cuối. Cách tổ chức này giúp image runtime nhỏ hơn, giảm công cụ và package không cần thiết, tận dụng cache tốt hơn và tạo ranh giới rõ giữa build với deploy. Hiệu quả chỉ đạt được khi runtime stage vẫn chứa đầy đủ dependency cần chạy, tương thích với artifact và được kiểm thử như chính image sẽ đưa vào production.
