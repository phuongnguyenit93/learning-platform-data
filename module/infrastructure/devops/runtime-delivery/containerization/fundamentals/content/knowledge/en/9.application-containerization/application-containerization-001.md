# Xác định runtime, thư viện hệ thống và artifact cần đóng gói

Một ứng dụng chạy được trên máy phát triển chưa chắc chạy được trong container. Image có thể thiếu runtime, dynamic linker, thư viện hệ thống, chứng chỉ CA, dữ liệu múi giờ hoặc chính artifact mà ứng dụng cần thực thi. Để chuẩn bị image đúng, cần xác định rõ **chương trình nào sẽ chạy**, **nó cần môi trường thực thi nào**, **các thư viện nào phải có ở runtime** và **những file nào cần được đưa vào image**.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói ứng dụng và cô lập tiến trình bằng image, layers, runtime, namespaces và cgroups. Bài học này tập trung vào bước chuẩn bị ứng dụng: lập danh sách runtime và dependency thực sự cần khi chạy, phân biệt chúng với công cụ chỉ cần lúc build, rồi tổ chức Dockerfile để image cuối đủ thành phần nhưng không mang theo những thứ không cần thiết.

## 1. Bốn câu hỏi trước khi viết Dockerfile

Trước khi chọn base image, hãy trả lời bốn câu hỏi:

1. **Ứng dụng được khởi chạy bằng gì?** Ví dụ: file thực thi native, JAR, script Python, ứng dụng Node.js hoặc ứng dụng .NET.
2. **Runtime nào thực thi artifact?** Ví dụ: JVM, Node.js, Python interpreter, .NET runtime hoặc không cần runtime ngôn ngữ riêng nếu binary đã tự chứa phần cần thiết.
3. **Những dependency nào cần tồn tại lúc chạy?** Có thể gồm thư viện C/C++, dynamic loader, thư viện TLS, database client library, CA certificates, timezone data, font hoặc native extension.
4. **Artifact và dữ liệu nào cần đưa vào image?** Ví dụ: binary, JAR, thư mục `dist`, production dependencies, file static, template và cấu hình mặc định.

Không nên chọn image chỉ dựa vào tên ngôn ngữ hoặc kích thước. Một ứng dụng Java vẫn có thể cần thư viện native qua JNI; một binary Go có thể cần thư viện hệ thống nếu được build với cgo; một ứng dụng Python có thể cần thư viện C mà package Python sử dụng. Hãy xác định dependency từ artifact và cách ứng dụng vận hành thực tế.

```mermaid
flowchart TD
    A[Source code và cấu hình build] --> B[Xác định artifact đầu ra]
    B --> C[Xác định runtime thực thi]
    C --> D[Phân tích dependency runtime]
    D --> E[Chọn base image và thư viện hệ thống]
    E --> F[Đóng gói artifact và file cần thiết]
    F --> G[Kiểm thử trong image runtime sạch]
    G --> H[Image sẵn sàng triển khai]
```

## 2. Phân biệt source code, artifact và runtime

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Source code | Nội dung được con người viết và dùng làm đầu vào build | `.java`, `.py`, `.js`, `.go`, `.c`, `.cpp` |
| Artifact | Kết quả build hoặc tập file được triển khai | JAR, binary ELF, thư mục `dist`, wheel, package đã biên dịch |
| Runtime | Môi trường hoặc chương trình thực thi artifact | JVM, Node.js, Python, .NET runtime, dynamic loader và thư viện liên quan |

Với một ứng dụng Java, artifact có thể là `app.jar`; runtime là JVM tương thích với bytecode và các module ứng dụng cần. Với ứng dụng C++, artifact là binary ELF; runtime có thể gồm dynamic loader, `libstdc++`, `libgcc_s`, OpenSSL hoặc thư viện native khác. Với ứng dụng frontend đã build thành static assets, runtime có thể chỉ là web server phục vụ file thay vì Node.js.

Điều quan trọng là đóng gói thứ cần thiết để **chạy artifact**, không mặc định đóng gói toàn bộ môi trường đã dùng để **tạo artifact**.

## 3. Xác định loại runtime theo ứng dụng

