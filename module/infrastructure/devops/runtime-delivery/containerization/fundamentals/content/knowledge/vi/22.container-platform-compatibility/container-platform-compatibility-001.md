# Image phụ thuộc hệ điều hành và kiến trúc CPU mục tiêu

Trong chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành**, image container cần phù hợp với nền tảng mà runtime sẽ thực thi. Một image không chỉ là tập hợp file; nó còn chứa executable, thư viện, dynamic loader và metadata mô tả hệ điều hành cùng kiến trúc CPU. Nếu image được build cho sai nền tảng, container có thể không khởi chạy, báo lỗi định dạng executable, thiếu thư viện hoặc chạy qua cơ chế giả lập với hiệu năng thấp.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, việc xây dựng, phân phối và chạy image phải tính tới hệ điều hành, kiến trúc CPU, ABI, runtime và kernel của môi trường đích. Container Linux dùng kernel Linux của host hoặc Linux VM do nền tảng cung cấp; image Linux không mang theo một kernel riêng như máy ảo. Vì vậy, chọn đúng OS và CPU platform là điều kiện cần, nhưng vẫn phải kiểm tra libc, shared library, native module, phiên bản kernel và các phụ thuộc hệ thống. Một quy trình tốt xác định platform ngay từ đầu, build image đa kiến trúc khi cần, kiểm tra manifest/digest và chạy thử trên từng nền tảng được hỗ trợ.

## 1. Vì sao image phụ thuộc OS và kiến trúc CPU?

Image chứa filesystem và metadata để runtime tạo container. Trong filesystem có thể có:

- Binary được biên dịch cho một instruction set cụ thể.
- Runtime như Java, Node.js, Python hoặc .NET.
- Shared library và dynamic loader.
- Native extension hoặc plugin.
- Script và interpreter.
- CA certificates, timezone data và file cấu hình hệ thống.
- Package được cài từ một distro cụ thể.

Các thành phần này có thể phụ thuộc vào cả CPU lẫn hệ điều hành. Ví dụ, một executable ELF dành cho Linux x86-64 không thể mặc định chạy trên Windows hoặc CPU ARM64. Một binary Linux ARM64 cũng không tự chạy được trên Linux AMD64 chỉ vì cả hai đều dùng Linux.

### 1.1. Kiến trúc CPU quyết định tập lệnh máy

CPU có các instruction set architecture (ISA) khác nhau. Một số platform phổ biến:

| Platform | Kiến trúc | Ví dụ môi trường |
|---|---|---|
| linux/amd64 | x86-64 | Server Intel/AMD 64-bit, nhiều cloud VM |
| linux/arm64 | AArch64 | Server ARM 64-bit, Apple Silicon khi chạy Linux VM, nhiều cloud ARM |
| linux/arm/v7 | ARM 32-bit v7 | Một số thiết bị nhúng và board ARM |
| linux/386 | x86 32-bit | Hệ thống x86 32-bit cũ |
| windows/amd64 | Windows trên x86-64 | Windows Server hoặc Windows container host phù hợp |
| windows/arm64 | Windows trên ARM64 | Chỉ dùng khi runtime và image hỗ trợ nền tảng này |

Tên platform thường có dạng OS/architecture và có thể kèm variant. Không nên nhầm kiến trúc CPU vật lý với kiến trúc mà tiến trình trong container thực sự chạy. Một máy ARM có thể chạy môi trường giả lập x86, nhưng điều đó không làm binary x86 trở thành binary ARM.

### 1.2. Hệ điều hành và ABI cũng quan trọng

Hai image cùng ghi linux/amd64 vẫn có thể không tương thích ở user-space. Ví dụ:

- Một binary được link với glibc có thể không chạy trên image chỉ có musl.
- Binary yêu cầu GLIBC_2.34 nhưng runtime image có glibc cũ hơn.
- Một shared library như libssl.so hoặc libstdc++.so không tồn tại.
- Native module được build với ABI khác phiên bản runtime.
- Executable cần dynamic loader ở đường dẫn không có trong image.

Vì vậy, OS/architecture chỉ là lớp platform metadata ban đầu. Distro, libc, ABI, phiên bản runtime và thư viện native vẫn cần được kiểm tra.

### 1.3. Container không mang kernel riêng

Container Linux sử dụng kernel Linux của host, được cô lập bằng namespaces và kiểm soát tài nguyên bằng cgroups. Image cung cấp user-space filesystem và ứng dụng, không đóng gói một kernel Linux riêng để khởi chạy như máy ảo.

Điều này dẫn tới hai yêu cầu:

1. Image phải có executable và thư viện phù hợp với CPU/OS user-space.
2. Kernel host phải hỗ trợ các system call và tính năng mà ứng dụng/runtime cần.

Một image Linux không thể chạy trực tiếp trên Windows kernel chỉ bằng cách đổi metadata. Docker Desktop trên Windows thường cung cấp Linux VM để chạy Linux containers. Trên macOS cũng cần một Linux VM vì kernel macOS không phải Linux.

## 2. Platform trong hệ sinh thái image container

Các image container theo chuẩn OCI có metadata platform. Registry có thể lưu một image index (manifest list) trỏ tới nhiều image manifest riêng, mỗi manifest dành cho một OS/architecture/variant.

### 2.1. Image manifest và image index

Có hai cấu trúc cần phân biệt:

- **Image manifest:** mô tả một image cụ thể, gồm config descriptor và các layer descriptor.
- **Image index:** tập hợp các descriptor trỏ tới nhiều manifest, thường dùng để phân phối image đa kiến trúc.

