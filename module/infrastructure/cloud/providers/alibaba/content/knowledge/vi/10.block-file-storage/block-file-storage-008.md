# NAS, giao thức truy cập và mount target trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Ứng dụng Orders chạy trên hai máy ECS ở hai Availability Zone (AZ). Mỗi máy có thể xử lý yêu cầu tải ảnh hóa đơn hoặc đọc file báo cáo. Nếu ảnh chỉ nằm trên system disk của ECS A, một request được ALB chuyển đến ECS B sẽ không tìm thấy file. Đưa file vào một thư mục chia sẻ qua mạng giúp cả hai máy nhìn thấy cùng tập tin mà không phải copy thủ công sau mỗi lần ghi.

**File Storage NAS (Network Attached Storage)** của Alibaba Cloud cung cấp hệ thống lưu trữ tệp được quản lý, truy cập qua giao thức NFS hoặc SMB. Ứng dụng sử dụng cú pháp đọc/ghi file và thư mục quen thuộc, trong khi NAS quản lý dung lượng và hạ tầng lưu trữ. Tuy nhiên, thiết kế đúng còn đòi hỏi chọn **loại file system, giao thức, mount target, đường truyền VPC và quyền truy cập**.

Trong chương **Lưu trữ khối và tệp** của module **CLOUD_PROVIDERS_ALIBABA**, bài này tập trung vào:

- Lựa chọn NAS so với cloud disk của ECS và Object Storage Service (OSS).
- Phân biệt General-purpose NAS và Extreme NAS; chọn NFSv3, NFSv4.0 hoặc SMB theo client.
- Hiểu quan hệ **file system → mount target → VPC/vSwitch → ECS/ACK/client → thư mục mount**.
- Mount NAS trên ECS Linux/Windows và xác minh dữ liệu được nhìn thấy giữa hai máy.
- Tách kiểm soát truy cập mạng, permission group, quyền POSIX/Windows, RAM và mã hóa.
- Thiết kế dùng chung file qua nhiều AZ, tính hiệu năng, backup, monitoring và chi phí.
- Phát hiện lỗi mount, permission denied, stale mount, thiếu kết nối và sai cấu hình khởi động.

**Mục tiêu không phải dựng NFS server trên một ECS.** NAS là dịch vụ quản lý file system; ECS chỉ đóng vai trò client truy cập qua mount target.

## 2. Khi nào nên dùng NAS thay vì ESSD/cloud disk hoặc OSS?

Ba hình thức lưu trữ phục vụ các cách sử dụng khác nhau:

| Tiêu chí | Cloud disk / ESSD (block) | File Storage NAS (file) | OSS (object) |
| --- | --- | --- | --- |
| Giao diện chính | Block device được OS format thành filesystem | NFS/SMB, hiện như thư mục hoặc ổ mạng | Object API, bucket/key |
| Ví dụ truy cập | `/dev/vdb`, filesystem trên disk | `/mnt/orders-shared/invoice.pdf` | `oss://orders-files/invoices/123.pdf` |
| Đa máy cùng đọc dữ liệu | Tùy tính năng multi-attach và filesystem/locking, không tự có chia sẻ an toàn | Một file system có thể được nhiều client mount đồng thời | Nhiều client gọi API đọc/ghi object |
| Tình huống phù hợp | System disk, DB cần block I/O, filesystem cục bộ | Home directory, ứng dụng legacy, file chia sẻ, PV container | Ảnh/video, tài liệu bền vững, archive, static objects |
| Độ hạt dữ liệu | Block | File/directory | Object |
| Quyền dữ liệu | OS/filesystem và quyền tài nguyên disk | Permission group + POSIX UID/GID/ACL hoặc SMB/AD ACL | RAM, bucket policy, object ACL, signed request |
| Khả năng truy cập ứng dụng | Thường cần attach/mount vào host | Client cần mạng đến mount target và mount | SDK/HTTP API, phù hợp ứng dụng cloud-native |

Nếu ứng dụng có thể gọi OSS SDK trực tiếp để lưu ảnh hoặc xuất báo cáo, **OSS thường là lựa chọn tự nhiên cho dữ liệu object**, không nhất thiết cần NAS. Nếu ứng dụng cũ sử dụng `open()`, `fopen()`, thư mục chung hoặc công cụ yêu cầu filesystem POSIX/Windows, NAS giúp giảm sửa mã nguồn.

**Không thay database transaction bằng việc cho nhiều ECS cùng ghi file DB trên NAS** khi engine không hỗ trợ rõ. NAS cung cấp file share, không tự giải quyết lock giao dịch, tính nhất quán của database hoặc cơ chế replica.

## 3. Các thành phần của kiến trúc NAS

```mermaid
flowchart TD
    subgraph R["Một Alibaba Cloud Region"]
      subgraph V["VPC orders-prod: 10.42.0.0/16"]
        A["ECS app-a / AZ A\n10.42.0.20"]
        B["ECS app-b / AZ B\n10.42.1.20"]
        M["NAS Mount Target\nDNS name + permission group\nvSwitch trong VPC"]
        A -->|"NFS/SMB"| M
        B -->|"NFS/SMB"| M
      end
      F[("NAS File System\nshared orders files")]
      M --> F
    end
```

Mỗi lớp giải quyết một vấn đề riêng:

| Khái niệm | Bản chất | Ai cấu hình? |
| --- | --- | --- |
| **NAS file system** | Không gian file/thư mục chứa dữ liệu và metadata | Tạo loại NAS, storage class, protocol, encryption |
| **Mount target** | Endpoint mạng để compute truy cập file system, được hiển thị dưới dạng tên miền NAS | Chọn VPC, vSwitch và permission group |
| **Permission group** | Tập quy tắc IP/CIDR và quyền truy cập liên kết với mount target | Cho phép nguồn truy cập, read-only/read-write, squash theo NFS |
| **ECS/ACK/FC client** | Compute truy cập file qua giao thức hỗ trợ | Chọn network, mount path, user/identity |
| **Client mount point** | Đường dẫn cục bộ như `/mnt/orders-shared` hoặc `Z:` | Mount command, fstab hoặc drive mapping |
| **NAS access point** | Cơ chế truy cập khác với mount target, hỗ trợ policy/đường dẫn cho General-purpose NFS | Dùng nếu cần phân quyền ở cấp ứng dụng qua access point |

**Không nhầm “mount target” và “mount directory”.** Mount target là endpoint dịch vụ, ví dụ `<file-system-id>.<region>.nas.aliyuncs.com`. Mount directory là đường dẫn mà máy client đặt NAS vào, ví dụ `/mnt/orders-shared`. Nhiều ECS có thể dùng cùng một mount target nhưng chọn các mount directory khác nhau trên từng máy.

### 3.1. Quan hệ Region, VPC và Availability Zone

Trường hợp đơn giản nhất là NAS và ECS cùng Region, mount target trong **cùng VPC** với ECS. VPC route, DNS, Security Group và permission group phải cho phép client đi đến endpoint NAS.

