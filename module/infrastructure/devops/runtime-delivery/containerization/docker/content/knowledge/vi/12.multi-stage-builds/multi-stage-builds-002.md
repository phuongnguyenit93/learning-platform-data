# Đặt tên giai đoạn và sao chép đầu ra bằng COPY --from

Trong một Dockerfile, bạn có thể cần compiler để tạo binary, bộ công cụ Node.js để biên dịch frontend hoặc dependencies chỉ phục vụ kiểm thử. Nhưng khi đưa ứng dụng lên production, container thường **không cần toàn bộ công cụ đã dùng để tạo ra ứng dụng**. Nếu cài tất cả vào cùng một image, bạn dễ mang theo thư viện dư thừa, dữ liệu trung gian, trình biên dịch và bề mặt tấn công không cần thiết.

**Multi-stage build (build đa giai đoạn)** cho phép định nghĩa nhiều môi trường xây dựng trong cùng Dockerfile và **chỉ chuyển các hiện vật cần thiết** giữa chúng. Hai cú pháp cốt lõi là **`FROM ... AS <stage-name>`** để đặt tên giai đoạn và **`COPY --from=<stage-name>`** để sao chép đầu ra từ một giai đoạn sang giai đoạn khác.

Bài thuộc chương **Build đa giai đoạn** trong module Docker, kết nối kiến thức về Dockerfile, BuildKit/Buildx, image/layer, cache, tối ưu kích thước và bảo mật chuỗi cung ứng. Trọng tâm là hiểu *giai đoạn nào tạo ra hiện vật, giai đoạn nào cần hiện vật ấy, và chính xác những gì được sao chép*.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết Dockerfile có nhiều lệnh `FROM` và đặt tên stage rõ ràng bằng `AS`.
2. Dùng `COPY --from` để lấy file hoặc thư mục từ một stage đã đặt tên, phân biệt tên stage với chỉ số stage và tên image bên ngoài.
3. Giải thích đường dẫn nguồn được hiểu từ **filesystem root của stage nguồn**, trong khi đường dẫn đích tương đối phụ thuộc `WORKDIR` của stage nhận.
4. Xác định những gì `COPY --from` mang theo và không mang theo: file, quyền, cấu hình ENV/CMD/ENTRYPOINT, package build, volume và cache.
5. Thực hành một Dockerfile tự chứa với stage tạo artifact, stage kiểm tra và stage runtime; build từng stage bằng `--target`.
6. Áp dụng mô hình build/runtime cho Node.js, Go và CI, đồng thời nhận biết lỗi phổ biến và rủi ro bảo mật.

## 1. Vì sao cần đặt tên cho giai đoạn?

Một Dockerfile có thể chứa **nhiều dòng `FROM`**. Mỗi dòng bắt đầu một build stage mới với base image hoặc stage cha được chọn. Stage có filesystem và trạng thái cấu hình riêng; không phải mọi thay đổi ở stage trước đều tự động xuất hiện trong stage sau.

Ví dụ cấu trúc cơ bản:

```dockerfile
FROM golang:1.24-alpine AS build
# Biên dịch mã nguồn thành /out/app

FROM alpine:3.21 AS runtime
COPY --from=build /out/app /usr/local/bin/app
CMD ["/usr/local/bin/app"]
```

Ở đây:

- `build` là **tên stage**, không phải tên image cuối cùng.
- `runtime` là stage cuối, tạo image mặc định khi build Dockerfile này mà không chỉ định `--target`.
- `COPY --from=build` lấy file từ filesystem của stage `build` vào filesystem của stage `runtime`.
- Trình biên dịch và các file build **không tự được copy** vào runtime; chỉ những gì runtime stage tạo ra hoặc copy vào mới có mặt trong image runtime.

> Ví dụ trên chỉ minh họa cấu trúc. Muốn chạy được, stage build phải có mã nguồn và thực sự tạo `/out/app`; phần thực hành phía dưới cung cấp Dockerfile tự chứa, không cần repo Go.

```mermaid
flowchart LR
    S["Source code + dependencies"] --> B["Stage build<br/>Compiler, toolchain, build output"]
    B -->|"COPY --from=build /out/app"| R["Stage runtime<br/>Image nhẹ + ứng dụng"]
    R --> I["Image phát hành"]
    T["Stage kiểm thử"] -. "Có thể xác minh artifact" .-> R
```

Một Dockerfile có thể tạo nhiều stage để build, kiểm thử, đóng gói và xuất artifact, nhưng **image kết quả phụ thuộc stage được chọn làm đích**. Đặt tên stage làm rõ vai trò và giúp Dockerfile có thể refactor mà ít phụ thuộc vị trí dòng lệnh.

## 2. Cú pháp đặt tên stage bằng `AS`

Dạng cơ bản:

```dockerfile
FROM base-image AS stage-name
```

Ví dụ:

```dockerfile
FROM node:22-alpine AS dependencies
FROM dependencies AS build
FROM nginx:stable-alpine AS runtime
```

Các stage trong ví dụ có vai trò khác nhau:

| Tên stage | Ý nghĩa được người viết quy ước | Ghi chú |
| --- | --- | --- |
| `dependencies` | Chuẩn bị dependencies dùng để build | Có thể được stage khác kế thừa hoặc copy file từ đó |
| `build` | Tạo file biên dịch, package, static assets | Có thể phụ thuộc stage `dependencies` |
| `test` / `verify` | Kiểm tra đầu ra trước khi phát hành | Chỉ chạy nếu được chọn hoặc nằm trong đồ thị phụ thuộc |
| `runtime` / `final` | Image nhỏ nhất đủ phục vụ ứng dụng | Thường là target phát hành |

Tên stage là **bí danh trong Dockerfile**, không phải một Docker image đã push lên registry. Bạn không thể mặc nhiên chạy `docker run build` chỉ vì có `AS build`. Để có image từ stage bất kỳ, dùng `docker build --target build -t name:tag .`.

### Tên stage và chỉ số stage

Ngay cả khi không đặt tên, các stage vẫn có thứ tự chỉ số bắt đầu từ **0**:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /out && echo hello > /out/message.txt

FROM alpine:3.21
COPY --from=0 /out/message.txt /message.txt
CMD ["cat", "/message.txt"]
```

`--from=0` lấy dữ liệu từ stage thứ nhất. Cách này hợp lệ, nhưng dễ sai khi thêm hoặc sắp xếp lại các dòng `FROM`.

Cùng ví dụ với tên rõ nghĩa:

```dockerfile
FROM alpine:3.21 AS producer
RUN mkdir -p /out && echo hello > /out/message.txt

FROM alpine:3.21 AS runtime
COPY --from=producer /out/message.txt /message.txt
CMD ["cat", "/message.txt"]
```

**Khuyến nghị:** ưu tiên `COPY --from=producer` thay cho `COPY --from=0`. Một lần thêm stage kiểm thử ở đầu Dockerfile không còn làm lệch chỉ số mà `COPY` sử dụng.

Đặt tên ngắn, dễ hiểu, không trùng lặp; tránh dùng tên có thể gây nhầm với image bên ngoài hoặc named build context.

## 3. `COPY --from` thực sự sao chép những gì?

Cấu trúc:

```dockerfile
COPY --from=<source> <source-path> <destination-path>
```

Trong trường hợp thông thường, `source` là **tên stage đã khai báo** hoặc **chỉ số stage**. Docker/BuildKit lấy file và thư mục hiện diện trong filesystem của stage nguồn rồi đưa vào stage đích.

Ví dụ:

```dockerfile
FROM alpine:3.21 AS compiler
WORKDIR /workspace
RUN mkdir -p /out && printf 'release-v1\n' > /out/version.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=compiler /out/version.txt ./version.txt
CMD ["cat", "/app/version.txt"]
```

Lệnh `COPY` trên được hiểu là:

- **Nguồn:** `/out/version.txt` thuộc filesystem của stage `compiler`.
- **Đích:** `./version.txt` được giải quyết dưới `WORKDIR /app` của stage `runtime`, thành `/app/version.txt`.
- **Kết quả:** image runtime có file `/app/version.txt`; thay đổi ở `/workspace` và mọi dữ liệu khác trong stage compiler không tự sang stage runtime.

### Nguồn được giải quyết từ filesystem root của stage nguồn

Đây là điểm hay gây nhầm lẫn. Trong `COPY --from=compiler`, đường dẫn nguồn được giải quyết **từ root filesystem của nguồn**, không từ `WORKDIR` của stage compiler.

Nếu stage compiler chạy:

```dockerfile
WORKDIR /workspace
RUN printf 'data\n' > output.txt
```

thì file có đường dẫn thực tế `/workspace/output.txt`. Cách copy tường minh là:

```dockerfile
COPY --from=compiler /workspace/output.txt /app/output.txt
```

Không nên suy luận rằng `COPY --from=compiler output.txt ...` sẽ tự đọc từ `/workspace` chỉ vì stage nguồn đã đặt `WORKDIR /workspace`.

### Sao chép cả thư mục

```dockerfile
COPY --from=build /out/static/ /usr/share/nginx/html/
```

Ý định là chuyển các file static từ thư mục `/out/static/` sang thư mục phục vụ của Nginx. Hãy kiểm tra dấu `/`, đường dẫn thực tế và nội dung thư mục để không vô tình tạo thêm tầng thư mục hoặc đặt artifact sai vị trí.

Nếu nguồn không tồn tại, build sẽ dừng và báo lỗi liên quan đến `COPY` hoặc checksum đầu vào. **`COPY --from` không tự chạy lệnh compile**; stage nguồn phải đã tạo artifact trước khi stage đích sao chép.

### Metadata của image không được copy theo file

Bảng sau giúp tránh nhầm lẫn:

| Thành phần ở stage nguồn | Được mang sang bằng `COPY --from`? |
| --- | --- |
| File hoặc thư mục được chọn | **Có** |
| Nội dung các file khác không nằm trong nguồn copy | **Không** |
| Quyền file/ownership theo cơ chế COPY và tùy chọn được dùng | **Có các thuộc tính liên quan**, có thể kiểm soát bằng `--chown`/`--chmod` |
| `ENV` của stage nguồn | **Không tự sao chép** |
| `CMD` / `ENTRYPOINT` của stage nguồn | **Không** |
| Package cài trong stage nguồn nhưng không nằm trong đường dẫn copy | **Không** |
| Build cache của stage nguồn | **Không** trở thành runtime cache của image đích |
| Volume và dữ liệu bên ngoài image | **Không** |
| Thông tin tiến trình đang chạy hoặc log container | **Không** |

Điều này có hai hệ quả quan trọng: runtime stage cần tự khai báo `USER`, `WORKDIR`, `ENV`, `ENTRYPOINT` và dependencies cần thiết; và copy một binary **không bảo đảm** binary chạy được nếu nó phụ thuộc dynamic library không có trong image đích.

## 4. Multi-stage build có phải “gộp các image” không?

Không. Multi-stage build không đơn giản ghép nguyên toàn bộ filesystem của các stage. Mỗi dòng `FROM` tạo một stage có base image và tập thao tác riêng. Dockerfile tạo ra **đồ thị phụ thuộc** giữa các stage qua `FROM previous-stage`, `COPY --from=stage` hoặc thao tác tham chiếu tương tự.

```mermaid
flowchart TD
    A["FROM node AS deps"] --> B["RUN npm ci"]
    B --> C["FROM deps AS build"]
    C --> D["RUN npm run build"]
    D -->|"COPY --from=build /app/dist"| R["FROM nginx AS runtime"]
    R --> IMG["Image production"]
    Q["FROM deps AS tests"] --> TEST["RUN npm test"]
    B --> Q
    TEST -. "Không tự là dependency của runtime" .-> IMG
