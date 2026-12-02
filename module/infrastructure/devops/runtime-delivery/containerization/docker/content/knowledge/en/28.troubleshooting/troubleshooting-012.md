# Khác biệt kiến trúc, thư viện hệ thống và định dạng tệp thực thi

Một Docker image build thành công và được push lên registry **không đảm bảo container chạy được trên mọi máy**. Sau khi triển khai, có thể gặp:

~~~text
exec /app/server: exec format error
exec /app/server: no such file or directory
standard_init_linux.go: ... exec user process caused: no such file or directory
/app/server: error while loading shared libraries: libfoo.so.1: cannot open shared object file
/app/server: /lib/x86_64-linux-gnu/libc.so.6: version 'GLIBC_2.34' not found
Illegal instruction (core dumped)
no matching manifest for linux/arm64 in the manifest list entries
~~~

Những biểu hiện này có thể liên quan tới **ba lớp khác nhau**:

1. **Kiến trúc và hệ điều hành:** CPU instruction set (amd64, arm64...), Linux/Windows platform của image, kiến trúc thực tế của binary, khả năng giả lập.
2. **Runtime ABI và thư viện hệ thống:** dynamic loader, shared libraries, phiên bản glibc, musl, libstdc++, OpenSSL hoặc những native dependencies.
3. **Định dạng và khả năng thực thi:** ELF/PE/Mach-O, script shebang, CRLF, bit execute, đường dẫn interpreter, mount `noexec` và cấu hình `ENTRYPOINT`/`CMD`.

Bài thuộc chương **Sự cố và chẩn đoán** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Mục tiêu là phân loại lỗi bằng **bằng chứng về image manifest, binary, loader và runtime** trước khi sửa Dockerfile, đổi base image, bật giả lập hoặc thay quyền container.

> **Nguyên tắc cốt lõi:** Docker đóng gói **user space** và ứng dụng, không đóng gói một kernel Linux riêng cho mỗi container. Container sử dụng kernel của môi trường Docker Engine. Image đúng tên, đúng tag, thậm chí đúng kiến trúc khai báo, vẫn có thể chứa binary không chạy được trong runtime filesystem.

## 1. Kết quả học tập

Sau bài, người học có thể:

- Phân biệt **host CPU architecture**, **Docker daemon platform**, **OCI image platform** và **ELF machine type** bên trong image.
- Hiểu sự khác nhau giữa `linux/amd64`, `linux/arm64`, `linux/arm/v7`, `windows/amd64` và những biến thể CPU khác.
- Đọc `docker buildx imagetools inspect` để xác định image index có manifest cho platform mục tiêu hay không.
- Dùng `docker image inspect`, `docker inspect`, `docker logs` và các công cụ `file`/`readelf` để phân lớp sự cố.
- Giải thích vì sao file **có tồn tại** nhưng `execve` vẫn báo `no such file or directory`.
- Phân biệt **glibc và musl**, dynamic linking với static linking và tính tương thích ABI theo phiên bản.
- Chẩn đoán `exec format error`, `Permission denied`, lỗi `#!/bin/sh^M`, `GLIBC_x.y not found` và `Illegal instruction`.
- Dùng BuildKit/Buildx để build đúng platform và hiểu vai trò của QEMU/binfmt, native builders, cross-compilation.
- Viết Dockerfile multi-stage build một ứng dụng Go có binary đúng target, không lệ thuộc libc động.
- Thiết kế kiểm thử build/release theo từng CPU architecture, có đường rollback và không dùng `--privileged` như mẹo sửa lỗi.

**Phạm vi:** chủ yếu là Docker Engine chạy Linux containers. Các đối chiếu PE/Windows containers và Mach-O/macOS dùng để nhận diện sai hệ điều hành; không giả định Windows/Linux có thể thay thế kernel của nhau.

## 2. Ba câu hỏi trước khi đọc stack trace

Hãy xác định tuần tự:

1. **Docker có chọn được image manifest đúng OS/architecture không?** Nếu không, lỗi nằm trước bước chạy tiến trình.
2. **Kernel có nhận diện và nạp được file trong ENTRYPOINT không?** Nếu không, xem ELF machine/format, script shebang, interpreter, executable permission.
3. **Dynamic loader và ứng dụng có nạp đầy đủ thư viện, chạy đúng CPU features không?** Nếu không, xem `PT_INTERP`, `DT_NEEDED`, ABI version, instruction set, runtime dependencies.

~~~mermaid
flowchart TD
    RUN["docker run / compose up"] --> INDEX{"OCI manifest đúng<br/>OS / arch / variant?"}
    INDEX -->|Không| PLATFORM["no matching manifest / platform mismatch"]
    INDEX -->|Có| START{"Kernel chạy được<br/>ENTRYPOINT?"}
    START -->|Không| EXEC["ELF/PE/Mach-O, shebang, CRLF,<br/>PT_INTERP, permission, noexec"]
    START -->|Có| LOAD{"Loader và shared libs<br/>có tương thích?"}
    LOAD -->|Không| ABI["Missing .so, glibc/musl,<br/>GLIBCXX/GLIBC version"]
    LOAD -->|Có| CPU{"Instruction set<br/>được CPU hỗ trợ?"}
    CPU -->|Không| SIGILL["Illegal instruction / SIGILL"]
    CPU -->|Có| APP["Kiểm tra application logs,<br/>config, network, volumes, OOM"]
~~~

**Không đồng nhất các tầng:** `no matching manifest` là vấn đề **image index/platform selection**; `exec format error` thường xảy ra khi **đã lấy image nhưng file thực thi bên trong không hợp**. `GLIBC_2.34 not found` có nghĩa tiến trình đã đi tới giai đoạn nạp thư viện, không nên xử lý bằng cách chỉ đổi `--platform`.

## 3. Bốn “kiến trúc” cần tách riêng

| Vị trí | Ví dụ | Xác minh |
| --- | --- | --- |
| Máy vật lý / host CPU | x86-64, ARM64, ARMv7; CPU feature flags | `uname -m`, `lscpu` hoặc công cụ host phù hợp |
| Docker daemon | Linux VM trong Docker Desktop, Linux Engine trên máy khác, Windows Engine | `docker context show`, `docker info`, `docker version` |
| OCI image manifest | `linux/amd64`, `linux/arm64`, `linux/arm/v7` | `docker buildx imagetools inspect` với image trên registry |
| Binary thực thi | ELF `Machine: Advanced Micro Devices X86-64` hoặc `AArch64` | `file`, `readelf -h` trên binary |

**Đừng suy ra CPU của Docker daemon từ CPU máy cài Docker CLI.** Ví dụ:

- Docker Desktop trên macOS Apple Silicon có client trên arm64 nhưng Linux Engine chạy trong một VM.
- CLI trên laptop Windows x86-64 có thể kết nối Docker daemon Linux ARM64 qua SSH.
- Builder trên một máy amd64 có thể **cross-compile** binary arm64.
- OCI manifest có thể khai báo `linux/arm64` dù Dockerfile vô tình copy một binary x86-64; manifest metadata không tự phân tích executable.
- Một binary amd64 hợp lệ còn có thể yêu cầu **AVX/AVX2/x86-64-v3** không có trên CPU cũ; metadata `amd64` không mô tả mọi CPU feature.

### 3.1. Tên kiến trúc: Go/OCI khác uname -m

| CPU / platform thường gặp | `uname -m` thường thấy | Docker/Go `GOARCH` |
| --- | --- | --- |
| x86-64 | `x86_64` | `amd64` |
| 64-bit ARM | `aarch64` | `arm64` |
| ARM 32-bit | `armv7l` hoặc biến thể | `arm` cộng variant như `v7` |
| x86 32-bit | `i686` | `386` |
| IBM POWER 64-bit little-endian | `ppc64le` | `ppc64le` |
| IBM Z | `s390x` | `s390x` |

Không copy trực tiếp output `uname -m` vào `docker buildx --platform` mà không chuẩn hóa. `--platform` thường nhận chuỗi **`os/arch[/variant]`**, chẳng hạn `linux/arm/v7`.

### 3.2. OS quan trọng ngang architecture

Container image `linux/amd64` **không** giống `windows/amd64` dù cùng CPU. Linux kernel thực thi ELF theo cơ chế Linux; Windows kernel thực thi PE/COFF và có chính sách tương thích container image Windows theo build/version.

Docker Desktop có thể cung cấp Linux containers qua VM/WSL; việc Windows host chạy Linux container **không có nghĩa Windows kernel tự thực thi Linux ELF**.

macOS binary Mach-O không thể chạy trực tiếp làm Linux container ENTRYPOINT chỉ nhờ gắn `--platform linux/amd64`. Cần build lại đúng target OS, dùng runtime phù hợp hoặc thay kiến trúc triển khai.

## 4. OCI image index, manifest và platform selection

Một tag có thể trỏ tới:

- Một **single-platform image manifest**.
- Một **OCI image index / Docker manifest list** chứa nhiều platform manifests.

~~~mermaid
flowchart TD
    TAG["registry.example.com/team/app:1.2"] --> INDEX["OCI image index<br/>sha256:INDEX_DIGEST"]
    INDEX --> AMD["linux/amd64<br/>manifest A"]
    INDEX --> ARM["linux/arm64<br/>manifest B"]
    INDEX --> V7["linux/arm/v7<br/>manifest C"]
    AMD --> AML["Layers + config amd64"]
    ARM --> ARL["Layers + config arm64"]
    V7 --> RVL["Layers + config ARMv7"]
~~~

Khi pull/run, Docker chọn platform tương thích với daemon/target hoặc platform bạn yêu cầu. Nếu index **không có** manifest tương ứng, có thể nhận:

~~~text
no matching manifest for linux/arm64 in the manifest list entries
~~~

Điều này xảy ra **trước khi kernel cố chạy binary**. Không sửa bằng `chmod +x` hay cài thư viện hệ thống.

### 4.1. Đọc manifest trên registry

