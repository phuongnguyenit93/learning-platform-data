# Vai trò của WSL 2 hoặc máy ảo khi chạy Linux container

Khi chạy lệnh `docker run nginx` trên Windows hoặc macOS, ta thường thấy một container Linux hoạt động bình thường, dù hệ điều hành của máy **không dùng Linux kernel làm kernel chính**. Điều này có thể gây hiểu lầm rằng container tự mang theo một hệ điều hành hoàn chỉnh. Thực tế, **Linux container cần một Linux kernel đang chạy**; trên Windows và macOS, Docker thường cung cấp kernel đó thông qua **WSL 2 hoặc một máy ảo (virtual machine, VM)**.

Trong chương **Cài đặt và kết nối**, hiểu vai trò của WSL 2 và VM giúp chọn đúng cách cài Docker, xác định Docker Engine thật sự chạy ở đâu, lý giải các vấn đề về mạng, cổng, quyền truy cập tệp và tài nguyên, đồng thời xử lý lỗi khi triển khai. Đây cũng là nền tảng cho việc sử dụng image, Dockerfile, BuildKit, Compose, network, volume và các biện pháp bảo vệ chuỗi cung ứng trong các bài học sau.

## 1. Vì sao Linux container cần Linux kernel?

Docker có hai khái niệm phải phân biệt:

- **Image** chứa filesystem, các thư viện, ứng dụng và metadata cần để tạo container. Image Linux có thể chứa các thành phần user space như Alpine, Debian hoặc Ubuntu, nhưng **không phải một máy ảo có Linux kernel riêng**.
- **Container** là một hoặc nhiều tiến trình được Linux kernel quản lý với các cơ chế cách ly như **namespaces** (phân tách cách nhìn tiến trình, network, mount, v.v.) và **cgroups** (đo lường, giới hạn tài nguyên). Nhiều Linux container trên cùng một Docker host thường **dùng chung Linux kernel**.

Một tiến trình trong Linux container sử dụng Linux system call và các khả năng do Linux kernel cung cấp. Windows kernel không trực tiếp cung cấp môi trường Linux tương đương để chạy một cách thông thường các container Linux bằng Docker Engine.

Vì vậy, khi máy người dùng chạy Windows hoặc macOS, cách triển khai phổ biến là đặt Docker Engine vào một **môi trường Linux được ảo hóa**. Các container được tạo trong môi trường ấy và dùng chung kernel Linux ở đó.

| Thành phần | Làm nhiệm vụ gì? | Có chứa Linux kernel riêng không? |
|---|---|---|
| Linux image | Cung cấp filesystem, chương trình và cấu hình image | Không |
| Linux container | Chạy tiến trình ứng dụng được Linux kernel cách ly | Không; chia sẻ kernel của môi trường chạy |
| Docker Engine | Nhận yêu cầu tạo, chạy, quản lý image/container/network/volume | Không tự thay thế kernel; cần môi trường Linux để chạy Linux container |
| WSL 2 | Cung cấp môi trường Linux và Linux kernel trong VM nhẹ được Windows quản lý | Có kernel Linux phục vụ môi trường WSL 2 |
| Máy ảo Linux | Chạy môi trường Linux trên hạ tầng ảo hóa | Có kernel của hệ điều hành Linux trong VM |

**Kết luận kỹ thuật:** WSL 2 cũng sử dụng công nghệ máy ảo. Cách nói “WSL 2 hoặc VM” trong bối cảnh Docker thường nhằm phân biệt **backend WSL 2** với **backend VM truyền thống như Hyper-V** hoặc VM do Docker Desktop quản lý, chứ không có nghĩa WSL 2 chạy Linux container trực tiếp trên Windows kernel.

## 2. Đường đi từ CLI đến Linux container

Giả sử Docker Desktop trên Windows được cấu hình dùng WSL 2 backend:

~~~mermaid
flowchart TB
    subgraph HOST["Máy Windows"]
      PS["PowerShell / Windows Terminal<br/>docker CLI"]
      DISTRO["Ubuntu trên WSL 2<br/>docker CLI (khi bật integration)"]
      WINNET["Trình duyệt / dịch vụ trên Windows<br/>localhost:8080"]
      subgraph WSL["Môi trường WSL 2 / Linux kernel trong VM"]
        ENGINE["Docker Engine do Docker Desktop quản lý"]
        subgraph CNT["Các Linux container"]
          NGINX["Nginx :80"]
          REDIS["Redis :6379"]
        end
        VOL["Docker network và named volume"]
      end
    end

    PS -->|"Docker API"| ENGINE
    DISTRO -->|"Docker API qua tích hợp"| ENGINE
    ENGINE -->|"Tạo/quản lý"| CNT
    CNT --- VOL
    WINNET -->|"Port publish: 8080 → 80"| NGINX
~~~

Sơ đồ thể hiện **quan hệ logic**; đường truyền Docker API và việc chuyển tiếp cổng được Docker Desktop/WSL 2 triển khai qua các cơ chế tích hợp phù hợp từng phiên bản, không nhất thiết là một kết nối TCP trực tiếp từ Windows đến container.

