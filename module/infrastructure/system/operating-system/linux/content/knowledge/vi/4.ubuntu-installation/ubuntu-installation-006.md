# Cài Ubuntu với phân vùng tự động hoặc phân vùng thủ công

Phân vùng quyết định hệ điều hành và dữ liệu được đặt ở đâu, firmware tìm thành phần khởi động như thế nào và dung lượng được chia cho những mục đích nào. Lựa chọn tự động giúp tạo một cấu hình tích hợp sẵn; lựa chọn thủ công cho quyền kiểm soát cao hơn nhưng đòi hỏi người cài hiểu rõ từng thay đổi.

Bài học thuộc chương Cài đặt Ubuntu. Môi trường thực hành chính là **VM có một đĩa ảo mới dành riêng cho lab**, boot UEFI và ISO Ubuntu đã được xác minh. Người học sẽ cài theo một trong hai nhánh, kiểm tra bản tóm tắt trước khi ghi và xác nhận sơ đồ thật sau lần khởi động đầu tiên. Ví dụ tập trung Ubuntu Server, đồng thời chỉ ra cách ánh xạ trên Desktop; không dùng sơ đồ mẫu để tự ghi đè máy đang chứa dữ liệu.

## 1. Hai cách phân vùng khác nhau ở đâu?

| Tiêu chí | Tự động/guided | Thủ công/custom |
| --- | --- | --- |
| Ai thiết kế bố cục ban đầu? | Installer theo lựa chọn và chính sách của phiên bản | Người cài đặt chọn các đối tượng, kích thước, filesystem và mount |
| Mức thuận tiện | Phù hợp cài mới trên đĩa lab | Phù hợp học cấu trúc hoặc có yêu cầu bố cục riêng |
| Khả năng kiểm soát | Qua các tùy chọn như đĩa đích, LVM, mã hóa nếu được hỗ trợ | Chi tiết hơn nhưng giới hạn theo installer |
| Nguy cơ chọn sai đĩa | Vẫn có | Vẫn có, đồng thời dễ nhầm partition/mount/format |
| Điều bắt buộc phải đọc | Đĩa đích và danh sách thay đổi cuối cùng | Đĩa, partition, filesystem, mount, cờ format và thiết bị boot |
| Khi nên dừng | Không nhận diện được đĩa sẽ thay đổi | Không giải thích được một mục trong sơ đồ hoặc bản tóm tắt |

