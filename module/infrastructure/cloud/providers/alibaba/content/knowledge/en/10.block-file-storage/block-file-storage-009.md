# Phân quyền tệp, truy cập đồng thời và khóa tệp trên Alibaba Cloud NAS

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Mô tả các lớp kiểm soát quyền truy cập một tệp trên **Apsara File Storage NAS**: VPC, mount target, permission group, danh tính Linux/Windows, mode bits và ACL.
2. Phân biệt **NFSv3**, **NFSv4.0** và **SMB**; chọn giao thức theo loại client và yêu cầu nhiều máy truy cập đồng thời.
3. Cấu hình quyền trên Linux bằng **UID/GID, chmod/chown, POSIX ACL** và **NFSv4 ACL**, tránh sai lệch danh tính giữa ECS và pod ACK.
4. Giải thích việc xác thực SMB qua **Active Directory (AD)**, quyền kiểu Windows ACL và giới hạn của truy cập anonymous/Everyone.
5. Phân biệt **chia sẻ không gian tệp**, **tính nhất quán dữ liệu**, **khóa tệp** và **giao dịch**; biết trường hợp cần khóa và trường hợp nên tách tệp.
6. Áp dụng quy trình đọc/ghi có điều phối bằng lock, file tạm và rename, xử lý retry, cache client, mất mạng và lỗi lock.
7. Thiết kế thư mục chung cho ứng dụng ECS/ACK có bảo mật, giám sát, backup, tối ưu hiệu năng và kiểm soát chi phí.

## 1. NAS dùng chung khác với ổ đĩa riêng của ECS

Trong module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng có thể chạy trên ECS, ACK hoặc Function Compute; dữ liệu quan hệ ở ApsaraDB RDS, đối tượng tĩnh ở OSS, còn **File Storage NAS** cung cấp một **hệ thống tệp được mount** và truy cập bằng những API file quen thuộc. Ví dụ hai ECS cùng phục vụ ứng dụng Spring Boot cần dùng chung các tài liệu đầu vào do khách hàng tải lên, hoặc nhiều worker xử lý cùng một kho file.

~~~mermaid
flowchart TB
    subgraph VPC["Alibaba Cloud VPC"]
      A["ECS-A: API / worker"]
      B["ECS-B: API / worker"]
      K["ACK Pod: processor"]
      MT["NAS mount target"]
      A -- "NFS" --> MT
      B -- "NFS" --> MT
      K -- "NAS PVC / NFS" --> MT
    end
    MT --> NAS["NAS file system\n/shared/orders, /shared/assets"]
    IAM["Mount permission group + POSIX/NFSv4 ACL"] -. "Kiểm soát truy cập" .-> NAS
~~~

Khác biệt quan trọng:

| Tiêu chí | **ECS cloud disk** | **NAS** | **OSS** |
| --- | --- | --- | --- |
| Kiểu dữ liệu | Block device, tạo filesystem trên OS | File và thư mục qua NFS/SMB | Object qua API HTTP/SDK |
| Cách truy cập | Gắn disk vào ECS theo khả năng hỗ trợ | Mount cùng filesystem trên nhiều client | Get/Put/List object |
| Truy cập đồng thời | Phụ thuộc loại disk và multi-attach, không tự bảo đảm filesystem an toàn | Nhiều ECS/pod có thể mount đồng thời | Nhiều client dùng object API |
| Phân quyền | OS filesystem, disk controls | Permission group + POSIX/NFSv4 ACL hoặc SMB ACL | Bucket policy, RAM, STS, signed URLs |
| Phối hợp ghi | Do ứng dụng/filesystem quyết định | File lock, rename và quy tắc NFS/SMB | Versioning, conditional requests và logic ứng dụng |
| Phù hợp | Boot disk, dữ liệu riêng của một VM | Home directory, shared artifacts, pipelines, dữ liệu chung dạng file | Media, backup object, nội dung tĩnh lớn |

**Một NAS mount thành công không chứng minh mọi user đều được phép đọc file.** Ngược lại, file có chmod 777 vẫn không thể truy cập từ ECS bị NAS permission group chặn. Cần xem toàn bộ đường đi.

## 2. Giao thức NAS: chọn trước khi thiết kế quyền và khóa

Alibaba Cloud NAS hỗ trợ các protocol phổ biến nhưng phạm vi phụ thuộc loại filesystem:

| Loại NAS / giao thức | Trường hợp nên dùng | Truy cập và khóa cần lưu ý |
| --- | --- | --- |
| **General-purpose NAS – NFSv3** | Linux ECS/ACK, đọc nhiều, ghi độc lập từng file | Theo hướng dẫn NAS, tốt khi các ECS **không cần cùng sửa một file đồng thời**; đặc tính khóa hạn chế |
| **General-purpose NAS – NFSv4.0** | Nhiều Linux client cần sửa cùng file và dùng lock | NFSv4.0 **stateful** và có hỗ trợ file locking |
| **Extreme NAS – NFSv3** | Workload tương thích dịch vụ Extreme NAS | Không áp dụng hướng dẫn NFSv4.0 cho Extreme NAS |
| **General-purpose NAS – SMB** | Windows ECS, file share, nhóm AD | SMB ACL, share modes, opportunistic locking theo client |

Theo tài liệu NAS cập nhật tháng 11/2026, **General-purpose NAS hỗ trợ NFSv3 và NFSv4.0**, còn **Extreme NAS hỗ trợ NFSv3**; không giả định NAS đã hỗ trợ NFSv4.1/4.2 chỉ vì Linux client có tùy chọn đó. SMB hỗ trợ các phiên bản tương thích như SMB 2.1 và 3.0 theo tài liệu sản phẩm. NFS thường phù hợp cho Linux và container, còn SMB phù hợp Windows.

**Nguyên tắc thiết kế:** Nếu nhiều instance **cùng ghi hoặc khóa cùng file**, ưu tiên xem xét **NFSv4.0** và kiểm chứng hành vi lock trên client. Không mount cùng một filesystem bằng NFSv3 và NFSv4.0 rồi mong hai giao thức luôn nhận biết chung trạng thái khóa. Không giả định hai filesystem NAS có protocol khác nhau sẽ tự chia sẻ cùng nội dung.

### 2.1. Ba vấn đề độc lập thường bị nhầm

1. **Khả năng nhìn thấy cùng đường dẫn:** ECS-A và ECS-B mount cùng NAS nên đều có thể tìm thấy một file.
2. **Quyền truy cập:** Client IP, UID/GID, ACL hoặc AD identity có được phép mở/đọc/ghi/xóa file không?
3. **Điều phối cập nhật:** Nếu hai tiến trình cùng sửa file, ai được ghi trước và bên còn lại đọc phiên bản nào?

Một mô hình quyền hoàn hảo **không tự giải quyết race condition**. Một lock hợp lệ cũng **không cấp quyền** cho tiến trình chưa có quyền ghi; chúng là hai lớp chức năng khác nhau.

## 3. Bốn lớp kiểm soát quyền truy cập trên NAS

~~~mermaid
flowchart TD
    REQ["Client cần mở /shared/report.csv"] --> NET{"VPC, route, SG, firewall cho phép?"}
    NET -- "Không" --> BLOCK1["Timeout / mount failure"]
    NET -- "Có" --> GROUP{"NAS mount target permission group cho phép?"}
    GROUP -- "Không" --> BLOCK2["Mount/access denied"]
    GROUP -- "Có" --> ID["Xác định UID/GID hoặc AD identity"]
    ID --> FILE{"Mode / ACL trên tệp, thư mục cho phép?"}
    FILE -- "Không" --> BLOCK3["Permission denied / Access denied"]
    FILE -- "Có" --> OPEN["Thực hiện file operation"]
    OPEN --> LOCK["Nếu cần: lock và đồng bộ dữ liệu"]
~~~

### 3.1. Lớp 1 – Network và mount target

NAS cung cấp **mount target** trong VPC để máy tính truy cập filesystem. Phải xác nhận Region, mount target address, reachability và permission group. Kịch bản thông thường mount NAS từ ECS **cùng VPC với mount target**; một số kiến trúc liên VPC/Region qua CEN, VPN hoặc Express Connect được hỗ trợ theo cấu hình/giới hạn tương ứng, nhưng **không mặc định thông mạng khi có route**.

Các cổng mạng cần kiểm tra tùy protocol: NFSv4 thường dùng **TCP 2049**, NFSv3 có thể liên quan **2049/111** và RPC dịch vụ bổ sung theo mount, SMB dùng **TCP 445**. Kiểm tra security group outbound, network ACL, OS firewall và cấu hình mount target. Không mở rộng 0.0.0.0/0 nếu chỉ vài ECS cần truy cập.

### 3.2. Lớp 2 – Permission group của NAS

**Permission group** trên Alibaba Cloud NAS là whitelist mạng gắn với mount target, xác định **source CIDR/IP**, quyền **Read-only hoặc Read/Write**, quy tắc mapping người dùng NFS và **priority**. Theo tài liệu 08/10/2026, default permission group trong VPC cấp quyền đọc/ghi cho mọi IP nội bộ trong phạm vi truy cập, không giới hạn Linux user. Nó **không phải một chính sách production an toàn theo mặc định** nếu VPC có nhiều nhóm workload.

Nên tạo **custom permission group** chỉ cấp mạng/vSwitch hoặc IP của các node hợp lệ.

| Field | Ví dụ | Lý do |
| --- | --- | --- |
| Authorized IP/CIDR | 10.64.16.0/24 | Chỉ ECS của app AZ A |
| Authorized IP/CIDR | 10.64.17.0/24 | ECS app AZ B |
| Read/write | RDWR | Ứng dụng upload và cập nhật tệp |
| Read-only | RDONLY | Worker chỉ đọc hoặc service phân tích |
| User permissions | root_squash | Không để client root có quyền root trên NAS |
| Priority | 1–100, số nhỏ ưu tiên cao | Xử lý khi nhiều CIDR match |

