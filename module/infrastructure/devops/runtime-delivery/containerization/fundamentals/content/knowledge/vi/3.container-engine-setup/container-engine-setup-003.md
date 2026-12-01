# Máy ảo Linux bên dưới Docker Desktop trên Windows hoặc macOS

Trong chương **Chuẩn bị môi trường và thao tác với container engine**, bài học này giải thích vì sao Docker Desktop cần một máy ảo Linux khi chạy Linux container trên Windows hoặc macOS, các thành phần nằm trong máy ảo và cách chúng phối hợp với hệ điều hành máy chủ. Hiểu lớp này giúp người học cài đặt môi trường đúng cách, biết Docker Engine thực sự chạy ở đâu, xử lý vấn đề về mạng và filesystem, quản lý tài nguyên và xác định giới hạn cô lập.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** tập trung vào cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Docker Desktop là môi trường phát triển phổ biến để thực hành các nội dung này trên máy cá nhân, nhưng kiến trúc của nó có một lớp Linux VM nằm giữa máy chủ Windows/macOS và Linux container.

## 1. Vì sao Docker Desktop cần Linux VM?

Linux container dựa vào các chức năng của kernel Linux, chẳng hạn namespaces để tạo góc nhìn tài nguyên riêng, cgroups để quản lý mức sử dụng tài nguyên và các cơ chế filesystem, network, capability của Linux. Windows sử dụng kernel Windows; macOS sử dụng kernel XNU. Hai hệ điều hành này không cung cấp trực tiếp Linux kernel cho Linux container.

Docker Desktop giải quyết khác biệt đó bằng cách khởi chạy một máy ảo Linux gọn nhẹ. Bên trong VM có Linux kernel và các thành phần của Docker Engine. Các container Linux chạy như những tiến trình được kernel Linux trong VM quản lý. Docker Desktop tích hợp Docker CLI, IDE và các công cụ trên máy chủ với engine trong VM để người dùng vẫn thao tác từ terminal Windows hoặc macOS quen thuộc.

Vì vậy, khi chạy Linux container trên Docker Desktop:

- Windows hoặc macOS là **host OS**: cung cấp giao diện người dùng, Docker Desktop, terminal, tài nguyên phần cứng và các cơ chế tích hợp.
- Linux VM là **môi trường chạy Linux**: cung cấp kernel mà Docker Engine và Linux container sử dụng.
- Container là **tiến trình được cô lập trên kernel của VM**: các container Linux trên cùng Docker Desktop thường chia sẻ kernel Linux của VM.

VM này được Docker Desktop quản lý vòng đời và cấu hình. Người dùng không cần tự tạo một máy Linux đầy đủ, cài Docker Engine thủ công vào đó rồi kết nối bằng địa chỉ IP riêng như cách triển khai một máy chủ từ xa.

## 2. Kiến trúc tổng thể

Sơ đồ dưới đây mô tả đường đi của một lệnh Docker từ máy chủ đến container:

```mermaid
flowchart TB
    subgraph HOST[Máy chủ Windows hoặc macOS]
        CLI[Docker CLI / Docker Compose / IDE]
        DD[Docker Desktop và lớp tích hợp]
        FILES[Thư mục dự án và ứng dụng host]
    end

    CLI -->|Docker API| DD
    DD -->|Điều phối và chuyển tiếp| VM

    subgraph VM[Máy ảo Linux do Docker Desktop quản lý]
        KERNEL[Linux kernel]
        ENGINE[Docker Engine và container runtime]
        ENGINE --> C1[Container API]
        ENGINE --> C2[Container database]
        KERNEL -. quản lý tiến trình, namespace, cgroups .-> C1
        KERNEL -. quản lý tiến trình, namespace, cgroups .-> C2
    end

    FILES <-->|Bind mount / cơ chế chia sẻ file| DD
    DD <-->|Chuyển tiếp cổng và tích hợp mạng| VM
```

