# Gắn đĩa mới, mở rộng phân vùng và theo dõi giới hạn thao tác trực tuyến

Sau khi tăng một đĩa ảo từ `8 GiB` lên `16 GiB`, Ubuntu có thể vẫn báo hệ thống tệp gần `8 GiB`. Điều đó chưa chứng minh việc mở rộng thất bại: lớp đĩa có thể đã tăng, còn phân vùng hoặc hệ thống tệp vẫn giữ kích thước cũ. Tương tự, gắn thêm một đĩa vào máy không tự làm thư mục `/data` có thêm dung lượng.

Bài học này trình bày hai công việc có liên quan nhưng khác nhau: đưa một đĩa mới vào sử dụng và tăng một vùng lưu trữ đang có. Môi trường minh họa là Ubuntu; ví dụ chính dùng một phân vùng ext4 trực tiếp trên đĩa lab. Mỗi bước đều gắn với lớp đang thay đổi, bằng chứng cần kiểm tra và điều kiện phải dừng.

## Mục tiêu và phạm vi

Sau bài học, bạn cần:

- Phân biệt thêm thiết bị, tăng dung lượng thiết bị, tăng phân vùng và tăng hệ thống tệp.
- Xác định đúng đường lưu trữ của một thư mục trước khi chọn lệnh.
- Chuẩn bị đĩa mới và mount trong một môi trường lab được phép.
- Đọc kế hoạch mở rộng phân vùng, giữ nguyên Start và hiểu yêu cầu khoảng trống phù hợp.
- Xác minh dung lượng block mà kernel cung cấp trước khi tăng filesystem.
- Chọn công cụ phù hợp cho ext4 hoặc XFS, hiểu giới hạn thao tác online.
- Nhận biết các lớp LVM, mã hóa, RAID, thin provisioning và chính sách cloud cần quy trình khác.
- Theo dõi trạng thái sau thay đổi và phân biệt hoàn tác metadata với khôi phục dữ liệu.

Phần thực hành bắt buộc chỉ đọc và lập kế hoạch. Các lệnh tạo bảng, tạo filesystem, mount hoặc resize được trình bày như nhánh ghi có điều kiện cho máy lab riêng. Không chạy chúng trên mục tiêu chỉ được chọn vì tên giống ví dụ hoặc cột điểm gắn đang trống.

Bài không yêu cầu mở rộng root đang phục vụ, di chuyển đầu phân vùng, thu nhỏ storage, phát lại sự kiện toàn hệ thống hoặc cưỡng ép công cụ vượt cảnh báo. Một cấu hình không đáp ứng điều kiện online cần kế hoạch bảo trì phù hợp, không cần cố làm theo ví dụ bằng mọi giá.

## 1. Xác định chính xác điều muốn tăng

| Công việc | Cái thay đổi | Điều không tự xảy ra |
|---|---|---|
| Gắn một đĩa mới | Máy/guest được cung cấp thêm thiết bị block | Filesystem của đĩa cũ không tự lớn hơn |
| Tăng dung lượng đĩa nền | Không gian địa chỉ của cùng thiết bị tăng | Phân vùng và filesystem không bắt buộc tăng cùng |
| Mở rộng phân vùng | End/độ dài của entry tăng theo kế hoạch | Filesystem bên trong chưa chắc đã dùng phần mới |
| Mở rộng logical volume | Kích thước volume ở lớp quản lý tăng | Không đồng nghĩa bảng phân vùng nào cũng đổi |
| Mở rộng hệ thống tệp | Filesystem được cấp dùng thêm không gian nền | Không tạo thêm dung lượng ngoài thiết bị nền |
| Mount một filesystem | Nó được đưa vào cây thư mục | Không hợp nhất tự động với filesystem bên dưới thư mục |

Hai nhánh đơn giản:

```text
Đĩa mới:
  Cấp/gắn thiết bị
    -> Nhận diện
      -> Chuẩn bị bố cục và filesystem nếu được phép
        -> Mount
          -> Tích hợp cách dùng và chính sách khởi động

Đĩa hiện có được tăng:
  Tăng ở nền tảng
    -> Kernel thấy đĩa lớn hơn
      -> Tăng vùng/phân vùng phù hợp
        -> Kernel thấy vùng lớn hơn
          -> Tăng filesystem
            -> Xác minh ứng dụng
```

Nếu có LVM, LUKS hoặc RAID, sơ đồ thực tế có thêm lớp. Không bỏ qua chúng chỉ vì cuối cùng thư mục vẫn hiện là ext4.

### Thêm đĩa không tự cộng dung lượng vào thư mục

Nếu `/srv/data` nằm trên một filesystem ở đĩa A, thêm đĩa B không tự làm A lớn hơn. Có thể chọn dùng B ở điểm gắn riêng, chuyển dữ liệu theo kế hoạch hoặc đưa B vào một lớp quản lý hỗ trợ tổng hợp. Mỗi lựa chọn có cách vận hành và phục hồi riêng.

Mount B tại một thư mục đang có dữ liệu trên A làm nội dung cũ bị che trong góc nhìn đó; nó không tự chuyển dữ liệu từ A sang B. Khi bỏ mount, nội dung nền có thể lại hiện ra. Vì vậy không chọn một thư mục đang có dữ liệu ứng dụng làm điểm mount thử ngẫu nhiên.

### “Thiếu chỗ” chưa xác định lớp cần sửa

Trước khi mua/thêm/tăng đĩa, xác nhận vấn đề: dung lượng dữ liệu, inode, quota, thin pool, vùng chưa cấp của volume hay một giới hạn ứng dụng?

Một filesystem còn byte trống nhưng hết inode có thể không tạo được tệp mới. Một thin pool hết không gian vật lý có thể ảnh hưởng dù filesystem bên trong còn chỗ. Bài này tập trung tăng vùng lưu trữ, không quy mọi lỗi `No space left on device` thành thiếu dung lượng phân vùng.

## 2. Đọc đường lưu trữ của thư mục đang quan tâm

Bắt đầu từ một đường thật:

```bash
findmnt --target /srv/data
df -hT /srv/data
df -i /srv/data
```

`--target` tìm filesystem chứa đường đó. Nếu thư mục chưa được mount riêng, kết quả có thể thuộc filesystem cha. Đây là dữ kiện quan trọng, không phải bằng chứng ổ mới đã được gắn.

Xem cây block:

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
```

Nếu cần nhận diện vật thể nền:

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,TRAN
```

Các cột hỗ trợ tùy phiên bản; dùng `lsblk --help` khi cần. Quan hệ block có thể nhiều-nhiều, không phải mọi hàng là một ổ độc lập. [lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html).

### Đọc ngược từ filesystem về nền

Ví dụ một đường đơn giản:

```text
/srv/data
  -> ext4 tại /dev/vdb1
    -> phân vùng 1 trên /dev/vdb
```

Ví dụ một đường khác:

```text
/srv/data
  -> ext4 tại logical volume
    -> volume group / physical volume
      -> mapping mã hóa
        -> phân vùng
          -> đĩa
```

Không chọn `/dev/vdb1` làm đối số `resize2fs` nếu filesystem thực tế nằm ở logical volume phía trên. Mục tiêu của filesystem resizer là thiết bị chứa chính filesystem đó.

Đừng suy tên node từ một quy tắc nối chuỗi đơn giản. `/dev/vdb` thường có `vdb1`, còn NVMe dùng dạng `nvme0n1p1`. Ghi cả đĩa nền và node phân vùng từ quan sát thực tế.

### Mountpoint chính xác khác đường nằm bên trong

Để hỏi một thư mục có thực sự là điểm mount riêng hay không, dùng cách hỏi rõ:

```bash
findmnt --mountpoint /srv/data
```

Nếu không có mount riêng ở đó, `df /srv/data` vẫn có thể trả số liệu của filesystem chứa thư mục. Không dùng riêng việc `df` trả kết quả làm xác nhận đã mount ổ mới.

