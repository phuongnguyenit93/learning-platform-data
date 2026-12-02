# Kiểm tra builder, driver và khả năng hỗ trợ nền tảng

## Mục tiêu và bối cảnh

Trong chương **BuildKit và Buildx** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, việc gọi `docker build` chỉ là bước đầu. Khi làm việc với Docker Engine, image, container, Dockerfile, Compose và CI/CD, người vận hành còn phải biết **bản build được thực thi ở builder nào**, **BuildKit đang chạy qua driver nào** và **builder thực sự có khả năng tạo image cho nền tảng cần triển khai hay không**.

Những câu hỏi này quyết định cách thiết lập cache, cấu hình tài nguyên cho bước build, xuất image vào Docker Engine hay registry, tối ưu thời gian build và bảo vệ chuỗi cung ứng. Chúng cũng là điểm khởi đầu khi xử lý lỗi như `exec format error`, thiếu image sau build, không tìm được nền tảng `linux/arm64` hoặc BuildKit daemon không khởi động.

Sau bài học, người học có thể:

1. Phân biệt **BuildKit**, **Buildx**, **builder instance**, **builder node**, **driver** và **Docker context**.
2. Dùng `docker buildx version`, `docker buildx ls` và `docker buildx inspect --bootstrap` để đọc builder đang được chọn, driver, endpoint, trạng thái, phiên bản BuildKit và danh sách `Platforms`.
3. So sánh `docker`, `docker-container`, `kubernetes`, `remote` và `cloud` drivers; chọn driver theo nhu cầu build, cache, image output và điều kiện hạ tầng.
4. Kiểm tra sự khác nhau giữa **nền tảng được quảng bá** và **nền tảng build thực tế thành công** qua một Dockerfile kiểm chứng.
5. Hiểu ba hướng build nhiều kiến trúc: thực thi native trên node tương ứng, QEMU emulation và cross-compilation.
6. Xử lý khác biệt giữa `--load`, `--push`, kết quả chỉ ở BuildKit cache, cũng như image store kiểu classic và containerd.
7. Lập checklist kiểm tra builder trước khi phát hành image đa nền tảng, với ranh giới bảo mật và khả năng tái lập rõ ràng.

> **Phân biệt quan trọng:** `docker buildx ls`/`inspect` cho biết builder *công bố* khả năng hỗ trợ nền tảng nào. Một build thành công còn phụ thuộc image cơ sở, các lệnh `RUN`, compiler, QEMU/native worker, registry, exporter và môi trường đích. Đừng xem danh sách `Platforms` là cam kết rằng mọi Dockerfile đều biên dịch được cho các nền tảng đó.

## 1. Hiểu đúng các thành phần trong Docker Build

**BuildKit** là engine thực thi quá trình build: phân tích định nghĩa build (chẳng hạn Dockerfile thông qua frontend), lập graph công việc, dùng cache, chạy các bước build và xuất artifact. **Buildx** là phần mở rộng Docker CLI giúp quản lý và sử dụng các BuildKit builders, bao gồm nhiều builder độc lập hoặc ở xa.

```mermaid
flowchart TB
    DEV["Developer / CI"] --> CLI["Docker CLI + Buildx"]
    CLI --> CHOICE["Builder instance được chọn<br/>hoặc --builder tên-cụ-thể"]
    CHOICE --> DRV["Buildx driver"]
    DRV --> N1["Node A: BuildKit daemon/worker"]
    DRV --> N2["Node B: BuildKit daemon/worker<br/>nếu có"]
    N1 --> P1["Platforms do node hỗ trợ"]
    N2 --> P2["Platforms do node hỗ trợ"]
    N1 --> OUT["Image / registry / OCI artifact / cache"]
    N2 --> OUT
```

Một **builder instance** là cấu hình Buildx dùng để thực hiện build. Builder có thể gồm **một hoặc nhiều node**, mỗi node có endpoint, trạng thái, phiên bản BuildKit, các worker và danh sách nền tảng. Buildx chọn builder, còn driver quyết định cách khởi chạy hoặc kết nối tới BuildKit backend.

| Khái niệm | Chức năng | Ví dụ |
| --- | --- | --- |
| Dockerfile | Mô tả cách tạo artifact | `FROM`, `RUN`, `COPY`, `ARG` |
| BuildKit | Engine xử lý build, cache, exporter | `buildkitd`, worker/snapshotter |
| Buildx | CLI quản lý builders và yêu cầu build | `docker buildx ls` |
| Builder instance | Cấu hình build được đặt tên | `default`, `bx03-lab` |
| Node | Một backend trong builder | `bx03-lab0`, `bx03-lab1` |
| Driver | Cách Buildx tạo/kết nối backend | `docker`, `docker-container` |
| Endpoint | Docker context/daemon/địa chỉ của node | `default`, endpoint SSH hoặc Kubernetes |
| Platform | Kết hợp OS/architecture/variant | `linux/amd64`, `linux/arm64` |
| Exporter/output | Nơi kết quả build được đưa tới | Docker image store, registry, OCI tar |

Chỉ thị `FROM` trong Dockerfile chọn image cơ sở phù hợp platform và khả năng xây dựng ứng dụng. Nhưng platform thành công cuối cùng còn phụ thuộc lệnh `RUN` có thể chạy trên kiến trúc nào, thư viện native nào được cài, và artifact đã thực sự được build cho đúng CPU/OS hay chưa.

### 1.1. Builder không phải container ứng dụng

Với driver `docker-container`, một container BuildKit chuyên dụng chạy việc build. Nó **không phải** container dịch vụ mà bạn triển khai bằng Compose. Xóa hoặc restart container ứng dụng không xóa builder; ngược lại, dọn builder cache có thể làm build chậm hơn nhưng không tự sửa image đã phát hành.

Không nên nhầm:

```bash
docker ps               # Container ứng dụng và container buildkit nếu đang chạy
docker buildx ls         # Builder instances và nodes
docker image ls          # Images hiện có trong Docker Engine image store
docker volume ls         # Volumes, gồm cả state/cache của builder nếu dùng
```

`docker image ls` **không** phải bằng chứng đầy đủ cho mọi kết quả build, vì một build bằng `docker-container` có thể chỉ nằm trong BuildKit cache hoặc đã được push lên registry mà chưa load vào Docker Engine.

## 2. Preflight: kiểm tra CLI, Engine và builder hiện tại

Chạy các lệnh đọc trạng thái sau trong môi trường có Docker CLI:

```bash
docker --version
docker version
docker buildx version
docker context show
docker context ls
docker info --format '{{.Name}} / {{.OSType}} / {{.Architecture}}'
docker buildx ls
```

Đọc kết quả theo thứ tự:

1. `docker version` phải trả về thông tin **Client và Server** nếu muốn làm việc với daemon đang hoạt động. Khi chỉ thấy Client và có lỗi kết nối Server, phải xử lý Docker socket/context trước.
2. `docker buildx version` xác nhận plugin Buildx có sẵn. Phiên bản Buildx **không phải** phiên bản BuildKit backend; hai thành phần được phát hành khác nhau.
3. `docker context show` xác định context CLI, nhưng biến môi trường như `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc cấu hình Buildx có thể thay đổi backend thực tế đang được dùng; kiểm tra cả builder/endpoint.
4. `docker info` cho thấy daemon cụ thể mà CLI đang gọi. Với Docker Desktop, đó thường là daemon trong Linux VM, không nhất thiết là kernel/cpu environment của terminal trên host.
5. `docker buildx ls` cho thấy những builder đã cấu hình, node, driver, endpoint và danh sách nền tảng.

Các giá trị ở bảng kiểm tra **không được phép đoán** từ hệ điều hành laptop. Ví dụ người dùng gõ CLI trên Windows có thể đang build Linux image bằng daemon của Docker Desktop; một builder remote có thể chạy trên máy ARM dù laptop là x86-64.

### 2.1. Kết quả ví dụ của `docker buildx ls`

```text
NAME/NODE      DRIVER/ENDPOINT     STATUS    BUILDKIT   PLATFORMS
default *      docker
  default      default             running   v0.2x.x    linux/amd64, linux/386
bx03-lab       docker-container
  bx03-lab0    default             stopped              linux/amd64, linux/arm64
```

*Đây là ví dụ mô phỏng định dạng, không phải kết quả đo của máy người học.* Phiên bản BuildKit và danh sách platforms chỉ có tính minh họa. Trên máy thật chúng thay đổi theo Engine, node, kernel, QEMU và Docker Desktop.

| Cột | Diễn giải |
| --- | --- |
| `NAME/NODE` | Dòng builder và các dòng node thuộc builder |
| Dấu `*` | Builder **đang được chọn** cho các lệnh Buildx mặc định |
| `DRIVER/ENDPOINT` | Loại driver và endpoint nơi BuildKit hoạt động |
| `STATUS` | Trạng thái node như `running`, `stopped` hoặc lỗi theo môi trường |
| `BUILDKIT` | Phiên bản BuildKit được node báo cáo khi truy vấn được |
| `PLATFORMS` | Các platform được node công bố, không nhất thiết là tất cả Dockerfile sẽ build thành công |

Với một số phiên bản Buildx, cột tên/định dạng và khả năng hiển thị trạng thái có thể khác. Đọc `docker buildx ls` và `docker buildx inspect` của chính môi trường đang dùng thay vì dựa vào output mẫu.

### 2.2. Selected builder và Docker context có giống nhau không?

**Không.** Docker context xác định endpoint của Docker Engine; builder là cấu hình Buildx, có thể gắn với context hiện tại, nhiều context, remote BuildKit hoặc Kubernetes. Builder `default` dùng driver `docker` và gắn theo Docker context; chuyển context có thể đổi backend của builder `default`.

```bash
docker context show
docker buildx ls

# Chọn builder cho lệnh buildx một lần, không đổi mặc định:
docker buildx build --builder bx03-lab .

# Chọn builder mặc định cho các lệnh buildx về sau:
docker buildx use bx03-lab
```

Hai lệnh cuối chỉ là ví dụ sau khi builder `bx03-lab` **đã tồn tại** và có Dockerfile/build context hợp lệ. `docker buildx use` thay đổi builder được chọn, nên không gọi trong môi trường dùng chung chỉ để xem thông tin. Trong CI, ưu tiên truyền `--builder` rõ ràng hoặc quản lý `BUILDX_BUILDER` theo từng job.

### 2.3. Một khác biệt quan trọng giữa `docker build` và `docker buildx build`

Theo hành vi Buildx được tài liệu Docker mô tả:

- `docker build` mặc định dùng **default builder của Docker Engine** để giữ tương thích, ngay cả khi Buildx đã chọn một builder riêng.
- `docker buildx build` tôn trọng **selected builder** nếu bạn không truyền tùy chọn override.
- Muốn `docker build` dùng custom builder, chỉ định `--builder bx03-lab` hoặc biến `BUILDX_BUILDER=bx03-lab` trong môi trường chạy.

```bash
# Khi cần custom builder, cách rõ ràng nhất:
docker buildx build --builder bx03-lab -t local/example:lab .

# Một cách tương đương về lựa chọn builder với docker build:
docker build --builder bx03-lab -t local/example:lab .
```

Không dùng hai dòng trên nếu chưa tạo builder và không có Dockerfile; đây là cú pháp minh họa. Vì driver có thể không tự load image vào local store, thêm `--load`/`--push` phù hợp khi cần sử dụng output.

## 3. `docker buildx inspect`: kiểm tra một builder cụ thể

```bash
# Builder đang được chọn:
docker buildx inspect

# Builder theo tên:
docker buildx inspect bx03-lab

