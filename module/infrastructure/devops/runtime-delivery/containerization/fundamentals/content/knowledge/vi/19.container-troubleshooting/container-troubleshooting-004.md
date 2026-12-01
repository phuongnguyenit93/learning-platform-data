# Manifest không có nền tảng phù hợp và lỗi exec format error

Trong chương **Chẩn đoán các lỗi container thường gặp**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi pull hoặc chạy image trên máy có kiến trúc CPU hay hệ điều hành khác với môi trường build, có thể gặp lỗi không tìm thấy manifest phù hợp hoặc tiến trình kết thúc với thông báo exec format error.

Hai lỗi này thường liên quan tới tính tương thích nền tảng, nhưng xuất hiện ở hai giai đoạn khác nhau. Lỗi manifest cho biết registry không có image manifest phù hợp với platform mà client yêu cầu. Lỗi exec format error thường xuất hiện khi kernel cố chạy một file nhưng định dạng executable không phù hợp hoặc không thể được nhận diện. Phân biệt đúng giúp xác định cần sửa image index, chọn platform, build lại binary hay sửa entrypoint script.

## 1. Platform của container gồm những thành phần nào?

Một image container không chỉ có tên và tag. Runtime cần biết image được tạo cho hệ điều hành và kiến trúc CPU nào.

Platform thường được biểu diễn bằng các thành phần:

- **OS:** hệ điều hành, thường là linux hoặc windows.
- **Architecture:** kiến trúc CPU, ví dụ amd64, arm64, 386 hoặc arm.
- **Variant:** biến thể kiến trúc khi cần, ví dụ arm/v7.
- **OS version/features:** thông tin bổ sung quan trọng với một số nền tảng, đặc biệt Windows.

Ví dụ:

| Platform | Ý nghĩa |
| --- | --- |
| linux/amd64 | Linux trên CPU x86-64 |
| linux/arm64 | Linux trên ARM 64-bit |
| linux/arm/v7 | Linux trên ARM 32-bit variant v7 |
| linux/386 | Linux trên x86 32-bit |
| windows/amd64 | Windows container trên x86-64 |

Tên kiến trúc mà công cụ hệ thống hiển thị có thể khác tên OCI. Ví dụ lệnh uname -m thường hiển thị x86_64 trên máy amd64 và aarch64 trên máy arm64; OCI thường dùng amd64 và arm64.

Kiểm tra host và Docker Engine:

~~~bash
uname -m
docker info --format '{{.OSType}}/{{.Architecture}}'
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
~~~

Lệnh docker info và phần Server trong docker version cho biết nền tảng của Docker Engine. Trên Docker Desktop, Engine Linux có thể chạy trong một Linux VM; platform của VM mới là platform mà Linux container sử dụng.

## 2. OCI image manifest và image index

OCI image thường gồm một image manifest cho một platform cụ thể, image config và các layer. Một image index (trước đây thường được gọi là manifest list trong Docker schema) có thể trỏ tới nhiều manifest con cho các platform khác nhau.

~~~mermaid
flowchart TD
    T[Image tag: app:1.0] --> I[OCI image index]
    I --> M1[Manifest linux/amd64]
    I --> M2[Manifest linux/arm64]
    I --> M3[Manifest linux/arm/v7]
    M1 --> C1[Config + layers amd64]
    M2 --> C2[Config + layers arm64]
    M3 --> C3[Config + layers arm/v7]
~~~

Khi pull image theo tag, Docker chọn manifest phù hợp với platform của daemon hoặc platform được yêu cầu rõ ràng. Nếu index không có descriptor phù hợp, pull có thể thất bại với thông báo dạng:

~~~text
no matching manifest for linux/arm64/v8 in the manifest list entries
~~~

Thông báo này cho biết registry đã trả về manifest index nhưng không tìm thấy entry khớp với platform yêu cầu. Nó không có nghĩa Docker không hiểu image nói chung; image có thể chỉ được publish cho linux/amd64.

### Manifest đơn nền tảng và image đa nền tảng

- **Image đơn nền tảng:** manifest mô tả một platform, ví dụ chỉ linux/amd64.
- **Image đa nền tảng:** index chứa nhiều manifest con, ví dụ linux/amd64 và linux/arm64.
- **Tag:** tên tham chiếu có thể được cập nhật để trỏ tới index hoặc manifest khác.
- **Digest:** định danh nội dung của manifest hoặc index; digest của index có thể dẫn tới các manifest con khác nhau theo platform.

