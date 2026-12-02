# Multi-stage build tách môi trường biên dịch khỏi môi trường chạy

Khi đóng gói một ứng dụng vào Docker image, môi trường **biên dịch** và môi trường **chạy** thường cần những thứ khác nhau. Để build một chương trình Go, ta cần Go compiler và bộ công cụ build; để chạy executable đã biên dịch, có thể chỉ cần chính executable đó cùng một số tài nguyên hệ thống. Với ứng dụng Java, build có thể cần Maven và JDK, còn runtime có thể chỉ cần JRE. Với frontend, build cần Node.js và dependency phát triển, nhưng runtime chỉ cần các tệp tĩnh và một web server.

**Multi-stage build** cho phép mô tả các môi trường đó trong **cùng một Dockerfile**, bằng nhiều chỉ thị `FROM`. Mỗi `FROM` mở đầu một *stage* có filesystem và cấu hình riêng; ta có thể lấy artifact từ stage build bằng `COPY --from=...`, sau đó tạo image runtime chỉ chứa những gì thực sự cần thiết.

Bài thuộc chương **Build đa giai đoạn** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nắm vững multi-stage build giúp thiết kế image nhỏ, giảm dependency lúc chạy, tối ưu Dockerfile/BuildKit và cache, kiểm soát user/quyền, giảm bề mặt tấn công của chuỗi cung ứng, đồng thời dễ chẩn đoán lỗi khi triển khai bằng Docker Engine hoặc Docker Compose.

## 1. Vấn đề của bản dựng một giai đoạn

Xét Dockerfile Go theo kiểu đơn giản:

```dockerfile
FROM golang:1.24-alpine
WORKDIR /app

COPY go.mod main.go ./
RUN go build -o /app/server .

EXPOSE 8080
CMD ["/app/server"]
```

Mục đích của image là chạy `/app/server`. Tuy nhiên, vì image cuối được tạo từ `golang:1.24-alpine`, nó còn bao gồm Go toolchain, những thành phần nền được image Go cung cấp và dữ liệu sinh ra khi build tùy cách tổ chức các bước. Những thứ đó có thể không cần trong quá trình vận hành server.

Các hệ quả thường gặp:

- **Kích thước phân phối:** image phải chứa nhiều thành phần build không tham gia thực thi ứng dụng, nên có thể mất nhiều dung lượng tải, lưu trữ hoặc truyền giữa các hệ thống.
- **Thành phần và lỗ hổng:** compiler, build utilities và dependencies thừa làm tăng tập phần mềm cần theo dõi và vá lỗi. Giảm thành phần giúp giảm bề mặt tấn công, nhưng **không bảo đảm image đã an toàn**.
- **Khó xác định boundary:** cache tải gói, source code, output trung gian và runtime nằm chung trong filesystem của image.
- **Khó kiểm soát quyền:** nhiều build step cần quyền ghi hoặc công cụ mạnh, trong khi runtime thường chỉ cần quyền tối thiểu.
- **Khó kiểm soát secret:** nếu quy trình build xử lý credential không đúng, secret có thể xuất hiện trong layer, metadata hoặc build cache.

Có thể tạo các image riêng và sao chép artifact thủ công, nhưng workflow đó khó đồng bộ và dễ khác nhau giữa máy developer với CI. Multi-stage build đưa các bước vào **một Dockerfile khai báo được**, dễ tái hiện hơn và tận dụng backend BuildKit.

## 2. Kiến trúc multi-stage: nhiều FROM, một artifact runtime

Ví dụ khái niệm:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

```mermaid
flowchart LR
    A["Build context<br/>go.mod, main.go"] --> B["Stage build<br/>golang + compiler"]
    B -->|"go build"| C["/out/server"]
    C -->|"COPY --from=build"| D["Stage runtime<br/>scratch + /server"]
    D --> E["Image phát hành<br/>không mang toàn bộ toolchain"]
```

Hai stage có nhiệm vụ khác nhau:

| Giai đoạn | Base image | Thành phần cần có | Mục tiêu |
| --- | --- | --- | --- |
| `build` | `golang:1.24-alpine` | Go compiler, mã nguồn, dependency, công cụ build | Tạo file thực thi |
| `runtime` | `scratch` (nền rỗng) | File `/server` đã được biên dịch | Chạy chương trình |

Khi build **stage cuối** (hoặc chỉ rõ target `runtime`), image kết quả chứa filesystem tạo ra bởi stage runtime và những gì nó nhận qua `COPY --from`; **không tự mang toàn bộ filesystem, compiler hoặc cache của stage build**. Tuy vậy, cache/layer trung gian **có thể vẫn tồn tại trong builder hoặc registry cache**. Việc chúng không nằm trong image runtime không đồng nghĩa chúng đã bị xóa hoàn toàn ở mọi nơi.

