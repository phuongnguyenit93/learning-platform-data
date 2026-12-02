# Khác biệt giữa Docker Engine và Docker Desktop

Khi mới học Docker, người dùng thường cài **Docker Desktop** trên laptop Windows hoặc macOS, mở giao diện ứng dụng rồi chạy `docker build`, `docker run` trong terminal. Đến khi triển khai lên một máy chủ Linux, họ lại thấy hệ thống chỉ cài **Docker Engine** mà không có giao diện Docker Desktop. Cả hai nơi vẫn dùng gần như cùng bộ lệnh Docker. Điều này dễ tạo ấn tượng rằng Docker Engine và Docker Desktop là hai tên gọi của cùng một sản phẩm.

Thực tế, **Docker Engine là nền tảng máy chủ để tạo và quản lý container**, còn **Docker Desktop là ứng dụng cung cấp môi trường Docker dành cho máy phát triển**, bao gồm Docker Engine được quản lý cùng giao diện và các tiện ích tích hợp. Hiểu khác biệt này giúp giải thích vì sao cùng một lệnh có thể chạy trên laptop và server nhưng vị trí daemon, filesystem, mạng, giới hạn tài nguyên và cách xử lý lỗi lại khác nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả thành phần chính của Docker Engine và đường đi từ lệnh `docker` đến container.
- Giải thích Docker Desktop quản lý Docker Engine, máy ảo hoặc backend như thế nào trên Linux, Windows và macOS.
- So sánh hai sản phẩm theo mục đích sử dụng, cài đặt, giao diện, mạng, lưu trữ, tài nguyên, cập nhật và điều kiện vận hành.
- Dùng `docker context`, `docker version` và `docker info` để xác định Docker CLI đang kết nối tới daemon nào.
- Lựa chọn môi trường Docker phù hợp cho máy cá nhân, CI và máy chủ, đồng thời nhận diện các tình huống có thể làm sai lệch kết quả kiểm thử so với production.

## 1. Docker Engine là gì?

**Docker Engine** là công nghệ client–server phục vụ việc build, tạo, chạy và quản lý container. Những thành phần quan trọng gồm:

1. **Docker daemon (`dockerd`):** tiến trình máy chủ tiếp nhận yêu cầu qua Docker API, quản lý image, container, network và volume, phối hợp các thành phần runtime.
2. **Docker Engine API:** giao diện để công cụ khác gửi lệnh đến daemon, thường qua Unix socket `/var/run/docker.sock` trên Linux hoặc qua các endpoint được cấu hình khác.
3. **Docker CLI (`docker`):** công cụ dòng lệnh gửi yêu cầu qua API. CLI là chương trình khách; nơi thực sự thực hiện `docker run` là daemon mà CLI kết nối tới.
4. **Container runtime:** Docker Engine sử dụng các thành phần như `containerd` và OCI runtime (thường là `runc` trong môi trường Linux) để quản lý vòng đời container ở mức thấp hơn.

Quy trình đơn giản khi chạy một image:

```mermaid
flowchart LR
    U["Người dùng"] --> C["Docker CLI"]
    C -->|"Engine API"| D["dockerd"]
    D --> M["Image / network / volume"]
    D --> T["containerd + OCI runtime"]
    T --> K["Linux kernel: namespaces, cgroups"]
    K --> R["Container"]
```

Docker CLI **không bắt buộc nằm trên cùng máy** với daemon: thông qua context và endpoint đã được cấp quyền, CLI có thể điều khiển Docker Engine trên một máy chủ từ xa. Vì vậy, việc terminal của bạn có lệnh `docker` không chứng minh rằng Docker Engine đang chạy trực tiếp trên hệ điều hành của terminal đó.

Trên một máy Linux chạy Linux container, Docker Engine có thể sử dụng trực tiếp kernel Linux của host. Các container chia sẻ kernel này và được cách ly bằng những cơ chế của kernel, thay vì mỗi container phải khởi động một kernel riêng như máy ảo truyền thống.

> **Phân biệt:** Docker Engine không chỉ là tệp thực thi `docker`; CLI là một thành phần gửi yêu cầu đến dịch vụ Docker Engine. Các plugin như Docker Compose và Buildx mở rộng workflow của CLI, và có thể được cài đặt, cập nhật riêng tùy cách phân phối.

## 2. Docker Desktop là gì?

