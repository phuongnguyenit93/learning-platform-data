# Khác biệt đường dẫn, quyền và hiệu năng trên Docker Desktop

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **bind mount** và **tmpfs mount** khác nhau về nguồn dữ liệu, vòng đời, quyền truy cập và chi phí I/O; chọn đúng cơ chế khi phát triển ứng dụng bằng Docker Desktop.
- Nhận biết đường đi của file giữa macOS/Windows host, lớp chia sẻ file của Docker Desktop, Linux VM/WSL 2 và container Linux; không coi mọi đường dẫn hiển thị trong container là đường dẫn thật trên host.
- Viết đúng `--mount type=bind`, `-v` và `--mount type=tmpfs` trong Linux/macOS shell, PowerShell và môi trường WSL; tránh tự tạo nhầm thư mục nguồn khi gõ sai đường dẫn.
- Phân tích những khác biệt liên quan tới **UID/GID**, ACL, executable bit, phân biệt chữ hoa/thường, line endings, read-only mount và user không phải root.
- Giải thích vì sao thao tác với hàng nghìn file nhỏ trên bind mount của Docker Desktop có thể chậm hơn Linux filesystem native; cân nhắc named volume cho dependency/cache và tmpfs cho dữ liệu tạm.
- Thực hành đọc/ghi một bind mount trên host, kiểm tra metadata mount và chứng minh tmpfs không giữ dữ liệu sau khi container bị xóa.
- Thiết lập quy trình chẩn đoán khi Docker Desktop báo lỗi chia sẻ thư mục, permission denied, không thấy file mới hoặc build/test chạy chậm.

## 1. Docker Desktop có thêm một ranh giới filesystem

Trên Docker Engine Linux native, một bind mount thường nối **đường dẫn trên Linux host chạy daemon** với một đường dẫn bên trong container. Trên Docker Desktop dành cho macOS hoặc Windows chạy **Linux containers**, Docker Engine lại hoạt động trong một **Linux VM/môi trường Linux được Desktop quản lý**. Docker Desktop cung cấp cơ chế chia sẻ hoặc ánh xạ file để container truy cập file của macOS/Windows.

~~~mermaid
flowchart LR
    A["Thư mục dự án trên macOS/Windows<br/>source code, config, assets"] --> B["Docker Desktop file sharing<br/>cơ chế tùy nền tảng/phiên bản"]
    B --> C["Linux VM / WSL 2 backend<br/>Docker Engine"]
    C -->|"bind mount"| D["Container Linux<br/>/workspace"]
    E["Docker-managed named volume<br/>trong môi trường Engine"] --> D
    F["tmpfs<br/>bộ nhớ do kernel quản lý"] --> D
~~~

Điều này giải thích tại sao cùng một Dockerfile hoặc Compose file có thể có **khác biệt đường dẫn, quyền và tốc độ** khi chạy trên:

- Linux native.
- macOS Docker Desktop.
- Windows Docker Desktop từ PowerShell.
- Windows Docker Desktop tích hợp WSL 2, chạy Docker CLI từ một Linux distribution.
- Docker CLI trỏ tới một Docker Engine **từ xa** qua context.

**Nguyên tắc quan trọng:** Bind mount được thực hiện ở phía **Docker daemon/Engine**, không phải nơi một chương trình bất kỳ gọi Docker CLI. Docker Desktop tạo cầu nối file sharing cho đường dẫn host local được hỗ trợ; với Engine remote thông thường, không có cơ chế tự động biến một đường dẫn laptop thành đường dẫn trên remote host.

## 2. So sánh bind mount, named volume và tmpfs

| Đặc điểm | Bind mount | Named volume | tmpfs mount |
| --- | --- | --- | --- |
| Nguồn dữ liệu | Thư mục/file cụ thể trên host của Engine, hoặc đường dẫn host được Docker Desktop chia sẻ. | Kho do Docker volume driver quản lý. | Bộ nhớ của kernel Linux phục vụ mount tạm. |
| Cú pháp phổ biến | `--mount type=bind,source=...,target=...` | `--mount type=volume,source=NAME,target=...` | `--mount type=tmpfs,target=...` |
| Host nhìn thấy file trực tiếp | Có, nếu source là một đường dẫn host có thể truy cập; Desktop có lớp file sharing. | Không nên tự sửa qua mountpoint nội bộ của daemon; dùng Docker/container quản lý. | Không phải thư mục file bền vững trên host. |
| Khi xóa container | File host vẫn còn. | Named volume thường vẫn còn. | Dữ liệu tmpfs của container không còn. |
| Khi tạo container mới | Gắn lại đúng source path. | Gắn lại đúng volume name. | Tạo một tmpfs mới, không kế thừa dữ liệu cũ. |
| Hiệu năng I/O trên Docker Desktop | Có thể chịu chi phí qua lớp chia sẻ, nhất là thao tác metadata/file nhỏ. | Thường thuận lợi hơn cho dữ liệu Linux container thao tác thường xuyên. | Thường phù hợp dữ liệu tạm/nhỏ, phụ thuộc RAM, giới hạn và workload. |
| Use case | Live-edit source, chia sẻ file cấu hình/asset từ host. | Database, dependency, cache/working data cần bền vững. | Scratch files, dữ liệu nhạy cảm/tạm trong một container. |
| Rủi ro chính | Container có thể đọc/sửa file host; phụ thuộc quyền và đường dẫn. | Dữ liệu có thể bị xóa nhầm, cần backup nếu quan trọng. | Mất dữ liệu khi dừng/xóa, áp lực bộ nhớ, không bảo đảm bí mật tuyệt đối khỏi swap. |

Không có cơ chế nào “tốt nhất cho mọi thứ”. Phải chọn theo **vòng đời dữ liệu**, khả năng chia sẻ với host, độ nhạy cảm và đặc điểm I/O.

Ví dụ thực tế:

- Mã nguồn cần IDE trên host sửa liên tục: **bind mount**.
- `node_modules` có rất nhiều file, chỉ cần môi trường Linux container dùng: cân nhắc **named volume**.
- Một file dữ liệu phải sống qua recreate ứng dụng: **named volume** hoặc storage chuyên dụng.
- Thư mục chứa file tạm chỉ dùng trong một phiên chạy: **tmpfs**.

## 3. Quy tắc đường dẫn: source ở host, target trong container

Cú pháp tường minh cho bind mount:

~~~text
docker run --mount type=bind,source=<DUONG_DAN_HOST>,target=<DUONG_DAN_CONTAINER> IMAGE
~~~

Trong đó:

- **`source`**: đường dẫn **được daemon nhìn thấy**; với Docker Desktop local, phải là đường dẫn host mà cơ chế file sharing của Desktop hỗ trợ.
- **`target`**: đường dẫn **tuyệt đối bên trong container**, thường có kiểu Linux như `/workspace`.
- **`type=bind`**: không tạo Docker-managed volume, mà liên kết dữ liệu từ source path.

Ví dụ trên Linux hoặc terminal macOS:

~~~bash
mkdir -p desktop-mount-lab
printf 'hello-from-host\n' > desktop-mount-lab/message.txt

docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 cat /workspace/message.txt
~~~

Kết quả mong đợi:

~~~text
hello-from-host
~~~

Dấu `$(pwd)` được shell Bash/Zsh thay bằng **đường dẫn tuyệt đối** hiện tại. Đường dẫn `/workspace` chỉ tồn tại **bên trong container**; không nên tìm trực tiếp một thư mục `/workspace` trên máy macOS để kiểm tra file này.