**UserAccessType** của NFS:

- **no_squash (No Anonymity):** client UID 0/root vẫn mang quyền root ở phía NAS; chỉ áp dụng khi cần và đã tin tưởng nguồn.
- **root_squash (Root User Anonymity):** map client root thành danh tính **nobody**, giảm nguy cơ root từ một máy thay mọi file.
- **all_squash (General Anonymity):** map **mọi** user client thành nobody, không phù hợp nếu cần phân biệt UID/GID per-user trên NAS.

Tùy protocol, các trường mapping user này **không có tác dụng với SMB**. Một mount target gắn **một permission group**, còn một permission group có thể áp dụng cho nhiều mount target. Khi có các rule CIDR chồng nhau, rule ưu tiên cao hơn (số nhỏ hơn) thắng; nên tránh rule trùng mức ưu tiên để hành vi rõ ràng.

**Không nhầm root_squash với chmod.** root_squash quyết định danh tính NFS server thấy khi client root truy cập; chmod hoặc ACL vẫn xác định file nào danh tính đó có thể mở.

### 3.3. Lớp 3 – UID/GID, quyền file và directory trên Linux

NFS không tự đồng bộ username giữa các Linux ECS. Quyền được quyết định bằng **UID/GID dạng số**, còn hiển thị username phụ thuộc cơ sở user local như /etc/passwd. Hai máy có thể có cùng tên **appuser** nhưng:

~~~text
ECS-A: appuser  UID=1001  GID=2001
ECS-B: appuser  UID=1007  GID=2001

NAS file: owner UID=1001, group GID=2001, mode=0640

ECS-A appuser: là owner, có thể đọc và ghi.
ECS-B appuser: không phải owner; chỉ có quyền group đọc.
~~~

Vì vậy trước khi mount NAS dùng chung phải đồng bộ **numeric UID/GID** của service account và group trên mọi ECS và các container liên quan. Có thể dùng một hệ thống identity provisioning hoặc cấu hình image cố định; **không** chỉ so sánh chuỗi tên account.

Lệnh xác minh:

~~~bash
id appuser
id
stat -c '%n %u:%g %a' /mnt/nas/shared/report.csv
ls -ldn /mnt/nas/shared
namei -l /mnt/nas/shared/report.csv
~~~

**r/w/x** với directory khác file:

| Quyền | File | Directory |
| --- | --- | --- |
| **r** | Đọc nội dung file | Liệt kê tên file trong directory |
| **w** | Sửa nội dung file | Tạo/xóa/đổi tên entry khi có quyền đi vào |
| **x** | Chạy file nếu phù hợp | Đi xuyên directory để truy cập entry |

Muốn mở /shared/project/report.csv, user phải có quyền **x trên tất cả thư mục cha**. Quyền xóa/rename thường phụ thuộc **thư mục chứa file**, không chỉ bit w của chính file. NAS NFS có các đặc tính/giới hạn POSIX riêng, nên không mặc định mọi bit đặc biệt hoạt động giống filesystem cục bộ.

Ví dụ permission theo nhóm trong một lab:

~~~bash
# Chỉ chạy trên thư mục LAB do bạn sở hữu; cần quyền được phê duyệt.
sudo groupadd -g 2001 shopfiles
sudo useradd -u 1001 -g 2001 -M -s /usr/sbin/nologin shopapp

sudo mkdir -p /mnt/nas/lab-shop
sudo chown 1001:2001 /mnt/nas/lab-shop
sudo chmod 0770 /mnt/nas/lab-shop

stat -c '%n %u:%g %a' /mnt/nas/lab-shop
~~~

**Lưu ý:** UID/GID 1001/2001 là số **minh họa**; phải kiểm tra chưa được dùng và chuẩn hóa trên toàn bộ client. Khi root_squash bật, thao tác chown của root client có thể trả **Operation not permitted**; cần dùng owner, identity hoặc chính sách mount phù hợp thay vì mặc định tắt bảo vệ.

### 3.4. Lớp 4 – ACL trên từng file/directory

**Access Control List (ACL)** cho phép cấp quyền chi tiết hơn owner/group/other. NAS hiện hỗ trợ **POSIX ACL cho NFSv3** và **NFSv4 ACL cho NFSv4.0** khi bật tính năng NFS ACL ở file system. Hai mô hình có cách kế thừa/quyền khác nhau, không nên trộn.

Để bật: **NAS console → File System List → chọn file system → Access Control → Enable NFS ACL**; hoặc dùng API quản trị phù hợp. Nếu tắt NFS ACL sau khi đã dùng, các ACE mở rộng sẽ bị xóa theo hành vi sản phẩm, có thể thay đổi quyền nhiều file. Hãy sao lưu bảng quyền và đánh giá tác động.

## 4. POSIX mode và POSIX ACL trên NFSv3

### 4.1. Cấu trúc quyền cơ bản

Một file có mode **0640**:

~~~text
 -rw-r-----
  ^^^ ^^^ ^^^
 owner group other
  rw-  r--  ---
~~~

Với NFS, owner/group là **UID/GID dạng số**; hiển thị bằng tên có thể khác trên từng ECS. Mode thường được kiểm tra bằng **ls -ln** và **stat**; không dùng chmod 777 để chữa lỗi permission vì sẽ cấp quá rộng.

### 4.2. POSIX ACL cho nhóm bổ sung

Giả sử nhóm **shopapp** cần đọc/ghi, nhóm **audit** chỉ đọc file báo cáo. Với **General-purpose NAS mount NFSv3** và **NFS ACL đã bật**, một quản trị viên được phép có thể đặt ACL như sau:

~~~bash
# Ví dụ giả định đã tồn tại các group này trên mọi client.
getfacl /mnt/nas/lab-shop

sudo setfacl -m g:shopapp:rwx /mnt/nas/lab-shop
sudo setfacl -m g:audit:r-x /mnt/nas/lab-shop
sudo setfacl -m o::--- /mnt/nas/lab-shop

# Quyền kế thừa cho file/subdir tạo mới bên dưới.
sudo setfacl -d -m g:shopapp:rwx /mnt/nas/lab-shop
sudo setfacl -d -m g:audit:r-x /mnt/nas/lab-shop
sudo setfacl -d -m o::--- /mnt/nas/lab-shop

getfacl /mnt/nas/lab-shop
~~~

**Điểm tinh tế về directory:** Group có **r-x trên directory** có thể liệt kê và đi vào, nhưng quyền đọc **nội dung file mới** còn phụ thuộc ACL được kế thừa và mode của file khi tạo. Hãy kiểm thử trên một file mới thật bằng user không có sudo, thay vì chỉ nhìn default ACL.

Lệnh quản lý:

| Lệnh | Mục đích |
| --- | --- |
| **getfacl file** | Xem POSIX ACL và default ACL |
| **setfacl -m g:team:rwx path** | Thêm/sửa quyền nhóm |
| **setfacl -d -m ... directory** | Đặt ACL kế thừa |
| **setfacl -x g:team path** | Xóa ACE của nhóm |
| **setfacl -b path** | Xóa các extended ACE; cần cực kỳ cẩn trọng |

Theo tài liệu NAS 2026, **mask** của POSIX ACL có hành vi được tính tự động dựa trên các quyền áp dụng; không nên giả định có thể sửa mask bằng mọi lệnh như filesystem cục bộ. NAS có khác biệt về quan hệ giữa **other** và **everyone**, cũng như cách chmod ảnh hưởng ACL. Với thư mục chứa dữ liệu nhạy cảm, luôn giảm quyền **other** tối đa và dùng một mô hình quyền nhất quán.

### 4.3. Vì sao không nên áp dụng ACL đệ quy mù quáng?

**setfacl -R** chạy trên hàng triệu file tạo khối lượng thao tác metadata lớn, gây latency và tăng thời gian chạy. Thường tốt hơn khi:

1. Quy hoạch group/UID trước.
2. Gán ACL cho directory gốc có kiểm soát.
3. Đặt default ACL cho file tạo mới.
4. Chỉ migrate ACL của file cũ theo batch đã kiểm kê.

Sau thay đổi, test **allow/deny** bằng danh tính thật, ghi lại ACL để phục hồi nếu xảy ra lỗi.

## 5. NFSv4 ACL: quyền chi tiết và những giới hạn Alibaba Cloud

NFSv4.0 là giao thức stateful, hỗ trợ khóa file và mô hình **NFSv4 ACL** khác POSIX ACL. Một ACE có dạng **type:flags:principal:permissions**. NAS hiện chỉ hỗ trợ **Allow ACE** cho NFSv4 ACL; **Deny, Audit, Alarm** không có hiệu lực như một số triển khai NFS khác.

| Thành phần | Ví dụ | Chú ý |
| --- | --- | --- |
| Principal | OWNER@, GROUP@, EVERYONE@, numeric UID/GID | Đồng bộ UID/GID giữa các ECS |
| Type | A = Allow | Không giả định Deny ACE hoạt động |
| Flags | Kế thừa file/directory, group flag | Khác với POSIX default ACL |
| Permissions | Read, write, append, delete children... | Một số quyền cần kết hợp bit mới có tác dụng |

Xem quyền trên **NFSv4.0** với công cụ phù hợp:

~~~bash
nfs4_getfacl /mnt/nas/lab-shop
stat /mnt/nas/lab-shop
~~~

Một thao tác minh họa với numeric UID (chỉ thực hiện trong lab và sau khi kiểm tra công cụ nfs4-acl-tools):

~~~bash
# Cấp nhóm hoặc UID sau khi đã hiểu flags và policy; ví dụ UID 1001.
# Trước khi thay đổi, đọc nfs4_getfacl và lưu bản ACL gốc.
sudo nfs4_setfacl -a A::1001:RWX /mnt/nas/lab-shop
nfs4_getfacl /mnt/nas/lab-shop
~~~

