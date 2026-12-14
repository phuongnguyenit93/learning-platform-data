# Docker Desktop và ranh giới giữa máy cá nhân với máy ảo Linux

Khi chạy `docker run` trên macOS hoặc Windows, nhiều người hình dung container đang chạy trực tiếp “trong máy tính” và bị cô lập hoàn toàn khỏi hệ điều hành cá nhân. Với **Docker Desktop chạy Linux containers**, thực tế thường có ít nhất **ba lớp**: **máy cá nhân (host)** → **môi trường Linux/VM do Docker Desktop quản lý** → **container**. Docker Desktop còn tạo các cầu nối có chủ đích cho file sharing, Docker Engine API, cổng mạng, credential helpers và công cụ phát triển. Chính các cầu nối này quyết định ranh giới bảo mật có hiệu lực đến đâu.

Bài thuộc chương **Môi trường đặc thù** trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mục tiêu của mô-đun là bảo vệ container suốt vòng đời **build → phân phối → chạy**: image, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, secrets, Pod/Kubernetes, giám sát runtime và xử lý sự cố. Ở đây, ta đặt các biện pháp ấy vào bối cảnh **laptop/desktop của lập trình viên** — nơi tài khoản cá nhân, thư mục mã nguồn, khóa SSH, kubeconfig, token cloud và dịch vụ localhost có thể cùng tồn tại với những image chưa được tin cậy.

> **Nguyên tắc cốt lõi:** VM của Docker Desktop tạo thêm một ranh giới cô lập kernel, nhưng **quyền điều khiển Docker daemon, bind mount thư mục host, cổng được publish và các tích hợp host↔VM** có thể đưa dữ liệu hoặc khả năng điều khiển xuyên qua ranh giới đó. “Chạy trong VM” **không** đồng nghĩa “không thể ảnh hưởng máy cá nhân”.

Trong bài, **host** là hệ điều hành máy cá nhân (Windows/macOS/Linux); **Linux VM** là môi trường Docker Desktop vận hành để cung cấp Linux kernel/Engine; **container** là workload sử dụng Linux kernel của môi trường chạy. Khi dùng WSL2, cần phân biệt thêm **WSL distro của lập trình viên** và **môi trường Engine của Docker Desktop** — chúng không mặc nhiên là cùng một filesystem/nhóm tiến trình.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ đúng luồng host → Docker Desktop Linux VM → Docker Engine → Linux container và phân biệt kernel, filesystem, network, danh tính và API tại mỗi lớp.
2. Mô tả khác biệt giữa Docker Desktop trên Windows/WSL2, Windows/Hyper-V, macOS, Linux và **Docker Engine native trên Linux**.
3. Phân tích đường đi của bind mount/file sharing, volume, Docker socket, credential store, `localhost`, published ports và `host.docker.internal`.
4. Nhận biết vì sao `--privileged`, host namespaces, Docker daemon API hoặc mount thư mục nhạy cảm có thể phá vỡ giả định cách ly.
5. Lựa chọn và kiểm chứng các phòng vệ thích hợp: tài khoản ít quyền, giới hạn filesystem, network, ECI nếu được hỗ trợ, signed image, SBOM, secrets, context và chính sách Dev Containers.
6. Hoàn thành lab **chỉ đọc**, lab **bind mount với dữ liệu giả**, lab **port publishing localhost** mà không cấp quyền host hoặc sử dụng credential thật.
7. Xây dựng checklist phát hiện rủi ro và runbook xử lý khi một container/devcontainer bị nghi truy cập host, Docker Engine hoặc tài khoản cloud.

## 1. Kiến trúc: ba ranh giới chính và các cầu nối

```mermaid
flowchart TD
    subgraph HOST["Máy cá nhân: Windows / macOS / Linux"]
      DEV["IDE, Terminal, trình duyệt"]
      FILE["Workspace, SSH keys, cloud credentials"]
      PORT["Dịch vụ và firewall của host"]
    end
    subgraph VM["Môi trường Linux VM do Docker Desktop quản lý"]
      CLI["Docker Engine API / daemon"]
      FS["Filesystem và volumes trong VM"]
      NET["Mạng ảo / NAT / forward"]
      subgraph C["Linux container"]
        PROC["Process + namespaces + cgroups"]
      end
    end
    DEV -->|"Docker CLI / context"| CLI
    FILE <-->|"File sharing / bind mount có cấu hình"| FS
    FS -->|"Mount"| PROC
    CLI -->|"Tạo và quản lý"| PROC
    PORT <-->|"Port forwarding / published ports"| NET
    NET --> PROC
    PROC -.->|"host.docker.internal: đường kết nối được hỗ trợ"| PORT
```

Các mũi tên diễn tả **giao diện trao đổi**, không phải tất cả quyền đều được bật mặc định. Cách triển khai VM, mạng và chia sẻ file thay đổi theo OS, Docker Desktop version, backend và cấu hình tổ chức.

### 1.1 Ranh giới kernel

Linux container dùng **Linux kernel của môi trường Engine**. Khi host là Windows hoặc macOS, chúng **không dùng trực tiếp kernel Windows/macOS**. Container chia sẻ kernel Linux với các container khác trong cùng môi trường Engine; Linux namespaces, cgroups, capabilities, seccomp và LSM (nếu có) bảo vệ ở lớp này.

Máy ảo bổ sung ranh giới host kernel ↔ guest kernel; nó **không** thay thế việc giảm quyền bên trong container. Root trong container không mặc nhiên là root trên macOS/Windows, nhưng root/privileged trong Linux VM vẫn là rủi ro lớn nếu truy cập được Docker daemon, host shares hoặc thành phần tích hợp.

### 1.2 Ranh giới filesystem

Filesystem của image và **named volumes** thường được Docker Engine quản lý trong môi trường Linux, không đồng nhất với thư mục Documents của host. Ngược lại, **bind mount** và file sharing cố ý đưa đường dẫn từ máy cá nhân/WSL vào container. Mount read-write cho mã không tin cậy có thể sửa dữ liệu mà người dùng host sở hữu.

### 1.3 Ranh giới network

Container thường có network namespace/IP riêng trong mạng Linux do Engine quản lý. Docker Desktop sử dụng các cơ chế forwarding/NAT để container có thể nói chuyện với host hoặc publish dịch vụ ra host. Một port `-p 127.0.0.1:18080:8000` là **đường mở từ host vào container** theo địa chỉ bind chỉ định, không phải bằng chứng container “ở cùng network namespace” với host.

### 1.4 Ranh giới điều khiển

Docker CLI chỉ là **client**. Khi gõ `docker run`, client gửi yêu cầu tới **Docker Engine API** của context đang hoạt động. Ai có quyền điều khiển API này có thể yêu cầu tạo container mới, mount file được chia sẻ và cấu hình mạng/privileges trong phạm vi Engine. Do đó socket/API có mức nhạy cảm tương tự một khả năng quản trị môi trường Docker, **không phải chỉ là file để đọc trạng thái**.

## 2. Docker Desktop trên các hệ điều hành

| Môi trường | Linux containers chạy ở đâu? | Tích hợp cần kiểm tra | Nhầm lẫn thường gặp |
| --- | --- | --- | --- |
| **Windows + WSL2 backend** | Docker Desktop vận hành Engine trong môi trường Linux dựa trên WSL2/VM | WSL integration vào distro, path mapping, networking, credential stores | Tưởng shell Ubuntu/WSL và Docker Engine là cùng một hệ thống file/quyền |
| **Windows + Hyper-V backend** | Linux VM do Docker Desktop quản lý qua Hyper-V theo cấu hình | Shared folders, VPN/firewall, CLI/context và network forwarding | Tưởng Linux container chạy trực tiếp trên Windows kernel |
| **macOS + Docker Desktop** | Linux VM được vận hành qua công nghệ ảo hóa được Desktop hỗ trợ | VirtioFS/file sharing, port forwarding, socket, Desktop permissions | Tưởng `/Users/...` trong container là đường dẫn macOS sẵn có |
| **Linux + Docker Desktop** | Docker Desktop có VM/môi trường Engine riêng | Context `desktop-linux`, socket/paths và file sharing | Nhầm với **Docker Engine native** trực tiếp trên Linux |
| **Linux + Docker Engine native** | Linux containers dùng kernel của host Linux | Docker daemon host, rootless/rootful engine, kernel/LSM | Áp giả định “luôn có Linux VM” vào Engine native |

**Ngoài phạm vi chính:** Docker Desktop có thể chuyển sang **Windows containers** trên Windows (khi hệ điều hành/edition và cấu hình hỗ trợ). Lúc đó mô hình kernel và isolation khác với Linux-container VM. Trước khi dùng bài này để phân tích threat model, xác định Docker đang chạy **Linux containers** hay **Windows containers**.

### 2.1 Windows với WSL2: đừng nhầm ba filesystem

Một máy Windows dùng WSL2 có thể nhìn thấy:

1. Filesystem Windows, ví dụ `C:\Users\...\Documents`.
2. Filesystem của distro WSL, ví dụ `/home/developer/project`.
3. Filesystem/volumes do Docker Desktop Engine quản lý, không đồng nghĩa với hai vị trí trên.

WSL integration cho phép người dùng chạy Docker CLI từ distro đã bật tích hợp và truy cập Docker Engine của Desktop. **Được tích hợp** không có nghĩa mọi process trong container tự đọc được toàn bộ filesystem của distro hoặc Windows. Quyền xuất hiện khi có **bind mount, đường chia sẻ, Engine API, credential exposure** hoặc cơ chế tích hợp cụ thể.

Đặt mã nguồn trong filesystem WSL thường có đặc tính I/O và quyền file khác với việc truy cập qua `/mnt/c`. Khi bind mount đường dẫn nào, cần đánh giá **nguồn thật** của dữ liệu và người dùng nào có quyền sửa nó. Đừng tùy tiện mount cả `/mnt/c/Users` hoặc `/home/developer` chỉ vì tiện.

### 2.2 macOS: VM vẫn có cầu nối host

Docker Desktop chia sẻ các đường dẫn được phép từ host vào Linux VM bằng cơ chế file-sharing được phiên bản/hypervisor hỗ trợ (chẳng hạn VirtioFS). Container chỉ thấy thư mục host nếu có đường mount hoặc tích hợp tương ứng. Ngược lại, Docker Desktop có thể forward một cổng từ container ra `localhost` trên macOS. Cả hai đều là **mặt phẳng kết nối** cần security review.

Không dựa vào việc container chạy `uname -s` trả `Linux` để kết luận host macOS tuyệt đối không bị tác động; đó chỉ xác nhận kernel mà process container nhìn thấy.

### 2.3 Linux Docker Desktop khác Engine native

Trên Linux, có thể tồn tại **hai môi trường Engine khác nhau**: Docker Desktop VM và Docker Engine cài trực tiếp trên host. Lệnh `docker context show` và `docker context inspect` là cách bắt đầu xác minh client đang gửi yêu cầu tới đâu. Một container chạy bằng context native có thể không hưởng ranh giới VM của Docker Desktop. Đừng tự giả định context hiện tại luôn là `desktop-linux` hoặc `default`; tên thay đổi theo cấu hình.

## 3. Trust boundary: điều gì bảo vệ, điều gì đi xuyên?

| Tài sản/khả năng | Bình thường nằm ở đâu? | Điều kiện có thể đi xuyên ranh giới |
| --- | --- | --- |
| Kernel Windows/macOS | Host | VM escape/integration vulnerability; không phải mount thông thường |
| Linux kernel/container runtime | Docker Desktop Linux environment | Container `--privileged`, host namespaces, runtime/kernel vulnerabilities |
| Mã nguồn/dữ liệu host | Host hoặc WSL distro | Bind mounts, file sharing, devcontainer workspace, sync tool |
| Docker Engine control | Engine API/socket | Người dùng Docker CLI, ứng dụng có quyền truy cập socket/API, extension/controller |
| Registry credentials | Credential helper/config của client/host | Mount `.docker`, log, môi trường, truyền vào container/BuildKit sai cách |
| SSH/cloud/kubeconfig | Host/WSL user home, đôi khi agent | Mount `~/.ssh`, `~/.aws`, `~/.kube`, SSH agent socket hoặc biến môi trường |
| Dịch vụ trên host | Host networking stack | Published ports, `host.docker.internal`, proxy/forwarding |
| Named volumes | Docker Engine VM/môi trường Linux | Pod/container được gắn volume; backup/export, Docker API |
| Kubernetes local cluster | Docker Desktop environment nếu bật tính năng | Kubeconfig/context, API exposure, container images, mounts và cluster RBAC |

**Mô hình nhiều lớp:** VM isolation + Engine API access control + least-privilege container + host mounts tối thiểu + network controls + supply-chain verification. Không có một thành phần đơn lẻ nào thay được toàn bộ.

## 4. Docker Engine API và socket: ranh giới đặc biệt nhạy cảm

### 4.1 Vì sao quyền Docker API là quyền mạnh?

Một client được phép điều khiển Docker Engine có thể yêu cầu Engine thực hiện các thao tác do quyền của daemon cho phép, chẳng hạn tạo container, mount host/VM paths có quyền, mở ports hoặc cấu hình container đặc quyền. Tài khoản không có quyền quản trị hệ điều hành host **vẫn có thể có quyền rất mạnh đối với môi trường Docker**, nhất là khi Engine được tích hợp với tài nguyên của host.

Trên Linux Docker Engine native, thành viên nhóm `docker` thường có quyền tương đương root đối với daemon **rootful**. Với Docker Desktop, quyền socket/client vẫn phải được xem là **quyền quản trị Engine và các đường tích hợp**, dù lớp VM thay đổi phạm vi ảnh hưởng trực tiếp đến host. Không đánh đồng “root trong container”, “root trong Linux VM”, “quyền Docker Engine” và “administrator của Windows/macOS” — nhưng cũng không coi bất kỳ quyền nào trong số này là vô hại.

### 4.2 Những cấu hình rủi ro

- Mount socket Docker vào container phát triển, CI runner hoặc image bên thứ ba: ví dụ nguồn `/var/run/docker.sock`. Đây là **đường cấp quyền điều khiển daemon**, không phải một “volume chỉ để chạy docker build”.
- Bật Docker Engine TCP endpoint không có xác thực/TLS, ví dụ cổng lịch sử `2375`. Ngay cả giới hạn `localhost` cũng có thể bị process cục bộ hoặc tích hợp WSL lạm dụng; **không** mở công khai ra mạng.
- Gắn credential helper/config Docker vào container hoặc chạy script không tin cậy trên host có sẵn Docker credentials.
- Cho extension, IDE plugin hoặc Dev Container không tin cậy sử dụng Docker API mà không review.
- Sử dụng context trỏ remote Engine một cách vô ý; lệnh có thể sửa/xóa tài nguyên ngoài máy cá nhân.

**Không thực hành** mount Docker socket vào image lạ hay bật endpoint TCP không TLS. Đây là ví dụ để kiểm toán và chặn bằng chính sách, không phải bước demo.

### 4.3 Cách giảm rủi ro

1. Chỉ cấp quyền Docker Desktop/Engine cho người và automation thực sự cần; bảo vệ session hệ điều hành.
2. Không mount socket vào workload mặc định. Nếu cần build trong CI, đánh giá builder cách ly, rootless BuildKit hoặc dịch vụ build được quản lý phù hợp threat model.
3. Không mở TCP Docker API không TLS; nếu quản lý từ xa cần kênh được xác thực/mã hóa và quyền mạng hẹp.
4. Kiểm tra `docker context` trước lệnh ảnh hưởng lớn; phân tách context local, staging, production.
5. Không chia sẻ tùy tiện thư mục `.docker`, SSH agent hay cloud credentials cho devcontainer.
6. Thu log và cảnh báo tạo container privileged, socket mounts, port wildcard và thay đổi Docker Desktop settings (theo khả năng telemetry).

## 5. File sharing, bind mounts và volumes

### 5.1 Ba trường hợp khác nhau

| Trường hợp | Ví dụ | Phạm vi và rủi ro |
| --- | --- | --- |
| **Image filesystem** | File từ image layers | Mặc định là view có writable layer riêng của container; image có thể mang secret nếu build sai |
| **Named Docker volume** | `docker volume create demo-data` | Dữ liệu do Engine quản lý trong môi trường Linux; tồn tại sau khi container bị xóa theo lifecycle |
| **Bind mount** | `--mount type=bind,source=...,target=...` | Kết nối trực tiếp một path nguồn host/WSL/VM vào container; có thể đọc/sửa tùy mode/quyền |

Với bind mount `read-write`, code không tin cậy chạy trong container có thể sửa file mà ứng dụng host sau đó thực thi hoặc commit: source code, script, cấu hình IDE, test artifacts. Đây là một **đường từ container về host** dù kernel vẫn ở trong VM. Mount `read-only` giảm quyền ghi qua mount cụ thể, nhưng không bảo vệ khỏi đọc dữ liệu nhạy cảm hoặc quyền điều khiển daemon nếu socket đã được cấp.

### 5.2 Các đường dẫn tuyệt đối nên xem là nhạy cảm

- `~/.ssh`, agent socket SSH, private keys, known_hosts có quyền sửa.
- `~/.aws`, `~/.azure`, `~/.config/gcloud`, token cloud CLI, SSO caches.
- `~/.kube` và kubeconfig chứa credential, cluster endpoints hoặc exec-auth plugins.
- `~/.docker` và credential helper; ngay cả khi file config không chứa password plain text, nó có thể tham chiếu secret store.
- Thư mục `Documents`, Desktop, home của người dùng, repo có production secrets hoặc file `.env`.
- Docker daemon socket, host runtime sockets, Docker Desktop extensions/settings và các file chứa CI tokens.

