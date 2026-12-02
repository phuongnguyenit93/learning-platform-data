# Phân biệt block storage, file storage và object storage

Khi triển khai một ứng dụng trên Alibaba Cloud, câu hỏi “dữ liệu nên đặt ở đâu?” không thể trả lời chỉ bằng dung lượng cần mua. Một máy chủ **ECS** cần đĩa để khởi động hệ điều hành và chạy cơ sở dữ liệu; nhiều ECS/Pod có thể cần **thư mục dùng chung**; còn ảnh sản phẩm, tài liệu tải lên, video và bản sao lưu thường cần được truy cập qua **API và URL** từ nhiều dịch vụ. Những nhu cầu này tương ứng với ba mô hình cơ bản: **block storage**, **file storage** và **object storage**.

Trên Alibaba Cloud, các dịch vụ tiêu biểu gồm **Elastic Block Storage (EBS)** với cloud disks như **Enterprise SSD (ESSD)**, **File Storage NAS** (và **Cloud Parallel File Storage — CPFS** cho workload đặc thù), cùng **Object Storage Service (OSS)**. Các loại storage không phải ba lựa chọn thay thế tương đương. Chúng khác nhau ở **giao diện truy cập**, **đơn vị dữ liệu**, **tính nhất quán và chia sẻ**, **độ trễ**, **giới hạn triển khai**, **bảo vệ dữ liệu** và **cách tính phí**.

Bài này thuộc chương **Lưu trữ khối và tệp** của module **CLOUD_PROVIDERS_ALIBABA**, nơi người học xây dựng ứng dụng Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Ví dụ xuyên suốt sử dụng backend thương mại điện tử: **PostgreSQL trên ECS**, **hai máy xử lý tài liệu dùng chung**, và **ảnh sản phẩm phục vụ qua OSS/CDN**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa block, file và object storage từ **góc nhìn ứng dụng**: đọc/ghi block device, gọi hệ thống file POSIX/SMB và thao tác REST/SDK trên object.
2. Phân biệt các sản phẩm **EBS/ESSD**, **NAS/CPFS** và **OSS** của Alibaba Cloud, nêu điểm mạnh và giới hạn thực tế.
3. Chọn storage dựa trên workload: hệ điều hành, cơ sở dữ liệu, chia sẻ file, container PV, upload người dùng, static assets và lưu trữ dài hạn.
4. Giải thích vì sao **EBS multi-attach không tự trở thành shared file system** và vì sao OSS không phải file system POSIX thông thường.
5. So sánh **IOPS, throughput, latency, concurrency, durability, availability, RPO/RTO** mà không đánh đồng các khái niệm.
6. Thiết kế RAM, VPC, mount target, quyền file, bucket policy, encryption, backup và lifecycle đúng ranh giới.
7. Lập bảng chi phí tổng thể gồm capacity, performance, snapshot/backup, request, retrieval, traffic và dịch vụ vận hành.
8. Xác minh loại storage đang dùng qua một bài lab **không phá dữ liệu**, đề xuất phương án migration và kiểm tra sau triển khai.

## 2. Bản chất ba mô hình lưu trữ

### 2.1. Block storage: các khối byte của một ổ đĩa

Block storage xuất hiện trước hệ điều hành như một **thiết bị lưu trữ** gồm các block dữ liệu có thể định địa chỉ. Hệ điều hành hoặc phần mềm sử dụng đĩa tự quyết định cấu trúc dữ liệu bên trên: partition, filesystem như `ext4`, `XFS`, `NTFS`, hoặc cấu trúc block chuyên biệt của database.

Một đĩa EBS được gắn vào ECS có thể xuất hiện trong Linux dưới tên thiết bị như `/dev/vdb` hoặc `/dev/nvme...`, tùy instance/driver. Nếu là đĩa mới, người quản trị phải **khởi tạo partition/filesystem nếu cần**, mount và thiết lập cơ chế bảo vệ dữ liệu phù hợp.

**Ứng dụng thường không giao tiếp trực tiếp với raw block**: nó ghi file qua filesystem hoặc database engine, còn filesystem/database engine ánh xạ thao tác thành block I/O.

### 2.2. File storage: namespace thư mục và file chia sẻ

File storage cung cấp **hệ thống file** với đường dẫn như `/shared/reports/2026-11.csv`, thư mục, thuộc tính, quyền và các thao tác mở/đọc/ghi/đổi tên. Một client có thể mount filesystem qua **NFS** trên Linux hoặc **SMB** trên Windows.

Với **File Storage NAS**, nhiều ECS hoặc Pod ACK có thể sử dụng chung một thư mục từ dịch vụ được quản lý. Đội ứng dụng không phải tự xây dựng một NFS server trên ECS để chia sẻ dữ liệu.

Vì client khác nhau có thể cùng cập nhật file, cần quan tâm đến **file locking, quyền, metadata, cache coherence và ứng dụng xử lý ghi đồng thời**. Mount thành công không có nghĩa hai tiến trình ghi cùng file luôn cho ra kết quả mong muốn.

### 2.3. Object storage: API theo bucket và key

Object storage quản lý các **object** trong **bucket**. Một object gồm **key**, dữ liệu và metadata; client sử dụng **REST API, SDK hoặc công cụ chuyên dụng** để PUT/GET/DELETE/LIST.

Ví dụ bucket `shop-assets-lab` chứa object key `products/2026/item-101.webp`. Dấu `/` trong key chỉ làm nó **trông giống đường dẫn thư mục**; OSS không có cây thư mục POSIX nguyên bản như NAS.

Đối tượng thường được cập nhật theo thao tác object-level: tải lên phiên bản mới hoặc thay object. Đừng giả định có thể sửa ngẫu nhiên 4 KiB giữa một object giống thao tác viết block, hay dùng `rename()`/`flock()` với semantics như local filesystem. OSS có các API nâng cao như **multipart upload, ranged GET, appendable objects** theo điều kiện, nhưng chúng **không biến OSS thành POSIX file storage**.

### 2.4. Hình dung bằng sơ đồ

~~~mermaid
flowchart TB
  APP["Ứng dụng ECS / ACK / Serverless"]
  APP -->|"mount block device"| EB["EBS / ESSD"]
  APP -->|"NFS hoặc SMB"| NAS["NAS / CPFS"]
  APP -->|"HTTPS REST / SDK"| OSS["OSS bucket"]
  EB --> FS["Filesystem của OS hoặc database engine"]
  NAS --> NF["File + directory + permissions"]
  OSS --> OB["Object key + data + metadata"]
  FS --> A["File local / database pages"]
  NF --> B["File dùng chung nhiều client"]
  OB --> C["Asset / backup / data lake"]
~~~

## 3. Bảng so sánh nhanh EBS, NAS và OSS

