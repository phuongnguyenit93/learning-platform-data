# Quyền truy cập, chủ sở hữu, nhóm và danh sách kiểm soát truy cập

Hệ điều hành cần quyết định người dùng hoặc tiến trình nào được đọc, sửa, chạy hay quản lý một tệp và thư mục. Quyết định đó là một phần của **access control** (kiểm soát truy cập). Trên hệ thống Unix/Linux, mỗi inode thường lưu chủ sở hữu người dùng, nhóm sở hữu và các bit quyền cơ bản. Khi cần cấp quyền chi tiết cho nhiều người dùng hoặc nhóm, hệ thống tệp có thể hỗ trợ **Access Control List (ACL)**.

Quyền truy cập không chỉ phụ thuộc vào tên tệp. Kernel kiểm tra danh tính và nhóm của tiến trình, quyền trên từng thành phần thư mục trong đường dẫn, các bit mode hoặc ACL, cùng những chính sách bổ sung của hệ thống. Vì vậy, một người dùng có quyền đọc tệp vẫn có thể không mở được tệp nếu thiếu quyền đi qua một thư mục cha.

Bài học tập trung vào mô hình quyền kiểu POSIX thường gặp trên Linux: owner/group/other, các bit `rwx`, lệnh `chmod`, `chown`, `chgrp`, `umask`, special bits và POSIX ACL.

## 1. Chủ sở hữu và nhóm sở hữu

Một đối tượng trong hệ thống tệp Unix/Linux thường có:

- **Owner (chủ sở hữu):** user ID (UID) của người dùng sở hữu tệp hoặc thư mục.
- **Owning group (nhóm sở hữu):** group ID (GID) của nhóm gắn với đối tượng.
- **Mode bits:** các bit mô tả quyền của owner, group class và other.
- **ACL (nếu có):** các mục quyền chi tiết hơn cho user/group cụ thể.

Tên người dùng và tên nhóm là cách biểu diễn dễ đọc của UID/GID. Kernel chủ yếu kiểm tra các ID trong credentials của tiến trình. Một tiến trình có thể mang primary group và nhiều supplementary groups.

Ví dụ:

```bash
$ ls -l report.txt
-rw-r----- 1 an developers 2048 Nov 29 10:30 report.txt
```

Trong ví dụ:

- `an` là owner.
- `developers` là owning group.
- Owner có quyền đọc và ghi.
- Thành viên phù hợp của group có quyền đọc.
- Other không có quyền nào.

Lệnh `id` cho biết UID, primary GID và các nhóm mà người dùng hiện tại thuộc về:

```bash
id
id an
groups an
```

Việc thêm người dùng vào một nhóm thường được quản trị viên thực hiện qua công cụ quản lý tài khoản của bản phân phối. Tiến trình đang chạy có thể vẫn giữ danh sách nhóm cũ; người dùng thường cần đăng nhập lại hoặc khởi tạo phiên mới để nhận supplementary groups mới.

## 2. Ba lớp quyền: owner, group và other

Mode cơ bản có ba nhóm quyền:

| Lớp | Đối tượng được kiểm tra |
| --- | --- |
| `user` / owner | UID của tiến trình trùng UID owner của tệp |
| `group` | Tiến trình thuộc owning group hoặc nhóm được ACL cấp quyền |
| `other` | Các trường hợp không khớp owner hay group class |

Với mode truyền thống không có ACL mở rộng, kernel chọn một lớp phù hợp để kiểm tra; quyền không được cộng tùy ý giữa owner và other. Nếu UID của tiến trình trùng owner, hệ thống dùng bộ quyền owner. Một owner không thể dựa vào quyền `other` rộng hơn để vượt qua quyền owner đang bị hạn chế.

Ví dụ, nếu tệp có mode `rwxr-----`, owner có `rwx`, group có `r--` và other không có quyền. Nếu owner đồng thời là thành viên của group, owner vẫn được xét theo lớp owner.

## 3. Ý nghĩa của read, write và execute

Ba quyền cơ bản là `r`, `w`, `x`. Ý nghĩa khác nhau giữa tệp thường và thư mục.

### Trên tệp thường

| Quyền | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Read | `r` | Đọc nội dung tệp. |
| Write | `w` | Thay đổi nội dung tệp, nếu các chính sách khác cho phép. |
| Execute | `x` | Yêu cầu kernel thực thi tệp như chương trình hoặc script có trình thông dịch phù hợp. |

Quyền execute không có nghĩa tệp chắc chắn chạy được: định dạng phải hợp lệ, filesystem không bị mount `noexec`, kiến trúc phải tương thích và các kiểm tra bảo mật khác phải cho phép.