Không mount toàn bộ `$HOME` chỉ để ứng dụng đọc một file YAML. Dùng path riêng chứa **dữ liệu tối thiểu**, mount `readonly` khi chỉ cần đọc và dùng secret manager/BuildKit secret mount cho dữ liệu nhạy cảm thay vì đưa vào image.

### 5.3 Cảnh báo về `:ro` và mount isolation

Read-only bind mount hạn chế ghi qua **mount đó** nhưng:

- không ngăn đọc dữ liệu đã đưa vào container;
- không tự bảo vệ các đường mount khác đang read-write;
- không bảo vệ host khi container còn Docker socket hoặc cơ chế điều khiển host khác;
- không ngăn việc thay đổi file nguồn **từ phía host** trong khi container đang đọc;
- không tự đảm bảo dữ liệu không có trong image layers, logs, dumps hoặc backup.

Thiết kế đúng gồm **không đưa dữ liệu nhạy cảm vào container từ đầu**, rồi mới chọn access mode, Linux user, quyền filesystem, mount options và telemetry.

## 6. Network: localhost của ai?

### 6.1 Ba góc nhìn `localhost`

- **Trong container có network namespace riêng:** `127.0.0.1` là loopback của container, không phải host.
- **Trên máy cá nhân:** `127.0.0.1` là loopback host. Docker Desktop có thể forward published port đến container.
- **Trong Linux VM / WSL distro:** mỗi môi trường có ngữ nghĩa network riêng; tích hợp localhost/forwarding phụ thuộc backend và phiên bản.

Ví dụ:

```bash
# Chỉ là cú pháp minh họa; không chạy trước khi xác minh image/port.
docker run --rm -p 127.0.0.1:18080:8000 IMAGE_AN_TOAN
```

Phần `127.0.0.1:18080` là địa chỉ/port **được publish trên host qua Docker Desktop**, phần `8000` là port trong container. Server **bên trong container** vẫn phải lắng nghe trên interface phù hợp (thường `0.0.0.0:8000`); nếu nó chỉ bind `127.0.0.1` **của container**, cơ chế forward có thể không truy cập được.

### 6.2 Bind theo loopback khác mở tất cả interface

| Published port | Ý nghĩa khái quát | Rủi ro |
| --- | --- | --- |
| `-p 127.0.0.1:18080:8000` | Chỉ định bind IPv4 loopback host | Giảm bề mặt LAN; vẫn truy cập được bởi process local và phụ thuộc triển khai forwarding |
| `-p 18080:8000` | Mặc định thường bind các địa chỉ host được cấu hình | Có thể được truy cập từ LAN/VPN, tùy firewall và Docker Desktop |
| `-p 0.0.0.0:18080:8000` | Bind trên mọi interface IPv4 phù hợp | Bề mặt truy cập rộng; không dùng cho service dev chứa dữ liệu nhạy cảm |
| Không publish port | Không mở cổng inbound host bằng `-p` | Không chứng minh container không có egress hoặc đường tích hợp khác |

Không dùng `docker ps` chỉ nhìn `PORTS` để khẳng định ứng dụng không thể truy cập qua mọi network path. Cần đánh giá host firewall, IPv6, VPN, proxy, Docker Desktop networking mode và các chuyển tiếp cổng khác. Các cơ chế bảo vệ localhost trên một số phiên bản/đường bridge có ngoại lệ lịch sử, vì vậy phải kiểm tra từ **môi trường truy cập phù hợp**.

### 6.3 `host.docker.internal` và đường về host

Trên Docker Desktop, hostname đặc biệt `host.docker.internal` thường được cung cấp để container truy cập một dịch vụ trên host. Đây là **một đường từ container tới host**, không phải tín hiệu rằng container đã “thoát VM”. Dịch vụ host vẫn cần bind interface phù hợp, firewall/access control và chính sách của hệ thống.

Đừng nhầm:

- `host.docker.internal`: hostname dành cho giao tiếp container → host được Docker Desktop hỗ trợ.
- `--network host`: một chế độ mạng riêng, khả năng hỗ trợ/giới hạn tùy Docker Desktop version, platform và cấu hình; không nên giả định tương đương host network trên Linux native.
- `docker0`, bridge IP, gateway, WSL virtual NIC: các địa chỉ triển khai có thể thay đổi, không hardcode thành giả định bảo mật.

Tránh dùng `--network host` chỉ để sửa lỗi kết nối trong dev. Trước hết xác định service lắng nghe ở đâu, DNS, publish rule và firewall.

## 7. Runtime permissions: VM không thay thế container hardening

### 7.1 Những cấu hình cần hạn chế

| Tùy chọn | Rủi ro | Phòng vệ |
| --- | --- | --- |
| `--privileged` | Mở rộng quyền thiết bị/capabilities trong Linux environment, có thể bỏ qua một số hạn chế runtime | Không dùng nếu không có nhu cầu và phê duyệt rõ |
| `--cap-add SYS_ADMIN` hoặc nhiều capabilities | Tăng bề mặt thao tác kernel/mount | `--cap-drop ALL` và chỉ bổ sung quyền thật sự cần |
| `--pid=host`, `--ipc=host` | Chia sẻ namespace host của Engine Linux | Dùng namespaces mặc định |
| `--network host` | Thay đổi ranh giới mạng và khả năng quan sát/port mapping | Dùng user-defined bridge, publish chính xác |
| `--user 0` | Process root trong container có nhiều quyền hơn cần thiết | Chạy non-root, phân quyền file phù hợp |
| Mount `docker.sock` | Trao quyền Engine API cho process container | Không mount; build qua builder an toàn |
| Mount host home read-write | Có thể sửa source/config/credentials host | Mount thư mục lab riêng, `readonly`, không mount secrets |
| Không giới hạn CPU/memory/PIDs | Dễ ảnh hưởng các container khác trong VM/host tài nguyên hữu hạn | Requests/limits trong Kubernetes, `--memory`/`--cpus`/`--pids-limit` trong Docker |

Trong Docker Desktop, `--privileged` không tự biến tiến trình thành Windows/macOS Administrator; nhưng có thể cho quyền rất lớn trong Linux VM, và khi kết hợp với host shares/sockets thì rủi ro xuyên biên giới tăng mạnh. Không nên dùng việc “vẫn nằm trong VM” để biện hộ cho các tùy chọn nguy hiểm.

### 7.2 Enhanced Container Isolation (ECI) và các giới hạn

Một số phiên bản/gói Docker Desktop cung cấp **Enhanced Container Isolation (ECI)**, sử dụng cơ chế cách ly bổ sung như user namespace và hạn chế một số đường truy cập đặc quyền. **Khả dụng, license, mặc định và mức tương thích thay đổi** theo phiên bản, OS/backend và chính sách doanh nghiệp.

ECI có thể giảm blast radius đối với một số tấn công từ container, nhưng **không thay**:

- bảo vệ Engine API/socket và quyền Docker Desktop/host;
- kiểm soát bind mounts của dữ liệu nhạy cảm;
- image signing, SBOM, scanning, provenance;
- network egress, secret handling và quyền ứng dụng;
- cập nhật Docker Desktop, Linux VM/Engine và OS host.

Kiểm tra tài liệu Docker Desktop/setting **đang áp dụng thật** và thực hiện kiểm thử tương thích workload trước khi bật trên diện rộng. Không tự khẳng định ECI đã bật chỉ vì ứng dụng đang chạy trên macOS/Windows.

## 8. Build, registry, secrets và supply-chain trên máy phát triển

Docker Desktop là môi trường phát triển tiện lợi nhưng **không phải một vùng tin cậy miễn trừ kiểm tra**. Máy của lập trình viên thường có git credentials, registry login, SSH agent, cloud session và các file cấu hình nhạy cảm. Image được tải từ Internet có thể chứa code độc hại; `Dockerfile` và Compose/Dev Container của repository lạ cũng có thể yêu cầu chạy lệnh trong quá trình build hoặc mở rộng mounts.

### 8.1 Không đưa credential vào build layers

Những ví dụ sai cần nhận diện:

```dockerfile
# KHÔNG ÁP DỤNG: ghi credential vào image/history/log.
ARG CLOUD_SECRET
ENV CLOUD_SECRET=$CLOUD_SECRET
RUN echo "$CLOUD_SECRET" > /app/cloud-credential.txt
```

`ARG` và `ENV` không phải cơ chế truyền secret an toàn. Giá trị có thể tồn tại trong metadata, history, layers, logs hoặc output khác của quy trình build. **Xóa file ở layer sau không bảo đảm secret đã biến mất khỏi các layer trước.**

Khi buộc phải sử dụng secret lúc build, dùng cơ chế secret mount của BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=example_token,required=true \
    test -s /run/secrets/example_token && \
    echo "Build step saw a provided secret without printing it"