Khi người dùng chạy `docker run`, CLI gửi yêu cầu qua Docker API đến Docker Engine. Engine tiếp nhận yêu cầu, phối hợp với container runtime và kernel Linux để tạo filesystem, namespace, giới hạn tài nguyên, network và tiến trình của container. Docker Desktop chuyển tiếp yêu cầu qua ranh giới host–VM và cung cấp những cơ chế tích hợp như chia sẻ thư mục, chuyển tiếp cổng và hiển thị trạng thái engine.

Các thành phần thường gặp gồm:

| Thành phần | Vai trò |
|---|---|
| Docker CLI | Nhận lệnh `docker` từ terminal và gửi yêu cầu đến Docker Engine |
| Docker Desktop | Quản lý môi trường chạy, cấu hình VM và tích hợp với host OS |
| Linux VM | Cung cấp kernel Linux và môi trường thực thi cho Linux container |
| Docker Engine (`dockerd`) | Quản lý image, container, network, volume và API Docker |
| `containerd` | Quản lý vòng đời container ở tầng runtime thấp hơn, theo kiến trúc của Docker Engine |
| OCI runtime như `runc` | Tạo và khởi chạy tiến trình container theo cấu hình runtime |
| Linux kernel | Cung cấp namespaces, cgroups, filesystem, network stack và các cơ chế bảo mật |

Chi tiết triển khai có thể thay đổi theo phiên bản Docker Desktop và nền tảng ảo hóa. Người dùng nên coi VM là thành phần do Docker Desktop quản lý, thay vì phụ thuộc vào tên distro, đường dẫn đĩa hoặc chi tiết nội bộ cố định.

## 3. Docker Desktop trên Windows

### 3.1. Backend WSL 2

Trên Windows, Docker Desktop thường sử dụng WSL 2 (Windows Subsystem for Linux 2) làm backend để chạy Linux container. WSL 2 chạy một Linux kernel trong một utility VM nhẹ do Windows quản lý. Docker Desktop tích hợp Docker Engine với môi trường WSL 2 và có thể cung cấp khả năng truy cập Docker từ các bản phân phối Linux mà người dùng bật tích hợp.

Kiến trúc khái quát:

```mermaid
flowchart TB
    WIN[Windows host]
    CLI[PowerShell / Windows Terminal / IDE]
    WSL[WSL 2 utility VM]
    DISTRO[Linux distribution của người dùng]
    DOCKER[Linux environment do Docker Desktop quản lý]
    ENGINE[Docker Engine]
    CONTAINERS[Linux containers]

    WIN --> CLI
    WIN --> WSL
    WSL --> DISTRO
    WSL --> DOCKER
    DOCKER --> ENGINE
    ENGINE --> CONTAINERS
    CLI -->|Docker API qua tích hợp Desktop| ENGINE
```

WSL 2 sử dụng kernel Linux thật trong máy ảo nhẹ, khác với WSL 1 vốn chuyển đổi các lời gọi hệ thống Linux sang kernel Windows. Docker Desktop có thể tích hợp với một hoặc nhiều Linux distribution đã cài trên máy. Khi bật tích hợp, người dùng có thể chạy `docker` từ terminal của distribution và gửi yêu cầu đến engine do Docker Desktop quản lý.

Không nên nhầm distribution Linux do người dùng cài để phát triển với môi trường nội bộ mà Docker Desktop dùng để vận hành engine. Tên và cách lưu trữ các distribution nội bộ có thể thay đổi giữa các phiên bản; không nên sửa hoặc xóa thủ công các thành phần này để giải phóng dung lượng.

### 3.2. Backend Hyper-V

Docker Desktop cũng từng và trong một số cấu hình vẫn có thể sử dụng backend Hyper-V để chạy Linux VM riêng. Hyper-V là nền tảng ảo hóa của Windows. Trong mô hình này, Docker Desktop quản lý VM và kết nối Docker CLI trên host với Docker Engine bên trong VM.

