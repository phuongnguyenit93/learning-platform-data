# Kiểm tra tính tương thích thư viện hệ thống giữa image dựng và image chạy

Một ứng dụng có thể **biên dịch thành công ở build stage** nhưng ngay khi chạy trong image cuối lại báo `No such file or directory`, `error while loading shared libraries`, `GLIBC_2.xx not found` hoặc `exec format error`. Những lỗi này thường xuất hiện khi dùng **multi-stage build**: stage đầu có đầy đủ compiler và thư viện phát triển, còn stage cuối tối giản nên **thiếu hoặc không tương thích với các thư viện mà chương trình đã liên kết**.

Bài học thuộc chương **Build đa giai đoạn** trong mô-đun Docker. Trọng tâm không chỉ là làm image nhỏ, mà là bảo đảm artifact được dựng bằng Dockerfile/BuildKit **thực sự chạy được** trong runtime image trên Docker Engine, Compose hay hệ thống điều phối. Bạn sẽ kiểm tra kiến trúc CPU, dynamic loader, các thư viện `.so`, phiên bản ABI, chuẩn `glibc`/`musl`, và xây bước xác minh vào pipeline trước khi phát hành.

**Kết quả mong đợi:** đọc được kết quả của `file`, `readelf`, `ldd`; giải thích vì sao một binary tồn tại nhưng kernel vẫn báo không tìm thấy; thiết kế Dockerfile có build stage/runtime stage tương thích; viết được một phép kiểm thử chạy trên **chính runtime filesystem** thay vì chỉ kiểm tra trên builder.

## 1. Vì sao multi-stage dễ tạo ra lỗi thư viện?

Trong multi-stage build, mỗi `FROM` bắt đầu một stage có **filesystem và tập package riêng**. Lệnh `COPY --from=build` chỉ chuyển những file được chọn, **không tự chuyển toàn bộ thư viện hệ thống của build stage** sang runtime stage.

```mermaid
flowchart TB
    SRC["Source code C/C++ / native extension"] --> BUILD["Build stage: compiler, headers, libc, libstdc++"]
    BUILD --> BIN["Artifact: /out/app"]
    BIN --> COPY["COPY --from=build"]
    COPY --> RUN["Runtime stage: /usr/local/bin/app"]
    BASE["Runtime base image: loader + shared libraries?"] --> RUN
    RUN --> CHECK{"Loader, ABI, các .so và CPU tương thích?"}
    CHECK -->|Có| OK["Tiến trình khởi động"]
    CHECK -->|Không| ERR["Lỗi loader / thiếu symbol / sai kiến trúc"]
```

Ví dụ, build stage `debian:bookworm-slim` cài `g++`, rồi compile một chương trình C++ sử dụng thư viện chuẩn:

```text
build stage
  /out/app
    cần libc.so.6
    cần libstdc++.so.6
    có thể cần libgcc_s.so.1, libm.so.6

runtime stage
  /usr/local/bin/app    <- được COPY từ stage build
  ? dynamic loader     <- tùy base runtime
  ? libc.so.6
  ? libstdc++.so.6
```

Nếu runtime stage không có loader hoặc các `.so` tương ứng, chỉ sao chép `/out/app` **không đủ**. Ngược lại, nếu chương trình thực sự là binary static tương thích nền tảng thì nhu cầu thư viện động khác đi. Không thể kết luận chỉ bằng tên file hoặc ngôn ngữ lập trình.

### Phân biệt ba lớp tương thích

| Lớp | Câu hỏi kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| **Hệ điều hành và CPU** | Binary có đúng Linux/Windows, `amd64`/`arm64`, ABI CPU không? | `exec format error` |
| **Bộ nạp và libc/ABI** | Image runtime có đúng ELF interpreter, `glibc`/`musl`, phiên bản symbol mà binary cần không? | `No such file or directory` dù file tồn tại; `GLIBC_2.xx not found` |
| **Thư viện ứng dụng** | Các `DT_NEEDED`, plugin tải bằng `dlopen`, CA/NSS/locale và dependency runtime có đủ không? | `libstdc++.so.6: cannot open shared object file`; lỗi SSL/DNS/locale |

**Dùng cùng phiên bản ngôn ngữ là chưa đủ.** Hai image có cùng Python 3.13 hay Node 24 vẫn có thể khác libc, OpenSSL, C++ runtime hoặc kiến trúc CPU.

## 2. ELF, dynamic linker và shared library hoạt động ra sao?

Trên Linux, một chương trình native thường là file định dạng **ELF**. Nó có thể được liên kết **động** hoặc **tĩnh**. Với ELF động, kernel không trực tiếp tìm mọi thư viện `.so`; nó nạp **program interpreter/dynamic loader** được khai báo trong ELF, sau đó loader xử lý các thư viện cần thiết.

```mermaid
sequenceDiagram
    participant D as Docker runtime
    participant K as Linux kernel
    participant L as Dynamic loader
    participant S as Shared libraries
    participant A as Ứng dụng
    D->>K: execve(/usr/local/bin/app)
    K->>L: Nạp ELF interpreter (PT_INTERP)
    L->>S: Tìm các DT_NEEDED và kiểm tra version
    S-->>L: libc/libstdc++/libssl... phù hợp
    L->>A: Chuyển điều khiển đến entry point
```

**Hai trường quan trọng:**

- **`PT_INTERP`**: chỉ ra đường dẫn loader mà binary yêu cầu, ví dụ đường dẫn loader của `glibc` trên x86-64 Linux.
- **`DT_NEEDED`**: liệt kê tên các thư viện động cần liên kết, thường là **SONAME** như `libc.so.6`, `libstdc++.so.6` hoặc `libssl.so.3`.

Một đường dẫn loader thông dụng ở x86-64 với glibc là `/lib64/ld-linux-x86-64.so.2`; đường dẫn này **không phổ quát** cho mọi kiến trúc hoặc libc. ARM64 glibc và Alpine/musl có đường dẫn loader khác. Đừng hardcode một đường dẫn lấy từ máy phát triển khi chưa kiểm tra target image.

### Vì sao binary có tồn tại mà lại báo “not found”?

Khi chạy một file ELF động có `PT_INTERP` trỏ đến loader **không tồn tại** trong runtime image, việc `execve` có thể thất bại với mã lỗi giống như trường hợp file thực thi không tồn tại. Một số shell hiển thị `not found` hoặc `No such file or directory`, dù `ls` cho thấy file binary có mặt.

Đây là triệu chứng thường gặp khi **copy ELF được build trên Debian/glibc sang Alpine/musl**. Binary có thể cần loader glibc trong khi Alpine mặc định sử dụng loader musl. Không nên “chữa” bằng `chmod +x` nếu quyền thực thi đã đúng; phải kiểm tra **ELF interpreter** và môi trường runtime.

### Các thư viện động còn được tìm ở đâu?