Hành trình của một lệnh thường là:

1. Người dùng gõ `docker run ...` trong **PowerShell** hoặc trong một distro **Ubuntu trên WSL 2** đã bật Docker Desktop integration.
2. **Docker CLI** gửi yêu cầu đến **Docker Engine** được chọn bởi Docker context và cấu hình kết nối hiện hành.
3. Docker Engine dùng các thành phần container runtime để tạo container trong **môi trường Linux** đang chạy Engine.
4. Tiến trình ứng dụng bên trong container sử dụng **Linux kernel của môi trường đó**. Network, volume và các giới hạn cgroups cũng được tổ chức từ phía Linux.
5. Nếu dùng `-p 127.0.0.1:8080:80`, Docker Desktop phối hợp cơ chế công bố cổng để máy Windows truy cập vào Nginx đang lắng nghe ở cổng 80 trong container.

Một điểm quan trọng: **CLI có thể ở Windows, Ubuntu hoặc macOS, trong khi Engine và container ở Linux VM**. Việc gõ lệnh tại đâu không tự quyết định container chạy ở đâu; **Docker context/endpoint đang kết nối** mới quyết định Docker Engine nào xử lý lệnh.

### 2.1. Một container có phải một VM?

Không. Một VM có lớp phần cứng ảo, hệ điều hành khách và kernel riêng. Một Linux container thông thường là tập hợp tiến trình được cách ly trên **kernel đã tồn tại**. Khi chạy 10 container trong Docker Desktop dùng WSL 2, điều đó **không có nghĩa tạo 10 VM Linux độc lập**.

Đường biên cách ly có hai lớp cần nhớ:

- **VM/WSL 2** tạo môi trường chứa Linux kernel, tách nó khỏi Windows/macOS host.
- **Container** cách ly các tiến trình với nhau trong môi trường Linux, nhưng chúng vẫn chia sẻ kernel Linux ấy.

Container vì vậy không mang đầy đủ đặc tính cô lập như từng VM riêng; khi bảo mật phải xét cả quyền của tiến trình trong container, Docker Engine và VM.

## 3. Những mô hình chạy Docker thường gặp

| Máy đang sử dụng | Linux container chạy ở đâu? | Vai trò của WSL 2 / VM | Ghi chú thực hành |
|---|---|---|---|
| **Linux + Docker Engine thông thường** | Trực tiếp trên Linux kernel của máy host | Thường **không cần VM bổ sung** | Engine và container dùng kernel Linux host; Docker Desktop trên Linux là trường hợp riêng có thể sử dụng VM |
| **Windows + Docker Desktop (WSL 2 backend)** | Trong môi trường Linux do Docker Desktop quản lý trên nền WSL 2 | WSL 2 cung cấp Linux kernel thông qua VM nhẹ | Cách triển khai phổ biến cho Windows có hỗ trợ WSL 2 |
| **Windows + Docker Desktop (Hyper-V backend)** | Trong Linux VM do Hyper-V/Docker Desktop quản lý | Hyper-V cung cấp máy ảo Linux | Khả dụng tùy phiên bản Windows, Docker Desktop và cấu hình |
| **Windows + tự cài Docker Engine trong một distro WSL 2** | Bên trong distro Linux của WSL 2 | WSL 2 cung cấp kernel Linux | Đây là **Engine riêng** nếu thật sự cài và chạy `dockerd` trong distro; cần quản lý độc lập |
| **macOS + Docker Desktop** | Trong Linux VM do Docker Desktop quản lý | VM cung cấp Linux kernel | macOS không có WSL 2; backend ảo hóa do Docker Desktop triển khai |
| **Máy ảo Linux trên hệ điều hành bất kỳ** | Trong Linux guest của máy ảo đó | VM chạy Linux guest và Docker Engine | Hữu ích trên máy chủ ảo, lab hoặc môi trường có hypervisor |

Docker có thể chạy **Windows containers** trong chế độ tương ứng của Windows. Chúng sử dụng cơ chế và kernel Windows; đây là chế độ **khác với Linux containers** đang bàn đến. Khi chuyển chế độ container hoặc chuyển Docker context, các image/container được hiển thị và khả năng chạy image có thể khác nhau.

### 3.1. WSL 2 và Hyper-V có quan hệ thế nào?

WSL 2 sử dụng một Linux kernel thực sự bên trong một VM nhẹ, được Windows quản lý và tích hợp chặt với công cụ dòng lệnh, filesystem và mạng của Windows. Hyper-V cũng là công nghệ ảo hóa của Microsoft, nhưng cách Docker Desktop tổ chức VM và việc tích hợp distro người dùng khác với WSL 2 backend.

