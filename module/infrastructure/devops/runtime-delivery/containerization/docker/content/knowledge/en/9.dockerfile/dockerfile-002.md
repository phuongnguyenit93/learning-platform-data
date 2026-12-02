# FROM và lựa chọn image nền phù hợp

## 1. Mục tiêu bài học

Trong Dockerfile, lệnh `FROM` là điểm xuất phát để đóng gói ứng dụng thành Docker image. Quyết định chọn image nền ảnh hưởng trực tiếp đến **khả năng chạy ứng dụng**, **dung lượng phân phối**, **tốc độ build**, **khả năng vá lỗi**, **bề mặt tấn công** và **cách xử lý sự cố khi container hoạt động**.

Một image rất nhỏ chưa chắc là lựa chọn tốt. Ví dụ, ứng dụng Python dùng thư viện native có thể dễ cài đặt trên Debian slim nhưng gặp vấn đề tương thích hoặc phải biên dịch thêm khi dùng Alpine. Ngược lại, một ứng dụng Go biên dịch tĩnh có thể không cần đầy đủ bộ công cụ của một bản phân phối Linux trong image chạy cuối cùng.

Bài thuộc chương **Dockerfile** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Bài kết nối `FROM` với kiến trúc Docker Engine, image và container, BuildKit, multi-stage build, quản lý tài nguyên, tối ưu bản dựng và bảo mật chuỗi cung ứng.

Sau khi học, bạn có thể:

- Giải thích cú pháp, vai trò và phạm vi của lệnh `FROM` trong Dockerfile.
- Phân biệt **repository**, **tag**, **digest**, **nền tảng CPU/OS** và **image manifest/index**.
- So sánh Debian/Ubuntu, Alpine, distroless/chiseled, `scratch` và image runtime theo ngôn ngữ.
- Chọn image nền dựa trên runtime, native dependencies, CA certificates, khả năng debug, độ tin cậy, lịch cập nhật và quy mô image.
- Dùng multi-stage build để tách môi trường **build** và **runtime**.
- Kiểm tra image và thực hiện bước cập nhật, cố định phiên bản, quét lỗ hổng theo quy trình phù hợp.

## 2. `FROM` làm gì trong Dockerfile?

`FROM` khai báo **image nền hoặc stage trước đó** mà một giai đoạn build sẽ bắt đầu từ đó. Nó cung cấp filesystem và metadata nền để các chỉ thị tiếp theo như `WORKDIR`, `RUN`, `COPY`, `USER` và `CMD` xây dựng image mới.

Ví dụ:

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app
COPY app.py .
CMD ["python", "app.py"]
```

Ý nghĩa từng dòng:

1. `FROM` chọn image Python trên nền Debian Bookworm bản slim. Nó cung cấp Python và các thành phần runtime có sẵn trong image.
2. `WORKDIR` đặt thư mục làm việc bên trong image/container.
3. `COPY` đưa file `app.py` từ build context vào image mới.
4. `CMD` khai báo lệnh mặc định khi tạo container.

**`FROM` không chạy container.** Nó hướng dẫn builder xác định nền tảng cho quá trình tạo **image**. Chỉ khi dùng `docker run`/Compose hoặc công cụ triển khai tương ứng, Docker Engine mới tạo và khởi chạy container từ image đã build.

### 2.1 Cú pháp tổng quát

```dockerfile
FROM [--platform=<platform>] <image> [AS <stage-name>]
```

Trong cú pháp trên:

- `<image>` là tham chiếu image, ví dụ `alpine:3.21`, `python:3.13-slim-bookworm` hoặc `registry.example.com/team/base:1.4`.
- `--platform` là tùy chọn chọn nền tảng cụ thể, ví dụ `linux/amd64` hoặc `linux/arm64`.
- `AS <stage-name>` đặt tên cho stage, cho phép các lệnh sau truy cập stage đó, chẳng hạn `COPY --from=build ...`.

Một Dockerfile phải có `FROM` để xác định stage (ngoại trừ các khai báo trước `FROM` được Dockerfile frontend cho phép như `ARG` toàn cục và một số directive). Mỗi `FROM` mới bắt đầu một **build stage**. Không phải mọi stage đều xuất hiện trong image cuối cùng.

### 2.2 `FROM` không luôn trỏ tới registry

Một ví dụ dùng stage trước đó làm nền:

```dockerfile
FROM alpine:3.21 AS base
RUN mkdir -p /opt/example

FROM base AS test
RUN echo "Stage test" > /opt/example/result.txt
```

Ở đây, `FROM base` tham chiếu **stage có tên `base` trong cùng Dockerfile**, không yêu cầu registry có một image tên `base`.

`FROM scratch` là trường hợp đặc biệt: `scratch` biểu diễn một filesystem bắt đầu trống, không phải image Linux tối giản chứa shell. Nó thường hữu ích cho chương trình đã được đóng gói sao cho không phụ thuộc thư viện/runtime bên ngoài.

## 3. Image reference: tên, tag và digest

### 3.1 Repository và tag

Ví dụ:

```text
docker.io/library/python:3.13-slim-bookworm
|______________________| |_________________|
        repository              tag