Các lệnh sau chỉ đọc metadata registry, có thể yêu cầu network/registry login:

~~~bash
docker context show
docker version
docker buildx version

# Thay bằng image thật khi điều tra
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

Output thường có `Name`, `MediaType`, `Digest`, `Manifests` và từng `Platform`. Docker Engine/Buildx version có thể trình bày metadata khác nhau.

**Không hiểu entry `unknown/unknown` là một CPU architecture.** Với BuildKit, những descriptors đó có thể là **attestation manifests** gắn với provenance/SBOM trong OCI index, không phải platform container chạy được.

### 4.2. Xem platform của image đã nạp vào daemon

~~~bash
docker image inspect alpine:3.21 \
  --format 'OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}}'
~~~

Nếu local image chưa được pull, lệnh trên lỗi `No such image`; đó không phải vấn đề ABI. Các image stores/backends khác nhau có thể giữ một platform hoặc cả index; `docker image inspect` không thay thế việc xem **đầy đủ registry index** bằng `imagetools inspect`.

### 4.3. Xác định daemon thật đang phục vụ CLI

~~~bash
docker context show
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'
docker version
~~~

Trên remote Docker context, `docker info` phản ánh **daemon remote**. Trên Docker Desktop, nó thường phản ánh Linux Engine trong VM, không phải bản thân Windows/macOS kernel.

### 4.4. Pin digest không làm binary tự tương thích

~~~text
registry.example.com/team/app@sha256:...
~~~

Digest xác định artifact cụ thể; nó **không chứng minh** artifact chạy được trên mọi platform, có đúng libraries hay đã được integration-test. Khi release multi-platform, phải kiểm tra image index và **thử từng platform** theo yêu cầu, kể cả khi signature/provenance hợp lệ.

## 5. Nhóm lỗi số một: exec format error

~~~text
exec /app/server: exec format error
standard_init_linux.go: ... exec user process caused: exec format error
~~~

Kernel có thể trả `ENOEXEC` (exec format error) khi file **không phải executable format mà kernel/handler hỗ trợ**, ví dụ:

1. ELF x86-64 được chạy trên ARM64 **không có emulator/binfmt phù hợp**.
2. ELF ARM64 bị copy vào image được khai báo `linux/amd64`.
3. Mach-O macOS hoặc PE Windows bị đưa làm ENTRYPOINT của Linux container.
4. Script không có shebang hợp lệ nhưng runtime gọi trực tiếp thay vì thông qua shell.
5. File thực chất là dữ liệu/text hoặc artifact tải về sai loại.
6. File ELF/cấu trúc thực thi bị hỏng; phần headers không hợp lệ.

**Không phải mọi sai kiến trúc đều cho `exec format error`**. Nếu image index không có platform, lỗi xảy ra ở manifest selection. Nếu binfmt/QEMU được cấu hình, binary khác kiến trúc có thể được giả lập và khởi động nhưng gặp giới hạn hiệu năng hoặc syscalls.

### 5.1. Tìm đường dẫn thực sự bị exec

Dockerfile có thể có:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/server"]
CMD ["--port", "8080"]
~~~

Compose có thể override:

~~~yaml
services:
  web:
    image: example/web:1.2
    entrypoint: ["/app/start.sh"]
    command: ["--port", "8080"]
~~~

Đừng chỉ nhìn Dockerfile: container **thực tế** có thể dùng `entrypoint`/`command` do Compose, Docker CLI hoặc runtime override.

Đọc:

~~~bash
docker inspect TEN_CONTAINER \
  --format 'Path={{.Path}} Args={{json .Args}}'

docker inspect TEN_CONTAINER \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

`TEN_CONTAINER` là placeholder. Nếu container không được tạo vì pull/manifest error, không có container object để inspect.

### 5.2. Cần đối chiếu metadata image với ELF header

~~~text
OCI image:        linux/arm64
Binary file:      ELF 64-bit, x86-64
Host/runtime:     Linux arm64
Kết luận:         image manifest nói arm64 nhưng binary thật là amd64
~~~

`docker image inspect` **không phát hiện mismatch này**. Cần công cụ đọc binary như `file` và `readelf -h`, hoặc kiểm tra artifact ngay trong build stage.

### 5.3. Không dùng --platform như một phép biến đổi mã máy

~~~bash
docker run --platform linux/arm64 example/app:tag
~~~

Flag chọn **platform variant của image**. Nó **không tự biên dịch lại chương trình** và không tự tạo khả năng giả lập. Nếu host không có hỗ trợ thực thi architecture đích (native hoặc emulator), runtime vẫn có thể thất bại.

## 6. Nhóm lỗi số hai: no such file or directory dù file có tồn tại

Đây là trường hợp dễ gây hiểu nhầm nhất:

~~~text
exec /app/server: no such file or directory
~~~

Kiểm tra danh sách image cho thấy `/app/server` có thật, đủ execute permission. Nguyên nhân có thể là **interpreter mà kernel cần để chạy file không tồn tại**, chứ không phải chính `/app/server` không tồn tại.

### 6.1. ELF dynamic interpreter: PT_INTERP

Một binary ELF **dynamically linked** có thể khai báo interpreter path trong program headers, ví dụ trên Linux x86-64 glibc:

~~~text
/lib64/ld-linux-x86-64.so.2
~~~

Khi `execve("/app/server", ...)` diễn ra, kernel cần mở chính đường dẫn interpreter này **bên trong container filesystem**. Nếu nó không tồn tại, kernel có thể trả `ENOENT` cho lần exec của `/app/server`.

~~~mermaid
flowchart TD
    A["ENTRYPOINT /app/server"] --> K["Kernel đọc ELF header"]
    K --> I["PT_INTERP = /lib64/ld-linux-x86-64.so.2"]
    I --> EXISTS{"Interpreter có tồn tại<br/>trong runtime image?"}
    EXISTS -->|Không| ENOENT["exec /app/server:<br/>no such file or directory"]
    EXISTS -->|Có| LOADER["Dynamic linker nạp DT_NEEDED libraries"]
    LOADER --> LIB{"Dependencies và symbol<br/>versions hợp lệ?"}
    LIB -->|Không| FAIL["libfoo.so missing /<br/>GLIBC_x.y not found"]
    LIB -->|Có| MAIN["Đến main() / app startup"]
~~~

Đây là mô hình của **dynamically linked ELF**. Binary static không cần cùng cơ chế dynamic ELF interpreter. Script dùng **shebang interpreter**, tương tự có thể tạo `ENOENT` nhưng không dùng `PT_INTERP`.

### 6.2. glibc binary đem sang Alpine musl

Ví dụ một bản dựng C/C++ hoặc Go có cgo từ **Debian/Ubuntu glibc** được copy vào **Alpine**:

~~~dockerfile
FROM debian:bookworm AS build
# ... compile a dynamically linked binary ...

FROM alpine:3.21
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
~~~

Trên một số architecture, binary yêu cầu glibc loader `/lib64/ld-linux-x86-64.so.2` trong khi Alpine mặc định dùng **musl libc**, với interpreter path khác. Khi đó `/app` có mặt nhưng không được nạp.

**Không sửa bằng cách ngẫu nhiên symlink tên glibc loader vào musl loader.** ABI khác nhau; symlink có thể tạo lỗi khó đoán và không phải phương án tương thích được bảo đảm.

### 6.3. Script shebang interpreter thiếu hoặc có CRLF

Một script:

~~~sh
#!/usr/bin/env bash
echo ready
~~~

phụ thuộc vào `/usr/bin/env` **và** `bash` có thể được tìm thấy theo PATH. Trong `alpine` tối giản thường có `/bin/sh` nhưng không có `bash` theo mặc định; với `scratch` thường không có shell.

Nếu script dùng Windows CRLF:

~~~text
#!/bin/sh\r\n
~~~

Linux có thể tìm interpreter có tên **`/bin/sh\r`** (chứa ký tự carriage return), gây “not found/bad interpreter” dù `/bin/sh` có tồn tại.

### 6.4. Kiểm tra đúng thứ tự

1. Trong image **đúng digest/platform**, đường dẫn `ENTRYPOINT` có tồn tại không?
2. Nếu executable ELF, `readelf -l` chỉ ra interpreter nào?
3. Interpreter path đó có mặt trong **runtime stage** và symlink target có tồn tại không?
4. Nếu script, dòng `#!` là gì, có CRLF/BOM không, interpreter có sẵn không?
5. Kiểm tra path/case sensitivity/working directory, mount che file và runtime `entrypoint` override.
6. Sau đó mới xem shared libraries và CPU features.

Không dùng `chmod 777` hoặc `--privileged` để sửa một **missing ELF interpreter**.

## 7. Dynamic linking: thư viện nào cần có trong runtime image?

Một ELF dynamic binary có thể phụ thuộc vào nhiều shared objects:

~~~text
NEEDED: libc.so.6
NEEDED: libstdc++.so.6
NEEDED: libgcc_s.so.1
NEEDED: libssl.so.3
NEEDED: libcrypto.so.3
~~~

Đây là **danh sách minh họa**, tùy chương trình và cách biên dịch. Dynamic loader phải tìm được thư viện có tên/SONAME tương ứng và API/ABI tương thích.

### 7.1. Ba dạng lỗi khác nhau

| Triệu chứng | Diễn giải | Ví dụ cần kiểm tra |
| --- | --- | --- |
| `error while loading shared libraries: libfoo.so.1: cannot open shared object file` | Không tìm thấy dependency hoặc đường dẫn search không chứa nó | `DT_NEEDED`, runtime files, rpath/runpath, library paths |
| `GLIBC_2.34 not found` | Binary/lib yêu cầu symbol version mới hơn libc runtime cung cấp | Build distro vs runtime distro; glibc versions |
| `GLIBCXX_3.4.XX not found` | `libstdc++.so.6` runtime không có symbol version yêu cầu | C++ toolchain/runtime `libstdc++` compatibility |

Một số lỗi còn là:

~~~text
wrong ELF class: ELFCLASS32
undefined symbol: some_function
version 'OPENSSL_3.0.0' not found
relocation error: ...
~~~

Không tự kết luận “thiếu glibc” cho mọi trường hợp. Có thể file tồn tại nhưng **sai architecture, sai 32/64-bit hoặc sai phiên bản/symbol ABI**.

### 7.2. glibc và musl không phải hai tên cho cùng thư viện

**glibc** là GNU C library được dùng trong nhiều distributions như Debian, Ubuntu, RHEL. **musl** là C library thường dùng trong Alpine Linux. Cùng chạy trên Linux nhưng khác ABI/cách cung cấp thư viện, dynamic loader path và nhiều hành vi runtime.

| Base image | libc thường gặp | Chú ý |
| --- | --- | --- |
| `debian:bookworm-slim` | glibc | Phiên bản và các package runtime phải phù hợp với build |
| `ubuntu:24.04` | glibc | Khác phiên bản Debian; không đảm bảo đủ mọi `.so` |
| `alpine:3.21` | musl | glibc dynamic binary thường không chạy nguyên trạng |
| `scratch` | Không có libc/loader mặc định | Cần static binary hoặc tự đóng gói đầy đủ runtime |
| Distroless image | Tùy variant như static/base/cc | Không có shell/package manager mặc định; kiểm tra libs được cung cấp |

Không dựa vào từ “slim”, “minimal” hay “distroless” để kết luận static/dynamic. Cần xem **đúng binary, đúng interpreter và DT_NEEDED**.

### 7.3. “Build trên distro mới, chạy distro cũ”

Ví dụ build binary trên môi trường có glibc mới, rồi copy sang runtime có glibc cũ. Binary có thể yêu cầu `GLIBC_2.34` nhưng runtime chỉ cung cấp symbol versions cũ hơn.

Giải pháp thường bền vững hơn:

- Build với **toolchain/sysroot tương thích** phiên bản libc tối thiểu của runtime.
- Giữ build stage và runtime stage cùng **family + ABI generation**, nếu dynamic link.
- Dùng static linking khi thật sự tương thích và phù hợp với ứng dụng.
- Nếu nâng runtime library, đánh giá security, dependency closure và ABI compatibility.

**Không tự copy một file `libc.so.6` đơn lẻ** từ image khác để sửa: glibc loader, NSS, thread/runtime và các thư viện liên quan có ràng buộc phiên bản, dẫn tới trạng thái khó bảo trì.

### 7.4. C++ ABI và các native extensions

Một C++ binary hoặc thư viện có thể cần `libstdc++.so.6`, `libgcc_s.so.1`, phiên bản `GLIBCXX` cụ thể hoặc ABI compiler nhất định. Python packages có `.so` extensions, Node.js `.node` native addons, Java JNI libraries cũng chịu ràng buộc **CPU architecture + OS ABI + libc/toolchain**.

Ví dụ:

- Python wheel `manylinux_x86_64` không đương nhiên chạy trên Alpine musl arm64.
- Một gói `musllinux_aarch64` cần môi trường và Python ABI tương thích với tag cụ thể.
- Node native module được build trên laptop macOS không nên copy nguyên `.node` sang Linux container.
- Java `.jar` có thể portable qua JVM, nhưng JRE/JDK và **JNI native libraries** vẫn phụ thuộc platform.

**“Code chạy bằng runtime ngôn ngữ” không đồng nghĩa không có native dependencies.**

### 7.5. Dynamic library search path

Trong ELF, dynamic loader có thể xét nhiều nguồn đường dẫn theo ABI, môi trường và cấu hình, như `DT_RPATH`, `DT_RUNPATH`, `LD_LIBRARY_PATH`, loader cache và thư mục hệ thống.

Hãy kiểm tra:

- Binary yêu cầu `NEEDED` libraries nào.
- Runtime image có đúng các SONAME đó không.
- Thư viện nằm ở path mà loader tìm được không.
- Symlink có trỏ vào target tồn tại không.
- Các libs có đúng CPU/bitness/libc ABI không.

Không đặt `LD_LIBRARY_PATH=/` hoặc copy thư viện ngẫu nhiên vào `/usr/lib` để thử vận may. Một search path không được kiểm soát có thể dẫn tới nạp thư viện không đáng tin.

## 8. Định dạng file: ELF, PE, Mach-O, script và bytecode

| Loại file | Dùng phổ biến trên | Dấu hiệu | Cách chạy đúng |
| --- | --- | --- | --- |
| **ELF** | Linux/Unix-like | Magic bytes `7f 45 4c 46` | Kernel Linux + đúng architecture, interpreter/libs |
| **PE/COFF** | Windows | `MZ` header/PE metadata | Windows runtime phù hợp |
| **Mach-O** | macOS/iOS | Mach-O magic/fat binary | macOS runtime phù hợp, không trực tiếp Linux Engine |
| **Script có shebang** | Linux/Unix-like | `#! /path/to/interpreter` | Interpreter tồn tại, executable bit và đúng line endings |
| **Java JAR/class** | JVM | ZIP/class magic | Cần JVM đúng target architecture/runtime |
| **Python/Node source** | Interpreter runtime | Text/code | Cần Python/Node và native deps tương ứng |
| **WASM module** | WASM runtime | `\\0asm` magic | Cần WASM runtime được cấu hình, không exec như ELF |

**Không nhầm “file có thể được đọc” với “file có thể được exec trực tiếp”.** Một `.jar` được `COPY` vào image không tự chạy được bằng `ENTRYPOINT ["/app/service.jar"]`. Cần:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Tương tự, Python script không có shebang/execute bit có thể vẫn chạy khi gọi `python /app/main.py`, nhưng không nhất thiết chạy trực tiếp ở `ENTRYPOINT ["/app/main.py"]`.

### 8.1. Shell form và exec form khác nhau

~~~dockerfile
# Exec form: runtime gọi trực tiếp executable
ENTRYPOINT ["/app/start.sh"]

# Shell form: yêu cầu shell có sẵn và có thể thay đổi signal semantics
ENTRYPOINT /app/start.sh
~~~

Ở Alpine thường có `/bin/sh`, còn `scratch`/nhiều distroless images **không có shell**. Shell form có thể vô tình che một lỗi script hoặc làm PID 1/signal handling khó đúng.

**Không sửa lỗi `exec format error` bằng cách đổi toàn bộ ENTRYPOINT thành shell form** khi chưa hiểu file format; điều đó có thể chỉ che lỗi trong một image giàu công cụ nhưng thất bại trên production runtime tối giản.

### 8.2. Shebang và các trường hợp tưởng giống nhau

| Entry file | Vấn đề | Triệu chứng thường gặp |
| --- | --- | --- |
| `#!/bin/bash` trên image không có bash | Missing interpreter | `no such file` / bad interpreter |
| `#!/usr/bin/env python3` thiếu env/python | Interpreter chain không đầy đủ | `env: python3: No such file...` |
| `#!/bin/sh\r\n` | CRLF trong shebang | `/bin/sh^M: not found` |
| Script không có `#!` được exec trực tiếp | Kernel không biết interpreter | `exec format error` |
| Script không có execute bit | DAC permissions | `permission denied` |
| Script ở read-only mount nhưng có bit x | Read-only không tự cấm exec | Có thể chạy nếu không có noexec/LSM deny |
| Script ở mount `noexec` | Filesystem mount policy cấm thực thi trực tiếp | Permission denied / EPERM tùy trường hợp |
| `ENTRYPOINT ["./start.sh"]` và WORKDIR khác | Relative path trỏ nhầm | No such file hoặc exec failure |

**Phân loại theo errno/path thực tế**, đừng suy từ tên file. Một bad shebang, dynamic loader thiếu và path không tồn tại có thể cùng xuất hiện dưới thông điệp `no such file`.

### 8.3. Permissions, mount flags và LSM

Các lớp có thể cùng quyết định quyền exec:

1. Unix file executable bits (`chmod +x` hoặc mode do `COPY` ghi nhận).
2. Owner/group/ACL.
3. Filesystem mount `noexec` và khả năng thực thi từ mount cụ thể.
4. AppArmor/SELinux/seccomp và Linux capabilities theo hành vi liên quan.
5. Integrity/IMA, user namespaces hoặc policy đặc thù của host.

**Không dùng `chmod 777`, `--privileged`, `apparmor=unconfined` hoặc `seccomp=unconfined` như bước đầu**. Nếu file là ELF không đúng architecture, thay quyền không làm nó chạy được.

## 9. Phân loại lỗi theo vòng đời container

Đường đi thực tế:

~~~text
Docker CLI / Compose
    -> resolve image tag/digest
    -> chọn OCI platform manifest
    -> pull / create root filesystem
    -> container create / start
    -> runtime gọi execve(ENTRYPOINT)
    -> kernel nạp ELF/script interpreter
    -> dynamic loader nạp shared libraries
    -> process chạy application code
~~~

Các lỗi có thể xảy ra trước khi ứng dụng kịp tạo stdout/stderr.

### 9.1. Bắt đầu bằng logs và State, không chỉ exit code

~~~bash
docker ps -a --no-trunc

docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} Error={{.State.Error}} OOMKilled={{.State.OOMKilled}}'

docker inspect TEN_CONTAINER \
  --format 'Path={{.Path}} Args={{json .Args}} Image={{.Image}}'

docker inspect TEN_CONTAINER \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker logs --tail 100 TEN_CONTAINER
~~~

`TEN_CONTAINER` là placeholder, chỉ tồn tại khi container object đã được tạo. Nếu `docker run --rm` xóa container ngay sau lỗi, khó điều tra `.State.Error`; trong lab **có thể dùng `docker create`/`docker start` mà chưa `--rm`** rồi dọn theo tên đã kiểm chứng.

### 9.2. Exit codes chỉ là manh mối

