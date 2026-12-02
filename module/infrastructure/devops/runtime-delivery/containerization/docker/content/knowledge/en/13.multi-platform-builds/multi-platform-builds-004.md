# Giả lập, máy dựng gốc và biên dịch chéo

Một image chạy trên `linux/amd64` không mặc nhiên chạy được trên `linux/arm64`. Container dùng chung kernel với host và chương trình máy trong image vẫn phải tương thích với **hệ điều hành và kiến trúc CPU**. Khi cần phát hành cùng một ứng dụng cho máy chủ x86-64, máy ARM64 và các môi trường khác, Docker Buildx/BuildKit hỗ trợ tạo **image đa nền tảng (multi-platform image)**.

Có **ba chiến lược chính** để tạo các biến thể đó:

1. **Giả lập (emulation):** dùng QEMU và cơ chế nhận dạng binary của Linux để chạy chương trình thuộc kiến trúc khác trong lúc build.
2. **Máy dựng gốc (multiple native builder nodes):** cho mỗi kiến trúc chạy trên worker có phần cứng/kernel tương thích.
3. **Biên dịch chéo (cross-compilation):** chạy compiler trên kiến trúc của máy build nhưng cấu hình compiler tạo executable cho kiến trúc đích.

Ba cách giải quyết cùng một mục tiêu nhưng khác nhau về **nơi lệnh `RUN` thực thi**, **kiến trúc của executable được sinh ra**, hiệu năng, khả năng hỗ trợ dependency và hạ tầng cần quản lý.

Bài thuộc chương **Đa nền tảng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Người học sẽ kết nối kiến thức Docker Engine, Dockerfile, BuildKit/Buildx, multi-stage build và registry để chọn chiến lược build thích hợp, phát hiện lỗi sai kiến trúc, xác minh artifact và xây pipeline bảo mật, tối ưu tài nguyên.

## 1. Trước hết phải phân biệt platform của máy build và của image

Docker thường ký hiệu một platform theo cấu trúc:

```text
OS/ARCH[/VARIANT]
```

Ví dụ:

| Platform | Cách hiểu |
| --- | --- |
| `linux/amd64` | Linux trên kiến trúc x86-64 (AMD64) |
| `linux/arm64` | Linux trên kiến trúc ARM 64-bit |
| `linux/arm/v7` | Linux trên ARM 32-bit với biến thể v7 |
| `windows/amd64` | Windows container trên kiến trúc x86-64 |

**`amd64` không có nghĩa chỉ chạy trên CPU của AMD**; đó là tên kiến trúc x86-64, cũng áp dụng cho CPU Intel x86-64 tương thích. `arm64` khác `arm/v7`; không được lấy một binary `arm64` và coi nó tự chạy được trên hệ ARM 32-bit.

Hai platform cần phân biệt:

- **Build platform:** OS/CPU của worker thực thi các công cụ build, chẳng hạn `linux/amd64`.
- **Target platform:** OS/CPU mà image và binary đầu ra hướng tới, chẳng hạn `linux/arm64`.

Nếu máy phát triển là `amd64` và sản phẩm cần chạy trên `arm64`, hai giá trị này **khác nhau**. Nếu sử dụng worker ARM64 để build image ARM64, chúng có thể trùng nhau.

```mermaid
flowchart TD
    A["Yêu cầu build<br/>linux/amd64 + linux/arm64"] --> B{"Chiến lược thực thi"}
    B --> C["QEMU<br/>chạy lệnh ARM64 trên host AMD64"]
    B --> D["Native nodes<br/>worker AMD64 + worker ARM64"]
    B --> E["Cross-compile<br/>compiler AMD64 xuất binary ARM64"]
    C --> F["Artifact linux/amd64 và linux/arm64"]
    D --> F
    E --> F
    F --> G["Image index trên registry"]
    G --> H["Host chọn manifest<br/>phù hợp platform khi pull/run"]
```

### 1.1. Image đa nền tảng không phải một binary “chạy mọi CPU”

Một image đa nền tảng thường được biểu diễn bằng **OCI image index** hoặc Docker manifest list. Index tham chiếu tới nhiều manifest dành cho các platform riêng; mỗi manifest tiếp tục tham chiếu cấu hình và các layer của biến thể đó.

Ví dụ một tag registry:

```text
registry.example.com/team/api:1.0
    |
    +-- linux/amd64 --> manifest AMD64 --> layers AMD64
    |
    +-- linux/arm64 --> manifest ARM64 --> layers ARM64
```

Khi kéo image, Docker chọn biến thể thích hợp theo platform yêu cầu hoặc platform của host khi được hỗ trợ. Người dùng có thể dùng **cùng một tag** trên hai kiến trúc nhưng thực chất tải **những layer/binary khác nhau**.

**Không nhầm build đa nền tảng với giả lập tại runtime:** một image index chứa sẵn binary đúng kiến trúc để host chọn, còn giả lập là cách **chạy binary của kiến trúc không native** thông qua lớp tương thích. Một image đa nền tảng được build bằng cross-compilation không có nghĩa production phải dùng QEMU.

### 1.2. Container không tự chuyển đổi hệ điều hành

Multi-platform build không biến Linux container thành Windows container. Linux và Windows có kernel/API khác nhau; image runtime phải chứa ứng dụng phù hợp với platform đích. QEMU user-mode trong các ví dụ Linux chủ yếu xử lý **khác biệt CPU instruction set**, không cung cấp nguyên một Windows kernel cho Linux container.

Khi thiết kế pipeline, cần xác định rõ target OS, target architecture, biến thể CPU, ABI và hệ thư viện runtime, không chỉ đặt `--platform` rồi giả định mọi dependency đã tương thích.

## 2. So sánh ba chiến lược