# Đảm bảo builder đã khởi động trước khi đọc:
docker buildx inspect bx03-lab --bootstrap
```

`docker buildx inspect` có thể hiển thị các trường:

```text
Name:       bx03-lab
Driver:     docker-container
Nodes:
Name:       bx03-lab0
Endpoint:   default
Status:     running
BuildKit:   v0.2x.x
Platforms:  linux/amd64, linux/arm64, linux/386
```

*Đầu ra giả lập.* Với BuildKit mới có thể có nhiều thông tin hơn, chẳng hạn driver options, snapshotter, labels, flags và garbage-collection policies. Với builder nhiều node, xem **từng node** vì platform/endpoint không nhất thiết giống nhau.

### 3.1. `--bootstrap` có thực sự chỉ đọc không?

**Không.** `--bootstrap` yêu cầu builder được khởi động trước khi inspect. Nếu dùng `docker-container`, thao tác này có thể **pull image `moby/buildkit`, tạo và chạy container BuildKit, tạo state volume/cache**, và chờ đến khi backend phản hồi. Vì vậy:

- `docker buildx ls`/`inspect` thông thường phù hợp để kiểm kê trước.
- Chỉ dùng `--bootstrap` khi có quyền khởi chạy builder và chấp nhận tác động tới daemon/network/storage.
- Bootstrapping cũng có thể được thực hiện tự động khi bắt đầu build; không phải bước bắt buộc trước mọi lệnh build.
- Nếu builder remote/Kubernetes, thao tác bootstrap và lỗi kết nối tùy cách driver quản lý backend.

Một builder hiện `stopped` không nhất thiết đã hỏng; có thể chưa được bootstrap. Một builder hiện `running` cũng chưa chứng minh từng lệnh `RUN` hoặc từng platform sẽ build thành công.

### 3.2. Đọc thêm thông số chi tiết

| Thông tin `inspect` | Dùng để làm gì? |
| --- | --- |
| `Name` | Xác định đúng builder instance |
| `Driver` | Biết backend là Docker daemon, container, Kubernetes hay remote |
| `Endpoint` | Xác định Docker context, node hoặc vị trí remote |
| `Status` | Phân biệt chưa chạy, đang chạy và có lỗi |
| `BuildKit` | Kiểm tra backend version, tính tương thích tính năng |
| `Platforms` | Khảo sát OS/architecture/variant mà node báo hỗ trợ |
| `Driver Options` | Kiểm tra network, version image BuildKit, memory/CPU giới hạn builder |
| `GC Policy` | Hiểu cache có thể bị xóa theo ngưỡng/duration |
| `Labels` và worker info | Đối chiếu executor/snapshotter trên những nền tảng hỗ trợ |

Không đặt niềm tin tuyệt đối vào danh sách platforms được **cấu hình thủ công**. Docker có thể đánh dấu dấu `*` cạnh platform trong `inspect` để chỉ platform do người dùng khai báo lúc tạo builder, không phải tự phát hiện. Cần xác minh BuildKit thực thi được nội dung Dockerfile thực tế.

## 4. Chọn driver: `docker`, `docker-container`, `kubernetes`, `remote`, `cloud`

Buildx driver quyết định **BuildKit backend nằm ở đâu và được quản lý ra sao**. Không có driver tốt nhất cho mọi môi trường: lựa chọn chịu ảnh hưởng của quyền hạn, khả năng mở rộng, platforms, cache, cách xuất artifact, chi phí và yêu cầu bảo mật.

| Driver | BuildKit backend | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- | --- |
| `docker` | Thành phần BuildKit tích hợp với Docker Engine | Đơn giản, có sẵn cùng daemon, tự load image vào Docker image store | Không tự chọn phiên bản BuildKit độc lập; hạn chế cấu hình, cache exporter/output phụ thuộc Engine/image store |
| `docker-container` | `buildkitd` chạy trong Docker container riêng | Linh hoạt phiên bản, cấu hình, cache export, multi-platform; phù hợp máy dev/CI | Cần tài nguyên cho container BuildKit; kết quả **không tự xuất hiện** trong `docker image ls` theo mặc định |
| `kubernetes` | BuildKit pods trong Kubernetes cluster | Dùng tài nguyên và lịch trình phân phối của cluster | Cần quyền truy cập cluster, cấu hình pod, network và bảo vệ secrets |
| `remote` | BuildKit daemon do tổ chức tự vận hành ở xa | Dùng hạ tầng build chuyên biệt, phân tách máy dev/runner | Cần tự quản daemon, TLS/auth, endpoint, network và cập nhật backend |
| `cloud` | Docker Build Cloud builder được quản lý | Builder dùng chung, cache và các tài nguyên build đa nền tảng được cung cấp dưới dạng dịch vụ | Phụ thuộc quyền truy cập dịch vụ/tài khoản, mạng, chi phí và chính sách dữ liệu |

Trên phiên bản CLI/Buildx khác nhau, danh sách driver và tính năng khả dụng có thể thay đổi. `cloud` yêu cầu dịch vụ và quyền truy cập tương ứng. Việc có driver trong CLI không bảo đảm bạn có đủ tài nguyên để khởi chạy nó.

### 4.1. Driver `docker`: mặc định, gần Docker Engine

Builder `default` do Engine cung cấp sử dụng `docker` driver. Với cách này:

```bash
docker buildx ls
docker buildx inspect default
```

Một image được build qua driver này thường **tự xuất hiện ở Docker image store** sau khi build thành công. Tuy nhiên, phạm vi cache exporters, multi-platform manifests và attestations còn phụ thuộc phiên bản Docker Engine và image store. Không tạo thêm builder mới bằng lệnh `docker buildx create --driver docker`: builder loại này do Engine/context quản lý tự động.

### 4.2. Driver `docker-container`: BuildKit tách khỏi daemon

Với driver này, Buildx quản lý một hoặc nhiều container BuildKit:

```bash
# Chỉ minh họa: lệnh tạo builder sẽ được thực hành ở mục 6.
docker buildx create --name bx03-lab --driver docker-container
docker buildx inspect bx03-lab --bootstrap
```

Khi builder có mặt, các build có thể nhắm đích bằng `--builder bx03-lab`. Nếu **không chọn output**, kết quả chỉ được ghi trong BuildKit cache, không tự xuất hiện trong `docker image ls` của Docker Engine. Để dùng image local, thêm `--load`; để phát hành lên registry, dùng `--push`.

Trên các phiên bản Buildx đủ mới, driver option `default-load=true` có thể cấu hình tự load kết quả mặc định của custom builder cho trường hợp phù hợp. Dù vậy, một `--output` khác có thể thay đổi nơi nhận kết quả; nên khai báo output rõ ràng trong pipeline thay vì phụ thuộc mặc định.

```bash
# Tùy chọn driver áp dụng khi TẠO builder; ví dụ có thể thay chính sách load.
docker buildx create --name bx03-autoload \
  --driver docker-container --driver-opt default-load=true
```

Ví dụ chỉ dành cho môi trường có Buildx hỗ trợ `default-load` và tên builder chưa được dùng. Không chạy trên máy dùng chung chỉ để thử nếu không cần. Khi đổi driver, việc khởi tạo, xóa hoặc đổi builder có thể tác động build cache và các job đang chạy.

### 4.3. `kubernetes`, `remote` và `cloud` trong vận hành thực tế

Các driver này hữu ích khi một workstation không nên tự chịu toàn bộ tải build. Ví dụ một builder nhiều node native ARM và AMD có thể tận dụng CPU đúng kiến trúc thay vì chạy QEMU cho mọi bước. Tuy vậy, việc gửi build context tới hạ tầng khác cũng tạo ranh giới bảo mật:

- Ai có quyền gửi source, Dockerfile, build secrets và artifacts tới builder?
- Backend có thể truy cập registry nội bộ, Git repository và mạng sản xuất không?
- Cache được chia sẻ với job/nhóm nào? Có nguy cơ một build đọc dữ liệu của build khác không?
- Kết nối tới remote BuildKit có xác thực và mã hóa TLS đúng cách không?
- Builder có được cập nhật và ghi log/audit theo chính sách hay không?

Không gửi private key dưới dạng `ARG` hoặc `ENV` trong Dockerfile. Khi cần secret lúc build, dùng BuildKit secret mounts với phạm vi và thời hạn phù hợp; không coi việc chạy trong container là một ranh giới bảo mật đủ để xử lý mã build không tin cậy.

## 5. Hiểu `Platforms`: OS, kiến trúc và variant

Một platform Docker/OCI thông thường có dạng:

```text
os/architecture[/variant]
```

Ví dụ:

| Platform | Ý nghĩa |
| --- | --- |
| `linux/amd64` | Linux trên x86-64 |
| `linux/arm64` | Linux trên ARM 64-bit |
| `linux/arm/v7` | Linux trên ARM 32-bit, variant v7 |
| `linux/386` | Linux trên x86 32-bit |
| `windows/amd64` | Windows containers trên x86-64, với yêu cầu runtime Windows phù hợp |

**Nền tảng build khác nền tảng host:** Máy dev có thể chạy `linux/amd64`, nhưng builder remote có node ARM. Khi chạy image multi-platform ở runtime, Docker thường chọn manifest phù hợp host/OS và kiến trúc. Không phải Linux image tự chạy native trên Windows kernel hoặc Windows container tự chạy trên Linux kernel.

### 5.1. `Platforms` trong builder không phải là danh sách image đã được build

```bash
docker buildx ls
docker buildx inspect --bootstrap bx03-lab
```

Một builder có thể báo `linux/amd64, linux/arm64, linux/386, ...` dựa trên CPU host, emulators hoặc cấu hình node. Điều này chỉ nói rằng builder **có khả năng tiềm năng** xây dựng cho những nền tảng đó:

- Image `FROM` phải có manifest thích hợp hoặc một stage riêng phục vụ cross-compilation.
- Lệnh `RUN` cần thực thi được binary của kiến trúc mục tiêu nếu stage chạy trên target platform.
- Trình biên dịch và dependency phải có target tương ứng; việc Dockerfile chạy xong chưa chắc binary bên trong đúng kiến trúc.
- Exporter/registry/image store phải lưu được cấu trúc artifact mà lệnh yêu cầu.
- Build và test runtime phải được xác minh thực tế, nhất là ứng dụng có native libraries hoặc image từ bên thứ ba.

Khi xem `docker buildx inspect`, một dấu `*` ở **sau một platform** có thể đánh dấu platform được khai báo thủ công khi tạo node. Nó **khác** dấu `*` đặt sau **tên builder** trong `docker buildx ls`, vốn đánh dấu selected builder.

### 5.2. Multi-platform image là gì?

Một image đơn nền tảng thường có manifest trỏ đến cấu hình và các layers của một OS/architecture. Một **multi-platform image** có image index/manifest list trỏ đến nhiều manifests, mỗi manifest dành cho một platform. Khi push lên registry hỗ trợ chuẩn, người dùng có thể kéo cùng một tag và runtime chọn variant tương ứng.

```mermaid
flowchart TB
    TAG["registry.example/app:1.0"] --> IDX["OCI image index / manifest list"]
    IDX --> AMD["linux/amd64 manifest"]
    IDX --> ARM["linux/arm64 manifest"]
    AMD --> L1["Layers + config AMD64"]
    ARM --> L2["Layers + config ARM64"]