```

- **Repository** định danh nơi quản lý các phiên bản image.
- **Tag** là tên tham chiếu dễ đọc như `3.13-slim-bookworm` hoặc `1.4.2`.
- Nếu không ghi registry rõ ràng, Docker thường dùng registry mặc định theo quy tắc phân giải tên.
- Nếu không ghi tag/digest, Docker thường sử dụng tag mặc định `latest`; **`latest` không có nghĩa mới nhất về bảo mật hoặc phiên bản**.

Tag **có thể được cập nhật để chỉ tới nội dung image khác**. Cùng Dockerfile dùng `FROM python:3.13-slim-bookworm` ở hai thời điểm có thể xây trên hai phiên bản filesystem khác nhau nếu upstream đã cập nhật tag và builder lấy lại image.

Việc đặt tag rõ ràng giúp thể hiện chủ đích tương thích, nhưng chưa đảm bảo các byte luôn giống nhau.

### 3.2 Digest: cố định nội dung tham chiếu

Image reference có thể dùng digest theo dạng:

```dockerfile
# Ví dụ cú pháp; thay dấu giữ chỗ bằng digest thực tế đã xác minh.
FROM python:3.13-slim-bookworm@sha256:<digest-thuc-te>
```

Dòng ví dụ này **không thể build trực tiếp** vì `<digest-thuc-te>` chỉ là ký hiệu. Digest thực tế là chuỗi SHA-256 hợp lệ do registry cung cấp.

So sánh:

| Tham chiếu | Ưu điểm | Giới hạn |
| --- | --- | --- |
| `python:3.13-slim-bookworm` | Dễ đọc, thể hiện dòng runtime và distro | Tag có thể thay đổi; build sau có thể dùng nội dung mới |
| `python@sha256:<digest>` | Khóa nội dung theo digest được chỉ định | Ít dễ đọc; phải chủ động cập nhật khi có bản vá |
| `python:3.13-slim-bookworm@sha256:<digest>` | Vừa nêu chủ đích phiên bản, vừa khóa nội dung | Phải theo dõi digest và tự cập nhật khi cần |

**Digest cố định nội dung, không chứng minh nội dung đó an toàn.** Một image được pin digest vẫn có thể có lỗ hổng nghiêm trọng, nguồn phát hành không đáng tin hoặc đã hết hỗ trợ.

### 3.3 Manifest, image index và đa kiến trúc

Các tag phổ biến có thể trỏ đến **image index/manifest list**, liệt kê image cho nhiều nền tảng, ví dụ `linux/amd64` và `linux/arm64`. Khi pull/build, Docker chọn biến thể phù hợp với platform được yêu cầu và các khả năng có sẵn.

Digest của **index** khác digest của **manifest cho một nền tảng cụ thể**. Khi pin digest, cần biết digest đang khóa index nhiều kiến trúc hay một manifest cụ thể, nhất là trong pipeline chạy trên nhiều loại CPU.

Không nên suy đoán image hỗ trợ ARM64 chỉ vì tên tag giống image AMD64; hãy kiểm tra metadata và khả năng có manifest cho nền tảng cần triển khai.

## 4. Tiêu chí chọn image nền đúng yêu cầu

Không tồn tại một base image tối ưu cho mọi ứng dụng. Nên cân nhắc theo **khả năng chạy đúng**, rồi mới đến tối ưu và bảo mật.

| Tiêu chí | Câu hỏi cần trả lời | Hệ quả thực tế |
| --- | --- | --- |
| Runtime và phiên bản | Ứng dụng cần Python/Node/Java/.NET/Go phiên bản nào? | Phải tương thích language runtime, ABI và framework |
| Native dependencies | Có thư viện C/C++, extension, font, media codec hoặc binary bên ngoài không? | Ảnh hưởng chọn glibc/musl, package manager, khả năng cài dependency |
| Hệ điều hành/nền tảng | Cần `linux/amd64`, `linux/arm64` hay Windows? | Image phải có manifest tương ứng; binary phải đúng CPU/OS |
| Lịch hỗ trợ/vá lỗi | Base distro và runtime còn được duy trì không? | Image hết hỗ trợ khó vá và tăng rủi ro vận hành |
| Nguồn phân phối | Registry, publisher và pipeline phát hành có đáng tin không? | Giảm nguy cơ image giả mạo, typosquatting, supply chain attack |
| Quyền mặc định | Image chạy root hay non-root? Có cần capabilities đặc biệt không? | Quyết định mức đặc quyền của tiến trình trong container |
| Kích thước | Cần tải image tới bao nhiêu node, bao lâu, chi phí registry thế nào? | Ảnh hưởng tốc độ phân phối và dung lượng lưu trữ |
| Debug và vận hành | Có cần shell, package tool, CA, timezone, DNS tools không? | Image quá tối giản có thể khó điều tra sự cố |
| Tuân thủ và chuẩn tổ chức | Có tiêu chuẩn SBOM, chữ ký, license, nguồn nội bộ không? | Phải đáp ứng quy trình quản lý phần mềm và bằng chứng |
| Tính tái lập | Có cần build giống nhau giữa CI và production không? | Cân nhắc pin digest và kiểm soát phiên bản dependency |

**Đặt ưu tiên theo bối cảnh:** image nhỏ là lợi thế, nhưng không nên đánh đổi tính đúng đắn của ứng dụng, khả năng vá lỗi hoặc phương án xử lý sự cố chỉ để giảm một vài megabyte.

### 4.1 Phân biệt độ nhỏ và bề mặt tấn công

Giảm số công cụ và package **có thể** giảm số thành phần dễ bị khai thác, nhưng không thể suy ra “image nhỏ chắc chắn an toàn hơn”. Một image nhỏ vẫn có thể chứa runtime lỗi thời hoặc phụ thuộc bị tấn công.

Bảo mật cần đánh giá **toàn bộ nội dung thực tế**, nguồn phát hành, quyền runtime, cấu hình container, tần suất cập nhật và các biện pháp scan/verify.

## 5. Các nhóm image nền thông dụng

### 5.1 Image ngôn ngữ trên Debian/Ubuntu

Ví dụ minh họa:

```dockerfile
FROM python:3.13-slim-bookworm
```

Image nhóm này thường có hệ sinh thái package phong phú, runtime dễ tương thích với thư viện đã xây dựng cho Linux có **glibc**, phù hợp với nhiều ứng dụng Python, Node.js hoặc Java có native modules.

Ưu điểm:

- Phần mềm và tài liệu phát triển phổ biến.
- Nhiều thư viện native và prebuilt wheels/packages có khả năng tương thích tốt.
- Có thể cài OS packages cần thiết trong **build stage** bằng công cụ của distro.

Đánh đổi:

- Có thể chứa nhiều thành phần hơn image runtime tối giản.
- Vẫn phải cập nhật base image và các phụ thuộc của ứng dụng.
- Biến thể `slim` có thể thiếu những package/tool mà môi trường phát triển đầy đủ vốn có.

Không nên mặc định Debian slim luôn lớn hơn Alpine một lượng cố định; kích thước phụ thuộc phiên bản, runtime và các file thực tế của từng image.

### 5.2 Alpine Linux

Ví dụ:

```dockerfile
FROM alpine:3.21
```

Alpine thường có kích thước cơ sở nhỏ, dùng **musl libc** và công cụ quản lý package `apk`. Đây là lựa chọn tốt cho một số ứng dụng và binary được chuẩn bị phù hợp.

**Cần kiểm tra trước khi dùng Alpine:**

- Native dependencies có tương thích musl hay chỉ xây cho glibc?
- Python wheels và Node native addons có phiên bản phù hợp nền tảng Alpine không?
- Nếu phải biên dịch các package, thời gian build và kích thước lớp bổ sung có còn tốt hơn Debian slim không?
- Công cụ chẩn đoán và CA certificates/timezone cần cho ứng dụng có sẵn hay phải bổ sung?

Một số lỗi “chạy trên Debian nhưng không chạy trên Alpine” là vấn đề libc/native binary, không phải lỗi Dockerfile `FROM` nói chung.

### 5.3 Distroless và chiseled runtime

Các image kiểu **distroless** hoặc **chiseled** tập trung chứa thành phần runtime cần thiết, thường không có shell, package manager hoặc nhiều công cụ phát triển.

Ví dụ tham chiếu cho ứng dụng Go đã biên dịch tĩnh:

```dockerfile
FROM gcr.io/distroless/static-debian12:nonroot
```

Ưu điểm: hạn chế công cụ không cần thiết trong môi trường chạy cuối cùng và có thể hỗ trợ chính sách chạy non-root. Đánh đổi: khó thao tác `docker exec ... sh`, khó cài gói chẩn đoán trực tiếp khi sự cố xảy ra. Phải chuẩn bị logging, metrics, healthcheck và phương án debug từ bên ngoài.

Không phải mọi image distroless đều giống nhau về libc, CA store, timezone, kiến trúc CPU hoặc user mặc định. Ví dụ `static` phù hợp với binary đủ độc lập; ứng dụng cần thư viện động phải dùng runtime base có những thư viện đó.

### 5.4 `scratch`: filesystem rỗng

`scratch` dành cho trường hợp ứng dụng có thể chạy mà không cần shell, linker hoặc thư viện runtime bên ngoài image:

```dockerfile
FROM scratch
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Đây là đoạn **runtime stage** minh họa, chỉ hoạt động khi stage `build` đã tạo binary `/out/server` tương thích. Nếu binary liên kết động mà thiếu interpreter/shared libraries, container sẽ không khởi chạy được dù file tồn tại.

