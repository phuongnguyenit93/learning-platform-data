# Phụ thuộc nhị phân, thư viện hệ thống và lỗi exec format error

Một image Docker có thể build thành công trên laptop `amd64`, được đẩy lên registry và tải về máy chủ `arm64`, nhưng container vừa khởi động đã lỗi `exec format error`. Một trường hợp khác: file binary có mặt, quyền execute đã được cấp, kiến trúc CPU cũng đúng nhưng runtime báo `no such file or directory`. Có khi ứng dụng Node.js chạy tốt trên Debian nhưng module native lại không nạp được khi chuyển sang Alpine.

Những lỗi đó thường liên quan đến **nền tảng đích (OS/architecture/variant)**, **định dạng executable**, **dynamic loader**, **shared library**, hoặc **cách sao chép artifact giữa các stage**. Chạy được `docker build` không bảo đảm artifact cuối chạy được trên mọi máy; cần xác định binary được biên dịch cho nền tảng nào và runtime image có đúng những thành phần binary cần hay không.

Bài học nằm trong chương **Đa nền tảng** của Docker, kết hợp kiến thức Docker Engine, image/manifest, Dockerfile, BuildKit/Buildx, multi-stage build, network, volume, giới hạn tài nguyên và bảo mật chuỗi cung ứng. Trọng tâm là hiểu nguyên nhân và chẩn đoán được lỗi, không chỉ thử đi thử lại `--platform`.

Sau bài này, bạn có thể:

- Phân biệt `linux/amd64`, `linux/arm64`, `linux/arm/v7` và vai trò của OS/architecture/variant.
- Giải thích khác nhau giữa lỗi `exec format error`, thiếu ELF interpreter, thiếu shared library, sai libc và lỗi permission.
- Đọc metadata image, multi-platform manifest và thông tin kiến trúc của binary.
- Dùng Buildx, biến `BUILDPLATFORM`/`TARGETPLATFORM`/`TARGETOS`/`TARGETARCH` và cross-compilation với Go.
- Hiểu giới hạn của QEMU emulation, native builders và trường hợp native dependency phải được build cho đúng platform.
- Thiết kế runtime stage có đúng binary, shared libraries, CA certificates, thư mục ghi và quyền thực thi.
- Kiểm thử từng platform thay vì kết luận chỉ từ việc build/push thành công.

## 1. Ba lớp tương thích phải khớp nhau

Một ứng dụng thực thi trong container phụ thuộc ít nhất ba lớp:

1. **Image platform:** OS và kiến trúc mà manifest/image config khai báo, ví dụ `linux/amd64`.
2. **Binary platform:** hệ điều hành, CPU ISA và ABI mà chương trình thực sự được biên dịch cho, ví dụ ELF x86-64 Linux hoặc ELF AArch64 Linux.
3. **Runtime dependencies:** dynamic loader, libc, các file `.so`, chứng chỉ CA, dữ liệu timezone/locale, interpreter và những file khác mà ứng dụng cần.

Ba lớp không phải lúc nào cũng được Docker kiểm tra hoàn chỉnh trong lúc build. Một Dockerfile có thể copy một binary ARM vào image có metadata `linux/amd64`. Manifest trỏ tới image hợp lệ nhưng kernel không chạy được binary trên host x86-64 khi không có tầng emulation tương thích.

~~~mermaid
flowchart TD
    A["docker run / Compose"] --> B["Chọn image theo OS/arch/variant"]
    B --> C["Runtime khởi động ENTRYPOINT/CMD"]
    C --> D{"Executable đúng CPU/OS/định dạng?"}
    D -->|Không| E["exec format error hoặc lỗi loader khác"]
    D -->|Có| F{"Interpreter và shared libs tồn tại?"}
    F -->|Không| G["No such file, shared-library load error"]
    F -->|Có| H{"Permission và runtime config hợp lệ?"}
    H -->|Không| I["Permission denied / lỗi cấu hình"]
    H -->|Có| J["Ứng dụng bắt đầu chạy"]
~~~

Image nhỏ không phải lúc nào cũng tốt hơn nếu thiếu dependency. Một Dockerfile multi-stage chỉ nên copy **đủ** artifact và dữ liệu runtime, chứ không mặc định chỉ copy một file binary là chạy được.

## 2. OS/architecture/variant là gì?

Trong Docker, platform thường viết theo dạng:

~~~text
os/architecture[/variant]
~~~

Ví dụ:

| Platform | Ý nghĩa phổ biến | Lưu ý |
| --- | --- | --- |
| `linux/amd64` | Linux, kiến trúc x86-64 | Thường gặp trên máy chủ Intel/AMD |
| `linux/arm64` | Linux, AArch64 64-bit | Máy chủ ARM, một số máy phát triển ARM |
| `linux/arm/v7` | Linux, ARM 32-bit variant v7 | **Không** tương đương arm64 |
| `linux/386` | Linux, x86 32-bit | Phải có image và chương trình tương thích |
| `windows/amd64` | Windows containers trên x86-64 | Không thể mặc định chạy như Linux container |

Tên `amd64` là tên kiến trúc theo quy ước Docker/Go; CPU thực tế có thể do Intel hoặc AMD sản xuất. `arm64` là 64-bit, khác hoàn toàn `arm/v7` 32-bit. Platform không chỉ là loại CPU: `windows/amd64` và `linux/amd64` đều x86-64 nhưng khác hệ điều hành, định dạng executable và API runtime.

**Host platform, build platform và target platform có thể khác nhau.** Ví dụ laptop ARM64 chạy Docker Desktop, builder có thể thực hiện build cho `linux/arm64` tại chỗ, hoặc dùng cross-compiler để tạo binary `linux/amd64`. Khi có QEMU emulation, một phần lệnh build `amd64` còn có thể chạy trên host ARM64 dù không native.

### 2.1. Docker Engine, Docker Desktop và host