```

Đây là ví dụ **chỉ minh họa cơ chế**; nó không tạo ứng dụng thực tế và không chứng minh mọi command tiếp theo an toàn. Trong lab thực tế, chỉ dùng token giả, không viết dữ liệu secret ra artifact/log. BuildKit secret mounts được cung cấp tạm trong build step, nhưng script bên trong vẫn có thể chủ động làm lộ nội dung nếu không tin cậy. **Đừng cấp secret cho Dockerfile/code chưa review.**

### 8.2 Registry login và Docker credential helper

`docker login` có thể lưu thông tin xác thực thông qua credential helper của OS hoặc cách lưu khác tùy cấu hình. **Không** tự copy thư mục `~/.docker` vào image để giải quyết vấn đề pull, và không mount credential store cho một container không đáng tin.

Trên máy dùng chung, cần:

- tài khoản registry riêng, token scope tối thiểu, hết hạn/rotation;
- khóa màn hình, MFA và disk encryption cho host;
- không in `docker config` có thể chứa thông tin registry, đường endpoint hoặc helper vào report công khai;
- kiểm tra image digest, chữ ký/provenance và SBOM trước khi promotion;
- quét cả image build locally lẫn image pull từ bên ngoài.

### 8.3 Docker Desktop context và remote engine

Một lệnh Docker có thể thao tác trên **Engine khác** nếu context bị đổi. Ví dụ rủi ro: lệnh dọn images/volumes được viết cho laptop lại chạy trên remote Docker host có dữ liệu dùng chung. Luôn xác minh:

```bash
docker context show
docker context ls
docker context inspect "$(docker context show)" \
  --format '{{ .Endpoints.docker.Host }}'
```

Endpoint có thể là socket local, named pipe hoặc địa chỉ SSH/TCP tùy platform/context. Đây là **thông tin cấu hình**, không tự xác thực trust của remote host. Không chạy `docker system prune -a --volumes`, xóa volume hoặc deploy trước khi xác minh context.

## 9. Dev Containers, IDE, Docker extensions và Kubernetes local

### 9.1 Dev Container không phải một sandbox đáng tin tuyệt đối

Khi mở một repository trong VS Code Dev Containers hoặc công cụ tương tự, file cấu hình devcontainer/Compose có thể định nghĩa:

- `build`, `features`, scripts và `postCreateCommand` chạy theo workspace;
- `mounts` trỏ tới thư mục host, agent socket hoặc Docker socket;
- `runArgs` như privileged, capabilities, host networking;
- `remoteUser`, `containerUser` và UID/GID mapping;
- port forwarding, SSH agent, git credential integration.

Không tin một repository chỉ vì editor hiển thị hộp thoại “Open in Container”. Trước khi chọn **Reopen in Container**, review config, Dockerfile, Compose, scripts và các feature từ bên thứ ba. Không mount cả `~/.ssh` hoặc `~/.aws` để sửa lỗi xác thực Git; dùng giải pháp credential/agent được chính sách tổ chức hỗ trợ, scope nhỏ và có audit.

### 9.2 Docker extensions và plugin host integration

Docker Desktop extensions hoặc plugin phát triển có thể nhận quyền tương tác Docker API, host services hoặc dữ liệu project tùy cách triển khai. Cần kiểm tra publisher, update source, quyền API và chính sách doanh nghiệp; không cài extension lạ chỉ vì nó cung cấp giao diện “security scan”.

### 9.3 Kubernetes do Docker Desktop cung cấp

Khi bật Kubernetes cục bộ trên Docker Desktop, workload Kubernetes vẫn hoạt động trong môi trường Docker Desktop/Linux tương ứng. Đây là lựa chọn hữu ích để **thử manifest, Pod Security, ServiceAccount, NetworkPolicy (tùy CNI), image policy**, nhưng nó **không tương đương production cluster**:

- NetworkPolicy có được thực thi hay không phụ thuộc CNI và cấu hình thực tế.
- Endpoint, storage class, ingress và admission chain có thể khác managed cluster.
- Kubeconfig/context local có thể cùng tồn tại với production. `kubectl config current-context` bắt buộc kiểm tra trước mọi lệnh.
- Kubernetes Pod mặc định không nên được cấp privileged/hostPath hoặc mount secrets host chỉ để chạy lab.
- `hostPath` trong Kubernetes có ngữ nghĩa đối với filesystem của **node Linux**; không mặc định bằng đường dẫn Windows/macOS host và có thể gặp các cầu nối Desktop-specific.

**Ví dụ guardrail Pod cho cluster lab** (được tạo trong namespace riêng, không phải file apply toàn cluster):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-boundary-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1
      command: ["sh", "-c", "id; sleep 30"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là cấu hình minh họa; để triển khai production cần image digest được phê duyệt, RBAC/PSA, network, quotas và availability. Một Pod an toàn về Linux capabilities vẫn có thể làm lộ dữ liệu nếu người vận hành gắn sai PVC/Secret hoặc ServiceAccount.

## 10. Mô hình đe dọa theo đường đi của tấn công

Đánh giá **điều kiện → đường vượt ranh giới → hậu quả → biện pháp ngăn**:

| Kịch bản | Đường vượt ranh giới | Rủi ro thực tế | Biện pháp ưu tiên |
| --- | --- | --- | --- |
| Chạy image chưa được kiểm tra | Download/build → process trong container | Malware chạy trong môi trường container, thử truy cập mounts/network | Pin digest, scan/SBOM/signature, cap-drop, non-root, giới hạn network |
| Mount repo read-write | Container → file sharing → thư mục host | Sửa source, scripts, cấu hình CI hoặc file người dùng | Mount chỉ workspace cần thiết, ro khi đọc, review scripts |
| Mount home chứa credentials | Container → files/agents trên host | Đọc và lạm dụng SSH/cloud/kube/registry credentials | Không mount secrets, broker credential scope hẹp |
| Mount Docker socket | Container → Engine API | Tạo/sửa container, mounts và các tài nguyên Engine theo quyền daemon | Không cấp socket, builder cách ly |
| Publish web dev trên mọi interface | LAN/VPN → host forward → container | Người khác truy cập API chưa xác thực/debug UI | Bind 127.0.0.1, auth, firewall, xác minh mạng |
| Container gọi dịch vụ host | Container → host.docker.internal | Tấn công dịch vụ localhost yếu, không xác thực | Host API auth, bind/firewall, hạn chế egress |
| Container privileged + host integration | Linux VM kernel/daemon → cầu nối host | Tăng blast radius và khả năng khai thác runtime/file bridge | Không privileged, ECI khi phù hợp, vá Desktop/host |
| Developer nhầm Docker context | CLI → remote Engine khác | Xóa/đổi nhầm production resources | Guard context, RBAC/SSH/TLS, pipeline tách quyền |
| Dev Container từ repo lạ | Scripts/mounts/extensions → workstation | Code độc hại chạy với quyền developer, qua host integration | Trust review, isolate repo, approve features |
| Kubernetes context nhầm | `kubectl` → cluster remote | Apply Pod hoặc policy lên cluster production | `kubectl config current-context`, môi trường tách riêng |

### 10.1 Đánh giá quyền theo chuỗi, không theo một nhãn “isolated”

Ví dụ một container chạy non-root và `--read-only` có thể không sửa filesystem root của nó. Nhưng nếu người dùng gắn **read-write source mount**, nó vẫn có thể sửa file trên share tùy quyền filesystem. Nếu lại có Docker socket, những giới hạn ở **container hiện tại** không tự ngăn việc yêu cầu Engine tạo **container khác** theo cấu hình rộng hơn. Vì thế đánh giá tất cả **cầu nối** và quyền điều khiển, không chỉ `id -u` trong container.

### 10.2 Danh tính host, VM và container

| Câu hỏi | Cách hiểu |
| --- | --- |
| Container chạy UID 0 có là Windows Administrator không? | **Không tự động**; đó là UID trong Linux environment, nhưng vẫn là quyền nhạy cảm |
| Container chạy UID 10001 có mặc định không đọc host mount không? | **Không bảo đảm**; quyền bind mount/file sharing phụ thuộc mode, mapping và ACL/permissions |
| WSL2 shell hiển thị Linux có chứng minh container dùng cùng kernel với distro không? | **Không**; cần xem kiến trúc/backend thực tế |
| Có Docker socket trong container có quan trọng hơn UID non-root không? | **Có thể**: socket/API là một kênh quyền điều khiển Engine riêng, cần quản như credential đặc quyền |
| Có VM nghĩa là container không thể gọi `host.docker.internal`? | **Sai**; Docker Desktop cung cấp đường host communication theo cấu hình |
| Dùng `--network none` có loại bỏ mọi kênh ra ngoài không? | Cắt network container thông thường, nhưng mounts, stdout/host IPC được cấp, socket/integration khác vẫn cần xem |

## 11. Lab A — Kiểm kê context và ranh giới, chỉ đọc

**Mục tiêu:** biết chắc Docker CLI đang điều khiển Engine nào; nhận diện môi trường **Linux container** và hệ điều hành Engine, rồi ghi giới hạn những gì kết quả có thể chứng minh.

**Điều kiện:** Docker Desktop đã cài/chạy, người học có quyền hợp lệ, đang dùng **Linux containers**. Các lệnh dưới đây viết theo **Bash trên macOS Terminal hoặc distro WSL đã bật Docker Desktop integration**. Trên Windows PowerShell, dùng cú pháp biến và quoting tương ứng; không paste nguyên các lệnh Bash như thể đó là PowerShell.

### 11.1 Kiểm tra context trước khi thao tác

```bash
set -euo pipefail