Ví dụ một tag có thể trỏ tới index gồm:

~~~text
example/api:1.0
  ├── linux/amd64 -> manifest A
  ├── linux/arm64 -> manifest B
  └── windows/amd64 -> manifest C
~~~

Khi người dùng pull tag trên host linux/arm64, Docker có thể chọn manifest tương ứng nếu index chứa platform đó. Người dùng vẫn tham chiếu cùng tag, nhưng nội dung manifest và layer được tải có thể khác theo platform.

### 2.2. Một tag có thể đại diện nhiều platform

Tag như example/api:1.0 không nhất thiết chỉ chứa một image đơn lẻ. Nếu publisher push multi-platform index, cùng tag có thể phục vụ nhiều kiến trúc.

Đây là lý do không nên chỉ nhìn tag rồi kết luận binary bên trong giống hệt nhau. Mỗi platform có thể có artifact khác nhau, dù cùng source version.

### 2.3. Platform metadata

Các trường platform thường bao gồm:

- os: hệ điều hành, ví dụ linux hoặc windows.
- architecture: kiến trúc CPU, ví dụ amd64 hoặc arm64.
- variant: biến thể kiến trúc nếu có, ví dụ v7 cho một số ARM 32-bit.
- os.version: thông tin phiên bản OS, đặc biệt có ý nghĩa với Windows.
- os.features: tính năng OS được mô tả trong một số manifest.

Platform metadata giúp client chọn image phù hợp. Tuy nhiên, metadata không xác minh rằng binary thực sự được build đúng platform. Publisher có thể gắn metadata sai; vì vậy pipeline cần kiểm thử artifact.

### 2.4. Image ID, manifest digest và index digest

Các định danh có ý nghĩa khác nhau:

| Định danh | Ý nghĩa |
|---|---|
| Tag | Nhãn dễ đọc, có thể được cập nhật để trỏ tới nội dung khác |
| Index digest | Định danh nội dung image index đa platform |
| Manifest digest | Định danh manifest của một platform cụ thể |
| Image ID | Định danh config object của image cục bộ theo cách Docker hiển thị |
| Layer digest | Định danh nội dung một layer |

Khi cần tái lập chính xác một release, lưu tag và digest. Với image đa kiến trúc, cần hiểu digest đang trỏ tới index hay manifest platform cụ thể. Cùng một index digest có thể chọn các manifest khác nhau tùy platform, nhưng nội dung của index được cố định.

## 3. OS/architecture của host và image

Trước khi build hoặc pull image, xác định platform của daemon/runtime và platform mong muốn.

### 3.1. Xem platform của Docker Engine

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Ví dụ output:

~~~text
linux/x86_64
~~~

Một số công cụ có thể hiển thị x86_64 thay cho amd64. Đây là hai cách gọi thường tương ứng với kiến trúc x86-64, nhưng trong manifest OCI/Docker thường dùng amd64.

Có thể xem thêm:

~~~bash
docker version
docker info
~~~

Nếu Docker CLI kết nối tới remote daemon, thông tin này phản ánh daemon mà CLI đang điều khiển, không nhất thiết là kiến trúc laptop nơi người dùng gõ lệnh.

### 3.2. Xem platform của image local

~~~bash
docker image inspect example/api:1.0 \
  --format 'OS={{.Os}} Architecture={{.Architecture}} Variant={{.Variant}}'
~~~

Lệnh cho biết platform metadata của image local. Nó không thay thế việc kiểm tra binary và native dependency bên trong.

### 3.3. Xem platform có sẵn trên registry

Với Buildx:

~~~bash
docker buildx imagetools inspect nginx:latest
~~~

Lệnh hiển thị manifest và platform mà registry công bố. Có thể dùng cho image riêng:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Kết quả giúp xác định tag có manifest cho linux/amd64, linux/arm64 hoặc platform khác hay không.

Không giả định mọi tag của một repository có cùng danh sách platform. Một số tag cũ hoặc tag phụ có thể chỉ hỗ trợ một kiến trúc.

### 3.4. Kiểm tra platform khi pull

Mặc định Docker thường chọn platform phù hợp với daemon. Có thể chỉ định rõ:

~~~bash
docker pull --platform linux/arm64 alpine:3.20
~~~

Nếu registry không có manifest phù hợp, pull có thể thất bại hoặc báo không tìm thấy manifest. Không nên dùng platform override để che giấu việc thiếu artifact đúng kiến trúc; hãy build hoặc phát hành platform đó một cách có chủ đích.

## 4. Vì sao image sai kiến trúc không chạy?

Giả sử image chứa binary được build cho ARM64 nhưng runtime là AMD64. Kernel có thể từ chối thực thi binary với lỗi định dạng không phù hợp, thường biểu hiện:

~~~text
exec format error
~~~

Lỗi này thường liên quan sai kiến trúc hoặc sai định dạng executable, nhưng không phải mọi exec format error đều do CPU mismatch. Có thể file script thiếu shebang, line ending sai hoặc file không phải executable hợp lệ.

### 4.1. Dấu hiệu và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| exec format error | Binary sai kiến trúc hoặc định dạng | Kiểm tra platform image và file executable |
| no matching manifest | Registry không có manifest cho platform yêu cầu | Kiểm tra image index |
| GLIBC_x.y not found | Runtime glibc cũ hơn yêu cầu binary | Kiểm tra symbol version và base image |
| error while loading shared libraries | Thiếu shared library | Kiểm tra dependency của ELF |
| script: not found dù file tồn tại | Shebang/interpreter sai hoặc CRLF | Kiểm tra dòng đầu và line ending |
| Native module không load | ABI/runtime/libc không khớp | Kiểm tra module build target và runtime version |

