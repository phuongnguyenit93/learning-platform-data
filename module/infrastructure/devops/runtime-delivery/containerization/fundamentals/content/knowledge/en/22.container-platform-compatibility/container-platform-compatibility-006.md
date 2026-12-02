# Thư viện native và sự khác nhau giữa glibc với musl

> **Chương:** Tính tương thích giữa kiến trúc CPU và hệ điều hành

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi chạy ứng dụng trong container Linux, tính tương thích không chỉ phụ thuộc kiến trúc CPU như amd64 hay arm64. Binary còn phụ thuộc ABI của hệ điều hành, dynamic loader và các thư viện native mà nó liên kết.

Hai môi trường Linux phổ biến có cách triển khai thư viện C khác nhau là **glibc** và **musl**. Debian, Ubuntu và nhiều bản phân phối Linux phổ biến dùng glibc; Alpine Linux dùng musl. Vì vậy, một binary hoặc native dependency được build cho glibc có thể chạy tốt trên Debian nhưng không chạy trực tiếp trên Alpine, dù cả hai image cùng kiến trúc CPU và đều chạy Linux.

Bài học này giải thích vai trò của libc, cách dynamic linker nạp thư viện, các khác biệt ABI thường gặp, tác động tới Node.js, Python, Java/JNI, Go và C/C++, cách chọn base image, chẩn đoán lỗi trong container và xây dựng artifact tương thích với runtime cuối cùng.

## 1. Thư viện native và libc là gì?

Ứng dụng có thể được triển khai dưới dạng script, bytecode hoặc binary native. Binary native được biên dịch cho một kiến trúc CPU và môi trường ABI cụ thể. Khi chạy, nó có thể cần các thư viện hệ thống để thực hiện thao tác phổ biến như:

- Cấp phát và giải phóng bộ nhớ.
- Tạo thread, đồng bộ và quản lý process.
- Đọc/ghi file và thao tác socket.
- Phân giải tên miền.
- Định dạng thời gian, số và chuỗi.
- Tương tác với locale, user database và các dịch vụ hệ thống.
- Gọi các hàm tiện ích được nhiều chương trình dùng chung.

**libc** là thư viện C tiêu chuẩn của môi trường user space. Trên Linux, libc cung cấp giao diện thư viện quen thuộc cho chương trình C và nhiều runtime khác. Hai implementation thường gặp là glibc và musl.

Một ứng dụng có thể phụ thuộc trực tiếp vào libc hoặc gián tiếp thông qua một thư viện khác. Ví dụ, ứng dụng Node.js dùng native addon viết bằng C/C++, Python package chứa extension module, Java ứng dụng JNI hoặc binary Rust/C++ được liên kết động đều có thể kéo theo dependency native.

Phân biệt các khái niệm:

| Khái niệm | Vai trò |
|---|---|
| Kernel Linux | Quản lý process, memory, filesystem, network và cung cấp system call |
| libc | Cung cấp API user space và một số lớp tương thích để chương trình gọi chức năng hệ thống |
| Dynamic loader | Nạp executable và các shared library cần thiết khi chương trình bắt đầu |
| Shared library | Mã native dùng chung, thường có dạng .so trên Linux |
| ABI | Quy ước nhị phân giữa executable, thư viện, loader và môi trường chạy |
| Native dependency | Thành phần được biên dịch thành mã máy, có thể phụ thuộc libc và thư viện hệ thống |

libc không phải kernel. Hai container có thể dùng chung Linux kernel của host nhưng chứa user space khác nhau, bao gồm libc, dynamic loader và bộ thư viện riêng.

## 2. Binary Linux được liên kết động như thế nào?

Một executable Linux thường dùng định dạng ELF (Executable and Linkable Format). Khi chương trình được liên kết động, file ELF ghi nhận các thư viện cần thiết và đường dẫn tới dynamic interpreter.

Khi chạy binary:

1. Kernel đọc ELF header và xác định kiến trúc, loại executable cùng interpreter.
2. Kernel khởi chạy dynamic loader được khai báo trong ELF.
3. Loader tìm các shared library cần thiết.
4. Loader ánh xạ thư viện vào process, xử lý relocation và symbol resolution.
5. Chương trình bắt đầu thực thi.

Ví dụ, executable amd64 được build với glibc có thể khai báo interpreter:

```text
/lib64/ld-linux-x86-64.so.2
```

Một executable amd64 dùng musl có thể khai báo:

```text
/lib/ld-musl-x86_64.so.1
```

Đường dẫn thực tế phụ thuộc kiến trúc và bản phân phối. Với arm64, tên loader cũng khác.

Nếu interpreter được ghi trong ELF không tồn tại trong image runtime, kernel có thể trả về lỗi **No such file or directory** ngay cả khi chính file executable đang tồn tại. Đây là một nguyên nhân dễ gây nhầm lẫn: đường dẫn binary đúng, quyền thực thi đúng nhưng loader mà binary yêu cầu lại không có.