Theo tài liệu Alibaba Cloud, **General-purpose NAS hỗ trợ client mount qua các AZ trong cùng Region**, vì vậy ECS AZ A và ECS AZ B có thể cùng truy cập một file system nếu kết nối mạng và quyền hợp lệ. Với **Extreme NAS**, nên để compute và NAS cùng AZ để tránh giảm hiệu năng. Đây là khuyến nghị về placement/latency, không phải cam kết mọi topology multi-AZ có cùng độ trễ.

Kết nối từ **VPC khác trong cùng Region** có thể dùng mount target bổ sung trong VPC đích (trong hạn mức) hoặc thiết kế CEN/PrivateLink theo tính năng hỗ trợ. Không kết luận hai VPC tự thông nhau chỉ vì nằm trong một account. Truy cập từ IDC/on-prem hoặc liên Region cần hướng dẫn chuyên biệt, routing, DNS, bảo mật và đánh giá độ trễ; không xem việc mount qua Internet công khai là lựa chọn mặc định.

## 4. Lựa chọn General-purpose NAS và Extreme NAS

Alibaba Cloud NAS có các dòng sản phẩm với đặc tính khác nhau:

| Tiêu chí | General-purpose NAS | Extreme NAS |
| --- | --- | --- |
| Định hướng | Chia sẻ file đa mục đích, scale dung lượng linh hoạt, Linux/Windows tùy protocol | I/O/độ trễ thấp cho workload hiệu năng cao |
| Loại hiệu năng | Capacity, Premium/Performance hoặc các cấp đang hỗ trợ theo Region | Standard/Advanced và cấu hình theo sản phẩm |
| Giao thức | NFSv3/NFSv4.0 hoặc SMB cho file system tương ứng | **NFSv3**, không hỗ trợ SMB |
| Client phổ biến | ECS, container, FC, PAI khi có hỗ trợ mount | Linux workload cần hiệu năng, placement gần dữ liệu |
| Đa AZ | General-purpose cho phép cross-zone mount | Ưu tiên cùng AZ để tránh giảm hiệu năng |
| Mô hình tính dung lượng | Thông thường theo lượng dữ liệu thực sử dụng | Thường theo **dung lượng được cấp (provisioned)** và thời gian |
| Ví dụ | Chia sẻ tài liệu, home directory, web assets, container volume | HPC/CI/CD và workload đòi hỏi latency cao theo tiêu chí dịch vụ |

**Lưu ý:** Tên storage class, giới hạn dung lượng, thông lượng và tính năng mã hóa/lifecycle có thể thay đổi theo Region và thời điểm. Trước khi mua, dùng danh mục sản phẩm NAS hiện hành để kiểm tra nhu cầu IOPS, throughput, file count, latency và chi phí.

### 4.1. Một file system có dùng cả NFS và SMB không?

Trong quy trình tạo General-purpose NAS, bạn chọn loại giao thức cho file system. Không nên giả định một file system tạo theo NFS đồng thời có thể được mount bằng SMB chỉ bằng đổi cổng hoặc command. Nếu ứng dụng Windows cần SMB còn ứng dụng Linux cần NFS với semantics khác, phải xác định thiết kế phù hợp: tách file system/đồng bộ dữ liệu, hoặc dùng **SMB client trên Linux** khi mục tiêu là cùng chia sẻ SMB và tính năng hỗ trợ.

### 4.2. Chọn storage class qua yêu cầu thật

Ví dụ một thư mục chia sẻ tài liệu Office có mức ghi không cao có thể ưu tiên General-purpose Capacity NAS. Một hệ thống build hoặc pipeline AI có nhiều client và yêu cầu I/O lớn có thể cần cấp hiệu năng khác. **Không dùng dung lượng 1 TiB làm bằng chứng chắc chắn thông lượng đạt ngưỡng X**: cần kiểm tra tier, khả năng mở rộng theo dung lượng, giới hạn theo file size, client concurrency và kết quả benchmark.

## 5. Giao thức NFSv3, NFSv4.0 và SMB

### 5.1. NFS: giao thức filesystem cho Linux

Alibaba Cloud General-purpose NAS hỗ trợ **NFSv3 và NFSv4.0**; Extreme NAS chỉ hỗ trợ **NFSv3**. Tài liệu hiện hành thường khuyến nghị NFSv3 để tối ưu hiệu năng thông dụng. Khi nhiều Linux ECS cần thao tác đồng thời trên cùng file và dựa vào **file/range locking**, cân nhắc NFSv4.0 theo khuyến nghị của NAS và cơ chế locking của ứng dụng.

| Khía cạnh | NFSv3 | NFSv4.0 |
| --- | --- | --- |
| Phạm vi hỗ trợ NAS | General-purpose và Extreme | General-purpose |
| Locking | Cơ chế riêng, phụ thuộc NLM/thiết lập mount | Hỗ trợ locking tích hợp và range locking |
| Tình huống | Chia sẻ file Linux thông thường, throughput | Nhiều client sửa file chung cần semantics locking phù hợp |
| Mount option thường gặp | `vers=3,nolock` trong ví dụ Alibaba Cloud | `vers=4,minorversion=0` |
| Lưu ý hiệu năng | Thường được Alibaba Cloud khuyến nghị | Cần benchmark với ứng dụng và concurrency thực |

Tùy bản NFS, yêu cầu lock và loại NAS, cần chọn các mount options phù hợp. **Đừng dùng `nolock` cho workload thực sự cần NFSv3 locking** mà không kiểm tra hiệu ứng. Cũng không được suy ra NFSv4.0 giúp nhiều ứng dụng tùy ý ghi vào một file mà không cần quy tắc cạnh tranh dữ liệu.

### 5.2. SMB: giao thức chia sẻ tệp cho Windows

**SMB (Server Message Block)** phù hợp Windows ECS và hệ thống có ứng dụng yêu cầu share như `\\server\share`. General-purpose NAS hỗ trợ SMB **2.1 trở lên** theo tài liệu NAS; Extreme NAS không hỗ trợ SMB. Windows thường dùng ổ mạng `Z:` hoặc UNC path.

Các đặc điểm cần kiểm tra:

- Truy cập qua **TCP 445** từ client đến mount target.
- Đường dẫn chia sẻ mặc định trong ví dụ Alibaba Cloud là `\\<mount-target>\myshare`; thành phần `myshare` là share name của NAS.
- Quyền thao tác file có thể liên quan ACL, Active Directory (AD) và cách đăng nhập theo kiến trúc đã bật.
- Khi OS yêu cầu SMB signing hoặc security features mới, có thể cần xác nhận tương thích với phiên bản NAS; **không tùy tiện tắt SMB signing hoặc bật insecure guest logon trên Production** chỉ để mount cho nhanh, vì đó là thay đổi mức bảo vệ hệ thống.

**Windows application và Linux application cùng đọc một NAS SMB** có thể triển khai khi client Linux dùng SMB/CIFS và phiên bản/tính năng hỗ trợ, nhưng kiểm tra case sensitivity, ACL, tên file, locking và encoding. Không mặc định tính năng POSIX/NFS và SMB tương đương hoàn toàn.

### 5.3. Bảng chọn giao thức nhanh