### 4.2. Kiểm tra file executable

Trong môi trường debug có công cụ phù hợp:

~~~bash
file /app/server
readelf -h /app/server
readelf -l /app/server
~~~

Thông tin ELF header có thể cho biết machine architecture. Program header giúp xem dynamic loader được yêu cầu.

Với binary không tin cậy, ưu tiên công cụ phân tích tĩnh như file hoặc readelf trong môi trường cô lập. Không chạy thử executable lạ trên host chỉ để nhận diện kiến trúc.

### 4.3. Kiểm tra platform của image và binary

Cần so sánh:

- Platform metadata của image.
- Kiến trúc host/runtime.
- Kiến trúc binary chính.
- Kiến trúc native extension hoặc shared library.
- ABI/libc mà binary yêu cầu.

Image metadata có thể ghi linux/amd64 nhưng bên trong chứa binary ARM64 do pipeline copy nhầm artifact. Vì vậy, chỉ kiểm tra docker image inspect là chưa đủ.

## 5. Khác biệt giữa OS platform và distro base image

Platform OS như linux không nói lên đầy đủ distro. Một image có thể dựa trên Debian, Ubuntu, Alpine, Fedora hoặc một filesystem tối giản khác, nhưng đều là linux platform.

Distro ảnh hưởng tới:

- libc: glibc hay musl.
- Phiên bản OpenSSL và thư viện native.
- Package naming và package manager.
- CA trust store.
- timezone và locale data.
- Dynamic loader path.
- User/group database.
- Công cụ hệ thống và layout filesystem.

### 5.1. Debian/Ubuntu và Alpine

Debian/Ubuntu thường dùng glibc. Alpine thường dùng musl libc. Một binary build trên Debian có thể cần glibc và không chạy trực tiếp trên Alpine.

Ví dụ, cùng là linux/amd64:

~~~text
Build environment: Debian + glibc
Runtime environment: Alpine + musl
~~~

CPU architecture khớp nhưng libc ABI có thể không khớp. Đây là nguyên nhân phổ biến khi chuyển image sang Alpine chỉ để giảm kích thước.

Giải pháp:

- Build binary trong môi trường tương thích với runtime.
- Dùng base image runtime cùng họ distro.
- Dùng binary tĩnh nếu phù hợp.
- Cung cấp đúng thư viện runtime, loader và ABI.
- Kiểm thử native extension trên image cuối.

### 5.2. Phiên bản distro và thư viện

Binary build với phiên bản glibc mới có thể yêu cầu symbol version mà runtime cũ không cung cấp. Chiều ngược lại, runtime mới thường có thể cung cấp symbol cũ, nhưng vẫn phải kiểm tra ABI và dependency cụ thể.

Không nên chỉ ghim tag distro chung chung rồi bỏ qua việc tag có thể được cập nhật. Ghi base image digest và rebuild có kiểm soát để nhận bản vá bảo mật.

### 5.3. Distroless và scratch

Distroless và scratch có thể vẫn là linux/amd64 hoặc linux/arm64. Chúng không phải một kiến trúc CPU riêng.

- Distroless giữ một tập runtime file và thư viện được chọn.
- Scratch là filesystem rỗng ban đầu.
- Binary tĩnh có thể chạy trong scratch nếu không cần loader hoặc file hệ thống bổ sung.
- Binary động cần dynamic loader và shared library tương thích.

Chọn image tối giản không loại bỏ yêu cầu tương thích OS/CPU. Nó làm việc xác định dependency chính xác trở nên quan trọng hơn.

## 6. Tương thích kernel và hệ điều hành host

Linux container chia sẻ kernel Linux với host. Image mang user-space, còn kernel cung cấp system call, scheduler, memory management, network stack và filesystem interface.

### 6.1. Kernel version và system call

Ứng dụng hoặc runtime có thể cần system call hoặc kernel feature mới hơn host cung cấp. Trong trường hợp đó, image có thể đúng linux/amd64 nhưng vẫn thất bại hoặc hoạt động thiếu tính năng trên host kernel cũ.

Các yếu tố cần xem:

- Kernel version và cấu hình kernel.
- System call được ứng dụng/runtime sử dụng.
- Cgroup v1 hay v2 và controller có sẵn.
- Namespace và filesystem feature.
- Seccomp profile, AppArmor hoặc SELinux policy.
- Driver và network/storage plugin.
- CPU feature được binary yêu cầu.

Container không thể tự mang kernel mới vào để thay kernel host. Nếu cần kernel feature mới, phải nâng cấp host/VM hoặc chọn phương án tương thích.

### 6.2. Kernel mới và user-space cũ

Một Linux user-space cũ thường có thể chạy trên kernel mới trong phạm vi tương thích, nhưng vẫn cần kiểm thử. Kernel mới không tự động làm mọi thư viện user-space tương thích với nhau.

### 6.3. Kernel cũ và user-space mới

Một image mới có thể giả định kernel cung cấp system call hoặc tính năng chưa có trên host. Khi đó, cần kiểm tra yêu cầu kernel của runtime và ứng dụng. Không giải quyết bằng cách đổi metadata image sang platform khác.

## 7. Windows containers và Linux containers

Windows và Linux có mô hình kernel khác nhau. Docker có thể quản lý cả hai loại container, nhưng image OS phải phù hợp với môi trường runtime.