Hãy bắt đầu từ cách ứng dụng được khởi chạy và đầu ra build. Một dự án có thể chứa nhiều runtime, vì vậy cần xác định tiến trình thực sự sẽ chạy trong container.

### 3.1. Java và JVM

Ứng dụng Java thường được đóng gói thành JAR hoặc WAR. Nếu ứng dụng là executable JAR, lệnh khởi chạy thường có dạng:

```bash
java -jar app.jar
```

Image runtime cần có JRE hoặc một JDK có thể chạy ứng dụng, với phiên bản Java tương thích với bytecode và framework. JDK chứa công cụ phát triển như compiler và debugger; nếu container chỉ chạy JAR thì thường chỉ cần runtime Java.

Ví dụ Dockerfile đơn giản:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Nếu ứng dụng dùng JNI, driver hoặc thư viện native, cần kiểm tra thêm kiến trúc CPU, libc và các thư viện `.so` mà native component yêu cầu. Có JRE không đồng nghĩa mọi dependency native đều đã có.

### 3.2. Node.js

Ứng dụng Node.js server thường cần:

- Node.js runtime tương thích với cú pháp và API mà ứng dụng dùng.
- Artifact JavaScript hoặc thư mục build như `dist/`.
- Production dependencies được khai báo trong package manifest và lockfile.
- Native addon đã build đúng kiến trúc và ABI của Node.js/runtime nền.

Ví dụ khởi chạy server:

```bash
node dist/server.js
```

Nếu build frontend thành HTML, CSS và JavaScript tĩnh, Node.js có thể chỉ cần trong build stage. Image cuối có thể chỉ cần Nginx hoặc web server tương đương để phục vụ `dist/`.

### 3.3. Python

Ứng dụng Python thường cần Python interpreter, package runtime và các thư viện native mà package phụ thuộc. Artifact triển khai có thể là source package, wheel, virtual environment hoặc một thư mục ứng dụng đã chuẩn bị.

Ví dụ:

```bash
python -m app
```

Nếu dùng package có native extension, cần kiểm tra wheel tương thích với phiên bản Python, kiến trúc và libc của image. Wheel được build trên glibc không mặc nhiên chạy trên Alpine dùng musl. Các package như thư viện xử lý ảnh, mật mã hoặc database driver có thể cần thêm thư viện hệ thống.

### 3.4. .NET

Ứng dụng .NET có thể được publish theo kiểu framework-dependent hoặc self-contained:

- **Framework-dependent:** image runtime phải cung cấp .NET runtime tương thích.
- **Self-contained:** artifact bao gồm runtime .NET cần thiết cho ứng dụng, nhưng vẫn có thể phụ thuộc thư viện hệ thống và ABI của nền tảng.

Với framework-dependent deployment, base image thường dùng ASP.NET runtime hoặc .NET runtime tùy ứng dụng web hay worker. SDK thường chỉ cần trong build stage.

### 3.5. Go, Rust, C và C++

Các ngôn ngữ biên dịch có thể tạo binary chạy trực tiếp, nhưng không phải binary nào cũng độc lập với hệ điều hành:

- Go build không dùng cgo thường có thể tạo binary ít phụ thuộc thư viện native hơn; khi bật cgo, binary có thể phụ thuộc libc hoặc thư viện C.
- Rust có thể liên kết static hoặc dynamic tùy target và cấu hình build; crate sử dụng native library có thể tạo thêm dependency.
- C/C++ thường liên kết với dynamic library như `libstdc++`, `libgcc_s`, OpenSSL hoặc thư viện của ứng dụng.
- Binary có thể phụ thuộc dynamic loader và phiên bản glibc/musl cụ thể.

Không nên kết luận binary là static chỉ vì nó được tạo từ Go hoặc Rust. Hãy kiểm tra artifact thực tế.

## 4. Xác định artifact cần đóng gói

Artifact là đầu ra cần có để khởi chạy ứng dụng. Danh sách artifact thay đổi theo kiểu ứng dụng:

| Loại ứng dụng | Artifact thường cần trong image runtime | File có thể chỉ cần ở build stage |
|---|---|---|
| Java service | Executable JAR/WAR, runtime Java | Source `.java`, compiler, test report, build cache |
| Node.js API | File JavaScript, production dependencies, package metadata cần cho runtime | Dev dependencies, source build tool, test fixtures |
| Frontend static | Thư mục `dist` hoặc `build` | Node.js, package manager, source và bundler |
| Python service | Source/package ứng dụng, runtime dependencies, Python interpreter | Compiler, header, test tools, build backend |
| .NET service | Thư mục publish và runtime tương ứng nếu framework-dependent | SDK, source code, test assemblies |
| C/C++ service | Binary, file cấu hình không nhạy cảm và thư viện runtime | Compiler, linker, header, static analysis tool |
| Go/Rust service | Binary và dependency runtime thực tế | Toolchain, source, module cache, test binary |

Ngoài artifact chính, hãy kiểm tra ứng dụng có cần các thành phần sau không:

- File static, template, migration hoặc schema được đọc khi khởi chạy.
- File cấu hình mặc định; cấu hình theo môi trường thường nên truyền qua environment, config mount hoặc secret mount.
- CA certificates khi kết nối HTTPS hoặc dịch vụ có TLS.
- Timezone data nếu ứng dụng cần múi giờ ngoài UTC hoặc dùng cơ sở dữ liệu timezone.
- Locale data, font hoặc dữ liệu NLP nếu ứng dụng có xử lý tương ứng.
- Native plugin, codec, database client library hoặc module được nạp động.
- Script khởi tạo, entrypoint hoặc health check nếu thiết kế triển khai yêu cầu.

Không đưa secret, private key, file `.env` có credential hoặc dữ liệu môi trường phát triển vào image. Những dữ liệu đó nên được cung cấp lúc triển khai qua cơ chế quản lý cấu hình và secret phù hợp.

## 5. Phân tích dependency của binary native

Với binary Linux, cần biết nó là ELF nào, kiến trúc gì, dùng dynamic loader nào và phụ thuộc những shared library nào.

### 5.1. Kiểm tra định dạng và kiến trúc bằng `file`

Chạy trên môi trường có công cụ `file`:

```bash
file ./app
```

Ví dụ đầu ra:

```text
app: ELF 64-bit LSB pie executable, x86-64, dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2
```

Thông tin này cho biết binary là ELF 64-bit, kiến trúc x86-64, liên kết động và yêu cầu dynamic loader ở đường dẫn đã nêu. Nếu image runtime không có loader tương ứng, binary có thể báo lỗi dạng `No such file or directory` dù file executable vẫn tồn tại.

### 5.2. Kiểm tra dynamic loader và thư viện cần thiết

`readelf` có thể đọc metadata ELF:

```bash
readelf -l ./app | grep -i interpreter
readelf -d ./app | grep NEEDED
```

`INTERP` cho biết dynamic loader; các mục `NEEDED` liệt kê shared library mà binary yêu cầu trực tiếp. Ví dụ:

```text
INTERP  /lib64/ld-linux-x86-64.so.2
NEEDED  libstdc++.so.6
NEEDED  libgcc_s.so.1
NEEDED  libc.so.6
```

Đây là dependency trực tiếp. Mỗi thư viện có thể lại phụ thuộc thư viện khác, vì vậy cần phân tích cả cây dependency chứ không chỉ các mục `NEEDED` đầu tiên.

### 5.3. Dùng `ldd` với binary đáng tin cậy

Trên Linux, `ldd` hiển thị thư viện động được loader phân giải cho binary:

```bash
ldd ./app
```

Ví dụ:

```text
linux-vdso.so.1
libstdc++.so.6 => /lib/x86_64-linux-gnu/libstdc++.so.6
libgcc_s.so.1 => /lib/x86_64-linux-gnu/libgcc_s.so.1
libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6
```

Nếu thấy `not found`, image hoặc môi trường kiểm tra thiếu thư viện cần thiết hoặc loader không tìm thấy thư viện ở đường dẫn cấu hình. Chỉ chạy `ldd` với binary đáng tin cậy: trong một số trường hợp triển khai, việc kiểm tra có thể tương tác với dynamic loader của binary. Với file không tin cậy, ưu tiên công cụ phân tích tĩnh như `readelf` hoặc `objdump` trong môi trường an toàn.

### 5.4. Từ tên shared library đến package hệ điều hành

