# Điều chỉnh tài nguyên máy ảo của Docker Desktop

Một laptop Windows hoặc macOS có 16 GB RAM và 8 CPU logic. Bạn chạy `docker compose up` cho một API Java, PostgreSQL và Redis, rồi thấy quá trình build chậm, container bị dừng với lỗi thiếu bộ nhớ hoặc Docker Desktop báo không còn đủ dung lượng ổ đĩa. Có người đề xuất thêm `--memory=8g` khi tạo container; người khác muốn tăng CPU/RAM của **máy ảo Docker Desktop**. Hai thao tác này **không cùng phạm vi**.

Docker Desktop chạy Linux containers thông qua một môi trường Linux do Docker quản lý, thường là **VM hoặc WSL 2** tùy hệ điều hành và backend. Bạn cần phân biệt rõ **tài nguyên vật lý của máy**, **tài nguyên được cho phép hoặc phân bổ cho môi trường Linux**, và **giới hạn từng container/cgroup**. Nếu VM chỉ được phép dùng 4 GB RAM, việc đặt `mem_limit: 8g` cho một service không tạo thêm 4 GB RAM vật lý cho VM.

Bài thuộc chương **Giới hạn tài nguyên** trong module Docker về Docker Engine, image, container, network, volume, Dockerfile, BuildKit, Compose, tối ưu build và vận hành. Mục tiêu là biết cách xem và điều chỉnh đúng **CPU, RAM, swap và không gian đĩa** của Docker Desktop trên macOS/Windows (và nhận biết biến thể Linux), đặc biệt phân biệt Windows **WSL 2** với các backend VM khác; sau đó kiểm chứng bằng Docker CLI, theo dõi tác động, tránh làm mất dữ liệu hoặc gián đoạn workload.

> **Nguyên tắc xuyên suốt:** tăng hạn mức VM **không nâng cấp phần cứng** của laptop. VM và container vẫn chia sẻ năng lực thực với hệ điều hành host và các ứng dụng khác; thay đổi phải dựa trên số liệu, không phải chọn giá trị càng lớn càng tốt.

## 1. Ba tầng tài nguyên: host → Linux VM/WSL → container

### 1.1. Kiến trúc cần hình dung

~~~mermaid
flowchart TB
    HW["Máy vật lý<br/>Windows/macOS, CPU/RAM/SSD"] --> VM["Linux VM hoặc WSL 2 utility VM<br/>CPU/RAM/swap/disk theo backend"]
    VM --> ENG["Docker Engine + BuildKit<br/>image store, network, volume"]
    ENG --> CGA["Cgroup container A<br/>--cpus, --memory, --pids-limit"]
    ENG --> CGB["Cgroup container B<br/>Compose cpus, mem_limit"]
    VM --> SYS["Linux kernel, page cache,<br/>filesystem và dịch vụ hệ thống"]
    HW --> APPS["Ứng dụng host<br/>IDE, browser, hệ điều hành"]
~~~

**Tầng 1 — Host vật lý:** CPU, RAM, SSD có thật. Máy có 16 GB RAM thì Docker Desktop không thể biến nó thành 24 GB RAM vật lý. Host còn cần tài nguyên cho Windows/macOS, IDE, trình duyệt và các dịch vụ khác.

**Tầng 2 — Môi trường Linux của Docker Desktop:** được một backend VM/WSL quản lý. Backend có thể cấu hình số vCPU, giới hạn memory, swap và dung lượng tối đa dành cho disk image. Việc thay đổi các giá trị này ảnh hưởng **toàn bộ Docker Engine trong môi trường đó**, không chỉ một container.

**Tầng 3 — Container:** kernel Linux dùng cgroup để hạn chế một nhóm tiến trình theo CPU, memory, PIDs... Các tham số `docker run --cpus`, `docker run --memory` hoặc Compose `cpus`, `mem_limit` kiểm soát container; chúng **không thay đổi cấu hình cấp VM**.

Ví dụ minh họa:

| Phạm vi | CPU | RAM | Bạn thay đổi ở đâu? |
|---|---:|---:|---|
| Máy vật lý | 8 CPU logic | 16 GB | Phần cứng và hệ điều hành host |
| Linux VM/WSL của Docker Desktop | Tối đa 4 vCPU | Tối đa 6 GB | Docker Desktop Resources hoặc cấu hình WSL, tùy backend |
| Container API | CPU quota tương đương 1 CPU | `--memory=768m` | Docker run hoặc Compose |
| Container database | CPU quota tương đương 2 CPU | `--memory=2g` | Docker run hoặc Compose |

**Các số chỉ là ví dụ**, không phải cấu hình khuyến nghị cho mọi máy. 4 vCPU của VM có thể được lập lịch trên CPU logic vật lý theo hypervisor; một quota 1 CPU trong container không đặt riêng hẳn một core. Bộ nhớ mà VM được phép dùng cũng không nhất thiết được giữ/cấp phát vật lý toàn bộ ngay khi khởi động.

### 1.2. “Tăng VM limit” khác “tăng limit container”

Giả sử VM được phép dùng tối đa 4 GB RAM:

- **Tăng container từ `--memory=512m` lên `--memory=2g`:** tăng trần memory **của container đó**. VM vẫn có trần cấp VM như trước.
- **Tăng VM memory từ 4 GB lên 8 GB:** cho môi trường Linux dùng tối đa nhiều RAM host hơn theo backend; container vẫn giữ giới hạn riêng nếu bạn không thay đổi nó.
- **Tăng CPU VM từ 2 lên 4 vCPU:** Engine có thể có thêm CPU time để lập lịch, nhưng các container có CPU quota riêng vẫn chịu quota đó.
- **Tăng disk image limit:** cho Docker Engine có khả năng lưu nhiều image/layer/volume/cache hơn nếu host có dung lượng; không tăng RAM hay CPU.

Vì thế, khi service bị OOM, phải xem **OOM ở cgroup của container, ở VM hay toàn host**. Nếu container chỉ được 512 MiB trong khi VM có 8 GB, tăng VM memory không tự sửa được hard limit 512 MiB.

### 1.3. Cgroup không biến một VM thành nhiều máy vật lý

Trên một Docker Engine, nhiều container dùng chung Linux kernel của VM. Cgroup là cơ chế theo dõi/điều tiết tài nguyên tiến trình, không tạo thêm thanh RAM hoặc core CPU mới.

Tổng memory limits của nhiều container có thể lớn hơn memory VM; đó là **nhiều mức trần độc lập**, không phải lời hứa rằng tất cả container cùng đạt trần mà không tranh chấp.

## 2. Xác định Docker Desktop đang dùng backend nào trước khi chỉnh

Không nên vào một màn hình Settings rồi mặc định máy nào cũng có cùng thanh trượt CPU và RAM. Cách cấu hình phụ thuộc **hệ điều hành, phiên bản Docker Desktop và Virtual Machine Manager (VMM)**.

| Nền tảng / backend | Nơi cấu hình CPU/RAM/swap chủ yếu | Ghi chú |
|---|---|---|
| **macOS** chạy Linux containers | Docker Desktop → **Settings → Resources → Advanced** (khi backend/phiên bản hiển thị) | Có thể chọn VMM được hỗ trợ trong Settings; thay đổi có thể cần Apply & restart |
| **Windows – WSL 2 backend** | **WSL Settings** hoặc `%UserProfile%\.wslconfig` | CPU/RAM/swap của WSL 2 utility VM áp dụng cho các distro WSL 2, không chỉ Docker |
| **Windows – Hyper-V backend** | Docker Desktop → **Settings → Resources → Advanced** | Docker có Linux VM riêng; không dùng `.wslconfig` để giới hạn VM Hyper-V của Docker |
| **Windows – Docker VMM** (nếu phiên bản hỗ trợ) | Docker Desktop → **Settings → Resources → Advanced** | VM Docker riêng; khác WSL 2; tính năng/điều kiện tùy phiên bản |
| **Docker Desktop trên Linux** | Docker Desktop → **Settings → Resources → Advanced** khi có | Desktop Linux khác với chỉ cài Docker Engine native trên Linux |