WSL 2 và Hyper-V đều cung cấp một môi trường Linux chạy trong VM, nhưng cách quản lý VM, tích hợp filesystem, mạng và phân bổ tài nguyên khác nhau. Backend khả dụng phụ thuộc phiên bản Docker Desktop, phiên bản Windows, edition và cấu hình máy. Hãy kiểm tra lựa chọn trong phần cài đặt Docker Desktop của môi trường đang dùng thay vì giả định mọi máy Windows có cùng backend.

### 3.3. Tích hợp với Linux distribution

Nếu phát triển trong Ubuntu hoặc distribution khác chạy trên WSL 2, có thể bật tích hợp distribution đó trong phần Resources của Docker Desktop. Sau khi tích hợp, terminal Linux có thể dùng Docker CLI để điều khiển engine. Người dùng vẫn cần phân biệt nơi lưu mã nguồn, nơi thực thi lệnh và nơi daemon chạy.

Đối với dự án Linux chạy trong WSL 2, thường nên lưu mã nguồn trong filesystem Linux, ví dụ `~/projects/sample-api`, thay vì đặt toàn bộ dự án trong `/mnt/c/...`. Truy cập file xuyên ranh giới filesystem giữa Windows và Linux có thể làm giảm hiệu năng, đặc biệt với dự án có nhiều file nhỏ, quá trình build hoặc công cụ theo dõi thay đổi file. Có thể mở thư mục WSL bằng VS Code với Remote - WSL để vừa chỉnh sửa vừa chạy công cụ trong môi trường Linux.

### 3.4. Windows containers là chế độ khác

Docker Desktop trên Windows có thể chuyển giữa Linux containers và Windows containers tùy cấu hình. Bài học này tập trung vào Linux containers, vốn chạy bên trong Linux VM. Windows containers sử dụng công nghệ container của Windows và kernel Windows, nên kiến trúc thực thi khác với Linux VM.

Nếu một image được build cho Windows container, image đó không thể được xem như Linux image chỉ vì cùng sử dụng lệnh Docker. Cần chọn đúng loại image, nền tảng và chế độ container của Docker Desktop. macOS không cung cấp chế độ Windows containers tương đương.

## 4. Docker Desktop trên macOS

macOS không có Linux kernel để chạy Linux container trực tiếp. Docker Desktop tạo một Linux VM nhẹ thông qua nền tảng ảo hóa được hỗ trợ trên phiên bản macOS và Docker Desktop tương ứng. VM chứa Linux kernel và Docker Engine; Docker CLI trên macOS gửi yêu cầu đến engine qua lớp tích hợp của Docker Desktop.

Trên các phiên bản hiện đại, Docker Desktop có thể sử dụng Apple Virtualization Framework. Những phiên bản hoặc cấu hình cũ hơn có thể sử dụng công nghệ ảo hóa khác như HyperKit. Chi tiết backend phụ thuộc phiên bản và phần cứng; điều quan trọng với người học là Docker Engine và Linux container vẫn chạy bên trong Linux VM, không chạy trực tiếp trên kernel macOS.

```mermaid
flowchart TB
    MAC[macOS host]
    TOOLS[Terminal / Docker CLI / IDE]
    DESKTOP[Docker Desktop integration]
    VMM[Hypervisor / Virtualization Framework]
    LINUX[Linux VM và Linux kernel]
    ENGINE[Docker Engine / container runtime]
    C[Linux containers]

    MAC --> TOOLS
    TOOLS --> DESKTOP
    DESKTOP --> VMM
    VMM --> LINUX
    LINUX --> ENGINE
    ENGINE --> C
```

### 4.1. Apple Silicon và kiến trúc image

Máy Mac dùng Apple Silicon thường có kiến trúc ARM64 (`arm64` hoặc `aarch64`), trong khi nhiều image và phần mềm cũ được build cho x86-64 (`amd64`). Khi chạy image không có bản build phù hợp với kiến trúc máy, Docker có thể sử dụng cơ chế giả lập để chạy một số workload. Việc giả lập có thể làm giảm hiệu năng hoặc gây khác biệt hành vi, đặc biệt với workload nặng hoặc phụ thuộc vào instruction set cụ thể.