### Đường dẫn tương đối thường gây hiểu nhầm

Không nên viết:

~~~bash
# Không phải cách viết portable với --mount type=bind
docker run --rm --mount type=bind,source=./desktop-mount-lab,target=/workspace alpine:3.21 ls /workspace
~~~

Với `docker run --mount type=bind`, source cần là đường dẫn hợp lệ mà daemon/CLI xử lý theo cú pháp được hỗ trợ; để ổn định giữa các shell và nền tảng, hãy truyền **đường dẫn tuyệt đối**. Dấu `.` làm build context ở `docker build ... .` khác với source của bind mount khi chạy container.

## 4. macOS Docker Desktop: file sharing đi qua Linux VM

Trên macOS Docker Desktop, hệ thống file chính là macOS (APFS hoặc filesystem khác), còn tiến trình Linux container chạy thông qua Linux VM. Khi bạn bind mount `/Users/me/project` vào `/workspace`, Docker Desktop cần ánh xạ truy cập file giữa hai môi trường.

Các cơ chế file sharing có thể khác theo phiên bản, kiến trúc máy và cấu hình Docker Desktop. **VirtioFS** là một lựa chọn quan trọng trên macOS; một số phiên bản/thiết lập lịch sử sử dụng các cơ chế khác. Không nên viết script phụ thuộc tên mountpoint nội bộ của VM hoặc một implementation riêng.

### Các khác biệt cần kiểm tra

1. **Phạm vi chia sẻ**: không phải mọi đường dẫn macOS đều mặc nhiên được Docker Desktop cấp quyền truy cập. Thư mục ngoài các vùng được cho phép có thể gặp yêu cầu cấp quyền hoặc lỗi mount.
2. **Owner/permission**: container Linux nhìn thấy UID/GID và permission theo lớp ánh xạ; đây không nhất thiết là bản sao hoàn toàn của cơ chế UID/GID/ACL của macOS.
3. **Case sensitivity**: nhiều volume macOS sử dụng filesystem không phân biệt chữ hoa/thường; một container Linux có thể quan sát hành vi file name khác Linux native.
4. **Thời gian truy cập file nhỏ**: mỗi phép `stat`, `open`, `readdir` hoặc nhiều thao tác create/delete file có thể tốn thêm chi phí khi đi qua cơ chế chia sẻ.
5. **File watcher**: việc truyền sự kiện thay đổi file cho chương trình chạy trong container phụ thuộc backend và công cụ, không nên xem là hoàn toàn đồng nhất với Linux ext4.

### Ví dụ source trên macOS

~~~bash
# Chạy trong thư mục dự án đã được Docker Desktop cho phép chia sẻ
docker run --rm \
  --mount "type=bind,source=$(pwd),target=/workspace,readonly" \
  alpine:3.21 ls -la /workspace
~~~

Nếu Docker Desktop từ chối source, hãy kiểm tra đường dẫn và cài đặt file sharing/permissions trong Docker Desktop của **chính phiên bản đang sử dụng**. Đừng chuyển sang chạy container `--privileged` để giải quyết một lỗi host path sharing.

### Khi nào nên dùng volume thay bind trên macOS?

Đối với những thư mục mà ứng dụng không cần chỉnh sửa trực tiếp từ macOS, ví dụ cache dependency hoặc dữ liệu database, named volume thường tránh một phần chi phí đi qua lớp chia sẻ host. Tuy nhiên named volume không tiện bằng bind mount nếu bạn muốn dùng IDE, Finder hoặc tool host để đọc/sửa từng file ngay lập tức.

## 5. Windows Docker Desktop: PowerShell, WSL 2 và hai cách lưu source

Windows có thêm hai kiểu workflow thường gặp:

- **Windows shell** (PowerShell/Windows Terminal) với project trên `C:\Users\...` hoặc một ổ đĩa Windows.
- **WSL 2 Linux shell** (Ubuntu và các distro được hỗ trợ) với project trong `/home/<user>/project` hoặc ở `/mnt/c/Users/...`.

Khi dùng Docker Desktop với backend WSL 2, Docker Engine chạy trong môi trường Linux do Desktop quản lý. Docker Desktop tích hợp với distro WSL được bật quyền truy cập; không cần mặc định cài thêm một Docker daemon thứ hai trong distro chỉ để dùng Desktop.

### 5.1. Từ PowerShell dùng Windows host path

~~~powershell
# Tạo thư mục/file trong thư mục hiện tại của PowerShell
$src = Join-Path (Get-Location).Path 'desktop-mount-lab'
New-Item -ItemType Directory -Path $src -Force | Out-Null
Set-Content -LiteralPath (Join-Path $src 'message.txt') -Value 'hello-from-windows-host' -Encoding Ascii

# Docker Desktop ánh xạ source Windows sang Linux container.
docker run --rm --mount "type=bind,source=$src,target=/workspace,readonly" alpine:3.21 cat /workspace/message.txt
~~~

Ở đây `$src` thường là đường dẫn Windows tuyệt đối. Dấu nháy kép bao toàn bộ `--mount` giúp PowerShell truyền đúng một đối số khi đường dẫn có khoảng trắng.

Không sử dụng `$(pwd)` trong PowerShell rồi mặc định nó có cùng cách biểu diễn với Bash trên mọi phiên bản. Tạo path bằng `Join-Path` và kiểm tra `$src` trước khi chạy là cách rõ ràng hơn. Một số đường dẫn đặc biệt (dấu phẩy, ký tự Unicode, share không hỗ trợ) cần kiểm chứng với CLI/Compose phiên bản đang dùng.

### 5.2. Từ WSL 2 Linux shell

~~~bash
# Thực hiện trong WSL distro đã được Docker Desktop tích hợp
mkdir -p ~/desktop-mount-lab
printf 'hello-from-wsl\n' > ~/desktop-mount-lab/message.txt
cd ~/desktop-mount-lab

docker run --rm \
  --mount "type=bind,source=$(pwd),target=/workspace,readonly" \
  alpine:3.21 cat /workspace/message.txt
~~~

Kết quả mong đợi là `hello-from-wsl`. Thư mục dự án nằm trên filesystem Linux của distro (`/home/...`), không phải cùng đường dẫn với `C:\Users\...` của Windows host.

### 5.3. `/home/...` khác `/mnt/c/...` như thế nào?

Trong WSL 2:

| Vị trí project | Đặc điểm | Gợi ý |
| --- | --- | --- |
| `/home/user/project` | Filesystem Linux của distro WSL, thường nằm trên virtual disk ext4. | Thường phù hợp khi toolchain/node_modules thực thi trong Linux container/WSL và xử lý nhiều file nhỏ. |
| `/mnt/c/Users/.../project` | Ổ đĩa Windows được truy cập qua lớp tích hợp WSL. | Tiện cho ứng dụng Windows host, nhưng nhiều thao tác file Linux nhỏ có thể chậm hơn; file watcher/permission có khác biệt. |
| `C:\Users\...\project` từ PowerShell | Đường dẫn Windows, được Docker Desktop ánh xạ khi bind vào Linux container. | Phù hợp workflow Windows; cần kiểm chứng hiệu năng và chia sẻ file. |