### 2.1. Shared library và danh sách dependency

ELF có thể khai báo các thư viện cần nạp qua dynamic section, thường xuất hiện dưới dạng NEEDED.

Ví dụ minh họa:

```text
NEEDED               Shared library: [libc.so.6]
NEEDED               Shared library: [libssl.so.3]
NEEDED               Shared library: [libstdc++.so.6]
```

Tên libc.so.6 thường gắn với glibc trên các bản phân phối phổ biến. Tuy nhiên, không nên chỉ dựa vào tên file để kết luận mọi dependency tương thích; cần kiểm tra loader, symbol và ABI.

Ngoài libc, ứng dụng có thể cần OpenSSL, libstdc++, zlib, libgcc, libffi, libpq, thư viện đồ họa hoặc thư viện native riêng. Một binary chỉ chạy được khi loader tìm thấy đủ thư viện tương thích và các symbol mà binary yêu cầu.

### 2.2. Symbol versioning

glibc sử dụng symbol versioning cho nhiều symbol. Binary được build trên môi trường có glibc mới có thể yêu cầu symbol version GLIBC_2.34. Nếu runtime chỉ có glibc cũ hơn, loader có thể báo lỗi **version GLIBC_2.34 not found**.

Điều này thường xảy ra khi build trên hệ điều hành mới rồi đưa binary lên image runtime cũ. Quy tắc thực tế là binary liên kết với glibc mới thường cần runtime có phiên bản glibc tương ứng hoặc mới hơn.

Ngoài GLIBC_*, có thể gặp:

- GLIBCXX_*: phiên bản symbol từ GNU libstdc++.
- CXXABI_*: ABI của runtime C++.
- Symbol version từ OpenSSL hoặc thư viện native khác.

Lỗi GLIBCXX_3.4.xx not found không đồng nghĩa với lỗi glibc. Hãy xác định thư viện sở hữu symbol trước khi thay libc.

## 3. glibc là gì?

**glibc** (GNU C Library) là implementation libc phổ biến trong nhiều bản phân phối Linux như Debian, Ubuntu, Fedora, RHEL và các hệ thống tương tự.

glibc cung cấp:

- Các hàm của C library và POSIX.
- Dynamic loader và cơ chế liên kết động.
- Hỗ trợ thread, locale, resolver và nhiều chức năng user space.
- Các giao diện tương thích với nhiều phần mềm đã được biên dịch trong thời gian dài.
- Cơ chế symbol versioning phục vụ tương thích ABI.

Do được sử dụng rộng rãi, nhiều binary phân phối sẵn được build và kiểm thử cho môi trường glibc. Ví dụ package Python dạng manylinux, nhiều native addon Node.js và phần mềm thương mại Linux thường giả định môi trường glibc.

glibc có hệ sinh thái tương thích rộng, nhưng điều đó không có nghĩa mọi binary glibc đều chạy trên mọi image glibc. Phiên bản glibc, kiến trúc CPU, phiên bản thư viện phụ thuộc và ABI của compiler vẫn cần phù hợp.

## 4. musl là gì?

**musl** là một implementation libc dành cho Linux, được thiết kế với mục tiêu đơn giản, gọn nhẹ và phù hợp cho nhiều môi trường, trong đó có hệ thống tối giản và static linking. Alpine Linux sử dụng musl làm libc mặc định.

Đặc điểm thường gặp:

- Kích thước và cách tổ chức implementation gọn.
- Tích hợp với hệ sinh thái package của Alpine.
- Có dynamic loader riêng.
- Hành vi và ABI khác glibc ở một số vùng.
- Nhiều phần mềm cần được build hoặc đóng gói riêng cho musl.

musl tuân theo nhiều giao diện chuẩn C/POSIX, nhưng không phải bản thay thế nhị phân hoàn toàn tương thích với glibc. Một binary liên kết với glibc không tự động chạy trên musl chỉ vì cả hai đều cung cấp libc API.

Một ứng dụng được biên dịch từ source trên Alpine có thể chạy tốt với musl. Vấn đề thường xuất hiện khi image Alpine nhận binary prebuilt hoặc native package đã được build cho glibc.

## 5. So sánh glibc và musl

| Khía cạnh | glibc | musl |
|---|---|---|
| Bản phân phối thường gặp | Debian, Ubuntu, Fedora, RHEL | Alpine Linux |
| Dynamic loader | Ví dụ ld-linux-x86-64.so.2 | Ví dụ ld-musl-x86_64.so.1 |
| ABI với binary build cho libc tương ứng | Tương thích trong phạm vi phiên bản và dependency phù hợp | Tương thích với binary build cho musl và dependency phù hợp |
| Binary prebuilt phổ biến | Nhiều nhà cung cấp phát hành binary glibc | Cần tìm bản build musl hoặc tự build |
| Python wheel | Hệ manylinux phổ biến | Hệ musllinux dành cho musl |
| Native addon | Cần khớp libc, ABI Node.js và thư viện native | Cần artifact build tương thích musl |
| Image thường được chọn | Debian/Ubuntu-based | Alpine-based |
| Kích thước image | Thường lớn hơn khi so với Alpine tối giản tương đương | Thường nhỏ gọn |
| Tính tương thích phần mềm | Rộng với nhiều binary Linux phân phối sẵn | Tốt khi phần mềm được build và kiểm thử cho musl |