Nên ưu tiên image đa kiến trúc (multi-platform) hoặc image có manifest phù hợp với máy. Có thể kiểm tra kiến trúc server Docker bằng:

```bash
docker info --format '{{.OSType}} / {{.Architecture}}'
```

Khi cần build image đa nền tảng, Buildx hỗ trợ khai báo target platform, ví dụ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t example.com/team/sample-api:1.0 \
  --push .
```

Lệnh trên minh họa việc tạo và đẩy manifest đa kiến trúc lên registry; cấu hình builder và quyền truy cập registry phải được chuẩn bị trước. Không nên ép chạy `linux/amd64` trên máy ARM nếu image ARM64 đã đáp ứng nhu cầu, vì giả lập có thể chậm hơn đáng kể.

## 5. Host, VM và container phối hợp với nhau như thế nào?

### 5.1. Docker CLI và Docker Engine

Docker CLI thường được cài hoặc cung cấp trên host. Docker Engine thực thi yêu cầu ở phía Linux VM. Vì vậy, lệnh `docker version` có thể hiển thị thông tin Client và Server riêng biệt; Client phản ánh CLI đang chạy, còn Server phản ánh engine nhận yêu cầu.

Một số lệnh hữu ích để kiểm tra kết nối:

```bash
docker context ls
docker context show
docker version
docker info
```

`docker context` cho biết CLI đang gửi yêu cầu đến endpoint nào. `docker version` giúp xác định CLI có kết nối được Server hay không. Trong phần Server của `docker info`, có thể xem hệ điều hành, kernel, kiến trúc và thông tin tài nguyên mà Docker Engine nhận được. Trên Docker Desktop chạy Linux containers, thông tin server thường cho thấy Linux dù host đang là Windows hoặc macOS.

### 5.2. Mạng và port forwarding

Container Linux sử dụng network stack bên trong Linux VM. Docker Engine tạo network, địa chỉ và quy tắc kết nối cho container. VM lại có kết nối mạng riêng với host thông qua backend ảo hóa và lớp tích hợp của Docker Desktop.

Khi publish cổng bằng `-p`, Docker Desktop chuyển tiếp cổng từ host vào container. Ví dụ:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

Người dùng mở `http://localhost:8080` trên Windows hoặc macOS để truy cập Nginx. Trong ví dụ, cổng `8080` là cổng trên host và cổng `80` là cổng bên trong container. Docker Desktop xử lý việc chuyển tiếp qua ranh giới VM.

Các container trên cùng Docker network thường giao tiếp với nhau bằng tên service hoặc tên container theo cấu hình network. Từ container, `host.docker.internal` thường được dùng để truy cập dịch vụ trên host trong môi trường Docker Desktop. Cần kiểm tra firewall và cấu hình publish port khi dịch vụ không thể truy cập.

### 5.3. Bind mount và named volume

Khi phát triển ứng dụng, mã nguồn thường nằm trên filesystem của host nhưng tiến trình build hoặc ứng dụng lại chạy trong container. Docker Desktop cung cấp cơ chế chia sẻ thư mục qua ranh giới host–VM để container có thể đọc và ghi đường dẫn được mount.

Ví dụ bind mount thư mục hiện tại vào `/app`:

```bash
docker run --rm -it \
  -v "${PWD}:/app" \
  -w /app \
  node:22-alpine sh
```

Đường dẫn `${PWD}` được shell của host mở rộng. Trên PowerShell, có thể dùng cú pháp biến đường dẫn tương ứng của PowerShell; trên macOS hoặc shell Linux, `${PWD}` thường trả về thư mục hiện tại. Khi dùng bind mount, cần xác minh đường dẫn host tồn tại và Docker Desktop được phép truy cập thư mục đó.