Docker Desktop trên Windows/macOS chạy Linux containers qua backend Linux/VM. Vì thế `uname -m` trong container hay PID từ `docker inspect` phản ánh môi trường Linux/backend đang thực thi, không nhất thiết là tên CPU hay tiến trình của host Windows theo cách người dùng kỳ vọng.

Các lệnh tham khảo:

~~~bash
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

`docker info` cho biết OS/architecture của Docker Engine. `docker buildx ls` liệt kê builder, driver và các platform được ghi nhận; `docker buildx inspect --bootstrap` khởi tạo/kiểm tra builder đang chọn. Danh sách platform được quảng bá **chưa phải bằng chứng** mọi ứng dụng trên platform đó sẽ chạy đúng, nhất là khi cần emulator hoặc native libraries riêng.

## 3. Manifest list / OCI image index chọn đúng biến thể như thế nào?

Một tag image đa nền tảng có thể trỏ tới **OCI image index** hoặc Docker manifest list. Index chứa nhiều descriptor tới image manifests cho các platform. Khi pull/run, client và Engine thường chọn biến thể thích hợp với platform được yêu cầu và khả năng runtime.

~~~mermaid
flowchart TD
    A["registry.example/app:1"] --> B["OCI index / manifest list"]
    B --> C["linux/amd64 manifest"]
    B --> D["linux/arm64 manifest"]
    B --> E["linux/arm/v7 manifest"]
    C --> F["Config + layers x86-64"]
    D --> G["Config + layers AArch64"]
    E --> H["Config + layers ARMv7"]
~~~

Một tag **không bắt buộc** là multi-platform. Nó có thể chỉ trỏ tới image một platform. Việc nhiều platform có mặt trong index cũng không chứng minh các binary thực tế bên trong từng image đúng kiến trúc, vì một Dockerfile có thể copy sai artifact.

Các lệnh cần biết:

~~~bash
docker buildx imagetools inspect alpine:3.21
docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:3.21
~~~

Lệnh thứ nhất xem manifest/metadata đa nền tảng từ image tham chiếu (thường là registry); lệnh thứ hai xem **biến thể image có trong image store cục bộ**, phụ thuộc image mà bạn đã pull và backend/image store. Chúng không phải hai cách trả về cùng một danh sách.

Nếu chưa có `alpine:3.21` trong local store, hãy pull image trước; `docker buildx imagetools inspect` cần có khả năng truy cập nguồn registry. Không suy ra image chỉ có một architecture chỉ vì `docker image inspect` hiển thị một giá trị `Architecture`.

### 3.1. --platform làm gì và không làm gì?

~~~bash
docker pull --platform linux/amd64 alpine:3.21
docker run --rm --platform linux/amd64 alpine:3.21 uname -m
~~~

`--platform` yêu cầu chọn image/variant cho một platform. Nó **không tự biến** CPU ARM thành CPU x86-64, cũng không cross-compile lại ứng dụng bị đóng gói sai. Nếu host không chạy native platform này, cần emulation như QEMU đã được cấu hình, hoặc chạy trên host phù hợp. Trên một số môi trường, pull thành công nhưng `docker run` vẫn thất bại khi bắt đầu thực thi.

Không dùng `--platform` để che lỗi đóng gói. Nếu image được gắn tag `linux/arm64` nhưng binary bên trong là x86-64, phải sửa **bản build của image** chứ không chỉ thay cờ runtime.

## 4. exec format error: lỗi xảy ra ở đâu?

Một thông báo thường gặp:

~~~text
exec /app/server: exec format error
~~~

Trên Linux, lỗi dạng này thường xuất hiện khi kernel/runtime không nhận diện executable phù hợp để chạy: ví dụ binary ELF biên dịch cho CPU khác, executable không đúng định dạng cho môi trường hiện tại, hoặc một script thiếu shebang phù hợp khi được thực thi trực tiếp. Nó cũng có thể xuất hiện khi chạy một chương trình qua emulation chưa được cấu hình.

Các nhóm nguyên nhân:

| Nguyên nhân | Ví dụ | Hướng xác minh |
| --- | --- | --- |
| CPU architecture sai | ELF AArch64 trên Linux x86-64 không có emulator | `file`, `readelf -h` của binary, so với platform chạy |
| OS/binary format sai | File Mach-O macOS hoặc PE Windows trong Linux container | Kiểm tra file format và cách biên dịch |
| Image metadata không khớp artifact | Image khai báo `arm64` nhưng `COPY` nhầm binary `amd64` | Kiểm tra cả image config **và** ELF header |
| Script không có shebang | `ENTRYPOINT ["/app/start.sh"]` nhưng file không bắt đầu `#!` | Kiểm tra dòng đầu script và quyền execute |
| Emulation chưa sẵn sàng | Chạy ARM64 trên máy x86-64 mà binfmt/QEMU không hỗ trợ | Thử trên native ARM64; kiểm tra builder và binfmt |
| Script/binary bị hỏng hoặc tải sai | File HTML/response lỗi được lưu với tên executable | Kiểm tra loại file và checksum nguồn |

**Không phải mọi lỗi khởi chạy đều là exec format error.** Nếu binary đúng kiến trúc nhưng dynamic loader được ghi trong ELF không tồn tại, Linux thường trả lỗi dạng `no such file or directory`. Nếu loader có nhưng thư viện phụ thuộc bị thiếu, thông báo có thể là `error while loading shared libraries`. Nếu file không có quyền chạy, thông báo là `permission denied`. Cần đọc **nguyên văn lỗi** và theo thứ tự kiểm tra, không sửa tất cả bằng `chmod +x`.

### 4.1. Phân biệt một số thông báo phổ biến