| Yêu cầu | Khuyến nghị ban đầu | Kiểm tra thêm |
| --- | --- | --- |
| Hai ECS Linux chia sẻ output | General-purpose NAS NFSv3 | Quyền UID/GID, độ trễ và mount options |
| Nhiều tiến trình Linux cần file locking/range locking | General-purpose NAS NFSv4.0 | App concurrency, locking behavior và benchmark |
| Windows ECS chia sẻ tài liệu | General-purpose NAS SMB | TCP 445, SMB security/ACL, tài khoản Windows |
| Linux + Windows cùng một thư mục chia sẻ | NAS SMB với client phù hợp | Tính tương thích SMB/CIFS của Linux và Windows |
| Workload latency thấp, Linux | Extreme NAS NFSv3 | AZ placement, provisioned capacity/chi phí |
| Ứng dụng dùng object API thay vì filesystem | OSS, không bắt buộc NAS | IAM/OSS policy và object semantics |

## 6. Mount target: endpoint, vị trí mạng và giới hạn

**Mount target** là địa chỉ truy cập file system trong một môi trường mạng. Sau khi tạo NAS, bạn sử dụng hoặc tạo mount target rồi chọn VPC, vSwitch và **permission group** gắn vào endpoint đó.

```text
NAS File System: nas-orders (NFS)
   |
   +-- Mount target #1: VPC orders-prod
   |       vSwitch: vsw-nas-a
   |       DNS: <file-system-id>.<region>.nas.aliyuncs.com
   |       Permission Group: orders-prod-nas-rw
   |       |
   |       +-- ECS A (AZ A) /mnt/orders
   |       +-- ECS B (AZ B) /mnt/orders
   |
   +-- Mount target #2 (nếu loại/quota cho phép):
           VPC shared-services
           Permission Group: shared-read-only
```

### 6.1. Mount target được tạo như thế nào?

Trong NAS Console:

1. Chọn Region và File System List, mở đúng NAS file system.
2. Mở **Mount Targets** và chọn **Add Mount Target** nếu chưa có endpoint phù hợp.
3. Chọn **VPC Network**, VPC, vSwitch và permission group.
4. Tạo endpoint; copy chính xác **mount target address** do console cung cấp.
5. Kiểm tra client ECS cùng VPC hoặc có mạng liên kết được hỗ trợ; DNS phân giải được address.

Theo hướng dẫn bắt đầu nhanh, General-purpose NAS có thể tự tạo mount target mặc định khi file system được tạo; Extreme NAS có thể yêu cầu thêm thủ công. Dù ở trường hợp nào, không dựa vào tên DNS tự đoán từ file system ID: lấy **giá trị thực tế** trong console/API để mount.

### 6.2. Hạn mức cần nhớ

Tài liệu **Manage mount targets** cập nhật tháng 9/2026 nêu:

- General-purpose NAS: **tối đa hai mount targets** trên mỗi file system.
- Extreme NAS tạo trước ngày 19/01/2024: **một** mount target.
- Extreme NAS tạo từ ngày 19/01/2024: **tối đa hai** mount targets.

Hạn mức và khả năng đặc biệt có thể thay đổi theo edition/tài khoản; nếu cần số lượng nhiều hơn, dùng hướng dẫn hỗ trợ chính thức hoặc thiết kế kết nối VPC phù hợp. Không nghĩ “hai mount targets” nghĩa mỗi NAS chỉ mount được cho hai ECS: **nhiều client cùng sử dụng một endpoint** là tình huống bình thường.

### 6.3. Mount target là biên giới mạng và policy

Một mount target chọn **một permission group**; cùng permission group có thể được tái dùng cho nhiều mount targets. Thêm endpoint vào VPC không tự mở file cho tất cả client nếu permission group/routing/Security Group chặn. Ngược lại, **permission group mặc định VPC có thể cấp phép rộng cho toàn bộ IP trong VPC**, nên Production nên thay bằng nhóm quyền giới hạn nguồn thật.

**Mount target không phải đối tượng đổi protocol bằng một flag.** Protocol của file system, cổng dịch vụ và phần mềm client phải khớp.

## 7. Chuẩn bị VPC, Security Group và permission group

### 7.1. Mạng trước khi mount

Với ECS Linux `10.42.0.20` và ECS thứ hai `10.42.1.20`:

| Kiểm tra | Điều kiện đúng |
| --- | --- |
| Region | ECS và NAS theo topology được hỗ trợ, thông thường cùng Region |
| VPC | Endpoint và ECS ở cùng VPC, hoặc có kết nối cross-VPC được thiết kế riêng |
| DNS | ECS phân giải được domain của mount target thành địa chỉ truy cập được |
| Route | Đường đi và đường về hợp lệ, không có định tuyến chồng lấn |
| Security Group / NACL | Không chặn TCP cần dùng đến mount target |
| Permission group NAS | CIDR nguồn của cả hai ECS được phép, đúng RO/RW |
| OS firewall | Không chặn traffic client đến NFS/SMB |
| Local client | Có NFS tools hoặc SMB client phù hợp |

### 7.2. Cổng mạng

| Protocol | Cổng dịch vụ thường gặp | Lưu ý |
| --- | --- | --- |
| NFS | TCP **2049** | NFS dữ liệu; cần xác định port phụ theo NAS/protocol |
| NFSv3 RPC | TCP **111** theo tài liệu NAS | RPC bind/mount/locking khi áp dụng |
| SMB | TCP **445** | Cần cho kết nối SMB Windows |

Không áp dụng một danh sách “mở tất cả mọi port” cho mọi VPC. Alibaba Cloud NAS công bố các port thực tế cho từng loại NAS; ngoài Security Group còn phải xét permission group và đường route. Chỉ mở từ **client IP/CIDR được duyệt** đến endpoint cần thiết, không phơi TCP 445/2049 công khai ra Internet.

### 7.3. Phân quyền NAS qua permission group

Trong NAS Console → **Permission Groups**, tạo nhóm `orders-prod-nas-rw`, chọn VPC và thêm rule theo địa chỉ IP/CIDR:

| Nguồn | Mức truy cập mong muốn | Chính sách ví dụ |
| --- | --- | --- |
| `10.42.0.0/24` (app-a) | Read/Write | Các ECS trong subnet ứng dụng A |
| `10.42.1.0/24` (app-b) | Read/Write | Các ECS trong subnet ứng dụng B |
| `10.42.30.0/24` (analytics) | Read-only nếu có nhu cầu | Chỉ đọc file báo cáo |
| Mọi mạng khác | Không có allow rule | Không được mount qua endpoint theo thiết kế |

Ví dụ là **ma trận thiết kế**, không phải cấu hình API thực thi. Hạn chế CIDR theo danh sách client thật thay vì mở toàn bộ `10.42.0.0/16` nếu không cần.

Với **NFS**, permission group còn có lựa chọn liên quan ánh xạ/root squash theo tính năng hỗ trợ. Chọn mức bảo vệ chặn root client bị dùng như root NAS khi cần; không bật **no_squash** một cách rộng rãi chỉ để chữa lỗi `chown`. Với **SMB**, kết hợp permission group với ACL/AD khi cấu hình theo tài liệu hỗ trợ.

### 7.4. RAM khác permission group và OS file permissions