### 2.1. Những điều multi-stage làm và không làm

| Multi-stage giúp | Multi-stage không tự bảo đảm |
| --- | --- |
| Phân tách toolchain khỏi runtime | Image chắc chắn nhỏ nhất, vì vẫn có thể copy quá nhiều artifact |
| Giảm số thành phần runtime cần duy trì | Không tồn tại CVE hoặc lỗi ứng dụng |
| Sao chép artifact giữa các stage trong cùng Dockerfile | Secret không lộ trong cache, history, log, artifact |
| Dùng stage theo mục tiêu build/test/debug | Bước kiểm thử đã chạy nếu target không phụ thuộc chúng |
| Tận dụng cache và đồ thị phụ thuộc của BuildKit | Mọi bước luôn được chạy song song hoặc build luôn nhanh hơn |
| Đặt user, workdir, env, entrypoint riêng cho runtime | Container được triển khai với quyền an toàn nếu Compose/`docker run` ghi đè tùy tiện |

Điều cốt lõi không phải **số lượng `FROM`**, mà là **chọn ranh giới artifact**: stage build tạo ra sản phẩm gì và stage runtime chỉ nhận phần nào trong số đó.

## 3. Cú pháp quan trọng: FROM AS, COPY --from và --target

### 3.1. Đặt tên stage bằng AS

```dockerfile
FROM golang:1.24-alpine AS build
# ...

FROM alpine:3.21 AS runtime
# ...
```

`AS build` và `AS runtime` đặt **tên tham chiếu cho stage**. Tên không phải tên image được đưa lên registry và cũng không phải tên container.

Có thể tham chiếu stage bằng **chỉ số** (stage đầu là `0`, stage thứ hai là `1`), ví dụ `COPY --from=0`. Tuy nhiên, tên stage dễ hiểu và ít bị lỗi khi thêm, xóa hoặc đổi thứ tự các stage trong Dockerfile:

```dockerfile
COPY --from=build /out/server /usr/local/bin/server
```

Nên dùng tên có ý nghĩa như `deps`, `build`, `test`, `runtime` hoặc `debug`, tránh tên trùng nhau hoặc quá mơ hồ.

### 3.2. COPY --from lấy nguồn ở đâu?

Cú pháp:

```dockerfile
COPY --from=TEN_STAGE /duong/dan/nguon /duong/dan/dich
```

Ví dụ:

```dockerfile
FROM alpine:3.21 AS build
WORKDIR /src
RUN mkdir -p /out && echo 'hello' > /out/message.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=build /out/message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
```

Ở đây:

- **Nguồn** `/out/message.txt` nằm trong filesystem của stage `build`, và đường dẫn được giải quyết từ **gốc filesystem của nguồn**, không tự tính từ `WORKDIR /src`.
- **Đích** `./message.txt` nằm trong stage `runtime`, được giải quyết tương đối với `WORKDIR /app` thành `/app/message.txt`.
- Chỉ **nội dung được sao chép** xuất hiện tại đích. Những file khác trong stage `build` không tự đi theo.
- `ENV`, `WORKDIR`, `USER`, `ENTRYPOINT` của stage `build` cũng không tự chuyển sang stage runtime có `FROM` nền độc lập.

**Cẩn thận:** `COPY --from` còn có thể tham chiếu image bên ngoài hoặc named build context khi sử dụng cú pháp phù hợp. Nếu gõ sai tên stage, builder có thể tìm một image có tên đó thay vì stage bạn dự định; hãy kiểm tra lỗi và dùng tên nhất quán.

### 3.3. Stage nào trở thành image cuối?

Với Dockerfile không có chỉ định target, builder thường xuất **stage cuối cùng**. Lệnh `--target` chọn stage khác làm kết quả:

```bash
# Build stage runtime ở cuối
docker build -t app:runtime .

# Chỉ build/export stage có tên build
docker build --target build -t app:build-env .

# Nêu tường minh stage dự kiến phát hành
docker build --target runtime -t app:runtime .
```

Ở lệnh thứ hai, image `app:build-env` chứa môi trường stage build, **có thể bao gồm compiler và mã nguồn**. Vì vậy không được nhầm tag của stage này với image production.

BuildKit có thể chỉ xử lý những stage nằm trong **đồ thị phụ thuộc của target**. Những stage độc lập, không cần cho target, có thể được bỏ qua. Do đó, **một stage `test` có mặt trong Dockerfile không có nghĩa nó chắc chắn chạy** khi build `runtime`. Nếu chính sách release yêu cầu test, phải có bước CI gọi target test riêng hoặc thiết kế phụ thuộc rõ ràng.

## 4. Thực hành từ đầu: Go binary trong image scratch