| Tiêu chí | Block — EBS/ESSD | File — NAS/CPFS | Object — OSS |
|---|---|---|---|
| **Đơn vị logic** | Block device / volume | File và directory | Object trong bucket |
| **Ứng dụng truy cập** | Thông qua OS/filesystem/database sau khi attach | Mount NFS/SMB hoặc protocol tương ứng | REST API, SDK, CLI, HTTPS |
| **Namespace** | Do OS tạo, ví dụ filesystem local | Cây thư mục dùng chung | Bucket + object key, thư mục mô phỏng bằng prefix |
| **Đọc/ghi ngẫu nhiên** | Tốt, phù hợp database block I/O | Hỗ trợ file update/random I/O theo protocol | Không phải raw random-write filesystem; thao tác theo object/API |
| **Độ trễ đặc trưng** | Thường thấp, microsecond/millisecond tùy disk/ECS | Thường theo đường mạng/protocol, cần đo | API/HTTP và network; không tối ưu như raw block I/O |
| **Nhiều máy cùng dùng** | Mặc định gắn một ECS; multi-attach là tính năng có điều kiện | Thiết kế để nhiều client cùng mount | Nhiều client độc lập gọi API |
| **Đồng bộ ghi cùng dữ liệu** | Do filesystem/database/cluster software quản lý | File locking và semantics của NFS/SMB; app vẫn phải phối hợp | Điều kiện ghi/versioning ở mức object; app xử lý xung đột |
| **Phạm vi mạng** | Attach với ECS, thường cùng zone; có ngoại lệ regional disk | Mount target trong VPC, có thể mở rộng qua connectivity được hỗ trợ | Endpoint vùng qua mạng nội bộ/public tùy cấu hình |
| **Quy mô điển hình** | Volume GiB–TiB; quota và performance theo loại disk | Filesystem dùng chung, mở rộng theo loại NAS/CPFS | Quy mô object rất lớn, bucket và request API |
| **Quản trị quyền** | RAM tạo/attach disk + quyền OS/filesystem | RAM quản trị NAS + permission group + POSIX/SMB ACL | RAM/bucket policy/ACL + STS/signature |
| **Chi phí chính** | Dung lượng đĩa, IOPS/AutoPL, snapshot | Dung lượng/class, backup và khả năng/performance theo sản phẩm | GB lưu trữ/class, request, retrieval, traffic, replication |
| **Ví dụ tốt** | OS disk, database trên ECS, transaction logs | Shared workspace, user home, file chung cho ACK | Ảnh/video, data lake, object backup, static content |

Đây là **bảng kiến trúc** chứ không phải cam kết một mức hiệu năng cố định. Bên trong mỗi loại đều có nhiều tier; **EBS cloud disk khác ECS local disk**, **General-purpose NAS khác CPFS**, **OSS Standard khác Archive/Cold Archive**.

**Mẹo chọn nhanh:** nếu ứng dụng đòi hỏi **device/filesystem local và I/O dữ liệu dạng database page**, bắt đầu với EBS; nếu ứng dụng cần **thư mục chia sẻ có semantics file**, cân nhắc NAS/CPFS; nếu dữ liệu là **đối tượng độc lập được quản lý bằng API và phiên bản**, cân nhắc OSS.

## 4. Block storage trên Alibaba Cloud: EBS và ESSD

### 4.1. System disk, data disk và local disk

Trong ECS:

- **System disk** lưu OS và các file khởi động instance.
- **Data disk** chứa dữ liệu ứng dụng, database hoặc volume cần tách khỏi OS.
- **Elastic Block Storage (EBS)** là nhóm cloud disks có thể gắn vào ECS.
- **Local disks** thuộc một số ECS instance family và gắn với vòng đời/phần cứng của máy; không mặc định có độ bền và khả năng tách rời như cloud disk.

**Không lấy “ổ cứng” đồng nghĩa với EBS.** Nếu workload lưu dữ liệu quan trọng trên local disk, phải xem chính sách bảo vệ và mô hình phục hồi khác cloud disk. Với database production, có thể chọn dịch vụ managed **ApsaraDB RDS** thay vì tự quản trị database trên ECS/EBS.

### 4.2. Các dòng cloud disk

**Enterprise SSD (ESSD)** là dòng cloud disk hiệu năng cao. Một số biến thể và tiêu chí:

| Dòng/khả năng | Điểm chính | Khi cần xem xét |
|---|---|---|
| **ESSD PL0–PL3** | Performance level khác nhau, IOPS/throughput tối đa khác nhau | Chọn khi đã biết tải I/O, cỡ đĩa và hỗ trợ ECS/zone |
| **ESSD AutoPL** | Có baseline, provisioned performance và burst theo cấu hình | Cần tinh chỉnh IOPS độc lập dung lượng hoặc xử lý I/O đột biến |
| **ESSD Entry / legacy SSD / Ultra Disk** | Các tier giá/hiệu năng và giới hạn khác nhau | Lab, môi trường ít I/O hoặc workload cũ; xác minh còn hỗ trợ |
| **Regional/zone-redundant ESSD** | Một số sản phẩm hỗ trợ khả năng phân bố khác zonal disk thông thường | Cần RPO/RTO và kiến trúc multi-zone theo tính năng |
| **Elastic ephemeral/local disk** | Có semantics và vòng đời riêng, tối ưu một số loại tải | Dữ liệu tạm/cache, phải đánh giá rủi ro mất dữ liệu |

Theo tài liệu ESSD, **PL cao hơn có mức IOPS/throughput tối đa cao hơn**, nhưng IOPS thực còn bị giới hạn bởi capacity, disk specification, instance family, kích thước I/O và tầng OS/application. Không cam kết `PL3` luôn nhanh hơn một ứng dụng chỉ cần vài trăm IOPS.

**Điểm quan trọng của AutoPL:** dịch vụ có thể tính **phí capacity**, **provisioned IOPS** và **burst performance** riêng. Muốn tối ưu chi phí cần đo baseline IOPS, peak và thời gian burst, không chỉ nhìn kích thước disk.

### 4.3. Attach, filesystem, mount và lifecycle

Luồng điển hình cho **một data disk mới**:

~~~mermaid
flowchart LR
  C["Tạo EBS data disk trong zone phù hợp"] --> A["Attach vào ECS"]
  A --> D["ECS thấy block device"]
  D --> I["Chỉ khi disk mới: khởi tạo partition/filesystem"]
  I --> M["Mount vào /data"]
  M --> W["Ứng dụng đọc/ghi file hoặc database"]
  W --> S["Backup/snapshot, monitoring và kiểm thử restore"]
~~~

**Cảnh báo mất dữ liệu:** các lệnh `mkfs`, `parted`, `wipefs`, `dd` hoặc định dạng trong Console có thể **xóa dữ liệu không phục hồi được**. Không được chạy chỉ vì thấy thiết bị xuất hiện; phải xác minh disk ID, loại disk, trạng thái dữ liệu và xác nhận đúng là đĩa trống.

### 4.4. Giới hạn zone và multi-attach

Phần lớn cloud disk thông thường chỉ được attach vào ECS trong **cùng zone**, trừ các dòng regional/zone-redundant hỗ trợ khác. Đừng giả định chuyển ECS sang zone khác rồi attach lại cùng disk sẽ luôn thành công. Cần lập kế hoạch snapshot/backup, copy hoặc storage type hỗ trợ theo kiến trúc DR.

**Mặc định một EBS data disk attach với một ECS.** Alibaba Cloud có tính năng **multi-attach** cho một số **ESSD, ESSD AutoPL, Regional ESSD**, với yêu cầu instance hỗ trợ **NVMe**, loại data disk/region phù hợp và giới hạn số ECS. Theo tài liệu năm 2026, số máy tối đa của tính năng này có thể là **16**, tùy điều kiện.

**Multi-attach không có nghĩa dùng ngay `ext4`/`XFS` từ nhiều ECS cùng lúc.** Các filesystem đơn máy không tự đồng bộ metadata/cache giữa các OS. Nếu cho hai ECS mount read-write cùng một volume ext4, có nguy cơ **corruption nghiêm trọng**. Cần **cluster-aware filesystem** như GFS2/OCFS2 hoặc hệ thống cluster/database chuyên dụng được triển khai đúng; nếu nhu cầu chỉ là thư mục dùng chung, **NAS thường đơn giản hơn**.

### 4.5. Snapshot và backup của EBS

**Cloud disk snapshot** lưu trạng thái dữ liệu tại một thời điểm, hỗ trợ phục hồi/copy/tạo disk mới theo sản phẩm. Tuy nhiên:

- Snapshot chạy khi database đang ghi có thể chỉ **crash-consistent**; backup **application-consistent** cần phối hợp database/filesystem, flush/quiesce hoặc công cụ backup.
- Đĩa đang gắn với ECS khi snapshot không thay thế **backup ở mức ứng dụng** hay kiểm thử phục hồi.
- **Snapshot không đồng nghĩa tự động có DR đa region**; phải kiểm tra nơi lưu/copy, chính sách backup và quyền khôi phục.
- Xóa instance và xóa disk có thể ảnh hưởng snapshot theo policy, vì vậy phải kiểm tra cờ **Release Disk with Instance** và **Delete Automatic Snapshots While Releasing Disk**.

Với database quan trọng, cần mô hình **PITR, replication, backup kiểm tra restore** và theo dõi RPO/RTO; một snapshot đĩa đơn lẻ chưa đảm bảo khả năng khôi phục nhất quán ứng dụng.

## 5. File storage: Apsara File Storage NAS

### 5.1. NAS làm việc với file/directory

**File Storage NAS** là filesystem phân tán được quản lý, truy cập thông qua **NFS và/hoặc SMB** tùy loại file system. Một ECS Linux có thể mount NAS vào `/mnt/shared`; hai ECS khác zone có thể truy cập cùng dữ liệu nếu network/mount target và loại NAS hỗ trợ.

~~~mermaid
flowchart LR
    A["ECS A / ACK Pod A"] -->|"NFS / SMB"| MT["NAS Mount Target trong VPC"]
    B["ECS B / ACK Pod B"] -->|"NFS / SMB"| MT
    MT --> N["NAS File System"]
    N --> F["/projects/report.csv"]
~~~

So với tự dựng **NFS server trên ECS**, NAS giúp giảm công việc vận hành storage server, sao chép dữ liệu và tăng capacity. Nhưng nhóm vẫn quản lý mount target, permission group, OS permissions, quota, backup, latency và kiểm soát truy cập.

### 5.2. Mount target, permission group và quyền file

Để dùng NAS với ECS, thường cần:

1. Tạo NAS file system ở region/type phù hợp.
2. Tạo **mount target** gắn VPC/VSwitch theo yêu cầu dịch vụ.
3. Cấu hình **permission group** cho CIDR/IP client được phép mount.
4. Đảm bảo VPC connectivity/security group/network ACL và port/protocol phù hợp.
5. Mount trên ECS/ACK theo **NFS** hoặc **SMB** và kiểm tra quyền file thực tế.

**RAM policy cho phép tạo NAS không tự cấp quyền đọc file từ Linux.** Quyền truy cập gồm ít nhất **lớp quản trị cloud**, **quyền mạng tại mount target**, **filesystem permissions/ACL** và đặc tính credential của giao thức.

Với NFS, UID/GID và mount options có thể ảnh hưởng quyền đọc ghi. Với SMB, có thể cần danh tính/ACL theo mô hình NAS. Một máy trong subnet có quyền mount chưa chắc người dùng ứng dụng bên trong máy có quyền sửa mọi file.

### 5.3. NFS/SMB là hợp đồng truy cập, không phải HTTP

Ứng dụng POSIX có thể dùng:

~~~python
from pathlib import Path

# Chỉ là ví dụ minh họa: đường dẫn này phải là NAS đã mount hợp lệ.
shared = Path("/mnt/shared/reports/daily.csv")

# Giả sử file đã được tạo và phân quyền đọc.
content = shared.read_text(encoding="utf-8")
print("Số ký tự:", len(content))
~~~

Mã ứng dụng có thể giống thao tác file local, nhưng latency, throughput và semantics concurrency chịu ảnh hưởng mạng NFS/SMB. Cần xử lý timeout, mount stale, retry, locking và nhiều writers một cách rõ ràng.

**Không xem phép rename/append đồng thời từ nhiều client là luôn atomic theo mọi giao thức, phiên bản và môi trường**. Khi cần bảo đảm nghiệp vụ mạnh, hãy thiết kế lock/idempotency/transaction hoặc dữ liệu có hệ thống quản lý chuyên dụng.

### 5.4. Phân loại NAS và CPFS

Alibaba Cloud có **General-purpose NAS** với nhiều class/tier, **Extreme NAS** và các lựa chọn theo region/phiên bản sản phẩm. **Cloud Parallel File Storage (CPFS)** là filesystem song song hiệu năng cao, phục vụ HPC/AI training, media rendering, dữ liệu khoa học và nhiều máy đồng thời.

| Loại | Tình huống phù hợp | Không nên suy diễn |
|---|---|---|
| **General-purpose NAS** | File chia sẻ ECS/ACK, user home, CMS, CI/CD, logs hoặc workspace | Không mặc định thay EBS cho mọi transactional database |
| **Extreme NAS** | Workload file latency/performance cao theo product tier | Không mặc định có cùng phạm vi mount/multi-zone như mọi NAS |
| **CPFS** | HPC/AI với thông lượng, IOPS và nhiều node/file | Không mặc định rẻ hoặc triển khai giống General-purpose NAS |
| **OSS** | Object/data lake và asset truy cập API | Không có semantics filesystem khi chỉ gọi REST |

Một số mode CPFS có **POSIX client** hoặc **NFS protocol service**; hỗ trợ ACK CSI/PV/PVC và loại kiến trúc/zone phụ thuộc edition. Khi chọn CPFS, phải đọc đúng **edition/region/client protocol** để tránh nhầm lẫn.

### 5.5. NAS và chi phí file dùng chung

NAS có thể dùng billing theo dung lượng sử dụng hoặc các đơn vị/nhóm phí khác tùy tier, backup, transfer và chương trình mua trước. Đừng suy ra phí NAS bằng `số ECS × dung lượng filesystem` như thể mỗi máy giữ một bản sao: filesystem NAS là nguồn dữ liệu chia sẻ. Ngược lại, cũng không thể bỏ qua phí kết nối liên VPC/region, backup hoặc performance class.

Nếu dữ liệu ít thay đổi và được chia sẻ chủ yếu cho download, **OSS** có thể kinh tế hơn trong một số kịch bản; nhưng phải tính cả chi phí sửa code từ POSIX sang API và số request.

## 6. Object storage: Alibaba Cloud OSS

### 6.1. Bucket, object, key và prefix

Một **bucket** chứa các **object**. Mỗi object gồm dữ liệu, metadata và **key** duy nhất trong bucket.

~~~text
Bucket: shop-assets-lab
  Object key: products/2026/item-101.webp
  Object key: products/2026/item-102.webp
  Object key: invoices/2026/11/INV-001.pdf
  Object key: backups/db/2026-11-29.dump.gz
~~~

Dù các key chứa dấu `/`, đó là **prefix** chứ không nhất thiết có directory thực theo filesystem. Thao tác “đổi tên thư mục” của hàng triệu object không tương đương một lệnh `mv` atomic: có thể cần copy/delete hàng loạt, ảnh hưởng cost và tính nhất quán theo ứng dụng.

OSS cung cấp **RESTful API** và SDK. Theo tài liệu OSS 2026, các object operation tuân theo tính **atomic** và **strong consistency** theo quy định của dịch vụ; cần phân biệt điều này với giao dịch đa object hay file lock. **Strong consistency không tạo transaction đa file tự động**.

### 6.2. Đường đọc/ghi từ ứng dụng

~~~mermaid
sequenceDiagram
    participant App as Backend ECS/ACK
    participant IAM as RAM/STS
    participant OSS as OSS bucket
    participant CDN as CDN (nếu dùng)
    participant User as Client
    App->>IAM: Lấy temporary credentials qua instance role / RRSA
    IAM-->>App: STS credentials
    App->>OSS: PutObject(products/item-101.webp)
    OSS-->>App: Success + object metadata
    User->>CDN: GET /products/item-101.webp
    CDN->>OSS: Fetch khi cache MISS và được cấp quyền
    OSS-->>CDN: Object bytes
    CDN-->>User: Response đã cache