Các cách chọn nguồn, target và mountpoint của `findmnt` phục vụ những câu hỏi khác nhau. [findmnt(8)](https://man7.org/linux/man-pages/man8/findmnt.8.html).

## 3. Lập hồ sơ nền và điều kiện thay đổi

Trước thao tác ghi, ghi ít nhất:

```text
Máy/môi trường, thời điểm:
Mục tiêu sử dụng và thư mục:
Thiết bị nền, định danh và dung lượng byte:
Bảng phân vùng, Start/End và sector size:
Node chứa filesystem:
TYPE, LABEL, UUID/PARTUUID:
Nguồn/mountpoint/options hiện tại:
Các lớp LVM/LUKS/RAID/thin, nếu có:
Trạng thái ứng dụng và giới hạn dịch vụ:
Bản sao dữ liệu/khả năng phục hồi đã chuẩn bị:
Kế hoạch online hoặc bảo trì:
Các mốc kiểm tra và tiêu chí dừng:
```

Có thể đọc bảng hiện tại:

```bash
sudo fdisk -l /dev/vdb
sudo sfdisk --dump /dev/vdb
```

Các đường là ví dụ; dùng đúng đĩa đã nhận diện. `--dump` xuất mô tả bảng, không sao lưu mọi nội dung dữ liệu. Không đưa bản dump trở lại `sfdisk` trong bài chỉ đọc.

Đọc dung lượng thiết bị bằng byte:

```bash
sudo blockdev --getsize64 /dev/vdb
sudo blockdev --getsize64 /dev/vdb1
```

Ghi riêng đĩa và phân vùng. Hai số giúp xác định việc tăng đã tới lớp nào.

### Dữ liệu và tính nhất quán ứng dụng

Bản sao phải đáp ứng cách phục hồi cần dùng. Một dump bảng, bản sao metadata volume hoặc snapshot nền không tự thay thế tất cả dữ liệu và trạng thái ứng dụng.

Snapshot của một máy đang ghi có thể chỉ bảo đảm mức nhất quán mà nền tảng hỗ trợ; cơ sở dữ liệu hoặc ứng dụng có thể cần quy trình quiesce/backup riêng. Nêu rõ mức bảo vệ đã có và cách dùng nó để phục hồi.

Không coi từ “online” là không cần chuẩn bị. Nó mô tả khả năng một lớp thực hiện thay đổi khi còn hoạt động, không loại trừ lỗi I/O, gián đoạn hoặc rủi ro chọn sai mục tiêu.

### Không có một gói lệnh dùng cho mọi máy

Ghi kernel và công cụ:

```bash
uname -r
lsblk --version
growpart --help
```

Nếu `growpart` chưa có, đó là thiếu công cụ, chưa phải lý do thay phương pháp bằng một lệnh chỉnh bảng thủ công. Trên Ubuntu, công cụ thường có qua `cloud-guest-utils`; việc cài gói thuộc bước chuẩn bị được phép riêng.

Không cài hay nâng kernel chỉ để phép thử có vẻ “online”. Trước hết xác định giới hạn hiện tại, nhu cầu dịch vụ và thời điểm bảo trì phù hợp.

## 4. Nhánh A: gắn và nhận diện một đĩa mới

“Gắn đĩa” có thể là cấp một volume cloud, thêm một đĩa ảo cho guest hoặc kết nối phần cứng. Cách thực hiện thuộc nền tảng đó. Không có một lệnh Linux chung để biến mọi thiết bị chưa cấp thành đĩa mới.

Với phần cứng thật, khả năng hot-plug phụ thuộc thiết bị, controller, nguồn và chassis. Nếu nền tảng yêu cầu tắt máy, làm theo yêu cầu đó; không coi mọi cổng SATA/NVMe đều có thể thay khi máy đang chạy.

Với máy ảo/cloud, ghi ID volume hoặc thông tin quản lý giúp nối thiết bị mới với node trong guest. Tên do giao diện quản lý hiển thị có thể khác tên Linux cấp.

### Chụp trước/sau mà không chọn “dòng cuối”

Trước khi nền tảng cấp thiết bị, thu `lsblk`. Sau đó đọc lại:

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS
```

Nếu cột `SERIAL` không được cung cấp, dùng các dữ kiện nền tảng phù hợp khác. Không mặc định “node có chữ cái lớn nhất” là đĩa mới; thứ tự có thể thay và nhiều thiết bị có thể xuất hiện.

Đối chiếu kích thước và định danh. Nếu hai đĩa giống nhau mà chưa phân biệt được, dừng nhánh ghi. Không thử tạo filesystem trên một ứng viên để xem nó có đúng là ổ mới không.

Nhật ký kernel có thể hỗ trợ dòng thời gian:

```bash
journalctl -k -b --no-pager
```

Chọn khoảng sự kiện liên quan theo công cụ hỗ trợ. Một dòng “disk attached” cũ không thay việc xác minh node hiện tại.

Nếu chưa thấy thiết bị, kiểm tra trạng thái cấp ở nền tảng, driver/bus và nhật ký. Đừng quét lại mọi host bus hoặc ghi vào sysfs theo một lệnh chép mạng khi chưa xác định đường kết nối.

### Đĩa mới với máy không nhất thiết trống

Một volume vừa được attach có thể là bản clone, dữ liệu từ hệ thống cũ hoặc bản sao phục hồi. Đọc bảng và signature trước khi quyết định tạo mới:

```bash
sudo fdisk -l /dev/vdb
sudo blkid -p /dev/vdb
```

Nếu đã có các phân vùng, nhận diện chúng theo đúng lớp. Không coi `FSTYPE` trống hoặc không có mountpoint là bằng chứng được phép xóa.

Khi phát hiện nội dung ngoài dự kiến, dừng để xác nhận nguồn volume. Không tạo GPT mới chỉ để làm bố cục giống bài.

## 5. Chuẩn bị một đĩa lab mới: điều kiện và ví dụ ghi

Nhánh này giả sử người học được cấp riêng một đĩa ảo dữ liệu `8 GiB` trong máy Ubuntu lab, được xác minh có thể ghi đè toàn bộ và không tham gia bất kỳ lớp đang dùng nào. Đĩa không chứa root/boot hoặc dữ liệu cần giữ. Người quản lý lab đã xác nhận đúng volume qua định danh nền tảng.

Giả sử node thực tế đã được xác minh là `/dev/vdb`. Chỉ sau bước đó mới đặt:

```bash
lab_disk=/dev/vdb
lab_part=/dev/vdb1
lab_mount=/mnt/lab-disk
```

Các biến chỉ giữ tên đã chọn; chúng không xác thực mục tiêu. Không gán chúng từ việc tìm dòng đầu tiên có chữ disk, không suy node partition của NVMe bằng cách nối thẳng số `1`.

### Tạo bố cục mới chỉ khi mục tiêu cho phép xóa

Ví dụ tạo GPT trên **đĩa lab toàn phần đã được phép ghi đè**:

```bash
sudo parted --script "$lab_disk" mklabel gpt
```

Đây là ghi metadata bảng mới, có thể phá bố cục/nội dung đang có. Chỉ tiếp tục khi lệnh thành công và trạng thái phù hợp thiết kế.

Tạo một phân vùng lab từ mốc `1 MiB` tới phần cuối phù hợp của đĩa:

```bash
sudo parted --script "$lab_disk" mkpart lab-data ext4 1MiB 100%
```

`ext4` trong yêu cầu `mkpart` là thông tin phục vụ loại/mục đích phân vùng; nó không tự tạo filesystem ext4. `--script` không phải dry-run. Không thêm `--fix` để tự chấp nhận sửa bất thường. [GNU Parted](https://www.gnu.org/software/parted/manual/parted.pdf).

Đọc lại:

```bash
sudo fdisk -l "$lab_disk"
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$lab_disk"
```

Phải thấy node phân vùng đúng và dung lượng hợp lý trong kernel trước bước tạo filesystem. Nếu chưa có hoặc sai, dừng để điều tra; không đổi sang định dạng cả đĩa chỉ vì partition node chưa xuất hiện.

### Tạo filesystem trên phân vùng lab

Sau khi đã xác nhận `lab_part` là phân vùng mới dành riêng:

```bash
sudo mkfs.ext4 -L LABDISK "$lab_part"
```

Đọc metadata mới:

```bash
sudo blkid -p "$lab_part"
```

Lệnh tạo filesystem không bảo toàn nội dung cũ; không dùng nó ở nhánh mở rộng một filesystem đang có. Lưu UUID được tạo thực tế cho việc nhận diện và cấu hình về sau.

Chỉ tạo một lần theo kế hoạch. Không chạy lại `mkfs` để cập nhật nhãn hiển thị hoặc để thử xem lệnh cũ đã thành công chưa.

## 6. Mount đĩa lab và xác nhận đúng nguồn

Chọn một điểm mount dành riêng, chưa mang mount khác và không chứa dữ liệu cần truy cập trong lúc gắn. Nếu đường đã tồn tại, kiểm tra nó trước; đừng dùng `mkdir -p` để bỏ qua việc có trạng thái cũ.

Ví dụ khi `/mnt/lab-disk` chưa tồn tại và đã được chọn cho bài:

```bash
sudo mkdir /mnt/lab-disk
```

Mount phân vùng đã tạo:

```bash
sudo mount "$lab_part" "$lab_mount"
```

Lệnh mount thực sự thay trạng thái sử dụng, không phải xem metadata. Nếu thất bại, giữ thông báo và dừng; không tiếp tục ghi dữ liệu vào thư mục với giả định nó đã là ổ mới.

Xác nhận:

```bash
findmnt --mountpoint "$lab_mount" --output SOURCE,TARGET,FSTYPE,OPTIONS
df -hT "$lab_mount"
```

Nguồn phải là đúng filesystem lab; nếu nó được trình bày qua link/tên khác, đối chiếu node và UUID thực tế. Chỉ sau xác nhận nguồn mới dùng số liệu `df` như số liệu của ổ lab.

### Quyền sử dụng cần được thiết kế riêng

Filesystem mới gắn không tự cho tài khoản thường quyền ghi. Quyền thư mục và người dùng/dịch vụ phải theo cách dùng dự kiến, không phải lý do định dạng lại.

Không dùng `chmod -R 777` như một bước chung của “gắn ổ mới”. Trong bài, chỉ cần hiểu filesystem đã được gắn đúng nguồn và việc cấp quyền là một phần tích hợp riêng.

Nếu có ứng dụng cần dùng điểm mount, thiết kế thứ tự khởi động/phụ thuộc để ứng dụng không ghi vào thư mục nền khi volume chưa gắn. Đây là một tác động vận hành quan trọng của mount mới.

### Muốn tự gắn sau boot

Cấu hình lâu dài có thể dùng UUID thực tế trong `/etc/fstab` hoặc mount unit do hệ thống quản lý. Ví dụ mang tính mẫu:

```text
UUID=<UUID-thuc-cua-filesystem-lab> /mnt/lab-disk ext4 defaults 0 2
```

Thay đúng giá trị và đánh giá options theo vai trò. Đừng chọn `nofail` một cách mặc định nếu ứng dụng bắt buộc phải có volume; bỏ qua lỗi mount không tự làm ứng dụng an toàn.

Sau chỉnh sửa được phép, xem/kiểm tra cấu hình theo công cụ cục bộ. Trên systemd cần đồng bộ trạng thái manager theo quy trình, và kiểm tra việc gắn mục tiêu cụ thể. `mount -a` thực hiện các mount, không phải chế độ kiểm tra không ghi. [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).

Bài thực hành chỉ đọc không yêu cầu sửa fstab hoặc reboot. Khi thêm cấu hình thật, ghi kế hoạch kiểm tra sau boot và xử lý trường hợp volume không sẵn sàng.

## 7. Nhánh B: tăng cùng một đĩa hiện có

Từ đây giả sử một cấu hình đơn giản đã được xác minh:

```text
Đĩa lab hiện có
  -> GPT với một phân vùng dữ liệu ở cuối theo vị trí
    -> ext4 trực tiếp trên phân vùng
      -> mount tại /mnt/lab-disk
```

Không có LVM, mã hóa, RAID hoặc filesystem nhiều thiết bị trong ví dụ này. Dữ liệu lab cần giữ đã có nguồn phục hồi theo kế hoạch. Các lệnh `mklabel`, `mkpart` và `mkfs` ở nhánh tạo mới **không được lặp lại** để mở rộng.

Nền tảng tăng đĩa từ `8 GiB` lên `16 GiB` theo quy trình hỗ trợ. Trong guest, bước đầu tiên là xác nhận cùng thiết bị đã có byte size mới:

```bash
sudo blockdev --getsize64 "$lab_disk"
lsblk -b -o NAME,TYPE,SIZE "$lab_disk"
```

`16 GiB` tương ứng `17179869184 byte`. Nếu kernel vẫn báo kích thước cũ, chưa tới bước sửa phân vùng hoặc filesystem.

### Không có một cách rescan chung cho mọi transport

Một số nền tảng cập nhật dung lượng động, một số cần sự kiện hoặc lệnh riêng, và một số cần khởi động lại có kế hoạch. Khả năng còn phụ thuộc driver/controller và thiết kế thiết bị.

Không dùng một vòng lặp ghi tới mọi tệp `rescan` trong sysfs để thay phần xác định nền tảng. Không tháo thiết bị đang dùng chỉ để ép kernel nhìn lại dung lượng.

Khi cần cập nhật trạng thái, dùng quy trình được hỗ trợ cho đúng transport/nền tảng và xác minh lại bằng byte. Nếu chưa thể làm online, ghi rõ điểm chặn và lập kế hoạch bảo trì.

### Quan sát cả các tác nhân tự động

Một ảnh cloud có thể có cloud-init hoặc công cụ quản lý tự tăng root partition và filesystem theo chính sách. Chúng là các tác nhân thay đổi riêng, không phải khả năng tự nhiên của mọi đĩa mới.

Cloud-init phân biệt bước growpart với resizefs và có cấu hình/tần suất riêng. Không chạy lại các module hoặc xóa dấu trạng thái chỉ để thử; đọc cấu hình/log có liên quan và phối hợp với nguồn quản lý. [Module growpart và resizefs của cloud-init](https://docs.cloud-init.io/en/latest/reference/modules.html#growpart).

Nếu một bước đã được tự động thực hiện, xác nhận kết quả thực tế và tiếp tục từ lớp còn thiếu. Không chạy lại toàn bộ chuỗi tạo mới vì chưa biết automation đã làm gì.

## 8. Điều kiện để mở rộng một phân vùng hiện có

Để tăng một phân vùng đơn giản bằng cách dời End về phía sau, cần giữ được các điều kiện:

- Đúng đĩa, đúng số entry và đúng vùng dữ liệu.
- Start hiện tại được giữ nguyên.
- Phần tăng nằm trong dung lượng thiết bị và vùng usable hợp lệ.
- Khoảng phía sau phù hợp, không lấy vào phân vùng khác.
- Bảng không có bất thường cần xử lý theo quy trình riêng.
- Kernel/công cụ có cách tiếp nhận kích thước vùng mới hoặc có kế hoạch bảo trì cho bước đó.
- Filesystem/lớp phía trên có phương pháp tăng tương ứng.

Một phân vùng “số lớn nhất” không chắc là phân vùng cuối theo vị trí. Đọc `Start`/`End` để xác định thứ tự vật lý.

### Có chỗ tổng cộng chưa chắc tăng được vùng mục tiêu

Ví dụ:

```text
[phân vùng A][phân vùng B][khoảng chưa chia]
```

A không tự dùng được khoảng cuối mà không đụng tới B. Một lệnh tăng End của A không phải cơ chế nối qua vùng B.

Nếu bố cục là:

```text
[phân vùng A][khoảng chưa chia][phân vùng B]
```

A có thể có khả năng tăng trong khoảng liền sau nó, theo giới hạn/công cụ và kế hoạch, nhưng không vượt B. Không mặc định “cứ còn 20 GiB ở đâu đó trên đĩa thì A tăng thêm 20 GiB được”.

Với MBR extended/logical, quan hệ container và metadata mở rộng làm bài toán khác mô hình một phân vùng GPT cuối. Nếu gặp cấu trúc đó, lập sơ đồ đầy đủ; không xóa swap hoặc di chuyển partition cản đường như một bước phụ không đáng kể.

### Start là mốc phải đối chiếu rõ

Một filesystem hiện có được đặt tương đối từ đầu vùng của nó. Đổi Start mà không di chuyển dữ liệu đúng cách khiến kernel/công cụ nhìn vào offset khác. Đây không còn là thao tác tăng End đơn giản.

Trong kế hoạch, lưu Start trước và sau bằng đơn vị đã xác minh. Không dùng một giá trị đã làm tròn theo GB để xác nhận Start giữ nguyên.

Cũng không xóa rồi tạo lại entry bằng tay chỉ vì đọc được một hướng dẫn cũ. Bài dùng công cụ tăng vùng theo mục đích và giữ bước đối chiếu; quy trình phục hồi/chỉnh bảng thủ công có phạm vi rủi ro riêng.

## 9. Xem kế hoạch growpart trước khi ghi

Với đúng đĩa lab và entry `1` trong cấu trúc đã nêu:

```bash
sudo growpart -N "$lab_disk" 1
```

`-N`/`--dry-run` yêu cầu báo điều sẽ làm thay vì ghi bảng mục tiêu. Đối số là **đĩa và số phân vùng tách riêng**, không phải `"$lab_part"` rồi thêm số `1`. [growpart của cloud-utils](https://github.com/canonical/cloud-utils/blob/main/man/growpart.1).

Các dạng tên:

```text
Đĩa /dev/vdb, entry 1         -> node thường /dev/vdb1
Đĩa /dev/nvme0n1, entry 1    -> node thường /dev/nvme0n1p1
```

Phải lấy node thật từ hệ thống; bảng trên giải thích đối số, không phải script suy ra mục tiêu.

Đọc kế hoạch theo các câu hỏi:

1. Nó chọn đúng đĩa và entry không?
2. Start có giữ nguyên không?
3. End/size mới là bao nhiêu, dùng đơn vị gì?
4. Nó có lấy hết phần được phép dùng hay vượt phạm vi thiết kế?
5. Các entry khác và loại/định danh có được giữ theo kế hoạch không?
6. Có cảnh báo GPT hoặc lỗi nào cần giải quyết trước không?

### Growpart không phải bộ chọn kích thước tùy ý

Mục tiêu thông thường của growpart là kéo phân vùng tới phần không gian có thể dùng theo giới hạn của công cụ/bố cục. Nếu chỉ muốn tăng một lượng nhỏ và để phần còn lại dành cho mục đích khác, đừng coi lệnh mẫu là đúng kế hoạch mặc định.

Đọc phiên bản/trợ giúp cục bộ; một số tùy chọn, cách căn chỉnh hoặc ngưỡng bỏ qua tăng nhỏ thay đổi theo phiên bản. Không chép một giá trị “fudge” từ tài liệu khác rồi coi nó là đơn vị hoặc mặc định của mọi bản.

Kết quả `NOCHANGE` cần được đọc theo thông báo: có thể đã tối đa, kernel chưa thấy phần tăng, thiếu khoảng phù hợp hoặc mức tăng dưới ngưỡng công cụ. Nó không tự chứng minh filesystem đã lớn nhất.

### Kế hoạch không phải khóa trạng thái

Giữa dry-run và ghi, nền tảng hoặc tác nhân khác có thể thay cấu trúc. Cần bảo đảm cửa sổ thay đổi được quản lý, không có người/công cụ khác cùng chỉnh volume.

Một số phiên bản công cụ còn có logic hỗ trợ lớp như PV LVM hoặc cập nhật partition trong kernel. Vì vậy không coi nó ở mọi phiên bản là một hành động chỉ chạm duy nhất entry trên đĩa. Nhánh minh họa cố ý dùng ext4 trực tiếp, và kết quả từng lớp vẫn phải đọc lại. [Mã và khả năng growpart hiện hành](https://github.com/canonical/cloud-utils/blob/main/bin/growpart).

Không chạy lệnh dry-run như một cách thử xem volume có “an toàn để ghi” không. Nó trả lời câu hỏi kế hoạch, không thay việc xác nhận dữ liệu, người dùng và quyền thay đổi.

## 10. Ghi mở rộng phân vùng rồi dừng ở mốc kiểm tra kernel

Khi kế hoạch đã được chấp nhận trong phạm vi lab, đối tượng vẫn đúng và các điều kiện đáp ứng:

```bash
sudo growpart "$lab_disk" 1
```

Đây là thao tác ghi. Đọc toàn bộ kết quả và trạng thái kết thúc; không chỉ giữ một từ `CHANGED`.

Ngay sau đó:

```bash
sudo fdisk -l "$lab_disk"
sudo blockdev --getsize64 "$lab_part"
lsblk -b -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$lab_disk"
```

Bước này là điểm kiểm soát, không phải phần trang trí sau lệnh. Phải xác nhận hai điều riêng:

| Câu hỏi | Nguồn quan sát |
|---|---|
| Bảng hiện tại trên đĩa mô tả Start/End mới thế nào? | Công cụ đọc bảng |
| Kernel cung cấp partition node kích thước byte bao nhiêu? | Kích thước block node/lsblk |

Nếu bảng đã lớn nhưng partition node vẫn nhỏ, chưa chạy filesystem resizer. Filesystem không được yêu cầu lớn hơn dung lượng block mà lớp dưới đang cung cấp.

### “Kernel không đọc lại được” khác “chưa ghi bảng”

Một công cụ có thể ghi metadata rồi không cập nhật được kernel vì trạng thái đang dùng hoặc giới hạn nền tảng. Lỗi ở bước sau không có nghĩa mọi ghi trước tự hoàn tác.

Trong trường hợp đó:

1. Giữ log và bản ghi trước thay đổi.
2. Đọc lại bảng để biết trạng thái trên đĩa.
3. Đọc kích thước node để biết trạng thái kernel.
4. Chọn cách cập nhật được hỗ trợ hoặc cửa sổ bảo trì.
5. Chỉ tăng filesystem sau khi lớp dưới đã được xác nhận.

Không chạy builder mới để “làm node theo bảng”. Không ghi lại bảng cũ một cách tự phát; phải biết filesystem phía trên đã được thay đổi hay chưa.

### Cập nhật thông tin partition là thao tác thay đổi

`partx --update` có thể cập nhật bookkeeping phân vùng của kernel theo phạm vi được chọn, còn reread toàn bảng có phạm vi khác. Chúng không chỉ in thông tin và khả năng chấp nhận phụ thuộc tình trạng thiết bị/kernel. [partx(8)](https://man7.org/linux/man-pages/man8/partx.8.html).

Bài không yêu cầu chạy hàng loạt `partprobe`, `blockdev --rereadpt` rồi `partx` cho tới khi một lệnh hết lỗi. Nếu công cụ tăng vùng chưa cập nhật được, dùng một phương án đã được chọn cho đúng nền tảng; nếu cần thì khởi động lại trong bảo trì, sau khi đánh giá trạng thái hiện có.

Nếu phân vùng đang là root hoặc đang giữ dữ liệu phục vụ, khả năng chấp nhận thay đổi và phương án phục hồi phải được chuẩn bị từ trước. Không tự umount root đang chạy hoặc gỡ mapping để ép thao tác.

### Giữ định danh và các entry khác theo kế hoạch

Tăng End thông thường có mục tiêu giữ Start, TYPE và các định danh cần thiết. Đọc lại để phát hiện bất kỳ thay đổi ngoài dự kiến.

Nếu UUID filesystem vẫn như cũ, điều đó phù hợp với việc tăng giữ dữ liệu; không cần tạo UUID mới để kích hoạt dung lượng. Nếu PARTUUID hoặc metadata khác đổi, phải đánh giá các tham chiếu thay vì bỏ qua.

Mọi chênh lệch bất ngờ cần được xử lý trước khi nối thêm một thay đổi khác lên trạng thái chưa hiểu.

## 11. Tăng ext4 sau khi lớp dưới đã sẵn sàng

Điều kiện cho ví dụ:

```text
Filesystem ext4 trực tiếp trên lab_part.
Start không đổi.
Kernel đã cung cấp lab_part với kích thước mới.
Không có lỗi filesystem/I/O cần giải quyết riêng.
Nếu mounted, trạng thái và kernel/filesystem hỗ trợ online growth.
Nguồn dữ liệu và phương án phục hồi đã chuẩn bị.
```

Lệnh tăng ext4 tới kích thước nền hiện có:

```bash
sudo resize2fs "$lab_part"
```

Không truyền kích thước thì công cụ dùng kích thước thiết bị nền làm đích theo khả năng hỗ trợ. Nó không sửa kích thước phân vùng. Online grow của ext3/ext4 còn phụ thuộc kernel và đặc tính filesystem, nên không coi lệnh này là cam kết hoạt động trên mọi volume. [resize2fs(8)](https://man7.org/linux/man-pages/man8/resize2fs.8.html).

Đối số là node chứa filesystem ext4, không phải mountpoint. Nếu filesystem thật nằm trên logical volume hoặc mapping mã hóa, đối số thuộc lớp đó và kế hoạch phải có đủ các bước trung gian.

### Sau tăng ext4

```bash
findmnt --mountpoint "$lab_mount" --output SOURCE,TARGET,FSTYPE,OPTIONS
df -hT "$lab_mount"
sudo blkid -p "$lab_part"
```

Xác nhận mountpoint vẫn đúng nguồn, dung lượng filesystem tăng phù hợp và định danh giữ theo dự kiến. Không yêu cầu `df Size` bằng đúng byte size của partition: các lớp tính toán và metadata của filesystem khác nhau.

Nếu cần số chính xác hơn, dùng chế độ byte được `df` hỗ trợ tại máy, đồng thời giữ loại/nguồn. Không từ một cột `G` đã làm tròn kết luận một mức tăng nhỏ không xảy ra.

### Nếu phải làm offline

Online không hỗ trợ, filesystem cần kiểm tra/sửa hoặc yêu cầu ứng dụng không cho phép rủi ro độ trễ có thể dẫn đến kế hoạch offline. Khi đó phải dừng ứng dụng, giải phóng filesystem và dùng công cụ đúng loại theo quy trình bảo trì.

`e2fsck` không phải phép kiểm tra nhất quán thông thường trên một ext filesystem đang được gắn. Ngay cả chế độ không sửa cũng có giới hạn của kết quả khi dữ liệu đang thay đổi. [e2fsck(8)](https://man7.org/linux/man-pages/man8/e2fsck.8.html).

Không chạy `e2fsck -y` trên volume đang phục vụ để “chuẩn bị resize”. Offline là một trạng thái thật được kiểm tra, không chỉ là việc không thấy cửa sổ ứng dụng nào mở.

Nếu đã tăng phân vùng nhưng chưa tăng filesystem, không nhất thiết cần thu phân vùng lại ngay. Xác minh tình trạng và chọn thời điểm tiếp tục; việc sửa kích thước ngược về nhỏ hơn có thể tạo rủi ro không cần thiết.

## 12. Với XFS, tăng filesystem tại điểm mount đúng

Nếu ca thực tế dùng XFS thay vì ext4, giữ nguyên tư duy tăng từ lớp dưới lên nhưng thay công cụ filesystem.

Sau khi xác nhận thiết bị nền đã lớn, filesystem XFS đang được gắn đúng điểm và các điều kiện đáp ứng, có thể xem thông tin hình học:

```bash
xfs_info /mnt/lab-xfs
```

Trong một phép tăng được phép, lệnh minh họa:

```bash
sudo xfs_growfs -d /mnt/lab-xfs
```

Đường phải là điểm gắn thực tế đã được xác minh của XFS. Không chạy lệnh này với filesystem ext4 của ví dụ chính. XFS cần mounted để grow theo giao diện công cụ; `-d` tăng vùng data tới mức có thể dùng theo nền hiện tại. [xfs_growfs(8)](https://man7.org/linux/man-pages/man8/xfs_growfs.8.html).

Sau đó xác nhận nguồn, hình học và dung lượng:

```bash
findmnt --mountpoint /mnt/lab-xfs
xfs_info /mnt/lab-xfs
df -hT /mnt/lab-xfs
```

Không suy từ “thiết bị nền lớn hơn” rằng XFS tự động dùng hết. Ngược lại, một dịch vụ quản lý có thể đã chạy grow trước đó; đọc trạng thái trước khi thực hiện.

### Tăng và thu nhỏ không phải hai lệnh đối xứng

Bài chỉ tăng dung lượng. Không đảo lệnh grow rồi truyền kích thước nhỏ để thử thu lại.

Ext4 có thể thu nhỏ trong điều kiện offline được hỗ trợ, theo thứ tự và giới hạn riêng. XFS không có một quy trình thu nhỏ tổng quát có thể mặc định áp cho mọi Ubuntu; các phiên bản mới có thể bổ sung khả năng với giới hạn cụ thể, còn nhiều môi trường không hỗ trợ nhu cầu đó. Tra đúng kernel/công cụ tại máy; phần này nằm ngoài phạm vi thao tác tăng của bài.

Vì vậy kế hoạch “nếu lỗi thì giảm đĩa 16 GiB về 8 GiB” không phải phương án hoàn tác an toàn chung. Filesystem có thể đã dùng vùng phía sau; cắt thiết bị nền sẽ loại mất địa chỉ mà dữ liệu/metadata cần.

### Đừng dùng công cụ của filesystem khác

`resize2fs` không tăng XFS. `xfs_growfs` không tăng ext4. Tên mountpoint có chữ `ext4` hoặc label `XFS_DATA` không chứng minh loại nội dung.

Xác nhận TYPE thật và nguồn ở đúng mountpoint. Nếu công cụ báo loại không phù hợp, dừng để kiểm tra mục tiêu, không định dạng lại để làm đúng loại nó mong đợi.

## 13. Ma trận điều kiện online theo lớp

“Online” cần được đánh giá cho từng hàng, không chỉ filesystem cuối:

| Lớp/thao tác | Có thể làm khi đang hoạt động không? | Điều phải xác nhận |
|---|---|---|
| Cấp đĩa mới | Tùy nền tảng/hot-plug | Hỗ trợ của host/controller và guest |
| Tăng đĩa nền | Tùy nền tảng/transport | Dung lượng thực tế kernel đã nhận |
| Tăng End phân vùng | Có những cấu hình hỗ trợ | Bố cục, công cụ và khả năng cập nhật kernel |
| Kernel tiếp nhận partition mới | Không bảo đảm trên mọi thiết bị đang dùng | Kích thước block node và lỗi cập nhật |
| Tăng ext4 mounted | Có khi kernel/filesystem hỗ trợ | Đúng loại, trạng thái, tính năng và sức khỏe |
| Tăng XFS | Theo giao diện mounted được hỗ trợ | Đúng mountpoint và nền đủ lớn |
| Tăng qua LVM/LUKS/RAID | Tùy stack và loại metadata | Thứ tự, giới hạn và xác minh từng lớp |
| Di chuyển Start | Không thuộc grow-End đơn giản | Cần quy trình di chuyển dữ liệu riêng |
| Thu nhỏ | Khác tăng, tùy loại và phiên bản | Không lấy grow làm kế hoạch rollback |

Một phép online grow vẫn tạo I/O metadata và có thể ảnh hưởng độ trễ. Nếu dịch vụ có yêu cầu nghiêm ngặt, khả năng kỹ thuật không đồng nghĩa thời điểm đó phù hợp vận hành.

Cần biết ai quyết định cửa sổ thay đổi, ai theo dõi và khi nào dừng. Không chuyển một tác vụ cần bảo trì thành online chỉ để tránh thông báo gián đoạn.

### Các điểm dừng bắt buộc của quy trình mẫu

| Điểm quan sát | Nếu không đạt |
|---|---|
| Không chắc đúng thiết bị | Dừng mọi thao tác ghi |
| Đĩa trong kernel chưa tăng | Xử lý đường cập nhật nền tảng trước |
| Không có khoảng phù hợp sau vùng | Chọn thiết kế khác, không vượt vùng bên cạnh |
| Kế hoạch đổi Start hoặc entry ngoài dự kiến | Dừng và đánh giá lại |
| Bảng lớn, node kernel vẫn nhỏ | Chưa tăng filesystem |
| TYPE/lớp khác cấu trúc mẫu | Chuyển sang kế hoạch đúng stack |
| Có lỗi I/O/filesystem đáng kể | Xử lý sức khỏe và phục hồi, không tiếp tục mù |
| Không đủ điều kiện online | Lập kế hoạch offline/bảo trì |
| Ứng dụng có tác động ngoài giới hạn | Dừng thay đổi tiếp và thực hiện kế hoạch xử lý |

Dừng ở một mốc không có nghĩa tự động trả lại mọi thứ. Phải ghi rõ lớp nào đã thay đổi để không tạo một thao tác ngược nguy hiểm.

## 14. Khi có LVM, mã hóa hoặc RAID

### LVM

Một đường đơn giản có thể là:

```text
Đĩa tăng
  -> Phân vùng PV tăng, nếu PV nằm trong phân vùng
    -> PV nhận diện phần tăng
      -> VG có thêm extents
        -> LV mục tiêu tăng
          -> Filesystem tăng
```

Nếu PV dùng toàn thiết bị, không có bước phân vùng tương ứng. Nếu VG đã có extents chưa cấp, có thể không cần tăng đĩa/phân vùng để tăng một LV.

Các lệnh báo cáo thường dùng:

```bash
sudo pvs
sudo vgs
sudo lvs
```

Dùng chúng để xác định quan hệ và phần còn chưa cấp. Không suy từ `lsblk` có một ổ mới rằng ổ đó đã là thành viên của VG.

`pvresize` và `lvextend` tác động các lớp khác nhau. Một số cách gọi `lvextend` có thể kết hợp resize filesystem; phải biết nó sẽ xử lý gì trên phiên bản và loại filesystem đang dùng. [pvresize(8)](https://man7.org/linux/man-pages/man8/pvresize.8.html), [lvextend(8)](https://man7.org/linux/man-pages/man8/lvextend.8.html).

Không sao chép `+100%FREE` làm lựa chọn chung: nó có thể cấp toàn bộ vùng trống của VG cho một LV và không để phần dự phòng cho nhu cầu khác. Hãy chọn mức tăng theo kế hoạch dung lượng.

Thêm đĩa B vào LVM cũng khác tăng phân vùng trên đĩa A. Việc chuẩn bị PV trên B là thao tác có thể ghi metadata và ảnh hưởng nội dung B, cần cùng mức nhận diện mục tiêu như tạo mới ở đầu bài.

### LUKS hoặc lớp mã hóa khác

Phân vùng ngoài có thể lớn lên trong khi mapping mã hóa đang mở vẫn báo kích thước cũ. Filesystem phía trong chỉ thấy dung lượng mapping cung cấp.

Thứ tự phải theo stack thật: phân vùng, mapping, PV/LV hoặc filesystem ở vị trí tương ứng. Có máy LVM nằm trong mã hóa, có máy mã hóa nằm trên LV. Không áp một sơ đồ duy nhất cho mọi hệ thống.

Bản sao header mã hóa, nếu đã chuẩn bị theo quy trình, không phải bản sao toàn dữ liệu. Không thay header, đổi key hoặc format mã hóa chỉ để sử dụng phần dung lượng mới.

### RAID và nhiều đường

Đĩa vật lý tăng hoặc thêm một ổ thành viên không tự đồng nghĩa thiết bị RAID logic đã tăng. Reshape/rebuild, chính sách parity và trạng thái mảng là công việc riêng trước khi lớp trên dùng không gian.

Multipath còn có nhiều đường tới cùng tài nguyên; cập nhật một đường rồi thấy số mới chưa đủ để xác nhận toàn bộ đối tượng đã nhất quán. Dùng công cụ quản lý của stack và kiểm tra trạng thái phù hợp.

Bài không đưa lệnh reshape hoặc tạo RAID vì đây là ranh giới quy trình, không phải một cờ thêm vào growpart.

### Thin provisioning

Dung lượng logic lớn hơn không bảo đảm backend có đủ dung lượng vật lý cho toàn bộ lượng ghi sau đó. Cần theo dõi thin pool, metadata pool, quota hoặc hạn mức nền tảng theo công cụ thực tế.

Nếu filesystem báo thêm nhiều chỗ nhưng pool nền gần đầy, việc mở rộng chỉ một lớp chưa giải quyết rủi ro. Theo dõi và cảnh báo phải bao phủ lớp có thể hết trước.

## 15. Theo dõi trong và sau thay đổi

Không chỉ nhìn dung lượng cuối. Chọn các chỉ số trả lời yêu cầu dịch vụ và tình trạng storage:

| Nhóm | Điều cần quan sát |
|---|---|
| Cấu trúc | Dung lượng đĩa/partition/volume/filesystem, Start và định danh |
| Trạng thái | Mountpoint, source, options, read-only ngoài dự kiến |
| Lỗi | Kernel I/O, timeout, filesystem error, lỗi công cụ |
| Dịch vụ | Độ trễ, tỷ lệ lỗi, backlog hoặc tác vụ quan trọng |
| Dung lượng nền | Pool, backend, hạn mức, không gian snapshot |
| Dữ liệu | Các phép đọc/ghi ứng dụng đã được phép theo kế hoạch |

Nhật ký kernel trong cùng lần boot:

```bash
journalctl -k -b --no-pager
```

Khi cần quan sát cập nhật theo thời gian, chọn khoảng/mode được công cụ hỗ trợ và dừng sau thời gian có mục đích. Không cần chạy vô hạn chỉ để bài có một màn hình log.

Một hệ thống bận có nhiều thông báo không liên quan. Gắn lỗi với đúng node/đường và thời điểm thao tác. Ngược lại, log không có dòng đỏ cũng chưa chứng minh mọi ứng dụng đang sử dụng bình thường.

### Không đổi thêm tham số để che tác động

Nếu I/O chậm trong resize, ghi và đối chiếu với giới hạn dịch vụ. Không đồng thời thay scheduler, cache, mount options hoặc nhiều sysctl để “cứu hiệu năng” mà không hiểu nguyên nhân.

Những thay đổi cùng lúc làm khó quy kết và phục hồi. Kế hoạch tăng dung lượng nên có mục tiêu và điều kiện dừng rõ, đủ để bạn biết nên chờ, dừng bước kế tiếp hay chuyển sang phục hồi.

### Kiểm tra dữ liệu theo phạm vi cần thiết

Đối chiếu các tệp/tác vụ mẫu đã định trước, không tự ghi đè dữ liệu ứng dụng để thử dung lượng. Với cơ sở dữ liệu, dùng kiểm tra phù hợp của ứng dụng nếu kế hoạch yêu cầu.

Không cần tạo một tệp lấp toàn bộ phần vừa tăng để chứng minh nó tồn tại. Điều đó có thể làm đầy filesystem hoặc pool thin và ảnh hưởng dịch vụ.

Kiểm tra đúng cấu trúc cùng phép dùng đại diện có giá trị hơn một benchmark lớn không liên quan.

## 16. Phục hồi khi chuỗi chỉ thành công một phần

Các trạng thái phải được ghi riêng:

```text
A. Đĩa nền đã tăng, partition chưa tăng.
B. Bảng đã tăng, kernel chưa cập nhật node.
C. Node đã tăng, filesystem chưa tăng.
D. Filesystem đã tăng, ứng dụng cần kiểm tra tiếp.
```

Không dùng một chữ “failed” cho cả chuỗi rồi đoán đã trở về ban đầu. Bảng hoặc filesystem có thể đã được ghi trước lỗi bước sau.

### Khi mới tăng nền hoặc phân vùng

Nếu dữ liệu/Start vẫn đúng và filesystem chưa đổi, thường có thể giữ phần dư chưa dùng để điều tra hoặc chờ bảo trì. Không bắt buộc phải cắt thiết bị lại ngay.

Tuy nhiên vẫn phải xác minh trạng thái thật, đặc biệt khi công cụ báo lỗi và có tác nhân tự động. Đừng giả định filesystem chưa tăng chỉ vì bạn chưa tự chạy lệnh đó.

### Sau khi filesystem đã tăng

Nó có thể đặt metadata hoặc dữ liệu trong phần địa chỉ mới. Trả bảng cũ hay giảm đĩa ở hypervisor có thể cắt mất vùng đang dùng.

Phục hồi có thể cần nguồn sao dữ liệu/snapshot nhất quán và quy trình đã chuẩn bị. Đừng lấy một dump bảng trước đó làm nút undo sau grow.

Giới hạn thu nhỏ tùy loại/phiên bản càng khiến “giảm lại số GiB” không phải kế hoạch chung. Khi cần quay về, đánh giá stack hiện tại và mục tiêu dữ liệu trước.

### Với mount đĩa mới

Nếu chỉ mount sai điểm và chưa có ghi ngoài dự kiến, có thể giải phóng theo quy trình sau khi chắc không còn tác vụ dùng. `umount` là thao tác thật; không rút volume trước khi việc giải phóng ở guest/host hoàn tất.

Nếu mount báo busy, tìm người dùng/quan hệ sử dụng; không mặc định dùng lazy/force rồi tháo đĩa ngay. Các lựa chọn đó không tương đương mọi I/O đã hoàn tất. [umount(8)](https://man7.org/linux/man-pages/man8/umount.8.html).

Nếu ứng dụng đã ghi vào thư mục nền vì mount chưa có, phải xử lý dữ liệu ở cả hai nơi theo kế hoạch. Mount đúng sau đó không tự chuyển hay hợp nhất các tệp đã bị ghi nhầm.

### Với tạo bảng/filesystem mới sai mục tiêu

Dừng các ghi tiếp và đánh giá nguồn phục hồi. Tạo lại bảng hoặc label cũ không bảo đảm phục hồi nội dung. Đây là lý do nhánh tạo mới yêu cầu quyết định về dữ liệu và xác minh đối tượng trước lệnh.

Không tiếp tục resize một filesystem khác chỉ vì mục tiêu ban đầu đã bị chọn sai. Một ca phục hồi cần giữ bằng chứng và giới hạn tác động tiếp theo.

## 17. Bảng chẩn đoán khi dung lượng chưa như mong đợi

| Quan sát | Khả năng cần phân biệt | Bước tiếp theo |
|---|---|---|
| Nền tảng báo đĩa lớn, guest còn số cũ | Chưa cập nhật ở transport/kernel hoặc chọn sai volume | Xác minh định danh và quy trình cập nhật nền |
| Đĩa lớn, partition còn nhỏ | Chưa tăng entry hoặc automation chưa chạy | Đọc bảng và khoảng có thể dùng |
| Không có khoảng liền sau partition | Bố cục chặn bởi vùng khác | Chọn thiết kế/di chuyển dữ liệu trong kế hoạch riêng |
| Growpart báo NOCHANGE | Đã tối đa, không đủ chỗ hoặc ngưỡng công cụ | Đọc thông báo và từng lớp, không coi filesystem đã xong |
| Bảng mới, block node vẫn cũ | Kernel chưa chấp nhận thông tin mới | Dừng trước filesystem grow |
| Partition lớn, LV vẫn nhỏ | Còn lớp PV/VG/LV | Dùng sơ đồ LVM và báo cáo đúng lớp |
| Mapping mã hóa còn nhỏ | Kích thước chưa truyền qua mapping | Theo quy trình mã hóa của stack |
| Node nền lớn, filesystem còn nhỏ | Chưa grow đúng loại hoặc bước đó thất bại | Xác định TYPE và công cụ tương ứng |
| df vẫn nhỏ nhưng filesystem đã tăng | Đọc sai mountpoint/namespace, làm tròn hoặc nguồn khác | Xác nhận SOURCE/TARGET trước khi đánh giá |
| df còn byte nhưng không tạo được tệp | Inode/quota/lớp khác hoặc quyền | Đọc giới hạn tương ứng, không grow mù |
| Mount mới thất bại, thư mục vẫn ghi được | Đang ghi vào filesystem cha | Dừng tác vụ và xác nhận mountpoint |
| Công cụ báo lỗi I/O | Có thể có trạng thái một phần và lỗi đường storage | Giữ log, không lặp chuỗi ghi theo phản xạ |

Nếu đang ở trong một công cụ ghi chưa kết thúc, “dừng quy trình” nghĩa là không thực hiện các bước tiếp theo và xử lý theo tình huống. Không đồng nghĩa tùy tiện kill tiến trình resize hoặc cắt nguồn để quay về ban đầu. Khả năng hủy và phục hồi phải theo công cụ/nền tảng cụ thể.

### Dung lượng mới không giống hệt số quảng bá

Dung lượng đĩa theo byte, logical sector, kích thước partition, cấu trúc filesystem và phần khả dụng cho ứng dụng là các đại lượng khác nhau. Phân biệt `GB` với `GiB` và phần metadata/dành riêng trước khi báo thiếu dung lượng.

Đừng yêu cầu tất cả các cột phải cùng một số. Điều cần là chuỗi quan hệ hợp lý: filesystem không vượt nền, phần tăng có giải thích, nguồn đọc đúng và ứng dụng dùng được theo mục tiêu.

### Cảnh báo GPT sau tăng nền

Khi dung lượng thiết bị thay đổi, vị trí backup GPT hoặc giới hạn usable có thể cần cập nhật trong quy trình hỗ trợ của công cụ. Một thông báo như vậy cần được giữ cùng lịch sử tăng/clone và trạng thái bảng.

Không tự thêm `--fix` hoặc chạy lệnh chuyển metadata cuối đĩa theo một mẫu trước khi biết đầy đủ trạng thái. Sửa GPT là ghi metadata, không chỉ một thao tác làm sạch log.

Nếu công cụ có cơ chế xử lý được hỗ trợ trong phép tăng đã chọn, đọc kế hoạch/kết quả và xác minh cả hai phía. Nếu bảng không nhất quán ngoài phạm vi đó, chuyển sang quy trình xử lý metadata riêng.

### “Đã tăng xong” phải có nghĩa rõ

Một báo cáo hoàn tất nên tách:

```text
Dung lượng nền:
Bố cục phân vùng:
Kích thước kernel:
Kích thước filesystem:
Nguồn mount:
Trạng thái ứng dụng:
Chính sách mount/boot:
Giới hạn và phần chưa kiểm tra:
```

Không chỉ nói “16 GiB rồi” mà không nêu nó là lớp đĩa hay filesystem.

## 18. Thực hành chỉ đọc và lập kế hoạch

Bài này không tạo bảng, format, mount hoặc resize. Dùng một filesystem được phép quan sát, hoặc dùng số liệu mẫu ở các phần sau.

### Bước 1: chọn một đường và xác định nguồn

Chọn thư mục thật, đọc `findmnt --target` và `df`. Ghi xem nó có phải điểm mount riêng hay chỉ nằm trong filesystem cha.

Đọc cây block và vẽ đường từ filesystem về thiết bị nền. Nếu gặp lớp chưa hiểu, ghi lại thay vì bỏ qua.

### Bước 2: thu dung lượng từng lớp có thể đọc

Ghi dung lượng byte đĩa/volume nền và node chứa filesystem. Với phân vùng, đọc bảng cùng sector size và Start/End.

Nếu quyền hạn chế hoặc môi trường không thấy đầy đủ host, nêu phạm vi. Không thay đổi quyền hay cấu hình môi trường chỉ để đủ mọi cột.

### Bước 3: xác định loại nhu cầu

Chọn một câu giả định:

- Thêm filesystem mới ở điểm mount riêng.
- Tăng filesystem hiện có nhờ phần nền vừa được tăng.
- Tăng LV từ vùng chưa cấp có sẵn.
- Chưa cần tăng, cần điều tra inode/quota/sử dụng khác.
- Chưa đủ dữ kiện để chọn.

Mục tiêu càng cụ thể, kế hoạch càng ít nhầm lẫn giữa đĩa mới và đĩa hiện có.

### Bước 4: lập các cổng kiểm tra

Viết chuỗi hành động dự kiến cùng bằng chứng phải có trước mỗi hành động. Ví dụ cho ext4 trực tiếp:

```text
Đĩa được nền tảng tăng
  -> Xác nhận cùng thiết bị có byte size mới
  -> Xem kế hoạch tăng entry, Start giữ nguyên
  -> Ghi trong phạm vi được phép
  -> Xác nhận bảng và node kernel đều đúng
  -> Grow ext4 nếu các điều kiện online đáp ứng
  -> Xác nhận mount/source/dung lượng và ứng dụng
```

Trong phần chỉ đọc, không cần chạy cả dry-run growpart trên một volume đang phục vụ. Có thể lập kế hoạch từ dữ liệu đã thu và đánh dấu điều kiện còn thiếu.

### Bước 5: quyết định giới hạn online

Dùng ma trận ở trên, ghi rõ lớp nào hỗ trợ theo dữ kiện và lớp nào chưa xác minh. Đừng chỉ ghi “ext4 hỗ trợ online” rồi kết luận cả chuỗi chắc chắn online được.

Đối với mỗi điểm chặn, nêu bước kiểm tra tiếp hoặc yêu cầu bảo trì. Không đề xuất cưỡng ép để lấp chỗ trống trong kế hoạch.

### Bước 6: viết hồ sơ bàn giao

```text
Mục tiêu:
Máy, phạm vi, công cụ:
Thư mục và filesystem hiện tại:
Chuỗi các lớp nền:
Dung lượng hiện tại từng lớp:
Khoảng/nguồn không gian dự kiến dùng:
Start/định danh phải giữ:
Các lệnh dự kiến, phân biệt đọc và ghi:
Điều kiện online của từng lớp:
Các điểm phải dừng:
Kết quả cần xác nhận:
Kế hoạch xử lý trạng thái một phần:
Nguồn phục hồi dữ liệu và giới hạn:
Phần còn chưa biết:
```

Một kế hoạch đủ tốt cho phép người thực hiện khác nhận ra khi nào ví dụ không còn áp dụng. Không cần trình diễn một phép ghi thật trên đĩa để hoàn thành bài đọc này.

## 19. Tình huống tự đối chiếu: bảng lớn nhưng kernel còn nhỏ

Ca giả định này dùng ext4 trực tiếp trên một phân vùng GPT lab. Không có LVM, mã hóa, RAID hay tác nhân tự động khác. Các lệnh quan sát thuộc cùng máy; số liệu partition table dùng logical sector `512` byte.

Trước thay đổi:

```text
Đĩa: 8 GiB = 8 589 934 592 byte
P1 Start: 2048
P1 End: 16 775 167
P1 Sectors: 16 773 120
Kernel P1 size: 8 587 837 440 byte
Filesystem ext4: gần 8 GiB, đang mounted tại /mnt/lab-disk
```

Sau khi nền tảng tăng cùng đĩa:

```text
Kernel disk size: 16 GiB = 17 179 869 184 byte
```

Đề cung cấp rằng kế hoạch tăng P1 được duyệt giữ Start `2048` và đặt End `33552383`. Sau lệnh ghi, công cụ báo không cập nhật được partition trong kernel. Các phép đọc sau cho:

```text
Bảng trên đĩa:
  P1 Start = 2048
  P1 End = 33 552 383

Kernel P1 size:
  vẫn là 8 587 837 440 byte

Filesystem:
  vẫn gần 8 GiB theo nguồn mount đã xác nhận
```

Đây là số liệu của ca học, không phải khẳng định mọi growpart sẽ chọn cùng End hoặc giữ một khoảng dư giống nhau.

### Câu hỏi

1. Tính độ dài P1 mới theo sector và byte.
2. Start có được giữ theo kế hoạch không?
3. Những lớp nào đã được xác nhận tăng, lớp nào chưa?
4. Có nên chạy `resize2fs` ngay không?
5. Cần làm gì trước khi chọn cách cập nhật/reboot?
6. Nếu kernel sau đó báo đúng kích thước mới, bước tiếp cho ext4 là gì?
7. Nếu filesystem đã tăng thành công, có được giảm đĩa ở nền tảng về `8 GiB` để hoàn tác không?
8. Có cần chạy `mkfs.ext4` để nhận phần tăng không?

### Tự đối chiếu

Độ dài P1 mới:

```text
33 552 383 - 2 048 + 1 = 33 550 336 sector
33 550 336 × 512 = 17 177 772 032 byte
```

Start vẫn là `2048` nên đạt điều kiện mốc đầu của kế hoạch. Đĩa nền đã tăng theo kernel; bảng P1 trên đĩa đã mô tả vùng lớn hơn. Nhưng kernel vẫn cung cấp node P1 cũ và filesystem chưa được xác nhận tăng.

Không chạy filesystem grow trước khi kernel cung cấp đủ nền. Trước một cập nhật hoặc reboot, giữ log, bản ghi trước/sau, xác nhận đúng trạng thái và phương án bảo trì/phục hồi; không mặc định lỗi cập nhật nghĩa là bảng chưa ghi.

Khi kernel đã cung cấp node đúng và điều kiện ext4 online đáp ứng, có thể thực hiện bước grow ext4 theo kế hoạch rồi xác minh source/mount/dung lượng và công việc.

Sau filesystem grow, không giảm đĩa nền về `8 GiB` như một nút hoàn tác; dữ liệu/metadata có thể ở vùng mới. `mkfs.ext4` tạo mới, không phải lệnh mở rộng giữ dữ liệu và không nằm trong nhánh này.

## 20. Tình huống tự đối chiếu: có chỗ ở cuối nhưng vùng đích bị chặn

Ca độc lập có bố cục trên cùng đĩa, cùng đơn vị logical sector:

```text
P1: Start 2048,    End 4196351
P2: Start 4196352, End 8390655
Khoảng usable chưa chia: bắt đầu từ 8390656 tới giới hạn cuối hợp lệ
```

Mục tiêu là tăng P1; P2 chứa dữ liệu phải giữ. Không có lớp volume manager cho phép cấp các vùng rời cho cùng volume trong ca này.

### Câu hỏi

1. P1 và P2 có khoảng hở giữa chúng không?
2. Grow-End của P1 có thể nhảy qua P2 để lấy khoảng cuối không?
3. Có nên xóa P2 rồi tạo lại sau chỉ vì đây là “một bước phụ” không?
4. Nếu thêm một đĩa B mới, P1 có tự lớn hơn không?
5. Các hướng thiết kế khác cần đánh giá là gì?

### Tự đối chiếu

P2 bắt đầu đúng sau End của P1 nên không có khoảng hở giữa. Grow-End của P1 không nối qua vùng P2 để dùng khoảng phía sau. Xóa hoặc di chuyển P2 là thay đổi dữ liệu/bố cục riêng, không phải một bước nhỏ được mặc định cho phép.

Thêm đĩa B không tự tăng P1. Có thể đánh giá một filesystem mới ở điểm mount riêng, chuyển dữ liệu có kế hoạch, hoặc thiết kế qua lớp quản lý hỗ trợ phù hợp. Nếu cần di chuyển partition, phải có quy trình và khả năng phục hồi riêng; bài không thực hiện nó.

## 21. Tình huống tự đối chiếu: tăng LV hay phân vùng?

Ca độc lập có cấu trúc:

```text
Đĩa và PV hiện tại: không đổi
VG: đã có 40 GiB extents chưa cấp
LV data: 60 GiB
Filesystem ext4 trong LV data: 60 GiB theo thiết kế
Mountpoint: /srv/data
```

Mục tiêu là tăng LV data thêm `10 GiB`, giữ phần còn lại của VG cho nhu cầu khác. Đề xác nhận không có lớp mã hóa hay thin pool trong ca này.

### Câu hỏi

1. Có bắt buộc thêm đĩa hoặc tăng phân vùng trước không?
2. Có nên dùng một lệnh cấp toàn bộ `100%FREE` không?
3. `resize2fs` trực tiếp trên PV có đúng lớp không?
4. Các lớp cần được xác nhận theo thứ tự nào?

### Tự đối chiếu

Theo dữ kiện, VG đã có đủ extents chưa cấp nên không bắt buộc tăng đĩa/phân vùng để đáp ứng `10 GiB`. Cấp toàn bộ phần trống không khớp kế hoạch giữ lại phần còn lại.

Filesystem nằm trên LV, không nằm trực tiếp trên PV. Kế hoạch là cấp đúng lượng cho LV, xác nhận kích thước LV rồi tăng filesystem theo công cụ/điều kiện phù hợp và xác minh mount/source cùng ứng dụng. Nếu dùng chế độ kết hợp của công cụ, vẫn phải biết nó thay những lớp nào và đọc kết quả từng lớp.

## 22. Bảng tự kiểm tra trước khi báo hoàn tất

| Nhận định | Điều phải có bằng chứng |
|---|---|
| “Đã gắn đĩa mới” | Đúng volume đã thấy trong đúng máy/guest |
| “Đã dùng được ở thư mục mới” | Mountpoint thật, source đúng và quyền/cách dùng phù hợp |
| “Đĩa đã tăng” | Kích thước byte của cùng thiết bị trong kernel |
| “Phân vùng đã tăng” | Start/End trên đĩa và kích thước node kernel |
| “Filesystem đã tăng” | Công cụ đúng TYPE và dung lượng filesystem thực tế |
| “Online được” | Các lớp đều đáp ứng, không chỉ filesystem cuối |
| “Không mất dữ liệu” | Mục tiêu, cấu trúc và các kiểm tra dữ liệu/phục hồi theo kế hoạch |
| “Có thể quay lại” | Kế hoạch theo trạng thái đã ghi, không cắt nền dưới dữ liệu mới |
| “Chỉ còn khởi động lại” | Hiểu bảng hiện tại, tác nhân tự động và đường phục hồi sau boot |
| “Hoàn thành” | Dịch vụ, cấu hình dài hạn và giới hạn còn lại đều được ghi rõ |

Mở rộng đáng tin cậy là một chuỗi có kiểm tra giữa các lớp. Khi bạn biết chính xác không gian mới đã đi tới đâu, những điều kiện online nào còn chưa đáp ứng và dữ liệu sẽ được phục hồi thế nào, việc tăng dung lượng trở thành một thay đổi có thể kiểm chứng và bàn giao.
