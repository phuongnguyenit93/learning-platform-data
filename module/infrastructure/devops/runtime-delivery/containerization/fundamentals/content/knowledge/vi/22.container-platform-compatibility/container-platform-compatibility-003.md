# Buildx, builder và lựa chọn platform khi build

## Bối cảnh và mục tiêu

Một image container có thể được xây dựng trên máy phát triển dùng CPU x86-64 nhưng lại cần chạy trên máy chủ ARM64, hoặc ngược lại. Nếu build artifact cho sai kiến trúc, container có thể không khởi chạy với lỗi như exec format error. Nếu cố build image cho nhiều kiến trúc bằng một môi trường không phù hợp, quá trình build có thể chậm, thiếu compiler hoặc tạo ra image chỉ chạy được trên một nhóm máy.

Docker Buildx mở rộng lệnh build của Docker bằng BuildKit. Buildx cho phép chọn builder, quản lý các node build, khai báo platform đích và xuất artifact theo nhiều định dạng. Một builder có thể chạy BuildKit cục bộ, trong container riêng, trên Kubernetes hoặc ở một endpoint từ xa.

Khi làm việc với Buildx, cần phân biệt ba khái niệm:

- **Buildx:** CLI plugin điều phối việc build và lựa chọn builder.
- **Builder:** môi trường BuildKit thực thi các bước build, quản lý cache và tạo output.
- **Platform:** hệ điều hành, kiến trúc CPU và có thể cả biến thể kiến trúc mà image được tạo ra để chạy, ví dụ linux/amd64, linux/arm64 hoặc linux/arm/v7.

Platform của máy đang chạy lệnh build có thể khác platform đích. BuildKit gọi platform của môi trường build là BUILDPLATFORM, còn platform mà artifact cần hướng tới là TARGETPLATFORM.

Bài học thuộc chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích vai trò của Buildx và BuildKit trong quy trình build image.
- Phân biệt builder, node builder, driver và platform đích.
- Tạo, chọn, kiểm tra và quản lý builder bằng Docker Buildx.
- Đọc danh sách platform mà builder hỗ trợ.
- Chọn platform phù hợp với hệ điều hành và kiến trúc triển khai.
- Phân biệt build native, emulation qua QEMU và cross-compilation.
- Sử dụng các biến tự động BUILDPLATFORM, TARGETPLATFORM, TARGETOS, TARGETARCH trong Dockerfile.
- Build image đơn kiến trúc và multi-platform.
- Chọn output phù hợp như --load, --push hoặc OCI archive.
- Xác minh manifest/index và platform của image sau build.
- Chẩn đoán lỗi sai kiến trúc, thiếu QEMU, builder không hỗ trợ platform và lỗi cross-compiler.

## Buildx và BuildKit làm nhiệm vụ gì?

### BuildKit là engine thực thi build

BuildKit là backend thực hiện quá trình build theo Dockerfile hoặc build definition. Nó phân tích dependency giữa các bước, thực thi các stage, quản lý cache và tạo image hoặc artifact đầu ra.

Một số khả năng quan trọng:

- Build các stage độc lập theo hướng tối ưu dependency.
- Tái sử dụng cache giữa các lần build.
- Hỗ trợ build đa nền tảng.
- Hỗ trợ các kiểu output khác nhau.
- Hỗ trợ secret và SSH forwarding trong build.
- Có thể chạy qua nhiều driver và môi trường builder.

BuildKit là thành phần thực thi; Buildx là giao diện CLI giúp người dùng chọn builder và điều khiển các tính năng đó.

### Buildx là giao diện quản lý builder và build

Các lệnh thường dùng:

    docker buildx version
    docker buildx ls
    docker buildx inspect
    docker buildx build --help

Buildx cung cấp các thao tác:

- create: tạo builder mới hoặc thêm node vào builder.
- use: chọn builder mặc định cho các lệnh Buildx trong context hiện tại.
- inspect: xem thông tin builder và bootstrap để khởi tạo khi cần.
- ls: liệt kê builder và node.
- build: thực hiện build.
- stop: dừng builder.
- rm: xóa builder khỏi cấu hình Buildx.

docker build trên các phiên bản Docker hiện đại thường sử dụng BuildKit theo cấu hình engine, nhưng Buildx cung cấp giao diện rõ ràng hơn để quản lý builder và multi-platform workflow.

### Builder gồm những gì?