~~~

**Khuyến nghị:** backend gọi OSS bằng **RAM role + STS**, hoặc cấp **presigned URL** hạn chế thời gian/phạm vi cho client khi ứng dụng cần upload/download trực tiếp. Không nhúng AccessKey Secret vào APK, JavaScript, frontend hoặc image container.

### 6.3. Ghi đối tượng và cập nhật dữ liệu

Một object có thể được tải lên hoặc ghi đè theo API. Khi ứng dụng yêu cầu:

- **Lưu ảnh mới:** đặt key mới hoặc versioned key.
- **Giữ lịch sử tài liệu:** bật **versioning** theo nhu cầu và chính sách chi phí.
- **Truy cập một đoạn của file:** dùng HTTP `Range`/OSS ranged GET nếu phù hợp.
- **Tải file lớn:** dùng **multipart upload**, quản lý incomplete uploads theo lifecycle.
- **Tối ưu upload camera/log append:** xem xét chế độ **appendable object** theo API/hạn chế sản phẩm, không suy ra mọi object có thể append.
- **Hạn chế ghi đè do race:** dùng conditional request/ETag/version ID và cơ chế ứng dụng được hỗ trợ.

Không nên xem OSS là volume cho SQLite/PostgreSQL trực tiếp qua FUSE khi cần POSIX locks, fsync và random writes chắc chắn. **ossfs/FUSE** hoặc gateway có thể giúp truy cập dạng path trong một số kịch bản nhưng có giới hạn về API semantics, hiệu năng và độ nhất quán filesystem; phải đọc tài liệu cụ thể.

### 6.4. Các storage class của OSS

Ví dụ các nhóm class cần phân biệt:

| Class/nhóm | Mức truy cập | Điều cần tính thêm |
|---|---|---|
| **Standard** | Dữ liệu truy cập thường xuyên, asset website, ứng dụng | Capacity, requests, egress |
| **Infrequent Access (IA)** | Ít truy cập nhưng vẫn cần lấy tương đối nhanh | Retrieval fee, minimum duration và minimum object size nếu áp dụng |
| **Archive** | Dữ liệu lưu lâu, truy cập ít | Restore/retrieval time, phí và thời hạn lưu |
| **Cold Archive** | Lưu trữ lạnh sâu hơn | Độ trễ phục hồi, phí retrieval/minimum duration |
| **Deep Cold Archive** | Lưu lâu dài, ít truy cập nhất | Phục hồi chậm và chi phí/điều kiện truy xuất |

**Chuyển dữ liệu sang class lạnh không chỉ thay đổi giá GB/tháng.** Có thể phát sinh phí đọc/khôi phục, giới hạn thời gian lưu tối thiểu và giảm khả năng phục vụ truy cập tức thì. Phải chọn theo **access pattern, RTO và tổng chi phí**.

### 6.5. Object storage là lựa chọn tốt cho gì?

- Ảnh/video, file tải lên, phần mềm build artifact, static website và **CDN origin**.
- Data lake: log, Parquet/JSON/CSV, dataset phân tích và AI training theo pipeline API.
- Backup/snapshot export/archive theo công cụ hỗ trợ và chính sách retention.
- Lưu trữ nhiều phiên bản tài liệu, metadata và sự kiện xử lý bất đồng bộ.
- Tài liệu phải chia sẻ qua API hoặc signed URL cho đối tác.

Nhưng khi workload yêu cầu **mở file nhiều lần để sửa block nhỏ**, nhiều tiến trình dùng chung **POSIX locking**, hoặc OS phải mount root filesystem, OSS không phải lựa chọn tương đương EBS/NAS.

## 7. Dữ liệu chia sẻ và tính nhất quán

Đây là phần dễ gây mất dữ liệu nhất nếu chọn sai loại storage.

| Tình huống | EBS thông thường | NAS | OSS |
|---|---|---|---|
| Một ECS cập nhật file local | Phù hợp | Phù hợp nếu đã mount | Cần API object, không phải local file trực tiếp |
| Hai ECS cùng đọc file | Mỗi ECS cần cách truy cập riêng hoặc tính năng multi-attach có điều kiện | Mount cùng NAS | Gọi GET cùng key |
| Hai ECS ghi cùng file tại thời điểm gần nhau | Multi-attach + cluster FS/ứng dụng điều phối; ext4/XFS RW trên nhiều node không an toàn | File locking + consistency theo protocol, app xử lý tranh chấp | Ghi/đổi object theo key/version, conditional writes; không có shared POSIX lock |
| Một request sửa 4 KiB giữa tệp 2 GB | Block write thông qua OS | Random file write có thể phù hợp | Thường cần cách xử lý object API khác; không phải raw block write |
| Một thao tác đổi tên thư mục | Filesystem local | Filesystem remote hỗ trợ theo protocol | Thường là đổi key/copy/delete nhiều object |
| Dữ liệu phải phục vụ qua URL public/CDN | Cần web server tầng trên | Cần web server/gateway | OSS trực tiếp hoặc OSS + CDN |

### 7.1. Application consistency không phải storage consistency

Ví dụ ba worker cùng cập nhật `report.csv`:

- NAS có thể bảo đảm filesystem nhận được các thao tác ghi theo semantics NFS/SMB, nhưng ứng dụng vẫn phải bảo đảm **không trộn bản ghi hoặc overwrite dữ liệu**.
- OSS có thể nhất quán mạnh khi GET object đã được PUT thành công, nhưng **PUT của hai worker vào cùng key** không tạo lịch sử nghiệp vụ đúng nếu không dùng version/conditional update.
- EBS ghi block an toàn ở một máy không tự biến nhiều transaction SQL thành atomic; database engine cần WAL/transaction và crash recovery.

**Bài học:** storage bảo đảm một số primitive, còn **tính đúng đắn dữ liệu nghiệp vụ** là trách nhiệm của ứng dụng/database.

### 7.2. Durability, availability và consistency khác nhau

- **Durability:** xác suất dữ liệu không mất qua một khoảng thời gian. Một dịch vụ có durability cao vẫn cần backup chống xóa nhầm.
- **Availability:** khả năng truy cập được dữ liệu khi cần. Dịch vụ có durability cao nhưng mất kết nối VPC/endpoint có thể vẫn unavailable.
- **Consistency:** kết quả đọc/ghi của nhiều client theo quy tắc dịch vụ.
- **RPO:** mất bao nhiêu dữ liệu (đo bằng thời gian) được chấp nhận sau thảm họa.
- **RTO:** thời gian tối đa chấp nhận để khôi phục ứng dụng sau sự cố.

Chỉ mua storage có durability cao **không đáp ứng mặc định RTO/RPO**. Kiến trúc cần tính backup, replication, quyền, runbook restore và network failover.

## 8. Hiệu năng: IOPS, throughput, latency và workload shape

### 8.1. Ba chỉ số không thể thay nhau

- **IOPS:** số thao tác đọc/ghi I/O mỗi giây.
- **Throughput:** số MB/GiB truyền mỗi giây.
- **Latency:** thời gian một I/O mất để hoàn thành, thường xét p95/p99 chứ không chỉ average.

Trong trường hợp đơn giản:

\[
\text{Throughput (MiB/s)}
\approx
\frac{\text{IOPS}\times\text{I/O size (KiB)}}{1024}
\]

Ví dụ **20.000 IOPS với block size 8 KiB** có throughput khoảng **156,25 MiB/s**. Cùng throughput có thể đạt bằng ít request lớn hoặc rất nhiều request nhỏ. Với EBS, cần xem thêm giới hạn **instance IOPS/bandwidth**, queue depth và sản phẩm disk.