```

Chọn platform cụ thể khi build:

```bash
# Build đơn nền tảng:
docker buildx build --platform linux/amd64 -t local/demo:amd64 .

# Build nhiều nền tảng, cần exporter thích hợp:
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/team/demo:1.0 --push .
```

`registry.example.invalid` là **placeholder không thể push thực tế**. Lệnh multi-platform chỉ là cú pháp minh họa; muốn chạy phải có registry thật, quyền push, builder thực thi được các platform và Dockerfile phù hợp. Dùng `--push` cho phép phát hành index/manifest list lên registry, nhưng đòi kiểm soát tag, quyền registry và chính sách artifact.

### 5.3. Ba cách thực hiện build nhiều kiến trúc

1. **QEMU user-mode emulation:** builder thực thi một số binary của kiến trúc khác qua emulator. Dễ bắt đầu nếu đã cấu hình sẵn, nhưng các công việc biên dịch, nén/giải nén có thể chậm đáng kể so với native.
2. **Nhiều native nodes:** một builder có node `linux/amd64` và node `linux/arm64`, mỗi node chạy native phần việc tương ứng. Tốn công quản lý endpoint/worker và cache nhưng thường phù hợp với CI quy mô lớn.
3. **Cross-compilation:** dùng compiler trên nền tảng build để tạo binary cho kiến trúc đích; BuildKit cung cấp các build args tự động như `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`. Đây là lựa chọn mạnh khi toolchain hỗ trợ cross-compilation rõ ràng.

Với cross-compilation, Dockerfile nhiều stage có thể cố định stage build chạy trên `BUILDPLATFORM`, đồng thời cấu hình compiler xuất binary cho `TARGETOS`/`TARGETARCH`. **Không** chỉ đổi nhãn `--platform` rồi copy binary `amd64` vào image `arm64`; manifest đúng không cứu được một binary sai kiến trúc.

### 5.4. QEMU và `binfmt_misc`: kiểm tra trước, không tự sửa host

Trên Docker Desktop, Linux VM thường đã có hỗ trợ emulation phổ biến. Trên Docker Engine Linux độc lập, BuildKit chính thức có thể kèm QEMU user-mode executables, nhưng khả năng hoạt động thực tế phụ thuộc image BuildKit, kernel và cấu hình `binfmt_misc`.

Với Linux host có quyền phù hợp, có thể **đọc** đăng ký hiện có:

```bash
ls /proc/sys/fs/binfmt_misc/
cat /proc/sys/fs/binfmt_misc/status

# Nếu có entry QEMU, kiểm tra cờ F trong phần Flags.
cat /proc/sys/fs/binfmt_misc/qemu-aarch64
```

Tên file và sự tồn tại của entry phụ thuộc host; đừng kỳ vọng `qemu-aarch64` luôn có. Với Docker Desktop, đường dẫn nói trên phải được kiểm tra **trong Linux VM của Docker**, không phải giả định tồn tại trên Windows/macOS host.

Tài liệu Docker có hướng dẫn đăng ký QEMU bằng container **`--privileged`** trong những trường hợp cần thiết, nhưng đây là thao tác thay đổi cấu hình emulation cấp host. Không chạy lệnh privileged đăng ký toàn bộ kiến trúc mặc định trên máy dùng chung/CI/production. Hãy ưu tiên xác định môi trường hiện đã hỗ trợ, quản trị thay đổi và chọn builder native hoặc cross-compile khi thích hợp.

### 5.5. Build platform, target platform và `FROM --platform`

Các automatic build args có thể giúp tạo build theo kiến trúc đúng:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS builder
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/app ./cmd/app

FROM alpine:3.22
COPY --from=builder /out/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Đây là ví dụ kiến trúc, **chỉ build được khi context có dự án Go hợp lệ** (module, `./cmd/app`, source tương ứng) và target compiler/dependency phù hợp. `--platform=$BUILDPLATFORM` đặt stage Go chạy native trên builder; stage cuối không cố định platform, nên lấy base image theo target mà Buildx đang build. Lưu ý cgo hoặc native dependencies cần cấu hình toolchain riêng; chỉ đặt `GOOS`/`GOARCH` không bảo đảm mọi dự án Go cross-compile được.

Không ghim `FROM --platform=linux/amd64` cho **final runtime stage** của image muốn phát hành cả amd64 và arm64, trừ khi có chủ đích rất cụ thể: việc ghim sai có thể khiến output không phản ánh target mong muốn.

## 6. Quản lý vòng đời builder và cache đúng phạm vi

Khi cần BuildKit backend riêng để thử nghiệm hoặc xây dựng nhiều nền tảng, có thể tạo builder qua `docker-container` driver:

```bash
# Trước tiên kiểm tra tên có được sử dụng bởi builder khác chưa:
docker buildx ls

# Chỉ tạo mới nếu tên bx03-lab chưa tồn tại trên môi trường thử nghiệm.
docker buildx create --name bx03-lab --driver docker-container