Không nên kết luận musl luôn nhanh hơn, glibc luôn nặng hơn theo mọi workload hoặc Alpine luôn tạo image nhỏ hơn trong mọi trường hợp. Hiệu năng và kích thước phụ thuộc package, ứng dụng, thư viện, cấu hình build và nội dung image cuối.

Điều cần nhớ là **cùng kiến trúc CPU không đồng nghĩa cùng ABI user space**. Image linux/amd64 dùng glibc và image linux/amd64 dùng musl vẫn có thể không chạy chung một binary native.

## 6. Vì sao binary glibc có thể không chạy trên Alpine?

Giả sử một binary được build trên Debian:

```bash
gcc -O2 -o report-tool report-tool.c
```

Binary có thể được liên kết động với glibc và khai báo interpreter ld-linux. Nếu copy binary đó vào Alpine:

```dockerfile
FROM alpine:3.20
COPY report-tool /usr/local/bin/report-tool
ENTRYPOINT ["/usr/local/bin/report-tool"]
```

container có thể báo không tìm thấy executable hoặc loader, mặc dù report-tool hiện diện trong image.

Nguyên nhân có thể là:

- ELF yêu cầu glibc dynamic loader nhưng Alpine mặc định dùng musl loader.
- Binary cần libc.so.6 hoặc symbol glibc không có.
- Binary cần shared library khác chưa được cài.
- Binary được build cho kiến trúc CPU khác.
- Binary yêu cầu phiên bản symbol mới hơn runtime.
- Binary có RPATH/RUNPATH trỏ tới vị trí thư viện không tồn tại.

Việc đổi tên libc.musl-*.so.1 thành libc.so.6 hoặc tạo symlink tùy tiện không làm hai ABI trở nên tương thích. Loader có thể tìm thấy file nhưng không hiểu symbol hoặc semantics mà binary yêu cầu.

## 7. Chọn base image phù hợp với libc

Base image quyết định user space, libc và hệ thư viện mặc định của runtime. Nên chọn image dựa trên artifact sẽ chạy, không chỉ dựa trên dung lượng tag.

| Tình huống | Hướng chọn |
|---|---|
| Ứng dụng dùng binary prebuilt chỉ hỗ trợ glibc | Chọn base image glibc tương thích |
| Ứng dụng có native extension chỉ phát hành manylinux wheel | Ưu tiên runtime glibc |
| Ứng dụng được build và test đầy đủ cho musl | Alpine có thể phù hợp |
| Ứng dụng C/C++ cần nhiều thư viện hệ thống phổ biến | Chọn distro có package và ABI mà ứng dụng yêu cầu |
| Ứng dụng Go thuần, không dùng cgo | Có thể cân nhắc image tối giản sau khi kiểm tra DNS, CA và runtime requirements |
| Phần mềm vendor chỉ hỗ trợ Ubuntu/Debian/RHEL | Dùng base image theo ma trận hỗ trợ của vendor |

Ví dụ:

```dockerfile
FROM debian:bookworm-slim
WORKDIR /app
COPY report-tool /usr/local/bin/report-tool
ENTRYPOINT ["/usr/local/bin/report-tool"]
```

Nếu binary được build cho glibc và các dependency còn lại có mặt, base image Debian slim là điểm bắt đầu hợp lý. Cần cài thêm shared library runtime mà binary yêu cầu, đồng thời dùng package từ cùng hệ sinh thái distro.

Với ứng dụng tương thích musl:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY report-tool /usr/local/bin/report-tool
ENTRYPOINT ["/usr/local/bin/report-tool"]
```

Chỉ dùng Alpine khi binary và toàn bộ native dependencies đã được build, kiểm thử cho musl. Không chọn Alpine rồi hy vọng mọi binary Linux có thể chạy được.

## 8. Quy tắc quan trọng khi dùng multi-stage build

Một lỗi phổ biến là build binary trên Debian rồi copy sang Alpine runtime:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y gcc
WORKDIR /src
COPY . .
RUN gcc -O2 -o app main.c

FROM alpine:3.20
COPY --from=build /src/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Build stage và runtime stage dùng libc khác nhau. Binary build stage liên kết với glibc, trong khi Alpine mặc định cung cấp musl. Kết quả có thể là lỗi loader hoặc thiếu symbol.

### 8.1. Cách một: dùng cùng họ libc cho build và runtime

Nếu muốn runtime Alpine, build native binary trên Alpine hoặc một build image musl tương thích:

```dockerfile
FROM alpine:3.20 AS build
RUN apk add --no-cache build-base
WORKDIR /src
COPY . .
RUN cc -O2 -o app main.c