Tên `.so` mà binary yêu cầu không nhất thiết giống tên package cài đặt. Ví dụ, `libstdc++.so.6` có thể được cung cấp bởi package `libstdc++6` trên Debian/Ubuntu hoặc package tương ứng trên distro khác.

Trên Debian/Ubuntu, có thể tra package sở hữu một file đã được cài:

```bash
dpkg -S /usr/lib/x86_64-linux-gnu/libstdc++.so.6
```

Trên Alpine, dùng cơ sở dữ liệu package tương ứng, chẳng hạn `apk info --who-owns` nếu file đã được cài. Tên package và đường dẫn thay đổi theo distro, phiên bản và kiến trúc.

Sau khi xác định package, hãy cài package runtime vào image cuối. Không sao chép tùy tiện một vài file `.so` từ host hoặc builder vì chúng có thể cần symlink, loader, cấu hình hoặc dependency khác.

## 6. ABI, libc và kiến trúc phải tương thích

Một binary có thể tồn tại đầy đủ trong image nhưng vẫn không chạy nếu nền tảng runtime không tương thích.

### 6.1. glibc và musl

glibc và musl là hai triển khai libc phổ biến trên Linux. Debian và Ubuntu thường dùng glibc; Alpine Linux dùng musl. Binary được build để dùng glibc không mặc nhiên chạy trên musl, vì dynamic loader, symbol và ABI có thể khác nhau.

Ví dụ, binary yêu cầu:

```text
/lib64/ld-linux-x86-64.so.2
```

nhưng image Alpine không cung cấp loader glibc ở đường dẫn đó. Lỗi có thể trông giống như file executable không tồn tại. Cần kiểm tra interpreter trong ELF trước khi thay đổi quyền file hoặc đường dẫn.

Giải pháp thường là build trên nền tương thích với image runtime, chọn base image dùng cùng libc, hoặc dùng giải pháp tương thích đã được hỗ trợ và kiểm thử. Không nên thêm một loader ngẫu nhiên vào image để che lỗi ABI.

### 6.2. Phiên bản symbol của thư viện

Binary build trên một bản phân phối mới có thể yêu cầu symbol glibc hoặc `libstdc++` mới hơn bản có trong image runtime. Thông báo lỗi có thể dạng:

```text
version `GLIBC_2.xx' not found
```

Điều này cho biết runtime library hiện tại không cung cấp symbol version mà binary yêu cầu. Có thể xử lý bằng cách build trên nền cũ hơn tương thích với runtime mục tiêu, hoặc cập nhật runtime image lên phiên bản thư viện phù hợp. Hãy chọn cách đáp ứng chính sách hỗ trợ và cập nhật bảo mật của ứng dụng.

### 6.3. Kiến trúc CPU

Artifact phải phù hợp kiến trúc của runtime host hoặc có lớp emulation được cấu hình. Ví dụ `linux/amd64` và `linux/arm64` không thể hoán đổi binary native một cách trực tiếp.

Kiểm tra nền tảng image:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' my-app:1.0
```