Các shorthand **R/W/X** được Alibaba Cloud NAS mô tả để quy đổi sang tập quyền NFSv4 tương ứng. **Không sao chép ACL của Linux ext4 rồi áp dụng máy móc lên NFSv4**; riêng quyền write/append có quan hệ phụ thuộc, quyền delete child thuộc directory và inheritance khác POSIX ACL.

**Tránh trộn:** Khi đã quyết định dùng NFSv4 ACL, đừng quản lý chéo bằng NFSv3 POSIX ACL và chmod hàng loạt. Hai hệ thống ACE có khả năng chuyển đổi giới hạn, mất ngữ nghĩa và ảnh hưởng kế thừa. Chọn **một NFS protocol/ACL model chính** cho filesystem và ghi vào tài liệu kiến trúc.

## 6. SMB ACL cho Windows: AD identity và quyền chia sẻ

Với Windows ECS, Alibaba Cloud NAS SMB hỗ trợ chia sẻ file theo giao thức SMB. **SMB ACL** có thể tích hợp với **Active Directory (AD)** để dùng danh tính user/group và các quyền kiểu Windows/NTFS (Security tab, inheritance). Nếu **không kết nối AD**, ACL không thể chỉnh đầy đủ theo danh tính, truy cập mang ý nghĩa anonymous/Everyone theo mô hình sản phẩm.

### 6.1. Hai chế độ sử dụng

| Chế độ | Nhận diện user | Quyền và lưu ý |
| --- | --- | --- |
| **Không nối AD** | Anonymous/Everyone | Không có phân quyền chi tiết theo người dùng AD; tránh cho dữ liệu cần bảo vệ |
| **SMB với AD và ACL** | AD user/group (SID) | Có thể đặt ACL theo nhóm như finance-ro, finance-rw |
| **SMB super admin** | Principal được cấu hình qua console | Phục hồi quyền khi file bị khóa ACL sai; phải kiểm soát chặt |

Theo tài liệu Alibaba Cloud SMB ACL cập nhật tháng 10/2026, root directory mặc định của SMB ACL có các ACE như **SYSTEM, Administrators, Everyone (chỉ thư mục gốc), CREATOR OWNER** với phạm vi kế thừa cụ thể. Không coi **Everyone** mặc định là policy dữ liệu an toàn. Có thể cấu hình tắt **Allow Anonymous Access** và chỉ cho danh tính domain hợp lệ.

### 6.2. Mount Windows qua SMB

Địa chỉ ví dụ dưới đây là placeholder; mount target thực lấy trong NAS console. Trong Command Prompt Windows ECS cùng mạng được phép:

~~~bat
net use Z: \\file-system-id.region.nas.aliyuncs.com\myshare
net use
~~~

Với Windows Server 2019 trở lên, có thể cân nhắc **New-SmbGlobalMapping** khi cần share xuất hiện cho nhiều session theo tài liệu. Với AD, sử dụng identity được cấp quyền và cơ chế quản lý credential an toàn. **Không nhúng password plaintext vào batch script** hoặc log command.

### 6.3. Thiết kế quyền thư mục SMB theo nhóm AD

Giả sử thư mục **Z:\finance** chứa báo cáo:

- Nhóm **FinanceWriters**: Modify/Write theo nhu cầu.
- Nhóm **FinanceReaders**: Read & Execute.
- Nhóm khác: không được cấp quyền; hạn chế quyền Everyone và inheritance không mong muốn.
- Nhóm quản trị được kiểm soát: có đường khôi phục ACL trong trường hợp cấu hình sai.

Chỉnh bằng Windows **Properties → Security**, PowerShell ACL hoặc công cụ được Alibaba Cloud hỗ trợ. Với SMB AD của NAS, tài liệu có lưu ý việc quản lý ACL bằng File Explorer trên đường UNC trực tiếp có thể gặp lỗi xác minh AD; trong trường hợp đó, dùng **local symbolic link** theo hướng dẫn sản phẩm và đường dẫn quản trị phù hợp, không tự mở rộng quyền Everyone.

**Tại một thời điểm trong cùng một Windows session**, NAS SMB có giới hạn không dùng đồng thời hai danh tính khác nhau trên cùng share. Nếu gặp lỗi mapping bằng credential khác, cần ngắt mapping cũ trước khi kết nối lại bằng đúng identity.

### 6.4. SMB không phải POSIX ACL

Các ACL trên SMB dùng **Windows SID/AD** và cách kế thừa tương ứng, không tương đương trực tiếp UID/GID/umask trên NFS. Linux có thể mount SMB qua CIFS nhưng có các giới hạn tương thích, chmod/chown và cache/locking; Alibaba Cloud khuyến nghị **Linux → NFS**, **Windows → SMB**. Không xây dựng hệ thống hỗn hợp NFS/SMB cùng sửa dữ liệu mà không có một thử nghiệm và thiết kế quyền/lock được xác nhận.

## 7. Truy cập đồng thời: cùng thấy file không có nghĩa ghi đồng thời an toàn

### 7.1. Phân biệt hai kiểu concurrency

**Nhiều reader cùng đọc một file ít thay đổi** thường đơn giản: nhiều ECS mở cùng ảnh/template/báo cáo, không thay đổi nội dung. **Nhiều writer cùng chỉnh một file** phức tạp hơn vì mỗi process có bộ đệm, file descriptor, offset và thời điểm đồng bộ khác nhau.

~~~mermaid
sequenceDiagram
    participant A as ECS-A writer
    participant NAS as NAS shared file
    participant B as ECS-B writer
    A->>NAS: Open shared.log; seek EOF = 100
    B->>NAS: Open shared.log; seek EOF = 100
    A->>NAS: Write 20 bytes at offset 100
    B->>NAS: Write 30 bytes at offset 100
    NAS-->>A: Write acknowledged
    NAS-->>B: Write acknowledged
    Note over NAS: File content can be overwritten / interleaved
~~~

**NFS không cung cấp atomic append tương đương một hệ thống log transaction.** Một vài process cùng mở file theo chế độ append vẫn có thể ghi chồng hoặc chen xen nhau; Alibaba Cloud NAS có tài liệu riêng cảnh báo lỗi này.

| Mô hình truy cập | Rủi ro | Thiết kế ưu tiên |
| --- | --- | --- |
| Nhiều ECS đọc file bất biến | Client cache và file bị đổi sau khi mở | Versioned filenames, reopen khi cần |
| Một producer ghi, nhiều consumer đọc | Consumer có thể nhìn thấy file chưa hoàn chỉnh | Ghi file tạm, close/flush rồi publish |
| Nhiều producer ghi các file **khác nhau** | Metadata contention khi quá nhiều file | Mỗi job/file một đường dẫn riêng |
| Nhiều producer append **cùng một file** | Lost update, interleaving, offset race | Một writer hoặc lock + seek có kiểm thử |
| Nhiều worker xử lý cùng một job | Duplicate processing, double write | Queue/DB job lease và idempotency |
| Nhiều người sửa một tài liệu Windows | Save conflict, share mode và oplock | SMB/ứng dụng xử lý file lock, revision/conflict |

**Phương án Alibaba Cloud khuyến nghị:** Nếu nhiều process cần ghi log, cho **mỗi máy/process ghi một file riêng** rồi gom bằng Log Service, một collector hoặc bước tổng hợp sau. Tránh buộc NAS chịu contention trên một inode duy nhất.

### 7.2. Tính nhất quán của NFS và cache trên client

NFS chia sẻ một namespace, nhưng **client cache** ảnh hưởng thời điểm thấy thay đổi của ECS khác. Tài liệu Alibaba Cloud NAS phân biệt:

- **Timeout-based eventual consistency:** Client có thể cache metadata, nội dung và danh sách thư mục trong một khoảng thời gian. Mặc định thời gian kiểm tra lại metadata thường thích ứng khoảng **1–60 giây** tùy NFS/Linux.
- **Close-to-open (CTO) consistency:** Producer **open → write → close**, sau đó consumer **open mới** file sẽ đọc được phiên bản đã publish theo quy tắc NFS. Consumer giữ file descriptor mở từ trước có thể tiếp tục thấy dữ liệu cũ hoặc chưa đồng bộ.

~~~mermaid
sequenceDiagram
    participant P as ECS-A producer
    participant NAS as NFS NAS
    participant C as ECS-B consumer
    P->>NAS: Open file
    P->>NAS: Write updated content
    P->>NAS: Close file
    P-->>C: Publish message FileReady
    C->>NAS: Open file mới
    NAS-->>C: Đọc nội dung đã publish
~~~

Với hệ thống xử lý file:

1. Producer hoàn tất ghi, flush/close file và bảo đảm dữ liệu cần thiết được commit theo semantics ứng dụng.
2. Producer phát event (Message Queue/EventBridge hoặc record DB) **sau** khi file sẵn sàng.
3. Consumer **mở file mới** sau event, không tái sử dụng handle đã mở trước.
4. Dùng **version/file name duy nhất** để tránh consumer còn cache bản cũ.
5. Nếu consumer không thấy file mới ngay trong directory listing, xử lý retry/backoff có giới hạn, không suy ra file chưa được tạo chỉ từ lần liệt kê đầu.

Không coi điều này là **transaction đa file**. Atomicity của rename một path, lock file và tính nhất quán của database là những bảo đảm khác nhau.

### 7.3. Cache metadata tạo ra hiện tượng lạ

Một worker trên ECS-A vừa tạo /jobs/output/abc.json, nhưng ECS-B gọi **ls** vẫn chưa thấy tên file. Hoặc ECS-A cập nhật nội dung còn ECS-B đang giữ handle đọc cũ. Đây có thể là **caching**, không nhất thiết là mất dữ liệu.

Để xác minh:

~~~bash
# Chỉ dùng trên đường dẫn NAS đã mount, theo quyền của máy lab.
findmnt -T /mnt/nas
mount | grep -F /mnt/nas
stat /mnt/nas/jobs/output/abc.json
date -u
~~~

Không tùy ý tắt mọi cache mount vì có thể tăng đáng kể metadata RPC, latency và tải NAS. Nếu workload cần consistency chặt, ưu tiên workflow đóng/mở file, publish theo version và kiểm tra thực tế; điều chỉnh mount cache options theo tài liệu sản phẩm và benchmark riêng.

## 8. Khóa tệp: advisory lock, NFSv3 và NFSv4.0

### 8.1. Khóa dùng để giải quyết vấn đề nào?

**File lock** cho phép các process phối hợp để không thực hiện các thay đổi xung đột trong một khoảng thời gian:

- **Shared/read lock:** Nhiều reader cùng giữ khóa theo cơ chế hỗ trợ, writer phải chờ hoặc báo bận.
- **Exclusive/write lock:** Một writer giữ khóa, các writer/reader có phối hợp chờ lượt.
- **Blocking:** Đợi đến khi lấy được lock.
- **Non-blocking:** Trả về lỗi **EAGAIN/EWOULDBLOCK** nếu có lock xung đột, để ứng dụng retry/backoff.

**Lock trên NFS thường mang tính advisory đối với các tiến trình tuân thủ giao thức lock.** Nó không bảo vệ trước process cố ý ghi trực tiếp mà bỏ qua cơ chế khóa, hoặc ứng dụng dùng giao thức/client không hỗ trợ tương thích. Hãy kiểm thử trên các OS/kernel và mount option thực.

### 8.2. Khác biệt giữa NFSv3 và NFSv4.0

| Tiêu chí | **NFSv3** | **NFSv4.0** |
| --- | --- | --- |
| Stateful? | NFS core chủ yếu stateless | Stateful cho open/lock |
| File lock | Không tích hợp vào core NFSv3; về chuẩn cần **NLM/lockd** bổ trợ | Lock là phần của NFSv4 |
| Hướng dẫn Alibaba Cloud NAS | Ưu tiên khi các máy không cùng sửa một file | Ưu tiên khi nhiều ECS cần sửa cùng file |
| ACL mở rộng | POSIX ACL khi bật tính năng NFS ACL | NFSv4 ACL |
| Rủi ro | Client mount có **nolock**, NLM không đồng nhất hoặc không hỗ trợ | Lock state có thể bị gián đoạn/mất khi client/server recovery |
| Tính năng giới hạn | Theo NAS NFSv3 | NAS chỉ hỗ trợ **NFSv4.0**, không mặc định 4.1/4.2 |

**Rất quan trọng:** Trong Alibaba Cloud NAS, tài liệu lưu ý **NFSv3 không nhận diện trạng thái khóa NFSv4**. Nếu cùng một file system bị mount lẫn NFSv3 và NFSv4.0, writer NFSv3 có thể ghi đè thay đổi do writer NFSv4 đã khóa. Vì vậy **không thiết kế hai nhóm process khóa cùng file nếu nhóm này dùng v3, nhóm kia dùng v4**.

Nhiều lệnh mount NFSv3 ví dụ của Alibaba Cloud có tùy chọn **nolock**. Điều này thuận tiện cho workload không dùng lock nhưng **không phù hợp** làm nền tảng cho ghi đồng thời có điều phối. Trên NFSv4.0, **không thêm nolock** để xử lý lỗi khóa khi ứng dụng cần file locking.

### 8.3. Khóa không tương đương một giao dịch

~~~mermaid
flowchart TD
    START["Process muốn cập nhật file"] --> LOCK{"Lấy exclusive lock được?"}
    LOCK -- "Không" --> WAIT["Retry/backoff hoặc trả Busy"]
    WAIT --> LOCK
    LOCK -- "Có" --> READ["Đọc state hiện tại"]
    READ --> WRITE["Ghi thay đổi"]
    WRITE --> SYNC["Flush/fsync theo nhu cầu"]
    SYNC --> UNLOCK["Release lock"]
    UNLOCK --> DONE["Hoàn tất"]
~~~

Nếu process chết giữa write và fsync, có lock không bảo đảm file chứa phiên bản hợp lệ. Nếu một process giữ lock quá lâu, các process khác có thể bị chặn. Một thiết kế ổn định cần **timeout**, **retry có backoff**, **idempotency**, kiểm tra lock state sau network failure và chiến lược phục hồi file hỏng.

### 8.4. Ví dụ khóa bằng flock trên NFSv4.0

Giả sử General-purpose NAS đã mount **NFSv4.0** trên cả hai ECS, mỗi process đều tuân thủ cùng một quy tắc khóa:

~~~bash
# Thử trên cả ECS-A/ECS-B trong lab.
findmnt -T /mnt/nas -o SOURCE,FSTYPE,OPTIONS

# Chỉ một process được chạy critical section tại một thời điểm
# nếu lock thực sự được quản lý chung qua NAS.
flock -x /mnt/nas/lab-shop/job.lock \
  -c 'echo "critical section on $(hostname)"; sleep 5'
~~~

**Kiểm chứng bắt buộc:** Mở hai terminal trên **hai ECS khác nhau**, chạy lệnh gần đồng thời và quan sát terminal thứ hai có đợi khóa không. Nếu cả hai tiến trình đều chạy đồng thời, **dừng dùng lock đó để bảo vệ dữ liệu** và kiểm tra NFS protocol/mount options, công cụ flock, đường dẫn lock cùng filesystem và hành vi client.

Đừng dùng **flock trên file lock nằm ở ổ local /tmp** rồi mong nó điều phối các ECS khác. Lock file phải nằm trong **cùng hệ thống lock được chia sẻ**; chỉ trùng tên file local là không đủ.

### 8.5. Ví dụ Python minh họa cách append có lock

Đây là ví dụ **dạy cơ chế**, không phải thư viện production hay cam kết atomic append trong mọi NFS/kernel. Tất cả writer cần cùng NFSv4.0, cùng đường dẫn và cùng cơ chế khóa:

~~~python
import fcntl
import os
import time

PATH = "/mnt/nas/lab-shop/shared.log"

def append_with_lock(message: str) -> None:
    with open(PATH, "a+", encoding="utf-8") as stream:
        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            stream.seek(0, os.SEEK_END)
            stream.write(f"{int(time.time())}: {message}\n")
            stream.flush()
            os.fsync(stream.fileno())
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

append_with_lock("writer-A completed")
~~~

**Hạn chế rất quan trọng:** Với NFS, **O_APPEND không được bảo đảm atomic giữa các client**. Tài liệu Alibaba Cloud hướng dẫn mô hình **O_APPEND + O_DIRECT + flock + lseek(SEEK_END) + write** để giảm nguy cơ overwrite khi buộc phải append một file; O_DIRECT có yêu cầu về alignment/buffer và phải được triển khai, thử nghiệm ở mức hệ điều hành. Mẫu Python ở trên chưa sử dụng O_DIRECT và **không nên xem là bảo đảm atomic append trên NFS khi chịu tải thật**. Nếu có thể, nên để mỗi worker ghi file riêng hoặc đưa log vào **SLS**.

### 8.6. Khóa khi process chết hoặc mạng bị ngắt

NFSv4 giữ trạng thái khóa ở server và client theo giao thức. Khi client mất mạng, reboot hoặc session bị gián đoạn, một process có thể tưởng còn lock dù server đã phục hồi trạng thái khác. Ứng dụng phải:

1. Xử lý lỗi **EAGAIN, EIO, ETIMEDOUT, ESTALE** đúng ngữ nghĩa.
2. Không tự lặp lại thao tác ghi **không idempotent** khi chưa biết lần trước thành công hay thất bại.
3. Dùng timeout và cảnh báo nếu khóa bị giữ lâu; có runbook phục hồi.
4. Kiểm tra lại state sau reconnect trước khi ghi tiếp.
5. Với tính đúng đắn cao, dùng **lease/fencing token** từ hệ thống điều phối đáng tin cậy hoặc một DB/queue phù hợp, không trông chờ độc nhất vào file lock.

**Không xóa file .lock để phá khóa đang giữ** mà không hiểu loại khóa. Với flock/fcntl, khóa gắn với trạng thái file/open trên hệ điều hành và giao thức; xóa một tên file có thể khiến process mới khóa inode **khác**, làm cả hai đi vào critical section.

## 9. Ghi file tạm, publish bằng rename và tránh đọc file dở dang

Khi producer tạo một báo cáo hoặc hình ảnh:

**Không tốt:** mở file đích và ghi dần trong khi consumer có thể đọc ngay từ file đó.

**Tốt hơn:** tạo một file tạm **duy nhất** trong cùng NAS directory, ghi xong, flush/fsync/close theo yêu cầu, rồi **rename** thành tên đích; consumer chỉ nhận event sau khi publish hoàn tất.

~~~mermaid
sequenceDiagram
    participant P as Producer ECS-A
    participant NAS as NAS
    participant Q as Queue / DB
    participant C as Consumer ECS-B
    P->>NAS: Create report.json.tmp.unique
    P->>NAS: Write + flush/fsync + close
    P->>NAS: Rename temp -> report-v23.json
    P->>Q: Publish report-v23.json ready
    Q-->>C: Receive event
    C->>NAS: Open report-v23.json mới
    NAS-->>C: Read complete published file
~~~

### 9.1. Python: publish file bằng tên duy nhất

~~~python
from pathlib import Path
import os
import uuid

directory = Path("/mnt/nas/lab-shop/reports")
directory.mkdir(parents=True, exist_ok=True)

final_path = directory / "report-v23.json"
tmp_path = directory / (".report-v23." + uuid.uuid4().hex + ".tmp")
payload = b'{"version":23,"status":"ready"}\n'

with open(tmp_path, "xb") as stream:
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())