**Docker Desktop** là ứng dụng cài trên **Windows, macOS hoặc Linux**, hướng tới môi trường phát triển. Nó cung cấp bộ công cụ và dịch vụ Docker được cấu hình sẵn, giao diện đồ họa để quan sát container/image/volume và các chức năng quản lý, tích hợp với hệ điều hành.

Đối với việc chạy **Linux container**, Docker cần kernel Linux. Vì vậy:

- **Trên macOS:** Docker Desktop chạy Linux container bên trong một môi trường Linux ảo hóa được ứng dụng quản lý. macOS không trực tiếp cung cấp Linux kernel cho container.
- **Trên Windows:** Docker Desktop thường dùng backend **WSL 2** để chạy Linux container, hoặc cấu hình backend khác khi được hỗ trợ. Với chế độ Windows container trên cấu hình Windows được hỗ trợ, Docker sử dụng nền tảng container Windows, có yêu cầu tương thích riêng.
- **Trên Linux:** Docker Desktop cũng dùng một máy ảo Linux do ứng dụng quản lý. Đây là môi trường khác với việc cài Docker Engine trực tiếp trên cùng máy Linux; hai daemon có thể có image, volume và container riêng.

Docker Desktop thường cung cấp sẵn Docker CLI, Compose, Buildx và công cụ quản lý liên quan. Người dùng có thể bật thêm những khả năng tùy chọn nếu được phiên bản và nền tảng hỗ trợ. **BuildKit và Docker Compose không phải công nghệ độc quyền của Docker Desktop**: chúng cũng dùng được với Docker Engine trên server hoặc trong CI khi được cài đặt/cấu hình phù hợp.

### Hai kiến trúc thường gặp

```mermaid
flowchart TB
    subgraph Native["Máy Linux cài Docker Engine trực tiếp"]
      NCLI["Docker CLI"] --> NAPI["Docker Engine API"]
      NAPI --> ND["dockerd + containerd / runtime"]
      ND --> NK["Kernel Linux của host"]
      NK --> NC["Linux container"]
    end

    subgraph Desktop["Máy phát triển dùng Docker Desktop để chạy Linux container"]
      GUI["Docker Desktop GUI / Settings"] --> VM["Môi trường Linux do Desktop quản lý"]
      DCLI["Docker CLI + Compose / Buildx"] --> DAPI["Context và Docker API endpoint"]
      DAPI --> VM
      VM --> DD["Docker Engine + container runtime"]
      DD --> DK["Kernel Linux trong VM"]
      DK --> DC["Linux container"]
    end
```

Sơ đồ là mô hình khái quát, không biểu diễn mọi chi tiết triển khai cho từng hệ điều hành hoặc phiên bản. Điểm cốt lõi là **Docker Desktop cung cấp và quản lý một môi trường chạy Docker Engine**, trong khi một bản cài Docker Engine độc lập cho phép người vận hành quản lý daemon trực tiếp.

## 3. Bảng so sánh Docker Engine và Docker Desktop

| Tiêu chí | Docker Engine độc lập | Docker Desktop |
| --- | --- | --- |
| Bản chất | Nền tảng daemon/API/runtime để chạy container | Ứng dụng tích hợp môi trường Docker phục vụ phát triển |
| Mục tiêu sử dụng thường gặp | Server Linux, máy CI, host chạy dịch vụ | Laptop và workstation của lập trình viên |
| Giao diện | Chủ yếu API/CLI, có thể dùng công cụ khác để quản lý | Có GUI cùng CLI/API |
| Linux container trên máy Linux | Thường chạy trực tiếp với kernel host | Chạy trong môi trường Linux ảo hóa do Desktop quản lý |
| Linux container trên macOS | Cần kernel Linux qua máy ảo hoặc host Linux từ xa | Desktop cung cấp và quản lý backend Linux ảo hóa |
| Linux container trên Windows | Cần nền tảng có kernel Linux phù hợp | Thường tích hợp WSL 2 hoặc backend được hỗ trợ |
| Cách truy cập daemon | Socket hoặc endpoint được cấu hình | Context/endpoint gắn với môi trường Desktop |
| Build image | Hỗ trợ build; BuildKit/Buildx tùy cấu hình và thành phần cài đặt | Tích hợp công cụ build và quản lý thuận tiện |
| Docker Compose | Dùng được khi có plugin Compose | Thường được cung cấp cùng ứng dụng |
| Image, container, volume | Nằm trong kho lưu trữ của daemon đang chọn | Nằm trong môi trường lưu trữ của daemon Desktop |
| Truy cập file từ host | Bind mount theo đường dẫn mà **daemon** thấy | Cần cơ chế chia sẻ/chuyển tiếp đường dẫn vào backend/VM |
| Giới hạn tài nguyên | Từ kernel/cgroup và giới hạn trên container; tài nguyên host do người vận hành quản lý | Thêm giới hạn và chi phí tài nguyên của VM/backend nếu có |
| Vận hành/cập nhật | Người quản trị quản lý service, gói, cấu hình, nâng cấp | Ứng dụng quản lý phần lớn vòng đời môi trường Docker |
| Giấy phép | Docker Engine có phân phối mã nguồn mở; kiểm tra điều khoản gói sử dụng thực tế | Docker Desktop có điều khoản cấp phép riêng; cần kiểm tra chính sách áp dụng hiện hành |
| Triển khai production | Phù hợp cho host/worker được vận hành có kiểm soát | Chủ yếu phục vụ môi trường phát triển, không phải nền tảng thay thế việc quản trị server |