### 7.1. Linux containers trên Windows

Docker Desktop thường chạy Linux containers trong một Linux VM. Container Linux dùng kernel của VM đó. Vì vậy, khi Docker Desktop ở Linux container mode, image linux/amd64 hoặc linux/arm64 được chọn theo platform VM/runtime và hỗ trợ giả lập nếu có.

Windows host không có nghĩa Linux image sẽ chạy trực tiếp trên Windows kernel.

### 7.2. Windows containers

Windows container image dựa trên Windows user-space và cần tương thích với Windows host kernel/build theo quy tắc hỗ trợ của Microsoft.

Các base image thường gặp có thể là:

- Windows Server Core.
- Nano Server.
- Windows base image theo phiên bản được hỗ trợ.

Tag Windows image thường chứa thông tin phiên bản, ví dụ LTSC release. Không chọn Windows image chỉ theo CPU architecture; phải xét Windows version/build và isolation mode.

### 7.3. Process isolation và Hyper-V isolation

Windows containers có thể chạy với process isolation hoặc Hyper-V isolation:

- **Process isolation:** container chia sẻ kernel Windows của host. Vì vậy, yêu cầu tương thích giữa image và host build chặt hơn.
- **Hyper-V isolation:** mỗi container được cung cấp một kernel Windows cô lập trong utility VM. Cách này tăng ranh giới cô lập và có thể cho phép một số tổ hợp phiên bản image/host rộng hơn theo ma trận hỗ trợ.

Không phải mọi tổ hợp Windows host/image đều được hỗ trợ. Kiểm tra compatibility matrix và yêu cầu của phiên bản Windows cụ thể trước khi triển khai.

### 7.4. Docker Desktop chuyển chế độ container

Trên Windows, Docker Desktop có thể chuyển giữa Linux containers và Windows containers tùy phiên bản/cấu hình. Một image Linux không thể chạy khi daemon đang ở Windows container mode, và ngược lại.

Khi gặp lỗi platform, kiểm tra Docker Desktop đang dùng chế độ nào trước khi thay Dockerfile hoặc build lại image.

## 8. Build image đa kiến trúc

Image đa kiến trúc cho phép một tag phục vụ nhiều platform. Khi người dùng pull trên mỗi platform, registry client chọn manifest tương ứng.

Buildx là công cụ phổ biến để build và push multi-platform image.

### 8.1. Xem builder và platform hỗ trợ

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Builder có thể dùng driver khác nhau và hỗ trợ platform khác nhau. Nếu cần QEMU emulation, builder có thể cần binfmt handler được cài và đăng ký trên host phù hợp.

Không giả định builder mặc định có thể build mọi platform chỉ vì Docker CLI nhận flag --platform.

### 8.2. Build và push nhiều platform

Ví dụ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
~~~

Buildx tạo artifact cho từng platform và push index/manifest list lên registry. Với một số driver, multi-platform build cần push trực tiếp hoặc xuất theo định dạng phù hợp; không phải mọi output đều có thể load vào Docker image store local theo cùng cách.

Sau khi push, kiểm tra:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Xác nhận index có đủ platform dự kiến.

### 8.3. Build một platform cụ thể

~~~bash
docker buildx build \
  --platform linux/arm64 \
  -t registry.example.com/team/api:1.0-arm64 \
  --push .
~~~

Cách này hữu ích khi build pipeline tách riêng từng kiến trúc hoặc muốn phát hành tag riêng. Tuy nhiên, nếu mục tiêu là một tag đa kiến trúc, cần tạo index kết hợp các manifest.

### 8.4. Build và load local

Đối với một platform, có thể dùng:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t local/api:test .
~~~

--load thường xuất image cho platform đơn vào image store local. Multi-platform output có thể cần push lên registry hoặc dùng output phù hợp với builder/image store đang cấu hình.

## 9. BUILDPLATFORM và TARGETPLATFORM trong Dockerfile

Buildx cung cấp các build argument tự động như:

- BUILDPLATFORM: platform nơi build stage đang chạy.
- BUILDOS và BUILDARCH: OS/architecture của môi trường build.
- TARGETPLATFORM: platform được yêu cầu cho image đầu ra.
- TARGETOS và TARGETARCH: OS/architecture đích.
- TARGETVARIANT: variant đích nếu có.

Các biến này hữu ích khi cross-compile để build tool chạy native trên máy build nhưng tạo binary cho platform khác.

### 9.1. Ví dụ Go cross-compilation

~~~dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24 AS build

ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM alpine:3.20 AS runtime

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY --from=build --chown=10001:10001 /out/server /app/server

USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Build stage chạy trên BUILDPLATFORM để compiler không cần giả lập CPU đích. Go compiler tạo binary theo TARGETOS và TARGETARCH. Runtime stage không chỉ định platform riêng nên mặc định theo target của build.

Ví dụ giả định binary Go có thể build tĩnh với CGO_ENABLED=0 và không cần thêm CA/timezone data. Nếu ứng dụng cần CGO, native library hoặc kiến trúc variant cụ thể, cần cấu hình toolchain và dependency tương ứng. TARGETVARIANT không tự động được mọi compiler sử dụng; pipeline phải xử lý khi cần.

### 9.2. Cross-compilation và emulation khác nhau

- **Cross-compilation:** compiler chạy trên platform build nhưng tạo artifact cho platform đích.
- **Emulation:** môi trường build hoặc runtime giả lập instruction set của platform khác.
- **Native build:** compiler và runtime chạy trực tiếp trên cùng kiến trúc đích.