Trong **Docker Desktop + WSL 2**, không cần tự cài thêm Docker Engine vào Ubuntu để sử dụng Docker. Docker Desktop cung cấp Engine trong backend được quản lý và có thể **tích hợp Docker CLI với distro Ubuntu**. Ubuntu là nơi làm việc với mã nguồn, shell và công cụ Linux; không nhất thiết là nơi chứa tiến trình `dockerd` của Docker Desktop.

Ngược lại, nếu **tự cài và khởi động `dockerd` trong Ubuntu**, đó có thể là một Engine độc lập với Docker Desktop. Có hai Engine sẽ dẫn đến các tập image, container, volume khác nhau tùy lệnh đang gửi tới Engine nào. Đây là nguyên nhân phổ biến khiến người học gặp hiện tượng “container có trong PowerShell nhưng không thấy trong Ubuntu”.

### 3.2. VM có làm thay đổi lệnh Docker không?

Phần lớn các thao tác không đổi: `docker pull`, `docker build`, `docker run`, `docker compose up` vẫn là giao tiếp với Docker Engine. Tuy nhiên, khi Engine ở VM, cần hiểu thêm:

- **Đường dẫn bind mount** phải được chuyển đổi/chia sẻ giữa host và môi trường Linux.
- **Dữ liệu của named volume** thường nằm trong vùng lưu trữ Linux do Engine/Desktop quản lý.
- **Cổng được publish** phải đi qua cơ chế kết nối từ host sang VM/container.
- **CPU, RAM, ổ đĩa** mà container sử dụng còn chịu giới hạn của VM và máy vật lý.
- **Quyền filesystem** mang ngữ nghĩa Linux ở phía container, có thể khác quyền của Windows/macOS.

Đây là lý do kiến thức WSL 2/VM ảnh hưởng trực tiếp đến BuildKit, Compose, thời gian build, hiệu năng I/O và xử lý lỗi vận hành.

## 4. Kiểm tra WSL 2 trước khi chạy Docker trên Windows

Phần này dành cho **Windows dùng Docker Desktop với WSL 2 backend**. Những lệnh `wsl ...` chạy trong **PowerShell hoặc Windows Terminal ở phía Windows**, không phải Linux shell trong Ubuntu. Một số bước cài đặt có thể cần quyền quản trị, kết nối Internet và khởi động lại Windows.

### 4.1. Xác nhận nền tảng ảo hóa

Máy phải đáp ứng yêu cầu của WSL 2/Docker Desktop tương ứng với bản Windows đang dùng; CPU virtualization phải được hỗ trợ và bật nếu hệ thống yêu cầu. Kiểm tra:

~~~powershell
wsl --status
wsl --list --verbose
~~~

Lệnh liệt kê distro hiển thị phiên bản WSL ở cột `VERSION`. Với distro Linux dùng cho bài thực hành, kết quả mong muốn là `2`.

Ví dụ minh họa:

~~~text
  NAME      STATE           VERSION
* Ubuntu    Running         2
~~~

Tên distro và trạng thái Running/Stopped có thể khác thực tế.

Nếu WSL chưa được cài và máy hỗ trợ cài tự động, có thể cài bằng:

~~~powershell
wsl --install -d Ubuntu
~~~

Lệnh này có thể yêu cầu khởi động lại và hoàn tất bước thiết lập tài khoản Ubuntu. Khi WSL đã có nhưng kernel/thành phần cần được cập nhật, dùng:

~~~powershell
wsl --update
~~~

Nếu Ubuntu đã cài nhưng còn ở WSL 1, kiểm tra lại tên distro bằng `wsl --list --verbose` trước khi chuyển:

~~~powershell
wsl --set-version Ubuntu 2
~~~

**Không nhất thiết phải có Ubuntu riêng để Docker Desktop chạy Linux container trên WSL 2**. Distro Ubuntu hữu ích để làm việc trong Linux shell và lưu mã nguồn trên filesystem Linux. Trên một số cài đặt, danh sách WSL cũng có distro nội bộ do Docker Desktop quản lý; không nên thay đổi hoặc xóa distro nội bộ đó để “dọn” WSL nếu chưa hiểu tác động.

### 4.2. Cấu hình Docker Desktop và WSL integration

Sau khi cài Docker Desktop phù hợp bản Windows, kiểm tra các thiết lập liên quan:

1. Chọn **Linux containers** (nếu Docker Desktop có tùy chọn chuyển giữa Windows và Linux containers).
2. Trong **Settings > General**, bật tùy chọn sử dụng **WSL 2 based engine** khi tùy chọn này có mặt và phù hợp hệ thống.
3. Trong **Settings > Resources > WSL Integration**, bật tích hợp cho distro Ubuntu định dùng, nếu trang cấu hình này có mặt.
4. Áp dụng thiết lập, bảo đảm Docker Desktop/Engine đã chạy.

Đường dẫn giao diện có thể thay đổi theo phiên bản Docker Desktop và chế độ backend. Tiêu chí kiểm chứng quan trọng hơn vị trí nút bấm là **Docker CLI kết nối thành công tới Engine kiểu Linux**.

### 4.3. Xác nhận Docker CLI đang nói chuyện với Engine nào