Một tag không tự bảo đảm có đủ mọi kiến trúc. Cần kiểm tra nội dung index trước khi phát hành hoặc triển khai lên nhiều loại node.

## 3. Nguyên nhân lỗi no matching manifest

Các nguyên nhân phổ biến:

1. Image chỉ được build và push cho một kiến trúc, trong khi host yêu cầu kiến trúc khác.
2. Image có OS khác với Docker Engine, ví dụ image Windows được pull trên Linux Engine.
3. Image index có arm64 nhưng không có variant mà runtime yêu cầu hoặc metadata variant không khớp.
4. Tag đang trỏ tới một manifest đơn nền tảng thay vì index đa nền tảng.
5. Người build publish nhầm tag hoặc push thiếu platform.
6. Image được build cho một phiên bản/nền tảng Windows không tương thích với host.
7. Lệnh pull/run chỉ định platform không phù hợp với manifest đã publish.

Ví dụ: laptop Apple Silicon chạy Linux Engine arm64 nhưng image nội bộ chỉ có linux/amd64. Pull mặc định có thể báo không có manifest linux/arm64. Có thể chạy bản amd64 qua emulation nếu môi trường hỗ trợ, hoặc build/publish thêm bản arm64.

## 4. Kiểm tra platform mà image hỗ trợ

### Xem index trên registry

Với Docker Buildx:

~~~bash
docker buildx imagetools inspect nginx:latest
~~~

Kết quả có thể liệt kê digest và platform của từng manifest. Với image riêng, dùng đúng repository và tag:

~~~bash
docker buildx imagetools inspect registry.example.com/team/app:1.0
~~~

Nếu chỉ thấy linux/amd64, image chưa có manifest linux/arm64. Nếu index có platform mong muốn, tiếp tục kiểm tra lệnh triển khai, registry mirror và digest đang được sử dụng.

Một lệnh khác là:

~~~bash
docker manifest inspect --verbose registry.example.com/team/app:1.0
~~~

Output verbose có thể chứa OS, architecture và variant của từng entry. Khả năng đọc manifest phụ thuộc quyền truy cập registry và cấu hình xác thực.

### Xem platform của image local

~~~bash
docker image inspect app:1.0 \
  --format '{{.Os}}/{{.Architecture}}'
~~~

Nếu image chưa có ở local, inspect sẽ không thể cung cấp metadata. Có thể pull đúng platform trước nếu registry có entry đó:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/app:1.0
~~~

Sau đó kiểm tra lại image local. Lưu ý rằng platform được chọn phải được registry hỗ trợ; tùy chọn platform không biến một image amd64 thành arm64.

## 5. Phân biệt lỗi manifest với exec format error

| Dấu hiệu | Giai đoạn thường xảy ra | Ý nghĩa chính | Hướng kiểm tra |
| --- | --- | --- | --- |
| no matching manifest | Pull hoặc resolve image | Index không có platform phù hợp | Xem image index, OS/architecture/variant |
| exec format error | Khởi chạy process trong container | Kernel không nhận dạng được executable hoặc định dạng không phù hợp | Kiểm tra binary, script, shebang, architecture |
| permission denied | Khi chạy executable hoặc truy cập file | Thiếu quyền thực thi/truy cập hoặc policy chặn | Kiểm tra mode, owner, mount và security policy |
| no such file or directory | Khi tìm executable/interpreter | Sai path hoặc interpreter/loader không tồn tại | Kiểm tra entrypoint, shebang và dynamic loader |
| illegal instruction | Process đã chạy nhưng gặp instruction không hỗ trợ | Binary dùng instruction CPU không có trên host/VM | Kiểm tra CPU features và build target |

Lỗi manifest thường ngăn việc lấy hoặc chọn image trước khi container chạy. Exec format error thường xảy ra sau khi image đã được lấy và container bắt đầu thực thi entrypoint hoặc command.

Tuy nhiên, hai lỗi có thể liên quan cùng một nguyên nhân gốc. Ví dụ tag chỉ có amd64; người vận hành ép chạy trên ARM bằng emulation không có hoặc không đầy đủ, sau đó executable không thể chạy. Cần kiểm tra cả platform metadata và file thực tế.

## 6. exec format error là gì?