**Lưu ý về phiên bản:** Docker Desktop có nhiều VMM, gồm cả Docker VMM ở một số bản mới. Không phải mọi bản đều có tùy chọn hoặc tên menu giống nhau. Hãy xác định **backend đang dùng thực tế**, thay vì copy một ảnh màn hình hoặc hướng dẫn của bản khác.

### 2.1. Kiểm tra Docker CLI đang nối tới Engine nào

~~~bash
docker context show
docker version
docker info --format 'engine={{.Name}} cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
~~~

Giải thích:

- `docker context show`: xác định context hiện hành. Nếu trỏ sang **remote Engine**, thay đổi Docker Desktop trên laptop có thể **không ảnh hưởng** lệnh Docker đang chạy.
- `docker version`: xem CLI/Engine version; việc CLI chạy được không chứng minh Engine là Desktop local.
- `docker info .NCPU` và `.MemTotal`: tổng CPU/RAM **mà Engine báo cho môi trường của nó**; trên Docker Desktop thường phản ánh Linux VM/WSL, không nhất thiết toàn bộ host vật lý.

Trên Windows PowerShell và macOS Terminal, ba lệnh trên chạy tương tự nếu Docker CLI đã được cài đặt và Engine hoạt động.

### 2.2. Phân biệt WSL Integration với nguồn cấp CPU/RAM

Trên Windows, Docker Desktop có mục **WSL Integration** để các distro như Ubuntu dùng Docker CLI/Engine theo cấu hình tích hợp. Mục đó **không phải thanh cấp RAM riêng cho Ubuntu**.

Khi Docker Desktop dùng **WSL 2 backend**, giới hạn ở cấp WSL 2 utility VM là phạm vi **chung** cho các WSL 2 distro liên quan. Thay đổi `.wslconfig` không chỉ áp dụng cho một container Docker và có thể ảnh hưởng cả Ubuntu, Debian hay công cụ phát triển khác chạy bằng WSL 2.

Khi dùng backend **Hyper-V hoặc Docker VMM** tách biệt, các WSL distro và VM Docker có thể có **hai nhóm hạn mức khác nhau**. Nếu cả hai cùng chạy, phải chừa tài nguyên vật lý cho cả chúng và Windows.

## 3. macOS và backend VM độc lập: chỉnh trong Docker Desktop

Với backend cung cấp cấu hình tài nguyên qua Docker Desktop:

1. Mở Docker Desktop Dashboard.
2. Mở **Settings** (biểu tượng bánh răng).
3. Chọn **Resources → Advanced**.
4. Quan sát các mục hiện có: **CPU limit**, **Memory limit**, **Swap**, **Disk usage limit** và **Disk image location**. Tùy VMM/phiên bản, không phải mọi mục đều xuất hiện như nhau.
5. Ghi lại giá trị cũ, chọn giá trị mới phù hợp host và workload.
6. Dùng **Apply & restart** hoặc nút áp dụng mà giao diện thực tế cung cấp; Docker Desktop có thể cần khởi động lại Linux VM.
7. Sau khi Engine chạy lại, dùng `docker info`, `docker stats`, kiểm tra service và disk usage để xác minh.

**Không có một giá trị “tốt nhất” cho mọi máy.** Ví dụ trên laptop 16 GB đang mở IDE, browser và database local, tăng Docker memory lên gần 16 GB có thể làm host bị áp lực RAM/swap, dù container hoạt động nhanh hơn trong thời gian ngắn.

### 3.1. CPU limit

Mục CPU trong Settings đặt số CPU logic/vCPU tối đa VM Docker được sử dụng theo backend.

- Tăng CPU có thể giúp **Maven/Gradle**, biên dịch, BuildKit song song hoặc nhiều service chạy đồng thời khi đang bị thiếu CPU.
- Tăng CPU không giúp tác vụ chỉ chờ network/disk hoặc bị lock trong ứng dụng.
- Nếu một container đã giới hạn `--cpus=0.5`, tăng vCPU của VM **không tự bỏ quota** ấy.
- Đặt ít vCPU quá có thể khiến tất cả container, Docker daemon và builder cùng phải tranh CPU.

Quan sát tổng CPU của Engine sau khi áp dụng bằng `docker info --format '{{.NCPU}}'`; còn giới hạn từng container xem ở `docker inspect`.

### 3.2. Memory limit

Mục Memory đặt mức RAM mà Linux VM Docker **được phép dùng** theo cấu hình backend. Nó không có nghĩa toàn bộ lượng này lập tức bị “khóa” khỏi macOS/Windows ở mọi VMM; cơ chế cấp phát và thu hồi bộ nhớ phụ thuộc hypervisor/backend.

Khi cân nhắc tăng:

- Kiểm tra **memory pressure** của host, không chỉ số RAM “free”.
- Cộng nhu cầu thực tế của các service: JVM heap/native, PostgreSQL shared buffers/cache, Redis data, cache của build tool và Linux kernel.
- Chừa RAM cho host và phần mềm khác; tăng từng bước và đo.
- Nếu chỉ một container OOM do `mem_limit` thấp, xem xét limit của container trước khi tăng VM.

Một VM nhiều RAM nhưng host thiếu RAM vật lý có thể khiến host phải swap và toàn bộ máy chậm đi.

### 3.3. Swap

Swap là không gian dự phòng lưu một số trang bộ nhớ trên ổ đĩa khi memory pressure, không thay RAM vật lý. Docker Desktop có thể cho chỉnh swap file của VM; tăng swap **không biến SSD thành RAM có cùng hiệu năng**.

- Swap có thể giúp tránh một số lỗi allocation ngắn hạn nhưng đổi lại độ trễ I/O.
- Workload database hoặc latency-sensitive có thể bị ảnh hưởng rõ khi swap nhiều.
- Cấu hình swap của VM **khác** `--memory-swap` của một container.
- Nếu host/VM quá tải, chỉ tăng swap thường không giải quyết nguyên nhân gốc.

### 3.4. Disk usage limit và vị trí disk image

Docker Desktop thường lưu image/layer, writable container filesystem, named volume và build cache vào một **disk image** của Linux VM.

Hai con số khác nhau:

1. **Maximum disk image size / Disk usage limit:** trần dung lượng mà vùng lưu trữ VM được phép phát triển.
2. **Actual host disk usage:** không gian vật lý disk image đang chiếm trên ổ của macOS/Windows, có thể khác dung lượng tối đa được cấu hình.

Tăng maximum disk image size **không thêm dung lượng vật lý** cho SSD và không làm `docker system df` tự giảm. Giảm trần đĩa xuống dưới nhu cầu lưu trữ thực có thể gây lỗi hoặc yêu cầu xử lý đặc biệt.

Nếu cần chuyển nơi lưu image sang ổ khác, hãy dùng **Settings → Resources → Advanced → Disk image location** theo khả năng giao diện. **Không kéo, đổi tên hoặc xóa trực tiếp disk image VM bằng Finder/File Explorer**: Docker Desktop có thể mất liên kết với dữ liệu hoặc không khởi động được.

## 4. Windows WSL 2 backend: chỉnh WSL, không tìm thanh trượt Docker VM