Mở PowerShell:

~~~powershell
docker version
docker context ls
docker info
~~~

Sau đó mở Ubuntu trong WSL 2 nếu đã bật tích hợp Docker Desktop:

~~~bash
docker version
docker context ls
docker info
~~~

Điểm cần kiểm tra:

- `docker version` hiển thị cả **Client** và **Server**. Có Client nhưng Server báo lỗi nghĩa là CLI chưa kết nối đúng Engine.
- `docker context ls` cho biết các Docker context và context đang được chọn (ký hiệu `*`). Với Docker Desktop Linux backend thường thấy context như `desktop-linux`, nhưng tên cụ thể phụ thuộc cấu hình.
- Trong `docker info`, trường **OSType** của Engine chạy Linux container là `linux`. Có thể hỏi ngắn gọn:

~~~bash
docker info --format '{{.OSType}}'
~~~

Kết quả mong đợi khi đang nối đúng Linux Engine:

~~~text
linux
~~~

Có thể dùng cùng một lệnh ở PowerShell và Ubuntu. Nếu cả hai CLI nối **cùng một Docker Engine**, chúng sẽ nhìn thấy cùng bộ container/image do Engine đó quản lý. Nếu khác nhau, kiểm tra Docker context và endpoint: đừng mặc định rằng tất cả cửa sổ terminal luôn trỏ tới một daemon.

> **Lưu ý:** Biến môi trường `DOCKER_HOST`, nếu được cấu hình, có thể khiến Docker CLI sử dụng endpoint khác context mà bạn đang kỳ vọng. Khi chẩn đoán, kiểm tra cả context và các biến môi trường liên quan đến Docker.

## 5. Bài thực hành: chạy một Linux container từ Windows

Mục tiêu là chứng minh rằng **CLI chạy trên Windows**, còn tiến trình trong container dùng **Linux kernel**.

Trong PowerShell, chạy:

~~~powershell
docker run --rm alpine:3.21 uname -s
~~~

Kết quả mong đợi:

~~~text
Linux
~~~

`uname -s` chạy **bên trong container** để hỏi hệ điều hành/kernel mà tiến trình nhìn thấy. Nếu máy Windows hiện ra trong terminal nhưng lệnh trả `Linux`, đó là minh chứng dễ quan sát về môi trường kernel Linux phía sau Docker CLI. Lệnh `--rm` tự xóa container sau khi hoàn tất, còn image tải về vẫn có thể được cache.

Tiếp tục khởi động Nginx:

~~~powershell
docker run -d --name linux-web-lab -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker port linux-web-lab
curl.exe http://127.0.0.1:8080/
~~~

Ý nghĩa:

- `-d` chạy Nginx nền trong Linux container.
- `-p 127.0.0.1:8080:80` công bố **cổng 80 của container** ra **cổng 8080 trên loopback của host**.
- `curl.exe` ở PowerShell gửi HTTP request từ phía Windows, nhưng phản hồi được xử lý bởi Nginx bên trong container Linux.
- `docker port` cho biết thông tin ánh xạ cổng thực tế.

Nếu đã bật Docker Desktop integration với Ubuntu, mở terminal Ubuntu và chạy:

~~~bash
docker ps
docker logs --tail 20 linux-web-lab
curl -I http://127.0.0.1:8080/
~~~

Tùy cấu hình WSL networking, cơ chế localhost forwarding và cách Docker Desktop tích hợp mạng, truy cập cổng từ Ubuntu có thể chịu điều kiện riêng. Nếu `docker ps` trong Ubuntu vẫn thấy `linux-web-lab`, điều đó cho biết CLI của Ubuntu đang truy cập được Engine quản lý container; **khả năng truy cập HTTP qua localhost là một phép kiểm tra mạng khác**. Có thể dùng `docker logs` để quan sát yêu cầu đã được Nginx phục vụ hay chưa.

Dừng và dọn container thử nghiệm từ PowerShell hoặc từ Ubuntu đang kết nối cùng Engine:

~~~bash
docker rm -f linux-web-lab
~~~

**Tự giải thích:** vì sao terminal Windows chạy lệnh Docker nhưng `uname -s` bên trong container trả về `Linux`? Thành phần nào nhận Docker API? Kernel của Windows, kernel WSL 2 và Linux container đóng vai trò gì trong quá trình này?

## 6. Ba lớp kết nối dễ nhầm lẫn

Trong mô hình có Windows, WSL 2, VM và container, “không kết nối được” có thể chỉ ra nhiều lỗi rất khác nhau.

### 6.1. Kết nối CLI → Docker Engine

Đây là kết nối **để quản lý Docker**. Ví dụ:

~~~bash
docker ps
docker image ls
docker compose ls
~~~

Nếu các lệnh này báo không kết nối được daemon, chưa cần kiểm tra ứng dụng web: hãy kiểm tra Docker Desktop có chạy, Docker CLI có sẵn ở terminal, context/endpoint có đúng và WSL integration có bật cho distro không.