```

Trong sơ đồ, nhánh `tests` không tự động trở thành điều kiện của nhánh `runtime`. Nếu muốn bắt buộc kiểm thử trước khi phát hành, CI phải chạy và kiểm tra target test, hoặc thiết kế đồ thị phụ thuộc sao cho stage cuối cần một output chỉ có sau bước verify thành công.

Với BuildKit hiện hành, các stage không liên quan đến target được chọn thường có thể **không cần thực thi**. Vì vậy vị trí dòng `FROM tests` xuất hiện trong Dockerfile chưa đủ chứng minh kiểm thử đã chạy khi build image cuối.

### Kế thừa stage qua `FROM stage` khác `COPY --from`

Hai cú pháp này thường bị nhầm:

```dockerfile
FROM base AS build
```

Stage `build` **bắt đầu từ kết quả filesystem và cấu hình của stage `base`** và tiếp tục thêm các thao tác của mình.

Trong khi đó:

```dockerfile
FROM alpine:3.21 AS runtime
COPY --from=build /out/app /usr/local/bin/app
```

Stage `runtime` bắt đầu từ **Alpine**, sau đó chỉ copy file được chọn từ `build`. Nó **không kế thừa** toàn bộ toolchain, thư viện và cấu hình của stage build.

Nếu mục tiêu là runtime gọn, nên dùng `COPY --from` với tập artifact được kiểm soát, thay vì `FROM build AS runtime` rồi hy vọng compiler biến mất.

## 5. Bài thực hành tự chứa: ba stage và một artifact

Thí nghiệm này chạy được mà **không cần tạo mã nguồn bên ngoài Dockerfile**. Cần Docker Engine hoặc Docker Desktop chạy Linux container và quyền kéo `alpine:3.21` nếu máy chưa có. Các lệnh dùng cú pháp Bash/WSL; trên PowerShell có thể nhập thành một dòng.

Tạo thư mục thí nghiệm và file `Dockerfile` có nội dung:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: tạo artifact.
FROM alpine:3.21 AS producer
WORKDIR /workspace
RUN mkdir -p /out \
    && printf 'Hello from named stage\n' > /out/message.txt

# Stage 2: kiểm tra artifact.
FROM producer AS verify
RUN test -s /out/message.txt \
    && grep -q 'named stage' /out/message.txt

# Stage 3: runtime chỉ nhận file đã kiểm tra.
FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=verify /out/message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
```

Thứ tự thao tác:

- `producer` tạo `/out/message.txt`. `WORKDIR /workspace` không thay đổi đường dẫn tuyệt đối `/out/...`.
- `verify` bắt đầu từ kết quả của `producer`; nó kiểm tra file tồn tại, không rỗng và chứa chuỗi mong đợi.
- `runtime` bắt đầu từ một Alpine mới và copy đúng file `message.txt` từ stage `verify`.
- Vì `runtime` copy từ `verify` nên BuildKit cần xây được stage `verify` trước khi hoàn tất image cuối. Nếu verify thất bại, build cuối không thành công.

### 5.1. Build image cuối

Chạy trong thư mục chứa Dockerfile:

```bash
docker build --progress=plain -t multi-stage-lab:runtime .
docker run --rm multi-stage-lab:runtime
```