| Exit code/dấu hiệu | Diễn giải thường gặp | Không nên suy ra |
| --- | --- | --- |
| `126` | Shell tìm được command nhưng không exec được | Chắc chắn sai permission; có thể sai format |
| `127` | Shell không tìm được command hoặc interpreter | Chắc chắn image/platform sai |
| `132` | Thường tương ứng `SIGILL`/illegal instruction khi theo quy ước shell `128+signal` | Chắc chắn do ARM vs x86; cũng có thể ISA level |
| `137` | Có thể là `SIGKILL` hoặc OOM | Chắc chắn do kiến trúc; kiểm tra `OOMKilled` |
| `139` | Thường tương ứng `SIGSEGV` | Chắc chắn do glibc; có thể bug/native extension |
| `.State.Error` chứa `exec format error` | Runtime/kernel không exec được file | Chắc chắn sai OS image manifest |

**Thực tế:** container runtime có thể báo lỗi tạo process trước khi nhận exit code bình thường; process có thể chết qua signal hoặc shell wrapper thay đổi mã thoát. Cần đọc **đúng lệnh, log, state error và binary metadata** cùng nhau.

## 10. Bộ lệnh điều tra ở mức Docker (ưu tiên read-only)

### 10.1. Xác nhận daemon và image

~~~bash
docker context show
docker version
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'

docker image inspect TEN_IMAGE \
  --format 'Id={{.Id}} OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}}'

docker buildx imagetools inspect TEN_IMAGE_TRONG_REGISTRY
~~~

Nếu daemon thuộc Docker Desktop hoặc remote context, đó là kiến trúc của **Engine**, không nhất thiết kiến trúc của laptop.

### 10.2. Xem cấu hình container và mounts

~~~bash
docker inspect TEN_CONTAINER \
  --format 'Image={{.Image}} Path={{.Path}} Args={{json .Args}}'

docker inspect TEN_CONTAINER \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}}'

docker inspect TEN_CONTAINER \
  --format 'Mounts={{json .Mounts}}'

docker inspect TEN_CONTAINER \
  --format 'Error={{.State.Error}} Exit={{.State.ExitCode}}'
~~~

Một bind mount có thể **che binary được COPY trong image**. Nếu image có `/app/server` nhưng Compose bind mount một host directory trống lên `/app`, runtime nhìn thấy **host mount** thay vì image file. Đây là vấn đề mount, không phải CPU ISA.

### 10.3. Phân biệt source metadata và artifact thật

Trước khi kết luận một image đúng `linux/arm64`, cần kiểm tra:

- OCI manifest/index `platform` khai báo arm64.
- Binary trong **đúng image manifest/layer** có ELF `Machine: AArch64`.
- Dockerfile không COPY binary amd64 từ build stage hoặc host context.
- Native dependencies trong image cũng cùng architecture, libc ABI tương thích.
- ENTRYPOINT thực tế chỉ tới đúng executable/interpreter.

Với distroless/scratch, thiếu `sh`, `ls`, `file`, `readelf` là **chủ đích**. Không dùng `docker exec TEN_CONTAINER sh` rồi kết luận image bị hỏng khi nó vốn không chứa shell.

## 11. Công cụ file/readelf/objdump và cách đọc output

Các công cụ phổ biến trên Linux hoặc trong **build/debug stage**:

~~~bash
file /path/to/server
readelf -h /path/to/server
readelf -l /path/to/server
readelf -d /path/to/server
objdump -p /path/to/server
~~~

Chúng chỉ đọc binary metadata (khi được gọi hợp lệ) mà **không cần thực thi chính binary đó**. Có thể dùng chúng trên host hoặc trong một debug image có công cụ; không cần cài thêm vào production runtime image.

### 11.1. ELF header

~~~text
ELF Header:
  Class:                             ELF64
  Data:                              2's complement, little endian
  Machine:                           Advanced Micro Devices X86-64
  Type:                              DYN (Position-Independent Executable file)
~~~

`ELF64` chỉ cho biết word size; **Machine** mới nêu kiến trúc CPU. `Type: DYN` có thể là PIE executable hoặc shared object, không tự là “sai định dạng”.

### 11.2. Program interpreter

~~~bash
readelf -l /path/to/server
~~~

Tìm dòng:

~~~text
[Requesting program interpreter: /lib64/ld-linux-x86-64.so.2]
~~~

Đường dẫn là ví dụ cho glibc x86-64; trên ARM64 glibc có thể là `/lib/ld-linux-aarch64.so.1`, trên musl sẽ khác. Nếu runtime image không chứa interpreter đúng path, `exec` có thể thất bại **trước khi main() chạy**.

### 11.3. Dynamic dependencies

~~~bash
readelf -d /path/to/server
objdump -p /path/to/server
~~~

Tìm `NEEDED`, `RPATH`/`RUNPATH` và versioning khi cần. Đây là cách an toàn hơn để khám phá phụ thuộc của **binary không đáng tin**.

### 11.4. Lưu ý an toàn quan trọng về ldd

~~~bash
# Chỉ dùng với executable của chính bạn và môi trường được tin cậy
ldd /path/to/server
~~~

`ldd` thường cho biết các shared libraries được resolve, nhưng **không nên chạy trên executable không đáng tin**; một số phiên bản/cách triển khai có thể thực thi chương trình hoặc interpreter của nó. Với artifacts chưa được tin cậy, ưu tiên `readelf`/`objdump` và một debug môi trường cô lập.

Ngoài ra, `ldd` trên binary **khác architecture** với host có thể thất bại hoặc in kết quả gây hiểu nhầm. Chạy công cụ trong môi trường/arch phù hợp hoặc chỉ đọc ELF metadata.

### 11.5. Không copy tools vào runtime image chỉ để debug

Đừng biến production `scratch`/distroless thành full Ubuntu chứa shell, `gcc`, `strace` vì một lỗi startup. Hãy dùng multi-stage build/debug variant, CI artifacts, `docker cp` với container được tạo đúng điều kiện, hoặc cơ chế debug được cấp quyền. Tách **diagnostic tooling** khỏi **release image**.

## 12. Static linking, dynamic linking và runtime tối giản

### 12.1. Static binary

Binary **fully static** chứa phần lớn những runtime libraries cần thiết trong executable nên thường không cần dynamic loader và external `.so` khi khởi động. Nó phù hợp với `scratch` trong một số trường hợp.

Nhưng **static không đồng nghĩa hoàn toàn không phụ thuộc môi trường**:

- Vẫn cần kernel hỗ trợ syscalls/ABI cần thiết.
- Vẫn cần đúng CPU architecture/instruction level.
- Có thể cần CA certificates, timezone data, DNS/NSS behavior hoặc config files cho chức năng ứng dụng.
- Có thể dùng dynamic plugins/native components theo thiết kế.
- Không tự giải quyết bảo mật, secrets, writable paths hoặc signal handling.

### 12.2. Dynamic binary

Dynamic executable nhỏ hơn hoặc chia sẻ code libraries, nhưng runtime image phải có:

- Dynamic loader đúng ABI/đường dẫn.
- Các shared libraries cùng architecture.
- ABI/symbol versions tương thích.
- Đường dẫn lookup và symlinks đúng.
- Dữ liệu runtime (NSS, certificates, locales) theo ứng dụng.

**Không chọn image bé nhất chỉ bằng số MB**. Image nhỏ nhưng thiếu runtime libraries làm app không hoạt động; cài thư viện tương thích đúng cách hoặc chọn runtime base phù hợp thường an toàn hơn việc chắp vá bằng symlink.

### 12.3. Quy tắc thực dụng theo ngôn ngữ

| Runtime | Bẫy thường gặp | Cách thiết kế |
| --- | --- | --- |
| Go | `CGO_ENABLED=1` làm binary phụ thuộc libc; cross build sai GOARCH | Khi phù hợp dùng `CGO_ENABLED=0`, `GOOS`/`GOARCH` rõ ràng |
| Rust | Target `*-unknown-linux-gnu` vs `*-unknown-linux-musl` | Chọn toolchain target + runtime ABI khớp |
| C/C++ | glibc/libstdc++/OpenSSL ABI và loader khác | Build/runtime cùng family hoặc toolchain sysroot phù hợp |
| Python | Native wheels, Python ABI, musl vs manylinux | Cài dependencies cho đúng target platform/runtime |
| Node.js | `.node` native addons build trên OS/arch khác | `npm ci`/build native modules đúng container target |
| Java | JVM native theo platform, JNI libraries | Dùng đúng JRE image + native deps cho từng arch |
| .NET | RID/publish target, libc/glibc/musl | Chọn runtime image và publish RID tương thích |

**Không mặc định code Go hay Rust luôn static.** Kết quả phụ thuộc toolchain, CGO, native libraries và linker flags; hãy kiểm tra binary sau build.

## 13. BuildKit và Buildx: build đúng nền tảng

Docker hỗ trợ multi-platform build qua Buildx, nhưng cần phân biệt **chọn output platform**, **chạy lệnh BUILD stage** và **compiler target**.

### 13.1. Các biến tự động của BuildKit

Dockerfile có thể dùng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG TARGETOS
ARG TARGETARCH

RUN echo "Builder platform uses BUILDPLATFORM; target is $TARGETOS/$TARGETARCH"
~~~

`BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`, `TARGETVARIANT` là các automatic platform arguments của BuildKit. Khi muốn dùng `TARGETOS`/`TARGETARCH` bên trong một stage, cần khai báo lại bằng `ARG` như trên.

**Đừng nhầm `FROM --platform=$BUILDPLATFORM` với final output platform.** Nó yêu cầu build stage dùng binary/toolchain chạy native trên builder, còn `GOOS`/`GOARCH` sẽ chỉ định output artifact.

### 13.2. Ba chiến lược chính