### 8.2. Chọn theo access pattern

| Workload | Access pattern | Lựa chọn ban đầu |
|---|---|---|
| PostgreSQL/MySQL tự quản lý trên ECS | Random I/O nhỏ, fsync/WAL, latency nhạy | EBS ESSD hoặc dịch vụ RDS managed |
| Máy build cần checkout source và compiler | Rất nhiều file nhỏ, metadata operations | EBS local cho một máy; NAS/CPFS khi chia sẻ hoặc HPC |
| Web CMS hai ECS cùng đọc media | File sharing, metadata, sửa file | NAS nếu cần POSIX; OSS nếu app chuyển sang API |
| Ứng dụng nhận upload ảnh/video | Tạo object mới, đọc nhiều qua CDN | OSS |
| Sổ cái dạng tệp append liên tục | Sequential writes và durability | Database/EBS hoặc file system phù hợp, không mặc định object |
| Batch AI trên nhiều GPU node | Throughput cao, hàng nghìn job đọc file | CPFS hoặc pipeline staged từ OSS tùy workload |
| Log lạnh, backup lâu năm | Ghi một lần, đọc hiếm | OSS class lạnh phù hợp RTO |
| Cache/temporary scratch | Có thể tạo lại từ nguồn | Local disk/ephemeral hoặc EBS theo RTO |

**Không dựa vào câu “OSS có latency tens of milliseconds, EBS microseconds” để chọn cứng**: độ trễ thực bị chi phối bởi kích thước request, network, SDK concurrency, class và cách truy cập. Cần thử tải từ môi trường tương đương production.

### 8.3. Thử hiệu năng an toàn

- **EBS:** dùng CloudMonitor/CloudLens for EBS hoặc công cụ benchmark trên **disk thử riêng**, có I/O size, queue depth và kết quả p95/p99.
- **NAS:** đo latency NFS operations, throughput, metadata ops, open/read/write patterns, số clients.
- **OSS:** đo API GET/PUT throughput, request latency, retry, error/throttle và transfer cost theo region.
- **Không chạy fio với chế độ ghi phá dữ liệu lên volume production**, không chạy benchmark tải lớn khi chưa phê duyệt.

## 9. Bảo mật và mạng truy cập

### 9.1. EBS: kiểm soát ở cả cloud và hệ điều hành

Quyền **RAM** cho phép operator tạo, attach, snapshot hoặc xóa disk; quyền file trong ECS do **Linux/Windows/filesystem/DB** quản lý. Một user không có quyền gọi `AttachDisk` vẫn có thể đọc dữ liệu nếu ứng dụng và OS đã cấp quyền trong máy.

Cần kiểm soát:

- RAM role/user cho thao tác quản lý disk, principle of least privilege.
- Encryption at rest theo hỗ trợ của loại disk và quản lý KMS keys.
- Quyền truy cập OS, mount options, filesystem ACL, khóa ứng dụng.
- Snapshot access, backup copy, recovery permissions.
- Trạng thái **Release with Instance** tránh xóa nhầm khi scale-in ECS.

### 9.2. NAS: mạng VPC + permission group + file ACL

NAS mount target phải nằm trong network mà client có thể kết nối theo tài liệu. Kiểm tra:

- Đúng **VPC, vSwitch và mount target**; một số kịch bản cross-VPC cần CEN/peering và chính sách kết nối được hỗ trợ.
- **Permission group** chỉ cho phép CIDR nguồn thực, không mở toàn bộ VPC nếu không cần.
- Security group/network ACL/firewall có port NFS/SMB đúng.
- UID/GID, Linux file permission hoặc SMB ACL/identity đúng.
- Encryption at rest/in transit theo khả năng sản phẩm và yêu cầu compliance.

**Đừng coi NAS mount target giống endpoint OSS public**. Thông thường NAS là filesystem cho compute nodes trong mạng đã được kết nối và cấp quyền.

### 9.3. OSS: IAM theo bucket/object và API

Một bucket có thể được truy cập từ backend, mobile app hoặc đối tác qua API. Kiểm soát:

1. **Bucket private mặc định** nếu không có lý do public; chỉ cho phép public static assets qua cơ chế được duyệt.
2. RAM role + **STS temporary credentials** cho ECS/ACK; không hardcode AccessKey.
3. Giới hạn action/resource như `oss:GetObject`, `oss:PutObject` và đúng prefix.
4. Dùng **bucket policy/ACL** và explicit deny theo thiết kế, kiểm tra cross-account.
5. **Presigned URL** có hạn và phạm vi hẹp cho client nếu cần direct upload/download.
6. Server-side encryption, KMS và HTTPS transport.
7. Versioning, lifecycle, access logging/ActionTrail data events khi cần audit.
8. Nếu kết hợp CDN, cấp quyền origin fetch theo cơ chế private-bucket access được hỗ trợ, không public hóa bucket chỉ để CDN cache.

Một URL OSS có thể được xây từ bucket, region endpoint và key, nhưng **đoán được URL không đồng nghĩa được phép đọc object private**.

## 10. Backup, replication và khôi phục

| Mục tiêu | EBS | NAS/CPFS | OSS |
|---|---|---|---|
| Bảo vệ xóa nhầm | Snapshot/backup và quyền quản trị | Backup/snapshot/recycle bin nếu sản phẩm hỗ trợ | Versioning/retention, bucket policy |
| Khôi phục ứng dụng | Tạo/khôi phục disk, mount, phục hồi DB và service | Mount/restore filesystem và kiểm tra quyền | GET/version restore hoặc tạo lại object từ backup |
| DR khác region | Snapshot copy/backup và topology được hỗ trợ | Cross-region backup/replication theo tính năng riêng | Cross-region replication hoặc backup/copy được cấu hình |
| App-consistent backup | Database/FS quiesce, tool phù hợp | Chốt dữ liệu/lock/snapshot theo workload | Snapshot logic của tập object cần version manifest, không tự có transaction đa object |
| Kiểm tra định kỳ | Thử boot/mount/read/DB restore | Thử mount và phục hồi file/quyền | Thử GET object/version và kiểm tra hash |

**Đừng nhầm replication với backup.** Nếu ứng dụng xóa nhầm dữ liệu và lệnh xóa được replicate, bản sao có thể mất cùng lúc. Backup cần retention và khả năng khôi phục độc lập theo yêu cầu.

### Ví dụ RPO/RTO

Đối với đơn hàng:

- **RPO = 5 phút**: tối đa chấp nhận mất 5 phút giao dịch trong thảm họa.
- **RTO = 30 phút**: hệ thống phải khôi phục phục vụ trong vòng 30 phút.

Một ảnh sản phẩm bị xóa nhầm có thể chấp nhận restore từ phiên bản cũ trong vài giờ; cơ sở dữ liệu giao dịch không thể chỉ dựa vào snapshot mỗi 24 giờ nếu RPO 5 phút. Chọn công cụ bảo vệ phù hợp **dữ liệu và nghiệp vụ**, không chỉ phù hợp storage tier.

## 11. Kubernetes/ACK: PersistentVolume khác object API

Trên **Container Service for Kubernetes (ACK)**, Pod có thể dùng **PersistentVolume (PV)** và **PersistentVolumeClaim (PVC)** do CSI provisioner quản lý. Nhưng access modes có ý nghĩa khác nhau:

| Nhu cầu trên ACK | Lựa chọn có thể phù hợp | Lưu ý |
|---|---|---|
| Một Pod database StatefulSet có data dir | EBS/cloud disk CSI | Thường theo semantics ReadWriteOnce/zone binding, cần backup DB |
| Nhiều Pod cần cùng directory RW | NAS NFS CSI / file storage phù hợp | Access mode RWX nếu driver/edition hỗ trợ, kiểm tra concurrency/locks |
| HPC training nhiều node | CPFS PV theo edition hỗ trợ | Kiểm tra CSI/region/architecture và static/dynamic provisioning |
| Pod xử lý ảnh đã upload | Gọi OSS API bằng SDK/RAM role RRSA | Không cần biến OSS thành filesystem khi chỉ đọc/ghi objects |
| Cache tạm của Pod | `emptyDir` hoặc loại ephemeral storage phù hợp | Dữ liệu mất khi Pod thay thế tùy loại |

**RWO không có nghĩa volume chỉ mount được bởi duy nhất một Pod trong mọi trường hợp**; semantics Kubernetes còn phụ thuộc node và CSI. **RWX không tự chứng minh ứng dụng có concurrency control đúng.** Cần đọc StorageClass, provisioner và mount/access semantics của phiên bản ACK triển khai.

### Ví dụ PVC cho block (mẫu học thuật)

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: db-data
  namespace: orders
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: alicloud-disk-essd
  resources:
    requests:
      storage: 100Gi
~~~

Tên `alicloud-disk-essd` là **placeholder minh họa**; StorageClass thật phải được kiểm tra bằng `kubectl get storageclass` trên cluster đã cấu hình. Không áp manifest nguyên trạng khi chưa biết provisioner, zone, encryption và reclaim policy.

Khi Pod chuyển sang node khác zone, block PV có thể gây scheduling constraints. NAS/OSS có đặc tính tiếp cận khác, nhưng quyền và đường mạng vẫn phải đúng.

## 12. Chọn storage cho ứng dụng thương mại điện tử

Một hệ thống bán hàng minh họa gồm:

- Spring Boot API chạy trên ECS hoặc ACK.
- PostgreSQL lưu đơn hàng, giao dịch.
- Người dùng upload ảnh sản phẩm.
- Nhóm vận hành chia sẻ một kho report để nhiều máy xử lý.
- Dữ liệu sự kiện và log dùng phân tích dài hạn.

### Bản đồ lựa chọn

~~~mermaid
flowchart TB
    Q{"Ứng dụng cần giao diện nào?"}
    Q -->|"Raw block / database filesystem"| E["EBS ESSD hoặc managed RDS"]
    Q -->|"File + directory + shared POSIX/SMB"| N["NAS, hoặc CPFS nếu HPC"]
    Q -->|"Object key / SDK / REST"| O["OSS"]
    E --> EB["Transaction/WAL, latency"]
    N --> NB["Multi-client file access, locking"]
    O --> OB["Images, data lake, archive, CDN"]
    EB --> SEC["Đánh giá encryption, backup, SLA và chi phí"]
    NB --> SEC
    OB --> SEC
~~~

| Thành phần hệ thống | Storage đề xuất | Giải thích |
|---|---|---|
| System disk của ECS API | EBS cloud disk | ECS cần ổ khởi động |
| Database PostgreSQL tự quản trị | ESSD phù hợp hoặc **ưu tiên cân nhắc RDS** | Random I/O, transaction consistency |
| Ảnh sản phẩm do user tải lên | OSS Standard + CDN nếu cần | API object, nhiều client, quy mô lớn |
| Workspace report dùng chung 5 ECS | NAS | Filesystem chung, NFS/SMB phù hợp |
| File huấn luyện AI 100 node, hàng tỷ file | CPFS sau benchmark | Parallel FS, throughput và metadata-intensive |
| Build artifact ZIP/tar và export CSV | OSS | Ghi một lần, tải lại nhiều lần |
| Log lưu ngắn hạn trên node | EBS hoặc local disk theo policy | Nên chuyển log về SLS hoặc OSS để tránh mất khi scale-in |
| Backup dữ liệu lâu năm | OSS class lạnh phù hợp | Retention và RTO/retrieval cost được cân nhắc |

### 12.1. Tránh kiến trúc sai

**Sai 1:** upload ảnh vào `/var/www/uploads` trên một ECS, sau đó Auto Scaling tạo thêm ba ECS. Người dùng gửi request đến máy khác sẽ không thấy ảnh. Giải pháp: lưu ảnh vào **OSS**, hoặc dùng **NAS** nếu ứng dụng cũ bắt buộc POSIX shared file; đặt CDN trước OSS cho static content.

**Sai 2:** hai ECS database mount read-write một data disk ext4 qua multi-attach. Điều này có thể làm hỏng filesystem. Giải pháp: dùng **cluster-aware FS/DB** đã thiết kế đầy đủ hoặc chọn managed database/replication chuẩn.

**Sai 3:** đặt database dạng file SQLite trực tiếp lên OSS FUSE và kỳ vọng locking/fsync như ext4. Không đảm bảo semantics; chọn EBS hoặc DB managed.

**Sai 4:** chuyển archive 30 ngày sang Deep Cold ngay lập tức trong khi nhóm phải truy xuất dữ liệu hàng giờ. Giảm phí storage nhưng tăng retrieval cost và chậm RTO.

## 13. Tính chi phí tổng thể

### 13.1. Đơn vị tính phí khác nhau

| Dịch vụ | Billable items cần dự toán |
|---|---|
| **EBS** | Dung lượng/capacity, loại disk, ESSD AutoPL provisioned/burst, snapshot/backup, cross-region copy, cấu hình liên quan |
| **NAS** | Dung lượng và tier, backup/snapshot, các thành phần throughput/performance và network nếu có |
| **CPFS** | Capacity/performance theo edition, dataflow và dịch vụ phụ trợ tùy phương án |
| **OSS** | Storage GB-month theo class, GET/PUT/LIST/API requests, retrieval/restore, outbound traffic, replication, data processing và archive retention |
| **Tầng ứng dụng** | ECS/ACK/RDS, NAT/EIP, CDN, logging/SLS, KMS, vận hành và migration |

**Không so giá GiB/tháng mà bỏ qua phí truy cập.** Một object class lạnh có thể có đơn giá lưu thấp nhưng truy xuất dữ liệu lớn nhiều lần sẽ đắt hoặc không đạt SLO; ESSD cao cấp có thể đắt hơn loại disk thấp nhưng tiết kiệm tổng chi phí nếu workload hết timeout.

### 13.2. Công thức so sánh minh họa

\[
C_{\text{month}} \approx C_{\text{capacity}}
+ C_{\text{performance}}
+ C_{\text{operations}}
+ C_{\text{network}}
+ C_{\text{backup/replication}}
+ C_{\text{security/monitoring}}
\]

Ví dụ một hệ thống giả định sử dụng:

- 500 GiB ESSD cho database.
- 300 GiB NAS cho workspace chung.
- 2 TiB OSS Standard cho ảnh sản phẩm và bản export.
- 40 triệu GET mỗi tháng và 3 TiB dữ liệu phục vụ ra Internet/CDN.

Phải tra **giá theo region, loại billing và hướng truyền dữ liệu** trước khi tính số tiền. Không có một đơn giá cố định của Alibaba Cloud cho mọi account. Nếu đưa CDN trước OSS, phải tính thêm **CDN outbound, OSS origin fetch và request** theo cấu hình; không mặc định CDN làm phí OSS bằng 0.

### 13.3. TCO bao gồm việc sửa ứng dụng

Một ứng dụng cũ dùng POSIX path như `open("/shared/image.jpg")` có thể chuyển sang NAS nhanh hơn nhưng phát sinh phí storage/network khác OSS. Chuyển sang OSS có thể cần sửa API upload/download, signed URL, object metadata, retry, event processing và permission. **Chi phí migration và kiểm thử** cần được đưa vào quyết định TCO 12–36 tháng.

### 13.4. Guardrails chi phí

