# Thiết lập nhóm người dùng, sudo và thư mục chia sẻ theo phân quyền

## 1. Mục tiêu và phạm vi

Bài thực hành tổng hợp của module OPERATING_SYSTEM_LINUX kết hợp quản lý tài khoản, nhóm, quyền trên hệ thống tệp và ủy quyền quản trị trên Ubuntu. Sau bài này, bạn cần chứng minh được **ai được làm gì**, thay vì chỉ đưa ra một thư mục có vẻ đã chia sẻ thành công.

Kết quả cần đạt:

- Hai thành viên cùng tạo và sửa tài liệu trong một thư mục dự án.
- Một người chỉ đọc được tài liệu, không được tạo, sửa hay xóa.
- Người ngoài dự án không truy cập được.
- Chỉ một thành viên được dùng sudo cho đúng một thao tác dịch vụ đã duyệt.
- Tệp và thư mục con mới nhận quyền phù hợp; có kiểm thử cả việc được phép lẫn việc bị từ chối.
- Biết chẩn đoán một lỗi ACL và thu hồi quyền mà không nhầm dữ liệu tài khoản với quyền của phiên đang chạy.

Đây là bài về **phân quyền cục bộ**. Nó không thiết lập SMB/NFS, không mở chia sẻ qua mạng, không cấu hình SSH và không thay thế một hệ thống quản lý tài liệu có lịch sử phiên bản.

## 2. Đề bài

### 2.1. Môi trường được phép

Dùng một **máy ảo Ubuntu Server 24.04 LTS dùng một lần**, chạy systemd, hệ thống tệp cục bộ hỗ trợ POSIX ACL, chẳng hạn ext4. Tạo snapshot trước khi bắt đầu. Dùng tài khoản quản trị được tạo lúc cài Ubuntu, có sudo hợp lệ; không thực hành trên máy sản xuất, máy dùng chung hoặc tài khoản của người khác.

Các lệnh bên dưới là kịch bản để người học thực hiện trong máy ảo. Kết quả nêu trong bài là **kết quả mong đợi**, không phải biên bản đã chạy trên một máy cụ thể.

Bài sẽ cài gói `acl` và `cron`, tạo bốn tài khoản, ba nhóm, một thư mục dự án và một sudoers drop-in. Cài `cron` có thể khởi động dịch vụ này. Chỉ khởi động lại cron trên máy ảo không có công việc quan trọng. Cần mạng tới kho APT đã cấu hình; không cần Snap hay nâng cấp LTS để hoàn thành bài.