Với Buildx, chỉ định nền tảng build:

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t my-app:1.0 --push .
```

Đảm bảo binary được build cho đúng target của từng biến thể. Không copy binary AMD64 vào image ARM64 chỉ vì các file có cùng tên.

## 7. Thư viện hệ thống thường bị bỏ sót

Không phải dependency nào cũng xuất hiện trong file manifest của ngôn ngữ. Một số thành phần thường cần được xác minh:

| Thành phần | Khi nào cần | Ví dụ package hoặc dữ liệu |
|---|---|---|
| Dynamic loader và libc | Binary liên kết động | glibc hoặc musl và loader tương ứng |
| C/C++ runtime | Binary dùng C++ hoặc runtime support | `libstdc++`, `libgcc` |
| TLS/crypto | Kết nối TLS hoặc native crypto | OpenSSL runtime library, CA certificates |
| CA certificates | Xác thực chứng chỉ máy chủ | `ca-certificates` |
| Timezone database | Chuyển đổi timezone hoặc dùng zone ID | `tzdata` |
| Database client library | Driver native cần thư viện client | Ví dụ thư viện PostgreSQL, Oracle hoặc ODBC theo driver |
| Font và fontconfig | Render PDF, ảnh hoặc văn bản cần font | Font package và fontconfig |
| Image/media codec | Xử lý ảnh, âm thanh hoặc video | Codec và thư viện native phù hợp |
| Locale data | Ứng dụng cần locale ngoài cấu hình tối giản | Locale package hoặc dữ liệu locale của distro |

Không cài tất cả package trong bảng theo thói quen. Hãy xác định ứng dụng thực sự dùng chức năng nào, thư viện nào được load và package nào cung cấp chúng. Cài dependency tối thiểu cần thiết giúp giảm kích thước image và bề mặt tấn công.

## 8. Phân biệt dependency lúc build và lúc runtime

Một dependency có thể cần trong quá trình compile nhưng không cần khi chạy. Ví dụ compiler, linker, header, package manager, test runner và build tool thường chỉ thuộc build stage.

| Dependency | Build stage | Runtime image |
|---|---|---|
| Compiler như GCC/Clang | Thường cần | Thường không cần nếu chỉ chạy binary |
| Header `.h` và development package | Cần khi compile native code | Thường không cần |
| Linker và build tool | Cần khi tạo artifact | Chỉ cần nếu ứng dụng thực sự gọi chúng lúc chạy |
| Runtime library như `libstdc++` | Có thể cần khi link/test | Cần nếu binary liên kết động với nó |
| JVM/Node/Python/.NET runtime | Có thể dùng trong build/test | Cần nếu artifact cần runtime đó |
| Production package của ứng dụng | Có thể được chuẩn bị trong build stage | Cần theo mô hình đóng gói của ứng dụng |
| Test framework và test data | Cần khi kiểm thử | Thường không cần trong image production |
| CA certificates và timezone data | Có thể dùng khi test | Cần nếu ứng dụng sử dụng TLS hoặc timezone tương ứng |

Multi-stage build cho phép cài compiler và build dependency trong stage đầu, sau đó chỉ copy artifact và cài runtime dependency vào stage cuối.

```mermaid
flowchart LR
    subgraph Build stage
        A[Source code] --> B[Compiler và build tools]
        B --> C[Artifact]
    end
    subgraph Runtime stage
        D[Base image runtime] --> E[Thư viện hệ thống cần thiết]
        C --> F[Copy artifact]
        E --> G[Image cuối]
        F --> G
    end
```

## 9. Ví dụ multi-stage build cho ứng dụng C++

Giả sử ứng dụng C++ được build trên Debian và liên kết động với `libstdc++`:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    g++ make libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY . .
RUN make

FROM debian:bookworm-slim AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /src/bin/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
```

Build stage có compiler và header để tạo binary. Runtime stage chỉ cài thư viện cần để binary chạy, chứng chỉ CA nếu ứng dụng gọi dịch vụ TLS và copy executable. Hai stage dùng cùng họ Debian để giảm rủi ro không tương thích libc.

Danh sách package trong ví dụ chỉ minh họa. Cần phân tích binary thật để xác định có cần thêm `libgcc-s1`, OpenSSL hoặc dependency khác hay không. Nếu binary được link static, danh sách thư viện có thể khác, nhưng vẫn cần kiểm tra các file dữ liệu và thành phần hệ thống mà ứng dụng sử dụng.

Sau build, có thể kiểm tra artifact trong build stage:

```bash
readelf -d ./bin/server | grep NEEDED
```

Và kiểm thử trong image runtime cuối để phát hiện dependency bị thiếu. Không lấy kết quả phân tích trên máy phát triển làm bằng chứng duy nhất rằng image runtime đã đầy đủ.

## 10. Ví dụ đóng gói ứng dụng Java

Với ứng dụng Java, build stage dùng JDK và build tool; runtime stage chỉ cần JRE phù hợp cùng JAR:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
COPY src/ ./src/
RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

JDK và Maven chỉ có trong build stage. Image cuối cung cấp JVM để chạy JAR. Nếu ứng dụng dùng native library, font hoặc timezone data bổ sung, cần đưa các thành phần đó vào runtime stage theo yêu cầu thực tế.

Không nên copy toàn bộ thư mục `target` nếu trong đó có test report, file tạm hoặc artifact không cần cho runtime. Chỉ copy đúng file đầu ra và tài nguyên mà ứng dụng cần.