Bảng mô tả cách dùng phổ biến. **Docker Engine không đồng nghĩa với “chỉ chạy trên Linux” trong mọi trường hợp**: Docker cũng có công nghệ và daemon cho Windows container với đặc điểm khác Linux container. Đối với phần lớn ví dụ học Dockerfile/Compose chạy Linux image, nên tập trung phân biệt **Linux Engine trên host Linux** với **Linux Engine được Docker Desktop quản lý trong môi trường ảo hóa**.

## 4. Vì sao cùng lệnh Docker nhưng hành vi có thể khác?

Giả sử hai lập trình viên cùng chạy:

```bash
docker run --rm alpine:3.21 uname -s
```

Trên máy có quyền kéo image từ registry, lệnh thường in ra `Linux` ở cả hai trường hợp:

- Trên Ubuntu cài Docker Engine trực tiếp, container dùng Linux kernel của host Ubuntu.
- Trên macOS dùng Docker Desktop, container dùng Linux kernel bên trong VM của Docker Desktop.

Cú pháp và kết quả quan sát có thể giống nhau, nhưng **nơi container thực sự chạy khác nhau**. Kéo theo những khác biệt thực tế sau.

### 4.1. Mạng và cổng

Lệnh:

```bash
docker run --rm -p 127.0.0.1:8080:80 nginx:stable-alpine
```

công bố cổng 80 của container ra cổng 8080 trên giao diện loopback của máy phát triển. Trên Docker Engine Linux trực tiếp, Docker thiết lập mạng container với kernel Linux của host. Trên Docker Desktop, ứng dụng còn xử lý việc chuyển tiếp kết nối qua ranh giới host và môi trường Linux bên trong.

Các vấn đề thường gặp:

- `localhost` **bên trong container** trỏ đến chính container đó; không tự trỏ đến máy host hoặc container khác.
- Trên Docker Desktop, tên `host.docker.internal` thường được cung cấp để container kết nối đến dịch vụ trên máy host. Với Docker Engine Linux độc lập, tên này không phải lúc nào cũng tự tồn tại; một cách cấu hình có thể dùng là `--add-host=host.docker.internal:host-gateway` nếu Engine hỗ trợ.
- Địa chỉ IP nội bộ của container hay VM không nên được mặc định là truy cập trực tiếp được từ host trên mọi nền tảng. Dùng ánh xạ cổng, DNS của network Docker và cấu hình firewall thích hợp.
- Chế độ mạng `host` có mức hỗ trợ và hành vi phụ thuộc nền tảng, phiên bản và cấu hình Desktop. Không mặc định rằng một cấu hình mạng trên Linux Engine sẽ hoạt động y hệt trên mọi laptop.

### 4.2. Bind mount và volume

Ví dụ Compose:

```yaml
services:
  app:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./public:/usr/share/nginx/html:ro
```

Với **bind mount** `./public`, Docker phải tìm được dữ liệu trên host để container đọc. Với Docker Engine Linux chạy trực tiếp, dữ liệu thường được gắn từ filesystem của máy đang chạy daemon. Với Docker Desktop, ứng dụng cần chia sẻ/chuyển tiếp file từ Windows/macOS/Linux host vào môi trường VM hoặc backend mà daemon đang sử dụng.

