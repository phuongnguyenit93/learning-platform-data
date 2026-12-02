# Quản lý data disk, filesystem và mount trên Alibaba Cloud ECS

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS và OSS đến cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Một máy chủ ECS chạy ổn định không chỉ cần CPU và RAM: dữ liệu ứng dụng, log, tệp tải lên và trạng thái dịch vụ còn phải được lưu trên những thiết bị lưu trữ được **cấp phát, gắn, định dạng, mount, sao lưu và mở rộng** đúng cách.

Bài học thuộc chương **Máy chủ ảo ECS** này tập trung vào **data disk** (ổ dữ liệu) của **Elastic Compute Service** trên Linux. Người học sẽ phân biệt cloud disk với filesystem, thiết lập mount bền vững bằng UUID, quản lý vòng đời data disk, mở rộng dung lượng an toàn và tránh các lỗi dễ gây mất dữ liệu khi dùng lệnh `mkfs`, `parted` hoặc chỉnh `/etc/fstab`.

**Tình huống xuyên suốt:** một ECS chạy API của nền tảng học tập cần lưu file ứng dụng tại `/data`. Khi khởi tạo, ECS có **system disk** để chạy hệ điều hành và một **data disk** 100 GiB độc lập. Sau vài tháng, lượng dữ liệu tăng; quản trị viên phải nâng lên 200 GiB mà không làm mất nội dung, đồng thời bảo đảm ổ đĩa tự mount lại sau reboot.

> **Cảnh báo:** các lệnh tạo partition, tạo filesystem, thay UUID, rollback snapshot, re-initialize và release disk có thể làm mất dữ liệu **không thể khôi phục**. Ví dụ dùng thiết bị `/dev/vdb` chỉ để minh họa. Trên máy thật, phải đối chiếu **Disk ID trong ECS Console**, serial/size/device, trạng thái mount và bản sao lưu; **không chạy lệnh có tính phá hủy trước khi xác định chính xác thiết bị**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **system disk**, **data disk**, **cloud disk**, **local disk**, **partition**, **filesystem** và **mount point**.
2. Mô tả vòng đời cloud disk từ **create → attach → initialize → mount → operate → resize/snapshot → detach/release**.
3. Nhận diện thiết bị dữ liệu trên Linux bằng `lsblk`, `blkid`, `findmnt`, `fdisk` và đối chiếu với ECS Console.
4. Tạo **GPT partition** và filesystem **ext4/XFS** trên **data disk hoàn toàn mới và rỗng**, sau đó mount tại `/data`.
5. Dùng **filesystem UUID** trong `/etc/fstab` để tự mount khi khởi động, kiểm thử mà không làm ECS mắc kẹt ở bước boot.
6. Mở rộng cloud disk và phân biệt **tăng block capacity**, **mở rộng partition**, **mở rộng filesystem** và trường hợp có **LVM**.
7. Tạo snapshot/backup, tháo data disk khỏi ECS an toàn, chuyển sang ECS khác khi điều kiện Zone cho phép.
8. Giám sát dung lượng, IOPS, latency, quyền truy cập và chi phí; xử lý các lỗi thường gặp liên quan đến mount và filesystem.

## 2. Hiểu đúng các lớp lưu trữ trên ECS

Một **cloud disk** là **block device** do Alibaba Cloud cung cấp cho ECS. Máy chủ nhìn thấy các block có thể đọc/ghi; filesystem giúp hệ điều hành tổ chức chúng thành file và thư mục. **Mount** nối filesystem vào cây thư mục Linux để ứng dụng truy cập.

~~~mermaid
flowchart TB
  APP["Ứng dụng / container / người quản trị"] --> PATH["Thư mục /data (mount point)"]
  PATH --> FS["Filesystem ext4 hoặc XFS"]
  FS --> PART["Partition /dev/vdb1 (GPT)"]
  PART --> DEV["Linux block device /dev/vdb"]
  DEV --> CLOUD["ECS cloud data disk — ví dụ d-xxxx"]
  CLOUD --> SNAP["Snapshot / policy sao lưu"]
  ECS["ECS instance"] -.-> DEV
~~~

Lớp **partition** không bắt buộc: Linux có thể tạo filesystem trực tiếp trên cả raw disk, ví dụ `/dev/vdb`. Phân vùng có ích nếu cần chia không gian hoặc quản lý LVM; với ứng dụng chỉ có một volume, cả hai phương án có thể phù hợp. Dù chọn cách nào, phải duy trì cùng mô hình khi mở rộng và cấu hình mount.

### 2.1. System disk và data disk

| Đặc điểm | System disk | Data disk |
| --- | --- | --- |
| Mục đích chính | Hệ điều hành, bootloader, thư mục hệ thống | Dữ liệu ứng dụng, uploads, log, cơ sở dữ liệu, backup tạm |
| Lúc tạo ECS | Được tạo và gắn cùng instance | Có thể tạo cùng ECS hoặc tạo độc lập rồi attach |
| File system | Thường đã được image/hệ thống chuẩn bị | Data disk mới, rỗng thường phải initialize/mount |
| Phân biệt trong Linux | Thường là thiết bị chứa root `/` | Có thể là `/dev/vdb`, `/dev/nvme1n1`,... |
| Khi release ECS | Theo thiết lập vòng đời system disk và instance | Có thể **release cùng ECS** hoặc **giữ lại** theo tùy chọn |
| Cách chuyển dữ liệu | Snapshot/image và quy trình riêng | Có thể detach/attach khi điều kiện đĩa, Zone và billing cho phép |

**Không gọi một ổ “data disk” chỉ vì nó mang tên `/dev/vdb`.** Trên các instance family khác nhau, tên thiết bị và thứ tự nhận diện có thể thay đổi. Phải kiểm tra **mount root `/`**, kích thước, serial, ECS Disk ID và mọi partition hiện có.

### 2.2. Cloud disk và local disk không tương đương

- **Cloud disk** là dịch vụ block storage với các loại hiệu năng/dung lượng, snapshot, thao tác attach/detach và resize theo hỗ trợ sản phẩm.
- **Local disk** sử dụng thiết bị lưu trữ cục bộ của host ở những instance family có hỗ trợ. Vòng đời, độ bền dữ liệu, khả năng detach/snapshot và xử lý khi host lỗi có **ràng buộc khác**, không áp dụng máy móc hướng dẫn chuyển cloud disk.
- **OSS** là object storage để lưu và phân phối object qua API/HTTP, **không** phải cloud disk có thể `mkfs` hoặc mount như ext4/XFS theo cơ chế block device thông thường.
- **Apsara File Storage NAS** là file storage chia sẻ qua giao thức mạng, thích hợp cho nhiều máy cần cùng một filesystem; không giống gắn một cloud disk ext4 thường cho nhiều ECS.

### 2.3. Giới hạn Region, Zone, loại disk và instance

Cloud disk gắn với **Region**; với phần lớn loại cloud disk, chỉ attach được vào ECS trong **cùng Zone**. Một số **zone-redundant ESSD** có ngoại lệ gắn vào instance ở các Zone được hỗ trợ trong cùng Region. Dung lượng, số disk tối đa có thể gắn và loại disk hỗ trợ phụ thuộc **ECS instance type**, Zone và trạng thái tài nguyên. Không mặc định di chuyển trực tiếp một disk qua Region.