- **RAM** kiểm soát quyền quản trị API NAS: tạo/xóa file system, sửa permission group, tạo mount target và thao tác với backup.
- **Permission group** kiểm soát **client mạng** nào được NAS chấp nhận và mức quyền RO/RW tương ứng.
- **POSIX UID/GID, mode bits, ACL hoặc Windows ACL** kiểm soát user/process đọc/ghi file **sau khi** mount thành công.
- **Security Group** kiểm soát network traffic từ ECS/ENI; không thay thế quyền file.

Một ECS có RAM Role `AdministratorAccess` **không đương nhiên đọc được mọi file NAS** nếu nguồn mạng bị chặn hoặc user process thiếu quyền filesystem. Ngược lại, IP được phép mount không có nghĩa ứng dụng tự có quyền quản lý NAS bằng OpenAPI.

## 8. Thực hành NFSv3 trên ECS Linux

### 8.1. Chuẩn bị

Giả sử đã có:

```text
NAS type: General-purpose NAS, NFS protocol
Region: cùng Region với ECS lab
Mount target address: <mount-target>.nas.aliyuncs.com
ECS A: Alibaba Cloud Linux, thuộc VPC phù hợp
ECS B: Alibaba Cloud Linux, thuộc cùng VPC
Local mount directory: /mnt/orders-shared
```

Ký hiệu `<mount-target>.nas.aliyuncs.com` chỉ là placeholder; **phải lấy tên đầy đủ do NAS Console trả về**, không thêm ký tự ngoặc nhọn khi chạy lệnh.

Trên ECS dùng Alibaba Cloud Linux/CentOS/RHEL:

```bash
sudo yum install -y nfs-utils
sudo mkdir -p /mnt/orders-shared
```

Trên ECS Ubuntu/Debian:

```bash
sudo apt-get update
sudo apt-get install -y nfs-common
sudo mkdir -p /mnt/orders-shared
```

Sau khi xác nhận TCP/2049, quyền NAS và đường mạng, mount General-purpose NAS bằng NFSv3:

```bash
# Thay DNS name trong ví dụ bằng mount target address thực tế.
sudo mount -t nfs \
  -o vers=3,nolock,proto=tcp,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport \
  file-system-id.region.nas.aliyuncs.com:/ \
  /mnt/orders-shared
```

Đây là ví dụ theo tài liệu Alibaba Cloud cho **General-purpose NAS NFSv3**. Các tham số:

| Option | Ý nghĩa |
| --- | --- |
| `vers=3` | Chọn NFSv3 |
| `nolock` | Không sử dụng NFSv3 lock manager theo cấu hình ví dụ; xem yêu cầu app |
| `proto=tcp` | Sử dụng TCP |
| `rsize=1048576,wsize=1048576` | Kích thước block request/response đọc/ghi đề xuất |
| `hard` | Client tiếp tục retry I/O khi server tạm không trả lời thay vì trả lỗi quá sớm |
| `timeo=600` | Giá trị timeout theo đơn vị của NFS client, không phải 600 giây |
| `retrans=2` | Số lần retransmission theo cơ chế client |
| `noresvport` | Cho phép cổng nguồn không đặc quyền, hỗ trợ phục hồi kết nối |

**Hệ quả quan trọng của `hard`:** khi NAS/network không sẵn sàng, tiến trình đọc/ghi có thể **bị treo chờ I/O**; đây là trade-off để tránh báo lỗi ghi/đọc thiếu an toàn. Cần thiết kế timeout giám sát ở tầng ứng dụng và runbook xử lý mount bị gián đoạn. Không chuyển sang `soft` chỉ để làm lệnh trả về nhanh khi dữ liệu cần tính toàn vẹn.

### 8.2. Kiểm tra mount

```bash
findmnt /mnt/orders-shared
df -hT /mnt/orders-shared
mount | grep orders-shared
stat /mnt/orders-shared
```

Kiểm thử ghi/đọc bằng **file riêng chỉ dùng trong lab**:

```bash
# Chỉ chạy khi thư mục lab dành riêng đã được cấp quyền ghi.
echo "from ecs-a" | sudo tee /mnt/orders-shared/nas-lab-check.txt
cat /mnt/orders-shared/nas-lab-check.txt
```

Trên ECS B, mount **cùng file system** rồi:

```bash
cat /mnt/orders-shared/nas-lab-check.txt
echo "from ecs-b" | sudo tee -a /mnt/orders-shared/nas-lab-check.txt
```

Trở lại ECS A, đọc lại nội dung để xác nhận cùng dataset. **Không cho hai process cùng ghi append vào cùng file như cách chứng minh khả năng khóa/atomicity của ứng dụng**; lab chỉ thực hiện các thao tác tuần tự có kiểm soát.

### 8.3. Trường hợp NFSv4.0

Nếu ứng dụng cần NFSv4.0 và file system thuộc General-purpose NAS, thay mount options:

```bash
sudo mount -t nfs \
  -o vers=4,minorversion=0,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport \
  file-system-id.region.nas.aliyuncs.com:/ \
  /mnt/orders-shared
```

Không dùng `vers=4.1` hoặc `4.2` chỉ vì OS client hỗ trợ: NAS General-purpose tài liệu hiện tại quy định **NFSv4.0**. Kiểm chứng ứng dụng dùng file locks, caching và retry phù hợp; NFS locking không tự giải quyết mọi xung đột ghi file.

### 8.4. Extreme NAS có cú pháp khác

Đối với **Extreme NAS**, chỉ sử dụng NFSv3 và đường export theo ví dụ là `:/share`, khác `:/` của General-purpose NAS:

```bash
sudo mount -t nfs \
  -o vers=3,nolock,noacl,proto=tcp,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport \
  file-system-id.region.extreme.nas.aliyuncs.com:/share \
  /mnt/orders-shared
```

Những hostname ở ba lệnh đều là **mẫu định dạng**, không phải endpoint đang hoạt động. Nếu lệnh báo `access denied` hoặc `No such file or directory`, phải đối chiếu loại NAS và export path trước khi thay permission group.

## 9. Mount tự động và an toàn khi ECS khởi động lại

Manual mount không đảm bảo còn sau reboot. Với Linux, có thể dùng `/etc/fstab` hoặc chức năng **one-click mount** của NAS Console.

### 9.1. Ví dụ /etc/fstab

Sau khi đã thử **manual mount thành công**, thêm dòng sau vào `/etc/fstab` của ECS General-purpose NAS NFSv3:

```fstab
file-system-id.region.nas.aliyuncs.com:/ /mnt/orders-shared nfs vers=3,nolock,proto=tcp,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,_netdev,noresvport 0 0
```

`_netdev` giúp hệ thống nhận biết đây là filesystem cần mạng; số `0 0` không chạy dump/fsck như local disk. Với systemd, cần kiểm tra dependency vào network-online và chính sách boot failure của tổ chức; một số tình huống cần automount hoặc cơ chế retry để tránh ứng dụng khởi động trước khi NAS sẵn sàng.

**Đừng reboot ngay sau khi thêm fstab mà không kiểm tra.** Sao lưu cấu hình, chạy phép kiểm tra trong lab:

```bash
sudo umount /mnt/orders-shared
sudo mount -a -t nfs
findmnt /mnt/orders-shared
```