Không có khẳng định “mọi project trên WSL đều luôn nhanh hơn”: kết quả phụ thuộc Docker Desktop version, backend, loại file, antivirus, cấu hình resource, filesystem và khối lượng thao tác. Với ứng dụng Node, Python, PHP hoặc monorepo có rất nhiều file nhỏ, đặt mã nguồn trong filesystem Linux của WSL thường là một thử nghiệm cải thiện đáng làm.

### 5.4. Case-sensitive và line endings

Nhiều ứng dụng Linux phân biệt tên file `Config.json` và `config.json`; filesystem Windows mặc định thường không phân biệt chữ hoa/thường theo cách Linux ext4. Nếu team phát triển trên cả Linux và Windows, hãy chuẩn hóa tên file, Git settings và test CI trên Linux.

Ngoài ra, file script dùng **CRLF** có thể tạo lỗi như `/bin/sh^M: bad interpreter` hoặc `not found` khi chạy trong Linux container. Đây là vấn đề **nội dung file/line ending**, không tự chứng minh bind mount hỏng. Chuẩn hóa script sang LF và kiểm tra executable bit/shebang phù hợp.

## 6. Cẩn thận khi dùng Docker context từ xa

Ví dụ Docker CLI trên laptop đang dùng remote context:

~~~bash
docker context show
docker context ls
docker info --format 'Engine={{.Name}} OSType={{.OSType}}'
~~~

Nếu context trỏ tới Docker Engine ở server khác, `--mount type=bind,source=/home/me/project,target=/workspace` được daemon xử lý theo filesystem **của server**, không phải tự chia sẻ thư mục cùng tên ở laptop. Tên đường dẫn có thể giống nhau nhưng đó là hai hệ thống khác nhau.

Docker Desktop hỗ trợ chia sẻ file **từ host local vào VM local** qua cơ chế Desktop, chứ **không biến một remote Docker Engine tùy ý thành điểm mount tự động cho filesystem laptop**.

Trước khi sửa lỗi “container không thấy file”, xác nhận:

1. Docker CLI đang trỏ vào đúng Engine?
2. Engine nằm trên Desktop local hay host từ xa?
3. Source path thực sự tồn tại **ở nơi daemon cần truy cập**?
4. Path có nằm trong vùng Desktop được phép chia sẻ không?

## 7. `--mount` và `-v` khác nhau khi đường dẫn nguồn không tồn tại

Hai cú pháp hay dùng:

~~~bash
# Cú pháp tường minh
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 ls /workspace

# Cú pháp ngắn
docker run --rm \
  -v "$(pwd)/desktop-mount-lab:/workspace" \
  alpine:3.21 ls /workspace
~~~

**Khác biệt quan trọng:** Khi source là **bind mount**:

- Với `--mount type=bind`, Docker thường **báo lỗi** nếu source path không tồn tại.
- Với `-v /path/on/host:/path/in/container`, Docker có thể **tự tạo source path dưới dạng directory** nếu chưa tồn tại.

Ví dụ gõ sai `src` thành `scr` có thể khiến `-v` tạo thư mục rỗng, làm ứng dụng container thấy thiếu source dù mount “thành công”.

~~~text
project/
├── src/           # source thật
└── scr/           # có thể bị tạo ngoài ý muốn do gõ sai -v
~~~

Với dữ liệu hoặc cấu hình quan trọng, ưu tiên `--mount` và kiểm tra sự tồn tại của source trước khi chạy. Trong Docker Compose, thuộc tính `bind.create_host_path: false` có thể giúp tránh âm thầm tạo đường dẫn nguồn mới trong cấu hình hỗ trợ.

**Không nhầm `-v NAME:/data` với bind mount:** Nếu `NAME` không phải đường dẫn host mà là tên hợp lệ của Docker volume, Docker dùng **named volume**. Đường dẫn có ký tự `:` trên Windows càng khiến cú pháp ngắn dễ gây rối; dùng `--mount` tường minh giúp tránh đoán.

## 8. Đường dẫn Compose được giải theo project/config, không theo WORKDIR container

Ví dụ dự án:

~~~text
desktop-project/
├── compose.yaml
├── src/
│   └── app.js
└── logs/
~~~

Một Compose file:

~~~yaml
services:
  dev:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    working_dir: /workspace
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
        bind:
          create_host_path: false
~~~

Ở đây `./src` là **đường dẫn tương đối phía host theo các quy tắc Compose project/config**, không phải `/workspace/src` trong container. Khi dùng nhiều `-f`, `--project-directory` hoặc Compose file đặt ở vị trí khác, cần kiểm tra cách Compose xác định base path; thông thường đường dẫn tương đối được giải theo thư mục chứa Compose file gốc hoặc project directory được cấu hình.

Để xác minh cấu hình đã được resolve:

~~~bash
docker compose config
docker compose up -d
docker compose exec dev ls -la /workspace/src
docker compose down
~~~

Các lệnh chỉ phù hợp nếu bạn đã tạo đúng thư mục `src/` và Compose file như trên. `docker compose config` cho phép xem cấu hình sau nội suy và chuẩn hóa, nhưng **không chứng minh file sharing, quyền hoặc nội dung dữ liệu đã hoạt động**; vẫn cần thử container thực tế.

## 9. Quyền file trên macOS/Windows không luôn khớp với Linux UID/GID

Linux container dùng UID/GID, mode bits và các cơ chế bảo mật kernel. Host macOS dùng quyền POSIX cùng các cơ chế ACL/chính sách riêng; Windows dùng ACL/NTFS và cách ánh xạ danh tính khác. Docker Desktop đứng giữa hai môi trường khi bind mount file host vào Linux container.

Ví dụ xem danh tính và quyền từ container:

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 sh -c 'id; ls -ld /workspace; ls -l /workspace'
~~~

Kết quả của `id` và `ls -l` cho biết cách **container Linux đang nhìn nhận** owner/group/mode. Nó không nhất thiết bằng cách Windows Explorer hay macOS Finder biểu diễn quyền đối với chính file đó.

### 9.1. Vì sao `chmod` hoặc `chown` có thể bất ngờ?

Trên một bind mount từ Windows NTFS/macOS qua Desktop, việc đổi UID/GID và permission từ container có thể bị giới hạn, mô phỏng hoặc phụ thuộc backend/file sharing. Không nên giả định:

- `chown -R 1000:1000 /workspace` trong container luôn thay đổi owner trên host theo cách Linux native.
- Một tài khoản Windows có cùng số UID với container Linux.
- `chmod 777` là cách an toàn để giải quyết mọi lỗi.
- Root trong container được phép ghi bất kỳ file nào ngoài phạm vi quyền host và cơ chế chia sẻ.

Trước khi sửa quyền, hãy xem **host ACL**, quyền chia sẻ Desktop, mount mode, user của container và tính chất filesystem.

### 9.2. Dùng read-only mount khi chỉ cần đọc

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 sh -c 'cat /workspace/message.txt; id'
~~~

`readonly` làm mount đó không cho phép container ghi qua mount. Đây là một biện pháp giảm tác động, nhất là với file config hoặc tài nguyên chỉ đọc; tuy nhiên nó **không mã hóa dữ liệu** và không thay thế giới hạn quyền đối với mount khác hay Docker daemon.

### 9.3. Container non-root cần quyền gì?

Ví dụ:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 sh -c 'id; cat /workspace/message.txt'
~~~

Lệnh có thể thành công nếu backend chia sẻ file và quyền host cho phép đọc. Nếu báo `Permission denied`, kiểm tra `id`, `ls -ld` từng thành phần đường dẫn, ACL host, Docker Desktop file sharing và cấu hình bảo mật. Đừng chuyển sang `--privileged` hoặc root theo phản xạ.

