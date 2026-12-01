# Tính tương thích giữa kiến trúc CPU và hệ điều hành

## Native build, cross-compilation và emulation bằng QEMU

Một image container có thể chạy trên nhiều máy nếu image chứa đúng binary, runtime và thư viện cho nền tảng đích. Tuy nhiên, container không làm cho binary của kiến trúc này tự chạy được trên kiến trúc CPU khác. Image dành cho Linux/amd64 thường chứa executable x86-64; máy Linux/arm64 cần executable ARM64 hoặc một lớp tương thích thích hợp. Khi xây image đa nền tảng, đội phát triển thường chọn một trong ba cách: build trực tiếp trên máy có kiến trúc đích (native build), biên dịch chéo từ máy build sang kiến trúc đích (cross-compilation), hoặc dùng QEMU để giả lập kiến trúc đích khi chạy các lệnh build.

Ba cách có thể kết hợp trong cùng một Dockerfile. Ví dụ, compiler chạy native trên máy build để tạo binary ARM64 bằng cross-compilation; sau đó một stage kiểm thử có thể chạy binary ARM64 qua QEMU; image cuối cùng chứa binary và runtime đúng kiến trúc. Chọn đúng phương pháp giúp giảm thời gian build, tránh lỗi phụ thuộc ABI và bảo đảm image được phát hành có thể chạy trên host đích.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Tương thích nền tảng là phần quan trọng của quá trình đóng gói: image phải phù hợp với hệ điều hành, kiến trúc CPU, ABI, thư viện native và runtime có trên máy triển khai.

### 1. Nền tảng của một image container

Một image không chỉ là mã nguồn ứng dụng. Nó chứa filesystem và metadata để runtime tạo container, trong đó có executable, thư viện, cấu hình và command khởi chạy. Để binary chạy được, ít nhất các yếu tố sau phải tương thích:

- **Operating system:** Linux, Windows hoặc môi trường hệ điều hành tương ứng.
- **CPU architecture:** amd64/x86-64, arm64, arm/v7, 386 và các kiến trúc khác.
- **CPU variant/features:** tập lệnh hoặc biến thể CPU mà binary yêu cầu.
- **ABI và libc:** ví dụ glibc hoặc musl, phiên bản thư viện và calling convention.
- **Runtime:** JVM, Node.js, Python, .NET hoặc runtime native cần có trên image.
- **Native dependencies:** thư viện JNI, OpenSSL, database driver native, plugin hoặc binary phụ trợ.

Container chia sẻ kernel của host trong trường hợp container Linux thông thường. Image Linux/arm64 không mang theo một kernel ARM64 riêng để chạy trên host Linux/amd64. Nó cần CPU tương thích, hoặc một lớp emulation như QEMU user-mode để chạy chương trình khác kiến trúc. Tương tự, image Windows container cần host và chế độ tương thích Windows phù hợp; không thể suy ra khả năng chạy chỉ từ tên kiến trúc CPU.

### 2. Đọc tên platform

Docker và BuildKit biểu diễn platform theo dạng:

~~~text
os/architecture[/variant]
~~~

Ví dụ:

| Platform | Ý nghĩa |
|---|---|
| linux/amd64 | Linux trên CPU x86-64 |
| linux/arm64 | Linux trên CPU ARM 64-bit |
| linux/arm/v7 | Linux trên ARM 32-bit variant v7 |
| linux/386 | Linux trên x86 32-bit |
| windows/amd64 | Windows container trên kiến trúc x86-64 |

Phần architecture và variant có ý nghĩa riêng. Không nên rút gọn linux/arm/v7 thành linux/arm64; đây là hai kiến trúc/ABI khác nhau. Với ARM, variant có thể ảnh hưởng tập lệnh mà binary được phép sử dụng.

Platform của image cũng không mô tả đầy đủ mọi yêu cầu CPU. Một binary amd64 có thể được build để yêu cầu tập lệnh AVX2 hoặc một tập lệnh mới hơn; máy amd64 cũ không có tập lệnh đó vẫn có thể không chạy được. Khi phát hành cho nhiều thế hệ CPU, cần chọn baseline phù hợp hoặc tạo các biến thể artifact có kiểm soát.

### 3. Phân biệt build platform và target platform

Trong một quy trình build đa nền tảng, có hai khái niệm:

- **Build platform:** hệ điều hành và kiến trúc của máy thực thi compiler/build tool.
- **Target platform:** hệ điều hành và kiến trúc mà artifact cuối cùng phải chạy.

Ví dụ, runner CI là Linux/amd64 nhưng cần phát hành image Linux/arm64:

~~~text
Build platform:  linux/amd64
Target platform: linux/arm64
Compiler chạy:   amd64
Binary đầu ra:   arm64
~~~

Native build thường có build platform trùng target platform. Cross-compilation cho phép hai platform khác nhau. Emulation cho phép runner chạy một số chương trình target-architecture dù CPU vật lý thuộc kiến trúc khác.

Đừng nhầm platform của Docker daemon, platform của builder và platform của image. Chúng có thể khác nhau. Dùng Buildx để xem builder và chỉ định target rõ ràng khi build.

### 4. Native build

Native build nghĩa là compiler và các công cụ build chạy trên máy có kiến trúc phù hợp với artifact đích. Ví dụ, runner ARM64 build binary ARM64 trên CPU ARM64. Công cụ không cần giả lập instruction set của kiến trúc khác.

Ưu điểm:

- Hiệu năng build và test thường tốt nhất.
- Có thể chạy trực tiếp binary vừa build để test hành vi trên CPU đích.
- Giảm một số khác biệt do QEMU hoặc cross toolchain.
- Dễ dùng các dependency native chỉ có sẵn cho kiến trúc của runner.
- Phù hợp với kiểm thử hiệu năng, instruction-specific và package có native extension.

Hạn chế:

- Cần runner hoặc builder cho từng kiến trúc đích.
- Quản lý nhiều loại máy có thể làm tăng chi phí và độ phức tạp.
- Nếu số kiến trúc lớn, việc duy trì fleet builder riêng có thể tốn kém.

Ví dụ build native trên runner ARM64:

~~~bash
docker buildx build --platform linux/arm64 -t registry.example.com/team/app:arm64 --load .
~~~

Lệnh giả định Buildx builder và Docker image store trên máy hỗ trợ load image cho platform được chọn. Nếu build trực tiếp trên máy ARM64 và dùng builder phù hợp, các lệnh RUN trong Dockerfile sẽ thực thi native.

### 5. Cross-compilation

Cross-compilation là biên dịch trên build platform nhưng tạo binary dành cho target platform khác. Compiler chạy trên máy build, song target triple, sysroot, header, thư viện và linker được cấu hình cho kiến trúc/hệ điều hành đích.

Ví dụ đơn giản với Go:

~~~bash
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -o app-linux-arm64 .
~~~

Lệnh chạy trên máy amd64 nhưng tạo binary Linux/ARM64 nếu project và dependency hỗ trợ target đó. Compiler Go có hỗ trợ cross-compilation cho nhiều target. Khi bật CGO, cần thêm C cross-compiler, sysroot và thư viện native tương ứng; chỉ đặt GOARCH là chưa đủ.

Ưu điểm:

- Compiler không cần chạy dưới emulation của CPU đích.
- Có thể build nhiều target từ một runner.
- Thời gian build thường ổn định hơn so với chạy toàn bộ toolchain qua QEMU.
- Phù hợp với ngôn ngữ/toolchain có hỗ trợ target rõ ràng.

Hạn chế:

- Phải quản lý compiler, linker, sysroot và dependency cho target.
- Build script có thể cố chạy binary vừa biên dịch; binary target không chạy trực tiếp trên build host nếu không có emulation.
- C/C++ và package có native dependency thường phức tạp hơn Go thuần.
- Kiểm thử compile thành công không chứng minh binary chạy đúng trên phần cứng đích.

Cross-compilation giải quyết bước tạo binary; nó không tự giải quyết mọi bước test, generate code hoặc package script cần thực thi chương trình target.

### 6. Cross-compilation với Docker BuildKit

BuildKit cung cấp các build argument tự động để phân biệt build và target platform:

| Argument | Ý nghĩa |
|---|---|
| BUILDPLATFORM | Platform của builder |
| BUILDOS | Hệ điều hành của builder |
| BUILDARCH | Kiến trúc của builder |
| BUILDVARIANT | Variant của builder nếu có |
| TARGETPLATFORM | Platform đích của image |
| TARGETOS | Hệ điều hành đích |
| TARGETARCH | Kiến trúc đích |
| TARGETVARIANT | Variant đích nếu có |

