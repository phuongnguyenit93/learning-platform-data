# Cấu hình mở khóa đĩa và kết hợp /etc/crypttab với fstab

## 1. Mục tiêu và phạm vi

Một phân vùng LUKS xuất hiện trong `lsblk` chưa có nghĩa là hệ thống có thể sử dụng các tệp bên trong. Máy cần tìm đúng vùng chứa đã mã hóa, có phương thức mở khóa phù hợp, tạo thiết bị giải mã rồi gắn hệ thống tệp tại đúng thư mục. `/etc/crypttab` và `/etc/fstab` mô tả hai công đoạn khác nhau trong chuỗi đó.

Sau bài này, bạn có thể:

- Phân biệt UUID của vùng chứa LUKS, tên mapper và UUID của hệ thống tệp bên trong.
- Đọc, giải thích và dự thảo một cặp cấu hình `crypttab`–`fstab` cho đĩa dữ liệu.
- Chọn chính sách mở thủ công, bắt buộc khi khởi động hoặc tùy chọn khi khởi động.
- Phân biệt cấu hình được xử lý sau khi có hệ thống gốc với cấu hình cần cho giai đoạn initramfs.
- Kiểm chứng riêng trạng thái mở khóa và trạng thái mount, chẩn đoán theo từng lớp và thu hồi đúng thứ tự.

Môi trường học tập là Ubuntu dùng systemd, phù hợp với quản trị máy trạm và máy chủ Linux. Ví dụ chính dùng một vùng chứa LUKS đã có sẵn, bên trong chứa trực tiếp hệ thống tệp ext4. Bài không thực hiện tạo vùng mã hóa, định dạng filesystem, thêm/xóa khóa, thay đổi mã hóa hoặc sửa cấu hình đĩa gốc.

Phần thực hành bắt buộc chỉ quan sát và soạn bản nháp. Phần thử cấu hình đang chạy là tùy chọn, dành riêng cho máy ảo có đĩa dữ liệu thử đã chuẩn bị. Nếu chưa có đĩa như vậy, hoàn thành bản nháp và bài tập trên giấy; không chọn một đĩa đang có để định dạng làm vật thay thế.

## 2. Từ vùng chứa mã hóa đến thư mục chứa tệp

### 2.1. Ba định danh nằm ở ba lớp

Xét cấu trúc minh họa:

~~~text
Phân vùng của đĩa dữ liệu
  TYPE=crypto_LUKS
  UUID=LUKS_A
        │ mở khóa bằng passphrase/khóa hợp lệ
        ▼
/dev/mapper/labvault
  TYPE=ext4
  UUID=FS_B
        │ mount
        ▼
/srv/lab-vault
  các thư mục và tệp của ứng dụng
~~~

`LUKS_A` và `FS_B` là ký hiệu học tập, không phải UUID để chép vào máy. Chúng thuộc hai đối tượng khác nhau.

| Thành phần | Vai trò | Nơi sử dụng trong ví dụ |
|---|---|---|
| UUID của LUKS | Nhận diện vùng chứa mã hóa ở bên ngoài | Trường nguồn của `crypttab` |
| `labvault` | Tên mapping do người quản trị chọn | Trường đầu của `crypttab` |
| `/dev/mapper/labvault` | Thiết bị khối cung cấp nội dung đã giải mã | Nguồn mount trong `fstab` |
| UUID của ext4 bên trong | Nhận diện filesystem sau khi đã mở khóa | Có thể dùng làm nguồn của `fstab` |
| `/srv/lab-vault` | Điểm gắn filesystem | Trường thứ hai của `fstab` |

Tên `labvault` không phải mật khẩu, UUID hay nhãn filesystem. Nó là tên mapping cục bộ. Nếu đổi tên đó trong `crypttab` nhưng `fstab` vẫn trỏ đến tên cũ, hai cấu hình không còn nối với nhau.

Việc dùng UUID giúp tránh phụ thuộc vào thứ tự nhận đĩa như `/dev/sdb1`. Tuy vậy, UUID vẫn phải được đối chiếu với đúng thiết bị. Máy ảo nhân bản hoặc bản sao đĩa có thể mang cùng định danh; đừng kết luận “đúng đĩa” chỉ từ một dòng UUID khi có nhiều bản sao cùng được gắn vào máy.

### 2.2. Mở khóa, mount, unmount và đóng mapping

Bốn thao tác tương ứng với bốn thay đổi trạng thái:

| Thao tác | Trạng thái sau thao tác | Điều chưa được bảo đảm |
|---|---|---|
| Mở khóa LUKS | Có thiết bị mapper giải mã | Filesystem chưa nhất thiết được mount |
| Mount filesystem | Tệp xuất hiện dưới điểm gắn | Volume chưa tự có cấu hình cho lần khởi động sau |
| Unmount filesystem | Điểm gắn không còn chứa filesystem đó | Mapping có thể vẫn đang mở |
| Đóng mapping | Thiết bị giải mã được thu hồi | Dữ liệu mã hóa trên đĩa vẫn tồn tại |

Không cần mount để biết mapping đã mở. Ngược lại, nhìn thấy thư mục `/srv/lab-vault` không chứng minh đĩa đã được mount: thư mục có thể chỉ là một thư mục bình thường trên filesystem gốc.

