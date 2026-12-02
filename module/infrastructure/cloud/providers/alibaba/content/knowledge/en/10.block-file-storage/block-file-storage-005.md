# Mở rộng dung lượng disk và filesystem trên Alibaba Cloud ECS

> **Chương:** Lưu trữ khối và tệp  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud cùng ECS, VPC, OSS, RDS, container và các dịch vụ quản lý. Bài này tập trung vào cách **mở rộng cloud disk và không gian filesystem an toàn**, từ thao tác trên control plane của Alibaba Cloud đến các bước cần thực hiện bên trong Linux/Windows, kèm kiểm tra dữ liệu, giám sát và chi phí.

## 1. Bài toán: đã tăng disk trên Console nhưng ứng dụng vẫn báo đầy

Một máy chủ ECS chạy `order-service` lưu log và tệp xử lý tạm ở `/data`. Trong giờ cao điểm, ứng dụng ghi thất bại:

```text
java.io.IOException: No space left on device
```

Nhóm hạ tầng đã tăng dung lượng cloud disk từ 40 GiB lên 80 GiB trong Alibaba Cloud Console, nhưng lệnh `df -h /data` trên máy vẫn hiển thị filesystem khoảng 40 GiB. Đây là lỗi nhận thức thường gặp: **mở rộng cloud disk** và **mở rộng filesystem** là hai thao tác ở hai tầng khác nhau.

Một ECS có thể nhìn thấy disk lớn hơn nhưng partition vẫn giữ kích thước cũ; ngay cả sau khi partition được mở rộng, filesystem ext4 hoặc XFS vẫn có thể chưa sử dụng phần không gian mới. Nếu có LVM ở giữa, còn phải điều chỉnh **physical volume (PV)** và **logical volume (LV)**.

Bài này giúp trả lời:

1. Cloud disk, partition, LVM và filesystem khác nhau thế nào?
2. Cần kiểm tra những gì trước khi tăng disk để tránh chọn nhầm thiết bị?
3. Cách tăng filesystem ext4 và XFS trên Linux ECS ra sao?
4. Cách xử lý khi ECS dùng LVM, không có partition hoặc dùng Windows Server?
5. Khi nào có thể mở rộng online, khi nào cần maintenance/reboot?
6. Cần chuẩn bị snapshot, backup, rollback, giám sát và chi phí thế nào?
7. Với ứng dụng Spring Boot, làm sao chứng minh app thực sự ghi được dữ liệu sau mở rộng?

**Kết quả học tập:** người học có thể lập bản đồ các tầng lưu trữ, chọn đúng nhánh thao tác, thực hiện một bài lab an toàn trên data disk không quan trọng, xác minh dung lượng và dữ liệu, đồng thời thiết kế vận hành cho ECS trong môi trường production.

**Phạm vi và giới hạn:** các thao tác dưới đây là **ví dụ kỹ thuật**, không phải lệnh áp dụng mù cho mọi ECS. Thiết bị, kiểu partition, filesystem, khả năng online expansion, hạn mức dung lượng, điều kiện OS, phí và tiến trình thay đổi kích thước phụ thuộc loại Alibaba Cloud disk, instance, image và Region. Hãy kiểm chứng trong tài liệu chính thức tại thời điểm thực hiện.

## 2. Năm tầng từ cloud disk tới ứng dụng Java

```mermaid
flowchart TD
    A["Alibaba Cloud ECS Cloud Disk\nVí dụ: 80 GiB"] --> B["Block device trong guest OS\nVí dụ: /dev/vdb"]
    B --> C["Partition table / partition\nVí dụ: /dev/vdb1"]
    C --> D["LVM nếu được sử dụng\nPV → VG → LV"]
    D --> E["Filesystem ext4 / XFS\nVí dụ: /data"]
    E --> F["Ứng dụng Java/Spring Boot\nLog, file tạm, upload"]
```

Không phải hệ thống nào cũng đủ năm tầng. Có thể tồn tại cấu trúc đơn giản:

```text
Cloud disk 80 GiB
  └── /dev/vdb (block device)
        └── ext4 filesystem trực tiếp trên /dev/vdb
              └── mount /data
```

Hoặc có partition nhưng không dùng LVM:

```text
Cloud disk 80 GiB
  └── /dev/vdb
        └── /dev/vdb1
              └── XFS filesystem
                    └── mount /data
```

Hoặc có LVM:

```text
Cloud disk 80 GiB
  └── /dev/vdb
        └── /dev/vdb1
              └── LVM PV
                    └── volume group vgdata
                          └── logical volume lvapp
                                └── ext4 mounted at /data
```

**Nguyên tắc:** khi tăng một tầng, không giả định những tầng phía trên tự động nhận phần dung lượng bổ sung.

| Tầng | Người quản trị cần làm gì? | Công cụ hoặc nơi kiểm tra |
| --- | --- | --- |
| Cloud disk | Tăng dung lượng vật lý logic được cấp trên Alibaba Cloud | ECS Console/API/IaC, disk ID, trạng thái tác vụ |
| Guest block device | Xác nhận OS nhận dung lượng mới | `lsblk`, `blockdev`, công cụ Windows Storage |
| Partition | Kéo dài partition vào vùng trống nếu có partition | `growpart`/`parted`, Windows partition tool |
| LVM | Mở PV rồi LV nếu dùng LVM | `pvs`, `vgs`, `lvs`, `pvresize`, `lvextend` |
| Filesystem | Tăng metadata/cấu trúc filesystem để dùng thêm block | `resize2fs` cho ext4, `xfs_growfs` cho XFS |
| Application | Xác minh mount, quyền, dung lượng và khả năng ghi | `df -hT`, `findmnt`, log và health của Spring Boot |

### 2.1. Dung lượng disk không đồng nghĩa dung lượng khả dụng

Một disk 80 GiB thường không tạo ra chính xác 80 GiB *available space* trên filesystem vì có overhead của partition, filesystem metadata, reserved blocks, các file đã lưu và có thể quota. Lệnh `df -h` hiển thị dung lượng từ góc nhìn filesystem; `lsblk` hiển thị thiết bị/partition; `du` đo dung lượng của file nằm trong đường dẫn.

Cũng cần phân biệt đơn vị **GB** (thập phân) và **GiB** (nhị phân), cùng cách công cụ làm tròn. Không dùng việc thiếu vài trăm MiB so với số trên Console làm bằng chứng hệ thống chưa nhận dung lượng.

## 3. Chọn đúng loại tài nguyên: ECS cloud disk, NAS hay OSS?

Tên chương là **lưu trữ khối và tệp**, nhưng thao tác mở rộng không giống nhau giữa các dịch vụ.

| Loại lưu trữ | Gắn với ứng dụng thế nào? | Cách mở rộng |
| --- | --- | --- |
| **ECS cloud disk (block storage)** | Guest OS thấy block device; tạo partition, filesystem và mount | Tăng disk qua ECS, sau đó mở partition/LVM/filesystem trong guest nếu cần |
| **Alibaba Cloud NAS (file storage)** | Mount qua NFS/SMB hoặc cơ chế được hỗ trợ; nhiều máy có thể cùng truy cập | Phụ thuộc capacity/quota và cơ chế sản phẩm NAS; **không** dùng `growpart`/`resize2fs` trên client |
| **Object Storage Service (OSS)** | Object key/bucket qua SDK/API, không phải block device thông thường | Không tạo partition hay mở rộng filesystem; quản lý object, quota/policy/lifecycle và chi phí |
| **RDS managed database storage** | Database endpoint được Alibaba Cloud quản lý | Thay dung lượng theo dịch vụ RDS; không SSH vào máy DB để chạy lệnh mở disk ECS |
| **Local/ephemeral disk** nếu instance có | Thiết bị lưu trữ gắn với vòng đời instance/hardware | Giới hạn, dữ liệu và khả năng mở rộng khác cloud disk; phải xem loại instance |

Trong ví dụ lab, chúng ta làm với **ECS cloud data disk** có filesystem trên Linux. Nếu dữ liệu thực là file dùng chung giữa nhiều ECS, hãy đánh giá NAS; nếu là ảnh/document được tải bằng Java SDK, thường OSS phù hợp hơn việc luôn tăng disk để chứa object. Không đặt dữ liệu nghiệp vụ duy nhất lên ổ local không có cơ chế bền vững.