docker context show
docker context ls
docker context inspect "$(docker context show)" \
  --format '{{ .Endpoints.docker.Host }}'

docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
docker info --format 'EngineOS={{.OSType}} OperatingSystem={{.OperatingSystem}}'
```

**Kết quả kỳ vọng:** Engine báo `OSType=linux` khi đang chạy Linux containers. `OperatingSystem` và context endpoint cho biết thông tin về daemon đang được điều khiển; tên context có thể khác giữa các máy. Nếu endpoint là SSH/TCP remote, **dừng** mọi lab tạo container cho tới khi có context local phù hợp. Nếu Engine không kết nối được, ghi `INCONCLUSIVE`, không đổi context tùy tiện.

**Không in** `docker info` đầy đủ hoặc `docker context inspect` không lọc rồi đăng công khai: cấu hình có thể chứa endpoint/tên nội bộ. Output đã lọc ở trên vẫn cần lưu vào nơi báo cáo được cấp phép.

### 11.2 Kiểm tra bên trong container mà không cấp quyền host

Chỉ sau khi xác nhận context là **Docker Desktop local** (không phải remote production Engine), tải image demo theo chính sách tổ chức rồi chạy:

```bash
# Chỉ pull image từ registry được tổ chức cho phép.
docker pull busybox:1.36.1

docker run --rm \
  --name dd-boundary-info \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  --network none \
  busybox:1.36.1 \
  sh -c 'id; uname -s; test ! -e /host-marker && echo "PASS: no demo mount"'
```

**Kỳ vọng:** UID/GID hiện tại là 10001, `uname -s` trả `Linux`, file marker giả không tồn tại và có thông báo PASS. Image tag chỉ dành cho lab; trong production cần pin digest đã xác minh và scan/sign. Có thể cần chờ pull; nếu bị chặn registry hoặc không hỗ trợ một runtime flag theo backend thì ghi nguyên nhân thay vì bỏ giới hạn bảo mật để ép lab xanh.

**Không được suy ra:** `uname -s` trả Linux là bằng chứng VM đã chống mọi cách tấn công; kiểm tra này chỉ cho thấy OS API kernel mà container nhìn thấy. Container không có mount demo cũng không chứng minh mọi container khác trên máy không có host mounts.

### 11.3 Bảng ghi nhận lab A

| Kiểm tra | PASS khi | INCONCLUSIVE khi |
| --- | --- | --- |
| Context | Đã xác nhận chính xác Docker Desktop **local** | Remote context/không kết nối/không có quyền |
| Engine OS | `OSType=linux` | `windows` hoặc không xác định chế độ |
| Process identity | `id` cho UID 10001 | Container không chạy do lỗi môi trường |
| Kernel view | `uname -s` là Linux | Container chưa khởi chạy được |
| Không bind mount demo | Không có `/host-marker` | Image khác cấu hình/hành vi không như manifest |

Ghi **context name + EngineOS + platform/backend (từ Settings) + ngày kiểm tra + người thực hiện**. Không đăng token, đường dẫn private hoặc địa chỉ remote production.

## 12. Lab B — Bind mount dữ liệu giả: đọc được khi được chia sẻ, không ghi được khi read-only

**Mục tiêu:** quan sát trực tiếp đường từ host/WSL filesystem qua Docker Desktop file sharing đến container, sau đó kiểm tra rằng mount `readonly` từ chối ghi. **Không** dùng mật khẩu, SSH key, kubeconfig, Docker socket hay thư mục cá nhân thật.

**Điều kiện:** đã hoàn thành lab A, đúng context Docker Desktop local và có Bash trên macOS hoặc WSL distro được tích hợp. Image `busybox:1.36.1` đã được pull theo chính sách tổ chức. Lab tạo thư mục tạm dưới `/tmp` hoặc `$TMPDIR` của **shell hiện tại**; tệp chỉ chứa chuỗi giả. Nếu Docker Desktop không chia sẻ được path tạm từ WSL/macOS, điều chỉnh sang **thư mục lab được cấp phép** chứ không mở chia sẻ toàn bộ home.

### 12.1 Tạo một path nguồn riêng có dữ liệu giả

```bash
set -euo pipefail

LAB_DIR="$(mktemp -d "${TMPDIR:-/tmp}/dd-boundary.XXXXXXXX")"
printf '%s\n' 'FAKE_MARKER_NOT_A_SECRET' > "$LAB_DIR/marker.txt"

# Dữ liệu chỉ là giả; cho phép container user 10001 đọc qua path.
chmod 755 "$LAB_DIR"
chmod 644 "$LAB_DIR/marker.txt"
printf 'Created isolated lab source: %s\n' "$LAB_DIR"
```

**Chú ý:** việc mở quyền đọc `755/644` chỉ được làm trên **thư mục tạm chứa marker giả**. Không áp dụng lệnh này lên `$HOME`, `~/.ssh`, source thật hoặc thư mục chứa credential. Nếu OS/WSL file permission mapping khác, kết quả đọc có thể `Permission denied`; hãy ghi `INCONCLUSIVE` và kiểm tra sharing/ACL, không hạ quyền trên thư mục nhạy cảm.

### 12.2 Positive test: chỉ mount đúng thư mục được phép

```bash
docker run --rm \
  --name dd-readonly-share \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --network none \
  --pids-limit 32 \
  --memory 64m \
  --mount "type=bind,source=$LAB_DIR,target=/lab,readonly" \
  busybox:1.36.1 \
  sh -c '
    if [ "$(cat /lab/marker.txt)" != "FAKE_MARKER_NOT_A_SECRET" ]; then
      echo "FAIL: marker read mismatch" >&2
      exit 1
    fi
    echo "PASS: synthetic marker was shared as intended"

    if touch /lab/should-not-write >/dev/null 2>&1; then
      echo "FAIL: write unexpectedly succeeded" >&2
      exit 1
    else
      echo "PASS: read-only bind mount blocked write"
    fi
  '
```

**PASS khi cả hai thông báo xuất hiện** và container exit code 0. Điều này chứng minh path nguồn được chia sẻ *theo cấu hình hiện tại* và mount cụ thể từ chối thao tác ghi đã thử. **Không chứng minh** mọi mount khác cũng read-only hoặc không có lỗ hổng Engine/VM.

Nếu `cat` bị `Permission denied` vì chia sẻ file, xác minh đúng nguồn path/permission mapping; không thay `--user 10001` thành `--privileged` hoặc gắn Docker socket chỉ để hoàn thành lab.

### 12.3 Negative test: không mount thì không thấy path lab

```bash
docker run --rm \
  --name dd-no-share \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --network none \
  busybox:1.36.1 \
  sh -c '
    if test -e /lab/marker.txt; then
      echo "FAIL: marker unexpectedly visible" >&2
      exit 1
    fi
    echo "PASS: marker not visible without bind mount"
  '
```

**Ý nghĩa:** container mới không nhìn thấy marker tại `/lab/marker.txt` khi không khai báo mount. Đây là **kiểm thử của cấu hình lab**, không phải chứng minh host bảo mật tuyệt đối hoặc image khác không có đường kết nối khác.

### 12.4 Dọn dữ liệu đúng phạm vi

```bash
# Chỉ xóa file giả và thư mục tạm được tạo ở 12.1.
test -n "${LAB_DIR:-}" && test -f "$LAB_DIR/marker.txt"
rm -- "$LAB_DIR/marker.txt"
rmdir -- "$LAB_DIR"
```

`rmdir` chỉ thành công khi thư mục trống; nếu còn file không dự kiến, dừng kiểm tra thay vì dùng lệnh xóa đệ quy trên path nhập sai. Không áp dụng `rm -rf` cho thư mục người dùng hoặc volume không thuộc lab.

### 12.5 Tại sao đây là thử nghiệm ranh giới quan trọng?

Một image có thể bị cô lập kernel nhờ VM nhưng **đọc được dữ liệu mà host cho phép bind mount**. Nếu cùng thư mục đó chứa mã nguồn/build scripts và được mount read-write, một process trong container có thể chỉnh sửa tài liệu của host rồi khiến IDE/CI sử dụng thay đổi đó. Sự an toàn đến từ **cho phép đúng path, đúng mode và đúng identity**, không chỉ nhờ việc Docker Desktop chạy trong VM.

## 13. Lab C — Published port chỉ trên loopback host

**Mục tiêu:** kiểm chứng rõ ràng Docker Desktop có thể chuyển tiếp một dịch vụ container ra host, và việc bind `127.0.0.1` khác với mở mọi interface. Lab không yêu cầu truy cập từ LAN và **không tạo dịch vụ public**.

### 13.1 Điều kiện

- Docker Desktop context **local** đã được kiểm tra ở lab A.
- Port **18080** trên host chưa được chương trình khác dùng.
- Terminal có `docker`; máy host thật có `curl` hoặc trình duyệt để xác minh `http://127.0.0.1:18080/`.
- Với Windows WSL2, việc gọi `curl` từ distro WSL có thể chịu ảnh hưởng network forwarding khác với Windows host; nếu kiểm tra ở WSL thất bại, thử tại **Windows PowerShell/curl.exe hoặc trình duyệt host** trước khi kết luận.
- Image demo `python:3.12-alpine` đã được tổ chức cho phép. Đây là tag lab, không phải chiến lược pin image production.