# Khởi chạy BuildKit backend, có thể pull image và tạo BuildKit container.
docker buildx inspect bx03-lab --bootstrap
docker buildx ls
```

Do **không** dùng `--use`, builder mới không tự trở thành selected builder. Khi thực hiện các build trong bài này, truyền `--builder bx03-lab` để nhắm chính xác backend, tránh làm ảnh hưởng các job khác trên máy.

### 6.1. Những tài nguyên nào được tạo?

Driver `docker-container` thường sử dụng một container BuildKit và một Docker volume cho cache/state. Tên của chúng thường có tiền tố liên quan tới builder/node, nhưng **không nên hard-code tên resource** để dọn:

```bash
docker buildx inspect bx03-lab --bootstrap
docker ps -a --filter name=buildx_buildkit
docker volume ls --filter name=buildx_buildkit
```

`docker buildx inspect` hiển thị node/endpoint và driver; `docker ps`/`volume ls` là dữ liệu hỗ trợ trên daemon phù hợp. Với builder Kubernetes hoặc remote, không nhất thiết có container BuildKit tại Docker daemon cục bộ.

### 6.2. Xem dung lượng cache đúng builder

```bash
docker buildx du --builder bx03-lab
```

Lệnh này hiển thị thông tin dung lượng cache theo builder mà không xóa dữ liệu. Cache giúp các lần build sau nhanh hơn; xóa cache có thể tốn thêm network và thời gian biên dịch. Không dùng `docker buildx prune` như một bước “sửa lỗi chung” trên shared CI host nếu chưa nắm ảnh hưởng tới job khác và giới hạn dung lượng.

### 6.3. Dừng và xóa builder demo

```bash
# Chỉ dừng BuildKit backend của builder do bạn tạo:
docker buildx stop bx03-lab

# Khi chắc chắn không còn job nào dùng và không cần cache demo:
docker buildx rm bx03-lab

docker buildx ls
```

`docker buildx rm` xóa builder configuration và thường xóa cache/state cục bộ của builder theo driver. Với `docker-container`, có thể dùng tùy chọn `--keep-state` trong tình huống muốn giữ state để tạo lại builder sau đó, nhưng điều này khiến volume/cache vẫn chiếm dung lượng. Với remote builder, `buildx rm` chủ yếu gỡ cấu hình kết nối ở máy hiện tại, không mặc nhiên xóa remote daemon hoặc toàn bộ cache ở server.

**Không** gọi `docker buildx rm default`; default builder được Docker Engine quản lý. Không xóa builder do đội khác sở hữu chỉ vì nó đang `stopped`.

## 7. Kiểm tra output: `--load`, `--push` và build cache

Một lỗi thường gặp: `docker buildx build ...` báo thành công, nhưng `docker image ls` không thấy image hoặc `docker run image:tag` báo không tìm thấy. Đây có thể chỉ là **chọn exporter chưa đúng**.

| Trường hợp | Nơi kết quả build đi tới | Cách kiểm tra |
| --- | --- | --- |
| `docker` driver, build thông thường | Tự load vào Docker Engine image store | `docker image ls`, `docker image inspect` |
| `docker-container` không có output | Thường chỉ nằm trong BuildKit cache | Thông báo exporter trong output build, `docker buildx du` |
| `--load` | Import image vào Docker Engine image store | `docker image ls`, `docker run` |
| `--push` | Push image/manifest tới registry | `docker buildx imagetools inspect` trên reference registry |
| `--output type=oci,dest=...` | Xuất OCI image layout/archive theo exporter | Kiểm tra file/manifest bằng công cụ OCI phù hợp |
| Custom builder `default-load=true` | Có thể tự load kết quả mặc định ở các phiên bản hỗ trợ | Vẫn kiểm tra output và điều kiện platform/image store |

Ví dụ với một Dockerfile đã chuẩn bị trong thư mục hiện tại:

```bash
# Output single-platform được load vào Docker Engine cục bộ.
docker buildx build --builder bx03-lab \
  --load -t local/bx03-demo:1.0 .

# Sau build thành công:
docker image inspect local/bx03-demo:1.0
```

Không nên suy diễn `--load` luôn có thể import **mọi multi-platform index**. Docker image store kiểu **classic** không thể lưu multi-platform image index như containerd image store. Docker Desktop và các Docker Engine mới với containerd image store có thể hỗ trợ multi-platform image; các Engine nâng cấp từ bản cũ có thể vẫn dùng classic store. Driver, exporter và image store đều phải phù hợp.

Trong tài liệu hiện hành, Docker Desktop và Docker Engine **29.0+** thường dùng containerd image store mặc định khi cài mới, nhưng một máy đã upgrade có thể giữ kiểu store cũ. **Đừng quyết định từ số phiên bản đơn độc**; cần kiểm tra cấu hình Engine thực tế và thử export/load phù hợp.

### 7.1. Multi-platform output thường nên push lên registry

Lệnh minh họa dưới đây chỉ chạy sau khi đã chuẩn bị registry và có quyền push:

```bash
docker buildx build \
  --builder bx03-lab \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/myteam/demo:1.0 \
  --push .
```

Thay `registry.example.invalid/myteam/demo:1.0` bằng reference thật trước khi chạy. Khi có image đã được push:

```bash
docker buildx imagetools inspect <registry>/<repository>:<tag>
```

`imagetools inspect` đọc manifest/index **ở registry**, không thay thế kiểm tra image local qua `docker image inspect`. Cùng một tag có thể bị ghi đè, nên CI/release cần lưu digest để truy xuất artifact chính xác và áp dụng chính sách ký/provenance nếu cần.

### 7.2. Chọn output là một quyết định trong thiết kế CI

| Mục tiêu | Output nên cân nhắc |
| --- | --- |
| Dev muốn chạy thử ngay bằng `docker run` | `--load` và target platform phù hợp daemon |
| CI cần phát hành một tag cho AMD64 và ARM64 | `--push` tới registry hỗ trợ OCI index |
| Muốn trao đổi artifact qua file | OCI exporter hoặc tar exporter với kiểm tra format |
| Chỉ cần làm nóng cache | Có thể build không export image, nhưng phải khai báo rõ mục tiêu |
| Cần provenance/SBOM đi cùng image | Registry export và cấu hình attestations đúng, kiểm tra image store |

Nhớ phân biệt **image xuất ra** với **cache dùng để tăng tốc**. `--cache-to`/`--cache-from` và build cache của driver là cơ chế riêng; một tag image ở registry không tự chứng minh cache chính xác được chia sẻ cho tất cả CI runners.

## 8. Thực hành: kiểm tra builder và xác nhận image được tạo đúng platform

**Môi trường:** Docker Engine chạy Linux containers, Docker Buildx đã cài, có quyền tạo builder, có thể pull `alpine:3.22`. Các lệnh minh họa cho Linux shell Bash. Không thực hiện trên Docker daemon production hoặc builder CI dùng chung. Bài dùng các tên `bx03-lab` và `local/bx03-platform:1.0`; kiểm tra không trùng với tài nguyên hiện có.

### Bước 1 — Ghi nhận hiện trạng

```bash
docker version
docker buildx version
docker context show
docker buildx ls
docker buildx inspect
```

Hãy ghi lại selected builder, driver, node, endpoint và BuildKit version. Trường `Platforms` nếu xuất hiện được xem như khả năng công bố ban đầu, không phải kết quả benchmark.

### Bước 2 — Tạo builder riêng rồi bootstrap

Chỉ khi builder `bx03-lab` chưa tồn tại:

```bash
docker buildx create --name bx03-lab --driver docker-container
docker buildx inspect bx03-lab --bootstrap
docker buildx ls
```

Quan sát `Driver: docker-container`, `Status: running` và danh sách `Platforms` của node. Nếu bootstrap lỗi do thiếu registry/network/quyền, xem phần xử lý lỗi bên dưới; không chạy lệnh thay đổi cài đặt kernel/host ngay.

### Bước 3 — Tạo Dockerfile để quan sát hai platform arguments

Tạo một thư mục mới `bx03-demo/`, bên trong có file **`Dockerfile`**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
ARG BUILDPLATFORM
ARG TARGETPLATFORM
RUN printf 'build=%s\ntarget=%s\n' "$BUILDPLATFORM" "$TARGETPLATFORM" \
    > /platform-info.txt
CMD ["cat", "/platform-info.txt"]
```