### Trên thư mục

| Quyền | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Read | `r` | Liệt kê tên các entry trong thư mục, ví dụ qua `ls`. |
| Write | `w` | Tạo, xóa hoặc đổi tên entry trong thư mục, thường cần kết hợp với `x`. |
| Execute | `x` | Search/traverse: đi qua thư mục và tra cứu entry bên trong khi biết tên. |

Đối với thư mục, `x` thường được gọi là quyền **search**. Có `r` mà không có `x` có thể cho phép nhìn tên entry trong một số trường hợp nhưng không truy cập được metadata hoặc nội dung qua tên đó. Có `x` mà không có `r` có thể cho phép truy cập một tệp đã biết tên, nhưng không liệt kê được toàn bộ tên trong thư mục.

Để mở `/srv/team/report.txt`, tiến trình cần quyền search (`x`) trên từng thư mục thành phần của đường dẫn, chẳng hạn `/`, `/srv`, `/srv/team`, đồng thời cần quyền phù hợp trên tệp. Chỉ có quyền đọc trên tệp là chưa đủ.

### Xóa tệp phụ thuộc quyền của thư mục cha

Một thao tác xóa entry chủ yếu thay đổi nội dung thư mục cha. Vì vậy, để xóa hoặc đổi tên `report.txt`, người dùng thường cần quyền write và search trên thư mục chứa nó; quyền write trên chính tệp không phải điều kiện quyết định duy nhất.

Đây là lý do một thư mục có thể cho phép người dùng xóa một tệp mà người dùng không có quyền ghi nội dung tệp đó. Sticky bit và ACL có thể bổ sung giới hạn cho thao tác này.

## 4. Đọc quyền bằng `ls -l` và `stat`

Ví dụ:

```text
-rwxr-x--- 1 mai qa 4096 Nov 29 09:00 deploy.sh
```

Chuỗi mode có 10 ký tự đầu:

```text
- rwx r-x ---
| |   |   |
| |   |   +-- other: không có quyền
| |   +------ group: read, execute
| +---------- owner: read, write, execute
+------------ loại đối tượng: - là tệp thường
```

Ký tự đầu có thể biểu thị loại đối tượng như:

- `-`: regular file.
- `d`: directory.
- `l`: symbolic link.
- `c` hoặc `b`: character device hoặc block device.
- `p`: named pipe/FIFO.
- `s`: socket.

Lệnh `stat` hiển thị metadata chi tiết hơn:

```bash
stat report.txt
stat -c '%A %a %U:%G %n' report.txt
```

Nếu tệp có ACL mở rộng, `ls -l` thường hiển thị dấu `+` ở cuối chuỗi quyền, ví dụ `-rw-r-----+`. Dấu `+` báo hiệu cần xem ACL bằng `getfacl` để hiểu đầy đủ quyền hiệu lực.

## 5. Biểu diễn quyền bằng số bát phân

Mỗi lớp quyền có ba bit: read, write và execute. Giá trị của từng bit:

| Quyền | Giá trị |
| --- | ---: |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |
| Không có quyền | 0 |

Cộng các giá trị để tạo một chữ số bát phân cho mỗi lớp:

| Ký hiệu | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| `rwx` | 7 | Đọc, ghi, thực thi/search |
| `rw-` | 6 | Đọc, ghi |
| `r-x` | 5 | Đọc, thực thi/search |
| `r--` | 4 | Chỉ đọc |
| `-wx` | 3 | Ghi, thực thi/search |
| `-w-` | 2 | Chỉ ghi |
| `--x` | 1 | Chỉ thực thi/search |
| `---` | 0 | Không có quyền |

Ba chữ số biểu diễn owner, group và other theo thứ tự đó:

```text
chmod 750 deploy.sh

7 = rwx  owner
5 = r-x  group
0 = ---  other
```

Một số mode thường gặp:

| Mode | Ký hiệu | Cách dùng thường thấy |
| ---: | --- | --- |
| `644` | `rw-r--r--` | Tệp dữ liệu công khai để đọc, owner được sửa. |
| `600` | `rw-------` | Tệp riêng tư của owner. |
| `640` | `rw-r-----` | Owner sửa, group đọc. |
| `755` | `rwxr-xr-x` | Thư mục hoặc chương trình có thể được mọi người truy cập/thực thi theo quyền. |
| `750` | `rwxr-x---` | Owner toàn quyền, group truy cập, other bị chặn. |
| `700` | `rwx------` | Thư mục riêng của owner. |
| `770` | `rwxrwx---` | Owner và group cùng truy cập. |