Builder là một cấu hình BuildKit endpoint mà Buildx sử dụng. Builder có thể chứa một hoặc nhiều node. Mỗi node kết nối đến một BuildKit daemon hoặc worker có khả năng thực thi build trên một tập platform nhất định.

    Developer CLI
        |
        v
      Buildx
        |
        v
      Builder
        |
        +-------------------+
        |                   |
        v                   v
    Node amd64          Node arm64
    BuildKit            BuildKit
        |                   |
        +---------+---------+
                  |
                  v
             Build output

Một builder nhiều node có thể phân phối stage hoặc platform tới node phù hợp. Cách phân phối thực tế phụ thuộc BuildKit, khả năng node, cache và dependency của build.

## Platform của image là gì?

### Cấu trúc platform

Platform thường được biểu diễn bằng:

    os/architecture[/variant]

Ví dụ:

| Platform | Ý nghĩa |
|---|---|
| linux/amd64 | Linux trên kiến trúc x86-64 |
| linux/arm64 | Linux trên ARM 64-bit |
| linux/arm/v7 | Linux trên ARM 32-bit, biến thể v7 |
| windows/amd64 | Windows trên x86-64 |
| linux/ppc64le | Linux trên PowerPC 64-bit little-endian |
| linux/s390x | Linux trên IBM Z |

Platform không chỉ là tên CPU. Hệ điều hành, ABI, libc, kernel features và thư viện native cũng ảnh hưởng khả năng chạy ứng dụng.

Một image linux/amd64 không tự động chạy native trên host linux/arm64. Runtime có thể dùng emulation nếu host được cấu hình phù hợp, nhưng emulation có giới hạn và chi phí hiệu năng.

### Host platform và target platform

Giả sử máy phát triển là Linux/amd64 nhưng ứng dụng cần triển khai lên Linux/arm64:

- Host/build platform: linux/amd64.
- Target platform: linux/arm64.

Nếu Dockerfile chạy compiler ARM64 trực tiếp trong một stage ARM64 trên host amd64, builder cần khả năng emulation hoặc một node ARM64 native. Nếu compiler có hỗ trợ cross-compilation, có thể chạy compiler native amd64 nhưng tạo binary ARM64.

Không dùng kết quả uname -m trên máy build để suy ra platform đích. Hãy xác định platform triển khai và truyền rõ bằng --platform.

### Kiểm tra platform của host và image

Trên Linux host:

    uname -s
    uname -m

Xem image metadata:

    docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE

Kiểm tra manifest từ registry:

    docker buildx imagetools inspect nginx:alpine

Kết quả imagetools có thể hiển thị image index và các manifest con theo platform. Một tag multi-platform có thể trỏ đến index chứa nhiều manifest.

## Các driver của Buildx builder

Driver xác định BuildKit daemon được tạo và quản lý như thế nào.

### Docker driver

docker driver sử dụng BuildKit tích hợp trong Docker Engine. Đây thường là lựa chọn đơn giản cho workflow build cơ bản.

Đặc điểm:

- Gắn với Docker daemon hiện tại.
- Dễ sử dụng, ít cấu hình riêng.
- Output image thường được đưa vào image store của Docker theo hành vi mặc định.
- Một số tính năng và cấu hình BuildKit nâng cao có thể bị giới hạn so với driver riêng.

Liệt kê builder:

    docker buildx ls

Builder mặc định thường có tên default và dùng driver docker. Không cần tạo builder mới nếu nhu cầu build hiện tại được driver này đáp ứng.

### Docker-container driver

docker-container chạy BuildKit daemon trong một container riêng. Đây là lựa chọn phổ biến khi cần builder độc lập, cấu hình BuildKit riêng, cache export hoặc multi-platform workflow.

Tạo builder:

    docker buildx create \
      --name container-builder \
      --driver docker-container \
      --use

Khởi tạo và xem thông tin:

    docker buildx inspect --bootstrap

BuildKit container được quản lý bởi Docker. Image output không nhất thiết tự xuất hiện trong docker image ls; cần chọn output như --load, --push hoặc --output.

Nếu không chỉ định output phù hợp, kết quả build có thể chỉ còn trong cache của builder và không được nạp vào local image store hoặc đẩy lên registry.

### Kubernetes driver

Kubernetes driver chạy BuildKit workers dưới dạng Pod trong một Kubernetes cluster. Cách này hữu ích khi tổ chức muốn dùng tài nguyên build của cluster hoặc quản lý builder tập trung.