Image `scratch` không tự có `/bin/sh`, `curl`, `ls`, kho CA, database timezone hoặc `/etc/passwd`. Nếu ứng dụng cần TLS root certificates hoặc timezone data, phải cung cấp phù hợp hoặc chọn base khác. Lựa chọn `USER` bằng UID/GID số giúp tránh phụ thuộc vào tên user vốn không tồn tại trong filesystem rỗng.

`scratch` không phải mặc định tốt nhất cho mọi dịch vụ; nó phù hợp nhất khi đã hiểu rõ dependency và cách quan sát ứng dụng.

### 5.5 Image nền Windows

Ứng dụng Windows containers cần base image Windows và cấu hình platform/host thích hợp. Không thể dùng image Linux thông thường để chạy ứng dụng phụ thuộc Windows APIs. Những base image như Server Core hoặc Nano Server có bộ API và mức tương thích khác nhau; phải xét phiên bản host/container OS và hình thức cô lập phù hợp.

Các ví dụ shell, `apt`, `apk` và Linux PID namespaces trong bài không áp dụng nguyên xi cho Windows containers.

### 5.6 Image build và image runtime không nhất thiết giống nhau

Một stage có compiler, package manager, test tool và debug symbol chỉ cần ở **lúc build**. Stage runtime có thể bỏ những công cụ đó nếu binary hoặc ứng dụng đóng gói chạy được độc lập.