### 3.1. System disk và data disk

- **System disk:** chứa hệ điều hành, root filesystem, bootloader và các partition liên quan. Mở rộng sai có thể làm máy không boot hoặc không nâng được root filesystem.
- **Data disk:** thường dùng cho `/data`, `/srv`, logs hoặc dữ liệu ứng dụng. Dễ xây dựng lab an toàn hơn nếu có disk riêng.
- **Cloud disk snapshot:** bản chụp trạng thái block tại một thời điểm theo tính năng dịch vụ; giúp khôi phục nhưng không thay thế chiến lược backup dữ liệu ứng dụng.

Nếu một hệ thống có cả root disk và data disk, chọn đúng **disk ID trên Console** rồi đối chiếu với block device thực tế trong OS. Không suy luận thiết bị chỉ dựa vào tên `/dev/vdb`: tên có thể khác theo instance, image, driver hoặc thời điểm khởi động.

## 4. Trước khi mở rộng: xác minh nguyên nhân thiếu dung lượng

Không phải mọi lỗi ghi file đều do tổng số block đã hết.

### 4.1. Kiểm tra filesystem và inode

Trên ECS Linux:

```bash
# Xem dung lượng, loại filesystem và đường mount
df -hT
df -hT /data

# Xem inode: có thể hết inode dù vẫn còn GiB trống
df -i /data

# Cây thiết bị và filesystem: chỉ đọc, không thay đổi gì
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
lsblk -f

# Mount thực tế đi tới đâu?
findmnt -T /data -o TARGET,SOURCE,FSTYPE,OPTIONS

# Những thư mục lớn cùng filesystem (cần sudo nếu thiếu quyền)
sudo du -xhd1 /data | sort -h
```

`lsblk -o ...MOUNTPOINTS` có trên nhiều bản util-linux hiện đại nhưng một số image cũ dùng cột `MOUNTPOINT`. Nếu command báo cột không tồn tại, chạy `lsblk -f` hoặc xem help tương ứng.

Ví dụ kết quả giả định:

```text
NAME       SIZE TYPE FSTYPE MOUNTPOINTS
vda         60G disk
├─vda1       1G part ext4   /boot
└─vda2      59G part xfs    /
vdb         40G disk
└─vdb1      40G part ext4   /data
```

Bản ghi này cho thấy `/data` gắn vào `/dev/vdb1`, không phải root `/dev/vda2`. Tuy nhiên, output thực tế có thể dùng tên `nvme...`, `vd...`, LVM `dm-...` hoặc một filesystem không có partition.

### 4.2. Các tình huống giả đầy disk

| Triệu chứng | Nguyên nhân khác cần kiểm tra | Tác động của tăng disk |
| --- | --- | --- |
| `df -h` 100% | Dữ liệu hoặc log thực sự nhiều | Có thể giúp nếu đã giải quyết tăng trưởng lâu dài |
| `df -i` 100% | Hết inode do quá nhiều file nhỏ | Tăng dung lượng có thể không đủ; cần xử lý số file/inode |
| `df` đầy nhưng `du` nhỏ hơn nhiều | File đã xóa nhưng process vẫn mở, reserved blocks, mount khác | Cần xác định nguyên nhân; tăng disk chỉ tạm che triệu chứng |
| `Permission denied` | Quyền Unix/ACL/SELinux/AppArmor | Tăng disk không sửa quyền |
| `Read-only file system` | Filesystem được remount read-only, lỗi I/O hoặc policy | Cần điều tra tình trạng filesystem; không chỉ tăng size |
| `Disk quota exceeded` | User/project quota | Cần điều chỉnh quota/chính sách, không mặc định tăng disk |
| Java heap OOM | Không đủ RAM/heap | Tăng cloud disk không giải quyết |
| Object OSS upload lỗi 403 | RAM/bucket policy hoặc request sai | Tăng disk ECS không sửa quyền OSS |

Một tập lệnh chẩn đoán bổ sung:

```bash
# Xem systemd journal dùng bao nhiêu không gian
sudo journalctl --disk-usage

# Nếu có lsof, xem file bị xóa nhưng vẫn được process giữ mở
sudo lsof +L1

# Kiểm tra lỗi đĩa/filesystem đã được kernel ghi nhận
sudo dmesg --level=err,warn | tail -n 80
```

Đừng tự xóa `/var/lib`, journal, dữ liệu Docker hoặc thư mục database khi chưa hiểu cấu trúc. Đối với file đã xóa nhưng còn mở, cần xử lý process/descriptor theo quy trình bảo đảm không mất dữ liệu; không kill ứng dụng production chỉ để làm `df` giảm.

## 5. Hai pha bắt buộc: tăng cloud disk rồi mở filesystem

```mermaid
flowchart TD
    Start["Cloud disk có thiếu dung lượng thật?"] --> Backup["Backup/snapshot + xác minh topology"]
    Backup --> Cloud["Tăng size cloud disk trong ECS"]
    Cloud --> Wait["Đợi thao tác cloud hoàn tất"]
    Wait --> Guest{"OS nhìn thấy block device size mới?"}
    Guest -->|Không| Rescan["Kiểm tra rescan / reboot theo hướng dẫn OS"]
    Rescan --> Guest
    Guest -->|Có| Layout{"Kiểu layout trong guest?"}
    Layout --> Raw["Filesystem trực tiếp trên disk"]
    Layout --> Partition["Partition + ext4/XFS"]
    Layout --> LVM["Partition/PV + VG + LV + filesystem"]
    Raw --> FS["Mở filesystem đúng công cụ"]
    Partition --> GrowPart["Mở partition đúng vị trí"] 
    GrowPart --> FS
    LVM --> GrowPV["Mở partition nếu có → PV → LV"]
    GrowPV --> FS
    FS --> Verify["Kiểm tra df/lsblk + ghi thử an toàn"]
```

**Pha A — control plane:** mở rộng dung lượng của đúng cloud disk trên Alibaba Cloud.  
**Pha B — guest operating system:** cập nhật partition/PV/LV và filesystem để hệ điều hành dùng được dung lượng tăng thêm.

Một số cấu hình/dịch vụ cung cấp cách mở rộng tự động ở guest, nhưng không được mặc định mọi image hoặc mọi loại disk đã thực hiện phần này. Kiểm tra bằng lệnh trong OS sau khi thao tác Console/API hoàn tất.

### 5.1. Phương thức quản lý trên Alibaba Cloud

Có thể sử dụng ECS Console, OpenAPI hoặc công cụ Infrastructure as Code phù hợp. Quy trình nghiệp vụ:

1. Xác nhận **Region, instance ID và disk ID** đang sử dụng.
2. Kiểm tra disk thuộc **system disk hay data disk**, trạng thái, loại disk và giới hạn expansion.
3. Đảm bảo kích thước mới **lớn hơn** kích thước hiện tại và phù hợp giới hạn dịch vụ.
4. Có snapshot/backup thích hợp và kiểm tra thời điểm/khả năng restore.
5. Chọn thao tác **Expand disk / Resize** trong công cụ hiện hành; xem yêu cầu reboot, stop hoặc trạng thái instance theo sản phẩm.
6. Chờ thao tác control plane thành công.
7. Quay lại OS, xác định block device được mở rộng và xử lý các tầng filesystem.

**Không suy rằng menu hoặc API có cùng tên trên mọi phiên bản Console.** Các loại disk ESSD, enhanced SSD, basic disk hoặc những lớp lưu trữ khác có hạn mức dung lượng/hiệu suất/billing khác nhau. Cần kiểm tra khả năng hỗ trợ trước khi thay.

### 5.2. Có mất dữ liệu khi tăng dung lượng không?

Mục đích của **capacity expansion** là thêm dung lượng mà vẫn giữ dữ liệu hiện có, nhưng đây là thao tác đụng tới lớp lưu trữ quan trọng. Mất dữ liệu vẫn có thể xảy ra nếu thao tác nhầm disk/partition, resize filesystem sai thiết bị, máy bị lỗi, thao tác bảng partition không đúng hoặc backup không thể phục hồi.