Đặc điểm:

- Builder có thể chạy trong namespace Kubernetes được chọn.
- Có thể cấu hình số replica và tài nguyên cho BuildKit Pod.
- Cần RBAC, network và storage phù hợp.
- Image output vẫn cần được xuất tới registry hoặc output backend được chọn.

Không nên tạo builder trên cluster production chỉ để thử nghiệm nếu chưa đánh giá tài nguyên, quyền và network policy. Một build workload lớn có thể cạnh tranh CPU, memory và disk với ứng dụng.

### Remote driver

Remote driver kết nối tới một BuildKit daemon đã tồn tại ở endpoint khác. Nó phù hợp khi builder được quản lý riêng bởi nhóm nền tảng hoặc CI service.

Cần quản lý:

- Endpoint và certificate.
- Authentication.
- Network reachability.
- Version tương thích giữa client và BuildKit.
- Chính sách cache và output.
- Quyền truy cập source/build context.

Endpoint remote không tự trở thành đáng tin chỉ vì kết nối thành công. Builder có thể đọc build context và nhận secret được forward; cần quản lý builder như một thành phần có quyền truy cập vào source và artifact.

### So sánh driver

| Driver | BuildKit chạy ở đâu | Trường hợp phù hợp | Lưu ý |
|---|---|---|---|
| docker | Trong Docker Engine | Build đơn giản, môi trường phát triển | Ít cấu hình độc lập |
| docker-container | Container BuildKit riêng | CI, cache nâng cao, multi-platform | Cần chọn output rõ ràng |
| kubernetes | Pod trong Kubernetes | Builder dùng chung tài nguyên cluster | Cần RBAC, storage và capacity |
| remote | BuildKit endpoint từ xa | Builder do nền tảng quản lý | Cần bảo mật endpoint và context |

## Tạo và quản lý builder

### Liệt kê builder

    docker buildx ls

Output thường hiển thị:
- Tên builder.
- Driver.
- Endpoint/node.
- Platform mà node quảng bá hỗ trợ.
- Builder nào đang được chọn.

Dấu * thường đánh dấu builder hiện tại. Danh sách platform có thể gồm platform native và platform được hỗ trợ qua emulation.

### Tạo builder riêng

    docker buildx create \
      --name dev-builder \
      --driver docker-container \
      --use

Khởi tạo:

    docker buildx inspect --bootstrap

bootstrap yêu cầu Buildx khởi động builder nếu cần và lấy thông tin worker/platform. Lần đầu có thể cần tải BuildKit image hoặc tạo container, nên cần network và quyền phù hợp.

### Chuyển builder

    docker buildx use dev-builder

Xem builder đang chọn:

    docker buildx ls

Builder được chọn ảnh hưởng lệnh docker buildx build tiếp theo. Trong CI, nên chọn builder tường minh trong job để tránh phụ thuộc trạng thái CLI của người chạy trước đó.

Có thể chỉ định builder ngay khi build:

    docker buildx build --builder dev-builder .

Cách này giúp pipeline rõ ràng và giảm lỗi do chọn nhầm builder mặc định.

### Tạo builder nhiều node

Một builder có thể kết hợp các node native khác nhau. Ví dụ, tạo builder với node amd64:

    docker buildx create \
      --name multiarch \
      --node amd64 \
      --platform linux/amd64 \
      ssh://builder-amd64

Thêm node ARM64:

    docker buildx create \
      --append \
      --name multiarch \
      --node arm64 \
      --platform linux/arm64 \
      ssh://builder-arm64

Chọn và bootstrap:

    docker buildx use multiarch
    docker buildx inspect --bootstrap

Các endpoint SSH trong ví dụ là tên host đã được cấu hình quyền truy cập. Node remote cần chạy BuildKit tương thích và có kết nối phù hợp. Tổ chức có thể dùng endpoint/container context khác theo hạ tầng thực tế.

Multi-node builder cho phép BuildKit chọn node phù hợp với platform. Đây thường là cách hiệu quả khi cần build/test native cho nhiều kiến trúc, đặc biệt với workload không dễ cross-compile hoặc phụ thuộc kiến trúc.

### Dừng và xóa builder

    docker buildx stop multiarch
    docker buildx rm multiarch

Xóa builder khỏi cấu hình không đồng nghĩa xóa mọi cache remote hoặc registry artifact. Cache và tài nguyên node cần được quản lý theo chính sách của driver và hạ tầng.