`umount` phải thực hiện khi không còn tiến trình đang dùng thư mục. Trong Production, tháo mount có thể làm ứng dụng lỗi: lên lịch bảo trì và dùng một máy test trước.

### 9.2. One-click mount trên NAS Console

Alibaba Cloud hỗ trợ **one-click mount cho NFS trên Linux ECS cùng VPC**; yêu cầu ECS `Running` và Cloud Assistant theo điều kiện OS. Có thể cấu hình tự động mount khi ECS restart. Chức năng này **không áp dụng cho SMB trên Windows** và không phải cách chuẩn để mount cross-VPC.

Nếu ECS được tạo tự động qua Auto Scaling, User Data/Cloud Assistant hoặc IaC phải bảo đảm lệnh mount/permission được áp dụng cho **mọi instance mới**, không chỉ ECS tạo ban đầu.

### 9.3. Mount vào thư mục đang có dữ liệu

Khi mount NAS lên một thư mục Linux đã chứa file, dữ liệu local **bị che tạm thời** bởi filesystem đang mount, chứ không tự di chuyển lên NAS. Sau unmount, file local có thể xuất hiện lại. Đây là nguyên nhân phổ biến khiến đội vận hành tưởng “mất dữ liệu” hoặc container đọc nhầm phiên bản.

**Quy trình an toàn:** tạo thư mục mount trống, xác nhận `findmnt` trước khi ứng dụng ghi, sao chép/migrate dữ liệu có kiểm soát, rồi mới cập nhật đường dẫn của ứng dụng.

## 10. Mount SMB trên Windows ECS

**Điều kiện:** General-purpose NAS với giao thức SMB, Windows ECS cùng VPC/Region theo cấu hình lab, mount target address thực tế, permission group cho phép IP ECS, kết nối TCP/445 hoạt động.

Ví dụ dùng Command Prompt trên Windows:

```bat
REM Thay hostname bằng mount target thực tế; myshare là tên share theo NAS.
net use Z: \\file-system-id.region.nas.aliyuncs.com\myshare
net use
```

Với Windows Server hiện đại, tài liệu NAS đề cập `New-SmbGlobalMapping` khi cần map drive cho nhiều user/process:

```powershell
New-SmbGlobalMapping -LocalPath "Z:" -RemotePath "\\file-system-id.region.nas.aliyuncs.com\myshare" -Persistent $true
Get-SmbGlobalMapping
```

Lệnh hiển thị ở đây là ví dụ; khi sử dụng phải thay đúng domain NAS và xem quyền chạy PowerShell. Không ghi password dạng plain text vào script khởi động, source code hoặc user data. Khi SMB dùng AD/ACL, sử dụng cơ chế nhận diện/credential được tổ chức chấp thuận và theo hướng dẫn NAS.

**Cảnh báo an toàn:** Một số phiên bản Windows Server mới có các mặc định như bắt buộc SMB signing và từ chối insecure guest. Tài liệu NAS có nêu thao tác thay đổi chính sách tương thích, nhưng **việc tắt SMB signing hoặc bật guest access làm thay đổi mức bảo vệ của hệ thống**. Chỉ thực hiện sau đánh giá an ninh, trong môi trường được phê duyệt; cân nhắc kiến trúc AD, phiên bản protocol hoặc giải pháp khác nếu không đáp ứng yêu cầu.

Kiểm tra trạng thái mapping, quyền đọc/ghi và ứng dụng thật. Mapping tạo trong phiên đăng nhập của Administrator không nhất thiết hiển thị cho một Windows service khác; cần xác nhận bối cảnh user/service đang chạy.

## 11. Mount target và NAS access point: không phải một

Một tính năng nâng cao của NAS là **access point**. Nó hữu ích khi một file system có nhiều ứng dụng/dataset và cần giới hạn thư mục gốc/identity theo phạm vi ứng dụng.

| Thành phần | Mount target thông thường | NAS access point |
| --- | --- | --- |
| Đối tượng | NAS file system theo endpoint VPC | Phương án truy cập có cấu hình ứng dụng/namespace |
| Hỗ trợ | General-purpose, Extreme theo protocol/quota | **General-purpose NAS NFS** |
| Điều khiển | Permission group, mạng, POSIX/ACL | Có thể thêm access point policy/RAM và access directory |
| Vận chuyển mã hóa | Theo cấu hình và tính năng NAS/client | **Bắt buộc NFS encryption in transit** khi ECS mount access point |
| Công cụ mount | OS NFS client/SMB client | `alinas` hoặc công cụ được Alibaba Cloud hỗ trợ |
| Dùng khi | Nhiều ECS cùng tin cậy trong VPC, quyền theo client IP | Nhiều ứng dụng cần mức quyền tách biệt hơn |

Không lấy lệnh `mount -t nfs` thông thường của mount target để thay cho thủ tục **access point + RAM policy + TLS**. NAS access point yêu cầu OS, Region và công cụ mount được hỗ trợ; kiểm tra tài liệu chức năng hiện hành.

Ví dụ **dòng fstab cho access point** theo tài liệu (chỉ dùng sau khi cấu hình access point thực và client `alinas`):

```fstab
access-point:/ /mnt/nas-ap alinas _netdev,tls,vers=3,ram 0 0
```

Dòng trên chỉ minh họa loại cơ chế; `access-point` phải thay bằng endpoint access point thực, policy RAM phải hợp lệ, và không dùng làm mẫu cho SMB/Extreme NAS.

## 12. Chia sẻ file giữa ECS, container và dịch vụ khác

### 12.1. Hai ECS sau Application Load Balancer

Trong bài toán Orders, ALB chuyển HTTP request đến ECS A hoặc ECS B. Nếu cả hai cùng mount `/mnt/orders-shared`, ứng dụng có thể lưu file vào cùng dataset.

Tuy nhiên, cần thiết kế:

- **Tên file duy nhất** để hai request không ghi đè nhau, ví dụ `invoices/<orderId>/<version>.pdf`.
- **Quy trình ghi an toàn**: viết file tạm, flush/close, sau đó rename theo semantics được hỗ trợ, không để client khác đọc file còn đang ghi dở.
- **Quyền theo user**: UID/GID của process `orders-api` trên hai ECS phải tương thích với quyền thư mục NAS.
- **Giám sát network share**: một backend bị mất NAS phải báo lỗi readiness phù hợp thay vì âm thầm ghi file vào thư mục local khi mount biến mất.
- **Cân nhắc OSS** nếu đây thực chất là tập object như ảnh và PDF, vì OSS có cơ chế riêng cho durability, lifecycle và truy cập bằng API.

### 12.2. Kubernetes/ACK

ACK có thể tích hợp NAS qua cơ chế StorageClass/PersistentVolume/PersistentVolumeClaim và CSI driver được hỗ trợ. Việc một Pod có `PersistentVolumeClaim` không tự bảo đảm đúng quyền và được đặt ở AZ phù hợp.

```mermaid
flowchart LR
    P1["Pod A / node AZ A"] --> PVC["PVC / PV qua NAS CSI"]
    P2["Pod B / node AZ B"] --> PVC
    PVC --> MT["NAS Mount Target"]
    MT --> F["General-purpose NAS filesystem"]
```