Mục tiêu: tạo một HTTP server, build với Go toolchain rồi chạy bằng image runtime `scratch` **không có shell/Go compiler**. Bài thực hành dùng Linux containers, Docker Engine, BuildKit thông thường và cổng host `18084` còn trống.

### 4.1. Tạo mã nguồn

Cấu trúc thư mục:

```text
multi-stage-demo/
├── Dockerfile
├── .dockerignore
├── go.mod
└── main.go
```

Nội dung `go.mod`:

```text
module example.com/multi-stage-demo

go 1.24
```

Nội dung `main.go`:

```go
package main

import (
    "fmt"
    "log"
    "net/http"
)

func main() {
    mux := http.NewServeMux()

    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = fmt.Fprintln(w, "ok")
    })

    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        _, _ = fmt.Fprintln(w, "hello from multi-stage runtime")
    })

    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", mux))
}
```

Ứng dụng mở cổng `8080` trên các interface phù hợp của container và ghi startup log tới stderr. Nó không dùng thư viện ngoài standard library, không yêu cầu shell, không ghi tệp vào filesystem và không cần truy cập HTTPS từ bên trong.

### 4.2. Dockerfile hoàn chỉnh

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: môi trường biên dịch
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY main.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux go build \
      -trimpath -ldflags="-s -w" -o /out/server .

# Stage 2: môi trường chạy
FROM scratch AS runtime
WORKDIR /app
COPY --from=build /out/server /app/server

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/app/server"]
```

Giải thích theo từng phần:

1. `# syntax=docker/dockerfile:1` chọn frontend Dockerfile tương thích với các tính năng BuildKit dùng trong ví dụ.
2. `golang:1.24-alpine` chỉ dùng cho biên dịch. Những chương trình như `go` không cần được copy sang stage runtime.
3. `COPY go.mod` và `COPY main.go` đưa vào đúng đầu vào của chương trình. Với ví dụ không có dependency bên ngoài, không cần bước `go mod download`.
4. `RUN --mount=type=cache,target=/root/.cache/go-build` tạo cache mount BuildKit cho dữ liệu biên dịch Go; nội dung của mount **không trở thành tệp trong image runtime**.
5. `CGO_ENABLED=0` xây binary Go không yêu cầu C runtime trong trường hợp code Go thuần của bài; `-trimpath` và `-ldflags="-s -w"` làm giảm một số thông tin đường dẫn/debug trong executable.
6. `FROM scratch AS runtime` bắt đầu từ filesystem rỗng: không có `/bin/sh`, package manager, CA certificate hay user database nếu không bổ sung.
7. `COPY --from=build /out/server /app/server` chỉ chuyển executable. `WORKDIR /app` tạo/đặt cwd, nhưng executable được gọi bằng **đường dẫn tuyệt đối** để tránh mơ hồ.
8. `USER 65532:65532` yêu cầu chạy bằng UID/GID không phải root. Do ứng dụng không cần ghi filesystem và cổng `8080` không phải privileged port mặc định trên Linux, đây là cách cấu hình phù hợp cho ví dụ.
9. `EXPOSE 8080` chỉ là metadata mô tả cổng của container, **không tự publish** cổng ra host.

Đây là ví dụ đặc biệt phù hợp với `scratch`; ứng dụng thực có thể cần thư viện động, CA certificates, timezone, dữ liệu hệ thống hoặc công cụ chẩn đoán. Không nên thay mọi image runtime thành `scratch` mà chưa kiểm tra dependency.

### 4.3. Loại đầu vào không cần thiết với .dockerignore

```dockerignore
.git
**/.env
**/.env.*
**/*.pem
**/*.key
**/tmp
**/dist
**/*.log
```

Với lệnh `docker build ... .`, context là thư mục hiện tại. `.dockerignore` giúp hạn chế dữ liệu có thể đưa tới builder, đặc biệt khi build bằng CI hoặc remote BuildKit. Danh sách chỉ là ví dụ; phải kiểm tra loại trừ không làm mất những tệp thực sự cần cho dự án.

Multi-stage build **không thay thế** `.dockerignore`: nếu secret bị gửi vào context, hoặc bị ghi vào cache/log của stage build, việc stage runtime không sao chép secret chưa giải quyết toàn bộ rủi ro bảo mật.

### 4.4. Build và quan sát kết quả

Trong thư mục `multi-stage-demo`:

```bash
docker build --progress=plain \
  --target runtime \
  -t multi-stage-demo:1.0 .

docker image inspect \
  -f 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Entrypoint={{json .Config.Entrypoint}}' \
  multi-stage-demo:1.0

docker image history multi-stage-demo:1.0
```

Kết quả mong đợi của inspect có các trường tương tự:

```text
User=65532:65532 WorkDir=/app Entrypoint=["/app/server"]
```

`docker image history` giúp quan sát metadata các bước liên quan image runtime, nhưng **không phải phép kiểm tra bảo mật đầy đủ** và không cho biết mọi tệp/cache còn tồn tại ở builder.

Tùy output BuildKit, một số bước có thể mang nhãn `CACHED` nếu đã từng build với đầu vào phù hợp. Một lần build có cache không chứng minh mọi bước đã chạy lại.

### 4.5. Chạy container và xác nhận dịch vụ

```bash
docker run -d \
  --name multi-stage-demo \
  --restart=no \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  -p 127.0.0.1:18084:8080 \
  multi-stage-demo:1.0

curl -fsS http://127.0.0.1:18084/healthz
curl -fsS http://127.0.0.1:18084/
docker logs --tail 20 multi-stage-demo
```

Dự kiến HTTP lần lượt trả:

```text
ok
hello from multi-stage runtime
```

Các tùy chọn `--read-only`, `--cap-drop=ALL` và `--security-opt=no-new-privileges` minh họa giảm đặc quyền **cho ứng dụng đơn giản không cần ghi file**. Ứng dụng thật phải được kiểm tra phù hợp với các yêu cầu mount, thư mục tạm, user và capability của nó.

Nếu Docker daemon nằm trên host từ xa, cổng `18084` được publish trên **host của daemon**; `127.0.0.1` trên máy chạy CLI không nhất thiết dẫn tới host đó.

### 4.6. Xác minh image runtime không có shell

```bash
docker exec multi-stage-demo /bin/sh
```

Lệnh có thể trả lỗi dạng:

```text
exec: "/bin/sh": stat /bin/sh: no such file or directory
```

Đây là kết quả **mong đợi** với image `scratch`: không có shell, không phải server đã chết. Kiểm tra lại:

```bash
docker ps --filter name=multi-stage-demo
docker logs --tail 20 multi-stage-demo
curl -fsS http://127.0.0.1:18084/healthz
```

Để chẩn đoán container không có shell, ưu tiên `docker inspect`, `docker logs`, `docker top`, `docker stats` và container công cụ riêng thay vì thêm shell vào image production chỉ vì nhu cầu điều tra.

### 4.7. Dọn dẹp có kiểm soát

```bash
docker rm -f multi-stage-demo
docker image rm multi-stage-demo:1.0
```

Chỉ xóa đối tượng do chính bài thực hành tạo; không chạy `docker system prune` trên máy chung hoặc host production để “dọn cache” mà chưa đánh giá tác động.

## 5. Quan sát riêng stage build bằng --target

Multi-stage không làm mất khả năng chẩn đoán lỗi biên dịch. Khi cần, xây **stage build** thành một image tạm để kiểm tra:

```bash
docker build --target build -t multi-stage-demo:build-env .

docker run --rm --entrypoint /bin/sh \
  multi-stage-demo:build-env \
  -c 'go version; ls -l /out/server'
```

Stage `build` dùng Alpine nên có `/bin/sh`; stage `runtime` từ `scratch` thì không. `--target build` có thể được dùng trong CI để đo thời gian build, kiểm tra artifact hoặc khắc phục lỗi tại stage build.

**Không push nhầm image `build-env` lên registry production**: nó có compiler, source code và có thể nhiều dữ liệu trung gian hơn image chạy. Nếu muốn chỉ đẩy image runtime, nên dùng tag và target rõ ràng:

```bash
docker build --target runtime -t myapp:runtime .
```

Tên `myapp:runtime` ở đây chỉ là ví dụ. Khi có nhiều stage cho test/lint/debug, đặt tên theo mục đích giúp CI lựa chọn đúng target.

## 6. Các biến thể trong dự án thực tế

### 6.1. Node.js/TypeScript: dependency build khác dependency runtime

Ứng dụng TypeScript thường cần compiler/devDependencies để tạo `dist/`, nhưng runtime chỉ cần Node.js, các gói production và tệp JavaScript đã build.

Ví dụ minh họa cho dự án có `package.json`, `package-lock.json`, script `npm run build` và đầu ra `dist/server.js`:

```dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY . .
RUN npm run build

FROM node:22-alpine AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY --from=prod-deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY package.json ./package.json

USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Giải thích:

- `deps` cài đủ dependency phục vụ compile/test.
- `build` kế thừa `deps` và tạo artifact `dist`.
- `prod-deps` cài **chỉ dependency cần lúc runtime** theo lockfile.
- `runtime` chứa Node runtime, `dist`, `node_modules` production và manifest cần thiết.
- `USER node` giảm việc chạy ứng dụng bằng root, nếu mọi thư mục và file mà ứng dụng cần ghi có quyền phù hợp.

Ví dụ này **không tạo runtime image distroless** và vẫn chứa Node.js/runtime base, nhưng đã giảm việc mang TypeScript compiler, devDependencies và source code vào image cuối. Đừng quên `.dockerignore` để loại `node_modules` của host, file `.env`, `.git` và build output không phù hợp.

Trong dự án thật, dependency có native module và script install có thể cần thư viện hệ thống tương thích ở build/runtime; `npm ci --omit=dev` không bảo đảm mọi package tự chạy được trên mọi platform.

### 6.2. Java: JDK/Maven cho build, JRE cho runtime

Mẫu khái quát:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src/ ./src/
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/myapp.jar ./app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

File `myapp.jar` là **tên artifact minh họa**; phải thay bằng đúng tên được cấu hình trong `pom.xml`. Stage runtime chứa JRE chứ không cần Maven và toàn bộ source code. Việc bỏ `-DskipTests` hoặc chạy test riêng phụ thuộc chính sách pipeline; trong production nên chạy test ở bước CI được kiểm chứng, không mặc định bỏ qua kiểm thử.

### 6.3. Frontend tĩnh: Node build, Nginx phục vụ

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:stable-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
EXPOSE 80
```

Image cuối chạy Nginx thay vì Node.js. `/app/dist/` chỉ đúng nếu tool build frontend xuất artifact vào đó; các framework khác có thể dùng `build/`, `.next/` hoặc yêu cầu server-side runtime. Không áp dụng máy móc mẫu static Nginx cho ứng dụng cần server-rendering.

**Cách lựa chọn:** stage build dùng công cụ đúng với hệ sinh thái; stage runtime dùng **runtime nhỏ nhưng tương thích và đủ thành phần cần thiết**, không nhất thiết là `scratch`.

## 7. Cải thiện hiệu năng và cache bằng BuildKit

Multi-stage chỉ phát huy lợi ích cache khi thứ tự chỉ thị và các dependency được tổ chức hợp lý.

### 7.1. Sao chép dependency manifest trước source code

Ví dụ đối với Node.js:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build
```

Khi chỉ sửa `src/`, bước `npm ci` thường có thể được lấy lại từ cache nếu manifest/lockfile, Dockerfile, base image và các đầu vào liên quan không thay đổi. Nếu dùng `COPY . .` **trước** `RUN npm ci`, thay đổi bất kỳ tệp nào trong tập copy đó có thể làm mất cache cài dependency.

Với Go, Java hoặc Rust cũng nên tách bước xử lý manifest/lockfile và bước copy source theo cấu trúc dự án; cần xác định đầu vào của từng thao tác để cache được sử dụng chính xác.

### 7.2. Cache mount không phải layer runtime

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -o /out/server .
```

Nội dung của cache mount hỗ trợ các lần biên dịch sau khi bước `RUN` cần chạy lại; nó **không được tự chép vào stage runtime**. Điều này khác với layer cache, nơi builder có thể bỏ qua cả một thao tác khi đầu vào/metadata phù hợp.

| Loại cache | Vai trò | Điều cần chú ý |
| --- | --- | --- |
| Layer/instruction cache | Tái sử dụng kết quả thao tác build | Phụ thuộc đầu vào, câu lệnh, platform, base image và builder |
| `RUN --mount=type=cache` | Lưu trữ dữ liệu tải gói/biên dịch để lần chạy lại dùng được | Không coi nội dung mount là dữ liệu bắt buộc để image runtime hoạt động |
| External cache từ Buildx | Chuyển cache qua các job/runner | Cần backend hỗ trợ, quyền và retention phù hợp |
| Multi-stage artifact reuse | Nhiều target dùng chung một stage đầu vào | Chỉ tái dùng nếu dependency/cấu hình/cache key cho phép |

Đừng lạm dụng việc ép cache làm bước build bỏ qua cập nhật phụ thuộc từ mạng: pin dependency, dùng lockfile và kiểm soát cache invalidation là điều kiện để có build đúng và tái lập.

### 7.3. BuildKit chỉ xử lý stage cần thiết khi thích hợp

```dockerfile
FROM alpine:3.21 AS docs
RUN echo "docs" > /docs.txt

FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

Stage `docs` không được tham chiếu bởi `runtime`. BuildKit có thể bỏ qua stage đó khi chỉ build target `runtime`, tránh chạy công việc không liên quan. **Nếu muốn tạo và kiểm tra tài liệu, phải build target `docs` riêng** hoặc cho pipeline có bước tương ứng.

Một lợi ích của multi-stage là tạo **nhiều target rõ trách nhiệm**, chứ không phải làm tất cả target chạy tự động ở mỗi lần `docker build`.

## 8. Bảo mật: tách toolchain là cần thiết nhưng chưa đủ

### 8.1. Không đưa secret vào image hoặc cache build

Những cách dưới đây không phù hợp để truyền bí mật:

```dockerfile
# Ví dụ KHÔNG AN TOÀN
ARG TOKEN
ENV API_TOKEN=$TOKEN
COPY private.key /tmp/private.key
RUN rm /tmp/private.key
```

Secret có thể lộ qua image metadata, build history, logs, layer cũ hoặc cache, kể cả khi runtime stage không copy những file này. **Không dùng ví dụ trên với secret thật.**

Khi bước build cần token, BuildKit có secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
```

