# Thay thành viên lỗi và theo dõi quá trình rebuild

Một mảng RAID vẫn truy cập được khi một thành viên lỗi không có nghĩa nó đã an toàn trở lại. Trong trạng thái degraded, khả năng dự phòng có thể đã giảm mạnh hoặc hết ở những vùng dữ liệu liên quan. Thêm một đĩa mới là điểm bắt đầu của quá trình khôi phục bản sao hoặc parity, không phải dấu hiệu hoàn tất.

Bài học dùng Ubuntu làm môi trường thực hành và lấy **Linux MD RAID được quản lý bằng mdadm** làm quy trình chính. Trường hợp minh họa là RAID1 hai thành viên, mảng đã được assemble, một thành viên đã lỗi, thành viên còn lại đọc ổn định và có thiết bị thay thế được xác minh. LVM RAID, RAID phần cứng, mảng không khởi động được hoặc nhiều thành viên lỗi cần nhánh xử lý riêng.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Xác định đúng lớp RAID và mảng cần xử lý.
- Phân biệt faulty, removed, spare, rebuilding, active sync và degraded.
- Đối chiếu thành viên logic với đúng ổ vật lý trước khi thay.
- Kiểm tra điều kiện dự phòng, dung lượng và khả năng tương thích của đích.
- Thực hiện quy trình thay một thành viên đã lỗi trong lab được chuẩn bị.
- Theo dõi recovery bằng `/proc/mdstat`, `mdadm --detail`, sysfs và log.
- Không nhầm recovery với resync, check, repair hoặc reshape.
- Xác minh dự phòng đã được khôi phục cùng hoạt động của lớp trên.
- Dừng đúng lúc khi có lỗi đọc mới hoặc trạng thái không đủ để tái tạo dữ liệu.

Phần quan sát và phân tích có thể làm mà không thay đổi mảng. Phần lệnh ghi chỉ dành cho máy thử nghiệm hoặc thay đổi được cấp quyền, có backup phù hợp và thiết bị được bàn giao rõ ràng.

Bài không yêu cầu cố tình làm hỏng một thành viên thật, rút đĩa đang hoạt động để thử hoặc tạo lại mảng chứa dữ liệu.

## 2. Chọn đúng cơ chế RAID

### 2.1. Linux MD RAID