Trên glibc, loader có cơ chế tìm thư viện trong một số đường dẫn hệ thống, cấu hình linker cache và những đường dẫn được nhúng vào binary như `RPATH`/`RUNPATH`, hoặc `LD_LIBRARY_PATH` theo điều kiện áp dụng.

| Nguồn liên kết | Ví dụ | Điều cần chú ý |
| --- | --- | --- |
| SONAME trong `DT_NEEDED` | `libssl.so.3` | Cần đúng thư viện tương thích ABI, không chỉ file có tên gần giống |
| Loader path trong `PT_INTERP` | `/lib64/ld-linux-x86-64.so.2` | Phải hiện diện đúng đường dẫn và cùng hệ ABI |
| Thư viện hệ thống | `/lib/...`, `/usr/lib/...` | Đường dẫn cụ thể phụ thuộc distro/architecture |
| `RPATH`/`RUNPATH` | `$ORIGIN/../lib` | Cần đánh giá tính di động và vị trí package |
| `LD_LIBRARY_PATH` | `/opt/app/lib` | Là cấu hình ảnh hưởng tìm thư viện; lạm dụng có thể gây xung đột và rủi ro |
| Plugin được tải khi chạy | `dlopen("plugin.so", ...)` | Có thể **không xuất hiện** trong danh sách `DT_NEEDED` ban đầu |

Một chương trình liên kết thành công và `ldd` in mọi `DT_NEEDED` hợp lệ vẫn **có thể lỗi khi chạy tính năng cụ thể** vì plugin, dữ liệu timezone, CA certificate, cấu hình NSS, locale hoặc file runtime khác bị thiếu.

## 3. Những nhóm thư viện thường gây lỗi giữa build và runtime

| Nhóm | Ví dụ cần chú ý | Dấu hiệu | Cách phòng ngừa |
| --- | --- | --- | --- |
| **libc** | `glibc`, `musl` | Thiếu ELF interpreter, sai libc, `GLIBC_... not found` | Dùng base cùng họ ABI hoặc build đúng target libc |
| **C++ runtime** | `libstdc++.so.6`, `libgcc_s.so.1` | `cannot open shared object file`, `GLIBCXX_... not found` | Cài đúng runtime package và kiểm tra symbol version |
| **TLS/crypto** | `libssl.so.3`, `libcrypto.so.3` | Không tìm thấy `.so`, không khớp major ABI | Khớp phiên bản OpenSSL/package và test kết nối TLS |
| **Native extension** | Python `.so`, Node `.node`, JNI `.so` | Import/load module lỗi ở runtime | Build/test extension trên cùng target libc/CPU và runtime |
| **Thư viện ảnh/media** | `libjpeg`, `libpng`, `libvips` | Tính năng xử lý file lỗi khi chạy | Liệt kê transitive dependencies; test tính năng thật |
| **Hệ thống DNS/locale** | NSS modules, locale, timezone | Resolve hostname lỗi, định dạng ngày/giờ sai | Cấp đủ runtime data/module tương ứng |
| **CA certificates** | `ca-certificates` | HTTPS/TLS không xác thực được certificate | Chuẩn bị trust store thích hợp; không tắt xác thực TLS |

**Package build và package runtime khác nhau.** Trong Debian, package phát triển thường có suffix `-dev` và chứa header/static/symlink phục vụ compiler; package runtime cung cấp thư viện cần khi thực thi. Ví dụ, build có thể cần `libssl-dev` còn runtime cần package chứa `libssl.so.3` phù hợp với distro. Tên package chính xác phải xác minh theo bản phân phối và phiên bản đang dùng.

Đừng sao chép toàn bộ `/usr/lib` từ builder sang runtime chỉ để “cho chắc”. Việc này có thể kéo theo loader, libc, dependency và metadata không tương thích, làm image phình lớn và khiến cập nhật bảo mật khó kiểm soát.

## 4. Lab 1 — Build C++ trên Debian và chạy trong runtime Debian tương thích

Lab dùng một chương trình C++ rất nhỏ để thấy rõ sự phụ thuộc `libstdc++` và glibc. Bạn cần Docker Engine hỗ trợ Linux container, mạng để tải image/package, và BuildKit/Buildx nếu dùng các lệnh `docker buildx`. Các file trong lab do bạn tự tạo trong một thư mục trống.

### Bước 1. Tạo mã nguồn C++

Thư mục:

```text
abi-compat-lab/
├── Dockerfile
├── main.cpp
└── .dockerignore
```

File `main.cpp`:

```cpp
#include <iostream>
#include <numeric>
#include <vector>

int main() {
    const std::vector<int> values{1, 2, 3};
    std::cout << "sum=" << std::accumulate(values.begin(), values.end(), 0)
              << '\n';
    return 0;
}
```

File `.dockerignore`:

```dockerignore
.git
build/
out/
*.log
.env
.env.*
```

### Bước 2. Viết Dockerfile đa giai đoạn

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        g++ binutils file \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY main.cpp .

RUN mkdir -p /out \
    && g++ -O2 -std=c++17 -o /out/app main.cpp \
    && file /out/app \
    && readelf -l /out/app | grep 'interpreter' \
    && readelf -d /out/app | grep 'NEEDED' \
    && ldd /out/app

FROM debian:bookworm-slim AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /out/app /usr/local/bin/app
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/app"]

# Stage kiểm thử tùy chọn; không phải runtime image phát hành.
FROM runtime AS verify
RUN /usr/local/bin/app
```

**Vì sao chọn cùng Debian bookworm?**

- Stage `build` có `g++`, header, linker và công cụ kiểm tra.
- Stage `runtime` sử dụng cùng **họ bản phát hành hệ điều hành** và chỉ cài `libstdc++6` cùng chứng chỉ CA cho ứng dụng thực tế cần HTTPS; runtime không cần compiler.
- Dynamic loader và glibc do base runtime cung cấp thuộc hệ Debian bookworm. Điều này giảm rủi ro lệch ABI so với việc tùy tiện chuyển sang Alpine.
- `COPY --from=build` chỉ mang executable, không mang cả toolchain.
- `USER 65532:65532` chạy tiến trình bằng UID/GID không đặc quyền; chương trình minh họa chỉ ghi ra stdout, không cần ghi filesystem.
- Stage `verify` **thực thi binary trên chính filesystem và package của runtime stage**. Nếu loader/thư viện thiếu, build target `verify` sẽ thất bại ngay tại lệnh `RUN`.

**Giới hạn:** cùng codename distro là điểm khởi đầu tốt nhưng **không phải chứng minh đủ** cho mọi native dependency. Nếu bạn cài thêm thư viện từ repository ngoài, dùng custom linker flags, plugin hoặc runtime asset riêng thì phải kiểm tra thêm.

### Bước 3. Build runtime image và chạy thật

Từ thư mục `abi-compat-lab`:

```bash
docker buildx build --progress=plain --target runtime \
  --load -t abi-lab:good .