Trên Linux, thông báo exec format error thường tương ứng với lỗi ENOEXEC từ thao tác thực thi. Kernel đã được yêu cầu chạy một file nhưng không nhận dạng được định dạng executable phù hợp.

Các trường hợp thường gặp:

- Binary được biên dịch cho kiến trúc CPU khác.
- File không phải executable hợp lệ nhưng được đặt làm ENTRYPOINT/CMD.
- Script không có shebang hợp lệ ở dòng đầu khi được gọi trực tiếp.
- Shebang chứa ký tự xuống dòng Windows CRLF làm interpreter path bị sai.
- File bị hỏng, bị cắt cụt hoặc nội dung không phải binary/script như mong đợi.
- Image được build cho OS khác hoặc command trỏ tới executable không tương thích.
- Runtime/emulator không hỗ trợ định dạng hoặc kiến trúc đó.

Không phải mọi lỗi liên quan executable đều là ENOEXEC. Thiếu quyền thực thi thường tạo permission denied; thiếu interpreter hoặc dynamic loader thường tạo no such file or directory. Hãy đọc chính xác thông báo và kiểm tra file thay vì gộp mọi lỗi khởi động vào exec format error.

## 7. Kiểm tra kiến trúc của binary

Nếu image đã pull được nhưng process báo exec format error, hãy kiểm tra file entrypoint hoặc binary ứng dụng.

Trên Linux, các công cụ hữu ích:

~~~bash
file ./app
readelf -h ./app
uname -m
~~~

file có thể cho biết executable là ELF 64-bit x86-64, AArch64, script hay định dạng khác. readelf -h đọc ELF header và cho biết machine architecture. uname -m cho biết kiến trúc host kernel.

Ví dụ kết quả không tương thích:

~~~text
Host: aarch64
Binary: ELF 64-bit LSB pie executable, x86-64
~~~

Binary x86-64 không tự chạy native trên ARM64. Cần build lại binary cho arm64 hoặc dùng emulation đã cấu hình và được hỗ trợ.

Với Windows, dùng công cụ phù hợp như dumpbin, sigcheck hoặc thông tin PE header để xác định kiến trúc executable. Không dùng ELF tooling để phân tích PE binary.

### Kiểm tra binary bên trong image

Nếu container không thể start do entrypoint sai, có thể override entrypoint bằng một chương trình chẩn đoán tương thích với image:

~~~bash
docker run --rm --entrypoint /bin/sh app:1.0 -c 'uname -m; file /app/app'
~~~

Lệnh này chỉ dùng được khi image có /bin/sh và shell đó chạy được trên platform hiện tại. Nếu shell trong image cũng sai kiến trúc hoặc image distroless không có shell, hãy tạo container ở trạng thái chưa chạy, export/copy file ra môi trường chẩn đoán hoặc dùng công cụ image inspection phù hợp. Không giả định mọi image đều có shell.

## 8. Kiểm tra ENTRYPOINT và CMD

Dockerfile có thể dùng exec form hoặc shell form.

Exec form:

~~~dockerfile
ENTRYPOINT ["/app/server"]
CMD ["--port", "8080"]
~~~

Runtime gọi executable trực tiếp. File /app/server phải tồn tại, có quyền thực thi và tương thích với kernel/CPU của container host.

Shell form:

~~~dockerfile
ENTRYPOINT /app/server --port 8080
~~~

Shell form chạy thông qua shell mặc định của image, thường là /bin/sh -c trên Linux. Image tối giản có thể không có shell; khi đó shell form không phù hợp.

Kiểm tra cấu hình image:

~~~bash
docker image inspect app:1.0 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

Kiểm tra file mà entrypoint trỏ tới:

- Đường dẫn có đúng không?
- File có được COPY vào final stage không?
- Quyền execute đã được đặt chưa?
- Binary có đúng kiến trúc và định dạng không?
- Interpreter được khai báo có tồn tại trong image không?
- File có line ending phù hợp không?

Nếu Dockerfile dùng multi-stage build, hãy xác nhận binary được copy từ build stage đúng target architecture sang final stage, không copy nhầm artifact host.

## 9. Lỗi shebang và line ending của script

Một script được gọi trực tiếp cần có shebang hợp lệ ở dòng đầu, ví dụ:

~~~sh
#!/bin/sh
set -eu
exec /app/server "$@"
~~~

