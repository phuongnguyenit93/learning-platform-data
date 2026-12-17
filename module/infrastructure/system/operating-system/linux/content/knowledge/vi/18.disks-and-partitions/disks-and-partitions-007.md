# Cấu hình /etc/fstab bằng UUID và kiểm tra trước khi khởi động lại

Một filesystem có thể mount thành công bằng lệnh thủ công nhưng vẫn không được gắn đúng khi Ubuntu khởi động. Nguyên nhân có thể là tên thiết bị đã đổi, UUID bị chép sai, kiểu filesystem hoặc tùy chọn không phù hợp, hay nguồn lưu trữ chưa sẵn sàng ở giai đoạn boot.

Bài học hướng dẫn viết mục fstab theo UUID, kiểm tra ngay trong phiên hiện tại và xác minh đúng nguồn trước khi cân nhắc reboot. Môi trường minh họa là Ubuntu 24.04 LTS dùng systemd. Thực hành trên một filesystem ext4 phụ dành riêng cho bài; không chỉnh dòng của /, /boot, /boot/efi, /usr, /var, /home hoặc swap hệ thống.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Đọc sáu trường của một dòng fstab.
- Lấy UUID của đúng filesystem thay vì nhầm với PARTUUID hoặc UUID lớp mã hóa.
- Chuẩn bị điểm mount và thêm một mục có phạm vi rõ ràng.
- Kiểm tra cấu hình, thử mount qua fstab và đối chiếu nguồn/tùy chọn thực tế.
- Làm mới cấu hình systemd và quan sát mount unit được sinh ra.
- Hoàn tác mục riêng của bài, hoặc chuẩn bị bước xử lý khi boot bị ảnh hưởng.

Cần một VM Ubuntu có quyền sudo và console truy cập được, cùng một ổ/volume phụ đã có **filesystem ext4 tốt, không chứa dữ liệu quan trọng và được dành cho bài**. Nó chưa có dòng fstab, chưa mount ở nơi khác và không phục vụ swap, ứng dụng hay volume bên dưới hệ thống.

Bài không tạo phân vùng, format hoặc mở volume mã hóa. Nếu chưa có filesystem thực hành, dừng ở phần đọc và bài tập giả định, hoặc chuẩn bị nó bằng một tác vụ riêng trước. Không dùng một partition trống chỉ vì muốn hoàn thành cấu hình.

Filesystem phụ cần được nền tảng cung cấp ổn định qua boot nếu bạn định thử reboot. Một loop gắn thủ công trong phiên shell không tự tồn tại sau boot chỉ nhờ một dòng UUID trong fstab.

Mount/unmount là thay đổi trạng thái. Thực hiện từng bước, giữ terminal còn hoạt động và chưa reboot khi có lỗi chưa giải thích được.

## 2. fstab mô tả ý định, trạng thái mount cho biết thực tế

`/etc/fstab` là bảng cấu hình cho các nguồn filesystem, điểm gắn và tùy chọn. Nó không phải ảnh chụp tất cả mount hiện tại.

| Câu hỏi | Nguồn đọc thích hợp |
|---|---|
| Có cấu hình gì cho điểm mount này? | /etc/fstab hoặc findmnt --fstab. |
| Hiện tại filesystem nào đang gắn ở đây? | findmnt đọc trạng thái kernel. |
| Nguồn nào có UUID này? | lsblk, blkid và metadata của đúng thiết bị. |
| systemd sẽ quản lý mục này qua unit nào? | Unit sinh từ fstab và thông tin systemctl. |
| Ứng dụng có đang đọc/ghi đúng nơi không? | Đối chiếu mount và kiểm tra chức năng theo ứng dụng. |

Sửa fstab không tự thay nguồn của một mount đang tồn tại. Xóa dòng cũng không tự unmount filesystem hiện tại. Một mục đã có thể được mount từ lệnh tay hoặc một unit khác dù chưa xuất hiện trong fstab.