Hệ quả:

- Hiệu năng đọc/ghi nhiều file nhỏ từ bind mount có thể khác nhau giữa Linux Engine trực tiếp và Docker Desktop.
- Quyền file, chủ sở hữu, dấu phân biệt chữ hoa/chữ thường, symlink và quy tắc đường dẫn có thể gây lỗi khi chuyển dự án giữa hệ điều hành.
- **Named volume** là vùng dữ liệu do Docker quản lý. Nó thường nằm trong kho lưu trữ của daemon; trên Desktop, dữ liệu thuộc môi trường Docker Desktop, không phải một thư mục thông thường tự nhìn thấy từ host.
- Khi dùng **Docker Engine từ xa**, bind mount do daemon từ xa xử lý. Đường dẫn tồn tại trên laptop chạy CLI chưa chắc tồn tại trên server đang chạy container.

Không nên coi volume là một phần của image: kéo lại image sẽ không tự mang theo dữ liệu database và file người dùng trong volume.

### 4.3. CPU, RAM, disk và kiến trúc máy

Docker Engine Linux chạy trực tiếp khai thác tài nguyên host và cho phép đặt giới hạn trên container, ví dụ:

```bash
docker run --rm --memory=256m --cpus=1 alpine:3.21 sh -c 'echo ready'
```

Docker Desktop còn có chi phí và hạn mức của backend Linux ảo hóa. Khi container bị thiếu bộ nhớ hoặc đĩa trên laptop, cần xem **cả** cấu hình giới hạn container **và** tài nguyên mà Desktop/backend đang được phép sử dụng. Trên Windows với WSL 2, một số giới hạn do cấu hình WSL quản lý; vị trí điều chỉnh phụ thuộc backend và phiên bản.

Kiến trúc CPU cũng quan trọng: máy macOS ARM64 không nhất thiết chạy image chỉ hỗ trợ `linux/amd64` với hiệu năng hay độ tương thích giống máy Linux x86_64. Image đa nền tảng có thể có các biến thể riêng cho từng kiến trúc. Cùng một **digest của image index** đa nền tảng có thể dẫn đến việc kéo các manifest/image tương ứng cho từng nền tảng; nếu cần đối chiếu byte-by-byte, phải xác định chính xác biến thể nền tảng đang dùng.

### 4.4. Hệ điều hành host và container

Linux container dùng các tính năng kernel Linux. Vì vậy:

- Cài Docker Desktop trên Windows/macOS không biến Windows kernel hay macOS kernel thành Linux kernel.
- Image Linux không mặc định chạy như Windows container và ngược lại.
- Windows container có base image, runtime và yêu cầu tương thích phiên bản hệ điều hành riêng; một số hệ thống Windows có khả năng chuyển giữa các chế độ container khi được hỗ trợ.
- Những ứng dụng phụ thuộc kernel module, eBPF, thiết bị ngoại vi, driver GPU hay tính năng bảo mật đặc biệt cần kiểm tra kỹ môi trường thực tế. Laptop chạy Docker Desktop có thể khác production Linux dù cùng image ứng dụng.

## 5. Docker context: xác định CLI đang điều khiển daemon nào

Vấn đề dễ gây nhầm lẫn nhất là có **nhiều Docker daemon** nhưng chỉ có một lệnh `docker` trong terminal. Docker CLI dùng **context** để lưu thông tin endpoint và thiết lập kết nối.

Kiểm tra theo thứ tự:

```bash
docker context ls
docker context show
docker version
docker info
```

Giải thích:

| Lệnh | Bạn cần xem |
| --- | --- |
| `docker context ls` | Các context đang có; dấu `*` đánh dấu context được chọn |
| `docker context show` | Tên context hiện hành |
| `docker version` | Thông tin **Client** và **Server**; lỗi ở phần Server thường nghĩa là không kết nối được daemon |
| `docker info` | Hệ điều hành của daemon, số container/image, storage driver, thông tin runtime và cấu hình thực tế |

Ví dụ trên laptop có Docker Desktop, context do ứng dụng tạo **thường** mang tên `desktop-linux`. Trên Linux dùng Docker Engine trực tiếp, context mặc định **thường** mang tên `default` và dùng Unix socket. Tên context chỉ là tên cấu hình: hãy kiểm tra endpoint/`docker info` trước khi kết luận nó nằm trên máy nào.