Các automatic platform ARG có thể được dùng trong FROM. Muốn dùng chúng trong RUN của một stage, khai báo ARG tương ứng sau FROM trong stage đó.

Mẫu Dockerfile Go cross-compile:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -o /out/app .

FROM --platform=$TARGETPLATFORM alpine:3.20
RUN adduser -D -u 10001 app
COPY --from=build /out/app /usr/local/bin/app
USER 10001
ENTRYPOINT ["/usr/local/bin/app"]
~~~

Ở stage build, compiler image chạy trên BUILDPLATFORM nên không cần QEMU chỉ để chạy Go compiler. Các ARG TARGETOS và TARGETARCH được BuildKit cung cấp cho target đang build; lệnh go build tạo binary đúng target. Stage cuối dùng target platform để nhận runtime filesystem phù hợp.

Ví dụ trên dùng CGO_ENABLED=0 để tránh phụ thuộc C compiler và libc native. Nếu ứng dụng cần CGO, cần chọn toolchain cross-compile và thư viện target tương ứng, hoặc dùng native builder/emulation để thực hiện bước cần chạy target binary.

### 7. Cross-compilation với C và C++

Cross-compilation C/C++ cần nhiều thành phần hơn việc đổi cờ kiến trúc:

- Cross compiler, ví dụ compiler target aarch64.
- Binutils/linker phù hợp.
- Sysroot chứa header và thư viện cho target.
- Target libc và ABI đúng với image runtime.
- Package config trỏ tới thư viện target, không vô tình lấy thư viện build host.
- Cờ CPU và instruction baseline tương thích với máy đích.

Ví dụ minh họa với toolchain GNU cho ARM64:

~~~bash
aarch64-linux-gnu-gcc --sysroot=/opt/sysroots/arm64 -O2 -o app main.c
~~~

Tên compiler và sysroot là ví dụ; package/toolchain cụ thể tùy distro và target. Nếu dùng CMake, thường cần toolchain file khai báo system name, processor, compiler, sysroot và search path. Nếu dùng Autoconf, tham số --build và --host giúp phân biệt máy build với máy chạy chương trình.

Một lỗi thường gặp là configure script compile một test program rồi cố chạy test program đó. Khi target khác build, chương trình test không chạy được nếu không có QEMU hoặc một cơ chế kiểm tra thay thế. Dùng cache variable, cross-compiling emulator hoặc cấu hình toolchain phù hợp thay vì giả định mọi configure test đều chạy được.

### 8. Emulation là gì?

Emulation mô phỏng hành vi của một kiến trúc hoặc thiết bị khác để chương trình được biên dịch cho target có thể thực thi trong môi trường host. Trong build image đa nền tảng, cách phổ biến là QEMU user-mode kết hợp với Linux binfmt_misc.

Ví dụ, runner Linux/amd64 có thể chạy executable Linux/arm64 qua QEMU user-mode nếu binary QEMU phù hợp đã được đăng ký và runtime/build environment cho phép. Compiler hoặc package script target có thể chạy trong stage ARM64 dù CPU vật lý của runner là amd64.

Emulation hữu ích khi:

- Build script cần thực thi binary target vừa biên dịch.
- Package manager trong stage target cần chạy post-install script cho kiến trúc target.
- Toolchain không có chế độ cross-compile đầy đủ.
- Muốn test smoke cơ bản cho target khi chưa có runner native.

Nhược điểm:

- Thường chậm hơn native execution, nhất là workload CPU-intensive.
- Một số system call, kernel feature hoặc hành vi phần cứng có thể khác môi trường thật.
- Debug và profiling có thể khó hơn.
- Không thay thế kiểm thử native cho hiệu năng, concurrency, driver hoặc hành vi phụ thuộc CPU.

### 9. QEMU user-mode và QEMU system-mode

QEMU có các chế độ sử dụng khác nhau:

| Chế độ | Mô tả | Trường hợp sử dụng |
|---|---|---|
| User-mode emulation | Chạy executable user-space của kiến trúc khác, chuyển đổi instruction và xử lý tương tác system call với kernel host | Chạy lệnh/build tool target trong container build |
| System-mode emulation | Mô phỏng một máy tính/board, CPU và thiết bị để khởi động guest operating system | Boot một hệ điều hành guest hoặc kiểm thử hệ thống gần như máy riêng |

