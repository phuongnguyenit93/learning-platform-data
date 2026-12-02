# So sánh nền tảng linux amd64 với linux arm64 khi chọn image

## 1. Mục tiêu và phạm vi

Một container image có thể chạy tốt trên máy phát triển nhưng thất bại khi đưa lên máy chủ có kiến trúc CPU khác. Tình huống thường gặp là build image trên máy x86-64 rồi triển khai lên máy chủ ARM64, hoặc phát triển trên máy Apple Silicon nhưng production sử dụng máy chủ AMD64. Lỗi có thể xuất hiện ngay khi khởi động, khi nạp thư viện native hoặc chỉ khi ứng dụng thực thi một nhánh mã cụ thể.

Docker image không phải một máy ảo có CPU riêng. Container sử dụng kernel và khả năng của hệ thống host; các chương trình bên trong image vẫn phải có định dạng và tập lệnh phù hợp với kiến trúc CPU mà runtime có thể thực thi. Image chỉ đóng gói user space như executable, thư viện và file cấu hình. Vì vậy, chọn đúng tag image cần đi cùng việc kiểm tra platform mà registry cung cấp, kiến trúc của binary và dependency, cũng như cách build artifact.

Bài học thuộc chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Kiến trúc CPU và nền tảng hệ điều hành là điều kiện quan trọng để image có thể được phân phối và chạy nhất quán trên các môi trường khác nhau.

Sau bài học, người học có thể:

- Phân biệt Linux AMD64 với Linux ARM64 và nhận diện tên kiến trúc từ hệ điều hành.
- Hiểu trường platform trong OCI image manifest và manifest index.
- Chọn image có manifest phù hợp với host hoặc runtime đích.
- Kiểm tra image đa kiến trúc bằng Docker Buildx và registry.
- Build một image cho nhiều platform bằng Buildx.
- Phân biệt build native, emulation qua QEMU và cross-compilation.
- Phát hiện dependency, binary hoặc package native sai kiến trúc.
- Chẩn đoán các lỗi như no matching manifest, exec format error và illegal instruction.
- Ghim image bằng digest, kiểm tra từng platform và xác minh artifact trước khi phát hành.

## 2. Linux AMD64 và Linux ARM64 là gì?

### 2.1. Linux AMD64

AMD64 là tên kiến trúc 64-bit thuộc họ x86, còn thường được gọi là x86-64 hoặc x86_64. Kiến trúc này được phát triển từ phần mở rộng 64-bit của tập lệnh x86 và được dùng rộng rãi trên máy chủ Intel và AMD.

Trong OCI và Docker, platform thường được ghi là:

~~~text
linux/amd64
~~~

Trên Linux host, lệnh sau thường hiển thị x86_64:

~~~bash
uname -m
~~~

Một binary Linux AMD64 thường có ELF machine type tương ứng với x86-64. Nó cần các thư viện, ABI và tập lệnh CPU phù hợp với môi trường thực thi.

### 2.2. Linux ARM64

ARM64 là kiến trúc ARM 64-bit, còn thường được gọi là AArch64. Nó xuất hiện trên máy chủ ARM, thiết bị cloud dựa trên ARM, máy tính Apple Silicon và nhiều thiết bị nhúng 64-bit.

Trong OCI và Docker, platform thường được ghi là:

~~~text
linux/arm64
~~~

Trên Linux host ARM64, uname -m thường hiển thị aarch64:

~~~bash
uname -m
~~~

Một binary ARM64 sử dụng tập lệnh AArch64. Binary đó không thể được CPU x86-64 thực thi trực tiếp chỉ vì nó nằm trong container image.

### 2.3. So sánh nhanh

| Thuộc tính | Linux AMD64 | Linux ARM64 |
|---|---|---|
| Tên kiến trúc phổ biến | x86-64, x86_64 | AArch64, aarch64 |
| Platform OCI | linux/amd64 | linux/arm64 |
| Dòng CPU | Intel/AMD x86-64 | CPU triển khai tập lệnh ARM 64-bit |
| ELF machine thường gặp | Advanced Micro Devices X86-64 | AArch64 |
| Tập binary native | Binary x86-64 | Binary AArch64 |
| Tính tương thích trực tiếp | Chạy trên CPU/runtime tương thích AMD64 | Chạy trên CPU/runtime tương thích ARM64 |

Hai platform đều có thể chạy Linux container, nhưng binary, thư viện native và một số package cần được build hoặc cung cấp đúng kiến trúc.

### 2.4. Kiến trúc CPU không phải phiên bản Linux

linux/amd64 và linux/arm64 mô tả cặp hệ điều hành và kiến trúc CPU ở mức platform. Chúng không nói đầy đủ:

- Phiên bản kernel.
- Bản phân phối Linux.
- Phiên bản glibc hoặc musl.
- Phiên bản runtime như Java, Node.js hoặc Python.
- Tập lệnh mở rộng mà binary yêu cầu.
- Các thư viện hệ thống và ABI cụ thể.

Một image linux/amd64 vẫn có thể không chạy trên host AMD64 nếu cần một instruction set quá mới hoặc thư viện không tương thích. Chọn đúng architecture là điều kiện cần, chưa phải bảo đảm tương thích hoàn toàn.

## 3. Container phụ thuộc kiến trúc của host như thế nào?

### 3.1. Container dùng kernel của host

Container cô lập process, filesystem, network và tài nguyên bằng các cơ chế của kernel như namespaces và cgroups. Container không mang theo một kernel riêng như máy ảo truyền thống.

Khi process trong container thực thi binary, CPU hoặc lớp tương thích của hệ thống phải hiểu tập lệnh của binary đó. Image không biến CPU ARM thành CPU x86 hoặc ngược lại.

~~~mermaid
flowchart TB
    A["Ứng dụng và thư viện trong image"] --> B["Container runtime"]
    B --> C["Kernel Linux của host"]
    C --> D["CPU host"]
    E["Image platform: linux/amd64 hoặc linux/arm64"] --> A
    F["Namespaces và cgroups"] --> B
~~~

### 3.2. Host và image cần tương thích

Trong trường hợp chạy native:

- Host AMD64 chạy binary AMD64.
- Host ARM64 chạy binary ARM64.
- Image đa kiến trúc cung cấp manifest phù hợp để runtime chọn đúng biến thể.
- Image chỉ có một platform cần được chạy trên host tương ứng, trừ khi môi trường có lớp emulation thích hợp.

Ví dụ, một image có tag service:1.0 có thể trỏ đến manifest index chứa hai biến thể AMD64 và ARM64. Cùng một tag được dùng trên hai host, nhưng runtime tải manifest và layer phù hợp với platform của từng host.

### 3.3. Phân biệt container với máy ảo

Máy ảo có thể chạy một hệ điều hành guest trên kiến trúc phần cứng ảo do hypervisor cung cấp. Container chia sẻ kernel của host và không tự tạo kiến trúc CPU khác.

Do đó:

- Một Linux container ARM64 không tự chạy native trên host AMD64.
- Một Linux container AMD64 không tự chạy native trên host ARM64.
- QEMU hoặc cơ chế binary format emulation có thể hỗ trợ chạy binary khác kiến trúc, nhưng đó là lớp tương thích bổ sung.
- Một VM có guest CPU architecture khác chỉ chạy được nếu hypervisor và nền tảng hỗ trợ emulation hoặc virtualize architecture đó.

Không nên xem docker run như một thao tác chuyển đổi kiến trúc. Runtime chọn image phù hợp hoặc dựa vào emulation đã được cấu hình.

## 4. Platform trong OCI image

### 4.1. Các thành phần platform

OCI image specification mô tả platform của image manifest bằng các trường như:

- os: hệ điều hành, ví dụ linux.
- architecture: kiến trúc CPU, ví dụ amd64 hoặc arm64.
- variant: biến thể kiến trúc nếu có, ví dụ một số biến thể ARM.
- Các metadata khác có thể được công cụ sử dụng để mô tả nền tảng.

Một platform thường được chỉ định trong Docker CLI theo dạng:

~~~text
linux/amd64
linux/arm64
~~~

Đối với ARM, không được đồng nhất arm64 với arm/v7. arm/v7 là một platform ARM 32-bit khác. Một image chỉ hỗ trợ ARM 32-bit không tự động tương thích với ARM64 trong mọi trường hợp.

### 4.2. Image manifest và manifest index

Một image manifest mô tả cấu hình và các layer của một biến thể image cụ thể. Một manifest index (còn được gọi là manifest list trong hệ sinh thái Docker) có thể tham chiếu nhiều manifest cho các platform khác nhau.

~~~mermaid
flowchart TD
    A["Tag: registry.example.com/team/api:1.0"] --> B["OCI image index / manifest list"]
    B --> C["Manifest linux/amd64"]
    B --> D["Manifest linux/arm64"]
    C --> E["Config + AMD64 layers"]
    D --> F["Config + ARM64 layers"]
~~~

Khi pull tag đa kiến trúc, Docker Engine chọn manifest tương ứng với platform mà nó đang chạy hoặc platform được chỉ định. Vì vậy cùng một tag có thể cung cấp binary khác nhau trên hai host.

### 4.3. Một tag không nhất thiết là một bộ layer duy nhất