FROM alpine:3.20 AS runtime
COPY --from=build /src/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Cách này giữ libc family nhất quán. Tuy nhiên, vẫn phải đưa các shared library runtime cần thiết vào final image. Build tools có thể nằm ở build stage, nhưng thư viện runtime không thể bị bỏ qua.

### 8.2. Cách hai: dùng cùng họ glibc cho cả hai stage

Nếu binary hoặc native dependency cần glibc:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential
WORKDIR /src
COPY . .
RUN gcc -O2 -o app main.c

FROM debian:bookworm-slim AS runtime
COPY --from=build /src/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Build và runtime cùng họ distro/libc. Hãy cài thêm đúng thư viện runtime, và đảm bảo runtime glibc không cũ hơn mức binary yêu cầu.

### 8.3. Không copy tùy tiện libc giữa các distro

Không nên copy riêng /lib, /usr/lib, dynamic loader hoặc một vài file glibc từ Debian sang Alpine để ép binary chạy. libc gắn với loader, thư viện NSS, cấu hình, package layout và nhiều thành phần khác. Ghép các file từ hai distro có thể tạo một hệ thống không nhất quán và khó cập nhật bảo mật.

Nếu cần glibc, chọn base image được hỗ trợ có glibc. Nếu cần musl, build và kiểm thử native dependencies cho musl.

## 9. Tương thích của Python native packages

Python package có thể chứa mã Python thuần hoặc extension native được biên dịch thành file .so. Ví dụ package khoa học, mã hóa, database driver hoặc xử lý ảnh thường phụ thuộc thư viện native.

Python wheel trên Linux thường được gắn platform tag. Hai họ đáng chú ý:

- **manylinux:** wheel được build theo chính sách tương thích dành cho nhiều môi trường Linux glibc.
- **musllinux:** wheel được build cho môi trường musl, được định nghĩa để phân phối binary wheel phù hợp.

Một wheel manylinux không tự động tương thích với Alpine chỉ vì kiến trúc CPU giống nhau. Pip có thể không tìm thấy wheel phù hợp và chuyển sang build từ source; khi đó build cần compiler, header và thư viện phát triển tương ứng.

Kiểm tra tag mà interpreter hỗ trợ:

```bash
python -m pip debug --verbose
```

Xem package được cài từ wheel hay phải build source:

```bash
python -m pip install --verbose some-native-package
```

Nếu dùng Alpine:

- Kiểm tra package có musllinux wheel cho đúng Python version và architecture không.
- Nếu không có, chuẩn bị compiler và các gói dev để build từ source.
- Đảm bảo final image có shared library runtime mà extension cần.
- Build và chạy test trong môi trường musl tương thích.
- Không copy extension .so từ image Debian vào Alpine nếu chưa xác minh ABI.

Nếu dùng Debian/Ubuntu:

- Chọn wheel manylinux phù hợp với Python version, architecture và glibc baseline.
- Kiểm tra các shared library hệ thống mà wheel cần.
- Tránh build extension trên distro mới rồi chạy trên glibc quá cũ nếu binary yêu cầu symbol mới.

## 10. Tương thích của Node.js native addons

Node.js package có thể cung cấp native addon qua Node-API hoặc ABI gắn với phiên bản Node/V8. Ngoài ABI của Node.js, addon còn phụ thuộc libc và các thư viện native.

Ví dụ package có binary prebuilt cho Linux glibc nhưng không có bản musl. Khi cài trên Alpine, package manager có thể:

- Tải đúng binary musl nếu nhà cung cấp phát hành.
- Chuyển sang build addon từ source.
- Thất bại vì thiếu compiler, Python, make hoặc thư viện header.
- Build thành công nhưng runtime thiếu shared library.

Nếu build native addon trên Alpine, cần cài toolchain và dependency phát triển trong build stage:

```dockerfile
FROM node:22-alpine AS build
RUN apk add --no-cache python3 make g++
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
CMD ["node", "dist/index.js"]
```

Đây là ví dụ cấu trúc. Cần kiểm tra node_modules có chứa file native nào và final image có đủ thư viện runtime hay không. Nếu package có prebuilt artifact chỉ hỗ trợ glibc, cân nhắc dùng image Node.js dựa trên Debian hoặc build lại package từ source cho musl theo hướng dẫn của nhà cung cấp.

Không chỉ kiểm tra npm install thành công. Hãy import module và chạy test thực tế trong final image.

## 11. Java, JNI và thư viện native

Java bytecode thường chạy trên JVM nên có tính di động cao hơn binary native, nhưng JVM và ứng dụng có thể sử dụng thư viện native thông qua JNI hoặc thư viện bên thứ ba.