Bind mount phù hợp khi cần chia sẻ mã nguồn, file cấu hình hoặc artifact giữa host và container. Named volume phù hợp với dữ liệu cần được Docker quản lý độc lập với thư mục dự án, ví dụ dữ liệu database:

```bash
docker volume create db-data
docker run -d --name db-demo \
  -e POSTGRES_PASSWORD=change-me \
  -v db-data:/var/lib/postgresql/data \
  postgres:16
```

Volume của Docker Desktop được quản lý trong môi trường lưu trữ của Docker, thường nằm trên đĩa ảo do Desktop quản lý. Không nên chỉnh sửa trực tiếp các file nội bộ của volume từ host. Dữ liệu quan trọng vẫn cần backup và quy trình phục hồi rõ ràng; named volume không tự thay thế backup.

### 5.4. Tài nguyên CPU, RAM và đĩa

Linux VM sử dụng một phần CPU, bộ nhớ và dung lượng lưu trữ của máy chủ. Docker Desktop cung cấp thiết lập để điều chỉnh tài nguyên cho môi trường Linux; cách cấu hình cụ thể phụ thuộc backend và phiên bản. Với WSL 2, một số giới hạn tài nguyên còn chịu ảnh hưởng bởi cấu hình WSL ở cấp Windows.

Container tiếp tục có thể được giới hạn tài nguyên bằng cgroups. Ví dụ:

```bash
docker run --rm \
  --cpus=1.5 \
  --memory=768m \
  nginx:alpine
```

Lệnh trên đặt giới hạn cho container; nó không đồng nghĩa VM được cấp đúng từng ấy tài nguyên. VM cần đủ tài nguyên cho kernel, Docker Engine, cache image và tất cả container đang chạy. Nếu giới hạn VM quá thấp, nhiều container có thể cạnh tranh tài nguyên và gây chậm hoặc lỗi thiếu bộ nhớ.

Các lệnh kiểm tra:

```bash
docker stats
docker system df
docker info
```

`docker stats` hiển thị mức sử dụng tài nguyên của container đang chạy; `docker system df` cho biết dung lượng Docker đang dùng cho image, container và volume. Trước khi xóa dữ liệu để giải phóng dung lượng, cần xác định volume nào chứa dữ liệu ứng dụng và thực hiện backup. Lệnh prune có thể xóa tài nguyên không còn được tham chiếu; thao tác xóa volume có thể làm mất dữ liệu.

## 6. Thực hành kiểm tra Linux VM qua Docker Desktop

### 6.1. Trên Windows với WSL 2

Mở PowerShell hoặc Windows Terminal và kiểm tra WSL:

```powershell
wsl --status
wsl --list --verbose
```

Các lệnh này cho biết trạng thái WSL và các distribution đang cài, bao gồm phiên bản WSL mà từng distribution sử dụng. Tên distribution nội bộ của Docker Desktop có thể khác theo phiên bản; không dựa vào tên đó để sửa dữ liệu thủ công.

Tiếp theo, mở Docker Desktop và xác nhận engine đã khởi động. Kiểm tra từ PowerShell:

```powershell
docker version
docker info
docker run --rm hello-world
```

Nếu `docker version` chỉ hiển thị Client mà thiếu Server, CLI chưa kết nối được Docker Engine. Kiểm tra Docker Desktop, backend WSL 2, Docker context và tích hợp distribution trước khi kết luận image hoặc Dockerfile bị lỗi.

### 6.2. Trên macOS

Mở Docker Desktop, chờ trạng thái engine sẵn sàng, sau đó kiểm tra:

```bash
uname -m
docker context ls
docker version
docker info
docker run --rm hello-world
```

`uname -m` cho biết kiến trúc của macOS host; `docker info` cung cấp thông tin phía Docker Server. So sánh kiến trúc host và server giúp nhận diện tình huống ARM64/x86-64 và nhu cầu dùng image đa kiến trúc.

### 6.3. Quan sát container và cổng được publish

Chạy thử một web server:

```bash
docker run -d --name desktop-web -p 8080:80 nginx:alpine
docker ps
docker logs desktop-web
```

Truy cập `http://localhost:8080` trên host. Khi hoàn thành, dừng và xóa container thử nghiệm:

```bash
docker rm -f desktop-web
```

Thử nghiệm này cho thấy CLI trên host điều khiển engine trong Linux VM, container chạy dưới Linux kernel và cổng được chuyển tiếp để host truy cập được dịch vụ.

## 7. Giới hạn cô lập và bảo mật

Linux VM tạo thêm một ranh giới giữa host Windows/macOS và môi trường chạy Linux. Tuy nhiên, không nên xem Docker Desktop như một sandbox tuyệt đối. Các container Linux trong cùng VM vẫn chia sẻ kernel Linux của VM; cấu hình quyền yếu, lỗ hổng kernel hoặc quyền điều khiển Docker Engine có thể ảnh hưởng đến nhiều workload.

Một số nguyên tắc cần áp dụng:

- Chỉ chạy image từ nguồn đáng tin cậy; ưu tiên tag được quản lý rõ ràng hoặc digest khi cần tính tái lập.
- Chạy ứng dụng bằng user không đặc quyền, giới hạn Linux capabilities và tránh `--privileged` nếu không có lý do cụ thể.
- Không mount tùy tiện thư mục nhạy cảm, ổ đĩa cá nhân hoặc socket điều khiển Docker vào container.
- Chỉ publish các cổng cần thiết; kiểm tra địa chỉ bind và firewall của host.
- Không lưu mật khẩu, token hoặc khóa riêng trong Dockerfile, image layer hay mã nguồn được chia sẻ.
- Giới hạn CPU và bộ nhớ để tránh một container chiếm hết tài nguyên của VM.
- Cập nhật Docker Desktop, WSL 2 hoặc nền tảng ảo hóa và hệ điều hành host theo quy trình bảo trì.
- Kiểm soát distribution WSL nào được bật tích hợp Docker Desktop và những thư mục nào được chia sẻ.

Quyền truy cập Docker Engine có thể cho phép tạo container với quyền và mount rất rộng. Vì vậy, người dùng có quyền điều khiển Docker Desktop cần được xem là có quyền cao đối với môi trường container và các tài nguyên host mà Desktop cho phép chia sẻ.

## 8. Sự cố thường gặp và cách xác định nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Docker CLI báo không kết nối được daemon | Docker Desktop chưa khởi động xong, VM/backend lỗi hoặc context trỏ sai endpoint | Mở Docker Desktop, chạy `docker context ls`, `docker version` và kiểm tra trạng thái backend |
| Windows không chạy được Linux container | WSL 2 hoặc backend Linux chưa sẵn sàng; Docker Desktop đang ở chế độ Windows containers | Kiểm tra `wsl --status`, `wsl --list --verbose` và chế độ container trong Docker Desktop |
| Terminal WSL không nhận lệnh `docker` | Distribution chưa bật tích hợp hoặc shell chưa nhận CLI | Kiểm tra WSL Integration trong Docker Desktop, mở lại terminal và thử `docker version` |
| Container chạy nhưng host không truy cập được web | Chưa publish port, port host bị chiếm hoặc ứng dụng chỉ bind vào loopback bên trong container | Kiểm tra `docker ps`, `docker logs`, tham số `-p` và địa chỉ bind của ứng dụng |
| Container không đọc được file host | Đường dẫn mount sai, quyền chia sẻ file chưa được cấp hoặc distribution chưa tích hợp | Kiểm tra cú pháp bind mount, đường dẫn tuyệt đối và quyền truy cập thư mục trong Docker Desktop |
| Build hoặc truy cập file chậm | I/O phải đi qua ranh giới chia sẻ filesystem hoặc build context quá lớn | Đặt source trong filesystem Linux của WSL 2 khi phù hợp, dùng named volume cho dữ liệu dịch vụ và bổ sung `.dockerignore` |
| Image không tương thích kiến trúc | Image chỉ được build cho `amd64` hoặc `arm64` khác với môi trường đích | Kiểm tra `docker info`, metadata image và manifest; chọn image đa kiến trúc hoặc build đúng platform |
| Máy hết dung lượng | Image, cache build, container hoặc volume chiếm đĩa ảo | Kiểm tra `docker system df` và danh sách volume; backup dữ liệu trước khi xóa tài nguyên |
| Container bị thiếu bộ nhớ hoặc chạy chậm | Giới hạn container hoặc tài nguyên VM không đủ | Quan sát `docker stats`, log ứng dụng và cấu hình tài nguyên của Docker Desktop/WSL 2 |