Vì vậy, không tuyên bố “mở rộng online chắc chắn không cần backup và không gián đoạn”. Đối với production, chuẩn bị maintenance window, snapshot nhất quán, kiểm thử restore và kế hoạch rollback. **Thường không có thao tác thu nhỏ cloud disk ngược lại tương đương một cú bấm**; rollback có thể phải tạo disk mới từ snapshot/backup và khôi phục cấu hình.

## 6. Preflight: lập bản đồ disk, partition và filesystem

Trước khi có lệnh ghi bất kỳ, thu thập bằng chứng:

```bash
hostnamectl
date -Is

# Chỉ đọc
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINTS
sudo parted -l
df -hT
findmnt -T /data
sudo blkid
```

`parted -l` chỉ để liệt kê, không sử dụng lệnh `mklabel`, `mkpart` hoặc `mkfs` trong bước khảo sát. Một block device có thể chứa các partition boot/EFI/recovery hoặc LVM phức tạp: **không chọn partition bằng số thứ tự đoán**.

### 6.1. Các câu hỏi phải trả lời

- Mountpoint cần mở rộng là `/`, `/data` hay một mount khác?
- `findmnt` cho biết source là `/dev/vdb1`, `/dev/mapper/vgdata-lvapp` hay filesystem mạng?
- `lsblk` cho biết disk gốc và kích thước đã tăng hay chưa?
- Filesystem là **ext4**, **XFS**, **Btrfs** hay loại khác?
- Có **LVM**, RAID/MD, LUKS encryption, overlay filesystem hoặc storage pool không?
- Có partition kế tiếp nằm ngay sau partition cần mở hay không?
- Disk/partition hiện đang mount và có process đang ghi không?
- Ứng dụng có dữ liệu nằm ở vị trí khác hoặc filesystem khác (`/var/log`, `/tmp`, Docker volumes) không?

Nếu phát hiện RAID, LUKS, multipath, Btrfs, ZFS hoặc filesystem đặc biệt, **dừng áp dụng công thức ext4/XFS đơn giản** và dùng tài liệu chuyên biệt cho đúng tầng. Với NAS/NFS, không thực hiện partition grow trên client.

### 6.2. Bảng quyết định nhanh

| Layout đang thấy | Tầng cần mở sau khi cloud disk tăng | Lệnh nhóm tương ứng |
| --- | --- | --- |
| ext4 trực tiếp trên `/dev/vdb` | Filesystem | `resize2fs /dev/vdb` |
| ext4 trên `/dev/vdb1` | Partition, rồi filesystem | `growpart /dev/vdb 1` → `resize2fs /dev/vdb1` |
| XFS trên `/dev/vdb1` mount `/data` | Partition, rồi filesystem online | `growpart /dev/vdb 1` → `xfs_growfs /data` |
| ext4 trên LVM LV; PV ở `/dev/vdb1` | Partition → PV → LV → filesystem | `growpart` → `pvresize` → `lvextend` → `resize2fs` |
| XFS trên LVM LV; PV là whole disk `/dev/vdb` | PV → LV → filesystem | `pvresize /dev/vdb` → `lvextend` → `xfs_growfs` |
| Windows Server với basic NTFS volume | Rescan → kiểm tra unallocated liền kề → Extend Volume | PowerShell/Storage hoặc Disk Management |
| NAS mount | Theo dịch vụ NAS/quota | Không chạy `resize2fs` trên mount NAS |

Mỗi hàng là một **nhánh ví dụ**, không phải script để chạy tuần tự tất cả. Khi có nhiều ổ và nhiều LV, cần xác định đúng PV, LV và filesystem tương ứng với mountpoint.

## 7. Lab nhánh A: ext4 trên một data disk có partition

**Giả định được xác minh trong lab:**

- Alibaba Cloud data disk mở rộng từ **40 GiB lên 80 GiB**.
- Guest Linux thấy disk là `/dev/vdb`.
- `/data` dùng ext4 trên **partition cuối cùng** `/dev/vdb1`.
- Không dùng LVM, RAID hay LUKS.
- Đã snapshot/backup và không có dữ liệu quan trọng.

Trước mở rộng:

```text
NAME   SIZE TYPE FSTYPE MOUNTPOINT
vdb     40G disk
└─vdb1  40G part ext4   /data
```

Sau khi thao tác tăng disk hoàn tất trên ECS, nhưng trước khi mở partition:

```text
NAME   SIZE TYPE FSTYPE MOUNTPOINT
vdb     80G disk
└─vdb1  40G part ext4   /data
```

Ở trạng thái này, `lsblk` cho thấy block device đã lớn nhưng partition vẫn cũ; `df` cũng thường chưa tăng.

### 7.1. Mở partition bằng growpart

```bash
# Trước hết, kiểm tra lại tên disk và số partition trên chính máy này.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /data

# Chỉ áp dụng nếu đã xác minh /dev/vdb1 là partition cần mở,
# còn free space liên tục ngay phía sau partition đó.
sudo growpart /dev/vdb 1

# Đọc lại partition size; nếu kernel chưa thấy size mới,
# dừng để xử lý reread/reboot theo hướng dẫn OS.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
```

`growpart` có thể thuộc gói `cloud-utils-growpart` hoặc một package tương ứng của distro. Nếu lệnh không có, cài công cụ từ repository tin cậy hoặc dùng quy trình partition được OS hỗ trợ; **không chạy lại lệnh trên thiết bị khác chỉ vì đoán tên**.

**Điều kiện then chốt:** partition phải có vùng trống **liền kề phía sau**. Nếu đang có partition khác (chẳng hạn EFI/recovery) cản trở, không thể đơn giản mở `/dev/vdb1` vào vùng trống; cần kế hoạch chuyên biệt và backup/maintenance.

### 7.2. Mở ext4 filesystem

Chỉ khi `lsblk` xác nhận partition đã có kích thước mới:

```bash
# Ví dụ ext4 trên đúng partition /dev/vdb1.
sudo resize2fs /dev/vdb1

# Xác minh filesystem thực tế đã tăng.
df -hT /data
lsblk -f
findmnt -T /data
```

`resize2fs` là công cụ tăng/giảm ext2/3/4 theo giới hạn và điều kiện filesystem; với ext4 được hỗ trợ, **tăng kích thước online** có thể thực hiện khi đang mount. Tuy nhiên, khả năng online resize còn phụ thuộc kernel, filesystem state và phiên bản công cụ. Không coi thông báo thành công từ `growpart` là bằng chứng `resize2fs` đã chạy.

**Không chạy `mkfs.ext4 /dev/vdb1`** trên volume đã có dữ liệu: `mkfs` tạo filesystem mới và có nguy cơ xóa dữ liệu cũ. Cũng không cần `fsck` như một bước bắt buộc trên filesystem đang mount; xử lý kiểm tra/sửa lỗi filesystem theo hướng dẫn riêng, thường cần offline và backup.

### 7.3. Nếu ext4 nằm trực tiếp trên whole disk

Nếu `findmnt` cho thấy `/data` được mount trực tiếp từ `/dev/vdb` (không có `/dev/vdb1`), bỏ bước partition:

```bash
# Ví dụ: /data nằm trực tiếp trên ext4 /dev/vdb.
sudo resize2fs /dev/vdb
df -hT /data
```

Lệnh chỉ phù hợp nếu bạn đã xác minh chính xác filesystem ext4 nằm trực tiếp trên disk đó. Không tự tạo partition mới hoặc định dạng lại một block device có dữ liệu đang dùng.

## 8. Lab nhánh B: XFS trên data disk có partition

XFS là filesystem phổ biến trên các hệ Linux enterprise. Khác với ext4, công cụ tăng dung lượng thông dụng của XFS là `xfs_growfs` và thông thường thao tác được thực hiện trên **filesystem đang mount**, chỉ định **mountpoint** chứ không phải path block device.

**Giả định:** data disk `/dev/vdb` đã mở từ 40 lên 80 GiB trên ECS, partition `/dev/vdb1` dùng XFS và được mount tại `/data`; không có LVM.