Mode `755` trên thư mục cho phép mọi người có quyền search và đọc danh sách tên; điều đó không tự cấp quyền đọc nội dung mọi tệp bên trong. Mỗi tệp vẫn có mode/ACL riêng.

## 6. Thay đổi quyền bằng `chmod`

`chmod` thay đổi mode bits của tệp hoặc thư mục. Có thể dùng dạng số bát phân hoặc dạng ký hiệu.

### Dạng số

```bash
chmod 640 report.txt
chmod 750 /srv/team
chmod 700 ~/.ssh
```

Dạng số thường đặt lại cả ba lớp quyền cùng lúc. Nếu dùng bốn chữ số, chữ số đầu có thể biểu diễn special bits như setuid, setgid và sticky bit.

### Dạng ký hiệu

Cú pháp tổng quát:

```text
chmod [who][operator][permissions] path
```

- `who`: `u` (owner), `g` (group), `o` (other), `a` (all).
- `operator`: `+` thêm quyền, `-` bỏ quyền, `=` đặt chính xác quyền được chỉ định.
- `permissions`: `r`, `w`, `x`, và các special bits như `s`, `t` trong ngữ cảnh phù hợp.

Ví dụ:

```bash
chmod u+x deploy.sh       # thêm execute cho owner
chmod g-w report.txt      # bỏ write của group
chmod o-rwx secrets.txt   # bỏ mọi quyền của other
chmod u=rw,g=r,o= file    # đặt quyền từng lớp
chmod a+r README.md       # thêm read cho cả ba lớp
```

Khi thao tác với cây thư mục, cần hiểu rõ khác biệt giữa `chmod -R` và đặt quyền riêng cho tệp/thư mục. Ví dụ, dùng cùng mode `755` đệ quy có thể vô tình làm tệp dữ liệu trở thành executable. Chỉ dùng thao tác đệ quy khi đã xác định phạm vi và mode mong muốn.

## 7. Thay đổi chủ sở hữu và nhóm

`chown` thay đổi owner và có thể thay đổi group. `chgrp` thay đổi owning group.

```bash
sudo chown mai report.txt
sudo chown mai:qa report.txt
sudo chgrp developers /srv/team
```

Trong cú pháp `chown mai:qa report.txt`, `mai` là owner mới và `qa` là group mới.

Một số hệ thống cho phép owner thay đổi group sang nhóm mà owner là thành viên; thay đổi owner thường cần quyền quản trị. Quy tắc chính xác phụ thuộc hệ điều hành và quyền của tiến trình.

Tùy chọn đệ quy:

```bash
sudo chown -R mai:qa /srv/team
```

Lệnh này tác động tới toàn bộ cây bên dưới đường dẫn. Cần kiểm tra kỹ đường dẫn trước khi chạy vì thay owner/group đệ quy có thể ảnh hưởng nhiều dịch vụ và người dùng.

Kiểm tra sau khi thay đổi:

```bash
ls -ld /srv/team
ls -l /srv/team/report.txt
stat -c '%U:%G %A %a %n' /srv/team/report.txt
```

## 8. Umask và quyền mặc định khi tạo đối tượng

Khi chương trình tạo tệp hoặc thư mục, nó truyền một mode yêu cầu cho kernel. **Umask** loại bỏ một số bit quyền khỏi mode yêu cầu; nó không tự thêm quyền.

Trong trường hợp không có default ACL, công thức khái quát là:

\[
\text{Final mode} = \text{Requested mode} \;\&\; \sim\text{umask}
\]

Các mode yêu cầu thường gặp:

- Tệp thường: `0666` (không yêu cầu execute mặc định).
- Thư mục: `0777` (cần execute/search để truy cập).

Ví dụ `umask 027`:

```text
Tệp:       0666
Umask:     0027
Kết quả:   0640  (rw-r-----)

Thư mục:   0777
Umask:     0027
Kết quả:   0750  (rwxr-x---)
```

Kiểm tra và thay đổi umask trong shell:

```bash
umask
umask -S
umask 027
```

Umask thường được thiết lập trong môi trường shell hoặc cấu hình khởi tạo phiên. Nó tác động tới đối tượng được tạo sau đó, không tự thay đổi quyền của tệp đã tồn tại.

### Umask và default ACL