## 10. Bind mount có thể che file trong image

Giả sử image đã chứa `/app/config.json` hoặc một thư mục `/app/node_modules`. Khi bind mount một source directory của host vào **chính `/app`**, nội dung có sẵn trong image dưới đường dẫn đó có thể bị **che khuất** bởi nội dung mount.

~~~mermaid
flowchart LR
    A["Image chứa /app/node_modules"] --> C["Container filesystem"]
    B["Host project được bind vào /app"] --> C
    C --> D["Dưới /app là nội dung host mount<br/>file image cũ bị che tại mountpoint"]
~~~

Ví dụ:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Nếu chạy:

~~~bash
# Minh họa: source trên host có thể chưa chứa node_modules.
docker run --rm -v "$(pwd):/app" node-app:dev
~~~

`node_modules` đã được cài trong image có thể không còn nhìn thấy dưới `/app` vì bind mount host che filesystem image tại mountpoint. Đây là một nguyên nhân phổ biến của lỗi “build thành công nhưng chạy dev container báo thiếu dependency”.

**Hướng giải quyết:** Mount source vào thư mục phù hợp, đặt dependency/cache ở named volume riêng, hoặc giữ cách chạy image production không phụ thuộc bind source. Với production, ưu tiên artifact được đóng gói trong image và volume/bind mount chỉ cho dữ liệu thực sự cần tách.

## 11. Hiệu năng Docker Desktop: metadata I/O mới là nút thắt thường gặp

Đường đi của một thao tác file từ Linux container tới file host trên macOS/Windows có thể đi qua file sharing và lớp ảo hóa; điều này tạo chi phí mà Linux native không có ở cùng mức.

Những workload dễ thấy khác biệt:

- `npm install`/`npm ci`, package manager JavaScript tạo nhiều file nhỏ và thư mục lồng nhau.
- Python virtualenv/`pip install`, PHP Composer, Ruby gems và các cây dependency lớn.
- Watcher phát hiện thay đổi file, reload ứng dụng và test framework duyệt toàn bộ source.
- IDE/indexer và chương trình thực hiện nhiều `stat`/`readdir`.
- Database ghi fsync/transaction lên thư mục bind từ host, vừa có chi phí vừa cần đánh giá tính đúng đắn của filesystem.

Ngược lại, đọc tuần tự một file lớn hoặc chạy ứng dụng chỉ dùng file đã đóng gói trong image có thể có profile rất khác.

### Nhìn đúng các yếu tố ảnh hưởng

| Yếu tố | Tác động có thể gặp | Cách thử cải thiện |
| --- | --- | --- |
| Source trên macOS host | Phải qua cơ chế chia sẻ vào Linux VM. | Kiểm tra cấu hình file sharing hiện có; dùng named volume cho dependency/cache. |
| Source ở `/mnt/c` trên WSL 2 | Thao tác file Linux qua Windows filesystem có thể tốn chi phí. | Thử chuyển project vào filesystem Linux `/home/...` trong WSL distro. |
| Source trên WSL Linux filesystem | Thường tương thích tốt hơn với Linux metadata operations. | Giữ toolchain/container chạy cùng môi trường WSL và đo workload thực. |
| Hàng trăm nghìn file `node_modules` trên bind | Metadata I/O dày đặc. | Mount named volume ở `/workspace/node_modules`. |
| Database ghi liên tục vào host bind | I/O và sync có thể chậm/khác semantics. | Dùng named volume hoặc storage được hỗ trợ, test backup/consistency. |
| File watcher không nhận sự kiện | File sharing/backend và vị trí source khác Linux native. | Di chuyển source, cập nhật toolchain, thử cấu hình polling có giới hạn. |
| Antivirus/indexer trên host | Có thể tăng độ trễ file I/O. | Đánh giá cấu hình theo chính sách bảo mật, không tắt bảo vệ tùy tiện. |

**Không có thứ hạng tuyệt đối** như “tmpfs luôn nhanh hơn volume” hay “VirtioFS luôn có cùng tốc độ”. Cần đo trên máy, phiên bản Desktop, backend, kiểu thao tác và resource limit thực tế.

## 12. Đặt dependency vào named volume để giảm chi phí file sharing

Ví dụ Compose phục vụ development với Node.js:

~~~yaml
services:
  dev:
    image: node:22-alpine
    working_dir: /workspace
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      # Project host để IDE sửa source và container đọc thay đổi.
      - type: bind
        source: .
        target: /workspace
      # node_modules do Docker quản lý, tránh đặt hàng nghìn file trên host bind.
      - type: volume
        source: dependencies
        target: /workspace/node_modules
    tmpfs:
      - /tmp/work

volumes:
  dependencies:
~~~

Lưu cấu hình thành `compose.yaml` ở root một dự án Node hợp lệ và chạy trên Engine **lab**:

~~~bash
docker compose config
docker compose up -d
docker compose exec dev sh -c 'node --version; ls -ld /workspace /workspace/node_modules'
docker compose down
~~~

Lệnh trên kiểm tra mount và runtime cơ bản, không tự cài dependency. Với một dự án có `package-lock.json`, bạn có thể vào container để chạy `npm ci` khi đã xác minh quyền ghi:

~~~bash
docker compose run --rm dev npm ci
~~~

Khi thực hiện, npm có thể ghi vào named volume được gắn tại `/workspace/node_modules`. **Compose `down` mặc định không xóa named volume**; nếu muốn dọn, cần thao tác có chủ đích và xác minh dữ liệu trước.

### Ưu và nhược điểm

**Ưu:** Giảm số file dependency phải đồng bộ trực tiếp qua host filesystem, tránh xung đột `node_modules` giữa Windows/macOS và Linux container, có thể cải thiện thao tác metadata dày đặc.

**Nhược:** IDE/tool chạy trên host không tự nhìn thấy nội dung volume như thư mục project thường; phải thực hiện một phần toolchain trong container. Nếu UID/GID, lockfile hoặc nền tảng thay đổi, volume dependency có thể cần tái cài theo quy trình.

Vì vậy đây là một **lựa chọn workflow development**, không phải cấu hình bắt buộc cho mọi repo.

## 13. tmpfs là gì và nó nằm ở đâu trên Docker Desktop?

**tmpfs** là filesystem tạm do kernel Linux quản lý, chủ yếu sử dụng bộ nhớ. Với Docker Desktop chạy Linux containers, tmpfs tồn tại **bên trong môi trường Linux VM/kernel của Engine**, không phải một thư mục macOS hay Windows host được share.

~~~mermaid
flowchart TB
    A["Docker Desktop Linux VM/WSL backend"] --> B["Linux kernel"]
    B --> C["Container A<br/>tmpfs /run/scratch"]
    B --> D["Container B<br/>tmpfs /run/scratch"]
    C -. "Không dùng chung dữ liệu chỉ nhờ trùng target path" .- D
    C --> E["Container A bị gỡ<br/>tmpfs mount biến mất"]
~~~

Đặc điểm:

- Dữ liệu tmpfs không được đóng gói trong image layer.
- Tmpfs không phải named volume; không thể gắn lại bằng tên để đọc dữ liệu container trước.
- Dữ liệu thường mất khi container dừng/xóa hoặc mount không còn tồn tại; không dùng cho dữ liệu quan trọng cần bền vững.
- Việc dùng RAM có thể tác động bộ nhớ Linux VM, cgroup limit, khả năng OOM và workload khác.
- **Không nên nói “tmpfs chắc chắn không bao giờ chạm đĩa”**: tùy chính sách kernel, swap và hạ tầng, các trang bộ nhớ có thể bị swap. Với secret có yêu cầu cao, phải xét cả chính sách swap, memory dump, quyền và vòng đời của credential.

Trên **Windows containers**, Docker tmpfs mount không được hỗ trợ theo cách dành cho Linux containers. Bài học chỉ áp dụng cho **Linux container backend** của Docker Desktop.

## 14. Tạo tmpfs có giới hạn kích thước và quyền

Cú pháp phổ biến:

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/run/scratch,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'echo temporary > /run/scratch/info.txt; cat /run/scratch/info.txt'
~~~

`16777216` byte là 16 MiB. Giới hạn này là trần theo cách filesystem xử lý; không tự dành sẵn toàn bộ lượng RAM tại thời điểm container khởi chạy.

Một dạng khác:

~~~bash
docker run --rm \
  --tmpfs /run/scratch:rw,size=16m,mode=1770 \
  alpine:3.21 sh -c 'ls -ld /run/scratch'
~~~

Các cờ `--tmpfs` và `--mount type=tmpfs` có cách khai báo options khác nhau tùy phiên bản Docker CLI/Engine; nên kiểm tra tài liệu phiên bản hiện tại khi cần thêm `mode`, `uid` hoặc `gid`. Không áp dụng ý nghĩa của `readonly` đối với bind mount một cách máy móc sang tất cả option của tmpfs.

### Khi nào dùng tmpfs?

Ví dụ phù hợp:

- Dữ liệu trung gian để xử lý request, không cần sau khi container kết thúc.
- Tệp tạm khi root filesystem được chạy ở chế độ read-only.
- Vùng làm việc có yêu cầu hạn chế ghi xuống storage bền vững, nếu đã đánh giá rủi ro swap.

Ví dụ **không phù hợp**:

- Database data directory cần recovery sau crash/redeploy.
- File upload mà người dùng cần tải lại ngày mai.
- Cache build cần tái sử dụng qua nhiều lần tạo container.
- Nơi duy nhất lưu private key dài hạn không có cơ chế phục hồi/kiểm soát.

### Kết hợp rootfs read-only và tmpfs

~~~bash
# Chỉ minh họa chính sách cho ứng dụng có thể chạy read-only rootfs.
docker run --rm --read-only \
  --mount type=tmpfs,target=/tmp,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'printf "ok\n" > /tmp/probe; cat /tmp/probe'
~~~

`--read-only` khiến root filesystem của container read-only, nhưng mount tmpfs riêng tại `/tmp` vẫn có thể ghi theo quyền. Đây là một phần của hardening; không tự thay thế việc giới hạn capabilities, network, user và tài nguyên.

## 15. Lab A: kiểm chứng bind mount trên Linux/macOS hoặc WSL shell

Lab này không cần build Dockerfile. Chỉ sử dụng image `alpine:3.21` và thư mục host do bạn tạo.

**Preflight:** Docker Engine Linux containers đang chạy, Docker context trỏ tới **Desktop/Engine local đã được phép**, thư mục project là thư mục dành riêng cho lab, và bạn không chạy lệnh trên thư mục chứa dữ liệu production.

### Bước 1 — Tạo source ở host

~~~bash
mkdir -p desktop-mount-lab
printf 'created-on-host\n' > desktop-mount-lab/message.txt
~~~

### Bước 2 — Container đọc source

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 cat /workspace/message.txt
~~~

Kết quả mong đợi:

~~~text
created-on-host
~~~

### Bước 3 — Cho container thêm một dòng, kiểm tra từ host

~~~bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace" \
  alpine:3.21 sh -c 'printf "written-from-container\n" >> /workspace/message.txt'

cat desktop-mount-lab/message.txt
~~~

Kết quả:

~~~text
created-on-host
written-from-container
~~~

Đây là **dữ liệu host thật**, không nằm trong writable layer của container. Container đã bị xóa bằng `--rm` nhưng nội dung file host vẫn tồn tại.

### Bước 4 — Quan sát metadata mount

~~~bash
docker run -d --name desktop007-inspect \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  alpine:3.21 sleep 3600

docker inspect --format '{{json .Mounts}}' desktop007-inspect
docker exec desktop007-inspect cat /workspace/message.txt
docker stop desktop007-inspect
docker rm desktop007-inspect
~~~

Trong `.Mounts`, tìm `Type=bind`, `Destination=/workspace` và `RW=false`. `Source` là đường dẫn mà daemon/Desktop biểu diễn cho mount; có thể khác chuỗi path của shell host do lớp ánh xạ.

### Bước 5 — Dọn dữ liệu tạo bởi lab

Bạn có thể giữ thư mục `desktop-mount-lab` để thực hành thêm. Nếu muốn xóa, chỉ xóa **đúng thư mục do mình tạo** sau khi kiểm tra nội dung trên host. Không dùng câu lệnh xóa đệ quy từ trong container khi source bind tới thư mục lớn của máy.

## 16. Lab B: tương đương trên Windows PowerShell

Sử dụng **Windows Docker Desktop ở Linux containers mode** và thư mục PowerShell local đã được Desktop cho phép chia sẻ.

~~~powershell
# Chuẩn bị source Windows host
$src = Join-Path (Get-Location).Path 'desktop-mount-lab'
New-Item -ItemType Directory -Path $src -Force | Out-Null
Set-Content -LiteralPath (Join-Path $src 'message.txt') -Value 'created-on-windows-host' -Encoding Ascii

# Read-only bind: container chỉ đọc file host
docker run --rm --mount "type=bind,source=$src,target=/workspace,readonly" alpine:3.21 cat /workspace/message.txt

# Writable bind: container thêm dòng, host nhìn thấy thay đổi
docker run --rm --mount "type=bind,source=$src,target=/workspace" alpine:3.21 sh -c 'echo written-from-linux-container >> /workspace/message.txt'
Get-Content -LiteralPath (Join-Path $src 'message.txt')
~~~

Nếu path `$src` chứa dấu phẩy hoặc ký tự đặc biệt ảnh hưởng parser của `--mount`, hoặc thuộc một ổ đĩa không được Desktop chia sẻ, hãy thử một thư mục test đơn giản trong vùng được hỗ trợ và kiểm tra `docker info`/cấu hình Desktop. Không mặc định mọi đường dẫn UNC, ổ mạng hoặc ổ gắn ngoài đều được ánh xạ như thư mục người dùng.

**Đừng dùng lệnh Bash `$(pwd)` và cú pháp PowerShell `Join-Path` lẫn nhau**. Chúng phục vụ các shell khác nhau, trong khi **đích trong Linux container vẫn là `/workspace`** ở cả hai ví dụ.

## 17. Lab C: chứng minh tmpfs không giữ dữ liệu sau khi container biến mất

Lab dùng một container chạy nền để bạn có thể `exec` vào xem file, sau đó xóa container và tạo một tmpfs mới ở cùng đích.

### Bước 1 — Xác minh tên container chưa được sử dụng

~~~bash
docker ps -a --filter name=desktop007-tmpfs
~~~

Nếu tên đã được sử dụng bởi workload khác, hãy chọn tên riêng, **không xóa container của người khác**.

### Bước 2 — Tạo container có tmpfs 16 MiB