Trên Windows, `wsl --shutdown` có thể dùng để tắt các môi trường WSL 2 sau khi đã thoát Docker Desktop, rồi mở lại Desktop để khởi động backend. Lệnh này dừng tất cả WSL 2 distribution đang chạy, không chỉ môi trường Docker, nên cần lưu công việc đang thực hiện trong các distribution khác trước khi dùng.

Không nên xóa thủ công đĩa ảo hoặc các distribution nội bộ của Docker Desktop để xử lý sự cố. Nếu cần đặt lại dữ liệu Docker Desktop, hãy dùng chức năng quản lý hoặc reset do ứng dụng cung cấp sau khi đã hiểu dữ liệu image, container và volume nào sẽ bị ảnh hưởng.

## 9. Phân biệt môi trường phát triển và môi trường production

Docker Desktop được thiết kế để cung cấp trải nghiệm phát triển thuận tiện trên máy cá nhân. Linux VM của Docker Desktop giúp chạy Linux container trên Windows/macOS, tích hợp thư mục host, chuyển tiếp cổng và quản lý tài nguyên. Đây là môi trường hữu ích để học Dockerfile, image, volume, network, Compose và thử nghiệm quy trình triển khai.

Trong production, Linux container thường chạy trên Linux server hoặc nền tảng điều phối container được quản lý riêng. Khi đó, không mặc định có Docker Desktop đứng giữa. Nhóm vận hành phải quản lý trực tiếp máy chủ hoặc cụm, runtime, network, storage, bảo mật, quan sát và cập nhật kernel. Kết quả chạy thành công trên Docker Desktop là tín hiệu tốt về tính đúng đắn của artifact, nhưng chưa bảo đảm hành vi, hiệu năng hoặc cấu hình production hoàn toàn giống môi trường phát triển.

Khi chuyển từ máy cá nhân sang server, cần kiểm tra ít nhất kiến trúc CPU, phiên bản kernel, cấu hình runtime, quyền truy cập filesystem, cách cấp secret, port/network, volume và giới hạn tài nguyên. Image nên được build và kiểm thử theo pipeline có thể lặp lại, sau đó phân phối qua registry đến môi trường đích.

## 10. Kết luận

Docker Desktop chạy Linux container trên Windows hoặc macOS bằng cách cung cấp một Linux VM nhẹ được ứng dụng quản lý. Docker CLI trên host gửi yêu cầu đến Docker Engine bên trong VM; engine dùng Linux kernel để tạo và quản lý container. Windows thường dùng WSL 2 hoặc backend Hyper-V tùy cấu hình, còn macOS dùng một nền tảng ảo hóa để vận hành Linux VM. Host và VM được tích hợp qua các cơ chế chia sẻ file, mạng, chuyển tiếp cổng và phân bổ tài nguyên.

Hiểu rõ ranh giới host–VM–container giúp xác định đúng nơi Docker Engine chạy, giải thích khác biệt về kernel, xử lý sự cố kết nối, filesystem và network, quản lý tài nguyên và đánh giá bảo mật. Đây là nền tảng để chuyển từ thực hành Docker Desktop trên máy cá nhân sang vận hành container trên máy chủ Linux và các nền tảng triển khai thực tế.