| Tiêu chí | QEMU / giả lập | Nhiều native nodes | Cross-compilation |
| --- | --- | --- | --- |
| Lệnh `RUN` target-architecture | Có thể chạy binary kiến trúc đích qua emulation | Chạy native trên worker phù hợp | Thường chạy compiler native trên build worker |
| Thay đổi Dockerfile | Ít hoặc không cần cho ví dụ cơ bản | Thường không cần thay đổi logic build | Cần điều khiển platform và cờ compiler |
| Hiệu năng compile nặng | Thường chậm hơn đáng kể | Thường tốt khi đủ tài nguyên | Thường tốt khi toolchain hỗ trợ |
| Độ tương thích | Bị giới hạn bởi emulator, syscall và phần mềm | Cao với ứng dụng chạy trên nền tảng mục tiêu | Tùy ngôn ngữ, native libs, linker, CGO... |
| Hạ tầng | Cần QEMU/binfmt hoặc runtime hỗ trợ | Cần worker thật theo từng kiến trúc | Có thể chỉ cần một worker phù hợp |
| Tính dễ bắt đầu | Cao khi Docker Desktop hoặc builder đã hỗ trợ QEMU | Cần quản trị nhiều node/context | Dễ với Go/Rust và toolchain có hỗ trợ rõ ràng |
| Điều cần xác minh | Emulation đã đăng ký; lệnh target chạy được | Các node thật sự có CPU đích | Binary, thư viện, ABI và platform đích đúng |
| Tình huống phù hợp | Build thử, dự án nhỏ, lệnh target ít tốn CPU | CI lớn, build nặng, integration test native | Ứng dụng có thể cross-compile đáng tin cậy |

**Quy tắc lựa chọn:** ưu tiên **cross-compilation** khi toolchain hỗ trợ tốt và muốn tránh chạy compiler dưới giả lập; dùng **native nodes** khi cần build/test đúng môi trường hoặc workload nhiều native dependency; dùng **QEMU** khi cần bắt đầu nhanh hoặc phải chạy một số binary kiến trúc đích mà chưa có máy native. Các chiến lược có thể phối hợp trong cùng một pipeline.

## 3. Kiểm tra môi trường Docker và builder trước khi build

Để không sửa Dockerfile theo kiểu đoán mò, bắt đầu từ quan sát:

```bash
docker version
docker context show
docker buildx version
docker buildx ls
docker buildx inspect
```

Nếu bạn được phép khởi tạo builder (và hiểu tác động tới hệ thống), có thể sử dụng:

```bash
docker buildx inspect --bootstrap
```

`--bootstrap` không chỉ hiển thị metadata: với một số driver, nó **có thể tạo hoặc khởi động tiến trình/container BuildKit**. Trên máy CI hoặc host chia sẻ, hãy kiểm tra quyền và builder đang chọn trước khi chạy.

Đầu ra `docker buildx inspect` có thể báo:

```text
Driver: docker-container
Nodes:
Name: ...
Platforms: linux/amd64, linux/arm64, ...
```

Danh sách `Platforms` thể hiện những platform mà builder **khai báo có thể xử lý**. Một platform xuất hiện trong danh sách **không chứng minh đó là CPU native**: nó có thể đến từ QEMU hoặc cấu hình hỗ trợ khác. Muốn khẳng định worker ARM64 native, phải kiểm tra host/VM tương ứng và hình thức triển khai builder.

### 3.1. Driver và vị trí image sau khi build

Một builder dùng driver `docker-container` có thể thực thi build thành công mà **không tự đưa image vào local Docker Engine image store**. Khi chỉ build một platform để chạy thử trên máy local, thường dùng `--load`. Khi xuất image index nhiều platform cho deploy, thường dùng `--push` lên registry có quyền truy cập.

```bash
# Một platform, cần nạp vào local image store:
docker buildx build --load -t demo:local .

# Nhiều platform, cần registry thực:
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push -t registry.example.com/team/demo:1.0 .
```

Dòng thứ hai chỉ là **mẫu lệnh**: `registry.example.com` là placeholder; cần registry thật, quyền push và Dockerfile có thể tạo artifact cho cả hai platform. Khả năng lưu multi-platform image vào local store còn phụ thuộc loại image store và phiên bản Docker; không giả định `--load` nhiều platform hoạt động trên mọi máy.

## 4. Chiến lược thứ nhất: giả lập bằng QEMU

### 4.1. QEMU và binfmt_misc phối hợp ra sao?

Khi một bước Dockerfile `RUN` cần thực thi binary ARM64 trong lúc worker là AMD64, Linux không thể trực tiếp giải mã tập lệnh ARM64. **QEMU user-mode** có thể dịch/thực thi các instruction liên quan và kết nối lời gọi hệ thống tới kernel theo khả năng hỗ trợ.

Trên Linux, **`binfmt_misc`** cho phép đăng ký cơ chế xử lý executable thuộc định dạng/kiến trúc khác. Khi đăng ký QEMU phù hợp, một bước `RUN` target-architecture có thể khởi chạy mà người viết Dockerfile không phải gọi trực tiếp `qemu-aarch64`.

```mermaid
flowchart LR
    A["Build worker AMD64"] --> B["RUN trong rootfs ARM64"]
    B --> C{"Binary ELF ARM64"}
    C --> D["binfmt_misc + QEMU user-mode"]
    D --> E["Thực thi dưới Linux host"]
    E --> F["Kết quả bước RUN"]
```

Docker Desktop thường cung cấp môi trường giả lập thích hợp trong VM, nên có thể build thử cho kiến trúc không native mà không cài thêm QEMU bằng tay. Với Docker Engine standalone và cách cài BuildKit khác nhau, khả năng có QEMU sẵn hoặc cần đăng ký ngoài host **phụ thuộc cấu hình**.