```bash
# Khảo sát trước khi chỉnh
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /data -o TARGET,SOURCE,FSTYPE
df -hT /data

# Mở partition nếu vùng trống tiếp giáp và đúng thiết bị
sudo growpart /dev/vdb 1

# Xác minh kernel nhìn thấy partition mới
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS

# Chỉ sau đó tăng filesystem XFS theo MOUNTPOINT
sudo xfs_growfs /data

# Đọc lại
df -hT /data
```

**Sai lầm thường gặp:** chạy `resize2fs /dev/vdb1` cho XFS, hoặc chạy `xfs_growfs /dev/vdb1` trong khi công cụ cần chỉ rõ filesystem đã mount. Trước khi chạy, luôn dùng `findmnt -T /data` để xác định FSTYPE.

XFS hỗ trợ **grow** theo khả năng filesystem và hệ thống, nhưng **không có thao tác shrink filesystem XFS thông dụng được hỗ trợ**. Nếu cần giảm dung lượng, phải xây dựng quy trình copy/restore sang filesystem hoặc disk mới với backup và downtime phù hợp; không áp dụng “reverse grow” trực tiếp.

### 8.1. Nếu kernel vẫn nhìn thấy partition cũ

Trên hệ thống đang sử dụng root/disk bận, kernel có thể chưa reread partition table sau khi công cụ chỉnh partition. Khi đó:

- Không chạy `xfs_growfs`/`resize2fs` rồi tuyên bố thất bại hoặc thành công theo cảm tính.
- Kiểm tra `lsblk`, `parted -l` và log kernel.
- Dùng cơ chế rescan/reread được distro hỗ trợ khi an toàn.
- Nếu cần reboot để kernel nhận lại bảng partition, lập maintenance window và xác minh boot/recovery plan.

Không thực hiện thay đổi partition liên tục trên một system disk quan trọng đang bận chỉ vì một lần `partprobe` không hiệu lực.

## 9. Lab nhánh C: mở rộng disk dùng LVM

LVM (*Logical Volume Manager*) tạo lớp trừu tượng giữa partition/block device và filesystem. Một nhóm logical volume có thể sử dụng vùng trống từ một hoặc nhiều PV, nhưng ở production cần quản trị tính bền vững của từng disk thành viên.

Ví dụ:

```mermaid
flowchart TD
    Disk["/dev/vdb tăng 40 → 80 GiB"] --> Part["/dev/vdb1: partition PV"]
    Part --> PV["LVM PV sau pvresize"]
    PV --> VG["VG: vgdata (free extents tăng)"]
    VG --> LV["LV: /dev/vgdata/lvapp"]
    LV --> FS["ext4 hoặc XFS mount /data"]
```

### 9.1. Chẩn đoán LVM

```bash
lsblk -f
findmnt -T /data -o TARGET,SOURCE,FSTYPE
sudo pvs -o pv_name,pv_size,pv_free,vg_name
sudo vgs -o vg_name,vg_size,vg_free
sudo lvs -o lv_path,lv_size,vg_name
```

Với LVM, `findmnt` có thể báo source là `/dev/mapper/vgdata-lvapp`. Hãy dùng kết quả `lvs`/`pvs` để biết LV nằm trên PV nào; không tự phỏng đoán dựa vào tên.

### 9.2. Trường hợp PV nằm trên partition

Giả định `/dev/vdb1` là PV duy nhất của VG `vgdata`, VG có LV `/dev/vgdata/lvapp` phục vụ `/data` và cần dùng toàn bộ phần mới:

```bash
# Tầng partition, chỉ khi đúng layout
sudo growpart /dev/vdb 1
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS

# Tầng LVM PV
sudo pvresize /dev/vdb1
sudo pvs -o pv_name,pv_size,pv_free,vg_name

# Tầng LV: dùng toàn bộ free extents còn lại của VG
# Chỉ làm nếu VG này dành riêng cho LV cần mở, không chia cho LV khác.
sudo lvextend -l +100%FREE /dev/vgdata/lvapp

# Kiểm tra LV
sudo lvs -o lv_path,lv_size,vg_name
```

Lệnh `lvextend -l +100%FREE` có nghĩa cấp **toàn bộ free extents của volume group**, không phải “thêm đúng 40 GiB”. Nếu VG có nhiều LV hoặc PV, điều này có thể lấy hết vùng trống dự kiến dành cho volume khác. Trên production, có thể chọn mức tăng rõ ràng (`-L +20G` chẳng hạn) sau khi kiểm tra VG free capacity.

### 9.3. Mở filesystem bên trong LV

Nếu `/data` dùng **ext4**:

```bash
sudo resize2fs /dev/vgdata/lvapp
df -hT /data
```

Nếu `/data` dùng **XFS**:

```bash
sudo xfs_growfs /data
df -hT /data
```

Không chạy cả hai lệnh. Chỉ dùng **một lệnh đúng FSTYPE** được `findmnt -T /data` xác nhận.

Một số công cụ LVM có tùy chọn tự mở filesystem khi tăng LV (ví dụ `lvextend -r`) nếu hệ thống hỗ trợ, nhưng việc tách bước PV/LV/filesystem giúp người học nhìn rõ từng tầng và kiểm soát lỗi. Đừng dùng tự động hóa không hiểu cấu trúc filesystem thật.

### 9.4. PV trực tiếp trên whole disk

Nếu `pvs` cho thấy PV là `/dev/vdb`, không có partition `/dev/vdb1` thì **bỏ `growpart`**:

```bash
# Chỉ khi /dev/vdb chính là PV hiện hữu đã tăng size
sudo pvresize /dev/vdb
sudo pvs
# Sau đó mở đúng LV và filesystem như các bước trên.
```

Đây là lý do preflight phải phân biệt partition, LVM và filesystem trước khi thao tác.

### 9.5. Có nhiều PV, RAID hoặc encrypted layer

Nếu VG trải trên nhiều disk, data availability phụ thuộc trạng thái của mọi PV. Nếu disk có LUKS, multipath hoặc RAID, chuỗi thao tác có thêm tầng cần mở theo thứ tự chính xác. Không dùng cookbook này để thay thế tài liệu của dm-crypt, mdadm, filesystem cluster hoặc storage array. Snapshot một disk riêng lẻ cũng có thể chưa tạo được bản khôi phục nhất quán của cả một VG trải qua nhiều disk.

## 10. Mở rộng system disk chứa root filesystem

Root filesystem thường phức tạp hơn data disk vì liên quan bootloader, EFI, swap, recovery, LVM và các file hệ điều hành đang sử dụng.

```text
Cloud system disk
  ├── EFI / boot partition (tùy image)
  ├── root partition hoặc LVM
  └── các partition khác (nếu có)
```

Nếu root nằm trên một partition ở cuối disk và hỗ trợ mở online, các bước sẽ tương tự data disk. **Nhưng không được sao chép `growpart /dev/vdb 1` lên root disk mà chưa xác định thiết bị và partition thực tế.** Root có thể là `/dev/vda2`, `/dev/nvme0n1p2`, LVM hoặc một layout khác.

Để khảo sát:

```bash
findmnt -T / -o TARGET,SOURCE,FSTYPE,OPTIONS
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINTS
df -hT /
sudo parted -l
```

Kế hoạch cho production:

1. Chụp snapshot/backup system disk sau khi bảo đảm tính nhất quán cần thiết.
2. Có đường truy cập console/serial/recovery nếu SSH không lên.
3. Ghi lại bảng partition và version OS/kernel.
4. Xác minh phần trống liền kề root partition hoặc cần phương án phức tạp hơn.
5. Tăng cloud disk trên Alibaba Cloud theo hướng dẫn sản phẩm.
6. Thực hiện thao tác guest ở đúng tầng, có maintenance/reboot nếu yêu cầu.
7. Kiểm tra boot, root mount, network, ứng dụng, agents, logs và monitoring sau thay đổi.

**Không sửa EFI/boot partition tùy tiện**, không xóa/move swap/recovery partition khi không có phương án phục hồi đầy đủ. Nếu layout khó, có thể tạo disk/image mới và di chuyển dữ liệu bằng quy trình được kiểm soát thay vì sửa partition trực tiếp trên hệ thống đang chạy.

## 11. Windows Server: nhận dung lượng mới rồi mở volume