Shebang cho kernel biết interpreter cần dùng. Nếu file bắt đầu bằng nội dung không có shebang và được gọi trực tiếp, kernel có thể trả exec format error.

Trên Windows, file script có thể được lưu với CRLF. Khi đó dòng shebang có thể bị hiểu thành interpreter path chứa ký tự carriage return, dẫn tới lỗi không tìm thấy interpreter hoặc lỗi thực thi tùy cách gọi.

Kiểm tra line ending:

~~~bash
file entrypoint.sh
od -An -t x1 -N 32 entrypoint.sh
~~~

Nếu thấy cặp byte 0d 0a ở cuối dòng, file đang dùng CRLF. Có thể chuyển sang LF trong repository hoặc build pipeline. Ví dụ với công cụ dos2unix:

~~~bash
dos2unix entrypoint.sh
chmod +x entrypoint.sh
~~~

Có thể chuẩn hóa trong Git:

~~~gitattributes
*.sh text eol=lf
Dockerfile text eol=lf
~~~

Không nên chỉ thêm chmod mà bỏ qua shebang. Quyền execute không làm một script sai định dạng trở thành executable hợp lệ.

Nếu image không có /bin/sh, dùng interpreter thực sự tồn tại hoặc build image có runtime cần thiết. Một shebang trỏ tới /bin/bash sẽ thất bại nếu image chỉ có /bin/sh.

## 10. Build image đa nền tảng với Docker Buildx

Nếu cần phân phối image cho cả amd64 và arm64, hãy build cho nhiều platform và push image index lên registry.

~~~bash
docker buildx create --name multi-builder --use
docker buildx inspect --bootstrap

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/app:1.0 \
  --push \
  .
~~~

Kết quả push có thể là image index chứa manifest cho từng platform. Kiểm tra lại:

~~~bash
docker buildx imagetools inspect registry.example.com/team/app:1.0
~~~

Cần xác nhận output liệt kê đủ platform mong muốn. Chỉ chạy lệnh build thành công chưa chứng minh registry đã lưu index đúng; cần inspect artifact đã push.

### Vì sao cần --push cho multi-platform?

Một số image store hoặc cấu hình Docker Engine chỉ hỗ trợ nạp một platform vào local image store theo cách build thông thường. --push đưa kết quả multi-platform lên registry, nơi lưu index cùng các manifest con. Hỗ trợ --load đa nền tảng phụ thuộc image store và phiên bản Docker; không nên giả định mọi môi trường đều hỗ trợ.

Nếu chỉ thử nghiệm một platform local, có thể dùng:

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag app:arm64-test \
  --load \
  .
~~~

Lệnh này yêu cầu builder và image store hỗ trợ load artifact cho platform đã chọn.

## 11. Cross-compile đúng target architecture

Với ứng dụng biên dịch, build stage có thể chạy trên kiến trúc của builder nhưng tạo binary cho target platform.

Ví dụ Go multi-platform:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/server

FROM scratch
COPY --from=build /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
~~~

BuildKit cung cấp BUILDPLATFORM, TARGETOS và TARGETARCH để phân biệt nơi chạy build tool với platform đích. Ví dụ Go có thể cross-compile mà không cần chạy build stage dưới emulation cho target CPU.

Nếu dùng CGO hoặc native library, cross-compilation cần toolchain và sysroot đúng target. Không thể chỉ đổi GOARCH rồi giả định mọi dependency native sẽ tương thích.

Build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/app:1.0 \
  --push \
  .
~~~

Với ngôn ngữ khác, dùng target triple hoặc cơ chế cross-compile của toolchain tương ứng. Ví dụ Rust cần target phù hợp và linker/sysroot; C/C++ cần cross compiler; Java bytecode thường portable hơn nhưng native library trong image vẫn phụ thuộc OS/CPU.

## 12. Emulation với QEMU và binfmt_misc

Nếu không thể cross-compile, BuildKit có thể dùng QEMU user-mode emulation để chạy build command cho kiến trúc khác trên host. Trên Linux, cơ chế thường liên quan binfmt_misc và các interpreter QEMU đã đăng ký.

Kiểm tra builder:

~~~bash
docker buildx inspect --bootstrap
~~~

Output cho biết các platform builder hỗ trợ. Nếu thiếu platform target, cần cài/cấu hình emulation hoặc dùng builder native cho kiến trúc đó.