Kết quả mong đợi:

```text
Hello from named stage
```

Mặc định, Docker build stage **cuối cùng** nếu không có `--target`. Trong ví dụ đó là `runtime`.

Kiểm tra file nào xuất hiện trong runtime:

```bash
docker run --rm multi-stage-lab:runtime \
  sh -c 'ls -l /app/message.txt; test ! -e /out/message.txt && echo "No build directory"'
```

Container có `/app/message.txt` nhưng không tự có `/out/message.txt`: stage runtime chỉ copy file vào vị trí mới, không mang toàn bộ filesystem stage verify theo.

### 5.2. Build riêng stage producer

```bash
docker build --progress=plain \
  --target producer \
  -t multi-stage-lab:producer .
```

Thử đọc file:

```bash
docker run --rm multi-stage-lab:producer cat /out/message.txt
```

Lệnh `--target producer` tạo image từ kết quả stage producer, hữu ích để xem artifact trước khi được đưa vào runtime. Nó không chứng minh stage verify đã thực thi.

### 5.3. Build và kiểm tra riêng stage verify

```bash
docker build --progress=plain \
  --target verify \
  -t multi-stage-lab:verify .

docker run --rm multi-stage-lab:verify cat /out/message.txt
```

Nếu thay chuỗi `grep -q 'named stage'` thành chuỗi không tồn tại, lệnh `RUN` của stage verify sẽ trả exit code khác `0`, và build target verify sẽ thất bại. Vì image runtime copy từ verify, build runtime cũng không thể hoàn tất dựa trên một verify thất bại.

### 5.4. So sánh cấu hình và lịch sử image

```bash
docker image history multi-stage-lab:producer
docker image history multi-stage-lab:runtime

docker image inspect multi-stage-lab:runtime \
  --format '{{json .Config.Cmd}}'
```

Bạn sẽ thấy target runtime có `CMD` do stage cuối khai báo, không phải một thiết lập kế thừa từ producer. Lịch sử và kích thước phản ánh image cuối cùng, không phải phép cộng đơn giản toàn bộ mọi stage.

Dọn các image của lab khi không còn được dùng:

```bash
docker image rm \
  multi-stage-lab:producer \
  multi-stage-lab:verify \
  multi-stage-lab:runtime
```

Nếu image còn được container sử dụng, Docker có thể từ chối xóa. Không dùng tùy chọn ép xóa các tài nguyên khác của hệ thống chỉ để hoàn tất bài lab.

## 6. Dùng `--target` để debug và kiểm thử giai đoạn

`--target` là tùy chọn của `docker build` và `docker buildx build` giúp chỉ định stage mà builder phải tạo kết quả.

Ví dụ:

```bash
docker build --target build -t app:builder .
docker build --target test -t app:test .
docker build --target runtime -t app:production .
```

Cú pháp minh họa này cần Dockerfile có các stage tương ứng.

Những cách sử dụng hữu ích:

| Target | Mục đích | Điều cần nhớ |
| --- | --- | --- |
| `build` | Quan sát artifact và môi trường compiler khi build thất bại | Image target có thể chứa toolchain và dependencies không phù hợp triển khai |
| `test` / `verify` | Chạy bước xác nhận đầu ra trong CI | Build test thành công **không tự** xuất một runtime image nếu chưa build runtime |
| `runtime` | Tạo image triển khai cuối cùng | Các stage phụ thuộc phải hoàn tất; stage không liên quan có thể được bỏ qua |
| Stage trung gian khác | Phân tích cache, nội dung và đường dẫn file | Mỗi target được chọn có cấu hình/layer riêng |

Với builder Buildx dùng driver `docker-container`, có thể cần `--load` để đưa image target một nền tảng vào Docker Engine phục vụ `docker run`:

```bash
docker buildx build --target verify \
  --load -t multi-stage-lab:verify .
```

Lưu ý: `--load` có những giới hạn khi xuất manifest đa nền tảng, phụ thuộc builder và image store. Nếu mục tiêu là publish nhiều platform, thường dùng output registry phù hợp thay vì giả định mọi multi-platform image đều load local bằng một lệnh.

### Build target khác với stage chỉ được copy

Một target được đặt tên nhưng **không nằm trên đường phụ thuộc của stage cuối** có thể không được BuildKit chạy khi bạn chỉ build runtime. Nếu CI yêu cầu test, có thể tách:

```bash
docker build --target test -t app:test .
docker build --target runtime -t app:runtime .
```

Đảm bảo pipeline dừng nếu build target test thất bại. Một cách khác là để runtime copy từ một stage `verify` bắt buộc đã chạy kiểm tra, giống bài lab. Chọn phương án phù hợp nhằm tránh đưa dữ liệu không cần vào runtime.

## 7. Ví dụ thực tế: frontend Node.js sang Nginx

Một ứng dụng frontend có các bước:

1. Cài Node.js dependencies.
2. Build JavaScript, CSS và static assets.
3. Phục vụ tệp tĩnh từ Nginx.

