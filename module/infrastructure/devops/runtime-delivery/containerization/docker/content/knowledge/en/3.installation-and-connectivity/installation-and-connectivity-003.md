# Cài đặt Docker Desktop trên Windows và macOS

Docker Desktop là ứng dụng giúp lập trình viên chạy Docker trên Windows và macOS. Sau khi cài đặt, bạn có thể dùng Docker CLI, Docker Engine, Docker Compose, BuildKit và giao diện quản lý container trong cùng một môi trường. Hai hệ điều hành có cách tích hợp khác nhau: Windows thường sử dụng **WSL 2**, còn macOS chạy Linux container thông qua **máy ảo Linux** do Docker Desktop quản lý.

Bài học này hướng dẫn cài đặt, kiểm tra khả năng kết nối với Docker Engine, thử nghiệm mạng giữa host và container, cấu hình môi trường phát triển và xử lý các lỗi ban đầu. Đây là nền tảng để học tiếp về Dockerfile, image, container, network, volume, Compose và quy trình xây dựng, kiểm thử, triển khai ứng dụng.

Sau bài này, bạn có thể:

- Xác định đúng bản Docker Desktop và điều kiện hệ thống cho Windows hoặc macOS.
- Cài đặt và khởi động Docker Desktop với backend phù hợp.
- Phân biệt Docker CLI trên host với Docker Engine thực sự chạy Linux container.
- Xác minh Docker Engine, Buildx/BuildKit và Docker Compose bằng các lệnh thực tế.
- Kiểm tra kết nối host → container, container → container, container → host và đường ra registry.
- Khắc phục các lỗi về WSL 2, ảo hóa, daemon, quyền truy cập, DNS, proxy, cổng và kiến trúc CPU.

## 1. Docker Desktop cài những gì?

Docker Desktop không chỉ là một cửa sổ giao diện. Nó phối hợp các thành phần sau:

| Thành phần | Vai trò |
| --- | --- |
| Docker CLI (`docker`) | Gửi lệnh build, pull, run, inspect, logs và các thao tác khác đến Docker Engine |
| Docker Engine / daemon | Quản lý image, container, network, volume và việc thực thi tiến trình |
| Docker Compose (`docker compose`) | Định nghĩa và chạy ứng dụng nhiều dịch vụ từ tệp YAML |
| Docker Buildx và BuildKit | Cung cấp khả năng build, cache và hỗ trợ các nền tảng kiến trúc |
| Docker Desktop | Khởi tạo backend, cấu hình tài nguyên, cập nhật, đăng nhập và tích hợp với hệ điều hành |
| Registry | Lưu/trả về image; Docker Hub là một ví dụ, có thể sử dụng registry nội bộ |

~~~mermaid
flowchart TB
    A["Windows PowerShell / macOS Terminal"] --> B["docker CLI / docker compose"]
    B --> C["Docker context: Desktop Engine"]
    C --> D["Linux backend (WSL 2 / máy ảo)"]
    D --> E["Docker Engine"]
    E --> F["Image và container"]
    E --> G["Network và volume"]
    E <--> H["Image registry"]
~~~

Linux container dùng cơ chế của kernel Linux. Trên Windows và macOS, Docker Desktop chuẩn bị một môi trường Linux ở bên dưới; vì vậy cài Docker CLI thành công **chưa đủ** để kết luận Docker Engine đã khởi động. Phải kiểm tra cả phần Client lẫn Server bằng `docker version` hoặc chạy một container thật.

> **Phân biệt phạm vi:** Bài học sử dụng **Linux containers**. Chế độ Windows containers trên các phiên bản Windows được hỗ trợ có điều kiện cài đặt và khả năng tương thích khác. Docker Desktop là công cụ phát triển trên máy cá nhân; khi triển khai production trên máy chủ Linux, thường dùng Docker Engine hoặc hệ thống điều phối phù hợp.

## 2. Kiểm tra điều kiện trước khi cài đặt

Yêu cầu chính xác về phiên bản hệ điều hành, phần cứng và giấy phép có thể thay đổi theo bản Docker Desktop. Trước khi tải, đối chiếu với trang cài đặt chính thức cho hệ điều hành của bạn.