**Giới hạn đáng chú ý:** QEMU có thể chạy chậm hơn nhiều so với native khi compile, nén/giải nén, chạy test phức tạp hoặc có nhiều syscall. Nó không thể thay thế hoàn toàn kiểm thử trên phần cứng đích; những lỗi timing, instruction set, native library hoặc phần cứng đặc thù có thể không được mô phỏng đủ.

### 4.2. Ví dụ một Dockerfile dùng giả lập

Dự án chỉ cần một tệp `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN uname -m > /arch.txt

CMD ["cat", "/arch.txt"]
```

`FROM alpine:3.21` chọn biến thể base image theo platform mục tiêu. `RUN uname -m` là executable chạy **trong môi trường rootfs của platform đó**, vì vậy nếu đang build target `linux/arm64` trên worker `linux/amd64` thì bước này cần môi trường hỗ trợ emulation, trừ khi builder có node ARM64 native.

Build **một platform** để thử:

```bash
docker buildx build \
  --platform linux/arm64 \
  --load -t arch-check:arm64 .
```

Nếu build thành công, inspect image:

```bash
docker image inspect \
  --format 'OS={{.Os}} Arch={{.Architecture}}' \
  arch-check:arm64
```

Mong đợi `OS=linux Arch=arm64`. Để chạy container ARM64 trên máy AMD64, máy **vẫn cần runtime có hỗ trợ giả lập**; chỉ nạp image bằng `--load` không tự cung cấp QEMU. Trên máy ARM64 native, chạy trực tiếp không cần giả lập.

```bash
# Chỉ thử chạy nếu host/runtime hỗ trợ target arm64:
docker run --rm --platform linux/arm64 arch-check:arm64
```

Khi thực thi thành công, output thường là `aarch64`. Với `linux/amd64`, `uname -m` thường in `x86_64`. Đừng nhầm giá trị của `uname` với trường `TARGETARCH` của BuildKit: chúng có cách biểu diễn khác nhau.

Có thể thử cả hai platform bằng hai lần build riêng rồi xem metadata:

```bash
docker buildx build --platform linux/amd64 --load -t arch-check:amd64 .
docker buildx build --platform linux/arm64 --load -t arch-check:arm64 .

docker image inspect -f '{{.Os}}/{{.Architecture}}' arch-check:amd64
docker image inspect -f '{{.Os}}/{{.Architecture}}' arch-check:arm64
```

Nếu builder không hỗ trợ một platform hoặc `RUN` không chạy được dưới giả lập, build có thể thất bại. Đó là dữ kiện để điều tra **builder và emulation**, không phải bằng chứng Dockerfile thiếu cú pháp `--platform`.

### 4.3. Kiểm tra và đăng ký QEMU trên Linux standalone

Thông tin hỗ trợ có thể quan sát qua:

```bash
docker buildx inspect --bootstrap
```

Trên **Linux host có quyền phù hợp**, thông tin `binfmt_misc` có thể được kiểm tra ở:

```bash
ls /proc/sys/fs/binfmt_misc/
cat /proc/sys/fs/binfmt_misc/qemu-aarch64
```

Nếu entry `qemu-aarch64` không tồn tại thì lệnh `cat` sẽ báo lỗi, điều đó không nhất thiết chứng minh **mọi** chiến lược build ARM64 đều bất khả thi; builder có thể dùng QEMU được gói sẵn, worker ARM64 native hoặc cross-compilation.

Theo hướng dẫn Docker, khi **thực sự cần đăng ký QEMU bằng tay**, có một cách quản trị:

```bash
# CHỈ quản trị viên Linux host chạy khi được phê duyệt:
docker run --privileged --rm tonistiigi/binfmt --install all
```

**Đây không phải bước bắt buộc của bài thực hành.** Lệnh dùng `--privileged` để sửa đăng ký `binfmt_misc` của host/VM Docker, có ảnh hưởng ở cấp hệ thống và phạm vi nhiều loại executable. Chỉ thực hiện trên môi trường được cấp quyền, hiểu chính sách bảo mật và kế hoạch khôi phục; không chạy tự phát trên shared CI/production. Trong triển khai có yêu cầu nghiêm ngặt, nên pin image quản trị bằng digest đã kiểm chứng và chỉ cài những kiến trúc cần thiết.

Một đăng ký QEMU dùng để chạy binary trong container theo cách thông thường có thể cần QEMU được build tĩnh và cờ **`F` (`fix_binary`)** trong cấu hình `binfmt_misc`, tùy phương pháp triển khai. Hãy đối chiếu tài liệu Docker và cấu hình kernel thay vì chỉ nhìn lệnh đã thoát mã 0.

## 5. Chiến lược thứ hai: sử dụng nhiều native builder nodes

### 5.1. Native builder là gì?

Thay vì để CPU AMD64 giả lập ARM64, ta cho **worker ARM64 thực sự** build artifact ARM64. Multi-node builder của Buildx có thể kết hợp các worker này để xử lý cùng một lệnh multi-platform build.

```mermaid
flowchart LR
    U["docker buildx build<br/>--platform amd64,arm64"] --> X["Buildx builder<br/>multi-node"]
    X --> A["Node 1: Linux AMD64 native"]
    X --> B["Node 2: Linux ARM64 native"]
    A --> C["Manifest AMD64"]
    B --> D["Manifest ARM64"]
    C --> E["OCI image index trên registry"]
    D --> E
```

Lợi ích thường gặp:

- Chạy native compiler, package scripts và integration test trên phần cứng phù hợp.
- Hạn chế chi phí của QEMU, nhất là khi build nặng về CPU hoặc có dependency native.
- Phù hợp với dự án khó cross-compile như ứng dụng có thư viện C/C++, native modules hoặc toolchain riêng cho từng OS/architecture.