Các loại disk phổ biến có thể gồm **ESSD**, **ESSD AutoPL**, **ESSD Entry**, **ESSD PL-X** hoặc các dòng cloud disk khác tùy Region và thời điểm. Chọn dựa trên **IOPS**, throughput, latency, dung lượng, tính năng snapshot/multi-attach và chi phí, thay vì chỉ nhìn giá mỗi GiB.

## 3. Vòng đời một data disk và quyết định có cần initialize hay không

~~~mermaid
flowchart TD
  CREATE["Tạo data disk / chọn disk từ snapshot"] --> ATTACH["Attach vào ECS phù hợp"]
  ATTACH --> INSPECT["Xác minh disk ID, device, partition, filesystem"]
  INSPECT --> Q{"Disk thực sự trống?"}
  Q -->|"Có, xác nhận không có dữ liệu cần giữ"| INIT["Chọn GPT hoặc raw disk, mkfs"]
  Q -->|"Không: disk cũ / snapshot / đã dùng"| EXIST["Giữ nguyên partition & filesystem; chỉ mount"]
  INIT --> MOUNT["Mount tại thư mục ứng dụng"]
  EXIST --> MOUNT
  MOUNT --> FSTAB["UUID trong /etc/fstab + kiểm thử"]
  FSTAB --> OPS["Giám sát, backup, mã hóa, resize khi cần"]
  OPS --> RETIRE["Ngừng ghi → umount → detach → retain/release có kiểm soát"]
~~~

Trước khi làm, hãy xác định disk thuộc nhóm nào:

| Tình huống | Có được tạo filesystem bằng `mkfs`? | Lựa chọn đúng |
| --- | --- | --- |
| **Data disk mới và trống** | **Có**, sau khi đối chiếu danh tính disk | Tạo partition tùy chọn, tạo ext4/XFS, mount |
| Data disk từ **snapshot** | **Không** | Đã có dữ liệu/partition/filesystem; kiểm tra rồi mount |
| Disk tách từ ECS cũ, còn file | **Không** | Attach, kiểm tra UUID và mount lại |
| Disk raw dùng trực tiếp bởi database/storage engine | **Không tự ý** | Theo quy trình của engine; có thể không cần filesystem |
| Disk đã mount vào thư mục khác | **Không** | Xác nhận owner, unmount/migrate theo kế hoạch |
| Disk có bảng partition/FS nhưng “trông trống” trong `df -h` | **Không** | `df` chỉ hiện filesystem đã mount; phải dùng `lsblk -f`, `blkid`, `wipefs -n` để xác minh |

**Quy tắc an toàn:** không suy ra disk rỗng chỉ vì `df -h` không hiển thị. Một cloud disk được tạo từ snapshot có thể không được mount nhưng vẫn chứa toàn bộ database. Lệnh `mkfs.ext4`, `mkfs.xfs` hoặc `parted mklabel` trên thiết bị đó có thể phá dữ liệu.

## 4. Chuẩn bị môi trường và nhận diện đúng thiết bị

### 4.1. Môi trường bài thực hành

Ví dụ minh họa:

| Thành phần | Giá trị mẫu |
| --- | --- |
| Region | `ap-southeast-1` (Singapore) |
| ECS | `i-xxxxxxxx` chạy Linux |
| System disk | Ví dụ `/dev/vda` với root `/dev/vda1` |
| Data disk mới | 100 GiB, Disk ID `d-xxxxxxxx` |
| Data disk device được quan sát | `/dev/vdb` (chỉ ví dụ) |
| Partition dự kiến | `/dev/vdb1` |
| Filesystem | ext4 |
| Mount point | `/data` |
| Tài khoản Linux ứng dụng | `appuser` (đã tồn tại trước khi đổi owner) |

**Chi phí:** cả ECS, data disk và snapshot đều có thể phát sinh phí; chỉ tạo trong tài khoản/Region được ủy quyền, gắn tag chủ sở hữu và có kế hoạch thu hồi.

### 4.2. Tạo và attach disk bằng ECS Console

1. Mở **ECS Console → Block Storage → Cloud Disks** hoặc tab **Block Storage** của ECS.
2. Chọn đúng Region và Zone. Tạo cloud disk trống có dung lượng phù hợp hoặc chọn disk đã có. Kiểm tra loại disk được instance family hỗ trợ.
3. Với disk độc lập, chọn **Attach Disk** và ECS đích; xác nhận tùy chọn **Release Disk with Instance** đúng chính sách dữ liệu.
4. Kiểm tra Cloud Disk chuyển sang trạng thái **In Use** sau khi attach. Ghi lại **Disk ID** và ECS Instance ID để đối chiếu với thông tin trong Linux.
5. Nếu Console hỗ trợ **Cloud Assistant initialize/mount**, có thể dùng sau khi kiểm tra disk mới/trống. Tuy nhiên mount qua console có thể **chỉ là tạm thời**; vẫn phải cấu hình tự mount bằng UUID để tồn tại sau reboot.

**Đặc biệt:** với disk tạo từ snapshot hoặc disk đã sử dụng, không chọn một thao tác initialize mặc định mà chưa kiểm tra dữ liệu. Để di chuyển data disk giữa hai ECS, đa số trường hợp ECS đích phải ở **cùng Zone** (trừ loại disk zone-redundant được hỗ trợ).

### 4.3. Đọc thông tin Linux trước mọi lệnh ghi

Đăng nhập ECS qua phương thức đã được ủy quyền (ví dụ Workbench, Bastionhost hoặc SSH riêng) và chạy **lệnh chỉ đọc**:

~~~bash
# Liệt kê thiết bị, filesystem, UUID và mount point.
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
sudo lsblk -f

# Xác nhận root filesystem hiện nằm ở đâu.
findmnt /
df -hT /

# Xem bảng partition và tên thiết bị:
sudo fdisk -l

# Xem chữ ký filesystem/partition mà KHÔNG xóa chúng.
sudo wipefs -n /dev/vdb

# Một số môi trường có thể cung cấp serial và model để đối chiếu Disk ID.
lsblk -o NAME,SIZE,TYPE,SERIAL,MODEL
~~~

Ví dụ đầu ra **minh họa**, không phải dữ liệu thực:

~~~text
NAME   SIZE TYPE FSTYPE UUID                                  MOUNTPOINTS
vda     40G disk
└─vda1  40G part ext4   aaaaaaaa-1111-2222-3333-aaaaaaaaaaaa  /
vdb    100G disk
~~~

Chỉ khi đối chiếu Disk ID và dung lượng với ECS Console, xác nhận `/dev/vdb` **không có partition, filesystem, dữ liệu cần giữ, mount point hoặc cấu hình LVM**, mới được tiếp tục bước khởi tạo. Nếu có thông tin bất thường, **dừng bước ghi và kiểm tra nguồn disk**.

### 4.4. Tên thiết bị có thể khác

| Giao thức/kiểu instance | Tên Linux thường gặp | Tên partition số 1 |
| --- | --- | --- |
| Virtio block trên nhiều ECS I/O-optimized | `/dev/vdb`, `/dev/vdc` | `/dev/vdb1`, `/dev/vdc1` |
| NVMe trên instance/disk hỗ trợ | `/dev/nvme1n1`, `/dev/nvme2n1` | `/dev/nvme1n1p1` |
| Một số instance đời cũ non-I/O-optimized | `/dev/xvdb`, `/dev/xvdc` | `/dev/xvdb1` |