docker run --rm abi-lab:good
```

Đầu ra của ứng dụng:

```text
sum=6
```

Lệnh build hiển thị kết quả `file`, `readelf` và `ldd` trong phần build stage. **Dòng chính xác phụ thuộc kiến trúc**: trên x86-64 Linux có thể có interpreter của glibc dành cho x86-64, còn ARM64 sẽ có đường dẫn khác.

### Bước 4. Thực thi stage xác minh

```bash
docker buildx build --progress=plain --target verify \
  --load -t abi-lab:verified .
```

Với cách viết này, `RUN /usr/local/bin/app` là phép kiểm tra **gắn vào quá trình build**. Nó phải khởi động binary trong stage bắt nguồn từ `runtime` và in `sum=6`. Một phép kiểm tra chỉ chạy executable ở build stage **không phát hiện** trường hợp final stage thiếu thư viện.

**Không được bỏ kiểm tra runtime chỉ vì stage `build` chạy được `ldd /out/app`.** `ldd` trong builder kiểm tra **bộ thư viện ở builder**, chưa chứng minh runtime image có đủ chúng.

### Bước 5. Quan sát cấu hình image cuối

```bash
docker image inspect --format \
  'OS={{.Os}} ARCH={{.Architecture}} USER={{.Config.User}}' \
  abi-lab:good

docker image history abi-lab:good
```

`docker image inspect` giúp xác định target OS/architecture và user. `docker image history` giúp kiểm tra nguồn gốc các layer của image cuối. Tuy nhiên, các lệnh này **không thay thế** việc kiểm tra ELF và chạy thử ứng dụng.

## 5. Đọc `file`, `readelf` và `ldd` chính xác

### 5.1. `file`: dạng thực thi và CPU

```bash
file /out/app
```

Output có thể mô tả:

```text
ELF 64-bit LSB pie executable, x86-64, dynamically linked, ...
```

Những thông tin cần đọc: `ELF`, 32/64 bit, kiến trúc, `dynamically linked`/`statically linked`. Kết quả có thể khác nếu build ARM64 hoặc compiler/linker chọn định dạng khác.

### 5.2. `readelf -l`: đường dẫn ELF interpreter

```bash
readelf -l /out/app | grep 'interpreter'
```

Ví dụ một dòng có `Requesting program interpreter: /lib64/ld-linux-x86-64.so.2`. Đây là đường dẫn **kernel cần để khởi động binary động**, vì vậy phải đối chiếu với runtime image.

**Nếu không thấy `INTERP`**, binary có thể là static hoặc thuộc loại ELF khác; hãy xem toàn bộ `readelf -l` và `file` thay vì kết luận chỉ từ một lệnh `grep`.

### 5.3. `readelf -d`: những thư viện trực tiếp cần liên kết

```bash
readelf -d /out/app | grep 'NEEDED'
```

Ví dụ:

```text
Shared library: [libstdc++.so.6]
Shared library: [libc.so.6]
```

Danh sách thực tế có thể bao gồm thêm `libm.so.6`, `libgcc_s.so.1` tùy compiler, kiến trúc và linker. Đây là các **dependency trực tiếp** của binary, chưa nhất thiết liệt kê toàn bộ thư viện của dependency theo chuỗi.

### 5.4. `ldd`: cách thư viện được giải quyết trong một môi trường

```bash
ldd /out/app
ldd -v /out/app
```

`ldd` hiển thị cách các library dependency được giải quyết trong **môi trường đang thực thi lệnh**. Nếu thấy `libexample.so.1 => not found`, môi trường đó chưa giải quyết được một dependency. `ldd -v` có thể bổ sung thông tin symbol version.

**Lưu ý bảo mật:** chỉ sử dụng `ldd` trên binary **tin cậy** trong môi trường cô lập và được phép kiểm tra. Với binary chưa rõ nguồn gốc, ưu tiên cách phân tích tĩnh như `readelf -l`, `readelf -d`, `readelf --version-info` hoặc `objdump -p`, vì một số cơ chế hoặc triển khai của `ldd` có thể liên quan tới việc thực thi mã. Không chạy binary lạ trên host chỉ để điều tra thư viện.

### 5.5. `objdump` và symbol versions

```bash
objdump -p /out/app | grep -E 'NEEDED|RPATH|RUNPATH'
readelf --version-info /out/app
```

Với một chương trình glibc hoặc C++ thường có các chuỗi version liên quan:

```text
GLIBC_2.xx
GLIBCXX_3.4.xx
CXXABI_1.x
```

Các chuỗi trên là **ví dụ định dạng**, không phải yêu cầu phiên bản cố định cho mọi build. Khi runtime báo `GLIBC_2.xx not found` hoặc `GLIBCXX_3.4.xx not found`, cần kiểm tra bản thư viện trong runtime có **xuất khẩu phiên bản symbol** mà chương trình yêu cầu hay không.

**Không dựa vào tên `libstdc++.so.6` để bảo đảm đủ version.** Hai bản khác nhau cùng có SONAME `libstdc++.so.6` nhưng không nhất thiết hỗ trợ cùng tập symbol `GLIBCXX_*`.

## 6. Lab 2 — Cố ý chuyển từ Debian/glibc sang Alpine/musl

Alpine Linux dùng **musl libc** thay cho glibc. Một binary liên kết động theo glibc, được build trong Debian, không tự chuyển thành binary dùng musl chỉ vì bạn copy sang Alpine. Đây là một ví dụ rõ ràng về **khác hệ ABI** giữa build và runtime.

Trong **cùng Dockerfile Lab 1**, thêm một stage độc lập sau `verify`:

```dockerfile
# Stage cố ý sai để học cách chẩn đoán.
FROM alpine:3.23 AS mismatched
COPY --from=build /out/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Build:

```bash
docker buildx build --progress=plain --target mismatched \
  --load -t abi-lab:wrong-libc .

docker run --rm abi-lab:wrong-libc
```

Build image có thể **thành công**, nhưng lệnh `docker run` được kỳ vọng **không khởi động được binary glibc** trong Alpine mặc định. Thông báo có thể giống `No such file or directory`, `not found` hoặc một lỗi loader khác, tùy platform và runtime. Đây là hành vi mong đợi của bài lab, không phải Docker đã xóa file.

Để chứng minh binary thực sự có mặt:

```bash
docker run --rm --entrypoint /bin/sh abi-lab:wrong-libc \
  -c 'ls -l /usr/local/bin/app'
```

Lệnh trên dùng shell của Alpine để **chỉ kiểm tra sự hiện diện của file**, không cần chạy binary C++. Bạn có thể thấy file vẫn tồn tại và có quyền thực thi.

### Nguyên nhân gốc

```text
Build (Debian/glibc):
  /usr/local/bin/app
    PT_INTERP -> loader glibc
    DT_NEEDED -> libc.so.6, libstdc++.so.6, ...

Runtime (Alpine/musl):
  /usr/local/bin/app    [đã COPY thành công]
  loader glibc          [không mặc định có]
  các .so glibc         [không mặc định có]
```