Nếu dùng một image Node.js để vừa build vừa phục vụ, runtime có thể chứa thêm npm cache, source code và toolchain không cần thiết. Multi-stage build tách phần này rõ ràng.

Giả sử dự án có `package.json`, `package-lock.json`, mã nguồn và lệnh `npm run build` tạo thư mục `dist/`. Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:stable-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

Khi build:

```bash
docker build -t frontend:multi-stage .
docker run --rm -p 127.0.0.1:8080:80 frontend:multi-stage
```

Sau đó thử truy cập trang bằng trình duyệt hoặc `curl http://127.0.0.1:8080/`.

Trong image runtime:

- Base image là Nginx, không phải Node.js build stage.
- Chỉ nội dung `/app/dist/` được copy sang thư mục phục vụ của Nginx.
- `package.json`, `node_modules` và mã nguồn không tự được đưa sang bằng `COPY --from=build /app/dist/`.
- Lệnh khởi động Nginx dùng cấu hình của image Nginx, không kế thừa `CMD`/`ENTRYPOINT` từ stage build.

**Chú ý:** ví dụ chỉ phù hợp khi `dist/` chứa các file tĩnh và cấu hình Nginx mặc định đủ để phục vụ ứng dụng. SPA routing, compression, caching headers hoặc runtime config có thể cần bổ sung cấu hình Nginx. Nếu dự án xuất file vào `build/`, phải sửa đường dẫn copy cho đúng.

### Tránh copy toàn bộ `/app`

Không nên vô tình viết:

```dockerfile
COPY --from=build /app/ /usr/share/nginx/html/
```

Điều này có thể mang theo cả `node_modules`, source code, file cấu hình build hoặc dữ liệu không cần thiết. Kết quả vừa tăng kích thước vừa có thể làm lộ thông tin nội bộ. Chỉ copy `/app/dist/` hoặc tập artifact thật sự cần phục vụ.

## 8. Ví dụ backend Go: binary từ builder sang runtime

Go thường được dùng để minh họa multi-stage build vì có thể biên dịch thành binary độc lập với toolchain, trong điều kiện phù hợp.

Giả sử dự án có `go.mod`, `go.sum` và một ứng dụng tại `./cmd/app`. Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/app

FROM alpine:3.21 AS runtime
RUN apk add --no-cache ca-certificates
COPY --from=build /out/app /usr/local/bin/app

USER 65532:65532
ENTRYPOINT ["/usr/local/bin/app"]
```

Ý nghĩa:

- Stage `build` có compiler, module cache và mã nguồn.
- `--platform=$BUILDPLATFORM` cho phép stage compiler chạy theo kiến trúc của builder. `TARGETOS`/`TARGETARCH` điều khiển nền tảng binary đích.
- `CGO_ENABLED=0` phù hợp với nhiều chương trình Go thuần, nhưng không phải mọi dự án đều hỗ trợ chạy không có CGO.
- Stage `runtime` chỉ nhận binary và CA certificates phục vụ HTTPS, không mang toolchain Go.
- `USER 65532:65532` giảm quyền của tiến trình runtime; ứng dụng vẫn cần có quyền đọc/ghi các đường dẫn thực tế nó dùng.

Để build target `linux/amd64` bằng builder thích hợp:

```bash
docker buildx build --platform linux/amd64 \
  --load -t go-service:amd64 .
```

Để tạo image đa nền tảng bằng Buildx có builder hỗ trợ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/go-service:1.0 \
  --push .
```

Registry ví dụ phải được thay bằng địa chỉ có thật, quyền push tương ứng và quy trình kiểm thử trên nền tảng đích.

**Không thể mặc định dùng `scratch` cho mọi ứng dụng.** Image `scratch` không có thư viện hệ thống, shell, CA certificates hay công cụ chẩn đoán. Nếu binary dùng dynamic linking, đọc file timezone, truy cập CA hoặc cần cấu hình runtime khác, phải chủ động cung cấp những thành phần thiết yếu. Base runtime gọn là mục tiêu tốt nhưng phải đi cùng khả năng chạy đúng và khắc phục lỗi.

## 9. Từ đâu có thể copy ngoài một stage đã đặt tên?

`--from` không chỉ nhận tên stage hoặc chỉ số. Nó còn có thể tham chiếu **image bên ngoài** và **named build context** trong các cấu hình hỗ trợ.

### 9.1. Copy từ một image bên ngoài

Ví dụ dùng một file cấu hình mẫu từ image Nginx:

```dockerfile
FROM alpine:3.21 AS final
COPY --from=nginx:stable-alpine \
  /etc/nginx/nginx.conf /tmp/nginx-reference.conf
CMD ["cat", "/tmp/nginx-reference.conf"]
```

Ở đây `nginx:stable-alpine` là **image reference**. Builder có thể cần tải image đó từ registry rồi truy cập filesystem của image để lấy file. Nó không đồng nghĩa thêm Nginx làm runtime base.

Tình huống phù hợp là lấy một bộ file hoặc binary từ một image artifact đã được phát hành và kiểm chứng. Nên cân nhắc **pin image bằng digest** và đánh giá nguồn gốc vì tag có thể thay đổi.