Đây là trường hợp dễ nhầm nhất. Với Docker Desktop **sử dụng WSL 2 backend**, CPU, memory và swap của utility VM được quản lý bằng **WSL Settings** hoặc cấu hình `%UserProfile%\.wslconfig`. Một hướng dẫn chỉ nói “vào Docker Desktop, kéo thanh RAM” có thể **không phù hợp với backend WSL 2**.

### 4.1. Xác nhận môi trường trước

Mở **PowerShell trên Windows**:

~~~powershell
wsl --status
wsl --list --verbose
wsl --version
docker context show
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
~~~

Các lệnh WSL cho biết bản WSL, những distro cài đặt và WSL 1/2. `wsl --version` có thể không có trên bản WSL cũ; không phải mọi máy đều in cùng định dạng.

Còn phải kiểm tra **Docker Desktop → Settings → General / Virtual Machine Manager** (tên mục tùy phiên bản) để xác minh Docker thực sự dùng WSL 2 thay vì Hyper-V hoặc Docker VMM. Chỉ thấy WSL 2 được cài trên Windows **không chứng minh Docker Desktop đang dùng WSL backend**.

### 4.2. Vị trí và phạm vi của `.wslconfig`

Đường dẫn:

~~~text
%UserProfile%\.wslconfig
~~~

Ví dụ Windows profile:

~~~text
C:\Users\your-user\.wslconfig
~~~

Trong PowerShell:

~~~powershell
$configPath = Join-Path $env:USERPROFILE '.wslconfig'
Write-Output $configPath
Test-Path -LiteralPath $configPath
if (Test-Path -LiteralPath $configPath) {
    Get-Content -LiteralPath $configPath
}
~~~

`.wslconfig` **không tồn tại theo mặc định** trên mọi máy. Nếu file có, **đọc và sao lưu nội dung trước khi chỉnh**, vì có thể đã chứa nhiều mục ngoài memory/CPU/swap. Không nhầm với `/etc/wsl.conf` trong một distro Linux: `wsl.conf` cấu hình **riêng distro**, còn `.wslconfig` cấu hình **utility VM dùng chung cho WSL 2**.

### 4.3. Ví dụ nội dung `.wslconfig`

~~~ini
# Windows: %UserProfile%\.wslconfig
# MINH HỌA cho máy có đủ tài nguyên, không phải preset chung.
[wsl2]
memory=6GB
processors=4
swap=2GB
~~~

Ý nghĩa:

- `memory=6GB`: giới hạn memory cho WSL 2 VM theo cơ chế WSL.
- `processors=4`: số processor logic mà WSL 2 VM được phép dùng.
- `swap=2GB`: dung lượng swap file của VM WSL.
- Các giá trị là **ví dụ** để đối chiếu, phải chọn theo CPU/RAM host, WSL workload và Docker Engine thực tế.

Nếu file đã tồn tại, **chèn/chỉnh các khóa trong phần `[wsl2]` sẵn có**, tránh ghi đè toàn bộ hoặc lặp nhiều phần mâu thuẫn. Dùng đúng định dạng INI, tên file không bị biến thành `.wslconfig.txt`. Máy do doanh nghiệp quản lý có thể dùng WSL Settings hoặc policy riêng; tuân thủ quy định đó trước.

Microsoft cung cấp giao diện **WSL Settings** ở các phiên bản tương ứng và khuyến khích chỉnh ở đó khi có. Bạn có thể chọn GUI hoặc file, nhưng cần hiểu cùng một phạm vi cấu hình WSL 2 VM.

### 4.4. Áp dụng thay đổi WSL: tác động lớn hơn một container

Sau khi chỉnh cấu hình, WSL cần **dừng hoàn toàn và khởi động lại utility VM** để nhận giới hạn mới. Lệnh phổ biến trong PowerShell:

~~~powershell
wsl --shutdown
~~~

**Đây không phải lệnh kiểm tra vô hại.** Nó dừng **toàn bộ các WSL distro đang chạy và utility VM**, có thể gián đoạn Docker Desktop WSL backend, database và tiến trình chưa lưu dữ liệu. Chỉ chạy khi đã:

1. Lưu mã nguồn và công việc trong tất cả WSL distro.
2. Dừng dịch vụ/container cần graceful shutdown và bảo vệ dữ liệu, ví dụ database đang ghi.
3. Thống nhất thời điểm nếu máy đang được người khác/quy trình tự động sử dụng.
4. Lưu lại cấu hình WSL trước thay đổi để có thể rollback.

Sau đó khởi động lại Docker Desktop/WSL distro, kiểm tra:

~~~powershell
wsl --list --running
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker ps -a
~~~

`wsl --list --running` chỉ hiện những distro đang chạy **ở thời điểm gọi**, không phải công cụ đánh giá tự động rằng cấu hình đúng. Hãy so sánh số liệu Engine trước/sau và kiểm tra workload cụ thể.

**Không chỉnh `.wslconfig` để tác động một container đơn lẻ.** Nếu chỉ API cần ít RAM, dùng `--memory` hoặc Compose `mem_limit`; nếu cả Docker/WSL thiếu CPU/RAM, mới xem xét cấu hình VM.

### 4.5. Vì sao đóng Docker Desktop không giải phóng hết RAM WSL?

WSL 2 và Linux kernel dùng bộ nhớ cho process **và page cache**. Sau khi ứng dụng ngừng chạy, bộ nhớ có thể còn nằm trong cache hoặc VM chưa trả ngay về Windows; điều đó không nhất thiết là Docker “memory leak”.

Một số phiên bản WSL hỗ trợ cơ chế **auto memory reclaim** hoặc chính sách thu hồi cache. Khả năng và tên tùy chọn phụ thuộc phiên bản WSL; không thêm cấu hình thử nghiệm vào máy production chỉ vì thấy tiến trình `VmmemWSL` dùng nhiều RAM.

Khi chẩn đoán, so sánh task/process bên trong WSL, Docker container usage và memory pressure trên Windows. Cần phân biệt **RAM hiện đang được kernel tái sử dụng trong VM** với **RAM thực sự không thể thu hồi do workload**.

### 4.6. Nếu dùng Hyper-V hoặc Docker VMM thì sao?

Nếu Docker Desktop đang sử dụng backend **Hyper-V hoặc Docker VMM riêng**, thay đổi `.wslconfig` chỉ dành cho WSL 2, **không phải cách đặt giới hạn VM Docker riêng ấy**. Trong các backend VM độc lập, thường dùng `Settings → Resources → Advanced` của Docker Desktop.

Một số bản Docker Desktop mới còn cho **đổi Virtual Machine Manager**. Việc chuyển giữa WSL 2, Hyper-V hoặc Docker VMM có thể sử dụng **disk image/image store khác nhau**: image, container và volume của backend cũ **không tự xuất hiện trong backend mới**. Không dùng việc đổi backend như một cách “sửa lỗi RAM” nếu chưa sao lưu dữ liệu, nắm giới hạn tính năng và có kế hoạch quay lại.

## 5. Chọn CPU/RAM/swap/disk theo nhu cầu thực, không theo cảm tính

### 5.1. Lập ngân sách tài nguyên

Trước khi điều chỉnh, lập bảng nhu cầu:

| Thành phần | Nguồn tiêu thụ | Cách đo/gợi ý |
|---|---|---|
| Host Windows/macOS | OS, browser, IDE, trình họp, antivirus | Task Manager / Activity Monitor |
| Linux VM/WSL | Linux kernel, filesystem cache, Docker daemon, BuildKit | `docker info`, công cụ VM/WSL và host |
| API Java | Heap, metaspace, thread stack, native memory, request buffer | JVM metrics, `docker stats` |
| PostgreSQL | Buffer/cache, worker, WAL, I/O | DB metrics, volume/disk usage |
| Redis | Dataset, allocator overhead, replication buffers | Redis metrics, `docker stats` |
| Build Maven/Gradle/Node | Compiler, package cache, parallel workers, linking | Đo peak khi build, BuildKit logs |
| Disk image Docker | Base image, layers, build cache, volumes, container logs | `docker system df -v`, Docker Desktop disk UI |

**Không cộng các memory limit rồi kết luận đó là lượng RAM đã cấp phát.** Các limit chỉ là trần theo cgroup. Nhưng tổng nhu cầu đỉnh của các process có thể gây host/VM pressure; cần đo peak và giữ headroom.

### 5.2. Một tình huống tham khảo: laptop 16 GB RAM

Giả sử người học dùng laptop 16 GB, IDE chiếm vài GB, browser thường mở nhiều tab, chạy một database và API bằng Docker. Có thể **thử** đặt memory VM ở mức trung bình, chẳng hạn khoảng 6 GB, rồi đo hiệu năng và memory pressure của host.

Đây **không phải khuyến nghị cố định 6 GB**. Nếu build Java lớn, 6 GB có thể thiếu; nếu chỉ chạy một server nhỏ, nó có thể thừa. Trên WSL 2, hạn mức mới còn chia sẻ cho các distro WSL khác. Trên backend VM riêng, WSL và Docker VM có thể tiêu thụ RAM song song.

Một cách chọn đúng là:

1. Đo hiện tại khi workload nghỉ và khi hoạt động cao.
2. Xác định CPU throttling/container OOM/VM memory pressure hoặc disk full thực sự.
3. Tăng **một thông số** mỗi lần, chừa RAM cho host.
4. Build/chạy lại cùng workload; so sánh peak và thời gian hoàn thành.
5. Giữ thay đổi nếu thực sự cải thiện, nếu không thì rollback.

### 5.3. Khi nào tăng CPU, khi nào tăng RAM?

| Triệu chứng | Nên kiểm tra trước | Có thể điều chỉnh |
|---|---|---|
| Build Java/Go chậm, các core VM bận liên tục | CPU VM, CPU quota của builder/container, nhiệt/host pressure | CPU VM hoặc parallelism build |
| OOM trong một container nhưng Engine còn memory | `mem_limit`/cgroup memory events, application heap | Memory limit container hoặc app memory |
| Nhiều container đồng loạt OOM, VM thiếu RAM | `docker stats`, RAM VM, host RAM, swap | Memory VM nếu host còn headroom, hoặc giảm workload |
| Host laptop chậm sau khi tăng Docker RAM | Host memory pressure, WSL/VM memory usage | Giảm RAM VM, điều chỉnh workload/cache |
| Container làm host CPU cao nhưng không bị quota | Workload, concurrency, CPUShares/quota | Giới hạn CPU container hoặc giảm tải |
| “No space left on device” khi build/pull | Disk image max, host free disk, build cache/volume/log | Dọn đúng dữ liệu hoặc tăng disk limit/chuyển ổ theo GUI |
| Ứng dụng I/O chậm khi bind mount source | File sharing backend, vị trí source, antivirus, filesystem | Xem file sharing/performance, không chỉ tăng RAM |
| Swap cao và latency tăng | RAM VM, memory usage, page cache, áp lực host | Giảm demand, điều chỉnh RAM; swap chỉ là hỗ trợ |

## 6. Kiểm tra cấu hình và sử dụng trước khi thay đổi

Các lệnh dưới đây chỉ quan sát Docker Engine theo **context hiện tại**:

~~~bash
docker context show
docker info --format 'engine={{.Name}} cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
docker stats --no-stream
docker system df -v
~~~

**Phân biệt số liệu:**

- `.NCPU` và `.MemTotal` trong `docker info`: năng lực CPU/memory mà **Docker Engine** nhìn thấy.
- `docker stats`: **usage/limit của container**. CPU% có cách quy đổi theo nhiều core; không tự bằng %CPU toàn host.
- `docker system df -v`: mức sử dụng object/layer/cache/volume do Docker quản lý; không phải toàn bộ disk space của Windows/macOS.
- Task Manager/Activity Monitor: áp lực tài nguyên của **host**, bao gồm nhiều process ngoài Docker.

Nếu Docker Desktop dùng remote context, `docker info` không thể xác nhận VM local đang được chỉnh. Trước khi đo/đổi, chọn đúng context và không tự chuyển ngữ cảnh của dự án người khác.

### 6.1. Kiểm tra thông số từng container

~~~bash
docker inspect CONTAINER_NAME \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
~~~

Thay `CONTAINER_NAME` bằng tên container có thật. `Memory` thường tính bằng **byte**; `NanoCpus` có thang quy đổi 1 CPU = 1.000.000.000 NanoCpus khi cấu hình theo `--cpus`. Các trường này ghi **cấu hình container** chứ không phải giới hạn VM.

Ví dụ VM được 4 vCPU, nhưng container inspect có `NanoCpus=500000000` thì container đang có CPU quota tương đương 0,5 CPU. Tăng VM lên 8 vCPU không làm giá trị `NanoCpus` của container đổi thành 8 CPU.

### 6.2. Lệnh trong container có thể làm bạn hiểu sai

~~~bash
docker run --rm alpine:3.21 sh -c '
  echo "CPU-related information:"
  grep -c "^processor" /proc/cpuinfo
  echo "Linux memory view:"
  grep MemTotal /proc/meminfo
'
~~~

Đây là phép quan sát **kernel của Linux VM/WSL** theo procfs. Đừng lấy `/proc/meminfo` để kết luận container không bị memory limit, vì procfs có thể phản ánh VM/host. Nếu ứng dụng nằm dưới cgroup memory limit, cần xem chính cgroup tương ứng hoặc `docker stats`/`docker inspect`.

## 7. Lab A — Đo Docker Engine trước và sau thay đổi VM

Lab này là cách **quan sát có kiểm soát**, không cố tình chạy stress hoặc xóa dữ liệu. Có thể thực hiện trên macOS/Windows/Linux Docker Desktop có quyền chỉnh cấu hình.

### 7.1. Bước 1: xác định phạm vi đang dùng

Ghi vào ghi chú cá nhân:

~~~text
Operating system:        (macOS / Windows / Linux)
Docker Desktop version:  (xem About)
Docker backend/VMM:      (WSL 2 / Hyper-V / Docker VMM / backend khác)
Docker context:          (docker context show)
CPU/memory VM hiện tại:  (Settings hoặc WSL)
Disk image max/usage:    (Settings)
Host RAM/CPU:            (Task Manager / Activity Monitor)
~~~

Không cần tạo tệp mới trong module học. Đây chỉ là danh sách thông tin người học có thể ghi lại khi tự thực hành.

Chạy:

~~~bash
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker stats --no-stream
docker system df
~~~

Lưu output để đối chiếu sau. Nếu máy chưa có container, `docker stats` có thể không in dòng container nào; đó là trạng thái bình thường.

### 7.2. Bước 2: chọn thay đổi nhỏ và an toàn

- **macOS/Hyper-V/Docker VMM:** vào Settings → Resources → Advanced, chỉ tăng **một bước nhỏ** của CPU hoặc memory trong giới hạn host.
- **Windows WSL 2:** chọn sửa qua WSL Settings hoặc `.wslconfig` theo quy trình mục 4; nhớ phạm vi ảnh hưởng **toàn bộ WSL 2**.
- Không thay đổi VMM/backend, vị trí disk image hoặc swap chỉ để hoàn thành bước lab này.
- Nếu máy không cho phép chỉnh setting, **chỉ hoàn thành bước quan sát**; đừng tìm cách vượt policy.