Cross-compilation thường nhanh và hiệu quả với ngôn ngữ hỗ trợ tốt. Tuy nhiên, native dependency, CGO, package install script hoặc test executable có thể vẫn cần chạy trên platform đích.

Emulation giúp chạy command của platform khác trong build, nhưng có thể chậm hơn và không bảo đảm mọi workload hoạt động giống native.

### 9.3. Khi nào dùng FROM --platform=$BUILDPLATFORM?

Dùng khi build stage có compiler/toolchain chạy native trên máy builder nhưng cần tạo artifact cho TARGETPLATFORM. Không đặt tất cả stage thành BUILDPLATFORM một cách máy móc; runtime stage phải có filesystem và dependency cho target.

Nếu không chỉ định platform cho FROM, BuildKit thường dùng target platform của build cho stage đó. Đọc rõ platform của từng stage để tránh vô tình copy binary sai kiến trúc.

## 10. Native dependency và cross-compilation

Không phải mọi ứng dụng đều có thể cross-compile chỉ bằng cách đặt GOARCH hoặc TARGETARCH.

Các dependency có thể gồm:

- CGO và C/C++ library.
- Python native wheels.
- Node.js native addons.
- Java JNI library.
- Rust crate dùng native system library.
- OpenSSL, libpq, libxml2 hoặc thư viện đồ họa.
- Binary được gọi qua subprocess.

### 10.1. Go với CGO

Nếu CGO_ENABLED=1, compiler C và thư viện target phải tương thích với kiến trúc, libc và ABI đích. Chạy cross-compile từ AMD64 sang ARM64 cần cross compiler và sysroot tương ứng, hoặc build trên builder ARM64 native.

Không chỉ đặt GOARCH=arm64 rồi giả định mọi dependency C được biên dịch đúng.

### 10.2. Python native wheels

Một wheel có thể phụ thuộc:

- Python ABI version.
- OS platform tag.
- CPU architecture.
- glibc/musl compatibility.
- Shared library hệ thống.

Build wheel trên linux/amd64 rồi copy sang linux/arm64 không phù hợp nếu wheel chứa binary AMD64. Dùng pip hoặc công cụ build để tạo wheel đúng platform, hoặc cài dependency trong stage chạy target platform.

### 10.3. Node.js native addons

Các package như module xử lý ảnh, database driver hoặc cryptography có thể chứa native addon. node_modules được build trên AMD64 không nên copy nguyên sang ARM64 nếu có binary native.

Có thể cài production dependency trong target stage hoặc dùng build stage có target platform phù hợp. Kiểm thử import tất cả native module trên image cuối.

### 10.4. Java và JNI

Java bytecode thường độc lập CPU, nhưng JVM và JNI library không độc lập. JRE phải có cho platform đích; native library phải đúng architecture, OS và ABI.

Một JAR có thể chạy trên cả AMD64 và ARM64 nếu không chứa native dependency hoặc đã đóng gói đúng native library cho từng platform.

### 10.5. Rust và C/C++

Cross-compilation cần target triple, linker, sysroot và thư viện native đúng. Một binary Linux x86_64-unknown-linux-gnu không tương đương aarch64-unknown-linux-musl. Kiểm tra target triple và runtime libc.

## 11. QEMU và binfmt_misc

QEMU user-mode emulation có thể giúp chạy executable của kiến trúc khác trong Linux build environment. Buildx thường phối hợp với binfmt_misc để kernel chuyển executable target tới emulator đã đăng ký.

### 11.1. Khi nào cần emulation?

Emulation hữu ích khi:

- Build script cần chạy binary target trong build stage.
- Package manager hoặc test command cần chạy trên platform đích.
- Không có builder native cho kiến trúc đích.
- Cần kiểm tra nhanh một số hành vi trước khi có máy native.

### 11.2. Giới hạn của emulation

- Build có thể chậm đáng kể.
- Một số syscall hoặc workload đặc thù có thể không hoạt động đúng.
- Test hiệu năng không đại diện native.
- Một số compiler/JIT hoặc package build có thể gặp lỗi.
- Emulation không thay thế kiểm thử trên hardware thực.

Nếu build cần nhiều native operation hoặc có native extension phức tạp, builder native thường đáng tin cậy hơn.

### 11.3. Không nhầm emulation với image đa kiến trúc

QEMU cho phép một host chạy executable khác kiến trúc thông qua giả lập. Image index đa kiến trúc cho phép registry phân phối đúng manifest. Hai khái niệm bổ trợ nhau nhưng khác vai trò:

- Manifest index giải quyết chọn artifact phù hợp.
- QEMU giải quyết thực thi một số binary không cùng kiến trúc với CPU host.
- Cross-compilation tạo binary cho kiến trúc đích mà không cần chạy binary đó trên host build.

## 12. Windows version compatibility

Windows container có thêm ràng buộc về phiên bản hệ điều hành. Image Windows không chỉ cần windows/amd64; nó còn có thể yêu cầu một Windows build cụ thể.

Trước khi chọn base image:

- Xác định Windows Server host version/build.
- Kiểm tra tag Windows base image.
- Xác định process isolation hay Hyper-V isolation.
- Kiểm tra ma trận compatibility chính thức cho tổ hợp image/host.
- Xác nhận runtime và orchestrator hỗ trợ cấu hình đó.

### 12.1. Windows base image

Một số base image có footprint và tập API khác nhau. Nano Server nhỏ hơn nhưng không chứa mọi API hoặc công cụ có trong Server Core. Ứng dụng phụ thuộc Windows API cũ có thể cần base image đầy đủ hơn.