Đừng hardcode tên block device trong script chạy hàng loạt. Thứ tự gắn disk có thể thay đổi sau detach/attach hoặc reboot; **filesystem UUID** hoặc định danh ổ phù hợp đáng tin cậy hơn để cấu hình mount lâu dài.

## 5. Khởi tạo data disk Linux mới: GPT, ext4 và mount

### 5.1. Bước 1 — Chọn GPT hay ghi filesystem lên raw disk?

- **GPT** được khuyến nghị, đặc biệt khi disk **lớn hơn 2 TiB** hoặc có khả năng tăng quá 2 TiB. GPT cũng giúp quản lý nhiều partition.
- **MBR** có giới hạn cỡ khoảng **2 TiB** cho partition thông thường; không nên chọn nếu có kế hoạch mở rộng lớn.
- **Raw disk filesystem**, ví dụ format trực tiếp `/dev/vdb`, có thể dùng nếu chỉ cần một filesystem và không cần partition. Khi đó, không tồn tại `/dev/vdb1` để chạy `growpart` sau này.

Bài này dùng **GPT + một partition ext4** để minh họa ranh giới rõ giữa **block disk**, **partition**, **filesystem**. Đây không phải điều kiện bắt buộc cho mọi data disk.

### 5.2. Bước 2 — Tạo GPT và partition (chỉ trên disk rỗng đã xác minh)

> **LỆNH CÓ TÍNH PHÁ HỦY — CHỈ DÀNH CHO DATA DISK MỚI RỖNG.** Thay `/dev/vdb` bằng tên thiết bị đã **đối chiếu thủ công**. Tuyệt đối không áp dụng vào disk root, disk từ snapshot hoặc disk đã chứa dữ liệu.

~~~bash
# (1) Kiểm tra lại thiết bị trong cùng phiên SSH.
sudo lsblk -f
sudo wipefs -n /dev/vdb

# (2) Tạo bảng GPT. LỆNH NÀY THAY BẢNG PARTITION HIỆN CÓ.
sudo parted --script /dev/vdb mklabel gpt

# (3) Tạo một partition bắt đầu từ mốc 1 MiB và dùng hết không gian.
sudo parted --script /dev/vdb mkpart primary ext4 1MiB 100%

# (4) Đọc lại partition table; một số OS cần kernel cập nhật partition.
sudo partprobe /dev/vdb
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
~~~

Kết quả thường gồm `/dev/vdb` và child `/dev/vdb1`. Trên thiết bị NVMe, tên partition là `/dev/nvme1n1p1`. Nếu không thấy partition mới hoặc kernel báo đang bận, **không lặp lệnh tạo bảng partition bừa bãi**; kiểm tra trạng thái thiết bị và điều kiện hệ điều hành.

### 5.3. Bước 3 — Tạo ext4 (chỉ trên partition mới, chưa có dữ liệu)

~~~bash
# LỆNH CÓ TÍNH PHÁ HỦY: tạo filesystem ext4 trên partition MỚI RỖNG.
sudo mkfs.ext4 -L appdata /dev/vdb1

# Kiểm tra loại filesystem và UUID đã tạo.
sudo blkid /dev/vdb1
sudo lsblk -f /dev/vdb
~~~

Nếu chọn **XFS** thay ext4, dùng `sudo mkfs.xfs -L appdata /dev/vdb1` nhưng **chỉ khi disk hoàn toàn rỗng và bạn đã quyết định sử dụng XFS**. Không chạy cả hai lệnh trên cùng một partition đã có dữ liệu. Không dùng tùy chọn `-f` để cưỡng ép format nếu công cụ cảnh báo filesystem đã tồn tại.

### 5.4. Bước 4 — Tạo mount point và mount thủ công

~~~bash
# Tạo thư mục dự kiến dùng cho ứng dụng.
sudo mkdir -p /data

# Xem trước thư mục có file hay mount khác hay chưa.
sudo ls -la /data
findmnt /data || true

# Sau khi xác minh /data an toàn để mount:
sudo mount /dev/vdb1 /data

# Xác minh chính xác filesystem hiện đứng sau /data.
findmnt -T /data -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT /data
sudo lsblk -f
~~~

**Hiệu ứng quan trọng:** mount một filesystem lên **thư mục đã có file** sẽ làm những file cũ trong thư mục đó **bị che khuất** khi mount đang hoạt động (không tự động bị xóa). Ứng dụng có thể “không thấy” dữ liệu cũ hoặc bắt đầu ghi vào sai nơi nếu mount thất bại. Do đó, nên dùng **mount point trống**; nếu chuyển dữ liệu từ thư mục hiện có thì làm riêng bằng quy trình backup/copy/kiểm tra và cắt dịch vụ.

### 5.5. Bước 5 — Xác lập quyền truy cập thư mục

Filesystem mới có thể được mount với thư mục gốc thuộc `root`. Không mở quyền `777` chỉ để ứng dụng ghi được dữ liệu.

~~~bash
# Chạy CHỈ khi tài khoản và nhóm appuser thực sự đã tồn tại.
id appuser

# Trao quyền cho ứng dụng ở đúng mount point:
sudo chown appuser:appuser /data
sudo chmod 750 /data

# Xem owner và permission sau khi mount.
ls -ld /data
~~~

Với ứng dụng chạy dưới container, cần đối chiếu UID/GID giữa host và container; có thể phải gán quyền theo UID/GID và chính sách bảo mật filesystem, không đơn giản chmod 777. Nếu dữ liệu nhạy cảm, xem thêm mount options, SELinux/AppArmor và mã hóa ổ đĩa theo yêu cầu.

## 6. Mount tự động sau reboot bằng UUID và `/etc/fstab`

Lệnh `mount /dev/vdb1 /data` chỉ có tác dụng cho phiên hệ thống hiện tại; một lần reboot có thể khiến `/data` trở lại thư mục trống trên root disk. Khi đó ứng dụng có thể ghi dữ liệu **nhầm lên system disk**, gây đầy `/` và mất dấu dữ liệu khi disk được mount lại. Cần thêm entry **UUID** trong `/etc/fstab`.

### 6.1. Vì sao không dùng `/dev/vdb1` trong `fstab`?

Tên thiết bị có thể thay đổi khi nhiều disk được attach/detach, do thứ tự NVMe, instance family hoặc thao tác hệ thống. UUID của filesystem bền vững hơn khi tên device thay đổi.

**Chú ý trường hợp snapshot clone:** nếu cùng lúc attach **hai bản sao của một filesystem**, chúng có thể có **cùng UUID**, gây xung đột mount. Trước khi gắn clone vào cùng ECS, phải có kế hoạch kiểm tra và thay UUID trên bản sao theo **hướng dẫn ext4/XFS**, khi filesystem chưa được mount; việc thay UUID không phải thao tác thông thường với bản gốc.

### 6.2. Lấy UUID và sửa `fstab` an toàn

~~~bash
# Lấy UUID, kiểu filesystem và mount hiện tại.
sudo blkid /dev/vdb1
findmnt /data

# Sao lưu fstab trước khi sửa.
sudo cp -a /etc/fstab "/etc/fstab.bak.$(date +%Y%m%d-%H%M%S)"

# Mở bằng editor có hỗ trợ quyền root.
sudoedit /etc/fstab
~~~

Thêm **một dòng** tương tự dưới đây, thay UUID bằng **giá trị thật do `blkid` trả**:

~~~fstab
# UUID này chỉ là ví dụ; KHÔNG sao chép vào ECS thật.
UUID=12345678-1234-1234-1234-123456789abc  /data  ext4  defaults,nofail  0  2
~~~