Đây là lý do multi-stage build thường vừa **giảm kích thước runtime** vừa giảm thành phần không cần thiết đưa vào production, mà không buộc build stage quá nghèo công cụ.

## 6. Các mẫu lựa chọn theo workload

| Loại ứng dụng | Base thường cân nhắc | Kiểm tra bắt buộc |
| --- | --- | --- |
| Python web dùng wheel/native extension | Image Python trên Debian slim | Version Python, ABI/glibc, dependency apt, CA, non-root |
| Python thuần, ít dependency | Python slim; Alpine nếu dependency đã tương thích | Tốc độ cài package và tình trạng wheel trên musl |
| Node.js với native addons | Image Node phù hợp distro/ABI | glibc/musl, phiên bản Node, toolchain build, user |
| Java JVM | Image JRE/runtime được duy trì, chiseled/distroless nếu tương thích | Phiên bản JVM, TLS, fonts, locale, memory ergonomics |
| Go biên dịch tĩnh | Distroless static hoặc `scratch` | CGO, CA, timezone, DNS, CPU architecture |
| Go/C/C++ liên kết động | Distro/runtime image có thư viện tương thích | Dynamic loader, glibc/musl, `ldd` trong build/debug stage |
| Tiện ích CLI/batch cần shell | Alpine/Debian slim tùy binary | Shell, coreutils, quyền, lifecycle, lịch chạy |
| Windows service | Windows base được hỗ trợ | Host OS compatibility, Windows APIs và isolation |

Tên tag trong bảng chỉ là **nhóm tham chiếu**. Khi triển khai thực tế, phải đối chiếu image digest, trạng thái hỗ trợ phiên bản và kết quả kiểm tra trên kiến trúc mục tiêu.

## 7. Multi-stage build: tách công cụ build khỏi môi trường chạy

Một Dockerfile có nhiều lệnh `FROM` tạo nhiều stage. Builder có thể sử dụng image nền khác nhau cho từng stage, rồi chỉ chuyển artifact cần thiết sang stage runtime.

```mermaid
flowchart LR
  SRC["Mã nguồn + go.mod/go.sum"] --> B["Stage build: golang image + toolchain"]
  B --> BIN["Binary /out/server"]
  BIN --> R["Stage runtime: distroless static"]
  R --> IMG["Image phát hành"]
  IMG --> C["Container trên Docker Engine"]
```

### 7.1 Ví dụ Go: builder đầy đủ, runtime tối giản

Ví dụ Dockerfile giả định dự án có `go.mod`, `go.sum` và package `main` tại `./cmd/server`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: dùng toolchain trên kiến trúc máy build.
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

# BuildKit cung cấp TARGETOS/TARGETARCH tự động, khai báo ARG để dùng trong stage.
ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download

COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

# Stage 2: image chạy không mang theo compiler, module cache.
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Những điểm chính:

1. `FROM --platform=$BUILDPLATFORM` chọn image toolchain chạy theo kiến trúc của **builder** để tránh phải giả lập compiler khi cross-compile bằng Go.
2. BuildKit cung cấp `TARGETOS` và `TARGETARCH` cho nền tảng output; `ARG` trong stage giúp lệnh `RUN` sử dụng được chúng.
3. `CGO_ENABLED=0` giúp tạo binary Go không phụ thuộc C runtime trong trường hợp mã nguồn và dependency hỗ trợ. Nếu project cần CGO, phải có chiến lược build/runtime khác.
4. `COPY --from=build` chuyển đúng binary sang stage runtime; Go toolchain và module cache không cần được sao chép.
5. `USER 65532:65532` xác định UID/GID chạy không phải root. Container vẫn cần các quyền filesystem và network phù hợp.
6. Base runtime không có shell thông thường. Phải kiểm tra cách quan sát log/health và TLS trước khi chuyển production.

**Tính tương thích là điều kiện tiên quyết:** ví dụ chỉ build được khi code và dependencies hỗ trợ CGO tắt và có package `./cmd/server`. Nếu ứng dụng dùng C library, plugin hoặc file runtime đặc thù, cần xem xét lại stage runtime và nội dung `COPY`.

### 7.2 `FROM` chỉ định stage đích nào?

Khi Dockerfile có nhiều stage, output mặc định thường là **stage cuối cùng**. Có thể build riêng stage đặt tên để debug hoặc chạy kiểm thử:

```bash
docker build --target build -t example-go:build .
docker build -t example-go:runtime .
```