| Chiến lược | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **QEMU/binfmt emulation** | Chạy executable architecture khác thông qua kernel binfmt handler/emulator | Dễ bắt đầu, không cần native worker cho mọi arch | Chậm, một số syscalls/CPU features không tương thích, có rủi ro test khác native |
| **Multiple native nodes** | Buildx builder có các nodes amd64/arm64 tương ứng | Tốc độ và độ tương đồng runtime tốt | Hạ tầng builder, permissions, cache và secrets phức tạp hơn |
| **Cross-compilation** | Compiler trên build host phát binary cho target OS/arch | Hiệu quả với Go/Rust/C compiler hỗ trợ | Native libraries/CGO/cross-linker, test target cần chú ý |

Một build thành công dưới QEMU **chưa chứng minh** phần mềm chạy ổn định hoặc đúng hiệu năng trên hardware native. Với release quan trọng, thực hiện smoke/integration tests trên từng architecture thực tế.

### 13.3. QEMU/binfmt không tự có từ --platform

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

`inspect --bootstrap` có thể **khởi động builder** và thay trạng thái runtime; không phải lệnh chỉ đọc tuyệt đối. Trên host dùng chung, xem quyền và tác động trước khi gọi.

Nếu thiếu binfmt emulation, một `RUN` trong Dockerfile phải thực thi binary của architecture không phải native có thể thất bại. Hãy dùng native builders hoặc cross-compile **trong build stage native** thay vì yêu cầu privileged container để tự ý cài binfmt trên host.

### 13.4. Tránh chốt FROM --platform cố định sai

Ví dụ Dockerfile có:

~~~dockerfile
FROM --platform=linux/amd64 debian:bookworm
COPY server /server
ENTRYPOINT ["/server"]
~~~

Nếu build image `linux/arm64` nhưng một stage bị ép `linux/amd64` và `server` cũng là amd64, final image có thể bị khai báo sai hoặc không chạy trên arm64. Các stage `--platform` chỉ nên cố định **có chủ đích**, ví dụ toolchain build native và cross-compile artifact target rõ ràng.

Không để pipeline nghĩ rằng `docker buildx build --platform linux/arm64` sẽ tự biến mọi file từ host build context thành ARM64 ELF.

## 14. Lab A: Go binary đúng target, không phụ thuộc glibc động

Lab này tạo một HTTP server Go với **standard library**, dùng BuildKit cross-compilation và runtime `scratch`. Nó dùng port `8080` không đặc quyền, chạy dưới UID không phải root.

**Điều kiện:**

- Docker Engine hỗ trợ Linux containers, Docker Buildx/BuildKit sẵn có.
- Có quyền build local Docker image và pull base image `golang:1.25-alpine`.
- Có Bash/Linux/macOS/WSL hoặc điều chỉnh lệnh cho Windows PowerShell.
- Chọn thư mục `docker-arch-lab-012`; không ghi đè source công việc khác.
- TCP host port `18099` và tên container `arch-web-lab-012` chưa được dùng.
- Không thực hiện trên production daemon đang vận hành workload quan trọng.

### 14.1. Tạo go.mod

~~~go
module example.com/docker-arch-lab-012

go 1.25
~~~

File `go.mod` chỉ là khai báo module cho lab; không cần external dependencies.

### 14.2. Tạo main.go

~~~go
package main

import (
    "fmt"
    "log"
    "net/http"
    "runtime"
)

func main() {
    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        fmt.Fprintf(w, "hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
    })

    log.Printf("Listening on 0.0.0.0:8080 (%s/%s)", runtime.GOOS, runtime.GOARCH)
    log.Fatal(http.ListenAndServe(":8080", nil))
}
~~~

Server trả chính xác `GOOS/GOARCH` mà compiler tạo binary, giúp đối chiếu với image manifest sau build. `runtime.GOARCH` **không tự chứng minh** host CPU đang chạy native hay QEMU; nó nói về binary đang thực thi.

### 14.3. Dockerfile multi-stage cross-compile

~~~dockerfile
# syntax=docker/dockerfile:1

# Compiler chạy trên builder's native platform.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod main.go ./

RUN mkdir -p /out \
    && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
       go build -trimpath -ldflags="-s -w" -o /out/server .

# Final image được tạo cho target platform do Buildx yêu cầu.
FROM scratch

COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080/tcp
ENTRYPOINT ["/server"]
~~~

**Tại sao chạy được trên scratch?**

- `CGO_ENABLED=0` và ứng dụng pure-Go giúp tránh phụ thuộc dynamic glibc/musl trong lab.
- `GOOS`/`GOARCH` xuất target artifact theo Buildx.
- Chỉ copy `/out/server` vào runtime; `scratch` không có shell/loader.
- `ENTRYPOINT ["/server"]` thực thi ELF trực tiếp.
- `USER 10001:10001` phù hợp với port 8080 không đặc quyền.

**Giới hạn:** image `scratch` không có CA certificates, timezone database, shell và các file OS thông thường; nếu ứng dụng thực gọi HTTPS, làm timezone lookup hoặc DNS/NSS đặc thù, phải đánh giá các runtime files cần thêm. Không suy ra mọi chương trình với `CGO_ENABLED=0` đều không cần bất kỳ file hỗ trợ nào.

### 14.4. Tạo .dockerignore

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
out/
bin/
tmp/
~~~

Không đưa credential hoặc executable tải từ host vào build context khi không cần. Buildx/provenance có thể ghi build args; không đưa secrets qua `ARG` mà dùng BuildKit secrets đúng cách.

### 14.5. Build cho native Docker daemon platform

Chạy từ thư mục có `Dockerfile`, `go.mod`, `main.go`:

~~~bash
docker context show
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'

docker buildx build \
  --tag docker-arch-lab:local-012 \
  --load \
  .
~~~

Không chỉ định `--platform` để Docker/Buildx chọn mặc định tương ứng với builder/daemon đang dùng. Với buildx builders đặc biệt hoặc context remote, hãy kiểm tra output platform thực tế trước khi run.

~~~bash
docker image inspect docker-arch-lab:local-012 \
  --format 'OS={{.Os}} Arch={{.Architecture}}'
~~~

Với **classic image store**, `--load` thường chỉ nạp được **một** platform image, không phải full multi-platform index có attestations.

### 14.6. Chạy và kiểm chứng HTTP

~~~bash
docker run -d \
  --name arch-web-lab-012 \
  -p 127.0.0.1:18099:8080 \
  docker-arch-lab:local-012

docker ps --filter name=arch-web-lab-012
docker logs --tail 30 arch-web-lab-012

curl -fsS --max-time 5 http://127.0.0.1:18099/
~~~

Trên Linux x86-64, phản hồi kỳ vọng tương tự:

~~~text
hello from linux/amd64
~~~

Trên ARM64:

~~~text
hello from linux/arm64
~~~

**Đây là kết quả theo nền tảng build thực tế**, không phải lời hứa một kết quả cố định. Nếu app không khởi động, đọc `.State.Error`/logs và đối chiếu platform trước khi thay Dockerfile.

### 14.7. Dọn lab

~~~bash
docker rm -f arch-web-lab-012
~~~

Chỉ xóa container có tên lab đã xác nhận. Giữ image để dùng tiếp nếu cần; không dùng `docker system prune` trên host chung.

## 15. Lab B: build hai platform và kiểm chứng từng artifact

Để build multi-platform index và gắn đúng platforms, cần một **OCI registry do bạn sở hữu hoặc được cấp quyền**.

~~~bash
# Thay IMAGE bằng repository thật và đã kiểm tra quyền
IMAGE="registry.example.com/team/arch-lab"
TAG="candidate-012"

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag "$IMAGE:$TAG" \
  --push \
  .
~~~

Các giá trị registry trên chỉ minh họa, không chạy khi chưa có quyền push và chưa thay placeholder.

### 15.1. Điều xảy ra dưới nắp máy

- Buildx có thể dùng native build nodes, QEMU/binfmt hoặc cross-compilation tùy Dockerfile/builder.
- Stage `golang` chạy ở **`BUILDPLATFORM`**.
- Go compiler nhận `TARGETOS`/`TARGETARCH` riêng cho từng target.
- Final `scratch` image được xuất thành manifest cho `linux/amd64` và `linux/arm64`.
- Registry lưu image index chứa các manifest descriptors; build metadata/attestations tùy flags và exporter.

### 15.2. Kiểm tra index và digest

~~~bash
docker buildx imagetools inspect "$IMAGE:$TAG"
~~~

Cần thấy platforms mục tiêu thực sự có trong index. Chỉ tag tồn tại không chứng minh điều đó.

Khi đã có digest build/push thật, release nên dùng immutable reference:

~~~text
registry.example.com/team/arch-lab@sha256:REAL_INDEX_DIGEST
~~~

`REAL_INDEX_DIGEST` là placeholder, không phải một SHA-256 hợp lệ. CI nên lưu digest từ Buildx metadata/output thay vì tự đoán.

### 15.3. Thử trên từng native platform

- Trên host Linux amd64, pull đúng digest và chạy HTTP smoke test.
- Trên host Linux arm64, pull **cùng index digest** và chạy HTTP smoke test.
- So `runtime.GOARCH` của response với `docker info .Architecture`.
- Thu logs, exit code, latency và có kiểm tra runtime dependencies nếu app thực phức tạp hơn.
- Không coi thành công qua QEMU trên amd64 là thay thế hoàn toàn cho arm64 native integration tests.

Nếu không có registry/nodes phù hợp, vẫn có thể học và thử **single-platform native lab** ở phần 14. Không cần mở quyền privileged hoặc cài binfmt vào host dùng chung.

## 16. Lab C: CRLF shebang báo “not found” dù script tồn tại

Thực hành này **chỉ ghi file tạm bên trong một container Alpine dùng `--rm`**, không chạm vào Docker socket, daemon config hoặc file host.