Không chọn Nano Server chỉ vì kích thước nhỏ nếu ứng dụng hoặc installer cần API không có trong image đó.

### 12.2. Process isolation

Với process isolation, container chia sẻ kernel host. Vì vậy, Windows image version phải thuộc tổ hợp được hỗ trợ với host. Nếu mismatch, container có thể không start hoặc gặp lỗi tương thích.

### 12.3. Hyper-V isolation

Hyper-V isolation chạy container trong một utility VM với kernel riêng. Nó có thể giảm một số ràng buộc version giữa image và host theo ma trận hỗ trợ, nhưng yêu cầu hypervisor và cấu hình tương ứng. Nó cũng có overhead và đặc điểm vận hành riêng.

## 13. Docker Desktop, Apple Silicon và môi trường phát triển đa nền tảng

Developer laptop có thể dùng kiến trúc khác với production server. Ví dụ Apple Silicon dùng ARM64, trong khi production fleet vẫn có AMD64.

Khi Docker Desktop chạy Linux containers trên Apple Silicon:

- Linux container dùng kernel của Linux VM.
- Image linux/arm64 thường được chọn tự nhiên.
- Image chỉ có linux/amd64 có thể chạy qua emulation nếu cấu hình hỗ trợ.
- Native module cần được build cho platform mà container chạy.
- Buildx có thể tạo cả linux/amd64 và linux/arm64 để phát hành chung.

### 13.1. Tránh vô tình build image chỉ cho máy developer

Nếu build và push image trên ARM64 mà không chỉ định platform hoặc không tạo multi-platform index, image có thể chỉ chứa ARM64. Production AMD64 sau đó không pull được manifest phù hợp.

Ngược lại, nếu luôn ép linux/amd64 trên laptop ARM64, local test có thể chạy bằng emulation và không phát hiện khác biệt về native dependency trên ARM64.

### 13.2. Build multi-platform trong CI

Một pipeline có thể build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.5.0 \
  --push .
~~~

Sau đó test trên runner native AMD64 và ARM64 nếu có. Nếu chỉ test một platform, ghi rõ giới hạn và không tuyên bố đã xác minh platform còn lại.

### 13.3. Docker Desktop resource settings

Docker Desktop cấp CPU và memory cho Linux VM. Một container có thể chạy trên kiến trúc phù hợp nhưng vẫn thiếu tài nguyên vì giới hạn VM. Khi chẩn đoán chậm hoặc OOM, phân biệt resource limit của container với giới hạn tổng của Linux VM và host.

## 14. Xác minh image đa kiến trúc sau khi phát hành

Build thành công không đủ chứng minh tag có đủ platform hoặc artifact đúng.

### 14.1. Kiểm tra index

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Xác nhận platform mong muốn có trong danh sách. Ghi digest của index và manifest tương ứng nếu cần truy xuất từng platform.

### 14.2. Pull trên platform cụ thể

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/api:1.0
docker pull --platform linux/arm64 registry.example.com/team/api:1.0
~~~

Nếu môi trường có thể pull cả hai, kiểm tra metadata và chạy smoke test. Pull thành công chỉ chứng minh registry có thể phân phối manifest/layers; chưa chứng minh ứng dụng chạy được.

### 14.3. Kiểm tra image local

~~~bash
docker image inspect registry.example.com/team/api:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}} ID={{.Id}}'
~~~

Sau mỗi pull với platform cụ thể, kiểm tra image local được chọn. Nếu cần so sánh hai platform cùng lúc, dùng tag thử nghiệm riêng hoặc lưu digest/metadata trước khi thay image local.

### 14.4. Chạy smoke test

~~~bash
docker run --rm --platform linux/arm64 \
  registry.example.com/team/api:1.0 \
  --version
~~~

Command này chỉ là ví dụ; thay bằng health/smoke command phù hợp với ứng dụng. Với service, cần kiểm tra startup, endpoint, dependency và shutdown.

Không chạy một command tùy ý nếu ứng dụng không hỗ trợ --version. Xác định command test trong Dockerfile hoặc pipeline.

## 15. Thiết kế pipeline cho nhiều OS và CPU architecture

Một pipeline đáng tin cậy phải ghi rõ platform đầu ra, build method và môi trường test.

### 15.1. Ma trận build và test

Ví dụ ma trận Linux:

| Stage | linux/amd64 | linux/arm64 |
|---|---|---|
| Build | Build artifact AMD64 | Build artifact ARM64 |
| Dependency | Kiểm tra native library | Kiểm tra native library |
| Unit test | Chạy trên runner phù hợp | Chạy trên runner phù hợp |
| Image test | Pull/run manifest AMD64 | Pull/run manifest ARM64 |
| Security scan | Quét image manifest | Quét image manifest |
| Release | Push index chung | Push index chung |

Với Windows, cần thêm ma trận Windows host/build version và isolation mode. Không gộp Windows image vào cùng giả định test Linux.

### 15.2. Builder native và cross builder

Có thể dùng:

- Runner AMD64 native.
- Runner ARM64 native.
- Buildx builder với QEMU.
- Cross-compiler toolchain.
- Remote builder chuyên dụng.

Chọn phương pháp theo workload. Cross-compile phù hợp với source có toolchain hỗ trợ; QEMU phù hợp cho một số bước build/test; native runner thường phù hợp nhất cho kiểm thử cuối cùng và workload có native dependency phức tạp.

### 15.3. Ghi nhận provenance