Tag là tên tham chiếu có thể trỏ đến manifest hoặc manifest index. Nếu tag trỏ đến index đa kiến trúc, index sẽ dẫn đến manifest con phù hợp. Mỗi platform có thể có config và layer riêng.

Điều này giải thích vì sao:

- Cùng tag có thể chạy trên AMD64 và ARM64.
- Kích thước tải xuống có thể khác nhau giữa các platform.
- Digest của index và digest của manifest con là hai giá trị khác nhau.
- Quét hoặc ký một platform manifest không tự động chứng minh mọi biến thể trong index đều đã được kiểm tra, tùy quy trình và công cụ.

### 4.4. Không dựa vào tên tag để suy đoán platform

Tên tag như latest, alpine, slim hoặc 1.0 không tự nói lên kiến trúc. Một tag có thể chỉ có AMD64, chỉ ARM64 hoặc đa kiến trúc. Cần inspect metadata trong registry trước khi triển khai.

## 5. Kiểm tra platform của host và image

### 5.1. Kiểm tra host

Trên Linux:

~~~bash
uname -s
uname -m
~~~

Một số kết quả thường gặp:

| uname -s | uname -m | Diễn giải thường gặp |
|---|---|---|
| Linux | x86_64 | Linux AMD64 |
| Linux | aarch64 | Linux ARM64 |

Có thể kiểm tra platform Docker đang sử dụng:

~~~bash
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Kết quả của Docker Engine Server quan trọng hơn kiến trúc của Docker CLI cài trên máy client, đặc biệt khi CLI kết nối đến remote daemon.

### 5.2. Kiểm tra manifest trên registry

Với Docker Buildx:

~~~bash
docker buildx imagetools inspect nginx:latest
~~~

Kết quả thường liệt kê manifest và platform được tag cung cấp. Hãy kiểm tra xem có các mục linux/amd64 và linux/arm64 hay không.

Có thể inspect image index ở dạng JSON:

~~~bash
docker buildx imagetools inspect --raw nginx:latest
~~~

Trong dữ liệu trả về, xem mảng manifests, đặc biệt là các trường platform os, architecture và variant.

Không phải tag nào cũng đa kiến trúc. Nếu registry chỉ cung cấp linux/amd64, host ARM64 có thể báo không tìm thấy manifest phù hợp khi pull native.

### 5.3. Kiểm tra image đã pull

~~~bash
docker image inspect nginx:latest --format '{{.Os}}/{{.Architecture}}'
~~~

Lệnh này cho biết platform của image cục bộ đã được pull. Nó không nhất thiết liệt kê toàn bộ platform của tag trên registry; để kiểm tra index, dùng imagetools inspect.

### 5.4. Chọn platform rõ ràng khi pull hoặc run

Có thể chỉ định platform:

~~~bash
docker pull --platform linux/arm64 nginx:latest
docker run --rm --platform linux/amd64 nginx:latest uname -m
~~~

--platform yêu cầu Docker chọn biến thể tương ứng nếu image index có manifest phù hợp. Nếu biến thể không tồn tại, thao tác có thể thất bại. Nếu host không cùng kiến trúc và không có emulation, việc chọn platform khác không tự làm binary chạy được.

## 6. Chọn image base phù hợp

### 6.1. Ưu tiên image chính thức có đa kiến trúc

Nhiều image nền tảng phổ biến phát hành manifest cho cả AMD64 và ARM64. Tuy nhiên, mức hỗ trợ phụ thuộc repository, tag, phiên bản và biến thể. Trước khi chọn, hãy kiểm tra:

- Tag có manifest cho platform đích hay không.
- Phiên bản runtime và package có giống nhau giữa các platform không.
- Có thư viện native hoặc binary được tải từ nguồn bên ngoài không.
- Image có chính sách cập nhật bảo mật cho cả hai kiến trúc không.
- Digest có được ghim và xác minh trong pipeline không.

Không suy luận rằng mọi tag của một repository đều hỗ trợ mọi platform. Có thể phiên bản mới hỗ trợ ARM64 nhưng một tag cũ hoặc biến thể đặc biệt chỉ có AMD64.

### 6.2. Alpine, Debian và distroless không quyết định kiến trúc

Tên bản phân phối mô tả user space hoặc kiểu đóng gói, không thay thế thông tin platform. Alpine có thể phát hành image AMD64 và ARM64; Debian cũng có nhiều kiến trúc; distroless có các biến thể theo kiến trúc và runtime.

Ngoài architecture, cần xét libc và ABI:

- Alpine thường dùng musl libc.
- Nhiều image Debian/Ubuntu dùng glibc.
- Binary được build cho glibc có thể không chạy trực tiếp trong môi trường chỉ có musl nếu không có compatibility layer phù hợp.
- Một binary đúng ARM64 vẫn có thể lỗi do libc, dynamic linker hoặc shared library không tương thích.