| Điều kiện | Windows | macOS |
| --- | --- | --- |
| Hệ điều hành | Phiên bản Windows 10/11 được Docker Desktop hiện hành hỗ trợ | Phiên bản macOS còn nằm trong danh sách hỗ trợ |
| Kiến trúc CPU | Máy `x86_64`/`amd64` hoặc các biến thể khác nếu bản Desktop tương ứng hỗ trợ | Chọn đúng bộ cài **Apple silicon** hoặc **Intel** |
| Ảo hóa | CPU hỗ trợ ảo hóa; tính năng được bật trong firmware và hệ điều hành | Nền tảng ảo hóa do macOS và Docker Desktop cung cấp |
| Backend Linux | WSL 2 được cập nhật, hoặc backend khác nếu bản Windows/edition hỗ trợ | Máy ảo Linux của Docker Desktop |
| Tài nguyên | RAM và dung lượng đĩa trống đủ cho image, container và backend | RAM và dung lượng đĩa trống đủ cho máy ảo và dữ liệu Docker |
| Quyền cài đặt | Có thể cần quyền quản trị để cài, bật tính năng Windows và thiết lập thành phần hệ thống | Cần quyền phù hợp để cài ứng dụng và chấp thuận quyền hệ thống |
| Mạng | Truy cập địa chỉ tải ứng dụng, registry và các endpoint cần thiết; proxy nếu mạng công ty yêu cầu | Tương tự Windows |