## Chọn platform khi build

### Build một platform cụ thể

Để build image cho Linux/ARM64:

    docker buildx build \
      --platform linux/arm64 \
      --tag registry.example.com/team/api:arm64-test \
      --push .

Với Linux/AMD64:

    docker buildx build \
      --platform linux/amd64 \
      --tag registry.example.com/team/api:amd64-test \
      --push .

--platform đặt target platform cho build output. Nếu Dockerfile có nhiều stage, BuildKit sẽ áp dụng platform đích cho các stage theo quy tắc FROM, trừ khi Dockerfile chỉ định platform riêng cho stage.

### Build nhiều platform cùng lúc

Ví dụ build một image hỗ trợ amd64 và arm64:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/team/api:2.4.0 \
      --push .

Buildx tạo output multi-platform, thường được publish dưới dạng image index/manifest list trỏ tới manifest riêng cho từng platform.

Khi client pull image:
1. Registry trả image index.
2. Runtime chọn manifest phù hợp với platform của node.
3. Runtime tải config và layers của manifest đó.
4. Container chạy binary đúng kiến trúc.

Một tag duy nhất có thể phục vụ nhiều kiến trúc nếu index chứa manifest tương ứng.

### Xác minh kết quả multi-platform

Sau khi push:

    docker buildx imagetools inspect registry.example.com/team/api:2.4.0

Xác nhận danh sách platform có đủ:

    linux/amd64
    linux/arm64

Có thể kiểm tra manifest raw nếu cần:

    docker buildx imagetools inspect --raw \
      registry.example.com/team/api:2.4.0

Đầu ra raw có thể là OCI index hoặc Docker manifest list tùy media type và registry. Kiểm tra digest và descriptor thay vì chỉ dựa vào tên tag.

### --load, --push và --output

Buildx hỗ trợ nhiều kiểu output:

- --load: shorthand cho Docker exporter, nạp image vào local Docker image store.
- --push: shorthand cho registry exporter, đẩy image lên registry.
- --output: chọn exporter và cấu hình output cụ thể.

Ví dụ nạp image một platform vào local store:

    docker buildx build \
      --platform linux/amd64 \
      --load \
      --tag local/api:test \
      .

Đẩy lên registry:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --push \
      --tag registry.example.com/team/api:2.4.0 \
      .

Xuất OCI archive:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --output type=oci,dest=api-image.tar \
      .

Khả năng nạp multi-platform image vào local store phụ thuộc Docker Engine và image store đang dùng. Với workflow cần tương thích rộng, --push lên registry hoặc OCI output là cách rõ ràng để giữ multi-platform index. Đừng giả định --load luôn xử lý multi-platform giống nhau trên mọi phiên bản.

## QEMU emulation và binfmt_misc

### Vì sao cần emulation?

Giả sử builder chạy trên amd64 nhưng Dockerfile cần thực thi lệnh trong stage arm64. CPU amd64 không thể trực tiếp chạy binary ARM64. QEMU user-mode emulation có thể dịch lệnh của kiến trúc khác để thực thi trong môi trường Linux.

Linux thường dùng binfmt_misc để đăng ký handler cho executable khác kiến trúc. Khi BuildKit cần chạy binary ARM64 trên host amd64, kernel có thể chuyển việc thực thi cho QEMU đã đăng ký.

### Kiểm tra platform builder hỗ trợ

    docker buildx inspect --bootstrap

Danh sách Platforms có thể bao gồm platform được hỗ trợ qua QEMU. Tuy nhiên, danh sách này không cho biết build sẽ nhanh hay mọi chương trình đều hoạt động hoàn hảo.

### Ưu điểm và giới hạn của QEMU

Ưu điểm:
- Không cần máy vật lý/VM cho từng kiến trúc.
- Dễ bắt đầu multi-platform build.
- Hữu ích cho build và kiểm tra cơ bản.

Giới hạn:
- Chậm hơn chạy native, đặc biệt với compiler hoặc workload nặng.
- Một số syscall hoặc hành vi kernel có thể khác.
- Một số toolchain, package script hoặc test có thể không tương thích.
- Build có thể tiêu thụ CPU/memory cao và kéo dài.
- Không thay thế việc kiểm thử trên phần cứng đích.

QEMU phù hợp cho nhiều workflow thông thường, nhưng không nên xem nó là bảo đảm tương thích tuyệt đối.