~~~bash
docker run --rm alpine:3.21 sh -c '
  printf "#!/bin/sh\r\necho hello\n" > /tmp/bad-start.sh
  chmod +x /tmp/bad-start.sh
  ls -l /tmp/bad-start.sh
  od -An -tx1 /tmp/bad-start.sh | head -n 1

  if /tmp/bad-start.sh; then
    echo "Unexpected: script executed"
  else
    echo "Expected: CRLF shebang can make interpreter unavailable"
  fi

  tr -d "\r" < /tmp/bad-start.sh > /tmp/good-start.sh
  chmod +x /tmp/good-start.sh
  /tmp/good-start.sh
'
~~~

Mẫu kết quả:

~~~text
... /tmp/bad-start.sh
23 21 2f 62 69 6e 2f 73 68 0d 0a ...
sh: /tmp/bad-start.sh: not found
Expected: CRLF shebang can make interpreter unavailable
hello
~~~

Tùy shell và Alpine version, chi tiết error text có thể khác. Hex `0d 0a` là **CRLF**, trong khi `0a` là LF. Nội dung script không sai cú pháp, nhưng kernel có thể tìm `/bin/sh\r` vì carriage return nằm trong shebang.

**Cách sửa ở source/CI:**

- Lưu entrypoint scripts theo Unix LF.
- Khai báo `*.sh text eol=lf` trong `.gitattributes` nếu dự án đa hệ điều hành.
- Đảm bảo executable bit khi copy vào image, ví dụ `COPY --chmod=755 ...` với Dockerfile syntax phù hợp.
- Không dùng `dos2unix` ngẫu nhiên ở production container mỗi lần khởi động; sửa tại nguồn/build step.

### 16.1. Thiếu execute permission là lỗi khác

~~~bash
docker run --rm alpine:3.21 sh -c '
  printf "#!/bin/sh\necho ok\n" > /tmp/not-executable.sh
  chmod 644 /tmp/not-executable.sh
  if /tmp/not-executable.sh; then
    echo "Unexpected"
  else
    echo "Expected: direct execution denied by file mode"
  fi
  sh /tmp/not-executable.sh
'
~~~

Lệnh `sh /tmp/not-executable.sh` có thể chạy vì nó yêu cầu shell **đọc nội dung file**, không exec trực tiếp file đó. Trong thực tế, đừng dựa vào cách gọi shell để che một file mode sai khi Docker `ENTRYPOINT` dùng exec form.

## 17. Lab D (tùy chọn): glibc binary chạy trên Alpine musl

**Mục tiêu:** minh họa binary kiến trúc phù hợp nhưng dynamic loader không có trong runtime image.

**Điều kiện:** một máy lab được phép build images, network để cài gcc trong build stage, sử dụng Linux containers. Không cần privileged mode.

### 17.1. hello.c

~~~c
#include <stdio.h>

int main(void) {
    puts("hello from dynamically linked libc");
    return 0;
}
~~~

### 17.2. Dockerfile.incompatible

~~~dockerfile
FROM debian:bookworm AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev binutils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o /hello hello.c \
    && readelf -l /hello | grep 'Requesting program interpreter'

FROM alpine:3.21
COPY --from=build /hello /hello
ENTRYPOINT ["/hello"]
~~~

Build:

~~~bash
docker build \
  -f Dockerfile.incompatible \
  -t docker-libc-lab:incompatible-012 \
  .
~~~

Build stage dùng Debian/glibc để tạo dynamic ELF. Final stage dùng Alpine/musl, không mang theo glibc dynamic loader. Trên target architecture tương ứng, container có thể thất bại **mặc dù `/hello` được COPY thành công**.

### 17.3. Chạy mà không tự xóa container lỗi

~~~bash
docker create \
  --name libc-fail-lab-012 \
  docker-libc-lab:incompatible-012

docker start -a libc-fail-lab-012

docker inspect libc-fail-lab-012 \
  --format 'Status={{.State.Status}} Error={{.State.Error}} Exit={{.State.ExitCode}}'

docker logs libc-fail-lab-012
~~~

Lệnh `docker start -a` có thể trả nonzero hoặc runtime error **theo thiết kế của lab**. Với lỗi phát sinh trước khi process chạy, `docker logs` có thể rỗng nhưng `.State.Error` hoặc stderr CLI nêu interpreter/file-not-found.

Khi đã ghi đủ thông tin:

~~~bash
docker rm libc-fail-lab-012
~~~

### 17.4. Sửa đúng: runtime Debian cùng họ glibc

Tạo `Dockerfile.compatible` với build stage giữ nguyên, chỉ đổi **runtime base**:

~~~dockerfile
FROM debian:bookworm AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o /hello hello.c

FROM debian:bookworm-slim
COPY --from=build /hello /hello
ENTRYPOINT ["/hello"]
~~~

Build và chạy:

~~~bash
docker build \
  -f Dockerfile.compatible \
  -t docker-libc-lab:compatible-012 \
  .

docker run --rm docker-libc-lab:compatible-012
~~~

Kỳ vọng:

~~~text
hello from dynamically linked libc
~~~

**Đây không phải công thức “mọi binary Debian chạy trên mọi Debian image”.** Binary có thể còn phụ thuộc libstdc++, OpenSSL hoặc phiên bản glibc mới hơn; phải kiểm tra `DT_NEEDED`, symbol versions và distro/runtime package closure.

### 17.5. Những phương án đúng khác

- Build bằng toolchain **musl-compatible** và dùng Alpine runtime với đúng libs.
- Dùng static linking thực sự phù hợp với ứng dụng, không chỉ thêm `-static` một cách mù quáng.
- Chọn một distroless **glibc-compatible** variant có loader/dependencies yêu cầu.
- Giữ build/runtime cùng distro version family và pin dependencies.

**Không dùng Alpine package compatibility shim hoặc symlink glibc loader như giải pháp chung** mà không đánh giá ứng dụng, ABI và support policy.

## 18. Illegal instruction, SIGILL và CPU feature levels

Lỗi:

~~~text
Illegal instruction (core dumped)
~~~

khác `exec format error`. Kernel có thể đã nạp ELF thành công, nhưng CPU **không hỗ trợ instruction thực tế mà binary/library thực thi**.

Ví dụ:

- x86-64 binary được build với `-march=native` trên CPU mới có AVX2, chạy trên CPU cũ thiếu AVX2.
- Binary hoặc native module yêu cầu x86-64-v3/v4, trong khi host chỉ hỗ trợ baseline thấp hơn.
- ARM binary được build cho một ISA extension/variant không có trên ARM target.
- JIT/native library chọn instruction set sai do CPU detection hoặc môi trường ảo hóa khác.

### 18.1. Đừng nghĩ amd64 nào cũng như nhau

OCI `linux/amd64` không mô tả toàn bộ mức ISA/feature bits. Cùng một image amd64:

~~~text
CI host:     CPU hỗ trợ AVX2        -> chạy được
Target VM:   CPU thiếu AVX2         -> Illegal instruction
Image index: linux/amd64            -> vẫn được chọn hợp lệ
~~~

Giải pháp:

- Biên dịch cho CPU baseline được **tổ chức xác định** và phân phối binary phù hợp.
- Nếu cần optimized code, triển khai runtime CPU dispatch hoặc artifacts theo feature set.
- Test trên CPU/hypervisor tương đương production, không chỉ trên máy build.
- Kiểm tra `lscpu`, `/proc/cpuinfo` và compiler flags một cách có kiểm soát.

### 18.2. Exit 132 không phải một chẩn đoán hoàn chỉnh

Nếu container exit `132`, có thể liên quan `SIGILL`; nhưng còn phải xem:

~~~bash
docker inspect TEN_CONTAINER \
  --format 'ExitCode={{.State.ExitCode}} Error={{.State.Error}} OOMKilled={{.State.OOMKilled}}'

docker logs --tail 100 TEN_CONTAINER
~~~

`139` có thể là `SIGSEGV`; `137` có thể là `SIGKILL`/OOM. Không sửa bằng tăng memory khi bằng chứng là unsupported CPU instructions, và không sửa libc khi lỗi thực là application native memory corruption.

## 19. Docker Desktop, rootless và Windows containers

### 19.1. Docker Desktop thêm một lớp VM

Trên macOS/Windows, Docker Desktop thường dùng Linux Engine chạy trong VM/WSL cho Linux containers. Vì vậy:

- Linux ELF chạy với Linux kernel trong môi trường VM, không chạy trực tiếp trên host macOS/Windows kernel.
- `docker info` phản ánh **Engine platform**.
- Apple Silicon có thể chạy một số image amd64 qua emulation nhưng **hiệu năng/capabilities khác native**.
- Đừng giả định mọi image đa kiến trúc đều có ARM64 variant, hoặc QEMU luôn được cấu hình.

Nếu local `docker run` chạy được nhờ giả lập nhưng production ARM64 thất bại, cần kiểm tra **native platform testing** và các native dependencies.

### 19.2. Windows containers và PE executables

Windows containers có yêu cầu Windows kernel/OS build compatibility khác Linux containers. Một image `windows/amd64` không phải lựa chọn hợp lệ cho Linux Engine chỉ vì CPU giống.

Một file `server.exe` PE của Windows được copy vào Linux container **không thể chạy trực tiếp** bằng cách sửa `ENTRYPOINT` hoặc `--platform`. Ngược lại, ELF/Linux binary không trực tiếp trở thành Windows container executable.

Kiểm tra `docker info .OSType` và context, platform của image, đúng chế độ Docker Desktop và Windows container base OS/version requirements.

### 19.3. Rootless không đổi ABI/ELF rules

Rootless Docker đổi mô hình quyền daemon/user namespaces và một số storage/networking, nhưng **không biến ELF amd64 thành arm64** hoặc tự cung cấp glibc cho Alpine. Khi thấy `Permission denied`, vẫn cần kiểm tra ownership, mount flags, LSM và file executable; khi `exec format error`, vẫn bắt đầu từ format/architecture.

## 20. Vận hành multi-stage build: bẫy copy binary và thư viện

### 20.1. Builder platform khác target platform

Một pattern BuildKit đúng:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS builder
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/server .
~~~