Giữ nguyên một terminal quản trị trong suốt quá trình sửa sudoers. Không cấp quyền sudo toàn hệ thống cho tài khoản thực hành. Ubuntu phân biệt tài khoản thường với tài khoản được ủy quyền quản trị; thành viên nhóm `sudo` thường có quyền quản trị rộng theo cấu hình mặc định. [Tài liệu quản lý người dùng Ubuntu](https://ubuntu.com/server/docs/how-to/security/user-management/)

### 2.2. Dữ kiện và ma trận quyền

Các tên dưới đây chỉ dành cho bài này và phải chưa tồn tại:

| Đối tượng | Vai trò |
|---|---|
| `labalice` | Biên tập viên, đồng thời là người vận hành được ủy quyền hẹp |
| `labbob` | Biên tập viên |
| `labcarol` | Người xem, chỉ đọc |
| `labguest` | Người ngoài dự án |
| `labedit` | Nhóm được đọc, ghi và thao tác mục trong thư mục chung |
| `labread` | Nhóm chỉ đọc và đi qua thư mục |
| `labops` | Nhóm được ủy quyền đúng một lệnh sudo |
| `/srv/labshare` | Thư mục dự án, chủ sở hữu là root, nhóm sở hữu là `labedit` |

| Hành động | Alice | Bob | Carol | Guest |
|---|---|---|---|---|
| Liệt kê, đi vào thư mục và đọc tệp văn bản | Có | Có | Có | Không |
| Tạo thư mục con, tạo và sửa tệp chia sẻ | Có | Có | Không | Không |
| Xóa tệp do biên tập viên khác tạo | Có | Có | Không | Không |
| Đổi quyền thư mục gốc của dự án | Không | Không | Không | Không |
| Chạy `systemctl restart cron.service` qua sudo | Có | Không | Không | Không |
| Chạy lệnh quản trị khác qua sudo | Không | Không | Không | Không |

Giả định các biên tập viên hợp tác và tin cậy nhau. Quyền xóa chéo là chủ ý của đề bài, không phải lỗi. Nếu yêu cầu là mỗi người chỉ được xóa tệp của mình, cần thiết kế khác, chẳng hạn sticky bit. Nếu yêu cầu người tạo tệp cũng không được thay quyền của tệp, mô hình chia sẻ do người dùng sở hữu ở đây chưa đủ.

### 2.3. Bằng chứng cần nộp

Trước khi xem hướng dẫn, hãy viết phương án của bạn, gồm:

1. Thành viên từng nhóm và lý do không đưa họ vào nhóm `sudo`.
2. Quyền thư mục gốc, cơ chế kế thừa nhóm và quyền của dữ liệu mới.
3. Một dòng sudoers giới hạn cả chương trình lẫn đối số.
4. Ít nhất ba phép thử được phép và bốn phép thử bị từ chối.
5. Cách kiểm tra quyền thực của phiên đăng nhập và cách thu hồi.

Khi thực hành, lưu lại `id`, `getfacl`, `sudo -l`, mã thoát và thông báo lỗi liên quan. Không lưu mật khẩu hoặc nội dung nhạy cảm vào báo cáo.

---

## 3. Các nguyên tắc dùng để giải bài

### 3.1. Quyền trên tệp khác quyền trên thư mục

| Quyền | Tệp thường | Thư mục |
|---|---|---|
| `r` | Đọc nội dung | Đọc danh sách tên mục |
| `w` | Thay đổi nội dung | Thay đổi các mục, thường cần thêm `x` |
| `x` | Thực thi | Tìm kiếm, đi qua thư mục |

Đọc được tệp còn cần quyền đi qua từng thư mục cha. Vì vậy, tệp có quyền đọc vẫn có thể báo `Permission denied` nếu một thành phần đường dẫn chặn truy cập. [Ubuntu manpage: path_resolution(7)](https://manpages.ubuntu.com/manpages/noble/man7/path_resolution.7.html)

Không dùng `sudo cat` để chứng minh người xem đọc được: khi đó bạn đang thử bằng quyền cao hơn, không phải bằng danh tính người xem.

### 3.2. Ba cơ chế bổ sung cho nhau

- **Nhóm bổ sung** xác định thành viên theo vai trò. Không cần đổi nhóm chính riêng của từng người.
- **Setgid trên thư mục** làm dữ liệu tạo mới kế thừa nhóm sở hữu của thư mục. Bit này không tự cấp quyền ghi. Trên Linux, thư mục con mới còn kế thừa setgid. [GNU Coreutils: các bit quyền đặc biệt](https://www.gnu.org/s/coreutils/manual/coreutils.pdf#page=255)
- **ACL** biểu diễn thêm nhóm người xem bên cạnh nhóm sở hữu. Access ACL áp dụng cho đối tượng hiện tại; default ACL trên thư mục dùng để khởi tạo quyền cho đối tượng tạo mới.

ACL mask là trần quyền của nhóm sở hữu và các mục user/group được đặt tên, không phải trần của chủ sở hữu hay `other`. Khi có mask, phần quyền nhóm trong `ls -l` phản ánh mask, nên phải đọc `getfacl` để hiểu quyền có hiệu lực. [Ubuntu manpage: acl(5)](https://manpages.ubuntu.com/manpages/noble/man5/acl.5.html)

Không có default ACL, quyền tạo mới thường được tính từ mode mà chương trình yêu cầu và umask. Khi có default ACL, hệ thống dùng ACL kế thừa, vẫn loại các bit không được mode tạo tệp cho phép. Vì thế, tệp văn bản được tạo với mode `0666` không tự có quyền thực thi; chương trình tạo với mode `0600` vẫn có thể khiến nhóm không truy cập được. Default ACL không sửa tệp cũ và không ngăn ứng dụng đổi quyền về sau. [Ubuntu manpage: umask(2)](https://manpages.ubuntu.com/manpages/noble/man2/umask.2.html)

---

## 4. Hướng dẫn thực hiện

Các khối ghi **Terminal quản trị** chạy bằng tài khoản quản trị ban đầu. Chỉ khối được đánh dấu riêng mới chạy trong shell của Alice.

### Bước 1: Kiểm tra trước khi thay đổi

**Terminal quản trị:**

~~~bash
whoami
id
cat /etc/os-release
ps -p 1 -o comm=
sudo -v

getent passwd labalice labbob labcarol labguest
getent group labedit labread labops
sudo ls -ld /srv/labshare /etc/sudoers.d/70-labops
~~~

Mong đợi:

- Hệ điều hành là Ubuntu 24.04 và PID 1 là systemd.
- `sudo -v` thành công với quyền quản trị sẵn có.
- Các truy vấn tên thực hành không trả về đối tượng; hai đường dẫn đích chưa tồn tại.

Việc truy vấn tên hoặc đường dẫn chưa tồn tại trả mã khác 0 ở bước này là bình thường. Nếu bất kỳ tên hay đường dẫn đích nào đã tồn tại, **dừng lại**: không tái sử dụng tài khoản, không sửa nhóm và không ghi đè dữ liệu không rõ nguồn gốc. Khôi phục máy ảo sạch cho đúng đề bài.

Cài công cụ:

~~~bash
sudo apt update
sudo apt install acl cron
command -v getfacl setfacl systemctl visudo
systemctl show cron.service -p LoadState -p FragmentPath -p DropInPaths
~~~

Chỉ tiếp tục nếu lệnh cài đặt thành công, công cụ có mặt và `LoadState=loaded`. Chính sách bên dưới dùng đường dẫn `/usr/bin/systemctl`; xác minh nó đúng trên máy thực hành.

### Bước 2: Tạo danh tính và gán nhóm

**Terminal quản trị:**

~~~bash
sudo addgroup labedit
sudo addgroup labread
sudo addgroup labops

sudo adduser --disabled-password --gecos "" labalice
sudo adduser --disabled-password --gecos "" labbob
sudo adduser --disabled-password --gecos "" labcarol
sudo adduser --disabled-password --gecos "" labguest

sudo usermod -aG labedit,labops labalice
sudo usermod -aG labedit labbob
sudo usermod -aG labread labcarol

sudo passwd labalice

id labalice
id labbob
id labcarol
id labguest
getent group labedit labread labops
~~~

Đặt mật khẩu riêng cho Alice tại lời nhắc của `passwd`, không ghi mật khẩu vào câu lệnh. Ba tài khoản còn lại chưa cần mật khẩu vì quản trị viên sẽ mở tiến trình thử dưới danh tính của họ.

`usermod -aG` thêm nhóm bổ sung mà không thay danh sách nhóm cũ. Bỏ `-a` có thể loại người dùng khỏi các nhóm bổ sung khác. [Ubuntu manpage: usermod(8)](https://manpages.ubuntu.com/manpages/noble/man8/usermod.8.html)

Kết quả phải đúng ma trận: Alice có `labedit` và `labops`; Bob chỉ có `labedit` trong ba nhóm thực hành; Carol có `labread`; Guest không có nhóm thực hành nào. Các nhóm riêng cùng tên tài khoản là bình thường. Không tài khoản nào trong bốn tài khoản này được có nhóm `sudo`.

`id labalice` đọc thông tin tài khoản hiện tại. `id` chạy bên trong shell Alice cho biết nhóm của tiến trình đó. Thay đổi nhóm không cập nhật ngược mọi tiến trình đã chạy: đăng xuất rồi đăng nhập lại, hoặc mở một tiến trình thử mới. Đừng cho rằng mở thêm tab từ cùng phiên cũ luôn làm mới nhóm.

### Bước 3: Tạo thư mục gốc và ACL

**Terminal quản trị:**

~~~bash
sudo mkdir /srv/labshare
sudo chown root:labedit /srv/labshare
sudo chmod 2770 /srv/labshare

sudo setfacl -m g:labread:r-x,m::rwx /srv/labshare
sudo setfacl -d -m u::rwx,g::rwx,g:labread:r-x,m::rwx,o::--- /srv/labshare

ls -ld /srv/labshare
getfacl /srv/labshare
~~~

Ý nghĩa `2770`: bật setgid, chủ sở hữu và nhóm sở hữu có `rwx`, người ngoài không có quyền. Sau đó ACL bổ sung quyền xem cho `labread`. Chủ sở hữu thư mục là root để biên tập viên không tự đổi chính sách của thư mục gốc.

Trong `getfacl`, cần thấy các mục sau; thứ tự hiển thị nhóm có thể khác:

~~~text
# owner: root
# group: labedit
# flags: -s-
user::rwx
group::rwx
group:labread:r-x
mask::rwx
other::---
default:user::rwx
default:group::rwx
default:group:labread:r-x
default:mask::rwx
default:other::---
~~~

`setfacl -m` sửa các mục đã chỉ định; `-d` tác động default ACL. Bài đặt mask tường minh để kết quả dễ đối chiếu. Nếu báo hệ thống tệp không hỗ trợ ACL hoặc lệnh trả mã khác 0, không tiếp tục như thể cấu hình đã thành công. [Ubuntu manpage: setfacl(1)](https://manpages.ubuntu.com/manpages/noble/man1/setfacl.1.html)

Không dùng `chmod -R 777`, không cấp quyền cho `other` và không đổi chủ sở hữu thư mục gốc sang một biên tập viên để chữa lỗi.

### Bước 4: Tạo dữ liệu bằng danh tính thật của người dùng

**Terminal quản trị:**

~~~bash
sudo -u labalice -- id
sudo -u labalice -- sh -c 'umask 077; printf "Alice: ban thao dau tien\n" > /srv/labshare/notes.txt'
sudo -u labalice -- mkdir /srv/labshare/subdir
sudo -u labalice -- sh -c 'printf "Tai lieu con\n" > /srv/labshare/subdir/detail.txt'
sudo -u labalice -- touch /srv/labshare/delete-check.txt

sudo -u labbob -- sh -c 'printf "Bob: bo sung noi dung\n" >> /srv/labshare/notes.txt'
sudo -u labbob -- sh -c 'printf "Tep cua Bob\n" > /srv/labshare/bob.txt'

ls -ld /srv/labshare/subdir
ls -l /srv/labshare/notes.txt /srv/labshare/bob.txt
getfacl /srv/labshare/notes.txt /srv/labshare/subdir /srv/labshare/subdir/detail.txt
~~~

Các lệnh ngoài dùng sudo vì quản trị viên được phép giả lập danh tính để thử nghiệm. Bên trong, thao tác tệp chạy bằng UID và nhóm của người dùng đích, **không phải root**. Dấu chuyển hướng nằm trong chuỗi truyền cho `sh -c`, nên chính shell của người dùng đích mở tệp.

Đối chiếu:

- `notes.txt` có owner Alice, group `labedit`.
- Bob nối được nội dung dù không sở hữu tệp.
- Với tệp văn bản mới này, mask dự kiến là `rw-`, nhóm sở hữu có quyền hiệu lực `rw-`, nhóm `labread` có quyền hiệu lực `r--`.
- `subdir` có nhóm `labedit`, setgid và default ACL; Carol đọc được cả tài liệu con.
- Umask `077` trong lệnh tạo đầu tiên không làm mất quyền chia sẻ do default ACL của thư mục, với cách tạo tệp thông thường trong ví dụ.

Đây không phải cam kết cho mọi trình soạn thảo. Sao chép giữ nguyên quyền, di chuyển tệp từ nơi khác hoặc ứng dụng thay tệp bằng thao tác riêng có thể cho kết quả khác. Phải thử đúng ứng dụng sẽ dùng trước khi triển khai thật.

### Bước 5: Kiểm thử quyền thư mục, kể cả các trường hợp từ chối

Chạy từng lệnh và ghi mã thoát ngay sau nó. Không bật `set -e` trong phiên này vì các ca từ chối được kỳ vọng trả mã khác 0.

**Terminal quản trị, ca thành công:**

~~~bash
sudo -u labcarol -- ls /srv/labshare
sudo -u labcarol -- cat /srv/labshare/notes.txt
sudo -u labcarol -- cat /srv/labshare/subdir/detail.txt
sudo -u labbob -- test -w /srv/labshare/notes.txt
printf 'rc=%s\n' "$?"
~~~

Tất cả phải thành công, mã thoát bằng 0. Tiếp theo là **các ca phải thất bại**:

~~~bash
sudo -u labcarol -- sh -c 'printf "KHONG DUOC GHI\n" >> /srv/labshare/notes.txt'
printf 'rc=%s\n' "$?"

sudo -u labcarol -- touch /srv/labshare/carol.txt
printf 'rc=%s\n' "$?"

sudo -u labcarol -- rm -- /srv/labshare/delete-check.txt
printf 'rc=%s\n' "$?"

sudo -u labguest -- ls /srv/labshare
printf 'rc=%s\n' "$?"

sudo -u labguest -- cat /srv/labshare/notes.txt
printf 'rc=%s\n' "$?"

sudo -u labalice -- chmod o+rwx /srv/labshare
printf 'rc=%s\n' "$?"
~~~

Các mã phải khác 0, đi kèm lỗi quyền thích hợp như `Permission denied` hoặc `Operation not permitted`. Một lệnh thất bại do sai đường dẫn, thiếu chương trình hoặc sudo bên ngoài bị từ chối **không chứng minh** ACL đúng. Xác minh quản trị viên đã chạy được phép thử và đối tượng đích tồn tại.

Nếu bất kỳ ca nào thành công ngoài dự kiến, dừng và sửa cấu hình trước khi tiếp tục. Không xem một kết quả bất ngờ là vô hại chỉ vì đây là máy ảo.

Cuối cùng, chứng minh quyền xóa chéo có chủ đích:

~~~bash
sudo -u labbob -- rm -- /srv/labshare/delete-check.txt
printf 'rc=%s\n' "$?"
~~~

Kỳ vọng mã 0. Quyền xóa một mục phụ thuộc chủ yếu vào thư mục chứa nó, không đồng nghĩa quyền sửa nội dung tệp. Không bật sticky bit trong phương án này vì nó sẽ thay đổi yêu cầu xóa chéo của đề bài.

### Bước 6: Ủy quyền sudo cho đúng một thao tác

Tách quyền sửa tài liệu khỏi quyền vận hành. Alice chỉ được khởi động lại cron; không được sửa cấu hình cron, tệp thực thi, unit systemd hay chính sách sudo.

**Terminal quản trị:**

~~~bash
systemctl show cron.service -p FragmentPath -p DropInPaths
namei -l /usr/bin/systemctl /usr/sbin/cron /etc/crontab /etc/cron.d
sudo -u labalice -- test -w /usr/sbin/cron
printf 'rc=%s\n' "$?"
sudo -u labalice -- test -w /etc/cron.d
printf 'rc=%s\n' "$?"
~~~

Hai `test -w` phải trả mã khác 0. Kiểm tra thêm đường dẫn unit/drop-in thực tế do `systemctl show` trả về, kể cả các thư mục cha: Alice và các nhóm thực hành không được ghi vào chúng. Không đặt mã hoặc cấu hình được root thực thi trong `/srv/labshare`.

Dùng công cụ chuyên dụng để tạo drop-in:

~~~bash
sudo visudo -f /etc/sudoers.d/70-labops
~~~

Chỉ nhập dòng sau:

~~~sudoers
%labops ALL=(root) PASSWD: /usr/bin/systemctl restart cron.service
~~~

Sau khi lưu:

~~~bash
sudo chown root:root /etc/sudoers.d/70-labops
sudo chmod 0440 /etc/sudoers.d/70-labops
sudo visudo -cf /etc/sudoers.d/70-labops
sudo visudo -c
sudo -l -U labalice
sudo -l -U labbob
~~~

Cả hai lần kiểm tra cú pháp phải thành công. Kiểm tra toàn bộ bằng `visudo -c` còn giúp phát hiện lỗi từ cấu hình được include. Không ép lưu khi visudo báo lỗi. [Ubuntu manpage: visudo(8)](https://manpages.ubuntu.com/manpages/noble/man8/visudo.8.html)

Giải nghĩa chính sách:

- `%labops`: áp dụng cho nhóm vận hành, không phải tài khoản tên labops.
- `ALL` ở vị trí host là phạm vi máy chủ, **không** phải mọi lệnh.
- `(root)`: chỉ định tài khoản đích.
- `PASSWD:`: yêu cầu xác thực theo chính sách, có thể dùng dấu xác thực còn hiệu lực; không phải lời hứa hỏi lại mật khẩu cho mọi lần chạy.
- Đường dẫn và đối số cố định chỉ cho phép lệnh nêu trên, không mở toàn bộ systemctl.

Không thêm wildcard, shell, trình soạn thảo hay `NOPASSWD: ALL`. Một quy tắc hẹp không hủy quyền rộng được cấp ở quy tắc khác, nên phải xem **quyền tổng hợp** qua `sudo -l`. [Ubuntu manpage: sudoers(5)](https://manpages.ubuntu.com/manpages/noble/man5/sudoers.5.html)

Tên drop-in không có dấu chấm hay dấu `~` để tránh bị bộ đọc thư mục sudoers bỏ qua. Nếu kết quả `sudo -l -U labalice` không có đúng lệnh được cấp hoặc có quyền rộng khác, chưa đạt bài.

### Bước 7: Kiểm thử sudo trong shell Alice

**Terminal quản trị**, mở shell mới:

~~~bash
sudo -iu labalice
~~~

**Bây giờ đang ở shell Alice**, không phải terminal quản trị:

~~~bash
whoami
id
sudo -k
sudo -l

sudo /usr/bin/systemctl restart cron.service
printf 'rc=%s\n' "$?"
systemctl is-active cron.service

sudo /usr/bin/id
printf 'rc=%s\n' "$?"

sudo -l /usr/bin/systemctl stop cron.service
printf 'rc=%s\n' "$?"

sudo -l /usr/bin/systemctl restart cron.service --no-block
printf 'rc=%s\n' "$?"

exit
~~~

Nhập **mật khẩu Alice** nếu được hỏi. Kết quả cần ghi:

| Phép thử | Kỳ vọng |
|---|---|
| `whoami`, `id` | Là Alice, có `labops`, không có nhóm `sudo` |
| `sudo -l` | Chỉ có quyền thực hành hẹp, không có mọi lệnh |
| Restart đúng cron | Mã 0; dịch vụ sau đó ở trạng thái `active` |
| `sudo /usr/bin/id` | Bị chính sách từ chối, không in ra danh tính root |
| Truy vấn quyền lệnh stop | Mã khác 0, không được phép |
| Truy vấn quyền lệnh có đối số thêm | Mã khác 0, không được phép |

Hai lệnh `sudo -l ...` cuối **chỉ truy vấn** quyền chạy, không dừng hay khởi động lại dịch vụ. Không dùng `sudo -n` rồi kết luận mọi lỗi là do chính sách: nó còn có thể thất bại chỉ vì cần mật khẩu. Phải phân biệt lỗi xác thực với lỗi không được ủy quyền.

Restart là thao tác dừng rồi khởi động lại unit, không phải nạp lại cấu hình systemd bằng daemon-reload. Kiểm tra trạng thái sau thao tác thay vì suy luận rằng không có đầu ra nghĩa là dịch vụ vẫn khỏe. [Tài liệu systemctl của systemd](https://www.freedesktop.org/software/systemd/man/255/systemctl.html)

Sau `exit`, kiểm tra `whoami` để chắc chắn đã trở lại tài khoản quản trị. Có thể xem dấu vết sudo:

~~~bash
sudo journalctl SYSLOG_IDENTIFIER=sudo --since "15 minutes ago" --no-pager
~~~

Đối chiếu tài khoản gọi và lệnh được thực hiện/từ chối. Nơi lưu và độ đầy đủ của nhật ký phụ thuộc cấu hình ghi log của máy; không mặc định rằng `/var/log/auth.log` luôn có sẵn, hoặc nhật ký cục bộ là bằng chứng chống sửa đổi.

---

## 5. Chẩn đoán một lỗi quyền có kiểm soát

Thực hiện sau khi các kiểm thử ban đầu đã đạt. Chỉ thay một tệp thực hành, không sửa đệ quy.

**Terminal quản trị:**

~~~bash
sudo -u labalice -- chmod g-w /srv/labshare/notes.txt
getfacl /srv/labshare/notes.txt

sudo -u labbob -- sh -c 'printf "Thu khi mat quyen ghi\n" >> /srv/labshare/notes.txt'
printf 'rc=%s\n' "$?"

sudo -u labcarol -- cat /srv/labshare/notes.txt
~~~

Bob phải mất quyền ghi nhưng Carol vẫn đọc được. Với ACL mở rộng, `chmod g-w` ở đây thu hẹp mask, nên một mục nhóm trông có `w` trong ACL vẫn có thể không được ghi trên thực tế.

Sửa đúng điểm bị hỏng:

~~~bash
sudo -u labalice -- setfacl -m m::rw- /srv/labshare/notes.txt
getfacl /srv/labshare/notes.txt
sudo -u labbob -- sh -c 'printf "Bob: ghi lai sau khi sua mask\n" >> /srv/labshare/notes.txt'
~~~

Đọc lại phần quyền hiệu lực để xác nhận Bob ghi được và `labread` vẫn chỉ đọc. Không chữa bằng cách cấp thêm quyền cho `other`.

Trình tự điều tra khi gặp `Permission denied`:

1. **Danh tính:** chạy `id` ngay trong tiến trình thử; nhóm của phiên có cũ không?
2. **Đường dẫn:** dùng `namei -l /srv/labshare/notes.txt`; thư mục cha có cho đi qua không?
3. **Đối tượng:** dùng `stat`, `ls -ld` để xem owner, group, mode và setgid.
4. **ACL:** dùng `getfacl`, xem access ACL, default ACL và `#effective`.
5. **Cách tạo tệp:** tệp mới được tạo tại chỗ hay được di chuyển vào; ứng dụng có đổi mode/ACL không?
6. **Các lớp khác:** nếu quyền thông thường và ACL đều đúng, kiểm tra mount chỉ đọc, AppArmor và nhật ký liên quan; không tắt hàng loạt cơ chế bảo vệ.

Việc Alice đổi được ACL tệp của mình là đặc tính của mô hình quyền tùy nghi. Thư mục gốc thuộc root không biến mọi tệp bên dưới thành dữ liệu do root kiểm soát. Với dữ liệu phải giữ quyền cố định, cần quy trình tiếp nhận/xuất bản do một tài khoản dịch vụ tin cậy sở hữu, không chỉ thêm default ACL.

## 6. Thu hồi và kiểm tra lại

### 6.1. Thu hồi quyền biên tập của Bob

Thực hiện ở terminal quản trị:

~~~bash
sudo gpasswd -d labbob labedit
id labbob
sudo -u labbob -- id
sudo -u labbob -- cat /srv/labshare/notes.txt
printf 'rc=%s\n' "$?"
~~~

Tiến trình thử mới không còn nhóm `labedit`, Bob cũng không thuộc `labread`, nên không đi qua được thư mục dự án. Lệnh đọc phải bị từ chối. `gpasswd -d` xóa thành viên nhóm được chỉ định, không xóa tài khoản. [Ubuntu manpage: gpasswd(1)](https://manpages.ubuntu.com/manpages/noble/de/man1/gpasswd.1.html)

Đây chưa phải chứng minh thu hồi tức thì đối với mọi tiến trình cũ. Kiểm tra `pgrep -a -u labbob` và kết thúc những phiên thực hành còn mở theo kế hoạch quản trị. Một tiến trình đang giữ nhóm cũ, hoặc một file descriptor đã mở, có thể tiếp tục có truy cập. Đổi nhóm cũng không đổi chủ sở hữu các tệp cũ, không thu hồi bản sao người dùng đã lấy.

### 6.2. Thu hồi quyền sudo của Alice

**Terminal quản trị:**

~~~bash
sudo gpasswd -d labalice labops
sudo -iu labalice
~~~

**Shell Alice mới:**

~~~bash
id
sudo -k
sudo /usr/bin/systemctl restart cron.service
printf 'rc=%s\n' "$?"
exit
~~~

Kỳ vọng bị chính sách từ chối. `sudo -k` xóa dấu xác thực có thể dùng lại, **không** làm mới nhóm của shell; vì thế cần shell mới sau thay đổi nhóm. Nếu vẫn được cấp, kiểm tra nhóm của tiến trình và các quy tắc sudo khác.

Alice vẫn thuộc `labedit` và vẫn sửa tài liệu được. Đây là bằng chứng hai miền quyền đã được tách rời.

## 7. Bảng tự đối chiếu hoàn thành

Chỉ đánh dấu đạt khi có bằng chứng thực tế:

- [ ] Bốn tài khoản đúng vai trò; không tài khoản thực hành nào thuộc nhóm `sudo`.
- [ ] Thư mục gốc thuộc `root:labedit`, có setgid, không cấp quyền cho người ngoài.
- [ ] Có cả access ACL và default ACL cho người xem.
- [ ] Alice và Bob sửa chung được; Carol chỉ đọc; Guest không truy cập được.
- [ ] Thư mục con và tệp con mới cũng đáp ứng yêu cầu.
- [ ] Carol không tạo, sửa, xóa được; Alice không đổi được quyền thư mục gốc.
- [ ] Chính sách sudo được visudo kiểm tra; Alice chạy đúng lệnh và bị chặn lệnh ngoài phạm vi.
- [ ] Đã kiểm tra không có quyền ghi của nhóm thực hành lên thành phần được root thực thi.
- [ ] Lỗi mask đã được tái hiện trên một tệp và sửa đúng chỗ.
- [ ] Thu hồi quyền được kiểm tra bằng tiến trình mới, có lưu ý về phiên cũ và tệp đã mở.

Các lỗi làm bài **chưa đạt**: dùng root để thử truy cập thay cho người dùng; mở quyền `777`; thêm người dùng vào nhóm sudo cho tiện; cấp toàn bộ systemctl; chỉ kiểm thử thành công; bỏ qua lỗi visudo hoặc không đọc lại ACL sau thay đổi.

## 8. Kết thúc và khôi phục

Cách dọn sạch khuyến nghị là xuất báo cáo kiểm thử rồi **khôi phục snapshot máy ảo trước bài**. Việc này thu hồi đồng bộ tài khoản, nhóm, gói, dữ liệu và chính sách thực hành, tránh để tài khoản thử tồn tại lâu dài.

Nếu cần gỡ riêng quy tắc sudo trước khi khôi phục, dùng terminal quản trị đã giữ mở:

~~~bash
sudo rm -- /etc/sudoers.d/70-labops
sudo visudo -c
~~~

Chỉ xóa đúng drop-in do bài tạo, không sửa hay xóa `/etc/sudoers`. Nếu mất sudo vì lỗi cấu hình, dùng console/recovery được phép của chính máy ảo hoặc khôi phục snapshot; không tìm cách vượt quyền trên hệ thống không được giao.

**Điểm cốt lõi:** phân quyền hoàn chỉnh phải trả lời được cả hai câu: người đúng vai trò có làm được việc cần làm không, và người ngoài phạm vi có thực sự bị từ chối không?