### Thiết lập QEMU

Môi trường Docker Desktop thường cung cấp emulation trong cấu hình phù hợp. Trên Linux host, có thể cần cài và đăng ký binfmt handlers theo hướng dẫn của nền tảng.

Một số cách thiết lập sử dụng container có quyền privileged để đăng ký handler vào kernel. Chỉ dùng image/tool được tin cậy và thực hiện trên host được phép quản trị. Không chạy lệnh privileged không rõ nguồn trên production node.

Sau khi cấu hình, kiểm tra lại:

    docker buildx inspect --bootstrap

Nếu platform vẫn không xuất hiện hoặc lệnh chạy binary đích báo exec format error, kiểm tra binfmt registration, QEMU version, kiến trúc host và builder node.

## Native build và multi-node builder

### Khi nào nên dùng native node?

Native node chạy trên CPU có kiến trúc trùng với target platform. Ví dụ:
- Node amd64 build stage amd64.
- Node arm64 build stage arm64.

Ưu điểm:
- Hiệu năng gần native.
- Tránh giới hạn emulation.
- Phù hợp với cgo, package native và test phụ thuộc CPU.
- Có thể kiểm tra binary trên kiến trúc thực.

Đổi lại, cần quản lý nhiều máy hoặc VM, endpoint remote, cache, network và bảo mật.

### Kết hợp nhiều node trong một builder

Multi-node builder gom các endpoint thành một builder logic. Buildx/BuildKit có thể sử dụng node phù hợp với platform.

    Builder: multiarch
       |
       +-- node-amd64 (native linux/amd64)
       |
       +-- node-arm64 (native linux/arm64)
       |
       +-- output: OCI index
              |
              +-- manifest amd64
              +-- manifest arm64

Cấu hình multi-node cần bảo đảm:
- Node endpoint ổn định.
- BuildKit version tương thích.
- Platform được khai báo đúng.
- Registry/cache có thể truy cập từ các node.
- Secret và source context được truyền theo chính sách.
- Cache không gây trộn artifact sai kiến trúc.

### Chọn native hay emulation?

| Nhu cầu | Lựa chọn gợi ý |
|---|---|
| Build thử nghiệm nhỏ, ít stage | QEMU có thể đủ |
| Compiler hoặc package build nặng | Native node hoặc cross-compile |
| Cần test hành vi CPU/kernel đặc thù | Native target hardware |
| Nhiều platform trong CI quy mô lớn | Multi-node builder hoặc builder fleet |
| Ứng dụng Go thuần, hỗ trợ cross-compile | Build trên BUILDPLATFORM và đặt GOOS/GOARCH theo target |
| Ứng dụng C/C++ có cgo | Native node hoặc cross toolchain/sysroot được cấu hình chính xác |

## Cross-compilation trong Dockerfile

### Phân biệt BUILDPLATFORM và TARGETPLATFORM

BuildKit cung cấp một số automatic platform ARG:

- BUILDPLATFORM: platform của node đang thực thi build stage.
- BUILDOS: hệ điều hành của build node.
- BUILDARCH: kiến trúc của build node.
- BUILDVARIANT: biến thể kiến trúc của build node.
- TARGETPLATFORM: platform đích của image.
- TARGETOS: hệ điều hành đích.
- TARGETARCH: kiến trúc đích.
- TARGETVARIANT: biến thể kiến trúc đích.

Các automatic ARG này có sẵn ở global scope để dùng trong FROM. Muốn dùng trong lệnh RUN của một stage, cần khai báo ARG trong stage đó.

### Ví dụ cross-compile Go

    # syntax=docker/dockerfile:1

    FROM --platform=$BUILDPLATFORM golang:1.24 AS build
    ARG TARGETOS
    ARG TARGETARCH

    WORKDIR /src
    COPY go.mod go.sum ./
    RUN go mod download
    COPY . .

    RUN CGO_ENABLED=0 \
        GOOS=$TARGETOS \
        GOARCH=$TARGETARCH \
        go build -o /out/api ./cmd/api

    FROM scratch
    COPY --from=build /out/api /api
    ENTRYPOINT ["/api"]

Stage build chạy trên BUILDPLATFORM, nên compiler Go không cần emulation chỉ để chạy. Biến TARGETOS và TARGETARCH điều khiển binary đầu ra. Stage cuối được build cho target platform mà lệnh Buildx chọn.