Ý nghĩa sáu trường:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| 1. `fs_spec` | `UUID=...` | Filesystem cần mount; không phụ thuộc tên `/dev/vdb1` |
| 2. `fs_file` | `/data` | Điểm mount tồn tại trong Linux |
| 3. `fs_vfstype` | `ext4` | Phải khớp loại filesystem thực tế; XFS dùng `xfs` |
| 4. `fs_mntops` | `defaults,nofail` | Tùy chọn mount; `nofail` không buộc boot lỗi khi thiếu disk |
| 5. `fs_freq` | `0` | Cấu hình cũ cho `dump`, thường đặt 0 |
| 6. `fs_passno` | `2` | Ưu tiên kiểm tra filesystem lúc boot; ext4 data disk thường 2; XFS thường dùng 0 theo chính sách |

**Không copy UUID mẫu.** Với XFS, ví dụ `UUID=<uuid-thực> /data xfs defaults,nofail 0 0`.

### 6.3. Kiểm thử `fstab` trước khi reboot

~~~bash
# Kiểm tra cú pháp/quan hệ mount nếu phiên bản mount hỗ trợ.
sudo findmnt --verify --verbose

# Đối với /data chưa mount: sudo mount -a sẽ thử mount theo fstab.
# Nếu /data đang mount sẵn, cần kiểm tra entry và quy trình unmount trong thời gian bảo trì.
sudo mount -a

# Xác minh chắc chắn đang thấy DISK ĐÚNG, không chỉ thư mục tồn tại.
findmnt -T /data -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -hT /data
lsblk -f
~~~

Nếu `fstab` sai, khôi phục bản backup và sửa **trước** khi reboot. Với production, chỉ thử `umount /data` sau khi dừng tiến trình/ghi dữ liệu và có kế hoạch downtime.

**Cạm bẫy của `nofail`:** tùy chọn này giúp hệ điều hành vẫn boot nếu không có disk, nhưng **ứng dụng không được chạy “bình thường” khi `/data` chưa mount**. Cần check `findmnt -T /data` trong readiness/startup, cảnh báo mount thiếu và có thể cấu hình `RequiresMountsFor=/data` trong service `systemd` để ràng buộc service với mount đúng. Đừng chọn `nofail` rồi để ứng dụng âm thầm ghi dữ liệu vào root disk.

### 6.4. Kiểm thử sau reboot và systemd

Chỉ reboot khi đã có kế hoạch thử và quyền thực hiện:

~~~bash
# Chỉ trong maintenance/lab và sau khi đã xác minh fstab.
sudo reboot

# Sau khi ECS lên lại, kiểm tra:
findmnt -T /data -o SOURCE,TARGET,FSTYPE
df -hT /data
systemctl --failed
journalctl -b -p warning --no-pager
~~~

Ví dụ bổ sung vào unit file của dịch vụ do tổ chức quản lý:

~~~ini
[Unit]
Description=Learning API service
RequiresMountsFor=/data

[Service]
User=appuser
ExecStart=/usr/local/bin/learning-api
Restart=on-failure
~~~

Đây là **mẫu phân đoạn unit**, không phải service hoàn chỉnh có thể chạy nguyên trạng; cần cấu hình đường dẫn binary, dependencies, restart policy và cách kiểm tra file system theo môi trường thực tế.

## 7. Chọn filesystem: ext4, XFS, GPT và tùy chọn LVM

### 7.1. ext4 và XFS

| Tiêu chí | ext4 | XFS |
| --- | --- | --- |
| Mức độ phổ biến | Rất phổ biến trên Linux | Phổ biến cho file lớn, workload song song |
| Format | `mkfs.ext4 /dev/vdb1` | `mkfs.xfs /dev/vdb1` |
| Tăng dung lượng | `resize2fs` sau khi disk/partition tăng | `xfs_growfs` trên **mount point đã mount** |
| Thu nhỏ filesystem | Có khả năng trong một số điều kiện **offline** | Không hỗ trợ shrink theo quy trình thông thường |
| Kiểm tra/sửa lỗi | `e2fsck` khi filesystem **unmounted** | `xfs_repair` khi filesystem **unmounted** |
| Dùng cho | General-purpose app, log, dữ liệu vừa/nhỏ | Dữ liệu lớn, thao tác song song, hệ thống ghi nhiều |
| Lưu ý | Cần cân nhắc inode, reserved blocks, kernel | Không thể shrink; mount và công cụ phải tương thích |

Không chọn filesystem dựa vào câu “XFS luôn nhanh hơn ext4”. Hiệu năng thực tế còn phụ thuộc **IOPS/throughput của cloud disk, instance I/O quota, block size, fsync, queue depth, workload và cache**. Hãy benchmark workload trong môi trường giống production.

### 7.2. Vì sao GPT được khuyến nghị?

GPT có khả năng quản lý disk lớn hơn MBR và linh hoạt khi thay đổi partition. Với disk mới có khả năng vượt **2 TiB**, khởi tạo bằng GPT ngay từ đầu tránh phải chuyển đổi MBR gây phức tạp hoặc mất dữ liệu. Tuy nhiên:

- **GPT không tự mở rộng filesystem** khi tăng disk capacity.
- Nếu filesystem nằm trực tiếp trên raw disk, không có partition để `growpart`.
- Nếu dùng **LVM**, partition chỉ là Physical Volume đầu vào; cần mở rộng thêm PV/VG/LV.

### 7.3. LVM cần khi nào?

**Logical Volume Manager (LVM)** tạo một tầng logic giữa physical block device và filesystem:

~~~mermaid
flowchart TB
  D1["Cloud disk A /dev/vdb"] --> P1["Partition/PV /dev/vdb1"]
  D2["Cloud disk B /dev/vdc"] --> P2["Partition/PV /dev/vdc1"]
  P1 --> VG["Volume Group vgdata"]
  P2 --> VG
  VG --> LV1["Logical Volume lvdata"]
  VG --> LV2["Logical Volume lvlogs"]
  LV1 --> FS1["XFS mounted /data"]
  LV2 --> FS2["ext4 mounted /logs"]
~~~

LVM có ích khi cần quản lý dung lượng linh hoạt, nhiều logical volume hoặc gộp khả năng lưu trữ. Đổi lại, nó tăng độ phức tạp backup, monitoring và thao tác scale. Nếu một volume LVM **trải trên nhiều cloud disks**, mất một disk có thể làm ảnh hưởng toàn bộ volume; **LVM không tự thay RAID/backup**.

Không cần triển khai LVM cho mọi ECS một disk. Bài thực hành chính dùng một partition ext4 trực tiếp để dễ kiểm tra.

## 8. Mở rộng data disk: bốn lớp cần tăng theo thứ tự

Một lỗi phổ biến là tăng dung lượng cloud disk từ 100 lên 200 GiB trong ECS Console, nhưng `df -h /data` vẫn chỉ hiển thị 100 GiB. Nguyên nhân là dung lượng cloud disk tăng **không tự động làm filesystem lớn lên**.

~~~mermaid
flowchart LR
  C["ECS Console / API: 100 GiB → 200 GiB"] --> B["Kernel nhìn thấy block device 200 GiB"]
  B --> P["Mở rộng partition GPT /dev/vdb1"]
  P --> L{"Có LVM?"}
  L -->|"Không"| F["Mở rộng ext4/XFS"]
  L -->|"Có"| V["pvresize → lvextend → tăng filesystem"]
  V --> F
  F --> DF["df -hT /data xác nhận dung lượng sử dụng được"]