CLI truyền secret từ nguồn được phép, tách khỏi build context:

```bash
docker build \
  --secret id=build_token,src=/safe/path/build-token.txt \
  --target build \
  -t secret-check:local .
```

Đây là cú pháp minh họa: `/safe/path/build-token.txt` là placeholder, không phải tệp có sẵn. Secret mount chỉ hiện diện cho bước `RUN` được cấp; tuy nhiên code build độc hại vẫn có thể cố tình in hoặc sao chép secret. Chỉ chạy builder, Dockerfile, dependency và script được tin cậy; kiểm soát quyền của CI và registry.

### 8.2. Runtime nhỏ hơn có lợi ích và đánh đổi

| Lựa chọn runtime | Ưu điểm | Hạn chế cần tính |
| --- | --- | --- |
| `scratch` | Nền rỗng, giảm tối đa thành phần mặc định | Phải tự mang đủ executable, thư viện/tài nguyên; không có shell |
| Distroless phù hợp ngôn ngữ | Chỉ có runtime/dependency thiết yếu, hạn chế tiện ích hệ thống | Chẩn đoán và cài công cụ trong container hạn chế; phải đúng phiên bản/runtime |
| Alpine | Nhỏ, có `sh`/BusyBox để kiểm tra; dùng musl libc | Một số binary hoặc dependency xây cho glibc có thể không tương thích |
| Debian/Ubuntu slim | Tương thích rộng với một số thư viện, tiện quản trị runtime | Thường lớn hơn image tối giản nhất, cần quản lý cập nhật hệ thống |

**Không chọn image chỉ dựa vào số MB.** Cần xem tính tương thích libc, CA certificates, timezone, DNS/user lookup, quyền, chính sách cập nhật base image, SBOM và nhu cầu debug của tổ chức.

### 8.3. Runtime non-root và filesystem read-only

Stage runtime nên cấu hình user rõ ràng:

```dockerfile
FROM scratch AS runtime
WORKDIR /app
COPY --from=build /out/server /app/server
USER 65532:65532
ENTRYPOINT ["/app/server"]
```

Tuy nhiên:

- `WORKDIR` tạo thư mục **không đồng nghĩa user non-root được ghi vào đó**.
- `COPY --chown=UID:GID` có thể cần nếu ứng dụng phải ghi vào thư mục/file được copy, nhưng hạn chế phạm vi ghi.
- `--read-only` ở runtime không tự làm volume và bind mount chỉ đọc; kiểm tra `.Mounts`.
- Các quyền như capabilities, seccomp, user namespace, network, resource limits và quyền với Docker socket vẫn phải được xem xét.
- Image có thể chứa lỗ hổng trong binary ứng dụng hoặc thư viện đã copy dù không có package manager.

Multi-stage build giúp **giảm thành phần cần chạy**, không thay thế các biện pháp bảo mật container ở host và runtime.

### 8.4. Provenance và kiểm soát chuỗi cung ứng

Khi xây image production, nên xác định:

- Base image/stage build được kiểm soát tag/digest và cập nhật theo quy trình nào?
- Toolchain, dependency manifest và lockfile có được lưu/kiểm chứng trong source control?
- Image runtime được xuất với digest nào và được quét/kiểm thử trước khi phát hành?
- CI có chạy đúng target `runtime` thay vì `build` hay `debug`?
- Có SBOM, provenance/attestation hoặc ký image theo yêu cầu tổ chức không?
- Builder/cache từ xa có được kiểm soát quyền và retention, tránh giữ dữ liệu nhạy cảm?

**Điều cần nhớ:** không tìm thấy compiler trong image runtime chỉ chứng minh compiler không hiện diện theo cách quan sát đó; nó **không chứng minh toàn bộ build chain, binary hoặc cache an toàn**.

## 9. Build đa nền tảng với multi-stage

Khi cần phát hành image cho `linux/amd64` và `linux/arm64`, stage build và runtime phải cùng tạo ra artifact tương thích với **platform đích**.

Với Go thuần và không dùng C runtime, có thể dùng biến BuildKit tự cung cấp cho target:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Giải thích:

- `$BUILDPLATFORM` chọn toolchain theo platform của worker build khi frontend/BuildKit hỗ trợ.
- `TARGETOS` và `TARGETARCH` mô tả OS/architecture của output; phải khai báo `ARG` trong stage để dùng chúng trong `RUN`.
- Go compiler có thể cross-compile ứng dụng của bài bằng `GOOS`/`GOARCH`, tránh phải chạy compiler của kiến trúc đích trong một số trường hợp.
- Stage runtime sẽ được xuất theo platform đích khi Buildx xử lý từng target platform.

Ví dụ **chỉ thực hiện khi có quyền đẩy lên registry**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --target runtime \
  -t registry.example.com/team/multi-stage-demo:1.0 \
  --push \
  .
```

Địa chỉ registry trên là placeholder. Builder cần hỗ trợ quy trình multi-platform phù hợp; với ngôn ngữ khác, có thể cần QEMU/binfmt, worker native theo kiến trúc hoặc cơ chế cross-compilation riêng. **Không phải mọi chương trình đều có thể dùng cùng một binary cho tất cả kiến trúc.**

Với builder `docker-container`, image build thành công có thể không tự xuất vào local image store nếu không chỉ định exporter. Khi thử image **một platform** trên máy local, cân nhắc `--load`; khi phát hành image index nhiều platform, `--push` lên registry là lựa chọn phổ biến. Hành vi multi-platform của local image store còn phụ thuộc backend Docker Engine và phiên bản.

## 10. Troubleshooting: khi multi-stage build không hoạt động như mong đợi

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `COPY --from=build` báo không thấy tệp | Artifact được tạo ở đường dẫn khác hoặc bước build thất bại | Kiểm tra `RUN go build -o ...`, dùng `--target build` để xem output |
| Builder tìm image `build` từ registry | Tên stage tham chiếu sai hoặc chưa được khai báo phù hợp | Đọc tên `AS ...`, `COPY --from=...`, kiểm tra chính tả |
| Image cuối vẫn có compiler | Đang xuất stage `build` hoặc base runtime vẫn chứa toolchain | `docker build --target runtime`, `docker image inspect`, Dockerfile |
| `exec format error` khi chạy binary | Binary build cho sai CPU/OS | Kiểm tra `GOOS`/`GOARCH`, `--platform`, image manifest |
| `no such file or directory` dù binary có trong image | Thiếu dynamic loader/thư viện hoặc sai shebang/đường dẫn | Kiểm tra binary linkage, base image, `ENTRYPOINT`, `COPY` |
| `Permission denied` khi ứng dụng ghi file | User runtime không có quyền trên thư mục hay mount | Kiểm tra `USER`, owner/mode, `ReadonlyRootfs`, `.Mounts` |
| Dùng `scratch`, HTTP outbound lỗi CA | Image không có trust store cần thiết | Cung cấp CA phù hợp từ nguồn tin cậy hoặc dùng runtime base có CA |
| `docker exec ... sh` lỗi | Image runtime tối giản không có shell | Quan sát qua logs/inspect/stats; debug bằng helper được phép |
| Stage `test` bị bỏ qua | Target runtime không phụ thuộc stage test | Thêm bước CI build/test target rõ ràng |
| Sửa source nhưng không thấy output mới | Cache hoặc đang chạy image/container cũ | Xem `docker build --progress=plain`, image ID, deploy target |
| Cấu hình của stage build không có ở runtime | Stage runtime dùng base và metadata độc lập | Khai báo lại `WORKDIR`, `USER`, `ENV`, port, entrypoint cần thiết |
| Image runtime nhỏ nhưng lỗi thiếu dependency | Chỉ copy binary, chưa copy thư viện/certificate/config cần thiết | Kiểm tra dependency thực, bổ sung chọn lọc |
| Build báo thành công nhưng `docker image ls` không thấy tag | Builder riêng chưa export image local | Dùng `--load` khi build single-platform hoặc `--push` khi phát hành |
| Dockerfile chứa build secrets, không thấy chúng trong image cuối | Chưa đủ kết luận bí mật an toàn | Kiểm tra stage/cache/log/registry, dùng BuildKit secret mount |

### 10.1. Quy trình kiểm tra có thể áp dụng cho CI

```bash
# Xem CLI và builder
docker version
docker buildx version
docker buildx ls

# Build rõ target phát hành
docker build --progress=plain --target runtime -t app:release .

# Kiểm tra metadata image
docker image inspect app:release \
  -f 'User={{.Config.User}} Entry={{json .Config.Entrypoint}} WorkDir={{.Config.WorkingDir}}'

# Kiểm tra thử artifact bằng container, nếu image có entrypoint tương thích
docker run --rm app:release