Khi sử dụng **Docker Desktop WSL 2 backend**, chạy `sudo systemctl start docker` trong Ubuntu sẽ không phải cách khắc phục đúng cho Engine do Docker Desktop quản lý. Lệnh đó chỉ có ý nghĩa nếu bạn **cố ý cài Docker Engine riêng trong Ubuntu** và distro có cấu hình dịch vụ phù hợp.

### 6.2. Kết nối host/VM → cổng công bố của container

Đây là kết nối **đến ứng dụng**. Ví dụ:

~~~bash
docker run -d --name port-demo -p 127.0.0.1:8080:80 nginx:alpine
~~~

Có ba khái niệm địa chỉ khác nhau:

| Địa chỉ/vị trí | Ý nghĩa |
|---|---|
| `127.0.0.1` **trên Windows** | Loopback của Windows host, nơi Docker Desktop có thể công bố cổng ứng dụng |
| `127.0.0.1` **trong container** | Loopback của **chính container ấy** |
| IP/network của container | Địa chỉ container trong mạng Docker, thường là địa chỉ nội bộ được quản lý và có thể thay đổi |

Trong chuỗi `-p 127.0.0.1:8080:80`, phần `127.0.0.1:8080` chỉ **địa chỉ/cổng công bố ở phía host**, còn `80` là cổng bên trong container. Nếu ứng dụng trong container chỉ lắng nghe trên loopback container thay vì địa chỉ phù hợp để nhận kết nối bên ngoài network namespace, ánh xạ cổng có thể không hoạt động như mong đợi. Nginx trong image ví dụ đã được cấu hình lắng nghe phù hợp.

Xuất bản cổng bằng `-p 8080:80` không ràng buộc địa chỉ host theo cách cụ thể như ví dụ có `127.0.0.1`; tùy mặc định, nó có thể làm dịch vụ nghe trên các interface bên ngoài. Trong môi trường học tập hoặc khi chưa cần truy cập từ LAN, **ràng buộc 127.0.0.1** giúp giảm phạm vi tiếp xúc mạng.

Các chế độ networking của WSL 2 (chẳng hạn NAT hoặc mirrored khi hệ thống hỗ trợ), firewall, VPN và cách Docker Desktop công bố cổng đều có thể tác động khả năng truy cập từ Windows/WSL/mạng LAN. **Không dựa vào IP động của WSL 2 hoặc container làm địa chỉ cố định trong cấu hình ứng dụng**.

Sau thử nghiệm:

~~~bash
docker rm -f port-demo
~~~

### 6.3. Kết nối container ↔ container

Đây là kết nối giữa các **dịch vụ ứng dụng** trong Docker network. Khi hai container ở cùng một **user-defined Docker network**, chúng thường có thể phân giải DNS tên container/service phù hợp.

Ví dụ:

~~~bash
docker network create service-lab
docker run -d --name cache-lab --network service-lab redis:7-alpine
docker run --rm --network service-lab redis:7-alpine redis-cli -h cache-lab ping
~~~

Kết quả mong đợi:

~~~text
PONG
~~~

Redis không cần công bố cổng 6379 ra Windows để container client trên cùng network truy cập được Redis. Trong ứng dụng nhiều dịch vụ bằng **Docker Compose**, Compose thường tạo network mặc định và cung cấp DNS theo **tên service**, ví dụ `redis` hay `db`.

Dọn tài nguyên lab:

~~~bash
docker rm -f cache-lab
docker network rm service-lab
~~~

**Quy tắc nhớ:** “CLI không quản lý được container” là lỗi hướng **CLI → Engine**; “trình duyệt không vào được web” là lỗi hướng **host → cổng ứng dụng**; “app không gọi được Redis” là lỗi hướng **container → container**. Các phép kiểm tra và cách sửa khác nhau.

## 7. File, volume và vị trí lưu dữ liệu khi Docker chạy trong VM

Vì Engine đặt trong Linux VM/WSL backend, nơi chứa dữ liệu của Docker có thể **khác nơi bạn đang mở terminal**.

### 7.1. Image layer, filesystem container và named volume

- **Image layer** và lớp ghi của container do Docker Engine quản lý trong vùng lưu trữ thuộc môi trường Linux của Engine.
- **Named volume** cũng do Docker Engine quản lý. Volume có thể tồn tại sau khi container bị xóa và giúp tách dữ liệu ứng dụng khỏi vòng đời container.
- **Bind mount** gắn một đường dẫn thư mục/file của máy làm việc vào container; với Docker Desktop, việc này có thể cần cơ chế chia sẻ và chuyển đổi đường dẫn host ↔ VM.

Thử named volume để hiểu sự khác biệt:

~~~bash
docker volume create kernel-lab-data
docker run --rm -v kernel-lab-data:/data alpine:3.21 sh -c "echo persisted > /data/example.txt"
docker run --rm -v kernel-lab-data:/data alpine:3.21 cat /data/example.txt
~~~