Ví dụ này chỉ có ý nghĩa trong thư mục chứa Dockerfile và mã nguồn Go phù hợp. Nếu build target `build`, output có thể còn chứa compiler và source; **không nên phát hành nhầm build stage thành runtime image**.

### 7.3 Vì sao không ép mọi stage dùng cùng một base?

Build stage thường cần compiler, header, git, package tooling hoặc test utilities. Runtime stage cần ít thứ hơn: binary, runtime libraries, certificates và các file cấu hình thực sự phải có.

Nếu chọn một image tối giản cho **toàn bộ các stage**, bạn có thể mất rất nhiều thời gian để tự cài lại toolchain. Nếu giữ image build lớn làm image runtime, bạn đưa cả compiler và công cụ không cần thiết vào sản phẩm phát hành. Multi-stage giúp tách hai tối ưu khác nhau.

## 8. Multi-platform: tránh lỗi sai kiến trúc

Một image cho `linux/amd64` không nhất thiết chạy được trên `linux/arm64` nếu không có hỗ trợ hoặc hình thức giả lập phù hợp. Lỗi thường gặp là `exec format error` hoặc registry báo không có manifest cho platform được yêu cầu.

Kiểm tra các nền tảng mà một tham chiếu registry quảng bá, khi Buildx sẵn có:

```bash
docker buildx imagetools inspect python:3.13-slim-bookworm
```

Khi build:

```bash
docker buildx build --platform linux/amd64 -t example-app:amd64 .
```

Lệnh ví dụ cần Dockerfile và source hợp lệ trong thư mục hiện hành. Phạm vi output của Buildx phụ thuộc driver/builder và các flag `--load`/`--push`; **không mặc định** mọi builder tự nạp image vào Docker Engine local sau khi build.

### 8.1 `FROM --platform`: đặt khi nào?

Ví dụ dùng automatic platform variables:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
ARG TARGETOS
ARG TARGETARCH
```

Trong stage build, toolchain chạy trên `BUILDPLATFORM` và có thể tạo artifact cho `TARGETPLATFORM` qua `TARGETOS`/`TARGETARCH`. Trong runtime stage, thường để nền tảng được chọn theo `docker buildx build --platform ...`, trừ khi có lý do thật sự phải cố định.

**Tránh ghi cứng `FROM --platform=linux/amd64` cho mọi stage** nếu cần phát hành multi-platform; điều đó có thể ép một image kiến trúc duy nhất, khiến build cross-platform khó hoặc thất bại.

### 8.2 Build đa nền tảng và các giới hạn

Ví dụ lệnh đẩy image multi-platform đến registry riêng khi CI có quyền và builder hỗ trợ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/example-app:1.0 .
```

`registry.example.com` và tên app là **địa chỉ minh họa**. Không chạy lệnh này nếu chưa có registry, quyền push và quy trình kiểm soát phiên bản.

Để build đa nền tảng thành công, cần có base image tương ứng cho mỗi platform, toolchain hỗ trợ cross-compilation hoặc cơ chế giả lập/native builders, và mọi dependency/binary runtime phải tương thích kiến trúc output.

## 9. Biến `ARG` có thể ảnh hưởng `FROM` như thế nào?

Dockerfile cho phép khai báo `ARG` **trước `FROM`** để chọn base image linh hoạt:

```dockerfile
ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime

WORKDIR /app
COPY app.py .
CMD ["python", "app.py"]
```

Thay biến tại build:

```bash
docker build --build-arg PYTHON_VERSION=3.13 -t example-python:demo .
```

**Ba điểm cần lưu ý:**

- `ARG` trước `FROM` nằm ở phạm vi toàn cục phục vụ việc phân giải `FROM`; nếu muốn dùng giá trị đó trong lệnh `RUN` sau `FROM`, thường cần khai báo lại `ARG PYTHON_VERSION` bên trong stage.
- Dùng `ARG` để thay image version không được phép biến CI thành quy trình chọn image tùy tiện. Giá trị phải được kiểm soát, xác thực và phê duyệt như dependency.
- Không đưa secret vào `ARG`. Build args có thể xuất hiện trong metadata, log hoặc lịch sử build tùy cách sử dụng.

Biến `ARG` cho phép tái sử dụng Dockerfile, nhưng khả năng tái lập vẫn phụ thuộc khóa cụ thể của base image, phiên bản dependency và những thao tác build tạo ra artifact.

## 10. Chọn image tin cậy và quản lý vòng đời bản vá

### 10.1 Xác định nguồn và người duy trì

Trước khi dùng image nền, hãy xác định:

1. **Registry** có phải nơi được tổ chức cho phép không?
2. **Publisher/namespace** có đúng nhà phát hành hoặc đơn vị duy trì mong đợi không?
3. Image có chính sách phát hành, lịch hỗ trợ, thông báo bảo mật và hướng dẫn cập nhật không?
4. Có bằng chứng về nguồn gốc build, chữ ký, attestation hoặc SBOM khi chính sách yêu cầu không?
5. Image có phiên bản cho nền tảng cần triển khai không?
6. Base image đã từng được đánh giá tương thích với ứng dụng và scan trong pipeline chưa?