### 9.2. Copy từ named build context

Với Buildx/BuildKit, bạn có thể cung cấp thêm một build context có tên. Ví dụ:

```bash
docker buildx build \
  --build-context assets=./assets \
  --load -t app-with-assets:dev .
```

Trong Dockerfile tương ứng:

```dockerfile
FROM alpine:3.21
COPY --from=assets /logo.svg /app/logo.svg
CMD ["cat", "/app/logo.svg"]
```

Ví dụ này yêu cầu thư mục `./assets` có `logo.svg`. Tên `assets` được cấp từ lệnh build, không phải là stage khai báo bằng `FROM ... AS assets`.

Nếu một tên trùng giữa stage và context, quy tắc phân giải tên của builder có thể gây nhầm lẫn. Dùng tên rõ ràng, tránh trùng và ghi chú nguồn artifact được kiểm soát trong CI.

### 9.3. Sai tên stage có thể kích hoạt hành vi kéo image

Giả sử có `FROM alpine AS builder` nhưng lại viết:

```dockerfile
COPY --from=buider /out/app /app
```

Tên `buider` bị sai chính tả. Builder có thể cố hiểu nó như một **image reference bên ngoài** và tải từ registry, dẫn đến lỗi như `pull access denied` hoặc `failed to resolve source metadata`. Khi gặp lỗi pull registry bất ngờ ở `COPY --from`, hãy kiểm tra tên stage trước khi thay proxy hoặc quyền registry.

## 10. Kiểm soát quyền sở hữu và quyền thực thi của artifact

Một binary có thể đã được biên dịch đúng nhưng không chạy được ở runtime vì thiếu quyền execute, không đọc được file hoặc ownership không phù hợp.

Các tùy chọn hữu ích:

```dockerfile
COPY --from=build --chown=10001:10001 \
  /out/app /usr/local/bin/app
```

hoặc với Dockerfile frontend hỗ trợ `--chmod`:

```dockerfile
COPY --from=build --chmod=0555 \
  /out/app /usr/local/bin/app
```

Các điểm cần lưu ý:

- `--chown` chỉ định UID/GID chủ sở hữu của file được copy, đặc biệt hữu ích khi runtime chạy với user không phải root.
- `--chmod` chỉ định mode theo cú pháp frontend hỗ trợ; cần xét file đó phải executable, writable hay read-only.
- Nếu copy một thư mục dữ liệu, quyền trên **từng file và thư mục** cũng quyết định ứng dụng có đọc/ghi được.
- Tên user/group chỉ dùng được khi môi trường đích có thông tin account tương ứng; dùng UID/GID số giúp rõ ràng hơn trên image tối giản.
- Một lệnh `COPY --from` không tự thiết lập `USER` của image; cần dùng chỉ dẫn `USER` riêng trong runtime stage.

Ví dụ runtime:

```dockerfile
FROM alpine:3.21
COPY --from=build --chown=10001:10001 \
  /out/app /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Dù gán quyền sở hữu, chương trình vẫn phải tương thích với thư viện, syscall và môi trường runtime. Lỗi `exec format error` thường liên quan kiến trúc binary; lỗi `no such file or directory` dù file tồn tại đôi khi do interpreter hoặc dynamic loader mà binary yêu cầu không có trong image đích.

## 11. Cache BuildKit và thứ tự sao chép đầu ra

Multi-stage build tạo lợi thế cho cache vì những bước ổn định có thể được tái sử dụng độc lập với các bước thay đổi thường xuyên.

Ví dụ:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
RUN npm run build

FROM nginx:stable-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

Khi chỉ sửa file trong `src/`:

- Bước `COPY package.json package-lock.json` và `RUN npm ci` có thể tiếp tục dùng cache nếu các đầu vào liên quan giữ nguyên.
- `COPY src/` có thay đổi, nên lệnh build artifact phụ thuộc source phải được xem xét chạy lại.
- `COPY --from=build` ở runtime sẽ nhận artifact đã được tạo, không dùng artifact cũ nếu nguồn thay đổi và BuildKit phát hiện input tương ứng.

Khi `package-lock.json` thay đổi, phần dependencies và các bước phụ thuộc có thể cần build lại. Cách đặt `COPY . .` trước `RUN npm ci` thường làm một thay đổi source nhỏ khiến cache của bước cài dependencies mất hiệu lực không cần thiết.

### Multi-stage không tự bảo đảm cache nhanh

Hiệu quả còn phụ thuộc:

- Thứ tự chỉ thị và tập file tham gia từng bước.
- `.dockerignore` có loại trừ file không liên quan hay không.
- Base image/digest, `ARG`, `ENV` và target platform có thay đổi hay không.
- Builder instance hiện tại có cache cần thiết hay là CI runner mới.
- Cache mount và external cache của BuildKit được quản lý ra sao.

Quan sát bằng:

```bash
docker build --progress=plain -t app:dev .
```

Đầu ra có thể ghi `CACHED` cho bước đã được tái sử dụng. Đừng nhầm build cache với layer ghi của container hoặc coi cache hit là bằng chứng artifact đã được kiểm thử/bảo mật.

## 12. Bảo mật: chỉ copy artifact đã kiểm tra

Một lý do quan trọng để chia stage là giảm thành phần không cần đưa vào image cuối. Tuy nhiên, **`COPY --from` không tự lọc secret hay lỗ hổng**. Nếu nguồn copy chứa file nhạy cảm, chúng vẫn có thể xuất hiện trong runtime image.

### 12.1. Tránh sao chép toàn bộ filesystem

Không nên làm:

```dockerfile
FROM alpine:3.21 AS runtime
COPY --from=build / /
```

Lệnh này có thể mang công cụ build, mã nguồn, cache, file cấu hình và dữ liệu trung gian từ builder sang runtime, phá hỏng mục tiêu thu nhỏ image và tăng bề mặt tấn công. Hãy copy **đúng artifact cần chạy**.

### 12.2. Không đưa secret vào layer build

Ví dụ rủi ro:

```dockerfile
# KHÔNG DÙNG CHO PRODUCTION
ARG API_TOKEN
RUN echo "$API_TOKEN" > /out/token.txt
```

Dù stage runtime không copy `/out/token.txt`, secret vẫn có thể xuất hiện trong cache, history, build logs hoặc provenance của build. Không nên xem “final image không có file” là cơ chế bảo vệ đầy đủ.

Khi build cần credential, dùng BuildKit secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

RUN --mount=type=secret,id=package_token \
    test -s /run/secrets/package_token \
    && echo "Secret provided for this build step"
```