### 13.2 Khởi chạy HTTP server tối giản, non-root

```bash
docker pull python:3.12-alpine

docker run -d --rm \
  --name dd-loopback-http \
  --user 10001:10001 \
  --workdir /tmp \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  --publish 127.0.0.1:18080:8000 \
  python:3.12-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Server demo chỉ phục vụ thư mục `/tmp` trong container; không mount host data, không dùng credential và không yêu cầu root. `--read-only` giới hạn root filesystem của container. Chỉ chạy **một** instance lab; nếu `docker run` lỗi do tên/port trùng, không xóa container không rõ chủ sở hữu để chiếm port.

### 13.3 Kiểm tra publish rule tại Docker Engine

```bash
BIND="$(docker port dd-loopback-http 8000/tcp)"
printf 'Published binding: %s\n' "$BIND"
if [ "$BIND" != "127.0.0.1:18080" ]; then
  printf '%s\n' 'FAIL: unexpected host bind, stop and inspect' >&2
  exit 1
fi
printf '%s\n' 'PASS: Docker reports IPv4 loopback-only binding'
```

**Kỳ vọng:** Docker Engine báo `127.0.0.1:18080`. Nếu trả địa chỉ wildcard, IPv6 hoặc nhiều bản ghi không như dự kiến, **không ghi PASS**, điều tra flags/networking mode và firewall.

### 13.4 Kiểm tra HTTP từ đúng host

Trên macOS Terminal hoặc Bash trên máy có localhost forwarding phù hợp:

```bash
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18080/ >/dev/null &&
  echo 'PASS: localhost reaches the container HTTP server'
```

Với Windows, có thể kiểm tra địa chỉ này từ trình duyệt hoặc sử dụng `curl.exe http://127.0.0.1:18080/` trong **PowerShell trên Windows host**. Nếu Docker báo đúng bind nhưng curl từ WSL không truy cập được, hãy kiểm tra **host OS, WSL mode, Docker Desktop forwarding và firewall** trước khi kết luận failure của port policy.

**Không thử mở wildcard published port để làm negative test trên mạng dùng chung.** Thay vào đó, review cú pháp rủi ro `-p 18080:8000` hoặc `-p 0.0.0.0:18080:8000` ở mục 6 và ghi lý do policy nên cấm trong môi trường có dữ liệu nhạy cảm.

### 13.5 Kết thúc đúng container lab

```bash
docker rm -f dd-loopback-http
```

Chỉ chạy với **tên container do chính bạn tạo** và sau khi đã xác minh đúng Docker context. Vì đã dùng `--rm`, container sẽ được xóa sau khi dừng. Đừng dùng `docker container prune` hoặc `docker system prune` để dọn bài này.

### 13.6 Giới hạn của phép thử

Published port bind loopback làm giảm bề mặt tiếp cận trực tiếp từ LAN thông thường, **không** biến HTTP server thành ứng dụng đã xác thực. Local malware, trình duyệt/browser extension, proxy/port-forward khác và chính sách forwarding có thể tạo đường truy cập khác. Với dịch vụ nhạy cảm phải có **auth, CSRF defense khi phù hợp, TLS khi cần, network/firewall policy và dữ liệu demo thay vì dữ liệu thật**.

## 14. Mẫu Docker Compose ít quyền cho môi trường phát triển

Compose là nơi dễ vô tình đưa cấu hình host mounts/ports vào repository. Ví dụ dưới đây dành cho **preview không có dữ liệu nhạy cảm**; người học có thể lưu `compose.lab.yaml` trong thư mục thực hành riêng:

```yaml
services:
  local-preview:
    image: python:3.12-alpine # Demo: production phải pin image digest đã kiểm tra.
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    working_dir: /tmp
    user: "10001:10001"
    read_only: true
    cap_drop: ["ALL"]
    security_opt: ["no-new-privileges:true"]
    pids_limit: 64
    mem_limit: 128m
    cpus: "0.50"
    ports:
      - "127.0.0.1:18080:8000"
    restart: "no"
```

Không có `privileged`, `network_mode: host`, Docker socket hay bind mount toàn bộ host home. Có thể kiểm tra syntax trước khi tạo container:

```bash
docker compose -f compose.lab.yaml config --quiet
```

**Chỉ chạy Compose sau khi đã dừng lab C** để không trùng port 18080. `docker compose config` chủ yếu xác minh cấu trúc/biến cấu hình, **không** chứng minh image an toàn, host firewall đúng hoặc service chạy đạt yêu cầu. Với file Compose thật có biến môi trường/secrets, cẩn trọng khi in `docker compose config` không có `--quiet` vì output có thể hiển thị giá trị nhạy cảm. Khi chạy/sau khi chạy, hãy kiểm tra `docker compose ps`, `docker port` và quyền/mounts thực tế.

### 14.1 Những pattern Compose cần chặn trong review

| Pattern | Rủi ro | Thay thế |
| --- | --- | --- |
| `volumes: ["$HOME:/host"]` | Cho container đọc/sửa quá nhiều file | Chỉ mount workspace/cấu hình giả, `read_only` khi có thể |
| `/var/run/docker.sock:/var/run/docker.sock` | Cấp Engine API cho container | Không mount; dùng builder/runner cách ly |
| `privileged: true` | Rộng quyền Linux runtime | Chỉ cấp capability thật sự cần và có phê duyệt |
| `ports: ["8080:8080"]` | Có thể bind wildcard trên host | `127.0.0.1:8080:8080` cho dev local |
| `network_mode: host` | Mất một số ranh giới mạng/giám sát | User-defined bridge, publish có kiểm soát |
| `env_file: .env` với credential thật | Secret có thể bị truyền vào process/log/debug | Credential manager/secret injection theo môi trường |
| Không có memory/PIDs limit | Container lỗi có thể tiêu thụ tài nguyên môi trường Engine | `mem_limit`, `pids_limit`, `cpus` theo tải |

Nhớ rằng “Compose review PASS” chỉ là một phần của chuỗi tin cậy. Dockerfile build, image digest, image entrypoint, host file sharing, Docker Desktop settings và quyền của người chạy CLI cũng cần được kiểm tra.

## 15. Phát hiện và ứng phó khi nghi container tác động đến máy cá nhân

### 15.1 Tín hiệu đáng theo dõi

| Tín hiệu | Có thể có nghĩa | Nguồn bằng chứng thích hợp |
| --- | --- | --- |
| File mã nguồn/config host bất ngờ thay đổi | Bind mount read-write hoặc script từ devcontainer đã sửa file | Git diff, filesystem audit, IDE logs, danh sách mounts |
| Docker Desktop đột ngột tạo container/volume | Ai đó có quyền Docker Engine API hoặc extension tạo workload | Engine events/logs, Docker Desktop diagnostics, user/session audit |
| Container có Docker socket hoặc mount thư mục credential | Bề mặt ảnh hưởng lớn hơn quyền process trong container | Compose/Dev Container config, mount inventory |
| Local service xuất hiện trên LAN | Published port wildcard, proxy hoặc host firewall thay đổi | Docker port bindings, firewall/listening sockets, network telemetry |
| CI/IDE chạy lệnh ngoài quy trình | Repository scripts, dependency install, plugin/extension không tin cậy | Build logs được kiểm soát, git revision, editor task history |
| Cloud IAM/registry login bất thường | Credential bị lộ qua host share, agent hoặc logs | Cloud/registry audit, token/session logs, endpoint security |
| Docker context bị đổi | CLI đang trỏ Engine ngoài dự kiến | `docker context show`, shell/CI config và change history |
| VM/container runtime hành vi bất thường | Tiến trình/cgroup/mount/network vượt baseline | Telemetry của Docker Desktop, Linux/VM/container nếu có |

Đừng suy ra “không phát hiện” là “không xảy ra”. EDR trên host Windows/macOS không nhất thiết có khả năng nhìn đầy đủ mọi process Linux trong VM/container; coverage phụ thuộc công cụ và cách triển khai. Cần kết hợp host telemetry, Docker/Engine events, nguồn log của app và cloud identity/registry audit.

### 15.2 Runbook xử lý an toàn

Giả sử một dự án được clone từ nguồn không tin cậy, mở bằng Dev Containers, sau đó phát hiện container được gắn read-write workspace và có kết nối outbound bất thường.