Đây là trường hợp **đóng gói artifact không khớp runtime ABI**, không phải lỗi build cache, thiếu cờ `--platform` hay lỗi permission thông thường.

### Ba hướng sửa có cơ sở

| Hướng | Khi nào phù hợp | Điều phải kiểm chứng |
| --- | --- | --- |
| **Giữ runtime Debian cùng họ với builder** | Binary đã build cho glibc, cần độ tương thích cao | Đủ package runtime, version symbol, CA/NSS và chạy thật |
| **Build bằng Alpine toolchain cho musl** | Chủ đích dùng Alpine runtime | Tất cả native dependency tương thích musl, test runtime |
| **Dùng artifact static phù hợp** | Ứng dụng/toolchain hỗ trợ static linking đáng tin cậy | Thực sự không phụ thuộc shared lib cần copy, đúng CPU và runtime data |

Không nên mặc định khắc phục bằng cách copy `libc.so.6` và loader từ Debian sang Alpine hoặc đặt symlink giả cho tên `.so`. Một sự “vá” khiến lỗi đầu tiên biến mất có thể dẫn tới xung đột symbol, NSS, DNS, TLS hoặc ABI về sau.

### Ví dụ build C++ trực tiếp trên Alpine

Nếu muốn chạy trên Alpine, nên tạo **một build stage Alpine tương thích**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS musl-build
RUN apk add --no-cache g++ binutils
WORKDIR /src
COPY main.cpp .
RUN mkdir -p /out \
    && g++ -O2 -std=c++17 -o /out/app main.cpp

FROM alpine:3.23 AS musl-runtime
RUN apk add --no-cache libstdc++
COPY --from=musl-build /out/app /usr/local/bin/app
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/app"]
```

Ghi mẫu vào **Dockerfile riêng** hoặc đặt trong Dockerfile của lab với tên stage không xung đột, rồi build `--target musl-runtime`. Với cấu hình này, compiler và runtime cùng sử dụng hệ libc của Alpine/musl, giảm lỗi do khác ABI.

**Chú ý:** `g++` vẫn cần libstdc++ và những dependency tương ứng; `apk add libstdc++` trong runtime xử lý một phần phổ biến của C++ dynamic linking, không bảo đảm mọi chương trình C++ tùy ý đều đủ dependency.

## 7. Phiên bản glibc, GLIBCXX và CXXABI: cùng tên thư viện chưa đủ

Khác biệt không chỉ giữa Debian và Alpine. **Hai image đều dùng glibc** nhưng có thể chứa các phiên bản glibc và libstdc++ khác nhau.

Ví dụ:

- Build stage dùng distro/compiler mới, binary phụ thuộc một symbol `GLIBC_2.xx` chỉ có ở glibc mới.
- Runtime stage dùng distro cũ hơn, có `libc.so.6` nhưng chưa cung cấp version symbol đó.
- Dynamic loader tìm đúng file `libc.so.6`, nhưng từ chối tải vì **không thỏa mãn yêu cầu phiên bản**.

Thông báo thường có dạng:

```text
/usr/local/bin/app: /lib/.../libc.so.6:
version 'GLIBC_2.xx' not found (required by /usr/local/bin/app)
```

Tương tự, với C++:

```text
version 'GLIBCXX_3.4.xx' not found
version 'CXXABI_1.x' not found
```

Đây là **placeholder mô tả kiểu lỗi**, không phải yêu cầu phải có chính xác những phiên bản đó trong tất cả distro.

### Quy trình kiểm tra phiên bản

Trong build stage hoặc debug image có `binutils`:

```bash
readelf --version-info /out/app
objdump -T /out/app | grep -E 'GLIBC_|GLIBCXX_|CXXABI_'
```

Đối chiếu runtime library **trên chính image đích** bằng các công cụ và package phù hợp:

```bash
# Với runtime Debian có shell và các lệnh hệ thống tương ứng:
getconf GNU_LIBC_VERSION

# Xem package đã cài nếu image có dpkg:
dpkg-query -W libc6 libstdc++6
```

`getconf`/`dpkg-query` không nhất thiết tồn tại trong distroless, scratch hoặc image tối giản. Kiểm tra bằng **debug stage có cùng base runtime** hoặc SBOM/package metadata đáng tin cậy, rồi vẫn chạy smoke test trong image đích.

Không nên xác minh tương thích bằng việc chỉ so sánh **số phiên bản package**. Cần xem ABI/symbol và kiểm thử những tính năng của ứng dụng thực sự sử dụng dependency.

### Chiến lược builder/runtime hợp lý

| Builder | Runtime | Rủi ro tổng quan | Khuyến nghị |
| --- | --- | --- | --- |
| Debian bookworm | Debian bookworm-slim | Thường thấp nếu cùng nguồn package/ABI | Bắt đầu từ cặp tương đồng; cài runtime deps rõ ràng |
| Ubuntu 24.04 | Ubuntu 24.04 minimal | Thường thấp nếu package tương ứng | Kiểm tra package/runtime symbols và smoke test |
| Debian mới hơn | Debian cũ hơn | Có thể thiếu symbol `GLIBC_*`, `GLIBCXX_*` | Tránh giả định tương thích ngược; build cho baseline runtime mong muốn |
| Debian/glibc | Alpine/musl | Khác họ libc/loader | Build lại cho musl hoặc đổi runtime sang glibc |
| Alpine/musl | Debian/glibc | Binary/loader musl không được cung cấp sẵn | Đừng trộn; dùng cặp cùng ABI |
| Builder AMD64 | Runtime ARM64 | Sai architecture nếu artifact không cross-compile | Chỉ định đúng target platform, xác minh binary, chạy test nền tảng đích |

**Không có quy tắc “builder cũ luôn chạy trên runtime mới” cho mọi package.** Dù glibc có các cam kết tương thích ABI, native dependency có thể còn phụ thuộc thư viện khác, đường dẫn loader, tính năng CPU, kernel hoặc dữ liệu môi trường.

## 8. Thư viện tải động lúc chạy: lỗ hổng của phép kiểm tra `ldd` đơn giản

Một số dependency chỉ được yêu cầu **khi ứng dụng đi vào một nhánh chức năng cụ thể**, ví dụ:

- Python import một native extension `.so`.
- Node.js nạp một addon `.node`.
- JVM dùng JNI để gọi thư viện native.
- Ứng dụng tải plugin bằng `dlopen` hoặc FFI.
- Một thư viện C++ tải bộ mã hóa ảnh, codec hoặc crypto engine theo cấu hình.

Các module này có thể **không nằm trong `DT_NEEDED` của executable chính**. Vì vậy:

```text
ldd /usr/local/bin/app            -> tất cả đều giải quyết được
ứng dụng chạy endpoint /healthz   -> thành công
ứng dụng xử lý upload ảnh         -> lỗi thiếu libvips.so / plugin
```

Điều này không mâu thuẫn: phép kiểm tra `ldd` ban đầu chỉ theo dependency từ đối tượng được kiểm tra. Khi một module được tải muộn, loader giải quyết những dependency riêng của module đó.

### Cách kiểm tra có hệ thống

1. **Liệt kê executable và native module:** `*.so`, `*.node`, `*.pyd` (cho Windows) và plugin được cấu hình.
2. **Kiểm tra `DT_NEEDED` của từng ELF quan trọng** trong build/debug stage:

   ```bash
   readelf -d /path/to/native/module.so | grep NEEDED
   ```

3. **Chạy kiểm thử thực tế trên runtime image**, kích hoạt tính năng cần module ấy.
4. Nếu cần chẩn đoán loader glibc, dùng `LD_DEBUG=libs,versions` trong môi trường debug **được kiểm soát** để biết loader tìm library/symbol ra sao. Đầu ra có thể dài hoặc lộ tên đường dẫn; không bật tràn lan trên production.
5. Đối chiếu SBOM, phiên bản package và log của ứng dụng để bảo đảm dependency native không bị loại khỏi final stage.

Với native addon, **cùng thư viện nhưng khác CPU hoặc libc cũng không dùng chung artifact được**. Không copy `node_modules` hoặc Python virtualenv có extension build trên một nền tảng sang image của nền tảng khác khi chưa xác minh tính tương thích.

## 9. Go, Rust, Node.js, Python và Java: những trường hợp hay gặp

### 9.1. Go: `CGO_ENABLED=0` không phải “chạy được mọi nơi”

Một chương trình Go thuần có thể build với:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
WORKDIR /src
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/app

FROM scratch
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
```