Secret mount không tự tạo filesystem layer chứa secret. Nhưng script trong bước `RUN` vẫn có thể cố ý hoặc vô ý in/copy secret; cần kiểm soát logic build, quyền CI và khả năng truy cập cache.

### 12.3. Kiểm tra đầu ra, không chỉ kiểm tra build thành công

Một pipeline tốt cần:

1. Build artifact với dependencies và nguồn có phiên bản rõ ràng.
2. Chạy test/lint/scanning theo mức độ rủi ro.
3. Chỉ chuyển artifact đã được xác minh vào runtime stage.
4. Kiểm tra image cuối: thành phần, quyền user, entrypoint, CA, thư viện và khả năng chạy.
5. Định danh image bằng digest, quản lý provenance/SBOM khi có yêu cầu và triển khai qua registry có kiểm soát.

Một stage tên `verify` không có tác dụng bảo đảm chất lượng nếu nó không thực sự chạy kiểm tra hoặc không được đưa vào luồng CI.

## 13. Những lỗi thường gặp với `COPY --from`

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `COPY --from=build` báo không có file nguồn | Output ở đường dẫn khác hoặc stage chưa tạo artifact | Kiểm tra `RUN` tạo file, `WORKDIR` và dùng đường dẫn tuyệt đối |
| `COPY --from=builder` cố truy cập registry | Gõ sai tên stage, tên bị hiểu thành image | Soát `FROM ... AS ...` và `--from` |
| Runtime chạy lỗi `no such file or directory` dù file tồn tại | Thiếu dynamic loader/interpreter, thư viện, hoặc đường dẫn shebang sai | Kiểm tra binary/linking và base image/runtime dependencies |
| Runtime báo `permission denied` | Artifact không có quyền execute hoặc UID/GID thiếu quyền | Kiểm tra mode, `--chmod`, `--chown` và `USER` |
| Runtime image vẫn rất lớn | Copy cả source/dependencies hoặc dùng stage build làm base runtime | Copy đúng artifact, chọn base runtime phù hợp |
| `ENV`/`CMD` trong builder không có ở runtime | `COPY --from` chỉ sao chép filesystem được chọn, không copy image config | Khai báo lại cấu hình ở runtime stage |
| `--target runtime` không chạy test stage | Stage test không thuộc đường phụ thuộc runtime và CI không build target test | Gắn stage verify vào dependency hoặc gọi test target riêng trong CI |
| Build trên AMD64 chạy lỗi trên ARM64 | Binary được biên dịch sai target arch, runtime image/platform không khớp | Kiểm tra Buildx platform, cross-compilation và chạy test trên target |
| Build cache không được tái sử dụng | Builder khác, input thay đổi, dependency stage hoặc context đổi | Xem `--progress=plain`, cache nguồn và tập file đầu vào |
| File static không hiển thị | Đường dẫn `dist`/`build` sai hoặc copy sai đích | Kiểm tra artifact path và cấu hình server |

### Quy trình debug nhanh

Khi `COPY --from=build /out/app ...` báo lỗi:

```bash
# Chỉ build stage nguồn để kiểm tra artifact.
docker build --target build -t debug-build-stage .

# Nếu stage có shell và các công cụ cần thiết:
docker run --rm --entrypoint sh debug-build-stage \
  -c 'ls -la /out'
```

Lệnh minh họa yêu cầu có stage `build` và image target chứa `sh`; với image `scratch` hoặc distroless, cách này không áp dụng. Với driver `docker-container` có thể cần thêm `--load` khi build target phục vụ `docker run`.