Ví dụ:

- JDBC driver thuần Java thường không cần libc-specific native library.
- Một số driver, compression library, cryptography provider hoặc image processing package có native component.
- JVM itself cần các shared library phù hợp với hệ điều hành, kiến trúc và libc.
- Native agent và profiler có thể phụ thuộc glibc hoặc thư viện hệ thống khác.

Nếu chạy Java trên Alpine, chọn JDK/JRE image được nhà cung cấp hỗ trợ cho musl. Không giả định mọi bản phân phối JDK Linux đều chạy giống nhau trên Alpine. Kiểm tra ma trận hỗ trợ của vendor và test JNI/native package trong final image.

Nếu một thư viện JNI được build trên glibc rồi copy vào Alpine, cần kiểm tra loader và shared dependencies như các binary ELF khác.

## 12. Go, cgo và static linking

Go có thể tạo binary thuần Go không phụ thuộc libc cho nhiều workload. Nhưng khi bật cgo hoặc dùng package gọi mã C, binary có thể liên kết động với libc và các thư viện native.

Một lệnh build thuần Go thường dùng:

```bash
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -o app ./cmd/app
```

Đối với ứng dụng phù hợp, binary có thể chạy trên image tối giản mà không cần glibc hoặc musl dynamic loader. Tuy nhiên, cần kiểm tra:

- Ứng dụng có dùng cgo hay native library không.
- Resolver DNS dùng implementation nào và có đáp ứng môi trường cần triển khai không.
- Có cần CA certificates, timezone database hoặc user database không.
- Kiến trúc CPU và kernel target có phù hợp không.

Khi cgo được bật:

```bash
CGO_ENABLED=1 GOOS=linux GOARCH=amd64 go build -o app ./cmd/app
```

binary có thể cần libc và các shared library theo môi trường build. Hãy build trên cùng libc family với runtime hoặc dùng toolchain cross-compile phù hợp.

Static linking có thể giảm phụ thuộc dynamic loader và shared library, nhưng không giải quyết mọi vấn đề. Binary vẫn phụ thuộc kiến trúc CPU, kernel syscall, dữ liệu chứng thư, timezone hoặc file hệ thống mà ứng dụng cần. Static glibc cũng có những đặc điểm riêng liên quan NSS và một số chức năng runtime; cần kiểm thử thực tế thay vì coi ldd không liệt kê dependency là bằng chứng duy nhất.

## 13. Kiểm tra binary và native dependencies

Khi gặp lỗi trong container, hãy kiểm tra file trước khi thay base image.

### 13.1. Xác định kiến trúc và định dạng binary

```bash
file ./app
readelf -h ./app
```

Kiểm tra kiến trúc ELF, class 32/64 bit, endianness và machine type. Nếu binary là arm64 nhưng container đang chạy amd64, lỗi kiến trúc không liên quan đến glibc/musl.

### 13.2. Xác định dynamic interpreter

```bash
readelf -l ./app | grep interpreter
```

Ví dụ output glibc:

```text
[Requesting program interpreter: /lib64/ld-linux-x86-64.so.2]
```

Ví dụ output musl:

```text
[Requesting program interpreter: /lib/ld-musl-x86_64.so.1]
```

Nếu interpreter không tồn tại trong final image, cần chọn runtime phù hợp hoặc build lại binary cho libc của runtime.

### 13.3. Xem shared library được yêu cầu

```bash
readelf -d ./app | grep NEEDED
```

Lệnh này đọc metadata ELF mà không cần chạy binary. Đối chiếu từng thư viện với package runtime có trong image.

Trên môi trường tin cậy, có thể dùng:

```bash
ldd ./app
```

ldd hiển thị dependency đã được loader phân giải trong môi trường hiện tại. Không dùng ldd một cách tùy tiện với executable không tin cậy vì một số cách triển khai hoặc loại binary có thể dẫn tới việc thực thi mã. Với binary lạ, ưu tiên readelf để kiểm tra ELF metadata trước.

### 13.4. Kiểm tra symbol version

Với binary glibc:

```bash
readelf --version-info ./app
objdump -T ./app
```

Tìm yêu cầu GLIBC_*, GLIBCXX_* hoặc symbol từ thư viện khác. Nếu runtime có phiên bản cũ hơn, cần build trên baseline tương thích hơn hoặc nâng runtime theo chính sách.

### 13.5. Kiểm tra trong final image

Các lệnh phải chạy trong image cuối cùng, không chỉ trong build stage:

```bash
docker run --rm --entrypoint sh app:release -c 'cat /etc/os-release'
docker run --rm --entrypoint sh app:release -c 'ls -l /lib /lib64 /usr/lib'
```

Trên Alpine, có thể dùng công cụ scanelf nếu đã cài:

```bash
scanelf -n /usr/local/bin/app
```