Mục tiêu là **toolchain chạy native trên builder nhưng tạo binary cho target**. Nếu thiếu `GOOS`/`GOARCH` hoặc cross-link settings đúng, rất dễ copy nhầm binary của builder architecture sang image của target.

### 20.2. Đừng COPY local host bin/ vào image target

~~~dockerfile
# Anti-pattern nếu bin/server được build trên laptop macOS hoặc CPU khác:
COPY bin/server /app/server
ENTRYPOINT ["/app/server"]
~~~

Docker `COPY` chỉ sao chép bytes từ build context, **không chuyển đổi Mach-O/PE/ELF hoặc CPU ISA**.

Cần biên dịch trong build stage đúng target, hoặc bảo đảm artifact đã build cho target bằng CI metadata + `file/readelf` verification trước khi COPY.

### 20.3. Runtime stage không tự nhận dependencies của builder

~~~dockerfile
FROM debian:bookworm AS build
# build C/C++ dynamic binary ...

FROM scratch
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Nếu `server` cần dynamic loader và shared libs từ Debian, chỉ copy `server` vào scratch **không đủ**. Multi-stage build giảm kích thước image bằng cách không mang toolchain sang runtime, nhưng người thiết kế vẫn phải mang **runtime dependency closure** cần thiết.

### 20.4. Shell scripts trong build stage có thể không tồn tại ở runtime

Nếu builder có `bash` nhưng runtime chỉ có `sh`:

~~~dockerfile
FROM alpine:3.21
COPY start.sh /start.sh
ENTRYPOINT ["/start.sh"]
~~~

Và `start.sh` dùng `#!/bin/bash`, tiến trình sẽ thất bại nếu `bash` không được cài. **Không dựa vào việc shell có mặt trong builder stage để giả định runtime stage có nó.**

## 21. Quy trình triage có thể dùng trong incident

### 21.1. Bước 1 — lấy thông báo chính xác

Ghi stdout/stderr, Docker CLI error và thời điểm:

~~~bash
docker ps -a --no-trunc
docker logs --tail 100 TEN_CONTAINER

docker inspect TEN_CONTAINER \
  --format 'State={{json .State}}'
~~~

Nếu container chưa được tạo hoặc `--rm` đã xóa, lấy logs từ CI/deployment platform, daemon logs và tái tạo có kiểm soát. **Không đặt lại workload production chỉ để lấy một thông báo lỗi**.

### 21.2. Bước 2 — phân loại manifest/platform

~~~bash
docker context show
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}}'

docker image inspect TEN_IMAGE \
  --format 'OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}}'

docker buildx imagetools inspect TEN_REGISTRY_IMAGE
~~~

Nếu chưa có đúng platform manifest, rebuild/push multi-platform đúng cách; **chưa cần** chẩn đoán glibc.

### 21.3. Bước 3 — tìm executable thật và binary architecture

~~~bash
docker inspect TEN_CONTAINER \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} WorkingDir={{.Config.WorkingDir}}'

docker inspect TEN_CONTAINER \
  --format 'Mounts={{json .Mounts}}'
~~~

Dùng `file`, `readelf -h` trên binary trong đúng image/arch, thường qua **builder/debug artifact** có công cụ. Nếu ELF Machine không khớp platform, sửa build/copy/artifact selection.

### 21.4. Bước 4 — phân loại interpreter, dependency, permission

- `exec format error` → ELF/PE/Mach-O/script format và CPU architecture.
- `no such file` → kiểm tra cả **file chính**, `PT_INTERP` và shebang interpreter.
- `error loading shared libraries` → `NEEDED`, library path và ABI/versions.
- `Permission denied` → execute bits, ownership, mounts `noexec`, LSM.
- `Illegal instruction` → CPU ISA flags/target compiler options.
- `Segmentation fault` → native code/runtime debugging, không tự gán nguyên nhân platform.

### 21.5. Bước 5 — sửa một yếu tố, build/push lại và kiểm thử

Không cùng lúc đổi base image, thêm `--privileged`, bật QEMU, sửa port và tăng memory. Sửa **một nguyên nhân đã có chứng cứ**, ghi binary metadata/build args/manifest và kiểm thử lại cùng target.

### 21.6. Bước 6 — xác minh sau khắc phục

- Image manifest có đúng platform.
- Executable có đúng ELF machine, dynamic interpreter, libs/ABI.
- Container khởi động với đúng non-root user/mount policy.
- Health/readiness và smoke tests thành công trên **mỗi target platform**.
- Resource/health/logs không phát sinh lỗi mới.
- Artifact digest/provenance/SBOM/signature đúng release policy.
- Rollback về image digest đã biết tốt nếu cần.

## 22. Bảng tra cứu nhanh triệu chứng → nguyên nhân

| Triệu chứng | Khả năng chính | Cách kiểm tra đầu tiên |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Registry index thiếu target platform | `docker buildx imagetools inspect` |
| `exec format error` khi chạy ELF | Binary machine type khác target hoặc format sai | `file`, `readelf -h`, platform |
| `exec format error` với script text | Không có shebang hợp lệ, runtime gọi trực tiếp | Dòng đầu script, executable path |
| Linux image chứa `.exe` từ Windows | PE binary không phải Linux ELF | `file`, Docker daemon OSType |
| Dockerfile COPY app từ macOS laptop | Mach-O hoặc sai CPU ISA | `file` trên host artifact/build stage |
| `/app/server: no such file` nhưng `ls` có | Dynamic interpreter `PT_INTERP` không có | `readelf -l`, runtime loader path |
| `/bin/sh^M: not found` | CRLF trong shebang | `od -tx1`, line endings |
| `/bin/bash: not found` | Runtime image không chứa bash | Check image files/shebang |
| `/usr/bin/env python3: no such file` | env/python chain thiếu hoặc PATH sai | Check interpreter/PATH trong runtime |
| `Permission denied` khi entrypoint | Missing +x, noexec, DAC/LSM | mode, mount, user, audit |
| `error loading shared libraries: libfoo.so` | Missing SONAME/dependency | `readelf -d`, runtime lib dirs |
| `GLIBC_2.34 not found` | glibc runtime quá cũ so với build requirement | Build/runtime libc versions |
| `GLIBCXX_3.4.xx not found` | libstdc++ symbol version không phù hợp | C++ runtime/libs |
| `wrong ELF class: ELFCLASS32` | 32-bit/64-bit library mismatch | `readelf -h` cho ELF và `.so` |
| `Illegal instruction` | CPU không có instruction/feature yêu cầu | CPU flags, compiler `-march` |
| Exit `139` | SIGSEGV/native crash | Core/debug logs, sanitizer/test |
| Exit `137` | SIGKILL/OOM có thể xảy ra | `.State.OOMKilled`, memory metrics |
| Docker logs trống nhưng start lỗi | Runtime fail trước khi app chạy | `.State.Error`, CLI/daemon stderr |
| `docker exec sh` báo not found | Image scratch/distroless không có shell | Inspect image/ENTRYPOINT; debug stage |
| Go scratch binary không chạy | CGO dynamic dependencies hoặc wrong target | `CGO_ENABLED`, `readelf`, GOOS/GOARCH |
| Python `.so` import fail trên Alpine | manylinux/glibc vs musl hoặc arch/ABI mismatch | Wheel tag/native ELF dependencies |
| Node `.node` addon không load | Binary build khác OS/arch/Node ABI | Rebuild in target runtime |
| JVM startup báo lỗi native JNI | JNI `.so` sai OS/arch/libc | `file/readelf`, JVM target |
| Buildx `RUN` fail với wrong architecture | Thiếu binfmt/QEMU hoặc sai stage platform | `BUILDPLATFORM`, builder capabilities |
| Image amd64 chạy trên laptop nhưng ARM fail | Laptop có QEMU hoặc CI build sai target | Platform manifest/binary/native test |
| Container app mất executable khi mount | Bind mount che path binary trong image | `docker inspect .Mounts` |
| `--platform` vẫn SIGILL | Platform tag không mô tả mọi CPU features | ISA baseline, CPU flags và build flags |

## 23. Những anti-pattern cần tránh

### 23.1. Cấp --privileged để chữa lỗi exec

`--privileged` không sửa ELF Machine, không cung cấp missing glibc loader và không biến Windows PE thành Linux executable. Nó chỉ mở rộng đặc quyền container, có thể làm giảm security posture của host.

### 23.2. Chạy chmod 777 mọi file

Nếu nguyên nhân là bad shebang, sai architecture, ABI hoặc missing library, mở file permissions không giúp. Nó còn có thể làm những đường dẫn/secret ghi được bởi user không mong muốn.

### 23.3. Thêm /bin/bash bằng cách đổi base image bừa bãi

Nếu ENTRYPOINT thực sự cần bash, cài đúng interpreter hoặc sửa script theo POSIX sh. Đổi một image `scratch` sang full Ubuntu có thể làm tạm chạy được nhưng tăng attack surface và không giải quyết build/release architecture correctness.

### 23.4. Chỉ đặt --platform và coi như build đa kiến trúc

Một image index khai báo `linux/arm64` không chứng minh binary bên trong là ARM64. CI cần kiểm tra artifact và chạy smoke test trên target; compiler flags/CGO và COPY path phải đúng.

### 23.5. Copy libc hoặc symlink dynamic loader thủ công

Chắp vá `libc.so.6`, `ld-linux` và `libstdc++` giữa distributions mà không hiểu ABI tạo image khó bảo trì và khó vá bảo mật. Build cho đúng runtime hoặc dùng base tương thích.

### 23.6. Dùng ldd với binary không đáng tin

Không chạy `ldd` bừa bãi trên artifact chưa qua kiểm tra. Dùng `file`, `readelf`, `objdump` và debug environment cô lập. Không chạy downloaded executable trên host để “xem nó có chạy được không”.

### 23.7. Bỏ qua native platform test vì QEMU chạy được

Giả lập hữu ích cho build/test ban đầu, nhưng không thay kiểm thử latency, CPU features, syscalls và native dependencies trên hardware tương ứng.