Trên ECS Windows, công cụ/thuật ngữ sẽ khác Linux: **disk**, **partition**, **volume** và filesystem **NTFS/ReFS**. Quy trình phụ thuộc loại Windows, partition style (GPT/MBR), basic/dynamic disk và Storage Spaces nếu dùng.

### 11.1. Kiểm tra trên Windows

PowerShell chạy với quyền quản trị:

```powershell
Get-Disk | Format-Table Number,FriendlyName,PartitionStyle,Size,OperationalStatus
Get-Partition | Format-Table DiskNumber,PartitionNumber,DriveLetter,Size,Type
Get-Volume | Format-Table DriveLetter,FileSystem,Size,SizeRemaining
```

Đối chiếu **Disk Number và dung lượng** với disk ECS thật; không mặc định Disk 1 là ổ D. Sau khi tăng cloud disk trên Console, có thể cần refresh/rescan disk qua công cụ Storage/Disk Management theo Windows version.

### 11.2. Ví dụ mở volume NTFS D:

Giả sử đã xác minh: cloud disk phía dưới ổ D đã tăng size, tồn tại vùng **Unallocated** phù hợp và partition D có thể mở vào vùng trống đó:

```powershell
# Chạy elevated PowerShell, chỉ trên volume D: đã xác minh.
Update-HostStorageCache

# Xem Windows cho phép mở partition D: tối đa tới đâu.
$range = Get-PartitionSupportedSize -DriveLetter D
$range

# Mở partition/volume tới kích thước cho phép.
Resize-Partition -DriveLetter D -Size $range.SizeMax

# Đọc lại dung lượng thực tế.
Get-Volume -DriveLetter D
```

`Resize-Partition` phụ thuộc khả năng Windows Storage cmdlets và loại volume hiện hành. Nếu không mở được vì recovery/partition khác nằm ngay sau, partition style/size limit hoặc volume đang dùng cơ chế đặc biệt, **dừng và lập kế hoạch riêng**, không xóa recovery partition một cách tùy tiện.

Có thể dùng **Disk Management → Rescan Disks → Extend Volume** cho một số cấu hình. Không định dạng (Format) partition đang có dữ liệu.

### 11.3. Windows system volume C:

Ổ C có thể gặp partition recovery nằm sau volume, khiến thao tác mở rộng trực tiếp bị chặn dù disk có unallocated space. Không tự ý xóa partition recovery hay chuyển từ MBR sang GPT trong giờ production. Hãy backup, kiểm tra tính hỗ trợ của Windows/Alibaba Cloud, rồi thực hiện theo runbook đã thử trên image tương đương.

## 12. Khi OS không thấy dung lượng disk mới

Đây là tình huống cần phân biệt **control plane** và **guest OS**.

Giả sử ECS Console hiển thị disk 80 GiB, nhưng `lsblk` vẫn cho thấy block device 40 GiB.

**Trình tự điều tra:**

1. Xác minh đúng disk ID đã được tăng; không phải một disk khác trên cùng instance.
2. Kiểm tra task expansion trong Console/API đã hoàn tất hay còn đang xử lý.
3. Xác minh instance OS/driver/kernel và loại disk hỗ trợ phát hiện thay đổi online.
4. Xem kernel logs, block device size và mapping thiết bị.
5. Thử cơ chế **rescan block device** được OS/driver hỗ trợ, có kiểm soát.
6. Nếu yêu cầu reboot để nhận disk size mới, chuẩn bị maintenance, shutdown ứng dụng an toàn, reboot và kiểm tra lại.
7. Chỉ khi guest OS nhận đúng block device size mới tiếp tục tới partition/LVM/filesystem.

Lệnh `partprobe` hoặc reread partition table không giúp nếu **chính block device còn giữ size cũ**. Đồng thời, không nên phát lệnh ghi vào path sysfs rescan một cách mù vì controller, device path và driver khác nhau. Dùng hướng dẫn chính thức cho instance/image đang vận hành.

### 12.1. Khi disk đã tăng nhưng partition chưa

`lsblk` có thể báo disk 80G và partition 40G. Đây là tín hiệu để kiểm tra partition layout, vùng free space và có thể dùng `growpart` nếu đúng điều kiện. Không dùng lệnh rescan cloud disk thay cho việc mở partition.

### 12.2. Khi partition đã tăng nhưng df chưa tăng

`lsblk` cho thấy disk/partition 80G, còn `df -hT` vẫn hiển thị 40G. Đây là dấu hiệu filesystem chưa được mở hoặc đang mount nhầm nguồn. Dùng `findmnt` để xác định đúng filesystem và lệnh tương ứng, ví dụ `resize2fs` hoặc `xfs_growfs`.

### 12.3. Khi lệnh báo “no change” hoặc “data size unchanged”

Có thể vì đã mở trước đó, chưa có free space, partition không nằm cuối hoặc lệnh nhắm nhầm thiết bị. Không thử liên tiếp các lệnh chỉnh partition khác nhau trong production. Đọc output và sơ đồ `lsblk`/`parted -l` để xác định tầng chưa tăng.

## 13. Snapshot, backup và tính nhất quán dữ liệu

**Snapshot trước khi mở rộng** là biện pháp giảm rủi ro quan trọng, nhưng phải phân biệt:

- **Crash-consistent snapshot:** phản ánh trạng thái block như khi máy mất điện bất ngờ; filesystem/database có thể cần recovery khi restore.
- **Application-consistent backup/snapshot:** ứng dụng, database hoặc dịch vụ ghi được quiesce/checkpoint theo quy trình để bảo đảm tính nhất quán phù hợp hơn.
- **Backup độc lập:** có quy trình lưu trữ, khôi phục và retention riêng, không phụ thuộc vào một snapshot hoặc một account.
- **Restore test:** bằng chứng rằng bản sao có thể phục hồi dữ liệu thực tế, không chỉ có trạng thái “snapshot created”.

Với một data disk chứa tệp log tạm, snapshot crash-consistent có thể phù hợp với mức chấp nhận mất dữ liệu. Với storage chứa database tự quản trên ECS, cần đảm bảo cơ chế backup/database-aware phù hợp. Nếu ứng dụng sử dụng RDS, tuân theo backup/restore của RDS thay vì cố quiesce database managed bằng lệnh guest ECS.

### 13.1. Các điều cần ghi lại trước thay đổi

| Mục | Ví dụ dữ liệu cần lưu |
| --- | --- |
| Nhận diện | Region, ECS instance ID, disk ID, mountpoint |
| Cấu trúc | FSTYPE, device path, partition số mấy, PV/VG/LV |
| Dung lượng trước | Cloud disk size, partition size, filesystem total/avail |
| Backup | Snapshot ID, thời điểm, trạng thái, tính nhất quán |
| Dữ liệu | Kiểm tra checksum tập file đại diện, backup reference |
| Môi trường | OS/kernel, cloud-init/driver, mount options |
| An toàn | Maintenance window, application owner, rollback owner |
| Chỉ số | IOPS/latency, disk usage, error log trước khi thay |

### 13.2. Rollback khi việc mở rộng thất bại

Trong nhiều cấu hình, **không thể thu nhỏ cloud disk trực tiếp** trở về dung lượng trước; ngay cả filesystem hỗ trợ shrink cũng có điều kiện và rủi ro khác với grow. Vì vậy, rollback thường là:

1. Đánh giá mức độ lỗi và tránh ghi dữ liệu thêm nếu nghi ngờ hỏng filesystem.
2. Xác minh snapshot/backup sẵn sàng và phù hợp.
3. Tạo disk mới từ snapshot/backup theo quy trình dịch vụ, không ghi đè disk nguồn nếu chưa được phê duyệt.
4. Gắn/mount trên instance phục hồi, kiểm tra dữ liệu và ứng dụng.
5. Chuyển traffic/khôi phục service sau khi xác minh, rồi xử lý tài nguyên hỏng theo quy trình.

Một snapshot trước lúc tăng disk **không nhất thiết chứa dữ liệu mới ghi sau thời điểm đó**. Nếu muốn rollback production không mất dữ liệu, phải có chiến lược replication, log replay hoặc backup incremental phù hợp với nghiệp vụ.

## 14. Mở rộng mà giảm gián đoạn cho Spring Boot