Trên Debian-based image, có thể dùng ldconfig -p để xem cache thư viện nếu công cụ và cache hiện diện. Image tối giản có thể không cài sẵn mọi công cụ chẩn đoán; có thể dùng một debug stage tương thích hoặc công cụ từ host để đọc metadata, nhưng cần xác minh runtime cuối cùng.

## 14. Hiểu các lỗi thường gặp

| Thông báo hoặc triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| No such file or directory dù binary tồn tại | Dynamic interpreter không có trong image hoặc sai kiến trúc | Dùng file, readelf -l, kiểm tra loader |
| error while loading shared libraries | Thiếu shared library hoặc loader không tìm thấy | Đọc NEEDED, cài runtime package phù hợp |
| libc.so.6 not found | Binary cần glibc nhưng image chỉ có musl | Dùng glibc base image hoặc build lại cho musl |
| version GLIBC_2.xx not found | glibc runtime cũ hơn mức binary yêu cầu | Chọn runtime mới hơn hoặc build trên baseline cũ hơn |
| GLIBCXX_3.4.xx not found | libstdc++ runtime không đủ phiên bản | Cập nhật package libstdc++ tương thích |
| Exec format error | Sai kiến trúc hoặc binary format | Kiểm tra file, platform và build target |
| Python không tìm thấy wheel | Không có wheel tương thích Python/ABI/platform/libc | Tìm musllinux wheel hoặc build source |
| Node addon không load | Native addon sai libc, Node ABI hoặc thiếu thư viện | Cài/build addon trong môi trường target và test import |
| Java JNI báo không load được .so | JNI library sai kiến trúc/libc hoặc thiếu dependency | Kiểm tra ELF và native dependency |
| Binary chạy local nhưng lỗi trong container | Local và final image có libc/library khác nhau | Chẩn đoán trực tiếp final image |

Lỗi No such file or directory có nhiều nguyên nhân. Đừng lập tức kết luận file bị thiếu; kiểm tra interpreter được ghi trong ELF.

## 15. Các phương án khắc phục khi không tương thích

### 15.1. Chuyển sang base image glibc

Nếu vendor chỉ phát hành binary glibc, chọn Debian/Ubuntu hoặc image runtime glibc được vendor hỗ trợ. Đây thường là phương án ít rủi ro nhất vì không cần thay đổi artifact native.

Ví dụ:

```dockerfile
FROM debian:bookworm-slim
WORKDIR /app
COPY vendor-tool /usr/local/bin/vendor-tool
ENTRYPOINT ["/usr/local/bin/vendor-tool"]
```

Cài đúng shared library runtime theo danh sách dependency. Không cài toàn bộ compiler/build tool vào runtime nếu không cần.

### 15.2. Build lại native dependency cho musl

Nếu muốn dùng Alpine, build dependency từ source hoặc dùng package được phát hành cho musl. Build stage và runtime stage nên cùng libc family, cùng kiến trúc và có bộ thư viện tương thích.

Kiểm tra build system có hỗ trợ musl toolchain hay không. Một số project cần patch, cấu hình compiler hoặc dependency bổ sung. Không giả định mọi source C/C++ sẽ build trên musl mà không có thay đổi.

### 15.3. Dùng compatibility layer khi được hỗ trợ

Alpine có các package tương thích như gcompat và một số package compatibility khác tùy phiên bản/kiến trúc. Chúng có thể giúp một số binary glibc chạy trong trường hợp cụ thể, nhưng không phải một bản glibc đầy đủ và không bảo đảm tương thích mọi binary.

Nếu thử compatibility package:

1. Kiểm tra package có hỗ trợ kiến trúc và phiên bản Alpine đang dùng.
2. Đọc giới hạn và phạm vi tương thích của package.
3. Kiểm tra toàn bộ dependency, symbol và dynamic loader.
4. Chạy test chức năng trong final image.
5. Theo dõi cập nhật bảo mật và regression.
6. Có phương án chuyển sang base image glibc nếu vendor không hỗ trợ cấu hình đó.

Không dùng compatibility layer như giải pháp mặc định cho ứng dụng production quan trọng khi nhà cung cấp yêu cầu glibc chính thức.

### 15.4. Static linking khi phù hợp

Có thể build binary static để giảm phụ thuộc dynamic loader và shared libc. Cách này hữu ích với một số công cụ nhỏ hoặc ứng dụng Go/C/Rust phù hợp.

Tuy nhiên:

- Static linking không đổi kiến trúc CPU.
- Không giải quyết system call không được kernel hỗ trợ.
- Không tự mang theo CA bundle, timezone data hoặc user database.
- Một số thư viện hoặc tính năng có thể vẫn cần file runtime.
- Static glibc có thể có giới hạn và hành vi đặc thù.
- Cần kiểm tra giấy phép và chính sách cập nhật thư viện được nhúng.

Chọn static linking dựa trên yêu cầu ứng dụng và kiểm thử, không chỉ vì muốn tránh cài libc.