## 11. Kiểm tra image runtime sau khi đóng gói

Một image build thành công chưa chứng minh ứng dụng có thể chạy trong môi trường production. Hãy kiểm tra bằng image runtime cuối, không chỉ trong build stage.

### 11.1. Kiểm tra metadata và entrypoint

```bash
docker image inspect my-app:1.0
docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' my-app:1.0
```

Xác nhận image có đúng entrypoint, command, user, working directory, environment mặc định và port metadata theo thiết kế. `EXPOSE` chỉ mô tả cổng dự kiến; nó không tự publish port.

### 11.2. Chạy thử trong container mới

```bash
docker run --rm --name app-smoke-test my-app:1.0
```

Nếu ứng dụng cần cấu hình hoặc dịch vụ bên ngoài, cung cấp cấu hình thử nghiệm tương ứng. Kiểm tra log và exit code, đồng thời xác nhận tiến trình chạy foreground và có thể dừng có kiểm soát.

### 11.3. Kiểm tra thư viện trong runtime image

Nếu image có shell và công cụ chẩn đoán, có thể mở shell:

```bash
docker run --rm -it --entrypoint sh my-app:1.0 -i
```

Trong container, kiểm tra executable và dependency bằng các công cụ có sẵn. Image tối giản hoặc distroless thường không có shell, `ldd`, `file` hoặc package manager. Khi đó, hãy thực hiện phân tích trong build/debug stage hoặc dùng image chẩn đoán tương thích; không thêm công cụ debug vào production image chỉ để thuận tiện nhất thời.

### 11.4. Kiểm tra hành vi thực tế

Một dependency có thể chỉ được load khi một tính năng cụ thể được sử dụng. Ví dụ, thư viện codec chỉ được nạp khi xử lý một loại media; driver database chỉ kết nối khi có request đầu tiên. Vì vậy, smoke test nên bao phủ các đường chạy quan trọng:

- Khởi động ứng dụng và kiểm tra health endpoint.
- Kết nối database, message broker hoặc dịch vụ phụ thuộc nếu ứng dụng cần.
- Thực hiện một thao tác TLS outbound để xác nhận CA certificates.
- Render file, xử lý ảnh hoặc thực hiện tác vụ native nếu đây là chức năng sản phẩm.
- Kiểm tra timezone, locale hoặc font khi ứng dụng dựa vào các dữ liệu này.

## 12. Các lỗi thường gặp khi thiếu runtime hoặc dependency

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `exec format error` | Binary sai kiến trúc hoặc định dạng không phù hợp | Dùng `file`, kiểm tra `--platform` và kiến trúc host |
| `No such file or directory` dù binary tồn tại | Thiếu dynamic loader hoặc interpreter được ghi trong ELF | Dùng `readelf -l` kiểm tra `INTERP` |
| `error while loading shared libraries` | Thiếu `.so` hoặc loader không tìm thấy thư viện | Dùng `readelf -d`, `ldd` với binary tin cậy và kiểm tra package runtime |
| `GLIBC_x.y not found` | Binary yêu cầu symbol glibc mới hơn runtime image | So sánh môi trường build và runtime; build trên nền tương thích hoặc cập nhật runtime |
| `libstdc++.so.6: cannot open shared object file` | Thiếu C++ runtime library | Xác định package cung cấp `libstdc++.so.6` trên distro runtime |
| HTTPS báo lỗi xác thực chứng chỉ | Thiếu hoặc cũ CA certificate bundle | Kiểm tra package `ca-certificates` và cấu hình trust store |
| Hiển thị thời gian sai | Thiếu timezone data hoặc cấu hình timezone không đúng | Kiểm tra `tzdata`, biến `TZ` và yêu cầu ứng dụng |
| Java báo không hỗ trợ class version | JVM runtime cũ hơn bytecode được build | Đối chiếu target Java và phiên bản JRE |
| Node native addon không load | Sai Node ABI, kiến trúc hoặc thư viện native | Kiểm tra phiên bản Node, addon và shared library |
| Python import native module thất bại | Wheel không tương thích hoặc thiếu shared library | Kiểm tra ABI Python, libc, kiến trúc và dependency native |