# Chỉ rename trong CÙNG filesystem; đây là ví dụ lab.
os.replace(tmp_path, final_path)
print(final_path)
~~~

Trong môi trường thật, nên:

- Tạo temp và final trên **cùng NAS filesystem**, không rename từ local disk sang NAS (không atomic qua hai filesystem).
- Phát hành **versioned filename** như report-v23.json nếu có nhiều producer; không ghi đè report.json khi có reader cũ giữ handle.
- Có chính sách dọn file temp bị bỏ lại sau crash, **không xóa file của job đang chạy**.
- Khi cần durability mạnh, xét thêm việc fsync directory theo khả năng hệ điều hành/protocol và thử khôi phục.
- Kiểm soát việc hai producer chọn cùng final name bằng job ID, compare-and-swap ở DB hoặc cơ chế lock.

Rename trên cùng filesystem cho phép xuất bản một tên file hoàn chỉnh theo thao tác tên trong các điều kiện hỗ trợ, nhưng **không tạo transaction đa file** và không bắt client đã mở file cũ thấy phiên bản mới ngay. NFS cache và close-to-open vẫn ảnh hưởng trải nghiệm đọc.

### 9.2. Khi nào nên đưa metadata vào RDS hoặc job queue?

Giả sử 50 worker cùng muốn nhận job **JOB-42**. Dùng file **job-42.lock** trên NAS làm hàng đợi có thể dẫn tới duplicate processing khi client crash/mất mạng. Cách đáng tin cậy hơn:

- **RDS** giữ job status, version, owner, transition và transaction/unique constraint.
- **Message Queue** phân phối công việc, consumer thực hiện idempotency.
- **NAS** giữ input/output file hoặc dữ liệu làm việc đã được cấp quyền.
- Một record **output ready** chỉ được công bố sau khi file được publish thành công.

Điều này tách **điều phối nghiệp vụ** khỏi **lưu trữ file**, giảm lock contention và giúp quan sát/audit tốt hơn.

## 10. Mount NAS cho ECS và ACK mà không phá cơ chế khóa

### 10.1. Chuẩn bị trước khi mount

1. Tạo **General-purpose NAS file system** trong Region phù hợp.
2. Chọn **NFS** nếu là Linux ECS/ACK, **SMB** nếu là Windows.
3. Tạo mount target trong VPC được phép; ghi lại **mount target address** từ NAS console.
4. Tạo **custom permission group** và các rule phù hợp cho nguồn private IP/vSwitch.
5. Kiểm tra ECS/ACK node có network route/DNS đến mount target; security group/firewall cho phép cổng dịch vụ.
6. Chuẩn hóa UID/GID và group permissions trước khi ứng dụng bắt đầu ghi dữ liệu.
7. Xác định NFS version **trước khi dùng ACL và locks**; không trộn NFSv3/NFSv4.0 tùy tiện.

### 10.2. Ví dụ mount NFSv4.0 trên Linux

Lệnh minh họa, thay mount target address bằng địa chỉ thật trong console; chỉ chạy trên ECS lab được phép:

~~~bash
# Một số distro cần cài nfs-utils hoặc nfs-common từ repo.
sudo mkdir -p /mnt/nas

sudo mount -t nfs \
  -o vers=4.0,hard,proto=tcp,rsize=1048576,wsize=1048576,timeo=600,retrans=2,noresvport \
  file-system-id.region.nas.aliyuncs.com:/ /mnt/nas

findmnt -T /mnt/nas
mount | grep /mnt/nas
df -hT /mnt/nas
~~~

**Giải thích các mount option quan trọng:**

| Tham số | Mục đích / tác động |
| --- | --- |
| **vers=4.0** | Dùng NFSv4.0 thay vì dựa vào auto-negotiation |
| **hard** | Khi NAS tạm không phản hồi, NFS client tiếp tục retry; giúp tránh một số lỗi dữ liệu do soft timeout |
| **proto=tcp** | Giao thức vận chuyển TCP |
| **rsize/wsize** | Kích thước khối đọc/ghi; ví dụ 1 MiB theo khuyến nghị thường gặp |
| **timeo/retrans** | Cấu hình thời gian và lần retry theo client |
| **noresvport** | Cho phép dùng source port không bắt buộc privileged port, phù hợp hướng dẫn Alibaba Cloud |

**Không dùng soft mount cho dữ liệu cần nhất quán** chỉ vì muốn ứng dụng thoát nhanh khi NAS chậm. Tài liệu Alibaba Cloud nhấn mạnh **hard**; soft có thể làm thao tác I/O thất bại ngoài kỳ vọng hoặc làm dữ liệu không nhất quán. Khi NAS unavailable, hard mount có thể khiến lệnh chờ lâu; phải thiết kế application timeout, thread pool và monitoring phù hợp.

Nếu dùng NFSv3 cho kịch bản đọc file/ghi độc lập, phải mount theo tài liệu của loại NAS; nhiều ví dụ mặc định có **vers=3,nolock**. **Không dùng cấu hình NFSv3 có nolock** rồi đưa vào workload yêu cầu lock giữa nhiều máy.

### 10.3. Mount tự động và kiểm tra sau reboot

Sau khi mount thủ công thành công mới cấu hình **/etc/fstab** hoặc systemd mount/automount unit. Tránh viết credential vào fstab. Khi dùng fstab, cần xử lý **network-online dependency**, boot order và NFS unavailable; ví dụ option **_netdev** có thể hữu ích.

Một sơ đồ nội dung fstab minh họa (không dùng nguyên xi trước khi kiểm tra môi trường):

~~~text
file-system-id.region.nas.aliyuncs.com:/ /mnt/nas nfs4 vers=4.0,hard,noresvport,_netdev 0 0
~~~

Kiểm tra kỹ cú pháp và khả năng mount trên lab trước reboot. Mount sai có thể làm dịch vụ đợi network hoặc boot timeout. Không xóa mount target khi ECS đang sử dụng; unmount theo quy trình trước khi thu hồi.

### 10.4. ACK: PersistentVolume và ReadWriteMany

Trong Container Service for Kubernetes (ACK), NAS có thể được dùng qua **CSI driver**, PersistentVolume/PersistentVolumeClaim và StorageClass theo tài liệu ACK. NAS thường phù hợp trường hợp nhiều pod cần truy cập cùng dữ liệu qua **ReadWriteMany (RWX)**, nhưng RWX chỉ xác định **quyền mount nhiều node**, không tự đảm bảo:

- Mọi pod dùng cùng numeric UID/GID.
- Mọi process được phép ghi/chown.
- Nhiều pod cùng append một file sẽ atomic.
- File locking hoạt động khi NFS mount dùng tùy chọn không phù hợp.

Ví dụ một Pod cần chạy non-root:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: nas-reader-lab
spec:
  securityContext:
    runAsUser: 1001
    runAsGroup: 2001
    fsGroup: 2001
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c", "id; ls -ln /shared; sleep 3600"]
      volumeMounts:
        - name: nas
          mountPath: /shared
  volumes:
    - name: nas
      persistentVolumeClaim:
        claimName: nas-pvc-lab
~~~

**Điều kiện:** Đây là **manifest minh họa**, yêu cầu PVC đã tồn tại và thực sự trỏ vào NAS. **fsGroup** không bảo đảm sửa được ownership nếu NAS bị **root_squash** hoặc CSI driver/volume không thực hiện thay đổi quyền như mong muốn. Nếu pod báo **chown: Operation not permitted**, hãy kiểm tra runAsUser, fsGroup, ACL, UID/GID, mount permission group và UserAccessType trước khi bỏ root_squash.

Với PVC động, cần kiểm tra **reclaimPolicy** và các option **archiveOnDelete**: xóa PVC/PV có thể tác động tới thư mục/dữ liệu backend theo cấu hình. Với dữ liệu cần bảo toàn, cân nhắc **Retain** và backup trước khi xóa.

### 10.5. NFS access point và bảo mật bổ sung

Alibaba Cloud có **NAS access points** cho những General-purpose NFS file systems hỗ trợ để tách quyền truy cập theo ứng dụng/user, sử dụng root directory/danh tính trong phạm vi feature. NAS access point yêu cầu **encryption in transit** khi mount ECS theo tài liệu, không hỗ trợ truy cập access point bằng mount NFS không mã hóa.

Access point, mount permission group và ACL giải quyết các lớp khác nhau; đừng cho rằng tạo access point là có thể bỏ quản lý UID/GID hoặc ứng dụng authorization. Xem khả năng hỗ trợ tại Region/loại filesystem trước khi áp dụng.

## 11. Bảo mật dữ liệu và quản trị quyền

### 11.1. Quyền RAM khác quyền đọc file qua NFS

**Resource Access Management (RAM)** kiểm soát ai được gọi NAS API: tạo/xóa filesystem, mount target, permission group, snapshot/backup configuration theo khả năng. RAM role được gán cho ECS **không tự tương đương** Linux UID/GID có quyền mở file NFS.

| Lớp | Ví dụ điều khiển | Chặn điều gì? |
| --- | --- | --- |
| **RAM/Console/API** | Chỉ team platform có nas:ModifyAccessRule | Người dùng cloud sửa permission group tùy tiện |
| **VPC/mount target** | Private network, route, SG và NACL | Host ngoài mạng không thể tới mount |
| **NAS permission group** | Source CIDR, RW/RO, squash | Host không được phép mount hoặc ghi qua protocol |
| **NFS POSIX/NFSv4 ACL** | UID/GID, quyền thư mục/file | User/process thiếu quyền mở/sửa |
| **SMB ACL/AD** | Domain group, NTFS-like ACL | User Windows không được quyền thao tác |
| **Application authentication** | User đăng nhập/đã thanh toán | Người dùng cuối không có quyền tải file |