Sau đó kiểm tra Dockerfile cuối:

```bash
docker build --progress=plain -t app:runtime .
docker image inspect app:runtime
```

Nếu thành công nhưng runtime vẫn lỗi, kiểm tra đường dẫn file, quyền, kiến trúc, thư viện và cấu hình `ENTRYPOINT`/`CMD`. Không sửa ngẫu nhiên registry credentials trước khi loại trừ lỗi tên stage.

## 14. Câu hỏi và bài tập

**Bài 1 – Tên stage và chỉ số.** Vì sao `COPY --from=builder` thường dễ bảo trì hơn `COPY --from=0`? Điều gì có thể xảy ra khi thêm một stage mới vào đầu Dockerfile đang dùng chỉ số?

**Bài 2 – Đường dẫn nguồn.** Stage `build` có `WORKDIR /src` và `RUN echo done > artifact.txt`. Stage runtime viết `COPY --from=build /artifact.txt /app/artifact.txt` và lỗi. Đường dẫn nguồn nào đúng? Vì sao?

**Bài 3 – Sao chép metadata.** Stage build có `ENV APP_MODE=release` và `CMD ["node","server.js"]`. Runtime `FROM alpine` rồi `COPY --from=build /out/app /app`. Runtime có tự nhận ENV/CMD cũ không? Cần khai báo gì?

**Bài 4 – Test có thực sự chạy?** Có ba stage `build`, `test` và `runtime`. Runtime chỉ copy từ build. CI chỉ chạy `docker build --target runtime`. Có thể khẳng định test stage đã chạy không? Nêu hai cách làm cho kiểm thử trở thành điều kiện phát hành.

**Bài 5 – Frontend.** Một build stage Node.js tạo thư mục `/app/dist`. Image cuối dùng Nginx. Viết lệnh `COPY --from` phù hợp và giải thích vì sao không nên copy toàn bộ `/app`.

**Bài 6 – Runtime binary.** Image final có file `/usr/local/bin/app` nhưng container báo `no such file or directory`. Kể hai nguyên nhân ngoài việc file thực sự không tồn tại và bước kiểm tra tiếp theo.

**Bài 7 – Bảo mật.** Multi-stage build có thể làm image runtime nhỏ hơn, nhưng có loại bỏ hoàn toàn khả năng secret bị lộ qua build cache/log/provenance không? Bạn sẽ xử lý secret lúc build như thế nào?

### Đáp án định hướng

1. Tên stage không phụ thuộc vị trí nên ổn định hơn khi sắp xếp lại `FROM`; chỉ số có thể trỏ nhầm stage.
2. `/src/artifact.txt` vì `WORKDIR` ảnh hưởng nơi lệnh `RUN` tạo file, còn `COPY --from` lấy đường dẫn từ root filesystem của stage nguồn.
3. Không. Phải cấu hình `ENV`/`CMD`/`ENTRYPOINT` và những metadata cần thiết trong stage runtime.
4. Không. CI có thể build target `test` trước rồi chỉ phát hành khi pass, hoặc runtime copy đầu ra từ stage `verify` nằm trên đường phụ thuộc bắt buộc.
5. `COPY --from=build /app/dist/ /usr/share/nginx/html/`. Copy cả `/app` có thể mang source, dependencies và file nhạy cảm.
6. Thiếu dynamic loader/interpreter hoặc binary sai kiến trúc; kiểm tra file type, linking, base image và target platform.
7. Không. Dùng BuildKit secret mount, giới hạn quyền CI, không ghi/in secret vào layer và chỉ copy artifact cần thiết sang image cuối.

## Ghi nhớ

- **`FROM ... AS name`** đặt tên cho stage để thể hiện mục đích và giúp Dockerfile dễ refactor.
- **`COPY --from=name /source /dest`** copy file/thư mục từ filesystem của stage nguồn; đường dẫn nguồn bắt đầu từ root của stage nguồn, không từ `WORKDIR` của stage ấy.
- **`COPY --from` không tự copy image metadata** như `ENV`, `CMD`, `ENTRYPOINT` hoặc toàn bộ công cụ build. Runtime stage phải khai báo và cài các thành phần nó thật sự cần.
- **`--target`** giúp build riêng stage để kiểm tra; các stage kiểm thử độc lập không mặc nhiên chạy khi chỉ build image cuối.
- Multi-stage chỉ phát huy lợi ích khi bạn **copy đúng artifact**, quản lý quyền, dependencies runtime, cache và provenance, đồng thời có quy trình kiểm thử kết quả.

Đặt tên stage và copy đầu ra có chủ đích giúp Dockerfile phân tách rõ build/test/runtime, giảm thành phần dư thừa và tạo image dễ triển khai hơn. Khi kết hợp với BuildKit, Buildx và Compose, đây là một kỹ thuật quan trọng để tối ưu bản dựng, kiểm soát chuỗi cung ứng và xử lý lỗi triển khai một cách có bằng chứng.