| Triệu chứng | Giả thuyết chính | Kiểm tra |
| --- | --- | --- |
| `exec format error` | Sai architecture/OS/định dạng; script thiếu shebang | Header ELF, dòng đầu script, platform |
| `no such file or directory` dù file có | Thiếu interpreter/ELF loader; đường dẫn sai; CRLF trong shebang | `readelf -l`, `file`, ký tự cuối dòng |
| `error while loading shared libraries: libX.so...` | Thiếu shared library hoặc search path | `ldd`/`readelf -d` trên môi trường tương thích |
| `Permission denied` | Thiếu execute bit, quyền thư mục, mount `noexec` hoặc policy | `ls -l`, `id`, mount/LSM |
| `exec user process caused: ...` | Chuỗi lỗi từ runtime, nguyên nhân nằm sau dấu hai chấm | Đọc phần lỗi cụ thể |
| `Illegal instruction` | Binary dùng CPU instruction không có trên CPU mục tiêu | Cờ compiler, ISA baseline, platform thật |
| `Cannot find module` hoặc `invalid ELF header` trong Node | Native addon sai ABI/platform hoặc file bị hỏng | `node_modules`, Node ABI, libc, arch |
| `GLIBC_2.xx not found` | Phiên bản glibc trên runtime quá cũ so với binary | Phiên bản glibc cần và có sẵn |

Đây là gợi ý chẩn đoán, không phải ánh xạ lỗi 1–1 tuyệt đối. Chẳng hạn, script CRLF có thể báo `bad interpreter` hoặc `not found` tùy shell và cách gọi; quyền và chính sách bảo mật có thể cùng ảnh hưởng.

## 5. ELF header và dynamic loader: hai kiểm tra khác nhau

Binary Linux thường dùng **ELF (Executable and Linkable Format)**. ELF header mô tả loại executable, kiến trúc (`e_machine`), 32/64-bit và các thông tin liên quan. Một binary **dynamically linked** còn có thể chứa đường dẫn chương trình loader (ELF interpreter) như:

~~~text
/lib64/ld-linux-x86-64.so.2
/lib/ld-musl-x86_64.so.1
/lib/ld-linux-aarch64.so.1
~~~

Đây chỉ là **ví dụ** đường dẫn loader cho một số runtime, không phải danh sách bắt buộc cho mọi distribution. Kernel cần tìm được interpreter tương ứng; interpreter sau đó cần tìm những shared libraries mà chương trình yêu cầu.

Trong một **môi trường Linux debug có công cụ phù hợp**, có thể kiểm tra:

~~~bash
file /path/to/server
readelf -h /path/to/server
readelf -l /path/to/server
readelf -d /path/to/server
~~~

Các công cụ này không có sẵn trong `scratch` hoặc nhiều image tối giản. Nếu kiểm tra từ build stage, cần cài chúng trong **stage debug được kiểm soát**; không nhất thiết thêm vào image production. `readelf -l` cho biết chương trình có yêu cầu interpreter nào; `readelf -d` có thể cho biết `NEEDED` libraries với ELF dynamic. `file` thường chỉ ra `x86-64` hay `aarch64`.

Ví dụ output rút gọn của một ELF x86-64:

~~~text
ELF 64-bit LSB executable, x86-64 ...
Machine: Advanced Micro Devices X86-64
Requesting program interpreter: /lib64/ld-linux-x86-64.so.2
~~~

Nếu image runtime là Alpine (musl) nhưng binary được biên dịch theo glibc và cần `/lib64/ld-linux-x86-64.so.2`, chỉ `COPY` binary vào Alpine không tự làm xuất hiện glibc loader. Kết quả có thể là lỗi file “không tồn tại” dù binary vẫn ở đó.

### 5.1. glibc và musl không thay thế nhau tùy tiện

Debian/Ubuntu thường dùng **glibc**, trong khi Alpine chủ yếu dùng **musl libc**. Các thư viện hệ thống không phải những file có thể chép bừa từ distribution này sang distribution khác.

Ví dụ:

~~~dockerfile
# Ý tưởng NGUY CƠ LỖI ABI: build ở Debian rồi copy sang Alpine tùy tiện.
FROM debian:bookworm AS build
# Biên dịch một binary phụ thuộc glibc...

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /usr/local/bin/server
CMD ["/usr/local/bin/server"]
~~~

Đoạn này minh họa **rủi ro**, không phải một Dockerfile hoàn chỉnh có thể build do không có lệnh tạo `/out/server`. Phải quyết định runtime base dựa trên ABI và shared libraries của artifact thực tế. Với binary glibc, runtime dùng Debian slim hoặc một runtime image glibc phù hợp thường đơn giản hơn cố vá Alpine cho tương thích.

### 5.2. Static và dynamic linking

| Kiểu | Ưu điểm | Điều cần xác minh |
| --- | --- | --- |
| Static/ít dependency động | Dễ đưa vào `scratch`/distroless, ít file runtime | CPU/OS, CA certificates, timezone, chính sách DNS, filesystem |
| Dynamic | Có thể tận dụng thư viện được vá bảo mật ở runtime base | Đúng loader, ABI, phiên bản, đường dẫn và architecture của `.so` |

Một binary Go với `CGO_ENABLED=0` và chỉ dùng thư viện chuẩn thường có thể chạy trong `scratch`. Điều đó **không có nghĩa** mọi chương trình Go đều có thể vô hiệu hóa cgo hoặc không cần dữ liệu hệ thống. Go app có SQLite qua cgo, native bindings hay mã phụ thuộc libc có thể yêu cầu toolchain và runtime khác.

## 6. Ví dụ thực hành: tạo đúng binary cho amd64 và arm64

Thử nghiệm dùng một HTTP server Go tối giản để tránh phụ thuộc dynamic library. Ta build cho `linux/amd64` và `linux/arm64` bằng Buildx với một Dockerfile multi-stage. **Để chạy mỗi biến thể trên host khác kiến trúc**, vẫn cần host native tương ứng hoặc QEMU/emulation.

Tạo thư mục:

~~~text
multiarch-lab/
├── Dockerfile
├── go.mod
├── main.go
└── .dockerignore
~~~

`go.mod`:

~~~go
module example.com/multiarch-lab

go 1.24
~~~

`main.go`:

~~~go
package main