Mỗi image release nên lưu:

- Source revision.
- Build workflow/version.
- Base image digest.
- Target platform list.
- Toolchain version.
- Dependency lockfile.
- Image index digest.
- Manifest digest theo platform.
- SBOM và build provenance nếu quy trình hỗ trợ.
- Test result trên từng platform.

Điều này giúp truy nguyên khi một platform gặp lỗi trong khi platform khác vẫn hoạt động.

### 15.4. Không tái sử dụng artifact sai kiến trúc

Không build một lần trên AMD64 rồi copy binary đó vào tất cả platform stage. Với artifact có machine code, mỗi target cần binary phù hợp. Các file thuần dữ liệu như config, HTML, Java bytecode hoặc source có thể dùng chung trong nhiều trường hợp, nhưng vẫn cần xem dependency/runtime.

## 16. Kiểm tra dependency của binary và image

Khi image không chạy trên platform đích, kiểm tra từng lớp.

### 16.1. Kiểm tra metadata image

~~~bash
docker image inspect example/api:1.0
docker buildx imagetools inspect example/api:1.0
~~~

Xác định OS, architecture, variant và manifest tương ứng.

### 16.2. Kiểm tra ELF architecture và loader

Trong debug/build environment:

~~~bash
file /app/server
readelf -h /app/server
readelf -l /app/server
~~~

Đối chiếu machine type và interpreter path. Nếu là binary động, kiểm tra dependency bằng công cụ phù hợp trong môi trường tương thích.

### 16.3. Kiểm tra shared library

~~~bash
ldd /app/server
~~~

Chỉ dùng ldd với binary đáng tin cậy. Nếu library hiển thị not found, kiểm tra package runtime và search path. Với musl, glibc hoặc binary không tin cậy, dùng công cụ phân tích tương thích thay vì giả định ldd hoạt động giống nhau trên mọi distro.

### 16.4. Kiểm tra native module

Với Node.js, Python hoặc Java JNI, kiểm tra file native extension và platform tag. Không chỉ kiểm tra package manifest; package có thể tải binary động hoặc build module khi cài.

### 16.5. Kiểm tra kiến trúc của tiến trình thực tế

Trong Linux container có shell và tiện ích phù hợp:

~~~bash
uname -m
getconf LONG_BIT
~~~

uname -m cho biết kiến trúc kernel environment nhìn thấy; nó không luôn chứng minh binary ứng dụng được build cho cùng architecture nếu đang dùng emulation. Kiểm tra trực tiếp file executable vẫn cần thiết.

## 17. Lỗi thường gặp và cách xử lý

**no matching manifest for requested platform.** Registry không có manifest phù hợp hoặc tag chỉ phát hành một platform. Kiểm tra index, build/push platform còn thiếu hoặc chọn tag hỗ trợ đúng nền tảng.

**exec format error.** Binary sai architecture, executable format hoặc script có interpreter không hợp lệ. Kiểm tra file, ELF header, shebang và line ending.

**Binary chạy trên Debian nhưng lỗi trên Alpine.** Có thể khác libc hoặc shared library. Build trên môi trường tương thích hoặc chọn runtime base phù hợp.

**GLIBC version not found.** Binary yêu cầu symbol glibc mới hơn runtime. Dùng base image có glibc tương thích hoặc build với baseline phù hợp.

**Image chạy trên ARM64 nhưng không chạy AMD64.** Có thể tag/index chỉ có ARM64 hoặc artifact AMD64 bị build/copy sai. Kiểm tra manifest và binary của từng platform.

**Image chạy trên laptop nhưng lỗi trên server.** Có thể khác architecture, OS, kernel, runtime, CPU feature, environment hoặc mount. Thu thập platform và digest ở cả hai môi trường.

**Native module không nạp được.** Kiểm tra ABI, libc, runtime version và architecture của module.

**Buildx build chậm trên platform khác.** Có thể đang dùng QEMU emulation. Cân nhắc cross-compilation hoặc native builder.

**Windows container không start.** Kiểm tra Docker Desktop mode, Windows host build, image tag và process/Hyper-V isolation compatibility.

**Image đúng OS/architecture nhưng thiếu system call.** Kernel host có thể quá cũ hoặc policy chặn system call. Kiểm tra kernel, seccomp và feature support.

**Image đa kiến trúc chỉ test trên một máy.** Chưa chứng minh các manifest khác hoạt động. Test trên runner native hoặc môi trường tương ứng từng platform.

## 18. Quy trình chọn và phát hành image theo platform

Thực hiện theo trình tự:

1. Liệt kê các môi trường đích: OS, CPU architecture, variant và runtime.
2. Xác định daemon/platform thực tế, bao gồm remote builder hoặc Linux VM.
3. Chọn base image có distro, libc và runtime tương thích.
4. Phân loại dependency thuần dữ liệu và dependency chứa native code.
5. Xác định target platform cho từng artifact.
6. Chọn native build, cross-compilation hoặc emulation theo dependency.
7. Build image cho từng platform bằng Buildx.
8. Tạo multi-platform index hoặc tag riêng theo chính sách phát hành.
9. Kiểm tra index và manifest digest.
10. Kiểm tra binary architecture, loader và shared library.
11. Pull và chạy smoke/integration test trên từng platform.
12. Kiểm tra resource, network, volume, health và shutdown.
13. Quét bảo mật và tạo SBOM cho artifact phát hành.
14. Lưu source revision, base digest, toolchain, platform và kết quả test.
15. Theo dõi lỗi theo platform sau rollout.