Build container đa nền tảng thường sử dụng QEMU user-mode. Nó không boot một kernel ARM64 đầy đủ bên trong mỗi container. Container vẫn dựa vào kernel host; QEMU hỗ trợ thực thi binary user-space khác kiến trúc.

QEMU system-mode là một cách mô phỏng máy hoàn chỉnh và có thể chạy guest kernel, nhưng thường không phải cách mặc định để build một image container đa kiến trúc.

### 10. QEMU kết hợp với binfmt_misc

Trên Linux, binfmt_misc cho phép kernel chuyển việc thực thi một định dạng binary tới interpreter được đăng ký. Khi QEMU user-mode được đăng ký cho một kiến trúc, kernel có thể gọi QEMU khi gặp ELF binary của kiến trúc đó.

Luồng khái quát:

~~~text
Docker BuildKit chạy lệnh trong stage target
                 |
                 v
       Kernel nhận executable ELF
                 |
                 v
      binfmt_misc nhận diện kiến trúc
                 |
                 v
          QEMU user-mode
                 |
                 v
     Thực thi binary target trên host CPU
~~~

Việc đăng ký interpreter thường cần quyền quản trị trên Linux host và cấu hình kernel hỗ trợ binfmt_misc. Nhiều môi trường Docker Desktop hoặc CI runner đã tích hợp cơ chế tương thích, nhưng không nên giả định mọi máy đều có sẵn.

Có thể kiểm tra builder và platform hỗ trợ:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Output của inspect builder giúp xem driver và platform được báo hỗ trợ. Danh sách platform không thay thế một bài kiểm thử build/run thực tế; nó cũng không bảo đảm mọi binary hoặc system call của target đều hoạt động.

Nếu cần cài handler QEMU, dùng quy trình được quản trị viên nền tảng phê duyệt và image/tool đáng tin cậy. Một số hướng dẫn sử dụng container đăng ký binfmt với quyền privileged trên host; thao tác này thay đổi cấu hình thực thi ở cấp máy và không nên chạy tùy tiện trên runner dùng chung hoặc production.

### 11. Build đa nền tảng bằng Docker Buildx

Buildx cho phép build một image cho nhiều target platform:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/service:1.0 \
  --push .
~~~

BuildKit tạo artifact cho từng platform và publish manifest list/index tham chiếu tới các image manifest tương ứng. Khi client pull image theo tag trên host, registry/client chọn manifest phù hợp với platform host.

Với một repository/tag đa nền tảng, người dùng thường pull cùng một tag nhưng nhận image manifest khác nhau tùy kiến trúc. Đây là cách phát hành image đa kiến trúc phổ biến.

Lệnh trên dùng --push vì registry có thể lưu manifest list đa nền tảng. Khả năng --load cho nhiều platform phụ thuộc image store và phiên bản Docker; image store cổ điển thường chỉ load được một platform cho một lần xuất. Kiểm tra khả năng builder/local image store trước khi chọn output.

### 12. Chọn native, cross-compile hay QEMU

| Tiêu chí | Native build | Cross-compilation | QEMU emulation |
|---|---|---|---|
| Compiler chạy trên | CPU/build platform trùng target | Build platform khác target | Thường chạy lệnh target dưới emulation |
| Hiệu năng | Thường cao nhất | Thường cao | Thường thấp hơn native |
| Toolchain | Toolchain native của target | Cần cross toolchain/sysroot phù hợp | Có thể dùng toolchain target như khi chạy native |
| Chạy test target | Trực tiếp | Cần native runner hoặc emulation | Có thể chạy test user-space cơ bản |
| Phụ thuộc phần cứng đích | Có | Ít hơn ở bước compile | Không cần CPU target nhưng có giới hạn emulation |
| Phù hợp | Release/test chính xác, native dependency | Ngôn ngữ hỗ trợ cross-compile tốt | Build step cần thực thi binary target, fallback cho runner khác kiến trúc |

Không có lựa chọn duy nhất cho mọi project. Có thể dùng cross-compilation cho compile để tiết kiệm thời gian, QEMU cho smoke test, sau đó native runner cho integration/performance test.

### 13. Multi-stage build: giữ compiler ở build stage