Đánh đổi là phải quản trị nhiều host/VM, Docker contexts, quyền, mạng, cache, bảo mật builder và năng lực CPU/RAM. Một số registry hoặc runner được quản lý có thể cung cấp sẵn mô hình nhiều node, nhưng quyền và cấu hình cụ thể vẫn phải được xác minh.

### 5.2. Cấu hình minh họa với hai Docker contexts

Giả sử người quản trị đã thiết lập hai Docker contexts:

- `node-amd64`: trỏ đến Docker Engine trên máy Linux AMD64.
- `node-arm64`: trỏ đến Docker Engine trên máy Linux ARM64.

Xem contexts đã có:

```bash
docker context ls
```

Các lệnh sau **chỉ là ví dụ có điều kiện**, không chạy nếu chưa có hai context và quyền quản trị builder:

```bash
docker buildx create \
  --name native-pair \
  --driver docker-container \
  --use \
  node-amd64

docker buildx create \
  --name native-pair \
  --append \
  node-arm64

docker buildx inspect native-pair --bootstrap
```

Giải thích:

- Lệnh đầu tạo builder `native-pair` với node từ context AMD64.
- `--append` thêm node ARM64 vào cùng builder.
- `inspect ... --bootstrap` có thể khởi động BuildKit trên các node; cần quyền Docker API trên cả hai host.
- Buildx có thể phân phối các platform cho những worker có khả năng tương ứng.

Ví dụ build và push:

```bash
docker buildx build \
  --builder native-pair \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/app:1.0 \
  --push .
```

Tag registry chỉ là placeholder. Lệnh cần image registry thật, quyền push, Dockerfile phù hợp và mạng kết nối tốt giữa builder, registry và nguồn.

**Không được kết luận “native” chỉ từ danh sách platform trong `buildx inspect`**. Một node AMD64 có QEMU có thể cũng báo hỗ trợ ARM64. Người quản trị phải kiểm tra kiến trúc của host/VM thực tế và mapping các node; nếu không, build có thể vẫn chạy một số công việc dưới emulation.

### 5.3. Vấn đề cache và an toàn khi dùng nhiều node

Cache có thể nằm trên từng worker; cùng một lệnh build không có nghĩa tất cả cache xuất hiện ngay trên mọi node. Khi xây CI, cần xác định:

- Cache có được export/import qua backend hỗ trợ hay không?
- Ai được quyền truy cập source code, secret và registry token trên từng worker?
- Mỗi node có cùng policy base image, network, DNS, proxy, giới hạn CPU/RAM và chứng chỉ không?
- Toolchain/dependency có pin version và lockfile để giảm sai khác môi trường không?
- Có chạy test **trên node native đích** trước khi phát hành hay không?

Khi kết thúc bài thử nghiệm, chỉ xóa builder do mình tạo và không có job đang dùng:

```bash
docker buildx rm native-pair
```

Thao tác này có thể làm mất cache/backend state của builder, không xóa trực tiếp image đã push ở registry. Không dọn builder chung của tổ chức.

## 6. Chiến lược thứ ba: biên dịch chéo

### 6.1. Ý tưởng

Với cross-compilation, **compiler chạy native trên worker đang build** nhưng sinh binary cho target architecture. Điều đó phù hợp nếu ngôn ngữ và dependency hỗ trợ, ví dụ Go thuần, một số ứng dụng Rust/C/C++ với cross-toolchain đã cấu hình đúng.

Ví dụ:

```text
Build worker: linux/amd64
        |
        +-- Chạy Go compiler AMD64
                |
                +-- GOOS=linux GOARCH=amd64 -> binary AMD64
                |
                +-- GOOS=linux GOARCH=arm64 -> binary ARM64
```

Trong trường hợp này, **không cần chạy ARM64 compiler bằng QEMU** chỉ để tạo binary ARM64. Tuy nhiên, nếu một bước `RUN` khác phải chạy binary ARM64 vừa tạo, emulation hoặc worker native ARM64 vẫn có thể cần thiết. Vì vậy cần phân biệt **biên dịch** với **thực thi/test artifact đích**.

### 6.2. Các ARG platform tự động của BuildKit

BuildKit cung cấp các biến build platform và target platform:

| Biến | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `BUILDPLATFORM` | OS/arch[/variant] của worker thực thi build | `linux/amd64` |
| `BUILDOS`, `BUILDARCH`, `BUILDVARIANT` | Các thành phần riêng của build platform | `linux`, `amd64` |
| `TARGETPLATFORM` | OS/arch[/variant] cần xuất image | `linux/arm64` |
| `TARGETOS` | OS của target | `linux` |
| `TARGETARCH` | CPU architecture của target | `arm64` |
| `TARGETVARIANT` | Biến thể khi cần, ví dụ ARM v7 | `v7` |

Các biến trên được định nghĩa ở **global scope** của Dockerfile BuildKit. Để sử dụng chúng trong `RUN` của **một stage**, phải khai báo `ARG` tương ứng **trong stage đó**:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS probe
ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
RUN echo "Builder=$BUILDPLATFORM target=$TARGETPLATFORM"
RUN echo "Target OS=$TARGETOS arch=$TARGETARCH"
```

`FROM --platform=$BUILDPLATFORM` yêu cầu chọn biến thể base image **theo kiến trúc của worker**, để lệnh `RUN` dùng toolchain native. Nếu bỏ phần này trong stage build, Docker thường chọn base image theo **target platform**, khiến compiler hoặc shell của stage build có thể phải chạy qua QEMU trên worker khác kiến trúc.

**Không pin cố định `FROM --platform=linux/amd64` cho Dockerfile dự định đa nền tảng** chỉ vì máy local là AMD64: điều đó có thể làm mất tính linh hoạt và bị cảnh báo bởi Docker build checks. `--platform=$BUILDPLATFORM` diễn đạt rõ mục tiêu compiler chạy native. Cũng không cần viết `FROM --platform=$TARGETPLATFORM` nếu chỉ muốn hành vi mặc định của một stage runtime.

### 6.3. Mô hình cùng một Dockerfile cho hai target

```mermaid
flowchart TD
    B["FROM --platform=$BUILDPLATFORM golang<br/>Compiler chạy native"] --> C["ARG TARGETOS, TARGETARCH"]
    C --> A1["GOOS=linux GOARCH=amd64"]
    C --> A2["GOOS=linux GOARCH=arm64"]
    A1 --> R1["Stage runtime cho amd64<br/>binary amd64"]
    A2 --> R2["Stage runtime cho arm64<br/>binary arm64"]
    R1 --> I["Image index đa nền tảng"]
    R2 --> I