Không coi việc Buildx push thành công là xác nhận cuối. Mỗi platform cần ít nhất một phép kiểm tra thực thi phù hợp.

## 19. Bài thực hành: build multi-platform image bằng Buildx

Bài thực hành dùng ứng dụng Go đơn giản để tạo image linux/amd64 và linux/arm64. Cần Docker Buildx, registry thử nghiệm và quyền push. Nếu không có registry, có thể build từng platform và load local tùy builder.

### 19.1. Tạo Dockerfile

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

FROM gcr.io/distroless/static-debian12:nonroot

COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Ví dụ giả định ứng dụng Go có thể build tĩnh, không dùng CGO và không cần file runtime khác. Nếu cần CA certificates, timezone hoặc data file, chọn distroless base phù hợp hoặc copy đúng file vào runtime stage.

### 19.2. Kiểm tra builder

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Đảm bảo builder hỗ trợ các platform mục tiêu. Nếu cần emulation, kiểm tra binfmt/QEMU theo hướng dẫn của môi trường build.

### 19.3. Build và push hai platform

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/lab/platform-demo:1.0 \
  --push .
~~~

### 19.4. Kiểm tra manifest index

~~~bash
docker buildx imagetools inspect registry.example.com/lab/platform-demo:1.0
~~~

Xác nhận có cả linux/amd64 và linux/arm64. Ghi lại digest index và manifest platform nếu cần.

### 19.5. Pull và kiểm tra riêng từng platform

~~~bash
docker pull --platform linux/amd64 registry.example.com/lab/platform-demo:1.0
docker image inspect registry.example.com/lab/platform-demo:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}}'

docker pull --platform linux/arm64 registry.example.com/lab/platform-demo:1.0
docker image inspect registry.example.com/lab/platform-demo:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}}'
~~~

Local tag có thể được thay bằng image vừa pull gần nhất. Nếu cần giữ cả hai đồng thời, dùng tag thử nghiệm riêng hoặc lưu digest/metadata riêng cho từng platform.

### 19.6. Chạy smoke test

~~~bash
docker run --rm --platform linux/amd64 \
  registry.example.com/lab/platform-demo:1.0

docker run --rm --platform linux/arm64 \
  registry.example.com/lab/platform-demo:1.0
~~~

Command thực tế phải phù hợp ứng dụng. Nếu builder đang dùng emulation, kết quả smoke test có thể xác nhận khả năng khởi chạy cơ bản nhưng không thay thế test trên hardware native.

### 19.7. Ghi kết quả

~~~text
Image: registry.example.com/lab/platform-demo:1.0
Index digest: sha256:<index-digest>

linux/amd64:
- Manifest digest:
- Build method:
- Test host:
- Smoke test:
- Native dependency:

linux/arm64:
- Manifest digest:
- Build method:
- Test host:
- Smoke test:
- Native dependency:
~~~

Không điền placeholder thành digest giả. Lấy dữ liệu từ registry và pipeline.

## 20. Checklist tương thích image theo OS và CPU

- [ ] Đã xác định OS và architecture của từng môi trường đích.
- [ ] Đã phân biệt host vật lý, Docker daemon, remote builder và Linux VM.
- [ ] Đã kiểm tra image index và manifest platform.
- [ ] Đã lưu tag, index digest và manifest digest phù hợp.
- [ ] Đã kiểm tra platform metadata của image local.
- [ ] Đã xác minh binary architecture thực tế.
- [ ] Đã kiểm tra libc, ABI, dynamic loader và shared library.
- [ ] Đã kiểm tra native module và runtime ABI.
- [ ] Đã xác định yêu cầu kernel/system call.
- [ ] Đã chọn base image phù hợp distro và OS version.
- [ ] Đã cân nhắc glibc/musl khi dùng Alpine.
- [ ] Đã phân biệt Linux container với Windows container.
- [ ] Đã kiểm tra Windows build và isolation mode nếu dùng Windows containers.
- [ ] Đã chọn native build, cross-compilation hoặc emulation có chủ đích.
- [ ] Đã kiểm tra builder hỗ trợ target platform.
- [ ] Đã build và publish đủ platform yêu cầu.
- [ ] Đã test từng platform bằng runner/môi trường phù hợp.
- [ ] Đã kiểm tra startup, health, network, storage và shutdown.
- [ ] Đã lưu source revision, base digest, toolchain và test evidence.
- [ ] Đã tạo SBOM và quét image theo quy trình.
- [ ] Đã có quy trình rebuild khi base image hoặc runtime được cập nhật.

## 21. Kết luận

Image container phụ thuộc vào OS và kiến trúc CPU vì executable, runtime, dynamic loader và native library phải phù hợp với môi trường thực thi. Platform metadata giúp registry chọn manifest đúng, nhưng không chứng minh binary và dependency bên trong image thực sự tương thích. Cần kiểm tra thêm distro, libc, ABI, kernel feature, native module và phiên bản runtime.

Với nhiều môi trường đích, Buildx và multi-platform manifest giúp phân phối một tag cho nhiều kiến trúc. Cross-compilation, native builder và QEMU emulation là các phương pháp build khác nhau, mỗi phương pháp có giới hạn riêng. Quy trình phát hành nên xác định target platform, lưu digest, kiểm tra binary và chạy test trên từng nền tảng. Khi hiểu rõ ranh giới giữa image user-space, CPU architecture và kernel host, nhóm có thể tránh lỗi platform mismatch và tạo image chạy nhất quán trên máy phát triển, CI và production.