Nếu thư mục cha có **default ACL**, hệ thống tệp Linux thường tạo ACL của đối tượng mới bằng cách kế thừa default ACL rồi giới hạn quyền theo mode mà chương trình yêu cầu. Trong trường hợp này, việc tạo đối tượng tuân theo default ACL thay vì áp dụng umask theo cách thông thường. Vì vậy, khi một thư mục có default ACL, cần kiểm tra ACL được kế thừa và mode yêu cầu của ứng dụng thay vì chỉ dựa vào `umask`.

## 9. Special permission bits

Ngoài `rwx`, Unix/Linux có ba bit đặc biệt: setuid, setgid và sticky bit. Chúng có ý nghĩa khác nhau tùy loại đối tượng.

| Bit | Giá trị bát phân | Cách hiển thị thường gặp | Ý nghĩa chính |
| --- | ---: | --- | --- |
| setuid | `4000` | `s` ở vị trí execute của owner | Trên executable phù hợp, tiến trình chạy với effective UID của owner tệp. |
| setgid | `2000` | `s` ở vị trí execute của group | Trên executable phù hợp, tiến trình chạy với effective GID của group; trên thư mục, entry mới thường kế thừa group của thư mục. |
| sticky | `1000` | `t` ở vị trí execute của other | Trên thư mục dùng chung có quyền ghi, giới hạn ai được xóa/đổi tên entry. |

### Setuid trên executable

Ví dụ một chương trình quản trị được cấu hình setuid có thể chạy với effective UID của owner tệp. Cơ chế này từng được dùng để cho phép một chương trình thực hiện một tác vụ cần quyền cao hơn quyền của người gọi.

```bash
chmod u+s program
ls -l program
```

Setuid có rủi ro bảo mật cao nếu chương trình xử lý input không an toàn. Linux cũng bỏ qua hoặc hạn chế setuid trên một số loại tệp, filesystem hoặc mount option như `nosuid`; setuid trên script không hoạt động theo cách portable như executable nhị phân.

### Setgid trên thư mục

Khi đặt setgid trên thư mục, tệp và thư mục mới tạo bên trong thường nhận owning group của thư mục cha thay vì primary group mặc định của người tạo. Các thư mục con cũng thường kế thừa setgid để duy trì group ownership xuyên suốt cây.

```bash
sudo chgrp developers /srv/shared
sudo chmod 2770 /srv/shared
```

Với mode `2770`, owner và group có `rwx`, other không có quyền, đồng thời setgid được bật. Thành viên nhóm `developers` có thể cùng tạo nội dung và các entry mới thường giữ group `developers`.

### Sticky bit trên thư mục dùng chung

Sticky bit thường được dùng trên thư mục mà nhiều người có quyền ghi, ví dụ `/tmp`. Khi bật sticky bit, người dùng thường chỉ có thể xóa hoặc đổi tên entry nếu là owner của entry, owner của thư mục hoặc có quyền đặc biệt phù hợp.

```bash
chmod 1777 /shared-tmp
ls -ld /shared-tmp
```

Mode `1777` hiển thị dạng `drwxrwxrwt`. Sticky bit không ngăn người dùng sửa nội dung một tệp mà họ có quyền ghi; nó giới hạn thao tác xóa/đổi tên entry trong thư mục.

## 10. Giới hạn của mô hình ba lớp quyền

Mô hình owner/group/other đơn giản chỉ biểu diễn một bộ quyền cho owner, một bộ cho group class và một bộ cho other. Giả sử thư mục dự án cần:

- Owner `mai` có quyền đọc, ghi, truy cập.
- Nhóm `developers` có quyền đọc và truy cập.
- Người dùng `linh` thuộc nhóm khác cũng cần đọc và truy cập.
- Những người khác không được truy cập.

Mode truyền thống khó biểu diễn chính xác quyền riêng cho `linh` mà không thêm `linh` vào owning group hoặc mở rộng quyền other. ACL giải quyết nhu cầu cấp quyền cho user/group cụ thể.

## 11. Access Control List (ACL)

**ACL** là danh sách các mục quyền gắn với một đối tượng hệ thống tệp. Với POSIX ACL trên Linux, các entry thường gặp gồm:

| ACL entry | Ý nghĩa |
| --- | --- |
| `user::` | Quyền của owner của đối tượng. |
| `user:name:` hoặc `user:UID:` | Quyền cho một user cụ thể. |
| `group::` | Quyền của owning group. |
| `group:name:` hoặc `group:GID:` | Quyền cho một group cụ thể. |
| `mask::` | Giới hạn tối đa của group class trong ACL mở rộng. |
| `other::` | Quyền cho các user không khớp owner hoặc các group entry. |