import (
    "context"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "runtime"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("/info", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain")
        fmt.Fprintf(w, "goos=%s goarch=%s\n", runtime.GOOS, runtime.GOARCH)
    })
    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    stop, cancelSignals := signal.NotifyContext(
        context.Background(), syscall.SIGTERM, syscall.SIGINT,
    )
    defer cancelSignals()
    shutdownDone := make(chan struct{})
    go func() {
        defer close(shutdownDone)
        <-stop.Done()
        ctx, cancel := context.WithTimeout(context.Background(), 7*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("shutdown: %v", err)
            _ = server.Close()
        }
    }()

    log.Println("listening on :8080")
    if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
        log.Printf("listen: %v", err)
        os.Exit(1)
    }
    <-shutdownDone
    log.Println("stopped")
}
~~~

Endpoint `/info` trả về các hằng `runtime.GOOS` và `runtime.GOARCH` được nhúng khi biên dịch. Chúng cho biết **target của binary đang chạy**, không phải lệnh kiểm tra trực tiếp mọi đặc điểm CPU host. Ứng dụng xử lý SIGTERM để hỗ trợ dừng container.

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1

# Chạy Go compiler trên platform của builder.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

# Các ARG tự động của BuildKit phải khai báo trong stage để RUN đọc được.
ARG TARGETOS
ARG TARGETARCH
COPY go.mod ./
COPY main.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server .

# Chỉ đưa binary đích vào image cuối.
FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

Tạo `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
dist
bin
~~~

**Giải thích:**

- `FROM --platform=$BUILDPLATFORM` khiến stage Go compiler dùng platform nơi builder hoạt động, tránh phải giả lập cả compiler khi cross-compilation được ngôn ngữ hỗ trợ.
- `TARGETOS` và `TARGETARCH` do BuildKit cung cấp theo platform đích. Khai báo lại bằng `ARG` trong stage cho phép lệnh shell `RUN` đọc chúng.
- `GOOS=$TARGETOS GOARCH=$TARGETARCH` biên dịch **binary thực sự cho target**. Nếu chỉ dùng `FROM --platform=$BUILDPLATFORM` mà bỏ hai biến này, bạn có thể vô tình copy binary host vào image target khác.
- `CGO_ENABLED=0` tạo binary không cần cgo cho chương trình Go thuần của ví dụ; điều này không phù hợp với mọi dự án.
- Runtime image `scratch` không có shell, package manager hoặc libc. Với ứng dụng này, không cần copy thư viện động; nếu bổ sung HTTPS outbound, timezone hoặc file runtime khác thì phải đánh giá thêm.
- `USER 10001:10001` áp dụng danh tính không đặc quyền, dù `scratch` không có mục tên tương ứng trong `/etc/passwd`.

### 6.1. Build và thử một platform native

Ví dụ build `linux/amd64`:

~~~bash
docker buildx version
docker buildx ls
docker buildx build --platform linux/amd64 --progress=plain --load -t multiarch-lab:amd64 .
docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:amd64
~~~

Nếu đang ở host ARM64, build này vẫn có thể cross-compile Go, nhưng chạy image `amd64` tại chỗ cần môi trường hỗ trợ emulation. Nếu host thật là x86-64 Linux, đây thường là trường hợp native.

Chạy trên host hỗ trợ `amd64`:

~~~bash
docker run -d --name multiarch-demo -p 127.0.0.1:8089:8080 multiarch-lab:amd64
docker logs --tail 20 multiarch-demo
~~~

Trong browser hoặc terminal của host:

~~~bash
curl http://127.0.0.1:8089/info
~~~

Kết quả mong đợi:

~~~text
goos=linux goarch=amd64
~~~

Dọn đúng container thử nghiệm:

~~~bash
docker stop multiarch-demo
docker rm multiarch-demo
~~~

Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` khi cần cú pháp curl. Image `scratch` không có `sh` nên không dùng `docker exec -it multiarch-demo sh` để kiểm tra; hãy dựa vào HTTP endpoint, logs và image metadata.

### 6.2. Build riêng ARM64, không nhất thiết chạy tại chỗ

~~~bash
docker buildx build --platform linux/arm64 --progress=plain --load -t multiarch-lab:arm64 .
docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:arm64
~~~

Nếu builder hỗ trợ cross-compilation của ví dụ và export single-platform ra image store, build có thể thành công trên host x86-64. Nhưng `docker run multiarch-lab:arm64` trên x86-64 **không chắc chạy được** nếu thiếu QEMU/binfmt. Hãy kiểm thử image ARM64 trên máy ARM64 thật hoặc môi trường emulation được kiểm soát.

Với một số driver hoặc Docker Engine image store, `--load` chỉ hỗ trợ kết quả single-platform. Hai lệnh trên tạo hai tag riêng để thuận tiện thử nghiệm. Để xuất **một tag multi-platform**, dùng build với nhiều giá trị `--platform` và `--push` tới registry khi được phép, như phần tiếp theo.

### 6.3. Phát hành một tag có hai platform

Mẫu dành cho pipeline có registry và quyền push:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --progress=plain --push -t registry.example.com/team/multiarch-lab:1 .
docker buildx imagetools inspect registry.example.com/team/multiarch-lab:1
~~~

`registry.example.com` là tên minh họa, không phải registry được cấu hình sẵn. Thay bằng registry được tổ chức cho phép; đăng nhập/ủy quyền trước, áp dụng tag/digest và quy trình scan theo chính sách.

Khi push thành công, Buildx có thể tạo image index với các biến thể `amd64` và `arm64`. Ở môi trường hỗ trợ provenance/SBOM attestations, index có thể có thêm descriptor phục vụ metadata; không mặc định mọi descriptor đều là một image chạy được. Xem từng manifest theo `platform` và xác minh runtime.

## 7. Ba chiến lược multi-platform: chọn thế nào?

Buildx hỗ trợ nhiều cách tổ chức build, với ưu và nhược điểm khác nhau:

| Chiến lược | Cơ chế | Phù hợp | Điểm cần cảnh giác |
| --- | --- | --- | --- |
| QEMU emulation | Giả lập thực thi chương trình từ architecture khác | Bước build chưa hỗ trợ cross-compile; bài thử nhỏ | CPU-intensive build có thể chậm; emulation phải được cấu hình |
| Nhiều native nodes | Builder có worker cho từng architecture | CI/CD lớn cần hiệu năng và chạy thử native | Quản trị node, phiên bản toolchain, quyền và độ nhất quán |
| Cross-compilation | Compiler chạy trên host, xuất binary cho target | Go, Rust/C toolchain có target rõ | Phải chọn đúng target ABI, shared library và link dependencies |

### 7.1. QEMU/binfmt: không phải ma thuật

Trên Linux, QEMU user-mode emulation cùng cơ chế `binfmt_misc` có thể đăng ký trình xử lý binary khác kiến trúc để lệnh chạy được. Docker Desktop thường cung cấp hỗ trợ emulation nhất định, nhưng khả năng và hiệu năng tùy phiên bản và cấu hình. Docker Engine Linux thuần có thể cần chuẩn bị binfmt/QEMU riêng theo quyền quản trị host.

Không chạy ngẫu nhiên một container `--privileged` từ Internet để cài binfmt trên máy công ty. Nếu cần thay đổi cấu hình host, sử dụng hướng dẫn chính thức và quy trình phê duyệt của đội vận hành.

**Nếu thiếu emulation**, `docker pull --platform linux/arm64` vẫn có thể thành công, nhưng chạy `ENTRYPOINT` ARM64 trên CPU x86-64 có thể báo `exec format error`. Ngược lại, nếu QEMU hoạt động, lỗi trong ứng dụng vẫn có thể xuất hiện do thư viện runtime sai hoặc thiếu; emulation chỉ giúp thực thi ISA phù hợp, không tự sửa ABI hay dữ liệu.

### 7.2. Build native trên nhiều node

Một builder có nhiều node `amd64` và `arm64` có thể chọn worker phù hợp với platform của từng phần build. Native thường thuận lợi khi có native dependencies hoặc test cần đánh giá hành vi thực. Nhưng để kiểm thử toàn hệ thống, pipeline vẫn phải chạy test thích hợp trên từng node/platform, không chỉ build image.

Trên môi trường nhiều node, quy trình cần kiểm soát quyền builder, cache isolation, nguồn base image và các image digest; tránh để khác biệt package repository hoặc toolchain làm kết quả hai platform lệch nhau.

### 7.3. Cross-compile và các tham số BuildKit

Các biến platform BuildKit thường dùng:

| Biến | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `BUILDPLATFORM` | Platform đang thực thi stage build | `linux/amd64` |
| `BUILDOS` / `BUILDARCH` | OS/architecture của build platform | `linux` / `amd64` |
| `TARGETPLATFORM` | Platform được yêu cầu cho output | `linux/arm64` |
| `TARGETOS` / `TARGETARCH` | OS/architecture đích | `linux` / `arm64` |
| `TARGETVARIANT` | Variant của target nếu có | `v7` khi target `linux/arm/v7` |

BuildKit cung cấp các automatic platform ARG ở phạm vi toàn cục cho Dockerfile; nếu muốn dùng giá trị trong `RUN` của một stage, hãy khai báo `ARG TARGETOS`, `ARG TARGETARCH` ... trong stage đó. Không tự suy target từ `uname -m`, vì `uname` mô tả môi trường đang thực thi lệnh (có thể là build host hoặc emulated runtime), **không phải** artifact mà compiler đã tạo.

Đặc biệt, với `linux/arm/v7`, compiler/toolchain có thể cần thêm giá trị biến variant (ví dụ `GOARM` trong Go) hoặc target triple phù hợp. Không suy rằng `TARGETARCH=arm` đủ để phân biệt mọi thế hệ ARM 32-bit.

## 8. Multi-stage: lỗi sao chép artifact sai kiến trúc

Đây là lỗi dễ xảy ra khi dùng `COPY --from` để tối ưu image:

~~~dockerfile
# MẪU DỄ SAI — chỉ minh họa.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Nếu builder x86-64 tạo `/out/server` mặc định x86-64, nhưng bạn build target `linux/arm64`, final image có thể mang metadata ARM64 và **binary x86-64**. Lỗi chỉ xuất hiện lúc chạy trên ARM64: `exec format error`. Việc Dockerfile có `FROM --platform=$BUILDPLATFORM` **chưa đủ**; bắt buộc compiler phải được cấu hình target.

Sửa bằng:

~~~dockerfile
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/server .
~~~

Các dòng này đặt **trong stage build**, sau `FROM`. Với cgo hoặc dynamic library, việc cross-compile phức tạp hơn: compiler, sysroot, linker và thư viện đích phải khớp platform, libc và ABI. Không copy một binary đã cross-compile thành công rồi suy luận mọi lib đã sẵn có trong runtime stage.

### 8.1. COPY file khác kiến trúc không làm Docker tự chuyển đổi

Tương tự, `COPY --from=builder /app/node_modules /app/node_modules` chỉ sao chép file, **không** biên dịch lại native addon cho platform runtime. Nếu builder chạy `amd64` nhưng image chạy `arm64`, những file `*.node` có thể gây lỗi khi `require()` hoặc khởi động.

Với Node.js:

- Tách dependency thuần JavaScript và native dependencies.
- Cài/build native modules trong stage có platform/libc tương ứng với runtime, hoặc dùng cơ chế cross-compilation được package hỗ trợ.
- Kiểm soát Node ABI/version và lockfile.
- Tránh dùng một thư mục `node_modules` duy nhất cho mọi platform hoặc copy từ host macOS vào Linux image.

Với Java, bytecode thường có tính portable cao hơn giữa CPU architectures nếu JVM phù hợp, nhưng **JNI/native libraries** vẫn phụ thuộc OS/arch/libc. Với Python, wheel `.whl` có platform tags và có thể chứa C extensions; với Rust/C/C++, artifact phụ thuộc target triple, libc, loader và linker. “Ngôn ngữ đa nền tảng” không đồng nghĩa “mọi file được build là đa nền tảng”.