~~~bash
docker run -d --name desktop007-tmpfs \
  --mount type=tmpfs,target=/run/scratch,tmpfs-size=16777216 \
  alpine:3.21 \
  sh -c 'printf "one-container-only\n" > /run/scratch/state.txt; sleep 3600'
~~~

Quan sát:

~~~bash
docker exec desktop007-tmpfs cat /run/scratch/state.txt
docker inspect --format '{{json .Mounts}}' desktop007-tmpfs
~~~

Trong `.Mounts`, `Type` là `tmpfs` và `Destination` là `/run/scratch`. Không có tên volume ổn định để gắn lại.

### Bước 3 — Xóa container rồi tạo tmpfs khác

~~~bash
docker stop desktop007-tmpfs
docker rm desktop007-tmpfs

docker run --rm \
  --mount type=tmpfs,target=/run/scratch,tmpfs-size=16777216 \
  alpine:3.21 \
  sh -c 'if [ -e /run/scratch/state.txt ]; then echo unexpected-existing-file; else echo fresh-empty-tmpfs; fi'
~~~

Kết quả mong đợi:

~~~text
fresh-empty-tmpfs
~~~

Dữ liệu từ container cũ không được kế thừa. **Đây là hành vi đúng của tmpfs**, không phải lỗi Docker Desktop hay lỗi permission.

### Bước 4 — Đối chiếu với bind mount

Trong Lab A/B, dữ liệu ghi từ container vẫn còn ở file host khi container biến mất. Trong Lab C, dữ liệu chỉ nằm trong tmpfs của container cũ, và tmpfs mới không chứa file đó.

Sự khác biệt này là lý do không nên dùng tmpfs thay volume khi xây dựng database hoặc ứng dụng cần persistence.

## 18. Phương pháp đo hiệu năng có bằng chứng

Để quyết định nên đặt một directory ở bind mount hay named volume, cần đo **cùng workload**, cùng container image và đúng Docker Engine. Không nên chỉ dựa trên một số “x lần nhanh hơn” từ hệ thống khác.

### Bảng thí nghiệm gợi ý

| Điều kiện | Thử nghiệm | Điều cần ghi nhận |
| --- | --- | --- |
| Linux source trên WSL `/home` | Duyệt/tạo nhiều file nhỏ trong container với bind source. | Thời gian, CPU, RAM, số file và khả năng watcher. |
| Source trên Windows `/mnt/c` | Chạy y hệt workload. | Chênh lệch so với filesystem Linux, tác động host I/O. |
| Named volume | Chạy thao tác file tương đương trên volume Docker-managed. | Chi phí metadata trong Linux VM, vòng đời dữ liệu. |
| tmpfs | Chạy thao tác tạm nhỏ trong giới hạn RAM. | Tốc độ và mức tăng memory/cgroup usage. |
| Image layer / container writable layer | Đọc hoặc ghi trong container không bind host. | Mốc tham khảo, lưu ý cơ chế overlay và cache kernel. |

### Ví dụ nhỏ để quan sát chi phí thao tác file

Với thư mục `desktop-mount-lab` của lab còn tồn tại:

~~~bash
# Tạo đúng 200 file nhỏ trong thư mục lab, không dùng trên project thật.
time docker run --rm \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/work" \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 200 ]; do : > "/work/perf-$i.txt"; i=$((i+1)); done'
~~~

Thí nghiệm so sánh với named volume:

~~~bash
docker volume create desktop007-perf
time docker run --rm \
  --mount type=volume,source=desktop007-perf,target=/work \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 200 ]; do : > "/work/perf-$i.txt"; i=$((i+1)); done'
~~~

Sau khi xác minh volume chỉ chứa dữ liệu lab và không còn container dùng, có thể xóa:

~~~bash
docker volume rm desktop007-perf
~~~

**Lưu ý phương pháp:** `time docker run` bao gồm startup container và có thể chịu ảnh hưởng cache kernel; phép thử 200 file quá nhỏ để đại diện cho mọi workload. Nên lặp lại nhiều lần, thử số file phù hợp, đo thêm riêng operations bằng công cụ profiling và không chạy benchmark gây tải lớn trên Docker Engine đang có workload quan trọng.

Trên PowerShell, thay phép đo `time` bằng `Measure-Command` cho một script block phù hợp; không tự sao chép cú pháp Bash vào PowerShell. Không kết luận cách tối ưu chỉ từ một lần chạy.

### Giám sát tài nguyên

~~~bash
docker stats
docker system df
~~~

`docker stats` giúp quan sát tài nguyên container, nhưng kết quả memory/CPU/I/O không trực tiếp đo riêng latency của lớp file sharing. Trên Docker Desktop, xem thêm giới hạn RAM/CPU của VM, tình trạng host và các chỉ số workload. Không lấy `docker system df` làm phép đo trực tiếp độ trễ bind mount.

## 19. File watcher và tính nhất quán khi chỉnh sửa bằng IDE

Trong môi trường phát triển, bạn thường sửa file trên host bằng IDE và mong ứng dụng Linux trong container tự reload. Việc cập nhật nội dung file và việc nhận **file change events** là hai câu hỏi khác nhau:

1. **File content mới có xuất hiện trong container không?** Có thể kiểm tra bằng `cat` hoặc checksum tại cả host và container.
2. **Watcher đã nhận event chưa?** Phụ thuộc filesystem, backend file sharing và công cụ theo dõi.

Ví dụ khi một watcher không phản ứng:

~~~bash
# Giả sử container dev của bạn đang chạy và có /workspace/src
docker exec TEN_CONTAINER sh -c 'ls -l /workspace/src; date'
~~~

Trước tiên kiểm tra path và file content thực tế. Nếu nội dung đã cập nhật nhưng ứng dụng không reload, xem cấu hình watcher/polling và môi trường chia sẻ file. Một số công cụ hỗ trợ **polling** để kiểm tra thay đổi theo chu kỳ, nhưng polling có thể tăng CPU, pin và I/O; chỉ bật khi đã đánh giá nguyên nhân và ngưỡng phù hợp.

Docker Compose có các workflow phát triển như **Compose Watch** trong những phiên bản hỗ trợ, có thể đồng bộ hoặc rebuild khi file đổi. Đây là một lựa chọn khác ngoài bind source trực tiếp, không phải giải pháp mặc định cho mọi stack. Cần kiểm tra phiên bản Compose và cấu hình đồng bộ/ignore trước khi áp dụng.

## 20. Bảo mật bind mount và tmpfs trên Docker Desktop

Bind mount có thể trao cho container quyền truy cập **file thật trên host**. Một container chạy bằng image không đáng tin cậy nếu được gắn `$HOME` hoặc toàn bộ ổ đĩa host có quyền ghi có thể đọc/sửa dữ liệu không liên quan ứng dụng.

Các nguyên tắc:

- **Mount phạm vi nhỏ nhất**: chỉ cấp thư mục/file cần dùng, không mount home directory hoặc Docker socket nếu không cần.
- **Ưu tiên read-only** với source code/config chỉ cần đọc; đừng để container sửa file host một cách tình cờ.
- **Không dựa vào việc “đã ở trong VM” để coi dữ liệu host vô hại**; file sharing là một cầu nối có chủ đích và tạo bề mặt truy cập.
- **Dùng non-root** khi có thể, nhưng vẫn phải kiểm tra ACL/quyền ánh xạ; non-root không tự tạo ranh giới bảo mật đầy đủ.
- **Tmpfs không phải secret manager**: dữ liệu có thể hiện trong process memory, logs, dumps hoặc swap; dùng Docker/BuildKit secrets hay cơ chế phân phối credential thích hợp khi cần.
- **Tránh `--privileged`, `chmod 777` và sửa ACL toàn bộ thư mục** chỉ để khắc phục lỗi mount.
- **Kiểm soát Docker context** trước thao tác: một mount path remote sai hoặc tài nguyên production bị tác động là rủi ro vận hành riêng.

