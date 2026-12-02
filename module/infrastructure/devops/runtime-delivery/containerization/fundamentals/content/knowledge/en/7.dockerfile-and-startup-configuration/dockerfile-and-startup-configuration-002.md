# Chọn base image phù hợp và sử dụng FROM

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, chỉ thị **FROM** xác định image nền mà một build stage kế thừa. Base image ảnh hưởng trực tiếp đến thư viện hệ thống, runtime, khả năng tương thích, kích thước image, thời gian build và bề mặt bảo mật của ứng dụng.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách lựa chọn image nền theo yêu cầu ứng dụng, cách viết **FROM** rõ ràng và cách kết hợp nhiều build stage để tạo artifact triển khai phù hợp.

Sau bài học, người học có thể:

- Giải thích vai trò của base image trong quá trình build image.
- Chọn image nền dựa trên runtime, thư viện native, kiến trúc CPU, kích thước, bảo mật và khả năng bảo trì.
- Phân biệt image đầy đủ, slim, Alpine, distroless và scratch.
- Viết **FROM**, đặt alias bằng **AS**, dùng biến **ARG** trước FROM và chọn platform khi cần.
- Sử dụng nhiều chỉ thị FROM để tách môi trường build và runtime.
- Quản lý tag, digest, nguồn gốc và cập nhật base image.

## 1. Base image là gì?

**Base image** là image mà một build stage bắt đầu kế thừa. Nó cung cấp filesystem ban đầu và có thể cung cấp thư viện hệ thống, runtime, công cụ hoặc cấu hình mặc định để những bước tiếp theo trong Dockerfile bổ sung ứng dụng.

Ví dụ:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "app.py"]
~~~

Trong ví dụ này, **python:3.12-slim** là base image. Image đã cung cấp môi trường Python và user space cần thiết để chạy Python. Các chỉ thị sau đó bổ sung dependency và mã ứng dụng.

Base image thường cung cấp:

- Filesystem và một phần user space của hệ điều hành, ví dụ thư viện C, công cụ hệ thống hoặc chứng thư CA.
- Runtime hoặc toolchain, chẳng hạn Python, Node.js, Java hoặc Go.
- Các package cần để chạy thư viện native.
- Cấu hình mặc định như user, working directory, entrypoint hoặc biến môi trường.
- Metadata và thông tin nền tảng như kiến trúc CPU và hệ điều hành mà image hỗ trợ.

Image nền không mang theo kernel Linux riêng. Container Linux dùng kernel của môi trường container runtime đang chạy. Vì vậy, chọn Debian, Ubuntu hoặc Alpine thay đổi user space và thư viện có sẵn, không thay đổi kernel mà container sử dụng.

## 2. Chỉ thị FROM hoạt động như thế nào?

**FROM** bắt đầu một build stage và chỉ định image mà stage đó sử dụng làm nền.

Cú pháp cơ bản:

~~~text
FROM [--platform=<platform>] <image>[:<tag>] [AS <name>]
~~~

Trong đó:

- **--platform** chọn nền tảng của image, ví dụ **linux/amd64** hoặc **linux/arm64**.
- **image** là tên image, có thể là image trên registry, image cục bộ hoặc image đặc biệt **scratch**.
- **tag** chọn một biến thể hoặc phiên bản cụ thể. Nếu bỏ qua tag, Docker thường mặc định dùng **latest**.
- **AS name** đặt tên cho build stage để tham chiếu trong các chỉ thị sau như **COPY --from**.

Ví dụ:

~~~dockerfile
FROM node:22-bookworm-slim
~~~

Docker sẽ tìm image **node** với tag **22-bookworm-slim**. Nếu không có trong kho image cục bộ, builder sẽ lấy image từ registry mặc định hoặc registry được chỉ định trong image reference.

Một Dockerfile thông thường cần có **FROM** để xác định stage đầu tiên. Có thể đặt một số parser directive hoặc khai báo **ARG** toàn cục trước FROM.

## 3. Chọn base image theo yêu cầu ứng dụng

Không có một base image tối ưu cho mọi ứng dụng. Lựa chọn nên bắt đầu từ những gì ứng dụng thật sự cần khi chạy.

### Xác định runtime và dependency

Trước hết, xác định ứng dụng cần runtime nào và phiên bản nào:

- Ứng dụng Python cần interpreter Python cùng các thư viện native mà package sử dụng.
- Ứng dụng Node.js cần Node runtime và các module native tương thích.
- Ứng dụng Java cần JRE hoặc JDK tùy nhu cầu build và chạy.
- Ứng dụng Go có thể tạo binary độc lập tương đối, nhưng vẫn có thể cần CA certificates, timezone data hoặc thư viện hệ thống tùy cách biên dịch.

Không nên chọn image chỉ vì tên runtime trùng với dự án. Cần kiểm tra phiên bản, hệ điều hành nền, kiến trúc và các thư viện native mà dependency yêu cầu.

### Xác định tương thích libc và package hệ thống

Một khác biệt quan trọng giữa các họ Linux là thư viện C tiêu chuẩn:

- Debian và Ubuntu thường dùng **glibc**.
- Alpine Linux thường dùng **musl libc**.

Ứng dụng hoặc binary được build cho glibc có thể không chạy trực tiếp trên Alpine nếu thiếu lớp tương thích hoặc thư viện cần thiết. Một số package Python, Node.js hoặc thư viện native có wheel/binary được biên dịch theo glibc. Khi chuyển sang Alpine, chúng có thể phải build lại hoặc cần biến thể tương thích.

Vì vậy, image Alpine nhỏ không mặc nhiên là lựa chọn tốt hơn. Hãy xác minh dependency, kiểm thử binary và đo kích thước image cuối cùng trước khi quyết định.

### Chọn theo mục tiêu môi trường

| Nhu cầu | Hướng lựa chọn thường gặp | Điểm cần kiểm tra |
|---|---|---|
| Phát triển và debug | Image runtime đầy đủ hoặc image có công cụ cần thiết | Shell, package manager, compiler, debugger |
| Chạy production thông thường | Biến thể slim hoặc runtime image chính thức | Thư viện cần khi chạy, cập nhật bảo mật |
| Ứng dụng phụ thuộc glibc | Debian/Ubuntu hoặc image tương thích glibc | ABI, package và phiên bản thư viện |
| Muốn user space rất nhỏ | Alpine hoặc distroless phù hợp | musl/glibc, chứng thư, timezone, user |
| Binary tĩnh đã chuẩn bị đầy đủ | scratch | CA certificates, timezone, file cần thiết và cấu hình user |
| Build ứng dụng | Image SDK/toolchain | Compiler, package manager và dependency build |

### Đánh giá kích thước image

Image nhỏ có thể giảm thời gian tải và dung lượng lưu trữ, nhưng kích thước không phải tiêu chí duy nhất. Một image nhỏ nhưng thiếu thư viện tương thích có thể làm build phức tạp hơn, tăng thời gian xử lý lỗi hoặc buộc cài thêm package.

Kích thước cần được xem ở image cuối cùng, không chỉ base image. Dependency, runtime, chứng thư, timezone data và artifact ứng dụng đều góp phần tạo ra dung lượng phát hành.

## 4. Các nhóm base image thường gặp

### Image đầy đủ của hệ điều hành hoặc runtime

Ví dụ:

~~~dockerfile
FROM python:3.12
~~~

Biến thể đầy đủ thường có nhiều công cụ và package hơn. Chúng thuận tiện cho phát triển, build hoặc debug, nhưng thường có kích thước lớn hơn và bề mặt package cần cập nhật rộng hơn.

Image đầy đủ phù hợp khi ứng dụng hoặc quy trình cần công cụ hệ thống mà các biến thể tối giản không cung cấp. Trong production, chỉ giữ những công cụ thật sự cần thiết cho runtime.

### Biến thể slim

Ví dụ:

~~~dockerfile
FROM python:3.12-slim
~~~

Biến thể slim loại bỏ nhiều package không thiết yếu để giảm dung lượng. Nó thường giữ nền tảng tương thích rộng của distro tương ứng nhưng có thể thiếu compiler, header hoặc tiện ích mà quá trình cài dependency cần.

Nếu dependency cần biên dịch native extension, có thể dùng stage builder cài compiler và header, sau đó chỉ chuyển artifact cần chạy sang stage runtime.

### Alpine

Ví dụ:

~~~dockerfile
FROM node:22-alpine
~~~

Alpine có user space nhỏ và dùng musl libc. Đây có thể là lựa chọn tốt khi runtime và toàn bộ dependency hỗ trợ Alpine. Tuy nhiên, một số binary hoặc package được build cho glibc có thể không tương thích trực tiếp.

Trước khi chọn Alpine, hãy kiểm tra:

- Runtime có bản build chính thức cho Alpine và đúng kiến trúc không?
- Dependency native có hỗ trợ musl không?
- Có cần compiler hoặc package hệ thống bổ sung không?
- Chứng thư CA, timezone data và user cần thiết đã có chưa?
- Image cuối có thật sự nhỏ hơn sau khi bổ sung các package còn thiếu không?

### Distroless

Distroless image chỉ giữ runtime và các thành phần cần thiết để chạy ứng dụng, thường không có shell hoặc package manager thông thường. Điều này giúp giảm số package và công cụ có thể bị khai thác trong môi trường runtime.

Distroless phù hợp khi artifact đã được build ở stage khác và có thể chạy trực tiếp. Người vận hành cần chuẩn bị cách quan sát, health check và debug bên ngoài container, vì không thể giả định có **sh**, **bash**, **apt** hoặc **apk**.

Ví dụ trích đoạn dưới đây giả định Dockerfile đã có stage tên **builder**:

~~~dockerfile
FROM gcr.io/distroless/static-debian12
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

Tên image và tag cụ thể cần được kiểm tra theo nguồn phát hành và kiến trúc được hỗ trợ trước khi sử dụng.

### scratch

**scratch** là image nền đặc biệt rỗng. Nó không cung cấp shell, package manager, thư viện hệ thống hay cấu hình user space thông thường.

Ví dụ:

~~~dockerfile
FROM scratch
COPY service /service
ENTRYPOINT ["/service"]
~~~

Image như vậy chỉ chạy được nếu binary và mọi tài nguyên cần thiết đã được cung cấp. Binary liên kết động có thể thất bại nếu image không chứa dynamic loader và thư viện cần thiết. Binary tĩnh cũng có thể cần CA certificates, timezone data, file cấu hình hoặc dữ liệu khác.

Không chọn scratch chỉ vì nó nhỏ. Trước tiên cần xác minh cách liên kết binary và các file runtime phụ thuộc.

## 5. Tag, phiên bản và digest của base image

Image reference có thể chỉ rõ registry, repository và tag:

~~~text
docker.io/library/python:3.12-slim
~~~

Tag giúp con người nhận biết phiên bản hoặc biến thể, nhưng tag có thể được cập nhật để trỏ đến digest khác. Tag **latest** cũng chỉ là một tên tag; nó không đảm bảo phiên bản mới nhất theo chính sách hỗ trợ, tính ổn định hoặc chất lượng.

Có thể tham chiếu image bằng digest:

~~~dockerfile
FROM python:3.12-slim@sha256:<digest>
~~~

Digest nhận diện nội dung manifest cụ thể. Dùng digest giúp build có thể tái lập hơn vì cùng một reference tiếp tục trỏ đến cùng nội dung, kể cả khi tag được cập nhật sau đó.

Một số nguyên tắc:

- Chọn tag có phiên bản và biến thể rõ ràng, tránh phụ thuộc mơ hồ vào **latest**.
- Ghi nhận digest đã được kiểm thử và triển khai.
- Kiểm tra nguồn image, nhà phát hành, chữ ký hoặc provenance nếu quy trình tổ chức hỗ trợ.
- Có chính sách cập nhật base image để nhận bản vá bảo mật.
- Khi nâng phiên bản base image, chạy lại kiểm thử tương thích và kiểm tra dependency native.

Pin digest giúp tính nhất quán, nhưng không tự cập nhật bản vá. Nếu chỉ giữ digest cũ vô thời hạn, image có thể tiếp tục chứa package đã có lỗ hổng. Cần kết hợp pin artifact với quy trình chủ động theo dõi và nâng cấp.

## 6. Sử dụng ARG trước FROM

Dockerfile cho phép khai báo **ARG** ở phạm vi toàn cục trước FROM để dùng biến trong image reference.

~~~dockerfile
ARG PYTHON_VERSION=3.12
FROM python:$PYTHON_VERSION-slim

WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

Build với phiên bản mặc định:

~~~bash
docker build -t sample-python:3.12 .
~~~

Ghi đè biến khi build:

~~~bash
docker build --build-arg PYTHON_VERSION=3.13 -t sample-python:3.13 .
~~~

Một lưu ý quan trọng: **ARG** khai báo trước FROM thuộc phạm vi toàn cục để mở rộng FROM. Nó không tự động có sẵn bên trong các build stage. Nếu cần dùng lại giá trị đó trong stage, hãy khai báo lại ARG sau FROM:

~~~dockerfile
ARG PYTHON_VERSION=3.12
FROM python:$PYTHON_VERSION-slim
ARG PYTHON_VERSION

RUN python --version
~~~

Trong ví dụ này, dòng **ARG PYTHON_VERSION** sau FROM đưa biến vào phạm vi stage. Nếu không khai báo lại, biến toàn cục có thể dùng để thay thế trong FROM nhưng không thể mặc nhiên được tham chiếu trong các lệnh RUN, COPY hoặc ENV của stage.

Không dùng ARG để truyền secret cần giữ kín. Giá trị build argument có thể xuất hiện trong metadata, lịch sử build hoặc thông tin provenance tùy builder và cách sử dụng.

## 7. Chọn platform bằng FROM

Docker image có thể được phát hành cho nhiều nền tảng, chẳng hạn:

- **linux/amd64** cho máy x86-64.
- **linux/arm64** cho máy ARM 64-bit.

Mặc định, builder chọn image phù hợp với platform đích của quá trình build. Có thể chỉ định rõ bằng **--platform**:

~~~dockerfile
FROM --platform=linux/amd64 alpine:3.20
~~~

Tuy nhiên, hard-code platform có thể làm giảm khả năng build đa kiến trúc và gây khác biệt với máy triển khai. Nếu không có lý do cụ thể, hãy để builder chọn platform đích hoặc cấu hình platform ở lệnh build.

Build cho platform đích:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 -t example/service:1.0 .
~~~

Để biên dịch bằng toolchain chạy trên platform của builder rồi tạo artifact cho platform đích, có thể dùng automatic platform arguments của BuildKit:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.23 AS builder
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM scratch
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

**BUILDPLATFORM** là platform của máy thực hiện build; **TARGETOS** và **TARGETARCH** mô tả hệ điều hành và kiến trúc đích. Các automatic platform arguments được khai báo trong global scope; để dùng chúng bên trong stage, khai báo ARG tương ứng sau FROM.

Ví dụ trên minh họa cross-compile Go cho binary tĩnh. Nếu ứng dụng dùng CGO hoặc thư viện native, cần toolchain và thư viện tương thích với target platform; không thể chỉ thay hai biến môi trường mà bảo đảm mọi dependency đều build đúng.

## 8. Dùng nhiều FROM để chia build stage

Một Dockerfile có thể có nhiều chỉ thị **FROM**. Mỗi FROM bắt đầu một build stage mới. Cách này cho phép dùng image đầy đủ công cụ để build và một image gọn hơn để chạy ứng dụng.

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
RUN apk add --no-cache ca-certificates
COPY --from=builder /out/service /usr/local/bin/service
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/service"]
~~~

Trong ví dụ:

1. Stage **builder** sử dụng image Go có toolchain để tải dependency và biên dịch.
2. Stage **runtime** bắt đầu từ Alpine, cài CA certificates và chỉ sao chép binary cần chạy.
3. Stage runtime không kế thừa toàn bộ filesystem và toolchain của builder.

Tên stage được đặt bằng **AS builder** và có thể tham chiếu trong **COPY --from=builder**. Nếu không đặt tên, Docker vẫn có thể tham chiếu stage bằng chỉ số bắt đầu từ 0, nhưng tên giúp Dockerfile dễ đọc và ít bị ảnh hưởng khi chèn stage mới.

Có thể sao chép từ một image khác trực tiếp:

~~~dockerfile
FROM alpine:3.20
COPY --from=nginx:1.27-alpine /etc/nginx/mime.types /etc/nginx/mime.types
~~~

Trong trường hợp này, nguồn của **COPY --from** là một image được chỉ định, không nhất thiết là stage được khai báo trước trong cùng Dockerfile. Cần chọn đúng image và đường dẫn nguồn tồn tại trong image đó.

### Build target cụ thể

Có thể đặt tên stage để build riêng một mục tiêu:

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN go build -o /out/service ./cmd/service

FROM alpine:3.20 AS debug
RUN apk add --no-cache curl
COPY --from=builder /out/service /usr/local/bin/service

FROM scratch AS release
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

Build stage debug:

~~~bash
docker build --target debug -t service:debug .
~~~

Build stage release:

~~~bash
docker build --target release -t service:1.0 .
~~~

Việc tách stage giúp duy trì image debug có công cụ chẩn đoán và image release tối giản hơn. Chỉ publish stage phù hợp với mục tiêu phát hành.