## 9. Thư viện hệ thống và dữ liệu runtime trong image tối giản

Sau khi giải quyết kiến trúc CPU, cần xác định **những phụ thuộc nào thực sự phải có trong final stage**. Ví dụ một chương trình gọi HTTPS có thể cần CA bundle; ứng dụng xử lý múi giờ theo tên cần zoneinfo; binary dynamic cần đúng loader và shared libraries.

| Phụ thuộc | Triệu chứng khi thiếu | Cách thiết kế |
| --- | --- | --- |
| ELF loader | File executable có mặt nhưng chạy báo `no such file or directory` | Chọn runtime base tương thích ABI hoặc static build phù hợp |
| Shared library `.so` | `error while loading shared libraries` | Đóng gói đúng phiên bản/kiến trúc qua runtime base đáng tin cậy |
| glibc symbol version | `GLIBC_2.xx not found` | Build với phiên bản baseline phù hợp runtime hoặc cập nhật base |
| Musl/glibc compatibility | Addon/binary không chạy sau khi đổi Debian ↔ Alpine | Tránh trộn ABI không kiểm chứng, build native deps theo runtime |
| CA certificates | HTTPS/TLS verification thất bại | Copy/install trust store được quản lý |
| TZ database / locales | Không nạp được timezone, lỗi format | Bổ sung khi có nhu cầu thực |
| `/etc/passwd` / `/etc/group` | User lookup lỗi dù UID số hợp lệ | Thêm dữ liệu tài khoản phù hợp hoặc dùng runtime base có sẵn |
| Thư mục cache/temp | `EACCES` hoặc `ENOENT` khi ghi | Tạo/cấp owner hoặc mount riêng |
| Script interpreter | Script có shebang nhưng `/bin/sh`/`python` không tồn tại | Chọn image có interpreter hoặc đưa executable đúng loại |

### 9.1. Không copy toàn bộ libc từ builder một cách máy móc

Một số người sửa lỗi `no such file or directory` bằng cách chép vài file `.so` từ builder vào runtime scratch. Cách đó có thể bỏ sót dependency bắc cầu, sai loader, sai symbolic link, thiếu dữ liệu runtime hoặc khiến cập nhật bản vá khó quản lý. Khi một ứng dụng cần dynamic libraries, dùng runtime base tương thích và được duy trì thường an toàn, dễ bảo trì hơn.

Nếu bắt buộc tạo image cực nhỏ, cần kiểm tra **dependency closure** bằng công cụ phù hợp trong stage debug, kiểm thử toàn diện và có chiến lược cập nhật các thư viện đã copy. Security scanning và SBOM cần được thực hiện cho **từng platform**, vì base và binary khác nhau có thể có dependency/CVE khác nhau.

### 9.2. Alpine không phải luôn là phương án tối ưu

Alpine nhỏ, nhưng native modules yêu cầu glibc hoặc script phụ thuộc GNU utilities có thể không tương thích. Debian slim hay image distroless với đúng runtime dependencies đôi khi cho kết quả đáng tin cậy hơn. Hãy đo kích thước, độ tương thích và chi phí vận hành thực tế, thay vì chọn `alpine` chỉ vì tên tag.

## 10. Lỗi script ENTRYPOINT: thiếu shebang, CRLF và quyền chạy

Không phải mọi `exec format error` đều do CPU. Một Dockerfile có thể khai báo:

~~~dockerfile
FROM alpine:3.21
COPY start.sh /start.sh
RUN chmod +x /start.sh
ENTRYPOINT ["/start.sh"]
~~~

Nếu `start.sh` không có shebang (ví dụ chỉ chứa `echo hello`), exec-form có thể khiến kernel từ chối định dạng executable. Tạo script đúng:

~~~sh
#!/bin/sh
set -eu
echo "started"
exec sleep 60
~~~

Đường dẫn `/bin/sh` phải tồn tại trong image. Trong `scratch`, script này **không chạy được** nếu không có shell, dù đã `chmod +x`.

Một lỗi khác khi sửa trên Windows là kết thúc dòng `CRLF`: shebang có thể bị kernel diễn giải thành yêu cầu interpreter `/bin/sh\r`, vốn không tồn tại. Vì vậy một thông báo `not found` hoặc `bad interpreter` không có nghĩa script đã bị xóa.

**Cách kiểm tra:** xem byte/dòng đầu file trong một môi trường Linux có công cụ, chuẩn hóa LF cho shell script, xác minh shebang và execute bit. Không sử dụng `chmod 777` để sửa lỗi kiến trúc hoặc shebang. Nếu Dockerfile chạy shell một cách chủ đích, có thể khai báo:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/start.sh"]
~~~

Lệnh này yêu cầu `/bin/sh` có mặt, không cần kernel thực thi trực tiếp script qua shebang; nó **không** sửa binary sai kiến trúc hay runtime thiếu interpreter.

### 10.1. Khác biệt giữa shell-form và exec-form

~~~dockerfile
# Exec form: PID 1 dự kiến là ứng dụng.
ENTRYPOINT ["/app/server"]

# Shell form: thường thông qua /bin/sh -c.
ENTRYPOINT /app/server
~~~

Shell form có thể che một số lỗi bằng cách gọi qua shell, nhưng làm tín hiệu SIGTERM không được chuyển tiếp như mong muốn nếu wrapper không sử dụng `exec`. Khi giải quyết lỗi khởi động, cần đồng thời kiểm tra mô hình tín hiệu/PID 1; không thay exec-form bằng shell-form chỉ để “hết báo lỗi” mà không hiểu nguyên nhân.

## 11. Quy trình chẩn đoán có bằng chứng

Giả sử container lỗi `exec format error` ngay sau khi triển khai trên node ARM64. Thực hiện lần lượt:

~~~mermaid
flowchart TD
    A["Container khởi động lỗi"] --> B["Lấy nguyên văn error và image ID"]
    B --> C["Xem host/target platform"]
    C --> D["Inspect manifest/image OS + architecture"]
    D --> E["Inspect binary format / ELF Machine"]
    E --> F{"Binary khớp target?"}
    F -->|Không| G["Sửa cross-compile/COPY --from; rebuild"]
    F -->|Có| H{"Có loader và shared libs?"}
    H -->|Không| I["Chọn runtime base phù hợp hoặc link tĩnh"]
    H -->|Có| J["Kiểm tra script shebang, quyền, CA, config"]
    G --> K["Chạy smoke test trên platform đích"]
    I --> K
    J --> K
~~~

**Bước 1 — Ghi bằng chứng trước khi xóa container:**

~~~bash
docker ps -a
docker logs --tail 100 my-app
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}' my-app
docker inspect --format '{{.Image}} {{.Config.Image}}' my-app
~~~

Nếu container không được tạo do pull/manifest lỗi, `docker inspect` có thể không tìm thấy nó. Khi đó đọc log của lệnh `docker run`, Compose hoặc hệ thống điều phối. Nếu container đã được xóa bằng `--rm`, đừng suy luận từ lệnh inspect thất bại.

**Bước 2 — Xác định platform của Engine và image:**

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
docker image inspect --format '{{.Os}}/{{.Architecture}}' my-app:1
docker buildx imagetools inspect registry.example.com/team/my-app:1
~~~

Ở đây `my-app:1` và URL registry chỉ là ví dụ; thay bằng image/tag/digest thật. Lệnh `imagetools` đọc manifest/index của image được tham chiếu, còn `docker image inspect` hiển thị metadata image cục bộ. **Image metadata có thể sai với binary bên trong**, nên chưa dừng chẩn đoán tại bước này.

**Bước 3 — Kiểm tra binary từ build stage hoặc image debug được phép:**

~~~bash
file /out/server
readelf -h /out/server
readelf -l /out/server
readelf -d /out/server
~~~

Lệnh trên cần chạy trong môi trường có các công cụ `file` và `readelf` (đây **không** phải lệnh Docker host tự có trong mọi OS). Nó giúp kiểm tra ELF format, architecture, interpreter và shared libraries. Với Node native modules, kiểm tra các file `.node` tương ứng, không chỉ executable `node`.

**Bước 4 — Thử nghiệm trên target thật:** chạy smoke/integration test trên `amd64` và `arm64` tương ứng. Emulation có thể hỗ trợ phát triển, nhưng hiệu năng và một số hành vi vẫn cần được kiểm thử native trong sản xuất.

### 11.1. Bảng xử lý sự cố nhanh

| Dấu hiệu | Nguyên nhân có khả năng | Hướng khắc phục |
| --- | --- | --- |
| `exec format error` chỉ trên ARM64 | COPY nhầm binary amd64 vào runtime arm64 | Khai báo TARGETOS/TARGETARCH; kiểm tra ELF và build cho arm64 |
| Lỗi khi chạy `docker run --platform linux/arm64` trên x86-64 | Thiếu emulation/binfmt hoặc image chỉ có platform khác | Kiểm tra manifest, chạy native ARM64 hoặc cấu hình QEMU có kiểm soát |
| `no such file or directory` dù binary tồn tại | Thiếu loader hoặc sai interpreter path | `readelf -l`; dùng runtime base tương thích |
| `GLIBC_2.xx not found` | Binary cần glibc mới hơn runtime | Đồng bộ version baseline hoặc thay runtime/base |
| `invalid ELF header` khi load `*.node` | Native addon không phải ELF đúng platform/ABI | Rebuild native module đúng OS/arch/Node ABI/libc |
| `Cannot find module` ở runtime stage | Copy thiếu production dependencies | Xác minh module closure và cách cài/copy |
| `permission denied` khi chạy `ENTRYPOINT` | Execute bit hoặc đường dẫn/LSM/mount không cho phép | Kiểm tra chmod, owner, mount noexec và policy |
| Script chạy được bằng `sh script.sh` nhưng exec-form lỗi | Thiếu shebang, CRLF hoặc không có interpreter | Thêm shebang, chuẩn hóa LF, kiểm tra executable |
| `exec format error` với file tải từ mạng | Download về HTML/error response thay vì binary | Kiểm tra checksum, content type, nguồn artifact |
| `exec format error` với image scratch | Binary không phải Linux ELF phù hợp hoặc sai architecture | Kiểm tra output compile, GOOS/GOARCH, stage copy |
| Buildx build thành công nhưng `docker run` không tìm thấy image | Buildx chưa load/push output theo driver | `--load` single-platform hoặc push rồi pull |
| Cùng tag chạy khác nhau trên các node | Multi-platform manifest chọn image biến thể khác | Inspect từng platform/digest, kiểm thử mỗi biến thể |
| Build nhanh nhưng lỗi khi build sạch | Cache giữ binary cũ hoặc cross-platform artifact dùng sai | Kiểm tra cache key/platform, thử cold build và nguồn dependency |

## 12. CI/CD: xác minh từng image variant trước khi phát hành

Một pipeline build multi-platform nên phân biệt **build thành công** và **chạy thành công**:

1. **Khóa đầu vào:** base image phù hợp, dependency lockfile/checksum, toolchain version và build args.
2. **Build từng platform:** dùng Buildx và cross-compiler/native nodes; tránh trộn cache chứa artifact phụ thuộc architecture.
3. **Kiểm tra output:** image config OS/arch, ELF Machine, loader và library requirements cho từng binary.
4. **Smoke test đúng architecture:** chạy HTTP endpoint/CLI command trên runner native hoặc môi trường emulation được kiểm soát.
5. **Scan bảo mật cho từng variant:** SBOM/dependency khác nhau có thể dẫn tới kết quả khác; kiểm soát registry, secrets và provenance.
6. **Push index và ghi digest:** lưu lại digest của image index, cùng các digest theo platform để truy xuất chính xác.
7. **Triển khai và quan sát:** trên các node khác kiến trúc, xác minh image digest và log container, kiểm tra health/readiness và rollback nếu có lỗi.