Một ACL tối thiểu có thể chỉ gồm owner, group và other, tương đương mô hình mode cơ bản. Khi thêm named user hoặc named group, ACL trở thành ACL mở rộng và thường có thêm mask.

### Xem ACL bằng `getfacl`

```bash
getfacl report.txt
getfacl -p /srv/shared
```

Ví dụ kết quả:

```text
# file: report.txt
# owner: mai
# group: developers
user::rw-
user:linh:r--
group::r--
group:qa:r-x
mask::r-x
other::---
```

Ý nghĩa:

- Owner `mai` có `rw-`.
- User `linh` có entry `r--`.
- Owning group `developers` có `r--`.
- Group `qa` có entry `r-x`.
- Mask `r-x` giới hạn quyền hiệu lực của các entry thuộc group class.
- Other không có quyền.

Với ví dụ này, `linh` có quyền hiệu lực `r--` vì quyền entry của user được giao cắt với mask `r-x`. Group `qa` có quyền hiệu lực `r-x`. Owning group `developers` chỉ có `r--` dù mask cho phép tối đa `r-x`.

## 12. ACL mask và quyền hiệu lực

`mask::` là một trong những phần dễ gây nhầm nhất của POSIX ACL. Mask xác định mức quyền tối đa cho:

- Named user entries (`user:name:`).
- Owning group entry (`group::`).
- Named group entries (`group:name:`).

Quyền hiệu lực của các entry này là phép AND theo từng bit giữa quyền entry và mask. Ví dụ:

```text
user:linh:rwx
mask::r-x
```

Quyền hiệu lực của `linh` là `r-x`: quyền write bị mask loại bỏ.

Mask không giới hạn `user::` của owner và `other::`. Vì vậy, không thể xem mask như một giới hạn áp dụng cho toàn bộ ACL.

Khi ACL mở rộng tồn tại, ba bit group trong chuỗi `ls -l` thường phản ánh mask, không nhất thiết phản ánh trực tiếp entry `group::`. Đây là lý do `ls -l` có thể hiển thị `r-x` ở phần group trong khi `getfacl` cho thấy `group::r--` và `mask::r-x`.

### Thêm ACL cho user hoặc group

```bash
setfacl -m u:linh:r-- report.txt
setfacl -m g:qa:r-x report.txt
getfacl report.txt
```

Tùy chọn `-m` sửa hoặc thêm entry. Có thể chỉ định UID/GID số thay vì tên nếu hệ thống không phân giải được tên.

### Xóa một entry ACL

```bash
setfacl -x u:linh report.txt
setfacl -x g:qa report.txt
```

### Xóa ACL mở rộng

```bash
setfacl -b report.txt
```

`-b` xóa các entry ACL mở rộng, đưa ACL về các quyền cơ bản tương ứng. Cần kiểm tra kết quả bằng `getfacl` sau khi thay đổi.

### Đặt mask tường minh

```bash
setfacl -m m::r-- report.txt
getfacl report.txt
```

Lệnh trên giới hạn group class ở mức chỉ đọc. Một số thao tác `setfacl` mặc định tự tính lại mask từ các entry liên quan; nếu cần giữ mask theo ý định, có thể dùng tùy chọn kiểm soát mask được tài liệu `setfacl` của hệ thống hỗ trợ.

## 13. Quy tắc chọn entry khi kiểm tra POSIX ACL

Khi một tiến trình truy cập tệp, kernel kiểm tra ACL theo thứ tự ưu tiên. Mô hình khái quát:

1. Nếu UID của tiến trình trùng owner, dùng `user::`.
2. Nếu không phải owner nhưng khớp một named user entry, dùng entry đó sau khi áp dụng mask.
3. Nếu không khớp named user, kiểm tra các group entry mà credentials của tiến trình khớp, gồm owning group và named groups. Nếu có một hay nhiều entry khớp, kết hợp quyền của các entry khớp rồi áp dụng mask.
4. Nếu không khớp owner, named user hoặc group entry nào, dùng `other::`.

Các quyền không được cộng giữa owner và named user. Khi một tiến trình khớp nhiều group entry, quyền nhóm được kết hợp theo phép OR từng bit trước khi áp dụng mask. Nếu có group entry khớp nhưng quyền hiệu lực không đủ, hệ thống không quay xuống dùng `other::` để cấp thêm quyền.

