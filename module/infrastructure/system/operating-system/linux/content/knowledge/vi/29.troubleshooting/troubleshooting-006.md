# Xử lý lỗi phân quyền, ownership và cơ chế bảo mật bổ sung

## Mục tiêu và phạm vi

Bài này thuộc chương **Chẩn đoán sự cố** của Linux, dùng Ubuntu làm môi trường thực hành. Sau bài học, bạn có thể tìm đúng lớp đang chặn một thao tác, sửa phạm vi nhỏ nhất và kiểm tra rằng quyền không bị mở rộng ngoài ý muốn.

Chỉ thực hành trên máy, tài khoản và dữ liệu bạn được phép quản trị. Các lệnh có `sudo` dùng để xem metadata hoặc thực hiện thay đổi đã xác định, không phải cách thay ứng dụng bằng một tiến trình chạy root.

Một báo cáo lỗi hữu ích phải trả lời bốn câu hỏi:

- **Ai** thực hiện: người dùng đăng nhập, tài khoản dịch vụ hay tiến trình trong Snap?
- **Làm gì**: đọc, ghi nội dung, tạo tệp, đổi tên, xóa hay chạy chương trình?
- **Ở đâu**: đường dẫn nào, kể cả thư mục cha và đích của liên kết tượng trưng?
- **Trong ngữ cảnh nào**: terminal, systemd, container hoặc một cơ chế giới hạn ứng dụng?

## 1. Không quy mọi lỗi về chmod

Quyền truy cập truyền thống được gọi là DAC, tức quyền do chủ sở hữu và quản trị viên phân phối. Ngoài DAC, Ubuntu có thể áp dụng AppArmor và các giới hạn riêng cho tiến trình. Một thao tác phải thỏa các điều kiện liên quan; sửa đúng một lớp chưa chắc làm cả thao tác thành công.

| Dấu hiệu | Giả thuyết cần kiểm tra | Chưa thể kết luận |
|---|---|---|
| `Permission denied` | Danh tính, quyền tìm kiếm thư mục, mode, ACL, policy | Chắc chắn thiếu quyền ghi trên tệp cuối |
| `Operation not permitted` | Thuộc tính tệp, đặc quyền cần thiết, policy | Chỉ cần chuyển owner |
| `Read-only file system` | Mount chỉ đọc hoặc không gian mount của dịch vụ | Chỉ cần `chmod +w` |
| Terminal làm được, dịch vụ không làm được | UID/GID thực tế, cấu hình unit, AppArmor, namespace | Ứng dụng phải chạy root |
| APT chạy được nhưng bản Snap bị chặn | Confinement và interface của Snap | Gói Snap dùng sai owner |

Bảng trên là hướng điều tra, không phải ánh xạ duy nhất từ thông báo sang nguyên nhân. Giữ nguyên thông báo lỗi, thời điểm, PID và thao tác gây lỗi trước khi thay đổi hệ thống.

## 2. Đọc đúng permission và ownership

### 2.1. Tệp và thư mục có ý nghĩa quyền khác nhau

| Quyền | Tệp thường | Thư mục |
|---|---|---|
| `r` | Đọc nội dung | Liệt kê tên mục bên trong |
| `w` | Sửa nội dung | Thay đổi các mục tên, thường cần kèm `x` |
| `x` | Cho phép thực thi, còn phụ thuộc định dạng và các lớp khác | Tìm kiếm/traversal: đi qua thư mục để tra cứu tên |

Ví dụ `-rw-r----- appsvc report-data` tương ứng mode `0640`: owner đọc/ghi, group đọc, others không có quyền. Kernel kiểm tra UID/GID, không chỉ chuỗi tên hiển thị. Khi không dùng ACL mở rộng, quyền được xét theo lớp phù hợp: owner, rồi group, rồi others; không cộng các lớp để bù quyền thiếu của owner. Xem [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html).

Để mở `/srv/report-demo/out/result.txt`, tiến trình cần quyền `x` trên từng thư mục đi qua. Tệp cuối có `rw` vẫn không giúp đi qua một thư mục cha bị khóa. Liên kết tượng trưng còn dẫn việc tra cứu sang đường dẫn khác. Đây là lý do phải xem cả đường dẫn thay vì chỉ `ls -l result.txt`. Xem [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html).