Khi dùng nhiều Pod đọc/ghi chung, cần kiểm tra access mode PV, POSIX UID/GID, SecurityContext, fsgroup, lock và behavior của CSI version. Không mặc định mọi StatefulSet có thể dùng cùng thư mục RWX mà không có cơ chế concurrency.

### 12.3. Function Compute, PAI và IDC

NAS có thể được dùng bởi FC/PAI và các dịch vụ khác theo tính năng tích hợp. Trường hợp on-premises cần kết nối private qua Express Connect/VPN/CEN theo hướng dẫn NAS và xây dựng mạng hai chiều cùng DNS; không mở public mount target cho Internet.

**Mạng và quyền** phải được kiểm tra riêng ở mỗi dịch vụ: FC cần VPC config và quyền mount phù hợp; PAI có yêu cầu storage/dataset; IDC có khác biệt latency và MTU. Không suy ra một lệnh mount Linux trên ECS được dùng nguyên vẹn cho mọi dịch vụ.

## 13. Quyền POSIX, SMB ACL và kiểm soát bảo mật dữ liệu

### 13.1. Quyền file khác quyền mount

Một client có thể mount NFS thành công nhưng không tạo file trong một thư mục nếu UID/GID không được phép. Ví dụ:

```text
NAS permission group:
  10.42.0.0/24 -> RW

NAS file:
  /reports owner uid=1001, gid=1001, mode=0750

ECS process:
  uid=2001, gid=2001

Kết quả:
  Network mount thành công
  Nhưng process có thể bị permission denied khi ghi /reports
```

Hãy xác minh user/process ID và ACL bằng `id`, `ls -ln`, `stat`, `getfacl` nếu có. Thay đổi owner/quyền phải được phê duyệt để tránh vô tình mở toàn bộ dataset.

### 13.2. RAM, encryption at rest và encryption in transit

Alibaba Cloud NAS hỗ trợ mã hóa dữ liệu lưu trữ theo các phương án được sản phẩm hỗ trợ, bao gồm NAS-managed key hoặc KMS/customer-managed key với những điều kiện riêng. **Encryption at rest** bảo vệ dữ liệu được lưu trên backend, không tự biến kết nối NFSv3 từ ECS thành kênh mã hóa.

Nếu cần mã hóa khi truyền qua mạng, kiểm tra cơ chế **NFS encryption in transit/access point**, SMB security và phiên bản dịch vụ; không chỉ bật tùy chọn encrypt lúc tạo file system rồi kết luận đã có TLS end-to-end. Với NFS access point, tài liệu yêu cầu kết nối có TLS.

KMS key bị vô hiệu hóa hoặc bị xóa có thể khiến dữ liệu mã hóa không truy cập được; cần quản trị lifecycle key, phân quyền RAM và phương án backup phù hợp.

### 13.3. Thực hành least privilege

1. Tạo permission group riêng theo môi trường, tránh dùng nhóm mở rộng mặc định trên Production.
2. Chỉ cấp network access cho CIDR thực sự cần; theo dõi tăng/giảm ECS hoặc thay IP do Auto Scaling.
3. Đặt quyền filesystem theo user service và thư mục, không để `0777` cho tất cả nếu không có lý do.
4. Không cấp NFS root/no_squash rộng khi có thể dùng root squash hoặc ánh xạ user phù hợp.
5. Ghi log các thay đổi mount target, permission group, backup và key theo quyền RAM.
6. Bảo vệ thông tin nhạy cảm trong NAS; không dùng NAS làm nơi thả secret cho mọi máy trong VPC.

## 14. Hiệu năng, khả năng chia sẻ và đa AZ

### 14.1. Latency và I/O profile

NAS đi qua mạng, nên độ trễ phụ thuộc đường kết nối, AZ, protocol, client kernel, số lần thao tác metadata, kích thước file và mức sử dụng hệ thống. Các workload nhiều **file rất nhỏ** có thể tốn thời gian vào metadata operations; còn workload tuần tự đọc file lớn chú trọng throughput.

| Workload | Metric cần đo | Hướng tối ưu |
| --- | --- | --- |
| Nhiều client đọc file lớn | MB/s, latency, concurrency | Đúng NAS tier, NFS mount options, bandwidth |
| Hàng triệu file nhỏ | IOPS và metadata latency | Tổ chức thư mục hợp lý, hạn chế thao tác list/stat thừa |
| Nhiều writer cùng file | Lock wait, lỗi ghi đè, retry | NFSv4.0 hoặc app-level locking theo nhu cầu |
| Web app đa AZ | p95 I/O, lỗi mount, read/write success | General-purpose cross-zone, thử lỗi mạng và readiness |
| Container PV | Pod mount time, permission errors | CSI config, mount target đúng VPC, UID/GID |
| Dữ liệu backup/archives | Storage used, cost, restore time | Capacity tier, lifecycle/recycle/backup policy |

Theo tài liệu Alibaba Cloud, NFSv3 thường là lựa chọn hiệu năng tốt cho General-purpose NAS nếu không cần locking đặc biệt, và Extreme NAS nên cùng AZ với compute để tránh suy giảm hiệu năng. Tuy nhiên, **benchmark đúng workload** mới cho biết lựa chọn phù hợp.

### 14.2. HA không đồng nghĩa có backup

General-purpose NAS có khả năng được client ở nhiều AZ truy cập, giúp ECS đa AZ dùng chung dataset. Nhưng:

- Nếu ai đó vô tình xóa file, lỗi vẫn ảnh hưởng tất cả client.
- Ransomware/credential bị lộ có thể mã hóa hoặc sửa dữ liệu share.
- Một application bug có thể ghi file sai dù hạ tầng NAS còn khỏe.
- Kết nối mạng đến mount target và DNS vẫn có thể gặp lỗi cục bộ.
- Đường đi từ ECS đến NAS không thay thế chiến lược DR khi mất cả Region.

Cần cấu hình **snapshot/recycle bin/Cloud Backup** theo khả năng của loại NAS, lịch retention và kiểm thử restore. Nếu có yêu cầu DR đa Region, phải thiết kế cơ chế replication/backup riêng và kiểm tra RPO/RTO, không dựa vào việc hai ECS cùng mount một NAS.

## 15. Tính phí và kiểm soát dung lượng

NAS thường được tính theo **lượng dữ liệu và loại file system**, nhưng cách tính khác nhau:

| Khoản mục | Khi nào phát sinh | Cách kiểm soát |
| --- | --- | --- |
| General-purpose NAS | Dung lượng sử dụng thực tế; biểu phí phân tầng theo Region/tier | Theo dõi lượng dữ liệu, số lượng phiên bản file, retention |
| Extreme NAS | Dung lượng **provisioned** và thời gian, có thể tính phí khi mới tạo | Chỉ cấp dung lượng/công suất cần, dọn lab sau test |
| Storage classes IA/Archive | Theo lifecycle và đặc tính truy xuất/khôi phục nếu bật | Xem minimum retention, retrieval và access pattern |
| Snapshot/recycle bin | Dữ liệu giữ lại và tính phí tính năng theo bảng giá | Giới hạn retention, tránh giữ dữ liệu tạm vô hạn |
| Cloud Backup | Backup storage/requests theo chính sách | Định lịch và thử restore, theo dõi vault size |
| Network và compute | ECS, cross-zone/VPC, VPN/CEN, route, log và monitoring theo dịch vụ | Tính tổng cost ứng dụng, không chỉ NAS |