1. **Xác nhận phạm vi:** host OS, Docker Desktop/backend, Docker context/Engine, container ID/image digest, thời điểm, tên Dev Container/Compose project, người thực hiện và dữ liệu giả hay dữ liệu thật đã mount.
2. **Bảo toàn bằng chứng trước khi dọn:** ghi manifest/config và commit, `docker ps`, thông tin mount/port **được lọc**, image digest, process/network alerts, CI/IDE logs. Không đưa credential vào ticket; một bản `docker inspect` đầy đủ có thể chứa environment và đường dẫn nhạy cảm.
3. **Cô lập theo runbook:** dừng các hoạt động build/deploy mới, khóa session/tài khoản có liên quan; đánh giá có cần dừng container và chặn egress ngay hay thu thập thêm telemetry. Việc dừng/xóa ảnh hưởng bằng chứng, nên theo incident commander.
4. **Kiểm tra đường vượt boundary:** container có mounts nào? Docker socket/TCP API có được cấp? Host files nào bị thay đổi? Có credential helper, SSH agent, cloud credentials, kubeconfig hoặc service `host.docker.internal` trong phạm vi không?
5. **Phạm vi danh tính:** revoke/rotate session/token cloud, registry, SSH hoặc Kubernetes **được xác định có nguy cơ**. Chỉ xóa container không thu hồi một credential đã lộ.
6. **Khắc phục:** loại image/extension/config không tin cậy; dùng clean rebuild từ source/digest được xác minh; thu hẹp file sharing/ports, sửa quyền Docker Engine, cập nhật Desktop/OS/WSL backend.
7. **Tái kiểm chứng:** chạy lại lab A kiểm tra context, kiểm toán mount/port, xác nhận secret access đã bị cắt, kiểm tra cloud/registry logs sau thời điểm revoke và dọn artifact có chủ đích.
8. **Postmortem:** root cause, trust boundary bị vượt, blast radius, policy/guardrail còn thiếu, owner, deadline, bằng chứng và kế hoạch diễn tập lại.

**Không tự xóa toàn bộ Docker volumes, Docker Desktop VM disk hoặc repo** trong lúc điều tra. Volumes có thể chứa dữ liệu của các dự án khác và việc xóa bừa làm mất forensic evidence. Dọn theo inventory, chủ sở hữu và quy trình sao lưu/retention.

### 15.3 Trách nhiệm phối hợp

| Vai trò | Trách nhiệm |
| --- | --- |
| Developer / người sở hữu máy | Cung cấp context, repo/Dev Container version, danh sách đường mount đã duyệt |
| Platform / endpoint management | Quản Docker Desktop policy, file sharing, updates, local Kubernetes và device compliance |
| Security / SOC | Threat assessment, cảnh báo, điều tra Engine/host/cloud logs, phê duyệt cô lập |
| CI / supply-chain owner | Xác minh image provenance, signer, SBOM, builder và registry access |
| IAM / data owner | Revoke credential, đánh giá lộ dữ liệu, backup/restore và thông báo nếu cần |
| Incident commander | Quyết định thứ tự thao tác, bảo toàn bằng chứng và điều kiện khôi phục |

## 16. Checklist cấu hình Docker Desktop an toàn

### Host, Engine và quyền quản trị

- [ ] Đã xác nhận đang dùng **Linux containers**, không nhầm Docker Desktop VM với Windows containers hoặc Linux Engine native.
- [ ] Biết rõ backend (WSL2/Hyper-V, macOS virtualization, Linux Desktop VM), phiên bản Desktop/Engine và owner cập nhật.
- [ ] Host OS, Docker Desktop, VM/WSL backend và base images được vá theo chính sách, có cảnh báo phiên bản hết hỗ trợ.
- [ ] Disk encryption, khóa màn hình, MFA/endpoint protection của host được bật theo chính sách tổ chức.
- [ ] Quyền Docker Engine/CLI chỉ cấp cho người và automation cần thiết; không mở Docker API TCP không TLS.
- [ ] `docker context show` được kiểm tra trước lệnh deploy/prune hoặc thao tác volume; remote contexts có quyền hẹp.
- [ ] Docker Desktop ECI hoặc cơ chế hardening tương đương được **xem xét và xác minh thực tế**, không đoán là mặc định.

### File sharing, credentials và phát triển

- [ ] Chỉ chia sẻ đường dẫn được phép; không mount toàn bộ host home, `~/.ssh`, `~/.kube`, `~/.aws` hoặc `~/.docker`.
- [ ] Bind mount ưu tiên `readonly` khi chỉ cần đọc; user/capabilities/file ACL được kiểm tra với dữ liệu giả.
- [ ] Docker socket không được mount vào container/Dev Container không tin cậy; Docker API được xem là quyền đặc biệt.
- [ ] File `.env`/token/credential không được commit vào source hoặc đưa vào image layers/logs/CI artifacts.
- [ ] BuildKit secrets hoặc secret manager có scope hẹp; không dùng `ARG`/`ENV` để truyền credential nhạy cảm.
- [ ] Dev Container/Compose/Dockerfile/features/scripts từ repository lạ được review trước khi chạy.
- [ ] Các plugin/extensions có quyền Engine được quản lý theo publisher/nguồn cập nhật và policy.
- [ ] Named volumes, bind mounts, backups và dữ liệu tạm có inventory và owner; không xóa hàng loạt khi dọn.

### Network, runtime và Kubernetes

- [ ] Dịch vụ local publish port lên `127.0.0.1` thay vì wildcard khi không cần truy cập LAN; có auth và host firewall.
- [ ] Đã xác minh port thực tại Engine **và** kết nối từ đúng host OS; kiểm tra IPv4/IPv6/VPN/proxy nếu liên quan.
- [ ] Workload không cần egress dùng `--network none` hoặc policy phù hợp; host services không tin cậy chỉ vì `localhost`.
- [ ] Container mặc định chạy non-root, `--cap-drop ALL`, `no-new-privileges`, read-only rootfs khi phù hợp.
- [ ] Có giới hạn CPU/memory/PIDs và không dùng `--privileged`, host namespaces hoặc host network ngoài nhu cầu đã duyệt.
- [ ] Image được scan/SBOM, ký hoặc xác minh digest theo chính sách; Dev Container không được miễn supply-chain gate.
- [ ] `kubectl config current-context` luôn được kiểm tra trước khi thao tác Kubernetes; local Desktop cluster không được nhầm production.
- [ ] Không giả định local CNI/PSA/StorageClass tương đương production, phải kiểm chứng theo cluster thật.

### Giám sát và ứng phó

- [ ] Có visibility đối với Docker Engine activity, container mounts/ports, host file changes và cloud/registry access.
- [ ] Có cảnh báo đặc biệt cho Docker socket mount, privileged container, wildcard port và credentials exposure.
- [ ] Có runbook cô lập image/Dev Container khả nghi và revoke credential; log bảo toàn theo chính sách.
- [ ] Các lab chỉ dùng context local, image đã được duyệt, marker giả, path tạm; cleanup không chạm tới dự án khác.
- [ ] Mọi kết quả có bằng chứng rõ: `PASS`, `FAIL` hoặc `INCONCLUSIVE`; không báo an toàn chỉ vì một lệnh không lỗi.

## 17. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm chứng an toàn |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Desktop chưa chạy, WSL integration chưa bật, context sai hoặc endpoint mất kết nối | `docker context show`, Docker Desktop status, integration/settings |
| `docker info` báo `OSType=windows` | Đang ở Windows containers mode | Chuyển đúng mode theo hướng dẫn tổ chức trước khi chạy lab Linux |
| Trên Linux thấy hai bộ image/volume khác nhau | Docker Desktop VM và native Engine là hai contexts | Kiểm tra context/endpoint, không xóa nhầm volume |
| Bind mount từ WSL bị `permission denied` | Share path/ACL/UID mapping hoặc backend không hỗ trợ path đó | Kiểm tra lab path giả, Docker Desktop file-sharing settings |
| Bind mount `readonly` vẫn đọc được marker | Đây là thiết kế: `ro` cấm ghi qua mount, **không cấm đọc** | Test riêng đọc đúng data giả, ghi bị từ chối |
| Server trong container chạy nhưng host không truy cập được | Server chỉ bind container loopback, publish sai, firewall/VPN/WSL forwarding | `docker port`, server bind, test từ host thật |
| `localhost` trong container không tới dịch vụ host | Hai loopback khác nhau | Xem `host.docker.internal` và cấu hình auth/firewall; đừng bật host network tùy tiện |
| Port 18080 đã có process khác | Port conflict, container cũ hoặc dịch vụ host | Xác minh owner; chọn port lab khác được phép, không xóa process lạ |
| Container non-root không đọc marker | Thư mục tạm mode 700/UID mapping không khớp | Dùng dữ liệu giả và chmod **chỉ** thư mục lab, không đổi quyền credential thật |
| `--read-only` làm ứng dụng lỗi ghi /tmp | Ứng dụng cần writable temp | Mount `tmpfs` hoặc volume riêng có quota, không tắt hardening vô điều kiện |
| ECI khiến extension/build workflow không tương thích | Cơ chế cách ly mới chặn hành vi từng dựa trên quyền cao | Đánh giá tương thích, chuyển workflow sang API/runner an toàn; ngoại lệ qua approval |
| `docker compose config` PASS nhưng workload không an toàn | Validation YAML khác image trust/mount/permissions/runtime | Kiểm tra digest, mounts, port, user và policy khi chạy |
| Kubeconfig local dùng nhầm production | `kubectl` context khác Docker context | `kubectl config current-context` riêng; tách quyền và confirmations |