Có thể chuyển context đã cấu hình:

```bash
docker context use desktop-linux
docker ps
```

Lệnh trên là **ví dụ**, chỉ dùng khi `desktop-linux` thực sự xuất hiện trong `docker context ls`. Nếu máy chỉ có context `default`, không cần tạo `desktop-linux` để làm theo.

**Điểm cần kiểm tra thêm:** các biến như `DOCKER_HOST` hoặc `DOCKER_CONTEXT` và tùy chọn `--context` trên từng lệnh có thể làm thay đổi daemon đích. Khi gặp tình huống “không thấy container vừa tạo”, hãy đối chiếu context và endpoint giữa các terminal hoặc IDE. Một daemon khác có kho image, container, network và volume khác; chuyển context **không** đồng bộ dữ liệu giữa các daemon.

### Thí nghiệm quan sát

1. Ghi nhận `docker context show` và `docker info` ở môi trường đang dùng.
2. Chạy `docker run --rm hello-world` (cần truy cập registry lần đầu nếu image chưa có).
3. Xem image bằng `docker image ls`.
4. Nếu có một context thứ hai hợp lệ, chuyển sang đó rồi chạy lại `docker image ls`. Danh sách có thể khác vì mỗi daemon quản lý kho image riêng.
5. Chuyển về context ban đầu.

Không chuyển context tùy tiện trên máy đang làm việc với production. Trước thao tác tạo, xóa, chạy container hoặc image, nên xác nhận daemon đích.

## 6. Chọn Docker Engine hay Docker Desktop trong từng tình huống

### Máy cá nhân Windows hoặc macOS

Docker Desktop thường là lựa chọn thuận tiện cho việc học và phát triển Linux container. Nó cung cấp backend Linux, tích hợp với máy host, CLI/Compose/Buildx và giao diện quản lý. Người dùng vẫn phải hiểu VM/backend khi sửa lỗi mạng, mount hoặc tài nguyên.

Nếu dùng Docker Engine **từ xa** qua SSH/TLS hoặc một VM Linux tự quản lý, có thể không cần Docker Desktop, nhưng phải tự vận hành môi trường và bảo vệ endpoint.

### Máy cá nhân Linux

Có hai cách dùng phổ biến:

- **Docker Engine trực tiếp:** ít lớp ảo hóa hơn, gần môi trường server Linux phổ biến; thường đủ cho nhu cầu CLI, Compose, build và học về container runtime.
- **Docker Desktop cho Linux:** có GUI, tích hợp và môi trường VM độc lập; hữu ích nếu nhóm muốn thống nhất trải nghiệm Desktop giữa các nền tảng.

Nếu cùng cài cả hai, hãy kiểm tra context. Image hoặc volume được tạo trong daemon Desktop không tự xuất hiện trong daemon Engine chạy trực tiếp.

### Máy chủ Linux hoặc runner CI

Docker Engine và các thành phần build phù hợp thường được quản lý trực tiếp trên Linux host hoặc trong hạ tầng CI. Cách này cho phép người vận hành kiểm soát daemon, log, tài nguyên, storage và vòng đời nâng cấp bằng cơ chế hệ thống của server.

Một quy trình CI có thể build image bằng BuildKit/Buildx, chạy kiểm thử rồi push image lên registry. Máy triển khai kéo image theo digest, cung cấp cấu hình, network và volume của môi trường tương ứng. **Không cần cài giao diện Docker Desktop trên server để dùng Dockerfile hoặc Compose.**

Lưu ý rằng chạy daemon Docker trong môi trường CI cũng cần mô hình phân quyền và cách ly phù hợp; Docker socket cho phép điều khiển daemon và thường cấp quyền rất mạnh đối với máy chủ.

### Phân loại lựa chọn nhanh