## 9. Những tiêu chí bảo mật và bảo trì khi chọn base image

Base image là một phần của chuỗi cung ứng phần mềm. Package có sẵn trong image có thể chứa lỗ hổng, không còn được hỗ trợ hoặc không phù hợp với chính sách tổ chức.

Khi chọn image nền, cần xem xét:

- **Nguồn gốc:** ưu tiên nhà phát hành rõ ràng, repository chính thức hoặc registry nội bộ đã được kiểm soát.
- **Vòng đời hỗ trợ:** chọn phiên bản runtime và distro còn được cập nhật bảo mật.
- **Bản vá:** có quy trình rebuild định kỳ khi base image được cập nhật.
- **Bề mặt tấn công:** chỉ giữ runtime, package và công cụ cần thiết.
- **Quyền mặc định:** xem image chạy bằng root hay user không đặc quyền; chủ động đặt USER nếu phù hợp.
- **Chứng thư và dữ liệu hệ thống:** bảo đảm CA certificates, timezone hoặc dữ liệu cần thiết có trong image cuối.
- **Tính tương thích:** kiểm thử đúng kiến trúc, libc, thư viện native và runtime.
- **Khả năng truy vết:** ghi nhận tag, digest và nguồn image dùng trong release.

Image tối giản có thể giảm số package, nhưng không thay thế việc cập nhật. Một image distroless cũ vẫn có thể chứa runtime hoặc thư viện có lỗ hổng. Cần quét và cập nhật cả image nền lẫn dependency của ứng dụng.

## 10. Quy trình chọn và xác minh base image

Có thể áp dụng quy trình sau khi bắt đầu một Dockerfile mới:

1. Xác định runtime, phiên bản và kiến trúc mà ứng dụng cần.
2. Liệt kê dependency native, libc, chứng thư, timezone và file hệ thống cần khi chạy.
3. Chọn một số biến thể base image phù hợp, ví dụ slim, Alpine hoặc distroless.
4. Kiểm tra nguồn phát hành, tag, digest và vòng đời hỗ trợ.
5. Build ứng dụng và chạy test trong môi trường gần với production.
6. Kiểm tra kích thước image, số package, lịch sử layer và lỗ hổng.
7. Chốt reference có thể truy vết và lên lịch cập nhật base image.

Một số lệnh kiểm tra:

~~~bash
docker pull python:3.12-slim
docker image inspect python:3.12-slim
docker image ls python
docker history python:3.12-slim
~~~

**docker image inspect** cho biết metadata như kiến trúc, hệ điều hành, cấu hình và digest liên quan. **docker history** giúp xem các layer và lệnh tạo image. Có thể dùng công cụ quét image của tổ chức để kiểm tra package và lỗ hổng.

Khi so sánh hai base image, hãy build cùng một ứng dụng và đo image cuối. Không nên so sánh chỉ dựa trên kích thước tag gốc vì dependency cài thêm có thể làm thay đổi kết quả.

## 11. Thực hành: chọn base image cho một ứng dụng Python

Giả sử ứng dụng Python có dependency thuần Python, chạy trên Linux amd64 và cần chứng thư CA để gọi HTTPS. Mục tiêu là tạo image production dễ bảo trì.

### Bước 1: Viết Dockerfile với biến thể slim

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001:10001
CMD ["python", "app.py"]
~~~

Image này chọn Python 3.12 trên nền slim. Người học cần xác minh image có CA certificates và những thư viện hệ thống mà dependency yêu cầu; nếu thiếu, cài đúng package trong cùng bước cần thiết.

### Bước 2: Build và kiểm tra

~~~bash
docker build -t python-app:slim .
docker image inspect python-app:slim
docker history python-app:slim
docker run --rm python-app:slim python --version
~~~

Lệnh cuối chạy Python để xác nhận runtime trong image hoạt động. Để kiểm tra ứng dụng, hãy dùng health check hoặc một lệnh kiểm tra mà ứng dụng hỗ trợ.

### Bước 3: So sánh với Alpine khi dependency cho phép

Thử thay base image:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001:10001
CMD ["python", "app.py"]
~~~

Build và chạy toàn bộ test. Nếu dependency cần thư viện native hoặc wheel không tương thích musl, cần bổ sung package build/runtime hoặc chọn lại biến thể glibc. Chỉ chốt Alpine nếu ứng dụng hoạt động ổn định và lợi ích đo được phù hợp.