### Khi kết quả phải ghi `INCONCLUSIVE`

- Docker CLI đang trỏ remote Engine hoặc không xác minh được context local.
- Backend không chia sẻ path WSL/macOS dùng cho lab; lỗi permission không do read-only.
- Host networking/port forwarding khác nhau giữa môi trường WSL, Windows và macOS khiến test chưa đặt đúng vị trí.
- Có policy doanh nghiệp cấm pull image hoặc chạy Docker Desktop; không bypass policy để ép chạy.
- Không có quyền kiểm tra ECI, Docker Desktop settings, host firewall hoặc Engine API audit.

Ghi rõ **điều chưa xác minh** và owner cần hỗ trợ. Một kết luận trung thực “chưa đủ dữ liệu” hữu ích hơn “Docker Desktop đã an toàn vì có VM”.

## 18. Ma trận kiểm chứng ranh giới sau khi hardening

| Test ID | Tình huống an toàn | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| `CTX-LOCAL` | Client trỏ Engine Docker Desktop local | PASS | Context name, endpoint được lọc, Engine OS |
| `CNT-NONROOT` | Container UID 10001, non-privileged, không network | PASS | `id`, runtime flags, process hoàn tất |
| `MNT-ALLOW` | Chỉ mount path marker giả với `readonly` | Cho phép **đọc** marker | Lab B positive, exact marker |
| `MNT-DENY` | Cố ghi qua bind mount `readonly` | DENY tại filesystem | Lab B không tạo file |
| `MNT-ABSENT` | Container không có mount | Không thấy marker tại đường thử | Lab B negative |
| `NET-LOCAL` | Publish trên `127.0.0.1:18080` | Chỉ định đúng loopback binding | `docker port` và host curl |
| `NET-WILDCARD` | Manifest yêu cầu `0.0.0.0` không được duyệt | DENY trong policy review | CI/Compose policy, **không mở public port làm lab** |
| `ENGINE-SOCKET` | Workload không được cấp Docker socket | Không có mount/socket API | Compose/spec review + kiểm kê mounts có kiểm soát |
| `HOST-SECRETS` | Không mount credential thật | Không có đường chia sẻ credential | Mounts/Dev Container review và host credential audit |
| `IMAGE-TRUST` | Image digest được duyệt | Đạt signature/SBOM/scan policy | CI/admission evidence theo digest |
| `K8S-CONTEXT` | Kubernetes chỉ đúng cluster lab | Không thao tác nhầm production | `kubectl config current-context` |

Với mỗi test, lưu **ngày/phiên bản Docker Desktop, OS/backend, context, image digest, owner và trạng thái PASS/FAIL/INCONCLUSIVE**. Không xuất toàn bộ cấu hình có secret vào báo cáo.

## 19. Câu hỏi ôn tập và bài tập tình huống

1. Linux container trên Docker Desktop macOS sử dụng kernel nào? Điều đó khác Docker Engine native Linux như thế nào?
2. Trong Windows WSL2, phân biệt Windows filesystem, distro filesystem và Docker Desktop Engine-managed volumes.
3. Vì sao `uname -s` là Linux không chứng minh host macOS/Windows không thể bị ảnh hưởng?
4. Docker CLI và Docker daemon khác nhau ở đâu? Vì sao quyền Docker Engine API nhạy cảm?
5. Vì sao mount `/var/run/docker.sock` nguy hiểm ngay cả khi container chạy non-root và `--read-only`?
6. Bind mount và named volume khác nhau về dữ liệu được lưu ở đâu và ảnh hưởng tới host như thế nào?
7. Mount `readonly` có bảo đảm container không đọc được private key trong thư mục được mount không?
8. Trong container, `127.0.0.1` là địa chỉ nào? Tại sao publish port trên host vẫn đến được server container?
9. `-p 127.0.0.1:18080:8000` khác `-p 18080:8000` ra sao về bề mặt truy cập?
10. `host.docker.internal` là gì? Nó có đồng nghĩa container đang dùng host network namespace không?
11. Vì sao `--privileged` không đồng nghĩa Windows Administrator nhưng vẫn nguy hiểm trên Docker Desktop?
12. ECI giải quyết một phần threat model nào, và vì sao không thay được việc bảo vệ bind mounts/Docker socket?
13. Dev Container của một repository lạ có thể yêu cầu những đường host integration nào cần review trước khi chạy?
14. Một CLI có thể thao tác nhầm remote Engine bằng cách nào và lệnh nào nên kiểm tra trước?
15. Nếu Web server trong container dùng `--bind 127.0.0.1` của container, tại sao host published port có thể không hoạt động?
16. Nếu bind mount lab báo permission denied, tại sao không nên gắn `--privileged` hay chmod thư mục home?
17. Sau khi phát hiện mã độc trong một Dev Container có mount credential, tại sao chỉ `docker rm -f` không đủ?
18. Khi Docker Desktop và native Docker Engine cùng tồn tại trên Linux, những giả định bảo mật nào dễ bị nhầm nhất?

### Bài tập thực tế cho nhóm

Một developer trên Windows bật WSL2 integration, clone repository từ nguồn ngoài và mở Dev Container. Config của repo yêu cầu mount cả `$HOME`, dùng `--privileged` và expose port `0.0.0.0:8080` để chạy một admin dashboard không có xác thực.

**Yêu cầu:** không chạy config này. Hãy viết bảng: tài sản host nào bị lộ qua home mount, quyền Engine/container nào bị mở rộng, cổng nào có thể tiếp cận từ LAN, vì sao WSL2 VM không giải quyết được những rủi ro đó. Đề xuất bản sửa tối thiểu: mount workspace giả, token riêng không lưu trong repo, user non-root, cap-drop, network bridge, loopback publish và kiểm chứng qua các lab A/B/C.

Tiêu chí đạt là **giải thích được từng trust boundary và đường dữ liệu**, không chỉ viết câu “Docker có VM nên an toàn” hoặc “cấm dùng Docker”.

## Tài liệu tham khảo chính thức

- [Docker Desktop — Overview](https://docs.docker.com/desktop/): kiến trúc Docker Desktop và các tính năng theo platform.
- [Docker Desktop — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): Windows WSL integration, Docker Engine và filesystem.
- [Docker Desktop — Networking](https://docs.docker.com/desktop/features/networking/): published ports, `host.docker.internal` và cách Docker Desktop chuyển tiếp mạng.
- [Docker Desktop — Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): file sharing, resources, Engine và các thiết lập khả dụng.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): rủi ro quyền ghi host, cú pháp `--mount`, read-only.
- [Docker — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): địa chỉ bind, exposure và khả năng truy cập mạng.
- [Docker — Docker daemon attack surface](https://docs.docker.com/engine/security/#docker-daemon-attack-surface): quản lý quyền Docker API/daemon.
- [Docker — Enhanced Container Isolation](https://docs.docker.com/security/for-admins/hardened-desktop/enhanced-container-isolation/): mục tiêu, cơ chế và hạn chế ECI.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts và các dữ liệu không nên đưa vào image.
- [Docker — Compose services](https://docs.docker.com/reference/compose-file/services/): security options, ports, volumes và resources của Compose.
- [Docker Desktop — Kubernetes](https://docs.docker.com/desktop/features/kubernetes/): local Kubernetes trong Docker Desktop.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): yêu cầu runtime workload trên Kubernetes.

**Lưu ý phiên bản:** Docker Desktop liên tục thay đổi hỗ trợ virtualization/backend, file sharing, host networking và ECI. Khi kiểm soát production hoặc laptop doanh nghiệp, đối chiếu **OS, phiên bản Docker Desktop/Engine, backend thực dùng, gói bản quyền/tính năng và policy tổ chức**. Các lệnh là hướng dẫn thực hành có giới hạn; chúng chưa được chạy trên laptop của người học và không chứng minh mọi biến thể platform hoạt động giống nhau.

**Ghi nhớ:** Docker Desktop đặt Linux containers trong một môi trường Linux/VM nhưng vẫn có những cầu nối được cấp phép tới máy cá nhân: **Docker Engine API, bind mounts/file sharing, credential integrations và published ports**. Cách bảo vệ đúng là giảm những quyền và dữ liệu đi qua các cầu nối đó, quản lý Docker context, chạy container ít quyền, xác minh image và kiểm thử ranh giới bằng dữ liệu giả. VM là **một lớp bảo vệ**, không phải lý do để mount toàn bộ home, Docker socket hoặc mở cổng development ra mạng.