### Một cấu hình giới hạn ghi để tham khảo

~~~bash
# Dành cho bài lab: root filesystem readonly, code host readonly,
# chỉ có tmpfs tạm cho chương trình tạo file nhỏ.
docker run --rm --read-only --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/desktop-mount-lab,target=/workspace,readonly" \
  --mount type=tmpfs,target=/tmp,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'cat /workspace/message.txt; printf "ok\n" > /tmp/healthcheck'
~~~

Tùy permission của tmpfs và Desktop file sharing, user 10001 có thể cần được phép đọc file host và ghi tmpfs. Nếu lỗi, hãy kiểm tra quyền thực tế; không tự động thêm root hoặc sửa quyền host rộng hơn. Đây là ví dụ ranh giới truy cập, không phải cấu hình production hoàn chỉnh.

## 21. Bảng xử lý lỗi thực tế

| Triệu chứng | Nguyên nhân có thể | Cách điều tra/khắc phục |
| --- | --- | --- |
| `invalid mount config for type "bind": bind source path does not exist` | Source path sai, đang ở sai shell hoặc không tồn tại tại nơi daemon nhìn thấy. | In path tuyệt đối, kiểm tra Desktop sharing/remote context, tạo đúng thư mục nếu thuộc lab. |
| Dùng `-v` không báo lỗi nhưng container thấy thư mục rỗng | Docker tự tạo source directory do gõ sai tên. | Kiểm tra `docker inspect .Mounts`, host path và dùng `--mount` để phát hiện sớm. |
| `Mounts.Source` không giống chuỗi Windows/macOS đã nhập | Docker Desktop ánh xạ path vào Linux VM. | Đối chiếu dữ liệu thực và source ở host; không phụ thuộc đường dẫn mountpoint nội bộ. |
| Docker Desktop báo `Mounts denied` hoặc thư mục chưa được chia sẻ | Source nằm ngoài vùng Desktop cho phép hoặc bị hệ điều hành từ chối. | Kiểm tra quyền file sharing và quyền riêng tư của host; cấp đúng thư mục cần thiết. |
| `Permission denied` dù đã mount thành công | User Linux khác UID/GID, host ACL hạn chế, mount readonly hoặc security policy. | `id`, `ls -l`, inspect `RW`, kiểm tra ACL Windows/macOS. |
| `chown` không mang lại hiệu quả mong đợi trên Windows bind | NTFS/ACL không ánh xạ hoàn toàn vào Linux ownership. | Chỉnh quyền ở tầng host phù hợp hoặc dùng named volume cho dữ liệu Linux-managed. |
| Script chạy trong Linux báo `bad interpreter` hoặc `^M` | File được lưu với CRLF hoặc shebang sai. | Chuẩn hóa LF, kiểm tra executable permission và interpreter. |
| Hai file chỉ khác chữ hoa nhưng không tách biệt | Host filesystem không phân biệt chữ hoa/thường. | Chuẩn hóa tên file hoặc đặt project trên filesystem Linux hỗ trợ đúng semantics. |
| `npm ci`/`composer install` chậm trên bind | Nhiều thao tác file nhỏ qua lớp file sharing. | Thử named volume cho dependencies, source ở WSL Linux fs, đo lại. |
| Source đổi nhưng hot reload không chạy | Watcher event không đến đúng hoặc watcher cấu hình sai. | Kiểm tra content trong container, thử polling có kiểm soát/Compose Watch. |
| `docker exec` không thấy file vừa sửa trên laptop | Gắn nhầm path, context remote, hoặc mount bị che bởi mount khác. | Inspect `.Mounts`, xác minh source/target và Desktop sharing. |
| Bind mount che `node_modules` đã cài trong image | Mount host vào cả thư mục ứng dụng làm khuất file image. | Tách mounts, dùng named volume cho `node_modules` hoặc bỏ bind khi chạy production. |
| Tmpfs có file khi container chạy nhưng mất sau recreate | Tmpfs tạm thời theo vòng đời mount/container. | Dùng named volume nếu cần persistence. |
| Tmpfs báo `No space left on device` | Đụng trần `tmpfs-size` hoặc giới hạn tài nguyên. | Kiểm tra file và size, memory/cgroup, chọn giới hạn phù hợp, không để file tạm phình vô hạn. |
| Tmpfs gây OOM hoặc container bị kill | Tăng memory usage dưới giới hạn VM/cgroup. | Quan sát `docker stats`, giới hạn tmpfs và workload; xử lý áp lực bộ nhớ. |
| `tmpfs` không chạy với Windows container | Linux tmpfs không được hỗ trợ như trên Linux backend. | Chuyển Linux containers cho lab hoặc dùng cơ chế phù hợp Windows. |
| Chạy từ PowerShell nhưng path kiểu `/home/user` không tồn tại | Nhầm Windows host path với WSL/Linux path. | Xác định môi trường shell và lưu dự án ở vị trí phù hợp. |
| `docker compose down -v` xóa dependency volume | Compose được yêu cầu xóa named/anonymous volumes thuộc project. | Kiểm tra dữ liệu/backup; không dùng `-v` trong cleanup mặc định nếu còn cần volume. |

### Quy trình chẩn đoán ngắn

1. **Đúng daemon và backend?** `docker context show`, `docker info`, Docker Desktop Linux containers mode.
2. **Source nằm ở đâu?** macOS, Windows PowerShell path, WSL `/home` hay `/mnt/c`, hoặc remote host.
3. **Mount type là gì?** `docker inspect .Mounts`: bind, volume hay tmpfs; kiểm tra destination và `RW`.
4. **File content có đúng không?** Đọc file từ host và container, so sánh tên, case và line endings.
5. **Permission nào ngăn truy cập?** Linux UID/GID, Windows/macOS ACL, readonly mode, Desktop sharing.
6. **Nếu chậm, workload gì?** Metadata/file nhỏ, event watcher, fsync, cache, hay CPU/network.
7. **Dữ liệu cần bền vững không?** Nếu có, không để duy nhất trên tmpfs hoặc writable layer.

## 22. Case study: Node development chậm và mất dependency sau khi bind source

Một nhóm phát triển Node.js trên Windows Docker Desktop. Repo nằm ở `C:\Users\dev\project`. Dockerfile build image đã chạy `npm ci`, nhưng Compose gắn toàn bộ repo host vào `/app`:

~~~yaml
services:
  api:
    image: api:dev
    working_dir: /app
    volumes:
      - .:/app
~~~

**Triệu chứng:**

- Container báo thiếu module dù Dockerfile đã cài dependency.
- Khi chạy `npm install` trong container, thời gian rất lâu và hàng nghìn file xuất hiện trong Windows repo.
- IDE sửa file nhưng watcher đôi khi không reload.

**Phân tích theo từng tầng:**