```

Đồ thị minh họa hai lần giải quyết cho hai target platforms trong một lệnh Buildx. Trên thực tế BuildKit quản lý cache, worker và trình tự tùy dependency; các bước không nhất thiết cùng chạy song song ở mọi backend.

## 7. Thực hành đầy đủ: Go cross-compilation cho amd64 và arm64

Đây là ví dụ tự chứa không phụ thuộc QEMU để **biên dịch** binary của chương trình Go thuần. Nó in OS/architecture **mà binary được biên dịch để chạy**, nhờ đó dễ kiểm tra khi chạy trên phần cứng tương ứng.

Điều kiện: Docker Engine, Buildx/BuildKit đang hoạt động, Linux containers, quyền build và quyền tải image `golang` nếu chưa có cache. Để push hai biến thể lên registry, cần thêm quyền xuất bản và builder hỗ trợ cả hai target.

### 7.1. Tạo mã nguồn

Cấu trúc:

```text
cross-go-demo/
├── Dockerfile
├── .dockerignore
├── go.mod
└── main.go
```

`go.mod`:

```text
module example.com/cross-go-demo

go 1.24
```

`main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
```

Chương trình in các giá trị được quyết định khi biên dịch, không phải chương trình tự chạy công cụ `uname` trên host.

`.dockerignore` minh họa:

```dockerignore
.git
**/.env
**/.env.*
**/*.pem
**/*.key
**/tmp
**/*.log
```

Đây là các mẫu phòng ngừa không đưa file không liên quan/nhạy cảm vào context. Không được cho rằng có file ignore là đủ bảo vệ mọi secret; vẫn cần kiểm soát source, script build và cơ chế truyền credential.

### 7.2. Dockerfile hai stage

```dockerfile
# syntax=docker/dockerfile:1

# Biên dịch với compiler chạy native trên worker
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
ARG TARGETPLATFORM

WORKDIR /src
COPY go.mod main.go ./

RUN echo "Compiling for $TARGETPLATFORM" \
    && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
       go build -trimpath -ldflags="-s -w" -o /out/app .

# Stage runtime được xuất theo target platform của mỗi bản build
FROM scratch AS runtime
WORKDIR /
COPY --from=build /out/app /app

USER 65532:65532
ENTRYPOINT ["/app"]
```

Phân tích:

1. **`FROM --platform=$BUILDPLATFORM`**: compiler Go được chạy ở platform của worker, không cố thực thi compiler ARM64 trên CPU AMD64.
2. **`ARG TARGETOS`, `ARG TARGETARCH`, `ARG TARGETPLATFORM`**: đưa các build arguments tự động vào scope của stage để `RUN` sử dụng.
3. **`GOOS=$TARGETOS GOARCH=$TARGETARCH`**: yêu cầu Go xuất executable cho đích, không phải kiến trúc đang chạy compiler.
4. **`CGO_ENABLED=0`**: với chương trình Go thuần trong ví dụ, tránh dependency vào C runtime và giúp chạy trên stage `scratch`.
5. **`FROM scratch`**: stage runtime không có shell, compiler hay package manager; chỉ nhận binary từ stage build.
6. **`USER 65532:65532`**: runtime dùng UID/GID non-root. Chương trình không cần ghi file.
7. **`ENTRYPOINT ["/app"]`**: gọi executable bằng đường dẫn tuyệt đối, không cần shell.

`TARGETVARIANT` không cần cho hai target `amd64` và `arm64` đơn giản. Với các target như `linux/arm/v7`, phải ánh xạ biến thể vào cờ compiler phù hợp (chẳng hạn `GOARM` cho Go). **Không mặc định mọi target platform chỉ cần TARGETARCH là đủ.**

### 7.3. Build để thử trên kiến trúc local

Cách đơn giản nhất để chạy ngay mà không phải giả lập là **không đặt `--platform`**, để builder chọn target mặc định phù hợp môi trường:

```bash
docker buildx build \
  --load \
  -t cross-go-demo:local \
  .

docker image inspect -f '{{.Os}}/{{.Architecture}}' cross-go-demo:local
docker run --rm cross-go-demo:local
```

Nếu build/run trên Linux AMD64, ứng dụng thường in `hello from linux/amd64`; trên Linux ARM64, ứng dụng thường in `hello from linux/arm64`. Với builder remote hoặc Docker context phức tạp, **không tự đồng nhất platform mặc định của builder với CPU máy đang gõ lệnh**; hãy kiểm tra metadata image rồi chọn platform có thể chạy.

### 7.4. Build riêng một platform khác mà chưa cần push

Ví dụ yêu cầu image ARM64:

```bash
docker buildx build \
  --platform linux/arm64 \
  --load \
  -t cross-go-demo:arm64 \
  .

docker image inspect -f '{{.Os}}/{{.Architecture}}' cross-go-demo:arm64
```

Nếu builder và image store hỗ trợ, kết quả inspect sẽ là `linux/arm64`. **Việc build thành công không chứng minh host AMD64 có thể chạy image ARM64 không cần QEMU**. Muốn kiểm tra thực thi thật sự, hãy chạy trên host ARM64 native hoặc host có emulation được cấu hình và chấp nhận các giới hạn của giả lập.

Nếu dùng Buildx builder driver `docker-container`, `--load` nạp một biến thể vào image store local; chính sách cho multi-platform output có thể khác. Đừng nhầm lỗi exporter với lỗi cross-compiler.

### 7.5. Xuất một tag chứa hai platform lên registry

Khi tổ chức đã có registry, quyền đăng nhập, builder và pipeline phù hợp:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/cross-go-demo:1.0 \
  --push \
  .
```

Địa chỉ trên là **placeholder**; không chạy nguyên lệnh vào registry không tồn tại. `--push` lưu image manifests và image index tới registry thay vì chỉ tạo một image local.

Kiểm tra kết quả trên registry:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/cross-go-demo:1.0
```

Kết quả kỳ vọng có các platform `linux/amd64` và `linux/arm64`. Tùy cách exporter, output có thể gồm các descriptor khác như attestation; hãy **đọc trường platform của các manifest runnable** thay vì đếm số manifest rồi kết luận số kiến trúc.

**Một lệnh build đa nền tảng thường tạo các bản binary riêng**. Docker/BuildKit tổng hợp chúng bằng image index; Docker Engine khi pull/run chọn manifest phù hợp với host theo khả năng thực thi.

## 8. Khi biên dịch chéo chưa đủ

### 8.1. CGO và thư viện hệ thống

Chương trình Go thuần với `CGO_ENABLED=0` tương đối dễ cross-compile. Nhưng nếu ứng dụng cần CGo, thư viện C/C++, database driver native hoặc một công cụ linker riêng, việc đặt `GOARCH=arm64` **không tự cung cấp compiler và thư viện ARM64**.

Các yêu cầu có thể phát sinh:

- Cross C compiler và linker cho target.
- Header files, sysroot và thư viện native đúng architecture/ABI.
- Dynamic loader và runtime libraries phù hợp với base image đích.
- Cấu hình `CC`, `CGO_ENABLED` và flags đúng với target.
- Kiểm thử trên worker native vì compile thành công chưa chứng minh chương trình chạy đúng.

Ví dụ một binary ARM64 dynamic link có thể bị lỗi “no such file or directory” khi chạy trên image `scratch` vì **thiếu loader** dù tệp executable tồn tại. Đây không phải lỗi thiếu `ENTRYPOINT` đơn thuần. Khi chương trình cần dependency runtime, chọn base image phù hợp hoặc copy các thành phần được phép một cách có kiểm soát.

### 8.2. Chạy test của target trong lúc build

Nếu Dockerfile có:

```dockerfile
RUN ./app --self-test
```

và `./app` vừa được cross-compile cho ARM64, việc chạy nó trên worker AMD64 **vẫn cần QEMU hoặc node ARM64 native**. Có thể tách test thành:

- **Unit tests chạy trên build platform** để kiểm tra logic độc lập phần cứng.
- **Compile cho từng target** để bắt lỗi toolchain/linker.
- **Integration/smoke tests chạy native trên target** để kiểm tra dependency, syscall, hành vi thực tế.
- **Emulation smoke tests** khi hữu ích, nhưng không coi chúng là phép kiểm chứng duy nhất cho production.

Các bước test cần được thiết kế để fail pipeline nếu có lỗi, không chỉ thêm stage `test` rồi mặc định cho rằng target runtime sẽ chạy stage đó.

### 8.3. Không mọi ngôn ngữ có cùng khả năng cross-compile

Go và Rust có hỗ trợ target rõ ràng; C/C++ phụ thuộc toolchain/sysroot; Java bytecode thường không cố định CPU theo cách của native binary nhưng **JVM, JNI và native libraries** vẫn phải phù hợp platform runtime; Node.js và Python thường phân phối source/bytecode kèm **runtime và native extension** theo kiến trúc tương ứng.

Vì vậy chiến lược thích hợp phụ thuộc **toàn bộ artifact và dependency**, không chỉ ngôn ngữ chính của repo.

## 9. Kết hợp ba chiến lược trong một pipeline

Một hệ thống lớn có thể sử dụng các cách theo từng phần:

| Bước | Cách phù hợp | Vì sao |
| --- | --- | --- |
| Compile Go thuần cho ARM64 trên worker AMD64 | Cross-compilation | Tránh chạy Go compiler qua QEMU |
| Cài native package hoặc chạy script install theo target trong image base | Native worker hoặc QEMU nếu hỗ trợ | Script/binary phải thực thi ở kiến trúc đích |
| Chạy integration tests với phụ thuộc hệ thống phức tạp | Native worker | Phản ánh sát hệ điều hành/phần cứng thực |
| Thử Dockerfile nhanh trên laptop khi chưa có worker ARM64 | QEMU | Dễ bắt đầu khi builder đã hỗ trợ |
| Build hai platform mỗi ngày với tần suất cao | Multi-node native hoặc cross-compile | Giảm thời gian build nặng và khả năng phải giả lập |
| Đóng gói image index và phát hành | Buildx/registry exporter | Một tag tham chiếu các manifest theo platform |

### 9.1. Một pipeline CI có thể tổ chức thế nào?

```mermaid
flowchart TD
    S["Source + lockfiles + Dockerfile"] --> L["Lint / unit tests trên build runner"]
    L --> B["Buildx build các target"]
    B --> A["Image linux/amd64"]
    B --> R["Image linux/arm64"]
    A --> TA["Smoke test AMD64 native"]
    R --> TR["Smoke test ARM64 native"]
    TA --> G{"Cả hai đạt?"}
    TR --> G
    G -->|Có| P["Phát hành OCI index theo tag/digest"]
    G -->|Không| F["Dừng phát hành và thu log/artifact"]
```

Sơ đồ là **mục tiêu tổ chức pipeline**, không phải mọi lệnh `buildx --push` tự chờ test rồi mới phát hành. Với yêu cầu không công bố artifact chưa qua test, nên **đẩy các tag/digest tạm ở registry kiểm soát quyền**, thử từng platform, sau đó chỉ công bố tag phát hành khi đạt yêu cầu. Nếu xây dựng image index từ các artifact đã push riêng, có thể dùng tính năng `docker buildx imagetools create` theo quy trình kiểm soát digest.

Trong môi trường sản xuất, nên xem image digest là định danh artifact bất biến; tag có thể bị ghi đè. Chính sách ký image, provenance/SBOM, quét lỗ hổng và kiểm soát registry cần áp dụng theo từng platform và với index cuối.

### 9.2. Dữ liệu và bí mật khi dùng builder từ xa

Builder node hoặc cloud builder có thể nhận source, context và secret đã được cấp trong quá trình build. Do đó cần:

- Giới hạn `.dockerignore` để tránh gửi `.env`, private key và file cache không cần thiết.
- Dùng BuildKit secret/SSH mount thay vì `ARG`/`ENV` chứa credential.
- Không `COPY` secret vào stage build rồi xóa với hy vọng image runtime không chứa nó.
- Kiểm soát nguồn image/toolchain, quyền registry, cache exporter và thời hạn lưu artifact.
- Phân chia worker cho code không tin cậy; QEMU không phải boundary cô lập an ninh.
- Lưu build log và thông tin version/platform để điều tra lỗi có thể tái hiện.

Biên dịch chéo và multi-stage **không thay thế** việc bảo vệ build pipeline hoặc đánh giá binary runtime cuối.

## 10. Đo hiệu năng và lựa chọn có bằng chứng

Tránh tuyên bố “native luôn nhanh hơn” hoặc “cross-compile luôn tốt nhất” mà không đo trong workload thật. Khi so sánh, ghi nhận:

1. **Cùng source commit, Dockerfile, lockfile và base image digest** giữa các lần thử.
2. **Cùng target platforms** và loại artifact đầu ra.
3. Tình trạng **cache nóng/lạnh**, registry/network, disk I/O và CPU/RAM của runner.
4. **Tổng thời gian build**, từng bước compile, package install, test và export/push.
5. Tốc độ chạy test, mức sử dụng CPU/memory và tính ổn định của QEMU/native toolchain.
6. Sự khác biệt **chi phí hạ tầng và vận hành**, không chỉ thời gian một lần build.

Ví dụ xem tiến trình build dưới dạng văn bản:

```bash
docker buildx build \
  --progress=plain \
  --platform linux/amd64 \
  --load -t cross-go-demo:benchmark .
```

Trường hợp so sánh thực nghiệm phải dùng builder, cache và điều kiện nhất quán. Đầu ra `--progress=plain` cho biết các thao tác và cache hits, nhưng không tự đưa ra kết luận về độ chính xác hoặc mức bảo mật của image.

QEMU thường chậm khi phải chạy target-architecture compiler qua giả lập; nếu dùng `FROM --platform=$BUILDPLATFORM` để chạy compiler native, phần compile đã không phải trả chi phí QEMU đó. Tuy nhiên, tải dependency, network, cross-linking và test trên target vẫn có thể chiếm phần lớn thời gian.

## 11. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| Build target ARM64 báo `exec format error` tại `RUN` | Worker AMD64 không chạy được binary ARM64; QEMU/binfmt chưa hỗ trợ hoặc node sai | `docker buildx inspect --bootstrap`, kiểm tra binary của bước `RUN`, binfmt/native node |
| `docker buildx inspect` báo `arm64` nhưng build chậm | Node có thể dùng QEMU chứ không phải ARM64 native | Kiểm tra CPU/OS thật của worker, cách triển khai builder và bước chậm |
| `qemu-aarch64` không có trên host | QEMU chưa đăng ký ở host hoặc dùng cơ chế khác | Kiểm tra cấu hình builder; không tự chạy lệnh privileged trước khi có quyền |
| `RUN uname -m` cho kết quả không giống mong đợi | Stage chạy trên BUILDPLATFORM hay TARGETPLATFORM không như nghĩ | Kiểm tra `FROM --platform=...`, target của lệnh build |
| `TARGETARCH` trống trong lệnh `RUN` | Chưa khai báo `ARG TARGETARCH` trong stage | Thêm ARG bên dưới `FROM` |
| Binary vừa build ra vẫn là AMD64 khi target ARM64 | Compiler dùng mặc định của build host; chưa truyền target flags | Kiểm tra `GOOS/GOARCH` hoặc cờ cross-toolchain |
| Build Go CGo thất bại khi target ARM64 | Thiếu cross C compiler/sysroot/libs | Cấu hình toolchain, native worker hoặc chuyển chiến lược |
| Image có manifest ARM64 nhưng chạy lỗi | Sai binary, loader, shared library hoặc runtime asset | Kiểm tra artifact và smoke test trên host ARM64 |
| `docker run` cố chạy ARM64 trên AMD64 và lỗi | Runtime không có emulation hoặc chọn sai platform | Dùng image AMD64 cho host hoặc cấu hình emulation có phép |
| `docker buildx build` thành công nhưng không có image local | Builder `docker-container` chưa `--load` | Kiểm tra exporter và `docker image inspect` |
| `--load` multi-platform không chạy | Local image store/driver chưa hỗ trợ output nhiều platform | Dùng `--push` hoặc build từng platform để load |
| Multi-node builder không kết nối được ARM64 host | Docker context/SSH/TLS/network/quyền bị sai | Kiểm tra `docker context ls`, endpoint/credential và daemon của node |
| `--push` thành công nhưng tag không có đủ architectures | Một target build thiếu hoặc index không được xuất như mong đợi | `docker buildx imagetools inspect`, kiểm tra logs từng platform |
| Build sai kiến trúc dù tag đúng | Tag mutable hoặc image ID/digest của artifact khác | Kiểm tra `docker image inspect`, manifest platform và digest |
| Test chạy tốt dưới QEMU nhưng lỗi trên ARM64 thực | Khác biệt emulator, CPU feature, timing, native library | Test trên node native ARM64 và kiểm tra dependency |
| Chạy một stage test mà pipeline vẫn pass khi runtime lỗi | Stage test không thực sự được build/run hay không có dependency | Xem DAG BuildKit/target; chạy test rõ ràng ở CI |

### 11.1. Checklist chẩn đoán theo thứ tự

```bash
# 1. Đúng Docker context và phiên bản công cụ?
docker context show
docker version
docker buildx version

# 2. Builder nào và platform nào được công bố?
docker buildx ls
docker buildx inspect

# 3. Build một target với log chi tiết
docker buildx build \
  --progress=plain \
  --platform linux/amd64 \
  --load -t demo:diagnose .

# 4. Khi image đã được load, xem metadata platform
docker image inspect -f '{{.Os}}/{{.Architecture}}' demo:diagnose

# 5. Khi image index đã push, kiểm tra các manifest
docker buildx imagetools inspect registry.example.com/team/app:1.0
```

Bộ lệnh là **khung kiểm tra**; cần thay image/registry bằng giá trị thực. Nếu không có context, builder, registry hay quyền thích hợp thì bước tương ứng có thể không khả dụng. Tránh điều tra lỗi platform bằng cách thử gắn `--privileged` lên container ứng dụng hoặc mount Docker socket tùy tiện: chúng không phải cách sửa sai kiến trúc và tạo rủi ro bảo mật.

## 12. Câu hỏi tự kiểm tra

1. **Vì sao container Linux AMD64 không tự chạy được trên ARM64?** Binary và các runtime dependency cần tương thích kiến trúc; container không tự chuyển đổi CPU instruction set.
2. **QEMU giải quyết vấn đề gì trong multi-platform build?** Hỗ trợ thực thi binary khác kiến trúc khi worker không native, theo khả năng emulation.
3. **Tại sao compile qua QEMU có thể chậm?** Compiler và nhiều thao tác CPU/syscall phải chạy qua lớp giả lập thay vì native.
4. **Lợi thế của native builder nodes là gì?** Chạy toolchain và test trên phần cứng đích, thường phù hợp với build nặng và native dependency.
5. **Cross-compilation có nhất thiết cần QEMU không?** Không để biên dịch nếu compiler native hỗ trợ target; nhưng chạy/test binary target trên máy khác kiến trúc có thể cần QEMU hoặc native node.
6. **`BUILDPLATFORM` khác `TARGETPLATFORM` ra sao?** Một bên là platform của worker build, bên kia là platform của image kết quả.
7. **Vì sao đặt `FROM --platform=$BUILDPLATFORM` ở stage Go?** Để compiler chạy trên kiến trúc worker, tránh phải giả lập compiler của target.
8. **`TARGETARCH` đã có sẵn thì vì sao cần `ARG TARGETARCH` trong stage?** Các automatic args ở global scope; phải khai báo lại để dùng trong `RUN` của stage.
9. **`GOARCH=arm64` có đủ cho chương trình CGo phức tạp không?** Không; còn cross C compiler, sysroot, thư viện, ABI và linker.
10. **Một tag multi-platform có cùng một binary cho mọi CPU không?** Không; image index tham chiếu các manifest/layer theo platform.
11. **Build thành công nhưng `docker run` không tìm thấy image local, nên xem gì?** Exporter của Buildx, `--load` hoặc `--push`, builder driver và Docker context.
12. **Vì sao không nên coi QEMU smoke test là đủ cho production ARM64?** Nó không thay thế hoàn toàn môi trường phần cứng/native runtime thực tế.
13. **Khi nào cần thêm TARGETVARIANT?** Với platform có biến thể như `linux/arm/v7`, tùy cờ compiler.
14. **Nhiều node có tự đồng bộ cache và credential an toàn không?** Không; cache, quyền và hạ tầng mỗi node phải được quản trị.
15. **Cách kiểm tra một tag đã chứa AMD64 và ARM64?** Dùng `docker buildx imagetools inspect` trên image registry đã push và đối chiếu các platform runnable.

## Tài liệu tham khảo

- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): ba chiến lược QEMU, multiple native nodes, cross-compilation và cấu trúc multi-platform image.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH` và phạm vi của `ARG`.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): cú pháp `FROM --platform`, các automatic platform ARG và multi-stage.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, exporter, progress và giới hạn builder.
- [Docker Docs – Build drivers](https://docs.docker.com/build/builders/drivers/): phân biệt driver `docker`, `docker-container`, `remote`, `kubernetes`.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): cách phân tách toolchain và runtime theo stage.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): bảo vệ credential trong quá trình build.

**Mô hình ghi nhớ:** **QEMU chạy binary target dưới giả lập**, **native nodes chạy công cụ trên phần cứng đúng kiến trúc**, còn **cross-compilation chạy compiler native để sinh binary cho kiến trúc khác**. Luôn phân biệt `BUILDPLATFORM` và `TARGETPLATFORM`, chọn `FROM --platform=$BUILDPLATFORM` cho stage cross-compile phù hợp, xác minh output bằng image manifest và test trên platform đích. Multi-platform build chỉ đạt mục tiêu khi **artifact, runtime dependency, cơ chế phát hành và phép kiểm thử** đều tương thích với từng OS/architecture.