`cryptsetup status labvault` báo trạng thái mapping; nó không phải lệnh kiểm tra mount. Tài liệu [cryptsetup-status](https://man7.org/linux/man-pages/man8/cryptsetup-status.8.html) mô tả thao tác này là báo trạng thái của mapping đã chỉ định. Kiểm tra mount bằng công cụ riêng, chẳng hạn `findmnt --mountpoint /srv/lab-vault`.

### 2.3. Khi có LVM, chuỗi có thêm một lớp

Không phải mọi mapper sau mở khóa đều chứa ext4.

~~~text
LVM đặt bên trong LUKS:
phân vùng LUKS → mapper giải mã → LVM PV → VG/LV → filesystem → mount

LUKS đặt bên trong một LV:
LVM PV → VG/LV chứa LUKS → mapper giải mã → filesystem → mount
~~~

Ở trường hợp đầu, thiết bị giải mã có thể được nhận diện là `LVM2_member`. Bạn phải đi tiếp tới LV chứa filesystem; không mount trực tiếp PV như ext4. Ở trường hợp sau, nguồn `crypttab` phải là LV chứa LUKS, đồng thời LV đó phải sẵn sàng trước khi mở khóa.

Câu hỏi cần trả lời luôn là: “Thiết bị nào chứa header LUKS, và thiết bị nào chứa filesystem cuối cùng?”. Chỉ sao chép cặp cấu hình của ví dụ đơn giản khi topology thực sự tương ứng.

## 3. Đọc một dòng /etc/crypttab

### 3.1. Bốn trường nên được viết tường minh

Dạng dùng trong bài:

~~~text
tên_mapping    nguồn_mã_hóa    nguồn_khóa    tùy_chọn
~~~

Ví dụ học tập cho đĩa dữ liệu:

~~~text
# Mẫu minh họa; phải thay UUID_LUKS_DA_XAC_MINH bằng giá trị thực.
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks
~~~

| Trường | Giá trị minh họa | Cách hiểu |
|---|---|---|
| Tên mapping | `labvault` | Khi mở thành công, tạo `/dev/mapper/labvault` |
| Nguồn mã hóa | `UUID=UUID_LUKS_DA_XAC_MINH` | Chọn vùng chứa LUKS đã xác minh |
| Nguồn khóa | `none` | Không chỉ định một đường dẫn keyfile tại trường này |
| Tùy chọn | `luks` | Yêu cầu xử lý ở chế độ LUKS |

Các trường được tách bằng khoảng trắng; các tùy chọn trong trường cuối được tách bằng dấu phẩy. Không đặt toàn bộ dòng trong dấu ngoặc kép, không thêm cột điểm gắn vào `crypttab`. Tên mapping ở ví dụ chỉ dùng chữ thường để tránh phải xử lý tên unit đã escape.

Cú pháp và tùy chọn phụ thuộc chương trình đọc tệp. Hãy đối chiếu [crypttab của systemd](https://www.freedesktop.org/software/systemd/man/latest/crypttab.html) với phiên bản cài trên máy, thay vì coi mọi tùy chọn tìm thấy trên mạng đều dùng được ở mọi giai đoạn khởi động.

### 3.2. Vì sao ghi luks?

Nguồn của ví dụ phải được nhận diện là LUKS trước khi thêm cấu hình. Tùy chọn `luks` thể hiện rõ loại đối tượng dự kiến và tránh thiết kế mơ hồ với plain dm-crypt.

Nó không biến thiết bị chưa mã hóa thành LUKS, không tạo header, không chuyển nội dung sẵn có sang mã hóa và không chữa một nguồn bị chọn nhầm. Nếu nguồn không có cấu trúc dự kiến, dừng để xác minh thiết bị; không bổ sung lệnh định dạng.

### 3.3. none không có nghĩa là bỏ qua xác thực

Trong thực hành đơn giản, giả định volume dùng passphrase đã biết, không cấu hình token, không có keyfile tự tìm theo tên mapping và không có cơ chế mở khóa tùy biến. Khi cần xác thực, bạn nhập passphrase qua cơ chế hỏi mật khẩu của hệ thống.

Trên hệ thống thực, `none` không bảo đảm mỗi lần đều xuất hiện một lời nhắc nhập tay. systemd có thể tìm keyfile theo quy ước, dùng token hoặc dùng thông tin được lưu đệm, tùy phiên bản và cấu hình. Không xuất hiện lời nhắc vì thế chưa chứng minh volume “không có mật khẩu”. Cơ chế lấy khóa được mô tả trong [systemd-cryptsetup](https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptsetup@.service.html).

Phân biệt:

- `none` ở cột thứ ba là một giá trị cấu hình, không phải một passphrase mẫu.
- Passphrase đăng nhập Ubuntu và passphrase LUKS có thể khác nhau.
- Một volume có nhiều phương thức mở khóa không có nghĩa mọi phương thức đều đang hoạt động ở initramfs lẫn hệ thống chính.
- Thêm một dòng `crypttab` không đăng ký passphrase, token hoặc keyfile vào LUKS.

Không đặt passphrase trực tiếp trong lệnh shell, lịch sử terminal, bản nháp, ảnh chụp hoặc báo cáo bài tập.

### 3.4. Nếu dùng keyfile

Một đường dẫn ở trường thứ ba có thể trỏ tới keyfile, ví dụ về mặt cấu trúc:

~~~text
# Chỉ giải thích cấu trúc; bài thực hành không tạo hoặc đăng ký khóa.
labvault UUID=UUID_LUKS_DA_XAC_MINH /root/keys/labvault.key luks
~~~

Để cách này hoạt động, nội dung khóa phải được LUKS chấp nhận, tệp phải tồn tại và chương trình mở khóa phải đọc được nó đúng lúc. Tạo một tệp ngẫu nhiên rồi ghi tên tệp vào `crypttab` không tự làm tệp đó trở thành khóa hợp lệ.

“Cùng nội dung nhìn thấy trong trình soạn thảo” chưa chắc là cùng chuỗi byte: ký tự xuống dòng, cách tạo tệp hoặc cắt bớt nội dung có thể làm khóa khác đi. Không kiểm tra bằng cách in keyfile ra terminal. Bài này không cung cấp lệnh tạo khóa hay thay đổi keyslot.

Vị trí khóa còn quyết định khả năng khởi động:

~~~text
Muốn mở volume A
  → phải đọc khóa từ /srv/A/key
  → /srv/A chỉ có sau khi mở và mount volume A
  → phụ thuộc vòng, không có bước khởi đầu
~~~

Nếu khóa nằm trên filesystem gốc đã sẵn sàng, đĩa dữ liệu thứ cấp có thể dùng nó sau giai đoạn đó. Nếu chính filesystem gốc cần khóa ấy để mở, cách bố trí phải khác và phải được thiết kế cho initramfs.

Quyền truy cập chặt giúp hạn chế người dùng thường trên hệ thống đang chạy. Nó không bảo vệ keyfile khỏi người có thể tháo và đọc một đĩa không mã hóa. Nếu kẻ lấy đĩa cũng lấy được khóa lưu rõ trên cùng đĩa, mô hình bảo vệ đã thay đổi.

### 3.5. Không thay khóa bền vững bằng dữ liệu ngẫu nhiên mỗi lần mở

LUKS chứa dữ liệu cần giữ lại phải có phương thức mở khóa lặp lại được. `/dev/urandom` không phải keyfile thay thế cho một volume dữ liệu LUKS bền vững.

Một số thiết kế swap dùng plain dm-crypt và khóa ngẫu nhiên cho mỗi phiên. Đó là mục đích và định dạng khác, không thể sao chép sang đĩa tài liệu. Tài liệu [crypttab của gói cryptsetup trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/crypttab.5.html) cũng phân biệt yêu cầu khóa bền vững của LUKS.

## 4. Đọc dòng fstab tương ứng

### 4.1. Sáu trường của filesystem mount

Với topology ext4 trực tiếp trong LUKS:

~~~text
/dev/mapper/labvault /srv/lab-vault ext4 defaults,nodev,nosuid 0 2
~~~

| Trường | Ý nghĩa trong ví dụ |
|---|---|
| `/dev/mapper/labvault` | Thiết bị chứa filesystem sau khi mở khóa |
| `/srv/lab-vault` | Điểm gắn |
| `ext4` | Loại filesystem đã xác minh |
| `defaults,nodev,nosuid` | Tùy chọn mount |
| `0` | Không chọn cho cơ chế dump truyền thống |
| `2` | Giá trị kiểm tra filesystem dành cho filesystem không phải root trong ví dụ ext4 |

`nodev` và `nosuid` là lựa chọn cho vùng dữ liệu của ví dụ: không diễn giải tệp đặc biệt thiết bị và không áp dụng đặc quyền set-user-ID/set-group-ID theo cách thông thường trên mount này. Chúng không thay thế quyền sở hữu, ACL hoặc phân quyền ứng dụng; cũng không tạo khả năng mã hóa.

Không chép `ext4` hay trường kiểm tra cuối sang XFS, Btrfs, swap hoặc một topology khác mà chưa xem yêu cầu tương ứng. Sáu trường và cách dùng UUID được mô tả trong [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).

### 4.2. Ghép hai tệp bằng tên mapper

~~~text
/etc/crypttab:
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks

/etc/fstab:
/dev/mapper/labvault /srv/lab-vault ext4 defaults,nodev,nosuid 0 2
~~~

Đọc cặp trên thành một câu:

> Tìm vùng chứa LUKS đã xác minh, mở nó dưới tên labvault, rồi gắn filesystem ext4 từ thiết bị mapper đó vào /srv/lab-vault.

Đường dẫn mapper trực tiếp làm mối nối này dễ nhìn trong bài học. Tuyệt đối không dùng UUID LUKS ở nguồn của dòng `fstab` với loại `ext4`: thiết bị bên ngoài chứa dữ liệu mã hóa, chưa phải ext4 để mount.

### 4.3. Dùng UUID filesystem bên trong là một lựa chọn khác

Sau khi mở đúng volume và đọc được UUID bên trong, nguồn `fstab` có thể có dạng:

~~~text
UUID=UUID_FILESYSTEM_BEN_TRONG /srv/lab-vault ext4 defaults,nodev,nosuid 0 2
~~~

Hai UUID không đổi vai cho nhau:

~~~text
crypttab: UUID của lớp LUKS bên ngoài
fstab:    UUID của filesystem bên trong, nếu chọn cách định danh này
~~~

Nếu dùng UUID filesystem, vẫn phải bảo đảm quá trình mở khóa được kéo vào đúng lúc. Đặc biệt, đừng giả định một mount theo UUID bên trong sẽ tự tìm ra mọi cấu hình crypto có `noauto`. Bài thực hành giữ nguồn `/dev/mapper/labvault` để có một mối nối tường minh, dễ kiểm chứng.

### 4.4. Thư mục điểm gắn cần được chọn có chủ đích

Mount phủ filesystem lên một thư mục; nó không tự nhập các tệp đang có trong thư mục nền vào đĩa mã hóa. Khi unmount, các tệp nền ấy lại có thể xuất hiện.

Chọn điểm gắn mới, rỗng và chưa có người dùng hoặc dịch vụ sử dụng. Một thư mục đã tồn tại có thể thuộc cấu hình khác. Đừng tự xóa nội dung để “làm rỗng” nó.

Với máy chủ, ứng dụng ghi vào `/srv/lab-vault` trước khi đĩa được mount có thể tạo dữ liệu trên filesystem gốc. Vì vậy, “máy vẫn boot được” và “dữ liệu ứng dụng nằm trên volume mã hóa” là hai tiêu chí khác nhau.

## 5. Chọn chính sách khởi động cho cả hai lớp

### 5.1. Bắt buộc, tùy chọn và mở theo yêu cầu

Chính sách cần phản ánh vai trò dữ liệu, khả năng cung cấp khóa và hành vi ứng dụng khi thiếu đĩa.

| Chính sách | crypttab, ở mức thiết kế | fstab, ở mức thiết kế | Câu hỏi vận hành |
|---|---|---|---|
| Đĩa cần thiết khi boot | `luks` | Mount tự động, không `nofail` | Ai cung cấp passphrase và xử lý lỗi qua console? |
| Đĩa dữ liệu tùy chọn khi boot | `luks,nofail` | Có `nofail` | Ứng dụng có dừng nếu đĩa vắng mặt không? |
| Chỉ mở khi chủ động yêu cầu | `luks,noauto` | Có `noauto` | Thành phần nào sẽ mở và mount khi cần? |

Đây là các mẫu để phân tích, không phải bộ tùy chọn đầy đủ cho mọi máy. `nofail` không tạo một đường mở khóa tự động, không xóa lời nhắc mật khẩu và không sửa mọi dependency khác.

Theo ngữ nghĩa systemd, `noauto` bỏ việc kéo thiết bị vào từ `cryptsetup.target`, nhưng một dependency khác vẫn có thể yêu cầu nó. `nofail` làm mềm yêu cầu của target, còn mount hoặc dịch vụ phụ thuộc có thể vẫn thất bại. Với đĩa tùy chọn, phải xét cả lớp mount. Xem các mục tương ứng trong [crypttab của systemd](https://www.freedesktop.org/software/systemd/man/latest/crypttab.html#noauto).

### 5.2. Ví dụ noauto ở cả hai tệp

~~~text
# crypttab
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks,noauto

# fstab
/dev/mapper/labvault /mnt/lab-vault ext4 noauto,nodev,nosuid 0 2
~~~

`noauto` không cấm quản trị viên bắt đầu một unit hoặc thực hiện mount đích danh. Nó giúp phần thực hành không tự động tham gia khởi động thông thường. Nếu một dịch vụ khác yêu cầu mount này, dependency đó vẫn phải được kiểm tra.

Một cấu hình dễ hiểu nhầm là:

~~~text
# Mẫu để tìm lỗi, không áp dụng:
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks,noauto
/dev/mapper/labvault /mnt/lab-vault ext4 defaults 0 2
~~~

Dòng thứ nhất muốn mở theo yêu cầu, dòng thứ hai lại yêu cầu mount tự động. Không thể nhìn `noauto` riêng lẻ rồi kết luận chắc chắn “boot sẽ không yêu cầu mở volume”.

### 5.3. Ví dụ nofail ở cả hai tệp

Một cặp cho đĩa phụ tùy chọn, chỉ xét trên giấy:

~~~text
# crypttab
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks,nofail

# fstab
/dev/mapper/labvault /srv/lab-vault ext4 defaults,nodev,nosuid,nofail 0 2
~~~

Hệ thống vẫn có thể thử mở khóa. Nếu cần nhập passphrase, `nofail` không tự cung cấp nó. Các thiết bị khác, chương trình hỏi khóa hoặc dịch vụ phụ thuộc vẫn có quy tắc chờ riêng; không diễn giải `nofail` thành “không bao giờ chờ”.

Một dịch vụ sao lưu hoặc cơ sở dữ liệu bắt buộc phải có volume cần một điều kiện mount rõ ràng trong thiết kế dịch vụ, chẳng hạn dependency phù hợp tới điểm gắn. Cấu hình cho hệ điều hành tiếp tục boot khi thiếu đĩa không đồng thời cho phép ứng dụng ghi vào thư mục nền. Việc cài dependency của ứng dụng nằm ngoài lab này, nhưng phải được đưa vào kế hoạch triển khai thật.

### 5.4. Timeout phải được đặt đúng lớp

Có ít nhất ba loại chờ khác nhau:

1. Chờ thiết bị khối xuất hiện.
2. Chờ phương thức lấy khóa hoặc người nhập passphrase.
3. Chờ thao tác mount hoặc dịch vụ sử dụng dữ liệu hoàn thành.

Một tùy chọn dạng `x-systemd.device-timeout=` nhắm tới chờ thiết bị trong ngữ cảnh được hỗ trợ; nó không đồng nghĩa giới hạn toàn bộ quá trình nhập passphrase. Các tùy chọn timeout, số lần thử và tiền tố `x-systemd.` phải tra theo đúng tệp, consumer và phiên bản.

Không giảm hàng loạt timeout để che một UUID sai. Trước tiên xác định hệ thống đang chờ “thiết bị”, “khóa” hay “filesystem”.

## 6. systemd, initramfs và hai thời điểm xử lý cấu hình

### 6.1. Trên hệ thống chính

Ở Ubuntu dùng systemd, generator chuyển nội dung `crypttab` thành các unit tương ứng. Ví dụ tên đơn giản `labvault` dẫn tới unit:

~~~text
systemd-cryptsetup@labvault.service
~~~

Sau khi sửa cấu hình, `systemctl daemon-reload` yêu cầu bộ quản lý hệ thống nạp lại cấu hình và chạy lại generator. Nó không tự thực hiện mọi thao tác mở khóa hoặc mount mới.

Cơ chế tạo unit ở đầu quá trình boot và khi reload được mô tả trong [systemd-cryptsetup-generator](https://www.freedesktop.org/software/systemd/man/latest/systemd-cryptsetup-generator.html). Khi cần điều tra, đọc unit được sinh; không sửa tệp dưới `/run/systemd/generator*` vì đó là kết quả sinh tạm thời.

Không dùng `systemctl enable` để “lưu” một generated unit. Nguồn cấu hình của bài là `/etc/crypttab` và `/etc/fstab`. Nếu unit sinh ra không đúng, sửa và kiểm tra nguồn cấu hình.

### 6.2. Đĩa gốc cần mở trước khi có hệ thống chính

Một đĩa dữ liệu dưới `/srv` thường có thể mở sau khi filesystem gốc đã sẵn sàng. Đĩa chứa `/` thì cần được giải mã sớm hơn: nếu chờ đến lúc đọc công cụ và khóa nằm trong chính đĩa gốc, hệ thống không thể tới được bước đó.

Initramfs cung cấp môi trường sớm với một tập công cụ, module và cấu hình được đóng gói. Bản `crypttab` trên đĩa hiện tại và bản thông tin đã được đóng gói trong image khởi động có thể không trùng nhau.

Vì vậy:

- `daemon-reload` áp dụng cho systemd đang chạy; nó không xây dựng lại initramfs.
- Xây dựng lại initramfs không mở một volume ngay trong phiên hiện tại.
- Mở/mount thành công ở runtime chưa chứng minh máy sẽ mở được root ở lần boot sau.
- Một keyfile đọc được trong phiên hiện tại có thể chưa tồn tại tại thời điểm initramfs cần nó.

### 6.3. Không trộn tùy chọn của các consumer

Ubuntu có thể có các đường tích hợp khác nhau theo phiên bản và cách cài đặt. Trang man `crypttab` từ gói cryptsetup mô tả triển khai Debian cho script initramfs/SysV; systemd có triển khai riêng. Các mục như `initramfs` hoặc `keyscript=` của wrapper Debian không phải tùy chọn chung cho systemd. Xem phần “On different crypttab formats” trong [tài liệu Ubuntu crypttab](https://manpages.ubuntu.com/manpages/noble/man5/crypttab.5.html).

Ví dụ về hai câu hỏi khác nhau:

| Câu hỏi | Phạm vi cần xem |
|---|---|
| Vì sao unit mở đĩa dữ liệu không xuất hiện sau reload? | systemd generator, cấu hình đang chạy, cú pháp/định danh |
| Vì sao máy boot vẫn dùng cơ chế mở root cũ? | Công cụ tạo initramfs, hook/module, image được boot và cấu hình sớm |

Một hướng dẫn của Ubuntu về TPM/Clevis nêu rõ nó dành cho hệ thống dùng dracut và phân biệt đĩa gốc với đĩa dữ liệu mở muộn bằng systemd. Điều này minh họa vì sao phải xác định đường tích hợp thực tế, không suy ra từ tên “Ubuntu”. Xem [TPM-based LUKS decryption with Clevis](https://ubuntu.com/server/docs/how-to/security/tpm-backed-luks-decryption-with-clevis/).

Trong triển khai thực, máy dùng initramfs-tools có quy trình tương ứng với `update-initramfs`; máy dùng dracut có quy trình riêng. Không chạy cả hai theo thói quen. Bài này không sửa root hoặc thực hiện dựng lại image boot. Lab đĩa dữ liệu sau-root không cần thêm bước dựng initramfs chỉ vì có một dòng `crypttab` mới.

### 6.4. Khóa mạng và token cần một thiết kế riêng

TPM, FIDO2, PKCS#11 hoặc hệ thống lấy khóa qua mạng có các yêu cầu đăng ký, tính sẵn sàng, fallback và khôi phục riêng. Chúng không được kích hoạt đơn giản bằng cách viết `none`.

Nếu mở khóa cần mạng, dependency của mở khóa và mount cũng phải phản ánh điều đó. Chỉ thêm `_netdev` ngẫu nhiên ở một phía không thay thế việc thiết kế thứ tự network–key–device–mount. Với root, mọi thành phần cần thiết còn phải có ở giai đoạn sớm.

Giữ một phương thức khôi phục đã được kiểm chứng khi thiết kế mở tự động. Cập nhật firmware, thay đổi trạng thái boot hoặc môi trường thiết bị có thể làm phương thức tự động không còn dùng được dù dữ liệu vẫn nguyên vẹn.

## 7. Quan sát và lập bảng định danh trước khi cấu hình

Các lệnh trong phần này được chạy trong máy Ubuntu thực hành, không chạy trên máy đang dùng để soạn tài liệu. Chỉ xem trạng thái; chưa thay đổi cấu hình.

### 7.1. Xác định môi trường và cây thiết bị

~~~bash
ps -p 1 -o comm=
systemctl --version
cryptsetup --version
lsblk -o NAME,PATH,TYPE,SIZE,MODEL,SERIAL,FSTYPE,UUID,MOUNTPOINTS
findmnt --mountpoint / -o SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
~~~

Kỳ vọng của nhánh thực hành runtime là PID 1 thuộc systemd. Nếu đang ở container hoặc một môi trường không có systemd quản lý thiết bị như máy ảo đầy đủ, chỉ làm phần bản nháp.

Hãy nhận diện cây chứa root, boot, swap và đĩa hệ thống để loại chúng khỏi lựa chọn thử. Model, serial, kích thước và thông tin gắn đĩa từ nền tảng VM cần khớp với đĩa dữ liệu đã được chuẩn bị. Nếu một thuộc tính không có, dùng chứng cứ khác; không xem trường trống là đủ để chọn đĩa.

Không chọn thiết bị chỉ theo tên “đĩa thứ hai”. Thêm một ổ USB hoặc đổi thứ tự bộ điều khiển có thể làm tên `sdX` thay đổi.

### 7.2. Đọc UUID ở đúng thiết bị đã xác minh

Sau khi đã xác định nguồn riêng của bài thực hành, ghi đường dẫn thực vào biến. Dòng bên dưới là chỗ điền dữ liệu, không được chạy nguyên văn:

~~~bash
luks_source='/dev/DUONG_DAN_NGUON_DA_XAC_MINH'
~~~

Đối chiếu lại rồi đọc:

~~~bash
sudo blkid "$luks_source"
sudo cryptsetup luksUUID "$luks_source"
~~~

Kỳ vọng nguồn có kiểu `crypto_LUKS`, UUID trả về khớp với UUID bạn dự định dùng trong `crypttab`. `cryptsetup luksUUID` không có tùy chọn đặt UUID chỉ đọc định danh; xem [cryptsetup-luksUUID](https://man7.org/linux/man-pages/man8/cryptsetup-luksUUID.8.html). Bài không sử dụng tùy chọn thay UUID.

Nếu nguồn không phải LUKS hoặc không giống hồ sơ đĩa được chuẩn bị, dừng nhánh runtime. Không tiếp tục bằng cách ép loại, định dạng hoặc đổi UUID.

### 7.3. Phiếu ghi nhận không chứa bí mật

| Mục cần ghi | Ví dụ về loại dữ liệu |
|---|---|
| Máy thực hành | Tên VM và cách truy cập console |
| Vai trò đĩa | Đĩa phụ thử, không dùng cho root/boot/swap |
| Nhận diện vật lý/ảo | Model, serial hoặc định danh từ hypervisor, kích thước |
| Nguồn LUKS đã xác minh | Đường dẫn thiết bị và UUID lớp ngoài |
| Tên mapping dự kiến | `labvault` |
| Filesystem dự kiến | ext4 trực tiếp trong LUKS |
| Điểm gắn dự kiến | `/mnt/lab-vault` |
| Dấu hiệu xác nhận dữ liệu | Tên tệp marker và nội dung mẫu do người chuẩn bị cung cấp |
| Chính sách lab | `noauto` ở cả hai lớp |
| Trạng thái ban đầu | Mapping chưa mở, điểm gắn chưa tồn tại, không có cấu hình trùng |
| Phương thức mở | Passphrase hợp lệ được nhập tương tác, không ghi vào phiếu |

UUID và serial có thể tiết lộ thông tin hạ tầng; báo cáo gửi ra ngoài nên thay bằng ký hiệu nhất quán nếu cần. Passphrase, byte của keyfile, recovery key và volume key không thuộc phiếu ghi nhận.

## 8. Thực hành A — soạn và giải thích cặp cấu hình

### 8.1. Điều kiện và kết quả cần có

Phần A không sửa `/etc`. Bạn cần một terminal Ubuntu để xem tài liệu và, nếu có, quan sát đĩa dữ liệu đã được chuẩn bị. Nếu không có đĩa thật phù hợp, dùng dữ liệu minh họa sau để làm trên giấy:

~~~text
Nguồn LUKS: UUID=LUKS_A
Tên mapper: labvault
Filesystem bên trong: ext4, UUID=FS_B
Điểm gắn: /mnt/lab-vault
Chính sách: chỉ mở theo yêu cầu, không tự kéo vào boot
~~~

`LUKS_A` và `FS_B` chỉ là ký hiệu. Bản trên giấy phải được đánh dấu “chưa áp dụng”; không đặt các ký hiệu đó vào cấu hình đang chạy.

Sản phẩm phần A gồm hai bản nháp, sơ đồ lớp thiết bị và phần giải thích từng trường. Với dữ liệu quan sát được trên VM, thay đúng UUID LUKS thực tế trong bản nháp `crypttab`; không tự đoán UUID filesystem nếu chưa mở volume.

### 8.2. Tạo thư mục bản nháp riêng

Trên terminal Ubuntu:

~~~bash
lab_workdir=$(mktemp -d)
draft_crypttab="$lab_workdir/crypttab.draft"
draft_fstab="$lab_workdir/fstab.draft"
printf '%s\n' "$lab_workdir"
~~~

Đây chỉ là nơi lưu cấu hình văn bản không chứa khóa. Dùng trình soạn thảo để tạo hai tệp theo các đường dẫn vừa ghi nhận. Không sao chép toàn bộ `/etc/fstab` vào một tệp rồi thay hàng loạt; bản nháp chỉ cần cặp dòng của bài.

Nội dung `crypttab.draft`:

~~~text
# crypttab-lab: secondary prepared test volume, manual activation
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks,noauto
~~~

Nội dung `fstab.draft`:

~~~text
# crypttab-lab: direct ext4 inside labvault
/dev/mapper/labvault /mnt/lab-vault ext4 noauto,nodev,nosuid 0 2
~~~

Nếu đang làm trên giấy, giữ placeholder và ghi rõ giới hạn. Nếu sẽ làm tiếp phần B, thay placeholder bằng UUID lớp ngoài đã xác minh; bản nháp không còn được chứa ký hiệu chưa thay.

### 8.3. Kiểm tra bản nháp fstab và giới hạn của kiểm tra

~~~bash
findmnt --verify --verbose --tab-file "$draft_fstab"
~~~

Lệnh này giúp kiểm tra bản `fstab` thay thế, không mở khóa và không mount volume. Khi mapper chưa tồn tại hoặc điểm gắn chưa được tạo, công cụ có thể báo vấn đề truy cập nguồn/đích. Phải phân biệt điều kiện runtime chưa có với lỗi số trường, loại filesystem hoặc đường dẫn sai; giữ nguyên thông báo để giải thích.

Sau khi mapper được mở và điểm gắn có ở phần B, chạy lại để kiểm tra với trạng thái đầy đủ hơn. Một kết quả kiểm tra `fstab` thành công vẫn không xác nhận passphrase đúng, keyfile hợp lệ, crypttab đúng hay boot thành công.

Không dùng `findmnt --verify` trên `crypttab`: định dạng bốn trường này khác `fstab` sáu trường. Bài không giả định có một lệnh “dry run crypttab” chung cho mọi consumer. Với `crypttab`, kiểm tra cấu trúc, đối chiếu UUID, consumer, tùy chọn và sau đó kiểm tra unit được sinh trong môi trường lab.

### 8.4. Tự giải thích trước khi áp dụng

Viết câu trả lời cho các mục sau mà không chứa passphrase:

1. Nguồn `crypto_LUKS` nào được dòng thứ nhất chọn?
2. Mapping được tạo với tên nào?
3. Thiết bị nào phải có trước khi dòng `fstab` mount được?
4. Vì sao không dùng UUID LUKS ở dòng `fstab`?
5. Vì sao lab dùng `noauto` ở cả hai tệp?
6. Những gì chưa thể khẳng định từ việc kiểm tra bản nháp?
7. Khi dừng, thứ tự unmount và đóng mapping là gì?

Nếu chưa trả lời được một trong các mục về nguồn hoặc thứ tự lớp, dừng ở phần A và xem lại sơ đồ.

## 9. Thực hành B tùy chọn — kiểm chứng trên máy ảo đang chạy

### 9.1. Chỉ tiếp tục với môi trường đúng phạm vi

Nhánh này cần tất cả điều kiện sau:

- Một VM Ubuntu riêng do bạn kiểm soát, PID 1 là systemd, có quyền sudo và console cục bộ qua nền tảng VM.
- Một đĩa phụ LUKS dùng riêng cho thử nghiệm, đã được chuẩn bị trước với ext4 trực tiếp bên trong.
- Đĩa có tệp `LAB-MARKER.txt` với nội dung mẫu được người chuẩn bị cung cấp. Dữ liệu trên đĩa là dữ liệu bỏ được; không có dữ liệu cá nhân hoặc dịch vụ thật.
- Passphrase hợp lệ đã biết, dùng theo đường nhập tương tác; không có token, keyfile theo tên mapping hoặc cơ chế tự mở khóa tùy biến trong kịch bản.
- Đã xác minh đĩa không thuộc root, boot, swap, LVM, RAID hoặc cơ chế lưu trữ phức tạp khác.
- Mapping `labvault` chưa tồn tại, điểm gắn `/mnt/lab-vault` chưa tồn tại và không có cấu hình khác dùng các tên này.
- Bản nháp dùng UUID thật đã được đối chiếu, không còn placeholder.

Nếu bất kỳ điều kiện nào không đúng, phần A vẫn là bài thực hành hoàn chỉnh cho mục tiêu đọc và thiết kế. Không sửa thiết bị hoặc cấu hình có sẵn để ép nó phù hợp với lab.

Nhánh B kiểm chứng xử lý cấu hình trong phiên đang chạy. Nó không kiểm thử tự động mở khi boot; không reboot trong nhánh này.

### 9.2. Kiểm tra xung đột và lưu trạng thái ban đầu

~~~bash
sudo cryptsetup status labvault
findmnt --mountpoint /mnt/lab-vault -o SOURCE,TARGET,FSTYPE,OPTIONS
ls -ld /mnt/lab-vault
sudo test -e /etc/crypttab
sudo test -f /etc/fstab
~~~

Ở đầu lab, mapping cần chưa hoạt động và exact mountpoint chưa được mount. Lệnh kiểm tra có thể trả về mã khác 0 vì đối tượng chưa tồn tại; đó là trạng thái dự kiến ở bước này, không phải lý do tạo một thiết bị mới.

Nếu `ls -ld` cho thấy điểm gắn đã tồn tại, hoặc mapping đã mở, dừng nhánh B. Không đóng mapping có sẵn và không dùng lại thư mục chỉ vì thấy nó rỗng.

Lab này giả định `/etc/crypttab` và `/etc/fstab` là tệp cấu hình thông thường đã có sẵn. Nếu `crypttab` không tồn tại, không tự tạo hoặc suy luận quy trình trong bài; tiếp tục phần bản nháp hoặc dùng một VM được chuẩn bị đúng điều kiện.

Đọc hai tệp tại máy lab để tìm dòng dùng nguồn LUKS, tên mapping hoặc điểm gắn trùng:

~~~bash
sudo cat /etc/crypttab
sudo cat /etc/fstab
~~~

Chỉ xem nội dung cấu hình, không mở keyfile được nhắc tới trong đó. Nếu bản cấu hình của môi trường chứa thông tin nhạy cảm, không sao chép nguyên trạng vào báo cáo. Khi đã có dòng cho cùng nguồn với tên khác, không thêm mapping thứ hai; dừng phần thay đổi và trao đổi với người chuẩn bị VM.

### 9.3. Sao lưu cấu hình trước thay đổi

Dùng thư mục riêng để giữ bản sao cấu hình:

~~~bash
config_backup=$(sudo mktemp -d /var/tmp/crypttab-lab-backup.XXXXXX)
sudo cp --preserve=all /etc/crypttab "$config_backup/crypttab.before"
sudo cp --preserve=all /etc/fstab "$config_backup/fstab.before"
printf '%s\n' "$config_backup"
~~~

Ghi lại đường dẫn bản sao. Nếu bất kỳ lệnh sao lưu nào thất bại, không chuyển sang sửa cấu hình.

Bản sao này chỉ có giá trị đối chiếu và khôi phục cấu hình văn bản. Nó không phải bản sao dữ liệu của volume, không chứa passphrase do lab tạo ra và không thay thế kế hoạch khôi phục LUKS.

Tạo đúng một thư mục điểm gắn mới:

~~~bash
sudo mkdir /mnt/lab-vault
~~~

Nếu lệnh báo đường dẫn đã tồn tại hoặc lỗi khác, dừng để xác minh; không đổi thành lệnh ghi đè hay xóa thư mục. Ghi nhận rằng điểm gắn này do chính lab tạo để có thể thu hồi đúng đối tượng ở cuối.

### 9.4. Thêm đúng hai dòng của lab

Mở lần lượt bằng trình soạn thảo đặc quyền:

~~~bash
sudoedit /etc/crypttab
sudoedit /etc/fstab
~~~

Chỉ thêm comment của lab và đúng dòng tương ứng đã chuẩn bị:

~~~text
# Trong /etc/crypttab — thay placeholder trước khi lưu:
# crypttab-lab: secondary prepared test volume, manual activation
labvault UUID=UUID_LUKS_DA_XAC_MINH none luks,noauto
~~~

~~~text
# Trong /etc/fstab:
# crypttab-lab: direct ext4 inside labvault
/dev/mapper/labvault /mnt/lab-vault ext4 noauto,nodev,nosuid 0 2
~~~

Không ghi đè toàn bộ tệp bằng bản nháp một dòng, không sửa các dòng root, boot, swap hoặc cấu hình khác. Đọc lại tệp vừa lưu, đối chiếu từng trường và xác nhận UUID thật khớp với phiếu định danh.

Không chuyển sang bước tiếp theo nếu một tệp đã được lưu còn tệp kia chưa hoàn tất. Có thể dùng `sudoedit` để gỡ đúng dòng vừa thêm, giữ lại các cấu hình ban đầu rồi quay về phần A.

### 9.5. Nạp lại và xem kết quả generator

~~~bash
sudo systemctl daemon-reload
systemctl cat systemd-cryptsetup@labvault.service
systemd-escape --path --suffix=mount /mnt/lab-vault
~~~

Lệnh `systemd-escape` cho tên mount unit phù hợp với đường dẫn. Với đường dẫn của lab, tên thường hiển thị có chuỗi escape như:

~~~text
mnt-lab\x2dvault.mount
~~~

Dùng đúng tên mà máy trả về; đặt trong dấu nháy đơn khi gõ để shell giữ nguyên dấu gạch chéo ngược:

~~~bash
systemctl cat 'mnt-lab\x2dvault.mount'
~~~

Đọc đầu ra để đối chiếu:

- Unit mở khóa dùng đúng tên `labvault` và nguồn UUID LUKS đã ghi.
- Unit mount dùng `What=/dev/mapper/labvault`, `Where=/mnt/lab-vault` và đúng filesystem.
- Cấu hình không bị một drop-in hoặc cấu hình khác đổi sang nguồn/đích ngoài dự kiến.

Cách biểu diễn chi tiết có thể khác theo phiên bản. Mục tiêu là kiểm chứng thông tin được hiểu đúng, không tìm một đoạn đầu ra giống hệt ảnh mẫu.

Nếu unit mở khóa không có hoặc có nguồn khác, dừng trước khi start và xem cú pháp/collision. Không chỉnh trực tiếp generated unit để “sửa nhanh”.

### 9.6. Mở khóa qua unit của lab

Kiểm tra lại mapping vẫn chưa hoạt động, rồi bắt đầu riêng unit của volume thử:

~~~bash
sudo cryptsetup status labvault
sudo systemctl start systemd-cryptsetup@labvault.service
~~~

Passphrase được yêu cầu qua password agent của hệ thống. Tùy môi trường, lời nhắc có thể xuất hiện trên terminal hoặc console. Nhập trực tiếp vào lời nhắc hợp lệ; không thêm passphrase vào câu lệnh.

Nếu lệnh start đang chờ nhưng chưa thấy lời nhắc, dùng terminal cục bộ thứ hai trên cùng VM:

~~~bash
sudo systemd-tty-ask-password-agent --list
~~~

Chỉ khi danh sách cho thấy đúng yêu cầu mở volume thử và không có yêu cầu khác cần xử lý, mới dùng:

~~~bash
sudo systemd-tty-ask-password-agent --query
~~~

`--query` xử lý tất cả yêu cầu đang chờ, không chỉ riêng volume lab. Nếu có yêu cầu không nhận diện được, dừng và xác minh; không nhập passphrase thử vào một lời nhắc lạ. Cách liệt kê và xử lý yêu cầu được mô tả trong [systemd-tty-ask-password-agent](https://www.freedesktop.org/software/systemd/man/latest/systemd-tty-ask-password-agent.html).

Nếu quá thời gian hoặc start thất bại, giữ nguyên lỗi và chuyển sang chẩn đoán. Không chạy thêm một cơ chế mở trực tiếp song song để che trạng thái unit. Không lặp thử passphrase vô hạn.

### 9.7. Kiểm chứng mapping trước khi mount

Sau khi start thành công:

~~~bash
systemctl status systemd-cryptsetup@labvault.service --no-pager
sudo cryptsetup status labvault
sudo blkid /dev/mapper/labvault
lsblk -o NAME,PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS
~~~

Đối chiếu đồng thời:

1. Mapping `labvault` đang hoạt động.
2. Thiết bị nền mà `cryptsetup status` báo đúng là nguồn LUKS đã chọn.
3. `/dev/mapper/labvault` chứa ext4 như hồ sơ chuẩn bị.
4. UUID của ext4 bên trong khác UUID vùng chứa ngoài và khớp với dữ liệu thực hành.
5. Điểm gắn lab chưa mount trước lệnh mount chủ động.

Unit báo active đơn lẻ chưa đủ. Một mapping cùng tên có thể tồn tại từ trước trong các tình huống vận hành khác; vì vậy lab đã yêu cầu kiểm tra trạng thái ban đầu và kiểm tra thiết bị nền sau khi mở.

Nếu mapper có `LVM2_member`, `swap` hoặc kiểu khác, topology thực tế không khớp bài. Không mount ép với `-t ext4`, không định dạng để làm cho lệnh thành công. Thu hồi phần lab theo trạng thái đã tạo được và dừng nhánh.

### 9.8. Mount đúng đích theo fstab

Kiểm tra lại bản nháp và tệp cấu hình với trạng thái hiện tại:

~~~bash
findmnt --verify --verbose --tab-file "$draft_fstab"
sudo findmnt --verify --verbose
~~~

Bản nháp chỉ chứa dòng lab, còn lệnh thứ hai kiểm tra `fstab` thật. Nếu có thông báo từ các dòng khác, phân biệt chúng với dòng của lab và không sửa cấu hình khác trong phạm vi bài. Bất kỳ lỗi chưa hiểu ở dòng lab đều cần được giải quyết trước khi mount.

Mount riêng đích cần thử:

~~~bash
sudo mount /mnt/lab-vault
findmnt --mountpoint /mnt/lab-vault -o SOURCE,TARGET,FSTYPE,OPTIONS
~~~

Không dùng `mount -a` cho bước này: mục tiêu là kiểm chứng một dòng đã chọn, không kích hoạt mọi mục khác trong tệp.

Đầu ra phải có đúng target, nguồn giải mã mong đợi, ext4 và các tùy chọn áp dụng. Tên nguồn có thể được biểu diễn bằng dạng thiết bị tương đương; khi khác hình thức, đối chiếu quan hệ thiết bị thay vì chỉ nhìn một chuỗi tên.

`noauto` là chính sách trong cấu hình, không phải một cờ filesystem của kernel nên không nhất thiết xuất hiện trong `findmnt` mặc định. Kiểm tra nó trong dòng `fstab`, còn `findmnt` dùng để kiểm tra mount thực tế.

### 9.9. Xác nhận nội dung và hiểu giới hạn kết quả

Chỉ khi exact mountpoint đã được xác nhận đúng mới đọc tệp marker:

~~~bash
sudo cat /mnt/lab-vault/LAB-MARKER.txt
~~~

Nội dung phải khớp với mẫu do người chuẩn bị đĩa cung cấp. Nếu không có marker, không tạo một marker mới để tự làm kết quả đúng; kiểm tra nguồn và hồ sơ volume.

Không cần ghi tệp dữ liệu mới để đạt mục tiêu bài. Tuy nhiên, mount ext4 mặc định vẫn có thể cập nhật metadata hoặc thực hiện journal replay. Lab vì thế yêu cầu đĩa thử bỏ được; “chỉ đọc marker” không đồng nghĩa đã bảo toàn từng byte như một quy trình phục hồi chứng cứ.

Kết luận có thể ghi:

> Trong phiên hiện tại, generator đã tạo unit đúng; unit mở được đúng nguồn LUKS; dòng fstab mount được ext4 bên trong tại đúng điểm gắn; marker khớp.

Không kết luận “tự mở khi boot đã được kiểm thử”. Bạn đã chủ động start unit, dùng `noauto` và không reboot. Kiểm chứng runtime và kiểm chứng boot là hai phép thử khác nhau.

### 9.10. Unmount trước, đóng mapping sau

Đóng các trình xem hoặc terminal đang có thư mục làm việc bên trong volume. Chuyển ra ngoài điểm gắn:

~~~bash
cd /
sudo umount /mnt/lab-vault
findmnt --mountpoint /mnt/lab-vault -o SOURCE,TARGET,FSTYPE
~~~

Lệnh `findmnt` sau unmount phải không còn trả về một mount tại đúng đích. Nếu unmount báo busy, không chuyển sang đóng mapping. Xác định tiến trình/terminal còn sử dụng, đóng việc sử dụng đó rồi thử unmount bình thường.

Không dùng tùy chọn ép, lazy unmount hoặc kill hàng loạt trong bài này. Nếu chưa tháo được, ghi nhận trạng thái còn mở và dừng để xử lý nguyên nhân.

Khi đã xác nhận unmount thành công:

~~~bash
sudo systemctl stop systemd-cryptsetup@labvault.service
sudo cryptsetup status labvault
lsblk -o NAME,PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS
~~~

Lab mở mapping bằng unit, nên cũng yêu cầu unit đóng mapping. Không chạy thêm `cryptsetup close` song song khi unit đang quản lý nó. Kỳ vọng mapping không còn active; nguồn bên ngoài vẫn tồn tại và vẫn được nhận diện là `crypto_LUKS`.

Đóng mapping không xóa volume. Nếu stop thất bại hoặc mapper còn hoạt động, giữ cấu hình tạm và chẩn đoán; không giả định việc tháo filesystem đã tự đóng lớp mã hóa.

### 9.11. Gỡ cấu hình lab và xác nhận thu hồi

Chỉ sau khi filesystem đã unmount và mapping đã đóng:

~~~bash
sudoedit /etc/crypttab
sudoedit /etc/fstab
~~~

Gỡ đúng hai dòng cùng comment do lab thêm. Giữ nguyên mọi thay đổi khác có thể xảy ra trong phiên. Bản sao trước thay đổi dùng để đối chiếu, không phải lý do chép đè toàn bộ tệp khi có chỉnh sửa đồng thời.

Sau đó:

~~~bash
sudo systemctl daemon-reload
findmnt --mountpoint /mnt/lab-vault
sudo cryptsetup status labvault
systemctl cat systemd-cryptsetup@labvault.service
systemctl cat 'mnt-lab\x2dvault.mount'
~~~

Hai trạng thái đầu cần xác nhận mount/mapping đã vắng mặt. Hai lệnh `systemctl cat` dùng để kiểm tra cấu hình sinh cho mục lab không còn từ hai dòng vừa gỡ. Lịch sử unit hoặc trạng thái failed có thể vẫn còn trong manager; điều đó khác với một dòng cấu hình hiện vẫn sinh unit. Nếu còn unit do nguồn khác, dừng để xác minh, không xóa tệp hệ thống.

Điểm gắn do lab tạo được thu hồi bằng:

~~~bash
sudo rmdir /mnt/lab-vault
~~~

`rmdir` chỉ thành công khi thư mục rỗng. Nếu báo không rỗng hoặc đang dùng, không chuyển sang xóa đệ quy. Kiểm tra lại exact mountpoint và nội dung nền để biết điều gì đang tồn tại. Giữ lại bản nháp, bản sao cấu hình và báo cáo để đối chiếu; không cần dọn chúng trong bài.

### 9.12. Bảng kết quả thực hành

| Giai đoạn | Bằng chứng cần ghi | Không ghi vào báo cáo |
|---|---|---|
| Trước thay đổi | Nhận diện đĩa phụ, không trùng tên/đích | Passphrase, nội dung keyfile |
| Bản nháp | Hai dòng cấu hình đã che định danh nếu cần | Thông tin bí mật của môi trường thật |
| Sau reload | Unit chứa đúng source, mapper và mount target | Dump khóa hoặc dữ liệu nhạy cảm |
| Sau mở | Mapping active, đúng thiết bị nền, ext4 bên trong | Lệnh chứa passphrase |
| Sau mount | Exact target, source/type/options, marker khớp | Tệp cá nhân hay dữ liệu ngoài bài |
| Thu hồi | Exact mount vắng, mapping đóng, dòng lab đã gỡ | Khẳng định boot thành công khi chưa thử boot |

## 10. Chẩn đoán theo lớp thay vì thử lệnh ngẫu nhiên

### 10.1. Bắt đầu từ điểm đã biết chắc

~~~text
Không thấy nguồn LUKS
  → xác minh đĩa và định danh

Có nguồn LUKS nhưng không có mapper
  → xem cấu hình crypto, phương thức lấy khóa, unit và log

Có mapper nhưng không mount
  → xem thiết bị bên trong, fstab, filesystem và mount unit

Mount đúng nhưng ứng dụng lỗi
  → xem quyền truy cập và dependency của ứng dụng

Đang hoạt động nhưng không tháo được
  → xem người sử dụng filesystem hoặc mapper, thu hồi từ trên xuống
~~~

Không rút gọn mọi lỗi thành “mật khẩu sai”. Một lỗi mount sau khi mapper đã mở có thể hoàn toàn nằm ở lớp filesystem hoặc điểm gắn.

### 10.2. Bảng triệu chứng và bước kiểm tra

| Triệu chứng | Lớp cần xem trước | Bước kiểm tra phù hợp | Không làm để chữa tạm |
|---|---|---|---|
| Chờ một UUID không xuất hiện | Thiết bị/định danh ngoài | Cây `lsblk`, UUID LUKS, tình trạng gắn đĩa vào VM | Thay UUID bằng giá trị đoán |
| Không tạo được mapping vì tên đã dùng | Tên mapper/trạng thái sẵn có | `cryptsetup status` và thiết bị nền | Đóng mapping của công việc khác |
| Không có lời nhắc passphrase | Cơ chế lấy khóa hoặc password agent | Trạng thái unit, yêu cầu đang chờ, key/token được cấu hình | Kết luận volume không cần khóa |
| Passphrase bị từ chối | Xác thực và đúng nguồn hay chưa | Đối chiếu volume, bố trí bàn phím, cơ chế được chuẩn bị | Thêm/xóa keyslot hoặc format |
| Keyfile đọc được ở runtime nhưng boot không mở | Khả dụng theo giai đoạn | Key nằm ở đâu, consumer nào đọc, initramfs có đường tích hợp nào | Chỉ chạy daemon-reload rồi coi đã sửa boot |
| Cấu hình mới không được hiểu | Consumer/cú pháp/phiên bản | Unit sinh ra, tùy chọn local man hỗ trợ, log cảnh báo | Chép tùy chọn initramfs vào systemd theo suy đoán |
| Mapper có ext4 nhưng fstab trỏ UUID LUKS | Nối sai lớp | Dòng nguồn `fstab`, UUID trong/ngoài | Ép mount thiết bị mã hóa như ext4 |
| Mapper là LVM PV | Topology | Đi tiếp tới LV chứa filesystem | Mount PV như filesystem |
| Mở khóa được nhưng mount báo sai loại | Filesystem/nguồn mount | `blkid` mapper, loại FS, log mount/kernel | Chạy công cụ tạo filesystem |
| Thư mục có tệp nhưng không có exact mount | Điểm gắn và thư mục nền | `findmnt --mountpoint`, nguồn thật của đường dẫn | Coi tệp nền là bằng chứng đã mở đĩa |
| Mount thành công nhưng người dùng không đọc được | Quyền filesystem | Chủ sở hữu, mode, ACL của thư mục/tệp | Bật quyền ghi cho mọi người |
| Unmount hoặc đóng báo busy | Tài nguyên còn được dùng | Terminal, tiến trình, mount còn phụ thuộc | Ép đóng, kill hàng loạt |
| Phiên hiện tại đúng nhưng boot vẫn theo cấu hình cũ | Cấu hình sớm/image boot | Initramfs và image thực sự được chọn | Dựng cả hai loại initramfs không xác định |

Nếu log cho thấy lỗi I/O hoặc nghi ngờ hỏng dữ liệu, dừng các phép thử có ghi. Mục tiêu chuyển sang bảo toàn và phục hồi theo quy trình phù hợp, không tiếp tục lab thông thường.

### 10.3. Xem trạng thái và log có mục tiêu

Với chính volume lab:

~~~bash
systemctl status systemd-cryptsetup@labvault.service --no-pager
sudo journalctl -b -u systemd-cryptsetup@labvault.service --no-pager
systemctl status 'mnt-lab\x2dvault.mount' --no-pager
sudo journalctl -b -u 'mnt-lab\x2dvault.mount' --no-pager
~~~

`-b` chọn lần boot hiện tại. Ghi lại thời điểm thao tác và thông báo lỗi nguyên văn. Cần biết lỗi ở lúc tìm nguồn, lấy khóa, tạo mapper, kiểm tra filesystem hay mount; một dòng “dependency failed” ở cuối thường chưa phải nguyên nhân đầu tiên.

Nếu cần log kernel, giới hạn theo khoảng thời gian của sự kiện và xem trên máy lab:

~~~bash
sudo journalctl -b -k --since "10 minutes ago" --no-pager
~~~

Không đưa toàn bộ log hệ thống thật vào báo cáo công khai. Chỉ giữ các dòng cần thiết, che định danh nhạy cảm nhất quán và không thu thập khóa. Không dùng tùy chọn dump volume key hoặc in nội dung keyfile để chứng minh cấu hình.

### 10.4. findmnt --target và --mountpoint trả lời khác nhau

Giả sử volume chưa mount nhưng thư mục `/mnt/lab-vault` vẫn có trên root:

~~~bash
findmnt --target /mnt/lab-vault
~~~

Lệnh trên có thể trả về filesystem bao chứa đường dẫn, chẳng hạn filesystem gốc. Điều đó có ích để biết đường dẫn hiện nằm trên đĩa nào, nhưng chưa trả lời “volume lab đã mount đúng tại đây hay chưa”.

Để kiểm tra đích chính xác:

~~~bash
findmnt --mountpoint /mnt/lab-vault
~~~

Lựa chọn `--target` chấp nhận một đường dẫn bất kỳ và tìm filesystem chứa nó; `--mountpoint` chỉ định mountpoint cần tìm. Đây là điểm cần chú ý khi đọc kết quả [findmnt(8)](https://man7.org/linux/man-pages/man8/findmnt.8.html).

### 10.5. Đổi tên mapping là một thay đổi có dependency

Giả sử muốn đổi `labvault` thành `archivevault`. Ít nhất phải xem:

- Tên ở trường đầu `crypttab` và đường dẫn mapper trong `fstab`.
- Unit hoặc script khác đang trỏ vào tên cũ.
- Keyfile tự tìm theo tên mapping, nếu có.
- Cấu hình initramfs nếu volume thuộc giai đoạn sớm.
- Trạng thái mapping hiện đang mở và mount đang dùng.

Sửa tên trong tệp không đổi tên một mapping đã mở trong kernel. Không thêm một dòng mới cho cùng nguồn rồi mở chồng chỉ để thử tên. Lập kế hoạch tháo dịch vụ và volume, thay đổi cấu hình đồng bộ, nạp lại và kiểm chứng theo phạm vi riêng. Bài thực hành dùng tên cố định để tránh lẫn việc cấu hình mở khóa với việc di chuyển tên đang vận hành.

## 11. Những điểm cần xét trước triển khai thật

### 11.1. Khả dụng của khóa và phạm vi bảo vệ

Đĩa mã hóa bảo vệ dữ liệu trong những trạng thái và giả định cụ thể. Khi mapping đã mở và filesystem đã mount, tiến trình có đủ quyền trên máy có thể truy cập nội dung thông qua lớp giải mã. Mã hóa không thay thế phân quyền, bảo vệ hệ điều hành hoặc sao lưu.

Một số câu hỏi cần được ghi trong thiết kế:

| Câu hỏi | Vì sao ảnh hưởng cấu hình |
|---|---|
| Khóa được lấy từ người, tệp, token hay mạng? | Quyết định thành phần phải có trước khi mở |
| Khóa có cùng nơi lưu với dữ liệu không? | Quyết định điều gì xảy ra nếu mất cả đĩa |
| Có cần mở khi không có người trực console không? | Quyết định cơ chế tự động và fallback |
| Thiếu đĩa thì hệ thống hay ứng dụng được phép làm gì? | Quyết định nofail và dependency của dịch vụ |
| Cần bảo vệ metadata về cách dùng đĩa tới mức nào? | Ảnh hưởng quyết định cho phép discard |
| Mất cơ chế tự động thì ai khôi phục và bằng gì? | Quyết định khả năng phục hồi, không chỉ đường mở chính |

Không thêm `discard` chỉ vì thiết bị là SSD. Nó cho phép truyền yêu cầu loại bỏ xuống lớp dưới và có thể tiết lộ thông tin về phân bố sử dụng; phải cân nhắc theo yêu cầu bảo vệ và lưu trữ thực tế.

### 11.2. Keyfile có thể đi vào image boot hoặc bản sao

Với một số cơ chế tích hợp, keyfile cần ở initramfs có thể được đưa vào image theo hook và thiết lập tương ứng. Do đó, quyền của tệp gốc trong `/root` chưa mô tả hết nơi khóa có thể xuất hiện.

Cần kiểm soát nơi lưu image boot, bản sao image, bản sao hệ thống, snapshot và quyền truy cập liên quan. Không dùng cách giải nén toàn bộ initramfs rồi đăng nội dung lên báo cáo. Việc kiểm tra thành phần của image phải theo quy trình tránh làm lộ khóa.

Tương tự, snapshot một máy đang chạy không phải lúc nào cũng tương đương một bản sao đĩa đã tắt và đóng mapping: snapshot có thể bao gồm trạng thái bộ nhớ. Xác định loại snapshot thay vì chỉ dựa vào tên “backup”.

### 11.3. Header backup khác sao lưu dữ liệu

Header và vùng keyslot là thành phần quan trọng để truy cập nội dung LUKS. Sao lưu chúng có thể hỗ trợ khôi phục một số sự cố metadata, nhưng không chứa bản sao đầy đủ các tệp dữ liệu và không chữa lỗi của mọi lớp lưu trữ.

Bản header cũ còn liên quan tới thu hồi khóa: kết hợp nó với một passphrase hợp lệ tại thời điểm sao lưu có thể cho phép giải mã vùng dữ liệu dù passphrase đó đã bị thay hoặc xóa ở header hiện tại. Vì vậy cần bảo vệ và quản lý vòng đời header backup. Xem [cryptsetup-luksHeaderBackup](https://man7.org/linux/man-pages/man8/cryptsetup-luksHeaderBackup.8.html).

Bài này không tạo, khôi phục hoặc gửi header backup. Không phục hồi header theo một ví dụ chung khi chưa xác định đúng thiết bị, phiên bản và mục tiêu khôi phục.

### 11.4. Read-only ở filesystem khác read-only ở mapper

`ro` trong tùy chọn mount và `readonly` ở lớp mở mapping tác động tới hai lớp khác nhau. Một lần mount filesystem chỉ đọc có thể vẫn kéo theo hành vi như journal replay tùy filesystem và cách mở; vì thế `mount -o ro` đơn lẻ không phải quy trình bảo toàn dữ liệu hoàn chỉnh. Lưu ý về khả năng ghi của mount chỉ đọc được nêu trong [mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html).

Khi cần phục hồi hoặc điều tra chứng cứ, dừng lab này và dùng quy trình có bảo vệ nguồn, bản sao làm việc và tùy chọn đúng filesystem. Không suy ra rằng việc đọc marker trong lab đáp ứng yêu cầu điều tra.

### 11.5. Kiểm chứng boot là một giai đoạn riêng

Nếu sau lab muốn chuyển đĩa dữ liệu sang tự mở khi boot, cần một kế hoạch khác có console và khả năng khôi phục. Trước khi thử, xác định rõ:

1. Chính sách là bắt buộc hay tùy chọn; cấu hình của cả hai lớp có thống nhất không?
2. Cơ chế lấy khóa có ở đúng giai đoạn không?
3. Ứng dụng có bị ngăn ghi vào thư mục nền khi mount thiếu không?
4. Thay đổi có chạm root, resume hoặc môi trường initramfs không?
5. Có bản sao cấu hình và biết cách quay lại từ console không?
6. Điều kiện nào được coi là PASS: đúng mapper, đúng mount, đúng dữ liệu và đúng hành vi ứng dụng?
7. Khi thiếu đĩa hoặc không có khóa, hành vi mong đợi có được kiểm tra trong môi trường thử riêng không?

Không thực hiện thử mất khóa hoặc rút đĩa trên máy đang cung cấp dịch vụ. Kết quả runtime của bài chỉ là cơ sở để xây dựng kế hoạch boot, chưa thay thế phép thử đó.

## 12. Bài tập tự luyện

Hoàn thành phần này trước khi mở phần hướng dẫn trả lời. Các UUID dưới đây là ký hiệu, không phải cấu hình được phép áp dụng.

### Bài 1 — Điền định danh đúng lớp

Dữ liệu:

~~~text
Phân vùng đã khóa: TYPE=crypto_LUKS, UUID=LUKS_A
Mapper sau mở: /dev/mapper/labvault
Filesystem trong mapper: TYPE=ext4, UUID=FS_B
Điểm gắn mong muốn: /srv/team-data
~~~

Viết cặp cấu hình cho đĩa bắt buộc được yêu cầu khi boot, dùng mapper trực tiếp trong `fstab`. Sau đó viết riêng phương án `fstab` dùng UUID filesystem. Giải thích vì sao hai UUID không hoán đổi được.

### Bài 2 — Tìm lỗi tên

~~~text
# crypttab
archivevault UUID=LUKS_A none luks

# fstab
/dev/mapper/labvault /srv/archive ext4 defaults 0 2
~~~

Chỉ ra mối nối bị đứt. Nếu máy đang có một mapping `labvault` khác, việc dòng mount tình cờ thành công có đủ để coi cặp cấu hình đúng không?

### Bài 3 — Mở được nhưng mount không được

Sau khi unit mở khóa active, `blkid /dev/mapper/labvault` trả về `TYPE="LVM2_member"`. Người học định chạy một lệnh tạo ext4 để “sửa”.

Nêu loại sai lầm, topology có thể có và hướng quan sát tiếp theo. Không viết lệnh thay đổi dữ liệu.

### Bài 4 — Hiểu none

Một máy dùng dòng `labvault UUID=LUKS_A none luks` nhưng không yêu cầu nhập tay mỗi lần. Nêu ít nhất hai khả năng cần kiểm tra và giải thích vì sao không thể kết luận volume không có cơ chế xác thực.

### Bài 5 — Khóa tự khóa chính nó

Một keyfile hợp lệ được đặt ở `/srv/secure/keys/data.key`. Chính `/srv/secure` là filesystem trong volume cần mở bằng keyfile đó.

Vẽ dependency vòng và đề xuất nguyên tắc bố trí lại. Có đủ không nếu chỉ tăng timeout?

### Bài 6 — noauto ở một phía

~~~text
# crypttab
labvault UUID=LUKS_A none luks,noauto

# fstab
/dev/mapper/labvault /srv/team-data ext4 defaults 0 2
~~~

Vì sao vẫn có thể có yêu cầu mở khóa khi boot? Sửa cặp thiết kế để cả volume và mount chỉ hoạt động theo yêu cầu.

### Bài 7 — nofail và dữ liệu ứng dụng

Đĩa phụ có `nofail` ở `crypttab`, nhưng `fstab` vẫn là mount bắt buộc. Đề xuất sửa chính sách cho một đĩa thực sự tùy chọn.

Sau đó xét một ứng dụng luôn ghi vào điểm gắn dù đĩa không có. Vì sao sửa `nofail` ở cả hai tệp vẫn chưa đủ để bảo đảm dữ liệu ứng dụng nằm trên đĩa mã hóa?

### Bài 8 — Công cụ kiểm tra đúng phạm vi

Một học viên chạy `findmnt --verify --tab-file crypttab.draft` rồi báo rằng đã xác nhận mật khẩu và khả năng boot.

Chỉ ra ba điều không hợp lệ trong kết luận hoặc cách kiểm tra. Nêu bằng chứng nào cần có để xác nhận mở và mount ở runtime.

### Bài 9 — Thử runtime và kết luận boot

Học viên đã reload, start unit crypto, chạy `mount /mnt/lab-vault` và đọc đúng marker. Cả hai dòng lab có `noauto`, chưa reboot.

Viết một câu kết luận PASS đúng phạm vi và một điều còn chưa kiểm thử.

### Bài 10 — Cấu hình đĩa gốc khác đĩa dữ liệu

Một quản trị viên sửa cách mở root rồi chỉ chạy `daemon-reload`. Phiên hiện tại vẫn hoạt động nhưng lần boot sau dùng cách cũ.

Giải thích lớp cấu hình cần xem thêm. Vì sao không nên tự chạy cả `update-initramfs` lẫn dracut để “chắc chắn”?

### Bài 11 — Điểm gắn giả

`findmnt --target /srv/team-data` trả về filesystem của `/`. Trong thư mục vẫn có các tệp do ứng dụng tạo.

Dữ liệu đó có chứng minh volume mã hóa đã mount không? Lệnh truy vấn nào phù hợp để tìm exact mountpoint? Nguy cơ vận hành là gì?

### Bài 12 — Mapping đã có từ đầu

Trước lab, `cryptsetup status labvault` cho thấy mapping active. Người học muốn stop nó để đưa máy về trạng thái giống ví dụ.

Cần làm gì với nhánh runtime? Giải thích dựa trên quyền sở hữu trạng thái và nguy cơ chọn nhầm nguồn.

### Bài 13 — Thu hồi khi còn busy

Sau khi đọc marker, terminal đang `cd` trong `/mnt/lab-vault`. Lệnh unmount báo busy.

Nêu thứ tự xử lý đúng cho trường hợp lab đã tạo mapping bằng unit. Khi nào được gỡ hai dòng cấu hình và dùng `rmdir`?

### Bài 14 — Khôi phục và read-only

Trả lời ngắn:

1. Header backup có phải bản sao tệp dữ liệu không?
2. Vì sao phải quản lý bản header cũ sau khi thu hồi một passphrase?
3. `mount -o ro` đơn lẻ có đủ chứng minh nguồn không bị ghi không?
4. Khi gặp lỗi filesystem sau khi mở khóa, vì sao không bắt đầu bằng định dạng?

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Cặp dùng mapper:

~~~text
# crypttab
labvault UUID=LUKS_A none luks

# fstab
/dev/mapper/labvault /srv/team-data ext4 defaults,nodev,nosuid 0 2
~~~

Phương án `fstab` theo UUID bên trong:

~~~text
UUID=FS_B /srv/team-data ext4 defaults,nodev,nosuid 0 2
~~~

`LUKS_A` nhận diện vùng chứa cần mở; `FS_B` nhận diện ext4 chỉ thấy qua lớp giải mã. Không đưa `LUKS_A` vào một dòng mount ext4. Các ký hiệu trên chỉ dùng để giải bài; muốn áp dụng phải có định danh thật và kế hoạch boot.

### Bài 2

`crypttab` tạo `/dev/mapper/archivevault`, trong khi `fstab` dùng `/dev/mapper/labvault`. Cần thống nhất thiết kế tên và kiểm tra mọi dependency liên quan trước thay đổi thật.

Nếu tên cũ trỏ tới một mapping khác, mount thành công còn có thể là mount nhầm dữ liệu. Phải đối chiếu thiết bị nền và nội dung dự kiến, không chấp nhận một lệnh trả về 0 như bằng chứng đủ.

### Bài 3

Mapper giải mã đang chứa LVM PV, không phải ext4 trực tiếp. Có thể đây là LVM-over-LUKS. Cần quan sát cây thiết bị, nhận diện VG/LV và filesystem ở LV phù hợp theo topology đã được chuẩn bị.

Tạo ext4 lên mapper sẽ ghi vào lớp đang chứa metadata/dữ liệu của LVM. Nó không phải thao tác sửa lỗi mount. Vì cấu trúc khác điều kiện lab, dừng nhánh runtime của bài.

### Bài 4

Có thể tồn tại keyfile được tìm theo tên mapping, token được cấu hình hoặc mật khẩu được lưu đệm. Cũng cần biết mapping có thực sự đã mở từ trước hay không.

`none` không đăng ký một cơ chế “không cần khóa”. Nó chỉ không chỉ định đường dẫn keyfile tại trường đó; hành vi lấy khóa đầy đủ còn phụ thuộc consumer và cấu hình.

### Bài 5

Vòng phụ thuộc là: đọc keyfile → cần mount `/srv/secure` → cần mở volume → cần đọc keyfile. Tăng timeout không tạo được nguồn khóa đầu tiên.

Khóa phải có ở một nơi hoặc cơ chế độc lập, truy cập được trước khi mở volume. Việc chọn keyfile, token hay nhập tay phải đồng thời xét bảo vệ khóa và phương thức khôi phục; không chuyển khóa ra một đĩa rõ mà bỏ qua mô hình bảo vệ.

### Bài 6

Mount tự động có thể kéo yêu cầu đối với mapper, từ đó kéo unit mở khóa dù `crypttab` có `noauto`.

Cặp theo yêu cầu:

~~~text
labvault UUID=LUKS_A none luks,noauto
/dev/mapper/labvault /srv/team-data ext4 noauto,nodev,nosuid 0 2
~~~

Hai dòng thuộc hai tệp khác nhau. Cũng cần kiểm tra không có dịch vụ khác chủ động yêu cầu mount này.

### Bài 7

Để đĩa thật sự tùy chọn đối với boot, xem xét `nofail` ở cả lớp crypto và lớp mount. Lớp mount bắt buộc còn lại có thể làm chính sách boot không như mong muốn.

Dịch vụ ghi vào điểm gắn cần điều kiện/dependency riêng bảo đảm filesystem mong đợi đã mount. Nếu thiếu điều kiện đó, nó có thể ghi vào thư mục nền trên root khi đĩa vắng mặt. `nofail` chỉ liên quan hành vi dependency/boot, không định tuyến lại dữ liệu cho ứng dụng.

### Bài 8

Tệp `crypttab` không có định dạng `fstab` nên không phải đầu vào đúng cho phép kiểm tra này. Ngay cả khi kiểm tra đúng bản `fstab`, kết quả cũng không thử passphrase và không chứng minh boot.

Bằng chứng runtime cần có nguồn đã nhận diện đúng, unit/cấu hình đúng, mapping active trên đúng thiết bị nền, filesystem đúng, exact mountpoint đúng và marker phù hợp. Khả năng boot cần một giai đoạn kiểm thử có kế hoạch riêng.

### Bài 9

Câu phù hợp: “PASS đối với mở đúng volume và mount đúng filesystem trong phiên hiện tại sau các thao tác chủ động; marker khớp.”

Chưa kiểm thử việc tự kéo dependency, cung cấp khóa và mount trong quá trình boot. Với `noauto`, lab còn chủ ý không đặt hai lớp vào đường khởi động thông thường.

### Bài 10

Cần xem môi trường initramfs, công cụ sinh image, hook/module và image mà bootloader thực sự chọn. Cấu hình sớm có thể vẫn là bản cũ.

Hai công cụ tương ứng với hai cơ chế tích hợp khác nhau. Chạy cả hai không thay thế việc nhận diện cơ chế đang dùng và có thể tạo kết quả không mong muốn. `daemon-reload` không dựng image initramfs.

### Bài 11

Kết quả `--target` cho biết đường dẫn đang nằm trên filesystem gốc; nó không xác nhận volume dữ liệu đã mount. Dùng `findmnt --mountpoint /srv/team-data` để tìm exact mountpoint rồi đối chiếu source/type.

Các tệp có thể là dữ liệu ứng dụng đã ghi vào thư mục nền. Nguy cơ gồm lưu dữ liệu ngoài vùng dự kiến và hai bộ dữ liệu xuất hiện khác nhau tùy trạng thái mount.

### Bài 12

Dừng phần thay đổi của nhánh runtime, giữ nguyên mapping sẵn có và chỉ hoàn thành phần bản nháp. Không biết mapping đó do ai tạo, đang phục vụ việc gì hoặc trỏ tới nguồn nào thì không được đóng để làm sạch môi trường.

Một tên mapping có sẵn cũng làm mất điều kiện kiểm chứng “lab tự tạo đúng mapping từ trạng thái chưa mở”.

### Bài 13

Rời thư mục, đóng mọi thao tác đang dùng volume, unmount bình thường rồi xác nhận exact mountpoint đã vắng. Sau đó stop unit crypto đã mở mapping và xác nhận mapper đóng.

Chỉ khi hai lớp đã thu hồi mới gỡ đúng dòng/comment của lab, reload, đối chiếu cấu hình sinh và dùng `rmdir` cho thư mục rỗng do lab tạo. Nếu vẫn busy, xử lý người dùng tài nguyên; không ép đóng hoặc xóa đệ quy.

### Bài 14

1. Không. Header backup bảo vệ một phần cấu trúc truy cập LUKS, không thay thế bản sao các tệp dữ liệu.
2. Bản header cùng thông tin xác thực hợp lệ lúc sao lưu có thể còn dùng để giải mã dữ liệu, dù header hiện tại đã thu hồi thông tin đó.
3. Không. Cần xét lớp mapper, filesystem và hành vi như journal replay; phục hồi cần quy trình bảo toàn nguồn riêng.
4. Định dạng tạo cấu trúc mới và có thể phá dữ liệu đang cần cứu. Mở khóa thành công chỉ cho biết lớp crypto hoạt động, chưa chứng minh filesystem bên trong khỏe hoặc nguồn mount đã chọn đúng.

## 14. Tiêu chí hoàn thành

Bạn hoàn thành mục tiêu bài khi có thể chỉ đúng nguồn LUKS, mapper, filesystem và điểm gắn trên một sơ đồ; giải thích cặp cấu hình bằng lời; chọn chính sách `noauto`/`nofail` theo cả hai lớp; và xác định phép kiểm tra nào chứng minh mở khóa, mount, runtime hoặc boot.

Với phần A, nộp bản nháp và câu trả lời, ghi rõ chưa áp dụng. Với phần B, bổ sung bằng chứng từng trạng thái và thu hồi toàn bộ thay đổi của lab. Không cần chạy phần B để bù cho việc chưa có volume thử đúng điều kiện.

Thói quen quản trị cần giữ là xác minh đúng lớp trước mỗi bước: chọn đúng vùng chứa, mở bằng phương thức có sẵn, kiểm tra đúng thiết bị giải mã, mount đúng filesystem và đóng theo thứ tự ngược lại.