`BUILDPLATFORM` và `TARGETPLATFORM` là build args tự động của BuildKit; chúng được **khai báo lại trong stage** để dùng trong lệnh `RUN`. Không cần cài compiler hay thư viện riêng, nên bài này tập trung vào khám phá builder và luồng output.

Trong thư mục cha của `bx03-demo/`:

```bash
docker buildx build \
  --builder bx03-lab \
  --progress=plain \
  --load \
  -t local/bx03-platform:1.0 \
  ./bx03-demo
```

`--load` là chủ đích của bài: image phải có mặt ở Docker Engine image store để có thể kiểm tra và chạy thử. Lệnh không truyền `--platform` nên chọn platform mặc định phù hợp builder/daemon; nếu môi trường có cấu hình đặc biệt, phải đọc output và inspect thực tế.

### Bước 4 — Kiểm chứng không chỉ dựa vào exit code build

```bash
docker image ls local/bx03-platform
docker image inspect local/bx03-platform:1.0 \
  --format 'Image platform: {{.Os}}/{{.Architecture}}'
docker run --rm local/bx03-platform:1.0
```

Kết quả container dự kiến gồm hai dòng `build=...` và `target=...`; chúng có thể là `linux/amd64` hoặc `linux/arm64` tùy môi trường. Việc image **chạy thành công** ở platform được chọn là bằng chứng mạnh hơn chỉ xem `Platforms` trong inspect, nhưng vẫn không chứng minh ứng dụng nghiệp vụ bất kỳ sẽ chạy đúng.

### Bước 5 — Kiểm tra backend và cache

```bash
docker buildx inspect bx03-lab
docker buildx du --builder bx03-lab
docker buildx ls
```

Ghi lại `Driver`, `Status`, `BuildKit`, `Platforms` và dung lượng cache. So sánh `docker image ls` với `docker buildx du`: cache và image store không phải cùng một danh sách artifact.

### Bước 6 (nâng cao, tùy chọn) — Thử hai nền tảng

Chỉ khi `inspect --bootstrap` cho thấy builder có khả năng phù hợp và bạn đã xác minh được QEMU/native workers, có thể thử xuất **OCI archive** cục bộ, không cần push registry:

```bash
docker buildx build \
  --builder bx03-lab \
  --platform linux/amd64,linux/arm64 \
  --output type=oci,dest=bx03-multi.oci.tar \
  --progress=plain \
  ./bx03-demo
```

Lệnh này sẽ tạo file OCI tar có thể lớn và cần đủ dung lượng. Với Dockerfile có `RUN` như bài thực hành, non-native platform phải có emulation hoặc node native phù hợp. Nếu builder chỉ có một platform hoặc QEMU không hoạt động, lỗi `exec format error`/`no match for platform` có thể là kết quả chẩn đoán hợp lệ; không bắt buộc sửa host để hoàn thành bài.

Nếu đã có registry thử nghiệm thật, có thể chọn `--push` thay cho OCI archive và xác minh manifest qua `docker buildx imagetools inspect`. Không chạy cả hai cách xuất artifact bừa bãi nếu không cần.

### Bước 7 — Dọn đúng tài nguyên thử nghiệm

```bash
# Chỉ xóa image đã tạo cho bài thực hành khi không còn cần.
docker image rm local/bx03-platform:1.0

# Chỉ xóa builder do bạn vừa tạo và không còn job sử dụng.
docker buildx rm bx03-lab
docker buildx ls
```

Xóa builder demo có thể loại cache/state thuộc builder đó, nên thực hiện **sau** khi ghi kết quả và chắc chắn không có người khác đang dùng. Nếu bước nâng cao đã xuất `bx03-multi.oci.tar`, quản lý hoặc xóa riêng file artifact demo khi không còn cần. Không dùng `docker system prune` để dọn bài; lệnh này ảnh hưởng nhiều image, container, networks và cache trên toàn daemon.

## 9. Xử lý sự cố khi builder hoặc platform không đáp ứng

Hầu hết lỗi Buildx cần xác định **vị trí phát sinh** trước: Docker CLI, Docker Engine/context, builder node, image `FROM`, bước `RUN`, platform emulator, exporter hay registry. Sửa nhầm lớp có thể làm thay đổi host mà không giải quyết được lỗi.

| Hiện tượng / thông báo | Khả năng nguyên nhân | Bước kiểm tra ưu tiên |
| --- | --- | --- |
| `docker: 'buildx' is not a docker command` | Thiếu plugin Buildx hoặc CLI không tìm thấy plugin | `docker --version`, `docker buildx version`, cài đúng plugin theo hệ điều hành |
| Không có phần Server từ `docker version` | Docker daemon chưa chạy, sai socket, thiếu quyền hoặc context sai | `docker context show`, `docker version`, service/socket permissions |
| Builder mong muốn không xuất hiện | Chưa tạo, sai tên, context/profile khác hoặc builder bị xóa | `docker buildx ls`, kiểm tra `BUILDX_BUILDER` |
| `builder ... is not running` | Backend `docker-container` chưa bootstrap hoặc đã dừng | `docker buildx inspect <name> --bootstrap`, kiểm tra container BuildKit |
| Bootstrap lỗi khi pull `moby/buildkit` | Network, registry/proxy, DNS, CA/trust hoặc disk | Kiểm tra daemon logs, DNS, proxy, disk, credential |
| Build dùng driver `docker` dù đã `buildx use` custom | Lệnh `docker build` theo mặc định sử dụng default builder | Chạy `docker buildx build --builder <name>` |
| Build báo thành công nhưng image local không thấy | Custom driver không auto-load output | Kiểm tra `--load`, `--push`, `--output`, `docker image ls` |
| `multiple platforms feature is currently not supported ...` | Builder/driver hoặc image store/exporter không hỗ trợ yêu cầu | `buildx ls`, `inspect`, driver và containerd image store |
| `no match for platform in manifest` | Base image không có variant yêu cầu | Kiểm tra manifest của image ở registry, đổi base image |
| `exec format error` trong bước `RUN` | Binary chạy sai kiến trúc, thiếu emulator/native node | Kiểm tra `FROM --platform`, QEMU/binfmt, toolchain |
| Build thành công nhưng binary runtime `exec format error` | Binary copy sang image cuối bị biên dịch sai target | Kiểm tra output `file`/build args/kiến trúc image, test runtime |
| `linux/arm64` có trong inspect nhưng build vẫn lỗi | Nền tảng được công bố không chứng minh đầy đủ toolchain/emulation | Build tối thiểu cho arm64, xem `--progress=plain` |
| `unauthorized` hoặc `denied` khi `--push` | Sai registry, chưa login, thiếu quyền repository | `docker login` theo chính sách, kiểm tra URL và ACL |
| Multi-arch image không load local được | Classic image store không giữ index, exporter không phù hợp | Dùng `--push`, OCI archive hoặc containerd image store |
| Builder chậm/đầy disk | Cache quá lớn, GC policy, CPU/memory/network hạn chế | `docker buildx du --builder <name>`, host metrics và driver opts |
| Build lúc thành công lúc lỗi trên remote | Node không đồng nhất, network hoặc registry/rate limit | Kiểm tra từng node/endpoint, log BuildKit và timestamp |