| Nhu cầu | Lựa chọn thường phù hợp | Điều phải kiểm tra |
| --- | --- | --- |
| Học Docker trên macOS | Docker Desktop hoặc VM Linux tự quản lý | Backend, kiến trúc CPU, file sharing |
| Phát triển Linux container trên Windows | Docker Desktop với backend được hỗ trợ | WSL 2, chế độ Linux/Windows container, mount |
| Phát triển và kiểm thử trên Linux | Docker Engine trực tiếp hoặc Docker Desktop | Context đang chọn, vị trí dữ liệu, GUI có cần thiết không |
| Server Linux chạy service lâu dài | Docker Engine được quản trị hoặc nền tảng container phù hợp | Khả năng giám sát, lưu trữ bền vững, bảo mật, backup |
| CI/CD build image | Docker Engine/BuildKit/Buildx hoặc builder chuyên dụng | Cache, provenance, quyền registry, kiến trúc đích |

Điều khoản sử dụng Docker Desktop có thể phụ thuộc loại tổ chức và phiên bản. Khi chuẩn hóa công cụ cho doanh nghiệp, cần kiểm tra điều khoản chính thức đang có hiệu lực, thay vì suy luận từ giấy phép của Docker Engine.

## 7. Gỡ lỗi theo đúng lớp kiến trúc

Các bước dưới đây giúp phân biệt **lỗi CLI**, **lỗi daemon**, **lỗi backend** và **lỗi bên trong container**:

```mermaid
flowchart TD
    A["docker ps lỗi?"] --> B{"docker version có Server?"}
    B -->|"Không"| C["Kiểm tra context / endpoint / quyền kết nối"]
    C --> D{"Daemon hay Desktop backend đã chạy?"}
    D -->|"Không"| E["Khởi động hoặc sửa dịch vụ/backend tương ứng"]
    D -->|"Có"| F["Kiểm tra socket, quyền, TLS/SSH, cấu hình context"]
    B -->|"Có"| G{"Container khởi động được?"}
    G -->|"Không"| H["docker logs / docker inspect; kiểm tra image, port, volume, tài nguyên"]
    G -->|"Có"| I["Kiểm tra ứng dụng, kết nối, DNS, volume, health"]
```

Một số tình huống điển hình:

| Triệu chứng | Cách chẩn đoán hợp lý |
| --- | --- |
| `Cannot connect to the Docker daemon` | Xem `docker context ls`, `docker version`; trên Linux kiểm tra service `dockerd`, trên Desktop kiểm tra ứng dụng/backend đã khởi động |
| Terminal A thấy container, terminal B không thấy | So sánh `docker context show`, endpoint và các biến môi trường Docker |
| Image pull/build chạy nhưng bind mount thiếu file | Kiểm tra đường dẫn tại máy chạy daemon, quyền truy cập và chia sẻ file của Desktop |
| Host không truy cập được ứng dụng | Kiểm tra container có chạy không, ứng dụng có lắng nghe `0.0.0.0` không, ánh xạ `-p`, firewall/forwarding |
| Cùng image chạy laptop nhưng lỗi trên server | Kiểm tra kiến trúc image, Linux kernel, secret, mount, DNS, tài nguyên và dịch vụ ngoài |
| Desktop chiếm nhiều RAM/disk | Kiểm tra tài nguyên backend/VM, image/cache/volume và giới hạn container; chỉ dọn dữ liệu sau khi xác định không còn cần |
| `permission denied` khi dùng Docker socket | Kiểm tra quyền socket/nhóm trên Linux, cơ chế kết nối; không mở socket công khai để chữa lỗi nhanh |

Trên hệ thống Linux sử dụng systemd, người quản trị có thể xem trạng thái daemon bằng:

```bash
systemctl status docker
journalctl -u docker --no-pager -n 100
```

Hai lệnh trên là **chẩn đoán cho Docker Engine được quản lý bởi systemd**, không phải cách kiểm tra trực tiếp ứng dụng Docker Desktop trên Windows/macOS. Tương tự, `docker logs` là log của một container, khác với log của Docker daemon hoặc backend Desktop.

### Góc nhìn bảo mật

Cả hai lựa chọn đều cần quản lý quyền truy cập Docker API. Với Engine, ai có quyền điều khiển daemon rootful thường có thể thực hiện các thao tác đặc quyền trên host; không nên công bố Docker API không bảo vệ qua TCP. Với Docker Desktop, môi trường VM tạo thêm một ranh giới kiến trúc nhưng không loại bỏ rủi ro từ image độc hại, bind mount quá rộng, secret bị lộ hay các cổng vô tình xuất bản. Ở mọi môi trường, hãy dùng image đáng tin cậy, ghim phiên bản phù hợp, quét lỗ hổng và chỉ cấp quyền cần thiết.