“Tự động” không có nghĩa không xóa dữ liệu. Trên Desktop, lựa chọn kiểu **Erase disk and install Ubuntu** thay bố cục trên ổ đích; trên Server, **Use an entire disk** cũng là cách cài thay nội dung ổ được chọn. Các tên và tùy chọn thật cần đối chiếu [hướng dẫn Desktop 24.04](https://ubuntu.com/desktop/docs/en/24.04/tutorial/install-ubuntu-desktop/) và [cấu hình storage của Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html).

## 2. Phân biệt đĩa, partition, filesystem và mount point

Bốn khái niệm này thường bị gọi chung là “phân vùng”, nhưng chúng giữ trách nhiệm khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Đĩa/thiết bị khối | Thiết bị lưu trữ vật lý hoặc ảo | `/dev/sda`, `/dev/vda`, `/dev/nvme0n1` |
| Bảng phân vùng | Metadata mô tả các vùng trên đĩa | GPT |
| Partition | Một vùng được mô tả trong bảng phân vùng | `/dev/sda1`, `/dev/nvme0n1p1` |
| Filesystem | Cấu trúc lưu tệp trên partition hoặc thiết bị logic | ext4, FAT32 |
| Mount point | Vị trí ghép filesystem vào cây thư mục | `/`, `/home`, `/boot/efi` |
| Logical volume | Thiết bị logic do LVM cung cấp từ một nhóm lưu trữ | Một LV được format ext4 rồi mount tại `/` |

Tạo partition chưa đồng nghĩa đã có filesystem. Format tạo filesystem và thay cấu trúc dữ liệu trước đó trên vùng đích. Mount chỉ ghép một filesystem vào đường dẫn; chỉ định mount point không tự là lời hứa giữ nguyên dữ liệu nếu tùy chọn format vẫn được bật.

Định dạng lại không phải phương pháp xóa an toàn để bảo đảm không thể phục hồi dữ liệu. Bài này chỉ nói về bố cục cài đặt, không thay quy trình thanh lý thiết bị lưu trữ.

### Cây thư mục không yêu cầu mỗi thư mục có partition riêng

Có thể đặt `/home`, `/var` và `/usr` trong cùng filesystem với `/`. Tách một thư mục thành filesystem riêng là lựa chọn thiết kế, không phải điều kiện để thư mục đó tồn tại.

Tách `/home` có thể hỗ trợ tổ chức dữ liệu hoặc một số cách cài lại, nhưng không thay backup và không bảo đảm mọi dữ liệu ứng dụng nằm ở đó. Tách quá nhiều filesystem nhỏ cũng có thể gây hết chỗ cục bộ dù các vùng khác vẫn còn trống.

## 3. Chốt UEFI/BIOS và thành phần khởi động

### 3.1. UEFI và GPT là hai khái niệm khác nhau

UEFI là môi trường firmware/boot; GPT là kiểu bảng phân vùng. Chúng thường đi cùng trong các cài đặt hiện đại, nhưng không phải hai tên cho cùng một thứ.

Với lab trong bài:

- Bật chế độ UEFI cho VM theo hypervisor.
- Boot installer ở chế độ UEFI.
- Sử dụng bố cục GPT trên đĩa ảo mới.
- Có EFI System Partition — ESP — phục vụ đường khởi động UEFI.

Nếu vào shell của installer hoặc phiên live phù hợp, có thể kiểm tra:

```bash
if [ -d /sys/firmware/efi ]; then
    printf '%s\n' 'Installer booted in UEFI mode'
else
    printf '%s\n' 'No UEFI runtime directory detected'
fi
```

Đây là kiểm tra chế độ môi trường đang boot, không phải xác định mọi khả năng mà firmware có thể hỗ trợ. Nếu kết quả không phù hợp kế hoạch UEFI, quay lại cách boot ISO hoặc cấu hình VM trước khi ghi đĩa.

### 3.2. ESP khác `/boot`

Trong bố cục GRUB phổ biến trên Ubuntu UEFI:

- ESP có kiểu EFI System Partition, thường dùng FAT32 và được mount ở `/boot/efi`.
- `/boot` chứa các thành phần như kernel/initramfs; nó có thể là thư mục trong filesystem `/` hoặc filesystem riêng tùy bố cục.
- ESP không nên bị format ext4 rồi gọi là “EFI” chỉ bằng cách đặt tên thư mục.

Installer có thể tự tạo ESP khi chọn boot device. Kiểm tra phần tóm tắt để tránh tạo trùng một ESP chỉ vì không thấy nó ở bước trước. Kích thước hoặc cách chọn ESP phụ thuộc phiên bản; bố cục thủ công của bài dùng khoảng 1 GiB cho dễ lập kế hoạch, không coi đây là con số bắt buộc cho mọi Ubuntu.

### 3.3. Nếu dùng legacy BIOS

Không ép nguyên sơ đồ ESP UEFI vào một lần boot BIOS. Khi cài GRUB kiểu BIOS trên GPT, có thể cần một vùng BIOS boot nhỏ, không format filesystem thông thường. Các yêu cầu boot phụ thuộc nền tảng; bài này chọn UEFI để giữ một mô hình nhất quán.

Không đổi từ UEFI sang legacy sau cài rồi kết luận Ubuntu đã mất dữ liệu vì không tìm thấy boot entry. Chế độ firmware và sơ đồ khởi động phải được đối chiếu cùng nhau.

## 4. Chuẩn bị lab và nhận diện chính xác đĩa

### 4.1. Điều kiện thực hành

- ISO Ubuntu đúng phiên bản/kiến trúc đã xác minh checksum và nguồn gốc.
- VM có một đĩa ảo mới khoảng **64 GiB** cho bài thủ công, hoặc dung lượng phù hợp cho nhánh tự động.
- Không gắn trực tiếp đĩa vật lý hay thư mục chứa dữ liệu quan trọng làm đích cài đặt.
- Host còn đủ dung lượng thật cho ảnh đĩa VM, cập nhật và mốc khôi phục.
- Có đường mở console và ghi lại thông số VM.

Nếu muốn so sánh hai phương pháp, tạo hai VM độc lập hoặc tạo lại đúng đĩa lab sau khi đã giữ kết quả cần thiết. Không cài thủ công lên bản cài tự động vừa hoàn thành mà không nhận rõ đó là thao tác thay thế hệ thống.

### 4.2. Tên thiết bị có thể thay đổi

`/dev/sda` không có nghĩa luôn là ổ cần cài. Có thể gặp `/dev/vda` trên VirtIO, `/dev/nvme0n1` với NVMe ảo hoặc nhiều đĩa có thứ tự khác.

Trong shell/phiên live nếu có sẵn công cụ:

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,SERIAL,FSTYPE,MOUNTPOINTS
```

Đối chiếu dung lượng, model và cấu hình hypervisor. ISO/ổ quang hoặc USB cài đặt không phải đĩa đích. Serial có thể không hiện trong một số môi trường ảo; khi đó dùng các bằng chứng còn lại và đơn giản hóa số đĩa gắn vào VM.

Không sử dụng lệnh phá bảng phân vùng để “dọn sẵn” một thiết bị chưa nhận diện. Trình cài có màn hình dự kiến thay đổi; tận dụng nó để xem đúng đích trước thao tác ghi.

### 4.3. Ghi một bản thiết kế ngắn

Trước khi vào bước storage, viết:

```text
VM / máy đích:
Đĩa đích và bằng chứng nhận diện:
Chế độ boot:
Nhánh tự động hoặc thủ công:
Filesystem và mount point dự kiến:
Có LVM / mã hóa / swap hay không:
Dữ liệu cần giữ và phương án phục hồi:
```

Với đĩa lab mới, ghi rõ “không có dữ liệu cần giữ”. Với máy có dữ liệu thật, phải có sơ đồ và bản sao đã được kiểm tra phù hợp; bài lab không phải một quy trình dual boot hoàn chỉnh.

## 5. Nhánh A — Phân vùng tự động trên đĩa lab mới

### 5.1. Bước chọn kiểu cài

Trên Desktop, tìm lựa chọn xóa đĩa và cài Ubuntu; trên Server, chọn Guided/Use an entire disk theo giao diện đang dùng. Chọn đúng đĩa đã nhận diện.

Các tùy chọn như LVM, mã hóa, ZFS hoặc tính năng dựa TPM thay đổi theo phiên bản, phần cứng và loại ảnh. Không chọn một tính năng chỉ vì nó có tên “advanced”; mỗi tính năng tạo thêm cấu trúc và yêu cầu phục hồi cần hiểu.

Đối với lần cài lab cơ bản, có thể chọn bố cục không mã hóa và không LVM nếu giao diện cho phép, để quan sát rõ partition → filesystem → mount. Khi cần học LVM hoặc mã hóa, dùng một lần thực hành có mục tiêu riêng và đọc quy trình tương ứng.

### 5.2. Nếu chọn LVM

LVM thường tạo cấu trúc:

```text
Đĩa -> partition làm PV -> volume group -> logical volume -> filesystem -> mount point
```

Dùng toàn đĩa để tạo VG không có nghĩa toàn bộ dung lượng VG phải được cấp cho filesystem `/`. Installer có thể để lại dung lượng VG chưa cấp phát. Đây có thể là thiết kế nhằm mở rộng về sau, không nhất thiết là lỗi mất dung lượng.

LVM không tự mã hóa và cũng không tự sao lưu dữ liệu. Nếu bật mã hóa LUKS trong đường cài hỗ trợ, đó là một lớp khác của sơ đồ; cần giữ passphrase/recovery material theo phương án phù hợp, ngoài đĩa bị mã hóa.

[Hướng dẫn quản lý logical volume của Ubuntu](https://ubuntu.com/server/docs/how-to/storage/manage-logical-volumes/) là tài liệu tiếp theo khi cần quản trị LVM. Không dùng một lệnh resize mẫu để mở rộng đĩa trước khi nhận diện PV, VG, LV và filesystem thật.

### 5.3. Đọc sơ đồ do installer đề xuất

Kiểm tra:

- Đúng đĩa sẽ được tạo bảng phân vùng hoặc format.
- Có filesystem gắn tại `/`.
- Có bố cục boot phù hợp UEFI.
- Không có đĩa dữ liệu khác bị chọn vào nhóm LVM/RAID ngoài dự kiến.
- Dung lượng root đủ cho gói, log và cập nhật của workload.

Không yêu cầu mọi bộ cài tự động tạo đúng cùng số partition. Server, Desktop, LVM, mã hóa và thế hệ installer có thể tạo sơ đồ khác nhau nhưng vẫn hợp lệ.

## 6. Nhánh B — Phân vùng thủ công trong VM UEFI một đĩa mới

### 6.1. Sơ đồ ví dụ

Ca này dùng **một đĩa ảo mới 64 GiB**, không dữ liệu cũ, UEFI, GPT, không LVM và không mã hóa. Mục đích là học mount point, không tối ưu mọi workload.

| Vùng | Kích thước dự kiến | Kiểu/filesystem | Mount point | Format |
| --- | --- | --- | --- | --- |
| ESP | Khoảng 1 GiB hoặc vùng phù hợp được installer tạo | EFI System Partition, FAT32 | `/boot/efi` | Có, vì là vùng mới của đĩa lab |
| Root | 32 GiB | ext4 | `/` | Có |
| Home | Phần còn lại sau vùng boot, root và căn chỉnh | ext4 | `/home` | Có |

Phần `/home` sẽ khoảng 31 GiB nếu ESP khoảng 1 GiB, nhưng thực tế còn căn chỉnh và metadata. Không nhập các số sao cho tổng bằng đúng số dung lượng quảng cáo rồi bỏ qua giới hạn thực tế. Để mục “dùng phần còn lại” của installer xử lý phần dư khi phù hợp.

Sơ đồ không có `/boot` riêng vì đây là ca đơn giản, root ext4 không mã hóa. Nó cũng không dành partition swap riêng. Cách installer chuẩn bị swap phụ thuộc đường cài; sau cài phải kiểm tra thật, không mặc định đã có một kích thước swap cố định.

### 6.2. Bước 1 — Chọn custom/manual storage

Trong Ubuntu Server, chọn **Custom storage layout** hoặc nhãn tương ứng. Trên Desktop, chọn **Manual installation/Manual partitioning** theo phiên bản.

Nhận diện đúng đĩa 64 GiB. Chỉ tạo mới bảng GPT hoặc reformat đĩa trong ca này vì đã xác nhận đây là đĩa lab mới. Nếu giao diện hiển thị partition hoặc dữ liệu không khớp điều kiện, dừng để kiểm tra phần cứng VM; không coi chúng là dữ liệu rác mặc định.

Một số thao tác được lưu dưới dạng kế hoạch cho đến màn hình xác nhận cuối. Tuy vậy, không giả định mọi công cụ chỉnh đĩa ngoài installer đều có cùng cơ chế hoãn ghi. Bài này không chuyển sang chạy các lệnh tạo/xóa partition trong shell.

### 6.3. Bước 2 — Chọn thiết bị boot và tạo/kiểm tra ESP

Với Subiquity, chọn đúng đĩa làm boot device theo menu. Installer có thể tự tạo ESP; kiểm tra nó trước khi tự thêm một vùng khác.

Với giao diện cho phép khai báo trực tiếp, tạo ESP trên đĩa lab với loại EFI System Partition và filesystem được hỗ trợ, thường FAT32; đặt `/boot/efi` nếu giao diện yêu cầu mount point. Không đánh dấu một partition ext4 là EFI chỉ bằng tên.

Nếu kích thước do installer tự tạo khác 1 GiB nhưng đáp ứng yêu cầu của chính phiên bản đó, ghi kích thước thật vào kết quả lab. Không tạo ESP thứ hai chỉ để làm bảng khớp số mẫu.

### 6.4. Bước 3 — Tạo root ext4

Từ vùng trống còn lại, tạo partition khoảng 32 GiB, chọn ext4 và mount point `/`.

`/` là gốc cây thư mục, khác thư mục người dùng root là `/root`. Không đặt mount point `/root` thay `/`, vì như vậy vẫn thiếu filesystem gốc hệ điều hành.

Giữ cờ format vì đây là partition mới. Kiểm tra lại không chọn partition ESP cho thao tác ext4 hoặc gắn nhầm filesystem root vào `/home`.

### 6.5. Bước 4 — Tạo home ext4

Tạo partition từ phần trống còn lại, chọn ext4 và mount `/home`. Trong ca mới hoàn toàn, chọn format vùng mới đó.

Sau cài, thư mục tài khoản thường sẽ nằm dưới `/home/TEN_USER`. Lợi ích của bài là thấy `/` và `/home` thuộc hai filesystem, không phải tự động có một bản sao dữ liệu.

Với workload server có dữ liệu ứng dụng chủ yếu dưới `/var` hoặc `/srv`, sơ đồ này có thể không phù hợp. Không dùng kết quả lab làm thiết kế chung cho mọi máy chủ; cần tính theo dữ liệu ứng dụng và khả năng mở rộng.

### 6.6. Bước 5 — Kiểm tra phần còn trống và swap

Ghi lại nếu còn một khoảng chưa cấp phát. Phân biệt:

- Dung lượng trống trong filesystem.
- Khoảng đĩa chưa có partition.
- Dung lượng VG chưa cấp cho LV nếu dùng LVM.

Đây là ba trạng thái khác nhau. Ca thủ công này không dùng LVM, nên không được gọi khoảng đĩa chưa partition là “VG free”.

Không cần tạo swap partition theo quy tắc “bằng RAM” cho mọi máy. Swap, swapfile, zram và yêu cầu hibernate là những chủ đề có điều kiện riêng. Với lab chỉ cần boot và học quản trị, ghi lại cách swap thực tế được chuẩn bị; nếu bài sau có yêu cầu cụ thể thì bổ sung theo quy trình đó.

## 7. Điểm kiểm tra trước khi installer ghi thay đổi

Cả hai nhánh phải dừng ở bản tóm tắt để **tự đối chiếu kế hoạch với đích thật** trước khi bấm xác nhận. Đây là bước người cài đọc và quyết định trong quy trình cài đặt, không phải yêu cầu chạy một lệnh xóa đĩa để kiểm tra.

| Câu hỏi | Bằng chứng cần nhìn thấy |
| --- | --- |
| Sẽ thay đổi đĩa nào? | Dung lượng/model/đường dẫn khớp đĩa lab |
| Partition nào tạo mới, xóa hoặc format? | Danh sách thay đổi rõ ràng, không có vùng cần giữ bị format |
| `/` nằm ở đâu? | Filesystem đúng loại và dung lượng theo kế hoạch |
| UEFI boot từ đâu? | ESP/boot device được chỉ định đúng |
| `/home` riêng có đúng không? | Chỉ áp dụng nhánh thủ công đã thiết kế |
| Có lớp LVM/mã hóa ngoài dự kiến không? | Tùy chọn khớp kế hoạch, biết dữ liệu phục hồi cần giữ |
| Các ổ khác có bị ảnh hưởng không? | Không có thay đổi ngoài phạm vi được chọn |

Nếu một mục không khớp, quay lại sửa kế hoạch hoặc hủy trước khi ghi. Không bấm tiếp chỉ vì installer không hiện lỗi đỏ: phần mềm không biết tệp nào có giá trị đối với người dùng.

Khi đúng đĩa lab và sơ đồ đã khớp, xác nhận cho installer thực hiện. Sau điểm này, hủy cửa sổ không bảo đảm hoàn tác những thay đổi đã ghi.

## 8. Hoàn tất cài đặt và boot lần đầu

Tiếp tục các màn hình cấu hình tài khoản, hostname và những thành phần cần cho mục tiêu lab. Trên Server có thể chọn OpenSSH server nếu cần quản trị từ máy trạm; không chọn thêm dịch vụ không liên quan chỉ để lấp đầy danh sách.

Chờ cài đặt hoàn tất và xem thông báo lỗi nếu có. Khi được yêu cầu restart, tháo ISO hoặc chỉnh thứ tự boot theo hướng dẫn của hypervisor, rồi boot từ đĩa đã cài.

Nếu dùng mã hóa theo một nhánh khác, chuẩn bị cách nhập passphrase/recovery cần thiết. Một máy chưa mở khóa filesystem không thể cung cấp dịch vụ chỉ vì SSH đã được chọn trong installer.

Đăng nhập và ghi lại hệ điều hành:

```bash
cat /etc/os-release
uname -r
hostnamectl
```

Chưa kết luận phân vùng đúng chỉ vì vào được shell. Cần kiểm tra các filesystem được mount và khả năng khởi động lại.

## 9. Xác minh sơ đồ thật sau cài

### 9.1. Thiết bị, filesystem và mount point

```bash
lsblk -o NAME,TYPE,SIZE,PTTYPE,FSTYPE,UUID,MOUNTPOINTS
findmnt /
findmnt /boot/efi
findmnt /home
df -hT
```

Trong nhánh tự động không tách `/home`, `findmnt /home` có thể không trả một mount riêng. Điều đó không chứng minh thư mục `/home` không tồn tại; có thể nó thuộc filesystem `/`.

Để xem filesystem chứa một đường dẫn, dùng:

```bash
findmnt --target /home
```

Ở nhánh thủ công, root và home cần được nhận diện thành các filesystem riêng theo kế hoạch. Dung lượng hiển thị trong `df` có thể nhỏ hơn partition vì metadata, vùng dự trữ và cách biểu diễn đơn vị; không yêu cầu khớp từng byte với con số người học nhập vào installer.

### 9.2. Cấu hình mount khi boot

```bash
cat /etc/fstab
findmnt --verify
```

Đọc các tham chiếu UUID hoặc thiết bị và mount point; đừng sửa tệp chỉ để đổi thứ tự giống một ví dụ trên mạng. UUID là định danh filesystem/đối tượng tương ứng, khác tên model và khác tên `/dev/sdX` có thể đổi thứ tự.

`findmnt --verify` giúp kiểm tra một số điều kiện của fstab, nhưng không thay thử nghiệm boot. Cũng không tự chứng minh backup hay dung lượng đủ cho ứng dụng.

Nếu dùng một phiên live sau cài để điều tra, cần nhớ `/etc/fstab` của phiên live không phải tệp của hệ trên đĩa đích trừ khi đã truy cập đúng filesystem cài đặt. Luôn xác định mình đang đọc hệ nào.

### 9.3. Swap và LVM nếu có

```bash
swapon --show
free -h
```

Đọc trạng thái thực tế, không mặc định một tệp hay partition swap phải có tên cụ thể. Không có swap không làm mọi hệ thống vô hiệu, nhưng cần đánh giá theo workload và khả năng RAM.

Nếu đã chọn LVM và các công cụ có sẵn:

```bash
sudo pvs
sudo vgs
sudo lvs
```

Dùng kết quả để phân biệt dung lượng VG chưa cấp với dung lượng filesystem đang dùng. Không chạy lệnh mở rộng hoặc thu nhỏ trong bài cài đặt chỉ vì thấy các con số khác nhau.

### 9.4. Kiểm tra boot không có ISO

Đảm bảo ISO đã được tháo hoặc không còn ưu tiên khởi động. Lưu công việc rồi reboot VM lab một lần có chủ đích. Đăng nhập lại và kiểm tra các mount quan trọng vẫn có mặt.

Nếu tách `/home`, tạo một tệp thử vô hại trong thư mục tài khoản trước reboot rồi đọc lại sau boot. Điều này kiểm tra một phần hành vi lưu và mount, không phải phép kiểm chứng toàn bộ độ tin cậy ổ đĩa.

## 10. Khi cài vào máy có dữ liệu hoặc nhiều hệ điều hành

Đây là tình huống khác với đĩa mới của lab. Trước khi thao tác cần có:

- Bản sao dữ liệu và cách khôi phục đã được kiểm tra phù hợp.
- Sơ đồ các đĩa/partition, vai trò của ESP, vùng recovery và hệ điều hành đang dùng.
- Hiểu trạng thái mã hóa, khóa phục hồi, boot mode và các yêu cầu của hệ hiện tại.
- Kế hoạch vùng nào được giữ, vùng nào được format và bootloader đặt ở đâu.

Không coi lựa chọn “cài song song” là đủ để bỏ đọc tóm tắt. Không nhận diện partition Windows chỉ bằng số thứ tự; kích thước, filesystem và vai trò cần được đối chiếu.

### Giữ `/home` cũ không chỉ là bỏ dấu format

Nếu tái sử dụng `/home`, cần kiểm tra đúng filesystem, UID/GID, quyền truy cập và cấu hình ứng dụng. Một bản hệ điều hành mới có thể viết lại các dotfile hoặc chuyển dữ liệu cấu hình ngay khi người dùng đăng nhập.

Vì vậy, bỏ format chỉ giảm một loại thay đổi, không tạo bảo đảm rằng nội dung sẽ nguyên vẹn sau mọi thao tác. Không dùng một `/home` duy nhất như bản sao lưu duy nhất của chính dữ liệu đó.

### ESP dùng chung cần xử lý có mục tiêu

UEFI có thể dùng chung một ESP cho nhiều bootloader. Format ESP đang được hệ khác sử dụng có thể làm mất thành phần khởi động của hệ đó. Việc không format ESP không đồng nghĩa installer không thêm hoặc cập nhật tệp boot.

Nếu không giải thích được vai trò một vùng trên máy thật, tiến hành bài lab trên VM trước. Bài này không cung cấp thao tác thu nhỏ NTFS, chuyển RAID/RST, giải mã BitLocker hoặc sửa boot cho mọi tình huống dual boot.

## 11. Chẩn đoán sau cài theo đúng lớp

| Hiện tượng | Hướng kiểm tra | Điều chưa nên làm ngay |
| --- | --- | --- |
| VM quay lại installer | ISO còn được boot trước đĩa | Cài lại và format lần nữa |
| Firmware không thấy hệ boot | Chế độ UEFI/BIOS, boot device, ESP và thứ tự boot | Chuyển ngẫu nhiên qua các chế độ firmware |
| Thiếu root mount trong installer | Chưa có filesystem gắn `/` | Gắn nhầm `/root` để thay thế |
| Không có ESP hợp lệ khi dùng UEFI | Thiết bị boot, kiểu partition và filesystem | Tạo nhiều ESP không có kế hoạch |
| Root nhỏ hơn tổng đĩa | LVM chưa cấp hết, partition khác hoặc khoảng chưa phân vùng | Format toàn đĩa để “lấy lại dung lượng” |
| `/home` không có mount riêng | Phân biệt nhánh tự động và thủ công | Kết luận thư mục đã mất chỉ từ một lệnh |
| Boot vào emergency mode | Đọc lỗi mount, UUID, fstab hoặc thiết bị liên quan | Xóa dòng fstab không biết vai trò |
| Cài xong nhưng không boot khi tháo đĩa khác | Bootloader có thể đặt trên thiết bị khác | Ghi đè mọi ESP cùng lúc |

Khi không boot được, dùng console để ghi đúng thông báo. Có thể dùng media live phù hợp để **quan sát** sơ đồ lưu trữ trước khi chọn quy trình phục hồi; không chạy công cụ sửa filesystem hoặc cài lại bootloader lên đích suy đoán.

Nếu lỗi xuất hiện sau thay đổi phân vùng, giữ sơ đồ và tóm tắt đã ghi làm bằng chứng. Nó hữu ích hơn việc chỉ nhớ “tôi đã dùng tùy chọn mặc định”.

## 12. Bài thực hành và tự đối chiếu

### Đề bài

Chọn **một** nhánh trên VM có đĩa ảo mới:

- Nhánh tự động: cài trên toàn đĩa lab và mô tả sơ đồ do installer tạo.
- Nhánh thủ công: đĩa 64 GiB, UEFI/GPT, ESP phù hợp, root ext4 khoảng 32 GiB và `/home` ext4 dùng phần còn lại; không LVM, không mã hóa trong ca này.

Trước khi xác nhận ghi, ghi hoặc lưu bản tóm tắt các vùng sẽ format và thiết bị boot. Sau cài, thu thập `lsblk`, `findmnt`, `df`, fstab và swap theo hướng dẫn. Reboot không dùng ISO rồi kiểm tra lại.

### Tiêu chí đạt

| Nội dung | Đạt khi |
| --- | --- |
| Nhận diện đĩa | Có bằng chứng đúng đĩa ảo lab, không chạm ổ dữ liệu khác |
| Chế độ boot | UEFI của môi trường cài và sơ đồ boot nhất quán |
| Root | Filesystem `/` tồn tại, đúng vị trí và đủ dung lượng kế hoạch |
| ESP | Có vùng phù hợp được dùng đúng cho UEFI |
| Home | Được giải thích theo nhánh; nhánh thủ công có filesystem riêng |
| Swap | Ghi trạng thái thật, không suy đoán từ một cấu hình mặc định cũ |
| LVM | Nếu dùng ở nhánh tự động, giải thích được các lớp cùng khoảng còn trống |
| Bằng chứng | Bố cục sau cài khớp tóm tắt đã chấp nhận, có giải thích chênh đơn vị |
| Boot lại | Khởi động được từ đĩa, các mount cần thiết hoạt động |

Ca thủ công có root 32 GiB và home gần 31 GiB là thiết kế minh họa. Không dùng con số đó để kết luận mọi Ubuntu Server hoặc mọi Desktop đều nên chia như vậy.

### Câu hỏi tự kiểm tra

1. **Tại sao tên `/dev/sda` chưa đủ để chọn ổ cài?** Tên phụ thuộc thiết bị và thứ tự phát hiện; cần đối chiếu dung lượng, model và cấu hình thật.
2. **Tạo partition và format có cùng nghĩa không?** Không; partition xác định vùng, format tạo filesystem và thay cấu trúc dữ liệu của vùng đó.
3. **Vì sao `/root` không thay cho mount `/`?** `/root` là thư mục cá nhân của root, còn `/` là gốc hệ thống.
4. **Tự động dùng cả đĩa có nghĩa filesystem root luôn dùng hết cả đĩa không?** Không; có thể có ESP, vùng boot, swap, filesystem khác hoặc VG còn dung lượng chưa cấp.
5. **Có cần partition riêng cho mọi thư mục Linux không?** Không; nhiều thư mục có thể nằm trong cùng filesystem root.
6. **Giữ `/home` không format có thay backup không?** Không; thao tác cài, đăng nhập và ứng dụng vẫn có thể làm thay đổi dữ liệu/cấu hình.
7. **Phân vùng hợp lệ có đủ chứng minh hệ boot được không?** Chưa; cần nhất quán boot mode/bootloader và kiểm tra khởi động thật từ đĩa.

Khi hoàn thành, người học phải giải thích được mỗi filesystem nằm trên thiết bị nào, mount ở đâu và thành phần boot thuộc đĩa nào. Khả năng đọc sơ đồ thật đó là nền cho quản lý lưu trữ, kernel, cập nhật và nâng cấp Ubuntu về sau.