- Tag storage theo **application, owner, environment, cost center**.
- Cảnh báo dung lượng NAS, capacity của cloud disk và số object/requests OSS bất thường.
- Dọn **unattached disks**, snapshot không cần thiết, multipart upload chưa hoàn tất và dữ liệu class không đúng.
- Thiết lập retention/lifecycle có review, tránh xóa nhầm hoặc chuyển class trước RTO nghiệp vụ.
- Kiểm tra phí tài nguyên còn tồn tại sau khi ECS bị release hoặc Kubernetes PVC bị xóa: phụ thuộc **reclaim policy** và cấu hình disk.
- Đối chiếu Billing/Usage và resource list; không dựa vào “máy đã dừng” để kết luận hết phí disk.

## 14. Thực hành đọc hiểu storage an toàn

**Mục tiêu:** phân biệt device, filesystem mount và object endpoint trong một hệ thống đang chạy mà **không thay đổi hay format dữ liệu**. Chỉ sử dụng account/tài nguyên lab do tổ chức cấp; nếu chưa có, phần phân tích có thể thực hiện hoàn toàn trên kết quả lệnh giả lập.

### Phần A — Khảo sát EBS từ ECS (chỉ đọc)

Trong ECS Linux được phép truy cập:

~~~bash
# Liệt kê block devices và filesystem type.
lsblk -f

# Xem dung lượng filesystem đang mount.
df -hT

# Xem một mount point cụ thể.
findmnt -T /data

# Xem loại block device và vị trí mount liên quan.
lsblk -o NAME,SIZE,FSTYPE,TYPE,MOUNTPOINTS
~~~

**Không chạy `mkfs`, `parted`, `wipefs`, `dd` hoặc lệnh thay đổi partition.** Sau đó vào ECS Console, đối chiếu **Disk ID**, zone, disk category, **Release with Instance**, snapshot policy, encryption và metrics. Nhận xét tại sao OS chỉ thấy thiết bị chứ không biết mọi thông tin SLA/billing của cloud disk.

### Phần B — Khảo sát NAS (chỉ đọc)

Trên ECS đã mount NAS đúng network và quyền:

~~~bash
# Liệt kê các mount thuộc NFS/SMB trên Linux.
findmnt -t nfs,nfs4,cifs

# Kiểm tra thư mục đã mount, quyền và loại filesystem.
findmnt -T /mnt/shared
ls -ld /mnt/shared

# Kiểm tra quyền truy cập mà không sửa nội dung:
test -r /mnt/shared && echo "Mount path readable"
~~~

Trên NAS Console, đối chiếu **file system ID, type, mount target, VPC và permission group**. Nếu thư mục local `/mnt/shared` có file trước khi mount, nội dung local có thể bị **che tạm thời** khi NAS được mount lên; không nhầm với việc dữ liệu bị xóa.

**Không thực hiện mount/unmount trên production** khi chưa được phép, vì có thể làm ứng dụng mất đường dẫn đang sử dụng.

### Phần C — Quan sát object OSS (không cần quyền ghi)

Trong OSS Console, kiểm tra một bucket **test/private**:

1. Ghi bucket region, storage class, encryption, versioning và lifecycle.
2. Tìm object key như `products/2026/item-101.webp`.
3. Đọc metadata (size, content type, ETag, storage class, last modified) bằng Console hoặc SDK quyền read-only.
4. Kiểm tra chính sách RAM/bucket và nguồn truy cập của ứng dụng.
5. Giải thích tại sao object key **không phải đường dẫn `/dev`, filesystem hoặc file descriptor**.
6. Không public bucket để thử GET; nếu cần truy cập tạm từ client, dùng **presigned URL** giới hạn quyền/thời hạn theo chính sách lab.

### Phần D — Ghép dữ liệu bài toán

Giả lập kết quả như sau:

~~~text
ECS:
  /dev/nvme1n1  200G  ext4  mounted at /data
  Disk type in Console: ESSD
  Release with instance: No

NAS:
  <mount-target>:/  mounted at /mnt/shared
  NFS version: 4.x
  Clients: ECS A and ECS B

OSS:
  Bucket: shop-assets-lab (Private)
  Object key: images/logo.v2.webp
  Storage class: Standard
~~~

Trả lời:

1. `/dev/nvme1n1` thuộc block hay file storage? Vì sao vẫn có `ext4`?
2. ECS A và ECS B cùng mount NAS có thể đọc file chung qua những điều kiện nào?
3. Vì sao object `images/logo.v2.webp` không thể được dùng như random-access database disk?
4. Nếu ECS bị release và disk đặt **Release with instance: No**, disk có thể còn tồn tại và phát sinh chi phí không?
5. Nếu doanh nghiệp cần lưu 1 TB ảnh public được tải nhiều qua Internet, nên dùng NAS hay OSS? Cần thêm dịch vụ nào để giảm latency/egress origin?
6. Khi nào cần versioning, snapshot hoặc backup độc lập?
7. Nếu phần mềm legacy yêu cầu POSIX file locking giữa nhiều ECS, lựa chọn nào dễ tích hợp hơn?

### Phần E — Ma trận quyết định cuối lab

| Workload | Giao diện bắt buộc | Yêu cầu chia sẻ | Storage chọn | Bảo vệ dữ liệu | Nhóm phí cần lưu ý |
|---|---|---|---|---|---|
| Database tự quản lý | Block/filesystem | Một node writer | EBS ESSD | DB backup + snapshot/replication | Capacity, IOPS, snapshot |
| Report nhiều ECS | POSIX/NFS | Nhiều readers/writers | NAS | Backup, ACL, locks | Storage, backup/performance |
| Ảnh web | Object/HTTP | Nhiều client đọc | OSS + CDN | Versioning/policy | Storage, requests, traffic/CDN |
| AI training nhiều node | Parallel files | Nhiều node | CPFS hoặc staged OSS | Checkpoint/backup | Throughput, capacity, dataflow |

**Tiêu chí đạt:** xác định đúng loại storage từ đường truy cập và operation; nêu ít nhất hai rủi ro quan trọng cho mỗi lựa chọn; giải thích được **giá và quota không thể so bằng đơn giá GB/tháng**; không chạy thao tác có nguy cơ xóa dữ liệu thật.

## 15. Chẩn đoán sự cố theo loại storage

| Triệu chứng | Nghi ngờ | Cách kiểm tra tiếp |
|---|---|---|
| ECS có disk mới nhưng `/data` không xuất hiện | Chưa init/mount, sai device hoặc `fstab` | `lsblk -f`, `findmnt`, Console disk ID; **không format nếu có dữ liệu** |
| Disk không attach được ECS | Không cùng zone, sai loại instance/driver, quota/giới hạn attach | Region/zone, ESSD type, multi-attach flag, lỗi API |
| Database chậm dù CPU thấp | IOPS, disk latency, queue depth, DB locks, network hoặc instance limits | EBS metrics, database APM, I/O tests có kiểm soát |
| Hai ECS dùng multi-attach ext4 bị lỗi dữ liệu | Filesystem đơn node trên shared block | Dừng write, đánh giá phục hồi; triển khai cluster FS phù hợp |
| NAS mount timeout | VPC không thông, mount target/cidr permission group sai, NFS/SMB port | Network/route/ACL, DNS mount target, quyền |
| NAS ghi file bị permission denied | UID/GID, NFS root squash, file ACL, SMB credentials | Kiểm tra identity, mount options, permission group và OS ACL |
| File shared đọc thấy dữ liệu cũ | App cache, NFS metadata cache, concurrency/flush | Kiểm tra lock, file close/sync và ứng dụng |
| OSS trả 403 | RAM/bucket policy, token hết hạn, signed URL sai hoặc endpoint | Request ID, STS role, policy, signature/region |
| OSS trả 404 sau upload | Sai bucket/key/prefix, version/delete marker hoặc request lỗi | Xác nhận PUT success, ObjectKey/version, đúng endpoint |
| OSS Archive chưa đọc được ngay | Object chưa restore hoặc restore chưa hoàn tất | Kiểm tra storage class/restore status, RTO |
| Phí vẫn tăng sau khi xóa ECS | EBS data disk/snapshot vẫn tồn tại; NAS/OSS còn dữ liệu | Billing theo resource ID, retention và reclaim policy |
| Dữ liệu mất khi Pod restart | Dùng `emptyDir`/local ephemeral thay vì PV hoặc OSS | Kiểm tra PV/PVC, mount, startup, backup |