~~~

**Cloud disk không hỗ trợ giảm dung lượng theo cách thu nhỏ trực tiếp**; nếu cần giảm, thường phải tạo disk nhỏ hơn và **di chuyển dữ liệu** theo quy trình an toàn. Với ext4 có một số thao tác shrink offline ở cấp filesystem, điều đó **không có nghĩa** dịch vụ cloud disk cho phép thu nhỏ capacity.

### 8.1. Bước 0 — Tiền kiểm tra và snapshot

Trước khi tăng dung lượng:

1. Ghi nhận **Disk ID, ECS Instance ID, device, partition, UUID, filesystem type, mount point, filesystem usage**.
2. Kiểm tra disk được attach và loại instance/kernel hỗ trợ **online resize** hay cần offline.
3. Tạo **snapshot** gần thời điểm thao tác; với database, đảm bảo snapshot nhất quán ở cấp ứng dụng hoặc sử dụng backup gốc của database.
4. Đảm bảo dung lượng mở rộng được hỗ trợ, quota/billing/Region phù hợp.
5. Nếu là hệ thống nhạy cảm, lập kế hoạch **maintenance**, rollback, giám sát và người phê duyệt.

Lệnh đọc trạng thái:

~~~bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
df -hT /data
findmnt -T /data -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo parted -s /dev/vdb print
~~~

**Lưu ý dữ liệu lớn:** tài liệu ECS cảnh báo một số **kernel cũ** kết hợp **ext4 disk trước mở rộng lớn hơn 16 TiB** và kích thước không chia hết cho 8 GiB có thể xảy ra corruption khi mở rộng online. Với hệ thống lớn, phải rà soát bản kernel/OS theo tài liệu resize trước khi thao tác.

### 8.2. Bước 1 — Tăng cloud disk capacity tại Alibaba Cloud

Trong **ECS Console → Block Storage → Cloud Disks**, chọn đúng Disk ID và thao tác **Resize/Scale Out**. Chọn online hoặc offline theo tính năng hỗ trợ và điều kiện vận hành.

- **Online**: có thể tăng capacity khi disk đang gắn với ECS/đang chạy nếu cấu hình hỗ trợ, sau đó tiếp tục tăng partition/filesystem.
- **Offline**: nếu sản phẩm/hệ điều hành yêu cầu, có thể phải dừng hoặc khởi động lại ECS ở thời điểm phù hợp.
- Một số cấu hình cho phép **Cloud Assistant** mở rộng partition và filesystem ngay từ console; kiểm tra kết quả. Nếu đã dùng công cụ tự động, **không chạy tiếp lệnh growpart bừa bãi** khi partition đã mở rộng.

Kiểm tra dung lượng block device sau thao tác:

~~~bash
lsblk -b -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
sudo parted -s /dev/vdb print
~~~

Nếu Linux chưa nhìn thấy capacity mới, cần xử lý bước scan/reboot theo hệ điều hành, kernel và hướng dẫn ECS. **Không sửa partition khi kernel chưa nhận đúng kích thước disk.**

### 8.3. Bước 2 — Mở rộng partition GPT (ví dụ `/dev/vdb1`)

Giả sử cloud disk **đã tăng** và partition 1 là **partition cuối cùng**, toàn bộ phần trống nằm ngay sau nó; không có LVM và không có partition khác ở phía sau.

~~~bash
# Kiểm tra trước; chỉ làm khi Disk ID và partition đã xác minh.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
sudo parted -s /dev/vdb print free

# Sau khi snapshot và xác nhận layout hỗ trợ, tăng partition 1.
# Cần cài growpart (ví dụ package cloud-guest-utils / cloud-utils-growpart).
sudo growpart /dev/vdb 1

# Kiểm tra partition đã lớn hơn trước:
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
~~~

Lệnh cho NVMe **khác tên partition**, ví dụ `sudo growpart /dev/nvme1n1 1` rồi thao tác filesystem trên `/dev/nvme1n1p1`. Với layout có **nhiều partition**, phân vùng GPT phức tạp, LVM hoặc công cụ không hỗ trợ online, cần quy trình riêng; không cứ thế grow “partition 1”.

### 8.4. Bước 3a — Mở rộng ext4

Với filesystem **ext4 nằm trên `/dev/vdb1`**, sau khi partition đã lớn lên:

~~~bash
# Khi đã sao lưu, xác nhận EXT4 + đúng partition:
sudo blkid /dev/vdb1
sudo resize2fs /dev/vdb1

# Xác minh kernel và filesystem thấy dung lượng mới:
df -hT /data
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
~~~

`resize2fs` có thể mở rộng ext4 đang mount online trong điều kiện kernel/filesystem hỗ trợ; các hệ thống cũ hoặc layout đặc biệt có thể cần offline. **Không dùng `resize2fs` cho XFS**.

### 8.5. Bước 3b — Mở rộng XFS

Nếu filesystem trên `/dev/vdb1` là **XFS** và đã được mount tại `/data`, sau khi partition tăng:

~~~bash
sudo blkid /dev/vdb1
findmnt /data

# XFS được grow bằng mount point đang hoạt động:
sudo xfs_growfs /data

df -hT /data
~~~

**Không chạy `xfs_growfs /dev/vdb1` theo thói quen copy lệnh ext4**: trên các phiên bản hiện hành, tham số thường là **đường dẫn mount point**. XFS không hỗ trợ thu nhỏ filesystem bằng quy trình thông thường.

### 8.6. Nếu filesystem nằm trực tiếp trên raw disk

Với một raw disk đã format trực tiếp như `/dev/vdb`, **không có `/dev/vdb1` để growpart**. Khi capacity block device đã tăng, dùng công cụ tương ứng trên raw device:

~~~bash
# Ví dụ CHỈ nếu /dev/vdb thực sự là ext4, không phải partition container:
sudo resize2fs /dev/vdb

# Nếu /dev/vdb là XFS, đã mount tại /data:
sudo xfs_growfs /data
~~~

Hai lệnh là **hai trường hợp loại trừ**, không chạy nối tiếp trên cùng filesystem.

### 8.7. Nếu dùng LVM

Khi filesystem nằm trên `/dev/vgdata/lvdata` và PV là `/dev/vdb1`:

~~~bash
# Sau khi cloud disk và partition đã được tăng:
sudo pvs
sudo vgs
sudo lvs

# Mở rộng physical volume.
sudo pvresize /dev/vdb1

# Mở rộng LV, ví dụ dùng toàn bộ free extents của VG.
sudo lvextend -l +100%FREE /dev/vgdata/lvdata

# Chọn DUY NHẤT lệnh ứng với filesystem:
# Nếu ext4:
sudo resize2fs /dev/vgdata/lvdata

# Nếu XFS đang mount tại /data:
sudo xfs_growfs /data
~~~

Đây là **sơ đồ thao tác giả định**. Trên production, phải đọc layout thực tế bằng `pvs/vgs/lvs` và **chỉ chạy đúng một nhánh filesystem**. Nếu VG còn nhiều PV và LV hoặc có snapshots/RAID/thin provisioning, cần lập kế hoạch riêng. Không thay đổi UUID/fstab nếu filesystem không được tái tạo và mount source vẫn hợp lệ.

## 9. Snapshot, data consistency và khôi phục

### 9.1. Snapshot phục vụ những việc gì?