Kết quả mong đợi là `persisted`. Container thứ nhất đã bị xóa sau khi ghi nhưng volume vẫn tồn tại nên container thứ hai đọc được dữ liệu.

Nếu đây chỉ là dữ liệu thử nghiệm và không cần nữa:

~~~bash
docker volume rm kernel-lab-data
~~~

Không nên tự sửa nội dung trong thư mục hệ thống nội bộ của Docker Desktop/VM bằng trình quản lý tệp của Windows hoặc macOS. Sử dụng volume mount, lệnh Docker và công cụ backup được thiết kế phù hợp. **Named volume không thay thế backup**: reset Docker Desktop, xóa volume hoặc hỏng vùng lưu trữ VM vẫn có thể khiến dữ liệu mất.

### 7.2. Tại sao vị trí đặt mã nguồn ảnh hưởng hiệu năng build?

Giả sử bạn dùng Ubuntu WSL 2 làm nơi phát triển:

- Mã nguồn tại `~/projects/my-app` thường nằm trên **filesystem Linux** của distro WSL 2.
- Mã nguồn tại `/mnt/c/Users/...` được truy cập từ Ubuntu qua lớp tích hợp với filesystem Windows.

Với workload có **nhiều file nhỏ**, chẳng hạn `npm install`, build context lớn, quét dependency hoặc nhiều lần truy cập file, hiệu năng thường tốt hơn khi mã nguồn và dữ liệu thao tác trực tiếp nằm trong filesystem Linux của distro WSL 2, gần với công cụ Linux. Mức chênh lệch thực tế tùy phiên bản WSL/Docker và loại dự án.

Một cách làm việc thường dùng là đặt repository trong `~/projects` của Ubuntu và mở bằng editor có hỗ trợ WSL từ Windows. Khi dùng **Docker Desktop WSL integration**, CLI trong Ubuntu có thể build image từ thư mục này mà không cần sao chép mã nguồn sang ổ C.

Với bind mount trên Docker Desktop, cần kiểm tra đường dẫn **được hiểu theo phía nào** và mức độ file sharing. Ví dụ cú pháp sau chạy từ shell Linux trong WSL đã tích hợp Docker:

~~~bash
docker run --rm -v "$PWD":/workspace -w /workspace alpine:3.21 ls -la
~~~

`"$PWD"` được shell Linux mở rộng thành đường dẫn thư mục hiện hành. Tùy shell và hệ điều hành, cách chuyển đường dẫn khi chạy cùng ý tưởng từ PowerShell/macOS sẽ khác. Trong Dockerfile, chú ý permission, executable bit và line ending (`LF`/`CRLF`) vì các bước build thực hiện trong môi trường Linux.

**Liên hệ BuildKit:** Khi `docker build` diễn ra, Docker CLI/builder lấy build context, thực thi các bước Dockerfile trong môi trường có các khả năng Linux phù hợp và tạo image layer. File sharing chậm, build context quá lớn hoặc permission không phù hợp đều có thể làm build chậm/lỗi; `.dockerignore` và tổ chức mã nguồn giúp giảm chi phí này.

## 8. CPU, RAM, disk và ranh giới bảo mật

### 8.1. Cần nhớ có hai mức tài nguyên

Trên Windows/macOS dùng Linux VM, **container không thể dùng vượt quá những gì VM/backend có thể nhận được**, và VM cũng bị giới hạn bởi phần cứng host. Một container có thể chịu giới hạn tài nguyên của riêng nó (cgroups) bên trong môi trường Linux.

Ví dụ khai báo trong `compose.yaml`:

~~~yaml
services:
  app:
    image: nginx:alpine
    mem_limit: 256m
    cpus: 0.5
~~~

Đây là ví dụ *một service* để minh họa giới hạn container, không phải cấu hình cần áp dụng máy móc cho mọi ứng dụng. Quan sát tài nguyên bằng:

~~~bash
docker stats --no-stream
docker info
~~~

Với WSL 2, Windows có các cơ chế cấu hình tài nguyên cho VM WSL. Tệp `%UserProfile%\.wslconfig` ở **phía Windows** có thể dùng thiết lập mức WSL 2 toàn hệ thống, ví dụ:

~~~ini
[wsl2]
memory=6GB
processors=4
swap=2GB
~~~

Đây **chỉ là cấu hình minh họa**; chọn giá trị dựa trên RAM/CPU thực của máy và nhu cầu workload. Thay đổi một số thiết lập WSL có thể cần `wsl --shutdown` rồi khởi động lại WSL/Docker Desktop; lệnh đó **dừng các distro WSL đang chạy và có thể gián đoạn container/workload**, nên chỉ thực hiện khi đã dừng công việc cần thiết. Với Docker Desktop dùng Hyper-V backend, cách cấu hình tài nguyên VM có thể nằm trong phần Resource settings của Docker Desktop thay vì `.wslconfig`.