Build multi-platform:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --push \
      -t registry.example.com/team/api:2.4.0 \
      .

Với CGO_ENABLED=0 và dependency hỗ trợ target, Go thường có thể cross-compile dễ dàng. Nếu bật cgo, cần compiler cross-target, sysroot, thư viện native và cấu hình linker phù hợp.

### Ví dụ với compiler khác

Nguyên tắc tương tự có thể áp dụng cho Rust, C/C++ hoặc các toolchain khác, nhưng cách đặt target triple và cài cross compiler khác nhau.

Với C/C++:
- Cần compiler có target tương ứng.
- Cần sysroot và header của target.
- Cần thư viện native đúng kiến trúc.
- Cần linker và runtime ABI phù hợp.
- Cần test binary trên target hoặc môi trường tương đương.

Không chỉ đổi tên binary hoặc đặt TARGETARCH là đủ để biến binary amd64 thành arm64. Compiler phải thực sự tạo machine code cho target.

### Khi nào không nên ép cross-compilation?

Một số build script chạy test, generate code hoặc gọi executable vừa được compile. Nếu executable được tạo cho target khác build host, script có thể không chạy được trên host mà không có QEMU.

Có thể tách:
- Tool build-time chạy trên BUILDPLATFORM.
- Artifact runtime được cross-compile cho TARGETPLATFORM.
- Integration test chạy trên native node hoặc môi trường emulation được kiểm soát.

Tách rõ các bước giúp tránh lỗi exec format error trong quá trình build.

## Kiểm tra Dockerfile và stage platform

### FROM mặc định theo target platform

Khi Buildx build với --platform linux/arm64, các stage FROM không chỉ định platform riêng thường được resolve cho target platform. Nếu Dockerfile chạy lệnh RUN thực thi binary ARM64 trên builder amd64, cần emulation hoặc đổi stage build sang BUILDPLATFORM và cross-compile.

### Dùng FROM --platform

Ví dụ:

    FROM --platform=$BUILDPLATFORM golang:1.24 AS build
    ...
    FROM --platform=$TARGETPLATFORM alpine:3.21
    ...

Dùng BUILDPLATFORM cho compiler native và TARGETPLATFORM cho runtime base image nếu cần biểu đạt rõ ý định. Với FROM cuối, target platform thường đã là mặc định khi buildx chỉ định --platform, nhưng ghi rõ có thể giúp người đọc hiểu thiết kế.

Không đặt FROM --platform=$BUILDPLATFORM cho mọi stage một cách máy móc. Nếu runtime stage cần chứa thư viện hoặc binary của target, stage đó phải có target platform phù hợp.

### Kiểm tra base image hỗ trợ platform

Trước khi build:

    docker buildx imagetools inspect alpine:3.21
    docker buildx imagetools inspect golang:1.24

Nếu base image không công bố manifest cho target platform, BuildKit không thể tự tạo manifest tương ứng chỉ bằng cách đặt --platform. Cần chọn base image khác, build base image cho platform đó hoặc dùng một quy trình riêng.

## Build cache và platform

### Cache có thể phụ thuộc platform

BuildKit cache được tạo từ input, command, build args và trạng thái stage. Các stage khác platform có thể tạo output khác nhau, nên cache cần phản ánh platform và các input liên quan.

Không tự copy thư mục cache giữa kiến trúc hoặc builder khác nhau nếu không hiểu định dạng và key của cache. Dùng cache exporter/importer được BuildKit hỗ trợ.

Ví dụ cache registry:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
      --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
      --push \
      -t registry.example.com/team/api:2.4.0 \
      .

Cache registry là artifact build hỗ trợ tái sử dụng; không phải image runtime để triển khai. Bảo vệ quyền ghi cache vì cache có thể ảnh hưởng các build sau.

### Builder khác nhau có cache khác nhau

Builder docker-container, kubernetes hoặc remote có thể giữ cache ở vị trí riêng. Khi chuyển builder, cache local trước đó có thể không tự xuất hiện. Cần cấu hình cache import/export nếu muốn chia sẻ cache giữa CI jobs hoặc builder nodes.

Cache hit không chứng minh artifact tương thích. Vẫn cần kiểm tra platform output, test và scan.

## Quy trình build multi-platform thực tế

### Bước 1: Xác định target

Liệt kê nơi image sẽ chạy:
- Linux/amd64.
- Linux/arm64.
- Linux/arm/v7 nếu thiết bị yêu cầu.
- Windows platform nếu workload là Windows container.