### 7.3. Bước 3: áp dụng khi workload đã dừng an toàn

Trước khi Apply/restart hoặc `wsl --shutdown`:

1. Dừng tác vụ biên dịch đang chạy.
2. Kiểm tra DB/volume của container và thực hiện graceful shutdown nếu cần.
3. Lưu công việc trong distro WSL khác.
4. Có bản ghi giá trị cũ để rollback.

Sau khi Docker Engine sẵn sàng trở lại:

~~~bash
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker ps -a
docker stats --no-stream
~~~

Khi đã xác nhận Engine đang dùng tài nguyên mới, mới chạy lại workload thật để đo hiệu quả.

### 7.4. Bước 4: so sánh kết quả

| Quan sát | Trước | Sau | Diễn giải |
|---|---|---|---|
| `docker info .NCPU` | Ghi số thực | Ghi số thực | Engine có nhìn thấy thay đổi CPU không? |
| `docker info .MemTotal` | Ghi byte | Ghi byte | VM/WSL limit có thực sự được áp dụng? |
| Memory usage container | Ghi peak | Ghi peak | Ứng dụng có thực sự dùng thêm memory không? |
| CPU throttling/latency | Ghi metrics | Ghi metrics | Hiệu năng cải thiện hay vẫn bị quota container? |
| Host memory pressure | Ghi mức thực | Ghi mức thực | Tăng Docker RAM có làm host chậm hơn không? |
| Build time | Cùng bài build | Cùng bài build | Kết quả có bị ảnh hưởng bởi cache hay tải mạng không? |

Không so sánh một lần build cache rỗng với lần build cache hit rồi kết luận tăng RAM làm build nhanh gấp nhiều lần. Khi benchmark, nên cố gắng giữ đầu vào, cache, network và mức tải ngoài tương đương.

## 8. Lab B — Windows WSL 2 và file .wslconfig

Lab này là **quy trình có tác động tới hệ thống** nên chia thành hai pha: quan sát an toàn và thao tác đổi cấu hình có điều kiện. Chỉ áp dụng khi Docker Desktop thực sự dùng WSL 2 backend.

### 8.1. Quan sát an toàn

Trong PowerShell:

~~~powershell
wsl --list --verbose
wsl --status
$cfg = Join-Path $env:USERPROFILE '.wslconfig'
Write-Output "WSL global config path: $cfg"
Test-Path -LiteralPath $cfg
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
~~~

Nếu có file, xem nội dung:

~~~powershell
if (Test-Path -LiteralPath $cfg) {
    Get-Content -LiteralPath $cfg
}
~~~

Không đăng nội dung `.wslconfig` lên kênh công khai khi nó chứa đường dẫn hoặc chính sách quản trị cần bảo vệ.

### 8.2. Thay đổi có điều kiện

Giả sử máy có đủ headroom và được phép điều chỉnh:

1. Sao lưu file `%UserProfile%\.wslconfig` nếu đã có; nếu chưa có, ghi lại rằng cấu hình đang dùng mặc định.
2. Trong **WSL Settings** hoặc file `.wslconfig`, đặt ví dụ `memory=6GB` và `processors=4` trong `[wsl2]`. Không chép đè khóa có sẵn của đội vận hành.
3. Lưu thay đổi; xác minh file đúng tên, syntax và không bị extension `.txt`.
4. Dừng container/distro một cách an toàn; chỉ sau đó cân nhắc `wsl --shutdown` theo mục 4.4.
5. Khởi động lại Docker Desktop và ghi lại `docker info`.
6. Nếu không cải thiện hoặc phát sinh lỗi, khôi phục cấu hình cũ, restart WSL trong khung bảo trì và kiểm tra lại.

**Kết quả kỳ vọng:** Engine dùng WSL backend nhìn thấy CPU/RAM theo mức utility VM mới cho phép. Nếu `docker info` không thay đổi, hãy kiểm tra backend thực, vị trí `.wslconfig`, phạm vi policy và việc WSL đã restart hoàn toàn hay chưa. Không lập tức chỉnh Linux kernel hay xóa data store Docker.

## 9. Lab C — Chứng minh VM nhiều tài nguyên không bỏ qua limit của container

Giả sử Docker Engine nhìn thấy nhiều hơn 1 CPU và nhiều hơn 256 MiB RAM. Ta chạy một container Alpine chỉ ngủ, đặt giới hạn nhỏ:

~~~bash
docker run -d \
  --name desktop-limit-lab \
  --cpus=0.50 \
  --memory=128m \
  --pids-limit=64 \
  alpine:3.21 sleep 120
~~~

Quan sát:

~~~bash
docker info --format 'engine_cpus={{.NCPU}} engine_memory_bytes={{.MemTotal}}'
docker inspect desktop-limit-lab \
  --format 'container_memory_bytes={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
docker stats --no-stream desktop-limit-lab
~~~

Từ kết quả có thể rút ra:

- Engine có CPU/RAM tổng thể lớn hơn một container.
- Container chỉ `sleep` nên tiêu thụ thực thấp; **limit không phải reservation**.
- Các thông số `HostConfig` do Docker lưu vẫn là 0,5 CPU và 128 MiB, dù bạn đã tăng tài nguyên VM.
- Nếu Engine thật sự nhỏ hơn yêu cầu hoặc cgroup không hỗ trợ tính năng, container có thể lỗi hoặc cấu hình giới hạn không được áp dụng như kỳ vọng; cần đọc thông báo/warning.

Dọn riêng container lab:

~~~bash
docker rm -f desktop-limit-lab
~~~

Chỉ xóa nếu container `desktop-limit-lab` là đối tượng của bài thực hành. Lab không tạo named volume và không sử dụng stress CPU/OOM.

### 9.1. Cgroup v2 là một bằng chứng bổ sung

Nếu Linux Engine dùng cgroup v2 và controller được mount trong container, có thể quan sát:

~~~bash
docker run --rm --cpus=0.50 --memory=128m alpine:3.21 sh -c '
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    printf "cpu.max="; cat /sys/fs/cgroup/cpu.max
    printf "memory.max="; cat /sys/fs/cgroup/memory.max
  else
    echo "cgroup v1 or unavailable v2 interface"
  fi
'
~~~

Với v2, `cpu.max` thường tương ứng quota/period của 0,5 CPU, `memory.max` biểu diễn byte của 128 MiB. Các file có thể có vị trí/khả năng truy cập khác theo cgroup v1, rootless, namespace hoặc backend; không cần chạy privileged container để mở file chỉ nhằm mục đích lab.

## 10. Docker Compose: VM limit khác resource limits của service

Ví dụ một Compose service dùng Python HTTP server:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
    ports:
      - "127.0.0.1:18080:8080"
    cpus: 0.50
    mem_limit: 256m
    pids_limit: 64
    restart: unless-stopped
~~~

Trong ví dụ:

- **`cpus: 0.50`** là CPU quota của **container service**, không phải giá trị CPU VM Docker Desktop.
- **`mem_limit: 256m`** là memory cgroup limit của container, không tự tăng RAM của VM.
- **`pids_limit: 64`** là giới hạn task, không thay đổi số thread tối đa của toàn host.
- **`ports`** publish trên loopback host, không mở ra Internet khi backend tuân thủ binding như mô tả.
- **`restart`** không sửa vấn đề OOM hay VM thiếu RAM; một lỗi cấu hình có thể dẫn đến restart loop.