# Xem log nếu container đã được chạy nền riêng
docker ps -a
```

Lệnh `docker run --rm app:release` ở đây chỉ minh họa cho **job kết thúc được**, không dùng nguyên mẫu với web server chạy vô hạn, vì terminal sẽ tiếp tục gắn vào tiến trình. Đối với web service, chạy `-d`, gắn cổng, gọi health endpoint và dọn container sau khi kiểm tra.

### 10.2. Khi so sánh kích thước image

```bash
docker image ls
docker image inspect -f '{{.Size}}' multi-stage-demo:1.0
docker image history multi-stage-demo:1.0
```

Image `scratch` chỉ có binary có thể nhỏ đáng kể so với image mang toolchain. Tuy nhiên, số byte trình bày ở `docker image ls` và `inspect` không phải toàn bộ dung lượng hệ thống tốn để build; layer có thể dùng chung, cache builder có thể lớn và registry dùng nén/định dạng lưu trữ khác.

Nên đánh giá cả **kích thước artifact phân phối, tốc độ build, tốc độ pull, thời gian khởi động, tương thích runtime và mức độ quan sát**, không chỉ một con số MB.

## 11. Câu hỏi tự kiểm tra

1. **Multi-stage build giải quyết vấn đề gì?** Tách môi trường compile/test/build khỏi image runtime, chỉ mang artifact và dependency cần thiết sang stage cuối.
2. **`AS build` có phải tên image được push không?** Không. Đó là tên stage trong Dockerfile.
3. **`COPY --from=build /out/server /server` lấy file từ đâu?** Từ `/out/server` ở filesystem stage `build`, rồi đặt vào stage hiện tại.
4. **`WORKDIR /src` trong stage build có tự áp dụng cho stage runtime từ `scratch` không?** Không. Mỗi stage có cấu hình riêng theo base và chỉ thị của nó.
5. **Dùng `docker build --target build` có tạo image phát hành tối giản không?** Không nếu stage build mang toolchain; target đó phục vụ kiểm tra/biên dịch.
6. **Đặt một stage test trong Dockerfile có bảo đảm test chạy khi build runtime không?** Không. Cần thực thi test target trong pipeline hoặc tạo phụ thuộc rõ ràng.
7. **Tại sao image `scratch` có thể chạy chương trình Go nhưng không chạy được `sh`?** Vì binary Go đã được copy vào, còn shell không được đóng gói.
8. **Vì sao cùng Dockerfile chạy trên `amd64` nhưng lỗi `exec format error` trên `arm64`?** Có thể artifact binary sai kiến trúc; cần chọn platform và cross-compile đúng.
9. **Stage runtime không chứa `.env` có chứng minh secret chưa từng lộ không?** Không. Secret có thể đã nằm trong build context, cache, layer khác hoặc log.
10. **Cache mount có tự làm dữ liệu trong đó xuất hiện trong image runtime không?** Không; cần copy artifact phù hợp nếu muốn giữ output.
11. **Đối với TypeScript, có cần compiler trong runtime nếu chỉ chạy `dist/server.js` không?** Thông thường không; cần Node runtime và production dependencies tương thích.
12. **Muốn build đa nền tảng để triển khai qua registry, dùng đầu ra nào?** Thường `docker buildx build --platform ... --push` trên builder và registry hỗ trợ.
13. **Multi-stage image nhỏ hơn có bảo đảm giảm mọi CVE không?** Không; binary, runtime library, base, cách cấu hình và cập nhật vẫn cần được kiểm tra.

## Tài liệu chính thức

- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `FROM AS`, `COPY --from`, target stage và những khác biệt khi BuildKit xử lý stage.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): cú pháp `FROM`, `COPY`, `WORKDIR`, `USER`, `CMD`, `ENTRYPOINT`.
- [Docker Docs – BuildKit](https://docs.docker.com/build/buildkit/): solver, cache, dependency graph và build backend.
- [Docker Docs – Optimize cache usage](https://docs.docker.com/build/cache/optimize/): cache mount, thứ tự copy dependency và output.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts và tránh đưa credential vào layer.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): chiến lược cross-platform và cách xuất image.
- [Docker Docs – Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): xác minh metadata của artifact cuối.

**Mô hình ghi nhớ:** **Stage build chứa compiler và đầu vào**, tạo artifact trong filesystem của nó; **stage runtime khởi đầu từ base riêng**, chỉ nhận các artifact chọn lọc qua `COPY --from`. `--target` quyết định stage xuất kết quả, BuildKit xử lý dependency/cache, còn Docker CLI/Buildx quyết định image đi vào local store hay registry. Khi triển khai, hãy kiểm tra đúng target, platform, user, runtime dependency, secret và kết quả chạy thực tế thay vì chỉ nhìn kích thước image.