ECS cloud disk snapshot ghi trạng thái block disk tại một thời điểm, hữu ích để:

- Khôi phục dữ liệu trước lỗi thao tác filesystem hoặc triển khai phần mềm.
- Tạo data disk mới từ snapshot, sao chép dữ liệu giữa những môi trường được phép.
- Thực hiện backup định kỳ kết hợp **automatic snapshot policy** và quy định retention.
- Chuẩn bị điểm khôi phục trước resize, thay đổi partition, release hoặc migration.

**Snapshot không đồng nghĩa backup có tính nhất quán nghiệp vụ.** Nếu database đang ghi transaction hoặc nhiều disk tạo thành một dataset, snapshot đơn lẻ có thể mới nhất ở mức crash-consistent hoặc không bảo đảm nhất quán giữa nhiều dịch vụ. Cần dùng cơ chế **quiesce**, backup native (như database backup), transaction/log backup và thử restore định kỳ.

### 9.2. Trước khi tạo snapshot quan trọng

1. Xác nhận **snapshot thuộc đúng Disk ID** và tài khoản/Region.
2. Nếu cần application-consistent, tạm dừng/flush những ghi quan trọng hoặc dùng giải pháp backup/database được hỗ trợ.
3. Tạo snapshot và theo dõi tác vụ hoàn tất trước khi thực hiện thay đổi có rủi ro.
4. Gắn tag/cấu trúc tên, retention theo yêu cầu; theo dõi chi phí lưu trữ snapshot.
5. Thử **tạo disk mới từ snapshot và mount kiểm tra** trong môi trường cách ly trước khi tin rằng có thể khôi phục.

### 9.3. Disk tạo từ snapshot đã có dữ liệu

Không chạy `mkfs` với disk từ snapshot. Chỉ:

~~~bash
sudo lsblk -f
sudo blkid
sudo wipefs -n /dev/vdc
# Chỉ mount đúng partition và filesystem đã xác nhận từ snapshot.
sudo mkdir -p /mnt/restore-check
# Ví dụ: sudo mount -o ro /dev/vdc1 /mnt/restore-check
~~~

**Quan trọng:** snapshot clone có thể mang **cùng filesystem UUID với disk gốc**. Nếu attach clone vào ECS đang có disk gốc, cần nhận diện chính xác device và xử lý UUID conflict theo hướng dẫn Alibaba Cloud trước khi đưa vào `fstab`; với XFS, có thể cần tùy chọn mount đặc biệt hoặc thay UUID trên bản sao trong trạng thái offline. Không “format để hết trùng UUID”.

**Rollback snapshot lên disk hiện tại** có thể ghi đè trạng thái hiện hữu, gây mất tất cả thay đổi sau thời điểm snapshot. Đây là **thao tác khôi phục có ảnh hưởng dữ liệu**, phải có phê duyệt và backup phù hợp.

## 10. Tháo, chuyển và giải phóng data disk an toàn

### 10.1. Quy trình detach trên Linux

Ví dụ di chuyển `/dev/vdb1` đang mount tại `/data` sang ECS khác:

1. Thông báo maintenance; **dừng ứng dụng**, queue workers, cron jobs và những tiến trình ghi vào `/data`.
2. Sao lưu/snapshot và kiểm tra mọi dữ liệu còn đang ghi.
3. Dùng `lsof`/`fuser` để phát hiện tiến trình sử dụng mount.
4. Gỡ mount **ở Linux** bằng `umount`, xác nhận không còn mount.
5. Nếu `fstab` còn entry auto-mount cho disk sẽ chuyển đi, **comment/xóa đúng entry** để tránh lần reboot sau mount sai hoặc tạo mount rỗng.
6. **Detach** disk ở ECS Console, đợi trạng thái **Unattached**.
7. Attach vào ECS đích **cùng Zone hoặc theo ngoại lệ zone-redundant được hỗ trợ**; kiểm tra UUID, mount point, quyền người dùng rồi kiểm thử dữ liệu.

Lệnh kiểm tra:

~~~bash
# Xác minh mount và tiến trình đang dùng.
findmnt -T /data
sudo fuser -vm /data

# Chỉ sau khi ứng dụng đã dừng, không còn write I/O:
sudo sync
sudo umount /data

# Kiểm tra lại trước khi Detach trên Console.
findmnt /data || true
lsblk -f
~~~

Nếu `umount` báo `target is busy`, **không cưỡng bức unmount** hay detach khi còn dữ liệu đang ghi. Xác định tiến trình, dừng sạch và thực hiện lại; lệnh `umount -l` có thể trì hoãn tháo nhưng không phải giải pháp an toàn mặc định để chuyển disk đang được sử dụng.

### 10.2. Detach không đồng nghĩa release

- **Detach:** tách cloud disk khỏi ECS; disk độc lập còn tồn tại và **có thể tiếp tục phát sinh phí**.
- **Release:** xóa cloud disk theo điều kiện sản phẩm và billing; dữ liệu trên disk bị mất nếu không có bản sao/khôi phục.
- **Release Disk With Instance:** quyết định một data disk có bị xóa cùng ECS hay không. Cần kiểm tra lúc tạo/attach, đặc biệt với data quan trọng.
- **Automatic snapshots:** tùy chọn xóa snapshot tự động khi release disk có thể ảnh hưởng đến khả năng khôi phục; phải đọc rõ trước khi xác nhận.

Không dùng disk auto-release cho dữ liệu quan trọng nếu tổ chức yêu cầu giữ disk sau khi instance bị thu hồi; đồng thời không giữ vô thời hạn những disk/snapshot không còn owner vì có thể tăng chi phí.

### 10.3. Giới hạn multi-attach

Một số loại **ESSD/ESSD AutoPL**, trên những ECS instance hỗ trợ **NVMe**, có thể bật tính năng **multi-attach** ngay khi tạo disk. Điều này **không có nghĩa** hai ECS được an toàn mount cùng một filesystem ext4 hoặc XFS thông thường rồi ghi đồng thời. File system truyền thống không điều phối metadata giữa nhiều host, có thể gây **corruption**.

Để nhiều ECS cùng ghi một disk, cần giải pháp **cluster-aware filesystem** và cơ chế phối hợp do nhà cung cấp hỗ trợ. Trong phần lớn ứng dụng cần chia sẻ file giữa máy, hãy đánh giá **NAS** hoặc object storage OSS thay cho multi-attach.

## 11. Giám sát, hiệu năng, bảo mật và chi phí

### 11.1. Những chỉ số cần quan sát

| Lớp | Lệnh/nguồn quan sát | Cần phát hiện |
| --- | --- | --- |
| Filesystem capacity | `df -hT /data`, `df -i /data` | Cạn byte **hoặc inode**, dù cloud disk còn capacity lý thuyết |
| File/directory growth | `du -sh /data/*`, `find`, log rotation | Thư mục và log nào tăng nhanh, file nào bị giữ mở |
| Block I/O | `iostat -xz 1`, `lsblk`, ECS disk metrics | Latency, IOPS, throughput, queue depth và saturation |
| CPU/memory/OS | `top`, `vmstat`, OS journal | Nghẽn ứng dụng chứ không phải disk |
| Cloud disk state | ECS Console, CloudMonitor/CloudMonitor Agent | Disk offline/unattached, lỗi health, vượt quota/IOPS |
| Application mounts | `findmnt -T /data`, kiểm tra systemd readiness | Mount bị thiếu và ứng dụng đang ghi nhầm vào root disk |
| Snapshot & backup | ECS snapshot task/policy, thử restore | Backup không chạy, snapshot cũ quá hạn, không restore được |
| Chi phí | Billing/Cost Management, tags | Cloud disk unattached, snapshot giữ lâu, data disk quá lớn |