Docker multi-stage build giúp tách toolchain khỏi runtime image. Với đa nền tảng, stage build có thể chạy trên BUILDPLATFORM còn stage runtime hướng tới TARGETPLATFORM.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.23 AS build
WORKDIR /src
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/service .

FROM alpine:3.20
RUN adduser -D -u 10001 service
COPY --from=build /out/service /usr/local/bin/service
USER 10001
ENTRYPOINT ["/usr/local/bin/service"]
~~~

Build stage chứa Go toolchain và dependency build. Runtime stage chỉ chứa binary cùng các thành phần cần để chạy. Khi Buildx build nhiều platform, target args thay đổi theo từng lần build target.

Lưu ý:

- Runtime base image phải hỗ trợ target platform.
- Nếu binary liên kết động, runtime phải có ABI/libc và thư viện tương thích.
- Alpine dùng musl; binary build với glibc có thể không chạy nếu không có compatibility layer phù hợp.
- User, certificate, timezone data và file runtime cần thiết phải được thêm vào stage cuối.
- Không copy nhầm binary build cho host platform vào image target.

### 14. Ví dụ cross-compile Go cho amd64 và arm64

Có thể build hai platform trong một lệnh:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/go-api:1.0 \
  --push .
~~~

Với Dockerfile dùng TARGETOS/TARGETARCH như ví dụ trước, BuildKit gọi build stage trên BUILDPLATFORM và truyền target args cho từng platform. Go compiler tạo binary riêng cho mỗi target; không cần chạy compiler dưới QEMU.

Nếu ứng dụng dùng CGO, cần cung cấp C compiler và thư viện cho mỗi target. Ví dụ đặt CGO_ENABLED=1 nhưng chỉ có gcc của host amd64 có thể tạo binary sai target hoặc lỗi link. Khi đó chọn một trong các hướng:

- Cài cross compiler và sysroot tương ứng.
- Dùng native builder cho từng target.
- Dùng stage target dưới QEMU để chạy toolchain native của target, chấp nhận chi phí hiệu năng.

### 15. Kiểm tra kiến trúc của binary và image

Không chỉ dựa vào tag. Có thể kiểm tra metadata image:

~~~bash
docker buildx imagetools inspect registry.example.com/team/service:1.0
~~~

Lệnh hiển thị manifest/index và platform của các manifest con nếu registry lưu multi-platform image.

Với binary Linux, có thể dùng file hoặc readelf trên môi trường có công cụ:

~~~bash
file ./service
readelf -h ./service
~~~

Thông tin ELF header cho biết class và machine architecture. Đối với binary động, kiểm tra interpreter/loader và shared library dependencies bằng công cụ phù hợp, ví dụ readelf -l hoặc ldd trong môi trường tương thích. Không chạy ldd lên binary không tin cậy trên máy nhạy cảm nếu không hiểu cách implementation hoạt động; dùng công cụ phân tích tĩnh khi cần.

Đọc platform mà Docker daemon nhận diện:

~~~bash
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker info --format '{{.OSType}}'
~~~

Kết quả daemon chỉ mô tả môi trường server/host mà Docker Engine đang dùng. Trên Docker Desktop, host container Linux có thể chạy trong VM; platform của Windows/macOS desktop không nhất thiết là platform của Linux daemon.

### 16. Phát hiện image hoặc binary sai kiến trúc

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| exec format error | Binary sai kiến trúc, script thiếu shebang hoặc executable format không hợp lệ | Kiểm tra ELF header, file type và shebang |
| no such file or directory dù binary tồn tại | Dynamic loader hoặc interpreter không có trong image | Kiểm tra ELF interpreter và libc |
| Illegal instruction | Binary dùng CPU instruction không được host hỗ trợ | Kiểm tra CPU baseline và compiler flags |
| Entrypoint báo exec format error | Entrypoint target không tương thích hoặc script sai định dạng | Kiểm tra image platform, binary và line ending |
| QEMU chạy rất chậm | Emulation có overhead, nhất là compile/test nặng CPU | Dùng cross-compile hoặc native builder |
| Build thành công nhưng runtime lỗi | Runtime base image thiếu thư viện/ABI hoặc binary sai target | Kiểm tra dependency và test trên target |
| Một platform hoạt động, platform khác lỗi | Dependency native hoặc code path phụ thuộc kiến trúc | Build/test từng platform riêng và kiểm tra manifest |