Xác nhận runtime, kernel, ABI và dependency của target. Không thêm platform chỉ vì builder có thể build nó.

### Bước 2: Kiểm tra base image và dependency

Dùng imagetools inspect để xác nhận base image hỗ trợ từng target. Kiểm tra package native, binary vendor và thư viện có đủ biến thể platform.

### Bước 3: Chọn builder

- Build đơn giản trên một kiến trúc: docker driver có thể đủ.
- Cần BuildKit riêng và multi-platform: docker-container.
- Cần tài nguyên cluster: kubernetes driver.
- Có builder fleet: remote driver.
- Cần build/test native nhiều kiến trúc: multi-node builder.

### Bước 4: Chọn chiến lược thực thi

- Dùng QEMU khi workload phù hợp và chấp nhận chi phí.
- Dùng cross-compilation khi toolchain hỗ trợ target.
- Dùng native nodes cho package native, cgo hoặc test đặc thù.

Có thể kết hợp các chiến lược trong cùng Dockerfile: compiler chạy native, runtime stage dùng target base, một số bước kiểm thử chạy trên native target node.

### Bước 5: Build và chọn output

Ví dụ:

    docker buildx build \
      --builder multiarch \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/team/api:2.4.0 \
      --push \
      .

Đẩy output lên registry để giữ image index và manifest theo từng platform.

### Bước 6: Xác minh manifest

    docker buildx imagetools inspect registry.example.com/team/api:2.4.0

Xác nhận platform list, digest và media type. Ghi lại digest index cho release record nếu deployment pin multi-platform image.

### Bước 7: Test trên target

Pull và chạy image trên máy native amd64 và arm64 hoặc môi trường tương đương. Kiểm tra:
- Binary khởi chạy.
- Thư viện native được load.
- Healthcheck thành công.
- Network và storage hoạt động.
- Hiệu năng và resource usage hợp lý.
- Các thao tác nghiệp vụ quan trọng thành công.

Emulation trong build không thay thế kiểm thử trên thiết bị đích.

## Chẩn đoán lỗi Buildx và platform

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| exec format error trong RUN | Binary của target chạy trên host không có emulation | Kiểm tra BUILDPLATFORM/TARGETPLATFORM, QEMU và Dockerfile stage |
| no match for platform in manifest | Base image không có manifest cho target | imagetools inspect base image |
| Builder không liệt kê platform cần build | Node thiếu QEMU/native support hoặc chưa bootstrap | buildx inspect --bootstrap, binfmt và node config |
| Build ARM64 rất chậm trên AMD64 | Stage đang chạy qua QEMU | Cross-compile hoặc dùng node ARM64 native |
| Build thành công nhưng docker image ls không thấy | Output chỉ nằm trong builder cache | Dùng --load, --push hoặc --output |
| Multi-platform build không load được local | Docker exporter/image store không hỗ trợ cấu hình đó | Push registry hoặc OCI output; kiểm tra image store/version |
| Binary có kiến trúc đúng nhưng không chạy | ABI/libc hoặc thư viện native không tương thích | Kiểm tra ldd, base image, dynamic loader và target OS |
| Node ARM64 kéo image nhưng app crash | Manifest đúng nhưng binary/dependency lỗi | Test trên native ARM64 và xem logs |
| Cache không được tái sử dụng sau đổi builder | Cache nằm ở builder khác | Cấu hình cache import/export |
| TARGETARCH rỗng trong RUN | Chưa khai báo ARG trong stage | Khai báo ARG TARGETARCH trong stage |
| Cross-compile C/C++ link lỗi | Thiếu cross compiler hoặc sysroot | Kiểm tra target triple, linker và thư viện target |

### Phân biệt exec format error với lỗi runtime khác

exec format error thường gợi ý executable không có định dạng/kiến trúc phù hợp với kernel hoặc không có handler emulation. Nhưng lỗi khởi chạy cũng có thể do interpreter trong shebang không tồn tại hoặc file có định dạng sai.

Kiểm tra:
- file /path/to/binary từ môi trường có công cụ.
- Image platform metadata.
- ELF machine type.
- Shebang và interpreter.
- QEMU/binfmt registration.
- Platform mà runtime node hỗ trợ.

Không kết luận chỉ từ tên image tag.

## Bài thực hành: tạo builder và build cho hai platform