Một cái tên trông giống image “chính thức” không đủ để tin cậy: registry có thể chứa repository giả mạo hoặc tên dễ nhầm. Kiểm tra **đúng repository và nhà phát hành**, không chỉ tag đẹp.

### 10.2 Cố định digest và kế hoạch cập nhật

Hai mục tiêu cần thực hiện đồng thời:

- **Reproducibility:** cùng input build phải tham chiếu đúng phiên bản base image đã kiểm soát. Pin digest giúp tránh thay đổi bất ngờ do tag bị cập nhật.
- **Security maintenance:** digest không tự thay đổi; để nhận bản vá bảo mật, phải có quá trình phát hiện bản mới, kiểm tra, thay digest, build, test rồi deploy.

Vì vậy, pin digest mà không cập nhật sẽ khiến ứng dụng dần lỗi thời. Ngược lại, luôn dùng tag thay đổi tự do mà không kiểm thử cũng có thể gây regression.

Chu trình thường dùng:

```mermaid
flowchart LR
  V["Chọn nguồn và phiên bản"] --> P["Xác minh tag, digest và platform"]
  P --> B["Build image ứng dụng"]
  B --> S["Scan CVE / kiểm tra SBOM và provenance"]
  S --> T["Test chức năng, integration, compatibility"]
  T --> R["Phát hành, triển khai và quan sát"]
  R --> U["Theo dõi bản vá upstream"]
  U --> P
```

Không dựa duy nhất vào số lượng CVE do scanner báo: cần kiểm tra mức độ nghiêm trọng, khả năng khai thác, package có thực sự được dùng, tình trạng bản vá và tác động tới workload.

### 10.3 `--pull`, cache và bản vá

Trong tình huống dùng tag không pin digest, builder có thể tái sử dụng base image đã lưu hoặc metadata trước đó. Khi cần kiểm tra phiên bản mới từ registry:

```bash
docker build --pull -t example-app:refreshed .
```

Lệnh `--pull` yêu cầu kiểm tra/lấy base image mới hơn khi có; nó **không** khắc phục việc code ứng dụng dùng dependency có lỗ hổng và không thay digest cố định bằng một nội dung khác.

Lưu ý:

- `--no-cache` bỏ cache của các bước build thích hợp, nhưng **không thay thế `--pull`** trong quyết định cập nhật base image.
- Khi base image thay đổi, các bước phụ thuộc có thể phải build lại, làm tăng thời gian CI nhưng cần thiết để cập nhật.
- BuildKit/buildx có nhiều backend cache, cần biết builder nào và nguồn cache nào đang được dùng.
- Trong pipeline có yêu cầu tái lập nghiêm ngặt, nên kiểm soát digest ngay từ trước build và cập nhật theo quy trình.

### 10.4 Hạn chế bí mật và quyền runtime

Không đặt token, mật khẩu hoặc khóa riêng vào `ARG`/`ENV` trong Dockerfile để rồi coi chúng là “bí mật” sau khi image được build. Với BuildKit, dùng secret/SSH mount thích hợp cho thao tác build cần xác thực.

Cấu hình `USER` trong runtime stage theo nguyên tắc quyền tối thiểu, chỉ cấp thư mục/port/capabilities thật sự cần. Dù image nền có user non-root, phải kiểm tra các thao tác `COPY`, quyền file, writable directories và khả năng chạy ứng dụng.

## 11. Thực hành: chọn và đánh giá base image cho ứng dụng Python đơn giản

**Mục tiêu:** dùng một chương trình tối giản để quan sát version Python, distro nền, kiến trúc và image metadata. Thực hiện trong thư mục thử nghiệm riêng trên Docker Engine có quyền build/pull image.

### Bước 1 — Chuẩn bị mã nguồn

Tạo một thư mục lab chứa hai file sau.

File `app.py`:

```python
import os
import platform
import ssl
import sys

print("Python:", sys.version.split()[0])
print("Platform:", platform.system(), platform.machine())
print("UID:", os.getuid() if hasattr(os, "getuid") else "not available")
print("OpenSSL:", ssl.OPENSSL_VERSION)
```