**Phân tích theo lớp:** xác định *API/giao thức*, resource ID, network path, quyền, durability/restore và billing. Một lỗi OSS 403 không thể chữa bằng cách tăng IOPS EBS; một lỗi NFS permission denied không tự giải quyết bằng RAM admin trên ECS.

## 16. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “EBS và NAS đều lưu file nên dùng như nhau.” | EBS cung cấp block device, NAS cung cấp shared filesystem qua protocol. |
| “Một data disk EBS mặc định nhiều ECS mount RW được.” | Mặc định không; multi-attach chỉ khả dụng trong điều kiện cụ thể và cần cluster-aware FS. |
| “OSS có key chứa dấu `/` nên là filesystem thực.” | Prefix là namespace object logic, không phải cây inode/POSIX. |
| “Đặt object trong OSS thì đọc/ghi byte giữa file giống ổ đĩa.” | Object API có semantics riêng, không thay raw block file editing. |
| “Snapshot EBS là đủ cho backup database.” | Cần app-consistent backup, restore test, RPO/RTO và cân nhắc DR. |
| “OSS Standard và Deep Cold chỉ khác giá GiB.” | Retrieval latency, minimum duration và chi phí truy cập khác. |
| “Tạo NAS xong là mọi ECS đọc được.” | Cần mount target, network và quyền file/ACL. |
| “RAM admin trong Console nghĩa là NFS user có quyền ghi.” | Quyền cloud API không tự bằng POSIX/SMB permissions. |
| “HIT CDN là không còn phí OSS.” | Có thể còn origin requests, storage, replication và các loại phí khác. |
| “Bật Multi-AZ cho ECS tức mọi EBS disk đã DR đa zone.” | Zonal disk/region disk/backup khác nhau; phải kiểm tra sản phẩm. |
| “Storage durability cao thì không cần versioning/backup.” | Xóa nhầm, lỗi ứng dụng, ransomware và DR vẫn cần kế hoạch khôi phục. |
| “IOPS cao đồng nghĩa throughput tối đa mọi kích thước I/O.” | Giới hạn throughput còn phụ thuộc block size, instance và workload. |

## 17. Câu hỏi tự đánh giá

1. Một ứng dụng PostgreSQL ghi WAL với nhiều thao tác ngẫu nhiên 4–16 KiB. Vì sao EBS/managed RDS phù hợp hơn OSS?
2. Nếu hai ECS có cùng requirement đọc/ghi file và khóa file, bạn chọn EBS multi-attach hay NAS? Điều kiện nào khiến lựa chọn khác đi?
3. OSS object key `reports/2026/a.csv` khác đường dẫn `/mnt/shared/reports/2026/a.csv` ở những semantics nào?
4. Khi Pod ACK cần volume shared RWX, StorageClass/access mode và CSI driver phải đáp ứng yêu cầu gì?
5. Vì sao một disk EBS không thể mặc định chuyển sang ECS ở zone khác?
6. VPC security group cho phép NFS nhưng mount NAS vẫn bị permission denied: còn những lớp nào cần kiểm tra?
7. Vì sao khối lượng GET/PUT và egress OSS phải có trong TCO dù giá storage thấp?
8. Một object Deep Cold được yêu cầu khôi phục trong 1 giây. Bạn sẽ thay đổi thiết kế thế nào?
9. Khác nhau giữa snapshot, replication và backup độc lập là gì khi người dùng xóa nhầm dữ liệu?
10. Vì sao OSS strong consistency không có nghĩa transaction đa object atomic?
11. Nếu hai backend Auto Scaling lưu upload trên system disk, lỗi nào xảy ra khi request đến máy khác hoặc ECS bị release?
12. Một disk đạt 20.000 IOPS với I/O 8 KiB. Thông lượng lý thuyết tương ứng khoảng bao nhiêu MiB/s?
13. Quy trình nào cần thực hiện để xác minh snapshot/database backup có thể restore trước khi production cutover?
14. Tại sao không được chạy `mkfs` chỉ vì sau attach một disk xuất hiện dưới tên `/dev/nvme1n1`?

## 18. Tài liệu chính thức và bước tiếp theo

Tài liệu Alibaba Cloud dưới đây được dùng để đối chiếu kiến trúc và giới hạn tính năng; khi triển khai phải kiểm tra **region, instance family, tier, edition, quota, policy, giá và tài liệu cập nhật**:

1. [NAS — How to choose between NAS, OSS, and EBS](https://www.alibabacloud.com/help/en/nas/product-overview/comparison-of-nas-oss-and-ebs): bảng so sánh semantics và workload, cập nhật 09/2026.
2. [ECS — Get started with cloud disks](https://www.alibabacloud.com/help/en/ecs/user-guide/quickly-create-and-use-disks/): system disk, data disk, attach/initialize.
3. [ECS — Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk): điều kiện zone, disk status, lifecycle và giới hạn multi-attach.
4. [ECS — Use multi-attach](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-multi-attach): ESSD/AutoPL/Regional ESSD, tối đa 16 instance NVMe theo điều kiện, cluster filesystem.
5. [ECS — ESSD](https://www.alibabacloud.com/help/en/ecs/user-guide/essds): PL0–PL3, IOPS/throughput và ứng dụng.
6. [ECS — ESSD AutoPL](https://www.alibabacloud.com/help/en/ecs/user-guide/essd-autopl-disks): baseline/provisioned/burst performance và billing.
7. [NAS — What is File Storage NAS](https://www.alibabacloud.com/help/en/nas/product-overview/what-is-nas): NAS NFS/SMB, chia sẻ file và tier.
8. [NAS — Mount scenarios and decisions](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes): VPC, mount target, permission group và kịch bản ECS/ACK.
9. [NAS — Features](https://www.alibabacloud.com/help/en/nas/product-overview/features): sharing, access permissions, encryption, backup và lifecycle.
10. [CPFS — Product overview](https://www.alibabacloud.com/help/en/cpfs/cpfs-product-introduction): parallel filesystem cho HPC/AI và editions.
11. [OSS — What is OSS](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss): bucket/object/key, REST, strong consistency, classes và durability.
12. [OSS — Objects](https://www.alibabacloud.com/help/en/oss/user-guide/object-overview): metadata, key, version ID và thao tác object.
13. [ECS — Block storage performance](https://www.alibabacloud.com/help/en/ecs/user-guide/block-storage-performance): IOPS, throughput, instance limits và metrics.
14. [NAS — Getting started](https://www.alibabacloud.com/help/en/nas/getting-started/getting-started-overview): mount, billing và vận hành NAS.

**Kết luận:** chọn storage bằng **semantics mà ứng dụng yêu cầu**, không phải chỉ bằng loại file hoặc giá trên một GiB. **EBS** thích hợp cho block I/O/local filesystem và database; **NAS/CPFS** cho truy cập file chia sẻ; **OSS** cho dữ liệu dạng object truy cập bằng API ở quy mô lớn. Sau khi chọn đúng loại, vẫn phải thiết kế **quyền, network, encryption, backup/restore, performance monitoring và tổng chi phí vòng đời** trước khi đưa hệ thống vào production.