Chạy trong thư mục bài lab riêng:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 20 web
docker stats --no-stream
~~~

Nếu muốn xem cấu hình container:

~~~bash
docker compose ps -q web
docker inspect YOUR_CONTAINER_ID \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}'
~~~

Thay `YOUR_CONTAINER_ID` bằng ID thực. Khi kết thúc:

~~~bash
docker compose down
~~~

Không thêm `--volumes` chỉ để dọn bài lab nếu sau này dự án có named volumes cần giữ.

### 10.1. Khi bạn thay VM memory, Compose có tự đổi `mem_limit` không?

Không. Những giá trị service-level đã khai báo vẫn giữ nguyên theo cấu hình Compose. Bạn có thể tăng VM từ 4 lên 8 GB nhưng một container đang có `mem_limit: 256m` vẫn bị giới hạn ở khoảng đó khi kernel thực thi.

Ngược lại, tăng `mem_limit` trong Compose lên 8 GB khi VM chỉ được khoảng 4 GB **không tạo thêm RAM vật lý**. Có thể gặp OOM ở tầng VM/host khi nhiều workload tranh bộ nhớ.

### 10.2. `deploy.resources` và reservation

Compose và các orchestrator còn có các trường `deploy.resources.limits`/`reservations`. Ngữ nghĩa áp dụng phụ thuộc chế độ triển khai và phiên bản; **reservation không đồng nghĩa cấp phát sẵn RAM vật lý**. Trên môi trường một host, cần xác minh giá trị cuối trong `docker inspect`/cgroup thay vì suy từ YAML.

Không sử dụng đồng thời nhiều cơ chế limit mâu thuẫn nhau mà không hiểu thứ tự ưu tiên trong công cụ triển khai.

## 11. RAM VM đầy, RAM container đầy và host RAM đầy: chẩn đoán khác nhau

### 11.1. Triệu chứng và nguyên nhân gợi ý

| Triệu chứng | Khả năng thường gặp | Cần kiểm tra gì trước? |
|---|---|---|
| Một container chết, `OOMKilled=true` | Memory cgroup quá thấp, ứng dụng tăng usage bất thường | `docker inspect`, `docker stats`, memory events và logs |
| Nhiều container cùng bị ảnh hưởng | Linux VM/WSL thiếu RAM, disk/swap pressure hoặc hệ thống chung | Engine memory, host pressure, VM swap, workload peak |
| Docker Engine báo memory thấp bất ngờ | VM cap đang thấp, backend khác dự kiến hoặc WSL config không áp dụng | `docker info`, Docker Desktop VMM, `.wslconfig` |
| Windows `VmmemWSL` dùng RAM cao | WSL process/cache đang dùng hoặc chưa thu hồi memory | WSL distro/process, Docker stats, cache/host pressure |
| macOS chậm sau khi tăng VM RAM | Host memory pressure/swap tăng | Activity Monitor, RAM VM, browser/IDE và workload |
| CPU của host còn rảnh nhưng API chậm | CPU quota container hoặc I/O bottleneck | `docker stats`, cgroup CPU throttling, latency, storage |
| Docker build `no space left on device` | Disk image VM đạt trần hoặc host hết dung lượng; build cache lớn | Docker Desktop disk settings, `docker system df -v` |
| Không thấy image sau khi đổi VMM | Backend khác dùng image store khác | VMM hiện tại, disk image của backend trước, backup |
| File bind mount chậm | File sharing host↔VM, antivirus hoặc filesystem | Loại mount, vị trí source, backend và build context |
| WSL đã sửa config nhưng CPU/RAM vẫn cũ | File sai vị trí/syntax, WSL chưa dừng hẳn hoặc Docker dùng VMM khác | WSL settings/config, backend, restart, `docker info` |
| Swap nhiều dù còn trống RAM theo tool khác | Cách kế toán cache/swap khác nhau, áp lực cục bộ | VM metrics, application usage, host memory pressure |
| Một workload ngừng chạy nhưng host RAM chưa giảm ngay | Linux page cache, memory reclaim/VM behavior | WSL/VMM policy, áp lực host, thời gian quan sát |

### 11.2. Kiểm tra OOM đúng cách

~~~bash
docker inspect CONTAINER_NAME \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} status={{.State.Status}}'
docker logs --tail 50 CONTAINER_NAME
~~~

**Exit code 137 không tự chứng minh OOM**, vì cũng có thể do `SIGKILL` từ nguyên nhân khác. Ngược lại, `OOMKilled=true` là bằng chứng Docker ghi nhận OOM kill ở container nhưng vẫn nên đối chiếu với thời gian, kernel events và workload.

Với Java, Python hoặc Node, còn phải đo heap/native memory, thread stacks và cached data của ứng dụng. Tăng VM memory không chữa được memory leak hoặc cấu hình heap vượt cgroup hard limit.

### 11.3. Vì sao disk image lớn dù đã xóa image trong Docker?

Một số lý do:

- Named volumes/database/log vẫn giữ dữ liệu.
- BuildKit cache và intermediate layers vẫn chiếm chỗ.
- Không gian bên trong Linux filesystem được giải phóng nhưng **file disk image trên host chưa thu nhỏ tương ứng ngay**.
- Registry image hoặc build context tải nhiều dữ liệu không cần thiết.
- Disk image khác của backend VMM trước còn nằm trên host.

Lệnh quan sát:

~~~bash
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` phụ thuộc phiên bản/driver Buildx; nếu không được hỗ trợ, không xem đó là lỗi về memory VM.

**Cẩn trọng khi dọn:** `docker system prune -a --volumes` có thể xóa tài nguyên và dữ liệu không còn được container tham chiếu. Không dùng để “khắc phục nhanh” thiếu disk trên máy dùng chung. Hãy kiểm kê và backup volume quan trọng; dọn đúng artifact/cache được phép xóa.

### 11.4. Có nên chuyển disk image sang ổ khác không?

Khi host SSD gần đầy, có thể chuyển dữ liệu Docker qua cơ chế **Disk image location** của Docker Desktop theo backend hỗ trợ. Trước khi chuyển:

1. Đánh giá dung lượng đích đủ cho image/volume/cache và tăng trưởng tương lai.
2. Backup theo quy trình của Docker Desktop, đặc biệt với named volumes chứa dữ liệu.
3. Dừng tác vụ ghi vào image/container/volume; dùng UI được hỗ trợ.
4. Xác nhận backend VMM đang hoạt động và đường dẫn mới là đúng.
5. Sau khi chuyển, kiểm tra `docker ps -a`, `docker image ls`, `docker volume ls` và dữ liệu ứng dụng.

**Không tự cắt-dán file VM disk bằng công cụ quản lý file** trong khi Docker Desktop chạy, và không chọn tùy tiện tùy chọn **replace existing disk image** nếu chưa hiểu tác động dữ liệu.

## 12. BuildKit, Java và workload thực tế: chọn tài nguyên đúng lớp

### 12.1. Docker build cũng chia tài nguyên VM

Khi chạy `docker buildx build`, BuildKit/compiler/Maven/Gradle/npm có thể tiêu thụ CPU, RAM, disk và network đáng kể trong môi trường builder. Tùy Buildx driver, builder có thể là process của Engine hoặc một container/VM riêng.

Tăng CPU/RAM của **Docker Desktop VM** có thể giúp khi builder đang thật sự bị thiếu tài nguyên cấp VM. Tuy nhiên:

- Build cache hit có thể làm build nhanh hơn mà không cần thay VM.
- Một bước Java build có thể có giới hạn heap hoặc thread riêng.
- Docker build có thể bottleneck bởi tải dependency/network hoặc bind mount I/O.
- Nếu dùng **remote Buildx builder**, tăng VM Docker Desktop local không làm remote builder mạnh hơn.
- Multi-stage build giúp runtime image gọn, nhưng có thể vẫn cần builder nhiều RAM để compile/test.

Không lấy `docker run --memory=2g` áp dụng cho container runtime rồi mặc định BuildKit builder sẽ được cấp đúng 2 GB đó.

### 12.2. Java: heap khác memory VM và cgroup

Giả sử Java API chạy bằng Compose `mem_limit: 1g`, JVM có `-Xmx768m`, Docker Desktop VM có 6 GB RAM. Ba con số không cùng phạm vi:

- **6 GB VM memory cap:** tài nguyên cho Linux VM và mọi workload dùng môi trường đó.
- **1 GB container memory cap:** ngưỡng memory controller cho nhóm process của API.
- **768 MiB JVM max heap:** chỉ phần heap Java, chưa gồm metaspace, thread stack, native memory, page cache và các process phụ.

Tăng VM lên 10 GB không tự tăng `-Xmx` và không bỏ `mem_limit: 1g`. Nếu API OOM do native memory, phải xem toàn bộ memory usage và cấu hình JVM, không chỉ nâng heap.

### 12.3. PostgreSQL và Redis: chú ý dữ liệu bền vững

Khi thay tài nguyên VM hoặc đổi backend, database cần graceful shutdown và dữ liệu bền vững trong volume. Dừng Docker Desktop/WSL đột ngột khi DB đang ghi có thể gây recovery dài hoặc rủi ro mất dữ liệu tùy engine, storage và trạng thái transaction.

Named volume giúp dữ liệu tồn tại khi container được recreate trong cùng environment, **không tự trở thành backup và không tự chuyển giữa các VMM khác nhau**. Trước khi chuyển backend, reset hay reinstall Docker Desktop, phải có phương án backup/restore và kiểm tra tính nhất quán.

## 13. Quy trình thay đổi tài nguyên VM có kiểm soát

### 13.1. Checklist trước thay đổi

- [ ] Xác định đang dùng **Docker Desktop local** chứ không phải remote Docker context.
- [ ] Xác định hệ điều hành, Docker Desktop version và **WSL 2/Hyper-V/Docker VMM**.
- [ ] Ghi giá trị CPU/RAM/swap/disk hiện tại.
- [ ] Đo **CPU/RAM host**, **Docker Engine capacity**, **container usage**, build cache và disk free.
- [ ] Đánh giá nhu cầu workload đang chạy và số lượng WSL distro.
- [ ] Kiểm tra dữ liệu quan trọng trong volume và kế hoạch backup.
- [ ] Chọn **một** thông số cần thay và mục tiêu đo được.
- [ ] Xác định thời điểm Apply/restart hoặc WSL shutdown an toàn.
- [ ] Chuẩn bị cấu hình cũ để rollback.

### 13.2. Các bước thực thi

1. **Quan sát:** ghi baseline bằng `docker info`, `docker stats`, host monitor và workload metrics.
2. **Chọn lớp cần sửa:** VM cap, container cgroup, app runtime hay disk storage; không chỉnh mọi thứ cùng lúc.
3. **Áp dụng theo backend:** Docker Desktop Resources → Advanced hoặc WSL Settings/`.wslconfig`.
4. **Restart đúng phạm vi:** tránh `wsl --shutdown` khi có distro/workload khác chưa lưu; dùng bảo trì có kiểm soát.
5. **Xác minh:** `docker info` thể hiện Engine capacity mong muốn; `docker inspect` cho thấy giới hạn container không bị đổi ngoài ý muốn.
6. **Kiểm thử workload:** chạy lại cùng tác vụ, theo dõi latency, build time, OOM/throttling và host memory pressure.
7. **Đánh giá rollback:** nếu host chậm hơn hoặc service lỗi, khôi phục giới hạn cũ theo đúng backend.
8. **Ghi tài liệu vận hành:** version Docker/WSL, backend, trước/sau, lý do và kết quả.

### 13.3. Đừng vượt ranh giới giữa “đổi cấu hình” và “reset dữ liệu”

Các nút/hành động có tính phá dữ liệu như **factory reset**, xóa VM disk, remove volumes, prune không phải thao tác cần thiết để **tăng CPU/RAM của VM**. Chỉ dùng khi đã chấp nhận phạm vi xóa, có backup và quy trình khôi phục rõ ràng.

**Thay đổi VMM** cũng là thay đổi môi trường lưu trữ; không thể mặc định image/containers/volumes được di chuyển và nhìn thấy ngay ở backend mới.

## 14. Những lỗi phổ biến và cách chẩn đoán

| Vấn đề | Nguyên nhân có khả năng | Cách xử lý có kiểm chứng |
|---|---|---|
| Không thấy CPU/RAM sliders trong Docker Desktop Windows | Đang dùng WSL 2 backend | Dùng WSL Settings hoặc `.wslconfig`, đừng sửa Hyper-V settings |
| Chỉnh `.wslconfig` không ảnh hưởng Docker Engine | Docker dùng Hyper-V/Docker VMM, file sai vị trí hoặc WSL chưa restart | Xác nhận VMM, path `%UserProfile%`, WSL restart và `docker info` |
| Chỉnh Resources nhưng `docker info` không đổi | Chưa Apply & restart, nhầm context hoặc setting bị policy quản lý | Kiểm tra restart, local context, managed settings |
| Tăng VM RAM nhưng container vẫn OOM | `mem_limit`/heap/ứng dụng là nút thắt | `docker inspect`, logs, memory events, đo heap/native |
| Tăng vCPU VM nhưng CPU throttling không giảm | Container có `--cpus` quota riêng hoặc builder throttle | Cgroup quota/cpu.stat, Docker inspect, builder driver |
| Host máy chậm rõ sau khi tăng memory Docker | Host OS/browser/IDE thiếu RAM, swap tăng | Giảm VM cap, đo memory pressure, tối ưu workload |
| Docker Desktop không khởi động sau chỉnh WSL config | Syntax sai hoặc cấu hình vượt khả năng host/policy | Khôi phục backup, kiểm tra định dạng `[wsl2]`, log |
| WSL dùng nhiều RAM dù container ít | WSL distro khác/page cache hoặc memory reclaim policy | Đo các distro, VM/cache/host pressure, không vội reset |
| `docker stats` tổng thấp nhưng máy vẫn thiếu RAM | Linux kernel/cache, builder, VM overhead hoặc app ngoài Docker | Host monitor, WSL/VM memory, builder usage |
| Disk image chạm limit | Image/layer/cache/volume/log hoặc max disk thấp | `docker system df -v`, UI disk, dọn đúng artifact được phép |
| Disk image file không nhỏ ngay sau cleanup | Sparse disk/VM reclaim chưa hoàn tất | Theo tài liệu backend, không tự sửa VHDX/qcow2 khi Docker đang chạy |
| Đổi VMM rồi thấy mất image/volume | Backend dùng image store/disk riêng | Chuyển lại backend cũ nếu phù hợp; backup/restore theo quy trình |
| `wsl --shutdown` làm ngắt DB/distro khác | Lệnh dừng toàn bộ WSL 2 utility VM | Lập kế hoạch graceful stop, backup, bảo trì |
| BuildKit vẫn thiếu tài nguyên sau khi tăng limit service | Buildx builder có phạm vi khác với runtime container | Kiểm tra driver/host builder và metrics tại nơi build |
| Mac memory pressure cao | VM Docker + host apps cùng tranh RAM | Điều chỉnh VM memory, đóng workload không cần, theo dõi host |
| Python/Java container báo OOM với free memory lớn | Procfs báo host/VM, cgroup cap thấp | Xem cgroup `memory.max`/inspect thay vì `free` |

### 14.1. Trình tự điều tra ngắn

1. **Docker đang chạy ở đâu?** `docker context show`.
2. **Backend/VMM nào?** Docker Desktop Settings/WSL.
3. **Engine được báo có bao nhiêu CPU/RAM?** `docker info`.
4. **Container có cap nào?** `docker inspect`/Compose.
5. **Usage nào chạm ngưỡng?** Docker stats, cgroup events, host monitor.
6. **Disk image max hay host disk thực bị đầy?** Docker Desktop disk UI, `docker system df`, host free space.
7. **Thay đổi có được áp dụng sau restart đúng lớp chưa?** Docker Desktop Apply hoặc WSL restart.
8. **Tác động lên dữ liệu khác ra sao?** DB volumes, WSL distro khác, backend image store, backup.

Đừng coi `docker info .MemTotal` bằng RAM vật lý laptop là “chuẩn” cho mọi hệ thống. Trên Docker Desktop, đó là góc nhìn của Linux Engine đang chạy trong một VM/WSL và có thể được giới hạn.

## 15. Bài tập tổng hợp và câu hỏi tự đánh giá

**Tình huống:** laptop Windows có 16 GB RAM và 8 CPU logic, Docker Desktop đang chạy WSL 2 backend, đồng thời người học mở Ubuntu trong WSL. Docker Engine báo 4 CPU và khoảng 6 GB RAM. Một API Java có `mem_limit: 512m`, `cpus: 0.5`, và thường OOM khi import dữ liệu. Người học đề xuất tăng `memory=12GB` trong `.wslconfig`, chuyển VMM và chạy `docker system prune -a --volumes` cùng lúc.

### 15.1. Nhiệm vụ thực hành

| Bước | Minh chứng | Câu hỏi cần trả lời |
|---|---|---|
| 1 | Vẽ host → WSL VM → Docker Engine → container | Giới hạn nào thuộc phần cứng, VM và cgroup? |
| 2 | `docker context show` và `docker info` | Đang xem local Desktop hay remote Engine? |
| 3 | `docker inspect` API container | Vì sao VM 6 GB vẫn có thể thấy container OOM ở 512 MiB? |
| 4 | `docker stats` và JVM memory metrics | Mức dùng thực khác hard limit và heap thế nào? |
| 5 | Đọc `%UserProfile%\.wslconfig` nếu có | Nó áp dụng cho Docker/Ubuntu WSL 2 hay chỉ API? |
| 6 | Chọn thay đổi tối thiểu | Nên xử lý app/`mem_limit` trước hay VM cap, và dựa trên số liệu nào? |
| 7 | Xây quy trình an toàn cho `wsl --shutdown` | Vì sao phải lưu công việc trong Ubuntu và dừng DB gracefully? |
| 8 | Kiểm tra disk image và named volumes | Vì sao prune/reset không phải cách chỉnh CPU/RAM? |
| 9 | So sánh backend WSL 2 và Docker VMM | Vì sao đổi VMM có thể khiến image không xuất hiện ở backend mới? |
| 10 | Lập kế hoạch đo sau thay đổi | CPU/RAM Engine, app OOM, host pressure và build time có cải thiện không? |

### 15.2. Câu hỏi tự kiểm tra

- **Tăng memory VM có tăng RAM vật lý laptop không?** Không; nó thay giới hạn sử dụng RAM host của môi trường Linux Docker Desktop.
- **`docker run --memory=1g` có tăng RAM Docker Desktop VM không?** Không; nó đặt hard limit cho một container.
- **Windows dùng Docker Desktop WSL 2 nên sửa ở đâu?** WSL Settings hoặc `%UserProfile%\.wslconfig` cho CPU/RAM/swap của WSL 2 utility VM.
- **Thay `.wslconfig` có chỉ ảnh hưởng container Docker không?** Không; nó áp dụng cho các WSL 2 distro theo phạm vi WSL.
- **Nếu Docker dùng Hyper-V/Docker VMM, `.wslconfig` có phải nơi chỉnh VM Docker không?** Không; dùng Resources settings của Docker Desktop cho VM riêng ấy.
- **Vì sao cần `docker info` trước và sau khi đổi?** Để xác minh Engine thật sự nhìn thấy CPU/RAM mới, không chỉ nhìn số đã nhập trong UI.
- **`MemTotal` trong Docker Engine có phải RAM toàn máy vật lý không?** Không nhất thiết; Desktop Engine chạy trong VM/WSL.
- **`docker stats` dưới memory limit có nghĩa host không thiếu RAM không?** Không; vẫn có kernel/cache/builder/host apps tiêu thụ tài nguyên.
- **Tăng disk image limit có tăng dung lượng SSD vật lý không?** Không; nó chỉ nâng trần vùng lưu trữ của VM nếu host đủ không gian.
- **`wsl --shutdown` có chỉ restart Docker không?** Không; nó dừng toàn bộ WSL distro/utility VM, cần lập kế hoạch.
- **Đổi Virtual Machine Manager có tự di chuyển mọi image/volume không?** Không; từng backend có thể dùng disk image/image store riêng.
- **Làm sao phân biệt bottleneck CPU VM và CPU quota container?** So `docker info` với `HostConfig.NanoCpus`/cgroup CPU throttling và metrics CPU/latency.
- **Tại sao tăng memory đôi khi làm máy chậm hơn?** Docker/WSL có thể tranh RAM với hệ điều hành host và ứng dụng khác, gây memory pressure/swap.
- **Có nên xóa tất cả volume để sửa lỗi thiếu CPU?** Không; volume có thể chứa dữ liệu cần giữ và không liên quan đến số CPU VM.

**Kết luận:** **Điều chỉnh tài nguyên máy ảo Docker Desktop** là quyết định ở tầng hạ tầng Linux VM/WSL, còn `--cpus`/`--memory`/Compose kiểm soát từng container qua cgroup. Muốn giải quyết thiếu tài nguyên, hãy xác định đúng backend, đo năng lực Engine và mức dùng thực, thay một giới hạn phù hợp, áp dụng/restart an toàn rồi kiểm chứng lại. CPU/RAM/swap/disk được cấu hình hợp lý sẽ hỗ trợ BuildKit, ứng dụng và Docker Compose ổn định mà không đánh đổi dữ liệu hoặc làm host kiệt tài nguyên.

## Tài liệu tham khảo chính thức

- [Docker Docs — Change Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): vị trí và phạm vi **Resources → Advanced**, disk image và Resource Saver.
- [Docker Docs — Virtual Machine Manager](https://docs.docker.com/desktop/features/vmm/): phân biệt WSL 2, Hyper-V và Docker VMM, các giới hạn và dữ liệu khi đổi backend.
- [Microsoft Learn — Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config): `%UserProfile%\.wslconfig`, `[wsl2]`, memory/processors/swap và phạm vi ảnh hưởng.
- [Docker Docs — Backup and restore data](https://docs.docker.com/desktop/settings-and-maintenance/backup-and-restore/): lưu ý sao lưu image/volume/disk trước các thao tác nguy cơ cao.

Tên màn hình, khả năng hỗ trợ VMM và hành vi thu hồi bộ nhớ có thể thay đổi theo phiên bản Docker Desktop, WSL hoặc host. Khi làm trên hệ thống thật, ưu tiên kiểm chứng với tài liệu phiên bản đang cài và quy định vận hành của tổ chức.