### 9.1. Quy trình điều tra từng lớp

```mermaid
flowchart TD
    A["Buildx thất bại hoặc output sai"] --> B["docker version + context + buildx version"]
    B --> C{"Docker Engine/CLI<br/>hoạt động?"}
    C -- "Không" --> D["Sửa daemon, quyền, context, plugin"]
    C -- "Có" --> E["docker buildx ls + inspect"]
    E --> F{"Builder/node<br/>đang chạy?"}
    F -- "Không" --> G["Bootstrap có kiểm soát,<br/>kiểm tra logs/network"]
    F -- "Có" --> H{"Platform và image<br/>FROM phù hợp?"}
    H -- "Không" --> I["Chọn native/QEMU/cross-compile,<br/>xem manifest base image"]
    H -- "Có" --> J["Build --progress=plain<br/>với --load / --push"]
    J --> K{"Build thành công,<br/>artifact xác minh được?"}
    K -- "Không" --> L["Kiểm tra exporter, registry,<br/>image store và artifact"]
    K -- "Có" --> M["Kiểm thử runtime, scan,<br/>ghi digest và kết luận"]
```

Trong sự cố ảnh hưởng production, tránh dùng các lệnh dọn mạnh (`docker system prune -a`, xóa volumes, gỡ builder shared) để “thử cho sạch” trước khi ghi nhận bằng chứng và phạm vi tài nguyên.

### 9.2. Lệnh quan sát ít gây tác động

```bash
docker context show
docker version
docker buildx version
docker buildx ls
docker buildx inspect <builder-name>
docker buildx du --builder <builder-name>
docker system df
```

Chỉ sử dụng `<builder-name>` như placeholder trong tài liệu; khi thực hành thay bằng builder có thật. `docker buildx inspect --bootstrap` **không thuộc nhóm chỉ đọc hoàn toàn**, vì có thể khởi động backend BuildKit.

### 9.3. Xem log của container BuildKit khi dùng `docker-container`

Trước tiên xác định node và backend thực tế từ `docker buildx inspect` rồi tìm container BuildKit tương ứng. Với builder demo có một node:

```bash
docker ps -a --filter name=buildx_buildkit_bx03-lab

# Chỉ khi đúng tên container đã được xác nhận:
docker logs --tail 200 buildx_buildkit_bx03-lab0
```

Tên container minh họa tuân theo quy ước phổ biến của Buildx; có thể khác ở phiên bản/driver khác. Với remote/Kubernetes, log thuộc phía BuildKit service hoặc pod, không phải Docker daemon cục bộ.

Nếu lỗi là **cạn RAM hoặc CPU** của builder, cần kiểm tra resource limits của BuildKit container hoặc pod, disk và tỷ lệ build song song. Đừng nhầm giới hạn của builder backend với resource constraints dành cho **container ứng dụng** ở runtime.

## 10. Checklist kiểm tra builder trước khi phát hành nhiều nền tảng

Đối với CI/CD, kết quả mong muốn thường là một **OCI image index** có các architecture đúng, được push lên registry và có thể triển khai cho cả x86-64/ARM64. Trước khi phát hành, kiểm tra:

| Nhóm | Cần xác minh | Bằng chứng nên lưu |
| --- | --- | --- |
| CLI và Engine | Phiên bản Docker/Buildx, Docker context và daemon đích | `docker version`, `buildx version`, context |
| Builder | Tên, driver, endpoint, node, BuildKit version | `docker buildx ls`, `inspect --bootstrap` khi được phép |
| Platforms | Target list, native/QEMU/cross-compile, base image variants | `inspect`, manifest base, kết quả build thử |
| Resource | CPU/RAM/disk/network của builder backend | Host metrics, log, GC/cache config |
| Source | Commit, Dockerfile, lockfiles, `.dockerignore` | Commit SHA, review và test |
| Supply chain | Base digest, SBOM, provenance, secret handling | Artifact metadata, scan, chính sách chữ ký |
| Cache | Scope, backend, độ tin cậy, giới hạn dung lượng | Cache exporter/config, `buildx du` |
| Output | `--push`/`--load`, registry, image store | Digest image và manifest/index |
| Runtime | Test trên đúng architecture/OS và môi trường đại diện | Test logs, status, health/latency |
| Rollback | Tag/digest cũ, config/DB migration liên quan | Release manifest và phương án rollback |

### 10.1. Bảo mật ranh giới builder

Build là quá trình có thể thực thi lệnh `RUN`, tải dependency và truy cập nguồn code. Một Dockerfile không đáng tin có thể cố tình gửi dữ liệu ra ngoài hoặc lấy secret được cấp quá rộng. Vì vậy:

- Dùng builder được phân quyền, tách môi trường code không tin cậy khỏi mạng/secret production.
- Pin và cập nhật base images, BuildKit backend, Dockerfile frontend và các tools quan trọng theo quy trình.
- Cấp secret qua BuildKit secret mount hoặc SSH mount với quyền hạn hẹp, không đưa token thẳng vào `ARG`, `ENV`, log hoặc file Dockerfile.
- Cân nhắc build provenance/SBOM và registry digest; kiểm chứng artifact sau khi push.
- Quản lý remote builder endpoint, TLS, identity, network egress, cache isolation và retention.
- Không cấp `--privileged` cho builder hay container đăng ký emulation chỉ vì platform được công bố nhưng bài build cụ thể đang lỗi.

**Một điểm quan trọng về attestations:** BuildKit có thể tạo metadata như provenance/SBOM khi được yêu cầu, nhưng **nơi lưu image** phải có khả năng lưu các manifests liên quan. Việc push image lên registry phù hợp thường giữ các attestations; nếu load local qua image store kiểu classic, khả năng giữ metadata này có thể khác. Cần kiểm tra thực tế thay vì cho rằng lệnh build thành công đồng nghĩa SBOM đã được lưu cùng image.

### 10.2. Độ tin cậy và hiệu năng đa kiến trúc