```mermaid
flowchart TD
    A[Tiến trình yêu cầu truy cập] --> B{UID có trùng owner?}
    B -->|Có| C[Dùng user::]
    B -->|Không| D{Có named user entry khớp?}
    D -->|Có| E[Entry user AND ACL mask]
    D -->|Không| F{Có group entry khớp?}
    F -->|Có| G[OR các group entry khớp rồi AND mask]
    F -->|Không| H[Dùng other::]
    C --> I[So sánh quyền yêu cầu]
    E --> I
    G --> I
    H --> I
    I --> J[Cho phép hoặc từ chối]
```

ACL quyết định quyền cho một đối tượng cụ thể; tiến trình vẫn phải có quyền search trên mọi thư mục cha trong đường dẫn. Các cơ chế khác như mount option, immutable flag, Linux capabilities, SELinux/AppArmor hoặc chính sách bảo mật có thể tiếp tục giới hạn truy cập.

## 14. Default ACL và kế thừa quyền cho thư mục mới

ACL thông thường áp dụng cho chính đối tượng đang xét. **Default ACL** gắn trên một thư mục để quy định ACL được kế thừa khi tạo tệp hoặc thư mục con bên trong.

Ví dụ, muốn mọi nội dung mới trong `/srv/shared` có owner tùy người tạo, group class được chia sẻ với nhóm `developers`, và other bị chặn:

```bash
sudo setfacl -m d:u::rwx,d:u:linh:rwx,d:g::rwx,d:g:developers:rwx,d:m::rwx,d:o::--- /srv/shared
getfacl /srv/shared
```

Các entry có tiền tố `default:` trong kết quả `getfacl` là default ACL. Khi tạo tệp hoặc thư mục con, ACL mặc định được kế thừa theo quy tắc của POSIX ACL và bị giới hạn bởi mode mà chương trình yêu cầu.

Ví dụ:

- Tạo thư mục con với mode yêu cầu `0777`: các quyền execute/search có thể được kế thừa theo default ACL.
- Tạo tệp thường với mode yêu cầu `0666`: các bit execute không được yêu cầu nên ACL hiệu lực của tệp mới không có execute, dù default ACL của thư mục cha có `rwx`.

Thư mục con mới thường tiếp tục kế thừa default ACL để các đối tượng tạo sâu hơn cũng nhận chính sách. Default ACL không tự thay đổi các tệp đã tồn tại trước đó.

Kiểm tra:

```bash
getfacl /srv/shared
getfacl /srv/shared/new-report.txt
```

Nếu chỉ muốn cấp quyền cho một tệp hiện tại, dùng ACL access (`u:...`, `g:...`). Nếu muốn quy tắc được áp dụng cho đối tượng tạo trong tương lai, cần default ACL (`d:u:...`, `d:g:...`).

## 15. Ví dụ thiết kế thư mục chia sẻ cho nhóm

Giả sử nhóm `developers` cùng làm việc trong `/srv/project`. Mục tiêu:

- Owner của mỗi tệp được toàn quyền.
- Thành viên `developers` có thể đọc và sửa nội dung chung.
- Nhóm sở hữu của đối tượng mới được kế thừa từ thư mục dự án.
- Người ngoài nhóm không được truy cập.
- Một thư mục con có thể cấp thêm quyền đọc cho user `auditor`.

Tạo thư mục và thiết lập group ownership:

```bash
sudo mkdir -p /srv/project
sudo chown root:developers /srv/project
sudo chmod 2770 /srv/project
```

Setgid giúp đối tượng mới kế thừa owning group `developers`. Mode `2770` cho owner và group quyền `rwx`, other không có quyền.

Thêm ACL cho user kiểm toán ở một thư mục con:

```bash
sudo setfacl -m u:auditor:--x /srv/project
sudo setfacl -m u:auditor:r-x /srv/project/reports
getfacl /srv/project/reports
```

Nếu cần user `auditor` tiếp tục có quyền trên nội dung tạo mới trong `reports`, đặt default ACL phù hợp:

```bash
sudo setfacl -m d:u:auditor:rx /srv/project/reports
```

Lệnh đầu cấp quyền search trên thư mục dự án để auditor có thể đi qua đường dẫn; `/srv` cũng phải cho auditor search (thường thư mục này có mode `755`). Trong cấu hình thực tế, cần kiểm tra quyền trên toàn bộ đường dẫn `/srv`, `/srv/project`, `/srv/project/reports`; nếu thiếu search (`x`) ở bất kỳ thư mục cha nào, auditor vẫn không thể tới được tệp.

## 16. ACL và mode bits liên hệ với nhau như thế nào?

POSIX ACL mở rộng không thay thế hoàn toàn mode bits. Ba trường mode cơ bản được ánh xạ tới ACL như sau:

| Mode bits | ACL tương ứng |
| --- | --- |
| Owner bits | `user::` |
| Group bits | `mask::` nếu ACL có mask; nếu không thì `group::` |
| Other bits | `other::` |

Vì vậy, `chmod` trên một tệp có ACL mở rộng có thể làm thay đổi mask và do đó thay đổi quyền hiệu lực của named user/group entries. Ví dụ, sau khi `chmod 640 file`, các quyền group-class hiệu lực có thể bị giới hạn thành read-only dù một named user entry trước đó ghi `rwx`.

Khi quản trị hệ thống dùng ACL, không nên chỉ nhìn `ls -l`. Hãy dùng `getfacl` để xem entry và mask, sau đó thử quyền bằng tài khoản thực tế nếu cần.

## 17. Kiểm tra vì sao người dùng không truy cập được tệp

Một quy trình chẩn đoán có thể gồm:

1. Xác định danh tính và nhóm của tiến trình/người dùng bằng `id`.
2. Xem owner, group và mode bằng `stat` hoặc `ls -l`.
3. Nếu có dấu `+`, xem ACL bằng `getfacl`.
4. Kiểm tra quyền search (`x`) trên mọi thư mục cha bằng `namei -l`.
5. Kiểm tra mount options như `ro`, `noexec`, `nosuid` và loại filesystem.
6. Kiểm tra chính sách bổ sung như SELinux/AppArmor, ACL từ mạng hoặc quyền trong container/user namespace.
7. Dùng tài khoản tương ứng để thử thao tác tối thiểu và đọc thông báo lỗi.

Lệnh hữu ích:

```bash
id linh
stat -c '%U:%G %A %a %n' /srv/project/report.txt
getfacl /srv/project/report.txt
namei -l /srv/project/report.txt
findmnt -T /srv/project/report.txt
```

`namei -l` hiển thị từng thành phần đường dẫn và quyền tương ứng. `findmnt -T` giúp xác định filesystem đang chứa đối tượng cùng các mount option liên quan.

## 18. Quyền tệp trong container và hệ thống mạng

Container Linux thường dùng UID/GID và permission bits tương tự host, nhưng user namespace có thể ánh xạ UID/GID giữa container và host. Một tiến trình nhìn thấy UID 0 trong container không nhất thiết có UID 0 trên host.

Bind mount hoặc volume có thể khiến quyền owner/group trên host ảnh hưởng trực tiếp tới truy cập từ container. Nếu ứng dụng trong container chạy bằng UID/GID khác với owner của dữ liệu mount, nó có thể gặp `Permission denied` dù người quản trị thấy container đang chạy.

Với filesystem mạng như NFS, quyền truy cập còn phụ thuộc cách máy chủ ánh xạ UID/GID, phiên bản NFS, cơ chế xác thực và ACL được hỗ trợ. Không nên giả định mọi filesystem mạng triển khai POSIX ACL giống hệt filesystem cục bộ.

## 19. Quy tắc bảo mật khi cấp quyền

- Áp dụng **least privilege**: chỉ cấp quyền tối thiểu để người dùng hoặc dịch vụ hoàn thành nhiệm vụ.
- Tránh `chmod 777` như cách sửa nhanh lỗi permission; nó cho phép mọi người ghi hoặc truy cập tùy loại đối tượng.
- Dùng group để quản lý quyền chung cho một nhóm người dùng thay vì cấp lẻ tẻ khi chính sách giống nhau.
- Dùng setgid trên thư mục nhóm khi cần duy trì owning group cho nội dung mới.
- Dùng sticky bit cho thư mục dùng chung có quyền ghi khi cần giới hạn xóa/đổi tên entry.
- Dùng ACL khi mô hình owner/group/other không đủ biểu diễn yêu cầu; định kỳ kiểm tra named entries và mask.
- Bảo vệ tệp chứa khóa, token, cấu hình bí mật bằng quyền hạn chế, ví dụ `600` hoặc quyền nhóm tối thiểu cần thiết.
- Kiểm tra quyền trên cả đường dẫn, không chỉ trên tệp cuối.
- Thận trọng với lệnh đệ quy và special bits; xác minh đường dẫn trước khi thay đổi diện rộng.

Quyền DAC kiểu Unix là một lớp kiểm soát truy cập. Quyền truy cập cuối cùng có thể bị giới hạn thêm bởi Linux capabilities, SELinux, AppArmor, mount options, read-only filesystem hoặc chính sách của ứng dụng.

## 20. Những hiểu nhầm thường gặp