## 8. Bài thực hành: tự nhận diện kiến trúc máy đang dùng

**Yêu cầu:** một terminal có Docker CLI và một Docker Engine có thể kết nối; để chạy các image chưa có local sẽ cần quyền truy cập registry. Không cần cài Docker Desktop nếu đang dùng Docker Engine trên Linux.

**Bước 1 – Xác định client và server.**

```bash
docker context ls
docker context show
docker version
docker info
docker compose version
docker buildx version
```

Ghi lại: hệ điều hành đang dùng ở laptop, context hiện hành, hệ điều hành của **Docker Server**, tên daemon/backend (nếu có) và sự hiện diện của Compose/Buildx. Nếu plugin không được cài, lệnh tương ứng có thể báo lỗi dù Docker Engine vẫn hoạt động.

**Bước 2 – Tạo và quan sát container ngắn hạn.**

```bash
docker run --rm alpine:3.21 sh -c 'uname -s; uname -m'
```

So sánh hệ điều hành/kernel và kiến trúc hiển thị **bên trong container** với máy host. Trên macOS/Windows chạy Linux container, `uname -s` thường trả về `Linux` vì nó đang chạy trong môi trường kernel Linux.

**Bước 3 – Quan sát vị trí dữ liệu.**

```bash
docker volume create architecture-lab
docker volume inspect architecture-lab
```

Xem metadata của volume, nhất là vị trí mount được daemon trả về. Trên Desktop, đường dẫn này thường thuộc môi trường Linux nội bộ, không phải đường dẫn trực tiếp có thể mở từ Finder hay File Explorer. Sau khi quan sát, nếu đây là volume thử nghiệm không chứa dữ liệu cần giữ lại:

```bash
docker volume rm architecture-lab
```

**Bước 4 – Giải thích kết quả.** Hãy trả lời:

1. Docker CLI trên máy bạn kết nối đến daemon theo context/endpoint nào?
2. Linux container chạy trên kernel Linux của host hay trên Linux kernel trong VM/backend?
3. Vì sao một named volume tạo trên Docker Desktop không tự hiển thị ở Docker Engine trực tiếp trên cùng máy Linux?
4. Khi chạy cùng image trên laptop ARM64 và server AMD64, cần kiểm tra thông tin nền tảng nào?
5. Nếu `docker version` hiển thị Client nhưng không có Server, nên điều tra thành phần nào trước?

### Câu hỏi kiểm tra nhanh

**Docker Engine có cần Docker Desktop để hoạt động không?** Không. Docker Engine có thể được cài và vận hành độc lập, ví dụ trên máy chủ Linux.

**Có Docker Desktop nghĩa là không có Docker Engine?** Không. Docker Desktop cung cấp môi trường Docker Engine được nó quản lý để chạy container.

**Docker Desktop làm cho container Linux dùng kernel macOS hoặc Windows?** Không. Linux container cần Linux kernel, thường nằm trong backend Linux ảo hóa khi host là macOS hoặc Windows.

**Docker Compose chỉ sử dụng được với Docker Desktop?** Không. Compose là công cụ khai báo/chạy nhiều service với Docker API và có thể dùng với Docker Engine khi có plugin phù hợp.

**Khi sao chép Dockerfile từ laptop lên server, liệu image, volume và network có đi theo?** Không. Dockerfile chỉ mô tả bản dựng; cần build hoặc phân phối image, cấp cấu hình, tạo network và chuẩn bị dữ liệu lưu trữ cho daemon đích.

## Kết luận

Docker Engine cung cấp **khả năng quản lý image, container, network và volume thông qua daemon/API**. Docker Desktop cung cấp **trải nghiệm phát triển tích hợp**, bao gồm một môi trường Docker Engine được quản lý và các công cụ xung quanh nó. Sự khác biệt quan trọng nhất khi vận hành là **daemon ở đâu và đang dùng kernel, filesystem, mạng, tài nguyên của môi trường nào**.

Khi đã xác định đúng Docker context và hiểu những ranh giới đó, người học có thể mang cùng Dockerfile, image và quy trình Compose từ máy cá nhân sang CI hoặc server một cách chủ động hơn, đồng thời dự đoán được những điểm cần cấu hình, kiểm thử và giám sát riêng cho từng môi trường.