Không có đảm bảo QEMU luôn nhanh hoặc tương thích với mọi binary. Những workloads build có compiler native, JNI, OpenSSL assembly, Python wheel với extension C, hoặc các công cụ phụ thuộc CPU instructions cần test riêng. Nếu throughput CI thấp:

1. Đo thời gian các bước build và cache hit/miss qua `--progress=plain` hoặc build records được hệ thống hỗ trợ.
2. Xác định stage nào đang chạy dưới QEMU và có thể chuyển sang cross-compilation.
3. Xem xét native worker cho kiến trúc chịu tải cao.
4. Tránh rebuild dependency không thay đổi, quản lý `.dockerignore`, cache mounts và cache exporter.
5. Bảo vệ tính đúng của artifact trước khi tối ưu tốc độ; một binary sai target có thể được build rất nhanh nhưng không sử dụng được.

## 11. Bài tập tổng hợp và tự đánh giá

### Bài tập A — Đọc `docker buildx ls`

Giả sử thấy:

```text
NAME/NODE          DRIVER/ENDPOINT    STATUS   BUILDKIT    PLATFORMS
default            docker
  default          desktop-linux      running  v0.xx.x     linux/amd64
build-arm *        docker-container
  build-arm0       node-arm           running  v0.xx.x     linux/arm64, linux/amd64
```

Trả lời:

1. Builder đang được **Buildx chọn mặc định** là gì?
2. Builder nào dùng BuildKit tích hợp Docker Engine?
3. `build-arm0` là builder hay node?
4. Nếu chạy `docker build .` không chỉ định builder, lệnh mặc định chọn backend nào?
5. Những kết quả nào **chưa đủ** để khẳng định image `linux/amd64` chạy đúng trên ARM host?

Gợi ý: dấu `*` sau `build-arm` biểu thị selected builder; dòng `build-arm0` là node; `docker build` mặc định dùng builder của Docker Engine trừ khi override. Danh sách platforms không thay thế test build/runtime thực tế.

### Bài tập B — Chọn driver

Đề xuất driver theo các trường hợp:

- Máy cá nhân chỉ cần build và chạy image Linux native ngay trên cùng Docker Engine.
- CI cần tùy chỉnh BuildKit version, xuất registry cache và phát hành multi-platform image.
- Tổ chức đã có Kubernetes cluster và muốn cấp phát build workers theo hạ tầng đó.
- Tổ chức có BuildKit daemon riêng ở mạng nội bộ và muốn client kết nối tới nó.
- Doanh nghiệp muốn dùng dịch vụ build được quản lý và chia sẻ cache giữa runners.

Đánh giá quyết định trên **chức năng, quyền và chi phí**, không chỉ tốc độ. Ví dụ `docker-container` là lựa chọn thường gặp cho CI riêng, nhưng yêu cầu đúng output (`--push`/`--load`) và quản lý cache/backend.

### Bài tập C — Chẩn đoán image “không xuất hiện”

Một job chạy:

```bash
docker buildx build --builder bx03-lab \
  -t local/myapp:test .
docker image ls local/myapp
```

Lệnh build thành công nhưng không thấy tag trong local images. Hãy giải thích vì sao kết quả có thể chỉ nằm trong cache của `docker-container` driver và sửa lệnh theo hai mục tiêu: `--load` để test local hoặc `--push` để phát hành lên registry thực.

### Bài tập D — Kiểm tra build đa nền tảng

Một builder có `Platforms: linux/amd64, linux/arm64`. Khi build cho arm64, bước `RUN` lỗi `exec format error`.

Hãy giải thích ít nhất ba nguyên nhân có thể có: QEMU/binfmt không hoạt động, image `FROM`/binary có sai platform, hoặc Dockerfile/cross compiler đã xuất binary cho kiến trúc khác. Đề xuất đường kiểm tra từ `inspect --bootstrap`, manifests image cơ sở, `--progress=plain`, tới thử native node hoặc sửa toolchain. Không kết luận rằng chỉ cần thêm `--platform` là đủ.

### Bảng tiêu chí hoàn thành

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Hiểu các lớp build | Phân biệt Buildx CLI, BuildKit backend, builder, node và driver |
| Chọn đúng backend | Đọc đúng builder được chọn và endpoint thực tế |
| Kiểm tra trạng thái | Biết khi nào `inspect --bootstrap` có tác dụng phụ |
| Chọn driver | Giải thích được trade-off `docker` vs `docker-container` và các driver khác |
| Đọc platforms | Phân biệt platform được công bố với khả năng build/runtime thật |
| Nhận biết QEMU | Không tự thay đổi host bằng privileged binfmt khi chưa được phép |
| Xuất artifact | Biết vì sao custom builder cần `--load` hoặc `--push` |
| Phát hành | Kiểm tra manifest, digest, provenance và runtime platform |
| Dọn dẹp | Chỉ xóa builder/cache của lab, không đụng tài nguyên chia sẻ |

## 12. Kết luận

`docker buildx ls` trả lời builder nào được chọn, dùng driver gì và node nào đang hoạt động. `docker buildx inspect --bootstrap` giúp kiểm tra sâu backend và các nền tảng mà node công bố, nhưng có thể khởi động BuildKit. Để khẳng định một nền tảng thực sự được hỗ trợ, cần **build và kiểm thử artifact thực tế** với đúng image cơ sở, compiler, emulator/native worker và cách xuất phù hợp.

Trong môi trường phát triển nhỏ, `docker` driver thường đáp ứng đủ nhu cầu build native và load image. Khi cần cache linh hoạt, CI tách biệt, multi-platform hoặc backend tùy chỉnh, có thể chọn `docker-container`, `kubernetes`, `remote` hay `cloud` tùy yêu cầu. Việc chọn builder là quyết định **về hạ tầng build và chuỗi cung ứng**, không chỉ là chọn một tùy chọn CLI.

## Tài liệu tham khảo

- [Docker Docs — Builders](https://docs.docker.com/build/builders/): BuildKit builder, selected builder, context và khác biệt giữa `docker build`/`docker buildx build`.
- [Docker Docs — Manage builders](https://docs.docker.com/build/builders/manage/): create, list, inspect, bootstrap, disk usage và remove.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): `docker`, `docker-container`, `cloud`, `kubernetes` và `remote`, khác biệt về cache/output.
- [Docker Docs — Docker driver](https://docs.docker.com/build/builders/drivers/docker/) và [Docker container driver](https://docs.docker.com/build/builders/drivers/docker-container/): cấu hình backend và local image loading.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image index, QEMU, native nodes, cross-compilation và image store.
- [Docker Docs — `docker buildx ls`](https://docs.docker.com/reference/cli/docker/buildx/ls/): builder/node/driver/platform listing.
- [Docker Docs — `docker buildx inspect`](https://docs.docker.com/reference/cli/docker/buildx/inspect/): các field và `--bootstrap`.
- [Docker Docs — `docker buildx create`](https://docs.docker.com/reference/cli/docker/buildx/create/): driver và node creation.
- [Docker Docs — `docker buildx build`](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, exporter, progress, cache và build args.
- [Docker Docs — `docker buildx imagetools inspect`](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xác minh manifests ở registry.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): metadata provenance/SBOM và hỗ trợ của image store.