### 12.1. Không chỉ test amd64 rồi khẳng định arm64 chạy đúng

Go cross-compilation với `CGO_ENABLED=0` giảm một lớp rủi ro thư viện động, nhưng không loại bỏ khác biệt phần cứng, endianness trong một số hệ khác, lỗi concurrency, native dependencies hoặc phụ thuộc runtime data. Với Node/Python/C++ có native extension, yêu cầu smoke test trên từng platform còn quan trọng hơn.

Trong Docker Compose, service dùng một image multi-platform:

~~~yaml
services:
  api:
    image: registry.example.com/team/multiarch-lab:1
    ports:
      - "127.0.0.1:8089:8080"
    restart: unless-stopped
~~~

Thông thường Engine chọn variant theo môi trường. Compose có thể có tùy chọn `platform:` để yêu cầu cụ thể một platform, nhưng **không dùng cờ này để cố chạy architecture không tương thích trên host không có emulation**. Trong production, nên quản lý image bằng digest đã kiểm chứng và triển khai đúng platform hỗ trợ.

### 12.2. Khả năng tương thích không thay thế bảo mật

Một image chạy được trên cả ARM64 và AMD64 vẫn có thể bị lỗ hổng thư viện hoặc chứa secret từ build. Multi-stage giúp tránh mang compiler/debugger vào runtime nhưng builder cache, log và các image được xuất riêng vẫn cần kiểm soát. Tránh sao chép secret từ stage build vào runtime; dùng BuildKit secret/SSH mount khi cần và bảo vệ các artifact theo quyền tổ chức.

## 13. Bài thực hành và tiêu chí hoàn thành

### Bài A — Nhận diện sai architecture

1. Chạy `docker info` và `docker buildx ls`, ghi lại platform của Engine và builder.
2. Dùng `docker buildx imagetools inspect alpine:3.21` để xem các biến thể image mà registry cung cấp.
3. Giải thích vì sao `docker image inspect` chỉ nhìn metadata image cục bộ không đủ để khẳng định tag không hỗ trợ architecture khác.
4. Phân biệt `linux/arm/v7` và `linux/arm64`; giải thích vì sao `--platform` chỉ là chọn biến thể, không tự biên dịch lại binary.

### Bài B — Cross-compile đúng

1. Tạo `go.mod`, `main.go`, `.dockerignore` và `Dockerfile` như phần 6.
2. Build riêng `multiarch-lab:amd64` và `multiarch-lab:arm64` với `--platform` tương ứng.
3. Dùng `docker image inspect` kiểm tra OS/arch của hai image; dùng `file`/`readelf` trong build/debug environment để xác minh ELF nếu có thể.
4. Chạy bản phù hợp host và gọi `/info`; nếu có hai runner native, kiểm thử cả hai.
5. Giải thích lỗi nếu xóa `GOOS=$TARGETOS GOARCH=$TARGETARCH` khỏi bước build trong khi giữ `FROM --platform=$BUILDPLATFORM` và xuất một target platform khác builder.

### Bài C — Phân biệt loader, library và script

Với ba triệu chứng sau, hãy nêu dữ liệu cần kiểm tra và hướng sửa:

- `exec format error` khi chạy binary trên ARM64.
- `no such file or directory` dù `/server` có mặt trong image scratch.
- Script `/entrypoint.sh` chạy với `sh /entrypoint.sh` nhưng thất bại khi được khai báo trực tiếp làm exec-form ENTRYPOINT.

Trong câu trả lời, phân biệt ELF Machine, interpreter path, glibc/musl, shebang/CRLF và execute bit. Không dùng `chmod 777` như giải pháp chung.

### Bài D — Đóng gói ứng dụng có native dependency

Chọn một ứng dụng Node.js có native addon, Python có C extension hoặc Go dùng cgo:

1. Nêu artifact cần biên dịch cho từng platform và cách tránh copy nhầm từ stage builder.
2. Chọn runtime base tương thích libc/ABI; xác định shared libraries cần có.
3. Mô tả cách CI build, smoke test, scan và publish cả `amd64` lẫn `arm64`.
4. Giải thích vì sao test trên máy build hoặc QEMU chưa đủ thay thế mọi kiểm thử production native.

### Dọn môi trường thử nghiệm

Chỉ xóa những container/image được bạn tạo cho bài học và đã kiểm tra không còn cần:

~~~bash
docker ps -a --filter name=multiarch-demo
docker image ls multiarch-lab
~~~

Nếu bạn đã push image lên registry theo ví dụ, xóa tag cục bộ không làm biến mất manifest/index hoặc image blobs ở registry; quản lý việc dọn theo quyền và chính sách retention. Không chạy lệnh prune diện rộng trên môi trường dùng chung.

**Tiêu chí đạt:** bạn đọc được platform ở manifest và image config, xác định architecture thật của executable, phân biệt `exec format error` với thiếu loader/shared library, biết cross-compile Go đúng `TARGETOS`/`TARGETARCH`, nhận diện rủi ro glibc/musl và native modules, đồng thời đề xuất được chuỗi kiểm thử theo từng platform. Đây là năng lực thiết yếu để phát hành Docker image đa nền tảng có thể chạy ổn định và được kiểm chứng trên Docker Engine/Buildx/Compose.

### Tài liệu tham khảo

- [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
- [Docker: Buildx build --platform](https://docs.docker.com/reference/cli/docker/buildx/build/#set-the-target-platforms-for-the-build---platform)
- [Docker: Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Dockerfile reference: automatic platform ARG](https://docs.docker.com/reference/dockerfile/#automatic-platform-args-in-the-global-scope)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: BuildKit overview](https://docs.docker.com/build/buildkit/)
- [Docker: Dockerfile best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker Compose: services platform](https://docs.docker.com/reference/compose-file/services/#platform)
- [OCI Image Specification: image index](https://github.com/opencontainers/image-spec/blob/main/image-index.md)
- [Linux man-pages: execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html)