## 16. Kiến trúc CPU và libc là hai chiều tương thích riêng

OCI image thường được gắn platform như linux/amd64 hoặc linux/arm64. Platform mô tả hệ điều hành và kiến trúc CPU, nhưng không mô tả đầy đủ libc family hay ABI của tất cả dependency.

Một image linux/amd64 vẫn có thể chứa binary glibc hoặc musl. Vì vậy, manifest platform hợp lệ không chứng minh native binary chạy được trên mọi image cùng platform.

Khi build multi-platform:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/orders/api:1.0 \
  --push \
  .
```

Cần bảo đảm mỗi platform được build với đúng compiler target, libc family và native dependencies. Nếu dùng QEMU để giả lập kiến trúc khác, QEMU có thể giúp thực thi lệnh build/test cho kiến trúc đó nhưng không tự chuyển binary glibc thành binary musl.

Ma trận tương thích nên theo dõi ít nhất:

| Trục | Ví dụ | Cần xác minh |
|---|---|---|
| OS/kernel | Linux | System call và yêu cầu kernel |
| CPU architecture | amd64, arm64 | ELF machine và instruction set |
| libc family | glibc, musl | Loader, ABI và symbol |
| libc baseline | glibc version | Phiên bản symbol tối thiểu |
| Native libraries | OpenSSL, libstdc++, libpq | SONAME, symbol và phiên bản |
| Runtime ABI | Node ABI, Python ABI, JNI | Phiên bản runtime và extension |
| Platform image | linux/amd64 | Manifest và artifact thực tế |

## 17. Quy trình build và kiểm thử tương thích

Một pipeline đáng tin cậy cần kiểm tra artifact trong chính runtime image sẽ phát hành:

1. Chọn base image theo libc mà native dependencies hỗ trợ.
2. Pin base image theo tag/digest theo chính sách dự án.
3. Build native artifact trên môi trường tương thích với runtime.
4. Kiểm tra ELF architecture, interpreter và shared dependencies.
5. Copy đúng artifact cùng runtime libraries cần thiết vào final stage.
6. Quét image và kiểm tra package native.
7. Chạy smoke test và integration test trong final image.
8. Kiểm tra mọi platform trong manifest multi-platform.
9. Lưu build metadata, image digest và kết quả kiểm thử.
10. Chỉ phát hành khi runtime test đạt.

Đừng chỉ test trong build stage. Build stage thường có compiler, header và thư viện development; runtime stage có thể tối giản hơn và thiếu các thư viện mà binary cần.

### 17.1. Test smoke trong final image

Ví dụ:

```bash
docker build -t report-tool:test .
docker run --rm report-tool:test --version
docker run --rm report-tool:test --self-check
```

Nếu ứng dụng là server, kiểm tra startup, health endpoint, truy cập database và chức năng dùng native extension. Một lệnh --version thành công chưa chứng minh mọi đường code native đều hoạt động.

### 17.2. Test đúng nền tảng

Nếu phát hành amd64 và arm64, chạy test trên runner/native node tương ứng khi có thể. Emulation hữu ích nhưng có thể khác hiệu năng và một số hành vi phần cứng. Đặc biệt kiểm tra native library được tải qua dlopen trong runtime vì dependency đó có thể không xuất hiện trong danh sách NEEDED tĩnh.

## 18. Bài thực hành: chẩn đoán binary glibc trên Alpine

Mục tiêu là quan sát sự khác biệt giữa binary glibc và runtime musl trong môi trường lab.

### Bước 1: Tạo chương trình C nhỏ

Tệp hello.c:

```c
#include <stdio.h>

int main(void) {
    puts("Native library compatibility lab");
    return 0;
}
```

### Bước 2: Build trên Debian

Dockerfile Dockerfile.glibc:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o hello hello.c

FROM debian:bookworm-slim
COPY --from=build /src/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
```

Build và chạy:

```bash
docker build -f Dockerfile.glibc -t libc-lab:glibc .
docker run --rm libc-lab:glibc
```

Kết quả mong đợi:

```text
Native library compatibility lab
```

### Bước 3: Thử đưa binary glibc sang Alpine

Dockerfile Dockerfile.alpine-mismatch:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o hello hello.c

FROM alpine:3.20
COPY --from=build /src/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
```

Build:

```bash
docker build -f Dockerfile.alpine-mismatch -t libc-lab:mismatch .
```

Container có thể không chạy vì Alpine không có glibc loader mặc định. Quan sát lỗi và kiểm tra ELF trong build stage hoặc bằng công cụ tương thích:

```bash
readelf -l hello | grep interpreter
```

Kết quả có thể chỉ ra /lib64/ld-linux-x86-64.so.2.

### Bước 4: Sửa bằng cách giữ glibc runtime

Dùng Dockerfile Dockerfile.glibc hoặc một runtime image glibc tương thích. Build lại và chạy smoke test.

### Bước 5: Sửa bằng cách build native binary trên Alpine

Dockerfile Dockerfile.musl:

```dockerfile
FROM alpine:3.20 AS build
RUN apk add --no-cache build-base
WORKDIR /src
COPY hello.c .
RUN cc -O2 -o hello hello.c