Ví dụ một API Spring Boot có quyền OS đọc **/mnt/nas/invoices/** không có nghĩa mọi người dùng gọi API được đọc mọi hóa đơn. **Authorization nghiệp vụ** phải xác minh chủ sở hữu invoice/trạng thái account trước khi đọc file tương ứng. Không lấy quyền NAS group làm thay thế quyền người dùng cuối.

### 11.2. Hạn chế root và quyền anonymous

- Với NFS, ưu tiên **root_squash** khi workload không cần root trên NAS; dùng no_squash chỉ có phê duyệt và lý do.
- Đồng bộ numeric UID/GID cho service account để ứng dụng chạy non-root.
- Giảm quyền other/everyone và dùng nhóm theo vai trò.
- Với SMB, ưu tiên **AD + SMB ACL**, tắt anonymous access nếu tài liệu có tính năng và yêu cầu nghiệp vụ cần phân quyền.
- Đừng mở permission group cho **0.0.0.0/0** chỉ để sửa lỗi; đó là dấu hiệu cấp quá rộng trong VPC.

### 11.3. Mã hóa và backup

NAS có tùy chọn mã hóa dữ liệu **at rest** và **in transit** theo filesystem/protocol, Region và khả năng sản phẩm. **VPC private không tự đồng nghĩa traffic NFS/SMB được mã hóa đầu cuối.** Với workload yêu cầu bảo mật khi truyền, thiết kế NFS encryption-in-transit, SMB encryption hoặc access point theo hướng dẫn và kiểm tra tương thích client.

Về dữ liệu:

- Dùng **Cloud Backup** hoặc cơ chế backup NAS phù hợp để phục hồi file bị xóa/sửa sai hoặc sự cố logic.
- Ghi nhận **RPO/RTO** dựa trên lịch backup, thời gian restore và số lượng file.
- Phân biệt cơ chế **replica/HA nội bộ** của NAS với **backup độc lập** có thể quay về thời điểm trước.
- Bảo vệ backup bằng RAM, retention và kiểm thử khôi phục trên dữ liệu lab.
- Nếu lưu thông tin khách hàng, dùng data classification, audit và chính sách truy cập tối thiểu.

## 12. Vận hành hệ thống NAS dùng chung: hiệu năng, giám sát và chi phí

### 12.1. Tránh nghẽn metadata và lock contention

Các workload nhiều file nhỏ hoặc liên tục scan/readdir/stat có thể tạo tải metadata lớn dù tổng dung lượng nhỏ. Dùng NFS liên tục mở/đóng file có thêm network overhead so với local disk. Tài liệu NAS nêu các request có thể chịu overhead mạng khoảng **100 microsecond đến 1 millisecond** trong những điều kiện mô tả; số đo thực tế phụ thuộc mạng, client, file size và NAS tier.

Các cách giảm contention:

1. Tách output theo **job ID, ngày, tenant**, thay vì mọi worker cùng append một file.
2. Dùng **versioned immutable files** để giảm tranh chấp và cache invalidation.
3. Dùng DB/queue cho job state, NAS cho payload file.
4. Hạn chế recursive chmod/chown/setfacl trên cây hàng triệu entry.
5. Không polling directory listing ở tần suất rất cao; dùng event hoặc manifest khi phù hợp.
6. Theo dõi throughput, IOPS, latency, network retransmission và số lock/connection.

**Giới hạn cần chú ý:** Tài liệu NAS nêu mỗi NFS client của General-purpose NAS có các giới hạn như **128 concurrent requests**, **32.768 file open** và giới hạn số lock theo mount (**8.192 lock trên tối đa 256 file hoặc process** trong mô hình được mô tả). Đây là giới hạn tại thời điểm tài liệu, không phải thông số cố định của mọi loại NAS; hãy kiểm tra sản phẩm và cấu hình thực trước khi thiết kế workload khối lượng lớn.

### 12.2. Health và log cần quan sát

| Tín hiệu | Nơi lấy | Ý nghĩa |
| --- | --- | --- |
| NAS mount status | findmnt, mount, df, client logs | Đang dùng đúng filesystem/version? |
| Mount errors và timeouts | dmesg, journalctl, NAS troubleshooting | NFS không reachable, DNS/network sai |
| Permission denied | App log, getfacl/stat, permission group | Network hay file ACL từ chối? |
| Lock wait/latency | Application metrics, tracing | Contention hoặc stale lock |
| NFS client cache hit/close-open behavior | NFS stats, test nhiều client | Dữ liệu mới có nhìn thấy kịp không? |
| File open count | OS process/lsof, NAS limits | Nguy cơ hết handle |
| NAS read/write throughput | CloudMonitor và NAS metrics | Capacity planning và chi phí |
| Backup status | Cloud Backup | Phục hồi file bị xóa |
| Access changes | ActionTrail/console/audit | Ai sửa permission group? |
| 5xx/timeouts của app | ALB/SLS/APM | Lỗi NAS có ảnh hưởng business request không? |

Các trường hợp NAS ngắt quãng có thể làm thread của ứng dụng chờ I/O lâu; nên có thread pool, timeout nghiệp vụ, retry có giới hạn và circuit breaker ở tầng thích hợp. Không dùng retry vô hạn cho thao tác ghi không idempotent.

### 12.3. Chi phí cần dự toán

NAS có các mô hình General-purpose/Extreme, Performance/Capacity, lớp lưu trữ, lifecycle và cách tính phí khác nhau theo Region/loại/tier. Kịch bản thực tế cần xem:

- Dung lượng GB/tháng, tốc độ tăng dữ liệu và thời gian giữ file.
- Hiệu năng/throughput đã mua hoặc mô hình sử dụng tương ứng.
- Lifecycle Infrequent Access/Archive nếu phù hợp; chi phí restore/đọc lại.
- Sao lưu NAS, retention, số file và thời gian restore.
- Kết nối cross-VPC/Region qua CEN/VPN nếu phát sinh phí truyền dữ liệu.
- CloudMonitor/SLS log retention và tài nguyên ECS/ACK xử lý file.

Không chọn NAS chỉ vì mount path quen thuộc. Nếu file chỉ là object lớn công khai và chủ yếu download, **OSS + CDN** có thể phù hợp hơn. Nếu cần giao dịch và đồng bộ record, **RDS** phù hợp hơn dùng file lock trên NAS.

## 13. Chẩn đoán lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra đúng |
| --- | --- | --- |
| ECS mount NAS timeout | Mount target khác VPC, DNS/route/SG bị chặn | Endpoint, port 2049/111 hoặc 445, permission group |
| NAS mount được nhưng không ghi | Permission group RDONLY hoặc file ACL | So sánh RDWR/RO, UID/GID, chmod/getfacl |
| chmod/chown trả Operation not permitted | root_squash/all_squash, thiếu quyền | Kiểm tra user mapping, owner và permission group |
| ECS-A tạo file, ECS-B không thấy ngay | NFS metadata/directory cache | Close/reopen, CTO, retry/backoff |
| Hai worker append log bị mất dòng | NFS không atomic append | Tách file log hoặc NFSv4 lock có kiểm chứng |
| flock không khóa được giữa hai ECS | v3/nolock, lock file local, client incompatibility | Kiểm tra mount protocol và thử đồng thời |
| Lock chờ mãi | Process không release, client/network fault | Trace PID/lock, retry timeout và runbook |
| NFS trả EAGAIN hoặc EBUSY | Resource tạm bận | Retry có backoff, không loop CPU vô hạn |
| NFS trả ETIMEDOUT hoặc EIO | Network/server/I/O lỗi | Kiểm tra route, NAS metrics, client logs |
| NFS trả ESTALE sau xóa/rename | Stale file handle hoặc thay object | Reopen đúng path; không retry mù nếu file bị xóa |
| ls directory trả Unknown error 523 | Concurrent rename trên NFS directory | Retry có giới hạn; ticket nếu kéo dài |
| Windows SMB báo Access denied | AD identity/ACL hoặc mapping session sai | Security tab, current user, permission group |
| Windows SMB mapping bị trùng account | Một session không mount cùng share bằng nhiều identity | Ngắt mapping cũ rồi kết nối bằng identity mới |
| Linux SMB mount treo ~35 giây khi concurrent | Lỗi CIFS client/oplock trên một số SMB versions | Đối chiếu kernel/driver và tài liệu workaround |
| Pod ACK không chown NAS được | fsGroup/UID mismatch, root_squash | Pod securityContext, PV mount options và NAS rules |
| Xóa PVC rồi mất dữ liệu | reclaimPolicy và archiveOnDelete không phù hợp | Backup, Retain policy và CSI configuration |

### 13.1. Lỗi đặc thù Linux SMB và oplock

Alibaba Cloud cảnh báo một số **Linux SMB/CIFS kernel drivers** dùng SMB 2.1 hoặc 3.0 có thể không gửi **BreakAck** đúng khi nhiều client truy cập đồng thời, khiến server chờ khoảng **35 giây**. Tài liệu có các phương án như kiểm tra SMB version và tắt oplocks trên client được xác định bị lỗi.

**Không tự động tắt oplocks trên mọi hệ thống SMB production.** Oplocks giúp cache và hiệu năng; việc vô hiệu hóa có thể tăng latency. Chỉ thay khi đã tái hiện lỗi cụ thể, xem phiên bản kernel/driver, kiểm thử trong lab và xác minh dữ liệu không hỏng.

### 13.2. Phân biệt lỗi quyền, khóa và cache

Khi ứng dụng không đọc được file:

1. **Lỗi mount/network:** findmnt, DNS, port, permission group.
2. **Lỗi danh tính/quyền:** id, numeric UID/GID, stat, POSIX/NFSv4 ACL hoặc AD ACL.
3. **Lỗi khóa:** process khác giữ lock, NFS protocol, EAGAIN/timeout.
4. **Lỗi consistency:** client giữ handle cũ hoặc metadata cache; producer chưa close.
5. **Lỗi dữ liệu:** file bị ghi dở, overwrite, truncate hoặc đã xóa.

Đừng chạy ngay **chmod -R 777** hay **chown -R root** trên toàn NAS vì có thể gây lộ dữ liệu và tạo lượng lớn metadata operations. Thu thập bằng chứng, thử trên một file lab và chỉ sửa đúng lớp gây lỗi.

## 14. Thực hành: hai ECS dùng chung NAS, kiểm tra quyền và khóa

**Bối cảnh:** Nhóm phát triển cửa hàng trực tuyến có:

- Một **General-purpose NFS NAS** trong VPC **10.64.0.0/16**, mount target có quyền truy cập riêng.
- **ECS-A 10.64.16.10** làm API upload, **ECS-B 10.64.17.10** làm worker xử lý tài liệu.
- Hai máy dùng Linux và **cùng mount một NAS qua NFSv4.0** tại **/mnt/nas**.
- Tài khoản ứng dụng Linux **shopapp UID=1001, GID=2001** trên cả hai máy.
- Yêu cầu: chỉ ứng dụng được ghi /lab-shop/input; worker được đọc file đã hoàn chỉnh; không được ghi đè log hoặc kết quả của job khác.