Emulation có các giới hạn:

- Build có thể chậm hơn đáng kể.
- Một số syscall hoặc hành vi kernel có thể khác.
- Một số phần mềm không hoạt động đúng dưới emulation.
- Test hiệu năng dưới QEMU không phản ánh hiệu năng native.
- Emulation không thay thế kiểm thử trên phần cứng target.

Với production release, nên kiểm thử image trên node hoặc runner native cho từng kiến trúc quan trọng, đặc biệt khi có native extension, database engine hoặc workload nhạy cảm hiệu năng.

## 13. Chọn platform khi pull hoặc run

Docker cho phép chỉ định platform rõ ràng:

~~~bash
docker pull --platform linux/amd64 nginx:latest
docker run --rm --platform linux/amd64 nginx:latest
~~~

Điều này yêu cầu registry có manifest linux/amd64. Nếu host là ARM64, Docker có thể cần emulation để chạy image amd64. Việc pull thành công không đảm bảo chạy được nếu emulator chưa được cấu hình.

Trong Docker Compose, có thể chỉ định platform cho service:

~~~yaml
services:
  legacy:
    image: registry.example.com/team/legacy:1.0
    platform: linux/amd64
~~~

Chỉ dùng khi đã xác nhận image platform và môi trường hỗ trợ. Việc ép platform có thể làm giảm hiệu năng hoặc không chạy được nếu thiếu emulation. Ưu tiên publish đúng platform cho môi trường đích thay vì ép toàn bộ deployment chạy kiến trúc khác.

## 14. Windows và Linux container

Không phải mọi image đều chạy được trên mọi Docker host.

- Linux container cần Linux kernel tương thích. Trên Windows/macOS với Docker Desktop, Linux container thường chạy trong Linux VM.
- Windows container cần Windows container host phù hợp; phiên bản Windows image và host có thể có yêu cầu tương thích riêng.
- Docker Desktop có thể chuyển giữa chế độ Linux containers và Windows containers trên môi trường hỗ trợ.
- Một Linux image không thể chạy trực tiếp bằng Windows container runtime, và ngược lại.

Kiểm tra daemon OS:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Nếu image là windows/amd64 nhưng daemon là linux/amd64, lỗi platform mismatch là điều có thể dự đoán. Cần dùng đúng container mode/host hoặc build image cho Linux nếu ứng dụng hỗ trợ.

## 15. Chẩn đoán theo thứ tự từ registry tới process

Khi gặp lỗi, nên kiểm tra từ lớp ngoài vào trong:

### Bước 1: Ghi nhận chính xác thông báo và lệnh

Lưu nguyên văn lỗi, image reference, tag/digest, lệnh pull/run, Docker context và host đang chạy daemon. Không vội đổi tag hoặc build lại trước khi xác định lỗi xảy ra ở pull, create hay start.

### Bước 2: Xác định platform của daemon

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
~~~

### Bước 3: Kiểm tra manifest index trên registry

~~~bash
docker buildx imagetools inspect registry.example.com/team/app:1.0
~~~

So sánh danh sách OS/architecture/variant với platform của daemon hoặc platform được chỉ định. Nếu không có entry phù hợp, build/publish thêm platform hoặc chọn image khác có hỗ trợ.

### Bước 4: Kiểm tra platform của image local

~~~bash
docker image inspect app:1.0 \
  --format '{{.Os}}/{{.Architecture}}'
~~~

Nếu platform image không khớp daemon, xác định image đã được pull/build bằng tùy chọn nào và có cần emulation hay không.

### Bước 5: Kiểm tra entrypoint và binary

~~~bash
docker image inspect app:1.0 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

Dùng file, readelf hoặc công cụ phù hợp để xác định binary. Kiểm tra script shebang, line ending, quyền execute và interpreter.

### Bước 6: Xác minh môi trường thực thi

Nếu platform khác host, xác nhận QEMU/binfmt hoặc runtime isolation tương ứng được cài và hỗ trợ. Nếu cùng platform mà vẫn lỗi, tập trung vào executable, script và file bị hỏng.

### Bước 7: Sửa ở đúng lớp và tái kiểm tra

- Thiếu manifest: build/push image index đa nền tảng.
- Binary sai kiến trúc: cross-compile hoặc build native cho target.
- Script sai shebang/line ending: sửa file và chuẩn hóa LF.
- Thiếu interpreter: thêm runtime cần thiết hoặc dùng executable phù hợp.
- Image OS không tương thích: build cho đúng OS/host mode.
- Emulation không hoạt động: cấu hình builder/host hoặc dùng native runner.