Dung lượng image, container và volume cũng tiêu thụ ổ đĩa của host thông qua vùng lưu trữ Docker/VM. Khi ổ đĩa đầy, build và ứng dụng có thể lỗi dù bên trong container còn hiển thị filesystem mount bình thường. Sử dụng các lệnh quan sát trước khi dọn dữ liệu:

~~~bash
docker system df
docker volume ls
docker image ls
~~~

Không xóa toàn bộ image, volume hay reset dữ liệu Docker Desktop khi chưa xác định dữ liệu nào cần giữ.

### 8.2. VM không tự động biến mọi container thành an toàn

Có VM bảo vệ một số ranh giới giữa Windows/macOS host và Linux kernel, nhưng **mọi Linux container trong cùng môi trường Engine vẫn dùng chung Linux kernel**. Nếu container chạy quá nhiều quyền, mount Docker socket hoặc expose dịch vụ không cần thiết, mức độ rủi ro tăng lên.

Các nguyên tắc cần áp dụng trong quá trình học và triển khai:

1. **Tin cậy image:** ưu tiên image từ nguồn có thể xác minh, dùng version/digest rõ ràng khi phát hành; quét lỗ hổng và kiểm tra dependency/SBOM trong quy trình build.
2. **Giảm đặc quyền:** dùng user không phải root khi phù hợp, hạn chế capability, không dùng `--privileged` hoặc mount Docker socket nếu không thực sự cần.
3. **Bảo vệ endpoint quản trị:** quyền truy cập Docker Engine thường tương đương quyền quản trị rất cao đối với môi trường Docker. Không mở Docker API/daemon ra mạng không tin cậy.
4. **Giảm bề mặt mạng:** công bố đúng những cổng cần thiết; dịch vụ dữ liệu như Redis nên nằm trong mạng nội bộ của ứng dụng.
5. **Phân tách dữ liệu:** hạn chế chia sẻ thư mục nhạy cảm của host vào container; quản lý secrets bằng cơ chế phù hợp, không nhúng vào image; thực hiện backup và thử khôi phục.
6. **Cập nhật hệ thống:** duy trì Docker Desktop, thành phần WSL/Linux kernel, image nền và runtime theo chính sách cập nhật đã kiểm thử.

Docker Desktop, WSL và VM cung cấp nền tảng chạy Linux; những kiểm soát trên vẫn cần thiết để bảo vệ chuỗi cung ứng và hệ thống khi vận hành.

## 9. Bảng xử lý sự cố cài đặt và kết nối

| Biểu hiện | Khả năng cần kiểm tra | Phép kiểm và hướng xử lý |
|---|---|---|
| `wsl` không sử dụng được hoặc không có distro WSL 2 | Windows/WSL chưa cài hoặc không đáp ứng yêu cầu; CPU virtualization hoặc tính năng cần thiết chưa bật | Trong **PowerShell**: `wsl --status`, `wsl --list --verbose`; xem yêu cầu của bản Windows và Docker Desktop hiện tại |
| Ubuntu hiển thị VERSION 1 | Distro chưa ở WSL 2 | Dùng `wsl --set-version <DistroName> 2` với đúng tên distro; kiểm tra các yêu cầu WSL 2 |
| `docker: command not found` trong Ubuntu | CLI chưa được cung cấp vào distro, hoặc tích hợp Docker Desktop chưa bật | Kiểm tra Docker Desktop đã cài và **WSL Integration** dành cho distro |
| `Cannot connect to the Docker daemon` | Docker Desktop/Engine chưa chạy; context hoặc `DOCKER_HOST` sai; tích hợp bị gián đoạn | `docker version`, `docker context ls`, `docker info`; khởi động/kiểm tra Engine phù hợp |
| PowerShell thấy container nhưng Ubuntu không thấy | Hai CLI đang dùng Engine/context/endpoint khác nhau | So sánh `docker context ls`, `docker info` và `DOCKER_HOST` ở từng terminal; xác định có Engine riêng trong WSL hay không |
| `docker info` báo OSType windows khi định chạy Linux image | Đang trỏ đến Windows Engine/chế độ Windows containers | Chuyển sang Linux containers/backend Linux nếu môi trường hỗ trợ, xác minh lại `OSType: linux` |
| `docker ps` thành công nhưng `localhost:8080` không vào được | Ứng dụng chưa chạy/sẵn sàng, chưa publish cổng đúng, xung đột cổng, firewall hoặc forwarding | `docker ps`, `docker port <name>`, `docker logs <name>`; kiểm tra host port và cổng ứng dụng |
| Web chạy từ Windows nhưng không truy cập được từ máy khác | Đang bind `127.0.0.1`, firewall, NAT/mạng host hoặc chính sách mạng | Xác định yêu cầu truy cập, chỉ công bố interface phù hợp và thêm kiểm soát bảo mật |
| Build rất chậm với mã nguồn trên `/mnt/c` | Chi phí truy cập filesystem Windows từ công cụ Linux, build context lớn | So sánh build khi đặt repo trong filesystem Linux WSL; dùng `.dockerignore`, cache và đo lại |
| Thấy lỗi permission hoặc script `/bin/sh^M` | Khác biệt permission/executable bit hoặc line ending giữa Windows và Linux | Kiểm tra quyền file, shebang, LF/CRLF, cách mount/build context |
| Container báo thiếu bộ nhớ hoặc build bị kill | Giới hạn container/VM/WSL hoặc áp lực bộ nhớ host | `docker stats`, `docker info`; kiểm tra cgroups, tài nguyên WSL/VM và log tiến trình |
| Dữ liệu mất sau reset hoặc xóa volume | Dữ liệu chỉ lưu lớp ghi container, volume đã xóa, hoặc reset vùng lưu trữ Docker | Xác nhận mount, cơ chế persistence và backup; khôi phục dữ liệu từ bản sao đã kiểm thử |