Nếu máy do công ty quản lý, xác nhận chính sách cài đặt, phần mềm bảo mật, proxy và điều khoản sử dụng. Docker Desktop có điều khoản đăng ký khác nhau tùy loại tổ chức và mục đích sử dụng; kiểm tra [Docker Subscription Service Agreement](https://www.docker.com/legal/docker-subscription-service-agreement/) hiện hành thay vì mặc định mọi doanh nghiệp đều được dùng miễn phí.

**Chuẩn bị an toàn:**

1. Lưu công việc và cập nhật hệ điều hành theo chính sách của máy.
2. Đảm bảo có Internet hoặc nguồn bộ cài do tổ chức phân phối, đồng thời xác minh nguồn tải.
3. Nếu đang có Docker Desktop cũ, sao lưu dữ liệu volume/image quan trọng trước các thao tác gỡ cài đặt hoặc reset.
4. Nếu chạy trong máy ảo doanh nghiệp, xác minh máy ảo được cấp **nested virtualization** khi backend yêu cầu; không phải môi trường VM nào cũng hỗ trợ.

## 3. Cài Docker Desktop trên Windows

### 3.1. Xác minh WSL 2 và ảo hóa

Mở **Windows PowerShell** hoặc Windows Terminal. Các lệnh kiểm tra thông thường không cần quyền Administrator:

~~~powershell
wsl --status
wsl --version
wsl --list --verbose
~~~

Ý nghĩa:

- `wsl --status` cho biết trạng thái/cấu hình WSL mặc định.
- `wsl --version` cho biết phiên bản các thành phần WSL khi dùng bản WSL có hỗ trợ lệnh này. Nếu hệ thống báo tùy chọn không hợp lệ, WSL có thể là phiên bản cũ.
- `wsl --list --verbose` liệt kê distro và phiên bản WSL của từng distro nếu đã cài.

Nếu chưa có WSL, mở PowerShell **Run as administrator** và sử dụng hướng dẫn chính thức của Microsoft. Với hệ điều hành hỗ trợ lệnh cài nhanh:

~~~powershell
wsl --install
~~~

Lệnh này có thể cài một Linux distro mặc định (thường là Ubuntu) và yêu cầu khởi động lại. Docker Desktop dùng backend WSL 2 riêng; việc cài distro Ubuntu để phát triển là **tùy chọn**, không bắt buộc chỉ để chạy Docker CLI từ PowerShell. Nếu WSL đã được cài và cần cập nhật kernel/thành phần:

~~~powershell
wsl --update
~~~

Nếu bạn muốn dùng Ubuntu/Debian làm terminal phát triển, hãy cài distro tương ứng và bảo đảm nó chạy dưới **WSL 2**. Ví dụ chỉ chuyển một distro đã cài có tên `Ubuntu`:

~~~powershell
wsl --set-version Ubuntu 2
~~~

Không chạy lệnh này nếu tên distro thực tế khác; lấy tên qua `wsl --list --verbose`. Khi cần thay đổi distro hoặc bật tính năng hệ thống, làm theo hướng dẫn của WSL và khởi động lại máy nếu được yêu cầu.

Kiểm tra ảo hóa từ **Task Manager → Performance → CPU → Virtualization**; trạng thái thông thường cần là `Enabled`. Nếu `Disabled`, cần bật Intel VT-x/AMD-V (hoặc cơ chế tương ứng) trong UEFI/BIOS theo hướng dẫn nhà sản xuất và chính sách thiết bị. Không tự thay đổi BIOS trên máy công ty khi không có quyền.

### 3.2. Tải, cài đặt và khởi động

1. Truy cập trang chính thức: [Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
2. Chọn bộ cài tương ứng với hệ điều hành và kiến trúc máy. Không tải bản không rõ nguồn gốc hoặc chạy script cài đặt chưa được kiểm chứng.
3. Chạy bộ cài. Khi trình cài đặt đưa ra lựa chọn backend, chọn **WSL 2** cho lộ trình Linux container thông dụng trên Windows.
4. Chấp nhận các yêu cầu quyền hệ thống hợp lệ, khởi động lại hoặc đăng xuất/đăng nhập nếu trình cài đặt yêu cầu.
5. Mở **Docker Desktop** từ Start Menu, hoàn tất bước thiết lập ban đầu và chờ ứng dụng hiển thị Engine đã sẵn sàng.
6. Nếu dùng Docker CLI trong một distro WSL riêng, mở Docker Desktop → **Settings → Resources → WSL Integration** (tên/vị trí có thể đổi theo phiên bản), rồi bật tích hợp cho đúng distro.

Docker Desktop có thể yêu cầu tài khoản hoặc chấp nhận điều khoản tùy môi trường và chính sách; việc `docker login` chỉ thực sự cần khi tương tác registry yêu cầu xác thực. Với image công khai, nhiều thao tác có thể dùng mà không đăng nhập.

**Lưu ý về hai môi trường terminal:**

| Nơi chạy | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| PowerShell/Windows Terminal | Docker Desktop đã chạy và Docker CLI có trong PATH | Chạy `docker ps`, `docker run`, `docker compose` |
| Distro Ubuntu/Debian trong WSL | Bật WSL Integration cho distro đó | Lệnh `docker` trong distro kết nối đến Docker Engine do Desktop quản lý |
| Distro WSL chưa bật tích hợp | Chỉ có Linux shell, chưa có kết nối Engine Desktop | Có thể gặp lỗi không tìm thấy lệnh hoặc không kết nối daemon |

Không nên cài một Docker Engine riêng trong distro WSL để “sửa” lỗi tích hợp khi mục tiêu là sử dụng Engine của Docker Desktop; hai daemon độc lập dễ gây nhầm lẫn về image, container, socket và context.

### 3.3. Nếu Windows không khởi động được Docker Desktop

Kiểm tra WSL, ảo hóa và bản Windows đang được hỗ trợ trước. Docker Desktop có thể báo backend WSL không khởi tạo được nếu tính năng ảo hóa bị tắt, WSL quá cũ hoặc chính sách bảo mật chặn. Với máy hỗ trợ nhiều backend, chỉ đổi backend theo đúng tài liệu và khả năng của edition đang dùng.

Nếu Docker Desktop chạy nhưng lệnh trong WSL không hoạt động, thử chạy lệnh từ PowerShell trước. Nếu PowerShell thành công, nguyên nhân thường nằm ở **WSL Integration**, đường dẫn CLI hoặc context bên trong distro, chứ không phải bản thân Engine.

## 4. Cài Docker Desktop trên macOS

### 4.1. Xác định Intel hay Apple silicon

Chọn **Apple menu → About This Mac** để xem Chip/Processor. Bạn cũng có thể mở Terminal:

~~~bash
uname -m
~~~

- `arm64` thường chỉ Apple silicon (M-series).
- `x86_64` thường chỉ máy Intel, hoặc một shell đang chạy qua lớp tương thích; nếu kết quả không khớp với màn hình **About This Mac**, hãy ưu tiên xác minh loại chip thực tế trước khi tải.

Docker Desktop có bộ cài riêng cho Apple silicon và Intel. Chọn đúng bản giúp giảm lỗi cài đặt và tránh sử dụng lớp dịch kiến trúc không cần thiết. Một số công cụ chạy trên Apple silicon có thể cần Rosetta, nhưng không nên xem Rosetta là yêu cầu mặc định cho mọi container Linux.

### 4.2. Tải và cài ứng dụng

1. Mở trang chính thức: [Install Docker Desktop on Mac](https://docs.docker.com/desktop/setup/install/mac-install/).
2. Chọn bộ cài **Apple silicon** hoặc **Intel** theo máy, tải tệp `.dmg`.
3. Mở `.dmg` và kéo **Docker.app** vào thư mục **Applications** theo hướng dẫn.
4. Mở Docker từ Applications; chấp thuận các yêu cầu cấp quyền hệ thống hợp lệ, ví dụ cài helper hoặc quyền liên quan đến networking, theo chính sách của máy.
5. Hoàn tất thiết lập ban đầu. Chờ biểu tượng/trạng thái Docker Desktop cho biết Engine đã hoạt động.
6. Mở Terminal mới và chạy các lệnh xác minh ở phần 5.

Docker Desktop sử dụng môi trường Linux được quản lý bên trong macOS. Các thiết lập như file sharing, CPU, memory, disk, proxy hoặc máy ảo được cấu hình trong **Docker Desktop Settings**; vị trí từng tùy chọn có thể khác giữa các phiên bản.

Khi image chỉ có bản `linux/amd64` nhưng máy là Apple silicon `arm64`, Docker có thể cần chạy qua giả lập hoặc có thể báo không có image phù hợp. Ưu tiên image có manifest đa kiến trúc; chỉ yêu cầu `--platform linux/amd64` khi đã đánh giá tương thích và ảnh hưởng hiệu năng.

## 5. Xác minh sau khi cài: Client, Engine, Buildx và Compose

Các lệnh trong phần này dùng được với **PowerShell trên Windows** hoặc **Terminal trên macOS** khi Docker Desktop đã khởi động.

~~~bash
docker --version
docker version
docker info
docker context ls
docker context show
docker compose version
docker buildx version
~~~

Đọc kết quả theo tầng:

| Lệnh | Dấu hiệu thành công | Nếu thất bại |
| --- | --- | --- |
| `docker --version` | Có phiên bản Docker CLI | Kiểm tra cài đặt/PATH, mở lại terminal |
| `docker version` | Hiển thị cả **Client** và **Server** | CLI có nhưng Engine chưa chạy hoặc context sai |
| `docker info` | Có thông tin Server, số container/image, driver, tài nguyên | Engine không sẵn sàng hoặc quyền kết nối có vấn đề |
| `docker context ls` | Thấy context và dấu `*` đánh dấu context hiện hành | Kiểm tra kết nối CLI đến Engine nào |
| `docker compose version` | Có phiên bản Compose V2 | Kiểm tra plugin và cập nhật Docker Desktop |
| `docker buildx version` | Có phiên bản Buildx | Kiểm tra tính năng build/plugin |

Docker context xác định endpoint mà CLI đang sử dụng. Trên một số bản Desktop, tên context là `desktop-linux`; tên và context mặc định có thể khác. Trước khi sửa context, hãy quan sát:

~~~bash
docker context show
docker context ls
~~~

Không buộc mọi máy chuyển sang một tên context cố định. Nếu máy có Docker Engine từ xa, context của Desktop và context từ xa phải được chọn đúng với mục đích thao tác; lệnh `docker context use <ten-context>` thay đổi đích mà CLI kết nối.

### 5.1. Chạy container kiểm thử đầu tiên

~~~bash
docker run --rm hello-world
~~~

Lần đầu Docker có thể tải image công khai từ registry. Khi thấy thông báo xác nhận Docker client đã liên lạc với daemon và daemon tạo được container, bạn đã kiểm tra được luồng **CLI → Engine → pull image → chạy container → trả log**.

Xem các đối tượng mà Engine quản lý:

~~~bash
docker ps
docker ps -a
docker image ls
docker network ls
docker volume ls
~~~

Nếu `docker --version` thành công nhưng `docker run` thất bại với thông báo không thể kết nối daemon, việc cài CLI có thể vẫn đúng; hãy kiểm tra Docker Desktop đang chạy, context hiện hành, WSL 2 hoặc backend trên macOS.

### 5.2. Kiểm tra một HTTP container từ máy host

~~~bash
docker run --rm --name desktop-smoke -d -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs desktop-smoke
~~~

Mở `http://localhost:8080` trên trình duyệt host; nếu hiển thị trang chào của Nginx, bạn đã xác minh port publishing và kết nối host → container.

Khi kiểm tra xong:

~~~bash
docker stop desktop-smoke
~~~

Tùy chọn `--rm` khiến container được xóa sau khi dừng. Image đã tải vẫn được giữ trong kho image cục bộ. Cổng `127.0.0.1:8080:80` chỉ publish trên loopback host, phù hợp thử nghiệm tại máy cá nhân. Nếu cổng 8080 đã có ứng dụng chiếm dụng, đổi sang `127.0.0.1:8081:80` rồi truy cập cổng 8081.

## 6. Hiểu kết nối mạng sau khi Docker Desktop hoạt động

Kết nối Docker Desktop liên quan đến nhiều không gian mạng. Bên trong container, `localhost` trỏ về **chính container đó**. Đây là nguyên nhân quen thuộc khiến code chạy trên host nhưng không kết nối được khi đưa vào Docker.

| Chiều kết nối | Cách dùng điển hình | Ví dụ |
| --- | --- | --- |
| Host → container | Publish cổng bằng `-p` hoặc `ports` trong Compose | Host mở `http://localhost:8080` tới container port 80 |
| Container A → container B | Cùng user-defined network; dùng **tên service/container alias** và cổng nội bộ | `http://web:80` trong Compose |
| Container → host | Trên Docker Desktop, dùng hostname đặc biệt `host.docker.internal` khi phù hợp | `http://host.docker.internal:5000` nếu host đang có service cổng 5000 |
| Container → Internet/registry | Dùng networking/NAT của backend, DNS và proxy nếu mạng yêu cầu | `docker pull nginx:alpine` hoặc request tới API bên ngoài |
| Host → registry | Docker CLI/Engine dùng mạng và thông tin xác thực liên quan | `docker pull hello-world` |

Hostname `host.docker.internal` được Docker Desktop cung cấp để container tìm địa chỉ host. Điều này không tự bảo đảm ứng dụng trên host chấp nhận kết nối: dịch vụ còn phụ thuộc địa chỉ lắng nghe, firewall, proxy và chính sách hệ điều hành. Trên Docker Engine Linux không dùng Desktop, hostname này không nhất thiết có sẵn cùng cách thức.

### 6.1. Thử service discovery với Docker Compose

Tạo một thư mục thực hành trống, lưu tệp `compose.yaml` với nội dung:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"

  probe:
    image: busybox:1.36
    profiles:
      - diagnostic
    command: ["wget", "-qO-", "http://web:80"]
~~~

Chạy từ thư mục chứa file:

~~~bash
docker compose config
docker compose up -d web
docker compose ps
docker compose run --rm probe
docker compose down
~~~

Compose tạo network cho project và cấp DNS nội bộ. Container `probe` gọi `http://web:80` bằng **tên service `web`**, không cần đi qua cổng `8080` của host. Đây là cơ chế nền tảng để sau này kết nối API, database, cache, message broker trong môi trường phát triển.

`profiles: [diagnostic]` giúp `probe` không tự khởi động khi chỉ dùng `docker compose up` với profile mặc định; khi chạy dịch vụ `probe` theo tên bằng `docker compose run`, Compose vẫn cho phép thực hiện. Nếu `docker compose run` không thành công, xem log của `web` và thử `docker compose ps` để chắc chắn web đang chạy.

### 6.2. Kiểm tra DNS, registry và proxy

Khi chạy `docker pull hello-world` hoặc `docker pull nginx:alpine`, Docker Engine cần kết nối tới registry. Nếu pull image thất bại nhưng trình duyệt vẫn truy cập Internet, hãy kiểm tra riêng:

- DNS hoặc proxy được cấu hình trong **Docker Desktop Settings**.
- VPN, firewall, chứng chỉ CA nội bộ hoặc chính sách cho phép truy cập registry.
- Việc đăng nhập nếu repository ở chế độ riêng tư; không sử dụng mật khẩu trực tiếp trong tham số command line.
- Giới hạn tần suất pull hoặc sự cố tạm thời của registry, không đánh đồng với lỗi daemon.

Kiểm tra quá trình pull mà không cần chạy container:

~~~bash
docker pull hello-world
docker image ls
~~~

Một registry doanh nghiệp có thể yêu cầu cấu hình proxy hoặc chứng chỉ CA được tổ chức phê duyệt. Không tắt xác minh TLS chỉ để vượt lỗi chứng chỉ.

## 7. Cấu hình WSL Integration, file sharing và lưu trữ

### 7.1. Windows: mã nguồn trên Windows hay trong WSL?

Với dự án phát triển trong Linux distro WSL, thường nên lưu source code trong filesystem Linux của distro (ví dụ `~/projects/demo`) và gọi Docker CLI từ terminal WSL đã bật tích hợp. Việc bind mount hàng nghìn file trực tiếp từ đường dẫn Windows sang Linux container có thể chậm hơn hoặc gặp khác biệt về cơ chế theo dõi thay đổi file.

Nếu làm việc bằng PowerShell và IDE trên Windows, Docker Desktop cũng hỗ trợ bind mount các thư mục host. Hãy thống nhất vị trí project cho cả IDE, shell và Compose để tránh nhầm đường dẫn giữa `C:\...` và `/home/...`.

Trong Docker Desktop, chọn đúng distro dưới phần tích hợp WSL. Không chỉnh sửa trực tiếp dữ liệu hệ thống của distro nội bộ do Docker Desktop tạo; hãy thao tác qua CLI, giao diện hoặc cơ chế backup được tài liệu hỗ trợ.

### 7.2. macOS: chia sẻ thư mục và khác biệt filesystem

Bind mount trên macOS cho phép container đọc mã nguồn đang sửa ở host, nhưng hiệu năng phụ thuộc lượng file, công cụ watcher và backend chia sẻ file. Nếu container không nhìn thấy file hoặc không cập nhật sau khi bạn sửa mã, kiểm tra quyền truy cập thư mục, đường dẫn được mount và thiết lập file sharing của Docker Desktop.

macOS và Linux có thể khác về quyền file, phân biệt chữ hoa/chữ thường của tên file, symlink hoặc các đặc điểm filesystem. Một dự án chạy trên filesystem macOS không phân biệt chữ hoa/chữ thường có thể lỗi khi image được build trên Linux nếu import/copy file sử dụng sai kiểu chữ.

### 7.3. Phân biệt image, lớp ghi container, bind mount và volume

| Loại dữ liệu | Nơi lưu và vòng đời | Cách dùng |
| --- | --- | --- |
| Image | Nội dung bất biến theo digest trong kho image Engine | Đóng gói ứng dụng, runtime và dependency |
| Writable layer | Gắn với từng container, mất khi container bị xóa | File tạm không cần giữ lâu |
| Bind mount | Ánh xạ file/thư mục trên host vào container | Source code khi phát triển |
| Named volume | Docker quản lý, thường vẫn còn khi container bị xóa | Dữ liệu cần giữ qua lần tạo lại container |

Kiểm tra những gì Docker đang sử dụng:

~~~bash
docker system df
docker volume ls
docker image ls
~~~

Khi Docker báo thiếu dung lượng, xác minh nguyên nhân trước. Các lệnh cleanup như `docker system prune` hoặc `docker compose down --volumes` có thể xóa đối tượng hoặc dữ liệu bạn muốn giữ. Đừng chạy chúng như bước “sửa lỗi” mặc định; sao lưu volume quan trọng trước khi reset/reinstall Docker Desktop.

## 8. Cấu hình tài nguyên và bảo mật ban đầu

### Tài nguyên

- Docker Desktop cần CPU, RAM, dung lượng đĩa cho backend Linux, cache build, image và volume. Kiểm tra giới hạn trong phần **Settings → Resources** hoặc cấu hình WSL áp dụng theo backend đang dùng.
- Trên Windows dùng WSL 2, hành vi phân bổ bộ nhớ phụ thuộc cấu hình WSL, phiên bản và khả năng quản lý tài nguyên của Docker Desktop. Không mặc định một thanh kéo CPU/RAM sẽ xuất hiện giống nhau trên mọi máy.
- Trên macOS, cấu hình máy ảo và tài nguyên được quản lý bởi Docker Desktop. Chừa đủ tài nguyên cho IDE, trình duyệt, database và hệ điều hành host.
- Với dự án nhiều container, theo dõi tải thực qua `docker stats`, dung lượng qua `docker system df` và trạng thái máy trước khi tăng giới hạn.

### Quyền truy cập và bảo mật

- Chỉ cài Docker Desktop từ nguồn chính thức hoặc gói do tổ chức phân phối; cập nhật khi có phiên bản phù hợp và bản vá bảo mật.
- Docker CLI có quyền mạnh đối với Engine. Người có quyền truy cập Docker daemon có thể tác động lớn đến môi trường chạy và dữ liệu; cấp quyền cho người dùng/nhóm theo chính sách.
- Tránh bật Docker daemon API không mã hóa trên cổng TCP công khai (chẳng hạn `0.0.0.0:2375`) hoặc mount Docker socket vào container không tin cậy.
- Không lưu token registry, mật khẩu database hoặc khóa riêng trực tiếp trong Dockerfile, image hay file Compose commit vào Git. Dùng secret mount của BuildKit và cơ chế quản lý secret thích hợp cho runtime.
- Khi phát triển, ưu tiên publish cổng trên `127.0.0.1` nếu chỉ cần truy cập từ chính máy. Chỉ mở cổng ra LAN khi thực sự cần và đã kiểm tra firewall.
- Ưu tiên base image được bảo trì, quét lỗ hổng và ghi lại digest để phục vụ truy vết, kiểm thử và triển khai cùng artifact.

## 9. Xử lý lỗi cài đặt và kết nối thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| `docker` không được nhận diện | Docker CLI chưa cài đủ hoặc terminal chưa nhận PATH mới | Mở terminal mới; kiểm tra Docker Desktop đã cài, sau đó thử `docker --version` |
| Có Client nhưng không có Server | Docker Desktop chưa chạy, Engine khởi động lỗi hoặc context không đúng | Kiểm tra trạng thái Desktop, `docker context ls`, `docker version` và mục Troubleshoot |
| Windows báo cần WSL 2 hoặc virtualization | WSL thiếu/cũ, ảo hóa firmware tắt hoặc nền tảng VM không hỗ trợ | `wsl --status`, `wsl --update`; Task Manager kiểm tra virtualization; xem chính sách máy |
| Lệnh Docker chạy trong PowerShell nhưng lỗi trong Ubuntu WSL | Chưa bật WSL Integration hoặc đang kết nối daemon khác | Bật tích hợp cho đúng distro; xem `docker context ls` trong mỗi terminal |
| Docker Desktop macOS khởi động thất bại | Hệ điều hành không hỗ trợ, sai bộ cài chip, quyền helper hoặc xung đột backend | Kiểm tra phiên bản macOS, Apple silicon/Intel và log/troubleshooting của Desktop |
| `docker pull` timeout hoặc báo TLS | Proxy/VPN, DNS, firewall, chứng chỉ CA, registry không truy cập được | Kiểm tra Settings → Proxies/Network, registry và cấu hình chứng chỉ do tổ chức cung cấp |
| `pull access denied` hoặc `unauthorized` | Tên image/tag sai hoặc registry yêu cầu xác thực | Xác minh địa chỉ image, quyền truy cập và `docker login` nếu cần |
| `port is already allocated` | Host đang có ứng dụng hoặc container khác dùng cổng | Xem `docker ps`; chọn cổng host khác như `8081` |
| Truy cập `localhost` từ container không đến host | `localhost` trỏ về container hiện hành | Dùng `host.docker.internal` trên Docker Desktop nếu cần gọi dịch vụ host |
| Container gọi container khác bằng `localhost` bị lỗi | Dùng sai địa chỉ thay vì DNS nội bộ của Compose | Dùng tên service như `http://web:80` trên cùng network |
| `no matching manifest for ...` | Image không có bản phù hợp kiến trúc CPU | Chọn image hỗ trợ `linux/arm64` hoặc `linux/amd64` tương ứng, xem xét giải pháp đa kiến trúc |
| Bind mount lỗi hoặc không cập nhật file | Đường dẫn, quyền chia sẻ, file watcher hoặc filesystem khác nhau | Kiểm tra đường dẫn host, Settings file sharing, mount và công cụ watch |
| `no space left on device` | Đĩa dành cho backend, image, volume hoặc cache đầy | `docker system df`; kiểm tra disk usage, backup dữ liệu rồi dọn có chọn lọc |
| Bị từ chối quyền Docker socket | Quyền kết nối Engine, Docker context hoặc nhiều daemon cùng tồn tại | Kiểm tra daemon đang dùng, chính sách quyền và WSL Integration; tránh `chmod 666` socket |

Khi cần tìm nguyên nhân, thu thập **thông báo lỗi gốc**, phiên bản Docker Desktop, phiên bản hệ điều hành, kiến trúc CPU, trạng thái backend và kết quả `docker version` / `docker context ls`. Ứng dụng Docker Desktop có phần **Troubleshoot** để xem chẩn đoán và log; dùng theo hướng dẫn của phiên bản đang chạy.

Lệnh `wsl --shutdown` có thể được sử dụng theo hướng dẫn xử lý lỗi WSL khi thật sự cần, nhưng nó **dừng tất cả distro WSL đang chạy**, ảnh hưởng phiên làm việc khác. Hãy lưu công việc trước và không dùng như bước xử lý đầu tiên cho mọi vấn đề.

## 10. Bài thực hành cuối bài

Thực hiện trên một máy Windows hoặc macOS:

1. **Xác nhận nền tảng:** Ghi lại hệ điều hành, kiến trúc CPU và backend Linux. Trên Windows chạy `wsl --status` và kiểm tra ảo hóa; trên macOS chạy `uname -m`.
2. **Cài đặt:** Tải Docker Desktop từ trang chính thức, cài bản đúng kiến trúc, mở ứng dụng và bảo đảm Engine đang chạy.
3. **Xác minh CLI:** Chạy `docker version`, `docker info`, `docker compose version` và `docker buildx version`. Phân biệt Client và Server trong kết quả.
4. **Chạy container đầu tiên:** Chạy `docker run --rm hello-world` rồi `docker run --rm --name desktop-smoke -d -p 127.0.0.1:8080:80 nginx:alpine`. Mở `http://localhost:8080`, xem log và dừng bằng `docker stop desktop-smoke`.
5. **Thử Compose:** Tạo `compose.yaml` ở phần 6, dùng `docker compose up -d web` và `docker compose run --rm probe` để xác minh DNS theo tên service.
6. **Phân tích kết nối:** Giải thích vì sao host mở `localhost:8080`, còn `probe` gọi `web:80`; nêu trường hợp cần `host.docker.internal`.
7. **Kiểm tra tài nguyên:** Chạy `docker system df`, `docker image ls` và `docker volume ls`, rồi đối chiếu với Docker Desktop Settings.

**Tiêu chí hoàn thành:** Docker CLI kết nối được Server, `hello-world` chạy thành công, trang Nginx mở qua cổng publish, Compose giao tiếp được bằng tên service và bạn biết cách xác định nguyên nhân khi không kết nối được. Những kết quả này chứng minh môi trường phát triển Docker Desktop cơ bản đã sẵn sàng cho các bài về Dockerfile, BuildKit, image, volume, Compose và CI/CD.

### Tài liệu tham khảo chính thức

- [Docker Desktop trên Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Desktop trên macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Desktop và WSL 2](https://docs.docker.com/desktop/features/wsl/)
- [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker Desktop troubleshoot and support](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/)
- [Microsoft: Install WSL](https://learn.microsoft.com/windows/wsl/install)