File `Dockerfile`:

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app
COPY app.py .
USER 65532:65532
CMD ["python", "app.py"]
```

Đây là ví dụ để học, không phải cam kết phiên bản tag luôn được duy trì trong tương lai. Trong ứng dụng thực tế, cần chọn runtime còn được hỗ trợ, rà soát digest và chính sách bảo mật của tổ chức.

### Bước 2 — Build và chạy

Tại thư mục chứa hai file:

```bash
docker context show
docker build --pull -t base-image-lab-002:slim .
docker run --rm base-image-lab-002:slim
```

Kết quả dự kiến in phiên bản Python, hệ điều hành, kiến trúc CPU, UID chạy trong container và OpenSSL version. `USER 65532:65532` làm cho chương trình chạy dưới UID/GID số, thay vì root. Nếu image và ứng dụng cần ghi file, phải chuẩn bị mount hoặc thư mục có quyền phù hợp.

### Bước 3 — Xem metadata và lịch sử image

```bash
docker image ls base-image-lab-002
docker image inspect base-image-lab-002:slim
docker image history base-image-lab-002:slim
```

Trong metadata, tìm `Os`, `Architecture`, `Config.User`, `Config.Cmd` và thông tin layer/digest nếu được Engine lưu. Lưu ý: `docker image history` thể hiện lịch sử lệnh/layer có thể có metadata và không phải bản kê khai chính xác mọi package trong image.

Để khảo sát hỗ trợ kiến trúc ở registry, nếu có Buildx:

```bash
docker buildx imagetools inspect python:3.13-slim-bookworm
```

Kiểm tra platform mà registry công bố. Nếu ứng dụng triển khai trên ARM64 nhưng registry không có manifest phù hợp, cần thay image hoặc chuẩn bị quy trình build runtime đúng platform.

### Bước 4 — Thử một lựa chọn khác có kiểm soát

Thay **duy nhất** dòng `FROM` của Dockerfile thành:

```dockerfile
FROM python:3.13-alpine
```

Sau đó tạo một tag khác:

```bash
docker build --pull -t base-image-lab-002:alpine .
docker run --rm base-image-lab-002:alpine
docker image ls base-image-lab-002
```

Với chương trình thuần Python trên, cả hai image có thể chạy thành công. Kết quả này **không chứng minh** mọi thư viện native của dự án thật đều chạy được trên Alpine. Muốn chọn chính thức, phải chạy bộ dependency và bài kiểm thử tương thích đúng ứng dụng.

So sánh các chỉ tiêu: size hiển thị bởi Docker, thời gian build, khả năng có native dependencies, phiên bản OpenSSL và nguồn phát hành. Tránh chốt lựa chọn chỉ từ dung lượng image trong một lần thử.

### Bước 5 — Tổng kết và dọn đúng phạm vi

```bash
docker image rm base-image-lab-002:slim base-image-lab-002:alpine
```

Lệnh này chỉ gỡ image do lab tạo khi không còn container tham chiếu đến; các image nền đã pull có thể vẫn còn trong Engine. Nếu gặp lỗi vì image đang được container sử dụng, kiểm tra container liên quan trước, không vội dùng `docker system prune`.

**Câu hỏi tự đánh giá sau thực hành:**

1. `FROM` đã cung cấp runtime nào mà `app.py` cần?
2. Dùng `USER 65532:65532` có tác dụng gì? Có bảo đảm image không còn lỗ hổng không?
3. Vì sao `python:3.13-alpine` nhỏ có thể làm tăng chi phí build với native dependency?
4. Nếu kết quả Python version giống nhau, hai image có chắc giống libc/OS packages không?
5. Khi đội CI muốn tái lập build trên AMD64 và ARM64, cần kiểm tra thêm điều gì?

## 12. Sai lầm thường gặp và cách khắc phục

| Hiện tượng | Khả năng liên quan image nền | Hướng kiểm tra |
| --- | --- | --- |
| Build báo `manifest unknown` hoặc `not found` | Sai tag/repository, image bị xóa hoặc không có quyền registry | Xác nhận registry, repository, tag/digest và thông tin đăng nhập |
| `no matching manifest for linux/arm64` | Base image không hỗ trợ platform được chọn | Dùng `docker buildx imagetools inspect`; chọn base hoặc platform phù hợp |
| Container lỗi `exec format error` | Binary kiến trúc CPU/OS khác target | Kiểm tra `Architecture`, `Os`, `GOARCH`/cross-compile và output stage |
| File binary có tồn tại nhưng báo `no such file or directory` lúc chạy | Thiếu dynamic loader/interpreter hoặc đường dẫn shebang trong image tối giản | Kiểm tra dynamic linking trong build/debug stage; chọn base runtime đúng thư viện |
| Python package native cài đặt chậm trên Alpine | Thiếu wheel tương thích musl, phải compile từ source | Đo thời gian, kiểm tra musllinux wheels, cân nhắc Debian slim |
| TLS request lỗi certificate verification | Image quá tối giản thiếu CA hoặc cấu hình trust store sai | Kiểm tra CA certificates, thời gian hệ thống, chain TLS và đường dẫn cert |
| `docker exec container sh` thất bại | Runtime image distroless/scratch không có shell | Debug ở build/debug image hoặc dùng công cụ quan sát bên ngoài phù hợp |
| Ứng dụng non-root không ghi được file | Quyền thư mục không phù hợp UID/GID | Kiểm tra `USER`, `COPY --chown`, mount permission và writable path |
| Scan thấy CVE dù image được pin digest | Digest khóa nội dung, không tự cập nhật bản vá | Theo dõi advisory, cập nhật digest, build/test/deploy lại |
| App dùng nhiều bộ nhớ hơn kỳ vọng dù image nhỏ | Size image trên đĩa không đồng nghĩa RAM runtime | Quan sát `docker stats`, limits, heap, memory leak |
| Đã đổi tag nhưng runtime vẫn dùng bản cũ | Image chưa được pull/rebuild/deploy, container cũ chưa thay | Kiểm tra image ID/digest, rebuild và tạo lại container |
| Build time lớn do nhiều bước `RUN` | Cache bị invalidation, dependency lớn hoặc thiếu layer strategy | Sắp xếp `COPY` ổn định, `.dockerignore`, cache BuildKit có kiểm soát |
| Thất bại khi build stage runtime với `RUN apt-get` | Distroless/scratch không có shell/package manager | Cài dependency trong build stage, chuyển artifact, hoặc chọn runtime base phù hợp |

Nếu lỗi liên quan Engine/registry, hãy kiểm tra `docker context show`, `docker version` và kết nối registry trước khi chỉnh Dockerfile. Nếu chỉ lỗi khi container chạy, xem `docker logs`, `docker inspect`, exit code và thuộc tính image/runtime.

## 13. Quy trình ra quyết định trước khi chốt image nền

Có thể áp dụng quy trình sau cho từng ứng dụng:

1. **Chốt yêu cầu runtime:** language version, OS, CPU architecture, thư viện động, CA, timezone, locale, font, công cụ hệ thống.
2. **Khoanh nguồn tin cậy:** registry/publisher, lịch hỗ trợ, bản vá, bằng chứng provenance, chính sách license.
3. **Chọn ứng viên tương thích:** Debian/Ubuntu slim, Alpine, distroless/chiseled hoặc scratch tùy workload.
4. **Tách build với runtime:** dùng multi-stage để compiler/toolchain không đi vào image cuối nếu không cần.
5. **Thử build đúng platform:** chạy CI cho target CPU/OS, đặc biệt ARM64 và các native extensions.
6. **Kiểm tra runtime:** chạy dưới non-root nếu có thể, thử filesystem, DNS, TLS, graceful shutdown, healthcheck, logging.
7. **Đánh giá bảo mật:** scan dependency/image, SBOM, chữ ký/provenance theo chính sách và quyền runtime.
8. **Đánh giá vận hành:** kích thước, thời gian pull/build, dung lượng cache, công cụ debug và phương án xử lý sự cố.
9. **Khóa bản phát hành:** quản lý tag/digest đã kiểm tra, ghi nhận version và lưu vết build.
10. **Theo dõi cập nhật:** khi upstream có bản vá, cập nhật có kiểm soát, chạy lại test và phát hành image mới.

Một nhóm phát triển có thể chọn Debian slim cho dịch vụ Python có native modules, nhưng chọn distroless static cho dịch vụ Go đã biên dịch tĩnh. **Đó không phải mâu thuẫn**: tiêu chí là tương thích, an toàn và tổng chi phí vận hành của từng workload, không phải một khẩu hiệu dùng chung.

## 14. Câu hỏi tự kiểm tra

1. **`FROM` dùng để làm gì?** Xác định image nền hoặc stage ban đầu của một giai đoạn build, không trực tiếp chạy container.
2. **Một Dockerfile có thể có nhiều `FROM` không?** Có. Mỗi `FROM` bắt đầu stage mới; multi-stage giúp tách build và runtime.
3. **`FROM scratch` cung cấp shell và package manager không?** Không. `scratch` đại diện filesystem ban đầu trống.
4. **Vì sao tag `latest` không phù hợp để khóa bản phát hành?** Tag có thể trỏ đến nội dung thay đổi và không khẳng định mức độ cập nhật/bảo mật.
5. **Pin digest có đủ bảo đảm image an toàn không?** Không. Cần xác minh nguồn, scanner, chính sách update và test.
6. **Alpine và Debian slim khác nhau ở điểm kỹ thuật dễ gây lỗi native dependency nào?** Alpine dùng musl, Debian thường dùng glibc.
7. **Image distroless có ưu điểm và đánh đổi chính nào?** Runtime gọn hơn, ít công cụ; khó dùng shell/package manager để debug tại chỗ.
8. **Ứng dụng Go dùng CGO và thư viện động có thể chuyển thẳng sang `scratch` không?** Không mặc định; phải kiểm tra toàn bộ dependency và dynamic loader.
9. **`FROM --platform=$BUILDPLATFORM` thường giúp gì trong Go multi-stage?** Chạy compiler theo kiến trúc builder, kết hợp cross-compile sang target.
10. **Thay `FROM` bằng image mới có khiến container đang chạy đổi nội dung không?** Không. Cần build image mới rồi triển khai/tạo lại container.
11. **`docker build --no-cache` có thay thế việc cập nhật base image không?** Không; cần hiểu cơ chế lấy base image, `--pull` và digest pin.
12. **Nên đánh giá một base image qua số MB hay qua những tiêu chí nào?** Runtime compatibility, nguồn, support, security, platform, vận hành, hiệu năng và kích thước phù hợp.
13. **Vì sao không nên đưa build toolchain vào runtime image nếu không dùng?** Nó tăng thành phần cần phân phối, bảo trì và có thể tăng bề mặt tấn công.
14. **Base image có hỗ trợ AMD64 nghĩa là chắc chắn hỗ trợ ARM64 không?** Không. Phải xem manifest/index và kiểm tra build trên target platform.

**Ghi nhớ:** `FROM` xác định nền tảng cho một Docker build stage. Chọn image nền đúng là cân bằng giữa **tương thích runtime, tin cậy nguồn, khả năng cập nhật, bảo mật, vận hành và kích thước**. Multi-stage build, kiểm soát digest, kiểm tra platform và quy trình cập nhật liên tục giúp image Docker dễ triển khai hơn mà không đánh đổi tính đúng đắn của ứng dụng.