### 6.3. Runtime và dependency native

Các runtime như Java, Node.js, Python, .NET và Go có thể hỗ trợ nhiều kiến trúc, nhưng dependency của ứng dụng có thể chứa native code.

Ví dụ:

- Node.js package có addon native được build cho x64 hoặc arm64.
- Python package có wheel phụ thuộc platform và ABI.
- Java JNI library cần binary native đúng kiến trúc.
- .NET native dependency hoặc image native AOT phụ thuộc target runtime identifier.
- Go binary cần được build với GOARCH phù hợp.
- Package manager có thể tải archive khác nhau theo architecture.

Một ứng dụng dùng ngôn ngữ đa nền tảng vẫn có thể phụ thuộc một thư viện native chỉ hỗ trợ AMD64.

### 6.4. Kiểm tra tính tương thích của base image

Trước khi chốt base image, thực hiện:

1. Inspect manifest index của tag.
2. Xác nhận platform của host và production target.
3. Kiểm tra libc, runtime và package manager.
4. Kiểm tra native dependency của ứng dụng.
5. Build và chạy smoke test trên từng platform.
6. Scan và ghi nhận digest của từng biến thể.
7. Kiểm tra chính sách cập nhật của base image.

## 7. Build image đa kiến trúc bằng Docker Buildx

### 7.1. Buildx là gì?

Docker Buildx là giao diện mở rộng cho BuildKit, hỗ trợ build image cho một hoặc nhiều platform. Một lệnh có thể tạo manifest index chứa các biến thể AMD64 và ARM64 rồi đẩy index lên registry.

Ví dụ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
~~~

Lệnh yêu cầu BuildKit build cho hai platform và push kết quả lên registry. Với một số builder/driver, output đa platform không thể được nạp trực tiếp vào Docker image store cổ điển bằng --load; push lên registry là cách phổ biến để phát hành manifest index. Hành vi cụ thể phụ thuộc driver và image store.

### 7.2. Kiểm tra builder

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Các lệnh cho biết builder hiện có, driver, endpoint và platform được hỗ trợ. Builder có thể chạy trên host native, trong container hoặc trên nhiều node. Cần xác nhận builder thực sự có thể xử lý platform cần build.

### 7.3. Tạo builder riêng

Ví dụ dùng driver docker-container:

~~~bash
docker buildx create --name multiarch-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Sau khi hoàn thành, có thể chuyển builder hoặc xóa builder lab theo nhu cầu. Không xóa builder dùng chung của nhóm nếu chưa xác nhận phạm vi sử dụng.

### 7.4. Build và push nhiều platform

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:2.1 \
  --push \
  .
~~~

Sau khi push:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.1
~~~

Xác nhận index chứa cả linux/amd64 và linux/arm64. Một lệnh build thành công chưa đủ nếu pipeline chỉ push một manifest hoặc bỏ sót một platform.

### 7.5. Build một platform để kiểm thử

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag orders-api:arm64-test \
  --load \
  .
~~~

--load phù hợp khi builder và Docker image store hỗ trợ nạp một platform. Với đa platform, dùng --push hoặc output phù hợp thay vì giả định --load sẽ nạp đầy đủ index vào mọi loại image store.

## 8. QEMU emulation và build native

### 8.1. QEMU hỗ trợ điều gì?

QEMU user-mode emulation có thể giúp host thực thi binary cho một kiến trúc khác thông qua cơ chế đăng ký binfmt_misc. Trong Docker build, BuildKit có thể dùng QEMU để chạy lệnh RUN của target platform khi builder không có CPU native tương ứng.

Ví dụ, builder AMD64 có thể dùng emulation để chạy một số lệnh trong stage ARM64. Cách này hữu ích khi package installation hoặc build step cần chạy binary target.

### 8.2. Giới hạn của emulation

Emulation không tương đương chạy native:

- Build có thể chậm hơn đáng kể.
- Một số syscall, instruction hoặc chương trình đặc thù có thể không tương thích.
- Workload nặng về CPU hoặc compile lớn có thể rất chậm.
- Một số lỗi chỉ xuất hiện khi chạy trên phần cứng thật.
- QEMU và binfmt_misc phải được cài đặt, đăng ký và cập nhật đúng.

Không dùng một lần build thành công dưới emulation làm bằng chứng duy nhất rằng image đã hoạt động tốt trên production ARM64.

### 8.3. Kiểm tra platform mà builder hỗ trợ

~~~bash
docker buildx inspect --bootstrap
~~~