FROM alpine:3.20
COPY --from=build /src/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
```

Build và chạy:

```bash
docker build -f Dockerfile.musl -t libc-lab:musl .
docker run --rm libc-lab:musl
```

Hai cách sửa minh họa hai chiến lược: giữ môi trường glibc cho binary glibc, hoặc build lại binary cho musl. Với ứng dụng thực tế có nhiều native dependency, cần kiểm tra toàn bộ dependency chứ không chỉ một file executable.

## 19. Những lỗi thiết kế thường gặp

**Chọn Alpine chỉ vì image nhỏ.** Sau đó phải build lại nhiều dependency native hoặc thêm compatibility layer. So sánh kích thước cuối cùng, chi phí vận hành và hỗ trợ vendor trước khi chọn.

**Build trên Debian, chạy trên Alpine.** Binary có thể yêu cầu glibc loader. Dùng cùng libc family cho build và runtime hoặc build lại native dependency.

**Build trên distro mới, chạy trên glibc cũ.** Binary có thể yêu cầu symbol version mới. Build trên baseline tương thích hoặc nâng runtime.

**Chỉ kiểm tra kiến trúc CPU.** Cùng linux/amd64 vẫn có thể khác libc và native ABI. Kiểm tra ELF interpreter và shared libraries.

**Cài compatibility package rồi bỏ qua kiểm thử.** Một số binary có thể chạy nhưng chức năng khác vẫn thiếu symbol hoặc hành vi. Test chức năng thật và kiểm tra giới hạn hỗ trợ.

**Copy toàn bộ thư viện từ build stage.** Có thể mang theo thư viện không tương thích, file thừa hoặc thành phần build không cần thiết. Dùng package runtime của cùng distro và chỉ copy artifact cần thiết.

**Test trong build stage nhưng không test final stage.** Build stage có nhiều dependency hơn. Smoke test và integration test phải chạy trong image cuối.

**Cho rằng binary static không có dependency runtime nào.** Chương trình vẫn có thể cần CA certificates, timezone, resolver data, user database hoặc kernel feature. Kiểm tra yêu cầu thực tế.

## 20. Checklist lựa chọn và xác minh glibc/musl

### Trước khi chọn base image

- [ ] Đã kiểm tra vendor hỗ trợ glibc hay musl.
- [ ] Đã liệt kê native dependencies và thư viện hệ thống.
- [ ] Đã xác định kiến trúc CPU của từng artifact.
- [ ] Đã kiểm tra Python wheel tag, Node native addon hoặc JNI library nếu có.
- [ ] Đã xác định phiên bản libc tối thiểu mà binary yêu cầu.
- [ ] Đã cân nhắc image size cùng chi phí tương thích và bảo trì.

### Trong quá trình build

- [ ] Build stage dùng toolchain phù hợp libc mục tiêu.
- [ ] Runtime stage dùng libc family tương thích.
- [ ] Không copy tùy tiện loader/libc giữa các distro.
- [ ] Dependency native runtime được cài đầy đủ.
- [ ] Native artifact được build cho đúng architecture và runtime ABI.
- [ ] Build cache không làm tái sử dụng artifact từ target khác.

### Trước khi phát hành

- [ ] Đã kiểm tra ELF architecture và interpreter.
- [ ] Đã kiểm tra NEEDED, symbol version và shared libraries.
- [ ] Đã test trong final image.
- [ ] Đã test từng platform trong manifest multi-platform.
- [ ] Đã kiểm tra native library được tải động nếu ứng dụng có dùng.
- [ ] Đã lưu image digest và kết quả smoke/integration test.
- [ ] Đã có kế hoạch cập nhật libc và native dependencies bảo mật.

## 21. Kết luận

glibc và musl đều là implementation libc cho Linux nhưng có dynamic loader và ABI khác nhau. Alpine dùng musl, trong khi Debian và Ubuntu dùng glibc. Binary native được build cho một môi trường không mặc nhiên chạy được trên môi trường còn lại, dù cùng kiến trúc CPU. Lỗi thường biểu hiện qua dynamic interpreter không tồn tại, thiếu shared library hoặc thiếu symbol version.

Hãy chọn base image theo native dependencies và ma trận hỗ trợ của ứng dụng. Nếu artifact cần glibc, dùng runtime glibc tương thích; nếu muốn Alpine, build và kiểm thử dependency cho musl. Với multi-stage build, giữ libc family nhất quán giữa build và runtime, kiểm tra ELF và thư viện trong final image, rồi chạy smoke/integration test cho từng platform trước khi phát hành.