Theo tài liệu 2026, **General-purpose NAS** thường chỉ phát sinh phí lưu trữ khi ghi dữ liệu; **Extreme NAS** tính phí từ dung lượng đã cấp ngay khi tạo. Resource plan/SCU có thể được dùng để bù phí theo điều kiện và Region.

Ví dụ dự toán minh họa:

```text
Tổng data share hiện tại: 350 GiB
Tăng trưởng dự kiến:       30 GiB/tháng
Retention recycle/backup:  theo chính sách thực

Month 1 cần dự trù storage khoảng:
350 + 30 = 380 GiB (chưa cộng bản sao/backup)

Monthly cost ≈ GiB billable theo giờ × unit price theo tier/Region
             + phí backup/snapshot/restore/network liên quan
```

Không tính General-purpose NAS bằng cách nhân **kích thước provisioned** như Extreme NAS. Một file system gần trống không có phí lưu trữ giống file system đã ghi đầy dữ liệu, và chính sách lifecycle/backup có thể làm chi phí khác dự đoán.

## 16. Khắc phục sự cố mount

### 16.1. Chuỗi điều tra theo lớp

```text
File system tồn tại, trạng thái hợp lệ?
  -> Có mount target đúng VPC/vSwitch?
  -> ECS phân giải DNS mount target?
  -> Có route và port TCP cần thiết?
  -> Permission group cho phép client IP?
  -> Client đúng NFS/SMB version và export/share path?
  -> Mount thành công?
  -> UID/GID/ACL cho phép app đọc/ghi?
  -> Dữ liệu có thực sự nằm trên NAS?
```

### 16.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/cách xử lý |
| --- | --- | --- |
| `No such file or directory` khi mount | Sai export path, NAS subdirectory chưa tồn tại, sai loại NAS | General-purpose dùng `:/`, Extreme dùng `:/share` theo lệnh mẫu; tạo subdir trước |
| `access denied by server while mounting` | IP/CIDR không nằm trong permission group, export path sai | Đối chiếu địa chỉ ECS, rule RO/RW, tên share |
| `Connection timed out` | Route, Security Group, NACL, firewall hoặc mount target không thông | Test DNS + TCP/2049/111 (NFS), TCP/445 (SMB) |
| `unknown filesystem type nfs` | Thiếu NFS client utilities | Cài `nfs-utils` hoặc `nfs-common` |
| Windows báo không tìm thấy share | Sai UNC `myshare`, TCP 445 bị chặn, mapping trong user khác | Test `Test-NetConnection`, kiểm tra UNC và context Windows |
| Mount được, app `Permission denied` | POSIX UID/GID/ACL, SMB AD hoặc root squash | `id`, `stat`, `ls -ln`, kiểm tra policy filesystem |
| App ghi vào NAS nhưng ECS khác không thấy | Hai client mount khác filesystem/subdirectory, hoặc một máy mất mount | So DNS name, `findmnt`, file ID và local mount path |
| Dữ liệu local biến mất sau mount | Mount che thư mục đã có file | Xác minh `findmnt` và unmount trong lab để kiểm tra local data |
| Boot ECS bị treo | fstab thiếu `_netdev`, network chưa sẵn, NAS không reachable | Test manual trước, cân nhắc systemd automount/retry |
| Lệnh `ls`/I/O bị treo | NFS hard mount trong lúc mất mạng hoặc NAS chậm | Kiểm tra network, metrics, dmesg; không force unmount khi ứng dụng còn ghi |
| NFSv4.0 báo operation not permitted | Kernel/hostname trùng hoặc cấu hình v4/lock | Đối chiếu FAQ NFSv4.0, host identity và mount option |
| Windows lỗi SMB signing/guest | Cấu hình security OS mới không tương thích mặc định | Đánh giá giải pháp được tổ chức chấp thuận; không vô hiệu bảo mật tùy tiện |
| Chi phí NAS vẫn tăng sau xóa ECS | File system, backup, snapshot hoặc provisioned capacity còn tồn tại | Xem NAS/billing, retention và phụ thuộc trước khi xóa |

### 16.3. Lệnh chẩn đoán Linux

```bash
# Chỉ đọc để chẩn đoán.
getent hosts file-system-id.region.nas.aliyuncs.com
findmnt /mnt/orders-shared
df -hT /mnt/orders-shared
mount | grep nfs
id
ls -ldn /mnt/orders-shared

# Có thể kiểm tra đường TCP nếu hệ điều hành có công cụ.
nc -zv file-system-id.region.nas.aliyuncs.com 2049
```

Với Windows:

```powershell
Resolve-DnsName file-system-id.region.nas.aliyuncs.com
Test-NetConnection file-system-id.region.nas.aliyuncs.com -Port 445
Get-SmbGlobalMapping
```

**Lưu ý:** `nc` thành công chỉ chứng minh đường TCP tới port mở, **không chứng minh file permissions hoặc NFS protocol hoạt động**. Khi ứng dụng đang ghi, tuyệt đối không thử `umount -f` hoặc xóa mount target trên Production nếu chưa đánh giá tính toàn vẹn dữ liệu.

## 17. Bài thực hành: thư mục hóa đơn chung cho hai ECS

### 17.1. Bối cảnh lab

Nhóm phát triển có hai Linux ECS `orders-a`, `orders-b` ở hai AZ trong cùng VPC. Cần chia sẻ thư mục `/mnt/orders-shared` để cả hai máy có thể đọc các file hóa đơn. Không dùng dữ liệu khách hàng thật; lab tạo một General-purpose NAS NFS file system và **mount target với permission group giới hạn**.

Đầu vào minh họa:

```text
VPC:          10.42.0.0/16
ECS A:        10.42.0.20  (AZ A)
ECS B:        10.42.1.20  (AZ B)
Allowed CIDR: 10.42.0.0/24, 10.42.1.0/24
NAS type:     General-purpose
Protocol:     NFSv3 (hoặc NFSv4.0 nếu lab kiểm thử locking)
Mount target: lấy từ NAS Console
Mount path:   /mnt/orders-shared
```

### 17.2. Các nhiệm vụ