Phần Platforms cho biết các platform builder công bố có thể xử lý. Nếu platform xuất hiện nhờ QEMU, hiệu năng và mức tương thích vẫn cần được đánh giá. Cần chạy kiểm thử cuối trên máy native cho từng kiến trúc quan trọng.

### 8.4. Native multi-node builder

Có thể kết hợp node AMD64 và ARM64 trong cùng một builder để BuildKit thực thi từng platform trên CPU native:

~~~bash
docker buildx create --name fleet-builder node-amd64
docker buildx create --append --name fleet-builder node-arm64
docker buildx use fleet-builder
docker buildx inspect --bootstrap
~~~

Tên endpoint node-amd64 và node-arm64 chỉ là ví dụ; chúng phải là Docker context đã được cấu hình và có quyền truy cập. Builder đa node giúp giảm phụ thuộc emulation nhưng cần quản lý credential, network, cache và quyền truy cập cho từng node.

## 9. Cross-compilation với BuildKit

### 9.1. Build platform và target platform

BuildKit cung cấp các build argument tự động:

- BUILDPLATFORM: platform của node thực hiện build.
- BUILDOS: hệ điều hành của node build.
- BUILDARCH: kiến trúc của node build.
- TARGETPLATFORM: platform đích.
- TARGETOS: hệ điều hành đích.
- TARGETARCH: kiến trúc đích.
- TARGETVARIANT: biến thể kiến trúc đích nếu có.

Các argument này có sẵn trong global scope của Dockerfile. Để dùng trong stage, cần khai báo lại bằng ARG trong stage đó.

### 9.2. Ví dụ cross-compile Go

Với Go, có thể dùng compiler chạy native trên builder để tạo binary cho target architecture:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Build cho hai platform:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/server:1.0 \
  --push .
~~~

Compiler Go chạy trên BUILDPLATFORM, còn GOOS và GOARCH được đặt theo target. Ví dụ này giả định chương trình không cần C toolchain hoặc thư viện C native. Nếu bật CGO, cần cross compiler, sysroot và dependency phù hợp cho từng target.

### 9.3. Cross-compilation không phải lúc nào cũng đơn giản

Một số hệ sinh thái có thể cross-compile tương đối thuận lợi; hệ sinh thái khác cần toolchain phức tạp hoặc chạy bước build trên target platform. Ví dụ:

- C/C++ cần cross compiler, linker, sysroot và thư viện target.
- Rust cần target triple và linker tương ứng.
- Java thường biên dịch bytecode portable nhưng JNI và native image vẫn phụ thuộc kiến trúc.
- Node.js và Python có thể tải native package theo platform trong quá trình cài dependency.
- .NET có thể cần Runtime Identifier và native dependency phù hợp.

Phải phân biệt binary được tạo ra cho target với binary của các công cụ build đang chạy trên builder.

## 10. Viết Dockerfile có ý thức về platform

### 10.1. Tránh giả định kiến trúc của builder

Một lỗi phổ biến là hard-code binary AMD64 trong Dockerfile:

~~~dockerfile
FROM alpine:3.21
COPY bin/agent-linux-amd64 /usr/local/bin/agent
ENTRYPOINT ["/usr/local/bin/agent"]
~~~

Dockerfile này sẽ thất bại trên ARM64 vì binary không đúng kiến trúc. Có thể phân phối binary theo target architecture và chọn đúng file:

~~~dockerfile
FROM alpine:3.21
ARG TARGETARCH
COPY bin/agent-linux-$TARGETARCH /usr/local/bin/agent
ENTRYPOINT ["/usr/local/bin/agent"]
~~~

Trong ví dụ, TARGETARCH cần được khai báo trong stage để dùng trong lệnh COPY. Build context phải chứa binary tương ứng cho mọi platform được yêu cầu. Nếu thiếu một file, build platform đó sẽ thất bại.

### 10.2. Chọn stage theo BUILDPLATFORM hoặc TARGETPLATFORM

Dùng FROM --platform=$BUILDPLATFORM khi muốn toolchain chạy native trên builder và thực hiện cross-compilation. Dùng stage mặc định theo target platform khi cần cài package hoặc chạy chương trình target trong build.

Không nên đặt FROM --platform=linux/amd64 một cách cố định trong toàn bộ Dockerfile nếu mục tiêu là build đa kiến trúc. Điều đó có thể làm mọi stage dùng AMD64, kể cả khi final image cần ARM64.

### 10.3. Không copy nhầm artifact từ máy phát triển

Nếu build script tạo thư mục dist trên máy host rồi Dockerfile copy toàn bộ vào image, nội dung có thể đã chứa binary sai kiến trúc. Nên build artifact bên trong pipeline có target platform rõ ràng hoặc đặt tên artifact theo OS/architecture và xác minh trước khi copy.