exec format error không phải lúc nào cũng do kiến trúc CPU. Script thiếu shebang, BOM hoặc file hỏng cũng có thể gây lỗi tương tự. Hãy xác định loại executable trước khi thay đổi platform.

### 17. QEMU không phải máy ảo container

QEMU user-mode không tạo ra một máy ảo đầy đủ với guest kernel riêng cho mỗi container. Nó chuyển đổi instruction của executable user-space target và xử lý tương tác với kernel host theo cơ chế user-mode emulation. Namespace, cgroups và filesystem isolation của container vẫn do kernel host cung cấp.

Điều này có một số hệ quả:

- Container vẫn dùng kernel host; QEMU không biến kernel Linux/amd64 thành kernel Linux/arm64.
- Một số hành vi phụ thuộc syscall, kernel version, CPU feature hoặc thiết bị có thể không giống máy target thật.
- QEMU phù hợp cho nhiều build/test user-space nhưng không thay thế kiểm thử driver, kernel module hoặc phần cứng.
- Build qua emulation có thể chậm đáng kể khi compiler hoặc test suite nặng CPU.

Nếu cần kiểm thử kernel, driver hoặc hành vi toàn hệ thống của một kiến trúc khác, cân nhắc máy vật lý, máy ảo system-mode hoặc môi trường CI native tương ứng.

### 18. Tối ưu chiến lược builder đa kiến trúc

Một chiến lược thực tế có thể kết hợp:

1. **Cross-compile** cho ngôn ngữ hỗ trợ target tốt để compiler chạy native trên runner chung.
2. **QEMU** cho các bước nhỏ cần thực thi target binary trong build stage.
3. **Native builder** cho test integration, hiệu năng, native dependency và release verification.
4. **Multi-platform manifest** để phát hành một tag trỏ tới image phù hợp từng platform.

Nếu có nhiều runner, Buildx có thể dùng builder nhiều node với mỗi node là một kiến trúc. Khi đó BuildKit có thể phân phối build target tới node phù hợp, giảm nhu cầu emulation. Việc thiết lập node cần bảo đảm trust, cache và credential registry được quản lý đúng.

Không nên mặc định QEMU là phương án nhanh nhất chỉ vì không cần mua runner target. Tính tổng chi phí gồm thời gian build, độ ổn định, thời gian debug, cache và yêu cầu kiểm thử.

### 19. Cache và dependency trong build đa nền tảng

Build cache có thể được dùng lại giữa các bước, nhưng output phụ thuộc platform phải được phân biệt. Một cache chứa binary amd64 không được tái sử dụng như binary arm64. BuildKit xử lý cache theo instruction/input, song custom cache mount hoặc script tự quản lý cache cần đưa target platform vào cache key khi dữ liệu khác nhau theo kiến trúc.

Ví dụ cache Go module có thể chia sẻ source dependency, nhưng thư mục chứa object file hoặc binary phụ thuộc target nên được phân vùng theo TARGETOS/TARGETARCH. Với C/C++, tách build directory và package cache theo toolchain/target triple.

Khi build nhiều platform, ghi rõ platform vào tag hoặc metadata artifact nếu cần lưu từng image riêng; nếu phát hành manifest list chung, giữ digest của từng manifest con để truy vết.

### 20. Kiểm thử image trên target platform

Quy trình xác minh nên có nhiều mức:

- **Build check:** build thành công cho từng platform.
- **Static inspection:** kiểm tra manifest, ELF architecture, loader và dependency.
- **Smoke test:** chạy binary/container và kiểm tra startup/health cơ bản, có thể qua QEMU.
- **Native integration test:** chạy trên máy target hoặc runner cùng kiến trúc để kiểm tra network, storage, native library và behavior thực tế.
- **Performance test:** chạy trên CPU đích nếu hiệu năng là yêu cầu.

Không coi build thành công dưới QEMU là bằng chứng đầy đủ rằng image hoạt động giống hệt trên phần cứng target. Cần test trên môi trường triển khai thật, đặc biệt với ứng dụng dùng JNI, database extension, cryptography native, multimedia, GPU hoặc system call đặc thù.

### 21. Bài thực hành: build image đa kiến trúc

Tạo Dockerfile Go theo mẫu cross-compilation, sau đó xác nhận builder:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Build và push hai platform:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/lab/hello:1.0 \
  --push .