Ví dụ kiểm tra:

~~~bash
df -hT /data /
df -i /data
findmnt -T /data -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo du -sh /data/* 2>/dev/null

# Cần cài package sysstat nếu hệ điều hành chưa có iostat.
iostat -xz 1
~~~

**Lưu ý:** metric **filesystem usage** như % sử dụng `/data` không nhất thiết có sẵn từ các metric cloud disk bên ngoài ECS. Có thể cần CloudMonitor Agent hoặc công cụ observability trong OS để gửi thông tin mount point, inode và dung lượng đã dùng.

### 11.2. IOPS, throughput và latency

- **IOPS**: số operation đọc/ghi mỗi giây, quan trọng với random I/O và file nhỏ.
- **Throughput**: lượng dữ liệu đọc/ghi mỗi giây, quan trọng với file lớn, media và backup.
- **Latency**: thời gian hoàn thành I/O, thường ảnh hưởng trực tiếp thời gian phản hồi database/API.
- **Queue depth / utilization**: lượng I/O chờ, giúp nhận diện điểm nghẽn.

Hiệu năng tổng thể bị giới hạn bởi **min(disk capability, instance I/O capability, OS/filesystem/application)** và cấu hình cụ thể. Thêm dung lượng disk không chắc tăng IOPS theo tỷ lệ tuyến tính; kiểm tra loại ESSD, Performance Level, quota và chính sách phí.

### 11.3. Bảo mật dữ liệu

- **RAM least privilege:** chỉ những operator/automation cần thiết mới được tạo, attach, detach, resize, release cloud disk hoặc quản lý snapshot.
- **Encryption at rest:** dùng tính năng mã hóa cloud disk với **Key Management Service (KMS)** khi yêu cầu. Với customer-managed key, phải quản lý RAM/KMS permissions, lifecycle và chính sách rotate.
- **Encryption không thay thế authorization:** ứng dụng có quyền đọc filesystem đã được mount vẫn đọc được dữ liệu sau giải mã bởi dịch vụ.
- **Linux access controls:** owner/group, POSIX mode, ACL, SELinux/AppArmor và secret management bảo vệ file theo ứng dụng.
- **Backup & recovery:** kiểm tra phục hồi trước khi chấp nhận một hệ thống dữ liệu quan trọng.
- **Data residency:** cloud disk và snapshot tuân theo Region/Zone, chính sách sao chép và yêu cầu vị trí lưu dữ liệu của tổ chức.

### 11.4. Chi phí và vòng đời

Cloud disk có phí theo **loại disk, capacity, phương thức thanh toán, tùy chọn hiệu năng** và các dịch vụ đi kèm; snapshot cũng có chi phí theo chính sách hiện hành. Tạo disk xong mà quên release vẫn có thể tốn phí **khi chưa attach**. Chọn policy retain/release dựa trên nhu cầu giữ dữ liệu, đặt tag `owner`, `environment`, `cost-center`, `retention`, và có lịch rà soát disk unattached.

Đừng dùng “format nhanh rồi rollback snapshot” như một cách thử miễn phí; thao tác vẫn phát sinh rủi ro dữ liệu và chi phí snapshot/IO. Đừng xóa snapshot cuối cùng khi chưa kiểm tra có backup thay thế.

## 12. Lỗi thường gặp và thứ tự chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Cloud disk đã attach nhưng `df -h` không thấy | Chưa có filesystem hoặc chưa mount | `lsblk -f`, `blkid`, `findmnt`; không tự format nếu disk có dữ liệu |
| `mkfs` báo filesystem đã có | Disk đã được initialize hoặc chứa dữ liệu snapshot | **Dừng**, kiểm tra nguồn disk; không thêm `-F`/`-f` để ép |
| `mount: unknown filesystem type` | Sai type, thiếu driver/tool, FS bị hỏng | `blkid`, `dmesg`, journal; dùng loại FS thật |
| Mount báo `wrong fs type, bad superblock` | Dùng sai partition, lỗi filesystem, dữ liệu bị hỏng | Snapshot, xác minh device/FS; fsck/repair offline theo quy trình |
| ECS reboot xong `/data` rỗng | Chưa có `fstab`, entry sai hoặc mount fail | `findmnt -T /data`, `systemctl status data.mount`, `journalctl -b` |
| Boot chậm hoặc vào emergency mode | UUID sai, thiếu disk, `fstab` lỗi/duplicate | Dùng VNC/Workbench emergency, sửa `fstab` từ backup |
| `nofail` khiến app ghi lên `/` | Mount chưa có nhưng app vẫn chạy | Check mount trước khi chạy; `RequiresMountsFor`, health check |
| Tên `/dev/vdb` thay đổi | Thứ tự block device khác sau attach/reboot | `lsblk`, serial/UUID; dùng UUID thay vì device trong `fstab` |
| `umount: target is busy` | App/container/process còn dùng `/data` | `fuser -vm /data`, dừng dịch vụ; không force detach |
| Mua thêm 100 GiB nhưng `df -h` không tăng | Chỉ tăng cloud disk capacity, chưa grow partition/filesystem | So `lsblk` với `df`; áp dụng `growpart`/`resize2fs` hoặc `xfs_growfs` đúng loại |
| `resize2fs: Bad magic number` | Đang trỏ XFS/khác type hoặc sai device | `blkid`, `lsblk -f`; XFS dùng `xfs_growfs` trên mount point |
| `growpart` không làm tăng | Disk capacity chưa nhận, partition không cuối, layout phức tạp | `parted print free`, kiểm tra resize Console/kernel |
| Dung lượng còn nhưng ghi file lỗi `No space left on device` | Hết inode, quota hoặc root disk bị ghi nhầm | `df -i`, `df -hT /data /`, kiểm tra mount thật |
| Permission denied tại `/data` | Thư mục gốc thuộc root, UID/GID container không khớp | `ls -ld`, `id`, ACL; không mở quyền 777 |
| Gắn disk snapshot vào cùng ECS, mount lỗi duplicate UUID | Clone có UUID giống disk gốc | Đối chiếu device, đổi UUID clone offline theo tài liệu |
| Disk không attach vào ECS khác | Khác Zone, billing/type/instance không hỗ trợ | Kiểm tra Zone, instance compatibility, trạng thái disk |
| Disk detach rồi vẫn bị tính phí | Detach không xóa resource | Billing, danh sách Unattached disk; release có kiểm soát |
| Hai ECS ghi cùng disk và dữ liệu hỏng | Dùng ext4/XFS thông thường trên multi-attach | Dừng I/O, phục hồi từ backup, thiết kế cluster FS/NAS |

**Quy trình xử lý theo thứ tự:** xác định Disk ID trong Console → kiểm tra `lsblk/blkid` → xác định partition và filesystem → xác định mount point/UUID/fstab → kiểm tra quyền ứng dụng → kiểm tra I/O metrics và log kernel → kiểm tra snapshot, billing và lifecycle. Mọi thao tác sửa filesystem phải **có snapshot/backup và cửa sổ bảo trì** tương ứng.

## 13. Bài thực hành tổng hợp: tạo disk, mount, resize và di chuyển

### Tình huống

Một nền tảng học tập sử dụng ECS Linux chạy ứng dụng Spring Boot. Log và tệp upload hiện được ghi vào root filesystem, làm đầy system disk sau mỗi đợt tải cao. Đội vận hành quyết định tạo **data disk 100 GiB**, mount `/data`, đưa dữ liệu ứng dụng vào đó, cấu hình tự mount, rồi mở rộng lên **200 GiB** khi cần. Sau đó phải diễn tập detach và attach sang một ECS dự phòng trong cùng Zone.

### Nhiệm vụ

1. Vẽ sơ đồ từ **ECS instance → cloud disk → partition → ext4/XFS → mount point → application**, cho thấy system disk và data disk được tách biệt.
2. Lập checklist đối chiếu **Disk ID, instance ID, Region, Zone, device, filesystem và backup** trước khi chạy `parted` hoặc `mkfs`.
3. Tạo GPT partition và ext4 **trên data disk mới rỗng**, mount `/data`; xác minh `findmnt` và `df -hT`.
4. Lấy filesystem UUID, thêm `fstab` và kiểm thử sao cho ECS tự mount sau reboot. Giải thích `nofail` và rủi ro ứng dụng ghi nhầm root disk.
5. Chuyển dữ liệu upload/log hiện có sang data disk bằng một kế hoạch có **pause writes → copy/preserve metadata → verify → switch path → rollback**; không xóa bản gốc khi chưa xác minh.
6. Dựng kịch bản tăng disk từ 100 lên 200 GiB. Phân biệt sự tăng ở **block disk**, **partition** và **filesystem**; ghi lệnh cho ext4 và XFS dưới dạng **hai nhánh riêng**.
7. Xây dựng monitoring cho `/data` gồm **% byte, % inode, IOPS, latency, snapshot age, mount absent** và cảnh báo chi phí.
8. Diễn tập detach: dừng Spring Boot và container dùng `/data`, xem `fuser`, `umount`, sửa `fstab`, detach và attach vào ECS dự phòng cùng Zone; kiểm tra dữ liệu.
9. Đánh giá rủi ro nếu đồng thời gắn data disk ext4 lên hai ECS; giải thích khi nào nên chuyển sang NAS hoặc OSS.
10. Tạo kế hoạch backup/restore và kiểm tra tình huống “disk mới tạo từ snapshot có **UUID trùng** với disk gốc”.

### Ma trận kiểm chứng kết quả

| Hạng mục | Bằng chứng PASS |
| --- | --- |
| Nhận diện đúng disk | Disk ID/size/serial khớp giữa Console và OS; không đụng system disk |
| Initialize an toàn | Chỉ disk mới rỗng được `mkfs`; disk snapshot không bị format |
| Mount | `findmnt -T /data` trỏ đúng filesystem, type và UUID |
| Persistence | `fstab` chứa UUID thật; sau reboot `/data` vẫn mount |
| Permissions | Ứng dụng ghi được vào đúng thư mục mà không cần chmod 777 |
| Resize | `lsblk` và `df -hT /data` đều phản ánh dung lượng mới |
| Backup | Snapshot hoàn tất và có bằng chứng kiểm tra restore |
| Detach | Không còn I/O, `umount` thành công trước khi detach |
| Monitoring & cost | Có cảnh báo byte/inode, mount absent và disk unattached có phí |
| Security | IAM/KMS và OS permission phù hợp dữ liệu ứng dụng |

### Câu hỏi tự kiểm tra

1. Data disk vừa attach chưa xuất hiện trong `df -h` có chắc là disk trống và cần `mkfs` không?
2. Đâu là khác biệt giữa cloud disk capacity, partition size và filesystem size?
3. Vì sao nên dùng `UUID=...` trong `/etc/fstab` thay vì `/dev/vdb1`?
4. Nếu mount `/data` lên một thư mục đã có file, các file cũ có bị xóa ngay không?
5. Tại sao đặt `nofail` có thể giúp ECS boot nhưng chưa đủ để bảo vệ dữ liệu ứng dụng?
6. Lệnh mở rộng filesystem ext4 và XFS khác nhau như thế nào?
7. Khi một disk đã tăng 100 → 200 GiB, tại sao `df -h` vẫn có thể chỉ thấy 100 GiB?
8. Snapshot có tự bảo đảm tính nhất quán của database đang có transaction ghi hay không?
9. Disk đã detach có tự ngừng bị tính phí không?
10. Vì sao hai ECS không nên đồng thời mount read-write cùng một disk với ext4 thông thường?
11. Nếu tạo disk mới từ snapshot rồi attach vào ECS chứa disk gốc, có rủi ro gì về UUID?
12. Khi có lỗi `No space left on device` dù `df -h /data` còn trống, kiểm tra chỉ số nào tiếp theo?

**Định hướng đáp án:** (1) Không; dùng `lsblk/blkid` kiểm tra; (2) ba lớp phải được mở rộng đúng trình tự; (3) thiết bị có thể đổi tên; (4) bị che khuất khi mount; (5) ứng dụng có thể ghi vào root disk nếu mount fail; (6) `resize2fs` với ext4, `xfs_growfs` trên mount point với XFS; (7) chưa grow partition/filesystem; (8) không, cần quy trình application-consistent; (9) không; (10) dễ hỏng metadata do không có cluster coordination; (11) xung đột UUID; (12) `df -i`, quota và mount point thực.

## 14. Tổng kết và tài liệu chính thức

**Data disk trên ECS là block storage; Linux chỉ sử dụng như thư mục sau khi có filesystem và được mount.** Quy trình an toàn là **nhận diện chính xác Disk ID → kiểm tra đã có dữ liệu chưa → initialize nếu thực sự trống → mount → cấu hình UUID/fstab → bảo vệ quyền và snapshot → giám sát → mở rộng đúng các lớp → unmount trước detach/release**. Với hệ thống production, phải ưu tiên khả năng phục hồi dữ liệu hơn tốc độ thao tác và tuyệt đối không nhầm data disk với system disk.

### Nguồn tài liệu Alibaba Cloud để kiểm chứng theo phiên bản hiện hành

- [ECS — Create and use data disks](https://www.alibabacloud.com/help/en/ecs/user-guide/create-and-use-a-data-disk)
- [ECS — Data disk initialization overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-27)
- [ECS — Initialize a data disk (Linux)](https://www.alibabacloud.com/help/en/ecs/user-guide/initialize-a-data-disk-whose-size-does-not-exceed-2-tib-on-a-linux-instance)
- [ECS — Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk)
- [ECS — Auto-mount a data disk with UUID in fstab](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-uuids-in-the-fstab-file-to-automatically-attach-data-disks)
- [ECS — Resize a disk on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks)
- [ECS — Offline extend partitions and file systems on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/offline-extend-partitions-and-file-systems-on-a-data-disk-of-a-linux-instance)
- [ECS — Detach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/detach-a-data-disk/)
- [ECS — Create a data disk from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-cloud-disk-using-a-snapshot)
- [ECS — Change UUID of a disk partition](https://www.alibabacloud.com/help/en/ecs/user-guide/modify-the-uuid-of-a-disk)
- [ECS — Cloud disk encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview)
- [ECS — FAQs about attaching, initializing and releasing disks](https://www.alibabacloud.com/help/en/ecs/disk-attachment-initialization-and-release-faqs)
- [ECS — Persist startup configurations](https://www.alibabacloud.com/help/en/ecs/start-configuration-cure)