### 10.4. Chọn package theo kiến trúc

Khi tải binary từ URL, cần chọn đúng artifact cho target. Không dùng uname -m trong một stage đang chạy dưới emulation để suy đoán platform của builder; trong ngữ cảnh container target, kết quả phản ánh môi trường lệnh đang chạy, không nhất thiết là kiến trúc máy thực hiện build.

Dùng build arguments của BuildKit hoặc metadata platform để chọn đúng URL và checksum cho target.

## 11. Kiểm tra binary và thư viện native

### 11.1. Đọc metadata ELF

Trên Linux có thể dùng:

~~~bash
file ./server
readelf -h ./server
~~~

file thường hiển thị loại executable và kiến trúc. readelf -h cho biết ELF header, trong đó có trường Machine. Có thể kiểm tra binary trong image bằng container chẩn đoán hoặc copy artifact ra môi trường có công cụ phù hợp.

Kết quả mong đợi có thể là:

~~~text
ELF 64-bit LSB pie executable, x86-64
~~~

hoặc:

~~~text
ELF 64-bit LSB pie executable, ARM aarch64
~~~

Đây là ví dụ minh họa; định dạng và thông tin hiển thị phụ thuộc compiler, linker và hệ điều hành.

### 11.2. Kiểm tra dynamic library

Binary có thể đúng architecture nhưng thiếu shared library hoặc dynamic loader. Dùng công cụ phù hợp:

~~~bash
ldd ./server
~~~

ldd áp dụng cho môi trường tương thích và không phải công cụ an toàn để chạy trên mọi binary không tin cậy. Với binary không tin cậy, ưu tiên đọc ELF metadata và dùng công cụ phân tích không thực thi file.

Kiểm tra các yếu tố:

- Kiến trúc binary.
- Dynamic linker được tham chiếu.
- libc và phiên bản ABI.
- Shared library được yêu cầu.
- Phiên bản CPU instruction set.
- Quyền thực thi và định dạng file.

### 11.3. Package native cần đúng platform và ABI

Với package manager, tên package giống nhau không bảo đảm artifact giống nhau. Registry có thể phát hành wheel, npm prebuild, NuGet native asset hoặc archive riêng cho từng architecture và ABI. Nếu không có binary phù hợp, package manager có thể build từ source hoặc báo lỗi.

Không ép cài artifact AMD64 lên ARM64 chỉ để vượt qua lỗi cài dependency. Hãy kiểm tra danh sách platform được hỗ trợ và chọn phiên bản có binary native tương ứng.

## 12. Các lỗi thường gặp khi chạy sai platform

| Lỗi hoặc dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| no matching manifest for linux/arm64 | Tag không có manifest ARM64 | Chọn tag đa kiến trúc hoặc build ARM64 riêng |
| exec format error | Binary hoặc executable script không đúng định dạng/kiến trúc | Kiểm tra ELF, shebang và platform |
| Illegal instruction | Binary yêu cầu instruction CPU không được hỗ trợ | Build với baseline CPU phù hợp, kiểm tra compiler flags |
| not found dù file tồn tại | Thiếu dynamic loader hoặc interpreter | Kiểm tra ELF interpreter và libc |
| wrong ELF class hoặc machine mismatch | Binary sai kiến trúc hoặc sai word size | Lấy artifact đúng target |
| Package native không cài được | Chưa có wheel/prebuild cho platform hoặc ABI | Dùng phiên bản hỗ trợ, build native hoặc cross-compile |
| Build chạy rất chậm trên ARM/AMD | Đang dùng QEMU emulation | Dùng builder native hoặc cross-compile |
| Build thành công nhưng production lỗi | Chỉ test dưới emulation hoặc thiếu kiểm thử native | Test trên host native của từng platform |
| Image đúng architecture nhưng lỗi thư viện | glibc/musl hoặc shared library không tương thích | Chọn base image/ABI phù hợp và đóng gói dependency |
| Chỉ một platform bị lỗi sau release | Hai biến thể được build từ cấu hình hoặc dependency khác nhau | So sánh digest, SBOM, build args và test theo platform |

### 12.1. Chẩn đoán no matching manifest

Lệnh pull:

~~~bash
docker pull registry.example.com/team/api:1.0
~~~

Nếu lỗi báo không có manifest phù hợp, kiểm tra:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
~~~

So sánh platform host với danh sách manifest. Nếu tag chỉ có AMD64, cần tìm tag hỗ trợ ARM64 hoặc phát hành biến thể ARM64.

### 12.2. Chẩn đoán exec format error

Nếu container tạo được nhưng process thoát ngay với lỗi exec format:

1. Xác định lệnh entrypoint và command thực tế.
2. Kiểm tra binary bằng file hoặc readelf.
3. Kiểm tra script có shebang hợp lệ và line ending phù hợp không.
4. Xác nhận binary thuộc platform đích.
5. Kiểm tra image index và manifest con đã được chọn.
6. Build lại artifact cho đúng target rồi thử trên host native.

Một script shell cũng có thể gây lỗi nếu shebang trỏ đến interpreter không tồn tại hoặc file dùng định dạng line ending không phù hợp.

### 12.3. Chẩn đoán illegal instruction

Lỗi Illegal instruction có thể xuất hiện khi binary được biên dịch với yêu cầu instruction set cao hơn CPU thực tế, ví dụ compiler bật tùy chọn tối ưu cho một CPU cụ thể. Khi build, chọn baseline instruction set mà toàn bộ nhóm host mục tiêu hỗ trợ; tránh dùng -march=native nếu artifact cần chạy trên nhiều thế hệ CPU.

## 13. Kiểm thử và phát hành image đa kiến trúc

### 13.1. Test từng platform

Không chỉ build một tag rồi kiểm thử trên một máy. Pipeline nên có ma trận platform:

| Bước | AMD64 | ARM64 |
|---|---|---|
| Build image | Có | Có |
| Kiểm tra manifest | Có | Có |
| Smoke test khởi động | Có | Có |
| Test endpoint/command | Có | Có |
| Test dependency native | Có | Có |
| Scan image và SBOM | Có | Có |
| Ghi nhận digest | Có | Có |

Nếu không có máy native cho một platform, có thể dùng emulation để kiểm tra sơ bộ, nhưng nên có kiểm thử native trước khi phát hành production quan trọng.

### 13.2. Xác minh image index sau push

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Xác nhận tất cả platform dự kiến đều có mặt. Kiểm tra thêm manifest digest con và image config tương ứng. Đừng chỉ nhìn tag đã được push mà kết luận index có đủ platform.

### 13.3. Ghim digest

Tag có thể được cập nhật để trỏ đến nội dung mới. Trong triển khai cần tính tái lập, ghim image theo digest:

~~~text
registry.example.com/team/api@sha256:INDEX_DIGEST
~~~

Nếu digest là của manifest index, runtime vẫn có thể chọn manifest con theo platform. Nếu ghim digest của một manifest con, tham chiếu đó chỉ đại diện cho platform tương ứng. Cần biết digest đang ghim là index hay manifest đơn.

### 13.4. SBOM và scan theo từng biến thể

Các platform có thể chứa package khác nhau hoặc phiên bản dependency khác nhau. Quét một biến thể không tự động chứng minh biến thể còn lại sạch. Pipeline nên tạo và lưu SBOM, kết quả vulnerability scan và provenance cho từng platform manifest, đồng thời liên kết chúng với index được phát hành.

### 13.5. Không để tag đa kiến trúc che giấu khác biệt

Một tag đa kiến trúc nên đại diện cho cùng phiên bản ứng dụng và cùng hành vi dự kiến. Tuy nhiên, package native hoặc dependency theo platform có thể khác nhau. Ghi nhận rõ digest, build source, build args, toolchain và kết quả test cho từng biến thể để truy vết khi chỉ một kiến trúc gặp lỗi.

## 14. Quy trình chọn image cho môi trường triển khai

Có thể dùng trình tự sau:

1. Xác định kiến trúc của Docker Engine host hoặc node đích.
2. Xác định hệ điều hành và platform cụ thể, ví dụ linux/amd64 hoặc linux/arm64.
3. Kiểm tra manifest index của tag trong registry.
4. Xác nhận image có platform tương ứng.
5. Kiểm tra runtime, libc, ABI và native dependency.
6. Nếu image nội bộ, kiểm tra Dockerfile và artifact build theo target.
7. Build hoặc pull image theo platform rõ ràng.
8. Chạy smoke test trên host native hoặc môi trường tương đương.
9. Quét từng biến thể và lưu SBOM/provenance.
10. Ghim digest phù hợp trong manifest triển khai.
11. Theo dõi lỗi khởi động, crash, illegal instruction và hiệu năng sau rollout.

Nếu môi trường có cả AMD64 và ARM64, nên phát hành một manifest index đa kiến trúc dưới cùng phiên bản tag, sau đó xác minh mỗi node nhận đúng manifest.

## 15. Bài thực hành: build và kiểm tra image AMD64/ARM64

Bài thực hành yêu cầu Docker Engine và Buildx. Nếu chỉ có một kiến trúc host, có thể dùng builder hỗ trợ emulation để thử, sau đó kiểm tra native trên máy tương ứng nếu có.

### Bước 1: kiểm tra host và builder

~~~bash
uname -m
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

Ghi lại platform của host và các platform builder hỗ trợ.