~~~

Kiểm tra manifest:

~~~bash
docker buildx imagetools inspect registry.example.com/lab/hello:1.0
~~~

Trên máy amd64, pull/run tag đó; trên máy ARM64, pull/run cùng tag. Mỗi host sẽ chọn manifest tương ứng nếu registry đã lưu đủ platform. Nếu chỉ có một loại máy, có thể thử chọn platform khác qua QEMU khi môi trường đã được cấu hình emulation:

~~~bash
docker run --rm --platform linux/arm64 registry.example.com/lab/hello:1.0
~~~

Nếu lệnh không chạy, kiểm tra builder/runtime có QEMU handler hay không. Không cài handler bằng cách chạy container privileged trên máy dùng chung nếu chưa có phê duyệt của quản trị viên.

### 22. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng BUILDARCH thay TARGETARCH để compile | Tạo binary cho kiến trúc runner thay vì kiến trúc image | Dùng TARGETOS/TARGETARCH cho artifact đích |
| Để compiler stage chạy target platform khi không cần | Compiler bị QEMU emulation, build chậm | Dùng FROM --platform=$BUILDPLATFORM cho toolchain cross-compile |
| Cross-compile nhưng chạy test binary target trực tiếp trên host | Lỗi exec format error | Dùng QEMU hoặc native target runner |
| Dùng binary glibc trong runtime musl không tương thích | Thiếu loader/shared library | Đồng bộ libc/ABI hoặc build static có chủ đích |
| Không kiểm tra CPU baseline | Illegal instruction trên máy cũ | Chọn target CPU baseline phù hợp |
| Chỉ phát hành manifest amd64 | Host ARM64 không pull được image tương thích | Build/push manifest đa nền tảng |
| Cho rằng QEMU giống phần cứng thật | Bỏ sót lỗi native/performance | Có native integration test |
| Dùng cache chung cho mọi target | Lẫn object/binary giữa kiến trúc | Đưa target platform/toolchain vào cache key |
| Dùng --load cho multi-platform nhưng image store không hỗ trợ | Chỉ load được một platform hoặc thao tác thất bại | Push registry hoặc dùng image store hỗ trợ |

### 23. Checklist lựa chọn phương pháp

- [ ] Xác định chính xác OS, architecture và variant của từng môi trường chạy.
- [ ] Xác định build platform và target platform riêng biệt.
- [ ] Kiểm tra compiler/toolchain có hỗ trợ cross-compilation hay không.
- [ ] Với C/C++, chuẩn bị cross compiler, sysroot, linker và libc đúng target.
- [ ] Với Go, phân biệt CGO_ENABLED=0 và yêu cầu toolchain khi bật CGO.
- [ ] Dùng BUILDPLATFORM cho stage compiler khi cần compiler native.
- [ ] Dùng TARGETOS/TARGETARCH/TARGETVARIANT để tạo artifact đúng target.
- [ ] Chỉ dùng QEMU khi build/test cần thực thi binary khác kiến trúc.
- [ ] Xác nhận binfmt_misc/QEMU được cấu hình trên builder nếu chọn emulation.
- [ ] Không dùng privileged binfmt installer trên runner dùng chung tùy tiện.
- [ ] Build và publish manifest đa nền tảng bằng Buildx.
- [ ] Kiểm tra manifest và binary architecture sau build.
- [ ] Kiểm thử native trên target cho release quan trọng.
- [ ] Tách cache theo platform đối với output phụ thuộc kiến trúc.
- [ ] Ghi nhận digest image và platform trong release metadata.

Native build chạy toolchain trên kiến trúc đích và thường cho kết quả kiểm thử sát phần cứng nhất. Cross-compilation tạo binary target bằng compiler chạy trên build host, phù hợp với toolchain hỗ trợ target rõ ràng và thường hiệu quả cho CI. QEMU user-mode cho phép chạy executable khác kiến trúc qua emulation, hữu ích khi build script hoặc smoke test cần thực thi binary target nhưng có overhead và giới hạn so với máy thật. Với Docker Buildx, có thể phối hợp ba cách: compiler chạy trên BUILDPLATFORM, tạo artifact theo TARGETPLATFORM, dùng QEMU khi cần chạy lệnh target và xác minh release trên native runner trước khi phát hành manifest đa nền tảng.