Với ứng dụng Java chạy qua systemd/ALB, cân nhắc mức tác động:

- **Online disk/filesystem growth** trên layout được hỗ trợ có thể không cần dừng Java, nhưng vẫn phải backup và giám sát lỗi.
- Nếu cần stop/reboot, dùng ALB connection draining và quy trình giảm traffic trước khi thao tác.
- Log/traces, uploads và temp files có thể tiếp tục ghi trong lúc mở rộng; nếu disk đã 100%, cần dọn an toàn hoặc ngăn tăng trưởng trước để ứng dụng ổn định.
- DB connection và transaction chưa commit không được bảo đảm chỉ bằng thao tác storage; nếu reboot, chuẩn bị graceful shutdown.
- Nếu ECS là worker chạy job, cần checkpoint/retry và đảm bảo task không bị mất khi instance dừng.

Sơ đồ:

```mermaid
flowchart LR
    User["HTTP client"] --> ALB["ALB"]
    ALB --> ECS1["Spring Boot ECS A\n/ data disk đang mở"]
    ALB --> ECS2["Spring Boot ECS B\nphục vụ bình thường"]
    ECS1 --> Disk["Cloud disk"]
    ECS2 --> RDS[("RDS")]
    ECS1 --> RDS
    Ops["Operator"] --> Snap["Snapshot / Backup"]
    Snap --> Disk
    Ops --> Cloud["Expand in ECS Console"]
    Cloud --> Disk
```

Đây là sơ đồ logic, không phải mô tả rằng snapshot được thực thi sau khi đã thay disk. **Snapshot cần được tạo theo kế hoạch trước thao tác mở rộng**. Nếu phải downtime, tách ECS A khỏi pool sau khi drain và chỉ trả lại pool khi application readiness đã pass.

### 14.1. Spring Boot phát hiện disk gần đầy

Một ứng dụng ghi file nên đo và cảnh báo trước khi hết dung lượng. Java NIO có thể đọc tổng/khả dụng của filesystem chứa đường dẫn thực tế:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DiskCapacityCheck {
    public static void main(String[] args) throws IOException {
        Path dataPath = Path.of("/data");
        if (!Files.isDirectory(dataPath)) {
            throw new IllegalStateException("Data mountpoint missing");
        }

        FileStore store = Files.getFileStore(dataPath);
        long total = store.getTotalSpace();
        long usable = store.getUsableSpace();
        double usableRatio = total == 0
                ? 0.0
                : (double) usable / total;

        System.out.printf("Total bytes: %d%n", total);
        System.out.printf("Usable bytes: %d%n", usable);
        System.out.printf("Usable ratio: %.2f%%%n", usableRatio * 100);
    }
}
```

**Ý nghĩa:** đoạn mã hiển thị filesystem OS báo còn bao nhiêu byte mà process hiện tại có thể dùng. Nó không kiểm chứng cloud disk expansion đã chạy đúng hoặc bản backup có thể restore. Trong container, filesystem mà Java thấy có thể là overlay/quota/mount của container, khác đĩa ECS host; luôn xác định mountpoint thực tế trước khi đặt cảnh báo.

Spring Boot Actuator có thể hỗ trợ `DiskSpaceHealthIndicator` theo cấu hình và phiên bản; tuy nhiên health indicator không thay cho các metric xu hướng hoặc cảnh báo theo mức phần trăm sử dụng. Nếu liveness bị gắn trực tiếp với một điều kiện disk đang đầy, Kubernetes/auto-restart có thể tạo vòng lặp restart thay vì xử lý root cause; cân nhắc readiness/alert và policy vận hành riêng.

### 14.2. Ghi file an toàn khi cần thiết

Ứng dụng xử lý upload/ảnh:

1. Đặt file tạm và output vào mountpoint có dự phòng dung lượng.
2. Kiểm tra quota và giới hạn kích thước upload trước khi ghi.
3. Ghi tạm vào tên riêng, xác minh checksum/size, sau đó đổi tên atomic khi filesystem và ứng dụng cho phép.
4. Tránh dựa vào `File.getFreeSpace()` trước request như bảo đảm tuyệt đối: các process khác có thể tiêu thụ dung lượng ngay sau phép đo.
5. Với dữ liệu lâu dài, cân nhắc upload OSS thay vì tăng disk vô hạn.
6. Đặt retention/lifecycle cho file tạm, log, cache và artifacts cũ.

## 15. Tác động của capacity expansion tới hiệu năng

Tăng dung lượng **không đồng nghĩa IOPS và throughput tự động tăng ở mọi loại cloud disk**. Một số tier/dịch vụ có mối quan hệ giữa dung lượng và hiệu suất, có thể có giới hạn hoặc tùy chọn performance provisioning riêng; một số khác không tăng tương ứng. Phải xem tài liệu hiện hành của ESSD/cloud disk type và instance.

Giám sát:

| Metric | Vì sao cần |
| --- | --- |
| Filesystem used % / free bytes | Đủ headroom cho tăng trưởng và hoạt động tạm không? |
| Inode usage % | Nhiều file nhỏ có thể gây ENOSPC trước block capacity |
| Disk read/write IOPS | Tải I/O có bị sát giới hạn sau khi tăng không? |
| Throughput MB/s | Khối lượng file lớn, backup hoặc compaction |
| Latency p95/p99 | Java có đang chờ I/O khiến request chậm? |
| Queue depth / I/O wait | Bão hòa device, không chỉ thiếu capacity |
| Filesystem errors | Lỗi read-only remount, corruption hoặc I/O errors |
| Snapshot/backup health | Có khả năng khôi phục khi storage lỗi không? |
| Storage bill | Chi phí disk provisioned và snapshot phát sinh |

Đối với ứng dụng Java, quan sát đồng thời latency API, HikariCP/database metrics, garbage collection và filesystem latency. Đừng kết luận “disk đầy gây API chậm” nếu bottleneck thực là RDS/network hoặc Java heap.

### 15.1. Forecast dung lượng

Một dự báo sơ bộ:

```text
Dung lượng cần cấp ≈
    dữ liệu hiện có
  + tốc độ tăng/ngày × số ngày muốn đủ
  + không gian tạm cho deploy/compaction/backup
  + biên an toàn cho đỉnh lưu lượng