## 24. Checklist trước khi release container đa kiến trúc

### Build

- [ ] Mỗi release khai báo rõ **supported OS/architecture/variant**.
- [ ] Buildx builder strategy được kiểm soát: native nodes, QEMU hoặc cross compiler.
- [ ] Dockerfile dùng `BUILDPLATFORM`/`TARGETOS`/`TARGETARCH` đúng scope.
- [ ] Không copy binary từ laptop/host context khi chưa xác minh architecture.
- [ ] Kiểm tra ELF headers của binary và native shared libraries.
- [ ] Build/runtime libc family và ABI requirement phù hợp.
- [ ] Scripts có LF, shebang đúng và executable mode cần thiết.
- [ ] Final image có dynamic loader/SONAME libraries hoặc static binary được chứng minh.
- [ ] Không đưa secrets vào Dockerfile ARG/ENV hoặc image layers.

### Test

- [ ] Đọc manifest list/index: đủ platforms thực sự hỗ trợ.
- [ ] Kiểm tra per-platform image config và binary type.
- [ ] Smoke tests chạy **trên từng platform**, ưu tiên native hardware.
- [ ] Test với CPU instruction baseline thấp nhất cần hỗ trợ.
- [ ] Kiểm tra Python/Node/Java native dependencies trên từng arch.
- [ ] Kiểm tra ENTRYPOINT/CMD trong final runtime image (không chỉ builder).
- [ ] Kiểm tra `.State.Error`, exit code, OOMKilled và logs khi thất bại.
- [ ] Kiểm tra startup với runtime user/non-root và mounts thực tế.

### Release và vận hành

- [ ] Ghi OCI image digest, platform support matrix, toolchain/libc versions.
- [ ] Duy trì SBOM/provenance/signature theo supply-chain policy.
- [ ] Không cho deploy platform chưa được kiểm chứng vào production.
- [ ] Xác minh registry mirror/promotion giữ nguyên index/platform manifests.
- [ ] Có rollback theo digest và playbook triage cho SIGILL/ENOENT/ENOEXEC.
- [ ] Có metrics/logs đủ để phân biệt app crash, OOM, ABI và CPU features.
- [ ] Không giảm quyền bảo mật như `--privileged` chỉ vì startup lỗi.

## 25. Câu hỏi tự kiểm tra

1. **`linux/amd64` là gì?** OS/CPU architecture platform của image/container target theo Docker/OCI.
2. **`uname -m=x86_64` tương ứng tên Docker architecture nào?** `amd64`.
3. **`aarch64` tương ứng `GOARCH` nào?** `arm64`.
4. **Docker image `linux/arm64` có chắc chứa ELF AArch64 không?** Không; manifest là metadata, phải kiểm tra executable.
5. **`no matching manifest` xuất hiện ở tầng nào?** Chọn image platform từ index/manifest.
6. **`exec format error` thường nói gì?** Kernel không thực thi được file format/architecture theo handler hiện có.
7. **`--platform linux/arm64` có biên dịch lại binary không?** Không.
8. **`--platform` có tự cài QEMU trên host không?** Không.
9. **Image Mac Mach-O có thể chạy trực tiếp trên Linux container không?** Không.
10. **Image Windows PE có thể chạy trên Linux Engine chỉ vì cùng amd64 không?** Không.
11. **ELF program interpreter nằm ở đâu?** Program header `PT_INTERP`.
12. **Tại sao binary có mặt mà `exec` vẫn báo no such file?** Kernel không tìm thấy dynamic loader hoặc script interpreter.
13. **glibc và musl có phải hai tên của cùng libc không?** Không, có ABI/loader khác.
14. **`GLIBC_2.34 not found` chỉ ra gì?** Runtime glibc không cung cấp symbol version mà binary yêu cầu.
15. **`GLIBCXX_3.4.xx not found` thường liên quan gì?** libstdc++ ABI/symbol versions.
16. **`libfoo.so.1: cannot open shared object file` nên kiểm tra gì?** `DT_NEEDED`, loader search path, runtime libraries.
17. **`wrong ELF class: ELFCLASS32` gợi ý gì?** 32/64-bit library/binary mismatch.
18. **`file` và `readelf` cho biết gì?** Binary format, ELF machine, interpreter và dependencies.
19. **Vì sao hạn chế ldd trên binary lạ?** Một số triển khai có thể thực thi loader/binary, không phù hợp với artifact chưa tin cậy.
20. **`#!/bin/sh\r\n` gây vấn đề gì?** Ký tự CR có thể lọt vào interpreter path.
21. **Một script không có shebang khi direct exec có thể lỗi gì?** `exec format error`.
22. **`sh script.sh` thành công có chứng minh script executable mode đúng không?** Không; shell đang đọc file.
23. **`COPY --chmod=755` dùng để làm gì?** Đặt permission mode phù hợp cho file COPY trong build.
24. **`noexec` khác read-only mount thế nào?** noexec hạn chế thực thi trực tiếp; read-only hạn chế ghi.
25. **`Illegal instruction` có nghĩa sai image manifest không?** Không nhất thiết; có thể CPU thiếu feature.
26. **`-march=native` có rủi ro gì?** Binary có thể dùng instruction không có trên production CPU cũ.
27. **`exit 132` thường gợi ý signal gì?** SIGILL, nhưng cần xác minh state/logs.
28. **`exit 137` có luôn là lỗi kiến trúc không?** Không; có thể SIGKILL/OOM.
29. **Lỗi xảy ra trước process start thì docker logs có thể thế nào?** Rỗng; xem `.State.Error` hoặc CLI runtime error.
30. **`BUILDPLATFORM` và `TARGETARCH` khác nhau?** Platform toolchain chạy và architecture output yêu cầu.
31. **Tại sao cần ARG TARGETOS/TARGETARCH trong build stage?** Đưa automatic args vào scope của stage.
32. **`CGO_ENABLED=0` hữu ích trong Go scratch lab vì sao?** Giảm phụ thuộc dynamic libc với ứng dụng pure Go.
33. **Một static binary có hoàn toàn độc lập với kernel không?** Không.
34. **Vì sao scratch không có bash?** Nó là image rỗng, chỉ có file được copy vào.
35. **Vì sao Python wheel/Node addon có thể khác platform?** Chúng chứa native ELF binaries hoặc gắn runtime ABI.
36. **Multi-platform build với --push lưu gì?** Index/manifest và các platform-specific image artifacts trong registry theo exporter.
37. **Image đã ký bằng digest có bảo đảm arm64 chạy không?** Không; phải test platform/ABI.
38. **Vì sao không chỉ test qua QEMU?** Giả lập có thể khác native về performance, kernel features và edge cases.
39. **Nếu bind mount che /app/server, cần xem gì?** `docker inspect .Mounts`.
40. **Trước khi cấp quyền rộng khi startup lỗi, nên làm gì?** Xác định lỗi chính xác qua platform, format, interpreter, libc, permissions và state.
41. **Ba lớp cần nhớ là gì?** Platform/ISA, runtime ABI/libraries và executable format/interpreter.
42. **Tiêu chí sửa lỗi bền vững là gì?** Rebuild artifact đúng target, runtime dependencies phù hợp, test trên target, không nới đặc quyền không cần thiết.

## 26. Tài liệu tham khảo

- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): kiến trúc hỗ trợ, QEMU, native nodes và cross-compilation.
- [Docker Docs – Automatic platform ARGs in Dockerfile](https://docs.docker.com/reference/dockerfile/#automatic-platform-args-in-the-global-scope): `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`.
- [Docker Docs – FROM --platform](https://docs.docker.com/reference/dockerfile/#from): lựa chọn build stage platform.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): flags `--platform`, `--push`, `--load`.
- [Docker Docs – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): kiểm tra OCI image index và platform variants.
- [Docker Docs – Image manifest](https://docs.docker.com/docker-hub/repos/manage/hub-images/manifest-v2-2/): manifest lists/OCI multi-platform concepts.
- [Docker Docs – Dockerfile ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint): shell form, exec form và process startup.
- [Docker Docs – Dockerfile COPY --chmod](https://docs.docker.com/reference/dockerfile/#copy---chown---chmod): quyền executable trong build.
- [Docker Docs – Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): platform/image metadata.
- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `.State.Error`, exit code, mounts, entrypoint.
- [Docker Docs – Docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): stdout/stderr và giới hạn khi process chưa start.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM, exporter và multi-platform evidence.
- [OCI – Image Specification](https://github.com/opencontainers/image-spec): image manifests, index và platform metadata.
- [Linux man-pages – execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): `ENOEXEC`, `ENOENT`, `EACCES`, script interpreter semantics.
- [Linux man-pages – ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html): ELF dynamic loader, shared libraries và search paths.
- [Linux man-pages – elf(5)](https://man7.org/linux/man-pages/man5/elf.5.html): ELF header, program header và architecture.
- [Go Documentation – Environment variables](https://go.dev/doc/install/source#environment): `GOOS`, `GOARCH`, `CGO_ENABLED` và cross-compilation.
- [Alpine Linux – musl libc](https://wiki.alpinelinux.org/wiki/Musl): hệ sinh thái musl và compatibility considerations.

**Mô hình ghi nhớ:** **OCI image platform quyết định Docker chọn manifest nào; ELF/PE/Mach-O và CPU ISA quyết định kernel có thể exec file nào; dynamic loader và shared libraries quyết định ứng dụng có nạp được ABI runtime hay không.** Khi gặp `no matching manifest`, xem image index; `exec format error`, xem ELF Machine/script format; `no such file` dù binary tồn tại, xem `PT_INTERP` hoặc shebang; `GLIBC_x.y not found`, xem glibc ABI; `Illegal instruction`, xem CPU feature flags. Sửa artifact và runtime đúng target, kiểm thử trên từng kiến trúc, **không dùng `--privileged`, `chmod 777` hoặc QEMU như cách thay thế chẩn đoán có bằng chứng**.