1. **Giải thích lựa chọn:** vì sao NAS phù hợp file share trên hai ECS; đối chiếu trường hợp nên dùng OSS hoặc ESSD.
2. **Chọn loại NAS:** General-purpose/Extreme, NFS/SMB và lý do chọn General-purpose NFS cho Linux ECS đa AZ.
3. **Tạo NAS:** chọn Region, tier, protocol và encryption theo lab; tạo file system và mount target trong VPC. Ghi mount target DNS address.
4. **Cấp quyền mạng:** tạo permission group chỉ cho phép `10.42.0.0/24`, `10.42.1.0/24` có RW; không mở CIDR quá rộng. Xem xét SG/NACL và TCP liên quan.
5. **Mount ECS A/B:** cài NFS client, dùng lệnh mount chính thức, kiểm tra `findmnt` và `df -hT`; đọc/ghi file kiểm chứng tuần tự.
6. **Quyền filesystem:** tạo thư mục `/invoices` với UID/GID và mode phù hợp ứng dụng; xác minh user không được phép bị từ chối.
7. **Tính bền vững:** cấu hình fstab/_netdev trên một máy lab, kiểm thử mount lại sau restart trong thời gian được phép.
8. **Thử lỗi:** tạm thời chặn TCP trong lab hoặc chỉnh permission group để quan sát lỗi; khôi phục ngay theo runbook. **Không xóa NAS đang chứa dữ liệu thật.**
9. **Hiệu năng:** đo đọc/ghi một file lớn và một lô file nhỏ; ghi nhận khác biệt mà không kết luận toàn hệ thống chỉ từ một phép thử.
10. **Backup và chi phí:** đề xuất retention cho recycle bin/snapshot/Cloud Backup, đo dung lượng và lập bảng tính phí General-purpose NAS so với Extreme NAS.

### 17.3. Bảng nghiệm thu

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Kiểm tra file system và mount target | Đúng Region, VPC, loại NFS và permission group |
| T02 | ECS A mount root của NAS | `findmnt` hiển thị nguồn NAS thực |
| T03 | ECS B mount cùng NAS | Nhìn thấy file được ECS A tạo |
| T04 | ECS B ghi file khác, ECS A đọc | Nội dung hợp lệ, không nhầm local disk |
| T05 | Client ngoài CIDR thử mount trong lab | Bị từ chối đúng chính sách |
| T06 | User không có quyền thư mục thử ghi | Bị POSIX permission/ACL chặn |
| T07 | ECS restart và remount | Mount tồn tại khi hệ thống trở lại; app khởi động đúng |
| T08 | Chặn TCP/2049 có kiểm soát | Ghi nhận lỗi/timeout, khôi phục mạng và đọc/ghi lại |
| T09 | Backup/restore file test | Khôi phục từ cơ chế NAS đã chọn, file đúng nội dung |
| T10 | Thu dọn tài nguyên | Không xóa dữ liệu cần giữ; không còn phí lab ngoài retention |

**Đầu ra:** sơ đồ NAS/VPC/ECS, thông số file system/mount target, bảng permission group, lệnh mount và kết quả, bằng chứng hai ECS nhìn thấy cùng file, log lỗi, kế hoạch backup/restore và ước lượng chi phí. Nếu không có tài khoản/quota phù hợp, nộp phương án thiết kế cùng lệnh và ma trận kiểm thử ở dạng dự kiến, **không gọi kết quả giả lập là kết quả đã đo**.

## 18. Checklist Production

- [ ] Chọn đúng NAS hay OSS/ESSD theo kiểu dữ liệu và API truy cập.
- [ ] Đúng file system type, storage class, NFS/SMB protocol, Region và AZ placement.
- [ ] Có mount target DNS thực trong VPC/vSwitch phù hợp, nằm trong quota.
- [ ] Security Group/NACL/route chỉ cho client cần thiết tới port NAS phù hợp.
- [ ] Permission group giới hạn IP/CIDR, RO/RW và root squash theo rủi ro.
- [ ] Client cài đúng NFS/SMB version; export path chuẩn (`:/`, `:/share`, `myshare`).
- [ ] UID/GID/ACL, user process và folder ownership đáp ứng nghiệp vụ.
- [ ] Mount thử thành công trước khi cấu hình fstab/automatic mount và reboot.
- [ ] App không âm thầm ghi vào local directory khi mount chưa sẵn sàng.
- [ ] Có kiểm thử multi-client, đồng thời ghi/đọc, locking và restore dữ liệu.
- [ ] Có mã hóa at rest/in transit theo yêu cầu, KMS key lifecycle và policy RAM.
- [ ] Có giám sát capacity, IOPS, throughput, lỗi client, trạng thái backup và chi phí.
- [ ] Có owner, lịch retention/recycle/backup, kế hoạch DR và rollback khi đổi storage class.
- [ ] Chỉ xóa mount target/file system khi đã unmount client, xác nhận backup và hết phụ thuộc.

## 19. Tài liệu Alibaba Cloud tham khảo

Những trang sau giúp kiểm tra giới hạn và lệnh chính thức cho Region/loại NAS đang dùng:

- [NAS — Mount scenarios and decision](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes) — cùng VPC, protocol, loại client và giới hạn.
- [NAS — Terms and architecture](https://www.alibabacloud.com/help/en/nas/product-overview/terms) — file system, mount target, permission group, access point.
- [NAS — Create a file system](https://www.alibabacloud.com/help/en/nas/user-guide/create-a-file-system) — chọn class, NFS/SMB, encryption và recycle bin.
- [NAS — Manage mount targets](https://www.alibabacloud.com/help/en/nas/user-guide/manage-mount-targets) — VPC/vSwitch, endpoint, quota và các cổng NAS.
- [NAS — Mount an NFS file system on Linux ECS](https://www.alibabacloud.com/help/en/nas/user-guide/mount-an-nfs-file-system-on-a-linux-ecs-instance) — lệnh NFSv3/v4.0, Extreme NAS và fstab.
- [NAS — Mount SMB on Windows](https://www.alibabacloud.com/help/en/nas/user-guide/mount-smb-protocol-file-system-on-windows-system) — drive mapping, `myshare`, Windows.
- [NAS — One-click mount on Linux ECS](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-file-system-on-an-ecs-instance-by-using-the-nas-console) — điều kiện cùng VPC và Cloud Assistant.
- [NAS — Manage permission groups](https://www.alibabacloud.com/help/en/nas/security-and-compliance/manage-a-permission-group) — CIDR, read/write và quyền NFS.
- [NAS — Access point overview](https://www.alibabacloud.com/help/en/nas/user-guide/access-point-overview/) — truy cập NFS được mã hóa và access point policy.
- [NAS — NAS mount FAQ](https://www.alibabacloud.com/help/en/nas/user-guide/other-issues) — khác AZ, file bị che, lỗi kernel NFSv4.0.
- [NAS — Troubleshoot mount failures](https://www.alibabacloud.com/help/en/nas/user-guide/fix-mount-issues) — DNS/network/permission group và export path.
- [NAS — Billing FAQ](https://www.alibabacloud.com/help/en/nas/product-overview/billing-faq) — phí General-purpose và Extreme.
- [NAS — Back up General-purpose NAS](https://www.alibabacloud.com/help/en/nas/user-guide/back-up-files-from-a-general-purpose-nas-file-system) — lịch backup và restore.

**Ghi chú:** Tên máy, CIDR, mount target, đường dẫn và chi phí trong bài là ví dụ. Chế độ protocol, quota mount target, tier, encryption, cổng và giá có thể khác theo Region và thời điểm. Trước triển khai Production, xác minh với tài liệu NAS hiện hành và kiểm thử đúng luồng ứng dụng trong môi trường được phép; **một mount thành công chưa đủ để bảo đảm quyền file, khả năng chịu lỗi và an toàn dữ liệu**.