## 16. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| no matching manifest for linux/arm64 | Index chỉ có amd64 hoặc thiếu arm64 variant | Inspect index; build và push arm64 |
| Image pull được nhưng start báo exec format error | Entrypoint binary sai kiến trúc/định dạng | Dùng file/readelf kiểm tra binary và target |
| Chỉ lỗi trên ARM host | Image hoặc binary chỉ được build cho amd64 | Publish arm64 hoặc xác nhận emulation |
| Script entrypoint báo exec format error | Thiếu shebang hoặc file không phải script hợp lệ | Thêm shebang đúng và gọi interpreter phù hợp |
| Script báo bad interpreter | Shebang trỏ tới interpreter không tồn tại hoặc có CRLF | Kiểm tra path, chuyển line ending LF |
| permission denied | File không có execute bit hoặc policy/mount chặn | Kiểm tra mode, owner, mount và security options |
| no such file or directory dù file tồn tại | Dynamic loader/interpreter không tồn tại hoặc path sai | Kiểm tra shebang và ELF interpreter bằng readelf |
| illegal instruction | Binary dùng CPU instruction không hỗ trợ | Build target baseline phù hợp, kiểm tra CPU features |
| Windows image trên Linux daemon | OS platform không khớp | Dùng Windows container host hoặc Linux image |
| Buildx chỉ báo một platform | Builder thiếu emulation/native worker hoặc build chỉ target một platform | Kiểm tra buildx inspect và build flags |
| amd64 chạy trên ARM nhưng rất chậm | Đang dùng emulation | Build native arm64 nếu cần hiệu năng |
| Tag mới vẫn báo manifest cũ | Tag chưa được push đúng hoặc registry/cache chưa cập nhật | Inspect digest/index và pull theo digest đã xác minh |

## 17. Ví dụ xử lý một image chỉ có amd64

Giả sử registry có image:

~~~text
registry.example.com/team/reporting:2.0
~~~

Máy triển khai là ARM64 và pull báo:

~~~text
no matching manifest for linux/arm64/v8 in the manifest list entries
~~~

Quy trình:

1. Chạy docker info để xác nhận daemon là linux/arm64.
2. Chạy docker buildx imagetools inspect để xem image index.
3. Xác nhận registry chỉ có linux/amd64.
4. Kiểm tra Dockerfile và build pipeline có hỗ trợ target arm64 không.
5. Build thêm linux/arm64, kiểm tra binary/native dependency.
6. Push image index chứa cả amd64 và arm64.
7. Inspect lại tag và digest.
8. Pull/run trên ARM64 native và kiểm tra health/application test.

Nếu chưa thể build arm64, có thể chạy amd64 qua emulation trong môi trường hỗ trợ để tạm thời tương thích. Cần ghi nhận giới hạn hiệu năng và không coi đây là giải pháp lâu dài cho workload yêu cầu native performance.

## 18. Kiểm tra trên Kubernetes hoặc môi trường nhiều node

Trong cluster, các node có thể khác architecture. Một Pod có thể được schedule lên node ARM64 trong khi image chỉ có amd64, dẫn tới lỗi pull hoặc container start.

Kiểm tra node architecture:

~~~bash
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
~~~

Kiểm tra Pod và event:

~~~bash
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
~~~

Nếu workload chỉ hỗ trợ một kiến trúc, có thể ràng buộc node bằng nodeSelector hoặc node affinity:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/arch: amd64
~~~

Đây là giải pháp giới hạn scheduling, không tạo thêm hỗ trợ kiến trúc. Tốt hơn là publish multi-platform image nếu ứng dụng và dependency hỗ trợ. Khi dùng digest, cần hiểu digest có thể là index digest; runtime sẽ chọn manifest con theo node platform.

## 19. Phòng ngừa lỗi ngay trong pipeline

Để giảm lỗi platform mismatch và exec format error:

- Xác định danh sách platform đích ngay từ yêu cầu release.
- Build bằng Buildx với platform rõ ràng.
- Dùng cross-compilation theo TARGETOS và TARGETARCH khi phù hợp.
- Kiểm tra image index sau khi push.
- Lưu digest và platform vào release metadata.
- Scan/test từng manifest platform.
- Kiểm tra ELF/PE architecture của binary trong final image.
- Chuẩn hóa script về LF và kiểm tra shebang/interpreter.
- Chạy smoke test trên native runner cho mỗi kiến trúc quan trọng.
- Không giả định build thành công trên một máy đồng nghĩa chạy được trên mọi host.
- Kiểm tra base image và native dependencies có cùng platform.
- Triển khai theo digest đã xác minh thay vì tag thay đổi không kiểm soát.

Một release đa nền tảng cần có bằng chứng rằng mỗi platform manifest tồn tại và có thể chạy. Chỉ kiểm tra image index có đủ descriptor vẫn chưa đủ nếu binary trong một manifest bị build sai target.

## 20. Checklist chẩn đoán

| Hạng mục | Câu hỏi |
| --- | --- |
| Error stage | Lỗi xuất hiện lúc pull, create hay start? |
| Daemon platform | Docker Engine đang chạy OS/architecture nào? |
| Requested platform | Có chỉ định platform ở CLI hoặc Compose không? |
| OCI index | Index có manifest cho OS/architecture/variant yêu cầu không? |
| Digest | Tag/digest đang dùng có phải artifact đã kiểm tra không? |
| Local image | Metadata image local báo platform gì? |
| Entrypoint | Entrypoint/CMD trỏ tới file nào? |
| Binary | ELF/PE machine architecture có khớp target không? |
| Script | Shebang hợp lệ, LF và execute permission đã đúng chưa? |
| Interpreter | Shell/runtime/dynamic loader có tồn tại trong image không? |
| Emulation | QEMU/binfmt có được cấu hình nếu cần chạy foreign architecture không? |
| Build pipeline | Có build và push tất cả platform đích không? |
| Runtime test | Đã smoke test trên native node/runner chưa? |
| Cluster | Pod có bị schedule lên node không hỗ trợ image không? |

## Những ngộ nhận thường gặp

**“Chỉ cần thêm platform là chuyển đổi được image.”** Tùy chọn này chọn manifest phù hợp nếu image đã có. Nó không biên dịch lại binary hay tạo manifest còn thiếu.

**“Pull thành công nghĩa là container chắc chắn chạy được.”** Pull chỉ xác nhận artifact được tải/chọn. Entrypoint, binary, interpreter và runtime vẫn có thể không tương thích.

**“exec format error luôn do CPU architecture.”** Có thể do binary sai định dạng, script thiếu shebang, file bị hỏng hoặc OS mismatch. Cần kiểm tra executable cụ thể.

**“Image tag giống nhau thì nội dung platform giống nhau.”** Tag có thể trỏ tới index nhiều platform hoặc bị cập nhật. Hãy kiểm tra digest và manifest.

**“Buildx build thành công là đã có image đa nền tảng trên registry.”** Phải push đúng cách và inspect index sau đó để xác nhận các manifest đã được publish.

**“QEMU làm image chạy như native.”** Emulation có giới hạn và overhead. Cần kiểm thử native trên kiến trúc đích.

**“Docker client architecture quyết định platform container.”** Platform thực thi phụ thuộc Docker Engine/host runtime và platform được yêu cầu, không chỉ máy đang chạy CLI.

## Kết luận

Lỗi no matching manifest cho biết registry không có manifest phù hợp với OS/architecture/variant mà Docker Engine yêu cầu. Lỗi exec format error thường xuất hiện khi kernel không thể thực thi file entrypoint hoặc command do binary sai kiến trúc/định dạng, script thiếu shebang hoặc file không hợp lệ. Hãy phân biệt lỗi ở bước resolve image với lỗi lúc khởi chạy process.

Quy trình chẩn đoán nên bắt đầu từ platform của daemon, kiểm tra OCI index và digest, sau đó kiểm tra metadata image local, ENTRYPOINT/CMD, binary header, shebang và interpreter. Để phòng ngừa, build/publish image đa nền tảng bằng Buildx, cross-compile đúng target, chuẩn hóa script và kiểm thử trên native runner cho từng kiến trúc quan trọng. Khi mỗi manifest được liên kết đúng với artifact và được xác minh trước khi triển khai, nhóm vận hành có thể xử lý platform mismatch và exec format error nhanh hơn, đồng thời giảm lỗi lặp lại giữa các môi trường.