1. Bind `.:/app` có thể **che** `/app/node_modules` từ image.
2. Package manager ghi hàng nghìn file lên Windows host bind, làm tăng metadata I/O qua Desktop/WSL.
3. File watcher gặp semantics và event forwarding khác Linux native.
4. Chạy container bằng root để “fix” không giải quyết đúng nguyên nhân và còn làm tăng rủi ro quyền ghi.

**Một phương án phát triển khác:**

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: .
        target: /app
      - type: volume
        source: api_deps
        target: /app/node_modules

volumes:
  api_deps:
~~~

Sau `docker compose up -d`, có thể cài dependency vào named volume bằng `docker compose exec api npm ci` khi có `package.json`/lockfile và quyền tương ứng. Nếu dùng WSL 2, thử đặt source ở `/home/...` và đo lại cùng workload.

**Đánh đổi:** Named volume giúp giữ dependency riêng trong Linux VM, nhưng tooling chạy trên Windows host có thể không truy cập được trực tiếp vào `node_modules`; khi đó nên chạy lint/test/IDE integration trong container hoặc WSL. Một workflow tốt được chọn theo **khả năng cộng tác, file watcher và đo lường** chứ không chỉ theo benchmark đơn lẻ.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Trên Docker Desktop macOS, một bind mount từ `/Users/me/project` vào `/workspace` có bỏ qua Linux VM hoàn toàn không?

*Gợi ý:* Không. Linux container/daemon chạy qua môi trường VM và cơ chế file sharing của Desktop.

**Câu 2.** Một thư mục source không tồn tại, `-v` và `--mount type=bind` thường khác nhau ở điều gì?

*Gợi ý:* `-v` có thể tự tạo thư mục nguồn, còn `--mount type=bind` thường báo lỗi. Vì vậy `--mount` giúp phát hiện typo.

**Câu 3.** Trên Windows WSL 2, vì sao dự án ở `/home/user/project` có thể phù hợp hơn `/mnt/c/...` cho toolchain Linux nhiều file nhỏ?

*Gợi ý:* Filesystem Linux của WSL thường tránh một phần overhead khi thao tác metadata qua ổ Windows; vẫn cần đo từng workload.

**Câu 4.** Container Linux báo file owner UID 1000. Có thể suy ra Windows ACL của file host tương ứng với user 1000 không?

*Gợi ý:* Không. Docker Desktop có lớp ánh xạ filesystem; Windows ACL không đơn giản là Linux UID/GID.

**Câu 5.** Một bind mount source code từ host có quyền đọc-ghi cho container. Xóa file bằng lệnh trong container có thể làm mất file host không?

*Gợi ý:* Có. Bind mount là liên kết tới dữ liệu host thật, không phải bản copy trong image.

**Câu 6.** Vì sao `node_modules` có thể biến mất sau khi bind toàn bộ project vào `/app`?

*Gợi ý:* Bind mount che các file có sẵn trong image tại cùng mountpoint.

**Câu 7.** Tmpfs có phải lựa chọn đúng để giữ uploads sau khi recreate container không?

*Gợi ý:* Không. Dữ liệu tmpfs không bền vững qua vòng đời container; dùng named volume hoặc storage phù hợp.

**Câu 8.** Dùng tmpfs để giữ secret có đảm bảo tuyệt đối dữ liệu không bao giờ đi xuống disk không?

*Gợi ý:* Không. Swap/memory dump và chính sách kernel vẫn cần đánh giá; tmpfs không thay secret manager.

**Câu 9.** `docker inspect .Mounts` hiện `Type=bind` và `RW=false`. Điều đó chứng minh gì?

*Gợi ý:* Container có bind mount được cấu hình read-only ở destination tương ứng; không chứng minh mọi mount khác đều chỉ đọc.

**Câu 10.** Vì sao benchmark dùng `time docker run` một lần chưa đủ kết luận bind mount chậm hơn named volume bao nhiêu?

*Gợi ý:* Thời gian gồm startup, cache, I/O nền và các biến số host; cần lặp lại và đo workload tương đương.

## 24. Checklist cho dự án chạy trên Docker Desktop

- [ ] Xác định host OS, Docker Desktop backend, Docker context và Linux/Windows container mode.
- [ ] Ghi rõ source host path và target container path; không nhầm WSL `/home` với Windows `C:\...`.
- [ ] Ưu tiên đường dẫn tuyệt đối với `--mount type=bind`; tránh source bị tự tạo do typo.
- [ ] Kiểm tra thư mục đã được Docker Desktop chia sẻ đúng phạm vi và host ACL cho phép truy cập cần thiết.
- [ ] Đặt read-only cho bind mount chỉ cần đọc; không mount cả home/disk nếu không cần.
- [ ] Không phụ thuộc vào `chown/chmod` trên host bind như thể luôn là Linux ext4 native.
- [ ] Kiểm tra case sensitivity, executable bit, Git line endings và file watcher trên OS thực tế.
- [ ] Không vô tình che dependency/file từ image bằng bind mount project root.
- [ ] Thử named volume cho directory nhiều file nhỏ hoặc dữ liệu cần bền vững; có backup khi dữ liệu quan trọng.
- [ ] Dùng tmpfs cho file tạm, đặt giới hạn memory và hiểu rằng dữ liệu không tồn tại sau recreate.
- [ ] Đo latency, metadata I/O, CPU và resource usage thay vì tối ưu theo cảm giác.
- [ ] Đảm bảo Compose không xóa named volume còn cần khi `down --volumes`.
- [ ] Đã kiểm tra lại `docker inspect .Mounts` và ứng dụng thật sau khi thay đổi cấu hình.

## 25. Tổng kết

Trên Docker Desktop, **bind mount là cầu nối giữa filesystem của macOS/Windows (hoặc WSL 2) và Linux container**, nên phải quan tâm tới vị trí đường dẫn, quyền file, semantics và chi phí file sharing. **Named volume** thường thích hợp hơn cho dữ liệu mà Linux container cần quản lý lâu dài hoặc truy cập với mật độ file nhỏ cao; **tmpfs** phù hợp dữ liệu tạm trong một container, nhưng không phải giải pháp persistence.

Khi gặp lỗi hoặc hiệu năng kém, hãy đi theo thứ tự: **đúng context/Engine → đúng đường dẫn source/target → đúng loại mount → quyền/ACL → file content/case/line endings → cache/I/O/watchers → chọn lại bind/volume/tmpfs**. Thực hành và đo đạc trên đúng Docker Desktop version/backend quan trọng hơn các quy tắc tối ưu mang tính tuyệt đối. Kiến thức này là nền tảng để phát triển Dockerfile, BuildKit, Compose và vận hành container có dữ liệu an toàn trong môi trường đa hệ điều hành.

## Tài liệu tham khảo chính thức

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): source/target, read-only, đường dẫn host và khác biệt `--mount`/`-v`.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tmpfs, giới hạn kích thước, quyền và rủi ro dữ liệu không bền vững.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): Docker-managed volumes và vòng đời dữ liệu.
- [Docker Docs — Docker Desktop for Mac settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): các tùy chọn tài nguyên và file sharing theo nền tảng.
- [Docker Docs — Docker Desktop WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): tích hợp WSL 2, cách lưu source và thực hành hiệu năng.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): volumes, tmpfs và cấu hình service.
- [Docker Docs — Compose file volumes](https://docs.docker.com/reference/compose-file/volumes/): named volume, lifecycle và external volumes.
- [Docker Docs — Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/): workflow đồng bộ/rebuild cho development.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): kiểm chứng `.Mounts` và cấu hình runtime.