```

Ví dụ chỉ để luyện tính: 30 GiB dữ liệu hiện tại, tăng 1 GiB/ngày trong 30 ngày, cần 10 GiB tạm và 20 GiB biên → khoảng 90 GiB theo mô hình cộng đơn giản. Đây không phải quy tắc chọn mức disk chính thức: còn phải xem filesystem overhead, quota, kiểu dữ liệu, performance tier, chi phí và khả năng giảm tốc tăng trưởng.

**Chi phí:** trả cho disk size provisioned có thể tăng ngay cả khi filesystem chưa mở. Snapshot/backup, lưu lượng và disk loại khác có thể tính riêng. Khi xóa ECS, kiểm tra data disk, disk release policy, snapshot và image còn tồn tại để tránh phát sinh phí ngoài dự kiến.

## 16. Vận hành qua IaC và tự động hóa

Việc tăng dung lượng disk trên Alibaba Cloud có thể là thay đổi khai báo trong IaC, nhưng cập nhật thuộc tính disk size trong Terraform/ROS **không tự chứng minh** filesystem đã lớn. Cần quản lý hai lớp khác nhau:

1. **Hạ tầng:** disk ID, kích thước đích, loại, attachment, encryption và snapshot.
2. **Guest configuration:** thao tác partition/LVM/filesystem và validation.

Một pipeline an toàn nên:

- Khảo sát state hiện tại trước khi đề xuất thay đổi.
- Chặn thao tác shrink không được hỗ trợ và thay sai disk.
- Yêu cầu snapshot/backup phù hợp cho production.
- Áp thay đổi cloud disk và đợi task hoàn tất.
- Thu thập lại sơ đồ từ guest; chọn nhánh ext4/XFS/LVM đúng.
- Dừng khi dữ liệu thực tế khác giả định, không tiếp tục “best effort” bằng các lệnh phá layout.
- Áp bước mở rộng idempotent nếu công cụ/OS hỗ trợ.
- Kiểm tra `lsblk`, `findmnt`, `df` và ứng dụng.
- Lưu log, người phê duyệt, thời điểm, kích thước trước/sau và khả năng rollback.

Không chạy tự động `mkfs` trên một thiết bị đã có dữ liệu. Với nhiều instance Auto Scaling, tăng disk thủ công trên một ECS không đồng nghĩa launch template/image của instance mới đã được cập nhật. Phải kiểm tra đường provisioning để không tạo ra các máy mới với dung lượng cũ.

### 16.1. Tại sao không đặt mọi thứ trong user data?

Cloud-init/user data thường chạy trong quá trình khởi tạo ban đầu, không phải framework tự mở filesystem mỗi khi tăng disk. Một số image có module `growpart`/`resizefs` trong cloud-init để xử lý root partition ở boot theo cấu hình, nhưng hành vi đó phụ thuộc image, datasource và module frequency.

Nếu hệ thống đang chạy cần tăng disk, hãy dùng runbook/IaC/configuration management hoặc tác vụ vận hành được phê duyệt. Không kỳ vọng việc sửa user data rồi reboot tự động áp expansion trên mọi ECS.

## 17. Chẩn đoán lỗi và tình huống thường gặp

| Triệu chứng | Tầng nghi ngờ | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| ECS Console đã tăng size nhưng `lsblk` disk không đổi | Cloud/control plane, guest rescan | Xác minh disk ID, task status, driver, reboot/rescan được hỗ trợ |
| `lsblk` disk 80G, partition 40G | Partition | Xem layout, vùng trống liền kề, `growpart` đúng số partition |
| Partition 80G, `df` vẫn 40G | Filesystem | Xem FSTYPE; `resize2fs` cho ext4, `xfs_growfs` cho XFS |
| `growpart` báo no change | Layout/free space/đúng device | Kiểm tra partition cuối cùng, bảng partition và block size |
| `resize2fs` báo không đúng filesystem | Lệnh sai FSTYPE hoặc source | `findmnt`/`blkid`, chọn đúng tool |
| `xfs_growfs` báo mountpoint không hợp lệ | XFS chưa mount hoặc gọi sai path | `findmnt`, kiểm tra mount và source |
| LVM PV tăng nhưng `df` không đổi | LV/filesystem chưa tăng | `pvs`/`vgs`/`lvs`; mở LV rồi filesystem |
| `lvextend` báo không đủ free extents | VG không có free hoặc đang dùng nhầm VG | `vgs` và kiểm tra PV; dừng nếu layout khác giả định |
| `df` vẫn đầy dù đã mở rộng | Dữ liệu/log tiếp tục tăng, inode/quota, mount nhầm | `df -hT`, `df -i`, `du`, `findmnt`, `lsof +L1` |
| ECS reboot xong không boot | Boot/partition/system disk | Recovery theo snapshot, console và runbook OS |
| Java vẫn báo ENOSPC | App ghi vào filesystem khác, quota/container layer | Xác định path ghi thực sự và mountpoint của process |
| Windows Extend Volume bị vô hiệu | Không có contiguous unallocated, recovery partition hoặc disk type | Disk Management, `Get-PartitionSupportedSize`, lên kế hoạch riêng |
| NAS mount không tăng theo cloud disk | Sai loại lưu trữ | Xem NAS capacity/quota, không sửa partition client |
| Snapshot tạo được nhưng restore lỗi | Backup không nhất quán/không được test | Kiểm tra application-consistency và phục hồi thử |

### 17.1. Cách xử lý khi lệnh mở rộng thất bại giữa chừng

1. Ghi lại lệnh, output và thời gian; **không chạy một lệnh ghi khác để “thử may”**.
2. Kiểm tra lại đúng disk ID, device path, partition, PV/LV và FSTYPE.
3. Xác định tầng nào đã thành công: cloud disk, partition, LVM hay filesystem.
4. Đối chiếu kernel logs và trạng thái mount; nếu có lỗi I/O hoặc corruption, dừng ứng dụng ghi và chuyển sang quy trình bảo toàn dữ liệu.
5. Kiểm tra snapshot/backup và khả năng phục hồi.
6. Nếu kernel cần reboot để nhận partition table, thực hiện có kế hoạch sau khi đánh giá tính nhất quán.
7. Chỉ tiếp tục khi có đủ bằng chứng về layout và lệnh tiếp theo.

**Đừng dùng `fsck` hoặc `xfs_repair` trên filesystem đang mount để “sửa nhanh” sau khi resize.** Công cụ kiểm tra/sửa filesystem có điều kiện offline/backup riêng và có thể làm thay đổi dữ liệu.

## 18. Bài lab end-to-end trên data disk của ECS

**Mục tiêu:** mở rộng data disk lab từ 40 GiB lên 80 GiB; chứng minh disk/partition/filesystem được tăng đúng và dữ liệu giữ nguyên.

**Giả định:** bạn có quyền sử dụng ECS trong một Region lab, một data disk riêng chứa ext4 hoặc XFS, mạng quản trị an toàn và ngân sách thích hợp. Không thực hiện trên root disk production, RDS managed disk hoặc một NAS mount.

### 18.1. Trước khi mở rộng

1. Tạo/đính kèm một data disk theo hướng dẫn dịch vụ; tạo partition/filesystem bằng quy trình provisioning **chỉ trên disk trống của lab**. Ghi rõ disk ID ↔ device mapping.
2. Mount tại `/data`; xác minh `findmnt` và `lsblk`.
3. Tạo dữ liệu giả không nhạy cảm, ghi checksum:

```bash
# Chạy khi /data đã được mount đúng data disk lab.
printf 'order-service-lab-v1\n' | sudo tee /data/probe.txt >/dev/null
sha256sum /data/probe.txt

df -hT /data
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /data -o TARGET,SOURCE,FSTYPE
```

4. Tạo snapshot/backup theo khả năng ECS và xác nhận trạng thái hoàn tất. Ghi checkpoint, timestamp, disk ID, filesystem và layout.

### 18.2. Mở cloud disk

5. Trong Alibaba Cloud Console/API/IaC, tăng **đúng data disk** từ 40 GiB lên 80 GiB và chờ task thành công.
6. Trong ECS Linux, chạy `lsblk` để xác nhận disk hiển thị 80 GiB. Nếu chưa, xử lý guest rescan/reboot theo đúng hướng dẫn OS; chưa chạy lệnh mở filesystem.

### 18.3. Chọn đúng một nhánh

| Cấu trúc lab | Thao tác tiếp theo |
| --- | --- |
| `/dev/vdb1` ext4, không LVM | `growpart /dev/vdb 1` → `resize2fs /dev/vdb1` |
| `/dev/vdb1` XFS, không LVM | `growpart /dev/vdb 1` → `xfs_growfs /data` |
| LVM trên `/dev/vdb1` | `growpart` → `pvresize` → `lvextend` → mở filesystem đúng loại |
| ext4/XFS trực tiếp trên whole disk | Mở filesystem tương ứng, **không** grow partition |

Không chạy tất cả nhánh. Mỗi lệnh cần được đối chiếu với kết quả `lsblk`, `findmnt`, `pvs` trước khi thực hiện.

### 18.4. Xác minh sau mở rộng

```bash
# Dung lượng và mount
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
df -hT /data
df -i /data
findmnt -T /data

# Tính nguyên vẹn file trước/sau
sha256sum /data/probe.txt

