# Xử lý log tăng nhanh, thiếu dung lượng hoặc mất quyền ghi

## Mục tiêu và phạm vi

Trong chương **Nhật ký hệ thống**, bài này hướng dẫn chẩn đoán ba tình huống dễ nhầm lẫn trên Ubuntu: log tăng bất thường, nơi lưu log cạn tài nguyên và tiến trình không ghi được log dù đĩa còn trống. Đích đến là khôi phục khả năng quan sát hệ thống, không phải chỉ làm cảnh báo biến mất.

Sau bài học, bạn có thể:

- Phân biệt thiếu block, thiếu inode, vượt quota và lỗi quyền ghi.
- Xác định thành phần sinh log, tiến trình ghi và filesystem thực sự chứa log.
- Chọn biện pháp sửa đúng nguyên nhân, bảo toàn nhật ký và kiểm chứng sau sửa.

Chỉ dùng các bước trên máy bạn quản trị hoặc được phép kiểm tra. Các lệnh chẩn đoán dưới đây không xóa hay rút ngắn log. Không thực hành bằng cách làm đầy đĩa, thay quyền toàn bộ `/var/log` hoặc vô hiệu hóa cơ chế bảo vệ. Khi gặp sự cố thật, lưu bằng chứng vào kho được phê duyệt còn đủ chỗ; hạn chế truy cập vì log có thể chứa thông tin cá nhân hoặc bí mật.

## 1. Xác định đường đi của log trước khi sửa

Một dịch vụ có thể ghi vào journal qua stdout/stderr, tự mở một file văn bản hoặc gửi thông điệp cho một daemon thu thập. Cùng một lỗi đôi khi được lưu ở nhiều nơi. Vì vậy, dung lượng journal không đại diện cho toàn bộ `/var/log`.

```text
Nguồn sự kiện → nơi tiếp nhận → nơi lưu → nơi chuyển tiếp/lưu trữ
Ứng dụng      → journal       → journal trên đĩa hoặc trong /run
Ứng dụng      → file riêng    → /var/log/<ứng dụng>/...
```