Linux MD cung cấp thiết bị mảng từ các thiết bị khối thành viên. `mdadm` dùng để quản lý các mảng này, bao gồm xem thông tin, thêm spare và loại thành viên lỗi. [Tài liệu mdadm](https://man7.org/linux/man-pages/man8/mdadm.8.html)

Mô hình thường gặp:

```text
Ổ/phân vùng thành viên
        ↓
Linux MD RAID, ví dụ /dev/md0
        ↓
Filesystem
        ↓
Điểm gắn và ứng dụng
```

Hoặc:

```text
Ổ/phân vùng thành viên
        ↓
Linux MD RAID
        ↓
LVM PV → VG → LV
        ↓
Filesystem
        ↓
Ứng dụng
```

Nếu PV nằm trên `/dev/md0`, thay một ổ thành viên thường là thao tác ở lớp MD. Không dùng pvmove trên một phân vùng thành viên MD như thể đó là PV độc lập.

### 2.2. LVM RAID là cấu trúc khác

Một RAID LV được LVM quản lý có thể dùng các thành phần ẩn trên PV và cơ chế kernel liên quan. Giao diện quản trị và quy trình thay thành phần thuộc LVM RAID, không dùng nguyên lệnh mdadm của bài. [Tài liệu LVM RAID](https://man7.org/linux/man-pages/man7/lvmraid.7.html)

Nếu báo cáo `lvs` cho thấy kiểu RAID và không có một mảng MD độc lập tương ứng do mdadm quản lý, cần xác định đúng quy trình LVM. Không xóa thành phần ẩn hoặc ghép chúng thành một mảng MD mới.

### 2.3. RAID phần cứng và metadata ngoài

Với bộ điều khiển RAID phần cứng, hệ điều hành có thể chỉ thấy volume logic. Thay ổ và theo dõi rebuild thuộc công cụ của bộ điều khiển/nền tảng.

MD với external metadata hoặc container cũng có thêm cơ chế quản lý. Không suy từ việc có một tên `md...` rằng cấu hình đó giống hệt mảng native MD RAID1 trong lab.

Bước đầu luôn là **nhận diện lớp đang quản lý dữ liệu**, sau đó mới chọn công cụ.

## 3. Degraded và khả năng tái tạo dữ liệu

### 3.1. Hoạt động được không đồng nghĩa còn đủ dự phòng

Trong RAID1 hai thành viên, nếu một bản sao đã lỗi, mảng có thể tiếp tục phục vụ từ bản còn lại. Trong khoảng đó, lỗi nghiêm trọng ở nguồn còn lại có thể khiến dữ liệu không tái tạo đầy đủ.

Các mức RAID có khả năng chịu lỗi khác nhau:

| Kiểu phổ biến | Cách hiểu cần giữ |
|---|---|
| RAID1 nhiều bản | Còn ít nhất một bản hợp lệ là điều kiện quan trọng; vẫn phải xét lỗi dữ liệu và trạng thái thật |
| RAID5 | Một thành viên lỗi là mức suy giảm đáng kể, cần đủ các thành phần còn lại hợp lệ |
| RAID6 | Có hai lớp parity theo thiết kế, nhưng không vì vậy bỏ qua lỗi đọc hoặc trạng thái không nhất quán |
| RAID10 | Khả năng chịu nhiều lỗi phụ thuộc layout và các bản sao nào cùng mất |
| RAID0/linear không dự phòng | Không có quy trình rebuild một thành viên mất từ parity/mirror còn lại như RAID dự phòng |

Driver MD mô tả sự khác biệt chịu lỗi giữa các level, trong đó RAID10 phụ thuộc cấu hình. [Tài liệu md](https://man7.org/linux/man-pages/man4/md.4.html)

Không dùng câu “RAID10 chịu được hai ổ lỗi” như quy luật cho mọi cặp ổ. Cũng không đếm đơn giản số thành viên còn thấy mà bỏ qua bản sao nào còn hợp lệ.

### 3.2. Thiết bị mới không tạo ra dữ liệu đã mất

Rebuild cần nguồn dữ liệu và/hoặc parity hợp lệ từ thành phần còn lại. Một ổ trắng chỉ là nơi nhận dữ liệu được tái tạo.

Nếu số hoặc vị trí lỗi đã vượt khả năng phục hồi, cần đánh giá backup, lịch sử thành viên và quy trình cứu dữ liệu. Không ép assemble hoặc tạo lại mảng để làm xuất hiện một thiết bị dễ mount.

### 3.3. RAID không thay thế backup

Rebuild có thể tăng tải đọc lên những ổ còn lại. Lỗi quản trị, hỏng filesystem, xóa nhầm hoặc sự cố chung của hạ tầng không được giải quyết chỉ bằng việc có mirror/parity.

Trước thao tác, biết dữ liệu quan trọng đã được bảo toàn ra sao và có thể khôi phục thế nào. Nếu mảng đang suy giảm, việc lấy thêm bản sao cần được đánh giá cùng tải và sức khỏe nguồn, không phát động nhiều bài đọc nặng không kiểm soát.

## 4. Thuật ngữ và trạng thái cần đọc đúng

| Trạng thái/thuật ngữ | Ý nghĩa định hướng | Không được suy ra |
|---|---|---|
| `active` của mảng | Mảng đang được cung cấp | Mọi thành viên đều khỏe |
| `clean` | Trạng thái sạch theo metadata/cơ chế mảng tại thời điểm đó | Không degraded hoặc mọi byte ứng dụng đã được kiểm chứng |
| `degraded` | Thiếu mức thành viên hoạt động theo cấu hình | Mảng chắc chắn mất hết dữ liệu hoặc chắc chắn an toàn |
| `faulty` | Thành viên bị đánh dấu lỗi | Chỉ nhìn tên đường là biết đúng ổ vật lý |
| `removed` | Vị trí thành viên không còn thiết bị gắn tương ứng | Ổ cũ đã được rút vật lý |
| `spare` | Thiết bị dự phòng đang được mảng quản lý | Đã chứa đầy đủ dữ liệu của một thành viên active |
| `spare rebuilding` | Thiết bị đang nhận dữ liệu tái tạo | Có thể ngắt nguồn còn lại |
| `active sync` | Thành viên tham gia hoạt động và đồng bộ theo mảng | Có backup độc lập hoặc mọi dữ liệu đều đúng ngữ nghĩa ứng dụng |

Trạng thái mảng có thể kết hợp nhiều từ, chẳng hạn clean nhưng degraded. Không chỉ tìm chữ clean rồi kết luận toàn bộ lần thay ổ đã xong.

Một spare có thể tự được sử dụng khi mảng có vị trí thiếu. Nếu spare đã bắt đầu recovery, kế hoạch hiện tại phải tính trạng thái đó, không tiếp tục như chưa có hoạt động nào.

## 5. Xác minh trước khi thay

### 5.1. Đúng host và đúng mảng

Quan sát:

```bash
hostname
cat /proc/mdstat
lsblk -p -o NAME,TYPE,SIZE,MODEL,SERIAL,WWN,FSTYPE,UUID,MOUNTPOINTS
```

Tên mảng và tên thiết bị có thể khác sau khởi động hoặc theo cấu hình. Ghi UUID mảng và quan hệ thực tế, không chỉ tên `/dev/md0` trong một ghi chú cũ.

Một ổ có thể chứa nhiều phân vùng thuộc nhiều mảng. Nếu sẽ rút cả ổ, phải xem tất cả vai trò trên ổ đó.

Nếu lệnh không có cột như mẫu, dùng trợ giúp của phiên bản cài đặt và giữ cùng mục tiêu quan sát. Không sửa hệ thống lưu trữ để làm đầu ra giống bài.

### 5.2. Báo cáo của mảng

Với mảng đã xác minh là `/dev/md0` trong ví dụ:

```bash
sudo mdadm --detail /dev/md0
```

Ghi các mục:

- UUID mảng.
- RAID level, số thành viên cấu hình và dung lượng.
- Số active, working, failed và spare.
- Trạng thái tổng thể.
- Bảng thiết bị, role và trạng thái từng thành viên.
- Hoạt động recovery/resync nếu có.
- Loại metadata và cấu trúc đặc biệt cần lưu ý.

Không lấy cột Number hoặc một số trong tên thành viên làm số khe vật lý. Role logic, số thiết bị và bay/khe là những khái niệm cần đối chiếu, không dùng thay nhau.

### 5.3. Đọc log theo thời điểm sự cố

```bash
sudo journalctl -k --since "1 hour ago" --no-pager
```

Tìm mối liên hệ giữa sự kiện MD, lỗi I/O, reset kết nối và tên thiết bị tại thời điểm đó. Lỗi phần mềm RAID có thể bắt nguồn từ ổ, cáp, nguồn, backplane hoặc đường truy cập.

Không kết luận chỉ từ một dòng cũ hoặc một bộ đếm mà không biết lúc nào xuất hiện. Nếu tên thiết bị đã đổi sau reboot, đối chiếu serial/WWN và hồ sơ hạ tầng.

### 5.4. Ghép thiết bị logic với đúng ổ vật lý

Trước thao tác rút/đổi, bảng kiểm kê cần có:

| Vai trò | Dữ kiện |
|---|---|
| Mảng | Tên hiện tại, UUID, level và trạng thái |
| Thành viên lỗi | Partition/whole-device, role, trạng thái MD |
| Ổ chứa thành viên lỗi | Model, serial/WWN, đường/khe được nền tảng xác nhận |
| Thành viên còn lại | Danh tính và tình trạng đọc/ghi |
| Thiết bị thay | Danh tính, dung lượng, trạng thái bàn giao |
| Các vai trò cùng ổ | Mảng khác, boot, EFI, swap, filesystem hoặc lớp khác |

Không dựa vào chữ `sdb` trên terminal để đoán nhãn “Disk 2” trên máy. Nếu không xác định chắc thiết bị vật lý, dừng thao tác phần cứng.

Dùng chức năng định vị ổ/khe do nền tảng hỗ trợ nếu có, theo quy trình của thiết bị. Không dùng lệnh LED hoặc reset chung cho mọi bộ điều khiển.

### 5.5. Điều kiện dừng

Dừng nhánh thay thông thường nếu:

- Không chắc thành viên nào lỗi hoặc đích nào được phép ghi.
- Có thêm lỗi đọc trên nguồn còn lại.
- Mảng chưa được assemble hoặc đang thiếu quá khả năng phục hồi đã xác minh.
- Mảng RAID5/6 đồng thời dirty và degraded hoặc metadata có dấu hiệu không nhất quán.
- Đang reshape hoặc một hoạt động khác ngoài kế hoạch.
- Thiết bị đích chứa dữ liệu/metadata chưa được bàn giao.
- Đĩa còn vai trò khác chưa giải phóng.
- Hạ tầng không cho phép thay theo cách đang dự kiến.
- Chưa có phương án bảo toàn dữ liệu phù hợp.

Giữ nguyên những thiết bị còn cần để đọc dữ liệu. Không dùng force để biến trạng thái không rõ thành một mảng nhìn có vẻ đầy đủ.

## 6. Chuẩn bị thiết bị thay thế

### 6.1. Phù hợp về dung lượng và định dạng thiết bị

Thiết bị hoặc phân vùng thay phải cung cấp đủ vùng mà mảng cần, có tính đến cách bố trí metadata và các yêu cầu tương thích. Hai ổ được bán cùng tên dung lượng có thể khác số byte thực.

Có thể xem kích thước byte của một phân vùng đã xác minh:

```bash
sudo blockdev --getsize64 /dev/sdd1
```

`--getsize64` trả kích thước thiết bị theo byte; các tùy chọn khác của blockdev có thể là thao tác thay đổi, nên chỉ dùng đúng chức năng quan sát ở đây. [Tài liệu blockdev](https://man7.org/linux/man-pages/man8/blockdev.8.html)

Đối chiếu với yêu cầu component của mảng, cấu hình phân vùng và định dạng sector. Không chọn thiết bị chỉ dựa nhãn “1 TB” hoặc kết quả đã làm tròn.

Một thiết bị lớn hơn thường không làm mảng tăng dung lượng tự động chỉ vì được dùng thay thành viên. Thay thành viên và grow/reshape là công việc khác.

### 6.2. Đích mới phải được phép ghi

Kiểm tra cây của đúng ổ thay:

```bash
lsblk -p -o NAME,TYPE,SIZE,MODEL,SERIAL,FSTYPE,UUID,MOUNTPOINTS /dev/sdd
sudo wipefs /dev/sdd1
sudo mdadm --examine /dev/sdd1
```

Đây là ví dụ với phân vùng đích đã được chuẩn bị sẵn. Không chạy trên một tên bất kỳ để tìm xem có thể dùng được không.

`mdadm --examine` xem metadata của thành phần; `--detail` xem mảng. Hai đối tượng khác nhau. Không có superblock được nhận diện chưa đủ chứng minh toàn thiết bị không chứa dữ liệu cần giữ.

Nếu thấy filesystem, metadata mảng khác hoặc UUID không mong đợi, dừng và giải quyết bàn giao. Không tự xóa chữ ký hoặc zero superblock để vượt kiểm tra.

### 6.3. Phân vùng thay không cần filesystem riêng

Trong mô hình dùng partition làm thành viên, đích được chuẩn bị với kích thước và bố cục phù hợp trước khi thêm. Dữ liệu RAID sẽ được ghi theo cơ chế của mảng.

Không chạy `mkfs` lên partition thành viên mới để “làm sẵn định dạng”. Filesystem nằm trên thiết bị mảng hoặc lớp bên trên, không phải một filesystem độc lập để mount trên từng thành viên.

Nếu đĩa có nhiều phân vùng phục vụ boot hoặc mảng khác, lập kế hoạch từng phần. Không sao chép mù bảng phân vùng hoặc toàn bộ superblock của ổ còn khỏe sang đích.

### 6.4. Thiết bị mới và thành viên cũ quay lại là hai trường hợp

Một đĩa thay mới trắng khác với một thành viên tạm mất kết nối rồi xuất hiện lại. Bitmap, event counter và trạng thái metadata có thể làm cách xử lý một thành viên cũ khác một lần rebuild toàn bộ.

Không dùng `--re-add` như cách thêm mọi thiết bị mới. Cũng không mặc định thành viên cũ quay lại luôn có dữ liệu mới nhất.

Bài minh họa dùng đích mới đã được bàn giao; ca tái nhập một thành viên cũ cần xác định lịch sử và trạng thái trước.

## 7. Tình huống minh họa

### 7.1. Dữ kiện

Một mảng MD native RAID1 hai thành viên:

```text
Mảng: /dev/md0
RAID level: raid1
Số thành viên cấu hình: 2

Thành viên cũ:
  /dev/sdb1 — đã được xác minh faulty, vẫn còn node thiết bị
  /dev/sdc1 — active sync, nguồn còn lại đọc ổn định

Đích thay:
  /dev/sdd1 — phân vùng lab mới được phép ghi
  đủ kích thước và tương thích với mảng

Lớp trên:
  mảng dữ liệu riêng, không phải thiết bị khởi động
  dữ liệu mẫu có backup đã kiểm tra
```

Mảng đang degraded nhưng đủ điều kiện RAID1 của mô hình để dựng bản sao mới. Không có spare hoặc recovery đang chạy trước bước thêm.

Các tên chỉ minh họa cú pháp. Trong máy thật, phải đối chiếu UUID mảng, serial và vai trò ngay trước mỗi lệnh thay đổi.

### 7.2. Bản đồ trước và sau

Trước:

```text
/dev/md0 — RAID1, degraded
├── /dev/sdb1  faulty
└── /dev/sdc1  active sync
```

Trong recovery:

```text
/dev/md0 — vẫn chưa khôi phục đủ dự phòng
├── /dev/sdc1  nguồn hợp lệ
└── /dev/sdd1  đang nhận dữ liệu
```

Sau khi hoàn tất và được xác minh:

```text
/dev/md0 — hai thành viên active sync theo cấu hình
├── /dev/sdc1
└── /dev/sdd1
```

Tên, role và số nội bộ của thành viên thay có thể khác thiết bị cũ. Không yêu cầu số trong ngoặc vuông của proc trở về đúng con số cũ để mới coi là thành công.

## 8. Quy trình thay thành viên đã lỗi

Làm từng bước, đọc kết quả và xác minh mốc trước khi tiếp tục. Không dán toàn bộ các lệnh thành một chuỗi chạy không kiểm tra.

### 8.1. Bước 1 — Chụp trạng thái hiện tại

```bash
cat /proc/mdstat
sudo mdadm --detail /dev/md0
sudo journalctl -k --since "30 minutes ago" --no-pager
```

Ghi UUID, level, số thành viên hoạt động, tình trạng nguồn còn lại và danh tính đích.

Nếu một spare đã được tự động dùng hoặc recovery đã bắt đầu, cập nhật kế hoạch theo trạng thái thật. Không thêm thiết bị khác hoặc fail nguồn còn lại vì đầu vào không giống bản ghi cũ.

### 8.2. Bước 2 — Xác nhận thành viên lỗi

Trong mô hình, `/dev/sdb1` đã faulty nên không cần chạy lệnh đánh dấu lại chỉ để đủ một mẫu.

Nếu một quy trình được cấp quyền yêu cầu đánh dấu **đúng thành viên đã được chẩn đoán cần loại** và mảng còn đủ điều kiện, cú pháp là:

```bash
sudo mdadm --manage /dev/md0 --fail /dev/sdb1
```

Đây là thao tác thay đổi trạng thái. Không chạy nó lên thành viên khỏe để diễn tập trên dữ liệu thật, không dùng để tìm ổ nào đang lỗi.

Sau thao tác nếu có thực hiện:

```bash
sudo mdadm --detail /dev/md0
cat /proc/mdstat
```

Phải thấy đúng đối tượng được đánh dấu, không có thành viên khỏe khác bị ảnh hưởng. Nếu số active giảm ngoài dự kiến, dừng ngay việc loại/thêm và đánh giá trạng thái.

Với một thiết bị còn hoạt động nhưng có cảnh báo suy giảm, có thể tồn tại cơ chế thay chủ động giữ nó phục vụ trong lúc sao chép nếu cấu hình hỗ trợ. Không tự biến cảnh báo thành fail trước khi đánh giá lựa chọn; bài này xử lý thành viên đã faulty.

### 8.3. Bước 3 — Loại thành viên faulty khỏi mảng

Khi đã xác minh thành viên lỗi đúng là `/dev/sdb1` và không còn là nguồn active cần giữ:

```bash
sudo mdadm --manage /dev/md0 --remove /dev/sdb1
```

Kiểm tra:

```bash
sudo mdadm --detail /dev/md0
cat /proc/mdstat
```

Mảng vẫn degraded theo mô hình và tiếp tục dùng `/dev/sdc1`. Thành viên faulty đã được loại logic, nhưng ổ vật lý có thể vẫn cắm và còn các phân vùng khác.

Nếu node cũ đã mất hoặc vị trí đã removed từ trước, không cố tạo lại node/tên hoặc fail một thiết bị khác để làm bước này chạy được. Dùng trạng thái mảng hiện tại để quyết định bước tương ứng.

Quy trình quản trị RAID mô tả việc xác nhận lỗi, loại thành phần faulty và thêm đích thay; thành viên mới có thể ở trạng thái rebuilding trước khi active sync. [Hướng dẫn thay đĩa lỗi trong MD RAID](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_storage_devices/managing-raid_managing-storage-devices#replacing-a-failed-disk-in-raid_managing-raid)

### 8.4. Bước 4 — Thay phần cứng theo đúng nền tảng nếu cần

Lab có đích mới đã gắn đồng thời nên không cần rút nguồn để có khe trống. Trên máy thật, cách thay phụ thuộc khả năng hot-plug, cáp, vỏ và quy trình nhà quản trị.

Chỉ ngắt đúng thiết bị đã đối chiếu vật lý, sau khi mọi vai trò trên cả ổ được xử lý. Đừng ngắt thành viên còn active để “đổi thứ tự” hoặc dựa vào nhãn cũ không được xác nhận.

Nếu phải tắt máy, đó là một thay đổi có kế hoạch; cần biết mảng và boot sẽ được nhận lại thế nào, có phương án truy cập cứu hộ. Không giả định mọi phần cứng cho tháo nóng.

### 8.5. Bước 5 — Thêm đích mới vào mảng đã tồn tại

Xác minh lại `/dev/sdd1` sau mọi cắm/rút hoặc reboot. Khi đúng đích được bàn giao:

```bash
sudo mdadm --manage /dev/md0 --add /dev/sdd1
```

Đọc thông báo và kiểm tra ngay:

```bash
sudo mdadm --detail /dev/md0
cat /proc/mdstat
```

Trong tình huống có một vị trí thiếu và đích phù hợp, mảng có thể bắt đầu recovery lên thiết bị mới. Nếu chỉ thấy spare và không có recovery, cần điều tra trạng thái thay vì kết luận đã xong.

Lệnh add ghi và đưa thiết bị vào sự quản lý của mảng. Nội dung cũ trên đích không còn là dữ liệu có thể được giữ nguyên theo ý người dùng.

Không dùng `--create` để thay `--add`. Create là công việc tạo cấu trúc mảng mới, không phải cách tái gắn vào mảng dữ liệu đang cần phục hồi.

### 8.6. Bước 6 — Theo dõi tới trạng thái cuối

Giữ nguồn còn lại và đích mới trong cấu hình. Không tháo một trong hai khi đích còn rebuilding.

Quan sát định kỳ:

```bash
watch -n 5 cat /proc/mdstat
```

Nhấn `Ctrl+C` kết thúc chương trình watch khi cần; điều đó chỉ dừng cửa sổ quan sát, không phải lệnh hủy recovery của kernel.

Trong một cửa sổ khác hoặc theo các mốc:

```bash
sudo mdadm --detail /dev/md0
sudo journalctl -k --since "10 minutes ago" --no-pager
```

Không mở hàng chục vòng theo dõi trùng nhau, không liên tục chạy bài đọc đầy đĩa để “kiểm chứng” trong lúc rebuild.

### 8.7. Bước 7 — Xác minh đủ dự phòng

Với RAID1 hai thành viên của mô hình, cần các dấu hiệu phù hợp:

- Hai thành viên dự kiến là active sync.
- Không còn vị trí thiếu trong cấu hình.
- Không còn recovery đang dở.
- Không phát sinh lỗi trên đích hoặc nguồn còn lại.
- Trạng thái mảng không còn degraded.
- Ứng dụng/lớp trên hoạt động đúng theo phép kiểm tra được phép.

Một thanh tiến độ biến mất không tự chứng minh mọi điều kiện trên. Công việc có thể dừng vì lỗi, bị trì hoãn hoặc bị điều khiển theo trạng thái khác.

Một thành viên mới nằm trong danh sách chưa có nghĩa nó đã hoàn tất đồng bộ.

### 8.8. Bước 8 — Bàn giao sau khi hoàn tất

Ghi lại:

- UUID mảng và các thành viên hiện tại.
- Serial/WWN cùng khe của đích thay.
- Thời điểm bắt đầu và kết thúc recovery.
- Lỗi phát sinh, nếu có, cùng cách xử lý.
- Tình trạng dữ liệu/dịch vụ đã kiểm tra.
- Trạng thái spare theo thiết kế sau khi đích được dùng.
- Việc nào chưa làm, như kiểm thử boot hoặc xử lý ổ cũ.

Không xóa metadata hoặc thanh lý ổ cũ trước khi kết thúc quy trình bảo toàn và điều tra cần thiết. Việc giữ một ổ lỗi cũng không tự tạo backup đọc được; phải ghi đúng trạng thái.

## 9. Đọc proc mdstat trong lúc rebuild

### 9.1. Số thành viên và ký hiệu U

Ví dụ rút gọn cho RAID1 trước khi thay:

```text
md0 : active raid1 sdc1[1] sdb1[0](F)
      ... [2/1] [_U]
```

Trong bối cảnh ví dụ:

- `[2/1]` cho biết hai thành viên cấu hình, một thành viên hoạt động theo trạng thái được báo.
- `U` thể hiện vị trí có thành viên hoạt động.
- `_` thể hiện vị trí chưa có thành viên hoạt động tương ứng.
- `(F)` là dấu thành viên lỗi trong cách trình bày này.

Vị trí ký tự gắn với bố trí logic của mảng, không phải nhãn vật lý trên vỏ máy. Không suy ký tự đầu tiên là “ổ ở khe số 1”.

Số trong `sdd1[2]` sau khi thay có thể là số nội bộ của thiết bị được thêm, không buộc bằng role của đĩa cũ và không có nghĩa mảng đã tăng thành ba bản sao.

### 9.2. Dòng recovery

Trong lúc nhận dữ liệu, có thể thấy tên hoạt động và một thanh tiến độ:

```text
md0 : active raid1 sdd1[2] sdc1[1]
      ... [2/1] [_U]
      ... recovery = ...% (...) finish=... speed=...
```

Đầu ra được giản lược để tránh làm các con số giả định trông như số đo thật. Người học phải đọc kết quả hiện tại trên máy.

Các mục cần ghi:

- Hoạt động đang là recovery hay một việc khác.
- Khối lượng đã xử lý và tổng theo đơn vị công cụ.
- Phần trăm.
- Tốc độ hiện tại/trung bình được báo.
- Thời gian hoàn tất ước tính.
- Các cờ hoặc trạng thái trì hoãn.
- Số thành viên hoạt động và dấu vị trí thiếu.

Trong recovery, ký hiệu dự phòng có thể chưa về đủ U cho tới khi thành viên mới hoàn tất. Thấy nó chưa là U trong lúc đang dựng không tự chứng minh add đã thất bại.

### 9.3. Mốc cuối của ví dụ

Sau hoàn tất và xác minh, mô hình RAID1 có thể hiện:

```text
md0 : active raid1 sdd1[2] sdc1[1]
      ... [2/2] [UU]
```

Dùng cùng `mdadm --detail` để đối chiếu hai thiết bị đúng là active sync và không còn degraded. Không coi riêng một dòng proc là kiểm tra hoàn chỉnh cho dữ liệu ứng dụng.

Nếu proc không có thanh recovery nhưng vẫn `[2/1]` hoặc có dấu `_`, chưa được kết luận khôi phục đủ dự phòng.

## 10. Phân biệt các hoạt động nền

### 10.1. Tên gọi gần nhau nhưng mục tiêu khác nhau

| Hoạt động | Ý nghĩa cần phân biệt |
|---|---|
| `recovery` hoặc `recover` tùy giao diện | Dựng dữ liệu cho thành viên thay/thành viên thiếu |
| `resync` | Đồng bộ hoặc tính lại tính dự phòng, chẳng hạn sau tạo mảng hoặc một lần dừng không sạch |
| `check` | Kiểm tra nhất quán theo cơ chế mảng |
| `repair` | Hoạt động sửa sự khác biệt theo quy tắc RAID |
| `reshape` | Thay hình dạng/cấu hình như số thiết bị, layout hoặc level |
| `idle` | Không có hoạt động đồng bộ tương ứng đang chạy ở thời điểm đọc |

Tài liệu kernel mô tả `sync_action` và các trạng thái hoạt động. Nó vừa là giao diện quan sát vừa có thể điều khiển, nên bài chỉ dùng đọc. [Tài liệu MD trong sysfs](https://docs.kernel.org/admin-guide/md.html)

Không tạo một check hoặc repair trong lúc thay lỗi chỉ để “tăng độ chắc chắn”. Thêm công việc có thể tăng tải và làm thay đổi thời gian cửa sổ rủi ro.

### 10.2. Reshape cần kế hoạch riêng

Thay một thành viên với đích đủ kích thước không có cùng mục tiêu với tăng số đĩa, đổi level hoặc mở rộng dung lượng mảng.

Nếu mảng đang reshape, cấu trúc và cách phục hồi gián đoạn có thể khác nhiều. Không áp dụng một chuỗi fail/remove/add đơn giản mà bỏ qua trạng thái đó.

Không dùng `--grow` chỉ vì thiết bị thay lớn hơn. Hoàn tất khôi phục dự phòng và đánh giá dung lượng là hai bước khác nhau.

### 10.3. Check không phải chứng minh tính đúng của ứng dụng

RAID có thể kiểm tra quan hệ mirror/parity, nhưng nó không biết tài liệu nào là phiên bản đúng hoặc một bản ghi cơ sở dữ liệu có hợp lệ về nghiệp vụ hay không.

Một kết quả mismatch cần được đánh giá cùng level, workload và công cụ. Không tự ra lệnh repair mà chưa hiểu nguồn khác biệt; sửa parity hoặc chọn một phía không phải công cụ tìm “bản đúng” theo ngữ nghĩa ứng dụng.

Backup, checksum ở lớp phù hợp và kiểm tra ứng dụng vẫn có vai trò riêng.

## 11. Quan sát sysfs theo đúng mảng

### 11.1. Xác định tên kernel

Trong ví dụ, `/dev/md0` tương ứng tên kernel `md0`. Nếu dùng một tên có alias, hãy đọc quan hệ thực tế trước khi chọn thư mục sysfs.

Các đường minh họa chỉ dành cho đúng mảng md0 đã xác minh:

```bash
cat /sys/block/md0/md/degraded
cat /sys/block/md0/md/sync_action
cat /sys/block/md0/md/sync_completed
```

Không ghi vào các tệp này trong bài thực hành quan sát.

### 11.2. Degraded và action phải được đọc cùng nhau

`degraded` cho dữ kiện về mức thiếu thành viên theo mảng. `sync_action` cho biết công việc đồng bộ hiện tại.

Một `sync_action` bằng idle không tự có nghĩa degraded bằng 0. Nó có thể chỉ nói không có công việc đang tiến hành. Nếu mảng vẫn thiếu thành viên, cần tìm vì sao không recovery.

`sync_completed` có thể là một phân số tiến độ hoặc trạng thái không áp dụng ở thời điểm không có công việc. Không biến chuỗi không phải số thành `0%` hoặc `100%` bằng suy đoán.

### 11.3. Đơn vị và số đo không đồng nhất mọi nơi

Một giao diện có thể báo số sector, một giao diện có thể báo khối hoặc tốc độ dạng K/sec. Khi tự tính ETA, dùng đơn vị theo tài liệu và cùng một hệ quy đổi.

Không lấy trực tiếp một tử số trong sysfs chia cho tốc độ đã làm tròn ở giao diện khác rồi khẳng định giờ hoàn tất chính xác.

Nếu cần tự động hóa, lưu tên mảng, UUID, trạng thái và thời điểm cùng dữ liệu. Tên thiết bị ngắn không đủ để tránh lẫn các lần assemble khác nhau.

## 12. Ước lượng thời gian và theo dõi tải

### 12.1. Công thức lập kế hoạch

Khi biết khối lượng công việc còn lại và tốc độ hiệu dụng:

```text
Thời gian ước tính
≈ khối lượng còn lại / tốc độ hiệu dụng
```

Ví dụ độc lập, chuẩn hóa đơn vị:

```text
Khối lượng recovery cần xử lý: 200 GiB
Đã xử lý: 50 GiB
Còn lại: 150 GiB

Tốc độ giả định ổn định: 80 MiB/giây

150 GiB = 153.600 MiB
153.600 / 80 = 1.920 giây = 32 phút
```

Đây không phải dữ liệu từ một máy thật và không tính mọi chi phí khác. Nó giúp hiểu quan hệ giữa lượng còn lại và tốc độ.

### 12.2. ETA thay đổi là điều có thể xảy ra

Tốc độ có thể đổi do:

- Workload ứng dụng.
- Tốc độ ổ và độ trễ thiết bị.
- Lỗi đọc hoặc retry.
- Giới hạn và ưu tiên I/O.
- Hạ tầng chung đang bận.
- Hoạt động trên các mảng khác dùng cùng nguồn.
- Thay đổi mức cấp phát hoặc cách tối ưu bằng bitmap theo trường hợp.

Không lấy một ETA ở đầu quá trình làm cam kết thời gian. Ghi xu hướng qua nhiều mốc cùng dấu hiệu lỗi.

### 12.3. Dữ liệu đang dùng trong filesystem không luôn bằng lượng rebuild

Một filesystem chỉ dùng vài GiB không có nghĩa MD chỉ cần đọc chừng đó. MD làm việc ở lớp thiết bị và cơ chế đồng bộ của nó, không dùng trực tiếp danh sách tệp theo cách người dùng nhìn.

Một số cơ chế như bitmap có thể giảm phần cần xử lý trong những tình huống phù hợp, nhưng không được suy từ `df` để ước lượng số byte chắc chắn phải dựng.

Thay một ổ mới và re-add một thành viên cũ còn thông tin hợp lệ có thể có quá trình khác nhau. Ghi rõ bối cảnh khi so thời gian giữa hai lần.

### 12.4. Không tăng tốc mù

Giảm thời gian degraded là một mục tiêu, nhưng ép tốc độ quá cao có thể làm ứng dụng chậm hoặc tăng áp lực lên thiết bị đang có vấn đề.

Các giới hạn tốc độ MD và thông số tương ứng có phạm vi toàn hệ thống hoặc từng mảng theo cấu hình. Không chép một lệnh ghi giá trị rất lớn vào sysctl/sysfs từ máy khác.

Trước khi thay đổi ưu tiên:

1. Xác nhận recovery thực sự đang chạy bình thường.
2. Kiểm tra lỗi đọc và sức khỏe nguồn.
3. Xem tải/độ trễ ứng dụng.
4. Xác định mức ảnh hưởng được chấp nhận.
5. Thay theo kế hoạch có theo dõi và giá trị khôi phục.

Bài không cần điều chỉnh tốc độ để hoàn thành.

## 13. Khi recovery chậm, dừng hoặc không bắt đầu

### 13.1. Thiết bị thêm chỉ ở spare

Kiểm tra:

- Mảng có thật sự có vị trí thiếu không?
- Thiết bị thêm vào đúng mảng/UUID không?
- Kích thước và khả năng sử dụng có phù hợp không?
- Có hoạt động khác hoặc điều kiện trì hoãn không?
- Metadata/container yêu cầu cơ chế khác không?
- Có cảnh báo từ mdadm hoặc kernel không?

Nếu mảng đã đủ thành viên, một thiết bị mới ở spare có thể là trạng thái đúng. Nếu mục tiêu là tăng dung lượng, chỉ add spare chưa thực hiện grow.

Không fail một thành viên khỏe để buộc spare chạy khi không có kế hoạch thay lỗi phù hợp.

### 13.2. Tiến độ không đổi ở một lần lấy mẫu

Một mẫu chậm chưa chứng minh treo. Xem nhiều mốc, tốc độ, action, trạng thái delayed/pending nếu có, tải và log.

Đọc kernel log:

```bash
sudo journalctl -k --since "15 minutes ago" --no-pager
```

Nếu có lỗi đọc/reset tăng, ưu tiên đánh giá sự cố. Nếu chỉ bị cạnh tranh I/O, xem phương án giảm tải theo quyền thay vì khởi động lại mảng.

### 13.3. Đích mới lại bị lỗi

Đối chiếu đúng thiết bị và thời điểm. Đích có thể không phù hợp, có lỗi ổ, cáp, nguồn hoặc đường truy cập. Không lập tức kết luận bộ dữ liệu nguồn hỏng chỉ từ việc đích bị đánh dấu lỗi.

Giữ nguồn còn hợp lệ, tránh thử thêm nhiều thao tác làm giảm dự phòng. Xác minh phần cứng và lập phương án thay tiếp với người quản trị.

Không xóa metadata của nguồn còn lại để “đồng bộ từ đầu”.

### 13.4. Có lỗi mới trên nguồn còn lại

Đây là dấu hiệu quan trọng vì recovery phụ thuộc nguồn đó. Cần đánh giá mức đọc được, backup và phạm vi lỗi trước khi tăng tải hoặc lặp recovery.

Không tháo nguồn vì thấy tên nó xuất hiện trong log lỗi rồi để mảng chỉ còn đích chưa hoàn tất. Cũng không force thiết bị chưa đồng bộ thành bản sao đầy đủ.

Nếu vượt khả năng dự phòng hoặc không biết bản nào hợp lệ, chuyển sang quy trình phục hồi dữ liệu thay vì tiếp tục chuỗi thay thông thường.

### 13.5. Mất kết nối quản trị hoặc reboot ngoài dự kiến

Mất SSH không tự dừng hoạt động kernel. Sau đăng nhập lại, quan sát hiện trạng trước:

```bash
cat /proc/mdstat
sudo mdadm --detail /dev/md0
```

Không chạy lại create/fail/remove/add từ đầu theo trí nhớ. Một thiết bị có thể đã được thêm, đã recovery một phần hoặc đã trở thành active.

Nếu sau reboot mảng không được assemble hoặc báo trạng thái không an toàn, không dùng `--assemble --force` như phản xạ. Cần xác định metadata, thành viên, lịch sử và mức nhất quán trước.

## 14. Kiểm tra hoàn tất vượt khỏi thanh tiến độ

### 14.1. mdadm wait là công cụ chờ, không phải kiểm toán dữ liệu

`mdadm --wait` có thể chờ hoạt động resync/recovery/reshape của thiết bị được chỉ định. Mã thoát còn liên quan việc nó có thật sự phải chờ theo ngữ nghĩa công cụ. [Tùy chọn wait của mdadm](https://man7.org/linux/man-pages/man8/mdadm.8.html)

Nếu dùng trong vận hành hoặc tự động hóa, vẫn cần đọc trạng thái cuối và xử lý mã thoát đúng. Không coi riêng việc một lệnh chờ trở về là mọi điều kiện dự phòng đã đạt.

Bài thực hành có thể dùng quan sát định kỳ thay vì mở một lệnh chờ dài.

### 14.2. Ba lớp xác minh

| Lớp | Điều cần kiểm tra |
|---|---|
| MD RAID | Thành viên dự kiến active sync, đủ số/role, không degraded, không còn recovery lỗi |
| Hạ tầng | Không có lỗi mới, đúng ổ/khe, nguồn/cáp/đường truy cập ổn định |
| Ứng dụng | Đúng mount/LV, dữ liệu mẫu và công việc vận hành được kiểm tra theo quyền |

Rebuild thành công khôi phục quan hệ dự phòng theo mảng. Nó không chứng minh mọi tệp đã đúng từ trước hoặc mọi giao dịch ứng dụng đều hoàn tất sau lần lỗi.

### 14.3. Không chạy fsck trên từng thành viên

Filesystem thường nằm trên thiết bị MD hoặc lớp LVM bên trên. Một thành viên riêng có bố cục và metadata mảng, không phải đích mặc định cho công cụ sửa filesystem.

Nếu có bằng chứng lỗi filesystem, chọn đúng thiết bị lớp trên và điều kiện offline/online của công cụ. Không chạy sửa trên filesystem đang dùng chỉ để kết thúc checklist rebuild.

### 14.4. Khả năng boot là mục riêng

Nếu thay một ổ có EFI, bootloader, `/boot` hoặc thành phần khởi động khác, recovery của mảng dữ liệu không tự hoàn tất mọi vai trò đó.

Cần kế hoạch khởi động theo môi trường và kiểm tra có đường cứu hộ. Không khẳng định máy boot được khi thiếu ổ cũ chỉ từ `[UU]` của một mảng.

Ví dụ trong bài cố ý dùng mảng dữ liệu riêng để tách mục tiêu này. Khi áp dụng thực tế, phải đưa phần boot vào phạm vi nếu nó có liên quan.

## 15. Giám sát và hồ sơ sau thay thành viên

### 15.1. Theo dõi sự kiện, không chỉ dùng một cửa sổ watch

Watch hữu ích khi người quản trị đang nhìn terminal. Nó không thay thế cảnh báo khi không có ai theo dõi.

Các sự kiện cần được quản lý theo hệ thống:

- Mảng chuyển degraded.
- Thành viên bị đánh dấu lỗi hoặc biến mất.
- Recovery bắt đầu.
- Recovery không tiến triển theo thời gian cần đánh giá.
- Đích thay bị lỗi.
- Nguồn còn lại phát sinh lỗi.
- Recovery kết thúc và spare được đưa thành active.
- Cơ chế giám sát hoặc đường gửi cảnh báo thất bại.

Cấu hình monitoring của mdadm có thể tham chiếu các ARRAY và cơ chế thông báo theo môi trường. Tệp cấu hình có vai trò riêng trong quản lý/assemble/monitor, không chỉ là bản ghi mô tả. [Tài liệu mdadm.conf](https://man7.org/linux/man-pages/man5/mdadm.conf.5.html)

Trên Ubuntu, cách đóng gói và unit cần được kiểm tra theo phiên bản máy. Không mặc định một tên service quen thuộc ở bản phân phối khác sẽ tồn tại và hoạt động giống hệt.

### 15.2. Không ghi đè cấu hình bằng đầu ra scan

Có thể xem mô tả các mảng:

```bash
sudo mdadm --detail --scan
```

Đây là dữ liệu để đối chiếu cấu hình, không phải lý do tự chép đè mọi dòng trong file quản lý. Không append lặp đầu ra sau mỗi lần thay một ổ mà không kiểm tra các mục hiện có.

Thay thành viên trong cùng mảng thường giữ UUID mảng. Các thay đổi cấu hình cần căn cứ trạng thái thật, cơ chế assemble và yêu cầu boot của máy, không sửa UUID chỉ để tên mới trông giống tên cũ.

Đầu ra cấu hình cũng không sao lưu nội dung dữ liệu trên mảng.

### 15.3. Đừng quên mức spare sau khi recovery

Nếu hot spare đã được dùng thay thành viên lỗi, mảng có thể đã đủ active nhưng không còn spare theo thiết kế ban đầu.

Đó là hai mốc khác nhau:

1. Khôi phục số thành viên hoạt động và dự phòng dữ liệu.
2. Bổ sung lại khả năng dự phòng thiết bị chờ nếu chính sách yêu cầu.

Không thêm bất kỳ ổ rảnh nào làm spare mà chưa kiểm tra quyền sử dụng, kích thước và phạm vi mảng. Một spare dùng chung hoặc container có quy tắc riêng.

### 15.4. Hồ sơ tối thiểu

```text
Mã công việc / người phụ trách:
Host và môi trường:
Mảng / UUID / RAID level:

Trước thay:
- Thành viên lỗi và danh tính vật lý
- Thành viên còn hợp lệ
- Trạng thái degraded / hoạt động nền
- Tình trạng backup và dữ liệu quan trọng

Thực hiện:
- Thiết bị mới và kết quả kiểm tra
- Các bước fail/remove/add thực sự đã chạy
- Thời điểm recovery bắt đầu
- Các mốc tiến độ, tốc độ, lỗi

Sau thay:
- Thành viên active sync
- Trạng thái degraded và hoạt động nền
- Log/hạ tầng
- Kiểm tra lớp trên
- Spare còn lại
- Boot hoặc phần việc khác chưa xác minh
- Xử lý ổ cũ và cập nhật kiểm kê
```

Ghi bước nào không cần chạy vì trạng thái đã có sẵn. Ví dụ một thành viên đã faulty không bắt buộc phải được fail lại để hồ sơ có đủ dòng lệnh.

## 16. Thực hành có kiểm soát

### 16.1. Bài A — Chỉ quan sát

**Điều kiện:** Có quyền xem thông tin mảng MD trên máy phù hợp. Không tạo lỗi, không thay thành viên và không viết vào sysfs.

Thực hiện:

1. Xác định đúng máy và mảng.
2. Đọc proc mdstat và báo cáo detail.
3. Lập bảng thành viên, trạng thái và định danh thiết bị vật lý nếu được cung cấp.
4. Phân biệt mảng với partition thành viên và lớp filesystem/LVM bên trên.
5. Nếu đang có hoạt động nền, ghi đúng action.
6. Đọc degraded và tiến độ từ sysfs của đúng mảng nếu môi trường cho phép.
7. Xem log theo khoảng thời gian đã chọn.
8. Nêu điều có thể kết luận và giới hạn quan sát.

**Tiêu chí đạt:**

- Không gọi active hoặc clean là “đã đủ dự phòng” khi còn degraded.
- Không lấy Number/role làm số khe vật lý.
- Không dùng lệnh ghi để “làm rõ” một trạng thái chưa hiểu.
- Không coi một lần lấy mẫu là xu hướng.
- Không thay đổi thành viên khỏe để tạo dữ liệu cho bài.

Nếu máy không có mảng MD hoặc không có quyền, dùng Bài B. Không tạo mảng mới trên thiết bị cá nhân chỉ để hoàn thành bài đọc.

### 16.2. Bài B — Phân tích các mốc giả định

Một RAID1 hai thành viên có dữ kiện:

| Mốc | Thành viên hoạt động | Đích thay | Action | Degraded |
|---|---|---|---|---:|
| A | Một nguồn hợp lệ | Chưa thêm | idle | 1 |
| B | Nguồn hợp lệ | spare rebuilding | recover | 1 |
| C | Hai thành viên active sync | Đã tham gia đầy đủ | idle | 0 |

Yêu cầu:

1. Giải thích vì sao idle ở A chưa là trạng thái đã sửa xong.
2. Giải thích vì sao B vẫn chưa được phép ngắt nguồn còn lại.
3. Nêu các kiểm tra còn cần ở C trước khi bàn giao.
4. Xác định mốc nào phù hợp với `[2/1]` và mốc nào với `[2/2]` trong mô hình đơn giản.
5. Nêu việc nào thuộc kiểm tra dữ liệu ứng dụng ngoài MD.

**Tự đối chiếu:**

- A không có công việc đang chạy nhưng vẫn thiếu một thành viên.
- B đang dựng bản sao, chưa chứng minh đích có toàn bộ dữ liệu.
- C phù hợp với số thành viên đủ theo cấu hình, nhưng vẫn cần log, thiết bị đúng, dữ liệu/dịch vụ và phần boot nếu có.
- Trạng thái mảng không thay thế phép kiểm tra ứng dụng.

### 16.3. Bài C — Tính ETA và đánh giá ý nghĩa

Dữ kiện:

```text
Khối lượng công việc cần xử lý: 200 GiB
Đã xử lý: 50 GiB
Tốc độ mốc đầu: 80 MiB/giây
Tốc độ mốc sau khi workload tăng: 40 MiB/giây
```

Yêu cầu tính thời gian còn nếu lượng còn vẫn là `150 GiB` ở hai kịch bản tốc độ.

Kết quả:

```text
80 MiB/giây:
153.600 / 80 = 1.920 giây = 32 phút

40 MiB/giây:
153.600 / 40 = 3.840 giây = 64 phút
```

Sự thay đổi ETA không tự chứng minh phần cứng lỗi. Cần nhìn thêm tiến độ thật, action, tải và log. Ngược lại, không bỏ qua lỗi I/O chỉ vì tốc độ còn trên một ngưỡng tùy ý.

### 16.4. Bài D — Thay thành viên trên lab được chuẩn bị sẵn

Chỉ thực hiện khi người phụ trách đã bàn giao:

- Một VM hoặc máy lab riêng có mảng MD native RAID1 dữ liệu.
- Một thành viên đã faulty theo tình huống, không cần tự gây lỗi.
- Một thành viên còn lại ổn định.
- Một thiết bị thay đã chuẩn bị và được phép ghi.
- Dữ liệu mẫu có backup kiểm tra được.
- Không có boot, mảng khác hoặc công việc thật phụ thuộc các ổ lab.
- Phương án dừng nếu có lỗi và người chịu trách nhiệm.

Làm theo các mốc quy trình trong bài, thay tên thiết bị bằng thông tin đã xác minh. Ghi trạng thái sau từng thay đổi.

**Không cần thực hiện:**

- Tạo RAID mới.
- Chạy bài stress đọc/ghi.
- Rút thiết bị trong lúc recovery.
- Tạo check/repair song song.
- Cố tình gây lỗi thứ hai.
- Thay giới hạn tốc độ.
- Xóa superblock của nguồn hoặc đích theo thử sai.

**Điều kiện hoàn thành:** Đúng đích trở thành active sync, mảng khôi phục số thành viên dự kiến, không còn degraded/recovery chưa xong, không có lỗi mới chưa xử lý và dữ liệu mẫu được kiểm tra.

Nếu lab khác phạm vi, chỉ thực hiện phần quan sát và báo giới hạn. Không tự thích nghi bằng force hoặc tạo lại cấu trúc.

## 17. Tình huống tự phân tích

Mỗi tình huống độc lập. Trả lời trước khi xem phần tự đối chiếu.

### Tình huống 1 — Mảng vẫn mount được

RAID1 hai thành viên có một đĩa faulty. Ứng dụng vẫn đọc/ghi bình thường. Người dùng cho rằng chưa cần thay vì “RAID đang hoạt động”.

**Cần trả lời:** Hoạt động ứng dụng cho biết gì và chưa cho biết gì? Rủi ro hiện tại nằm ở đâu?

### Tình huống 2 — Nhầm role với khe

Báo cáo có một thành viên ở role 1. Người quản trị định rút ổ ở khe dán nhãn 1 trên vỏ máy mà chưa xem serial.

**Cần trả lời:** Vì sao suy luận không đủ? Cần đối chiếu những thông tin nào?

### Tình huống 3 — Add thành công, đích còn rebuilding

Lệnh add báo thành công. Đích mới hiện spare rebuilding. Người quản trị định tháo nguồn còn lại để mang đi kiểm tra.

**Cần trả lời:** Vì sao chưa được phép? Trạng thái nào cần đạt cùng những bằng chứng nào?

### Tình huống 4 — Thanh tiến độ biến mất

Sau một giờ, không còn thanh recovery trong proc nhưng mảng vẫn `[2/1]`. Người dùng báo rebuild xong.

**Cần trả lời:** Kết luận thiếu gì? Nên đọc thêm dữ kiện nào?

### Tình huống 5 — Spare không tự chạy

Một thiết bị được thêm làm spare. Mảng hiện đủ active theo cấu hình và không degraded. Người dùng định fail một ổ khỏe để “kích hoạt rebuild”.

**Cần trả lời:** Vì sao spare có thể là trạng thái đúng? Cần phân biệt thay lỗi với mục tiêu nào?

### Tình huống 6 — Nhiều lỗi trên RAID10

Một RAID10 có hai ổ lỗi. Người dùng khẳng định vẫn an toàn vì “RAID10 chịu được hai ổ”.

**Cần trả lời:** Dữ kiện nào còn thiếu để đánh giá khả năng phục hồi? Có nên chạy chuỗi thay thường ngay không?

### Tình huống 7 — Đích cùng nhãn dung lượng nhưng nhỏ hơn

Ổ thay được bán cùng mức dung lượng với ổ cũ, nhưng partition thực tế có ít byte hơn vùng mảng yêu cầu. Lệnh add bị từ chối.

**Cần trả lời:** Có nên dùng force để qua lỗi không? Phải kiểm tra gì?

### Tình huống 8 — Dữ liệu ứng dụng ít nhưng recovery lâu

Filesystem trên mảng mới dùng 5 GiB nhưng quá trình recovery xử lý nhiều hơn đáng kể. Người dùng cho rằng hệ thống đang sao chép dữ liệu rác.

**Cần trả lời:** Vì sao df không quyết định lượng rebuild ở lớp MD? Cần đọc tiến độ theo mô hình nào?

### Tình huống 9 — Lỗi đọc ở nguồn còn lại

Mảng đang dựng đích mới, nguồn còn lại liên tục có I/O error. Người dùng muốn đánh dấu nguồn faulty để loại log lỗi.

**Cần trả lời:** Vì sao đây là thay đổi có thể làm mất nguồn phục hồi? Ưu tiên tiếp theo là gì?

### Tình huống 10 — Pvmove được chọn cho partition MD

PV LVM nằm trên `/dev/md0`. Một partition thành viên MD lỗi, người dùng định pvmove từ partition đó.

**Cần trả lời:** Đã chọn sai lớp ra sao? Cần xử lý theo cơ chế nào?

### Tình huống 11 — Đĩa thay lớn hơn

Một thành viên mới lớn hơn thành viên cũ. Sau recovery, dung lượng filesystem vẫn như trước. Người dùng muốn chạy grow ngay trong cùng chuỗi thay.

**Cần trả lời:** Vì sao trạng thái này có thể đúng? Cần tách những kế hoạch nào?

### Tình huống 12 — Mảng không khởi động sau reboot

Sau một lần tắt đột ngột, RAID5 vừa dirty vừa degraded và từ chối chạy bình thường. Người dùng định assemble force để “bắt đầu rebuild”.

**Cần trả lời:** Vì sao đây không còn là ca add đích vào mảng đang hoạt động của bài? Cần tránh gì?

## 18. Tự đối chiếu các tình huống

### Tình huống 1

Ứng dụng đang truy cập được dữ liệu qua mảng. Điều đó chưa nói có đủ bản sao/parity hoặc còn chịu được lỗi tiếp theo.

Cần đánh giá và khôi phục dự phòng theo kế hoạch, bảo toàn dữ liệu và theo dõi nguồn còn lại. Không giữ degraded lâu chỉ vì chưa có lỗi ứng dụng.

### Tình huống 2

Role logic không tự trùng nhãn khe phần cứng. Rút nhầm nguồn còn lại có thể biến một sự cố có thể xử lý thành mất truy cập.

Đối chiếu partition, ổ cha, serial/WWN, bản đồ nền tảng và cơ chế định vị khe. Nếu không chắc, dừng thao tác phần cứng.

### Tình huống 3

Đích đang nhận dữ liệu, chưa phải bản thay đầy đủ. Nguồn còn lại vẫn cần để dựng các vùng chưa hoàn tất.

Cần đích active sync, số thành viên và trạng thái degraded đúng kết quả mong muốn, không còn công việc/lỗi chưa xử lý và có kiểm tra lớp trên. Không dựa riêng câu add thành công.

### Tình huống 4

Thanh tiến độ biến mất có thể do công việc không còn chạy theo nhiều lý do. Mảng vẫn thiếu một thành viên nên chưa khôi phục đủ dự phòng.

Xem detail, degraded, sync_action, trạng thái đích và log. Không tiếp tục tháo thiết bị hoặc xóa metadata dựa trên kết luận cũ.

### Tình huống 5

Một mảng đủ active có thể giữ thiết bị mới ở spare đúng thiết kế. Không cần recovery để thay một vị trí không thiếu.

Nếu mục tiêu là mở rộng, đó là grow/reshape có kế hoạch riêng; nếu mục tiêu là spare, trạng thái chờ có thể đã đạt. Không fail một nguồn khỏe để ép xảy ra một hoạt động không cần thiết.

### Tình huống 6

Cần layout và biết hai lỗi có làm mất mọi bản sao của vùng nào không, cùng trạng thái/khả năng đọc của phần còn lại.

Không khẳng định an toàn từ con số hai lỗi. Đánh giá cấu trúc và dữ liệu trước khi tiếp tục thao tác ghi, đặc biệt nếu mảng không còn hoạt động bình thường.

### Tình huống 7

Không force qua yêu cầu dung lượng. Cần so kích thước component thực, vùng partition, metadata và định dạng sector/hỗ trợ của cấu hình.

Chọn hoặc chuẩn bị đích phù hợp trong quyền được cấp. Không cắt dữ liệu hay giảm geometry của mảng để làm một ổ nhỏ vừa vào trong lúc đang xử lý lỗi.

### Tình huống 8

MD làm việc ở lớp thiết bị và ngữ nghĩa đồng bộ của RAID, không chỉ duyệt những tệp mà filesystem hiện đánh dấu dùng.

Theo dõi lượng xử lý do MD báo, action, tốc độ và log; không kết luận lãng phí/hỏng chỉ từ việc số đó lớn hơn Used của df.

### Tình huống 9

Nguồn đang có thể là bản hợp lệ cuối cho những vùng chưa dựng. Đánh dấu nó lỗi không sửa các block đọc không được và có thể làm mất khả năng tiếp tục.

Giữ dữ kiện, đánh giá backup và mức đọc được, giảm tải không cần thiết theo quyền và chuyển nhánh sự cố. Không force đích chưa hoàn tất thành bản sao đầy đủ.

### Tình huống 10

Partition đang là thành viên của lớp MD, trong khi PV là thiết bị logic `/dev/md0` bên trên. Không dùng pvmove trên đối tượng không phải PV để thay thành viên RAID.

Xác định đúng mảng và thay qua mdadm theo trạng thái phù hợp. Nếu là LVM RAID thật thì dùng quy trình LVM, không trộn hai mô hình.

### Tình huống 11

Thay thành viên thường khôi phục dự phòng theo kích thước mảng hiện có, không tự mở rộng mọi lớp.

Tách kế hoạch thay/recovery khỏi grow/reshape, rồi khỏi tăng PV/LV/filesystem nếu có. Chỉ làm bước mở rộng khi cấu trúc đã khỏe và điều kiện mới được đánh giá.

### Tình huống 12

Trạng thái dirty cùng degraded của RAID5/6 có rủi ro nhất quán đặc biệt; nguồn parity/dữ liệu cần được đánh giá. Kernel có các kiểm tra để tránh khởi động một cấu trúc có thể không tái tạo đáng tin. [Tài liệu kernel về dirty/degraded MD](https://docs.kernel.org/admin-guide/md.html)

Đây là nhánh phục hồi, không áp dụng nguyên bài thay thành viên trong mảng đã chạy khỏe. Không assemble force, assume-clean hoặc tạo lại mảng theo thử sai.

## 19. Tiêu chí bàn giao một lần thay thành viên RAID

| Mục | Bằng chứng cần có |
|---|---|
| Đúng cơ chế | MD/LVM RAID/hardware RAID đã phân biệt |
| Đúng đối tượng | UUID mảng, thành viên, partition và ổ/khe đã đối chiếu |
| Nguồn phục hồi | Mức dự phòng và khả năng đọc còn phù hợp |
| Đích | Được phép ghi, đủ dung lượng, tương thích, không mang dữ liệu ngoài kế hoạch |
| Thao tác | Chỉ các bước cần theo trạng thái thật, có kiểm tra giữa bước |
| Recovery | Tiến độ được theo dõi, lỗi được xử lý, không tháo nguồn quá sớm |
| Trạng thái cuối | Đủ active sync theo cấu hình, không degraded và không còn recovery lỗi |
| Lớp trên | Filesystem/LV/ứng dụng đúng đích và được kiểm tra phù hợp |
| Duy trì | Monitoring, spare và kiểm kê được cập nhật |
| Ngoài RAID | Boot, phân vùng khác và xử lý ổ cũ được ghi rõ |

Thay một thành viên lỗi là khôi phục một quan hệ dự phòng có điều kiện. Nhận diện đúng phần cứng, giữ nguồn còn hợp lệ trong suốt recovery và xác minh trạng thái cuối ở cả mảng lẫn ứng dụng là những điểm quyết định để công việc kết thúc có thể kiểm chứng.