Trong một số dự án Go thuần, cấu hình này tạo binary không cần dynamic C library của image đích. Nhưng **`CGO_ENABLED=0` không làm mọi chương trình tương thích với mọi OS/CPU**, không cung cấp CA certificates, dữ liệu timezone, tài nguyên web hoặc mọi file runtime mà ứng dụng cần. Cũng không nên khẳng định binary hoàn toàn static nếu chưa xem `file` và `readelf`.

Nếu Go dùng **CGO**, build stage có thể liên kết với glibc/musl và thư viện native; lúc đó phải kiểm tra theo cùng quy trình như C/C++.

### 9.2. Rust: target GNU và target musl khác nhau

Rust trên Linux có thể dùng các target như `x86_64-unknown-linux-gnu` và `x86_64-unknown-linux-musl`. Hai binary có thể cùng chạy trên x86-64 nhưng **khác libc/ABI và chiến lược liên kết**. Không chuyển một binary GNU dynamic sang Alpine mặc định rồi giả định nó sẽ chạy.

Khi cần runtime scratch/distroless tối giản, cần kiểm tra target, dependency native, `file`, `readelf` và khả năng chạy thật. Nếu dùng crate liên kết OpenSSL hoặc C library, bài toán ABI vẫn còn.

### 9.3. Node.js: addon native và bản phân phối base image

Một Dockerfile có build stage `node:24-bookworm` và runtime stage `node:24-alpine` có thể khiến một số `node_modules` chứa binary native không tương thích vì **glibc/musl khác nhau**. Không dùng câu “cùng Node 24 là an toàn” để đánh giá.

Mẫu phù hợp hơn là dùng **cùng họ Debian** giữa build và runtime, ví dụ `node:24-bookworm` và `node:24-bookworm-slim`, hoặc cài lại production dependency **trong một stage cùng họ ABI với runtime**. Sau đó kiểm thử những route thực sự sử dụng addon native.

### 9.4. Python: wheels và extension `.so`

Python package có thể chứa wheel native nhắm tới **manylinux** (glibc) hoặc **musllinux** (musl), kiến trúc CPU và ABI Python tương ứng. Copy virtualenv từ Python Debian sang Alpine không bảo đảm import thành công; ngoài libc, còn có thể lệch Python ABI và đường dẫn môi trường ảo.

Lựa chọn thông thường: dùng builder/runtime cùng họ distro, cài package phù hợp target runtime, kiểm tra import extension và những tính năng cần dependency native bằng test trong image cuối.

### 9.5. Java: JAR di động không có nghĩa mọi dependency đều di động

JAR bytecode có thể chạy trên nhiều nền tảng có JVM tương thích, nhưng nếu ứng dụng dùng JNI, driver native, font, audio/video codec hoặc SSL provider native, **thư viện hệ thống của runtime image** vẫn quan trọng. Bản `jre` tối giản có thể thiếu package mà chương trình Java thực tế cần. Với `jlink`, cần lựa chọn đúng module Java, nhưng việc đó không loại bỏ dependency native của JVM/ứng dụng.

## 10. Image tối giản, distroless và scratch: kiểm tra mà không cài shell vào production

Image tối giản giúp giảm kích thước và bề mặt phần mềm, nhưng việc thiếu shell hoặc tool không chứng minh image có lỗi. **Distroless** và `scratch` có thể **không chứa `sh`, `bash`, `ldd`, `readelf`, `curl` hay package manager**.

| Runtime base | Ưu điểm | Rủi ro cần xử lý |
| --- | --- | --- |
| Debian/Ubuntu slim | Dễ cài runtime package, tương thích với toolchain cùng họ | Vẫn cần cập nhật lỗ hổng và quản lý package |
| Alpine | Nhỏ, dùng musl | Không tương thích mặc định với glibc-linked binary |
| Distroless glibc-based | Giảm công cụ không cần cho runtime | Khó debug bên trong, phải chọn đúng biến thể có C/C++ runtime |
| `scratch` | Không mang userspace mặc định | Binary động thường không chạy nếu thiếu loader/.so; thiếu CA/NSS/timezone khi cần |

**Không dùng `FROM scratch` chỉ vì đã viết `COPY --from=build /out/app /app`.** Với binary động, scratch không tự có loader, libc và các package runtime. Muốn dùng scratch, cần một binary/thư viện và tập dữ liệu runtime được thiết kế phù hợp, hoặc chuyển sang image tối giản có runtime ABI cần thiết.

### Mẫu image distroless C++ khi cần

Một khả năng là dùng **base distroless dành cho C/C++** cùng thế hệ Debian với builder, chẳng hạn biến thể Debian 12 hỗ trợ C++ runtime:

```dockerfile
# Gợi ý cấu trúc: cần xác minh tag, digest, CPU và dependency thực tế.
FROM debian:bookworm-slim AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY main.cpp .
RUN g++ -O2 -o /out-app main.cpp

FROM gcr.io/distroless/cc-debian12:nonroot AS runtime
COPY --from=build /out-app /app
ENTRYPOINT ["/app"]
```

Đây là **một lựa chọn cần kiểm chứng**, không phải đảm bảo mọi binary C++ đều chạy. Cần xem distroless image có các version `libstdc++`/glibc, CA và các dependency khác ứng dụng cần. Hãy ghim digest và kiểm tra chính sách hỗ trợ phiên bản theo tổ chức.