# Ghi đọc một file test nhỏ, không chiếm dung lượng lớn
printf 'storage-expanded\n' | sudo tee /data/post-expand.txt >/dev/null
cat /data/post-expand.txt
```

**Tiêu chí PASS:**

- Cloud disk trong Console và guest block device đã tăng như dự kiến.
- Nếu có partition/PV/LV, từng tầng cần thiết đã tăng và được xác nhận.
- `df -hT /data` thể hiện filesystem lớn hơn mức trước; không bắt buộc đúng 80 GiB tuyệt đối.
- SHA-256 của `probe.txt` **không đổi**.
- File `post-expand.txt` ghi/đọc thành công, permissions được giữ phù hợp.
- Kernel/log không xuất hiện I/O error mới.
- Spring Boot có thể đọc/ghi path cần thiết nếu bài lab có ứng dụng.
- Snapshot/backup trước thay đổi và biên bản kết quả đã được ghi lại.

### 18.5. Cleanup và chi phí

Nếu đây là môi trường thử nghiệm, sau khi xác minh và lưu bằng chứng:

- Dừng app/instance lab và tháo/xóa data disk theo chính sách khi không còn dùng.
- Xem các snapshot, disk còn sót, image, monitoring/log và EIP/NAT/compute khác có đang tính phí không.
- Không xóa snapshot phục vụ yêu cầu backup của tổ chức nếu chưa được phê duyệt.
- Kiểm tra hóa đơn/budget hoặc bảng cost breakdown cho disk size sau expansion.

## 19. Checklist production trước khi thay đổi

- [ ] Xác định đúng **Region, ECS instance ID, cloud disk ID, mountpoint**.
- [ ] Đo đúng nguồn gây ENOSPC: block, inode, quota, deleted file, read-only hay lỗi ứng dụng.
- [ ] Xác nhận loại disk, giới hạn expansion, điều kiện online/offline và billing.
- [ ] Có snapshot/backup phù hợp; đã kiểm tra restore và nhất quán dữ liệu khi cần.
- [ ] Đọc `lsblk`, `findmnt`, `blkid`, `pvs/vgs/lvs` (nếu có), partition layout.
- [ ] Biết rõ filesystem ext4/XFS/NTFS hay công nghệ khác.
- [ ] Không có partition/RAID/LUKS/multipath ngoài phạm vi runbook mẫu.
- [ ] Có maintenance window, cách drain Spring Boot/worker và đường truy cập phục hồi.
- [ ] Người thực hiện có quyền RAM đúng phạm vi, không dùng AccessKey root để thao tác thường ngày.
- [ ] Lệnh guest có kiểm soát và chỉ nhắm đúng disk/partition/LV đã xác minh.
- [ ] Có tiêu chí dừng khi layout/output bất thường.
- [ ] Sau mở rộng đã kiểm tra block device, partition, LV, filesystem, checksum và app health.
- [ ] Monitoring disk/inodes/IOPS/latency/chi phí đã cập nhật threshold theo size mới.
- [ ] Với Auto Scaling, template/image/provisioning của máy **mới** cũng có sizing đúng.
- [ ] Có biên bản thay đổi, owner, snapshot ID, trạng thái hậu kiểm và phương án rollback.

## 20. Câu hỏi tự kiểm tra

1. Vì sao tăng cloud disk từ 40 lên 80 GiB chưa chắc làm `df -h` tăng?
2. `lsblk` và `df -hT` kiểm tra những tầng nào? `findmnt` giúp điều gì?
3. Khi nào dùng `growpart` và khi nào không được dùng?
4. Với ext4 trên `/dev/vdb1`, thứ tự các bước sau cloud expansion là gì?
5. Với XFS mount `/data`, vì sao dùng `xfs_growfs /data` chứ không phải `resize2fs`?
6. Nếu disk chứa LVM, ba thao tác `pvresize`, `lvextend` và filesystem grow giải quyết những tầng nào?
7. `lvextend -l +100%FREE` có làm tăng đúng phần dung lượng cloud disk vừa thêm không? Vì sao?
8. Khi nào `df -i` quan trọng hơn `df -h`?
9. Vì sao snapshot trước mở rộng chưa đủ để bảo đảm database/application-consistent recovery?
10. Nếu Windows volume không thể Extend do recovery partition nằm sau, bạn nên xử lý thế nào?
11. Tại sao không dùng lệnh `mkfs` sau khi tăng một disk đang có dữ liệu?
12. Vì sao online expansion không đồng nghĩa zero risk hoặc zero maintenance?
13. Nếu Spring Boot ghi vào container overlay filesystem, tăng data disk host có giải quyết vấn đề không?
14. Khi nào nên chuyển dữ liệu sang OSS/NAS thay vì tiếp tục tăng disk ECS?
15. Nếu disk đã tăng nhưng application vẫn bị `No space left on device`, quy trình điều tra ra sao?
16. Tại sao cần cập nhật Auto Scaling launch template khi bạn mới chỉ mở disk thủ công trên một ECS?
17. Việc tăng dung lượng có mặc định tăng IOPS/throughput cho mọi loại ESSD/cloud disk không?
18. Thông tin nào cần lưu để rollback hoặc phục hồi dữ liệu sau thao tác lỗi?

## 21. Bài tập thiết kế tình huống thực tế

**Đề bài:** `order-service` Spring Boot trên ECS dùng cloud data disk cho log và tệp tạm, hiện `/data` 87% đầy. Mỗi ngày tăng 1,5 GiB; nhóm muốn đủ sức chịu tải trong 30 ngày. Dữ liệu giao dịch thật nằm ở RDS, ảnh sản phẩm ở OSS. ECS được tạo bởi Auto Scaling, filesystem XFS trên `/dev/vdb1`, không dùng LVM.

Hãy trình bày:

1. Số liệu cần kiểm tra để xác nhận dung lượng thực sự thiếu (block/inode/quota/log retention).
2. Dự báo size cần cấp, headroom cho đỉnh tải và giới hạn chi phí/hiệu năng.
3. Sơ đồ mapping disk ID → `/dev/vdb` → `/dev/vdb1` → XFS → `/data`.
4. Các bước snapshot/backup, expand cloud disk, xác nhận guest disk, `growpart`, `xfs_growfs`.
5. Kế hoạch ALB drain hoặc thao tác online phù hợp với khả năng kiểm chứng của môi trường.
6. Biên bản kiểm tra `lsblk`/`df`/checksum/Java health trước và sau.
7. Phương án nếu growpart thất bại vì partition cản trở hoặc OS chưa nhận size mới.
8. Thay đổi cấu hình Auto Scaling để instance mới có disk size đúng.
9. Cách phát hiện quá tải I/O và cảnh báo disk/inode dùng trên CloudMonitor/SLS hoặc agent phù hợp.
10. Quyết định dọn log/tệp tạm hay đưa object lâu dài lên OSS để giảm nhu cầu mở disk.

**Tiêu chí đạt:** không thao tác nhầm thiết bị, không dùng `mkfs` để mở rộng, chọn đúng XFS, có backup phục hồi được, giải thích rõ hai pha cloud/guest, chứng minh dữ liệu còn nguyên và cập nhật provisioning/chi phí.

## 22. Tài liệu cần đối chiếu khi triển khai thật

Khi thao tác trên tài khoản Alibaba Cloud thực, cần tra cứu tài liệu **đúng disk type, instance, image và Region**:

- **Alibaba Cloud ECS — Expand cloud disks:** giới hạn dung lượng, điều kiện thao tác, system disk/data disk, trạng thái instance, online expansion, thay đổi billing.
- **Alibaba Cloud ECS — Extend partitions and filesystems:** hướng dẫn theo Linux distro, ext4/XFS, LVM và Windows version.
- **Alibaba Cloud Cloud Disk Snapshots / Backup:** tính nhất quán, snapshot/restore, disk cloning và khả năng phục hồi.
- **Alibaba Cloud Block Storage performance:** ESSD/disk tier, performance provisioning, IOPS/throughput/latency và hạn mức theo size.
- **Alibaba Cloud NAS / OSS:** khác biệt managed filesystem với object storage, quota/capacity và chi phí.
- **Alibaba Cloud Auto Scaling / ROS / Terraform provider:** cấu hình disk cho instance mới, thay đổi khai báo và hậu kiểm guest.
- **Alibaba Cloud CloudMonitor / Simple Log Service:** metric disk, cảnh báo, log hệ điều hành và chi phí quan sát.
- **Linux ext4 / XFS / LVM / util-linux và Windows Storage:** cú pháp thực tế của `growpart`, `resize2fs`, `xfs_growfs`, `pvresize`, `lvextend`, `Resize-Partition` và giới hạn online.

**Nguyên tắc cuối cùng:** tăng **cloud disk** là thay đổi hạ tầng; tăng **partition/LVM/filesystem** là thay đổi cách hệ điều hành sử dụng không gian đó. Chỉ khi kiểm tra được **tất cả tầng liên quan và dữ liệu ứng dụng**, thao tác mở rộng mới được coi là hoàn tất.