### Bước 2: tạo Dockerfile mẫu

~~~dockerfile
FROM alpine:3.21
ARG TARGETARCH
RUN echo "Image target architecture: $TARGETARCH"
CMD ["sh", "-c", "uname -m && sleep 3600"]
~~~

BuildKit cung cấp TARGETARCH cho platform đích. Trong stage, ARG TARGETARCH khai báo để lệnh RUN có thể sử dụng biến này.

### Bước 3: build một platform

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag platform-lab:amd64 \
  --load \
  .
~~~

Nếu host không phải AMD64 hoặc builder không hỗ trợ load theo cách này, dùng --push lên registry thử nghiệm hoặc chọn output phù hợp.

### Bước 4: build platform còn lại

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag platform-lab:arm64 \
  --load \
  .
~~~

Lệnh có thể cần QEMU nếu builder không có CPU ARM64 native. Quan sát thời gian build và kiểm tra builder log để biết có emulation hay không.

### Bước 5: build và push đa kiến trúc

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/lab/platform-lab:1.0 \
  --push \
  .
~~~

Thay registry bằng registry thử nghiệm có quyền push. Không dùng tag production trong bài lab.

### Bước 6: kiểm tra manifest

~~~bash
docker buildx imagetools inspect registry.example.com/lab/platform-lab:1.0
~~~

Xác nhận index chứa linux/amd64 và linux/arm64. Nếu thiếu một platform, kiểm tra builder, lệnh build, Dockerfile và kết quả push.

### Bước 7: chạy trên host tương ứng

Trên host AMD64:

~~~bash
docker run --rm --platform linux/amd64 platform-lab:amd64
~~~

Trên host ARM64:

~~~bash
docker run --rm --platform linux/arm64 platform-lab:arm64
~~~

Nếu chạy platform khác host, cần emulation. So sánh kết quả uname -m trong container và platform manifest; khi có emulation, kết quả phản ánh môi trường thực thi được giả lập, không phải CPU vật lý của host.

### Bước 8: dọn dẹp

Xóa image lab và tài nguyên builder chỉ khi chắc chắn chúng không được dùng bởi tác vụ khác. Không xóa builder dùng chung hoặc tag trong registry của nhóm.

## 16. Checklist trước khi chọn và phát hành image

- Đã xác định architecture của Docker Engine host/node đích.
- Phân biệt x86_64 với amd64 và aarch64 với arm64.
- Đã kiểm tra manifest index của tag.
- Có manifest cho mọi platform triển khai.
- Không nhầm linux/arm64 với linux/arm/v7.
- Base image và runtime có hỗ trợ platform đích.
- libc, dynamic loader, ABI và shared library tương thích.
- Native dependency được cài/build cho đúng architecture.
- Dockerfile không hard-code binary của builder.
- Build args BUILDPLATFORM và TARGETPLATFORM được dùng đúng mục đích.
- Cross-compilation có toolchain và target rõ ràng.
- QEMU emulation không phải bằng chứng duy nhất cho production readiness.
- Có smoke test native trên từng platform quan trọng.
- Đã inspect image index sau khi push.
- Digest index và digest manifest con được phân biệt.
- SBOM, vulnerability scan và provenance bao phủ từng biến thể.
- Tag phát hành đại diện cho cùng phiên bản ứng dụng trên mọi platform.
- Có quy trình rollback về digest đã xác minh.

## 17. Kết luận

Linux AMD64 và Linux ARM64 đều là nền tảng chạy Linux container, nhưng sử dụng kiến trúc CPU và binary khác nhau. OCI platform mô tả hệ điều hành, kiến trúc và có thể cả biến thể. Một tag đa kiến trúc có thể trỏ đến manifest index chứa nhiều image manifest; Docker chọn biến thể phù hợp với platform của Engine khi pull hoặc chạy image.

Khi chọn image, hãy xác minh platform của host, manifest trong registry, base image, libc/ABI và mọi dependency native. Với image tự xây dựng, Docker Buildx hỗ trợ build nhiều platform; có thể dùng QEMU emulation, native multi-node builder hoặc cross-compilation tùy workload. Mỗi cách có giới hạn riêng và cần được kiểm thử trên platform đích.

Các lỗi như no matching manifest, exec format error, illegal instruction hoặc thiếu dynamic loader thường bắt nguồn từ platform hay binary không tương thích. Kiểm tra manifest, ELF metadata, thư viện, build args, SBOM và digest giúp xác định biến thể thực tế được phát hành. Kiểm thử native trên AMD64 và ARM64, ghim digest đúng cấp và theo dõi từng biến thể sẽ giúp image chạy nhất quán trên các nền tảng triển khai khác nhau.