### Debug khi image không có shell

Nếu `docker exec CONTAINER sh` báo không tìm thấy shell, **không nên sửa image production bằng cách cài shell chỉ để debug**. Các cách thay thế:

- Build một **debug/test stage** có cùng runtime base hoặc bộ package tương thích, kèm `readelf`/`file`/`ldd` phù hợp.
- Dùng `docker image inspect`, `docker logs`, `docker cp` khi thích hợp, để xem metadata/log và lấy file phục vụ điều tra.
- Chạy smoke test trên final image qua chính `ENTRYPOINT`; không cần shell.
- Dùng debugger hoặc biến thể image `debug` được nhà cung cấp hỗ trợ **trong môi trường kiểm thử**, kiểm tra tag tương ứng trước khi dùng.
- Trên Kubernetes, có thể dùng công cụ debug được nền tảng hỗ trợ, nhưng không mặc định công cụ đó nhìn thấy toàn bộ filesystem/dependency trong container gốc.

**Cảnh báo:** `ldd` chạy trong một debug image khác distro có thể đang dùng loader/thư viện của debug image, không phải runtime image thật. Phân tích tĩnh binary và kiểm tra **final runtime image** vẫn là hai bước cần có.

## 11. Kiểm tra platform khi multi-stage build chạy trên nhiều CPU

Sự tương thích thư viện còn phụ thuộc kiến trúc:

```text
linux/amd64   -> ELF x86-64, loader và .so x86-64
linux/arm64   -> ELF AArch64, loader và .so AArch64
linux/arm/v7  -> ELF ARM 32-bit, không phải arm64
```

Nếu CI trên runner AMD64 build rồi copy binary đó vào image đánh dấu `linux/arm64`, Docker có thể chọn đúng manifest ARM64 nhưng binary vẫn sai kiến trúc, gây `exec format error`.

Một mẫu Dockerfile Go cross-compile có:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25 AS build
ARG TARGETOS
ARG TARGETARCH
RUN echo "target=$TARGETOS/$TARGETARCH"
```

`BUILDPLATFORM` xác định môi trường chạy compiler, còn `TARGETOS`/`TARGETARCH` xác định output cần tạo. Với C/C++ hoặc Rust có native dependency, cross-compile đòi hỏi toolchain/sysroot và thư viện **đúng target**, không chỉ thay biến môi trường.

### Quy trình kiểm tra với Buildx

```bash
docker buildx ls
docker buildx inspect

# Khi builder hỗ trợ platform đã chọn:
docker buildx build --platform linux/amd64 \
  --target runtime --load -t abi-lab:amd64 .
```

Kiểm tra trong build stage:

```bash
file /out/app
readelf -h /out/app
readelf -l /out/app
readelf -d /out/app
```

Ở `readelf -h`, trường `Machine` giúp xác định kiến trúc ELF. Ở `file`, kiểm tra định dạng/kiến trúc/loại liên kết; ở `readelf -l/-d`, kiểm tra loader và dependency.

Muốn chứng minh bản `linux/arm64` chạy ổn, tốt nhất **chạy test trên node ARM64 thật** hoặc môi trường emulation được cấu hình đúng; một build thành công dưới cross-compiler không đủ chứng minh hành vi runtime.

## 12. Đưa compatibility check vào Dockerfile và CI

### 12.1. Build target riêng để kiểm tra runtime

Mẫu ở Lab 1 đã có stage:

```dockerfile
FROM runtime AS verify
RUN /usr/local/bin/app
```

Có thể gọi stage đó trước khi publish image:

```bash
docker buildx build --progress=plain --target verify .
docker buildx build --progress=plain --target runtime \
  --load -t abi-lab:good .
docker run --rm abi-lab:good
```

Lệnh đầu chỉ xây target `verify`; nếu binary thất bại khi khởi động trong runtime filesystem, bước build này sẽ báo lỗi. Với runtime thực tế không có shell, hãy dùng **exec form** của `RUN` (theo Dockerfile frontend hỗ trợ) hoặc tổ chức một stage test tương thích để không phụ thuộc `/bin/sh` của final image.

Trong ví dụ Lab 1, runtime là Debian slim nên chạy lệnh shell-form `RUN` vẫn dùng được. Nếu đổi sang distroless mà giữ `RUN /usr/local/bin/app`, build stage verify **có thể thất bại vì thiếu `/bin/sh`**, dù binary tự chạy được. Lúc đó dùng cú pháp:

```dockerfile
FROM runtime AS verify
RUN ["/usr/local/bin/app"]
```

Lệnh `RUN` exec form gọi trực tiếp binary, không yêu cầu shell; bản thân chương trình vẫn phải có khả năng thực thi khi build stage verify chạy.

### 12.2. Kiểm tra tập dependency trên builder rồi chạy thật trên runtime

Pipeline hợp lý cần **cả hai**:

| Loại kiểm tra | Nơi thực hiện | Bắt được lỗi nào? | Không bắt được gì nếu đứng riêng? |
| --- | --- | --- | --- |
| `file`, `readelf`, `objdump` | Build/debug stage | ELF, CPU, interpreter, NEEDED, version requirements | Chưa chứng minh runtime có thư viện cần thiết |
| `ldd` trên binary tin cậy | Môi trường có loader và libs tương ứng | Cách giải quyết thư viện trong môi trường đó | Không đủ cho plugin tải muộn và runtime khác |
| Smoke test trên runtime stage | Image cuối và đúng platform | Thiếu loader/.so, lỗi start-up | Không chứng minh mọi nhánh tính năng đều chạy được |
| Integration test chức năng | Runtime image + dependencies thật/giả lập | Native plugin, TLS, DNS, database client | Không bao phủ hết hành vi nếu bộ test còn thiếu |
| SBOM/vulnerability scan | Artifact đã phát hành, từng platform | Package đang có và lỗ hổng đã biết | Không bảo đảm ABI hoặc chức năng chạy đúng |

### 12.3. Ví dụ quy trình CI tối thiểu

```bash
# 1) Build và kiểm tra chính filesystem runtime:
docker buildx build --progress=plain --target verify .

# 2) Build image cần phát hành:
docker buildx build --progress=plain --target runtime \
  --load -t abi-lab:candidate .

# 3) Smoke test container thực:
docker run --rm abi-lab:candidate