Khi xử lý lỗi, hãy xác định lớp gây lỗi trước: artifact không đúng, runtime không có, loader không tương thích, thư viện thiếu hay dữ liệu hệ thống chưa được đóng gói. Tránh cài thêm package ngẫu nhiên cho đến khi có bằng chứng về dependency cần thiết.

## 13. Nguyên tắc chọn base image và tối thiểu hóa runtime

Base image phải phù hợp với runtime và dependency của ứng dụng. Hãy cân nhắc:

- Phiên bản runtime được hỗ trợ và tương thích với artifact.
- Hệ điều hành nền, libc, dynamic loader và kiến trúc CPU.
- Khả năng cài đặt hoặc cung cấp các thư viện hệ thống cần thiết.
- Chu kỳ cập nhật bảo mật và nguồn phát hành đáng tin cậy.
- Mức độ dễ kiểm thử, quan sát và khắc phục sự cố.
- Kích thước image và số package không cần thiết.

Image nhỏ không phải lúc nào cũng là image phù hợp. Nếu chọn Alpine nhưng binary yêu cầu glibc, chi phí xử lý tương thích có thể lớn hơn lợi ích kích thước. Nếu dùng distroless, cần có quy trình phân tích dependency và debug riêng vì image cuối thường không có shell hoặc package manager.

Hãy cài package từ repository của distro trong runtime stage và cố định phiên bản theo chính sách build phù hợp. Tránh sao chép thư viện tùy tiện từ máy host, vì đường dẫn, symlink và dependency bắc cầu có thể không đầy đủ.

## 14. Quy trình thực hiện có thể lặp lại

Có thể dùng quy trình sau cho mỗi ứng dụng trước khi đưa vào container:

1. Xác định command khởi chạy và loại artifact đầu ra.
2. Xác định runtime và phiên bản tối thiểu tương thích.
3. Kiểm tra kiến trúc, định dạng executable, dynamic loader và ABI.
4. Liệt kê shared library, runtime package và dữ liệu hệ thống cần thiết.
5. Phân loại dependency thành build-time và runtime.
6. Chọn base image tương thích với artifact và chính sách bảo mật.
7. Dùng multi-stage build để giữ compiler, SDK và build tool ngoài image cuối.
8. Copy đúng artifact, file static, template và cấu hình mặc định cần thiết.
9. Chạy smoke test trong image cuối trên nền tảng mục tiêu.
10. Ghi nhận dependency, phiên bản runtime và digest image để hỗ trợ tái lập và truy vết.

Kết quả của quy trình nên là một danh sách rõ ràng gồm runtime, phiên bản, package hệ thống, artifact, file dữ liệu và command khởi chạy. Danh sách đó giúp Dockerfile dễ đọc và giúp nhóm vận hành biết image phụ thuộc vào những gì.

## 15. Ghi nhớ

- Xác định artifact và command khởi chạy trước khi chọn base image.
- Runtime ngôn ngữ và thư viện hệ thống là hai lớp dependency khác nhau; ứng dụng có thể cần cả hai.
- Binary native phụ thuộc kiến trúc, dynamic loader, libc, ABI và shared library.
- `file`, `readelf` và `objdump` giúp phân tích định dạng, interpreter và dependency; `ldd` nên dùng với binary đáng tin cậy.
- Tên shared library và tên package hệ điều hành có thể khác nhau; cài package runtime từ repository phù hợp.
- Phân biệt compiler, SDK, header và test tool với runtime library thực sự cần khi chạy.
- Multi-stage build giữ build tool ở stage đầu và chỉ đưa artifact cùng runtime dependency vào image cuối.
- CA certificates, timezone data, font và locale có thể là dependency runtime dù không xuất hiện trong manifest ngôn ngữ.
- Kiểm thử image cuối trên đúng kiến trúc và với các chức năng thực tế; build thành công chưa đủ chứng minh runtime đầy đủ.
- Chọn image tối giản sau khi đã xác định và kiểm chứng dependency, không chỉ dựa vào kích thước.

Khi xác định đúng runtime, thư viện hệ thống và artifact, image có thể chứa đủ thành phần để ứng dụng chạy ổn định, đồng thời loại bỏ compiler, công cụ phát triển và dữ liệu không cần thiết khỏi môi trường triển khai.