### 2.2. Ghi tệp không giống tạo hoặc xóa tệp

Ghi vào một tệp đã tồn tại cần quyền ghi trên tệp. Tạo tệp mới cần quyền thích hợp trên thư mục chứa nó. Xóa tên tệp cũng kiểm tra thư mục chứa tên, không chỉ mode của tệp.

Vì vậy, một tệp chỉ đọc vẫn có thể bị xóa nếu người dùng được sửa thư mục chứa nó. Sticky bit, thường thấy ở `/tmp`, bổ sung hạn chế xóa/đổi tên trong thư mục dùng chung. Nhiều trình soạn thảo lưu bằng cách tạo tệp tạm rồi đổi tên; kiểm tra đọc/ghi trên tệp cũ chưa phản ánh đủ thao tác lưu đó. Xem [unlink(2) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man2/unlink.2.html).

### 2.3. Umask không sửa quyền của tệp cũ

Nếu ứng dụng yêu cầu tạo tệp mode `0666`, umask `0027` cho kết quả `0640`, khi thư mục cha không có default ACL:

```text
mode thực tế = mode yêu cầu & ~umask
0666 & ~0027 = 0640
```

Umask không phải phép trừ và không tự bổ sung quyền mà ứng dụng không yêu cầu. Đổi umask của shell không sửa tệp đã tồn tại hoặc umask của dịch vụ đang chạy. Nếu có default ACL trên thư mục cha, quy tắc kế thừa ACL tham gia việc tạo đối tượng; không áp dụng máy móc công thức trên. Xem [umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html).

## 3. Quy trình chẩn đoán từ bằng chứng

### Bước 1: Xác định tiến trình thực hiện thao tác

Với lỗi ngay trong terminal:

```bash
id
umask
pwd
```

Với dịch vụ systemd, thay tên minh họa bằng unit thật:

```bash
unit=report-demo.service
systemctl status "$unit" --no-pager
sudo journalctl -u "$unit" -b --since "10 minutes ago" --no-pager
systemctl show "$unit" -p MainPID -p User -p Group -p SupplementaryGroups
```

Nếu cần kiểm tra một tiến trình còn tồn tại, dùng PID ghi trong log hoặc PID của worker thực sự truy cập tệp, không mặc định mọi thao tác đều do MainPID thực hiện:

```bash
pid=1234                  # Thay bằng PID đã xác minh, không dùng 0
ps -o pid,ppid,user,group,args -p "$pid"
sudo grep -E '^(Uid|Gid|Groups|Umask|CapEff|NoNewPrivs):' "/proc/$pid/status"
```