### Bước 4: Ghi nhận reference dùng để phát hành

Sau khi chọn được image nền, ghi nhận tag và digest đã kiểm thử trong quy trình build. Khi phát hành, tạo image ứng dụng từ base image đã chốt, lưu digest của image ứng dụng và đưa artifact qua registry để các môi trường triển khai dùng cùng nội dung.

## 12. Những nhầm lẫn thường gặp

**“Image nhỏ nhất luôn là image tốt nhất.”** Image nhỏ có thể thiếu thư viện, chứng thư hoặc công cụ cần thiết. Hãy cân bằng kích thước với tương thích, khả năng cập nhật và vận hành.

**“Alpine tương thích với mọi binary Linux.”** Alpine dùng musl libc, trong khi nhiều binary được build cho glibc. Cần xác minh ABI và dependency native.

**“FROM cài một kernel mới vào container.”** FROM cung cấp filesystem user space và metadata của image. Linux container vẫn sử dụng kernel của môi trường runtime.

**“Tag cố định bảo đảm nội dung image không thay đổi.”** Tag có thể được cập nhật. Digest mới nhận diện nội dung cụ thể.

**“Pin digest nghĩa là không cần cập nhật.”** Pin digest giúp tái lập build nhưng có thể giữ lại image cũ chứa lỗ hổng. Cần chủ động cập nhật digest theo lịch và chính sách bảo mật.

**“ARG trước FROM tự dùng được trong mọi lệnh của stage.”** ARG toàn cục có thể dùng để mở rộng FROM. Muốn dùng trong stage, cần khai báo lại ARG sau FROM.

**“Stage builder và runtime luôn nằm chung trong image cuối.”** Multi-stage build chỉ đưa các stage cần thiết vào image target. Layer của builder không thuộc manifest image runtime cuối, dù cache build có thể vẫn lưu chúng.

**“scratch là một distro Linux tối giản.”** scratch là image rỗng, không có shell, package manager hay thư viện hệ thống. Binary và mọi tài nguyên runtime cần thiết phải được cung cấp riêng.

## 13. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Ứng dụng Python có package native được build cho glibc. Vì sao chuyển từ Debian slim sang Alpine có thể khiến cài dependency hoặc chạy ứng dụng thất bại?
2. Một image base có tag **3.12-slim** được cập nhật. Vì sao hai lần build vào hai thời điểm khác nhau có thể nhận nội dung khác nhau dù Dockerfile không đổi?
3. Khi nào nên dùng image runtime đầy đủ, slim, Alpine, distroless hoặc scratch?
4. Vì sao một binary Go build tĩnh có thể chạy trong scratch, nhưng vẫn có thể cần CA certificates hoặc timezone data?
5. Một Dockerfile khai báo **ARG NODE_VERSION** trước FROM rồi dùng biến trong RUN. Vì sao phải khai báo lại ARG bên trong stage?
6. Khi build đa kiến trúc, vai trò của **BUILDPLATFORM**, **TARGETOS** và **TARGETARCH** là gì?
7. Một Dockerfile có stage builder và release. Vì sao image release có thể không chứa compiler của builder và cache build vẫn có thể còn dữ liệu trung gian?
8. Hãy đề xuất base image cho một API production và nêu cách kiểm tra tương thích, bảo mật, kích thước cùng digest trước khi phát hành.

## 14. Ghi nhớ

- **FROM** bắt đầu một build stage và chọn image nền cung cấp filesystem user space cùng cấu hình ban đầu cho stage.
- Base image cần được chọn theo runtime, dependency native, libc, kiến trúc, kích thước, nguồn gốc, vòng đời hỗ trợ và yêu cầu bảo mật.
- Image đầy đủ thuận tiện cho build/debug; slim giảm package; Alpine dùng musl; distroless giữ runtime tối thiểu; scratch là filesystem rỗng.
- Tag giúp nhận biết phiên bản nhưng có thể thay đổi. Digest nhận diện nội dung cụ thể; cần kết hợp pin digest với quy trình cập nhật bảo mật.
- **ARG** trước FROM có thể tham gia image reference; khai báo lại ARG bên trong stage nếu cần dùng trong stage đó.
- Nhiều chỉ thị FROM tạo nhiều build stage. Dùng **AS** và **COPY --from** để chuyển artifact cần thiết từ builder sang runtime.
- Chọn platform có chủ đích khi build đa kiến trúc và kiểm thử image cuối trên đúng nền tảng triển khai.