Thực hành có thể làm bằng bảng/sơ đồ nếu không có tài khoản cloud lab. **Không cần tạo NAS có phí thật** để hoàn thành phần lý thuyết. Nếu có lab, mọi lệnh thay đổi quyền phải giới hạn trong thư mục do người học sở hữu và đã được cho phép.

### Nhiệm vụ A – Thiết kế ma trận quyền

Điền hoặc kiểm chứng bảng:

| Tài nguyên | Chủ thể | Quyền mong muốn | Lớp thực hiện |
| --- | --- | --- | --- |
| Mount target NAS | ECS-A 10.64.16.10 | RW | Permission group |
| Mount target NAS | ECS-B 10.64.17.10 | RW hoặc RO tùy nhiệm vụ | Permission group |
| Mount target NAS | ECS khác trong VPC | Deny | Không có CIDR match |
| /lab-shop/input | Group shopapp | Create/read/update theo role | UID/GID và NFSv4 ACL |
| /lab-shop/output | Worker | Create một file per job | Directory permission/ACL |
| /lab-shop/output | API | Read | ACL hoặc group |
| job.lock | Process A/B | Chỉ một exclusive lock | NFSv4 lock |
| API download hóa đơn | User cuối đã đăng nhập | Chỉ hóa đơn của mình | Application authorization |

**Câu hỏi:** Nếu permission group đặt ECS-B là **RDONLY** nhưng ACL cấp quyền **rwx**, ECS-B có ghi file được không? **Không**, vì phải vượt qua **tất cả** lớp quyền. Nếu ECS-A có RDWR ở permission group nhưng UID không đủ ACL, thao tác ghi cũng bị từ chối.

### Nhiệm vụ B – Mount và kiểm tra danh tính

Trên cả hai máy:

~~~bash
findmnt -T /mnt/nas -o TARGET,SOURCE,FSTYPE,OPTIONS
id shopapp
id
stat -c '%n %u:%g %a' /mnt/nas
~~~

So sánh ba yếu tố:

1. **FSTYPE và vers=4.0** đã đúng theo phương án cần lock chưa?
2. Mount target address có trỏ **cùng filesystem** không?
3. UID/GID của **shopapp** giữa hai ECS có giống nhau không?

Tạo một file thử trên ECS-A bằng account có quyền, đọc trên ECS-B sau khi producer **đóng file**. Nếu người học dùng NFSv3 trong lab để đánh giá cache, phải thay đổi phương án khóa tương ứng; không coi một test mount v3 là bằng chứng locking v4.

### Nhiệm vụ C – Tạo ACL và kiểm thử allow/deny

Trong thư mục **/mnt/nas/lab-shop** đã được owner/phê duyệt:

1. Đọc **nfs4_getfacl** ban đầu, lưu lại bản sao chính sách.
2. Cấp quyền phù hợp cho numeric UID/GID bằng NFSv4 ACL.
3. Kiểm thử với service user **shopapp** có thể tạo/đọc file theo policy.
4. Kiểm thử user khác không được cấp quyền thì bị từ chối.
5. Kiểm tra hành vi file mới tạo có ACL/inheritance như kỳ vọng.
6. Đổi user trên một ECS sang UID khác **trong dữ liệu mô phỏng**, giải thích tại sao tên user giống nhau chưa đủ.

**Cảnh báo:** Với NAS, setuid/setgid/sticky-bit POSIX có giới hạn hỗ trợ theo tài liệu sản phẩm, do đó không dùng mẹo **chmod g+s** hoặc sticky directory làm nền tảng bắt buộc cho quyền kế thừa/chống xóa như local ext4. Dùng default ACL/NFSv4 inheritance được hỗ trợ và kiểm thử lại bằng UID/GID thật.

### Nhiệm vụ D – Thử khóa đồng thời

Giả sử ECS-A chạy:

~~~bash
flock -x /mnt/nas/lab-shop/job.lock -c 'echo "A locked"; sleep 15'
~~~

Trong lúc đó ECS-B chạy:

~~~bash
flock -x -w 3 /mnt/nas/lab-shop/job.lock -c 'echo "B got lock"'
echo "ECS-B command exit status: $?"
~~~

Kết quả kỳ vọng nếu cơ chế khóa mạng hoạt động:

- A giữ exclusive lock trong khoảng thời gian ngắn.
- B không thể lấy lock trong giới hạn **3 giây**, nên command báo lỗi timeout/non-zero theo util-linux flock.
- Khi A release, chạy lại ở B thì có thể lấy lock.
- Nếu cùng lúc cả A và B đều “lấy được” lock, thử nghiệm **thất bại**, không được dùng phương án này bảo vệ dữ liệu production.

Lưu lại mount options, NFS version, thời điểm, exit code và log. **Không kết luận lock hợp lệ chỉ bằng việc flock trên cùng một máy**, vì mục tiêu là phối hợp **giữa hai ECS**.

### Nhiệm vụ E – Kiểm tra publish một file hoàn chỉnh

1. Trên ECS-A tạo **report-v1.json.tmp.unique**, ghi đủ nội dung và đóng file.
2. Rename tới **report-v1.json** trong cùng NAS filesystem.
3. Sau khi rename, phát một event hoặc ghi log “ready”.
4. Trên ECS-B **open mới** report-v1.json và đọc nội dung; không giữ handle cũ.
5. Giả lập producer bị dừng trước rename trong lab: consumer không được xem file temp là báo cáo hoàn chỉnh.
6. Nếu có nhiều producer, tạo **tên file riêng theo job ID** thay vì ghi đè một final path duy nhất.

Phân tích vì sao quy trình này an toàn hơn nhiều worker append trực tiếp vào một file log, và giới hạn của nó khi cần atomicity cho **nhiều file hoặc nhiều record database**.

### Nhiệm vụ F – Xử lý lỗi và dự toán vận hành

Giả định ECS-B xuất hiện lỗi:

~~~text
touch: cannot touch '/mnt/nas/lab-shop/output/new.json': Permission denied
~~~

Hãy điều tra theo thứ tự:

1. Mount target/permission group có cho IP ECS-B ghi không?
2. ECS-B có mount **Read-only** không?
3. UID/GID process nào đang chạy và đối chiếu owner/ACL?
4. Directory **output** có quyền create/execute không?
5. Có root_squash/all_squash hoặc pod securityContext làm đổi identity không?
6. Đây có thật là permission denied, hay lỗi NFS I/O/lock/network khác?

Đưa ra kế hoạch giám sát throughput, p95 I/O latency, lỗi timeout, số file, backup, tăng trưởng dữ liệu và chi phí NAS. Chọn cách dọn các file tạm cũ mà không xóa file của job đang chạy.

### Tiêu chí hoàn thành

Một bài lab đạt khi có sơ đồ NAS/mount target; bảng IP/permission group; bảng quyền UID/GID và ACL; test **được phép/bị từ chối**; bằng chứng hai ECS thực sự chia sẻ file; test lock cross-client; thử nghiệm file temp→rename; runbook cho lỗi permission/cache/lock và danh sách metric/chi phí.

## 15. Tổng hợp các quyết định kiến trúc

| Câu hỏi | Phương án gợi ý | Điều cần tránh |
| --- | --- | --- |
| Nhiều Linux ECS chỉ đọc file chung? | General-purpose NAS NFS, version theo yêu cầu; ACL phù hợp | Tưởng mount là tự có quyền |
| Nhiều Linux ECS cùng sửa một file? | Xem NFSv4.0, lock và test trên nhiều client | Dùng NFSv3 nolock hoặc trộn v3/v4 |
| Nhiều process ghi log? | Mỗi worker/file riêng rồi gom bằng SLS | Cùng append một file không có điều phối |
| File cần publish nguyên vẹn? | Write temp + flush/close + rename + event | Consumer mở file khi đang ghi |
| Windows users có AD? | SMB file system + AD ACL theo nhóm | Dùng anonymous Everyone cho dữ liệu riêng |
| Linux user cùng tên khác UID? | Chuẩn hóa numeric UID/GID | Tin rằng username hiển thị là danh tính NAS |
| Đã root_squash nhưng cần chown? | Thiết kế ownership/ACL và nhóm từ đầu | Tắt bảo vệ no_squash đại trà |
| Nhiều ACK Pods mount NAS RWX? | CSI/PV/PVC, UID/GID, mount options nhất quán | Nghĩ RWX bảo đảm atomic write |
| Cần giao dịch chuyển trạng thái job? | DB/queue + idempotency; NAS chứa file | Dùng file lock làm transaction DB |
| Chỉ lưu ảnh/video cho download? | Cân nhắc OSS/CDN | Dùng NAS khi object API phù hợp hơn |

## 16. Câu hỏi tự kiểm tra

**1. Permission group của NAS và file ACL khác nhau thế nào?**