- **“Có quyền write trên tệp là chắc chắn xóa được tệp.”** Xóa entry thường phụ thuộc quyền write và search trên thư mục cha, cùng sticky bit và chính sách khác.
- **“Có quyền read trên thư mục là mở được mọi tệp bên trong.”** Cần search (`x`) trên thư mục và quyền phù hợp trên từng tệp.
- **“Quyền owner, group và other được cộng lại.”** Kernel chọn lớp phù hợp theo UID/GID; quyền không được cộng tùy tiện giữa các lớp.
- **“Umask cấp thêm quyền.”** Umask chỉ loại bỏ bit khỏi mode được yêu cầu.
- **“ACL mask là quyền của owning group.”** Mask là giới hạn tối đa cho group class; `group::` vẫn là entry riêng.
- **“Named user ACL luôn được cấp đúng quyền ghi trong entry.”** Quyền hiệu lực của named user bị giới hạn bởi mask.
- **“Default ACL thay đổi mọi tệp hiện có.”** Default ACL áp dụng khi tạo đối tượng mới bên trong thư mục.
- **“Setgid trên thư mục làm mọi người chạy chương trình với quyền group.”** Trên thư mục, setgid chủ yếu điều khiển group inheritance cho entry mới.
- **“Sticky bit làm tệp chỉ đọc.”** Sticky bit giới hạn xóa/đổi tên entry trong thư mục, không tự biến nội dung tệp thành read-only.
- **“Root luôn bỏ qua mọi chính sách.”** DAC override/capabilities có thể vượt một số kiểm tra mode, nhưng LSM, mount, namespace và các chính sách khác vẫn có thể áp dụng.

## 21. Bài tập tự kiểm tra

### Bài 1: Đọc mode

Tệp có mode `-rwxr-----`. Hãy cho biết quyền của owner, group và other.

**Lời giải:** Owner có `rwx` (7), group có `r--` (4), other có `---` (0). Mode số là `740`.

### Bài 2: Tính mode sau umask

Một ứng dụng tạo tệp với mode yêu cầu `0666` trong shell có `umask 027`. Mode cuối là gì nếu không có default ACL?

**Lời giải:** `0666 & ~0027 = 0640`, tương ứng `rw-r-----`.

### Bài 3: Quyền thư mục

Người dùng có `r--` trên thư mục nhưng không có `x`. Người đó có thể đi qua thư mục để mở `report.txt` bằng đường dẫn đầy đủ không?

**Lời giải:** Không. Thiếu `x` nên không có quyền search/traverse thư mục, dù có thể có quyền liệt kê tên tùy cách truy cập.

### Bài 4: ACL mask

ACL có `user:linh:rwx` và `mask::r-x`. Quyền hiệu lực của `linh` là gì?

**Lời giải:** `r-x`; mask loại bỏ quyền write.

### Bài 5: Kế thừa group

Thư mục `/srv/shared` thuộc group `developers` và có mode `2770`. Người dùng thuộc group `developers` tạo thư mục con. Group sở hữu của thư mục con thường là gì trên Linux?

**Lời giải:** Thư mục con thường kế thừa group `developers`; setgid trên thư mục cha giúp duy trì group ownership này.

## Ghi nhớ

- Mỗi tệp/thư mục có owner UID, owning group GID và mode; tiến trình mang UID cùng các group credentials để kernel kiểm tra quyền.
- `rwx` trên tệp lần lượt là đọc, ghi, thực thi; trên thư mục là liệt kê tên, tạo/xóa entry (kết hợp search) và search/traverse.
- Xóa hoặc đổi tên entry chủ yếu phụ thuộc quyền trên thư mục cha; sticky bit có thể giới hạn ai được xóa.
- Ba chữ số bát phân biểu diễn owner, group và other; `chmod` thay mode, `chown` thay owner/group và `chgrp` thay group.
- Umask loại bỏ quyền khỏi mode yêu cầu khi tạo đối tượng; default ACL có quy tắc kế thừa riêng.
- Setuid, setgid và sticky là special bits; setgid trên thư mục thường giúp các entry mới kế thừa group.
- POSIX ACL bổ sung named user/group entries; ACL mask giới hạn quyền hiệu lực của group class.
- Kernel xét ACL theo thứ tự owner, named user, các group entry khớp rồi other; quyền các group entry khớp được kết hợp trước khi áp dụng mask.
- Default ACL áp dụng cho đối tượng mới; `getfacl` và `setfacl` dùng để xem và chỉnh ACL.
- Khi chẩn đoán `Permission denied`, kiểm tra UID/GID, ACL, mask, mọi thư mục cha, mount options và chính sách bảo mật bổ sung.