Trong `/proc/PID/status`, `Uid` và `Gid` lần lượt có các giá trị real, effective, saved và filesystem; `Groups` là các group bổ sung. Danh tính filesystem liên quan trực tiếp đến truy cập tệp. Thông tin tài khoản trong cơ sở dữ liệu không chứng minh tiến trình cũ đã nhận group mới. Xem [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

Sau khi đổi thành viên group, tạo phiên đăng nhập mới hoặc khởi động lại đúng dịch vụ trong cửa sổ bảo trì, rồi kiểm tra lại tiến trình. Không chỉ dựa vào `id ten-user`.

### Bước 2: Xem metadata của cả đường dẫn

Các lệnh sau chỉ đọc metadata. Đổi đường dẫn minh họa cho đúng sự cố:

```bash
target=/srv/report-demo/out/result.txt
sudo stat -c '%A %a %U:%G %u:%g %n' -- "$target"
sudo namei -l -- "$target"
sudo getfacl -p -- /srv/report-demo /srv/report-demo/out "$target"
```

- `stat` hiển thị mode, owner/group theo tên và theo số.
- `namei -l` tách từng thành phần, kể cả symlink, để tìm thư mục thiếu `x`.
- `getfacl` hiển thị ACL thay vì chỉ chín bit quyền.

Chạy `namei` bằng `sudo` giúp quản trị viên nhìn xuyên các thư mục bị chặn để điều tra; kết quả đó **không phải** phép thử rằng tài khoản ứng dụng truy cập được. Xem [namei(1) của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/namei.1.html).

Nếu tệp chưa được tạo, kiểm tra thư mục cha và thao tác tạo thực tế. Nếu thiếu `getfacl`/`setfacl`, công cụ nằm trong gói `acl`; chỉ cài khi môi trường thực hành hoặc quy trình vận hành cho phép:

```bash
sudo apt install acl
```

### Bước 3: Thử bằng đúng tài khoản, nhưng hiểu giới hạn

Ví dụ kiểm tra đọc một tệp thử nghiệm không nhạy cảm:

```bash
sudo -u appsvc -- id
sudo -u appsvc -- head -n 1 /srv/report-demo/out/test.txt
```

Phép thử này giúp tách vấn đề DAC khỏi khác biệt tài khoản. Nó không tái tạo toàn bộ sandbox systemd, AppArmor profile, môi trường hay namespace của dịch vụ. Kết luận “chạy bằng tài khoản đó được, nên dịch vụ chắc chắn được” là quá sớm.

Với thao tác ghi, dùng đường dẫn thử được thống nhất trước, không thử bằng cách ghi đè dữ liệu đang phục vụ người dùng.

## 4. Sửa DAC và ACL ở phạm vi nhỏ

### 4.1. Chọn đúng loại thay đổi

| Bằng chứng | Thay đổi hợp lý |
|---|---|
| Tệp có UID/GID sai sau khôi phục dữ liệu | Sửa owner/group của đúng đối tượng sau khi đối chiếu danh tính số |
| Owner đúng nhưng mode thiếu quyền được thiết kế | Sửa đúng bit quyền cần thiết |
| Thư mục cha chặn traversal | Cấp `x` cho đúng tài khoản/group hoặc ACL, không mặc định cấp đọc danh sách |
| Cần chia sẻ cho một tài khoản ngoài group sở hữu | Cân nhắc named ACL thay vì đổi owner |
| Tệp mới liên tục có quyền sai | Sửa nơi tạo: ứng dụng, umask, default ACL hoặc cấu hình dịch vụ |

Trước khi sửa, ghi lại mode, UID/GID và ACL. Với một thư mục cụ thể, có thể lưu bản ACL vào tệp riêng được tạo bằng `mktemp`:

```bash
backup=$(mktemp "$HOME/report-permissions.XXXXXX")
sudo getfacl -p /srv/report-demo/out > "$backup"

# Chỉ phục hồi sau khi đã xem đúng nội dung và phạm vi bản sao:
# sudo setfacl --restore="$backup"
```

`setfacl --restore` nhận dạng bản sao do `getfacl` tạo. Bản sao trên chỉ bao phủ một thư mục, không bao gồm mọi tệp con. Xem [setfacl(1)](https://man7.org/linux/man-pages/man1/setfacl.1.html).

Không dùng `chmod -R 777`, `chown -R` trên cây chưa kiểm kê hoặc thêm tài khoản ứng dụng vào group quản trị. Các cách đó làm mất bằng chứng, thay đổi quá nhiều đối tượng và có thể làm lộ dữ liệu.

### 4.2. ACL mask là trần quyền của các entry thuộc group class

Một ACL minh họa:

```text
user::rwx
user:report-reader:rwx       #effective:r-x
group::r-x
mask::r-x
other::---
```

Entry `report-reader:rwx` chỉ có hiệu lực `r-x` do giao với `mask::r-x`. Mask giới hạn named user, owning group và named group; không giới hạn entry owner `user::` hoặc `other::`. Khi ACL có mask, các bit group do `ls -l` hiển thị tương ứng mask, không nhất thiết là quyền của riêng owning group. Xem [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

Đừng tăng mask lên `rwx` chỉ để sửa một người: những entry khác đang bị mask giới hạn cũng có thể nhận thêm quyền. `chmod g+w` trên tệp có ACL mở rộng cũng có thể thay mask.

Nếu mask hiện tại đã cho phép `r-x` và mục tiêu chỉ là cấp đọc/traversal cho một tài khoản đã tồn tại, ví dụ sửa hẹp là:

```bash
sudo setfacl -n -m u:report-reader:r-x /srv/report-demo/out
sudo getfacl -p /srv/report-demo/out
```

`-n` giữ nguyên mask thay vì tự tính lại. Nếu mask thiếu quyền cần thiết, phải đánh giá tất cả entry bị ảnh hưởng trước khi sửa mask. Default ACL chỉ khởi tạo ACL cho đối tượng mới, không tự cập nhật mọi tệp cũ. Xem quy tắc [điều chỉnh mask của setfacl](https://man7.org/linux/man-pages/man1/setfacl.1.html).

## 5. Khi mode và owner đã đúng

### 5.1. Mount và thuộc tính tệp

```bash
sudo findmnt --target /srv/report-demo/out -o TARGET,SOURCE,FSTYPE,OPTIONS
sudo lsattr -d /srv/report-demo/out
sudo lsattr /srv/report-demo/out/result.txt
```

`findmnt --target` tìm filesystem chứa đường dẫn. Nếu tệp chưa tồn tại, dùng thư mục cha. Chỉ định cột đầu ra giúp so sánh kết quả rõ ràng. Xem [findmnt(8)](https://man7.org/linux/man-pages/man8/findmnt.8.html).

- Mount `ro` không cho ghi dù mode có `w`.
- `noexec` có thể chặn việc chạy trực tiếp chương trình dù có bit `x`.
- `nosuid` liên quan đến hiệu lực setuid/setgid và file capabilities, không phải quyền ghi thông thường.
- Với NFS, CIFS hoặc filesystem không lưu quyền Unix theo cách thông thường, phải kiểm tra thêm ánh xạ danh tính và chính sách phía máy chủ/mount.

Đừng tự remount thành `rw` khi kernel vừa chuyển filesystem sang chỉ đọc vì lỗi I/O. Xem log kernel và xử lý sự cố lưu trữ trước. Ý nghĩa các mount option được mô tả trong [mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html).

Thuộc tính `i` làm tệp immutable, hạn chế sửa, xóa, đổi tên và nhiều thay đổi metadata. Thuộc tính `a` chỉ cho ghi nối thêm. Chúng độc lập với `rwx`; mức hỗ trợ tùy filesystem. Không tự gỡ thuộc tính bảo vệ của tệp hệ thống chỉ vì ứng dụng báo lỗi. Xem [chattr(1)](https://man7.org/linux/man-pages/man1/chattr.1.html).

### 5.2. Giới hạn riêng của systemd

```bash
systemctl cat report-demo.service
systemctl show report-demo.service \
  -p ProtectSystem -p ProtectHome -p PrivateTmp \
  -p ReadWritePaths -p ReadOnlyPaths -p InaccessiblePaths
```

Ví dụ một unit có `ProtectSystem=strict` nhưng cần ghi trạng thái vào `/srv/report-demo/out`. Sau khi xác minh đây là nơi ứng dụng được phép ghi, một drop-in có thể giữ hardening và thêm đúng ngoại lệ:

```ini
[Service]
ReadWritePaths=/srv/report-demo/out
```

Tạo/sửa qua `sudo systemctl edit report-demo.service`, sau đó `daemon-reload` và khởi động lại dịch vụ khi được phép. Thư mục cần tồn tại và DAC/ACL vẫn phải cho tài khoản dịch vụ ghi. Ngoại lệ này không làm filesystem có superblock chỉ đọc thành ghi được.

`ProtectHome` có thể khiến dữ liệu trong home không truy cập được; `PrivateTmp` khiến `/tmp` của dịch vụ không giống `/tmp` bạn quan sát từ terminal. Không tắt toàn bộ hardening để sửa một đường dẫn. Xem [systemd.exec(5), phiên bản 255](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html); dùng `man systemd.exec` để đối chiếu bản cài trên máy.

### 5.3. AppArmor trên Ubuntu

AppArmor giới hạn hành vi của ứng dụng theo profile, bổ sung cho DAC. Tài khoản có quyền Unix hoặc chạy bằng root vẫn có thể bị profile chặn. Trước hết xác định profile và tiến trình liên quan. Xem [tổng quan AppArmor của Ubuntu](https://documentation.ubuntu.com/security/security-features/privilege-restriction/apparmor/).

```bash
sudo aa-status
sudo journalctl -k -b --since "10 minutes ago" --no-pager \
  | grep 'apparmor="DENIED"'
```

Đối chiếu `profile`, `operation`, `name`, `pid/comm` và `requested_mask/denied_mask` với đúng lần tái hiện. Không lấy một denial của ứng dụng khác làm nguyên nhân. Không có dòng denial cũng chưa loại trừ AppArmor: có explicit deny không ghi log theo cách thông thường.

Nếu truy cập thực sự cần thiết, ưu tiên đường dẫn chuẩn được policy cho phép hoặc sửa rule hẹp trong local include mà profile có sử dụng. Lưu bản cũ, rà soát rule, nạp lại đúng profile và thử lại khi vẫn enforce. `aa-logprof` hỗ trợ xem đề xuất; không chấp nhận mọi quyền một cách tự động. Không tắt AppArmor toàn hệ thống để chữa một ứng dụng. Xem [Ubuntu: chẩn đoán denial và tùy biến profile](https://ubuntu.com/server/docs/how-to/security/apparmor/).

### 5.4. Ứng dụng cài bằng Snap

Snap strict confinement dùng nhiều cơ chế, gồm AppArmor và seccomp. DAC đúng chưa đảm bảo Snap được truy cập tùy ý vào filesystem. Xem [chính sách bảo mật của Snap](https://snapcraft.io/docs/explanation/security/security-policies/).

```bash
snap info ten-snap
snap connections ten-snap
```

Thay `ten-snap` bằng tên thật. Kiểm tra confinement, interface và vị trí dữ liệu ứng dụng được hỗ trợ. Chỉ kết nối interface có nhu cầu hợp lệ sau khi hiểu phạm vi quyền; đừng sửa profile do snapd sinh hoặc chuyển sang chế độ ít giới hạn hơn như một “bản sửa phân quyền”.

## 6. Thực hành trọng tâm: thư mục con đúng owner nhưng vẫn không ghi được

### Bối cảnh và điều kiện

Bạn quản trị một Ubuntu VM thử nghiệm có `sudo`, dùng filesystem Linux hỗ trợ quyền Unix, chẳng hạn ext4. Một tài khoản dịch vụ chỉ được ghi báo cáo trong `/srv/permission-lab/reports`. Dữ liệu thực hành không nhạy cảm.

Bài này cố ý tạo lỗi ở **thư mục cha**, không triển khai dịch vụ thật hoặc tạo AppArmor profile. Các đầu ra dưới đây là kỳ vọng để tự đối chiếu, không phải kết quả đã chạy trên máy của bạn.

Tên tài khoản/group `perm-lab-svc` và đường dẫn `/srv/permission-lab` phải chưa tồn tại. Kiểm tra:

```bash
getent passwd perm-lab-svc
getent group perm-lab-svc
sudo ls -ld /srv/permission-lab
```

Hai lệnh `getent` phải không tìm thấy bản ghi; lệnh `ls` phải báo đường dẫn không tồn tại. **Nếu có sẵn bất kỳ đối tượng nào, dừng bài thực hành, không sửa hoặc xóa chúng.**

### Bước 1: Tạo trạng thái lỗi có kiểm soát

```bash
sudo useradd --system --user-group --no-create-home \
  --shell /usr/sbin/nologin perm-lab-svc

sudo install -d -o root -g root -m 0700 /srv/permission-lab
sudo install -d -o perm-lab-svc -g perm-lab-svc -m 0750 \
  /srv/permission-lab/reports

sudo -u perm-lab-svc -- id
sudo -u perm-lab-svc -- sh -c \
  'umask 0027; printf "%s\n" "ok" > /srv/permission-lab/reports/result.txt'
```

Lệnh ghi cuối phải thất bại vì không đi qua được `/srv/permission-lab`. Shell báo `Permission denied` khi mở đường dẫn chuyển hướng, dù `reports` thuộc tài khoản dịch vụ. Tài khoản có shell `nologin` không đăng nhập tương tác, nhưng quản trị viên vẫn có thể thực hiện lệnh thử cụ thể bằng `sudo -u`.

### Bước 2: Tìm vị trí chặn trước khi sửa

```bash
sudo namei -l /srv/permission-lab/reports/result.txt
sudo stat -c '%A %a %U:%G %n' \
  /srv/permission-lab /srv/permission-lab/reports
```

Metadata quan trọng phải tương đương:

```text
drwx------ 700 root:root /srv/permission-lab
drwxr-x--- 750 perm-lab-svc:perm-lab-svc /srv/permission-lab/reports
```

`result.txt` chưa tồn tại là bình thường. Tài khoản dịch vụ không phải owner `root`, không có quyền từ group/others trên thư mục cha. Đổi mode của riêng `reports` sang `0777` vẫn không giải quyết được điểm chặn này.

### Bước 3: Sửa nhỏ nhất theo thiết kế

Cho group riêng của tài khoản dịch vụ quyền đi qua thư mục cha, nhưng không đọc danh sách và không sửa thư mục cha:

```bash
sudo chgrp perm-lab-svc /srv/permission-lab
sudo chmod 0710 /srv/permission-lab
```

Kết quả mong muốn:

```text
drwx--x--- 710 root:perm-lab-svc /srv/permission-lab
```

Đây là thay đổi có chủ đích cho lab có group riêng, không phải khuyến nghị đổi group của `/srv` hoặc mở mọi thư mục cha trên máy thật. Kiểm tra thêm quyền `x` trên `/` và `/srv` nếu VM đã được harden khác mặc định.

### Bước 4: Kiểm tra chức năng và giới hạn quyền

```bash
sudo -u perm-lab-svc -- sh -c \
  'umask 0027; printf "%s\n" "ok" > /srv/permission-lab/reports/result.txt'
sudo -u perm-lab-svc -- cat /srv/permission-lab/reports/result.txt
sudo stat -c '%a %U:%G %n' /srv/permission-lab/reports/result.txt

# Phép thử âm: tài khoản không liên quan không được đọc báo cáo.
sudo -u nobody -- cat /srv/permission-lab/reports/result.txt
```

Kỳ vọng:

- Tạo và đọc bằng `perm-lab-svc` thành công, nội dung là `ok`.
- Tệp mới có mode `640`, owner/group `perm-lab-svc:perm-lab-svc` trong điều kiện lab không có default ACL kế thừa.
- `nobody` nhận `Permission denied`. Không sửa thêm để làm phép thử âm này thành công.

Nếu kết quả khác, đọc lại ACL, mount và log thay vì tự tăng quyền. Lab chỉ chứng minh đã sửa được DAC của đường dẫn; dịch vụ thật còn phải được kiểm tra trong chính ngữ cảnh chạy của nó.

### Bước 5: Thu dọn đúng đối tượng đã tạo

Chỉ chạy nếu bạn đã tự tạo các đối tượng ở bước 1, không có tiến trình khác dùng tài khoản và không thêm dữ liệu cần giữ:

```bash
sudo rm -- /srv/permission-lab/reports/result.txt
sudo rmdir -- /srv/permission-lab/reports
sudo rmdir -- /srv/permission-lab
sudo userdel perm-lab-svc
if getent group perm-lab-svc >/dev/null; then
  sudo groupdel perm-lab-svc
fi
```

Nếu một bước thất bại, dừng và kiểm tra nguyên nhân; không thay bằng xóa đệ quy. `rmdir` cố ý từ chối thư mục còn dữ liệu ngoài dự kiến.

## 7. Tiêu chí kết thúc một sự cố phân quyền

Một sự cố chỉ nên đóng khi đã có đủ:

1. Ghi được danh tính, đường dẫn, thao tác lỗi và bằng chứng chỉ ra lớp gây chặn.
2. Chỉ thay đổi owner, mode, ACL hoặc policy thực sự liên quan; có cách phục hồi.
3. Chức năng thật chạy lại bằng tài khoản và ngữ cảnh triển khai thật.
4. Phép thử âm xác nhận tài khoản không liên quan vẫn bị từ chối.
5. Đối tượng mới do ứng dụng tạo có quyền đúng, kể cả sau lần khởi động lại hoặc tạo báo cáo kế tiếp.
6. AppArmor, hardening và confinement cần thiết vẫn được giữ; không còn biện pháp tạm thời mở rộng quyền.

Điểm cần nhớ: **xác định ai đang làm gì trên toàn bộ đường dẫn, rồi sửa đúng lớp bằng quyền tối thiểu**. Một lệnh thành công với root không thay thế được bằng chứng rằng ứng dụng đã được cấu hình đúng.