Journal có thể nằm dưới `/var/log/journal` hoặc `/run/log/journal`, tùy cấu hình và trạng thái lưu trữ. Nhánh `/run` thường dùng tmpfs, không phải dung lượng đĩa của `/var`. Kiểm tra cấu hình hiệu lực thay vì suy ra từ các dòng có dấu chú thích trong file mẫu. [Tài liệu journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

Trước khi thao tác, ghi lại: thời điểm bắt đầu, tên máy, tên dịch vụ, thông báo lỗi nguyên văn, đường dẫn log và thay đổi gần nhất. Một lần triển khai, thay log level hoặc xoay log có thể là mốc cần đối chiếu, nhưng chưa tự nó chứng minh nguyên nhân.

## 2. Phân loại nhanh bằng dấu hiệu

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
| --- | --- | --- |
| `No space left on device` | Cạn block hoặc inode | `df` theo dung lượng và inode trên đúng mount |
| `Disk quota exceeded` | Giới hạn của user, nhóm hoặc project | Quota tương ứng; đĩa toàn hệ thống có thể vẫn còn trống |
| `Permission denied` | Sai owner, mode, ACL hoặc chính sách bảo mật | Danh tính tiến trình, từng thư mục cha, ACL, AppArmor |
| `Read-only file system` | Mount chỉ đọc hoặc namespace dịch vụ chỉ đọc | `findmnt`, lỗi kernel, cấu hình unit |
| `df` dùng nhiều nhưng `du` thấy ít | File đã unlink vẫn mở, mount khác, metadata hoặc dữ liệu ngoài vùng khảo sát | Đối chiếu cùng filesystem; kiểm tra file đang mở |
| Log mới im lặng sau xoay log | File mới sai quyền hoặc ứng dụng chưa mở lại file | Owner file mới, cấu hình rotation, file descriptor |
| Có thông báo suppressed/dropped | Bộ thu đang giới hạn hoặc làm rơi thông điệp | Kiểm tra nguyên nhân phát dồn và cấu hình giới hạn |

Đây là cây giả thuyết để chọn phép đo, không phải bảng kết luận tự động. Cùng một máy có thể vừa gần đầy đĩa vừa có file log sai quyền.

## 3. Đo tài nguyên trên đúng filesystem

### 3.1. Dung lượng, inode và trạng thái mount

```bash
# Đọc trạng thái; không thay cấu hình
date --iso-8601=seconds
df -hT /var/log /run
df -i /var/log /run
findmnt -T /var/log -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Nếu file log nằm ngoài `/var/log`, thay đường dẫn bằng thư mục thực tế của nó. `df` báo tài nguyên của filesystem chứa đối số: `-h` dùng đơn vị dễ đọc, `-T` hiện loại filesystem và `-i` chuyển sang thống kê inode. Còn nhiều GiB không loại trừ việc hết inode. [Ubuntu manual: df](https://manpages.ubuntu.com/manpages/noble/man1/df.1.html).

Với log trong `/run/log/journal`, kiểm tra mount chứa chính đường dẫn đó nếu nó tồn tại. Đừng kết luận rằng tăng dung lượng phân vùng `/var` sẽ giải quyết một tmpfs đang đầy.

Nếu thấy `ro`, kiểm tra ngữ cảnh trước khi sửa. Ví dụ, ext4 có thể được cấu hình chuyển sang chỉ đọc khi phát hiện lỗi. Không vội remount đọc/ghi để ép ứng dụng hoạt động; cần xử lý vấn đề lưu trữ theo quy trình bảo trì. [Linux Kernel: ext4](https://cdn.kernel.org/doc/html/latest/admin-guide/ext4.html).

### 3.2. Khoanh vùng nơi chiếm chỗ

```bash
sudo du -xhd1 /var/log
sudo journalctl --disk-usage
```

Với GNU `du`, `-x` không đi sang filesystem khác và `-d1` giới hạn độ sâu hiển thị. Lệnh vẫn phải duyệt cây thư mục để tính tổng, nên có thể gây I/O đáng kể. Khoanh vùng từng nhánh thay vì quét toàn bộ máy liên tục. Nếu log nằm trên mount con riêng, khảo sát mount đó riêng vì `-x` sẽ không đi vào nó. [Mã nguồn và mô tả tùy chọn GNU du](https://github.com/coreutils/coreutils/blob/master/src/du.c).

`journalctl --disk-usage` thống kê file journal, không tính mọi log văn bản. Khi cần xem journal của một dịch vụ, giới hạn cả thời gian và số dòng:

```bash
sudo journalctl -u demoapp.service --since '-10 min' -n 100 --no-pager
sudo journalctl -u systemd-journald.service --since '-10 min' -n 50 --no-pager
```

Thay `demoapp.service` bằng unit thực tế. Kết quả phụ thuộc quyền đọc; truy vấn không có bản ghi không đủ chứng minh rằng dịch vụ chưa phát log. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

### 3.3. Khi `df` và `du` không khớp

Hai lệnh đo hai góc nhìn khác nhau. Trước hết xác nhận cùng mount, cùng thời điểm và cùng phạm vi. Nếu vẫn có chênh lệch lớn, trên máy đã cài `lsof`, kiểm tra:

```bash
sudo lsof +L1
```

`+L1` chọn file đang mở có link count nhỏ hơn 1. File đã bị unlink nhưng vẫn còn tiến trình giữ mở có thể tiếp tục chiếm tài nguyên. Ghi nhận PID, tên tiến trình, thiết bị và kích thước liên quan; không cộng các dòng một cách máy móc vì một file có thể xuất hiện nhiều lần. [Tài liệu chính thức của lsof](https://github.com/lsof-org/lsof/blob/master/docs/manpage.md).

Không tự ý tác động vào file descriptor. Xác định dịch vụ chủ quản rồi lập kế hoạch mở lại log hoặc khởi động lại có kiểm soát theo tài liệu của dịch vụ, sau khi đã bảo toàn dữ liệu cần giữ và đánh giá gián đoạn.

## 4. Log tăng nhanh: tìm nguồn thay vì chỉ nhìn kích thước

Sau khi tìm ra nhánh lớn, lấy mẫu nhỏ ở khoảng thời gian gần sự cố. Với file riêng đã xác định:

```bash
sudo tail -n 60 /var/log/demoapp/app.log
sudo stat --format='%n: %s bytes; modified=%y' /var/log/demoapp/app.log
```

Ghi lại kích thước và thời điểm, sau đó đo lại cùng file. Phải kiểm tra file có bị xoay giữa hai lần đo không; nếu inode đã đổi hoặc file mới nhỏ hơn, không dùng phép trừ đơn giản để kết luận tốc độ âm.

Ví dụ do bài học đặt ra: cùng một file tăng từ 800 MiB lên 920 MiB trong 5 phút, chưa có rotation. Tốc độ trung bình là:

```text
(920 − 800) / 5 = 24 MiB/phút
Nếu còn 2 GiB khả dụng: 2048 / 24 ≈ 85 phút
```

Đây chỉ là ước lượng thời gian cạn chỗ nếu tốc độ không đổi và không có thành phần khác tiêu thụ. Phải hành động sớm hơn, không đợi hết 85 phút.

Từ mẫu thông điệp, kiểm tra các khả năng:

- Lỗi kết nối lặp lại do cấu hình hoặc dịch vụ phụ thuộc hỏng.
- Mức debug còn bật sau một đợt điều tra.
- Retry không có khoảng nghỉ, một sự kiện bị ghi lặp hoặc vòng chuyển tiếp log.
- Rotation không chạy, hoặc lịch kiểm tra quá thưa so với tốc độ phát sinh.

Ưu tiên sửa lỗi phát dồn tại nguồn nhưng vẫn giữ bản ghi lỗi quan trọng. Không coi việc giảm mức ghi hoặc giới hạn tốc độ là bằng chứng đã sửa sự cố. Các lựa chọn làm giảm dữ liệu thu được cần được đánh giá theo yêu cầu quan sát và lưu giữ của hệ thống.

## 5. Còn chỗ nhưng không ghi được: kiểm tra từng lớp

### 5.1. Danh tính tiến trình và quyền đường dẫn

Không dùng quyền của tài khoản đăng nhập để suy ra quyền của dịch vụ:

```bash
systemctl show demoapp.service \
  -p User -p Group -p DynamicUser -p MainPID
sudo namei -l /var/log/demoapp/app.log
sudo stat --format='%U:%G %a %n' \
  /var/log/demoapp /var/log/demoapp/app.log
```

`namei -l` giúp quan sát owner, group và mode qua từng thành phần đường dẫn, kể cả symlink. Một thư mục cha không cho phép đi xuyên qua có thể chặn truy cập dù file cuối cùng có quyền ghi. [Ubuntu manual: namei](https://manpages.ubuntu.com/manpages/noble/man1/namei.1.html).

Cần phân biệt quyền ghi vào file có sẵn với quyền tạo file trong thư mục. Dịch vụ có thể được phép append file do quản trị viên tạo mà không có quyền tạo file khác. Đây có thể là thiết kế chủ ý, không phải lỗi.

Nếu mode thông thường chưa giải thích được, kiểm tra ACL bằng `getfacl` nếu công cụ đã có. ACL mask có thể giới hạn quyền hiệu lực của nhóm hoặc user được chỉ định. Không sửa ACL hàng loạt để thử vận may. [Ubuntu manual: getfacl](https://manpages.ubuntu.com/manpages/jammy/man1/getfacl.1.html).

### 5.2. Bảo vệ của dịch vụ và hệ điều hành

```bash
systemctl show demoapp.service \
  -p ProtectSystem -p ReadWritePaths -p ReadOnlyPaths -p LogsDirectory
sudo journalctl -k --since '-10 min' -n 150 --no-pager
```

`ProtectSystem=strict` có thể làm cây filesystem chỉ đọc trong môi trường của dịch vụ; `ReadWritePaths` và các thư mục do systemd quản lý có vai trò cấp ngoại lệ phù hợp. Ngoại lệ này không làm một filesystem thực sự chỉ đọc trở thành ghi được, cũng không tự cấp quyền Unix còn thiếu. Cần xét cả hai lớp. [Tài liệu systemd.exec](https://freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Trên Ubuntu, đối chiếu thông báo AppArmor với đúng profile, đường dẫn, thao tác và thời điểm. Có thể có từ chối không hiện thành thông báo, nên không thấy `DENIED` chưa đủ loại trừ AppArmor. Nếu cần điều chỉnh, chỉ mở quyền cần thiết sau khi đánh giá; không tắt AppArmor toàn máy để chữa lỗi ghi log. [Ubuntu Server: AppArmor](https://documentation.ubuntu.com/server/how-to/security/apparmor/).

Nếu các lớp trên đều đúng, kiểm tra quota, thuộc tính file đặc biệt và đường dẫn bên trong container/Snap nếu ứng dụng chạy trong đó. Kết quả nhìn từ host không luôn phản ánh không gian filesystem của tiến trình.

## 6. Ví dụ có lời giải: file mới sai owner sau rotation

### Đề bài

Một máy Ubuntu thực hành được phép quản trị có dịch vụ giả định `demoapp.service`. Ứng dụng mở `/var/log/demoapp/app.log` theo chế độ append cho mỗi lần ghi. Sau lần xoay log gần nhất, dịch vụ vẫn chạy nhưng báo `Permission denied` khi mở file này.

Dữ kiện do bài học đặt ra:

| Kiểm tra | Kết quả |
| --- | --- |
| Danh tính dịch vụ | User `demoapp`, Group `demoapp`, không dùng DynamicUser |
| Mount chứa log | Đọc/ghi; còn 8 GiB; inode dùng 12% |
| Thư mục `/var/log/demoapp` | `root:demoapp`, mode `0750` |
| File `app.log` hiện tại | File thường, không phải symlink; `root:adm`, mode `0640` |
| ACL và lớp bảo vệ | Không có ACL mở rộng hay chính sách chặn đường dẫn |
| Cấu hình rotation đã duyệt | Có dòng `create 0640 root adm` |
| Chính sách quyền dự kiến | File thuộc `demoapp:adm`, mode `0640`; thư mục giữ nguyên |

Hãy xác định nguyên nhân, sửa tối thiểu và nêu cách chứng minh lỗi không tái diễn.

### Tự đối chiếu

**1. Kết luận từ dữ kiện.** Dịch vụ đi xuyên thư mục được qua nhóm `demoapp`, nhưng không sở hữu file mới và không có quyền ghi của nhóm. File `0640 root:adm` chỉ cho owner ghi. Vì vậy, lỗi nằm ở quyền file sau rotation, không phải ở dung lượng.

**2. Khôi phục đúng file trong máy thực hành.** Chỉ sau khi xác nhận đường dẫn, loại file và danh tính đúng như đề:

```bash
sudo chown demoapp:adm -- /var/log/demoapp/app.log
sudo stat --format='%U:%G %a %n' /var/log/demoapp/app.log
```

Lệnh chỉ đổi owner/group của file đã xác định; không sửa đệ quy thư mục log. Không cần cấp quyền cho mọi người hoặc đổi mode `0640`. Với GNU `chown`, cần đặc biệt thận trọng với symlink và đích thực tế trước khi đổi ownership. [Ubuntu manual: chown](https://manpages.ubuntu.com/manpages/noble/man1/chown.1.html).

**3. Sửa nguyên nhân tái diễn.** Trong cấu hình rotation riêng đã được phê duyệt của ứng dụng, đổi dòng tạo file mới thành:

```text
create 0640 demoapp adm
```

`create` xác định mode, owner và group của file mới sau rotation. Kiểm tra cấu hình tổng thể ở chế độ debug:

```bash
sudo logrotate --debug /etc/logrotate.conf
```

Chế độ debug không thay log hay state file. Không thay bằng một lần chạy ép xoay log trên máy thật. Lịch chạy mới quyết định khi nào các ngưỡng được kiểm tra; một ngưỡng kích thước không phải bộ giám sát liên tục. [Ubuntu manual: logrotate](https://manpages.ubuntu.com/manpages/noble/man8/logrotate.8.html).

**4. Kiểm chứng.** Thực hiện một thao tác nghiệp vụ bình thường, an toàn đã được phép trong ứng dụng; xác nhận bản ghi mới xuất hiện ở đúng file, đúng thời gian và không còn lỗi mở file. Lệnh debug chỉ chứng minh cách cấu hình được diễn giải, không chứng minh tiến trình thật đã ghi thành công. Trong môi trường thử nghiệm có dữ liệu giả, kiểm tra qua một chu kỳ rotation được lên kế hoạch. Với ứng dụng giữ file mở lâu, còn cần cơ chế mở lại log do chính ứng dụng hỗ trợ, không áp dụng giả định của ví dụ này.

## 7. Xử lý sức ép dung lượng mà không đánh mất bằng chứng

Nếu thời gian cạn chỗ ngắn, báo người chịu trách nhiệm vận hành và bảo toàn bản ghi liên quan trước. Các hướng xử lý tùy hệ thống gồm cấp thêm dung lượng, mở rộng filesystem theo quy trình lưu trữ, dùng kho lưu trữ được phê duyệt hoặc giảm nguồn phát lỗi bằng cách sửa nguyên nhân. Chuyển nơi ghi log cũng cần kiểm thử quyền, cơ chế reopen và đường chuyển tiếp; không chỉ đổi tên thư mục.

Đối với journal, rà soát các giới hạn `SystemMaxUse`, `SystemKeepFree` hoặc cặp `RuntimeMaxUse`, `RuntimeKeepFree` tương ứng với nơi lưu. Đây là chính sách quản lý dung lượng có thể làm dữ liệu cũ bị loại bỏ, không phải thao tác cứu dữ liệu khi đĩa đã đầy. Không hạ giới hạn trong lúc điều tra nếu chưa đánh giá yêu cầu giữ log và có bản lưu cần thiết. Giới hạn tốc độ cũng có thể bỏ thông điệp, không sửa lỗi tại nguồn. [Tài liệu giới hạn của journald](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

Bài này không hướng dẫn xóa log, làm rỗng file hay vô hiệu hóa thu thập. Nếu tổ chức cần chính sách lưu giữ, hãy thiết kế, duyệt và thử nghiệm nó riêng, bao gồm bản lưu, phân quyền và thời hạn cần giữ.

## 8. Tiêu chí đóng sự cố

Chỉ kết luận đã khôi phục khi có bằng chứng:

- Một sự kiện mới được ghi thành công bởi chính dịch vụ, không chỉ bởi root.
- Filesystem còn cả dung lượng và inode với khoảng dự phòng phù hợp.
- Tốc độ tăng sau sửa nằm trong dự kiến qua một khoảng quan sát đủ đại diện.
- Không còn lỗi ghi mới; bộ chuyển tiếp và đích tập trung nhận được sự kiện nếu có.
- Quyền file vẫn đúng sau chu kỳ rotation thử nghiệm hoặc lần chạy theo lịch tiếp theo.
- Ghi rõ khoảng thời gian có thể mất log, thay đổi đã làm, người phê duyệt và phần còn cần theo dõi.

**Ghi nhớ:** Đo đúng nơi, phân biệt đúng lớp lỗi, sửa tối thiểu và xác nhận bản ghi mới. Dung lượng giảm hoặc thông báo im lặng, đứng riêng, đều chưa phải bằng chứng hệ thống ghi log đã khỏe.