Mục tiêu là tạo builder BuildKit riêng, build một image cho amd64 và arm64, sau đó xác minh index.

### Bước 1: Xem builder hiện có

    docker buildx ls
    docker buildx version

Ghi lại builder hiện tại, driver và danh sách platform.

### Bước 2: Tạo builder riêng

    docker buildx create \
      --name lab-multiarch \
      --driver docker-container \
      --use

    docker buildx inspect --bootstrap

Xác nhận builder đã khởi tạo và xem platform được hỗ trợ. Nếu thiếu target, kiểm tra emulation hoặc chọn node phù hợp.

### Bước 3: Chuẩn bị Dockerfile cross-compile

Dùng ví dụ Go ở phần trên hoặc một ứng dụng demo đã có source. Xác nhận compiler và dependency hỗ trợ cả hai kiến trúc.

### Bước 4: Build multi-platform và push

    docker buildx build \
      --builder lab-multiarch \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/lab/api:multiarch-test \
      --push \
      .

Dùng registry lab được phép và xác thực trước. Không đẩy image thử nghiệm lên repository production.

### Bước 5: Kiểm tra manifest

    docker buildx imagetools inspect registry.example.com/lab/api:multiarch-test

Xác nhận có manifest linux/amd64 và linux/arm64. Lưu digest index và các manifest con nếu cần đối chiếu.

### Bước 6: Kiểm tra trên môi trường native

Pull image trên máy amd64 và arm64. Xác nhận runtime chọn đúng manifest và ứng dụng khởi chạy. Nếu không có hai máy vật lý, dùng VM hoặc môi trường CI native được quản lý; ghi rõ khi test dựa trên emulation.

### Bước 7: Dọn builder lab

    docker buildx stop lab-multiarch
    docker buildx rm lab-multiarch

Xóa tag thử nghiệm theo chính sách registry nếu không còn cần. Không xóa cache hoặc builder dùng chung của nhóm khác.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Buildx chính là builder | Buildx là CLI điều phối; builder là BuildKit environment thực thi |
| --platform chỉ chọn kiến trúc máy đang build | Nó chọn platform đích của output |
| Builder hỗ trợ platform nghĩa là native | Platform có thể đến từ QEMU emulation |
| QEMU tương đương CPU native | QEMU có overhead và giới hạn tương thích |
| Chỉ cần đổi TARGETARCH là cross-compile được | Toolchain và dependency phải hỗ trợ target |
| Mọi stage đều nên chạy BUILDPLATFORM | Runtime stage thường phải theo TARGETPLATFORM |
| Một tag luôn chứa một manifest | Multi-platform tag có thể trỏ image index chứa nhiều manifest |
| Build thành công nghĩa image đã được push | Cần chọn output --push, --load hoặc --output |
| --load luôn hỗ trợ multi-platform | Hành vi phụ thuộc exporter, Engine version và image store |
| Cache của builder tự chia sẻ giữa mọi node | Cần cấu hình cache import/export và backend phù hợp |
| uname -m trên host xác định target | Host architecture có thể khác target platform |
| Build dưới QEMU là đủ để chứng minh tương thích | Cần test trên native target hoặc môi trường tương đương |

## Ghi nhớ

Buildx là CLI để chọn và điều khiển BuildKit builder. Builder có thể dùng driver docker, docker-container, kubernetes hoặc remote; một builder có thể chứa nhiều node với platform khác nhau. Dùng docker buildx ls, create, use, inspect --bootstrap để quản lý và xác nhận builder trước khi build.

Platform thường có dạng os/architecture/variant. --platform xác định target output, có thể là một platform hoặc danh sách nhiều platform. Build multi-platform thường xuất image index chứa manifest riêng cho từng kiến trúc; dùng --push hoặc OCI output để lưu output multi-platform theo cách rõ ràng và xác minh bằng imagetools inspect.

Khi host và target khác kiến trúc, chọn giữa QEMU emulation, cross-compilation hoặc native builder node. QEMU thuận tiện nhưng có overhead; cross-compilation nhanh khi toolchain hỗ trợ; native node phù hợp với package và test phụ thuộc kiến trúc. Dùng BUILDPLATFORM cho stage compiler chạy native và TARGETOS/TARGETARCH để tạo binary đích; runtime stage phải chứa artifact đúng target. Cuối cùng, xác minh manifest và test trên môi trường native tương ứng trước khi phát hành.