Trên Ubuntu dùng systemd, systemd-fstab-generator chuyển cấu hình thành mount/swap unit khi boot và khi cấu hình manager được nạp lại. Xem [tài liệu systemd-fstab-generator](https://www.freedesktop.org/software/systemd/man/255/systemd-fstab-generator.html).

Vì vậy, kiểm tra trước reboot phải đối chiếu cả tệp, trạng thái runtime và cơ chế quản lý, không chỉ thấy một dòng đúng về hình thức.

## 3. Đọc sáu trường của một dòng

Dòng minh họa, chưa dùng trực tiếp trên máy:

```fstab
UUID=11111111-2222-3333-4444-555555555555 /mnt/fstab-lab ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2
```

| Trường | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| 1 — nguồn | UUID=... | Filesystem/nguồn cần gắn. |
| 2 — điểm mount | /mnt/fstab-lab | Vị trí trong cây thư mục. |
| 3 — kiểu | ext4 | Kiểu nội dung/cơ chế mount cần dùng. |
| 4 — tùy chọn | defaults,nofail,... | Danh sách tùy chọn ngăn bằng dấu phẩy. |
| 5 — dump | 0 | Không chọn cho cơ chế dump theo trường này. |
| 6 — pass | 2 | Có yêu cầu kiểm tra filesystem theo cơ chế thích hợp cho mục dữ liệu này. |

Mỗi mục dùng một dòng vật lý. Giữa các trường dùng khoảng trắng hoặc tab, còn trong danh sách tùy chọn không chèn khoảng trắng sau dấu phẩy. Dòng bắt đầu bằng # là comment; dòng rỗng được bỏ qua.

Fstab không phải shell script: không khai báo biến, không dùng $HOME hoặc $fs_uuid để mong chúng tự mở rộng. Phải ghi UUID và đường dẫn thực vào tệp.

Đường dẫn có khoảng trắng cần cách escape của fstab, chẳng hạn:

```fstab
UUID=11111111-2222-3333-4444-555555555555 /mnt/Project\040Data ext4 defaults 0 2
```

Dấu nháy không thay thế \040 ở đây. Bài dùng đường dẫn không khoảng trắng để giảm lỗi. Cấu trúc và quy tắc escape được mô tả trong [tài liệu fstab](https://man7.org/linux/man-pages/man5/fstab.5.html).

### 3.1. Không áp số pass giống nhau cho mọi kiểu

Quy ước thường gặp với ext4 là 1 cho root và 2 cho filesystem dữ liệu cần kiểm tra; 0 là không yêu cầu qua trường này. Root, swap, XFS, Btrfs và nguồn mạng có yêu cầu khác, không được thay bằng 2 theo một công thức chung.

Systemd xử lý passno về cơ bản như có/không yêu cầu kiểm tra; nó không dùng các số 2, 3, 4 như một lịch tuần tự tùy ý giống người học có thể suy ra. Root được xét trước các filesystem khác khi có kiểm tra.

Trường dump=0 không nghĩa đã có bản sao lưu khác, còn pass=2 không khởi chạy một kiểm tra sửa filesystem ngay khi bạn lưu tệp.

### 3.2. Tùy chọn phải phù hợp filesystem

Defaults là một nhóm giá trị thông dụng; nó không có nghĩa “chỉ đọc”, “tự cấp quyền cho mọi người” hoặc “đã tối ưu an toàn cho mọi ứng dụng”.

Ext4 lưu quyền sở hữu và quyền Unix trong filesystem. Thêm uid/gid theo ví dụ của một filesystem FAT không phải cách cấp quyền chung cho ext4. Tùy chọn sai có thể khiến mount thất bại.

Những lựa chọn như nodev, nosuid, noexec hoặc ro cần được đặt theo mục đích sử dụng. Bài không thay tùy chọn chỉ để làm danh sách giống một mẫu “chuẩn”. Tùy chọn ext4 có trong [tài liệu ext4](https://man7.org/linux/man-pages/man5/ext4.5.html).

## 4. Vì sao dùng UUID và phải lấy từ đúng lớp?

Tên /dev/sdb1 có thể đổi theo lần phát hiện thiết bị. UUID của filesystem giúp chọn nội dung đó mà không buộc vào chữ đánh số runtime.

| Định danh | Thường thuộc về | Sai lầm cần tránh |
|---|---|---|
| Serial/WWN | Thiết bị hoặc LUN do nguồn cung cấp. | Chép serial vào UUID= rồi mong mount hiểu. |
| PARTUUID | Bản ghi partition. | Gọi đó là UUID ext4 mà không phân biệt. |
| UUID của crypto_LUKS | Lớp mã hóa ngoài. | Mount trực tiếp như ext4 khi bên trong chưa được mở. |
| UUID của ext4 | Filesystem ext4 ở lớp đang chọn. | Dùng UUID của partition/volume khác chỉ vì tên tương tự. |

Nếu filesystem nằm trên logical volume hoặc mapping mã hóa đã được mở, UUID cần dùng cho dòng mount ext4 là UUID của filesystem bên trong. Nguồn mở mã hóa/LVM còn có bước tạo đối tượng sẵn sàng trước mount; fstab không thay thế mọi cấu hình đó.

UUID cũng có thể bị clone trùng. Khi hai bản sao cùng hiện diện, một phép tra trả về một node không chứng minh chỉ có một nguồn khớp. Xác nhận danh tính và phạm vi trước khi dùng nó làm cấu hình tự động.

Giữ nguyên giá trị công cụ báo, gồm dạng chữ phù hợp loại filesystem. Không tự chuẩn hóa mọi UUID thành một mẫu dài có dấu gạch ngang; FAT hoặc các kiểu khác có cách biểu diễn khác.

## 5. Xác định filesystem thực hành

### 5.1. Ghi bối cảnh và đọc hiện trạng

```bash
date -Is
uname -r
lsblk -o NAME,PATH,TYPE,SIZE,MODEL,SERIAL,FSTYPE,UUID,PARTUUID,MOUNTPOINTS
findmnt --target / -o SOURCE,TARGET,FSTYPE
cat /etc/fstab
```

Chọn ổ/volume phụ từ hồ sơ triển khai và các dữ kiện trên. Không chọn theo nguyên tắc “sdb1 luôn là ổ phụ”. Nếu nguồn dùng cho root có lớp LVM/mã hóa, cần đọc cây phụ thuộc để chắc đối tượng thực hành không thuộc chuỗi đó.

Chưa có dòng fstab không chứng minh filesystem đang rảnh. Kiểm tra mount hiện có, swap, dependency và ứng dụng sử dụng. Với yêu cầu của bài, nguồn phải thật sự được dành riêng và chưa mount ở điểm nào khác.

### 5.2. Lấy UUID và kiểu bằng truy vấn có mục tiêu

Giả sử sau đối chiếu bạn đã xác nhận node phụ là /dev/sdb1. Chỉ khi tên này đúng với máy, gán:

```bash
source_node='/dev/sdb1'
sudo blkid -p "$source_node"
```

Cần thấy TYPE=ext4 và UUID của đúng nội dung. Truy vấn -p đọc trực tiếp metadata theo chế độ low-level; nó không tạo hay đổi UUID. Xem [tài liệu blkid](https://man7.org/linux/man-pages/man8/blkid.8.html).

Lấy riêng giá trị để chuẩn bị dòng đề xuất:

```bash
fs_uuid=$(sudo blkid -p -s UUID -o value "$source_node")
printf 'UUID ext4 đã đọc: %s\n' "$fs_uuid"
```

Chỉ tiếp tục nếu lệnh thành công, có đúng một giá trị không rỗng và khớp bản nhận diện. Giữ node, serial/định danh ổ bên dưới và UUID trong ghi chú nội bộ.

Đối chiếu các filesystem nhìn thấy:

```bash
lsblk -o NAME,PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS
sudo blkid -t UUID="$fs_uuid" -o device
findmnt --source "UUID=$fs_uuid" -o SOURCE,TARGET,FSTYPE
```

Không có kết quả findmnt có thể phù hợp khi nguồn chưa mount; không phải lỗi metadata. Nếu có nhiều nguồn cùng UUID, hoặc nguồn đã mount cho tác vụ khác, dừng phần thay đổi để làm rõ.

## 6. Chuẩn bị điểm mount và bản sao cấu hình

### 6.1. Chọn một thư mục mới, không che dữ liệu đang có

Trong cùng Bash:

```bash
mount_dir='/mnt/fstab-lab'
ls -ld -- /mnt "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE
```

Đường dẫn mới có thể chưa tồn tại; ghi nhận điều đó. Nếu đã tồn tại, kiểm tra chủ quản và nội dung trước, không mặc định nó là thư mục rỗng của bài.

Với đường dẫn thật sự chưa có và không phải symlink:

```bash
sudo mkdir -- "$mount_dir"
sudo ls -la -- "$mount_dir"
```

Nếu mkdir báo đã tồn tại hoặc thư mục có tệp, chưa tiếp tục mount lên đó. Chọn/chuẩn bị lại điểm thực hành thay vì xóa hoặc di chuyển dữ liệu không được giao.

Mount một filesystem lên thư mục sẽ che nội dung cũ bên dưới trong thời gian mount, chứ không gộp hai tập tệp. Quyền ở root của filesystem đã mount cũng có thể khác quyền thư mục trống trước mount.

### 6.2. Sao lưu fstab vào thư mục riêng

```bash
backup_dir=$(mktemp -d /var/tmp/fstab-lab.XXXXXX)
printf 'Thư mục đối chiếu: %s\n' "$backup_dir"
```

Chỉ tiếp tục nếu thư mục riêng được tạo thành công:

```bash
sudo cp -a -- /etc/fstab "$backup_dir/fstab.before"
sudo diff -u -- "$backup_dir/fstab.before" /etc/fstab
```

Không có khác biệt ngay sau sao lưu là kết quả mong đợi. Diff có mã khác 0 khi có khác biệt; đọc nội dung trước khi quyết định.

Ghi đường dẫn backup_dir vì biến không tự tồn tại sau reboot hoặc ở phiên khác. Bản sao fstab không sao lưu filesystem phụ hoặc bảng phân vùng; nó chỉ giúp phục hồi cấu hình của lần sửa này.

## 7. Chọn chính sách khi nguồn có thể vắng mặt

### 7.1. Nguồn bắt buộc hay nguồn tùy chọn?

Trước khi chọn tùy chọn, trả lời câu hỏi: “Nếu filesystem này không có khi boot, hệ thống và ứng dụng nên làm gì?”

| Nhu cầu | Hướng chính sách |
|---|---|
| Dữ liệu bắt buộc cho một dịch vụ | Không mặc định cho boot/dịch vụ tiếp tục như thể mount đã có; cần phụ thuộc rõ ràng. |
| Ổ dữ liệu phụ, vắng mặt vẫn cho hệ thống dùng được | Có thể dùng nofail theo nhu cầu, đồng thời kiểm tra ứng dụng không ghi nhầm vào thư mục nền. |
| Chỉ gắn thủ công khi cần | Có thể dùng noauto; chưa coi đó là mount tự động khi boot. |
| Gắn khi truy cập | Có thể thiết kế automount, nhưng cách kiểm tra và hành vi khác với ví dụ mount trực tiếp. |

Trong bài, filesystem là dữ liệu phụ dành cho thực hành, nên dòng mẫu dùng nofail. Đây là lựa chọn theo tình huống, không phải mẹo che mọi lỗi fstab.

### 7.2. nofail không sửa lỗi UUID và không bảo đảm dữ liệu ứng dụng

Với systemd, nofail làm mount không còn là yêu cầu bắt buộc cho các target filesystem theo cách thông thường, và boot có thể tiếp tục mà không chờ mount hoàn tất. Nó không làm một UUID sai trở thành đúng và không xác nhận mount đã thành công.

Nếu một chương trình ghi vào /mnt/fstab-lab khi filesystem phụ chưa gắn, chương trình có thể ghi vào thư mục nền trên filesystem cha. Khi mount về sau, các tệp đó bị che; đây có thể là nguyên nhân “dữ liệu biến mất” hoặc root đầy bất ngờ.

Với dịch vụ cần dữ liệu bắt buộc, phải thiết kế phụ thuộc mount và hành vi thất bại phù hợp; ví dụ systemd có cơ chế RequiresMountsFor cho dịch vụ. Không thêm một bộ cấu hình dịch vụ vào bài chỉ để dùng nofail cho mọi thứ.

### 7.3. Phân biệt hai timeout

- `x-systemd.device-timeout=10s` trong dòng mẫu giới hạn thời gian systemd chờ thiết bị xuất hiện cho mục fstab đó.
- `x-systemd.mount-timeout=` giới hạn thời gian thực hiện lệnh mount theo cơ chế systemd.

Hai tùy chọn không thay nhau. Mốc 10 giây chỉ là giá trị minh họa cho thiết bị phụ trong VM; nó có thể quá ngắn cho nguồn cần thời gian xuất hiện lâu hơn.

Các tùy chọn x-systemd được generator/manager sử dụng. Một lệnh mount thủ công trực tiếp không tái tạo mọi thời hạn và phụ thuộc của boot. Định nghĩa nofail, noauto, device-timeout và mount-timeout có trong [tài liệu systemd.mount](https://www.freedesktop.org/software/systemd/man/255/systemd.mount.html).

Noauto cũng không hoàn toàn chi phối một mục có x-systemd.automount hoặc bị một unit khác kéo vào. Vì vậy, không thêm tùy chọn mà chưa xác định cơ chế thực tế.

## 8. Soạn bản nháp có thể kiểm tra trước

### 8.1. Tạo bản nháp từ đúng hiện trạng

Trong cùng phiên có backup_dir đã xác nhận:

```bash
candidate="$backup_dir/fstab.candidate"
sudo cp -a -- /etc/fstab "$candidate"
sudoedit "$candidate"
```

Giữ nguyên mọi dòng có sẵn. Thêm một comment nhận diện riêng và đúng một dòng cho bài, dùng UUID thật đã lấy.

Có thể in dòng đề xuất để chép chính xác vào trình soạn thảo:

```bash
printf 'UUID=%s %s ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2\n' "$fs_uuid" "$mount_dir"
```

Chỉ dùng đầu ra nếu fs_uuid không rỗng, đúng một UUID ext4 của nguồn đã xác nhận, và mount_dir đúng đường dẫn của bài. Dòng trong fstab phải chứa giá trị cụ thể, không chứa các tên biến.

Ví dụ cấu trúc sau khi thêm:

```fstab
# BEGIN fstab-lab: filesystem ext4 phu da duoc xac nhan
UUID=11111111-2222-3333-4444-555555555555 /mnt/fstab-lab ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2
# END fstab-lab
```

UUID trong khối này là giả định, không dùng nguyên trên máy thật. Các comment giúp tìm đúng thay đổi để hoàn tác, không có ý nghĩa đặc biệt với mount.

### 8.2. Đọc lại bản nháp và khác biệt

```bash
sudo cat "$candidate"
sudo diff -u -- "$backup_dir/fstab.before" "$candidate"
```

Khác biệt chỉ nên là các dòng của bài. Kiểm tra đặc biệt:

- Nguồn đúng UUID, không chép PARTUUID hoặc UUID LUKS.
- Điểm mount đúng và không trùng một mục có sẵn.
- Kiểu ext4 đúng metadata, không phải đoán theo phân vùng Linux.
- Tùy chọn là một trường, không bị chia bởi khoảng trắng.
- Hai trường cuối đúng kế hoạch.
- Các dòng của hệ điều hành không bị sửa, gộp hoặc cắt mất.
- Không có một mục thứ hai cùng target với nguồn khác.

Không dùng regex hoặc lệnh thay thế toàn cục để đổi mọi /dev/sd* thành UUID. Mỗi dòng cần đúng định danh của riêng lớp filesystem đó.

### 8.3. Kiểm tra bản nháp bằng findmnt

```bash
sudo findmnt --verify --verbose --tab-file "$candidate"
verify_rc=$?
printf 'Kết quả verify: %s\n' "$verify_rc"
```

findmnt kiểm tra khả năng phân tích và tính sử dụng được của bảng theo những phép kiểm tra nó thực hiện. Lệnh này không mount filesystem. Một kết quả đạt chưa chứng minh driver có thể gắn filesystem, mọi tùy chọn hợp lệ ở kernel hay nguồn xuất hiện kịp trong boot.

Nếu báo lỗi, đọc dòng và nguyên nhân trước khi tiếp tục. Một cảnh báo về nguồn không hiện diện có thể phù hợp với một ổ ngoài khác trong bảng, nhưng phải được hiểu và ghi rõ; đừng sửa các dòng không thuộc bài hoặc bỏ qua mọi cảnh báo vì đã dùng nofail.

Chức năng verify với một bảng thay thế được mô tả trong [tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

### 8.4. Phân giải UUID và xem target theo bản nháp

```bash
sudo findmnt --fstab --tab-file "$candidate" --evaluate   --target "$mount_dir" -o SOURCE,SOURCES,TARGET,FSTYPE,OPTIONS
```

Đối chiếu nguồn sau phân giải với source_node đã được nhận diện. SOURCES có thể giúp thấy nhiều nguồn nếu một định danh bị trùng và công cụ phát hiện; không chọn nguồn đầu để bỏ qua sự mơ hồ.

Chưa có kết quả hoặc sai target thì chưa cài dòng vào /etc/fstab. Nếu có native .mount unit đang quản lý cùng target, cần giải quyết nguồn cấu hình trước vì nó có thể có ưu tiên hoặc tùy chọn khác.

## 9. Cập nhật tệp thật và làm mới cấu hình systemd

### 9.1. Xác nhận tệp thật chưa có thay đổi đồng thời

Ngay trước khi áp dụng bản nháp:

```bash
sudo diff -u -- "$backup_dir/fstab.before" /etc/fstab
```

Nếu có khác biệt do người khác hoặc công cụ cấu hình đã sửa, dừng bước chép. Soạn lại bản nháp từ hiện trạng mới và đưa riêng dòng của bài vào; không ghi đè thay đổi hợp lệ của người khác.

Khi tệp hiện tại vẫn đúng bản đã sao lưu và candidate đã được kiểm tra:

```bash
sudo cp -a -- "$candidate" /etc/fstab
sudo cmp -- "$candidate" /etc/fstab
sudo findmnt --verify --verbose
```

cmp không có đầu ra và mã 0 khi khớp byte. Nếu không khớp hoặc verify lỗi, chưa tiếp tục mount/reboot. Cấu hình hiện tại cần được kiểm tra lại, không phải chỉ bản nháp.

Không cần chmod rộng cho /etc/fstab để sửa. Dùng quyền quản trị giữ đặc tính tệp phù hợp theo bản cài.

### 9.2. Nạp lại manager, không reboot

```bash
sudo systemctl daemon-reload
```

Lệnh làm mới định nghĩa và chạy lại generator theo cơ chế systemd. Nó không tự mount mục mới, không unmount mục cũ và không áp tùy chọn mới vào mọi mount đang tồn tại.

Thông báo gợi ý daemon-reload sau sửa fstab không có nghĩa mount vừa thất bại. Thực hiện bước này rồi tiếp tục kiểm tra runtime có mục tiêu.

Tài liệu fstab khuyến nghị daemon-reload trên hệ dùng systemd; mount unit từ fstab được sinh khi nạp lại manager. Không dùng daemon-reexec hoặc reboot như cách làm mới cấu hình thông thường của bài.

### 9.3. Xác định đúng tên unit được sinh

```bash
mount_unit=$(systemd-escape --path --suffix=mount "$mount_dir")
printf 'Mount unit: %s\n' "$mount_unit"
systemctl cat "$mount_unit"
```

Với /mnt/fstab-lab, tên thường có phần escape cho dấu gạch ngang. Để công cụ tính thay vì tự ghép một tên unit theo phỏng đoán.

systemctl cat cho biết định nghĩa đang được manager thấy. Đối chiếu What, Where, Type và Options với mục tiêu. Nếu một native unit ngoài dự kiến xuất hiện, không tiếp tục như thể generator chắc chắn đang điều khiển target.

Dùng path escaping đúng theo [tài liệu systemd-escape](https://www.freedesktop.org/software/systemd/man/255/systemd-escape.html). Unit được sinh từ fstab không cần enable như một service thông thường để dòng auto có hiệu lực khi boot.

## 10. Thử mount thật bằng đúng mục fstab

### 10.1. Xác nhận chưa có mount ở target

Trước khi thử:

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo ls -la -- "$mount_dir"
```

Theo điều kiện của bài, target chưa mount và thư mục nền còn rỗng. Nếu đã có mount hoặc ứng dụng đã ghi vào thư mục nền, dừng để đối chiếu; chưa chồng thêm một mount chỉ vì muốn thấy lệnh thành công.

### 10.2. Chỉ đưa target để buộc đọc fstab

```bash
sudo mount --verbose --target "$mount_dir"
mount_rc=$?
printf 'Kết quả mount: %s\n' "$mount_rc"
```

Khi chỉ cung cấp target, mount tra cấu hình fstab tương ứng. Đây là phép thử quan trọng hơn lệnh đưa cả source và target riêng, vì một lệnh mount tường minh có thể chạy thành công trong khi dòng fstab vẫn sai.

Mount thật có thể thực hiện ghi metadata hoặc phục hồi journal theo hành vi filesystem. Nó không phải kiểm tra văn bản; đó là lý do dùng filesystem thực hành tốt đã được dành riêng.

Nếu lệnh lỗi, giữ thông báo và kiểm tra lại nguồn, kiểu, tùy chọn, target cùng log kernel. Đừng format để chữa một UUID sai hoặc thêm nofail để giấu lỗi. Nofail không làm lệnh mount thành công.

Cách mount tra fstab khi chỉ có target được nêu trong [tài liệu mount](https://man7.org/linux/man-pages/man8/mount.8.html).

### 10.3. Đối chiếu đúng mountpoint, nguồn và tùy chọn

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
lsblk -o NAME,PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS
df -hT "$mount_dir"
```

Cần thấy target đúng chính xác /mnt/fstab-lab và UUID của nguồn đã chọn. SOURCE có thể được hiển thị bằng node hiện tại khác cách viết UUID trong fstab; đối chiếu danh tính thay vì đòi hai chuỗi bằng nhau.

Dùng --mountpoint để hỏi đúng mount ở đó. `findmnt --target "$mount_dir"` có thể trả filesystem cha chứa thư mục nếu mục phụ chưa mount, nên không đủ để gọi mount phụ đã đạt.

Df cũng có thể báo filesystem cha khi target chỉ là thư mục nền. Vì vậy, kết quả df có dung lượng chưa chứng minh filesystem phụ đã gắn; đọc SOURCE/TARGET và UUID cùng nhau.

Các tùy chọn được chuẩn hóa và giá trị mặc định có thể không in giống hệt chuỗi fstab. Kiểm tra hiệu lực cần thiết, chẳng hạn rw/ro, và giữ các tùy chọn systemd ở lớp cấu hình thay vì đòi chúng xuất hiện như tùy chọn kernel.

### 10.4. Không tự dùng chown/chmod làm bước mount mặc định

Root directory của ext4 được mount có quyền và chủ sở hữu của filesystem đó. Việc một tài khoản thường không ghi được chưa đồng nghĩa mount sai.

Bài kiểm tra cấu hình gắn; chưa yêu cầu đổi ownership hoặc tạo dữ liệu thử. Nếu ứng dụng cần quyền, xác định đúng thư mục trong filesystem và tài khoản theo nhiệm vụ riêng. Không chown -R một mountpoint chưa xác nhận vì có thể tác động filesystem cha hoặc cả tập dữ liệu ngoài dự kiến.

## 11. Kiểm tra đường quản lý systemd trong phiên hiện tại

Phép thử mount trực tiếp xác minh dòng fstab theo mount, nhưng chưa chạy đầy đủ phụ thuộc và cách khởi động unit của systemd. Với filesystem thực hành chưa có ứng dụng sử dụng, có thể thử thêm nhánh có mục tiêu này.

### 11.1. Gỡ mount thử sau khi xác nhận đúng nguồn

Trước khi gỡ, đọc lại:

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
```

Chỉ tiếp tục khi đây vẫn là mount thực hành đúng UUID và không có tác vụ sử dụng. Không unmount nếu bạn đã chuyển thư mục shell vào bên trong hoặc ứng dụng khác đang dùng dữ liệu.

```bash
sudo umount -- "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE
```

Không còn mục đúng mountpoint là kết quả mong đợi. Nếu umount báo busy, đọc nguyên nhân và đóng tác vụ thực hành thích hợp. Không dùng force hoặc lazy unmount để làm bài vượt qua kiểm tra.

Bước này không xóa dữ liệu và không xóa dòng fstab. Thư mục nền xuất hiện trở lại sau unmount.

### 11.2. Khởi động đúng unit, không khởi động cả target

Khi unit đã sinh đúng cấu hình và mount đã gỡ:

```bash
sudo systemctl start "$mount_unit"
systemctl status "$mount_unit" --no-pager --full
```

Lệnh start yêu cầu systemd gắn đúng mục, cùng các dependency cần thiết theo cấu hình. Không dùng restart local-fs.target hoặc khởi động lại toàn hệ thống để kiểm tra một mount mới.

Đọc lại trạng thái thực:

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
systemctl show "$mount_unit" -p What -p Where -p Type -p ActiveState -p SubState
journalctl -u "$mount_unit" -b --no-pager
```

Cần thấy đúng nguồn và trạng thái đã mount. Nếu unit fail, đọc cả journal của unit và thông báo kernel phù hợp; không reset-failed trước khi ghi nhận nguyên nhân.

Nhánh này còn có thể kéo vào việc kiểm tra filesystem theo cấu hình. Bài yêu cầu filesystem tốt dành riêng để kiểm chứng; không thử một filesystem nghi hỏng trên dữ liệu quan trọng chỉ để kiểm tra fstab.

### 11.3. Một unit active không giải quyết mọi câu hỏi

Vẫn cần kiểm tra nguồn đúng UUID, kiểu và hiệu lực tùy chọn. “Active” không xác minh dữ liệu ứng dụng, quyền của mọi tài khoản hoặc việc nguồn sẵn sàng đúng thời điểm ở lần boot sau.

Một mount được tạo trực tiếp cũng có thể xuất hiện trong systemd vì manager theo dõi trạng thái kernel. Vì vậy, chỉ nhìn unit active sau lệnh mount tay chưa chứng minh bạn đã thử start unit khi nó chưa mount.

Ghi riêng kết quả hai phép thử nếu đã làm cả hai: mount qua fstab bằng target và start unit từ trạng thái chưa mount.

## 12. Hiểu đúng mount -a và phép thử giả lập

### 12.1. mount -a là hành động thật với nhiều mục

```bash
sudo mount --all --verbose
```

Đây là dạng lệnh cần biết, nhưng **không phải bước mặc định của bài**. Nó xử lý nhiều mục thích hợp trong fstab, bỏ qua một số mục như noauto và các nguồn đã được coi là mount. Nó có thể gắn thêm nguồn ngoài phạm vi mục bạn vừa sửa.

Trên máy có mount mạng hoặc thiết bị chưa sẵn sàng, tác động và thời gian chờ có thể khác mong đợi. Chỉ dùng khi bạn thực sự muốn áp dụng toàn bộ tập mục đó và đã đọc phạm vi.

Mount -a không có nghĩa “chỉ kiểm tra cú pháp”, không tự thử swap và không nhất thiết thử lại mọi mục đang mount. Một cấu hình mới sai có thể chưa bị lộ nếu filesystem vẫn đang mount từ cấu hình cũ. Nó cũng không tự áp một bộ tùy chọn fstab mới vào mọi mount đã tồn tại.

Với bài này, thử đúng một target rồi xác minh là cách xác định rõ mục đã được kiểm tra.

### 12.2. Fake mount không chứng minh kernel chấp nhận

Một số hướng dẫn dùng mount với tùy chọn --fake để “thử”. Nó bỏ qua thao tác mount thật và có thể bỏ qua nhiều bước chuẩn bị/kiểm tra tùy phiên bản. Kết quả thành công chưa chứng minh UUID được giải đúng, driver hỗ trợ filesystem hoặc tùy chọn được kernel chấp nhận.

Dùng findmnt --verify cho bước kiểm tra bảng, rồi mount thật có mục tiêu trong môi trường thực hành. Không gọi fake mount đạt là “boot chắc chắn thành công”. Giới hạn của --fake được nêu trong [tài liệu mount](https://man7.org/linux/man-pages/man8/mount.8.html).

### 12.3. Bốn mức bằng chứng nên báo riêng

| Mức | Đã kiểm chứng | Chưa chứng minh |
|---|---|---|
| Bản nháp phân tích được | Cấu trúc và các phép kiểm tra tĩnh đã đạt. | Mount thật thành công. |
| UUID phân giải phù hợp | Nguồn hiện có và nhận diện khớp trong phạm vi đã đọc. | Nguồn xuất hiện đúng thời điểm boot. |
| Mount từ fstab thành công | Dòng mới hoạt động với mount ở điều kiện hiện tại. | Tất cả phụ thuộc systemd/boot đã được thử. |
| Start mount unit thành công | Đường quản lý unit hoạt động ở phiên hiện tại. | Toàn bộ boot tương lai và ứng dụng đều đạt. |

Các mức bổ sung cho nhau. Không bỏ kiểm tra tĩnh vì đã mount tay được, và không bỏ phép thử thật chỉ vì bản nháp không báo lỗi.

## 13. Kiểm tra trước khi cân nhắc khởi động lại

Bài không bắt buộc reboot. Nếu mục tiêu là chuẩn bị cấu hình cho một lần bảo trì sau, kết thúc sau khi đã ghi đủ bằng chứng hiện tại.

Trước một lần reboot thực sự theo kế hoạch, xác nhận:

1. Tệp thật đã được đọc lại; chỉ có thay đổi đã kiểm soát.
2. UUID thuộc đúng filesystem và chưa có trùng định danh chưa giải quyết.
3. Điểm mount tồn tại, không phải symlink ngoài dự kiến và không che dữ liệu cần dùng.
4. Findmnt verify không có lỗi chưa xử lý; các cảnh báo được giải thích.
5. Daemon-reload đã hoàn tất, unit sinh đúng nguồn và target.
6. Phép thử mount có mục tiêu đã thành công từ trạng thái chưa mount.
7. Nếu cần, start unit đã được thử và trạng thái runtime vẫn đúng.
8. Thiết bị có cách được cung cấp qua boot, không chỉ nhờ một biến hoặc ánh xạ thủ công trong shell.
9. Chính sách required/nofail/noauto và dependency ứng dụng phù hợp nhu cầu.
10. Có console hoặc đường phục hồi, cùng bản sao cấu hình và cách xác định đúng hệ thống.

Chưa reboot nếu nguồn thiếu, có thông báo kiểu/tùy chọn chưa hiểu hoặc tình trạng unit khác với mount thực tế. Một phiên SSH còn hoạt động là cơ hội sửa lỗi, không phải bằng chứng lần boot kế tiếp có đường truy cập.

Sau lần reboot được lên kế hoạch, kiểm tra lại bằng findmnt --mountpoint, UUID và unit. Không chỉ kiểm tra máy vào được màn hình đăng nhập: nofail có thể cho boot tiếp khi filesystem phụ chưa gắn.

### 13.1. Nguồn mạng và các lớp mở khóa có điều kiện khác

Nguồn iSCSI, filesystem mạng, LUKS cần mở khóa hoặc volume được nền tảng kích hoạt có thứ tự và dependency riêng. _netdev giúp systemd coi mount cần mạng trong tình huống phù hợp, nhưng không tự tạo phiên iSCSI, tài khoản mạng hoặc mở mọi nguồn mã hóa.

Không gắn _netdev vào mọi UUID để chữa timeout. Xác định lớp nào thật sự chờ và dùng cấu hình của lớp đó. Phần thực hành dùng ext4 cục bộ phụ đã sẵn sàng để tập trung vào fstab.

### 13.2. Ứng dụng cần mount phải kiểm tra đúng nguồn

Nofail có thể làm một dịch vụ chạy trước hoặc không phụ thuộc mount theo cách bạn không mong đợi. Một thư mục tồn tại cũng không có nghĩa mount đã có.

Với ứng dụng cần dữ liệu cố định, tiêu chí vận hành phải bao gồm dependency và cách xử lý khi thiếu nguồn. Chưa dùng thư mục rỗng làm tín hiệu “sẵn sàng”. Việc thiết kế dependency ứng dụng là bước riêng; báo cáo fstab nên nêu nhu cầu đó thay vì khẳng định mọi dịch vụ sẽ tự chờ.

## 14. Hoàn tác dòng thực hành

### 14.1. Dừng sử dụng và gỡ đúng mount

Nếu muốn kết thúc diễn tập, bảo đảm không có ứng dụng dùng nguồn, đối chiếu lại UUID và target. Với mount do unit thực hành quản lý:

```bash
sudo systemctl stop "$mount_unit"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
```

Không còn mount đó là kết quả mong đợi. Nếu stop thất bại hoặc có nguồn khác tại target, dừng để kiểm tra, không dùng thao tác cưỡng bức.

### 14.2. Hoàn tác riêng cấu hình của mình

Mở tệp thật và bỏ đúng khối comment/dòng của bài:

```bash
sudoedit /etc/fstab
```

Nếu không có bất kỳ thay đổi nào khác kể từ bản nháp đã áp dụng, có thể khôi phục bản sao trước sau khi đối chiếu:

```bash
sudo diff -u -- "$candidate" /etc/fstab
```

Chỉ khi tệp hiện tại vẫn đúng candidate và bạn muốn bỏ toàn bộ thay đổi của bài:

```bash
sudo cp -a -- "$backup_dir/fstab.before" /etc/fstab
```

Hai cách là lựa chọn thay thế. Nếu người khác đã sửa, hoàn tác riêng dòng của mình thay vì chép cả bản cũ. Đường dẫn backup_dir/candidate phải là đường dẫn thật đã ghi; không lấy một thư mục có tên gần giống.

Sau hoàn tác:

```bash
sudo findmnt --verify --verbose
sudo systemctl daemon-reload
findmnt --fstab --target "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE
```

Theo bài, dòng và mount đều đã được bỏ. Unit sinh riêng không còn được tạo từ mục đó ở lần nạp lại; trạng thái cũ trong manager có thể cần được diễn giải theo lịch sử, không xóa nhầm một native unit do người khác quản lý.

Xóa dòng fstab mà chưa stop/unmount không tự giải phóng mount. Ngược lại, chỉ unmount mà giữ dòng vẫn có thể làm nguồn gắn lại ở lần boot sau.

### 14.3. Dọn thư mục rỗng nếu chính bài đã tạo

Sau khi đã chắc target không mount và không còn dòng cần dùng:

```bash
sudo rmdir -- "$mount_dir"
```

Chỉ dùng nếu bạn đã tạo thư mục đó cho bài. Rmdir từ chối khi thư mục còn nội dung; không thay bằng rm -rf để ép dọn. Không xóa filesystem, dữ liệu hoặc partition nguồn khi kết thúc một bài fstab.

Giữ bản sao cấu hình/ghi nhận nếu cần đối chiếu, theo quy trình lưu trữ của môi trường.

## 15. Nếu lỗi fstab đã ảnh hưởng lần boot

Tác động có thể là chờ thiết bị, một mount/unit thất bại hoặc hệ thống vào trạng thái phục hồi, tùy mục bị lỗi và dependency. Không phải mọi lỗi boot đều do fstab; đọc nguyên thông báo và journal trước.

Một quy trình phục hồi có phạm vi:

1. Truy cập console hoặc môi trường phục hồi của đúng máy.
2. Ghi unit/UUID/target được báo lỗi.
3. Đối chiếu thiết bị và filesystem hiện được cung cấp.
4. Đọc fstab và bản ghi thay đổi; xác định đúng dòng vừa thêm.
5. Nếu chỉ dòng dữ liệu phụ của bài sai, sửa hoặc comment đúng dòng đó, giữ nguyên các mục hệ thống khác.
6. Kiểm tra lại cấu hình và tính sẵn sàng của nguồn trước khi cho hệ thống tiếp tục theo quy trình.

Nếu đang ở shell phục hồi, root filesystem có thể chỉ đọc. Cần xác định đúng hệ thống gốc và điều kiện cho phép ghi theo quy trình recovery của môi trường; không chạy remount, fsck sửa chữa hoặc chép fstab vào một root mount đoán từ tên sda.

Với Live USB, /etc/fstab của môi trường live không phải tệp của hệ điều hành cần sửa. Trước mọi thao tác, phải xác định và truy cập đúng filesystem của máy đã cài; lớp LUKS/LVM có thể cần bước riêng được hỗ trợ.

Không “chữa boot” bằng cách comment hàng loạt mọi dòng hoặc đổi UUID của filesystem để khớp một chuỗi gõ sai trong fstab. Sai nguồn trong cấu hình cần sửa cấu hình, không tạo lại nội dung dữ liệu.

## 16. Xử lý lỗi theo lớp bằng chứng

Không sửa nhiều thành phần cùng lúc. Ghi lại dòng cấu hình, thông báo nguyên văn và trạng thái hiện tại; chọn phép kiểm tra nhỏ nhất giúp phân biệt nguyên nhân.

| Hiện tượng | Cần phân biệt | Hướng xử lý có phạm vi |
|---|---|---|
| Không tìm được UUID | Gõ sai, nguồn chưa xuất hiện, hay đang lấy UUID của sai lớp. | Đối chiếu lại lsblk và blkid trên đúng nguồn đã nhận diện; chưa thay định danh của filesystem để làm khớp dòng sai. |
| Có nhiều nguồn cùng UUID | Bản sao filesystem hoặc thiết bị được cung cấp trùng định danh. | Dừng phép thử, xác định bản nào được phép dùng và xử lý định danh theo kế hoạch riêng; chưa coi đường dẫn phân vùng hiện tại là giải pháp bền vững. |
| Báo sai kiểu hoặc tùy chọn không hợp lệ | Kiểu thực tế và trường fstype; tùy chọn chung với tùy chọn riêng của driver. | Đọc kiểu từ nguồn và tài liệu filesystem. Không đổi thành một kiểu đoán hoặc thêm uid/gid vào ext4 để thử vận may. |
| Điểm mount không tồn tại | Sai đường dẫn hay chưa tạo đúng thư mục. | Đối chiếu target literal trong fstab với thư mục thực hành. Chỉ tạo thư mục mới sau khi kiểm tra phạm vi. |
| Điểm mount có sẵn nội dung | Nội dung thuộc filesystem cha và có thể bị mount che đi. | Dừng lại để xác định dữ liệu; không xóa, di chuyển hoặc mount chồng lên chỉ để hoàn thành bài. |
| Findmnt verify đạt nhưng mount thất bại | Phép kiểm tra bảng không phải phép thử đầy đủ với kernel và nguồn. | Đọc lỗi mount, journal phù hợp và kiểm tra nguồn/driver/tùy chọn; giữ kết quả verify là bằng chứng riêng. |
| Đã sửa fstab nhưng runtime vẫn như cũ | Mount đã tồn tại trước phép thử. | Xác minh nguồn hiện tại. Trong môi trường thực hành không có người dùng nguồn, gỡ đúng mount rồi thử lại; không mặc định remount sẽ áp mọi thay đổi. |
| Mount nhắc systemd đang dùng cấu hình cũ | Manager chưa nạp lại sau khi sửa fstab. | Kiểm tra tệp thật, chạy daemon-reload rồi đọc lại unit liên quan. |
| Máy boot tiếp nhưng thư mục dữ liệu không có mount | Nofail cho phép tiếp tục; ứng dụng có thể đang nhìn thư mục nền. | Dùng findmnt --mountpoint và đối chiếu UUID. Giải quyết nguồn và dependency ứng dụng trước khi cho ghi dữ liệu. |
| Mount đúng nhưng người dùng không ghi được | Mount thành công khác với quyền sở hữu/quyền truy cập bên trong ext4. | Đọc quyền trên đúng filesystem đã mount và xác định tài khoản cần dùng; thay đổi quyền là tác vụ riêng có phạm vi. |
| Umount hoặc stop báo đang bận | Shell, tiến trình hoặc hoạt động khác đang sử dụng mount. | Dừng các hoạt động đã nhận diện theo quy trình; không dùng force/lazy unmount để vượt qua phép kiểm tra an toàn của bài. |
| Lệnh systemctl không hoạt động trong container hoặc môi trường khác | Môi trường không có systemd làm system manager, hoặc không có quyền quản lý mount. | Quay lại VM Ubuntu đã chuẩn bị. Không suy kết quả ở môi trường đó thành hành vi boot của máy chủ Ubuntu. |
| Unit sinh ra khác dòng mong đợi | Có native mount unit, cấu hình khác hoặc đang đọc nhầm target. | Đọc systemctl cat và nguồn cấu hình; giải quyết xung đột trước khi tiếp tục, không xóa unit thuộc hệ thống khác. |

Khác biệt giữa tra cứu bảng, trạng thái mount thực và thao tác mount được mô tả trong [findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html) và [mount](https://man7.org/linux/man-pages/man8/mount.8.html). Quy tắc unit và tùy chọn riêng của systemd cần đối chiếu [systemd.mount](https://www.freedesktop.org/software/systemd/man/255/systemd.mount.html).

Nếu thông báo chưa đủ để kết luận, báo “chưa xác định” cùng bằng chứng. Một dòng lỗi đã được chép đầy đủ hữu ích hơn nhận định “ổ bị hỏng” khi mới chỉ thấy mount thất bại.

## 17. Báo cáo thực hành có thể kiểm chứng

Báo cáo nên đủ để một người khác phân biệt điều bạn đã quan sát với điều chưa thử. Không cần chép toàn bộ đầu ra của máy vào bài nộp; chọn phần chứng minh trực tiếp và che thông tin riêng nếu cần chia sẻ.

Mẫu ghi nhận:

```text
Môi trường:
- Phiên bản Ubuntu và môi trường VM:
- Quyền truy cập console/phục hồi:
- Nguồn ext4 phụ đã được nhận diện bằng:

Cấu hình:
- Đường dẫn bản sao fstab:
- UUID filesystem và kiểu:
- Target:
- Dòng fstab cuối cùng:
- Lý do chọn required hoặc nofail:

Bằng chứng:
- Khác biệt so với fstab trước:
- Findmnt verify: mã thoát, cảnh báo và cách giải thích:
- Kết quả phân giải UUID; đã kiểm tra trùng bằng cách nào:
- Daemon-reload và nội dung mount unit:
- Trạng thái target trước phép thử:
- Mount từ fstab: lệnh, mã thoát và lỗi nếu có:
- Runtime: source, target, fstype, UUID, options:
- Start unit: đã thử/chưa thử, kết quả:
- Reboot: đã thử/chưa thử:

Kết thúc:
- Giữ cấu hình hay đã hoàn tác:
- Target hiện còn mount hay không:
- Kiểm tra sau hoàn tác nếu áp dụng:
- Giới hạn hoặc vấn đề chưa giải quyết:
```

Ví dụ cách diễn đạt bằng chứng:

> Bản nháp được kiểm tra không có lỗi chưa giải quyết. Target được xác nhận chưa mount trước phép thử. Mount theo target từ fstab thành công; runtime cho thấy ext4 với UUID đã đối chiếu. Mount unit đã được đọc lại sau daemon-reload. Chưa thực hiện reboot, nên chưa có bằng chứng nguồn xuất hiện đúng lúc trong một lần khởi động mới.

Chỉ ghi câu trên khi đúng với việc bạn đã thực hiện. Nếu chưa start unit, ghi rõ “chưa thử”; nếu đã hoàn tác, báo trạng thái cuối thay vì để người đọc hiểu rằng cấu hình vẫn được giữ.

## 18. Bài tập tự thực hiện

Các câu sau dùng dữ kiện giả định để phân tích. Không chép UUID hoặc đường dẫn của đề vào máy thật.

1. Cho dòng:

   ```fstab
   UUID=11111111-2222-3333-4444-555555555555 /mnt/fstab-lab ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2
   ```

   Gọi tên sáu trường và giải thích vì sao dòng có sáu trường dù options chứa dấu phẩy.

2. Bạn thấy ba định danh: UUID của phân vùng chứa LUKS, UUID của ext4 bên trong nguồn đã mở khóa và PARTUUID. Định danh nào phù hợp với trường nguồn của mount ext4 trong bài? Vì sao không thay thế tùy ý?

3. Target dự kiến là thư mục có tên `/mnt/du lieu`. Dòng fstab phải biểu diễn phần khoảng trắng thế nào? Viết `"$mount_dir"` trong fstab có làm shell tự điền biến không?

4. Một ổ dữ liệu phụ được phép vắng mặt khi boot, nhưng một ứng dụng phải có dữ liệu từ ổ đó mới được chạy. Chỉ thêm nofail có đáp ứng cả hai yêu cầu không? Nêu hai phần cần thiết kế riêng.

5. UUID sai và tùy chọn x-systemd.device-timeout=10s được thêm vào. Sau 10 giây nguồn có trở nên đúng không? Timeout này có cùng nghĩa với thời gian thực hiện thao tác mount không?

6. Bạn sửa tùy chọn trong fstab khi target đang mount. Sau đó mount -a trả mã 0. Vì sao chưa đủ để kết luận dòng mới hoạt động? Nêu phép thử trong phạm vi bài khi có thể dừng sử dụng nguồn.

7. Findmnt --target với đường dẫn bên trong /mnt/fstab-lab trả về filesystem gốc. Điều đó có chứng minh dòng mới đã mount không? Bạn cần kiểm tra điểm nào và đối chiếu thêm thuộc tính nào?

8. Findmnt verify thành công, sau đó mount --fake cũng thành công. Còn thiếu loại bằng chứng nào trước khi nói rằng dòng có thể mount ở phiên hiện tại?

9. Sau khi áp dụng candidate, một quản trị viên khác thêm một dòng hợp lệ vào fstab. Bạn muốn bỏ thay đổi của bài. Có nên chép fstab.before đè lên tệp thật không? Chọn cách hoàn tác.

10. Nguồn thử được cung cấp bằng ánh xạ loop do bạn tự tạo trong phiên shell. Mount theo UUID hoạt động. Vì sao chưa thể kết luận nguồn sẽ được gắn sau reboot?

11. Bạn sửa fstab và chạy daemon-reload, nhưng systemctl cat cho thấy cấu hình từ một native mount unit có nguồn khác. Nên tiếp tục start để “xem có được không” hay dừng? Giải thích.

12. Bạn đã bỏ dòng trong fstab nhưng findmnt --mountpoint vẫn thấy mount. Đây có phải bằng chứng thao tác sửa tệp không có tác dụng không? Tách hai trạng thái cần xử lý.

## 19. Gợi ý tự đối chiếu

1. Nguồn là UUID; điểm mount là /mnt/fstab-lab; kiểu là ext4; trường options gồm defaults, nofail và x-systemd.device-timeout=10s; dump là 0; pass là 2 theo tình huống ext4 phụ của bài. Dấu phẩy phân tách các tùy chọn bên trong trường thứ tư, không tạo thêm trường fstab.

2. Dùng UUID của filesystem ext4 cần mount, lấy từ đúng nguồn sau lớp mở khóa. UUID của container LUKS nhận diện lớp mã hóa; PARTUUID nhận diện phân vùng. Nguồn bên trong còn cần được cung cấp đúng trước khi mount; chỉ biết UUID ext4 không tự mở khóa container.

3. Biểu diễn target là `/mnt/du\040lieu`. Fstab không phải script shell; `"$mount_dir"` không được shell mở rộng thành đường dẫn. Dấu ngoặc kép cũng không thay thế yêu cầu escape khoảng trắng của định dạng fstab. Quy tắc này được mô tả trong [fstab](https://man7.org/linux/man-pages/man5/fstab.5.html).

4. Nofail có thể đáp ứng chính sách cho phép boot tiếp khi mount phụ thất bại. Nó không tự tạo dependency và điều kiện dữ liệu cho ứng dụng. Cần thiết kế hành vi boot của mount và điều kiện khởi động/xử lý thiếu nguồn của ứng dụng; ứng dụng không được coi thư mục nền là dữ liệu đã sẵn sàng.

5. Timeout chỉ giới hạn việc chờ thiết bị theo cơ chế tương ứng của systemd, không sửa UUID. Thời gian chờ thiết bị khác thời gian chạy thao tác mount; phải đọc đúng loại timeout. Một kết quả thất bại nhanh hơn vẫn là thất bại cần xử lý.

6. Mount -a thường bỏ qua filesystem đã mount, nên có thể không thử cấu hình mới của mục đó. Sau khi xác nhận đúng nguồn và không có hoạt động sử dụng, gỡ đúng mount rồi chạy mount theo target để đọc dòng fstab. Sau đó kiểm tra runtime. Không unmount dữ liệu đang phục vụ chỉ để lấy một kết quả kiểm tra.

7. Chưa chứng minh mount mới. --target có thể tìm filesystem chứa đường dẫn, kể cả filesystem cha. Kiểm tra --mountpoint với chính target, rồi đối chiếu source, UUID, fstype và options với cấu hình đã dự kiến. Kết quả của df cũng cần được hiểu theo nguồn thật mà nó báo.

8. Còn thiếu phép mount thật có mục tiêu và bằng chứng runtime. Verify kiểm tra bảng; fake không thực hiện thao tác mount thật. Thử qua unit bổ sung bằng chứng đường quản lý systemd nhưng vẫn không thay thế phép thử một lần boot tương lai.

9. Không chép cả bản sao cũ vì sẽ làm mất thay đổi của người khác. Đối chiếu và bỏ riêng khối/dòng của bài bằng trình soạn thảo, giữ các mục hợp lệ khác; sau đó verify, daemon-reload và kiểm tra runtime theo mục tiêu hoàn tác.

10. UUID nhận diện filesystem khi nguồn tồn tại, không tự tạo lại ánh xạ loop. Phải có cơ chế cung cấp nguồn qua boot nếu muốn sử dụng bền vững; đây là điều kiện ngoài thành công mount hiện tại. Bài khuyến khích ổ/volume phụ đã được VM cung cấp ổn định.

11. Dừng để xác định xung đột và quyền sở hữu cấu hình. Native mount unit có thể được ưu tiên so với mục fstab tương ứng, nên start có thể không thử dòng bạn vừa sửa. Đọc nguồn unit và xử lý đúng cấu hình có thẩm quyền trước, không xóa hoặc ghi đè unit một cách đoán mò.

12. Sửa fstab thay đổi cấu hình mong muốn, không tự unmount trạng thái runtime. Muốn hoàn tác đầy đủ cần xử lý cả dòng cấu hình lẫn mount hiện tại, theo đúng thứ tự và sau khi xác nhận nguồn không còn được sử dụng. Ngược lại, chỉ unmount không loại bỏ cấu hình cho lần boot sau.

## 20. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể giải thích và chứng minh các điểm sau:

- Nhận diện đúng filesystem phụ, UUID và lớp thiết bị; không chọn nguồn chỉ dựa vào tên sdb1.
- Đọc được sáu trường và chọn tùy chọn, dump/pass phù hợp tình huống.
- Tạo bản sao có thể tìm lại, sửa bản nháp và chỉ áp dụng thay đổi đã đối chiếu.
- Phân biệt kiểm tra bảng, phân giải nguồn, mount thật, start unit và kiểm tra sau boot.
- Xác minh mount đúng target và đúng filesystem, kể cả khi lệnh trước trả mã thành công.
- Hiểu nofail cho phép điều gì, đồng thời nhận diện nguy cơ ghi vào thư mục nền khi thiếu mount.
- Có thể bỏ riêng thay đổi của mình, bảo toàn thay đổi đồng thời và kiểm tra trạng thái cuối.
- Báo rõ việc chưa thử, đặc biệt là reboot và tính sẵn sàng của nguồn sau reboot.

Không cần khởi động lại để hoàn thành diễn tập này. Kết quả cần đạt là một cấu hình có căn cứ, bằng chứng rõ ràng về điều đã thử và một cách hoàn tác có thể thực hiện.