# 4) Chỉ sau khi pass mới tag/push theo quy trình phát hành.
```

Trong môi trường build đa nền tảng, bước kiểm thử phải được chạy trên platform tương ứng; runner không có QEMU/native CPU thích hợp có thể không thực hiện được `RUN` của target. Khi đó cần tổ chức matrix runner hoặc phân tách build và kiểm thử trên node đích.

**Không xem việc Buildx push thành công là bằng chứng ABI đã đúng.** Registry lưu artifact theo manifest và digest, còn quá trình nạp thư viện chỉ được xác minh khi binary được chạy trong runtime phù hợp.

## 13. Tác động của thư viện hệ thống tới bảo mật chuỗi cung ứng

Các runtime library không chỉ ảnh hưởng khả năng chạy, mà còn là một phần của **bề mặt tấn công** và cập nhật bảo mật:

1. **Chọn image nền có nguồn tin cậy:** dùng base image được duy trì, ghim digest khi cần tái lập, theo dõi bản vá và thời hạn hỗ trợ.
2. **Cài đúng package runtime:** chỉ những package cần thiết, nhưng không loại thư viện chỉ để ép image nhỏ mà làm hệ thống lỗi.
3. **Không copy bừa thư viện từ builder:** dễ mang theo version không khớp, package ngoài kiểm soát hoặc dependency không được cập nhật.
4. **Kiểm tra từng architecture:** các biến thể image có thể khác nhau về package/native binary; kiểm thử và quét theo platform.
5. **Quản lý CA/trust store:** nếu ứng dụng gọi HTTPS, cần CA tương ứng; không tắt xác minh chứng chỉ để “chữa lỗi” do thiếu CA.
6. **Ưu tiên non-root và mount phù hợp:** cơ chế filesystem read-only, user không đặc quyền và giới hạn quyền vẫn cần áp dụng độc lập với ABI.
7. **Ghi nhận chứng cứ:** lưu digest image, phiên bản package, kết quả kiểm tra ELF/smoke test trong pipeline để đối chiếu khi có lỗi sản xuất.

Nếu dự án yêu cầu image tối giản, hãy giảm **những thành phần không cần thiết**, không phải loại bỏ mọi runtime library. Một image nhỏ nhưng không load được chương trình là artifact không dùng được.

## 14. Quy trình chẩn đoán lỗi thư viện trong production

Giả sử service triển khai xong nhưng restart liên tục. Hãy đi theo thứ tự:

### Bước 1. Xác định đúng container, image và nền tảng

```bash
docker context show
docker ps -a
docker inspect --format \
  'image={{.Image}} status={{.State.Status}} exit={{.State.ExitCode}}' \
  CONTAINER
docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE
```

Nếu đang dùng Compose, xác nhận tên project/service/container, tag/digest đã triển khai và có tái tạo container sau khi thay image không. Nếu service chạy trên Kubernetes, đối chiếu node OS/CPU với image manifest và container logs/events.

### Bước 2. Đọc lỗi khởi động

```bash
docker logs --tail 100 CONTAINER
```

Nếu container không khởi động nổi do loader, log ứng dụng có thể **trống**; thông báo runtime/daemon hoặc event triển khai mới chứa nguyên nhân. Không dùng log trống để kết luận lỗi mạng hoặc ứng dụng không sinh log.

### Bước 3. Phân loại lỗi trước khi sửa

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm tra |
| --- | --- | --- |
| `exec format error` | Sai CPU/OS, executable không đúng format, script thiếu shebang phù hợp | `file`, `readelf -h`, image platform, ENTRYPOINT |
| `not found` dù `ls` thấy binary | Loader trong `PT_INTERP` không có trong runtime | `readelf -l`, kiểm tra loader path trong image |
| `libstdc++.so.6: cannot open shared object file` | Thiếu runtime C++ library | `readelf -d`, kiểm tra package trong runtime |
| `libssl.so.3: cannot open shared object file` | Thiếu hoặc sai phiên bản OpenSSL runtime | So sánh `DT_NEEDED` và package/runtime library |
| `GLIBC_2.xx not found` | glibc runtime thiếu required symbol version | `readelf --version-info`, đối chiếu glibc runtime |
| `GLIBCXX_3.4.xx not found` | `libstdc++` runtime cũ/không phù hợp | Symbol versions và runtime package |
| `Permission denied` | File không có execute bit, filesystem mount noexec hoặc user không đủ quyền | `ls -l`, USER, mount options, security policy |
| Import Python addon/Node native module thất bại | Thiếu `.so` của extension hoặc sai ABI/architecture | Kiểm tra extension ELF và test import ngay trong image cuối |
| HTTPS lỗi chứng chỉ | Thiếu CA/trust store hoặc đồng hồ/cấu hình TLS sai | Kiểm tra CA package, trust store và test HTTPS |
| App chạy ở `/healthz` nhưng chức năng khác lỗi | Plugin/codec/library tải động ở đường chạy khác | Integration tests, `LD_DEBUG` có kiểm soát |

### Bước 4. Đối chiếu artifact với runtime thật

Trên binary tin cậy lấy từ build stage, dùng:

```bash
file /out/app
readelf -h /out/app
readelf -l /out/app
readelf -d /out/app
readelf --version-info /out/app
```

Sau đó đối chiếu **các thư viện trong final image**, không chỉ những thư viện có sẵn trên host CI. Một debug stage dùng **chính runtime base** có thể giúp xem package version. Nếu final image không có shell, hãy kiểm tra bằng debug tooling ở môi trường riêng hoặc chạy entrypoint trong container để khẳng định cuối cùng.

### Bước 5. Chọn cách sửa đúng nguồn gốc

- **Thiếu package runtime:** cài package runtime được hỗ trợ trong final stage, rồi rebuild/test; không nhất thiết mang toàn bộ toolchain.
- **Khác glibc/musl:** chọn cặp build/runtime cùng ABI hoặc biên dịch lại theo libc đích.
- **Lệch phiên bản symbol:** build theo **baseline runtime** thích hợp hoặc cập nhật runtime base và dependency có kiểm soát.
- **Sai kiến trúc:** biên dịch lại cho `TARGETARCH`, xác minh ELF và chạy test trên platform đích.
- **Thiếu plugin/nonnative data:** bổ sung những module, CA, timezone, locale hoặc asset thực sự cần; test nhánh chức năng.
- **Build không tái lập:** ghim dependency, quản lý Dockerfile/lockfile và digest image, lưu chứng cứ kiểm tra trong CI.

Không “sửa nóng” bằng cách thay thư viện bên trong container production rồi để đó. Khi container bị tạo lại, thay đổi ở writable layer có thể mất; hướng sửa phải đi vào **Dockerfile, dependency manifest và pipeline phát hành**.

## 15. Bài tập thực hành mở rộng

### Bài tập A — Thêm một dependency động

Sửa chương trình Lab 1 để dùng một thư viện C/C++ có package runtime riêng, ví dụ OpenSSL hoặc thư viện xử lý ảnh. Xác định:

1. Package header/development cần trong build stage.
2. SONAME xuất hiện trong `readelf -d`.
3. Runtime package cần trong final stage.
4. Phép kiểm thử gọi tính năng thật, không chỉ `main()` in một chuỗi.

Không chọn package ngẫu nhiên chỉ để làm `ldd` in dài hơn; mục đích là ánh xạ **build dependency → dynamic dependency → runtime package**.

### Bài tập B — Chuyển runtime sang image tối giản

Thử chuyển Lab 1 sang một image distroless C++ cùng họ Debian. Không cài shell vào image phát hành; kiểm tra:

- Có đúng dynamic loader và `libstdc++` không?
- Image có CA/trust store nếu tính năng sử dụng HTTPS không?
- Có cách nào build stage `verify` bằng exec form mà không cần shell?
- Có thể chạy smoke test và integration test trên image cuối không?

### Bài tập C — Ma trận hai kiến trúc

Nếu có builder và môi trường chạy phù hợp, build/test `linux/amd64` và `linux/arm64`. Với mỗi platform, ghi:

| Nội dung cần ghi | AMD64 | ARM64 |
| --- | --- | --- |
| ELF Machine (`readelf -h`) | Giá trị thực đo | Giá trị thực đo |
| Loader path (`readelf -l`) | Giá trị thực đo | Giá trị thực đo |
| DT_NEEDED | Danh sách thực | Danh sách thực |
| Phiên bản runtime package | Giá trị thực | Giá trị thực |
| Smoke test | PASS/FAIL | PASS/FAIL |
| Integration test native dependency | PASS/FAIL | PASS/FAIL |

Không điền giả kết quả của CPU chưa được kiểm thử; đây là một phần của bằng chứng bảo đảm phát hành.

## 16. Câu hỏi và đáp án tự kiểm tra

**Câu 1.** Tại sao `COPY --from=build /out/app /app` không bảo đảm binary có thể chạy trong final image?

**Câu 2.** `PT_INTERP` và `DT_NEEDED` là gì? Công cụ nào giúp quan sát từng trường?

**Câu 3.** Nếu Docker báo `No such file or directory` khi chạy `/app`, nhưng `ls -l /app` vẫn thấy file có execute bit, bạn cần kiểm tra điều gì trước?

**Câu 4.** Vì sao binary C++ build trên Debian/glibc có thể không chạy trên Alpine/musl dù hai image đều thuộc `linux/amd64`?

**Câu 5.** `libstdc++.so.6` có mặt nhưng ứng dụng báo `GLIBCXX_3.4.xx not found`. Có thể suy ra gì?

**Câu 6.** Khác nhau giữa kiểm tra `ldd` ở build stage và chạy binary ở runtime stage là gì?

**Câu 7.** Vì sao `ldd` trên executable chính không đủ để phát hiện tất cả native dependency của một ứng dụng?

**Câu 8.** Khi nào `CGO_ENABLED=0` có ích cho image `scratch`? Vì sao nó không tự giải quyết CA/timezone và CPU compatibility?

**Câu 9.** Một image distroless không có `sh`. Lệnh `RUN /app` trong verify stage thất bại. Bạn có thể dùng cách nào để tránh phụ thuộc shell?

**Câu 10.** Vì sao không nên copy toàn bộ `/usr/lib` từ builder sang runtime để chữa thiếu library?

**Câu 11.** Một ứng dụng Java chạy được các endpoint thông thường nhưng dùng chức năng xử lý ảnh lại lỗi native library. Vì sao?

**Câu 12.** Hãy mô tả checklist CI để khẳng định image chạy đúng trên cả AMD64 và ARM64.

### Gợi ý đáp án

1. `COPY` chỉ mang file được chỉ định; loader và các `.so` mà binary cần **không tự được copy**.
2. `PT_INTERP` chỉ đường dẫn loader (`readelf -l`); `DT_NEEDED` liệt kê shared library dependency (`readelf -d`).
3. Kiểm tra ELF interpreter/loader trong runtime image, đồng thời xác minh CPU, permission và loại executable.
4. Hai hệ libc có ABI và loader khác nhau; `linux/amd64` chỉ cho biết OS/kiến trúc CPU, **không chứng minh cùng libc**.
5. Có thể phiên bản `libstdc++` trong runtime không cung cấp symbol version mà binary cần; phải đối chiếu version requirements và package tương ứng.
6. `ldd` ở builder chỉ dùng các thư viện trong môi trường builder; chạy thật ở final image mới phát hiện thiếu loader/library ở runtime.
7. Plugin/native extension có thể được tải **sau lúc khởi động** bằng `dlopen`/FFI/import, không hiện trong `DT_NEEDED` của main executable.
8. Có thể bỏ dependency C động trong một số chương trình Go; nhưng runtime vẫn có thể cần dữ liệu CA/timezone, file cấu hình và binary đúng OS/CPU.
9. Dùng `RUN ["/app"]` (exec form) trong stage verify, hoặc chạy smoke test bằng `docker run` với entrypoint thực.
10. Dễ trộn phiên bản glibc/loader, mang package không kiểm soát, làm phình image và tăng rủi ro bảo mật.
11. Nhánh xử lý ảnh có thể tải thư viện native/plugin chỉ khi được gọi; smoke test sơ bộ chưa đi qua nhánh đó.
12. Build artifact đúng target, kiểm tra `file`/`readelf`, kiểm chứng runtime library cho mỗi platform, chạy smoke và integration test trên từng node, lưu digest và chứng cứ kiểm tra.

## Tài liệu tham khảo chính thức

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): sử dụng các stage riêng và `COPY --from`.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): builder, target OS/CPU, emulation và cross-compilation.
- [Docker Docs — Image variants](https://docs.docker.com/docker-hub/image-library/trusted-content/): các biến thể Debian/Alpine và lưu ý musl/glibc.
- [Docker Docs — glibc and musl compatibility](https://docs.docker.com/dhi/explore/security-concepts/glibc-musl/): so sánh runtime có glibc và musl.
- [GNU C Library — Dynamic Linker Invocation](https://sourceware.org/glibc/manual/latest/html_node/Dynamic-Linker-Invocation.html): trình nạp động và điều kiện khởi động ELF.
- [GNU C Library — Dynamic Linker Hardening](https://sourceware.org/glibc/manual/latest/html_node/Dynamic-Linker-Hardening.html): kiểm tra binary bằng `readelf`, dynamic symbols và `DT_NEEDED`.
- [GNU C Library — Dynamic Linker Environment Variables](https://sourceware.org/glibc/manual/latest/html_node/Dynamic-Linker-Environment-Variables.html): `LD_DEBUG` và các biến điều khiển loader.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `COPY --from`, `FROM`, target build.
- [Debian — Package Search](https://packages.debian.org/): xác minh đúng package chứa thư viện runtime theo bản phát hành.

**Điểm cần ghi nhớ:** multi-stage build chỉ tách **artifact** khỏi toolchain; nó **không tự giải quyết ABI**. Hãy kiểm tra binary với `file`/`readelf`, hiểu loader và `DT_NEEDED`, bảo đảm runtime có các thư viện và symbol versions tương thích, rồi **thực thi smoke/integration test trên chính runtime image** ở từng platform phải hỗ trợ. Image nhỏ chỉ có giá trị khi ứng dụng thực sự chạy đúng và có thể được cập nhật an toàn.