**Quy trình chẩn đoán ngắn:** xác định terminal đang chạy ở **Windows hay Linux** → kiểm tra **CLI có thấy Engine** → xác định **Engine Linux hay Windows** → kiểm tra **container đang chạy/healthy** → kiểm tra **port/network** → kiểm tra **file, volume và tài nguyên**. Khi một bước đã qua, chuyển sang bước kế tiếp thay vì thay đổi ngẫu nhiên nhiều cấu hình cùng lúc.

## 10. Thực hành tổng hợp và tự đánh giá

Hoàn thành bài tập sau với máy Windows có WSL 2 và Docker Desktop WSL backend, hoặc điều chỉnh phần CLI/VM theo máy macOS hay Linux của bạn.

**Tình huống:** bạn nhận một dự án ứng dụng web container hóa. Trên Windows, lệnh Docker hoạt động trong PowerShell nhưng đồng nghiệp muốn phát triển bằng Ubuntu WSL 2. Dự án cần truy cập web qua cổng localhost, sử dụng một volume lưu dữ liệu và có khả năng build image từ source trong WSL.

Các minh chứng nên có:

| Bước | Việc cần làm | Kết quả phải lý giải được |
|---|---|---|
| 1 | Chạy `wsl --status`, `wsl --list --verbose` trong PowerShell | Distro nào đang ở WSL 2? Kernel Linux được cung cấp ở đâu? |
| 2 | Chạy `docker version`, `docker context ls`, `docker info --format '{{.OSType}}'` từ PowerShell | CLI đang kết nối Engine nào? Engine chạy Linux containers không? |
| 3 | Lặp lại phép kiểm từ Ubuntu WSL nếu có tích hợp | Hai CLI có cùng thấy bộ container/image không? Nếu không, do đâu? |
| 4 | Chạy `docker run --rm alpine:3.21 uname -s` | Vì sao lệnh cho ra `Linux` trên máy Windows? |
| 5 | Chạy Nginx với `-p 127.0.0.1:8080:80` và gọi từ Windows | Yêu cầu HTTP đi qua những lớp nào? `127.0.0.1` ở đâu? |
| 6 | Ghi và đọc dữ liệu qua named volume từ hai container khác nhau | Dữ liệu nằm trong phạm vi Engine/VM nào và vì sao còn tồn tại? |
| 7 | Đặt source ở filesystem Linux WSL và thử bind mount hoặc build một Dockerfile đơn giản | Khác biệt đường dẫn, quyền và hiệu năng so với `/mnt/c` |
| 8 | Dùng `docker stats --no-stream` và `docker system df` | Container, VM và host phân chia trách nhiệm tài nguyên thế nào? |

Ba câu hỏi tự kiểm tra cuối bài:

1. **WSL 2 có phải là máy ảo không?** Có: WSL 2 sử dụng Linux kernel trong một VM được Windows quản lý. Tên gọi “WSL 2 backend” nhấn mạnh kiểu tích hợp và cách quản lý môi trường Linux, không phủ nhận lớp ảo hóa.
2. **Vì sao không phải cài Docker Engine riêng trong Ubuntu khi Docker Desktop đã bật WSL integration?** Vì CLI ở Ubuntu có thể sử dụng Engine do Docker Desktop quản lý. Chỉ cần thêm Engine riêng khi có lý do và đã kiểm soát rõ daemon/context.
3. **Tại sao container không nhìn thấy `localhost` của Windows như `localhost` của chính nó?** Vì container có network namespace riêng; localhost trong container trỏ tới container. Docker publish port, network, DNS và cơ chế forwarding của VM/WSL cung cấp các đường giao tiếp có chủ đích.

Khi có thể giải thích **Docker CLI ở đâu, Engine ở đâu, Linux kernel nào phục vụ container, và request/file/volume đi qua ranh giới nào**, bạn đã nắm được nền tảng cài đặt và kết nối. Từ đó, việc triển khai image, xây dựng bằng Dockerfile/BuildKit, phối hợp dịch vụ bằng Compose, giới hạn tài nguyên và xử lý sự cố sẽ có mô hình kỹ thuật rõ ràng thay vì chỉ thử từng lệnh.