Permission group kiểm soát **client IP/CIDR, RW/RO và user mapping** ở mount target; ACL kiểm soát quyền **user/group đối với từng file và thư mục**. Muốn truy cập phải đạt cả hai.

**2. Hai ECS có user tên appuser nhưng UID=1001 và UID=1007, file owner UID=1001. Chúng có cùng quyền không?**

Không. NAS NFS dùng numeric UID/GID để quyết định quyền; tên user chỉ phục vụ hiển thị theo dữ liệu local.

**3. NFSv3 và NFSv4.0 khác nhau thế nào về file locking?**

NFSv3 không tích hợp file lock trong core và theo chuẩn cần NLM bên ngoài; Alibaba Cloud NAS khuyến nghị NFSv4.0 khi nhiều máy cùng sửa file vì NFSv4.0 quản lý state/lock. Không trộn hai version nếu muốn khóa bảo vệ các writer.

**4. Khi mount với vers=3,nolock, có nên dùng flock làm khóa chia sẻ giữa các ECS?**

Không. Tùy chọn nolock không phù hợp cơ chế đồng bộ giữa các client; phải chọn protocol/hành vi lock được hỗ trợ và kiểm chứng trên nhiều máy.

**5. NFS close-to-open consistency nghĩa là gì?**

Một writer **open → write → close**, reader mở mới sau đó sẽ thấy dữ liệu đã publish theo cơ chế NFS. Reader giữ file descriptor trước khi writer close có thể chưa thấy cập nhật tức thì.

**6. Tại sao nhiều process dùng O_APPEND vào cùng file NAS vẫn có thể mất dữ liệu?**

NFS không bảo đảm atomic append tương đương local append trong tình huống nhiều client; mỗi process có thể dùng offset và cache khác nhau. Nên tách file hoặc dùng locking/seek được kiểm thử.

**7. File lock có thể thay một database transaction không?**

Không. File lock không bảo đảm transaction nhiều file/DB, rollback, exactly-once job execution hoặc xử lý mọi lỗi mạng. Với state nghiệp vụ, dùng DB/queue thích hợp.

**8. Vì sao NFSv4 ACL không nên trộn với POSIX ACL?**

Hai mô hình có khác biệt về ACE, kế thừa và chmod/mode, nên chuyển đổi có thể làm thay đổi quyền ngoài ý muốn. Chọn một protocol/ACL model và duy trì nhất quán.

**9. SMB NAS không nối AD có thể phân quyền chi tiết theo từng user như domain SMB ACL không?**

Không. Theo tài liệu NAS, SMB chưa tích hợp AD chủ yếu dùng anonymous/Everyone; muốn quyền theo user/group AD cần tích hợp AD và cấu hình ACL phù hợp.

**10. Pod ACK báo chown Operation not permitted, vì sao?**

Có thể pod không có quyền, UID/GID không phù hợp, fsGroup không được hỗ trợ cho hành vi mong muốn hoặc NAS permission group đang root_squash/all_squash. Kiểm tra trước khi đổi chính sách.

**11. Nếu permission group RDONLY còn file ACL cấp write, thao tác ghi có thành công không?**

Không. Quyền tại mount target chặn ghi bất kể ACL cho phép.

**12. Đổi tên file temp trên NAS có làm tất cả client đang giữ handle cũ thấy nội dung mới tức thì không?**

Không. Rename giúp publish tên file theo điều kiện filesystem nhưng NFS cache/CTO và handle đã mở vẫn cần được xử lý. Reader nên mở lại file mới sau event.

**13. Root_squash làm gì?**

Chuyển client root thành danh tính anonymous/nobody khi truy cập NAS, giúp hạn chế một host có root tự ý sửa mọi dữ liệu của filesystem.

**14. Vì sao không nên chạy chmod -R 777 trên NAS nhiều người dùng?**

Nó mở quyền quá rộng và phát sinh khối lượng thao tác metadata lớn; gây rủi ro bảo mật, tác động hiệu năng và phá vỡ nguyên tắc least privilege.

**15. Vì sao NAS replication/HA không thể thay backup?**

Replication bảo đảm dịch vụ hoặc bản sao dữ liệu theo thiết kế, nhưng có thể phản ánh cả thao tác xóa/sửa nhầm. Backup độc lập giúp khôi phục trạng thái cũ.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| **NAS** | Network Attached Storage, filesystem dùng chung qua network |
| **NFSv3** | Phiên bản Network File System chủ yếu stateless, khóa cần cơ chế khác |
| **NFSv4.0** | NFS stateful, hỗ trợ file locking và ACL phong phú |
| **SMB** | Server Message Block, protocol chia sẻ file phổ biến trên Windows |
| **Mount target** | Endpoint mạng để ECS/ACK truy cập NAS |
| **Permission group** | Whitelist IP/CIDR, RO/RW và user mapping ở NAS |
| **UID/GID** | User ID/Group ID dạng số dùng cho NFS permissions |
| **POSIX mode** | Owner/group/other và các bit r/w/x |
| **POSIX ACL** | Danh sách quyền mở rộng cho user/group trên NFSv3 |
| **NFSv4 ACL** | Mô hình ACE/permission của NFSv4 |
| **AD / SID** | Active Directory / Security Identifier của Windows |
| **root_squash** | Ánh xạ client root thành nobody |
| **all_squash** | Ánh xạ mọi client user thành nobody |
| **no_squash** | Giữ root privilege từ client theo rule |
| **RWX / Read-only** | Quyền đọc/ghi/thực thi hoặc chỉ đọc |
| **ReadWriteMany (RWX)** | Access mode của Kubernetes cho phép nhiều node mount volume |
| **Advisory lock** | Khóa có hiệu lực khi các process phối hợp tôn trọng |
| **Shared/exclusive lock** | Khóa đọc chia sẻ / khóa ghi độc quyền |
| **flock/fcntl** | API thường dùng trên Linux để quản lý file locks |
| **NLM** | Network Lock Manager, cơ chế khóa phụ trợ cho NFSv3 theo chuẩn |
| **O_APPEND** | Chế độ append khi mở file; không tự đảm bảo atomic trên NFS |
| **Close-to-open (CTO)** | Mô hình hiển thị dữ liệu sau khi writer đóng và reader mở mới |
| **Opportunistic lock (oplock)** | Cơ chế SMB giúp client cache với phối hợp từ server |
| **ESTALE** | Stale file handle; path/file cũ đã đổi/xóa |
| **Atomic rename** | Thao tác thay tên file trong cùng filesystem theo ngữ nghĩa hỗ trợ |
| **CSI / PV / PVC** | Cơ chế và đối tượng gắn storage Kubernetes |
| **Cloud Backup** | Dịch vụ backup dữ liệu theo chính sách |

## Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud sau được tham khảo để soạn nội dung, nhiều trang có cập nhật **từ tháng 8 đến tháng 11/2026**. Khi vận hành thực tế, đối chiếu loại NAS, Region, NFS/SMB version, kernel/driver và quota hiện hành:

1. [File Storage NAS – Concepts, mount targets và permission groups](https://www.alibabacloud.com/help/en/nas/product-overview/terms).
2. [File Storage NAS – Features và shared access](https://www.alibabacloud.com/help/en/nas/product-overview/features).
3. [NAS – NFS protocol versions và consistency models](https://www.alibabacloud.com/help/en/nas/product-overview/nfs).
4. [NAS – Mount scenarios and decision](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes).
5. [NAS – Mount NFS on ECS by using the console](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-file-system-on-an-ecs-instance-by-using-the-nas-console).
6. [NAS – Manage permission groups](https://www.alibabacloud.com/help/en/nas/security-and-compliance/manage-a-permission-group).
7. [NAS – NFS ACL overview](https://www.alibabacloud.com/help/en/nas/security-and-compliance/overview).
8. [NAS – POSIX ACL on NFSv3](https://www.alibabacloud.com/help/en/nas/security-and-compliance/use-posix-acls-to-control-access).
9. [NAS – NFSv4 ACL and POSIX ACL features](https://www.alibabacloud.com/help/en/nas/security-and-compliance/features-1).
10. [NAS – SMB ACL overview and default permissions](https://www.alibabacloud.com/help/en/nas/security-and-compliance/overview-of-the-smb-acl-feature).
11. [NAS – Mount an SMB file system on Windows](https://www.alibabacloud.com/help/en/nas/user-guide/mount-smb-protocol-file-system-on-windows-system).
12. [NAS – Use SMB ACL with AD users](https://www.alibabacloud.com/help/en/nas/security-and-compliance/mount-and-use-an-smb-file-system-on-a-windows-client-as-an-ad-domain-user).
13. [NAS – File read/write and concurrency troubleshooting](https://www.alibabacloud.com/help/en/nas/user-guide/cross-mount-compatibility-faq).
14. [NAS – Mount and network issues](https://www.alibabacloud.com/help/en/nas/user-guide/other-issues).
15. [NAS – Limits of NAS file systems](https://www.alibabacloud.com/help/en/nas/product-overview/limits/).
16. [ACK – NAS volumes and permission FAQs](https://www.alibabacloud.com/help/en/nas/user-guide/faq-about-nas-volumes).
17. [ACK – Dynamically provisioned NAS volumes](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-dynamically-provisioned-nas-volume-by-using-nfs).
18. [Alibaba Cloud – NFS file lock consistency design](https://www.alibabacloud.com/blog/597359).

**Ghi nhớ:** An toàn khi chia sẻ NAS cần **đúng quyền mạng ở mount target**, **đúng danh tính và ACL ở từng file**, **đúng cơ chế đọc/ghi đồng thời** và **đúng giao thức khóa**. Ưu tiên **mỗi producer ghi file riêng**, dùng **file tạm + publish sau close** khi trao đổi dữ liệu, kiểm thử lock trên **nhiều client NFSv4.0**, đồng thời chuẩn bị logging, backup và cơ chế phục hồi trước khi đưa lên production.
